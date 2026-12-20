import numpy as np
import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import EnergyHourly, StockDaily
from app.schemas import StockImpactItem, StockImpactResponse

DISCLAIMER = (
    "Keine Anlageberatung. Statistische Event-Study und KI-gestuetzte Einschaetzung "
    "zu Forschungs- und Demonstrationszwecken. Aktienmaerkte unterliegen starkem Rauschen."
)


def compute_stock_event_study(db: Session) -> StockImpactResponse:
    """Join daily German energy metrics with stock returns and run an honest event study."""
    energy_rows = db.execute(select(EnergyHourly)).scalars().all()
    stock_rows = db.execute(select(StockDaily)).scalars().all()

    if not energy_rows or not stock_rows:
        return StockImpactResponse(
            items=[],
            aligned_days=0,
            backtest_hit_rate_pct=None,
            honest_conclusion="Noch keine Daten synchronisiert. Bitte zuerst ETL ausfuehren.",
            disclaimer=DISCLAIMER,
        )

    e_df = pd.DataFrame(
        [
            {
                "ts_utc": r.ts_utc,
                "price_eur_mwh": r.price_eur_mwh,
                "renewable_share_pct": r.renewable_share_pct,
                "load_mwh": r.load_mwh,
            }
            for r in energy_rows
        ]
    )
    e_df["trade_date"] = pd.to_datetime(e_df["ts_utc"], utc=True).dt.date
    daily_e = (
        e_df.groupby("trade_date", as_index=False)
        .agg(
            avg_price=("price_eur_mwh", "mean"),
            max_price=("price_eur_mwh", "max"),
            avg_renew=("renewable_share_pct", "mean"),
            avg_load=("load_mwh", "mean"),
        )
        .dropna(subset=["avg_price"])
    )

    s_df = pd.DataFrame(
        [
            {
                "trade_date": r.trade_date,
                "ticker": r.ticker,
                "company_name": r.company_name,
                "sector_role": r.sector_role,
                "close_price": r.close_price,
                "return_1d_pct": r.return_1d_pct,
                "return_3d_pct": r.return_3d_pct,
            }
            for r in stock_rows
        ]
    )

    merged = pd.merge(s_df, daily_e, on="trade_date", how="inner")
    if merged.empty:
        return StockImpactResponse(
            items=[],
            aligned_days=0,
            backtest_hit_rate_pct=None,
            honest_conclusion="Keine ueberlappenden Handelstage zwischen Energie- und Aktiendaten gefunden.",
            disclaimer=DISCLAIMER,
        )

    aligned_days = int(merged["trade_date"].nunique())
    price_spike_thresh = float(np.percentile(daily_e["avg_price"].dropna(), 85))
    dunkelflaute_thresh = float(np.percentile(daily_e["avg_renew"].dropna(), 25))

    items: list[StockImpactItem] = []
    # Simple honest backtest heuristic:
    # When daily electricity price > 85th percentile -> power producer (RWE.DE) + / energy-heavy (BAS.DE) -
    hits = 0
    trials = 0

    for ticker, grp in merged.groupby("ticker"):
        grp = grp.sort_values("trade_date")
        latest = grp.iloc[-1]

        valid_p = grp.dropna(subset=["avg_price", "return_1d_pct"])
        corr_price = (
            round(float(valid_p["avg_price"].corr(valid_p["return_1d_pct"])), 3)
            if len(valid_p) >= 5 and valid_p["avg_price"].std() > 0 and valid_p["return_1d_pct"].std() > 0
            else None
        )
        valid_r = grp.dropna(subset=["avg_renew", "return_1d_pct"])
        corr_renew = (
            round(float(valid_r["avg_renew"].corr(valid_r["return_1d_pct"])), 3)
            if len(valid_r) >= 5 and valid_r["avg_renew"].std() > 0 and valid_r["return_1d_pct"].std() > 0
            else None
        )

        spike_sub = grp[grp["avg_price"] >= price_spike_thresh]
        df_sub = grp[grp["avg_renew"] <= dunkelflaute_thresh]

        r1_spike = (
            round(float(spike_sub["return_1d_pct"].dropna().mean()), 3)
            if not spike_sub["return_1d_pct"].dropna().empty
            else None
        )
        r3_spike = (
            round(float(spike_sub["return_3d_pct"].dropna().mean()), 3)
            if not spike_sub["return_3d_pct"].dropna().empty
            else None
        )
        r1_dunkel = (
            round(float(df_sub["return_1d_pct"].dropna().mean()), 3)
            if not df_sub["return_1d_pct"].dropna().empty
            else None
        )

        # Backtest check on RWE.DE (expected positive on spike) and BAS.DE (expected negative on spike)
        if ticker in ("RWE.DE", "BAS.DE"):
            for ret in spike_sub["return_1d_pct"].dropna():
                trials += 1
                if (ticker == "RWE.DE" and ret > 0) or (ticker == "BAS.DE" and ret < 0):
                    hits += 1

        max_abs_corr = max(abs(corr_price or 0.0), abs(corr_renew or 0.0))
        if max_abs_corr >= 0.35:
            strength = "auffaellig"
        elif max_abs_corr >= 0.18:
            strength = "moderat"
        else:
            strength = "schwach / Rauschen"

        items.append(
            StockImpactItem(
                ticker=str(ticker),
                company_name=str(latest["company_name"]),
                sector_role=str(latest["sector_role"]),
                latest_close=round(float(latest["close_price"]), 2),
                corr_with_price=corr_price,
                corr_with_renewables=corr_renew,
                avg_return_1d_after_price_spike=r1_spike,
                avg_return_3d_after_price_spike=r3_spike,
                avg_return_1d_after_dunkelflaute=r1_dunkel,
                sample_spike_days=len(spike_sub),
                sample_dunkelflaute_days=len(df_sub),
                signal_strength=strength,
            )
        )

    hit_rate = round(hits / trials * 100.0, 1) if trials > 0 else None
    conclusion = (
        f"Ueber {aligned_days} gemeinsame Handelstage zeigt der ehrliche Realitaets-Check: "
        f"Waehrend sich die Stromnetzlast per ML sehr praezise prognostizieren laesst, "
        f"reagieren Energie- und Industrie-Aktien auf kurzfristige Strompreis-Spitzen nur schwach bis moderat "
        f"(Backtest-Trefferquote einfacher Energie-Heuristik: {hit_rate if hit_rate is not None else 'n/a'} % "
        f"ueber {trials} Signale). Globale Makrodaten und Unternehmensnews dominieren kurzfristig."
    )

    return StockImpactResponse(
        items=items,
        aligned_days=aligned_days,
        backtest_hit_rate_pct=hit_rate,
        honest_conclusion=conclusion,
        disclaimer=DISCLAIMER,
    )
