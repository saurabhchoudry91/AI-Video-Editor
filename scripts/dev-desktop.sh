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

# Prefer a healthy API before opening the UI. Electron will also spawn/reuse one,
# but starting here avoids "Failed to fetch" if the previous API exited.
if ! curl -fsS --max-time 1 "http://127.0.0.1:8787/health" >/dev/null 2>&1; then
  echo "==> Local API not up — starting ./scripts/dev-api.sh in background"
  nohup "$ROOT/scripts/dev-api.sh" >/tmp/avsp-api-from-desktop.log 2>&1 &
  for _ in 1 2 3 4 5 6 7 8 9 10; do
    if curl -fsS --max-time 1 "http://127.0.0.1:8787/health" >/dev/null 2>&1; then
      break
    fi
    sleep 0.5
  done
fi

npm run dev --workspace=apps/desktop
