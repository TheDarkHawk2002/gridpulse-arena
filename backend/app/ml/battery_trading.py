"""Battery Energy Storage System (BESS) Day-Ahead Arbitrage & P&L Simulator + Weather Ablation."""

from __future__ import annotations

from datetime import timezone
import math

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.etl.weather_client import fetch_germany_weather_hourly
from app.models import EnergyHourly
from app.schemas import (
    BessDailyPnlPoint,
    BessSimulationResponse,
    BessStrategyScorecard,
    WeatherAblationResponse,
)

_BESS_CACHE: dict[tuple, BessSimulationResponse] = {}
_WEATHER_CACHE: dict[tuple, WeatherAblationResponse] = {}


def _load_energy_price_df(db: Session) -> pd.DataFrame:
    rows = db.execute(select(EnergyHourly).order_by(EnergyHourly.ts_utc.asc())).scalars().all()
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame(
        [
            {
                "ts_utc": r.ts_utc.replace(tzinfo=timezone.utc) if r.ts_utc.tzinfo is None else r.ts_utc,
                "load_mwh": r.load_mwh,
                "solar_mwh": r.solar_mwh or 0.0,
                "wind_onshore_mwh": r.wind_onshore_mwh or 0.0,
                "wind_offshore_mwh": r.wind_offshore_mwh or 0.0,
                "renewable_share_pct": r.renewable_share_pct,
                "price_eur_mwh": r.price_eur_mwh,
            }
            for r in rows
        ]
    )


def _simulate_bess_day(
    actual_prices: np.ndarray,
    signal_prices: np.ndarray,
    capacity_mwh: float,
    power_mw: float,
    efficiency: float,
    fee_eur_mwh: float,
    degradation_eur_mwh: float,
    soc_start: float,
) -> tuple[float, float, float]:
    """Simulate 24 hourly steps of a BESS using signal_prices for dispatch and actual_prices for settlement."""
    eta = math.sqrt(efficiency)
    min_soc = capacity_mwh * 0.10
    max_soc = capacity_mwh * 0.90
    soc = min(max_soc, max(min_soc, soc_start))

    # Pick cheapest 3 hours to charge and most expensive 3 hours to discharge based on signal_prices
    n = len(actual_prices)
    k = min(3, max(1, n // 6))
    order = np.argsort(signal_prices)
    charge_hours = set(order[:k].tolist())
    discharge_hours = set(order[-k:].tolist())

    # Only trade if expected spread exceeds efficiency loss + fees + LFP battery degradation cost
    avg_low = float(np.mean(signal_prices[list(charge_hours)]))
    avg_high = float(np.mean(signal_prices[list(discharge_hours)]))
    min_profitable_spread = (abs(avg_low) * (1.0 / efficiency - 1.0)) + 2.0 * fee_eur_mwh + degradation_eur_mwh
    if (avg_high - avg_low) <= min_profitable_spread:
        return 0.0, soc, 0.0

    pnl = 0.0
    discharged_mwh = 0.0
    for h in range(n):
        p = float(actual_prices[h])
        if h in charge_hours and soc < max_soc:
            room = max_soc - soc
            grid_in = min(power_mw, room / eta)
            soc += grid_in * eta
            pnl -= grid_in * (p + fee_eur_mwh)
        elif h in discharge_hours and soc > min_soc:
            avail = soc - min_soc
            stored_out = min(power_mw / eta, avail)
            grid_out = stored_out * eta
            soc -= stored_out
            discharged_mwh += grid_out
            # Deduct trading fee + LFP battery wear (degradation) per discharged MWh
            pnl += grid_out * (p - fee_eur_mwh - degradation_eur_mwh)

    usable_cap = max(1.0, max_soc - min_soc)
    return pnl, soc, discharged_mwh / usable_cap


def _build_strategy_metrics(
    strategy_id: str,
    label: str,
    daily_pnls: list[float],
    total_cycles: float,
    perfect_pnl: float,
) -> BessStrategyScorecard:
    arr = np.array(daily_pnls, dtype=float)
    total_pnl = float(np.sum(arr))
    cum = np.cumsum(arr)
    peak = np.maximum.accumulate(np.insert(cum, 0, 0.0))[1:]
    drawdowns = peak - cum
    max_dd = float(np.max(drawdowns)) if len(drawdowns) > 0 else 0.0

    std = float(np.std(arr, ddof=1)) if len(arr) > 1 else 0.0
    sharpe = (float(np.mean(arr)) / std * math.sqrt(252.0)) if std > 1e-6 else 0.0
    win_days = float(np.mean(arr > 0) * 100.0) if len(arr) > 0 else 0.0
    capture = (total_pnl / perfect_pnl * 100.0) if perfect_pnl > 1e-6 else 0.0

    # Value at Risk (5th percentile daily P&L) and Expected Shortfall / CVaR
    var_95 = float(np.percentile(arr, 5)) if len(arr) >= 5 else 0.0
    tail = arr[arr <= var_95]
    cvar_95 = float(np.mean(tail)) if len(tail) > 0 else var_95

    return BessStrategyScorecard(
        strategy_id=strategy_id,
        label=label,
        total_pnl_eur=round(total_pnl, 2),
        capture_rate_pct=round(capture, 1),
        sharpe_ratio=round(sharpe, 2),
        max_drawdown_eur=round(max_dd, 2),
        var_95_eur=round(var_95, 2),
        cvar_95_eur=round(cvar_95, 2),
        win_days_pct=round(win_days, 1),
        cycles_used=round(total_cycles, 1),
    )


def run_bess_simulation(
    db: Session,
    capacity_mwh: float = 20.0,
    power_mw: float = 10.0,
    efficiency: float = 0.88,
    fee_eur_mwh: float = 2.0,
    degradation_eur_mwh: float = 8.0,
) -> BessSimulationResponse:
    """Run expanding Walk-Forward ML price forecast vs. Rule Bot vs. Perfect Foresight BESS arbitrage."""
    raw = _load_energy_price_df(db).dropna(subset=["price_eur_mwh", "load_mwh"]).reset_index(drop=True)
    if len(raw) < 168:
        return BessSimulationResponse(
            capacity_mwh=capacity_mwh,
            power_mw=power_mw,
            efficiency_pct=round(efficiency * 100, 1),
            fee_eur_mwh=fee_eur_mwh,
            degradation_eur_mwh=degradation_eur_mwh,
            walk_forward=True,
            days_simulated=0,
            scorecards=[],
            daily_pnl=[],
        )

    cache_key = (
        len(raw),
        str(raw["ts_utc"].max()),
        capacity_mwh,
        power_mw,
        efficiency,
        fee_eur_mwh,
        degradation_eur_mwh,
    )
    if cache_key in _BESS_CACHE:
        return _BESS_CACHE[cache_key]

    df = raw.copy()
    ts = pd.to_datetime(df["ts_utc"], utc=True)
    df["day"] = ts.dt.date
    df["hour"] = ts.dt.hour
    df["dow"] = ts.dt.dayofweek
    df["residual_load_mwh"] = df["load_mwh"] - (df["solar_mwh"] + df["wind_onshore_mwh"] + df["wind_offshore_mwh"])

    # Strictly causal price features (lags >= 24h)
    df["p_lag24"] = df["price_eur_mwh"].shift(24)
    df["p_lag48"] = df["price_eur_mwh"].shift(48)
    df["p_lag168"] = df["price_eur_mwh"].shift(168).fillna(df["price_eur_mwh"].shift(24))
    df["res_lag24"] = df["residual_load_mwh"].shift(24)
    df["hour_sin"] = np.sin(2 * math.pi * df["hour"] / 24.0)
    df["hour_cos"] = np.cos(2 * math.pi * df["hour"] / 24.0)
    df["is_wknd"] = (df["dow"] >= 5).astype(float)

    feat_cols = ["p_lag24", "p_lag48", "p_lag168", "res_lag24", "hour_sin", "hour_cos", "is_wknd"]
    clean = df.dropna(subset=feat_cols).reset_index(drop=True)

    # Expanding Walk-Forward backtest: before EACH trade day d, retrain strictly on days < d (zero look-ahead)
    days = sorted(clean["day"].unique())
    split_day_idx = max(7, int(len(days) * 0.55))
    test_days = [d for d in days[split_day_idx:] if len(clean[clean["day"] == d]) >= 18]

    soc_opt = capacity_mwh * 0.5
    soc_ml = capacity_mwh * 0.5
    soc_rule = capacity_mwh * 0.5

    pnls_opt: list[float] = []
    pnls_ml: list[float] = []
    pnls_rule: list[float] = []
    cyc_opt = cyc_ml = cyc_rule = 0.0
    daily_points: list[BessDailyPnlPoint] = []

    cum_opt = cum_ml = cum_rule = 0.0

    for d in test_days:
        hist_df = clean[clean["day"] < d]
        price_model = make_pipeline(StandardScaler(), Ridge(alpha=20.0))
        price_model.fit(hist_df[feat_cols].values, hist_df["price_eur_mwh"].values)

        sub = clean[clean["day"] == d].sort_values("hour")
        actual_p = sub["price_eur_mwh"].values
        ml_p = price_model.predict(sub[feat_cols].values)

        # Simple fixed rule signal: low signal at 02-04h & 13h, high signal at 08-09h & 18-20h
        hours = sub["hour"].values
        rule_signal = np.array(
            [10.0 if h in (2, 3, 4, 13) else (150.0 if h in (8, 9, 18, 19, 20) else 70.0) for h in hours]
        )

        p_opt, soc_opt, c_opt = _simulate_bess_day(
            actual_p, actual_p, capacity_mwh, power_mw, efficiency, fee_eur_mwh, degradation_eur_mwh, soc_opt
        )
        p_ml, soc_ml, c_ml = _simulate_bess_day(
            actual_p, ml_p, capacity_mwh, power_mw, efficiency, fee_eur_mwh, degradation_eur_mwh, soc_ml
        )
        p_rule, soc_rule, c_rule = _simulate_bess_day(
            actual_p, rule_signal, capacity_mwh, power_mw, efficiency, fee_eur_mwh, degradation_eur_mwh, soc_rule
        )

        pnls_opt.append(p_opt)
        pnls_ml.append(p_ml)
        pnls_rule.append(p_rule)
        cyc_opt += c_opt
        cyc_ml += c_ml
        cyc_rule += c_rule

        cum_opt += p_opt
        cum_ml += p_ml
        cum_rule += p_rule

        daily_points.append(
            BessDailyPnlPoint(
                trade_date=d,
                perfect_cum_eur=round(cum_opt, 2),
                ml_bot_cum_eur=round(cum_ml, 2),
                rule_bot_cum_eur=round(cum_rule, 2),
                avg_spread_eur_mwh=round(float(np.max(actual_p) - np.min(actual_p)), 2),
            )
        )

    perfect_total = float(sum(pnls_opt))
    scorecards = [
        _build_strategy_metrics("ml_bot", "ML-Prognose-Bot (Leak-Free)", pnls_ml, cyc_ml, perfect_total),
        _build_strategy_metrics("rule_bot", "Fester Zeitplan-Bot (Regel)", pnls_rule, cyc_rule, perfect_total),
        _build_strategy_metrics("perfect_foresight", "Perfect Foresight (Optimum)", pnls_opt, cyc_opt, perfect_total),
    ]

    result = BessSimulationResponse(
        capacity_mwh=capacity_mwh,
        power_mw=power_mw,
        efficiency_pct=round(efficiency * 100.0, 1),
        fee_eur_mwh=fee_eur_mwh,
        degradation_eur_mwh=degradation_eur_mwh,
        walk_forward=True,
        days_simulated=len(test_days),
        scorecards=scorecards,
        daily_pnl=daily_points,
    )
    _BESS_CACHE[cache_key] = result
    return result


def compute_weather_ablation(db: Session, allow_fallback: bool = True) -> WeatherAblationResponse:
    """Join Open-Meteo German weather with SMARD load and run an honest ablation: No-Weather vs With-Weather."""
    raw = _load_energy_price_df(db).dropna(subset=["load_mwh"]).reset_index(drop=True)
    if len(raw) < 120:
        return WeatherAblationResponse(
            weather_source="none",
            latest_temp_c=None,
            latest_wind_100m_kmh=None,
            latest_solar_rad_wm2=None,
            latest_residual_load_gw=None,
            mae_without_weather_gw=0.0,
            mae_with_weather_gw=0.0,
            improvement_pct=0.0,
            samples=0,
        )

    cache_key = (len(raw), str(raw["ts_utc"].max()))
    if cache_key in _WEATHER_CACHE:
        return _WEATHER_CACHE[cache_key]

    w_df, w_source = fetch_germany_weather_hourly(past_days=60, allow_fallback=allow_fallback)
    raw["ts_utc"] = pd.to_datetime(raw["ts_utc"], utc=True)
    w_df["ts_utc"] = pd.to_datetime(w_df["ts_utc"], utc=True)

    merged = pd.merge(raw, w_df, on="ts_utc", how="inner").sort_values("ts_utc").reset_index(drop=True)
    if len(merged) < 96:
        # Use fallback if timestamps didn't overlap
        w_df, w_source = fetch_germany_weather_hourly(past_days=60, allow_fallback=True)
        merged = pd.merge_asof(
            raw.sort_values("ts_utc"),
            w_df.sort_values("ts_utc"),
            on="ts_utc",
            direction="nearest",
        )

    ts = merged["ts_utc"]
    merged["hour_sin"] = np.sin(2 * math.pi * ts.dt.hour / 24.0)
    merged["hour_cos"] = np.cos(2 * math.pi * ts.dt.hour / 24.0)
    merged["dow_sin"] = np.sin(2 * math.pi * ts.dt.dayofweek / 7.0)
    merged["dow_cos"] = np.cos(2 * math.pi * ts.dt.dayofweek / 7.0)
    merged["is_wknd"] = (ts.dt.dayofweek >= 5).astype(float)
    merged["lag_24h"] = merged["load_mwh"].shift(24)
    merged["lag_168h"] = merged["load_mwh"].shift(168).fillna(merged["load_mwh"].shift(24))
    merged["base"] = 0.55 * merged["lag_168h"] + 0.45 * merged["lag_24h"]
    merged["residual_load_mwh"] = merged["load_mwh"] - (
        merged["solar_mwh"] + merged["wind_onshore_mwh"] + merged["wind_offshore_mwh"]
    )

    base_cols = ["hour_sin", "hour_cos", "dow_sin", "dow_cos", "is_wknd", "lag_24h", "lag_168h"]
    weather_cols = base_cols + ["temp_c", "wind_100m_kmh", "solar_rad_wm2"]
    feat = merged.dropna(subset=weather_cols + ["load_mwh"]).reset_index(drop=True)

    split = int(len(feat) * 0.75)
    tr, te = feat.iloc[:split], feat.iloc[split:]

    m_no = HistGradientBoostingRegressor(max_depth=5, learning_rate=0.06, max_iter=140, random_state=42)
    m_no.fit(tr[base_cols].values, tr["load_mwh"].values - tr["base"].values)
    p_no = te["base"].values + m_no.predict(te[base_cols].values)

    m_w = HistGradientBoostingRegressor(max_depth=5, learning_rate=0.06, max_iter=140, random_state=42)
    m_w.fit(tr[weather_cols].values, tr["load_mwh"].values - tr["base"].values)
    p_w = te["base"].values + m_w.predict(te[weather_cols].values)

    mae_no = float(np.mean(np.abs(te["load_mwh"].values - p_no))) / 1000.0
    mae_w = float(np.mean(np.abs(te["load_mwh"].values - p_w))) / 1000.0
    impr = ((mae_no - mae_w) / mae_no * 100.0) if mae_no > 0 else 0.0

    latest = feat.iloc[-1]
    res = WeatherAblationResponse(
        weather_source=w_source,
        latest_temp_c=round(float(latest["temp_c"]), 1),
        latest_wind_100m_kmh=round(float(latest["wind_100m_kmh"]), 1),
        latest_solar_rad_wm2=round(float(latest["solar_rad_wm2"]), 0),
        latest_residual_load_gw=round(float(latest["residual_load_mwh"]) / 1000.0, 2),
        mae_without_weather_gw=round(mae_no, 3),
        mae_with_weather_gw=round(mae_w, 3),
        improvement_pct=round(impr, 2),
        samples=len(te),
    )
    _WEATHER_CACHE[cache_key] = res
    return res
