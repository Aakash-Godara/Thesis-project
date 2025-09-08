#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
COMPOSE="${ROOT}/infra/docker-compose.test.yml"

echo "[test_up] Bringing up test stack..."
docker compose -f "${COMPOSE}" up -d --build

API_PORT="${API_GATEWAY_PORT:-8000}"
HEALTH_URL="http://127.0.0.1:${API_PORT}/health"

echo "[test_up] Waiting for api-gateway at ${HEALTH_URL} ..."
python - <<'PY'
import sys, time, urllib.request, os
url = f"http://127.0.0.1:{os.environ.get('API_GATEWAY_PORT','8000')}/health"
deadline = time.time() + 90
last = None
while time.time() < deadline:
    try:
        with urllib.request.urlopen(url, timeout=2) as r:
            if r.status == 200:
                print("[test_up] api-gateway is healthy")
                sys.exit(0)
            last = f"HTTP {r.status}"
    except Exception as e:
        last = str(e)
    time.sleep(1)
print(f"[test_up] timeout waiting for {url}, last={last}")
sys.exit(1)
PY