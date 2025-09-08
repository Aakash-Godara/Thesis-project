#!/usr/bin/env bash
set -euo pipefail
TARGET="${1:-}"
TIMEOUT="${2:-60}"

if [[ -z "$TARGET" ]]; then
  echo "usage: $0 host:port [timeout_sec]" >&2
  exit 2
fi

HOST="${TARGET%:*}"
PORT="${TARGET##*:}"

echo "Waiting up to ${TIMEOUT}s for ${HOST}:${PORT} ..."
for i in $(seq 1 "$TIMEOUT"); do
  if (echo > /dev/tcp/"$HOST"/"$PORT") >/dev/null 2>&1; then
    echo "OK: ${HOST}:${PORT} is reachable"
    exit 0
  fi
  sleep 1
done
echo "ERROR: Timeout waiting for ${HOST}:${PORT}" >&2
exit 1
