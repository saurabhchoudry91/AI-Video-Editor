"""Editing intelligence — storytelling cuts, pacing, restrained polish hooks.

Conservative confidence. Never random effects spam. Dialogue regions stay intact.
"""

from __future__ import annotations

import json
from typing import Any

from app.db.repository import StudioRepo, new_id, utc_now
from app.services import audio_mix, colour, motion_graphics, transitions


# Social / YouTube pacing targets (ms)
MIN_KEEP_MS = 700
FLASH_DROP_MS = 400
IDEAL_MIN_MS = 1200
IDEAL_MAX_MS = 5500
MAX_CLIPS_DEFAULT = 12


STYLE_PRESETS: dict[str, dict[str, Any]] = {
    "social": {
        "id": "social",
        "label": "Social / short-form",
        "description": "Tighter pacing, hard cuts, natural grade, optional title.",
        "colour": "natural",
        "prefer_soft_transitions": False,
        "max_clips": 10,
        "target_avg_ms": 2800,
    },
    "cinematic": {
        "id": "cinematic",
        "label": "Cinematic",
        "description": "Slightly longer holds, rare dissolves, mild cinematic grade.",
        "colour": "cinematic",
        "prefer_soft_transitions": True,
        "max_clips": 8,
        "target_avg_ms": 3800,
    },
    "documentary": {
        "id": "documentary",
        "label": "Documentary",
        "description": "Protect speech blocks; natural grade; sparse transitions.",
        "colour": "natural",
        "prefer_soft_transitions": True,
        "max_clips": 12,
        "target_avg_ms": 4200,
    },
    "neutral": {
        "id": "neutral",
        "label": "Neutral assembly",
        "description": "Scene assembly with minimal polish — cuts + neutral grade.",
        "colour": "neutral",
        "prefer_soft_transitions": False,
        "max_clips": 12,
        "target_avg_ms": 3500,
    },
}


def list_style_presets() -> list[dict[str, Any]]:
    return [
        {
            "id": s["id"],
            "label": s["label"],
            "description": s["description"],
            "colour": s["colour"],
        }
        for s in STYLE_PRESETS.values()
    ]


def _style(style_id: str | None) -> dict[str, Any]:
    key = (style_id or "social").strip().lower()
    return STYLE_PRESETS.get(key, STYLE_PRESETS["social"])


def _dialogue_intervals(transcript: dict[str, Any] | None) -> list[dict[str, int]]:
    return audio_mix.speech_windows_from_transcript(transcript)


def _overlaps_dialogue(start_ms: int, end_ms: int, windows: list[dict[str, int]]) -> bool:
    for w in windows:
        if start_ms < w["end_ms"] and end_ms > w["start_ms"]:
            return True
    return False


def _score_scene(
    scene: dict[str, Any],
    *,
    style: dict[str, Any],
    dialogue: list[dict[str, int]],
) -> dict[str, Any]:
    start = int(scene["start_ms"])
    end = int(scene["end_ms"])
    dur = max(0, end - start)
    score = 0.55
    reasons: list[str] = []

    if dur < FLASH_DROP_MS:
        return {
            "keep": False,
            "score": 0.15,
            "start_ms": start,
            "end_ms": end,
            "duration_ms": dur,
            "has_dialogue": False,
            "reason": "Drop flash frame (<400ms) — avoids jittery pacing",
        }

    has_dlg = _overlaps_dialogue(start, end, dialogue)
    if has_dlg:
        score += 0.22
        reasons.append("Contains dialogue — protect meaning")
        # Expand slightly to avoid chopping words at edges
        if dialogue:
            for w in dialogue:
                if start < w["end_ms"] and end > w["start_ms"]:
                    start = min(start, w["start_ms"])
                    end = max(end, w["end_ms"])
            dur = max(0, end - start)

    target = int(style["target_avg_ms"])
    if IDEAL_MIN_MS <= dur <= IDEAL_MAX_MS:
        score += 0.12
        reasons.append("Duration in comfortable viewing range")
    elif dur > IDEAL_MAX_MS:
        # Trim toward target from center-ish start for non-dialogue
        if not has_dlg:
            trim_to = min(dur, int(target * 1.35))
            end = start + trim_to
            dur = trim_to
            score += 0.05
            reasons.append(f"Trimmed long hold toward ~{trim_to}ms for pacing")
        else:
            score += 0.08
            reasons.append("Long dialogue block kept intact")
    elif dur < MIN_KEEP_MS and not has_dlg:
        score -= 0.1
        reasons.append("Short non-dialogue beat — low priority")

    keep = score >= 0.45 or has_dlg
    if dur < MIN_KEEP_MS and not has_dlg:
        keep = False

    return {
        "keep": keep,
        "score": round(min(score, 0.92), 3),
        "start_ms": start,
        "end_ms": end,
        "duration_ms": dur,
        "has_dialogue": has_dlg,
        "allow_soft_enter": not has_dlg,
        "allow_soft_exit": not has_dlg,
        "reason": "; ".join(reasons) or "Baseline keep",
    }


def build_edit_plan(
    repo: StudioRepo,
    *,
    project_id: str,
    style_id: str | None = "social",
    colour_preset: str | None = None,
    asset_ids: list[str] | None = None,
    title: str | None = None,
    lower_third: str | None = None,
    include_music_asset_id: str | None = None,
) -> dict[str, Any]:
    project = repo.get_project(project_id)
    if not project:
        raise ValueError(f"Project not found: {project_id}")

    style = _style(style_id)
    colour_id = colour_preset or style["colour"]
    colour_info = colour.resolve_colour_preset(colour_id)

    assets = repo.list_assets(project_id)
    videos = [a for a in assets if a["kind"] == "video"]
    audio_assets = [a for a in assets if a["kind"] == "audio"]
    if asset_ids:
        id_set = set(asset_ids)
        videos = [a for a in videos if a["id"] in id_set]
        order = {aid: i for i, aid in enumerate(asset_ids)}
        videos.sort(key=lambda a: order.get(a["id"], 10_000))

    if not videos:
        raise ValueError("No video assets available for auto-edit")

    clips: list[dict[str, Any]] = []
    decisions: list[str] = []
    any_dialogue = False

    for asset in videos:
        scenes = repo.list_scenes(asset["id"])
        transcript = repo.get_transcript(asset["id"])
        dialogue = _dialogue_intervals(transcript)
        if dialogue:
            any_dialogue = True

        if not scenes:
            # Honest fallback: treat whole clip as one scene
            duration = int(asset.get("duration_ms") or 0)
            scenes = [
                {
                    "index_num": 0,
                    "start_ms": 0,
                    "end_ms": duration or 3000,
                }
            ]
            decisions.append(
                f"Asset {asset.get('filename') or asset['id']}: no scenes yet — "
                "using full clip (run scene detect for smarter cuts)"
            )

        scored = [
            _score_scene(s, style=style, dialogue=dialogue) for s in scenes
        ]
        kept = [s for s in scored if s["keep"]]
        # If everything dropped, keep the highest-scoring scene
        if not kept and scored:
            best = max(scored, key=lambda s: s["score"])
            best = {**best, "keep": True, "reason": best["reason"] + "; forced keep (only candidate)"}
            kept = [best]

        kept.sort(key=lambda s: (-s["score"], s["start_ms"]))
        kept = kept[: max(1, style["max_clips"] // max(1, len(videos)))]
        kept.sort(key=lambda s: s["start_ms"])

        for i, s in enumerate(kept):
            clips.append(
                {
                    "id": f"clip_{len(clips)}",
                    "asset_id": asset["id"],
                    "path": asset["path"],
                    "index": len(clips),
                    "start_ms": s["start_ms"],
                    "end_ms": s["end_ms"],
                    "duration_ms": s["duration_ms"],
                    "confidence": s["score"],
                    "has_dialogue": s["has_dialogue"],
                    "allow_soft_enter": s.get("allow_soft_enter", True),
                    "allow_soft_exit": s.get("allow_soft_exit", True),
                    "reason": s["reason"],
                }
            )

    # Global clip budget
    max_clips = int(style["max_clips"])
    if len(clips) > max_clips:
        # Prefer dialogue clips, then confidence
        clips_sorted = sorted(
            clips,
            key=lambda c: (not c["has_dialogue"], -c["confidence"], c["index"]),
        )
        selected_ids = {c["id"] for c in clips_sorted[:max_clips]}
        clips = [c for c in clips if c["id"] in selected_ids]
        clips.sort(key=lambda c: (c["path"], c["start_ms"]))
        for i, c in enumerate(clips):
            c["index"] = i
        decisions.append(f"Trimmed to {max_clips} clips for {style['id']} pacing budget")

    # Transitions between consecutive clips
    transition_list: list[dict[str, Any]] = []
    for i in range(len(clips) - 1):
        a, b = clips[i], clips[i + 1]
        dialogue_bridge = bool(a["has_dialogue"] and b["has_dialogue"])
        soft_style = style["id"] if style.get("prefer_soft_transitions") else "social"
        tr = transitions.decide_transition(
            from_clip=a,
            to_clip=b,
            style=soft_style,
            dialogue_bridge=dialogue_bridge,
        )
        transition_list.append({"from": a["id"], "to": b["id"], **tr})

    music = None
    if include_music_asset_id:
        music = repo.get_asset(include_music_asset_id)
    elif audio_assets:
        music = audio_assets[0]

    duck = audio_mix.build_ducking_plan(
        has_dialogue=any_dialogue,
        has_music=bool(music),
        speech_windows=_dialogue_intervals(
            repo.get_transcript(videos[0]["id"]) if videos else None
        ),
    )

    mg = motion_graphics.plan_motion_graphics(
        project_name=project.get("name"),
        style=style["id"],
        title_override=title,
        lower_third=lower_third,
        has_meaningful_content=bool(clips),
    )

    # Overall confidence = mean of clip confidences, capped conservatively
    if clips:
        mean_c = sum(c["confidence"] for c in clips) / len(clips)
    else:
        mean_c = 0.0
    overall = round(min(0.85, mean_c * 0.95), 3)

    plan = {
        "version": 1,
        "project_id": project_id,
        "style": {
            "id": style["id"],
            "label": style["label"],
            "description": style["description"],
        },
        "colour": {
            "preset": colour_info["id"],
            "label": colour_info["label"],
            "strength": colour_info["strength"],
            "protects_skin": colour_info["protects_skin"],
        },
        "clips": clips,
        "transitions": transition_list,
        "audio": {
            **duck,
            "music_asset_id": music["id"] if music else None,
            "music_path": music["path"] if music else None,
            "sfx": [],  # sparse: none by default
            "sfx_note": "No whoosh/impact SFX unless a clear earned transition is later flagged",
        },
        "motion_graphics": mg,
        "pacing": {
            "clip_count": len(clips),
            "total_duration_ms": sum(c["duration_ms"] for c in clips),
            "target_avg_ms": style["target_avg_ms"],
        },
        "confidence": overall,
        "decisions": decisions,
        "limitations": [
            "Auto-edit is a restrained Phase-3 foundation — not a full AI Director.",
            "Scene detection quality strongly affects cut choices; re-run scenes after import.",
            "Music ducking is heuristic; loudness normalization (LUFS) is Phase 3+ polish.",
            "Motion graphics are static drawtext placards (no Remotion templates yet).",
        ],
    }
    return plan


def persist_edit_plan(
    repo: StudioRepo,
    *,
    project_id: str,
    plan: dict[str, Any],
    status: str = "planned",
    message: str | None = None,
) -> dict[str, Any]:
    record = {
        "id": new_id("edp_"),
        "project_id": project_id,
        "style": plan.get("style", {}).get("id", "social"),
        "status": status,
        "plan_json": json.dumps(plan),
        "confidence": float(plan.get("confidence") or 0),
        "created_at": utc_now(),
        "updated_at": utc_now(),
        "message": message or f"Plan with {plan.get('pacing', {}).get('clip_count', 0)} clips",
    }
    return repo.create_edit_plan(record)
