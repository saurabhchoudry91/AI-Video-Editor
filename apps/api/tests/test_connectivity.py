"""Internet connectivity probe — optional online path."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.services import connectivity


def test_connectivity_endpoint_shape(client: TestClient):
    res = client.get("/connectivity")
    assert res.status_code == 200
    body = res.json()
    assert "online" in body
    assert body["status"] in ("online", "offline")
    assert body.get("offline_first") is True
    assert isinstance(body.get("message"), str)


def test_health_includes_connectivity_when_requested(client: TestClient):
    plain = client.get("/health")
    assert plain.status_code == 200
    assert "connectivity" not in plain.json()
    assert plain.json().get("mode") == "offline_first"

    with_net = client.get("/health", params={"connectivity": "true"})
    assert with_net.status_code == 200
    body = with_net.json()
    assert "connectivity" in body
    assert "online" in body["connectivity"]


def test_probe_offline_when_urls_fail(monkeypatch):
    def boom(*_a, **_k):
        raise TimeoutError("nope")

    monkeypatch.setattr(connectivity.urllib.request, "urlopen", boom)
    connectivity._CACHE = None
    connectivity._CACHE_AT = 0.0
    result = connectivity.probe_internet(timeout_s=0.2, use_cache=False)
    assert result["online"] is False
    assert result["status"] == "offline"
    assert result["offline_first"] is True


def test_first_launch_includes_connectivity_check(client: TestClient):
    res = client.get("/diagnostics/first-launch")
    assert res.status_code == 200
    body = res.json()
    assert "connectivity" in body["checks"]
    assert body["checks"]["connectivity"]["status"] in ("pass", "warn")
    assert "connectivity" in body
