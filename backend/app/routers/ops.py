"""System health, ETL sync, Observability (/metrics, /api/ops/status), and AI Analyst Agent routes."""

from __future__ import annotations

import os
import time

from fastapi import APIRouter, Depends, HTTPException, Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.agent.analyst_agent import run_analyst_agent
from app.db import get_db
from app.etl.pipeline import run_full_etl
from app.metrics import (
    AGENT_LATENCY_MS,
    AGENT_RUNS_TOTAL,
    DATA_FRESHNESS_HOURS,
    DB_ENERGY_ROWS,
    DB_STOCK_ROWS,
    ML_BEST_MAE_MWH,
    MODEL_DRIFT_RATIO,
)
from app.ml.anomalies import detect_and_store_anomalies
from app.ml.forecasting import compute_scorecards_from_db, train_and_evaluate_models
from app.models import AnomalyEvent, EnergyHourly, ModelPrediction, StockDaily
from app.ops import compute_ops_status
from app.schemas import AgentReport, AgentRequest, HealthResponse, OpsStatusResponse, SyncResponse

router = APIRouter()
_LAST_SYNC_MONO: float = 0.0
_SYNC_COOLDOWN_SEC: float = 10.0


@router.get("/metrics", tags=["Observability"], include_in_schema=True)
def prometheus_metrics(db: Session = Depends(get_db)) -> Response:
    """Expose live Prometheus metrics for scraping (HTTP, DB gauges, ML MAE, Drift, AI Agent)."""
    DB_ENERGY_ROWS.set(db.execute(select(func.count(EnergyHourly.ts_utc))).scalar_one())
    DB_STOCK_ROWS.set(db.execute(select(func.count(StockDaily.ticker))).scalar_one())
    cards = compute_scorecards_from_db(db)
    if cards:
        ML_BEST_MAE_MWH.set(cards[0].mae_mwh)
    ops = compute_ops_status(db)
    DATA_FRESHNESS_HOURS.set(ops.freshness_hours)
    MODEL_DRIFT_RATIO.set(ops.drift_ratio)
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)


@router.get("/api/ops/status", response_model=OpsStatusResponse, tags=["Observability"])
def ops_status(db: Session = Depends(get_db)) -> OpsStatusResponse:
    return compute_ops_status(db)


@router.get("/api/health", response_model=HealthResponse, tags=["System"])
def health(db: Session = Depends(get_db)) -> HealthResponse:
    return HealthResponse(
        status="ok",
        database="connected",
        energy_rows=db.execute(select(func.count(EnergyHourly.ts_utc))).scalar_one(),
        stock_rows=db.execute(select(func.count(StockDaily.ticker))).scalar_one(),
        anomaly_rows=db.execute(select(func.count(AnomalyEvent.id))).scalar_one(),
        prediction_rows=db.execute(select(func.count(ModelPrediction.model_name))).scalar_one(),
    )


@router.post("/api/sync", response_model=SyncResponse, tags=["ETL"])
def sync_data(db: Session = Depends(get_db)) -> SyncResponse:
    global _LAST_SYNC_MONO
    now_m = time.monotonic()
    if os.getenv("TESTING") != "1" and (now_m - _LAST_SYNC_MONO) < _SYNC_COOLDOWN_SEC:
        raise HTTPException(status_code=429, detail="Sync-Cooldown aktiv (bitte kurz warten).")
    _LAST_SYNC_MONO = now_m
    t0 = time.perf_counter()
    etl_res = run_full_etl(db, allow_fallback=True)
    anomalies_count = detect_and_store_anomalies(db)
    ml_res = train_and_evaluate_models(db)
    return SyncResponse(
        energy_rows_upserted=etl_res["energy_rows_upserted"],
        energy_source=etl_res["energy_source"],
        stock_rows_upserted=etl_res["stock_rows_upserted"],
        stock_source=etl_res["stock_source"],
        anomalies_detected=anomalies_count,
        predictions_written=ml_res["predictions_written"],
        duration_ms=int((time.perf_counter() - t0) * 1000),
    )


@router.post("/api/agent/analyze", response_model=AgentReport, tags=["KI-Agent"])
def agent_analyze(req: AgentRequest, db: Session = Depends(get_db)) -> AgentReport:
    report = run_analyst_agent(db, req.question)
    AGENT_RUNS_TOTAL.labels(mode=report.mode).inc()
    AGENT_LATENCY_MS.observe(report.latency_ms)
    return report
