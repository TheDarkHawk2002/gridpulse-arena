from datetime import datetime, timedelta, timezone
import logging
import math

import httpx
import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

SMARD_BASE = "https://www.smard.de/app/chart_data"

SMARD_FILTERS: dict[str, int] = {
    "load_mwh": 410,               # Realisierter Stromverbrauch (Netzlast)
    "official_forecast_mwh": 411,  # Echte offizielle SMARD-Verbrauchsprognose
    "solar_mwh": 4068,             # Photovoltaik
    "wind_onshore_mwh": 4067,      # Wind Onshore
    "wind_offshore_mwh": 1225,     # Wind Offshore
    "price_eur_mwh": 4169,         # Marktpreis Deutschland/Luxemburg (Day-Ahead)
}


def _fetch_filter_series(client: httpx.Client, filter_id: int, weeks: int) -> pd.Series:
    index_url = f"{SMARD_BASE}/{filter_id}/DE/index_hour.json"
    resp = client.get(index_url)
    resp.raise_for_status()
    timestamps = resp.json().get("timestamps", [])
    if not timestamps:
        return pd.Series(dtype=float)

    selected = timestamps[-weeks:]
    records: list[tuple[datetime, float]] = []
    for ts in selected:
        data_url = f"{SMARD_BASE}/{filter_id}/DE/{filter_id}_DE_hour_{ts}.json"
        r = client.get(data_url)
        if r.status_code != 200:
            continue
        for point in r.json().get("series", []):
            if len(point) == 2 and point[1] is not None:
                dt = datetime.fromtimestamp(point[0] / 1000.0, tz=timezone.utc)
                records.append((dt, float(point[1])))

    if not records:
        return pd.Series(dtype=float)
    df = pd.DataFrame(records, columns=["ts_utc", "val"]).drop_duplicates(subset=["ts_utc"])
    return df.set_index("ts_utc")["val"].sort_index()


def fetch_smard_hourly(weeks: int = 26, allow_fallback: bool = True) -> tuple[pd.DataFrame, str]:
    """Fetch real German hourly energy data from Bundesnetzagentur SMARD API."""
    try:
        with httpx.Client(timeout=15.0, headers={"User-Agent": "GridPulseArena/1.0"}) as client:
            series_map: dict[str, pd.Series] = {}
            for col, fid in SMARD_FILTERS.items():
                try:
                    series_map[col] = _fetch_filter_series(client, fid, weeks=weeks)
                except Exception as exc:
                    logger.warning("SMARD filter %s (%s) failed: %s", col, fid, exc)
                    series_map[col] = pd.Series(dtype=float)

        df = pd.DataFrame(series_map)
        df = df.dropna(subset=["load_mwh"]).sort_index()
        if len(df) < 48:
            raise ValueError(f"Too few SMARD rows fetched ({len(df)})")

        # Keep last 185 days (~6 months across seasons) max to stay snappy
        cutoff = df.index.max() - timedelta(days=185)
        df = df[df.index >= cutoff].copy()

        # If official forecast has occasional missing hours, leave NaN honestly (no fake fill)
        for col in ["solar_mwh", "wind_onshore_mwh", "wind_offshore_mwh"]:
            if col not in df.columns:
                df[col] = 0.0
            df[col] = df[col].fillna(0.0)

        renewables = df["solar_mwh"] + df["wind_onshore_mwh"] + df["wind_offshore_mwh"]
        df["renewable_share_pct"] = ((renewables / df["load_mwh"].replace(0, np.nan)) * 100.0).clip(0.0, 100.0)
        df = df.reset_index().rename(columns={"index": "ts_utc"})
        df["source"] = "smard_live"
        return df, "smard_live"
    except Exception as exc:
        logger.warning("SMARD live fetch failed (%s). Fallback=%s", exc, allow_fallback)
        if not allow_fallback:
            raise
        return generate_fallback_energy(days=45), "synthetic_fallback"


def generate_fallback_energy(days: int = 45) -> pd.DataFrame:
    """Deterministic realistic German grid fallback dataset for offline tests/CI."""
    rng = np.random.default_rng(42)
    end = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    hours = days * 24
    timestamps = [end - timedelta(hours=hours - 1 - i) for i in range(hours)]

    rows = []
    for i, ts in enumerate(timestamps):
        hour = ts.hour
        is_weekend = ts.weekday() >= 5
        base_load = 48000.0 if is_weekend else 60000.0
        diurnal = 9500.0 * math.sin((hour - 6) * math.pi / 12.0)
        seasonal = 2500.0 * math.cos(2 * math.pi * i / (24 * 30))
        noise = float(rng.normal(0, 1100))
        load = max(32000.0, base_load + diurnal + seasonal + noise)

        # Official forecast has realistic ~2.8% error
        official_forecast = load + float(rng.normal(0, 1550))

        # Solar peaks midday; wind varies in multi-day weather regimes (including a Dunkelflaute)
        solar = max(0.0, 11000.0 * math.sin((hour - 6) * math.pi / 12.0)) if 6 <= hour <= 18 else 0.0
        wind_wave = 0.5 + 0.45 * math.sin(2 * math.pi * i / (24 * 6.5))
        # Inject a 2-day Dunkelflaute around day 30
        if 29 * 24 <= i <= 31 * 24:
            wind_wave = 0.08
            solar *= 0.25
        wind_onshore = max(800.0, 22000.0 * wind_wave + float(rng.normal(0, 900)))
        wind_offshore = max(300.0, 5500.0 * wind_wave + float(rng.normal(0, 300)))

        renew_pct = min(100.0, max(0.0, (solar + wind_onshore + wind_offshore) / load * 100.0))
        # Merit-order price model: low renewables -> high price; very high renewables -> negative price
        price = 118.0 - 1.15 * renew_pct + 0.0014 * (load - 50000.0) + float(rng.normal(0, 9.5))
        if 29 * 24 <= i <= 31 * 24 and 17 <= hour <= 20:
            price += 135.0  # Price spike during Dunkelflaute evening peak
        if renew_pct > 78 and 11 <= hour <= 14:
            price = -12.5 + float(rng.normal(0, 4.0))

        rows.append(
            {
                "ts_utc": ts,
                "load_mwh": round(load, 2),
                "official_forecast_mwh": round(official_forecast, 2),
                "solar_mwh": round(solar, 2),
                "wind_onshore_mwh": round(wind_onshore, 2),
                "wind_offshore_mwh": round(wind_offshore, 2),
                "renewable_share_pct": round(renew_pct, 2),
                "price_eur_mwh": round(price, 2),
                "source": "synthetic_fallback",
            }
        )
    return pd.DataFrame(rows)
