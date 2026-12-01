#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

echo "==> API tests"
(
  cd apps/api
  .venv/bin/pytest -q
)

echo "==> Desktop tests"
npm run test --workspace=apps/desktop

echo "==> All tests passed"
