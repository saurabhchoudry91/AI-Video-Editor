"""API health and hardware smoke tests."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_health_ok(client: TestClient):
    res = client.get("/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["service"] == "ai-video-studio-pro-api"
    assert "version" in body
    assert body["schema_version"] == 8


def test_hardware_shape(client: TestClient):
    res = client.get("/hardware")
    assert res.status_code == 200
    body = res.json()
    for key in ("platform", "cpu", "memory", "disk", "gpu", "ffmpeg", "ffprobe"):
        assert key in body
    assert body["cpu"]["logical_cores"] >= 1
    assert body["memory"]["total_bytes"] > 0
    assert body["disk"]["total_bytes"] > 0
    assert isinstance(body["ffmpeg"]["available"], bool)
    assert isinstance(body["ffprobe"]["available"], bool)


def test_root(client: TestClient):
    res = client.get("/")
    assert res.status_code == 200
    assert res.json()["name"] == "AI Video Studio Pro API"
    assert res.json()["schema_version"] == 8
