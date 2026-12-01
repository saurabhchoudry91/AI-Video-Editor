#!/usr/bin/env bash
# Linux helper: document-only staging of API sources (venv is Windows-specific).
# Full Windows venv bundling happens in prepare-api-bundle.ps1 on windows-latest.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
STAGE="$ROOT/packaging/staging/api"
rm -rf "$STAGE"
mkdir -p "$STAGE"
# Prefer portable cp (rsync may be absent on minimal images).
if command -v rsync >/dev/null 2>&1; then
  rsync -a --exclude '.venv' --exclude '__pycache__' --exclude '.pytest_cache' --exclude 'tests' \
    "$ROOT/apps/api/" "$STAGE/"
else
  cp -a "$ROOT/apps/api/." "$STAGE/"
  rm -rf "$STAGE/.venv" "$STAGE/__pycache__" "$STAGE/.pytest_cache" "$STAGE/tests"
  find "$STAGE" -type d -name '__pycache__' -prune -exec rm -rf {} + 2>/dev/null || true
fi
echo "Staged API sources at $STAGE (no Windows venv on Linux)."
echo "On Windows CI run: scripts/windows/prepare-api-bundle.ps1"
