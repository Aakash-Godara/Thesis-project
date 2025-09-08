#!/usr/bin/env bash
set -euo pipefail

CMD="${1:-panel}"

export PGPASSWORD="${DB_PASSWORD:-change_me_local_only}"
HOST="${DB_HOST:-127.0.0.1}"
PORT="${DB_PORT:-5432}"
DB="${DB_NAME:-ems}"
USER="${DB_USER:-ems_user}"

if [[ "$CMD" == "panel" ]]; then
  PANEL="${2:-A}"
  LIMIT="${3:-1000}"
  echo "EXPLAIN panel_power latest for panel_id=${PANEL}, limit=${LIMIT}"
  psql -h "$HOST" -p "$PORT" -U "$USER" -d "$DB" -X -v ON_ERROR_STOP=1 -c "EXPLAIN (ANALYZE, BUFFERS)
 SELECT ts, panel_id, voltage, current, power_w, temp_c
 FROM panel_power
 WHERE panel_id='${PANEL}'
 ORDER BY ts DESC
 LIMIT ${LIMIT};"
elif [[ "$CMD" == "forecast" ]]; then
  PANEL="${2:-A}"
  HORIZON="${3:-15}"
  LIMIT="${4:-1000}"
  echo "EXPLAIN forecasts latest for panel_id=${PANEL}, horizon_min=${HORIZON}, limit=${LIMIT}"
  psql -h "$HOST" -p "$PORT" -U "$USER" -d "$DB" -X -v ON_ERROR_STOP=1 -c "EXPLAIN (ANALYZE, BUFFERS)
 SELECT ts, panel_id, horizon_min, y_hat
 FROM forecasts
 WHERE panel_id='${PANEL}' AND horizon_min=${HORIZON}
 ORDER BY ts DESC
 LIMIT ${LIMIT};"
else
  echo "Usage: $0 panel [PANEL A] [LIMIT] | forecast [PANEL A] [HORIZON 15] [LIMIT]"
  exit 1
fi
