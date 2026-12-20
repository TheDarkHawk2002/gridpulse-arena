from prometheus_client import Counter, Gauge, Histogram

HTTP_REQUESTS_TOTAL = Counter(
    "gridpulse_http_requests_total",
    "Total HTTP requests served by GridPulse Arena API",
    ["method", "path", "status"],
)

HTTP_REQUEST_LATENCY_SECONDS = Histogram(
    "gridpulse_http_request_latency_seconds",
    "HTTP request latency in seconds",
    ["path"],
)

AGENT_RUNS_TOTAL = Counter(
    "gridpulse_agent_runs_total",
    "Total AI analyst agent executions",
    ["mode"],
)

AGENT_LATENCY_MS = Histogram(
    "gridpulse_agent_latency_ms",
    "AI analyst agent execution latency in milliseconds",
    buckets=(10, 25, 50, 100, 250, 500, 1000, 2500, 5000),
)

DB_ENERGY_ROWS = Gauge("gridpulse_db_energy_rows", "Current hourly energy rows in PostgreSQL")
DB_STOCK_ROWS = Gauge("gridpulse_db_stock_rows", "Current daily stock rows in PostgreSQL")
ML_BEST_MAE_MWH = Gauge("gridpulse_ml_best_mae_mwh", "Best chronological test-set MAE in MWh")
DATA_FRESHNESS_HOURS = Gauge("gridpulse_data_freshness_hours", "Hours since latest SMARD energy timestamp")
MODEL_DRIFT_RATIO = Gauge("gridpulse_model_drift_ratio", "Recent 72h MAE divided by baseline MAE")
