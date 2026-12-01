"""Import + metadata + scene + proxy + export integration tests."""

from __future__ import annotations

import time
from pathlib import Path

from fastapi.testclient import TestClient

from app.services.ffprobe import probe_file
from app.services.subprocess_util import require_binary, run_argv


def _create_project(client: TestClient, name: str = "Test") -> str:
    res = client.post("/projects", json={"name": name})
    assert res.status_code == 200
    return res.json()["project"]["id"]


def _wait_job(client: TestClient, job_id: str, timeout: float = 90.0) -> dict:
    deadline = time.time() + timeout
    while time.time() < deadline:
        res = client.get(f"/jobs/{job_id}")
        assert res.status_code == 200
        job = res.json()["job"]
        if job["status"] in {"completed", "failed", "cancelled"}:
            return job
        time.sleep(0.25)
    raise AssertionError(f"Job {job_id} did not finish in {timeout}s")


def test_import_and_metadata(client: TestClient, sample_video: Path, sample_audio: Path):
    pid = _create_project(client)
    res = client.post(
        f"/projects/{pid}/import",
        json={"paths": [str(sample_video), str(sample_audio)]},
    )
    assert res.status_code == 200
    body = res.json()
    assert len(body["imported"]) == 2
    assert body["errors"] == []

    video = next(a for a in body["imported"] if a["kind"] == "video")
    audio = next(a for a in body["imported"] if a["kind"] == "audio")
    assert video["width"] == 1280
    assert video["height"] == 720
    assert video["duration_ms"] and video["duration_ms"] >= 1500
    assert video["codec_video"]
    assert audio["codec_audio"] or audio["duration_ms"]

    listed = client.get(f"/projects/{pid}/assets")
    assert listed.status_code == 200
    assert len(listed.json()["assets"]) == 2


def test_reject_unsupported(client: TestClient, tmp_path: Path):
    pid = _create_project(client)
    bad = tmp_path / "notes.txt"
    bad.write_text("not media")
    res = client.post(f"/projects/{pid}/import", json={"paths": [str(bad)]})
    assert res.status_code == 200
    assert res.json()["imported"] == []
    assert len(res.json()["errors"]) == 1


def test_scene_detection(client: TestClient, sample_video: Path):
    pid = _create_project(client, "Scenes")
    imported = client.post(
        f"/projects/{pid}/import", json={"paths": [str(sample_video)]}
    ).json()["imported"][0]
    job = client.post(f"/assets/{imported['id']}/scenes").json()["job"]
    finished = _wait_job(client, job["id"])
    assert finished["status"] == "completed", finished
    scenes = client.get(f"/assets/{imported['id']}/scenes").json()["scenes"]
    assert len(scenes) >= 1
    assert scenes[0]["start_ms"] >= 0
    assert scenes[0]["end_ms"] >= scenes[0]["start_ms"]


def test_proxy_generation(client: TestClient, hi_res_video: Path):
    pid = _create_project(client, "Proxy")
    asset = client.post(
        f"/projects/{pid}/import", json={"paths": [str(hi_res_video)]}
    ).json()["imported"][0]
    assert asset["height"] == 1080
    job = client.post(f"/assets/{asset['id']}/proxy").json()["job"]
    finished = _wait_job(client, job["id"])
    assert finished["status"] == "completed", finished
    refreshed = client.get(f"/assets/{asset['id']}").json()["asset"]
    assert refreshed["proxy_status"] == "ready"
    assert refreshed["proxy_path"]
    assert Path(refreshed["proxy_path"]).exists()
    probe = probe_file(Path(refreshed["proxy_path"]))
    assert probe["height"] is not None and probe["height"] <= 720


def test_export_mp4_ffprobe_decode(client: TestClient, sample_video: Path):
    pid = _create_project(client, "Export")
    asset = client.post(
        f"/projects/{pid}/import", json={"paths": [str(sample_video)]}
    ).json()["imported"][0]

    res = client.post(
        f"/projects/{pid}/export",
        json={"asset_ids": [asset["id"]], "sync": True},
    )
    assert res.status_code == 200, res.text
    body = res.json()
    export = body["export"]
    assert export["status"] == "completed"
    out = Path(export["output_path"])
    assert out.exists()

    probe = probe_file(out)
    assert probe["duration_ms"] and probe["duration_ms"] > 500
    assert probe["codec_video"]

    # Explicit decode check (decode at least one frame)
    ffmpeg = require_binary("ffmpeg")
    decode = run_argv(
        [
            ffmpeg,
            "-v",
            "error",
            "-i",
            str(out),
            "-f",
            "null",
            "-",
        ],
        timeout=30.0,
    )
    assert decode.code == 0, decode.stderr


def test_export_trim(client: TestClient, sample_video: Path):
    pid = _create_project(client, "Trim")
    asset = client.post(
        f"/projects/{pid}/import", json={"paths": [str(sample_video)]}
    ).json()["imported"][0]
    res = client.post(
        f"/projects/{pid}/export",
        json={
            "asset_ids": [asset["id"]],
            "trim_start_ms": 200,
            "trim_end_ms": 900,
            "sync": True,
        },
    )
    assert res.status_code == 200, res.text
    out = Path(res.json()["export"]["output_path"])
    probe = probe_file(out)
    # ~700ms trim with some muxer slack
    assert 400 <= (probe["duration_ms"] or 0) <= 1200


def test_transcription_status_endpoint(client: TestClient):
    res = client.get("/transcription/status")
    assert res.status_code == 200
    body = res.json()
    assert "available" in body
    # Prefer real availability; if import failed, message must be clear
    if not body["available"]:
        assert "Not available" in (body.get("message") or "")
