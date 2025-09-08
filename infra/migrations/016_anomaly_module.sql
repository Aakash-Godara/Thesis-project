-- Anomaly Detection Module Migration
-- Creates tables and materialized views for anomaly detection

-- Per-point anomaly flags for transparency
CREATE TABLE IF NOT EXISTS anomalies_point (
  panel_id text NOT NULL,
  ts timestamptz NOT NULL,
  value double precision NOT NULL,     -- actual
  baseline double precision,           -- rolling baseline or forecast
  residual double precision,           -- value - baseline
  score double precision,              -- standardized score (z) or isolation score
  method text NOT NULL,                -- 'zscore', 'rolling_median', 'iforest', 'residual_z'
  reason text,                         -- short reason e.g. 'z>3 & residual>2σ'
  is_anomaly boolean NOT NULL DEFAULT FALSE,
  inserted_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (panel_id, ts, method)
);

SELECT create_hypertable('anomalies_point', by_range('ts'), if_not_exists => TRUE);

CREATE INDEX IF NOT EXISTS anomalies_point_ts_idx ON anomalies_point(panel_id, ts DESC);
CREATE INDEX IF NOT EXISTS anomalies_point_anom_idx ON anomalies_point(is_anomaly);

-- Daily rollups for fast tiles
DROP MATERIALIZED VIEW IF EXISTS anomalies_daily;
CREATE MATERIALIZED VIEW anomalies_daily AS
SELECT
  panel_id,
  (ts AT TIME ZONE 'Europe/London')::date AS day_local,
  COUNT(*) FILTER (WHERE is_anomaly) AS anomalies_count
FROM anomalies_point
GROUP BY 1,2
WITH NO DATA;

CREATE INDEX IF NOT EXISTS anomalies_daily_idx ON anomalies_daily(day_local DESC);

-- Add comment for documentation
COMMENT ON TABLE anomalies_point IS 'Individual anomaly detection results with method transparency';
COMMENT ON MATERIALIZED VIEW anomalies_daily IS 'Daily anomaly counts for fast dashboard tiles';



