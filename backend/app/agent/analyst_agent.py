from datetime import datetime, timezone
import json
import logging
import time

import httpx
from sqlalchemy.orm import Session

from app.agent.tools import (
    tool_compare_models,
    tool_get_anomalies,
    tool_get_stock_event_impact,
    tool_query_energy_summary,
)
from app.config import settings
from app.ml.stock_impact import DISCLAIMER
from app.models import AgentRun
from app.schemas import AgentReport, StockImpactGuess, ToolTraceStep

logger = logging.getLogger(__name__)


def _run_tool(step: int, name: str, args: dict, fn, trace: list[ToolTraceStep]) -> dict:
    t0 = time.perf_counter()
    result = fn()
    dt_ms = max(1, int((time.perf_counter() - t0) * 1000))
    summary = json.dumps(result, ensure_ascii=False)[:220]
    if len(json.dumps(result, ensure_ascii=False)) > 220:
        summary += "..."
    trace.append(
        ToolTraceStep(
            step=step,
            tool_name=name,
            arguments=args,
            duration_ms=dt_ms,
            result_summary=summary,
        )
    )
    return result


def _build_grounded_guesses(energy_summary: dict, stock_data: dict) -> list[StockImpactGuess]:
    """Produce honest, data-grounded impact guesses from the real SQL event study."""
    avg_price = energy_summary.get("avg_price_eur_mwh") or 80.0
    max_price = energy_summary.get("max_price_eur_mwh") or 100.0
    avg_renew = energy_summary.get("avg_renewable_share_pct") or 45.0
    high_price_regime = max_price >= 140.0 or avg_price >= 100.0
    low_renew_regime = avg_renew < 35.0

    guesses: list[StockImpactGuess] = []
    for item in stock_data.get("items", []):
        ticker = item["ticker"]
        company = item["company_name"]
        r1 = item.get("avg_return_1d_after_price_spike")
        corr = item.get("corr_with_price")
        strength = item.get("signal_strength", "schwach / Rauschen")

        direction = "neutral"
        confidence = "niedrig"

        if ticker == "RWE.DE":
            if high_price_regime and (r1 is None or r1 >= 0):
                direction = "leicht positiv"
                confidence = "mittel" if strength != "schwach / Rauschen" else "niedrig"
            rationale = (
                f"Bei hohem Strompreis (Peak {max_price:.1f} EUR/MWh) profitieren flexible Erzeuger strukturell; "
                f"historische T+1-Reaktion nach Preisspitzen liegt bei {r1 if r1 is not None else 'n/a'} % "
                f"(Korrelation: {corr if corr is not None else 'n/a'}, Signal: {strength})."
            )
        elif ticker == "BAS.DE":
            if high_price_regime and (r1 is None or r1 <= 0):
                direction = "leicht negativ"
                confidence = "mittel" if strength != "schwach / Rauschen" else "niedrig"
            rationale = (
                f"Energieintensive Chemie reagiert empfindlich auf hohe Strompreise (Schnitt {avg_price:.1f} EUR/MWh); "
                f"historische T+1-Rendite nach Spitzen: {r1 if r1 is not None else 'n/a'} % "
                f"(Signal: {strength})."
            )
        elif ticker in ("NDX1.DE", "S92.DE"):
            if low_renew_regime:
                direction = "neutral"
            elif high_price_regime:
                direction = "leicht positiv"
            rationale = (
                f"Erneuerbaren-Anteil lag zuletzt bei {avg_renew:.1f} %. Hohe Marktpreise stärken mittelbar "
                f"Investitionsanreize, kurzfristig überwiegt jedoch Marktrauschen (T+1: {r1 if r1 is not None else 'n/a'} %)."
            )
        else:
            rationale = (
                f"Netzbetreiber ({item['sector_role']}) sind stärker reguliert und weniger direkt vom Spotpreis "
                f"abhängig (Korrelation: {corr if corr is not None else 'n/a'}, T+1: {r1 if r1 is not None else 'n/a'} %)."
            )

        guesses.append(
            StockImpactGuess(
                ticker=ticker,
                company_name=company,
                direction=direction,
                confidence=confidence,
                rationale=rationale,
            )
        )
    return guesses


def _try_openai_synthesis(question: str, context: dict) -> tuple[dict | None, float]:
    if not settings.openai_api_key:
        return None, 0.0
    try:
        system_prompt = (
            "Du bist ein ehrlicher, datengetriebener Energie- und Finanz-Analyst. "
            "Nutze AUSSCHLIESSLICH die gelieferten Tool-Daten. Erfinde KEINE Zahlen. "
            "Antworte strikt als JSON-Objekt mit den Schluesseln: "
            "summary (string, deutsch, 2-3 Saetze), key_findings (Liste aus 3-4 kurzen deutschen Stichpunkten)."
        )
        payload = {
            "model": settings.openai_model,
            "response_format": {"type": "json_object"},
            "temperature": 0.2,
            "messages": [
                {"role": "system", "content": system_prompt},
                {
                    "role": "user",
                    "content": f"Frage: {question}\n\nTool-Daten:\n{json.dumps(context, ensure_ascii=False)}",
                },
            ],
        }
        with httpx.Client(timeout=20.0) as client:
            r = client.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {settings.openai_api_key}"},
                json=payload,
            )
            r.raise_for_status()
            body = r.json()
            usage = body.get("usage", {})
            cost = (usage.get("prompt_tokens", 0) * 0.15 + usage.get("completion_tokens", 0) * 0.60) / 1_000_000
            parsed = json.loads(body["choices"][0]["message"]["content"])
            return parsed, round(cost, 6)
    except Exception as exc:
        logger.warning("OpenAI synthesis failed, falling back to local tool agent: %s", exc)
        return None, 0.0


def run_analyst_agent(db: Session, question: str) -> AgentReport:
    """Execute read-only SQL/ML tools, trace every step, and return a Pydantic-validated report."""
    started = time.perf_counter()
    trace: list[ToolTraceStep] = []

    energy_summary = _run_tool(
        1,
        "query_energy_summary",
        {"hours": 168},
        lambda: tool_query_energy_summary(db, hours=168),
        trace,
    )
    anomalies = _run_tool(
        2,
        "get_anomalies",
        {"limit": 8},
        lambda: tool_get_anomalies(db, limit=8),
        trace,
    )
    models = _run_tool(
        3,
        "compare_models",
        {},
        lambda: tool_compare_models(db),
        trace,
    )
    stock_data = _run_tool(
        4,
        "get_stock_event_impact",
        {},
        lambda: tool_get_stock_event_impact(db),
        trace,
    )

    guesses = _build_grounded_guesses(energy_summary, stock_data)
    llm_result, cost_usd = _try_openai_synthesis(
        question,
        {
            "energy_summary": energy_summary,
            "anomalies": anomalies.get("total_by_type", {}),
            "model_winner": models.get("winner"),
            "scorecards": models.get("scorecards", []),
            "stock_conclusion": stock_data.get("honest_conclusion"),
        },
    )

    if llm_result and isinstance(llm_result.get("summary"), str) and isinstance(llm_result.get("key_findings"), list):
        mode = "openai_tool_agent"
        summary = llm_result["summary"]
        key_findings = [str(x) for x in llm_result["key_findings"][:5]]
    else:
        mode = "local_tool_agent"
        avg_p = energy_summary.get("avg_price_eur_mwh")
        max_p = energy_summary.get("max_price_eur_mwh")
        avg_r = energy_summary.get("avg_renewable_share_pct")
        winner = models.get("winner", "n/a")
        cards = models.get("scorecards", [])
        top_mae = cards[0]["mae_mwh"] if cards else None
        hit_rate = stock_data.get("backtest_hit_rate_pct")
        anom_counts = anomalies.get("total_by_type", {})
        anom_text = (
            ", ".join(f"{cnt}× {etype}" for etype, cnt in anom_counts.items())
            if anom_counts
            else "keine extremen Ausreißer im Fenster"
        )

        summary = (
            f"In den letzten 7 Tagen lag der durchschnittliche Day-Ahead-Strompreis bei {avg_p} EUR/MWh "
            f"(Peak: {max_p} EUR/MWh) bei {avg_r} % Erneuerbaren-Anteil. "
            f"Im Prognose-Duell führt aktuell '{winner}' (MAE: {top_mae} MWh). "
            f"Bei den Energie-Aktien zeigt der Backtest ({hit_rate if hit_rate is not None else 'n/a'} % Trefferquote) "
            f"erwartungsgemäß deutlich mehr Marktrauschen als bei der Stromlast."
        )
        key_findings = [
            f"Stromnetz (7 Tage): Schnitt {energy_summary.get('avg_load_mwh')} MWh Last, Peak {energy_summary.get('peak_load_mwh')} MWh, Preis-Spanne {energy_summary.get('min_price_eur_mwh')} bis {max_p} EUR/MWh.",
            f"Erkannte Anomalien (gesamt): {anom_text}.",
            f"ML-Arena: '{winner}' erzielt im strikt chronologischen Test-Split einen MAE von {top_mae} MWh.",
            f"Aktien-Realitäts-Check: Über {stock_data.get('aligned_days', 0)} Handelstage bleibt der kurzfristige Strompreis-Einfluss auf Aktien schwach bis moderat.",
        ]

    latency_ms = max(1, int((time.perf_counter() - started) * 1000))
    report = AgentReport(
        question=question,
        mode=mode,
        summary=summary,
        key_findings=key_findings,
        stock_impact_guesses=guesses,
        tool_trace=trace,
        latency_ms=latency_ms,
        estimated_cost_usd=cost_usd,
        disclaimer=DISCLAIMER,
        generated_at=datetime.now(timezone.utc),
    )

    db.add(
        AgentRun(
            question=question,
            mode=mode,
            latency_ms=latency_ms,
            estimated_cost_usd=cost_usd,
            report_json=report.model_dump(mode="json"),
        )
    )
    db.commit()
    return report
