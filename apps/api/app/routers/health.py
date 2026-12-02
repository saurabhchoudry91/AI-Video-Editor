"""Health and hardware endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Query

from app import __version__
from app.db import SCHEMA_VERSION
from app.services.connectivity import probe_internet
from app.services.first_launch import run_first_launch_diagnostics
from app.services.hardware import detect_hardware

router = APIRouter(tags=["system"])


@router.get("/health")
def health(
    connectivity: bool = Query(
        False,
        description="When true, include a short internet reachability probe "
        "(optional; local create/edit never requires this).",
    ),
) -> dict:
    body: dict = {
        "status": "ok",
        "service": "ai-video-studio-pro-api",
        "version": __version__,
        "schema_version": SCHEMA_VERSION,
        "mode": "offline_first",
    }
    if connectivity:
        body["connectivity"] = probe_internet()
    return body


@router.get("/connectivity")
def connectivity() -> dict:
    """Internet reachability for optional cloud features — never blocks local work."""
    return probe_internet()


@router.get("/hardware")
def hardware() -> dict:
    return detect_hardware()


@router.get("/diagnostics/first-launch")
def first_launch_diagnostics() -> dict:
    """Aggregate health / ffmpeg / disk / GPU / dependency / connectivity checks."""
    return run_first_launch_diagnostics()
