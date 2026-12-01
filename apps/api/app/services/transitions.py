"""Restrained + advanced transitions — cut-first; whip/blur/fade with intensity."""

from __future__ import annotations

from typing import Any, Literal


TransitionKind = Literal["cut", "dissolve", "fade", "whip", "blur"]
Intensity = Literal["subtle", "moderate", "aggressive"]

DEFAULT_DISSOLVE_MS = 350
MAX_DISSOLVE_MS = 450
MIN_CLIP_FOR_DISSOLVE_MS = 1800

INTENSITY_MS: dict[str, dict[str, int]] = {
    "subtle": {"fade": 250, "whip": 180, "blur": 200, "dissolve": 300},
    "moderate": {"fade": 400, "whip": 280, "blur": 320, "dissolve": 350},
    "aggressive": {"fade": 550, "whip": 380, "blur": 450, "dissolve": 450},
}


def decide_transition(
    *,
    from_clip: dict[str, Any],
    to_clip: dict[str, Any],
    style: str,
    dialogue_bridge: bool = False,
) -> dict[str, Any]:
    """Choose cut vs dissolve with conservative confidence (editorial default)."""
    style_l = (style or "social").lower()
    soft_styles = {"cinematic", "documentary", "montage"}
    from_dur = int(from_clip.get("duration_ms") or 0)
    to_dur = int(to_clip.get("duration_ms") or 0)

    if dialogue_bridge:
        return {
            "kind": "cut",
            "duration_ms": 0,
            "intensity": "subtle",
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
            "intensity": "subtle",
            "confidence": 0.58,
            "reason": f"Mild dissolve for {style_l} pacing (clips long enough)",
        }

    return {
        "kind": "cut",
        "duration_ms": 0,
        "intensity": "subtle",
        "confidence": 0.78,
        "reason": "Default hard cut — clearer storytelling, less effect noise",
    }


def advanced_transition(
    kind: TransitionKind,
    *,
    intensity: Intensity = "subtle",
) -> dict[str, Any]:
    """Describe an advanced transition with restrained defaults."""
    if kind == "cut":
        return {
            "kind": "cut",
            "duration_ms": 0,
            "intensity": intensity,
            "ffmpeg": None,
            "reason": "Hard cut",
        }
    dur = INTENSITY_MS.get(intensity, INTENSITY_MS["subtle"]).get(kind, 300)
    # ffmpeg filter recipes (applied at boundary in render pipelines)
    recipes = {
        "fade": {"xfade": "fade", "extra_vf": None},
        "dissolve": {"xfade": "fade", "extra_vf": None},
        "whip": {
            "xfade": "fade",
            "extra_vf": f"gblur=sigma={6 if intensity == 'subtle' else 12 if intensity == 'moderate' else 18}:steps=2",
        },
        "blur": {
            "xfade": "fade",
            "extra_vf": f"avgblur=sizeX={3 if intensity == 'subtle' else 5 if intensity == 'moderate' else 8}",
        },
    }
    recipe = recipes.get(kind, recipes["fade"])
    return {
        "kind": kind,
        "duration_ms": dur,
        "intensity": intensity,
        "ffmpeg": recipe,
        "default_restrained": intensity == "subtle",
        "reason": f"{kind} @ {intensity} ({dur}ms)",
    }


def list_transition_catalog() -> list[dict[str, Any]]:
    kinds: list[TransitionKind] = ["cut", "fade", "dissolve", "whip", "blur"]
    intensities: list[Intensity] = ["subtle", "moderate", "aggressive"]
    out: list[dict[str, Any]] = []
    for k in kinds:
        for inten in intensities:
            if k == "cut" and inten != "subtle":
                continue
            out.append(advanced_transition(k, intensity=inten))
    return out


def ffmpeg_xfade_name(kind: TransitionKind) -> str | None:
    if kind in {"dissolve", "fade", "whip", "blur"}:
        return "fade"
    return None


def beat_synced_transitions(
    cut_times_ms: list[int],
    *,
    kind: TransitionKind = "cut",
    intensity: Intensity = "subtle",
    montage: bool = False,
) -> list[dict[str, Any]]:
    """When montage/music presets request beat sync — still prefer cuts unless soft style."""
    base = advanced_transition(kind if montage and kind != "cut" else "cut", intensity=intensity)
    return [
        {
            **base,
            "at_ms": t,
            "kind": base["kind"] if montage else "cut",
            "reason": (
                f"Beat-aligned {base['kind']} (montage={montage})"
                if montage
                else "Beat-aligned hard cut (conservative)"
            ),
        }
        for t in cut_times_ms
    ]
