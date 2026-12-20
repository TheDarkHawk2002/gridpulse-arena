"""Train and benchmark the Wide & Deep Gated Residual Net on local GPU (AMD DirectML / NVIDIA CUDA) vs CPU.

Usage (from repo root on Windows with .venv-gpu):
    .\\.venv-gpu\\Scripts\\python.exe scripts\\train_gpu_residual.py
"""

from __future__ import annotations

import os
from pathlib import Path
import sys
import time

import numpy as np
import pandas as pd
from sqlalchemy import create_engine, text

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.ml.forecasting import FEATURE_COLS, _seasonal_baseline, build_time_series_features, compute_metrics  # noqa: E402
from app.ml.pytorch_model import PyTorchResidualForecaster, get_best_torch_device  # noqa: E402


def load_live_db_energy() -> pd.DataFrame:
    db_url = os.getenv(
        "DATABASE_URL",
        "postgresql+psycopg://gridpulse:gridpulse_dev@localhost:5432/gridpulse",
    )
    engine = create_engine(db_url)
    with engine.connect() as conn:
        rows = conn.execute(
            text(
                "SELECT ts_utc, load_mwh, official_forecast_mwh, renewable_share_pct, price_eur_mwh "
                "FROM energy_hourly ORDER BY ts_utc ASC"
            )
        ).mappings().all()
    return pd.DataFrame([dict(r) for r in rows])


def main() -> None:
    dev, label = get_best_torch_device(prefer_gpu=True)
    print(f"[GPU Check] Detected accelerator: {label} ({dev})")

    raw_df = load_live_db_energy()
    feat_df = build_time_series_features(raw_df)
    split_idx = int(len(feat_df) * 0.75)
    tr = feat_df.iloc[:split_idx]
    te = feat_df.iloc[split_idx:]

    x_tr, y_tr, b_tr = tr[FEATURE_COLS].values, tr["load_mwh"].values, _seasonal_baseline(tr)
    x_te, y_te, b_te = te[FEATURE_COLS].values, te["load_mwh"].values, _seasonal_baseline(te)

    # 1. Train 5-seed Wide & Deep Residual Net on GPU (AMD RX 6600 via DirectML or CUDA)
    t0 = time.perf_counter()
    gpu_model = PyTorchResidualForecaster(
        epochs=160,
        lr=0.006,
        d_model=96,
        num_blocks=2,
        dropout=0.12,
        n_seeds=5,
        prefer_gpu=True,
    ).fit(x_tr, y_tr, b_tr)
    gpu_ms = int((time.perf_counter() - t0) * 1000)
    gpu_pred, gpu_std = gpu_model.predict_with_std(x_te, b_te)
    mae, rmse, mape, r2 = compute_metrics(y_te, gpu_pred)

    # 2. Benchmark CPU with identical config
    t1 = time.perf_counter()
    cpu_model = PyTorchResidualForecaster(
        epochs=160,
        lr=0.006,
        d_model=96,
        num_blocks=2,
        dropout=0.12,
        n_seeds=5,
        prefer_gpu=False,
    ).fit(x_tr, y_tr, b_tr)
    cpu_ms = int((time.perf_counter() - t1) * 1000)
    cpu_pred = cpu_model.predict(x_te, b_te)
    c_mae, _, c_mape, c_r2 = compute_metrics(y_te, cpu_pred)

    # 3. Official SMARD baseline on exact same test timestamps
    valid_off = te.dropna(subset=["official_forecast_mwh"])
    off_mae, _, off_mape, off_r2 = compute_metrics(
        valid_off["load_mwh"].values, valid_off["official_forecast_mwh"].values
    )

    ckpt_path = ROOT / "backend" / "app" / "ml" / "weights" / "deep_residual_grid_net.pt"
    gpu_model.save_checkpoint(ckpt_path)

    print("\n=== BENCHMARK RESULTS (Exact same chronological 75/25 split, n =", len(te), "hours) ===")
    print(f"Official SMARD (Filter 411) : MAPE={off_mape:.2f}% | MAE={off_mae/1000:.2f} GW | R2={off_r2:.3f}")
    print(f"Deep Gated ResNet ({gpu_model.device_label}) : MAPE={mape:.2f}% | MAE={mae/1000:.2f} GW | R2={r2:.3f} | Time={gpu_ms} ms")
    print(f"Deep Gated ResNet (CPU)     : MAPE={c_mape:.2f}% | MAE={c_mae/1000:.2f} GW | R2={c_r2:.3f} | Time={cpu_ms} ms")
    print(f"Mean Ensemble Epistemic Std : {float(np.mean(gpu_std))/1000:.2f} GW")
    print(f"Checkpoint saved            : {ckpt_path} ({ckpt_path.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
