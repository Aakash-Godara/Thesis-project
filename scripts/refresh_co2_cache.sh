#!/usr/bin/env bash
set -euo pipefail
curl -sS http://127.0.0.1:${CO2_PORT:-8004}/intensity/latest > /dev/null
echo "CO2 cache warmed."
