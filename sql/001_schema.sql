-- GridPulse Arena - Relationales PostgreSQL-Schema
-- Normalisierte Speicherung fuer stuendliche deutsche Energiedaten (SMARD),
-- taegliche Energie-/Industrie-Aktienkurse, ML-Prognosen, Anomalien & Agent-Traces.

CREATE TABLE IF NOT EXISTS energy_hourly (
    ts_utc              TIMESTAMPTZ PRIMARY KEY,
    load_mwh            DOUBLE PRECISION,
    official_forecast_mwh DOUBLE PRECISION,
    solar_mwh           DOUBLE PRECISION,
    wind_onshore_mwh    DOUBLE PRECISION,
    wind_offshore_mwh   DOUBLE PRECISION,
    renewable_share_pct DOUBLE PRECISION,
    price_eur_mwh       DOUBLE PRECISION,
    source              TEXT NOT NULL DEFAULT 'smard',
    ingested_at         TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_energy_hourly_ts ON energy_hourly (ts_utc DESC);
CREATE INDEX IF NOT EXISTS idx_energy_hourly_price ON energy_hourly (price_eur_mwh);

CREATE TABLE IF NOT EXISTS stock_daily (
    trade_date          DATE NOT NULL,
    ticker              TEXT NOT NULL,
    company_name        TEXT NOT NULL,
    sector_role         TEXT NOT NULL,
    open_price          DOUBLE PRECISION,
    close_price         DOUBLE PRECISION NOT NULL,
    volume              BIGINT,
    return_1d_pct       DOUBLE PRECISION,
    return_3d_pct       DOUBLE PRECISION,
    ingested_at         TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (trade_date, ticker)
);

CREATE INDEX IF NOT EXISTS idx_stock_daily_ticker_date ON stock_daily (ticker, trade_date DESC);

CREATE TABLE IF NOT EXISTS model_predictions (
    ts_utc              TIMESTAMPTZ NOT NULL,
    model_name          TEXT NOT NULL,
    predicted_load_mwh  DOUBLE PRECISION NOT NULL,
    actual_load_mwh     DOUBLE PRECISION,
    abs_error_mwh       DOUBLE PRECISION,
    trained_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (ts_utc, model_name)
);

CREATE INDEX IF NOT EXISTS idx_model_predictions_model_ts ON model_predictions (model_name, ts_utc DESC);

CREATE TABLE IF NOT EXISTS anomaly_events (
    id                  SERIAL PRIMARY KEY,
    ts_utc              TIMESTAMPTZ NOT NULL,
    event_type          TEXT NOT NULL,
    severity            TEXT NOT NULL,
    metric_value        DOUBLE PRECISION NOT NULL,
    threshold_value     DOUBLE PRECISION NOT NULL,
    description         TEXT NOT NULL,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (ts_utc, event_type)
);

CREATE INDEX IF NOT EXISTS idx_anomaly_events_ts ON anomaly_events (ts_utc DESC);
CREATE INDEX IF NOT EXISTS idx_anomaly_events_type_ts ON anomaly_events (event_type, ts_utc DESC);

CREATE TABLE IF NOT EXISTS agent_runs (
    id                  SERIAL PRIMARY KEY,
    question            TEXT NOT NULL,
    mode                TEXT NOT NULL,
    latency_ms          INTEGER NOT NULL,
    estimated_cost_usd  DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    report_json         JSONB NOT NULL,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_agent_runs_created ON agent_runs (created_at DESC);

-- Analytische Views fuer schnelle SQL-Abfragen (BI, API & Read-Only Agent-Tools)
CREATE OR REPLACE VIEW v_daily_energy_summary AS
SELECT
    DATE(ts_utc AT TIME ZONE 'Europe/Berlin') AS energy_date,
    ROUND(AVG(load_mwh)::numeric, 2) AS avg_load_mwh,
    ROUND(MAX(load_mwh)::numeric, 2) AS peak_load_mwh,
    ROUND(AVG(official_forecast_mwh)::numeric, 2) AS avg_official_forecast_mwh,
    ROUND(AVG(renewable_share_pct)::numeric, 2) AS avg_renewable_share_pct,
    ROUND(AVG(price_eur_mwh)::numeric, 2) AS avg_price_eur_mwh,
    ROUND(MAX(price_eur_mwh)::numeric, 2) AS max_price_eur_mwh,
    ROUND(MIN(price_eur_mwh)::numeric, 2) AS min_price_eur_mwh,
    COUNT(*) AS hours_count
FROM energy_hourly
GROUP BY DATE(ts_utc AT TIME ZONE 'Europe/Berlin')
ORDER BY energy_date DESC;

CREATE OR REPLACE VIEW v_energy_stock_aligned AS
SELECT
    e.energy_date,
    e.avg_load_mwh,
    e.avg_renewable_share_pct,
    e.avg_price_eur_mwh,
    e.max_price_eur_mwh,
    s.ticker,
    s.company_name,
    s.sector_role,
    s.close_price,
    s.return_1d_pct,
    s.return_3d_pct
FROM v_daily_energy_summary e
JOIN stock_daily s
  ON s.trade_date = e.energy_date
ORDER BY e.energy_date DESC, s.ticker;
