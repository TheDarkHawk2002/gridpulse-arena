"""ML Forecast Arena, Anomalies, Stock Event Study, and CSV Sandbox routes."""

from __future__ import annotations

from datetime import timezone
import io

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.cache import BoundedLRUCache
from app.db import get_db
from app.ml.forecasting import compute_scorecards_from_db, forecast_next_24h
from app.ml.stock_impact import compute_stock_event_study
from app.models import AnomalyEvent, EnergyHourly, ModelPrediction, StockDaily
from app.schemas import (
    AnomalyItem,
    ArenaCompareResponse,
    CsvAnalysisResponse,
    EnergyMixSnapshot,
    EnergyPoint,
    PriceHeatmapCell,
    StockImpactResponse,
    StockSeriesPoint,
)

router = APIRouter()

_DAY_LABELS = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]
_HEATMAP_CACHE: BoundedLRUCache[tuple, list[PriceHeatmapCell]] = BoundedLRUCache(maxsize=4)


def _build_energy_mix(rows: list[EnergyHourly]) -> EnergyMixSnapshot | None:
    valid = [r for r in rows if r.load_mwh is not None and r.load_mwh > 0]
    if not valid:
        return None
    latest = valid[-1]
    solar = max(0.0, float(latest.solar_mwh or 0.0)) / 1000.0
    wind_on = max(0.0, float(latest.wind_onshore_mwh or 0.0)) / 1000.0
    wind_off = max(0.0, float(latest.wind_offshore_mwh or 0.0)) / 1000.0
    total = float(latest.load_mwh) / 1000.0
    renew = solar + wind_on + wind_off
    conv = max(0.0, total - renew)
    share = round((renew / total) * 100.0, 1) if total > 0 else 0.0
    return EnergyMixSnapshot(
        solar_gw=round(solar, 2),
        wind_onshore_gw=round(wind_on, 2),
        wind_offshore_gw=round(wind_off, 2),
        conventional_gw=round(conv, 2),
        total_load_gw=round(total, 2),
        renewable_share_pct=share,
    )


def _build_price_heatmap(db: Session) -> list[PriceHeatmapCell]:
    cnt, max_ts = db.execute(select(func.count(EnergyHourly.ts_utc), func.max(EnergyHourly.ts_utc))).one()
    cache_key = (int(cnt or 0), str(max_ts))
    cached = _HEATMAP_CACHE.get_item(cache_key)
    if cached is not None:
        return cached

    rows = db.execute(
        select(EnergyHourly.ts_utc, EnergyHourly.price_eur_mwh, EnergyHourly.load_mwh).where(
            EnergyHourly.price_eur_mwh.is_not(None), EnergyHourly.load_mwh.is_not(None)
        )
    ).all()
    if not rows:
        return []
    df = pd.DataFrame(
        [
            {
                "ts_utc": ts.replace(tzinfo=timezone.utc) if ts.tzinfo is None else ts,
                "price": price,
                "load": load,
            }
            for ts, price, load in rows
        ]
    )
    berlin = pd.to_datetime(df["ts_utc"], utc=True).dt.tz_convert("Europe/Berlin")
    df["dow"] = berlin.dt.dayofweek
    df["hour"] = berlin.dt.hour
    grp = df.groupby(["dow", "hour"], as_index=False).agg(price=("price", "mean"), load=("load", "mean"))
    cells = [
        PriceHeatmapCell(
            day_idx=int(row["dow"]),
            day_label=_DAY_LABELS[int(row["dow"])],
            hour=int(row["hour"]),
            avg_price_eur_mwh=round(float(row["price"]), 1),
            avg_load_gw=round(float(row["load"]) / 1000.0, 1),
        )
        for _, row in grp.iterrows()
    ]
    _HEATMAP_CACHE.set_item(cache_key, cells)
    return cells


@router.get("/api/arena/compare", response_model=ArenaCompareResponse, tags=["ML Arena"])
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
    energy_mix = _build_energy_mix(energy_rows)
    price_heatmap = _build_price_heatmap(db)
    winner = scorecards[0].label if scorecards else "Noch kein Modell trainiert"
    note = "75/25 Split · +24h Prognose · 90%-Band"
    return ArenaCompareResponse(
        points=points,
        future_24h=future_24h,
        key_predictions=key_preds,
        energy_mix=energy_mix,
        price_heatmap=price_heatmap,
        scorecards=scorecards,
        winner=winner,
        summary_note=note,
    )


@router.get("/api/anomalies", response_model=list[AnomalyItem], tags=["Anomalien"])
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


@router.get("/api/stocks/impact", response_model=StockImpactResponse, tags=["Aktien-Impact"])
def stocks_impact(db: Session = Depends(get_db)) -> StockImpactResponse:
    return compute_stock_event_study(db)


@router.get("/api/stocks/series", response_model=list[StockSeriesPoint], tags=["Aktien-Impact"])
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


MAX_CSV_BYTES = 2 * 1024 * 1024  # 2 MB DoS protection guard


@router.post("/api/csv/analyze", response_model=CsvAnalysisResponse, tags=["CSV-Demo"])
async def analyze_uploaded_csv(file: UploadFile = File(...)) -> CsvAnalysisResponse:
    """Upload any CSV with a numeric target column (e.g. load_mwh or value) to test Baseline vs. ML."""
    raw = await file.read(MAX_CSV_BYTES + 1)
    if len(raw) > MAX_CSV_BYTES:
        raise HTTPException(status_code=413, detail="CSV zu gross (Limit: 2 MB).")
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
