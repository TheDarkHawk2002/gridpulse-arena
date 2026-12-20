"""Battery Energy Storage System (BESS) Day-Ahead Arbitrage & P&L Simulator + Weather Ablation.

Uses an exact Linear Programming solver (HiGHS via scipy.optimize.linprog) for hourly dispatch
under realistic LFP physical constraints (SoC 10-90%, symmetric efficiency, max daily cycles,
LFP cycle degradation, trading fees, terminal SoC neutrality) inside an expanding Walk-Forward loop.
"""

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

from app.cache import BoundedLRUCache
from app.etl.weather_client import fetch_germany_weather_hourly
from app.ml.bess_lp import BessParams, solve_daily_bess_lp
from app.ml.holidays import is_german_holiday
from app.models import EnergyHourly
from app.schemas import (
    BessDailyPnlPoint,
    BessHourlyDispatchPoint,
    BessSimulationResponse,
    BessStrategyScorecard,
    WeatherAblationResponse,
)

_BESS_CACHE: BoundedLRUCache[tuple, BessSimulationResponse] = BoundedLRUCache(maxsize=32)
_WEATHER_CACHE: BoundedLRUCache[tuple, WeatherAblationResponse] = BoundedLRUCache(maxsize=8)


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


def _build_strategy_metrics(
    strategy_id: str,
    label: str,
    daily_pnls: list[float],
    total_cycles: float,
    perfect_pnl: float,
    power_mw: float,
    gross_pnl: float = 0.0,
    fee_cost: float = 0.0,
    deg_cost: float = 0.0,
) -> BessStrategyScorecard:
    arr = np.array(daily_pnls, dtype=float)
    total_pnl = float(np.sum(arr))
    n_days = max(1, len(arr))
    cum = np.cumsum(arr)
    peak = np.maximum.accumulate(np.insert(cum, 0, 0.0))[1:]
    drawdowns = peak - cum
    max_dd = float(np.max(drawdowns)) if len(drawdowns) > 0 else 0.0

    # EPEX Spot trades 365 days/year (incl. weekends & holidays!)
    std = float(np.std(arr, ddof=1)) if len(arr) > 1 else 0.0
    sharpe = (float(np.mean(arr)) / std * math.sqrt(365.0)) if std > 1e-6 else 0.0
    # Sortino ratio penalizes only downside volatility (ideal for asymmetric BESS arbitrage!)
    downside = np.minimum(arr, 0.0)
    down_rms = float(np.sqrt(np.mean(downside**2))) if len(arr) > 0 else 0.0
    sortino = (float(np.mean(arr)) / down_rms * math.sqrt(365.0)) if down_rms > 1e-6 else sharpe

    # Industry-standard BESS revenue KPI: kEUR / MW / year
    ann_keur_per_mw = (total_pnl / n_days * 365.0) / (max(power_mw, 0.1) * 1000.0)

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
        gross_pnl_eur=round(gross_pnl, 2),
        fee_cost_eur=round(fee_cost, 2),
        degradation_cost_eur=round(deg_cost, 2),
        annualized_keur_per_mw=round(ann_keur_per_mw, 1),
        capture_rate_pct=round(capture, 1),
        sharpe_ratio=round(sharpe, 2),
        sortino_ratio=round(min(99.9, sortino), 2),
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
    max_daily_cycles: float = 1.5,
) -> BessSimulationResponse:
    """Run expanding Walk-Forward ML price forecast + HiGHS LP BESS arbitrage backtest."""
    raw = _load_energy_price_df(db).dropna(subset=["price_eur_mwh", "load_mwh"]).reset_index(drop=True)
    if len(raw) < 168:
        return BessSimulationResponse(
            capacity_mwh=capacity_mwh,
            power_mw=power_mw,
            efficiency_pct=round(efficiency * 100, 1),
            fee_eur_mwh=fee_eur_mwh,
            degradation_eur_mwh=degradation_eur_mwh,
            max_daily_cycles=max_daily_cycles,
            walk_forward=True,
            days_simulated=0,
            latest_day_date=None,
            scorecards=[],
            daily_pnl=[],
            latest_day_dispatch=[],
        )

    cache_key = (
        len(raw),
        str(raw["ts_utc"].max()),
        capacity_mwh,
        power_mw,
        efficiency,
        fee_eur_mwh,
        degradation_eur_mwh,
        max_daily_cycles,
    )
    cached = _BESS_CACHE.get_item(cache_key)
    if cached is not None:
        return cached

    params = BessParams(
        capacity_mwh=capacity_mwh,
        power_mw=power_mw,
        efficiency=efficiency,
        fee_eur_mwh=fee_eur_mwh,
        degradation_eur_mwh=degradation_eur_mwh,
        max_daily_cycles=max_daily_cycles,
    )

    df = raw.copy()
    ts = pd.to_datetime(df["ts_utc"], utc=True)
    berlin_ts = ts.dt.tz_convert("Europe/Berlin")
    df["day"] = berlin_ts.dt.date
    df["hour"] = berlin_ts.dt.hour
    df["dow"] = berlin_ts.dt.dayofweek
    df["is_holiday"] = df["day"].map(is_german_holiday).astype(float)
    df["residual_load_mwh"] = df["load_mwh"] - (
        df["solar_mwh"] + df["wind_onshore_mwh"] + df["wind_offshore_mwh"]
    )

    # Strictly causal price features (lags >= 24h)
    df["p_lag24"] = df["price_eur_mwh"].shift(24)
    df["p_lag48"] = df["price_eur_mwh"].shift(48)
    df["p_lag168"] = df["price_eur_mwh"].shift(168).fillna(df["price_eur_mwh"].shift(24))
    df["p_roll24_mean"] = df["price_eur_mwh"].shift(24).rolling(24, min_periods=6).mean()
    df["res_lag24"] = df["residual_load_mwh"].shift(24)
    df["res_lag168"] = df["residual_load_mwh"].shift(168).fillna(df["residual_load_mwh"].shift(24))
    df["hour_sin"] = np.sin(2 * math.pi * df["hour"] / 24.0)
    df["hour_cos"] = np.cos(2 * math.pi * df["hour"] / 24.0)
    df["is_wknd"] = (df["dow"] >= 5).astype(float)

    feat_cols = [
        "p_lag24",
        "p_lag48",
        "p_lag168",
        "p_roll24_mean",
        "res_lag24",
        "res_lag168",
        "hour_sin",
        "hour_cos",
        "is_wknd",
        "is_holiday",
    ]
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
    gross_opt = gross_ml = gross_rule = 0.0
    fee_opt = fee_ml = fee_rule = 0.0
    deg_opt = deg_ml = deg_rule = 0.0
    daily_points: list[BessDailyPnlPoint] = []
    latest_dispatch: list[BessHourlyDispatchPoint] = []
    latest_day_date = None

    cum_opt = cum_ml = cum_rule = 0.0

    for idx, d in enumerate(test_days):
        hist_df = clean[clean["day"] < d]
        price_model = make_pipeline(StandardScaler(), Ridge(alpha=25.0))
        price_model.fit(hist_df[feat_cols].values, hist_df["price_eur_mwh"].values)

        sub = clean[clean["day"] == d].sort_values("ts_utc")
        actual_p = sub["price_eur_mwh"].values
        ml_p = price_model.predict(sub[feat_cols].values)

        # Fixed schedule rule signal (charges night/midday trough, discharges morning/evening peak)
        hours = sub["hour"].values
        rule_signal = np.array(
            [15.0 if h in (2, 3, 4, 13, 14) else (145.0 if h in (8, 9, 18, 19, 20) else 75.0) for h in hours]
        )

        # Solve exact HiGHS LP for all 3 strategies under identical physical constraints
        res_opt = solve_daily_bess_lp(actual_p, actual_p, params, soc_opt)
        res_ml = solve_daily_bess_lp(ml_p, actual_p, params, soc_ml)
        res_rule = solve_daily_bess_lp(rule_signal, actual_p, params, soc_rule)

        soc_opt = res_opt.soc_end_mwh
        soc_ml = res_ml.soc_end_mwh
        soc_rule = res_rule.soc_end_mwh

        pnls_opt.append(res_opt.pnl_eur)
        pnls_ml.append(res_ml.pnl_eur)
        pnls_rule.append(res_rule.pnl_eur)
        cyc_opt += res_opt.cycles_used
        cyc_ml += res_ml.cycles_used
        cyc_rule += res_rule.cycles_used
        gross_opt += res_opt.gross_arbitrage_eur
        gross_ml += res_ml.gross_arbitrage_eur
        gross_rule += res_rule.gross_arbitrage_eur
        fee_opt += res_opt.fee_cost_eur
        fee_ml += res_ml.fee_cost_eur
        fee_rule += res_rule.fee_cost_eur
        deg_opt += res_opt.degradation_cost_eur
        deg_ml += res_ml.degradation_cost_eur
        deg_rule += res_rule.degradation_cost_eur

        cum_opt += res_opt.pnl_eur
        cum_ml += res_ml.pnl_eur
        cum_rule += res_rule.pnl_eur

        daily_points.append(
            BessDailyPnlPoint(
                trade_date=d,
                perfect_cum_eur=round(cum_opt, 2),
                ml_bot_cum_eur=round(cum_ml, 2),
                rule_bot_cum_eur=round(cum_rule, 2),
                avg_spread_eur_mwh=round(float(np.max(actual_p) - np.min(actual_p)), 2),
            )
        )

        # Capture the latest complete day's 24h LP schedule & SoC trajectory for UI inspection
        if idx == len(test_days) - 1:
            latest_day_date = d
            ts_list = sub["ts_utc"].tolist()
            for t in range(len(actual_p)):
                ml_c = float(res_ml.charge_mw[t])
                ml_d = float(res_ml.discharge_mw[t])
                opt_net = float(res_opt.discharge_mw[t] - res_opt.charge_mw[t])
                latest_dispatch.append(
                    BessHourlyDispatchPoint(
                        hour=int(hours[t]),
                        ts_utc=ts_list[t].to_pydatetime() if hasattr(ts_list[t], "to_pydatetime") else ts_list[t],
                        price_eur_mwh=round(float(actual_p[t]), 2),
                        ml_signal_eur_mwh=round(float(ml_p[t]), 2),
                        ml_charge_mw=round(ml_c, 2),
                        ml_discharge_mw=round(ml_d, 2),
                        ml_net_mw=round(ml_d - ml_c, 2),
                        ml_soc_pct=round(float(res_ml.soc_pct_trajectory[t]), 1),
                        opt_net_mw=round(opt_net, 2),
                    )
                )

    perfect_total = float(sum(pnls_opt))
    scorecards = [
        _build_strategy_metrics("ml_bot", "ML-Prognose + HiGHS LP", pnls_ml, cyc_ml, perfect_total, power_mw, gross_ml, fee_ml, deg_ml),
        _build_strategy_metrics("rule_bot", "Fester Zeitplan (Regel)", pnls_rule, cyc_rule, perfect_total, power_mw, gross_rule, fee_rule, deg_rule),
        _build_strategy_metrics("perfect_foresight", "Perfect Foresight (Optimum)", pnls_opt, cyc_opt, perfect_total, power_mw, gross_opt, fee_opt, deg_opt),
    ]

    result = BessSimulationResponse(
        capacity_mwh=capacity_mwh,
        power_mw=power_mw,
        efficiency_pct=round(efficiency * 100.0, 1),
        fee_eur_mwh=fee_eur_mwh,
        degradation_eur_mwh=degradation_eur_mwh,
        max_daily_cycles=max_daily_cycles,
        walk_forward=True,
        days_simulated=len(test_days),
        latest_day_date=latest_day_date,
        scorecards=scorecards,
        daily_pnl=daily_points,
        latest_day_dispatch=latest_dispatch,
    )
    _BESS_CACHE.set_item(cache_key, result)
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
    cached_w = _WEATHER_CACHE.get_item(cache_key)
    if cached_w is not None:
        return cached_w

    w_df, w_source = fetch_germany_weather_hourly(past_days=60, allow_fallback=allow_fallback)
    raw["ts_utc"] = pd.to_datetime(raw["ts_utc"], utc=True)
    w_df["ts_utc"] = pd.to_datetime(w_df["ts_utc"], utc=True)

    merged = pd.merge(raw, w_df, on="ts_utc", how="inner").sort_values("ts_utc").reset_index(drop=True)
    if len(merged) < 96:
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
    _WEATHER_CACHE.set_item(cache_key, res)
    return res
