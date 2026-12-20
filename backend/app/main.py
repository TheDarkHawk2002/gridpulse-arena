from contextlib import asynccontextmanager
from datetime import timezone
import io
import os
import time

from fastapi import Depends, FastAPI, File, HTTPException, Query, Request, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
import numpy as np
import pandas as pd
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from sklearn.linear_model import Ridge
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.agent.analyst_agent import run_analyst_agent
from app.db import SessionLocal, get_db, init_db
from app.etl.pipeline import run_full_etl
from app.metrics import (
    AGENT_LATENCY_MS,
    AGENT_RUNS_TOTAL,
    DATA_FRESHNESS_HOURS,
    DB_ENERGY_ROWS,
    DB_STOCK_ROWS,
    HTTP_REQUEST_LATENCY_SECONDS,
    HTTP_REQUESTS_TOTAL,
    ML_BEST_MAE_MWH,
    MODEL_DRIFT_RATIO,
)
from app.ml.anomalies import detect_and_store_anomalies
from app.ml.battery_trading import compute_weather_ablation, run_bess_simulation
from app.ml.forecasting import compute_scorecards_from_db, forecast_next_24h, train_and_evaluate_models
from app.ml.stock_impact import compute_stock_event_study
from app.models import AnomalyEvent, EnergyHourly, ModelPrediction, StockDaily
from app.ops import compute_ops_status
from app.schemas import (
    AgentReport,
    AgentRequest,
    AnomalyItem,
    ArenaCompareResponse,
    BessSimulationResponse,
    CsvAnalysisResponse,
    EnergyPoint,
    HealthResponse,
    OpsStatusResponse,
    StockImpactResponse,
    StockSeriesPoint,
    SyncResponse,
    WeatherAblationResponse,
)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    if os.getenv("TESTING") == "1":
        yield
        return
    init_db()
    # Auto-bootstrap data on first startup if DB is empty so the UI is immediately rich
    db = SessionLocal()
    try:
        existing = db.execute(select(func.count(EnergyHourly.ts_utc))).scalar_one()
        if existing == 0:
            run_full_etl(db, allow_fallback=True)
            detect_and_store_anomalies(db)
            train_and_evaluate_models(db)
        else:
            # Ensure newly added ensemble & SMARD 411 forecast are synced on existing DB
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
        "ehrlicher Energie-zu-Aktien Event-Study-Monitor + Tool-Calling KI-Agent."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def prometheus_metrics_middleware(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    elapsed = time.perf_counter() - start
    path = request.url.path
    if path != "/metrics":
        HTTP_REQUESTS_TOTAL.labels(
            method=request.method, path=path, status=str(response.status_code)
        ).inc()
        HTTP_REQUEST_LATENCY_SECONDS.labels(path=path).observe(elapsed)
    return response


@app.get("/metrics", tags=["Observability"], include_in_schema=True)
def prometheus_metrics(db: Session = Depends(get_db)) -> Response:
    """Expose live Prometheus metrics for scraping (HTTP, DB gauges, ML MAE, AI Agent)."""
    DB_ENERGY_ROWS.set(db.execute(select(func.count(EnergyHourly.ts_utc))).scalar_one())
    DB_STOCK_ROWS.set(db.execute(select(func.count(StockDaily.ticker))).scalar_one())
    cards = compute_scorecards_from_db(db)
    if cards:
        ML_BEST_MAE_MWH.set(cards[0].mae_mwh)
    ops = compute_ops_status(db)
    DATA_FRESHNESS_HOURS.set(ops.freshness_hours)
    MODEL_DRIFT_RATIO.set(ops.drift_ratio)
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.get("/api/ops/status", response_model=OpsStatusResponse, tags=["Observability"])
def ops_status(db: Session = Depends(get_db)) -> OpsStatusResponse:
    return compute_ops_status(db)


@app.get("/api/health", response_model=HealthResponse, tags=["System"])
def health(db: Session = Depends(get_db)) -> HealthResponse:
    return HealthResponse(
        status="ok",
        database="connected",
        energy_rows=db.execute(select(func.count(EnergyHourly.ts_utc))).scalar_one(),
        stock_rows=db.execute(select(func.count(StockDaily.ticker))).scalar_one(),
        anomaly_rows=db.execute(select(func.count(AnomalyEvent.id))).scalar_one(),
        prediction_rows=db.execute(select(func.count(ModelPrediction.model_name))).scalar_one(),
    )


@app.post("/api/sync", response_model=SyncResponse, tags=["ETL"])
def sync_data(db: Session = Depends(get_db)) -> SyncResponse:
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


@app.get("/api/arena/compare", response_model=ArenaCompareResponse, tags=["ML Arena"])
def arena_compare(
    hours: int = Query(default=168, ge=24, le=720),
    db: Session = Depends(get_db),
) -> ArenaCompareResponse:
    energy_rows = (
        db.execute(select(EnergyHourly).order_by(EnergyHourly.ts_utc.desc()).limit(hours))
        .scalars()
        .all()
    )
    energy_rows.reverse()

    preds = db.execute(select(ModelPrediction)).scalars().all()
    pred_lookup: dict[tuple, float] = {}
    for p in preds:
        key_ts = p.ts_utc.replace(tzinfo=timezone.utc) if p.ts_utc.tzinfo is None else p.ts_utc
        pred_lookup[(key_ts, p.model_name)] = p.predicted_load_mwh

    points: list[EnergyPoint] = []
    for e in energy_rows:
        key_ts = e.ts_utc.replace(tzinfo=timezone.utc) if e.ts_utc.tzinfo is None else e.ts_utc
        points.append(
            EnergyPoint(
                ts_utc=key_ts,
                load_mwh=e.load_mwh,
                official_forecast_mwh=e.official_forecast_mwh,
                ml_hgb_mwh=pred_lookup.get((key_ts, "ml_hgb")),
                ml_pytorch_mwh=pred_lookup.get((key_ts, "ml_pytorch_mlp")),
                ml_ensemble_mwh=pred_lookup.get((key_ts, "ml_ensemble")),
                ml_ridge_mwh=pred_lookup.get((key_ts, "ml_ridge")),
                solar_mwh=e.solar_mwh,
                wind_onshore_mwh=e.wind_onshore_mwh,
                wind_offshore_mwh=e.wind_offshore_mwh,
                renewable_share_pct=e.renewable_share_pct,
                price_eur_mwh=e.price_eur_mwh,
            )
        )

    scorecards = compute_scorecards_from_db(db)
    future_24h, key_preds = forecast_next_24h(db)
    winner = scorecards[0].label if scorecards else "Noch kein Modell trainiert"
    note = "Chronologischer 75/25-Split ohne Data Leakage · +24h Zukunftsprognose mit 90%-Konfidenzband"
    return ArenaCompareResponse(
        points=points,
        future_24h=future_24h,
        key_predictions=key_preds,
        scorecards=scorecards,
        winner=winner,
        summary_note=note,
    )


@app.get("/api/anomalies", response_model=list[AnomalyItem], tags=["Anomalien"])
def list_anomalies(
    limit: int = Query(default=30, ge=1, le=200),
    db: Session = Depends(get_db),
) -> list[AnomalyItem]:
    rows = (
        db.execute(select(AnomalyEvent).order_by(AnomalyEvent.ts_utc.desc()).limit(limit))
        .scalars()
        .all()
    )
    return [
        AnomalyItem(
            ts_utc=r.ts_utc,
            event_type=r.event_type,
            severity=r.severity,
            metric_value=r.metric_value,
            threshold_value=r.threshold_value,
            description=r.description,
        )
        for r in rows
    ]


@app.get("/api/stocks/impact", response_model=StockImpactResponse, tags=["Aktien-Impact"])
def stocks_impact(db: Session = Depends(get_db)) -> StockImpactResponse:
    return compute_stock_event_study(db)


@app.get("/api/stocks/series", response_model=list[StockSeriesPoint], tags=["Aktien-Impact"])
def stocks_series(
    ticker: str = Query(default="RWE.DE"),
    db: Session = Depends(get_db),
) -> list[StockSeriesPoint]:
    stock_rows = (
        db.execute(
            select(StockDaily)
            .where(StockDaily.ticker == ticker)
            .order_by(StockDaily.trade_date.asc())
        )
        .scalars()
        .all()
    )
    energy_rows = db.execute(select(EnergyHourly)).scalars().all()
    if not stock_rows:
        return []

    daily_energy = {}
    if energy_rows:
        e_df = pd.DataFrame(
            [
                {
                    "trade_date": pd.to_datetime(r.ts_utc, utc=True).date(),
                    "price": r.price_eur_mwh,
                    "renew": r.renewable_share_pct,
                }
                for r in energy_rows
            ]
        )
        grouped = e_df.groupby("trade_date").mean(numeric_only=True)
        for dt, row in grouped.iterrows():
            daily_energy[dt] = (
                round(float(row["price"]), 2) if not pd.isna(row["price"]) else None,
                round(float(row["renew"]), 1) if not pd.isna(row["renew"]) else None,
            )

    out: list[StockSeriesPoint] = []
    for s in stock_rows:
        e_price, e_renew = daily_energy.get(s.trade_date, (None, None))
        out.append(
            StockSeriesPoint(
                trade_date=s.trade_date,
                ticker=s.ticker,
                close_price=s.close_price,
                return_1d_pct=s.return_1d_pct,
                avg_price_eur_mwh=e_price,
                avg_renewable_share_pct=e_renew,
            )
        )
    return out


@app.get("/api/trading/bess", response_model=BessSimulationResponse, tags=["Trading Desk"])
def trading_bess(
    capacity_mwh: float = Query(default=20.0, ge=5.0, le=200.0),
    power_mw: float = Query(default=10.0, ge=2.0, le=100.0),
    fee_eur_mwh: float = Query(default=2.0, ge=0.0, le=20.0),
    db: Session = Depends(get_db),
) -> BessSimulationResponse:
    return run_bess_simulation(
        db=db,
        capacity_mwh=capacity_mwh,
        power_mw=power_mw,
        efficiency=0.88,
        fee_eur_mwh=fee_eur_mwh,
    )


@app.get("/api/weather/ablation", response_model=WeatherAblationResponse, tags=["Trading Desk"])
def weather_ablation(db: Session = Depends(get_db)) -> WeatherAblationResponse:
    return compute_weather_ablation(db=db, allow_fallback=True)


@app.post("/api/agent/analyze", response_model=AgentReport, tags=["KI-Agent"])
def agent_analyze(req: AgentRequest, db: Session = Depends(get_db)) -> AgentReport:
    report = run_analyst_agent(db, req.question)
    AGENT_RUNS_TOTAL.labels(mode=report.mode).inc()
    AGENT_LATENCY_MS.observe(report.latency_ms)
    return report


@app.post("/api/csv/analyze", response_model=CsvAnalysisResponse, tags=["CSV-Demo"])
async def analyze_uploaded_csv(file: UploadFile = File(...)) -> CsvAnalysisResponse:
    """Upload any CSV with a numeric target column (e.g. load_mwh or value) to test Baseline vs. ML."""
    raw = await file.read()
    try:
        df = pd.read_csv(io.BytesIO(raw))
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"CSV konnte nicht gelesen werden: {exc}") from exc

    numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
    if not numeric_cols or len(df) < 12:
        raise HTTPException(
            status_code=400,
            detail="CSV benoetigt mindestens 12 Zeilen und eine numerische Spalte (z. B. load_mwh oder value).",
        )

    target_col = "load_mwh" if "load_mwh" in numeric_cols else numeric_cols[0]
    series = df[target_col].dropna().astype(float).reset_index(drop=True)
    if len(series) < 12:
        raise HTTPException(status_code=400, detail="Zu wenige gueltige numerische Werte.")

    work = pd.DataFrame(
        {
            "y": series,
            "lag1": series.shift(1),
            "lag2": series.shift(2),
            "lag3": series.shift(3),
            "roll3": series.shift(1).rolling(3).mean(),
        }
    ).dropna()

    split = max(4, int(len(work) * 0.7))
    train = work.iloc[:split]
    test = work.iloc[split:]
    if len(test) < 2:
        raise HTTPException(status_code=400, detail="Testfenster zu klein (bitte >= 15 Zeilen hochladen).")

    model = Ridge(alpha=1.0)
    model.fit(train[["lag1", "lag2", "lag3", "roll3"]], train["y"])
    preds = model.predict(test[["lag1", "lag2", "lag3", "roll3"]])

    mae_base = float(np.mean(np.abs(test["y"].values - test["lag1"].values)))
    mae_ml = float(np.mean(np.abs(test["y"].values - preds)))
    improvement = ((mae_base - mae_ml) / mae_base * 100.0) if mae_base > 0 else 0.0

    preview = [
        {
            "index": int(idx),
            "actual": round(float(act), 2),
            "baseline_lag1": round(float(base), 2),
            "ml_ridge": round(float(p), 2),
        }
        for idx, act, base, p in zip(
            test.index[:10], test["y"].values[:10], test["lag1"].values[:10], preds[:10]
        )
    ]

    return CsvAnalysisResponse(
        filename=file.filename or "upload.csv",
        rows_parsed=len(df),
        mae_baseline=round(mae_base, 2),
        mae_ml_model=round(mae_ml, 2),
        improvement_pct=round(improvement, 2),
        preview=preview,
        note=f"Zielspalte '{target_col}' chronologisch 70/30 gesplittet (Naive Lag-1 vs. Ridge Regression).",
    )
