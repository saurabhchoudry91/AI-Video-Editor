#!/usr/bin/env bash
# Attempt Windows NSIS packaging. On Linux without a working wine/cross setup,
# exit with an honest BLOCKER — never claim a signed .exe was produced.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

echo "==> AI Video Studio Pro — Windows package helper"
echo "Host: $(uname -s) $(uname -m)"

if [[ "$(uname -s)" == "Linux" ]]; then
  echo ""
  echo "BLOCKER: Signed Windows NSIS installer is not produced on this Linux host"
  echo "unless a verified wine/electron-builder Windows target succeeds."
  echo "Use a Windows 10/11 machine or CI runner with scripts/package-windows.ps1."
  echo "Config ready: apps/desktop/electron-builder.yml"
  echo ""
fi

npm run build --workspace=apps/desktop

cd "$ROOT/apps/desktop"
if [[ "$(uname -s)" == "Linux" ]]; then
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
  exit 0
fi

npx --yes electron-builder --win nsis --config electron-builder.yml
