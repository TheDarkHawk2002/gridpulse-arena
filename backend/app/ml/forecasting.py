from datetime import timedelta, timezone
import math
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from scipy.stats import norm
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.cache import BoundedLRUCache
from app.etl.weather_client import fetch_germany_4region_weather_forecast
from app.ml.holidays import is_german_bridge_day, is_german_holiday
from app.ml.pytorch_model import PyTorchResidualForecaster
from app.models import EnergyHourly, ModelPrediction
from app.schemas import FutureForecastPoint, KeyPredictions, ModelScorecard

BERLIN_TZ = ZoneInfo("Europe/Berlin")

WEATHER_FORECAST_COLS = [
    "fc_temp_c",
    "fc_hdd",
    "fc_wind_100m",
    "fc_solar_rad",
    "fc_cloud_pct",
]

FEATURE_COLS = [
    "hour_sin",
    "hour_cos",
    "dow_sin",
    "dow_cos",
    "how_sin",
    "how_cos",
    "is_weekend",
    "is_holiday",
    "is_bridge_day",
    "lag24_is_holiday",
    "lag168_is_holiday",
    "is_monday",
    "is_sunday",
    "lag_24h",
    "lag_48h",
    "lag_72h",
    "lag_168h",
    "last_sunday_load",
    "rolling_mean_24h",
    "rolling_std_24h",
    "ewm_24h",
    "trend_24h_vs_48h",
    "lag_renew_24h",
    "lag_price_24h",
    *WEATHER_FORECAST_COLS,
]


_FORECAST_CACHE: BoundedLRUCache[tuple, tuple[list[FutureForecastPoint], KeyPredictions | None]] = BoundedLRUCache(
    maxsize=16
)


def _diebold_mariano_pvalue(e_model: np.ndarray, e_bench: np.ndarray, h: int = 24) -> float | None:
    """Two-sided Diebold-Mariano p-value on |e_model| - |e_bench| with Newey-West HAC variance."""
    if len(e_model) < 48 or len(e_model) != len(e_bench):
        return None
    d = np.abs(e_model) - np.abs(e_bench)
    n = len(d)
    d_bar = float(np.mean(d))
    dc = d - d_bar
    var = float(np.dot(dc, dc) / n)
    for k in range(1, min(h, n - 1) + 1):
        w = 1.0 - k / (h + 1.0)
        var += 2.0 * w * float(np.dot(dc[k:], dc[:-k]) / n)
    se = math.sqrt(max(var / n, 1e-12))
    dm_stat = d_bar / se
    return round(float(2.0 * (1.0 - norm.cdf(abs(dm_stat)))), 4)


def _seasonal_baseline(df: pd.DataFrame) -> np.ndarray:
    """Holiday- and bridge-day-aware domain baseline (fixes holiday + post-holiday lag contamination!)."""
    l168 = df["lag_168h"].values.astype(float)
    l24 = df["lag_24h"].values.astype(float)
    lsun = df["last_sunday_load"].values.astype(float)
    is_hol = df["is_holiday"].values > 0.5
    is_bridge = df["is_bridge_day"].values > 0.5
    l24_hol = df["lag24_is_holiday"].values > 0.5
    l168_hol = df["lag168_is_holiday"].values > 0.5

    # Default normal day blend
    base = 0.55 * l168 + 0.45 * l24

    # Normal workday right after a holiday: yesterday was holiday (~-20 GW), rely on last week instead
    post_hol_workday = (~is_hol) & (~is_bridge) & l24_hol & (~l168_hol)
    base = np.where(post_hol_workday, l168, base)

    # Normal workday exactly 7 days after a holiday: last week was holiday, rely on yesterday instead
    week_after_hol = (~is_hol) & (~is_bridge) & l168_hol & (~l24_hol)
    base = np.where(week_after_hol, l24, base)

    # Public holidays behave like German Sundays -> anchor directly to last Sunday's same local hour!
    base = np.where(is_hol, 0.85 * lsun + 0.15 * l168, base)

    # Bridge days (Brückentage / Dec 27-30) sit halfway between normal weekday and Sunday
    base = np.where(is_bridge, 0.50 * lsun + 0.50 * l168, base)

    return base.astype(float)


def build_time_series_features(
    df: pd.DataFrame,
    weather_fc_df: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Build 31 strictly causal, DST-safe (Europe/Berlin), holiday-aware & D-1 weather forecast features."""
    data = df.sort_values("ts_utc").copy()
    ts = pd.to_datetime(data["ts_utc"], utc=True)
    data["ts_utc"] = ts
    berlin = ts.dt.tz_convert("Europe/Berlin")

    # DST-safe local German wall-clock time (prevents 1-hour March/October shift!)
    hour = berlin.dt.hour
    dow = berlin.dt.dayofweek
    how = dow * 24 + hour
    b_dates = berlin.dt.date

    data["hour_sin"] = np.sin(2 * math.pi * hour / 24.0)
    data["hour_cos"] = np.cos(2 * math.pi * hour / 24.0)
    data["dow_sin"] = np.sin(2 * math.pi * dow / 7.0)
    data["dow_cos"] = np.cos(2 * math.pi * dow / 7.0)
    data["how_sin"] = np.sin(2 * math.pi * how / 168.0)
    data["how_cos"] = np.cos(2 * math.pi * how / 168.0)
    data["is_weekend"] = (dow >= 5).astype(float)
    data["is_holiday"] = b_dates.map(is_german_holiday).astype(float)
    data["is_bridge_day"] = b_dates.map(is_german_bridge_day).astype(float)
    data["lag24_is_holiday"] = data["is_holiday"].shift(24).fillna(0.0)
    data["lag168_is_holiday"] = data["is_holiday"].shift(168).fillna(0.0)
    data["is_monday"] = (dow == 0).astype(float)
    data["is_sunday"] = (dow == 6).astype(float)

    load = data["load_mwh"].astype(float)
    data["lag_24h"] = load.shift(24)
    data["lag_48h"] = load.shift(48)
    data["lag_72h"] = load.shift(72).fillna(load.shift(24))
    data["lag_168h"] = load.shift(168).fillna(load.shift(24))

    # Strictly causal last Sunday's load at the exact same local German hour (for holiday anchoring!)
    sun_only = pd.Series(np.where(dow == 6, load, np.nan), index=data.index)
    # Shift by 24h first so Sunday itself uses PREVIOUS Sunday (strictly causal >= 24h!)
    data["last_sunday_load"] = (
        sun_only.groupby(hour).transform(lambda s: s.shift(1).ffill()).fillna(data["lag_168h"])
    )

    data["rolling_mean_24h"] = load.shift(24).rolling(24, min_periods=6).mean()
    data["rolling_std_24h"] = load.shift(24).rolling(24, min_periods=6).std().fillna(0.0)
    data["ewm_24h"] = load.shift(24).ewm(span=24, min_periods=6).mean()
    data["trend_24h_vs_48h"] = data["lag_24h"] - data["lag_48h"]
    data["lag_renew_24h"] = data["renewable_share_pct"].astype(float).shift(24).fillna(40.0)
    data["lag_price_24h"] = data["price_eur_mwh"].astype(float).shift(24).fillna(85.0)

    # Join STRICT D-1 4-region Day-Ahead weather forecasts (24-48h lead time, zero hindsight advantage)
    if weather_fc_df is None:
        weather_fc_df, _ = fetch_germany_4region_weather_forecast(past_days=190, forecast_days=2, allow_fallback=True)
    w_df = weather_fc_df.copy()
    w_df["ts_utc"] = pd.to_datetime(w_df["ts_utc"], utc=True)
    data = pd.merge_asof(
        data.sort_values("ts_utc"),
        w_df[["ts_utc", *WEATHER_FORECAST_COLS]].sort_values("ts_utc"),
        on="ts_utc",
        direction="nearest",
    )

    return data.dropna(subset=["load_mwh"] + FEATURE_COLS).reset_index(drop=True)


def compute_metrics(actual: np.ndarray, predicted: np.ndarray) -> tuple[float, float, float, float]:
    err = actual - predicted
    mae = float(np.mean(np.abs(err)))
    rmse = float(np.sqrt(np.mean(err**2)))
    safe_actual = np.where(np.abs(actual) < 1e-6, 1.0, actual)
    mape = float(np.mean(np.abs(err / safe_actual)) * 100.0)
    ss_res = float(np.sum(err**2))
    ss_tot = float(np.sum((actual - np.mean(actual)) ** 2))
    r2 = 1.0 - (ss_res / ss_tot) if ss_tot > 1e-6 else 0.0
    return round(mae, 2), round(rmse, 2), round(mape, 2), round(r2, 3)


def _load_energy_df(db: Session) -> pd.DataFrame:
    rows = db.execute(select(EnergyHourly).order_by(EnergyHourly.ts_utc.asc())).scalars().all()
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame(
        [
            {
                "ts_utc": r.ts_utc.replace(tzinfo=timezone.utc) if r.ts_utc.tzinfo is None else r.ts_utc,
                "load_mwh": r.load_mwh,
                "official_forecast_mwh": r.official_forecast_mwh,
                "renewable_share_pct": r.renewable_share_pct,
                "price_eur_mwh": r.price_eur_mwh,
            }
            for r in rows
        ]
    )


def train_and_evaluate_models(db: Session) -> dict:
    """Chronological 75/25 split comparing SMARD 411 vs. Wide & Deep ResNet (D-1 weather + holiday baseline)."""
    raw_df = _load_energy_df(db)
    if len(raw_df) < 96:
        return {"predictions_written": 0, "scorecards": []}

    weather_fc_df, weather_src = fetch_germany_4region_weather_forecast(past_days=190, forecast_days=2, allow_fallback=True)
    feat_df = build_time_series_features(raw_df, weather_fc_df=weather_fc_df)
    if len(feat_df) < 48:
        return {"predictions_written": 0, "scorecards": []}

    split_idx = int(len(feat_df) * 0.75)
    train_df = feat_df.iloc[:split_idx]
    test_df = feat_df.iloc[split_idx:].copy()

    x_train = train_df[FEATURE_COLS].values
    y_train = train_df["load_mwh"].values
    base_train = _seasonal_baseline(train_df)

    x_test = test_df[FEATURE_COLS].values
    base_test = _seasonal_baseline(test_df)

    hgb = HistGradientBoostingRegressor(
        loss="squared_error",
        max_depth=6,
        max_leaf_nodes=31,
        min_samples_leaf=10,
        learning_rate=0.06,
        l2_regularization=0.5,
        max_iter=180,
        random_state=42,
    )
    hgb.fit(x_train, y_train - base_train)
    test_df["ml_hgb"] = base_test + hgb.predict(x_test)

    pt = PyTorchResidualForecaster(
        epochs=160,
        lr=0.006,
        d_model=96,
        num_blocks=2,
        dropout=0.12,
        n_seeds=5,
        weight_decay=2e-3,
    ).fit(x_train, y_train, base_train)
    test_df["ml_pytorch_mlp"] = pt.predict(x_test, base_test)

    test_df["ml_ensemble"] = 0.75 * test_df["ml_pytorch_mlp"] + 0.25 * test_df["ml_hgb"]

    ridge = make_pipeline(StandardScaler(), Ridge(alpha=15.0))
    ridge.fit(x_train, y_train - base_train)
    test_df["ml_ridge"] = base_test + ridge.predict(x_test)

    test_df["naive_24h"] = test_df["lag_24h"]

    db.execute(delete(ModelPrediction))
    written = 0
    for model_name in ["ml_ensemble", "ml_pytorch_mlp", "ml_hgb", "ml_ridge", "naive_24h"]:
        for rec in test_df[["ts_utc", "load_mwh", model_name]].to_dict(orient="records"):
            ts = rec["ts_utc"]
            if isinstance(ts, pd.Timestamp):
                ts = ts.to_pydatetime()
            if ts.tzinfo is None:
                ts = ts.replace(tzinfo=timezone.utc)
            actual = float(rec["load_mwh"])
            pred = float(rec[model_name])
            db.add(
                ModelPrediction(
                    ts_utc=ts,
                    model_name=model_name,
                    predicted_load_mwh=round(pred, 2),
                    actual_load_mwh=round(actual, 2),
                    abs_error_mwh=round(abs(actual - pred), 2),
                )
            )
            written += 1
    db.commit()
    _FORECAST_CACHE.clear()

    scorecards = compute_scorecards_from_db(db)
    return {
        "predictions_written": written,
        "scorecards": scorecards,
        "weather_forecast_source": weather_src,
        "pytorch_device": pt.device_label,
        "pytorch_train_ms": pt.train_duration_ms,
    }


def forecast_next_24h(db: Session) -> tuple[list[FutureForecastPoint], KeyPredictions | None]:
    """Train Ensemble (Wide & Deep ResNet + HGB) with D-1 weather & Split-Conformal 90% confidence band."""
    raw_df = _load_energy_df(db)
    if len(raw_df) < 168:
        return [], None

    cache_key = (len(raw_df), str(raw_df["ts_utc"].max()))
    cached = _FORECAST_CACHE.get_item(cache_key)
    if cached is not None:
        return cached

    weather_fc_df, _ = fetch_germany_4region_weather_forecast(past_days=190, forecast_days=2, allow_fallback=True)
    feat_df = build_time_series_features(raw_df, weather_fc_df=weather_fc_df)
    if len(feat_df) < 48:
        return [], None

    x_all = feat_df[FEATURE_COLS].values
    y_all = feat_df["load_mwh"].values
    base_all = _seasonal_baseline(feat_df)

    # Split-Conformal finite-sample calibrated 90% quantile from stored OOS ResNet residuals
    ens_preds = (
        db.execute(select(ModelPrediction).where(ModelPrediction.model_name == "ml_pytorch_mlp"))
        .scalars()
        .all()
    )
    if ens_preds:
        errs = np.array([abs((p.actual_load_mwh or p.predicted_load_mwh) - p.predicted_load_mwh) for p in ens_preds])
        n_cal = len(errs)
        # Finite-sample conformal level with slight non-exchangeable time-series safety factor (alpha=0.085)
        q_level = min(0.99, math.ceil((n_cal + 1) * 0.915) / n_cal)
        conformal_q = max(1400.0, float(np.quantile(errs, q_level)))
    else:
        conformal_q = 2600.0

    hgb = HistGradientBoostingRegressor(
        loss="squared_error",
        max_depth=6,
        max_leaf_nodes=31,
        min_samples_leaf=10,
        learning_rate=0.06,
        l2_regularization=0.5,
        max_iter=160,
        random_state=42,
    )
    hgb.fit(x_all, y_all - base_all)

    pt = PyTorchResidualForecaster(
        epochs=140,
        lr=0.006,
        d_model=96,
        num_blocks=2,
        dropout=0.12,
        n_seeds=3,
        weight_decay=2e-3,
    ).fit(x_all, y_all, base_all)

    hist = raw_df.sort_values("ts_utc").reset_index(drop=True)
    hist_ts = pd.to_datetime(hist["ts_utc"], utc=True)
    last_ts = hist_ts.iloc[-1].to_pydatetime()
    load_by_ts = dict(zip(hist_ts, hist["load_mwh"].astype(float)))
    renew_by_ts = dict(zip(hist_ts, hist["renewable_share_pct"].fillna(40.0)))
    price_by_ts = dict(zip(hist_ts, hist["price_eur_mwh"].fillna(85.0)))

    # Map most recent Sunday load per Europe/Berlin local hour (for holiday anchoring!)
    hist_berlin = hist_ts.dt.tz_convert("Europe/Berlin")
    sunday_mask = hist_berlin.dt.dayofweek == 6
    last_sunday_by_hour: dict[int, float] = {}
    for bh, ld in zip(hist_berlin[sunday_mask].dt.hour, hist.loc[sunday_mask, "load_mwh"].astype(float)):
        last_sunday_by_hour[int(bh)] = float(ld)

    w_fc_idx = weather_fc_df.set_index(pd.to_datetime(weather_fc_df["ts_utc"], utc=True))
    w_fallback = weather_fc_df.iloc[-1]

    recent_loads = hist["load_mwh"].astype(float).tail(48).values
    rolling_mean = float(np.mean(recent_loads[-24:]))
    rolling_std = float(np.std(recent_loads[-24:]))
    ewm_val = float(pd.Series(recent_loads).ewm(span=24).mean().iloc[-1])

    future_rows = []
    future_bases = []
    future_ts_list = []

    for h in range(1, 25):
        fts = last_ts + timedelta(hours=h)
        fts_pd = pd.Timestamp(fts)
        b_dt = fts.astimezone(BERLIN_TZ)
        b_date = b_dt.date()

        t24 = pd.Timestamp(fts - timedelta(hours=24))
        t48 = pd.Timestamp(fts - timedelta(hours=48))
        t72 = pd.Timestamp(fts - timedelta(hours=72))
        t168 = pd.Timestamp(fts - timedelta(hours=168))

        l24 = float(load_by_ts.get(t24, rolling_mean))
        l48 = float(load_by_ts.get(t48, l24))
        l72 = float(load_by_ts.get(t72, l24))
        l168 = float(load_by_ts.get(t168, l24))
        lsun = float(last_sunday_by_hour.get(b_dt.hour, l168))
        r24 = float(renew_by_ts.get(t24, 40.0))
        p24 = float(price_by_ts.get(t24, 85.0))

        w_row = w_fc_idx.loc[fts_pd] if fts_pd in w_fc_idx.index else w_fallback
        if isinstance(w_row, pd.DataFrame):
            w_row = w_row.iloc[-1]

        hour = b_dt.hour
        dow = b_dt.weekday()
        how = dow * 24 + hour
        is_hol = is_german_holiday(b_date)
        is_br = is_german_bridge_day(b_date)
        l24_hol = is_german_holiday(b_date - timedelta(days=1))
        l168_hol = is_german_holiday(b_date - timedelta(days=7))

        if is_hol:
            base_val = 0.85 * lsun + 0.15 * l168
        elif is_br:
            base_val = 0.50 * lsun + 0.50 * l168
        elif l24_hol and not l168_hol:
            base_val = l168
        elif l168_hol and not l24_hol:
            base_val = l24
        else:
            base_val = 0.55 * l168 + 0.45 * l24

        future_rows.append(
            [
                math.sin(2 * math.pi * hour / 24.0),
                math.cos(2 * math.pi * hour / 24.0),
                math.sin(2 * math.pi * dow / 7.0),
                math.cos(2 * math.pi * dow / 7.0),
                math.sin(2 * math.pi * how / 168.0),
                math.cos(2 * math.pi * how / 168.0),
                1.0 if dow >= 5 else 0.0,
                1.0 if is_hol else 0.0,
                1.0 if is_br else 0.0,
                1.0 if l24_hol else 0.0,
                1.0 if l168_hol else 0.0,
                1.0 if dow == 0 else 0.0,
                1.0 if dow == 6 else 0.0,
                l24,
                l48,
                l72,
                l168,
                lsun,
                rolling_mean,
                rolling_std,
                ewm_val,
                l24 - l48,
                r24,
                p24,
                float(w_row["fc_temp_c"]),
                float(w_row["fc_hdd"]),
                float(w_row["fc_wind_100m"]),
                float(w_row["fc_solar_rad"]),
                float(w_row["fc_cloud_pct"]),
            ]
        )
        future_bases.append(base_val)
        future_ts_list.append(fts)

    x_fut = np.array(future_rows, dtype=float)
    b_fut = np.array(future_bases, dtype=float)
    pt_preds, pt_stds = pt.predict_with_std(x_fut, b_fut)
    hgb_preds = b_fut + hgb.predict(x_fut)
    ens_fut = 0.75 * pt_preds + 0.25 * hgb_preds

    future_points: list[FutureForecastPoint] = []
    for fts, pred_val, std_val in zip(future_ts_list, ens_fut, pt_stds):
        pred_mwh = max(25000.0, float(pred_val))
        half = conformal_q + 0.5 * float(std_val)
        future_points.append(
            FutureForecastPoint(
                ts_utc=fts,
                predicted_mwh=round(pred_mwh, 2),
                pred_low_mwh=round(max(20000.0, pred_mwh - half), 2),
                pred_high_mwh=round(pred_mwh + half, 2),
            )
        )

    peak_pt = max(future_points, key=lambda p: p.predicted_mwh)
    low_pt = min(future_points, key=lambda p: p.predicted_mwh)
    avg_24h_gw = round(sum(p.predicted_mwh for p in future_points) / len(future_points) / 1000.0, 2)

    valid_prices = hist["price_eur_mwh"].dropna()
    latest_price = round(float(valid_prices.iloc[-1]), 2) if not valid_prices.empty else None
    valid_renews = hist["renewable_share_pct"].dropna()
    latest_renew = round(float(valid_renews.iloc[-1]), 1) if not valid_renews.empty else None

    if (latest_price is not None and latest_price >= 140.0) or (latest_renew is not None and latest_renew < 22.0):
        grid_status = "Preisspitzen-Risiko"
    elif peak_pt.predicted_mwh >= 65000.0:
        grid_status = "Erhoehte Last"
    else:
        grid_status = "Entspannt"

    key_preds = KeyPredictions(
        next_peak_gw=round(peak_pt.predicted_mwh / 1000.0, 2),
        next_peak_ts_utc=peak_pt.ts_utc,
        next_low_gw=round(low_pt.predicted_mwh / 1000.0, 2),
        next_low_ts_utc=low_pt.ts_utc,
        avg_24h_gw=avg_24h_gw,
        latest_price_eur_mwh=latest_price,
        latest_renewables_pct=latest_renew,
        grid_status=grid_status,
    )
    _FORECAST_CACHE.set_item(cache_key, (future_points, key_preds))
    return future_points, key_preds


def compute_scorecards_from_db(db: Session) -> list[ModelScorecard]:
    preds = db.execute(select(ModelPrediction)).scalars().all()
    if not preds:
        return []

    pred_df = pd.DataFrame(
        [
            {
                "ts_utc": p.ts_utc,
                "model_name": p.model_name,
                "predicted": p.predicted_load_mwh,
                "actual": p.actual_load_mwh,
            }
            for p in preds
        ]
    )
    energy_rows = db.execute(select(EnergyHourly)).scalars().all()
    energy_map = {
        (e.ts_utc.replace(tzinfo=timezone.utc) if e.ts_utc.tzinfo is None else e.ts_utc): e.official_forecast_mwh
        for e in energy_rows
    }

    test_ts = sorted(pred_df["ts_utc"].unique())
    official_pairs = []
    actual_by_ts = pred_df.drop_duplicates("ts_utc").set_index("ts_utc")["actual"].to_dict()
    for ts in test_ts:
        key = ts.replace(tzinfo=timezone.utc) if getattr(ts, "tzinfo", None) is None else ts
        off = energy_map.get(key)
        act = actual_by_ts.get(ts)
        if off is not None and act is not None:
            official_pairs.append((float(act), float(off)))

    official_mae: float | None = None
    official_err_by_ts: dict = {}
    cards: list[ModelScorecard] = []

    if official_pairs:
        act_arr = np.array([p[0] for p in official_pairs])
        off_arr = np.array([p[1] for p in official_pairs])
        mae, rmse, mape, r2 = compute_metrics(act_arr, off_arr)
        p95 = round(float(np.percentile(np.abs(act_arr - off_arr), 95)), 2)
        official_mae = mae
        for ts in test_ts:
            key = ts.replace(tzinfo=timezone.utc) if getattr(ts, "tzinfo", None) is None else ts
            off = energy_map.get(key)
            act = actual_by_ts.get(ts)
            if off is not None and act is not None:
                official_err_by_ts[ts] = float(act) - float(off)
        cards.append(
            ModelScorecard(
                model_name="official_smard",
                label="Offizielle SMARD-Prognose",
                mae_mwh=mae,
                rmse_mwh=rmse,
                mape_pct=mape,
                p95_error_mwh=p95,
                r2_score=r2,
                samples=len(official_pairs),
                beats_official_pct=0.0,
                dm_p_value_vs_official=None,
            )
        )

    labels = {
        "ml_ensemble": "Ensemble (PyTorch + GradientBoosting)",
        "ml_pytorch_mlp": "PyTorch Wide & Deep ResNet (D-1 Wetter)",
        "ml_hgb": "HistGradientBoosting (MAE-optimiert)",
        "ml_ridge": "Ridge Regression (Linear-Baseline)",
        "naive_24h": "Naive 24h-Baseline",
    }

    for model_name in ["ml_ensemble", "ml_pytorch_mlp", "ml_hgb", "ml_ridge", "naive_24h"]:
        sub = pred_df[pred_df["model_name"] == model_name].dropna(subset=["actual", "predicted"]).sort_values("ts_utc")
        if sub.empty:
            continue
        act_vals = sub["actual"].values
        pred_vals = sub["predicted"].values
        mae, rmse, mape, r2 = compute_metrics(act_vals, pred_vals)
        p95 = round(float(np.percentile(np.abs(act_vals - pred_vals), 95)), 2)
        beats = None
        if official_mae and official_mae > 0:
            beats = round((official_mae - mae) / official_mae * 100.0, 2)
        # Aligned Diebold-Mariano p-value against official SMARD forecast
        aligned_m_err = []
        aligned_o_err = []
        for ts_val, a_val, p_val in zip(sub["ts_utc"], act_vals, pred_vals):
            if ts_val in official_err_by_ts:
                aligned_m_err.append(float(a_val) - float(p_val))
                aligned_o_err.append(official_err_by_ts[ts_val])
        dm_p = _diebold_mariano_pvalue(np.array(aligned_m_err), np.array(aligned_o_err), h=24)
        cards.append(
            ModelScorecard(
                model_name=model_name,
                label=labels[model_name],
                mae_mwh=mae,
                rmse_mwh=rmse,
                mape_pct=mape,
                p95_error_mwh=p95,
                r2_score=r2,
                samples=len(sub),
                beats_official_pct=beats,
                dm_p_value_vs_official=dm_p,
            )
        )

    cards.sort(key=lambda c: c.mae_mwh)
    return cards
