#!/usr/bin/env bash
# App-local dependency bootstrap (no system-wide package installs).
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

echo "==> npm install (workspaces)"
npm install

echo "==> Python venv + requirements (apps/api)"
if command -v uv >/dev/null 2>&1; then
  uv venv "$ROOT/apps/api/.venv"
  uv pip install --python "$ROOT/apps/api/.venv/bin/python" -r "$ROOT/apps/api/requirements.txt"
elif python3 -m venv --help >/dev/null 2>&1 && python3 -c "import ensurepip" 2>/dev/null; then
  python3 -m venv "$ROOT/apps/api/.venv"
  "$ROOT/apps/api/.venv/bin/pip" install -r "$ROOT/apps/api/requirements.txt"
else
  cat >&2 <<'EOF'
BLOCKER: Cannot create apps/api/.venv.
- Preferred: install Astral uv (user-local): curl -LsSf https://astral.sh/uv/install.sh | sh
- Or system package (requires approval): apt install python3.12-venv
EOF
  exit 1
fi

echo "==> Done. Next:"
echo "  ./scripts/dev-api.sh"
echo "  ./scripts/dev-desktop.sh"
echo "  ./scripts/test.sh"
