"""Phase 7 motorsport / multicam / telemetry tests."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.services.subprocess_util import require_binary, run_argv


def _import_video(client: TestClient, project_id: str, path: Path) -> dict:
    res = client.post(
        f"/projects/{project_id}/import",
        json={"paths": [str(path)]},
    )
    assert res.status_code == 200, res.text
    return res.json()["imported"][0]


def _make_video(path: Path, *, fps: int = 60, duration: float = 1.2, freq: int = 440) -> Path:
    ffmpeg = require_binary("ffmpeg")
    result = run_argv(
        [
            ffmpeg,
            "-y",
            "-f",
            "lavfi",
            "-i",
            f"testsrc=size=640x360:rate={fps}",
            "-f",
            "lavfi",
            "-i",
            f"sine=frequency={freq}:sample_rate=44100",
            "-t",
            str(duration),
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            str(path),
        ],
        timeout=60.0,
    )
    assert result.code == 0 and path.exists(), result.stderr
    return path


def test_motorsport_status_and_presets(client: TestClient):
    res = client.get("/motorsport/status")
    assert res.status_code == 200
    body = res.json()
    assert body["telemetry"]["fabricates_numbers"] is False
    assert "motorsport_highlight" in body["presets"]
    assert "onboard" in body["camera_tags"]

    presets = client.get("/presets")
    assert presets.status_code == 200
    ids = {p["id"] for p in presets.json()["builtin"]}
    assert "motorsport_highlight" in ids
    assert "motorsport_cinematic" in ids


def test_telemetry_requires_attestation_and_never_fabricates(
    client: TestClient, tmp_path: Path
):
    proj = client.post("/projects", json={"name": "Tel"}).json()["project"]
    csv_path = tmp_path / "telem.csv"
    csv_path.write_text(
        "time_s,speed_kph,rpm,lap,lat,lon\n"
        "0,80,4000,1,51.5,-0.1\n"
        "1,100,4500,1,51.5001,-0.1001\n"
        "2,120,5000,1,51.5002,-0.1002\n",
        encoding="utf-8",
    )
    bad = client.post(
        f"/projects/{proj['id']}/telemetry/import",
        json={"path": str(csv_path), "owner_attested": False},
    )
    assert bad.status_code == 400

    ok = client.post(
        f"/projects/{proj['id']}/telemetry/import",
        json={"path": str(csv_path), "owner_attested": True},
    )
    assert ok.status_code == 200, ok.text
    assert ok.json()["fabricated"] is False
    assert ok.json()["overlays_available"]["speed"] is True
    assert ok.json()["overlays_available"]["rpm"] is True
    assert ok.json()["overlays_available"]["track_map"] is True

    overlays = client.post(
        f"/projects/{proj['id']}/telemetry/overlays",
        json={
            "telemetry_id": ok.json()["source"]["id"],
            "race_title": "Test Cup",
            "vehicle_info": {"make": "Demo", "model": "X"},
        },
    )
    assert overlays.status_code == 200
    body = overlays.json()
    assert body["fabricated"] is False
    kinds = {o["kind"] for o in body["overlays"]}
    assert {"speed", "rpm", "track_map", "lap_timer"}.issubset(kinds)

    # No telemetry project → honest missing label
    proj2 = client.post("/projects", json={"name": "NoTel"}).json()["project"]
    missing = client.post(
        f"/projects/{proj2['id']}/telemetry/overlays",
        json={"race_title": "No Data GP"},
    )
    assert missing.status_code == 200
    assert missing.json()["missing_telemetry"] is True
    assert missing.json()["overlays"] == []


def test_camera_tag_and_motorsport_plan(client: TestClient, tmp_path: Path):
    proj = client.post("/projects", json={"name": "MS"}).json()["project"]
    v1 = _make_video(tmp_path / "onboard.mp4", fps=60, freq=200)
    v2 = _make_video(tmp_path / "trackside.mp4", fps=30, freq=800)
    a1 = _import_video(client, proj["id"], v1)
    a2 = _import_video(client, proj["id"], v2)

    tag = client.post(
        f"/projects/{proj['id']}/motorsport/tag-camera",
        json={"asset_id": a1["id"], "tag": "onboard"},
    )
    assert tag.status_code == 200
    assert tag.json()["angle"]["tag"] == "onboard"
    client.post(
        f"/projects/{proj['id']}/motorsport/tag-camera",
        json={"asset_id": a2["id"], "tag": "trackside"},
    )

    plan = client.post(
        f"/projects/{proj['id']}/motorsport/plan",
        json={
            "asset_ids": [a1["id"], a2["id"]],
            "preset_id": "motorsport_highlight",
            "race_title": "Synthetic GP",
            "vehicle_info": {"make": "Open", "model": "Wheel"},
            "enable_slowmo": True,
        },
    )
    assert plan.status_code == 200, plan.text
    body = plan.json()["plan"]
    assert body["mode"] == "motorsport"
    assert body["audio"]["preserve_engine_exhaust"] is True
    assert body["audio"]["wind_noise_reduction"] is True
    assert body["overlays"]["fabricated"] is False
    assert len(body["highlights"]) >= 1
    assert any(r.get("kind") in {"slowmo", "speed_ramp"} for r in body["speed_ramps"])
    assert body["edl"]["clips"]
    assert any(v.get("engine") == "opencv_motion" for v in body["vehicle_detection"])


def test_motorsport_beat_sync_with_music(client: TestClient, tmp_path: Path):
    proj = client.post("/projects", json={"name": "BeatMS"}).json()["project"]
    video = _make_video(tmp_path / "car.mp4", fps=30)
    asset = _import_video(client, proj["id"], video)

    # Synthetic music with attestation
    music = tmp_path / "bed.wav"
    ffmpeg = require_binary("ffmpeg")
    run_argv(
        [
            ffmpeg,
            "-y",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=220:duration=3",
            str(music),
        ],
        timeout=30.0,
    )
    mus = client.post(
        "/music/import",
        json={
            "path": str(music),
            "licence_type": "owned",
            "owner_attested": True,
            "project_id": proj["id"],
            "title": "Owned bed",
        },
    )
    assert mus.status_code == 200, mus.text
    track_id = mus.json()["track"]["id"]

    plan = client.post(
        f"/projects/{proj['id']}/motorsport/plan",
        json={
            "asset_ids": [asset["id"]],
            "preset_id": "motorsport_highlight",
            "music_track_id": track_id,
        },
    )
    assert plan.status_code == 200, plan.text
    assert plan.json()["plan"]["beat_sync"] is not None
    assert plan.json()["plan"]["beat_sync"]["music_track_id"] == track_id


def test_multicam_sync_and_switch_edl(client: TestClient, tmp_path: Path):
    proj = client.post("/projects", json={"name": "MC"}).json()["project"]
    # Shared clap-like early transient via loud start then quiet
    cam_a = tmp_path / "cam_a.mp4"
    cam_b = tmp_path / "cam_b.mp4"
    ffmpeg = require_binary("ffmpeg")
    for path, delay in ((cam_a, 0.0), (cam_b, 0.15)):
        # sine burst then quieter tone
        filter_complex = (
            f"sine=frequency=1000:duration=0.05[a];"
            f"sine=frequency=300:duration=1.0[b];"
            f"[a][b]concat=n=2:v=0:a=1,adelay={int(delay*1000)}|{int(delay*1000)}[out]"
        )
        run_argv(
            [
                ffmpeg,
                "-y",
                "-f",
                "lavfi",
                "-i",
                "testsrc=size=320x240:rate=24",
                "-f",
                "lavfi",
                "-i",
                f"sine=frequency=880:duration={1.2 + delay}",
                "-t",
                "1.2",
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                "aac",
                str(path),
            ],
            timeout=60.0,
        )
        assert path.exists()

    a = _import_video(client, proj["id"], cam_a)
    b = _import_video(client, proj["id"], cam_b)
    client.post(
        f"/projects/{proj['id']}/motorsport/tag-camera",
        json={"asset_id": a["id"], "tag": "helmet"},
    )
    client.post(
        f"/projects/{proj['id']}/motorsport/tag-camera",
        json={"asset_id": b["id"], "tag": "drone"},
    )

    sync = client.post(
        f"/projects/{proj['id']}/multicam/sync",
        json={"asset_ids": [a["id"], b["id"]], "name": "Race cams", "prefer": "audio"},
    )
    assert sync.status_code == 200, sync.text
    body = sync.json()
    assert body["sync_method"] in {"audio_waveform", "clap_detection", "timeline_zero", "timecode"}
    assert a["id"] in body["offsets_ms"]
    assert b["id"] in body["offsets_ms"]
    assert body["switch_edl"]["clips"]
    assert len(body["switch_edl"]["clips"]) >= 1
