#!/usr/bin/env bash
# Start the local FastAPI server on 127.0.0.1 only.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
API_DIR="$ROOT/apps/api"
PY="$API_DIR/.venv/bin/python"

if [[ ! -x "$PY" ]]; then
  echo "Missing API venv at apps/api/.venv" >&2
  echo "Create it with: ./scripts/bootstrap.sh" >&2
  exit 1
fi

export AVSP_API_HOST="${AVSP_API_HOST:-127.0.0.1}"
export AVSP_API_PORT="${AVSP_API_PORT:-8787}"

cd "$API_DIR"
exec "$PY" -m uvicorn app.main:app --host "$AVSP_API_HOST" --port "$AVSP_API_PORT"
