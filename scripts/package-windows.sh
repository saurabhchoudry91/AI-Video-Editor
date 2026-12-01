#!/usr/bin/env bash
# Attempt Windows NSIS packaging. On Linux without a working wine/cross setup,
# exit with an honest BLOCKER — never claim a signed .exe was produced.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

echo "==> AI Video Studio Pro — Windows package helper"
echo "Host: $(uname -s) $(uname -m)"

echo "==> Production desktop build"
npm run build --workspace=apps/desktop

echo "==> Stage API sources (venv bundling is Windows-only)"
bash "$ROOT/scripts/windows/prepare-api-bundle.sh"

if [[ "$(uname -s)" == "Linux" ]]; then
  echo ""
  echo "BLOCKER: Signed Windows NSIS installer is not produced on this Linux host"
  echo "unless a verified wine/electron-builder Windows target succeeds."
  echo "Prefer GitHub Actions workflow .github/workflows/windows-installer.yml"
  echo "or a Windows 10/11 machine with scripts/package-windows.ps1."
  echo "Config ready: apps/desktop/electron-builder.yml + icons + extraResources."
  echo ""
fi

cd "$ROOT/apps/desktop"
if [[ "$(uname -s)" == "Linux" ]]; then
  # Wine/cross is unreliable for NSIS + native modules; attempt only when forced.
  if [[ "${AVSP_FORCE_WINE_WIN_BUILD:-}" != "1" ]]; then
    echo "Skipping wine/cross attempt (set AVSP_FORCE_WINE_WIN_BUILD=1 to try)."
    echo "BLOCKER: No Windows .exe produced on this Linux host."
    exit 2
  fi
  set +e
  npx --yes electron-builder --win nsis --config electron-builder.yml
  RC=$?
  set -e
  if [[ $RC -ne 0 ]]; then
    echo ""
    echo "BLOCKER: Windows target failed on Linux (rc=$RC)."
    echo "No signed .exe claimed. Ship config + scripts; build on Windows/CI."
    exit "$RC"
  fi
  echo "Windows artifact produced under apps/desktop/release/ — verify signing separately."
  echo "NOTE: Unsigned unless CSC_* secrets were configured."
  exit 0
fi

npx --yes electron-builder --win nsis --config electron-builder.yml
