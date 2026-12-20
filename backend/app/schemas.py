from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: str
    database: str
    energy_rows: int
    stock_rows: int
    anomaly_rows: int
    prediction_rows: int


class SyncResponse(BaseModel):
    energy_rows_upserted: int
    energy_source: str
    stock_rows_upserted: int
    stock_source: str
    anomalies_detected: int
    predictions_written: int
    duration_ms: int


class EnergyPoint(BaseModel):
    ts_utc: datetime
    load_mwh: float | None
    official_forecast_mwh: float | None
    ml_hgb_mwh: float | None = None
    ml_pytorch_mwh: float | None = None
    ml_ensemble_mwh: float | None = None
    ml_ridge_mwh: float | None = None
    solar_mwh: float | None
    wind_onshore_mwh: float | None
    wind_offshore_mwh: float | None
    renewable_share_pct: float | None
    price_eur_mwh: float | None


class ModelScorecard(BaseModel):
    model_name: str
    label: str
    mae_mwh: float
    rmse_mwh: float
    mape_pct: float
    p95_error_mwh: float = 0.0
    r2_score: float = 0.0
    samples: int
    beats_official_pct: float | None = None
    dm_p_value_vs_official: float | None = None


class FutureForecastPoint(BaseModel):
    ts_utc: datetime
    predicted_mwh: float
    pred_low_mwh: float
    pred_high_mwh: float


class KeyPredictions(BaseModel):
    next_peak_gw: float
    next_peak_ts_utc: datetime
    next_low_gw: float
    next_low_ts_utc: datetime
    avg_24h_gw: float
    latest_price_eur_mwh: float | None
    latest_renewables_pct: float | None
    grid_status: Literal["Entspannt", "Erhoehte Last", "Preisspitzen-Risiko"]


class EnergyMixSnapshot(BaseModel):
    solar_gw: float
    wind_onshore_gw: float
    wind_offshore_gw: float
    conventional_gw: float
    total_load_gw: float
    renewable_share_pct: float


class PriceHeatmapCell(BaseModel):
    day_idx: int
    day_label: str
    hour: int
    avg_price_eur_mwh: float
    avg_load_gw: float


class ArenaCompareResponse(BaseModel):
    points: list[EnergyPoint]
    future_24h: list[FutureForecastPoint] = []
    key_predictions: KeyPredictions | None = None
    energy_mix: EnergyMixSnapshot | None = None
    price_heatmap: list[PriceHeatmapCell] = []
    scorecards: list[ModelScorecard]
    winner: str
    summary_note: str


class AnomalyItem(BaseModel):
    ts_utc: datetime
    event_type: str
    severity: str
    metric_value: float
    threshold_value: float
    description: str


class StockImpactItem(BaseModel):
    ticker: str
    company_name: str
    sector_role: str
    latest_close: float
    corr_with_price: float | None
    corr_with_renewables: float | None
    avg_return_1d_after_price_spike: float | None
    avg_return_3d_after_price_spike: float | None
    avg_return_1d_after_dunkelflaute: float | None
    sample_spike_days: int
    sample_dunkelflaute_days: int
    signal_strength: Literal["schwach / Rauschen", "moderat", "auffaellig"]


class StockImpactResponse(BaseModel):
    items: list[StockImpactItem]
    aligned_days: int
    backtest_hit_rate_pct: float | None
    honest_conclusion: str
    disclaimer: str


class CsvAnalysisResponse(BaseModel):
    filename: str
    rows_parsed: int
    mae_baseline: float
    mae_ml_model: float
    improvement_pct: float
    preview: list[dict]
    note: str


class ToolTraceStep(BaseModel):
    step: int
    tool_name: str
    arguments: dict
    duration_ms: int
    result_summary: str


class StockImpactGuess(BaseModel):
    ticker: str
    company_name: str
    direction: Literal["leicht positiv", "neutral", "leicht negativ"]
    confidence: Literal["niedrig", "mittel"]
    rationale: str


class AgentRequest(BaseModel):
    question: str = Field(
        default="Analysiere die aktuellen Strompreis-Anomalien, vergleiche das ML-Modell mit der offiziellen Prognose und gib eine ehrliche Einschaetzung zum moeglichen Einfluss auf Energie-Aktien.",
        min_length=5,
        max_length=500,
    )


class AgentReport(BaseModel):
    question: str
    mode: Literal["openai_tool_agent", "local_tool_agent"]
    summary: str
    key_findings: list[str]
    stock_impact_guesses: list[StockImpactGuess]
    tool_trace: list[ToolTraceStep]
    latency_ms: int
    estimated_cost_usd: float
    disclaimer: str
    generated_at: datetime


class StockSeriesPoint(BaseModel):
    trade_date: date
    ticker: str
    close_price: float
    return_1d_pct: float | None
    avg_price_eur_mwh: float | None
    avg_renewable_share_pct: float | None


class BessStrategyScorecard(BaseModel):
    strategy_id: str
    label: str
    total_pnl_eur: float
    gross_pnl_eur: float = 0.0
    fee_cost_eur: float = 0.0
    degradation_cost_eur: float = 0.0
    annualized_keur_per_mw: float = 0.0
    capture_rate_pct: float
    sharpe_ratio: float
    sortino_ratio: float = 0.0
    max_drawdown_eur: float
    var_95_eur: float = 0.0
    cvar_95_eur: float = 0.0
    win_days_pct: float
    cycles_used: float


class BessDailyPnlPoint(BaseModel):
    trade_date: date
    perfect_cum_eur: float
    ml_bot_cum_eur: float
    rule_bot_cum_eur: float
    avg_spread_eur_mwh: float


class BessHourlyDispatchPoint(BaseModel):
    hour: int
    ts_utc: datetime
    price_eur_mwh: float
    ml_signal_eur_mwh: float
    ml_charge_mw: float
    ml_discharge_mw: float
    ml_net_mw: float
    ml_soc_pct: float
    opt_net_mw: float


class BessSimulationResponse(BaseModel):
    capacity_mwh: float
    power_mw: float
    efficiency_pct: float
    fee_eur_mwh: float
    degradation_eur_mwh: float = 8.0
    max_daily_cycles: float = 1.5
    optimizer_method: str = "HiGHS Linear Program (scipy.optimize.linprog)"
    walk_forward: bool = True
    days_simulated: int
    latest_day_date: date | None = None
    scorecards: list[BessStrategyScorecard]
    daily_pnl: list[BessDailyPnlPoint]
    latest_day_dispatch: list[BessHourlyDispatchPoint] = []


class WeatherAblationResponse(BaseModel):
    weather_source: str
    latest_temp_c: float | None
    latest_wind_100m_kmh: float | None
    latest_solar_rad_wm2: float | None
    latest_residual_load_gw: float | None
    mae_without_weather_gw: float
    mae_with_weather_gw: float
    improvement_pct: float
    samples: int


class AuditLogItem(BaseModel):
    id: int
    created_at: datetime
    mode: str
    latency_ms: int
    estimated_cost_usd: float
    question_preview: str


class OpsStatusResponse(BaseModel):
    feed_status: str
    freshness_hours: float
    missing_hours_pct: float
    total_energy_hours: int
    drift_status: str
    drift_ratio: float
    recent_7d_mae_gw: float
    baseline_mae_gw: float
    audit_log_total: int = 0
    audit_log: list[AuditLogItem]
