"""Energy Trading Desk routes: HiGHS LP BESS Arbitrage Simulator and Open-Meteo Weather Ablation."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db import get_db
from app.ml.battery_trading import compute_weather_ablation, run_bess_simulation
from app.schemas import BessSimulationResponse, WeatherAblationResponse

router = APIRouter(tags=["Trading Desk"])


@router.get("/api/trading/bess", response_model=BessSimulationResponse)
def trading_bess(
    capacity_mwh: float = Query(default=20.0, ge=5.0, le=200.0),
    power_mw: float = Query(default=10.0, ge=2.0, le=100.0),
    fee_eur_mwh: float = Query(default=2.0, ge=0.0, le=20.0),
    degradation_eur_mwh: float = Query(default=8.0, ge=0.0, le=30.0),
    max_daily_cycles: float = Query(default=1.5, ge=0.5, le=3.0),
    db: Session = Depends(get_db),
) -> BessSimulationResponse:
    return run_bess_simulation(
        db=db,
        capacity_mwh=capacity_mwh,
        power_mw=power_mw,
        efficiency=0.88,
        fee_eur_mwh=fee_eur_mwh,
        degradation_eur_mwh=degradation_eur_mwh,
        max_daily_cycles=max_daily_cycles,
    )


@router.get("/api/weather/ablation", response_model=WeatherAblationResponse)
def weather_ablation(db: Session = Depends(get_db)) -> WeatherAblationResponse:
    return compute_weather_ablation(db=db, allow_fallback=True)
