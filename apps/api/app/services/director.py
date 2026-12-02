"""AI Director orchestration — plans from representations, not full-video vision."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable

from app.db.repository import StudioRepo, new_id, utc_now
from app.services.auto_edit import build_keep_segments
from app.services.edl_schema import (
    AudioParams,
    CaptionRef,
    ColourGrade,
    EDLClip,
    MusicSync,
    StructuredEDL,
    validate_edl,
)
from app.services.presets import PresetDefinition, get_builtin
from app.services.providers import OFFLINE_LIMITS, ProviderError, get_provider
from app.services.silence import detect_silences


ProgressCb = Callable[[float, str], None]


def _resolve_preset(preset_id: str | None, custom: dict[str, Any] | None) -> PresetDefinition:
    if custom:
        return PresetDefinition.model_validate(custom)
    preset = get_builtin(preset_id or "talking_head")
    if not preset:
        preset = get_builtin("talking_head")
    assert preset is not None
    return preset


def build_director_plan(
    repo: StudioRepo,
    *,
    project_id: str,
    asset_id: str,
    preset_id: str = "talking_head",
    platform: str | None = None,
    style_notes: str | None = None,
    provider_name: str = "rule_based",
    custom_preset: dict[str, Any] | None = None,
    consent_external: bool = False,
    on_progress: ProgressCb | None = None,
) -> dict[str, Any]:
    project = repo.get_project(project_id)
    asset = repo.get_asset(asset_id)
    if not project or not asset or asset["project_id"] != project_id:
        raise ValueError("Project/asset not found")
    if asset["kind"] != "video":
        raise ValueError("Director requires a video asset")

    preset = _resolve_preset(preset_id, custom_preset)
    provider = get_provider(provider_name)
    if provider_name in {"openai", "anthropic"}:
        if not consent_external:
            raise ProviderError(
                "External provider requires consent_external=true before any cloud call. "
                + OFFLINE_LIMITS
            )
        from app.services.connectivity import probe_internet

        net = probe_internet(timeout_s=1.5)
        if not net.get("online"):
            raise ProviderError(
                "External provider requires internet connectivity. "
                "Local rule-based director still works offline — switch provider to rule_based."
            )
        # Strategy generation remains stubbed: record consent + online, execute rule-based.
        provider = get_provider("rule_based")
        provider_name = "rule_based_with_consent_online"

    if on_progress:
        on_progress(0.1, "Collecting representations (scenes/transcript/silence)")

    scenes = repo.list_scenes(asset_id)
    transcript = repo.get_transcript(asset_id)
    transcript_text = (transcript or {}).get("text") or ""
    segments = json.loads((transcript or {}).get("segments_json") or "[]")
    silences = detect_silences(Path(asset["path"]))
    duration_ms = int(asset.get("duration_ms") or 0)
    if duration_ms <= 0:
        raise ValueError("Asset duration unknown")

    # Frame/summary placeholders — never pretend full-video vision
    representations = {
        "scenes": scenes,
        "transcript_segments": segments,
        "transcript_summary": transcript_text[:500],
        "silence_cues": silences,
        "asset_meta": {
            "width": asset.get("width"),
            "height": asset.get("height"),
            "fps": asset.get("fps"),
            "duration_ms": duration_ms,
        },
        "frame_samples": [],  # reserved; not extracted in Phase 4
        "disclaimer": OFFLINE_LIMITS,
    }

    context = {
        "preset": preset.model_dump(),
        "platform": platform or (preset.platform_hints[0] if preset.platform_hints else None),
        "style_notes": style_notes or "",
        "scenes": scenes,
        "silences": silences,
        "transcript_text": transcript_text,
    }
    if on_progress:
        on_progress(0.35, f"Provider strategy ({provider.name})")
    strategy = provider.propose_strategy(context)
    # Strip any accidental secret-looking keys
    strategy.pop("api_key", None)
    strategy.pop("authorization", None)

    if on_progress:
        on_progress(0.55, "Building speech-protected keep segments")
    speech = []
    for seg in segments:
        if not (seg.get("text") or "").strip():
            continue
        speech.append(
            (int(float(seg.get("start") or 0) * 1000), int(float(seg.get("end") or 0) * 1000))
        )
    # Filter silences by preset pace / max pause
    max_pause = int(strategy.get("max_pause_ms") or preset.max_pause_ms)
    usable_silences = [s for s in silences if s.get("duration_ms", 0) >= max_pause]
    keep, flags = build_keep_segments(
        duration_ms=duration_ms,
        silences=usable_silences,
        speech=speech,
        scenes=scenes or None,
    )

    transition = strategy.get("transition_default") or preset.transition_default
    colour = strategy.get("colour_preset") or preset.colour_preset
    if transition not in {"cut", "fade", "crossfade", "dissolve"}:
        transition = "cut"

    # Optional short-form duration clamp
    max_dur_ms = (
        int(preset.export_max_duration_s * 1000)
        if preset.export_max_duration_s
        else None
    )

    clips: list[EDLClip] = []
    timeline_cursor = 0
    for i, seg in enumerate(keep):
        src_in = int(seg["start_ms"])
        src_out = int(seg["end_ms"])
        dur = src_out - src_in
        if max_dur_ms is not None and timeline_cursor >= max_dur_ms:
            flags.append(
                {
                    "type": "duration_clamp",
                    "message": f"Stopped at preset max duration {preset.export_max_duration_s}s",
                }
            )
            break
        if max_dur_ms is not None and timeline_cursor + dur > max_dur_ms:
            src_out = src_in + max(1, max_dur_ms - timeline_cursor)
            dur = src_out - src_in
        conf = 0.85
        if any(
            f.get("type") == "uncertain_cut"
            and f.get("start_ms") is not None
            and abs(f["start_ms"] - src_in) < 50
            for f in flags
        ):
            conf = 0.55
        clip = EDLClip(
            clip_id=f"c{i+1:03d}",
            asset_id=asset_id,
            source_in_ms=src_in,
            source_out_ms=src_out,
            timeline_in_ms=timeline_cursor,
            timeline_out_ms=timeline_cursor + dur,
            track="v1",
            speed=1.0,
            transition=transition if i > 0 else "cut",  # type: ignore[arg-type]
            colour=ColourGrade(preset=colour),
            audio=AudioParams(
                target_lufs=preset.audio_target_lufs,
                target_tp=preset.audio_target_tp,
            ),
            captions=CaptionRef(
                enabled=preset.captions_enabled,
                burn_in=preset.captions_burn_in,
                language="en",
            ),
            rationale=(
                f"Keep {src_in}-{src_out}ms from silence/scene assembly "
                f"(preset={preset.id}, pace={strategy.get('pace')})"
            ),
            confidence=conf,
        )
        clips.append(clip)
        timeline_cursor += dur

    if not clips:
        clips.append(
            EDLClip(
                clip_id="c001",
                asset_id=asset_id,
                source_in_ms=0,
                source_out_ms=duration_ms,
                timeline_in_ms=0,
                timeline_out_ms=duration_ms,
                rationale="Fallback full clip",
                confidence=0.4,
            )
        )

    edl = StructuredEDL(
        project_id=project_id,
        primary_asset_id=asset_id,
        preset_id=preset.id,
        platform=context["platform"],
        provider=provider_name if provider_name.startswith("rule") else provider.name,
        clips=clips,
        global_colour=ColourGrade(preset=colour),
        global_audio=AudioParams(
            target_lufs=preset.audio_target_lufs,
            target_tp=preset.audio_target_tp,
        ),
        music_sync=MusicSync(enabled=False),
        captions=CaptionRef(
            enabled=preset.captions_enabled,
            burn_in=preset.captions_burn_in,
        ),
        notes=strategy.get("narrative") or "",
        representations_used=[
            r for r in (strategy.get("representations_used") or []) if r
        ]
        + ["structured_edl_v1"],
    )
    edl = validate_edl(edl)

    plan = {
        "strategy": strategy,
        "flags": flags,
        "representations": representations,
        "offline_limits": OFFLINE_LIMITS,
        "preset": preset.model_dump(),
    }

    now = utc_now()
    plan_id = new_id("dir_")
    record = repo.insert_director_plan(
        {
            "id": plan_id,
            "project_id": project_id,
            "asset_id": asset_id,
            "preset_id": preset.id,
            "provider": edl.provider,
            "platform": edl.platform,
            "style_notes": style_notes,
            "plan_json": json.dumps(plan),
            "edl_json": edl.model_dump_json(),
            "created_at": now,
            "updated_at": now,
        }
    )
    if on_progress:
        on_progress(1.0, f"EDL ready with {len(clips)} clip(s)")
    return {"plan": record, "edl": edl.model_dump(), "strategy": strategy, "flags": flags}


def materialize_plan_to_edit_decision(repo: StudioRepo, plan_id: str) -> dict[str, Any]:
    """Bridge validated director EDL into Phase 3 edit_decision for deterministic render."""
    from app.services.formats import resolve_export_aspect

    plan = repo.get_director_plan(plan_id)
    if not plan:
        raise ValueError("Plan not found")
    edl = validate_edl(json.loads(plan["edl_json"]))
    segments = [
        {"start_ms": c.source_in_ms, "end_ms": c.source_out_ms, "kind": "keep"}
        for c in edl.clips
        if c.track in {"v1", "v2"}
    ]
    asset = repo.get_asset(plan["asset_id"])
    preset = get_builtin(edl.preset_id or plan.get("preset_id") or "talking_head")
    preset_aspect = preset.export_aspect if preset else None
    export_aspect = resolve_export_aspect(
        export_aspect=preset_aspect,
        platform=edl.platform or plan.get("platform"),
        fallback="16:9",
    )
    phase3_edl = {
        "version": 1,
        "asset_id": plan["asset_id"],
        "source_path": asset["path"],
        "duration_ms": asset.get("duration_ms"),
        "segments": segments,
        "transition": edl.clips[1].transition if len(edl.clips) > 1 else "cut",
        "from_director_plan": plan_id,
        "structured_edl_version": 1,
        "platform": edl.platform or plan.get("platform"),
        "export_aspect": export_aspect,
        "preset_id": edl.preset_id or plan.get("preset_id"),
    }
    now = utc_now()
    decision = repo.upsert_edit_decision(
        {
            "id": new_id("edl_"),
            "project_id": plan["project_id"],
            "asset_id": plan["asset_id"],
            "created_at": now,
            "updated_at": now,
            "status": "ready",
            "transition": phase3_edl["transition"],
            "colour_preset": edl.global_colour.preset,
            "burn_captions": 1 if edl.captions.burn_in else 0,
            "soft_captions": 1 if edl.captions.enabled else 0,
            "target_lufs": edl.global_audio.target_lufs,
            "target_tp": edl.global_audio.target_tp,
            "edl_json": json.dumps(phase3_edl),
            "flags_json": json.dumps(json.loads(plan["plan_json"]).get("flags") or []),
            "caption_path": None,
            "music_asset_id": edl.music_sync.music_asset_id,
            "ducking_db": edl.music_sync.ducking_db,
        }
    )
    return {
        "decision": decision,
        "edl": edl.model_dump(),
        "export_aspect": export_aspect,
    }
