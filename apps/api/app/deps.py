"""Shared FastAPI dependencies."""

from __future__ import annotations

import os
from pathlib import Path

from app.config import DEFAULT_DB_PATH
from app.db.repository import StudioRepo
from app.services.jobs import JobRunner, get_runner


def current_db_path() -> Path:
    return Path(os.environ.get("AVSP_DB_PATH", str(DEFAULT_DB_PATH)))


def get_repo() -> StudioRepo:
    return StudioRepo(current_db_path())


def get_job_runner() -> JobRunner:
    return get_runner(get_repo())
