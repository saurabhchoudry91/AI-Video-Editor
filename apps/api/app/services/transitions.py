"""Restrained transition decisions — prefer cuts; dissolves only when earned."""

from __future__ import annotations

from typing import Any, Literal


TransitionKind = Literal["cut", "dissolve"]

# ~8–12 frames at 24–30fps
DEFAULT_DISSOLVE_MS = 350
MAX_DISSOLVE_MS = 450
MIN_CLIP_FOR_DISSOLVE_MS = 1800


def decide_transition(
    *,
    from_clip: dict[str, Any],
    to_clip: dict[str, Any],
    style: str,
    dialogue_bridge: bool = False,
) -> dict[str, Any]:
    """Choose cut vs dissolve with conservative confidence.

    Dissolves are rare: only for soft style cues, when both clips are long
    enough, and never across a dialogue bridge (protect speech meaning).
    """
    style_l = (style or "social").lower()
    soft_styles = {"cinematic", "documentary", "montage"}
    from_dur = int(from_clip.get("duration_ms") or 0)
    to_dur = int(to_clip.get("duration_ms") or 0)

    if dialogue_bridge:
        return {
            "kind": "cut",
            "duration_ms": 0,
            "confidence": 0.82,
            "reason": "Hard cut to protect dialogue continuity",
        }

    if (
        style_l in soft_styles
        and from_dur >= MIN_CLIP_FOR_DISSOLVE_MS
        and to_dur >= MIN_CLIP_FOR_DISSOLVE_MS
        and from_clip.get("allow_soft_exit")
        and to_clip.get("allow_soft_enter")
    ):
        return {
            "kind": "dissolve",
            "duration_ms": DEFAULT_DISSOLVE_MS,
            "confidence": 0.58,
            "reason": f"Mild dissolve for {style_l} pacing (clips long enough)",
        }

    return {
        "kind": "cut",
        "duration_ms": 0,
        "confidence": 0.78,
        "reason": "Default hard cut — clearer storytelling, less effect noise",
    }


def ffmpeg_xfade_name(kind: TransitionKind) -> str | None:
    if kind == "dissolve":
        return "fade"
    return None
