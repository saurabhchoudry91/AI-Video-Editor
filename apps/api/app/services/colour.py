"""Safe colour correction presets (no log conversions)."""

from __future__ import annotations

from typing import Any

# eq: brightness [-1,1], contrast [0,2], saturation [0,3]
# colortemperature: temperature in Kelvin (approx)
COLOUR_PRESETS: dict[str, dict[str, Any]] = {
    "natural": {
        "label": "Natural",
        "brightness": 0.0,
        "contrast": 1.0,
        "saturation": 1.0,
        "temperature": 6500,
    },
    "cinematic": {
        "label": "Cinematic",
        "brightness": -0.04,
        "contrast": 1.12,
        "saturation": 0.92,
        "temperature": 5800,
    },
    "cool": {
        "label": "Cool",
        "brightness": 0.0,
        "contrast": 1.05,
        "saturation": 1.02,
        "temperature": 7500,
    },
    "warm": {
        "label": "Warm",
        "brightness": 0.02,
        "contrast": 1.05,
        "saturation": 1.05,
        "temperature": 5200,
    },
}


def list_presets() -> list[dict[str, Any]]:
    return [
        {"id": key, **{k: v for k, v in val.items()}}
        for key, val in COLOUR_PRESETS.items()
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


def video_filter_chain(grade: dict[str, Any]) -> str:
    """Build restrained FFmpeg video filter chain for colour."""
    eq = (
        f"eq=brightness={grade['brightness']}:"
        f"contrast={grade['contrast']}:"
        f"saturation={grade['saturation']}"
    )
    temp = f"colortemperature=temperature={int(grade['temperature'])}:mix=0.35"
    return f"{eq},{temp}"
