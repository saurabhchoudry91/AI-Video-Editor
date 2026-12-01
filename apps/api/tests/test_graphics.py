"""Phase 5 music / SFX / motion / transitions / beat-sync tests."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.services.subprocess_util import require_binary, run_argv


def _make_tone(path: Path, *, duration_s: float = 2.0, freq: int = 220) -> Path:
    ffmpeg = require_binary("ffmpeg")
    result = run_argv(
        [
            ffmpeg,
            "-y",
            "-f",
            "lavfi",
            "-i",
            f"sine=frequency={freq}:duration={duration_s}",
            "-c:a",
            "pcm_s16le",
            str(path),
        ],
        timeout=30.0,
    )
    assert result.code == 0 and path.exists()
    return path


def test_music_status(client: TestClient):
    res = client.get("/music/status")
    assert res.status_code == 200
    body = res.json()
    assert body["accepts_user_owned_only"] is True
    assert body["stock_downloads"] is False
    assert "owned" in body["licence_types"]


def test_music_import_requires_attestation(client: TestClient, tmp_path: Path):
    tone = _make_tone(tmp_path / "track.wav")
    res = client.post(
        "/music/import",
        json={
            "path": str(tone),
            "licence_type": "owned",
            "owner_attested": False,
        },
    )
    assert res.status_code == 400


def test_music_import_and_recommend(client: TestClient, tmp_path: Path):
    proj = client.post("/projects", json={"name": "Music Proj"}).json()["project"]
    tone = _make_tone(tmp_path / "owned.wav", duration_s=3.0, freq=440)
    res = client.post(
        "/music/import",
        json={
            "path": str(tone),
            "licence_type": "owned",
            "owner_attested": True,
            "title": "Owned Tone",
            "project_id": proj["id"],
            "mood": "energetic",
        },
    )
    assert res.status_code == 200, res.text
    track = res.json()["track"]
    assert track["owner_attested"] in (1, True)
    assert track["licence_type"] == "owned"
    assert track["tempo_bpm"] is not None

    listed = client.get(f"/music/tracks?project_id={proj['id']}")
    assert listed.status_code == 200
    assert any(t["id"] == track["id"] for t in listed.json()["tracks"])

    rec = client.get(
        f"/music/recommend?project_id={proj['id']}&preset_id=youtube_shorts"
    )
    assert rec.status_code == 200
    assert len(rec.json()["tracks"]) >= 1


def test_beat_sync_conservative(client: TestClient):
    res = client.post(
        "/music/beat-sync",
        json={
            "cut_times_ms": [980, 2505, 5000],
            "beats": [
                {"time_ms": 0, "index": 0},
                {"time_ms": 500, "index": 1},
                {"time_ms": 1000, "index": 2},
                {"time_ms": 1500, "index": 3},
                {"time_ms": 2000, "index": 4},
                {"time_ms": 2500, "index": 5},
                {"time_ms": 3000, "index": 6},
            ],
            "max_snap_ms": 120,
            "montage": False,
        },
    )
    assert res.status_code == 200
    body = res.json()
    snaps = body["snapped_cuts"]
    assert snaps[0]["snapped"] is True and snaps[0]["time_ms"] == 1000
    assert snaps[1]["snapped"] is True and snaps[1]["time_ms"] == 2500
    assert snaps[2]["snapped"] is False  # far from a beat
    assert all(t["kind"] == "cut" for t in body["transitions"])


def test_sfx_library_and_sparse_plan(client: TestClient):
    proj = client.post("/projects", json={"name": "SFX Proj"}).json()["project"]
    res = client.get("/sfx")
    assert res.status_code == 200
    assets = res.json()["assets"]
    assert len(assets) >= 3
    assert all("whoosh" in a["slug"] or "impact" in a["slug"] for a in assets)

    plan = client.post(
        f"/projects/{proj['id']}/sfx/plan",
        json={
            "transition_times_ms": [0, 1000, 2000, 3000, 4000, 5000],
            "intensity": "subtle",
        },
    )
    assert plan.status_code == 200
    placements = plan.json()["placements"]
    assert 1 <= len(placements) <= 4
    assert all(p["volume"] <= 0.35 for p in placements)


def test_transition_catalog(client: TestClient):
    res = client.get("/transitions/catalog")
    assert res.status_code == 200
    body = res.json()
    assert body["default_intensity"] == "subtle"
    kinds = {t["kind"] for t in body["transitions"]}
    assert {"cut", "fade", "whip", "blur"}.issubset(kinds)

    desc = client.post(
        "/transitions/describe",
        json={"kind": "whip", "intensity": "moderate"},
    )
    assert desc.status_code == 200
    assert desc.json()["transition"]["duration_ms"] == 280


def test_motion_preview_and_templates(client: TestClient):
    proj = client.post("/projects", json={"name": "Motion Proj"}).json()["project"]
    templates = client.get("/motion/templates")
    assert templates.status_code == 200
    tbody = templates.json()
    assert tbody["remotion"]["status"] == "pending"
    assert any(t["engine"] == "ass" for t in tbody["templates"])
    assert any(t["engine"] == "remotion" for t in tbody["templates"])

    prev = client.post(
        f"/projects/{proj['id']}/motion/preview",
        json={
            "title": "Phase 5 Title",
            "lower_third": "Lower third",
            "end_card": "End",
            "duration_s": 3.0,
        },
    )
    assert prev.status_code == 200, prev.text
    body = prev.json()
    assert Path(body["render"]["preview_path"]).is_file()
    assert body["remotion"]["status"] == "pending"
    assert body["plan"]["enabled"] is True

    listed = client.get(f"/projects/{proj['id']}/motion/renders")
    assert listed.status_code == 200
    assert len(listed.json()["renders"]) >= 1
