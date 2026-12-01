"""Automotive / motorsport editing mode — highlights, audio prefs, speed ramps."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from app.db.repository import StudioRepo, new_id, utc_now
from app.services import audio_mix, beat_detect, colour, telemetry, tracking, vehicle_detect
from app.services.presets import CAMERA_TAGS, SpeedRampDefaults, get_builtin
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
            "policy": "engine_first",
        },
        "colour": {
            "space": "rec709",
            "log_conversion": False,
            "presets": ["automotive_rec709", "motorsport_rec709", "cinematic"],
        },
        "speed_ramps": {
            "configurable": True,
            "frame_rate_aware": True,
        },
        "tracking": {
            "engines": ["opencv", "mediapipe"],
            "punch_in": "when_confidence_allows",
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
    speed_ramp_overrides: dict[str, Any] | None = None,
    enable_vehicle_tracking: bool = True,
) -> dict[str, Any]:
    if not repo.get_project(project_id):
        raise ValueError("Project not found")
    if not asset_ids:
        raise ValueError("asset_ids required")

    preset = get_builtin(preset_id) or get_builtin("motorsport_highlight")
    assert preset is not None
    assets = []
    for aid in asset_ids:
        a = repo.get_asset(aid)
        if not a or a["project_id"] != project_id:
            raise ValueError(f"Asset not found: {aid}")
        assets.append(a)

    angles = {a["asset_id"]: a for a in repo.list_camera_angles(project_id)}
    highlights = _select_highlights(repo, assets, angles, preset_id=preset.id)
    vehicles = []
    for a in assets:
        if a.get("kind") == "video":
            vehicles.append(
                {
                    "asset_id": a["id"],
                    **vehicle_detect.detect_vehicle_activity(Path(a["path"]), max_frames=24),
                }
            )

    # Engine windows ≈ highlight spans (honest proxy when no separate energy map)
    engine_windows = [
        {
            "start_ms": int(h["timeline_in_ms"]),
            "end_ms": int(h["timeline_in_ms"]) + int(h["duration_ms"]),
        }
        for h in highlights
    ]
    has_engine = any(v.get("detected") for v in vehicles) or bool(highlights)
    duck_db = (
        preset.duck_music_vs_engine_db
        if preset.duck_music_vs_engine_db is not None
        else audio_mix.DEFAULT_ENGINE_DUCK_DB
    )
    audio_plan = audio_mix.engine_first_mix_policy(
        has_music=bool(music_track_id),
        has_engine_audio=has_engine,
        duck_music_vs_engine_db=float(duck_db),
        engine_windows=engine_windows,
        beat_sync_montage=bool(preset.beat_sync_montage),
        wind_noise_reduction=bool(preset.wind_noise_reduction),
    )
    # Keep Phase 7-compatible keys for existing UI/tests
    audio_plan.update(
        {
            "wind_noise_reduction": bool(preset.wind_noise_reduction),
            "preserve_engine_exhaust": bool(preset.preserve_engine_exhaust),
            "music_under_engine": True,
            "duck_music_vs_engine_db": float(duck_db),
        }
    )

    ramp_cfg = _resolve_speed_ramp_config(
        preset.speed_ramps,
        enable_slowmo=enable_slowmo,
        overrides=speed_ramp_overrides,
    )
    speed_ramps = _speed_ramps(assets, config=ramp_cfg) if ramp_cfg.enabled else []

    beat_plan = None
    if music_track_id and (preset.beat_sync_montage or audio_plan.get("beat_sync_allowed")):
        track = repo.get_music_track(music_track_id)
        if track:
            beats = json.loads(track.get("beat_map_json") or "[]")
            cut_times = [h["timeline_in_ms"] for h in highlights]
            if not cut_times:
                cut_times = [0, 1000, 2000, 3000]
            # Cinematic presets snap more loosely; highlight montage snaps tighter
            snap_ms = 160 if preset.pace != "fast" else 100
            snapped = beat_detect.snap_cuts_to_beats(cut_times, beats, max_snap_ms=snap_ms)
            beat_plan = {
                "music_track_id": music_track_id,
                "snapped_cuts": snapped,
                "montage": True,
                "engine_audio_priority": True,
                "music_duck_db": float(duck_db),
                "transitions": beat_synced_transitions(
                    [s["time_ms"] for s in snapped],
                    kind="cut" if preset.pace == "fast" else preset.transition_default,
                    intensity="subtle",
                    montage=True,
                ),
                "note": (
                    "Beat-synced montage cuts; music remains ducked under engine/exhaust "
                    f"by {duck_db} dB so vehicle audio is not drowned"
                ),
            }

    overlay = telemetry.overlay_plan(
        repo,
        project_id=project_id,
        telemetry_id=telemetry_id,
        vehicle_info=vehicle_info,
        race_title=race_title,
    )
    # Graphics density from preset — never invent telemetry numbers
    overlay = _apply_graphics_density(overlay, preset.graphics_density)

    tracking_hooks = []
    if enable_vehicle_tracking:
        tracking_hooks = _vehicle_tracking_hooks(repo, project_id, assets, vehicles)

    grade = colour.resolve_grade(preset.colour_preset)
    colour_plan = {
        "preset": preset.colour_preset,
        "colour_space": preset.colour_space,
        "log_conversion": False,
        "grade": {
            "id": grade.get("id"),
            "brightness": grade.get("brightness"),
            "contrast": grade.get("contrast"),
            "saturation": grade.get("saturation"),
            "temperature": grade.get("temperature"),
            "colour_space": grade.get("colour_space", "rec709"),
            "log_conversion": bool(grade.get("log_conversion", False)),
        },
        "ffmpeg_vf": colour.colour_filter_chain(preset.colour_preset),
        "note": "Rec.709 display-referred grade only — no unknown log conversions",
    }

    edl_clips = []
    cursor = 0
    transition_default = preset.transition_default
    for i, h in enumerate(highlights):
        dur = h["duration_ms"]
        speed = 1.0
        for ramp in speed_ramps:
            if ramp.get("highlight_index") == i:
                speed = float(ramp.get("speed") or 1.0)
                dur = int(dur / speed)
        punch = _punch_in_for_asset(tracking_hooks, h["asset_id"])
        clip: dict[str, Any] = {
            "clip_id": f"ms_{i}",
            "asset_id": h["asset_id"],
            "source_in_ms": h["source_in_ms"],
            "source_out_ms": h["source_out_ms"],
            "timeline_in_ms": cursor,
            "timeline_out_ms": cursor + max(1, dur),
            "track": "v1",
            "speed": speed,
            "transition": "cut" if preset.pace == "fast" else transition_default,
            "camera_tag": h.get("camera_tag"),
            "rationale": h.get("reason"),
            "confidence": h.get("confidence", 0.6),
        }
        if punch:
            clip["punch_in"] = punch
            clip["reframe"] = punch.get("reframe")
        edl_clips.append(clip)
        cursor += max(1, dur)

    plan = {
        "preset_id": preset.id,
        "preset": {
            "id": preset.id,
            "name": preset.name,
            "pace": preset.pace,
            "transition_default": preset.transition_default,
            "colour_preset": preset.colour_preset,
            "colour_space": preset.colour_space,
            "captions_enabled": preset.captions_enabled,
            "captions_density": preset.captions_density,
            "graphics_density": preset.graphics_density,
            "audio_policy": preset.audio_policy,
            "beat_sync_montage": preset.beat_sync_montage,
            "export_aspect": preset.export_aspect,
            "export_fps": preset.export_fps,
            "export_max_duration_s": preset.export_max_duration_s,
            "audio_target_lufs": preset.audio_target_lufs,
            "audio_target_tp": preset.audio_target_tp,
        },
        "mode": "motorsport" if "motorsport" in preset.id else "automotive",
        "highlights": highlights,
        "vehicle_detection": vehicles,
        "vehicle_tracking": tracking_hooks,
        "audio": audio_plan,
        "colour": colour_plan,
        "speed_ramps": speed_ramps,
        "speed_ramp_config": ramp_cfg.model_dump(),
        "beat_sync": beat_plan,
        "overlays": overlay,
        "export_defaults": {
            "aspect": preset.export_aspect,
            "fps": preset.export_fps,
            "max_duration_s": preset.export_max_duration_s,
            "target_lufs": preset.audio_target_lufs,
            "target_tp": preset.audio_target_tp,
            "colour_space": preset.colour_space,
        },
        "edl": {
            "version": 1,
            "project_id": project_id,
            "primary_asset_id": assets[0]["id"],
            "preset_id": preset.id,
            "provider": "motorsport",
            "clips": edl_clips,
            "notes": "Motorsport/automotive plan — telemetry overlays only when user data present",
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
            "mode": plan["mode"],
            "preset_id": preset.id,
            "vehicle_info_json": json.dumps(vehicle_info or {}),
            "race_title": race_title,
            "plan_json": json.dumps(plan),
            "created_at": now,
            "updated_at": now,
        }
    )
    return {"session": session, "plan": plan}


def configure_speed_ramps(
    *,
    enabled: bool = True,
    high_fps_threshold: float = 48.0,
    mid_fps_threshold: float = 30.0,
    high_fps_speed: float = 0.4,
    mid_fps_speed: float = 0.75,
    low_fps_speed: float | None = None,
    max_ramps: int = 5,
) -> SpeedRampDefaults:
    """Public helper / API-facing speed ramp configuration."""
    return SpeedRampDefaults(
        enabled=enabled,
        high_fps_threshold=high_fps_threshold,
        mid_fps_threshold=mid_fps_threshold,
        high_fps_speed=high_fps_speed,
        mid_fps_speed=mid_fps_speed,
        low_fps_speed=low_fps_speed,
        max_ramps=max_ramps,
    )


def _resolve_speed_ramp_config(
    defaults: SpeedRampDefaults,
    *,
    enable_slowmo: bool,
    overrides: dict[str, Any] | None,
) -> SpeedRampDefaults:
    data = defaults.model_dump()
    data["enabled"] = bool(enable_slowmo and defaults.enabled)
    if overrides:
        for key in (
            "enabled",
            "high_fps_threshold",
            "mid_fps_threshold",
            "high_fps_speed",
            "mid_fps_speed",
            "low_fps_speed",
            "max_ramps",
        ):
            if key in overrides and overrides[key] is not None:
                data[key] = overrides[key]
        if "enabled" not in overrides:
            # enable_slowmo still gates unless explicitly overridden
            data["enabled"] = bool(enable_slowmo and data["enabled"])
    return SpeedRampDefaults.model_validate(data)


def _apply_graphics_density(overlay: dict[str, Any], density: str) -> dict[str, Any]:
    out = dict(overlay)
    out["graphics_density"] = density
    if density == "sparse" and out.get("graphics"):
        # Keep only user-provided title/vehicle facts; never invent telemetry
        out["graphics"] = out["graphics"][:2]
    if out.get("missing_telemetry"):
        out["ui"] = {
            "label": "Telemetry unavailable",
            "honest": True,
            "message": out.get("note")
            or "No user telemetry — speed/RPM/lap/map overlays not shown",
        }
    return out


def _vehicle_tracking_hooks(
    repo: StudioRepo,
    project_id: str,
    assets: list[dict[str, Any]],
    vehicles: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    by_asset = {v["asset_id"]: v for v in vehicles}
    hooks: list[dict[str, Any]] = []
    for asset in assets:
        if asset.get("kind") != "video":
            continue
        motion = by_asset.get(asset["id"]) or {}
        # Prefer OpenCV/MediaPipe subject track when motion suggests a vehicle
        if not motion.get("detected") and float(motion.get("confidence") or 0) < 0.25:
            hooks.append(
                {
                    "asset_id": asset["id"],
                    "available": False,
                    "reason": "Low vehicle motion confidence — punch-in skipped",
                    "confidence": float(motion.get("confidence") or 0),
                }
            )
            continue
        try:
            tracked = tracking.track_subject(
                repo, project_id=project_id, asset_id=asset["id"], max_frames=20
            )
        except Exception as exc:  # noqa: BLE001
            hooks.append(
                {
                    "asset_id": asset["id"],
                    "available": False,
                    "reason": f"Tracking failed: {exc}",
                    "confidence": 0.0,
                }
            )
            continue
        result = tracked.get("result") or {}
        conf = float(result.get("confidence") or 0)
        punch = (result.get("stubs") or {}).get("punch_in") or {}
        bbox = result.get("bbox_norm")
        available = conf >= 0.55 and bool(punch.get("available"))
        reframe = None
        if available and bbox and len(bbox) == 4:
            # Gentle punch-in toward tracked bbox center, clamped
            x0, y0, x1, y1 = bbox
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            half_w = min(0.42, max(0.28, (x1 - x0) * 0.65))
            half_h = min(0.42, max(0.28, (y1 - y0) * 0.65))
            reframe = {
                "crop_norm": [
                    round(max(0.0, cx - half_w), 4),
                    round(max(0.0, cy - half_h), 4),
                    round(min(1.0, cx + half_w), 4),
                    round(min(1.0, cy + half_h), 4),
                ],
                "strength": 0.35,
                "confidence": conf,
            }
        hooks.append(
            {
                "asset_id": asset["id"],
                "available": available,
                "engine": tracked.get("engine") or result.get("engine"),
                "confidence": conf,
                "bbox_norm": bbox,
                "punch_in": {
                    "available": available,
                    "status": "ready" if available else punch.get("status", "blocked_low_confidence"),
                    "crop_hint": bbox,
                    "reframe": reframe,
                    "note": (
                        "Punch-in / reframe gated on tracking confidence"
                        if available
                        else "Confidence too low for punch-in"
                    ),
                },
                "vehicle_motion": {
                    "detected": motion.get("detected"),
                    "confidence": motion.get("confidence"),
                    "engine": motion.get("engine"),
                },
            }
        )
    return hooks


def _punch_in_for_asset(
    hooks: list[dict[str, Any]], asset_id: str
) -> dict[str, Any] | None:
    for h in hooks:
        if h.get("asset_id") == asset_id and h.get("available"):
            punch = h.get("punch_in") or {}
            if punch.get("available"):
                return punch
    return None


def _select_highlights(
    repo: StudioRepo,
    assets: list[dict[str, Any]],
    angles: dict[str, dict[str, Any]],
    *,
    preset_id: str,
) -> list[dict[str, Any]]:
    """High-energy highlight windows from scenes + camera tags + motion."""
    highlights: list[dict[str, Any]] = []
    energy_tags = {"onboard", "helmet", "action", "drone", "trackside"}
    # Cinematic automotive prefers slightly longer takes
    cinematic = preset_id in {"motorsport_cinematic", "automotive_cinematic"}
    for asset in assets:
        if asset.get("kind") != "video":
            continue
        tag = (angles.get(asset["id"]) or {}).get("tag")
        scenes = repo.list_scenes(asset["id"])
        if not scenes:
            dur = int(asset.get("duration_ms") or 2000)
            scenes = [{"start_ms": 0, "end_ms": dur, "index_num": 0}]
        for sc in scenes:
            start = int(sc.get("start_ms") or 0)
            end = int(sc.get("end_ms") or start)
            length = max(1, end - start)
            if cinematic:
                take = min(length, 2400 if tag in energy_tags else 2000)
            else:
                take = min(length, 1800 if tag in energy_tags else 1400)
            mid = start + max(0, (length - take) // 2)
            score = 0.5
            if tag in energy_tags:
                score += 0.25
            if tag in {"onboard", "helmet"}:
                score += 0.08  # motorcycle / track-day onboard bias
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
    rank = {"onboard": 0, "helmet": 1, "action": 2, "drone": 3, "trackside": 4}
    highlights.sort(
        key=lambda h: (
            rank.get(h.get("camera_tag") or "", 9),
            -float(h.get("confidence") or 0),
        )
    )
    t = 0
    for h in highlights[:10]:
        h["timeline_in_ms"] = t
        t += int(h["duration_ms"])
    return highlights[:10]


def _speed_ramps(
    assets: list[dict[str, Any]],
    *,
    config: SpeedRampDefaults,
) -> list[dict[str, Any]]:
    if not config.enabled:
        return []
    ramps: list[dict[str, Any]] = []
    for i, asset in enumerate(assets[: max(1, config.max_ramps)]):
        fps = asset.get("fps")
        if fps is None:
            continue
        try:
            fps_f = float(fps)
        except (TypeError, ValueError):
            continue
        if fps_f >= config.high_fps_threshold:
            ramps.append(
                {
                    "highlight_index": i,
                    "asset_id": asset["id"],
                    "source_fps": fps_f,
                    "speed": float(config.high_fps_speed),
                    "kind": "slowmo",
                    "config": config.model_dump(),
                    "reason": (
                        f"Frame-rate-aware slow-mo from {fps_f:.1f} fps "
                        f"(≥{config.high_fps_threshold:g} fps → {config.high_fps_speed}x)"
                    ),
                }
            )
        elif fps_f >= config.mid_fps_threshold:
            ramps.append(
                {
                    "highlight_index": i,
                    "asset_id": asset["id"],
                    "source_fps": fps_f,
                    "speed": float(config.mid_fps_speed),
                    "kind": "speed_ramp",
                    "config": config.model_dump(),
                    "reason": (
                        f"Gentle speed ramp from {fps_f:.1f} fps "
                        f"(≥{config.mid_fps_threshold:g} fps → {config.mid_fps_speed}x)"
                    ),
                }
            )
        elif config.low_fps_speed is not None:
            ramps.append(
                {
                    "highlight_index": i,
                    "asset_id": asset["id"],
                    "source_fps": fps_f,
                    "speed": float(config.low_fps_speed),
                    "kind": "speed_ramp",
                    "config": config.model_dump(),
                    "reason": f"Configured low-fps ramp from {fps_f:.1f} fps → {config.low_fps_speed}x",
                }
            )
    return ramps
