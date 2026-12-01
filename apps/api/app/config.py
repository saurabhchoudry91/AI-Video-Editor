"""Runtime configuration for the local API."""

from __future__ import annotations

import os
from pathlib import Path

# Repo root: apps/api/app/config.py → parents[3]
REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_DATA_DIR = REPO_ROOT / "data"
DEFAULT_DB_PATH = DEFAULT_DATA_DIR / "studio.db"

HOST = os.environ.get("AVSP_API_HOST", "127.0.0.1")
PORT = int(os.environ.get("AVSP_API_PORT", "8787"))
DB_PATH = Path(os.environ.get("AVSP_DB_PATH", str(DEFAULT_DB_PATH)))
