from datetime import datetime, timedelta, timezone
import logging
import math

import httpx
import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

# Geographic center of Germany (near Kassel/Frankfurt) for national wind/solar/temp proxy
OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"


def fetch_germany_weather_hourly(past_days: int = 60, allow_fallback: bool = True) -> tuple[pd.DataFrame, str]:
    """Fetch free hourly German weather (temp 2m, wind 100m hub height, solar radiation) from Open-Meteo."""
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
