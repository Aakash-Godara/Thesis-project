-- CO₂ Module Database Schema Migration
-- Implements thesis formula: Avoided CO₂ (g) = Solar Generation (kWh) × Grid Carbon Intensity (gCO₂e/kWh)

-- 1) Carbon intensity series (GB)
CREATE TABLE IF NOT EXISTS carbon_intensity (
  ts timestamptz NOT NULL,
  region text NOT NULL DEFAULT 'GB',
  gco2_per_kwh integer NOT NULL,
  source text NOT NULL DEFAULT 'NG-ESO',
  updated_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (ts, region)
);

-- Create hypertable for time-series data
SELECT create_hypertable('carbon_intensity', by_range('ts'), if_not_exists => TRUE);
CREATE INDEX IF NOT EXISTS carbon_intensity_ts_idx ON carbon_intensity(ts DESC);

-- 2) Interval energy derived from panel_power (kWh over intervals)
--    We store per-interval energy to avoid recomputing integrals repeatedly.
CREATE TABLE IF NOT EXISTS solar_energy_intervals (
  ts_start timestamptz NOT NULL,
  ts_end   timestamptz NOT NULL,
  panel_id text NOT NULL,
  energy_kwh double precision NOT NULL,
  PRIMARY KEY (panel_id, ts_start)
);

-- Create hypertable for time-series data
SELECT create_hypertable('solar_energy_intervals', by_range('ts_start'), if_not_exists => TRUE);
CREATE INDEX IF NOT EXISTS solar_energy_intervals_ts_idx ON solar_energy_intervals(panel_id, ts_start DESC);

-- 3) CO2 avoided per interval (computed by job)
CREATE TABLE IF NOT EXISTS co2_avoided (
  ts_start timestamptz NOT NULL,
  ts_end   timestamptz NOT NULL,
  panel_id text NOT NULL,
  energy_kwh double precision NOT NULL,
  grid_intensity_g_per_kwh integer NOT NULL,
  avoided_gco2 bigint NOT NULL, -- energy_kwh * intensity
  PRIMARY KEY (panel_id, ts_start)
);

-- Create hypertable for time-series data
SELECT create_hypertable('co2_avoided', by_range('ts_start'), if_not_exists => TRUE);
CREATE INDEX IF NOT EXISTS co2_avoided_ts_idx ON co2_avoided(panel_id, ts_start DESC);

-- 4) Daily summary MV for fast tiles (London TZ boundaries)
DROP MATERIALIZED VIEW IF EXISTS co2_avoided_daily;
CREATE MATERIALIZED VIEW co2_avoided_daily AS
SELECT
  panel_id,
  (ts_start AT TIME ZONE 'Europe/London')::date AS day_local,
  SUM(avoided_gco2) AS avoided_gco2
FROM co2_avoided
GROUP BY panel_id, (ts_start AT TIME ZONE 'Europe/London')::date
WITH NO DATA;

CREATE INDEX IF NOT EXISTS co2_avoided_daily_idx ON co2_avoided_daily(day_local DESC);

-- Ensure TimescaleDB extension is loaded
CREATE EXTENSION IF NOT EXISTS timescaledb CASCADE;

