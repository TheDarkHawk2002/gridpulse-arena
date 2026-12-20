const API_BASE = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

export interface HealthResponse {
  status: string;
  database: string;
  energy_rows: number;
  stock_rows: number;
  anomaly_rows: number;
  prediction_rows: number;
}

export interface EnergyPoint {
  ts_utc: string;
  load_mwh: number | null;
  official_forecast_mwh: number | null;
  ml_hgb_mwh: number | null;
  ml_pytorch_mwh: number | null;
  ml_ensemble_mwh: number | null;
  ml_ridge_mwh: number | null;
  solar_mwh: number | null;
  wind_onshore_mwh: number | null;
  wind_offshore_mwh: number | null;
  renewable_share_pct: number | null;
  price_eur_mwh: number | null;
}

export interface ModelScorecard {
  model_name: string;
  label: string;
  mae_mwh: number;
  rmse_mwh: number;
  mape_pct: number;
  p95_error_mwh: number;
  r2_score: number;
  samples: number;
  beats_official_pct: number | null;
  dm_p_value_vs_official: number | null;
}

export interface FutureForecastPoint {
  ts_utc: string;
  predicted_mwh: number;
  pred_low_mwh: number;
  pred_high_mwh: number;
}

export interface KeyPredictions {
  next_peak_gw: number;
  next_peak_ts_utc: string;
  next_low_gw: number;
  next_low_ts_utc: string;
  avg_24h_gw: number;
  latest_price_eur_mwh: number | null;
  latest_renewables_pct: number | null;
  grid_status: "Entspannt" | "Erhoehte Last" | "Preisspitzen-Risiko";
}

export interface EnergyMixSnapshot {
  solar_gw: number;
  wind_onshore_gw: number;
  wind_offshore_gw: number;
  conventional_gw: number;
  total_load_gw: number;
  renewable_share_pct: number;
}

export interface PriceHeatmapCell {
  day_idx: number;
  day_label: string;
  hour: number;
  avg_price_eur_mwh: number;
  avg_load_gw: number;
}

export interface ArenaCompareResponse {
  points: EnergyPoint[];
  future_24h: FutureForecastPoint[];
  key_predictions: KeyPredictions | null;
  energy_mix: EnergyMixSnapshot | null;
  price_heatmap: PriceHeatmapCell[];
  scorecards: ModelScorecard[];
  winner: string;
  summary_note: string;
}

export interface AnomalyItem {
  ts_utc: string;
  event_type: string;
  severity: string;
  metric_value: number;
  threshold_value: number;
  description: string;
}

export interface StockImpactItem {
  ticker: string;
  company_name: string;
  sector_role: string;
  latest_close: number;
  corr_with_price: number | null;
  corr_with_renewables: number | null;
  avg_return_1d_after_price_spike: number | null;
  avg_return_3d_after_price_spike: number | null;
  avg_return_1d_after_dunkelflaute: number | null;
  sample_spike_days: number;
  sample_dunkelflaute_days: number;
  signal_strength: string;
}

export interface StockImpactResponse {
  items: StockImpactItem[];
  aligned_days: number;
  backtest_hit_rate_pct: number | null;
  honest_conclusion: string;
  disclaimer: string;
}

export interface StockSeriesPoint {
  trade_date: string;
  ticker: string;
  close_price: number;
  return_1d_pct: number | null;
  avg_price_eur_mwh: number | null;
  avg_renewable_share_pct: number | null;
}

export interface ToolTraceStep {
  step: number;
  tool_name: string;
  arguments: Record<string, unknown>;
  duration_ms: number;
  result_summary: string;
}

export interface StockImpactGuess {
  ticker: string;
  company_name: string;
  direction: "leicht positiv" | "neutral" | "leicht negativ";
  confidence: "niedrig" | "mittel";
  rationale: string;
}

export interface AgentReport {
  question: string;
  mode: string;
  summary: string;
  key_findings: string[];
  stock_impact_guesses: StockImpactGuess[];
  tool_trace: ToolTraceStep[];
  latency_ms: number;
  estimated_cost_usd: number;
  disclaimer: string;
  generated_at: string;
}

export interface CsvAnalysisResponse {
  filename: string;
  rows_parsed: number;
  mae_baseline: number;
  mae_ml_model: number;
  improvement_pct: number;
  preview: Array<{
    index: number;
    actual: number;
    baseline_lag1: number;
    ml_ridge: number;
  }>;
  note: string;
}

export interface BessStrategyScorecard {
  strategy_id: string;
  label: string;
  total_pnl_eur: number;
  gross_pnl_eur: number;
  fee_cost_eur: number;
  degradation_cost_eur: number;
  annualized_keur_per_mw: number;
  capture_rate_pct: number;
  sharpe_ratio: number;
  sortino_ratio: number;
  max_drawdown_eur: number;
  var_95_eur: number;
  cvar_95_eur: number;
  win_days_pct: number;
  cycles_used: number;
}

export interface BessDailyPnlPoint {
  trade_date: string;
  perfect_cum_eur: number;
  ml_bot_cum_eur: number;
  rule_bot_cum_eur: number;
  avg_spread_eur_mwh: number;
}

export interface BessHourlyDispatchPoint {
  hour: number;
  ts_utc: string;
  price_eur_mwh: number;
  ml_signal_eur_mwh: number;
  ml_charge_mw: number;
  ml_discharge_mw: number;
  ml_net_mw: number;
  ml_soc_pct: number;
  opt_net_mw: number;
}

export interface BessSimulationResponse {
  capacity_mwh: number;
  power_mw: number;
  efficiency_pct: number;
  fee_eur_mwh: number;
  degradation_eur_mwh: number;
  max_daily_cycles: number;
  optimizer_method: string;
  walk_forward: boolean;
  days_simulated: number;
  latest_day_date: string | null;
  scorecards: BessStrategyScorecard[];
  daily_pnl: BessDailyPnlPoint[];
  latest_day_dispatch: BessHourlyDispatchPoint[];
}

export interface WeatherAblationResponse {
  weather_source: string;
  latest_temp_c: number | null;
  latest_wind_100m_kmh: number | null;
  latest_solar_rad_wm2: number | null;
  latest_residual_load_gw: number | null;
  mae_without_weather_gw: number;
  mae_with_weather_gw: number;
  improvement_pct: number;
  samples: number;
}

export interface AuditLogItem {
  id: number;
  created_at: string;
  mode: string;
  latency_ms: number;
  estimated_cost_usd: number;
  question_preview: string;
}

export interface OpsStatusResponse {
  feed_status: string;
  freshness_hours: number;
  missing_hours_pct: number;
  total_energy_hours: number;
  drift_status: string;
  drift_ratio: number;
  recent_7d_mae_gw: number;
  baseline_mae_gw: number;
  audit_log_total?: number;
  audit_log: AuditLogItem[];
}

async function fetchJson<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, init);
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`HTTP ${res.status}: ${text}`);
  }
  return res.json() as Promise<T>;
}

export const api = {
  baseUrl: API_BASE,
  health: () => fetchJson<HealthResponse>("/api/health"),
  sync: () => fetchJson("/api/sync", { method: "POST" }),
  arenaCompare: (hours: number) => fetchJson<ArenaCompareResponse>(`/api/arena/compare?hours=${hours}`),
  anomalies: (limit = 60) => fetchJson<AnomalyItem[]>(`/api/anomalies?limit=${limit}`),
  stocksImpact: () => fetchJson<StockImpactResponse>("/api/stocks/impact"),
  stocksSeries: (ticker: string) =>
    fetchJson<StockSeriesPoint[]>(`/api/stocks/series?ticker=${encodeURIComponent(ticker)}`),
  tradingBess: (capacityMwh: number, feeEurMwh: number, degradationEurMwh = 8, maxDailyCycles = 1.5) =>
    fetchJson<BessSimulationResponse>(
      `/api/trading/bess?capacity_mwh=${capacityMwh}&power_mw=${Math.round(capacityMwh / 2)}&fee_eur_mwh=${feeEurMwh}&degradation_eur_mwh=${degradationEurMwh}&max_daily_cycles=${maxDailyCycles}`
    ),
  weatherAblation: () => fetchJson<WeatherAblationResponse>("/api/weather/ablation"),
  opsStatus: () => fetchJson<OpsStatusResponse>("/api/ops/status"),
  runAgent: (question: string) =>
    fetchJson<AgentReport>("/api/agent/analyze", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question }),
    }),
  analyzeCsv: async (file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return fetchJson<CsvAnalysisResponse>("/api/csv/analyze", { method: "POST", body: fd });
  },
};
