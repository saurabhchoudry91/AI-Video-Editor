"""CORS + project create — guards against renderer Failed to fetch."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_create_project_trewq(client: TestClient):
    res = client.post("/projects", json={"name": "TREWQ"})
    assert res.status_code == 200
    body = res.json()
    assert body["project"]["name"] == "TREWQ"
    assert body["project"]["id"].startswith("prj_")


def test_cors_preflight_vite_origin(client: TestClient):
    res = client.options(
        "/projects",
        headers={
            "Origin": "http://127.0.0.1:5173",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    assert res.status_code == 200
    assert res.headers.get("access-control-allow-origin") == "http://127.0.0.1:5173"


def test_cors_preflight_null_origin(client: TestClient):
    """Packaged Electron often sends Origin: null (not file://)."""
    res = client.options(
        "/projects",
        headers={
            "Origin": "null",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    assert res.status_code == 200
    assert res.headers.get("access-control-allow-origin") == "null"


def test_cors_post_includes_allow_origin(client: TestClient):
    res = client.post(
        "/projects",
        json={"name": "CORS-OK"},
        headers={"Origin": "http://localhost:5173"},
    )
    assert res.status_code == 200
    assert res.headers.get("access-control-allow-origin") == "http://localhost:5173"
