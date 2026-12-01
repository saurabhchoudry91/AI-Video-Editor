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
DATA_DIR = Path(os.environ.get("AVSP_DATA_DIR", str(DEFAULT_DATA_DIR)))
PROXIES_DIR = Path(os.environ.get("AVSP_PROXIES_DIR", str(DATA_DIR / "proxies")))
EXPORTS_DIR = Path(os.environ.get("AVSP_EXPORTS_DIR", str(DATA_DIR / "exports")))
WHISPER_MODEL = os.environ.get("AVSP_WHISPER_MODEL", "tiny")
PROXY_MAX_HEIGHT = int(os.environ.get("AVSP_PROXY_MAX_HEIGHT", "720"))
PROXY_MIN_SOURCE_HEIGHT = int(os.environ.get("AVSP_PROXY_MIN_SOURCE_HEIGHT", "1080"))
