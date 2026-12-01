"""Health and hardware endpoints."""

from __future__ import annotations

from fastapi import APIRouter

from app import __version__
from app.db import SCHEMA_VERSION
from app.services.first_launch import run_first_launch_diagnostics
from app.services.hardware import detect_hardware

router = APIRouter(tags=["system"])


@router.get("/health")
def health() -> dict:
    return {
        "status": "ok",
        "service": "ai-video-studio-pro-api",
        "version": __version__,
        "schema_version": SCHEMA_VERSION,
    }


@router.get("/hardware")
def hardware() -> dict:
    return detect_hardware()


@router.get("/diagnostics/first-launch")
def first_launch_diagnostics() -> dict:
    """Aggregate health / ffmpeg / disk / GPU / dependency checks for install QA."""
    return run_first_launch_diagnostics()
