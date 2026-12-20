from datetime import date, datetime, timedelta, timezone
import logging
import math
import os
import time

import httpx
import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

# Geographic center of Germany (near Kassel/Frankfurt) for national wind/solar/temp proxy
OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"
# TRUE Day-Ahead (D-1) Archived Weather Forecasts (24-48h lead time, zero hindsight advantage vs SMARD 411!)
OPEN_METEO_PREV_RUNS_URL = "https://previous-runs-api.open-meteo.com/v1/forecast"

# 4 major German load/generation hubs: NRW/Essen (35%), Hamburg/Nord (20%), Munich/South (25%), Berlin/East (20%)
GERMAN_REGIONS = [
    ("Essen_NRW", 51.45, 7.01, 0.35),
    ("Hamburg_Nord", 53.55, 9.99, 0.20),
    ("Munich_Sued", 48.14, 11.58, 0.25),
    ("Berlin_Ost", 52.52, 13.40, 0.20),
]

_FOUR_REG_CACHE: dict[tuple[int, int], tuple[float, pd.DataFrame, str]] = {}
_CACHE_TTL_SECONDS = 1800.0


def fetch_germany_weather_hourly(past_days: int = 60, allow_fallback: bool = True) -> tuple[pd.DataFrame, str]:
    """Fetch free hourly German weather (temp 2m, wind 100m hub height, solar radiation) from Open-Meteo."""
    if os.getenv("TESTING") == "1":
        return generate_fallback_weather(days=past_days), "synthetic_fallback"
    try:
        params = {
            "latitude": 51.16,
            "longitude": 10.45,
            "hourly": "temperature_2m,wind_speed_100m,shortwave_radiation",
            "past_days": past_days,
            "forecast_days": 2,
            "timezone": "UTC",
        }
        with httpx.Client(timeout=12.0, headers={"User-Agent": "GridPulseArena/1.0"}) as client:
            r = client.get(OPEN_METEO_URL, params=params)
            r.raise_for_status()
            hourly = r.json().get("hourly", {})

        times = hourly.get("time", [])
        if len(times) < 48:
            raise ValueError("Too few weather rows from Open-Meteo")

        df = pd.DataFrame(
            {
                "ts_utc": pd.to_datetime(times, utc=True),
                "temp_c": pd.to_numeric(hourly.get("temperature_2m"), errors="coerce"),
                "wind_100m_kmh": pd.to_numeric(hourly.get("wind_speed_100m"), errors="coerce"),
                "solar_rad_wm2": pd.to_numeric(hourly.get("shortwave_radiation"), errors="coerce"),
            }
        ).dropna(subset=["ts_utc"])
        return df, "open_meteo_live"
    except Exception as exc:
        logger.warning("Open-Meteo fetch failed (%s). Fallback=%s", exc, allow_fallback)
        if not allow_fallback:
            raise
        return generate_fallback_weather(days=past_days), "synthetic_fallback"


def _aggregate_4reg_locations(locations: list[dict], key_map: list[tuple[str, str]]) -> pd.DataFrame:
    weights = [r[3] for r in GERMAN_REGIONS]
    times = pd.to_datetime(locations[0].get("hourly", {}).get("time", []), utc=True)
    df = pd.DataFrame({"ts_utc": times})
    for api_key, col_name in key_map:
        weighted = np.zeros(len(times), dtype=float)
        for w, loc in zip(weights, locations):
            vals = pd.to_numeric(loc.get("hourly", {}).get(api_key), errors="coerce")
            vals_arr = np.nan_to_num(np.asarray(vals, dtype=float), nan=0.0)
            weighted += w * vals_arr
        df[col_name] = np.round(weighted, 2)
    df["fc_hdd"] = np.round(np.maximum(0.0, 18.0 - df["fc_temp_c"].values), 2)
    return df.dropna(subset=["ts_utc"]).sort_values("ts_utc").reset_index(drop=True)


def fetch_germany_4region_weather_forecast(
    past_days: int = 190,
    forecast_days: int = 2,
    allow_fallback: bool = True,
) -> tuple[pd.DataFrame, str]:
    """Fetch population-weighted 4-region STRICT D-1 archived forecasts (`previous_day1`) + live +48h forecast."""
    if os.getenv("TESTING") == "1":
        return generate_fallback_4region_forecast(days=min(past_days, 65)), "synthetic_fallback"

    key = (past_days, forecast_days)
    now_mono = time.monotonic()
    if key in _FOUR_REG_CACHE:
        cached_at, cached_df, cached_src = _FOUR_REG_CACHE[key]
        if (now_mono - cached_at) < _CACHE_TTL_SECONDS:
            return cached_df.copy(), cached_src

    try:
        lats = ",".join(str(r[1]) for r in GERMAN_REGIONS)
        lons = ",".join(str(r[2]) for r in GERMAN_REGIONS)
        today = date.today()
        start_d = (today - timedelta(days=past_days)).isoformat()
        end_d = today.isoformat()

        with httpx.Client(timeout=25.0, headers={"User-Agent": "GridPulseArena/1.0"}) as client:
            # 1. Historical STRICT D-1 archived weather forecasts (24-48h lead time, matches SMARD 411)
            r_hist = client.get(
                OPEN_METEO_PREV_RUNS_URL,
                params={
                    "latitude": lats,
                    "longitude": lons,
                    "hourly": (
                        "temperature_2m_previous_day1,"
                        "wind_speed_100m_previous_day1,"
                        "shortwave_radiation_previous_day1,"
                        "cloud_cover_previous_day1"
                    ),
                    "start_date": start_d,
                    "end_date": end_d,
                    "timezone": "UTC",
                },
            )
            r_hist.raise_for_status()
            hist_locs = r_hist.json()
            hist_df = _aggregate_4reg_locations(
                hist_locs if isinstance(hist_locs, list) else [hist_locs],
                [
                    ("temperature_2m_previous_day1", "fc_temp_c"),
                    ("wind_speed_100m_previous_day1", "fc_wind_100m"),
                    ("shortwave_radiation_previous_day1", "fc_solar_rad"),
                    ("cloud_cover_previous_day1", "fc_cloud_pct"),
                ],
            )

            # 2. Live upcoming +48h forecast for real future +24h predictions
            r_fut = client.get(
                OPEN_METEO_URL,
                params={
                    "latitude": lats,
                    "longitude": lons,
                    "hourly": "temperature_2m,wind_speed_100m,shortwave_radiation,cloud_cover",
                    "past_days": 1,
                    "forecast_days": forecast_days,
                    "timezone": "UTC",
                },
            )
            r_fut.raise_for_status()
            fut_locs = r_fut.json()
            fut_df = _aggregate_4reg_locations(
                fut_locs if isinstance(fut_locs, list) else [fut_locs],
                [
                    ("temperature_2m", "fc_temp_c"),
                    ("wind_speed_100m", "fc_wind_100m"),
                    ("shortwave_radiation", "fc_solar_rad"),
                    ("cloud_cover", "fc_cloud_pct"),
                ],
            )

        # Keep strict D-1 archive for all past hours, append live forecast strictly for future timestamps
        max_hist_ts = hist_df["ts_utc"].max()
        future_only = fut_df[fut_df["ts_utc"] > max_hist_ts]
        df = pd.concat([hist_df, future_only], ignore_index=True).drop_duplicates(subset=["ts_utc"]).sort_values("ts_utc")
        df = df.reset_index(drop=True)
        _FOUR_REG_CACHE[key] = (now_mono, df.copy(), "open_meteo_4reg_d1_strict")
        return df, "open_meteo_4reg_d1_strict"
    except Exception as exc:
        logger.warning("Open-Meteo 4-region D-1 forecast failed (%s). Fallback=%s", exc, allow_fallback)
        if not allow_fallback:
            raise
        return generate_fallback_4region_forecast(days=min(past_days, 65)), "synthetic_fallback"


def generate_fallback_weather(days: int = 45) -> pd.DataFrame:
    rng = np.random.default_rng(123)
    end = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0) + timedelta(hours=24)
    total_h = (days + 1) * 24
    ts_list = [end - timedelta(hours=total_h - 1 - i) for i in range(total_h)]
    rows = []
    for i, ts in enumerate(ts_list):
        h = ts.hour
        temp = 5.0 + 4.0 * math.sin((h - 8) * math.pi / 12.0) + float(rng.normal(0, 1.2))
        wind = max(2.0, 22.0 + 14.0 * math.sin(2 * math.pi * i / (24 * 6.0)) + float(rng.normal(0, 3.0)))
        solar = max(0.0, 280.0 * math.sin((h - 7) * math.pi / 10.0)) if 7 <= h <= 17 else 0.0
        rows.append(
            {
                "ts_utc": ts,
                "temp_c": round(temp, 2),
                "wind_100m_kmh": round(wind, 2),
                "solar_rad_wm2": round(solar, 2),
            }
        )
    return pd.DataFrame(rows)


def generate_fallback_4region_forecast(days: int = 65) -> pd.DataFrame:
    base = generate_fallback_weather(days=days)
    return pd.DataFrame(
        {
            "ts_utc": pd.to_datetime(base["ts_utc"], utc=True),
            "fc_temp_c": base["temp_c"],
            "fc_hdd": np.round(np.maximum(0.0, 18.0 - base["temp_c"].values), 2),
            "fc_wind_100m": base["wind_100m_kmh"],
            "fc_solar_rad": base["solar_rad_wm2"],
            "fc_cloud_pct": 65.0,
        }
    )
