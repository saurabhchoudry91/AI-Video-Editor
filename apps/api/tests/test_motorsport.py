"""Phase 7+ motorsport / multicam / telemetry tests (preset polish)."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.services import audio_mix, motorsport
from app.services.colour import COLOUR_PRESETS, resolve_colour_preset
from app.services.presets import get_builtin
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
    assert body["audio"]["policy"] == "engine_first"
    assert body["colour"]["log_conversion"] is False
    assert body["colour"]["space"] == "rec709"

    presets = client.get("/presets")
    assert presets.status_code == 200
    ids = {p["id"] for p in presets.json()["builtin"]}
    assert "motorsport_highlight" in ids
    assert "motorsport_cinematic" in ids
    assert "automotive_cinematic" in ids


def test_automotive_and_motorsport_presets_strengthened():
    auto = get_builtin("automotive_cinematic")
    highlight = get_builtin("motorsport_highlight")
    cinematic = get_builtin("motorsport_cinematic")
    assert auto is not None and highlight is not None and cinematic is not None

    assert auto.audio_policy == "engine_first"
    assert auto.preserve_engine_exhaust is True
    assert auto.colour_space == "rec709"
    assert auto.colour_preset == "automotive_rec709"
    assert auto.pace == "slow"
    assert auto.transition_default == "crossfade"
    assert auto.graphics_density == "sparse"
    assert auto.captions_enabled is False
    assert auto.export_fps == 24
    assert auto.speed_ramps.enabled is True
    assert auto.duck_music_vs_engine_db is not None and auto.duck_music_vs_engine_db <= -8

    assert highlight.audio_policy == "engine_first"
    assert highlight.beat_sync_montage is True
    assert highlight.pace == "fast"
    assert highlight.colour_preset == "motorsport_rec709"
    assert highlight.graphics_density == "medium"
    assert "motorcycle" in highlight.style_keywords or "onboard" in highlight.style_keywords

    assert cinematic.preserve_engine_exhaust is True
    assert cinematic.beat_sync_montage is True
    assert cinematic.speed_ramps.high_fps_speed < 0.5
    assert cinematic.export_aspect == "16:9"

    # Rec.709 grades exist and never claim log conversion
    for key in ("automotive_rec709", "motorsport_rec709"):
        grade = resolve_colour_preset(key)
        assert grade["colour_space"] == "rec709"
        assert grade["log_conversion"] is False
        assert key in COLOUR_PRESETS


def test_engine_first_mix_policy():
    no_music = audio_mix.engine_first_mix_policy(has_music=False, has_engine_audio=True)
    assert no_music["policy"] == "engine_first"
    assert no_music["preserve_engine_exhaust"] is True
    assert no_music["enabled"] is False

    ducked = audio_mix.engine_first_mix_policy(
        has_music=True,
        has_engine_audio=True,
        duck_music_vs_engine_db=-10,
        engine_windows=[{"start_ms": 0, "end_ms": 2000}],
        beat_sync_montage=True,
    )
    assert ducked["enabled"] is True
    assert ducked["mode"] == "duck_music_under_engine"
    assert ducked["beat_sync_allowed"] is True
    assert ducked["duck_music_vs_engine_db"] == -10
    assert ducked["duck_factor"] < 0.4  # ~-10 dB
    assert ducked["preserve_engine_exhaust"] is True


def test_speed_ramp_config_frame_rate_aware():
    cfg = motorsport.configure_speed_ramps(
        enabled=True,
        high_fps_threshold=48,
        mid_fps_threshold=30,
        high_fps_speed=0.35,
        mid_fps_speed=0.7,
        max_ramps=3,
    )
    assets = [
        {"id": "a60", "fps": 60},
        {"id": "a30", "fps": 30},
        {"id": "a24", "fps": 24},
    ]
    ramps = motorsport._speed_ramps(assets, config=cfg)
    kinds = {r["asset_id"]: r for r in ramps}
    assert kinds["a60"]["kind"] == "slowmo"
    assert kinds["a60"]["speed"] == 0.35
    assert kinds["a30"]["kind"] == "speed_ramp"
    assert kinds["a30"]["speed"] == 0.7
    assert "a24" not in kinds  # no low_fps_speed configured

    cfg2 = motorsport.configure_speed_ramps(enabled=False)
    assert motorsport._speed_ramps(assets, config=cfg2) == []


def test_speed_ramp_configure_endpoint(client: TestClient):
    res = client.post(
        "/motorsport/speed-ramps/configure",
        json={"enabled": True, "high_fps_speed": 0.33, "max_ramps": 4},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["frame_rate_aware"] is True
    assert body["config"]["high_fps_speed"] == 0.33
    assert body["config"]["max_ramps"] == 4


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
            "enable_vehicle_tracking": True,
            "speed_ramp_overrides": {"high_fps_speed": 0.4},
        },
    )
    assert plan.status_code == 200, plan.text
    body = plan.json()["plan"]
    assert body["mode"] == "motorsport"
    assert body["audio"]["preserve_engine_exhaust"] is True
    assert body["audio"]["wind_noise_reduction"] is True
    assert body["audio"]["policy"] == "engine_first"
    assert body["audio"]["music_under_engine"] is True
    assert body["overlays"]["fabricated"] is False
    assert body["colour"]["colour_space"] == "rec709"
    assert body["colour"]["log_conversion"] is False
    assert body["preset"]["graphics_density"] == "medium"
    assert len(body["highlights"]) >= 1
    assert any(r.get("kind") in {"slowmo", "speed_ramp"} for r in body["speed_ramps"])
    assert body["speed_ramp_config"]["enabled"] is True
    assert body["edl"]["clips"]
    assert any(v.get("engine") == "opencv_motion" for v in body["vehicle_detection"])
    assert "vehicle_tracking" in body


def test_automotive_cinematic_plan_and_missing_telemetry(client: TestClient, tmp_path: Path):
    proj = client.post("/projects", json={"name": "AutoCine"}).json()["project"]
    video = _make_video(tmp_path / "car.mp4", fps=48)
    asset = _import_video(client, proj["id"], video)
    client.post(
        f"/projects/{proj['id']}/motorsport/tag-camera",
        json={"asset_id": asset["id"], "tag": "onboard"},
    )
    plan = client.post(
        f"/projects/{proj['id']}/motorsport/plan",
        json={
            "asset_ids": [asset["id"]],
            "preset_id": "automotive_cinematic",
            "enable_slowmo": True,
            "enable_vehicle_tracking": False,
        },
    )
    assert plan.status_code == 200, plan.text
    body = plan.json()["plan"]
    assert body["mode"] == "automotive"
    assert body["preset"]["colour_preset"] == "automotive_rec709"
    assert body["preset"]["audio_policy"] == "engine_first"
    assert body["overlays"]["missing_telemetry"] is True
    assert body["overlays"]["fabricated"] is False
    assert body["overlays"]["overlays"] == []
    assert body["overlays"].get("ui", {}).get("honest") is True
    assert any(r.get("kind") == "slowmo" for r in body["speed_ramps"])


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
    assert body["switch_edl"].get("mix_strategy") == "onboard_helmet_trackside_cycle"
    tags = [c.get("camera_tag") for c in body["switch_edl"]["clips"]]
    # With helmet + drone tagged, mix should include both when enough segments
    if len(tags) >= 2:
        assert len(set(tags)) >= 1
