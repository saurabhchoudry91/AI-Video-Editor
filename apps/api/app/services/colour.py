"""Safe colour correction presets (no log conversions).

Phase 3 API: resolve_grade / video_filter_chain / list_presets.
Editorial compatibility: resolve_colour_preset / colour_filter_chain / list_colour_presets.
"""

from __future__ import annotations

from typing import Any

# eq: brightness [-1,1], contrast [0,2], saturation [0,3]
# colortemperature: temperature in Kelvin (approx)
COLOUR_PRESETS: dict[str, dict[str, Any]] = {
    "neutral": {
        "id": "neutral",
        "label": "Neutral",
        "description": "No grade — preserve source contrast and colour.",
        "brightness": 0.0,
        "contrast": 1.0,
        "saturation": 1.0,
        "temperature": 6500,
        "strength": 0.0,
        "protects_skin": True,
        "ffmpeg_vf": None,
    },
    "natural": {
        "id": "natural",
        "label": "Natural",
        "description": "Gentle contrast and warmth; skin-tone friendly.",
        "brightness": 0.01,
        "contrast": 1.06,
        "saturation": 1.04,
        "temperature": 6200,
        "strength": 0.35,
        "protects_skin": True,
        "ffmpeg_vf": (
            "eq=contrast=1.06:saturation=1.04:brightness=0.01,"
            "colorbalance=rs=0.02:gs=0.0:bs=-0.015:rm=0.01:bm=-0.01"
        ),
    },
    "cinematic": {
        "id": "cinematic",
        "label": "Cinematic",
        "description": "Subtle filmic contrast with restrained teal/warm split.",
        "brightness": -0.04,
        "contrast": 1.12,
        "saturation": 0.92,
        "temperature": 5800,
        "strength": 0.45,
        "protects_skin": True,
        "ffmpeg_vf": (
            "eq=contrast=1.08:saturation=0.96:gamma=1.02,"
            "colorbalance=rs=0.03:bs=-0.04:rm=0.015:bm=-0.02:rh=0.02:bh=-0.015"
        ),
    },
    "cool": {
        "id": "cool",
        "label": "Cool",
        "description": "Slightly cooler temperature.",
        "brightness": 0.0,
        "contrast": 1.05,
        "saturation": 1.02,
        "temperature": 7500,
        "strength": 0.3,
        "protects_skin": True,
        "ffmpeg_vf": None,
    },
    "warm": {
        "id": "warm",
        "label": "Warm",
        "description": "Slightly warmer temperature.",
        "brightness": 0.02,
        "contrast": 1.05,
        "saturation": 1.05,
        "temperature": 5200,
        "strength": 0.3,
        "protects_skin": True,
        "ffmpeg_vf": None,
    },
}

DEFAULT_COLOUR_PRESET = "natural"


def list_presets() -> list[dict[str, Any]]:
    return [
        {
            "id": key,
            "label": val["label"],
            "brightness": val["brightness"],
            "contrast": val["contrast"],
            "saturation": val["saturation"],
            "temperature": val["temperature"],
        }
        for key, val in COLOUR_PRESETS.items()
        if key != "neutral" or True
    ]


def list_colour_presets() -> list[dict[str, Any]]:
    return [
        {
            "id": p["id"],
            "label": p["label"],
            "description": p.get("description", ""),
            "strength": p.get("strength", 0.0),
            "protects_skin": p.get("protects_skin", True),
        }
        for p in COLOUR_PRESETS.values()
    ]


def resolve_grade(
    preset: str = "natural",
    *,
    brightness: float | None = None,
    contrast: float | None = None,
    saturation: float | None = None,
    temperature: float | None = None,
) -> dict[str, Any]:
    base = dict(COLOUR_PRESETS.get(preset, COLOUR_PRESETS["natural"]))
    base["id"] = preset if preset in COLOUR_PRESETS else "natural"
    if brightness is not None:
        base["brightness"] = max(-0.3, min(0.3, brightness))
    if contrast is not None:
        base["contrast"] = max(0.7, min(1.4, contrast))
    if saturation is not None:
        base["saturation"] = max(0.5, min(1.5, saturation))
    if temperature is not None:
        base["temperature"] = max(4000, min(9000, temperature))
    return base


def resolve_colour_preset(preset_id: str | None) -> dict[str, Any]:
    key = (preset_id or DEFAULT_COLOUR_PRESET).strip().lower()
    if key not in COLOUR_PRESETS:
        raise ValueError(
            f"Unknown colour preset '{preset_id}'. "
            f"Known: {', '.join(sorted(COLOUR_PRESETS))}"
        )
    return dict(COLOUR_PRESETS[key])


def colour_filter_chain(preset_id: str | None) -> str | None:
    """Return an ffmpeg -vf fragment or None for passthrough (editorial hook)."""
    preset = resolve_colour_preset(preset_id)
    if preset.get("ffmpeg_vf"):
        return preset["ffmpeg_vf"]
    if preset["id"] == "neutral":
        return None
    grade = resolve_grade(preset["id"])
    return video_filter_chain(grade)


def video_filter_chain(grade: dict[str, Any]) -> str:
    """Build restrained FFmpeg video filter chain for colour."""
    # Prefer explicit ffmpeg_vf when present on preset grade dicts
    if grade.get("ffmpeg_vf"):
        return str(grade["ffmpeg_vf"])
    eq = (
        f"eq=brightness={grade['brightness']}:"
        f"contrast={grade['contrast']}:"
        f"saturation={grade['saturation']}"
    )
    temp = f"colortemperature=temperature={int(grade['temperature'])}:mix=0.35"
    return f"{eq},{temp}"
