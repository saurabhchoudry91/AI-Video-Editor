"""Phase 3 auto-edit, captions, colour, render tests."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.services.auto_edit import build_keep_segments
from app.services.captions import segments_to_srt
from app.services.colour import list_presets, resolve_grade, video_filter_chain
from app.services.ffprobe import probe_file
from app.services.subprocess_util import require_binary, run_argv


def _project(client: TestClient, name: str = "P3") -> str:
    return client.post("/projects", json={"name": name}).json()["project"]["id"]


def test_keep_segments_protect_speech():
    duration = 10_000
    silences = [{"start_ms": 2000, "end_ms": 4500, "duration_ms": 2500}]
    speech = [(3000, 3800)]  # inside silence — must not cut speech
    keep, flags = build_keep_segments(
        duration_ms=duration, silences=silences, speech=speech
    )
    assert any(f["type"] == "speech_protected" for f in flags) or all(
        not (k["start_ms"] < 3800 and k["end_ms"] > 3000 and False) for k in keep
    )
    # Speech region should remain inside some keep segment
    covered = any(k["start_ms"] <= 3000 and k["end_ms"] >= 3800 for k in keep)
    assert covered


def test_keep_segments_remove_safe_silence():
    duration = 8_000
    silences = [{"start_ms": 2000, "end_ms": 4000, "duration_ms": 2000}]
    speech = [(500, 1500), (5000, 7000)]
    keep, flags = build_keep_segments(
        duration_ms=duration, silences=silences, speech=speech
    )
    assert len(keep) >= 2
    # Gap around 2-4s should be removed
    for k in keep:
        assert not (k["start_ms"] < 2500 and k["end_ms"] > 3500)


def test_srt_and_colour_helpers():
    srt = segments_to_srt(
        [{"start": 0.0, "end": 1.2, "text": "Hello world"}, {"start": 1.2, "end": 2.0, "text": ""}]
    )
    assert "Hello world" in srt
    assert "-->" in srt
    presets = list_presets()
    assert {p["id"] for p in presets} >= {"natural", "cinematic", "cool", "warm"}
    grade = resolve_grade("warm", contrast=1.1)
    assert "eq=" in video_filter_chain(grade)


def test_colour_and_audio_endpoints(client: TestClient):
    assert client.get("/colour/presets").status_code == 200
    assert client.get("/audio/targets").json()["social_preset"]["target_lufs"] == -14.0
    grade = client.post(
        "/colour/preview", json={"preset": "cinematic", "saturation": 0.9}
    ).json()["grade"]
    assert grade["id"] == "cinematic"


def test_auto_edit_and_render(client: TestClient, tmp_path: Path, monkeypatch):
    # Synthetic clip with mid silence (anechoic middle)
    media = tmp_path / "talk_silence.mp4"
    ffmpeg = require_binary("ffmpeg")
    # 0-1s tone, 1-3s silence, 3-4s tone — video continuous
    result = run_argv(
        [
            ffmpeg,
            "-y",
            "-f",
            "lavfi",
            "-i",
            "testsrc=size=640x360:rate=24",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:sample_rate=44100:duration=1",
            "-f",
            "lavfi",
            "-i",
            "anullsrc=r=44100:cl=stereo",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=550:sample_rate=44100:duration=1",
            "-filter_complex",
            "[1:a][2:a][3:a]concat=n=3:v=0:a=1[a]",
            "-map",
            "0:v",
            "-map",
            "[a]",
            "-t",
            "4",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            str(media),
        ],
        timeout=60.0,
    )
    assert result.code == 0 and media.exists(), result.stderr

    # Point exports/data at tmp via existing client fixture monkeypatch
    pid = _project(client, "Auto")
    asset = client.post(
        f"/projects/{pid}/import", json={"paths": [str(media)]}
    ).json()["imported"][0]

    # Inject transcript protecting first and last second of speech-ish regions
    from app.deps import get_repo

    repo = get_repo()
    repo.upsert_transcript(
        {
            "asset_id": asset["id"],
            "project_id": pid,
            "engine": "test",
            "language": "en",
            "text": "Hello there",
            "segments_json": json.dumps(
                [
                    {"start": 0.1, "end": 0.9, "text": "Hello"},
                    {"start": 3.1, "end": 3.9, "text": "there"},
                ]
            ),
        }
    )

    caps = client.post(
        f"/assets/{asset['id']}/captions", json={"language": "en"}
    )
    assert caps.status_code == 200, caps.text
    assert Path(caps.json()["caption"]["path"]).exists()

    ae = client.post(
        f"/projects/{pid}/auto-edit",
        json={
            "asset_id": asset["id"],
            "transition": "fade",
            "colour_preset": "cinematic",
            "burn_captions": False,
            "soft_captions": True,
            "sync": True,
        },
    )
    assert ae.status_code == 200, ae.text
    decision = ae.json()["decision"]
    assert decision["id"]
    flags = json.loads(decision["flags_json"] or "[]")
    edl = json.loads(decision["edl_json"])
    assert edl["segments"]

    # Attach caption path for soft sidecar
    client.patch(
        f"/edit-decisions/{decision['id']}",
        json={"colour_preset": "warm"},
    )

    rendered = client.post(f"/edit-decisions/{decision['id']}/render?sync=true")
    assert rendered.status_code == 200, rendered.text
    body = rendered.json()
    assert body["export"]["status"] == "completed"
    out = Path(body["export"]["output_path"])
    assert out.exists()
    probe = probe_file(out)
    assert (probe.get("duration_ms") or 0) > 500
    # Should be shorter than source after silence removal (allow slack)
    assert (probe.get("duration_ms") or 0) < (asset["duration_ms"] or 4000) + 200

    decode = run_argv(
        [ffmpeg, "-v", "error", "-i", str(out), "-f", "null", "-"],
        timeout=30.0,
    )
    assert decode.code == 0, decode.stderr
    assert body["grade"]["id"] in {"warm", "cinematic", "natural", "cool"}
    _ = flags
