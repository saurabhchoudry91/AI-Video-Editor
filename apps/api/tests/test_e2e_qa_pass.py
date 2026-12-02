"""E2E QA pass regressions: aspect delivery, ASS captions, speech protection flags."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.services.captions import segments_to_ass, segments_to_srt
from app.services.formats import (
    aspect_scale_crop_filter,
    normalize_aspect,
    resolve_export_aspect,
)
from app.services.ffprobe import probe_file
from app.services.subprocess_util import require_binary, run_argv


def _synth_clip(tmp_path: Path, name: str = "src.mp4", duration: float = 3.2) -> Path:
    media = tmp_path / name
    ffmpeg = require_binary("ffmpeg")
    result = run_argv(
        [
            ffmpeg,
            "-y",
            "-f",
            "lavfi",
            "-i",
            f"color=c=0x224466:s=1280x720:d={duration}:r=30",
            "-f",
            "lavfi",
            "-i",
            f"sine=frequency=440:sample_rate=44100:duration={duration}",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-shortest",
            str(media),
        ],
        timeout=60.0,
    )
    assert result.code == 0 and media.exists(), result.stderr
    return media


def test_aspect_helpers():
    assert normalize_aspect("9x16") == "9:16"
    assert resolve_export_aspect(platform="instagram_reels") == "9:16"
    assert resolve_export_aspect(platform="youtube") == "16:9"
    assert resolve_export_aspect(platform="facebook_feed") == "1:1"
    assert "crop=720:1280" in (aspect_scale_crop_filter("9:16") or "")


def test_ass_caption_generation():
    segs = [{"start": 0.0, "end": 1.2, "text": "Hello world"}]
    srt = segments_to_srt(segs)
    ass = segments_to_ass(segs)
    assert "Hello world" in srt
    assert "[Script Info]" in ass
    assert "Dialogue:" in ass
    assert "Hello world" in ass


def test_vertical_auto_edit_render(client: TestClient, tmp_path: Path):
    media = _synth_clip(tmp_path)
    pid = client.post("/projects", json={"name": "Aspect QA"}).json()["project"]["id"]
    imported = client.post(
        f"/projects/{pid}/import", json={"paths": [str(media)]}
    ).json()
    assert imported["errors"] == []
    asset_id = imported["imported"][0]["id"]

    ae = client.post(
        f"/projects/{pid}/auto-edit",
        json={
            "asset_id": asset_id,
            "platform": "youtube_shorts",
            "colour_preset": "cool",
            "transition": "cut",
            "protect_speech": True,
            "target_lufs": -14.0,
            "target_tp": -1.0,
            "sync": True,
        },
    ).json()
    assert ae["edl"]["export_aspect"] == "9:16"
    decision_id = ae["decision"]["id"]

    rendered = client.post(f"/edit-decisions/{decision_id}/render?sync=true")
    assert rendered.status_code == 200, rendered.text
    body = rendered.json()
    assert body["export"]["status"] == "completed"
    assert body["export_aspect"] == "9:16"
    probe = body["probe"]
    assert probe["width"] == 720
    assert probe["height"] == 1280
    out = Path(body["export"]["output_path"])
    assert out.is_file()
    decode = run_argv(
        [require_binary("ffmpeg"), "-v", "error", "-i", str(out), "-f", "null", "-"],
        timeout=60.0,
    )
    assert decode.code == 0


def test_director_shorts_materialize_aspect(client: TestClient, tmp_path: Path):
    media = _synth_clip(tmp_path, "dir.mp4")
    pid = client.post("/projects", json={"name": "Director Aspect"}).json()["project"][
        "id"
    ]
    asset_id = client.post(
        f"/projects/{pid}/import", json={"paths": [str(media)]}
    ).json()["imported"][0]["id"]

    plan = client.post(
        f"/projects/{pid}/director/plan",
        json={
            "asset_id": asset_id,
            "preset_id": "youtube_shorts",
            "platform": "youtube_shorts",
            "sync": True,
        },
    ).json()
    mat = client.post(f"/director/plans/{plan['plan']['id']}/materialize").json()
    edl = json.loads(mat["decision"]["edl_json"])
    assert edl["export_aspect"] == "9:16"
    assert mat["export_aspect"] == "9:16"

    rendered = client.post(
        f"/edit-decisions/{mat['decision']['id']}/render?sync=true"
    ).json()
    assert rendered["probe"]["width"] == 720
    assert rendered["probe"]["height"] == 1280


def test_captions_write_ass(client: TestClient, tmp_path: Path, monkeypatch):
    media = _synth_clip(tmp_path, "cap.mp4", duration=2.0)
    pid = client.post("/projects", json={"name": "Cap ASS"}).json()["project"]["id"]
    asset_id = client.post(
        f"/projects/{pid}/import", json={"paths": [str(media)]}
    ).json()["imported"][0]["id"]

    # Inject a fake transcript so captions do not need Faster-Whisper
    from app.deps import get_repo

    repo = get_repo()
    from app.db.repository import new_id, utc_now

    repo.upsert_transcript(
        {
            "id": new_id("tr_"),
            "asset_id": asset_id,
            "project_id": pid,
            "engine": "test",
            "language": "en",
            "text": "Caption test line",
            "segments_json": json.dumps(
                [{"start": 0.0, "end": 1.5, "text": "Caption test line"}]
            ),
            "created_at": utc_now(),
        }
    )

    caps = client.post(
        f"/assets/{asset_id}/captions", json={"language": "en", "write_ass": True}
    )
    assert caps.status_code == 200, caps.text
    body = caps.json()
    assert body["ass_path"]
    assert Path(body["ass_path"]).is_file()
    assert Path(body["caption"]["path"]).is_file()
    listed = client.get(f"/assets/{asset_id}/captions").json()["captions"]
    formats = {c["format"] for c in listed}
    assert "srt" in formats and "ass" in formats


def test_telemetry_rejects_missing_and_unattested(client: TestClient, tmp_path: Path):
    pid = client.post("/projects", json={"name": "Tel"}).json()["project"]["id"]
    missing = client.post(
        f"/projects/{pid}/telemetry/import",
        json={"path": str(tmp_path / "nope.csv"), "owner_attested": True},
    )
    assert missing.status_code in {400, 404}

    csv = tmp_path / "lap.csv"
    csv.write_text("time_s,speed_kmh,rpm\n0,10,1000\n1,20,2000\n", encoding="utf-8")
    no_attest = client.post(
        f"/projects/{pid}/telemetry/import",
        json={"path": str(csv), "owner_attested": False},
    )
    assert no_attest.status_code == 400

    ok = client.post(
        f"/projects/{pid}/telemetry/import",
        json={"path": str(csv), "owner_attested": True},
    )
    assert ok.status_code == 200, ok.text


def test_facebook_feed_square_render(client: TestClient, tmp_path: Path):
    media = _synth_clip(tmp_path, "fb.mp4")
    pid = client.post("/projects", json={"name": "FB"}).json()["project"]["id"]
    asset_id = client.post(
        f"/projects/{pid}/import", json={"paths": [str(media)]}
    ).json()["imported"][0]["id"]
    ae = client.post(
        f"/projects/{pid}/auto-edit",
        json={
            "asset_id": asset_id,
            "platform": "facebook_feed",
            "sync": True,
        },
    ).json()
    assert ae["edl"]["export_aspect"] == "1:1"
    rendered = client.post(
        f"/edit-decisions/{ae['decision']['id']}/render?sync=true"
    ).json()
    assert rendered["probe"]["width"] == rendered["probe"]["height"] == 1080
    probe_file(Path(rendered["export"]["output_path"]))
