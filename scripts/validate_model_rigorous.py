"""Rigorous 12-Month Rolling Walk-Forward Validation Suite for GridPulse Arena.

Addresses every honest scientific critique of short single-split evaluations:
1. Full 12-month German SMARD archive (~8,700 hours across all 4 seasons + holidays + DST)
2. Strict Day-Ahead (D-1) weather forecasts via Open-Meteo Previous Runs API (`previous_day1`)
3. Expanding Walk-Forward monthly retraining (zero look-ahead, zero holdout selection bias)
4. Diebold-Mariano statistical significance test (Newey-West HAC variance, lag=24)
5. Regime & Tail Stress-Slices (Workdays, Weekends, Holidays/Bridge days, Top-10% Peaks,
   Dunkelflaute, Sharp Temp Drops, plus P95 & P99 Tail Errors)
6. Split-Conformal 90% Prediction Interval Empirical Coverage & Width test
"""

from __future__ import annotations

from datetime import date, timedelta
import math
from pathlib import Path
import sys

import httpx
import numpy as np
import pandas as pd
from scipy.stats import norm

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.etl.smard_client import SMARD_FILTERS, _fetch_filter_series  # noqa: E402
from app.etl.weather_client import GERMAN_REGIONS  # noqa: E402
from app.ml.forecasting import (  # noqa: E402
    FEATURE_COLS,
    _seasonal_baseline,
    build_time_series_features,
    compute_metrics,
)
from app.ml.holidays import is_german_holiday  # noqa: E402
from app.ml.pytorch_model import PyTorchResidualForecaster  # noqa: E402


def fetch_12m_smard(weeks: int = 54) -> pd.DataFrame:
    print(f"[1/4] Fetching {weeks} weeks (~12 months) of live SMARD data...")
    with httpx.Client(timeout=20.0, headers={"User-Agent": "GridPulseArena/1.0"}) as client:
        smap = {col: _fetch_filter_series(client, fid, weeks=weeks) for col, fid in SMARD_FILTERS.items()}
    df = pd.DataFrame(smap).dropna(subset=["load_mwh"]).sort_index()
    for col in ["solar_mwh", "wind_onshore_mwh", "wind_offshore_mwh"]:
        df[col] = df[col].fillna(0.0)
    renew = df["solar_mwh"] + df["wind_onshore_mwh"] + df["wind_offshore_mwh"]
    df["renewable_share_pct"] = (renew / df["load_mwh"].clip(lower=1.0) * 100.0).clip(0.0, 100.0)
    df = df.reset_index().rename(columns={"index": "ts_utc"})
    if "ts_utc" not in df.columns:
        df = df.rename(columns={df.columns[0]: "ts_utc"})
    print(f"      Loaded {len(df)} SMARD hours ({df['ts_utc'].min()} .. {df['ts_utc'].max()})")
    return df


def fetch_12m_strict_d1_weather(start_d: date, end_d: date) -> pd.DataFrame:
    print(f"[2/4] Fetching 4-region STRICT D-1 weather forecasts (previous_day1: {start_d} .. {end_d})...")
    lats = ",".join(str(r[1]) for r in GERMAN_REGIONS)
    lons = ",".join(str(r[2]) for r in GERMAN_REGIONS)
    weights = [r[3] for r in GERMAN_REGIONS]
    r = httpx.get(
        "https://previous-runs-api.open-meteo.com/v1/forecast",
        params={
            "latitude": lats,
            "longitude": lons,
            "hourly": (
                "temperature_2m_previous_day1,"
                "wind_speed_100m_previous_day1,"
                "shortwave_radiation_previous_day1,"
                "cloud_cover_previous_day1"
            ),
            "start_date": start_d.isoformat(),
            "end_date": end_d.isoformat(),
            "timezone": "UTC",
        },
        timeout=35.0,
    )
    r.raise_for_status()
    locs = r.json()
    times = pd.to_datetime(locs[0]["hourly"]["time"], utc=True)
    w_df = pd.DataFrame({"ts_utc": times})
    for api_key, col in [
        ("temperature_2m_previous_day1", "fc_temp_c"),
        ("wind_speed_100m_previous_day1", "fc_wind_100m"),
        ("shortwave_radiation_previous_day1", "fc_solar_rad"),
        ("cloud_cover_previous_day1", "fc_cloud_pct"),
    ]:
        weighted = np.zeros(len(times), dtype=float)
        for w, loc in zip(weights, locs):
            arr = pd.to_numeric(loc["hourly"][api_key], errors="coerce")
            weighted += w * np.nan_to_num(np.asarray(arr, dtype=float), nan=0.0)
        w_df[col] = np.round(weighted, 2)
    w_df["fc_hdd"] = np.round(np.maximum(0.0, 18.0 - w_df["fc_temp_c"].values), 2)
    print(f"      Loaded {len(w_df)} strict D-1 weather forecast hours.")
    return w_df


def diebold_mariano_test(e_model: np.ndarray, e_bench: np.ndarray, h: int = 24) -> tuple[float, float]:
    """Two-sided Diebold-Mariano test on absolute error difference d_t = |e_model| - |e_bench|.
    Negative DM stat => model has lower MAE than benchmark. Uses Newey-West HAC variance with lag h.
    """
    d = np.abs(e_model) - np.abs(e_bench)
    n = len(d)
    d_bar = float(np.mean(d))
    dc = d - d_bar
    gamma0 = float(np.dot(dc, dc) / n)
    var = gamma0
    for k in range(1, min(h, n - 1) + 1):
        w = 1.0 - k / (h + 1.0)  # Bartlett kernel
        gam_k = float(np.dot(dc[k:], dc[:-k]) / n)
        var += 2.0 * w * gam_k
    se = math.sqrt(max(var / n, 1e-12))
    dm_stat = d_bar / se
    p_val = float(2.0 * (1.0 - norm.cdf(abs(dm_stat))))
    return dm_stat, p_val


def run_suite() -> None:
    raw_smard = fetch_12m_smard(weeks=54)
    start_d = pd.to_datetime(raw_smard["ts_utc"].min(), utc=True).date() - timedelta(days=2)
    end_d = pd.to_datetime(raw_smard["ts_utc"].max(), utc=True).date() + timedelta(days=1)
    d1_weather = fetch_12m_strict_d1_weather(start_d, end_d)

    feat_df = build_time_series_features(raw_smard, weather_fc_df=d1_weather)
    feat_df["ts_utc"] = pd.to_datetime(feat_df["ts_utc"], utc=True)
    feat_df["berlin"] = feat_df["ts_utc"].dt.tz_convert("Europe/Berlin")
    feat_df["month"] = feat_df["berlin"].dt.strftime("%Y-%m")
    feat_df["temp_delta_24h"] = (feat_df["fc_temp_c"] - feat_df["fc_temp_c"].shift(24)).abs().fillna(0.0)
    feat_df["is_bridge_or_holiday"] = feat_df["berlin"].dt.date.map(
        lambda d: is_german_holiday(d) or is_german_holiday(d - timedelta(days=1)) or is_german_holiday(d + timedelta(days=1))
    )

    months = sorted(feat_df["month"].unique())
    # Warm-up on first 2 calendar months, then expanding monthly walk-forward across remaining ~10-11 months
    eval_months = months[2:]
    print(f"[3/4] Running Expanding Monthly Walk-Forward across {len(eval_months)} months ({eval_months[0]} .. {eval_months[-1]})...")

    oos_records = []
    for m in eval_months:
        tr = feat_df[feat_df["month"] < m]
        te = feat_df[feat_df["month"] == m].copy()
        if len(tr) < 500 or len(te) < 48:
            continue

        # Conformal calibration split: last 15% of train window computes empirical 90% error quantile
        cal_n = max(168, int(len(tr) * 0.15))
        tr_sub, cal_sub = tr.iloc[:-cal_n], tr.iloc[-cal_n:]

        # Fit calibration model for honest split-conformal 90% interval width
        cal_model = PyTorchResidualForecaster(
            epochs=140, lr=0.006, d_model=96, num_blocks=2, dropout=0.12, n_seeds=3, prefer_gpu=False
        ).fit(tr_sub[FEATURE_COLS].values, tr_sub["load_mwh"].values, _seasonal_baseline(tr_sub))
        cal_pred, cal_std = cal_model.predict_with_std(cal_sub[FEATURE_COLS].values, _seasonal_baseline(cal_sub))
        # Normalized conformal score with finite-sample + non-exchangeable time-series safety level
        cal_scores = np.abs(cal_sub["load_mwh"].values - cal_pred) / np.maximum(cal_std, 400.0)
        n_c = len(cal_scores)
        q_lvl = min(0.99, math.ceil((n_c + 1) * 0.915) / n_c)
        q90_mult = float(np.quantile(cal_scores, q_lvl))

        # Fit full expanding-window production model on all tr (< month m)
        full_model = PyTorchResidualForecaster(
            epochs=160, lr=0.006, d_model=96, num_blocks=2, dropout=0.12, n_seeds=3, prefer_gpu=False
        ).fit(tr[FEATURE_COLS].values, tr["load_mwh"].values, _seasonal_baseline(tr))
        pred, std = full_model.predict_with_std(te[FEATURE_COLS].values, _seasonal_baseline(te))
        half_width = q90_mult * np.maximum(std, 400.0)

        te["pred_resnet"] = pred
        te["low_90"] = pred - half_width
        te["high_90"] = pred + half_width
        oos_records.append(te)
        o_sub = te.dropna(subset=["official_forecast_mwh"])
        r_mae, _, r_mape, _ = compute_metrics(o_sub["load_mwh"].values, o_sub["pred_resnet"].values)
        s_mae, _, s_mape, _ = compute_metrics(o_sub["load_mwh"].values, o_sub["official_forecast_mwh"].values)
        print(f"      Month {m} (n={len(o_sub):3d}h): ResNet={r_mape:5.2f}% ({r_mae/1000:.2f} GW) | SMARD={s_mape:5.2f}% ({s_mae/1000:.2f} GW)")

    oos = pd.concat(oos_records, ignore_index=True)
    valid = oos.dropna(subset=["official_forecast_mwh", "load_mwh", "pred_resnet"]).copy()

    y = valid["load_mwh"].values
    p_res = valid["pred_resnet"].values
    p_smard = valid["official_forecast_mwh"].values
    e_res = y - p_res
    e_smard = y - p_smard

    r_mae, r_rmse, r_mape, r_r2 = compute_metrics(y, p_res)
    s_mae, s_rmse, s_mape, s_r2 = compute_metrics(y, p_smard)
    dm_stat, p_val = diebold_mariano_test(e_res, e_smard, h=24)

    # 90% Interval Coverage & Width
    in_band = (y >= valid["low_90"].values) & (y <= valid["high_90"].values)
    cov_pct = float(np.mean(in_band) * 100.0)
    mean_width_gw = float(np.mean(valid["high_90"].values - valid["low_90"].values) / 1000.0)

    print("\n" + "=" * 78)
    print(f"[4/4] RIGOROUS 12-MONTH OOS SUMMARY (n = {len(valid)} strictly OOS hours, D-1 weather)")
    print("=" * 78)
    print(f"Official SMARD (411)         : MAPE={s_mape:.2f}% | MAE={s_mae/1000:.2f} GW | RMSE={s_rmse/1000:.2f} GW | R2={s_r2:.3f}")
    print(f"Current ResNet (D-1 Weather) : MAPE={r_mape:.2f}% | MAE={r_mae/1000:.2f} GW | RMSE={r_rmse/1000:.2f} GW | R2={r_r2:.3f}")
    print(f"Tail P95 Abs Error           : ResNet={np.percentile(np.abs(e_res),95)/1000:.2f} GW | SMARD={np.percentile(np.abs(e_smard),95)/1000:.2f} GW")
    print(f"Tail P99 Abs Error           : ResNet={np.percentile(np.abs(e_res),99)/1000:.2f} GW | SMARD={np.percentile(np.abs(e_smard),99)/1000:.2f} GW")
    print(f"Diebold-Mariano (MAE, h=24)  : DM={dm_stat:+.3f}, p={p_val:.4f} ({'ResNet sig. better' if (dm_stat < 0 and p_val < 0.05) else ('SMARD sig. better' if (dm_stat > 0 and p_val < 0.05) else 'Not statistically significant')})")
    print(f"Split-Conformal 90% Band     : Empirical Coverage={cov_pct:.1f}% (Target 90.0%) | Avg Width={mean_width_gw:.2f} GW")

    print("\n--- REGIME & STRESS SLICES (MAE in GW / MAPE %) ---")
    peak_thresh = float(np.percentile(y, 90))
    slices = [
        ("Werktag (Normal)", (~valid["is_bridge_or_holiday"]) & (valid["is_weekend"] == 0)),
        ("Wochenende (Sa/So)", valid["is_weekend"] == 1),
        ("Feiertage & Brückentage", valid["is_bridge_or_holiday"]),
        ("Top-10% Peak-Last", valid["load_mwh"] >= peak_thresh),
        ("Dunkelflaute (<20% Grün)", valid["renewable_share_pct"] < 20.0),
        ("Temp-Sprung (|dT|>5°C)", valid["temp_delta_24h"] > 5.0),
    ]
    print(f"{'Regime':26s} | {'n':>5s} | {'ResNet MAE/MAPE':>16s} | {'SMARD MAE/MAPE':>16s} | {'Delta MAE':>10s}")
    print("-" * 82)
    for label, mask in slices:
        sub = valid[mask]
        if len(sub) < 10:
            continue
        rm, _, rmp, _ = compute_metrics(sub["load_mwh"].values, sub["pred_resnet"].values)
        sm, _, smp, _ = compute_metrics(sub["load_mwh"].values, sub["official_forecast_mwh"].values)
        delta_pct = (sm - rm) / sm * 100.0 if sm > 0 else 0.0
        print(f"{label:26s} | {len(sub):5d} | {rm/1000:5.2f} GW ({rmp:5.2f}%) | {sm/1000:5.2f} GW ({smp:5.2f}%) | {delta_pct:+8.1f}%")


if __name__ == "__main__":
    run_suite()
