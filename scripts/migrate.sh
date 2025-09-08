#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

export PGPASSWORD="${DB_PASSWORD:-change_me_local_only}"
HOST="${DB_HOST:-127.0.0.1}"
PORT="${DB_PORT:-5432}"
DB="${DB_NAME:-ems}"
USER="${DB_USER:-ems_user}"

SCHEMA="${ROOT_DIR}/apps/api-gateway/sql/schema.sql"
PATCH_DIR="${ROOT_DIR}/apps/api-gateway/sql/patches"

echo "Applying base schema (if present): ${SCHEMA}"
if [[ -f "$SCHEMA" ]]; then
  psql -h "$HOST" -p "$PORT" -U "$USER" -d "$DB" -v ON_ERROR_STOP=1 -f "$SCHEMA"
else
  echo "Base schema not found (skipping)."
fi

if [[ -d "$PATCH_DIR" ]]; then
  echo "Applying patches from ${PATCH_DIR} (lexicographic order)..."
  for f in $(ls -1 "$PATCH_DIR" | sort); do
    echo " -> $f"
    psql -h "$HOST" -p "$PORT" -U "$USER" -d "$DB" -v ON_ERROR_STOP=1 -f "${PATCH_DIR}/$f"
  done
else
  echo "No patches directory."
fi

echo "Done."
