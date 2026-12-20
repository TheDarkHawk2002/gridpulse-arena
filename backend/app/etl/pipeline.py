from datetime import datetime, timezone
import time

import pandas as pd
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from app.config import settings
from app.etl.smard_client import fetch_smard_hourly
from app.etl.stocks_client import fetch_stock_daily
from app.models import EnergyHourly, StockDaily


def _clean_float(val) -> float | None:
    if val is None or pd.isna(val):
        return None
    return float(val)


def upsert_energy_df(db: Session, df: pd.DataFrame) -> int:
    """Bulk idempotent UPSERT (PostgreSQL / SQLite ON CONFLICT DO UPDATE) — ~10x faster than row-by-row merge."""
    records = []
    for row in df.to_dict(orient="records"):
        ts = row["ts_utc"]
        if isinstance(ts, pd.Timestamp):
            ts = ts.to_pydatetime()
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)
        records.append(
            {
                "ts_utc": ts,
                "load_mwh": _clean_float(row.get("load_mwh")),
                "official_forecast_mwh": _clean_float(row.get("official_forecast_mwh")),
                "solar_mwh": _clean_float(row.get("solar_mwh")),
                "wind_onshore_mwh": _clean_float(row.get("wind_onshore_mwh")),
                "wind_offshore_mwh": _clean_float(row.get("wind_offshore_mwh")),
                "renewable_share_pct": _clean_float(row.get("renewable_share_pct")),
                "price_eur_mwh": _clean_float(row.get("price_eur_mwh")),
                "source": str(row.get("source", "smard_live")),
            }
        )
    if not records:
        return 0

    dialect = db.bind.dialect.name if db.bind is not None else ""
    update_cols = [
        "load_mwh",
        "official_forecast_mwh",
        "solar_mwh",
        "wind_onshore_mwh",
        "wind_offshore_mwh",
        "renewable_share_pct",
        "price_eur_mwh",
        "source",
    ]
    if dialect in ("postgresql", "sqlite"):
        insert_fn = pg_insert if dialect == "postgresql" else sqlite_insert
        batch_size = 500
        for i in range(0, len(records), batch_size):
            stmt = insert_fn(EnergyHourly).values(records[i : i + batch_size])
            stmt = stmt.on_conflict_do_update(
                index_elements=["ts_utc"],
                set_={c: getattr(stmt.excluded, c) for c in update_cols},
            )
            db.execute(stmt)
    else:
        for rec in records:
            db.merge(EnergyHourly(**rec))
    db.commit()
    return len(records)


def upsert_stock_df(db: Session, df: pd.DataFrame) -> int:
    records = []
    for row in df.to_dict(orient="records"):
        td = row["trade_date"]
        if isinstance(td, datetime):
            td = td.date()
        records.append(
            {
                "trade_date": td,
                "ticker": str(row["ticker"]),
                "company_name": str(row["company_name"]),
                "sector_role": str(row["sector_role"]),
                "open_price": _clean_float(row.get("open_price")),
                "close_price": float(row["close_price"]),
                "volume": int(row["volume"]) if row.get("volume") is not None and not pd.isna(row["volume"]) else None,
                "return_1d_pct": _clean_float(row.get("return_1d_pct")),
                "return_3d_pct": _clean_float(row.get("return_3d_pct")),
            }
        )
    if not records:
        return 0

    dialect = db.bind.dialect.name if db.bind is not None else ""
    update_cols = ["company_name", "sector_role", "open_price", "close_price", "volume", "return_1d_pct", "return_3d_pct"]
    if dialect in ("postgresql", "sqlite"):
        insert_fn = pg_insert if dialect == "postgresql" else sqlite_insert
        batch_size = 500
        for i in range(0, len(records), batch_size):
            stmt = insert_fn(StockDaily).values(records[i : i + batch_size])
            stmt = stmt.on_conflict_do_update(
                index_elements=["trade_date", "ticker"],
                set_={c: getattr(stmt.excluded, c) for c in update_cols},
            )
            db.execute(stmt)
    else:
        for rec in records:
            db.merge(StockDaily(**rec))
    db.commit()
    return len(records)


def run_full_etl(db: Session, allow_fallback: bool = True) -> dict:
    started = time.perf_counter()
    energy_df, energy_source = fetch_smard_hourly(
        weeks=settings.smard_weeks_to_fetch, allow_fallback=allow_fallback
    )
    stock_df, stock_source = fetch_stock_daily(
        days=settings.stock_days_to_fetch, allow_fallback=allow_fallback
    )
    energy_count = upsert_energy_df(db, energy_df)
    stock_count = upsert_stock_df(db, stock_df)
    elapsed_ms = int((time.perf_counter() - started) * 1000)
    return {
        "energy_rows_upserted": energy_count,
        "energy_source": energy_source,
        "stock_rows_upserted": stock_count,
        "stock_source": stock_source,
        "etl_ms": elapsed_ms,
    }
