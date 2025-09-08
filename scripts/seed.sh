#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
API_PORT="${API_GATEWAY_PORT:-8000}"
BASE="http://127.0.0.1:${API_PORT}"

PANEL_CSV="${ROOT}/data/samples/panel_small.csv"
WEATHER_CSV="${ROOT}/data/samples/weather_small.csv"

echo "[seed] Seeding panel from ${PANEL_CSV}"
python - <<PY
import csv, json, os, urllib.request
base = "http://127.0.0.1:%s" % os.environ.get("API_GATEWAY_PORT","8000")
def post(path, payload):
    data = json.dumps(payload).encode()
    req = urllib.request.Request(base + path, data=data, headers={"Content-Type":"application/json"})
    with urllib.request.urlopen(req, timeout=5) as r:
        print(path, r.status)

rows=[]
with open("${PANEL_CSV}") as f:
    rd = csv.DictReader(f)
    for r in rd:
        rows.append({"panel_id":r["panel_id"],"ts":r["ts"],"power_w":float(r["power_w"])})
post("/ingest/panel", rows)

rows=[]
with open("${WEATHER_CSV}") as f:
    rd = csv.DictReader(f)
    for r in rd:
        rows.append({"ts":r["ts"],"irradiance_wm2":float(r["irradiance_wm2"]),"temperature_c":float(r["temperature_c"])})
post("/ingest/weather", rows)
PY