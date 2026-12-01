"""Phase 6 timeline / reference / broll / tracking tests."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient


def _import_video(client: TestClient, project_id: str, path: Path) -> dict:
    res = client.post(
        f"/projects/{project_id}/import",
        json={"paths": [str(path)]},
    )
    assert res.status_code == 200, res.text
    imported = res.json()["imported"]
    assert imported
    return imported[0]


def test_timeline_place_move_trim_undo(client: TestClient, sample_video: Path):
    proj = client.post("/projects", json={"name": "TL Proj"}).json()["project"]
    asset = _import_video(client, proj["id"], sample_video)

    created = client.post(
        f"/projects/{proj['id']}/timelines",
        json={"name": "Main"},
    )
    assert created.status_code == 200, created.text
    tl_id = created.json()["timeline"]["id"]
    assert created.json()["state"]["tracks"]

    placed = client.post(
        f"/timelines/{tl_id}/op",
        json={
            "op": "place",
            "payload": {"asset_id": asset["id"], "track_id": "v1"},
        },
    )
    assert placed.status_code == 200, placed.text
    clips = placed.json()["state"]["clips"]
    assert len(clips) == 1
    clip_id = clips[0]["id"]
    assert placed.json()["edl"] is not None

    moved = client.post(
        f"/timelines/{tl_id}/op",
        json={
            "op": "move",
            "payload": {"clip_id": clip_id, "timeline_in_ms": 500},
        },
    )
    assert moved.status_code == 200
    assert moved.json()["state"]["clips"][0]["timeline_in_ms"] == 500

    trimmed = client.post(
        f"/timelines/{tl_id}/op",
        json={
            "op": "trim",
            "payload": {"clip_id": clip_id, "source_in_ms": 0, "source_out_ms": 800},
        },
    )
    assert trimmed.status_code == 200
    c = trimmed.json()["state"]["clips"][0]
    assert c["timeline_out_ms"] - c["timeline_in_ms"] == 800

    tx = client.post(
        f"/timelines/{tl_id}/op",
        json={
            "op": "set_transition",
            "payload": {"clip_id": clip_id, "transition": "fade"},
        },
    )
    assert tx.json()["state"]["clips"][0]["transition"] == "fade"

    undone = client.post(f"/timelines/{tl_id}/undo")
    assert undone.status_code == 200
    assert undone.json()["undo_depth"] >= 1
    redone = client.post(f"/timelines/{tl_id}/redo")
    assert redone.status_code == 200


def test_timeline_sync_from_edl(client: TestClient, sample_video: Path):
    proj = client.post("/projects", json={"name": "EDL Sync"}).json()["project"]
    asset = _import_video(client, proj["id"], sample_video)
    tl = client.post(
        f"/projects/{proj['id']}/timelines", json={"name": "Sync"}
    ).json()
    tl_id = tl["timeline"]["id"]

    edl = {
        "version": 1,
        "project_id": proj["id"],
        "primary_asset_id": asset["id"],
        "provider": "rule_based",
        "clips": [
            {
                "clip_id": "clip_a",
                "asset_id": asset["id"],
                "source_in_ms": 0,
                "source_out_ms": 1000,
                "timeline_in_ms": 0,
                "timeline_out_ms": 1000,
                "track": "v1",
                "transition": "cut",
            },
            {
                "clip_id": "clip_b",
                "asset_id": asset["id"],
                "source_in_ms": 1000,
                "source_out_ms": 1800,
                "timeline_in_ms": 1000,
                "timeline_out_ms": 1800,
                "track": "v1",
                "transition": "fade",
            },
        ],
    }
    synced = client.post(f"/timelines/{tl_id}/sync-edl", json={"edl": edl})
    assert synced.status_code == 200, synced.text
    assert len(synced.json()["state"]["clips"]) == 2


def test_reference_requires_attestation(client: TestClient, sample_video: Path):
    proj = client.post("/projects", json={"name": "Ref"}).json()["project"]
    asset = _import_video(client, proj["id"], sample_video)
    res = client.post(
        f"/projects/{proj['id']}/reference/analyze",
        json={"asset_id": asset["id"], "owner_attested": False},
    )
    assert res.status_code == 400


def test_reference_style_profile(client: TestClient, sample_video: Path):
    proj = client.post("/projects", json={"name": "Ref OK"}).json()["project"]
    asset = _import_video(client, proj["id"], sample_video)
    # Pre-run scenes for faster/stabler analysis
    client.post(f"/assets/{asset['id']}/scenes")
    res = client.post(
        f"/projects/{proj['id']}/reference/analyze",
        json={
            "asset_id": asset["id"],
            "owner_attested": True,
            "name": "Demo style",
        },
    )
    assert res.status_code == 200, res.text
    analysis = res.json()["analysis"]
    assert analysis["ethics"]["copies_logos"] is False
    assert analysis["ethics"]["copies_music"] is False
    assert "shot_duration" in analysis
    assert "colour_palette" in analysis
    assert "aspect" in analysis
    listed = client.get(f"/projects/{proj['id']}/reference/profiles")
    assert listed.status_code == 200
    assert len(listed.json()["profiles"]) >= 1


def test_broll_recommend_and_fallback(client: TestClient, sample_video: Path, tmp_path: Path):
    proj = client.post("/projects", json={"name": "Broll"}).json()["project"]
    primary = _import_video(client, proj["id"], sample_video)

    # Single asset → fallback A-roll
    res = client.post(
        f"/projects/{proj['id']}/broll/recommend",
        json={"primary_asset_id": primary["id"], "keywords": ["city"]},
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["stock_downloads"] is False
    assert body["fallback_a_roll"] is not None
    assert len(body["suggestions"]) >= 1

    # Add a still-like second video with keyword in name
    from app.services.subprocess_util import require_binary, run_argv

    stillish = tmp_path / "city_skyline.mp4"
    ffmpeg = require_binary("ffmpeg")
    run_argv(
        [
            ffmpeg,
            "-y",
            "-f",
            "lavfi",
            "-i",
            "testsrc=size=640x360:rate=24",
            "-t",
            "0.5",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            str(stillish),
        ],
        timeout=30.0,
    )
    secondary = _import_video(client, proj["id"], stillish)
    res2 = client.post(
        f"/projects/{proj['id']}/broll/recommend",
        json={"primary_asset_id": primary["id"], "keywords": ["city"]},
    )
    assert res2.status_code == 200
    ids = {s["asset_id"] for s in res2.json()["suggestions"]}
    assert secondary["id"] in ids


def test_tracking_capabilities_and_run(client: TestClient, sample_video: Path):
    caps = client.get("/tracking/capabilities")
    assert caps.status_code == 200
    body = caps.json()
    assert body["opencv_tracker"] is True
    assert "mediapipe_package" in body

    proj = client.post("/projects", json={"name": "Track"}).json()["project"]
    asset = _import_video(client, proj["id"], sample_video)
    run = client.post(
        f"/projects/{proj['id']}/tracking/run",
        json={"asset_id": asset["id"], "max_frames": 12},
    )
    assert run.status_code == 200, run.text
    result = run.json()["result"]
    assert "confidence" in result
    assert "stubs" in result
    assert "text_behind_subject" in result["stubs"]
    assert "punch_in" in result["stubs"]
