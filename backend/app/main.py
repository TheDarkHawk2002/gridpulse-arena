"""GridPulse Arena FastAPI application entrypoint."""

from __future__ import annotations

from contextlib import asynccontextmanager
import os
import time

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import func, select

from app.config import settings
from app.db import SessionLocal, init_db
from app.etl.pipeline import run_full_etl
from app.metrics import HTTP_REQUEST_LATENCY_SECONDS, HTTP_REQUESTS_TOTAL
from app.ml.anomalies import detect_and_store_anomalies
from app.ml.forecasting import train_and_evaluate_models
from app.models import EnergyHourly, ModelPrediction
from app.routers import arena, ops, trading


@asynccontextmanager
async def lifespan(_app: FastAPI):
    if os.getenv("TESTING") == "1":
        yield
        return
    init_db()
    db = SessionLocal()
    try:
        existing = db.execute(select(func.count(EnergyHourly.ts_utc))).scalar_one()
        if existing == 0:
            run_full_etl(db, allow_fallback=True)
            detect_and_store_anomalies(db)
            train_and_evaluate_models(db)
        else:
            has_ensemble = (
                db.execute(
                    select(func.count(ModelPrediction.model_name)).where(
                        ModelPrediction.model_name == "ml_ensemble"
                    )
                ).scalar_one()
                > 0
            )
            if not has_ensemble:
                run_full_etl(db, allow_fallback=True)
                detect_and_store_anomalies(db)
                train_and_evaluate_models(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title="GridPulse Arena API",
    description=(
        "Echte deutsche Energiedaten (SMARD) + ML-Prognose-Duell + "
        "HiGHS LP BESS Trading Desk + ehrliche Energie-Aktien-Analyse + KI-Agent."
    ),
    version="1.2.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)


@app.middleware("http")
async def prometheus_metrics_middleware(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    elapsed = time.perf_counter() - start
    response.headers["X-Process-Time-Ms"] = f"{elapsed * 1000.0:.1f}"
    path = request.url.path
    if path != "/metrics":
        HTTP_REQUESTS_TOTAL.labels(
            method=request.method, path=path, status=str(response.status_code)
        ).inc()
        HTTP_REQUEST_LATENCY_SECONDS.labels(path=path).observe(elapsed)
    return response


app.include_router(ops.router)
app.include_router(arena.router)
app.include_router(trading.router)
