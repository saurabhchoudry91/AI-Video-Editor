"""First-launch diagnostics endpoint and module tests."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.services import first_launch
from app.services.subprocess_util import resolve_binary


def test_first_launch_endpoint_shape(client: TestClient):
    res = client.get("/diagnostics/first-launch")
    assert res.status_code == 200
    body = res.json()
    assert "status" in body
    assert body["status"] in ("pass", "warn", "fail")
    assert "ok" in body
    assert "checks" in body
    for key in (
        "health",
        "ffmpeg",
        "ffprobe",
        "disk",
        "gpu",
        "dependencies",
        "paths",
        "connectivity",
    ):
        assert key in body["checks"]
        assert "status" in body["checks"][key]
    assert body["checks"]["health"]["status"] == "pass"
    assert isinstance(body["recommendations"], list)
    assert len(body["recommendations"]) >= 1
    assert "runtime" in body
    assert body["runtime"]["python_executable"]


def test_first_launch_module_direct(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("AVSP_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("AVSP_DB_PATH", str(tmp_path / "data" / "studio.db"))
    # Reload config paths used by first_launch via app.config attributes
    import app.config as config

    monkeypatch.setattr(config, "DATA_DIR", tmp_path / "data")
    monkeypatch.setattr(config, "PROXIES_DIR", tmp_path / "data" / "proxies")
    monkeypatch.setattr(config, "EXPORTS_DIR", tmp_path / "data" / "exports")

    report = first_launch.run_first_launch_diagnostics()
    assert report["checks"]["health"]["status"] == "pass"
    assert report["checks"]["disk"]["status"] in ("pass", "warn")
    assert report["checks"]["dependencies"]["status"] in ("pass", "warn", "fail")
    assert report["checks"]["paths"]["writable_ok"] is True


def test_resolve_binary_ffmpeg_dir(tmp_path: Path, monkeypatch):
    fake = tmp_path / "ffmpeg"
    fake.mkdir()
    tool = fake / "ffmpeg"
    tool.write_text("#!/bin/sh\necho ok\n", encoding="utf-8")
    tool.chmod(0o755)
    monkeypatch.setenv("AVSP_FFMPEG_DIR", str(fake))
    monkeypatch.delenv("AVSP_FFMPEG_PATH", raising=False)
    resolved = resolve_binary("ffmpeg")
    assert resolved == str(tool)


def test_resolve_binary_explicit_path(tmp_path: Path, monkeypatch):
    tool = tmp_path / "custom-ffprobe"
    tool.write_text("x", encoding="utf-8")
    monkeypatch.setenv("AVSP_FFPROBE_PATH", str(tool))
    assert resolve_binary("ffprobe") == str(tool)
