"""Standalone daily forecast-vs-reality tracker.

Runs once per day (~5 seconds), compares yesterday's saved 24h forecast against newly arrived
real SMARD actuals, stores a single compact summary row in CSV + SQLite (auto-pruned + VACUUM),
saves the next 24h forecast for tomorrow's evaluation, and exits cleanly (0% idle resources).
"""

from __future__ import annotations

import csv
from datetime import datetime, timedelta, timezone
import math
from pathlib import Path
import sqlite3

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor

from app.etl.smard_client import fetch_smard_hourly

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATA_DIR = REPO_ROOT / "data"


def _init_sqlite(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS pending_forecasts (
            ts_utc TEXT PRIMARY KEY,
            predicted_mwh REAL NOT NULL,
            created_date TEXT NOT NULL
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS daily_evals (
            eval_date TEXT PRIMARY KEY,
            hours_matched INTEGER NOT NULL,
            eval_mode TEXT NOT NULL,
            our_mae_gw REAL NOT NULL,
            our_mape_pct REAL NOT NULL,
            smard_mae_gw REAL,
            smard_mape_pct REAL,
            winner TEXT NOT NULL,
            avg_price_eur_mwh REAL,
            avg_renewables_pct REAL,
            next_24h_peak_gw REAL NOT NULL
        )
        """
    )
    conn.commit()
    return conn


def _build_features(df: pd.DataFrame) -> pd.DataFrame:
    d = df.sort_values("ts_utc").copy()
    ts = pd.to_datetime(d["ts_utc"], utc=True)
    hour = ts.dt.hour
    dow = ts.dt.dayofweek
    how = dow * 24 + hour

    d["hour_sin"] = np.sin(2 * math.pi * hour / 24.0)
    d["hour_cos"] = np.cos(2 * math.pi * hour / 24.0)
    d["dow_sin"] = np.sin(2 * math.pi * dow / 7.0)
    d["dow_cos"] = np.cos(2 * math.pi * dow / 7.0)
    d["how_sin"] = np.sin(2 * math.pi * how / 168.0)
    d["how_cos"] = np.cos(2 * math.pi * how / 168.0)
    d["is_weekend"] = (dow >= 5).astype(float)
    load = d["load_mwh"].astype(float)
    d["lag_24h"] = load.shift(24)
    d["lag_48h"] = load.shift(48)
    d["lag_168h"] = load.shift(168).fillna(load.shift(24))
    d["roll_24h"] = load.shift(24).rolling(24, min_periods=6).mean()
    d["base"] = 0.55 * d["lag_168h"] + 0.45 * d["lag_24h"]
    return d.dropna(subset=["load_mwh", "lag_24h", "lag_48h", "lag_168h", "roll_24h"]).reset_index(drop=True)


FEATURE_COLS = [
    "hour_sin",
    "hour_cos",
    "dow_sin",
    "dow_cos",
    "how_sin",
    "how_cos",
    "is_weekend",
    "lag_24h",
    "lag_48h",
    "lag_168h",
    "roll_24h",
]


def _train_model(feat_df: pd.DataFrame) -> HistGradientBoostingRegressor:
    model = HistGradientBoostingRegressor(
        loss="squared_error",
        max_depth=6,
        learning_rate=0.06,
        l2_regularization=0.5,
        max_iter=160,
        random_state=42,
    )
    model.fit(feat_df[FEATURE_COLS].values, feat_df["load_mwh"].values - feat_df["base"].values)
    return model


def _forecast_next_24h(df: pd.DataFrame, model: HistGradientBoostingRegressor) -> list[tuple[str, float]]:
    hist = df.sort_values("ts_utc").reset_index(drop=True)
    last_ts = pd.to_datetime(hist["ts_utc"].iloc[-1], utc=True).to_pydatetime()
    load_map = dict(zip(pd.to_datetime(hist["ts_utc"], utc=True), hist["load_mwh"].astype(float)))
    roll_mean = float(hist["load_mwh"].astype(float).tail(24).mean())

    preds: list[tuple[str, float]] = []
    for h in range(1, 25):
        fts = last_ts + timedelta(hours=h)
        l24 = float(load_map.get(pd.Timestamp(fts - timedelta(hours=24)), roll_mean))
        l48 = float(load_map.get(pd.Timestamp(fts - timedelta(hours=48)), l24))
        l168 = float(load_map.get(pd.Timestamp(fts - timedelta(hours=168)), l24))
        hour = fts.hour
        dow = fts.weekday()
        how = dow * 24 + hour
        row = np.array(
            [[
                math.sin(2 * math.pi * hour / 24.0),
                math.cos(2 * math.pi * hour / 24.0),
                math.sin(2 * math.pi * dow / 7.0),
                math.cos(2 * math.pi * dow / 7.0),
                math.sin(2 * math.pi * how / 168.0),
                math.cos(2 * math.pi * how / 168.0),
                1.0 if dow >= 5 else 0.0,
                l24,
                l48,
                l168,
                roll_mean,
            ]],
            dtype=float,
        )
        base = 0.55 * l168 + 0.45 * l24
        pred_mwh = max(25000.0, float(base + model.predict(row)[0]))
        preds.append((fts.replace(tzinfo=timezone.utc).isoformat(), round(pred_mwh, 2)))
    return preds


def _calc_mae_mape(actual: np.ndarray, pred: np.ndarray) -> tuple[float, float]:
    err = np.abs(actual - pred)
    mae_gw = round(float(np.mean(err)) / 1000.0, 3)
    safe = np.where(np.abs(actual) < 1e-6, 1.0, actual)
    mape = round(float(np.mean(err / safe) * 100.0), 2)
    return mae_gw, mape


def run_daily_cycle(data_dir: Path = DEFAULT_DATA_DIR, energy_df: pd.DataFrame | None = None) -> dict:
    """Execute one complete daily compare-and-forecast cycle and compact storage."""
    if energy_df is None:
        energy_df, _source = fetch_smard_hourly(weeks=6, allow_fallback=True)

    df = energy_df.sort_values("ts_utc").copy()
    df["ts_iso"] = pd.to_datetime(df["ts_utc"], utc=True).dt.strftime("%Y-%m-%dT%H:%M:%S+00:00")
    actual_map = dict(zip(df["ts_iso"], df["load_mwh"].astype(float)))
    official_map = {
        k: float(v)
        for k, v in zip(df["ts_iso"], df["official_forecast_mwh"])
        if v is not None and not pd.isna(v)
    }

    db_path = data_dir / "daily_history.sqlite"
    csv_path = data_dir / "daily_eval_log.csv"
    conn = _init_sqlite(db_path)

    try:
        # 1. Compare previously saved forecasts against newly arrived real SMARD actuals
        pending = conn.execute("SELECT ts_utc, predicted_mwh FROM pending_forecasts").fetchall()
        matched_actual, matched_pred, matched_off = [], [], []
        matched_keys = []
        for ts_str, pred_val in pending:
            if ts_str in actual_map:
                matched_actual.append(actual_map[ts_str])
                matched_pred.append(float(pred_val))
                matched_keys.append(ts_str)
                if ts_str in official_map:
                    matched_off.append((actual_map[ts_str], official_map[ts_str]))

        feat_df = _build_features(df)
        if len(matched_actual) >= 6:
            eval_mode = "live_out_of_sample"
            our_mae_gw, our_mape = _calc_mae_mape(np.array(matched_actual), np.array(matched_pred))
            if matched_off:
                smard_mae_gw, smard_mape = _calc_mae_mape(
                    np.array([p[0] for p in matched_off]),
                    np.array([p[1] for p in matched_off]),
                )
            else:
                smard_mae_gw, smard_mape = None, None
            hours_matched = len(matched_actual)
            conn.executemany("DELETE FROM pending_forecasts WHERE ts_utc = ?", [(k,) for k in matched_keys])
        else:
            # First run bootstrap: evaluate strictly on last 24h chronological holdout
            eval_mode = "holdout_24h_bootstrap"
            train_part = feat_df.iloc[:-24]
            test_part = feat_df.iloc[-24:]
            boot_model = _train_model(train_part)
            boot_preds = test_part["base"].values + boot_model.predict(test_part[FEATURE_COLS].values)
            our_mae_gw, our_mape = _calc_mae_mape(test_part["load_mwh"].values, boot_preds)
            off_valid = test_part.dropna(subset=["official_forecast_mwh"])
            if not off_valid.empty:
                smard_mae_gw, smard_mape = _calc_mae_mape(
                    off_valid["load_mwh"].values, off_valid["official_forecast_mwh"].values
                )
            else:
                smard_mae_gw, smard_mape = None, None
            hours_matched = len(test_part)

        # 2. Train on full history and save next 24h forecast for tomorrow's true comparison
        full_model = _train_model(feat_df)
        next_24h = _forecast_next_24h(df, full_model)
        today_str = datetime.now(timezone.utc).date().isoformat()
        conn.executemany(
            "INSERT OR REPLACE INTO pending_forecasts (ts_utc, predicted_mwh, created_date) VALUES (?, ?, ?)",
            [(ts, val, today_str) for ts, val in next_24h],
        )

        # 3. Compute daily summary row
        last_24 = df.tail(24)
        avg_price = (
            round(float(last_24["price_eur_mwh"].dropna().mean()), 2)
            if not last_24["price_eur_mwh"].dropna().empty
            else None
        )
        avg_renew = (
            round(float(last_24["renewable_share_pct"].dropna().mean()), 1)
            if not last_24["renewable_share_pct"].dropna().empty
            else None
        )
        next_peak_gw = round(max(v for _, v in next_24h) / 1000.0, 2)

        if smard_mae_gw is None or our_mae_gw <= smard_mae_gw:
            winner = "GridPulse ML"
        else:
            winner = "SMARD"

        record = {
            "eval_date": today_str,
            "hours_matched": hours_matched,
            "eval_mode": eval_mode,
            "our_mae_gw": our_mae_gw,
            "our_mape_pct": our_mape,
            "smard_mae_gw": smard_mae_gw,
            "smard_mape_pct": smard_mape,
            "winner": winner,
            "avg_price_eur_mwh": avg_price,
            "avg_renewables_pct": avg_renew,
            "next_24h_peak_gw": next_peak_gw,
        }

        conn.execute(
            """
            INSERT OR REPLACE INTO daily_evals (
                eval_date, hours_matched, eval_mode, our_mae_gw, our_mape_pct,
                smard_mae_gw, smard_mape_pct, winner, avg_price_eur_mwh,
                avg_renewables_pct, next_24h_peak_gw
            ) VALUES (
                :eval_date, :hours_matched, :eval_mode, :our_mae_gw, :our_mape_pct,
                :smard_mae_gw, :smard_mape_pct, :winner, :avg_price_eur_mwh,
                :avg_renewables_pct, :next_24h_peak_gw
            )
            """,
            record,
        )

        # 4. Space-saving retention: keep max 60 days of pending forecasts, export clean CSV & VACUUM
        cutoff = (datetime.now(timezone.utc).date() - timedelta(days=60)).isoformat()
        conn.execute("DELETE FROM pending_forecasts WHERE created_date < ?", (cutoff,))
        conn.commit()

        all_rows = conn.execute(
            """
            SELECT eval_date, hours_matched, eval_mode, our_mae_gw, our_mape_pct,
                   smard_mae_gw, smard_mape_pct, winner, avg_price_eur_mwh,
                   avg_renewables_pct, next_24h_peak_gw
            FROM daily_evals
            ORDER BY eval_date ASC
            """
        ).fetchall()

        headers = list(record.keys())
        with csv_path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(headers)
            writer.writerows(all_rows)

        conn.execute("VACUUM")
        return {
            **record,
            "sqlite_kb": round(db_path.stat().st_size / 1024.0, 1),
            "csv_kb": round(csv_path.stat().st_size / 1024.0, 2),
        }
    finally:
        conn.close()


if __name__ == "__main__":
    summary = run_daily_cycle()
    print("GridPulse Daily Eval completed:", summary)
