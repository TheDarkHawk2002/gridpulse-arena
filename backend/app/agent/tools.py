from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.ml.forecasting import compute_scorecards_from_db
from app.ml.stock_impact import compute_stock_event_study
from app.models import AnomalyEvent, EnergyHourly


def tool_query_energy_summary(db: Session, hours: int = 168) -> dict:
    """Read-only SQL summary over the latest N hours of German grid data."""
    rows = (
        db.execute(select(EnergyHourly).order_by(EnergyHourly.ts_utc.desc()).limit(hours))
        .scalars()
        .all()
    )
    if not rows:
        return {"rows": 0, "message": "Keine Energiedaten in der Datenbank."}

    loads = [r.load_mwh for r in rows if r.load_mwh is not None]
    prices = [r.price_eur_mwh for r in rows if r.price_eur_mwh is not None]
    renews = [r.renewable_share_pct for r in rows if r.renewable_share_pct is not None]

    return {
        "hours_analyzed": len(rows),
        "period_start_utc": rows[-1].ts_utc.isoformat(),
        "period_end_utc": rows[0].ts_utc.isoformat(),
        "avg_load_mwh": round(sum(loads) / len(loads), 1) if loads else None,
        "peak_load_mwh": round(max(loads), 1) if loads else None,
        "avg_price_eur_mwh": round(sum(prices) / len(prices), 2) if prices else None,
        "max_price_eur_mwh": round(max(prices), 2) if prices else None,
        "min_price_eur_mwh": round(min(prices), 2) if prices else None,
        "avg_renewable_share_pct": round(sum(renews) / len(renews), 1) if renews else None,
    }


def tool_get_anomalies(db: Session, limit: int = 10) -> dict:
    """Read-only fetch of recent grid anomalies (Dunkelflaute, Preisspitze, Negativpreis)."""
    rows = (
        db.execute(select(AnomalyEvent).order_by(AnomalyEvent.ts_utc.desc()).limit(limit))
        .scalars()
        .all()
    )
    counts = dict(
        db.execute(select(AnomalyEvent.event_type, func.count(AnomalyEvent.id)).group_by(AnomalyEvent.event_type)).all()
    )
    return {
        "total_by_type": counts,
        "recent": [
            {
                "ts_utc": r.ts_utc.isoformat(),
                "event_type": r.event_type,
                "severity": r.severity,
                "metric_value": r.metric_value,
                "description": r.description,
            }
            for r in rows
        ],
    }


def tool_compare_models(db: Session) -> dict:
    """Read-only fetch of chronological test-window model scorecards."""
    cards = compute_scorecards_from_db(db)
    return {
        "winner": cards[0].label if cards else "n/a",
        "scorecards": [c.model_dump() for c in cards],
    }


def tool_get_stock_event_impact(db: Session) -> dict:
    """Read-only fetch of the energy-to-stock statistical event study."""
    study = compute_stock_event_study(db)
    return study.model_dump()
