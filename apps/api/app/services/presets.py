"""Editing presets library — builtin + user-saved custom."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class PresetDefinition(BaseModel):
    id: str
    name: str
    description: str = ""
    pace: str = "medium"  # slow|medium|fast
    max_pause_ms: int = 600
    transition_default: str = "cut"
    allow_jump_cuts: bool = True
    colour_preset: str = "natural"
    captions_enabled: bool = True
    captions_burn_in: bool = False
    audio_target_lufs: float = -14.0
    audio_target_tp: float = -1.0
    export_aspect: str = "16:9"
    export_max_duration_s: int | None = None
    platform_hints: list[str] = Field(default_factory=list)
    style_keywords: list[str] = Field(default_factory=list)


BUILTIN_PRESETS: list[PresetDefinition] = [
    PresetDefinition(
        id="talking_head",
        name="Talking Head",
        description="Speech-first, tight pauses, soft captions.",
        pace="medium",
        max_pause_ms=450,
        transition_default="cut",
        colour_preset="natural",
        captions_enabled=True,
        captions_burn_in=True,
        platform_hints=["youtube", "linkedin"],
        style_keywords=["dialogue", "clean", "informative"],
    ),
    PresetDefinition(
        id="youtube_shorts",
        name="YouTube Shorts",
        description="Vertical-first pacing, punchy cuts, burned captions.",
        pace="fast",
        max_pause_ms=350,
        transition_default="cut",
        colour_preset="cool",
        captions_burn_in=True,
        export_aspect="9:16",
        export_max_duration_s=60,
        platform_hints=["youtube_shorts"],
        style_keywords=["hook", "energy", "vertical"],
    ),
    PresetDefinition(
        id="instagram_viral",
        name="Instagram Viral",
        description="Fast hooks, warm grade, bold captions.",
        pace="fast",
        max_pause_ms=300,
        transition_default="fade",
        colour_preset="warm",
        captions_burn_in=True,
        export_aspect="9:16",
        export_max_duration_s=90,
        platform_hints=["instagram_reels"],
        style_keywords=["viral", "hook", "trending"],
    ),
    PresetDefinition(
        id="cinematic_travel",
        name="Cinematic Travel",
        description="Slower pace, cinematic grade, restrained fades.",
        pace="slow",
        max_pause_ms=900,
        transition_default="crossfade",
        colour_preset="cinematic",
        captions_enabled=False,
        platform_hints=["youtube"],
        style_keywords=["travel", "landscape", "mood"],
    ),
    PresetDefinition(
        id="documentary",
        name="Documentary",
        description="Natural colour, measured pace, soft captions.",
        pace="medium",
        max_pause_ms=700,
        transition_default="cut",
        colour_preset="natural",
        captions_enabled=True,
        platform_hints=["youtube", "broadcast"],
        style_keywords=["interview", "archive", "narration"],
    ),
    PresetDefinition(
        id="minimal_professional",
        name="Minimal Professional",
        description="Conservative cuts, natural grade, clean audio.",
        pace="medium",
        max_pause_ms=550,
        transition_default="cut",
        colour_preset="natural",
        captions_enabled=True,
        platform_hints=["linkedin", "corporate"],
        style_keywords=["minimal", "corporate", "clean"],
    ),
    PresetDefinition(
        id="automotive_cinematic",
        name="Automotive Cinematic",
        description="Cinematic contrast, deliberate pacing, optional music ducking.",
        pace="medium",
        max_pause_ms=800,
        transition_default="fade",
        colour_preset="cinematic",
        captions_enabled=False,
        platform_hints=["youtube", "brand"],
        style_keywords=["car", "motion", "product", "automotive"],
    ),
    PresetDefinition(
        id="motorsport_highlight",
        name="Motorsport Highlight",
        description="High-energy cuts, engine-first audio, beat-synced montage when music present.",
        pace="fast",
        max_pause_ms=250,
        transition_default="cut",
        colour_preset="cinematic",
        captions_enabled=False,
        platform_hints=["youtube", "instagram_reels"],
        style_keywords=[
            "motorsport",
            "highlight",
            "onboard",
            "helmet",
            "trackside",
            "drone",
            "action",
        ],
    ),
    PresetDefinition(
        id="motorsport_cinematic",
        name="Motorsport Cinematic",
        description="Trackside/drone-aware pacing with speed ramps; preserve exhaust character.",
        pace="medium",
        max_pause_ms=500,
        transition_default="fade",
        colour_preset="cinematic",
        captions_enabled=False,
        platform_hints=["youtube", "brand"],
        style_keywords=["motorsport", "cinematic", "drone", "dslr", "trackside"],
    ),
    PresetDefinition(
        id="custom_reference",
        name="Custom Reference",
        description="Reference-style matching via saved style profiles.",
        pace="medium",
        max_pause_ms=600,
        transition_default="cut",
        colour_preset="natural",
        platform_hints=["custom"],
        style_keywords=["reference"],
    ),
]

# Camera / capture metadata tags used by automotive & motorsport mode
CAMERA_TAGS = (
    "action",
    "helmet",
    "onboard",
    "trackside",
    "phone",
    "dslr",
    "drone",
)


def builtin_as_dicts() -> list[dict[str, Any]]:
    return [p.model_dump() for p in BUILTIN_PRESETS]


def get_builtin(preset_id: str) -> PresetDefinition | None:
    for p in BUILTIN_PRESETS:
        if p.id == preset_id:
            return p
    return None
