"""Shared fixtures — isolated DB + synthetic media via FFmpeg."""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.services.subprocess_util import require_binary, run_argv


@pytest.fixture()
def media_dir(tmp_path: Path) -> Path:
    d = tmp_path / "media"
    d.mkdir()
    return d


@pytest.fixture()
def sample_video(media_dir: Path) -> Path:
    """Generate a short synthetic MP4 (licensed-free test pattern)."""
    out = media_dir / "sample.mp4"
    ffmpeg = require_binary("ffmpeg")
    result = run_argv(
        [
            ffmpeg,
            "-y",
            "-f",
            "lavfi",
            "-i",
            "testsrc=size=1280x720:rate=30",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:sample_rate=44100",
            "-t",
            "2",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            str(out),
        ],
        timeout=60.0,
    )
    assert result.code == 0 and out.exists(), result.stderr
    return out


@pytest.fixture()
def hi_res_video(media_dir: Path) -> Path:
    """1080p clip to exercise proxy generation."""
    out = media_dir / "hires.mp4"
    ffmpeg = require_binary("ffmpeg")
    result = run_argv(
        [
            ffmpeg,
            "-y",
            "-f",
            "lavfi",
            "-i",
            "testsrc=size=1920x1080:rate=24",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=880:sample_rate=44100",
            "-t",
            "1.5",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            str(out),
        ],
        timeout=60.0,
    )
    assert result.code == 0 and out.exists(), result.stderr
    return out


@pytest.fixture()
def sample_audio(media_dir: Path) -> Path:
    out = media_dir / "tone.wav"
    ffmpeg = require_binary("ffmpeg")
    result = run_argv(
        [
            ffmpeg,
            "-y",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=660:sample_rate=44100",
            "-t",
            "1",
            str(out),
        ],
        timeout=30.0,
    )
    assert result.code == 0 and out.exists(), result.stderr
    return out


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db = tmp_path / "test.db"
    data = tmp_path / "data"
    monkeypatch.setenv("AVSP_DB_PATH", str(db))
    monkeypatch.setenv("AVSP_DATA_DIR", str(data))
    monkeypatch.setenv("AVSP_PROXIES_DIR", str(data / "proxies"))
    monkeypatch.setenv("AVSP_EXPORTS_DIR", str(data / "exports"))

    # Ensure app modules see the new paths
    import app.config as config
    import app.deps as deps
    from app.services import jobs as jobs_mod

    monkeypatch.setattr(config, "DB_PATH", db)
    monkeypatch.setattr(config, "DATA_DIR", data)
    monkeypatch.setattr(config, "PROXIES_DIR", data / "proxies")
    monkeypatch.setattr(config, "EXPORTS_DIR", data / "exports")
    jobs_mod._runner = None
    deps.get_repo.cache_clear() if hasattr(deps.get_repo, "cache_clear") else None

    from app.main import app

    with TestClient(app) as c:
        yield c
