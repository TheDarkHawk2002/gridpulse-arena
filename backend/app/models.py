from datetime import date, datetime

from sqlalchemy import BigInteger, Date, DateTime, Float, Integer, JSON, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class EnergyHourly(Base):
    __tablename__ = "energy_hourly"

    ts_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), primary_key=True)
    load_mwh: Mapped[float | None] = mapped_column(Float, nullable=True)
    official_forecast_mwh: Mapped[float | None] = mapped_column(Float, nullable=True)
    solar_mwh: Mapped[float | None] = mapped_column(Float, nullable=True)
    wind_onshore_mwh: Mapped[float | None] = mapped_column(Float, nullable=True)
    wind_offshore_mwh: Mapped[float | None] = mapped_column(Float, nullable=True)
    renewable_share_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    price_eur_mwh: Mapped[float | None] = mapped_column(Float, nullable=True)
    source: Mapped[str] = mapped_column(String(32), default="smard", nullable=False)
    ingested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class StockDaily(Base):
    __tablename__ = "stock_daily"

    trade_date: Mapped[date] = mapped_column(Date, primary_key=True)
    ticker: Mapped[str] = mapped_column(String(16), primary_key=True)
    company_name: Mapped[str] = mapped_column(String(100), nullable=False)
    sector_role: Mapped[str] = mapped_column(String(100), nullable=False)
    open_price: Mapped[float | None] = mapped_column(Float, nullable=True)
    close_price: Mapped[float] = mapped_column(Float, nullable=False)
    volume: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    return_1d_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    return_3d_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    ingested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class ModelPrediction(Base):
    __tablename__ = "model_predictions"

    ts_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), primary_key=True)
    model_name: Mapped[str] = mapped_column(String(64), primary_key=True)
    predicted_load_mwh: Mapped[float] = mapped_column(Float, nullable=False)
    actual_load_mwh: Mapped[float | None] = mapped_column(Float, nullable=True)
    abs_error_mwh: Mapped[float | None] = mapped_column(Float, nullable=True)
    trained_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class AnomalyEvent(Base):
    __tablename__ = "anomaly_events"
    __table_args__ = (UniqueConstraint("ts_utc", "event_type", name="uq_anomaly_ts_type"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ts_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False)
    metric_value: Mapped[float] = mapped_column(Float, nullable=False)
    threshold_value: Mapped[float] = mapped_column(Float, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class AgentRun(Base):
    __tablename__ = "agent_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    question: Mapped[str] = mapped_column(Text, nullable=False)
    mode: Mapped[str] = mapped_column(String(32), nullable=False)
    latency_ms: Mapped[int] = mapped_column(Integer, nullable=False)
    estimated_cost_usd: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    report_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
