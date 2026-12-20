from datetime import timezone

import numpy as np
import pandas as pd
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models import AnomalyEvent, EnergyHourly


def detect_and_store_anomalies(db: Session) -> int:
    """Detect Dunkelflaute, price spikes, and negative electricity prices."""
    rows = db.execute(select(EnergyHourly).order_by(EnergyHourly.ts_utc.asc())).scalars().all()
    if len(rows) < 24:
        return 0

    df = pd.DataFrame(
        [
            {
                "ts_utc": r.ts_utc,
                "load_mwh": r.load_mwh,
                "renewable_share_pct": r.renewable_share_pct,
                "price_eur_mwh": r.price_eur_mwh,
            }
            for r in rows
        ]
    )

    median_load = float(df["load_mwh"].dropna().median()) if not df["load_mwh"].dropna().empty else 50000.0
    prices = df["price_eur_mwh"].dropna()
    price_p95 = max(120.0, float(np.percentile(prices, 95))) if len(prices) >= 24 else 150.0

    events: list[AnomalyEvent] = []
    seen: set[tuple] = set()

    for rec in df.to_dict(orient="records"):
        ts = rec["ts_utc"]
        if isinstance(ts, pd.Timestamp):
            ts = ts.to_pydatetime()
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)

        price = rec.get("price_eur_mwh")
        renew = rec.get("renewable_share_pct")
        load = rec.get("load_mwh")

        if price is not None and not pd.isna(price):
            if float(price) >= price_p95:
                key = (ts, "Preisspitze")
                if key not in seen:
                    seen.add(key)
                    sev = "hoch" if float(price) >= price_p95 * 1.25 else "mittel"
                    events.append(
                        AnomalyEvent(
                            ts_utc=ts,
                            event_type="Preisspitze",
                            severity=sev,
                            metric_value=round(float(price), 2),
                            threshold_value=round(price_p95, 2),
                            description=(
                                f"Day-Ahead-Strompreis erreichte {float(price):.1f} EUR/MWh "
                                f"(Schwelle: {price_p95:.1f} EUR/MWh)."
                            ),
                        )
                    )
            elif float(price) < 0.0:
                key = (ts, "Negativpreis")
                if key not in seen:
                    seen.add(key)
                    events.append(
                        AnomalyEvent(
                            ts_utc=ts,
                            event_type="Negativpreis",
                            severity="mittel",
                            metric_value=round(float(price), 2),
                            threshold_value=0.0,
                            description=(
                                f"Negativer Strompreis ({float(price):.1f} EUR/MWh) durch sehr hohes "
                                f"Erneuerbaren-Angebot ({(renew or 0):.0f} %)."
                            ),
                        )
                    )

        if (
            renew is not None
            and not pd.isna(renew)
            and load is not None
            and not pd.isna(load)
            and float(renew) < 20.0
            and float(load) >= median_load
        ):
            key = (ts, "Dunkelflaute")
            if key not in seen:
                seen.add(key)
                sev = "hoch" if float(renew) < 12.0 else "mittel"
                events.append(
                    AnomalyEvent(
                        ts_utc=ts,
                        event_type="Dunkelflaute",
                        severity=sev,
                        metric_value=round(float(renew), 2),
                        threshold_value=20.0,
                        description=(
                            f"Dunkelflaute: nur {float(renew):.1f} % Wind/Solar bei ueberdurchschnittlicher "
                            f"Netzlast ({float(load):.0f} MWh)."
                        ),
                    )
                )

    # Keep the most recent 250 anomalies so the DB stays fast and focused
    events.sort(key=lambda e: e.ts_utc, reverse=True)
    events = events[:250]

    db.execute(delete(AnomalyEvent))
    for ev in events:
        db.add(ev)
    db.commit()
    return len(events)
