#!/usr/bin/env bash
# Start Vite + Electron (API is spawned by Electron main, or run scripts/dev-api.sh separately).
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

if [[ ! -d node_modules ]]; then
  echo "Installing npm dependencies…"
  npm install
fi

# Ensure API venv exists so Electron can spawn it.
if [[ ! -x "$ROOT/apps/api/.venv/bin/python" ]]; then
  echo "API venv missing. Run ./scripts/bootstrap.sh first." >&2
  exit 1
fi

npm run dev --workspace=apps/desktop
