"""Projects enrichment + media stream endpoints for Preview UI."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient


def _create_project(client: TestClient, name: str = "Preview") -> str:
    res = client.post("/projects", json={"name": name})
    assert res.status_code == 200
    return res.json()["project"]["id"]


def test_list_projects_includes_counts(client: TestClient, sample_video: Path):
    pid = _create_project(client, "Counted")
    client.post(f"/projects/{pid}/import", json={"paths": [str(sample_video)]})
    client.post(
        f"/projects/{pid}/export",
        json={"sync": True},
    )
    listed = client.get("/projects").json()["projects"]
    row = next(p for p in listed if p["id"] == pid)
    assert row["asset_count"] >= 1
    assert row["video_count"] >= 1
    assert row["export_count"] >= 1


def test_patch_project_rename(client: TestClient):
    pid = _create_project(client, "Old Name")
    res = client.patch(f"/projects/{pid}", json={"name": "New Name"})
    assert res.status_code == 200
    assert res.json()["project"]["name"] == "New Name"


def test_stream_asset_and_export(client: TestClient, sample_video: Path):
    pid = _create_project(client)
    asset = client.post(
        f"/projects/{pid}/import", json={"paths": [str(sample_video)]}
    ).json()["imported"][0]

    asset_file = client.get(f"/assets/{asset['id']}/file")
    assert asset_file.status_code == 200
    assert asset_file.headers["content-type"].startswith("video/")
    assert len(asset_file.content) > 1000

    export = client.post(
        f"/projects/{pid}/export",
        json={"asset_ids": [asset["id"]], "sync": True},
    ).json()["export"]
    assert export["status"] == "completed"

    export_file = client.get(f"/exports/{export['id']}/file")
    assert export_file.status_code == 200
    assert export_file.headers["content-type"].startswith("video/")
    assert len(export_file.content) > 1000


def test_stream_motion_preview(client: TestClient):
    pid = _create_project(client, "MotionStream")
    body = client.post(
        f"/projects/{pid}/motion/preview",
        json={"title": "Audit", "duration_s": 1.0},
    ).json()
    render_id = body["render"]["id"]
    path = Path(body["render"]["preview_path"])
    assert path.is_file()

    streamed = client.get(f"/motion/renders/{render_id}/file")
    assert streamed.status_code == 200
    assert streamed.headers["content-type"].startswith("video/")
    assert len(streamed.content) > 500
