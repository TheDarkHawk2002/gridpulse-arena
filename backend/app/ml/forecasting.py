from datetime import timezone
import math

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.ml.pytorch_model import train_and_predict_pytorch
from app.models import EnergyHourly, ModelPrediction
from app.schemas import ModelScorecard

FEATURE_COLS = [
    "hour_sin",
    "hour_cos",
    "dow_sin",
    "dow_cos",
    "is_weekend",
    "lag_24h",
    "lag_48h",
    "lag_168h",
    "rolling_mean_24h",
    "rolling_std_24h",
    "lag_renew_24h",
]


def build_time_series_features(df: pd.DataFrame) -> pd.DataFrame:
    """Build strictly causal (leak-free) lag and calendar features for hourly load."""
    data = df.sort_values("ts_utc").copy()
    ts = pd.to_datetime(data["ts_utc"], utc=True)

    data["hour_sin"] = np.sin(2 * math.pi * ts.dt.hour / 24.0)
    data["hour_cos"] = np.cos(2 * math.pi * ts.dt.hour / 24.0)
    data["dow_sin"] = np.sin(2 * math.pi * ts.dt.dayofweek / 7.0)
    data["dow_cos"] = np.cos(2 * math.pi * ts.dt.dayofweek / 7.0)
    data["is_weekend"] = (ts.dt.dayofweek >= 5).astype(float)

    load = data["load_mwh"].astype(float)
    data["lag_24h"] = load.shift(24)
    data["lag_48h"] = load.shift(48)
    data["lag_168h"] = load.shift(168).fillna(load.shift(24))
    data["rolling_mean_24h"] = load.shift(24).rolling(24, min_periods=6).mean()
    data["rolling_std_24h"] = load.shift(24).rolling(24, min_periods=6).std().fillna(0.0)
    data["lag_renew_24h"] = data["renewable_share_pct"].astype(float).shift(24).fillna(40.0)

    return data.dropna(subset=["load_mwh"] + FEATURE_COLS).reset_index(drop=True)


def compute_metrics(actual: np.ndarray, predicted: np.ndarray) -> tuple[float, float, float]:
    err = actual - predicted
    mae = float(np.mean(np.abs(err)))
    rmse = float(np.sqrt(np.mean(err**2)))
    safe_actual = np.where(np.abs(actual) < 1e-6, 1.0, actual)
    mape = float(np.mean(np.abs(err / safe_actual)) * 100.0)
    return round(mae, 2), round(rmse, 2), round(mape, 2)


def train_and_evaluate_models(db: Session) -> dict:
    """Chronological train/test split (75/25) comparing SMARD official vs. custom ML models."""
    rows = db.execute(select(EnergyHourly).order_by(EnergyHourly.ts_utc.asc())).scalars().all()
    if len(rows) < 96:
        return {"predictions_written": 0, "scorecards": []}

    raw_df = pd.DataFrame(
        [
            {
                "ts_utc": r.ts_utc,
                "load_mwh": r.load_mwh,
                "official_forecast_mwh": r.official_forecast_mwh,
                "renewable_share_pct": r.renewable_share_pct,
            }
            for r in rows
        ]
    )
    feat_df = build_time_series_features(raw_df)
    if len(feat_df) < 48:
        return {"predictions_written": 0, "scorecards": []}

    split_idx = int(len(feat_df) * 0.75)
    train_df = feat_df.iloc[:split_idx]
    test_df = feat_df.iloc[split_idx:].copy()

    x_train = train_df[FEATURE_COLS].values
    y_train = train_df["load_mwh"].values
    x_test = test_df[FEATURE_COLS].values

    hgb = HistGradientBoostingRegressor(
        max_depth=6, learning_rate=0.06, max_iter=180, random_state=42
    )
    hgb.fit(x_train, y_train)
    test_df["ml_hgb"] = hgb.predict(x_test)

    ridge = make_pipeline(StandardScaler(), Ridge(alpha=10.0))
    ridge.fit(x_train, y_train)
    test_df["ml_ridge"] = ridge.predict(x_test)

    test_df["ml_pytorch_mlp"] = train_and_predict_pytorch(x_train, y_train, x_test)

    test_df["naive_24h"] = test_df["lag_24h"]

    # Persist fresh test-window predictions into model_predictions
    db.execute(delete(ModelPrediction))
    written = 0
    for model_name in ["ml_hgb", "ml_pytorch_mlp", "ml_ridge", "naive_24h"]:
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

    scorecards = compute_scorecards_from_db(db)
    return {"predictions_written": written, "scorecards": scorecards}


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

    # Evaluate official SMARD forecast on the exact same test timestamps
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
    cards: list[ModelScorecard] = []

    if official_pairs:
        act_arr = np.array([p[0] for p in official_pairs])
        off_arr = np.array([p[1] for p in official_pairs])
        mae, rmse, mape = compute_metrics(act_arr, off_arr)
        official_mae = mae
        cards.append(
            ModelScorecard(
                model_name="official_smard",
                label="Offizielle SMARD-Prognose",
                mae_mwh=mae,
                rmse_mwh=rmse,
                mape_pct=mape,
                samples=len(official_pairs),
                beats_official_pct=0.0,
            )
        )

    labels = {
        "ml_hgb": "Eigenes ML-Modell (HistGradientBoosting)",
        "ml_pytorch_mlp": "Eigenes PyTorch-Netz (GridLoadMLP)",
        "ml_ridge": "Eigenes Linear-Modell (Ridge Regression)",
        "naive_24h": "Naive 24h-Baseline (Gestern = Heute)",
    }

    for model_name in ["ml_hgb", "ml_pytorch_mlp", "ml_ridge", "naive_24h"]:
        sub = pred_df[pred_df["model_name"] == model_name].dropna(subset=["actual", "predicted"])
        if sub.empty:
            continue
        mae, rmse, mape = compute_metrics(sub["actual"].values, sub["predicted"].values)
        beats = None
        if official_mae and official_mae > 0:
            beats = round((official_mae - mae) / official_mae * 100.0, 2)
        cards.append(
            ModelScorecard(
                model_name=model_name,
                label=labels[model_name],
                mae_mwh=mae,
                rmse_mwh=rmse,
                mape_pct=mape,
                samples=len(sub),
                beats_official_pct=beats,
            )
        )

    cards.sort(key=lambda c: c.mae_mwh)
    return cards
