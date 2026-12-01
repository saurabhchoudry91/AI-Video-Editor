"""Automotive / motorsport editing mode — highlights, audio prefs, speed ramps."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from app.db.repository import StudioRepo, new_id, utc_now
from app.services import beat_detect, telemetry, vehicle_detect
from app.services.presets import CAMERA_TAGS, get_builtin
from app.services.transitions import beat_synced_transitions


def mode_status() -> dict[str, Any]:
    return {
        "mode": "motorsport",
        "camera_tags": list(CAMERA_TAGS),
        "presets": ["motorsport_highlight", "motorsport_cinematic", "automotive_cinematic"],
        "telemetry": {
            "overlays": ["lap_timer", "speed", "rpm", "track_map"],
            "fabricates_numbers": False,
            "note": "Overlays require user-supplied telemetry; missing data stays labeled unavailable",
        },
        "audio": {
            "wind_noise_reduction": "preferred",
            "preserve": ["engine", "exhaust"],
            "music_priority": "below_engine",
        },
    }


def tag_asset_camera(
    repo: StudioRepo,
    *,
    project_id: str,
    asset_id: str,
    tag: str,
) -> dict[str, Any]:
    from app.services import multicam

    return multicam.tag_camera_angle(
        repo, project_id=project_id, asset_id=asset_id, tag=tag
    )


def plan_session(
    repo: StudioRepo,
    *,
    project_id: str,
    asset_ids: list[str],
    preset_id: str = "motorsport_highlight",
    name: str = "Motorsport Session",
    music_track_id: str | None = None,
    telemetry_id: str | None = None,
    vehicle_info: dict[str, Any] | None = None,
    race_title: str | None = None,
    enable_slowmo: bool = True,
) -> dict[str, Any]:
    if not repo.get_project(project_id):
        raise ValueError("Project not found")
    if not asset_ids:
        raise ValueError("asset_ids required")

    preset = get_builtin(preset_id) or get_builtin("motorsport_highlight")
    assets = []
    for aid in asset_ids:
        a = repo.get_asset(aid)
        if not a or a["project_id"] != project_id:
            raise ValueError(f"Asset not found: {aid}")
        assets.append(a)

    angles = {a["asset_id"]: a for a in repo.list_camera_angles(project_id)}
    highlights = _select_highlights(repo, assets, angles)
    vehicles = []
    for a in assets:
        if a.get("kind") == "video":
            vehicles.append(
                {
                    "asset_id": a["id"],
                    **vehicle_detect.detect_vehicle_activity(Path(a["path"]), max_frames=24),
                }
            )

    audio_plan = {
        "wind_noise_reduction": True,
        "preserve_engine_exhaust": True,
        "music_under_engine": True,
        "duck_music_vs_engine_db": -8,
        "ffmpeg_hint": "highpass=f=80,lowpass=f=12000,afftdn=nr=12:nf=-25",
        "note": "Prefer engine/exhaust character over music bed; wind reduction is a preference filter",
    }

    speed_ramps = _speed_ramps(assets, enable=enable_slowmo) if enable_slowmo else []

    beat_plan = None
    if music_track_id:
        track = repo.get_music_track(music_track_id)
        if track:
            beats = json.loads(track.get("beat_map_json") or "[]")
            cut_times = [h["timeline_in_ms"] for h in highlights]
            if not cut_times:
                cut_times = [0, 1000, 2000, 3000]
            snapped = beat_detect.snap_cuts_to_beats(cut_times, beats, max_snap_ms=120)
            beat_plan = {
                "music_track_id": music_track_id,
                "snapped_cuts": snapped,
                "transitions": beat_synced_transitions(
                    [s["time_ms"] for s in snapped],
                    kind="cut",
                    intensity="subtle",
                    montage=True,
                ),
                "note": "Phase 5 beat-sync reused for motorsport montage when music present",
            }

    overlay = telemetry.overlay_plan(
        repo,
        project_id=project_id,
        telemetry_id=telemetry_id,
        vehicle_info=vehicle_info,
        race_title=race_title,
    )

    edl_clips = []
    cursor = 0
    for i, h in enumerate(highlights):
        dur = h["duration_ms"]
        speed = 1.0
        for ramp in speed_ramps:
            if ramp.get("highlight_index") == i:
                speed = float(ramp.get("speed") or 1.0)
                dur = int(dur / speed)
        edl_clips.append(
            {
                "clip_id": f"ms_{i}",
                "asset_id": h["asset_id"],
                "source_in_ms": h["source_in_ms"],
                "source_out_ms": h["source_out_ms"],
                "timeline_in_ms": cursor,
                "timeline_out_ms": cursor + max(1, dur),
                "track": "v1",
                "speed": speed,
                "transition": "cut" if preset and preset.pace == "fast" else "fade",
                "camera_tag": h.get("camera_tag"),
                "rationale": h.get("reason"),
                "confidence": h.get("confidence", 0.6),
            }
        )
        cursor += max(1, dur)

    plan = {
        "preset_id": preset.id if preset else preset_id,
        "mode": "motorsport",
        "highlights": highlights,
        "vehicle_detection": vehicles,
        "audio": audio_plan,
        "speed_ramps": speed_ramps,
        "beat_sync": beat_plan,
        "overlays": overlay,
        "edl": {
            "version": 1,
            "project_id": project_id,
            "primary_asset_id": assets[0]["id"],
            "preset_id": preset.id if preset else preset_id,
            "provider": "motorsport",
            "clips": edl_clips,
            "notes": "Motorsport plan — telemetry overlays only when user data present",
        },
        "camera_tags_present": sorted(
            {
                (angles.get(a["id"]) or {}).get("tag")
                for a in assets
                if (angles.get(a["id"]) or {}).get("tag")
            }
        ),
    }

    now = utc_now()
    session = repo.insert_motorsport_session(
        {
            "id": new_id("mss_"),
            "project_id": project_id,
            "name": name,
            "mode": "motorsport",
            "preset_id": preset.id if preset else preset_id,
            "vehicle_info_json": json.dumps(vehicle_info or {}),
            "race_title": race_title,
            "plan_json": json.dumps(plan),
            "created_at": now,
            "updated_at": now,
        }
    )
    return {"session": session, "plan": plan}


def _select_highlights(
    repo: StudioRepo,
    assets: list[dict[str, Any]],
    angles: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    """High-energy highlight windows from scenes + camera tags + motion."""
    highlights: list[dict[str, Any]] = []
    energy_tags = {"onboard", "helmet", "action", "drone", "trackside"}
    for asset in assets:
        if asset.get("kind") != "video":
            continue
        tag = (angles.get(asset["id"]) or {}).get("tag")
        scenes = repo.list_scenes(asset["id"])
        if not scenes:
            dur = int(asset.get("duration_ms") or 2000)
            scenes = [{"start_ms": 0, "end_ms": dur, "index_num": 0}]
        # Prefer middle/high-motion thirds of longer clips
        for sc in scenes:
            start = int(sc.get("start_ms") or 0)
            end = int(sc.get("end_ms") or start)
            length = max(1, end - start)
            # Take a punchy slice from each scene
            take = min(length, 1800 if tag in energy_tags else 1400)
            mid = start + max(0, (length - take) // 2)
            score = 0.5
            if tag in energy_tags:
                score += 0.25
            if length >= 1200:
                score += 0.1
            highlights.append(
                {
                    "asset_id": asset["id"],
                    "camera_tag": tag,
                    "source_in_ms": mid,
                    "source_out_ms": mid + take,
                    "duration_ms": take,
                    "timeline_in_ms": 0,  # filled later for beat sync relative
                    "confidence": round(min(0.95, score), 2),
                    "reason": f"High-energy slice ({tag or 'untagged'}) from scene {sc.get('index_num', 0)}",
                }
            )
    # Order: energy tags first, then by confidence
    rank = {"onboard": 0, "helmet": 1, "action": 2, "drone": 3, "trackside": 4}
    highlights.sort(
        key=lambda h: (
            rank.get(h.get("camera_tag") or "", 9),
            -float(h.get("confidence") or 0),
        )
    )
    # Assign provisional timeline positions for beat sync
    t = 0
    for h in highlights[:10]:
        h["timeline_in_ms"] = t
        t += int(h["duration_ms"])
    return highlights[:10]


def _speed_ramps(assets: list[dict[str, Any]], *, enable: bool) -> list[dict[str, Any]]:
    if not enable:
        return []
    ramps = []
    for i, asset in enumerate(assets[:5]):
        fps = asset.get("fps")
        if fps is None:
            continue
        try:
            fps_f = float(fps)
        except (TypeError, ValueError):
            continue
        # High frame-rate → allow slow-mo; otherwise gentle ramp only
        if fps_f >= 48:
            ramps.append(
                {
                    "highlight_index": i,
                    "asset_id": asset["id"],
                    "source_fps": fps_f,
                    "speed": 0.4,
                    "kind": "slowmo",
                    "reason": f"Frame-rate-aware slow-mo from {fps_f:.1f} fps source",
                }
            )
        elif fps_f >= 30:
            ramps.append(
                {
                    "highlight_index": i,
                    "asset_id": asset["id"],
                    "source_fps": fps_f,
                    "speed": 0.75,
                    "kind": "speed_ramp",
                    "reason": f"Gentle speed ramp from {fps_f:.1f} fps source",
                }
            )
    return ramps
