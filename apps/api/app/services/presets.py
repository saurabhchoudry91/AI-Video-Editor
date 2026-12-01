"""Editing presets library — builtin + user-saved custom."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class SpeedRampDefaults(BaseModel):
    """Configurable frame-rate-aware slow-mo / ramp defaults."""

    enabled: bool = False
    high_fps_threshold: float = 48.0
    mid_fps_threshold: float = 30.0
    high_fps_speed: float = 0.4
    mid_fps_speed: float = 0.75
    low_fps_speed: float | None = None  # None = no ramp below mid threshold
    max_ramps: int = 5


class PresetDefinition(BaseModel):
    id: str
    name: str
    description: str = ""
    pace: str = "medium"  # slow|medium|fast
    max_pause_ms: int = 600
    transition_default: str = "cut"
    allow_jump_cuts: bool = True
    colour_preset: str = "natural"
    colour_space: str = "rec709"  # Rec.709 only — never invent log conversions
    captions_enabled: bool = True
    captions_burn_in: bool = False
    captions_density: str = "medium"  # sparse|medium|dense
    graphics_density: str = "sparse"  # sparse|medium|dense
    audio_target_lufs: float = -14.0
    audio_target_tp: float = -1.0
    audio_policy: str = "dialogue_first"  # dialogue_first|engine_first|music_bed
    duck_music_vs_engine_db: float | None = None
    preserve_engine_exhaust: bool = False
    wind_noise_reduction: bool = False
    beat_sync_montage: bool = False
    speed_ramps: SpeedRampDefaults = Field(default_factory=SpeedRampDefaults)
    export_aspect: str = "16:9"
    export_max_duration_s: int | None = None
    export_fps: int | None = None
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
        description=(
            "Deliberate product/motion pacing, Rec.709 cinematic grade, "
            "engine/exhaust priority with music ducked under vehicle audio."
        ),
        pace="slow",
        max_pause_ms=900,
        transition_default="crossfade",
        allow_jump_cuts=False,
        colour_preset="automotive_rec709",
        colour_space="rec709",
        captions_enabled=False,
        captions_density="sparse",
        graphics_density="sparse",
        audio_target_lufs=-16.0,
        audio_target_tp=-1.5,
        audio_policy="engine_first",
        duck_music_vs_engine_db=-10.0,
        preserve_engine_exhaust=True,
        wind_noise_reduction=True,
        beat_sync_montage=False,
        speed_ramps=SpeedRampDefaults(
            enabled=True,
            high_fps_threshold=48.0,
            mid_fps_threshold=30.0,
            high_fps_speed=0.35,
            mid_fps_speed=0.7,
            max_ramps=4,
        ),
        export_aspect="16:9",
        export_fps=24,
        platform_hints=["youtube", "brand"],
        style_keywords=["car", "motion", "product", "automotive", "exhaust", "onboard"],
    ),
    PresetDefinition(
        id="motorsport_highlight",
        name="Motorsport Highlight",
        description=(
            "High-energy onboard/helmet/trackside montage, engine-first mix, "
            "beat-synced cuts when music is present without drowning exhaust."
        ),
        pace="fast",
        max_pause_ms=220,
        transition_default="cut",
        allow_jump_cuts=True,
        colour_preset="motorsport_rec709",
        colour_space="rec709",
        captions_enabled=False,
        captions_density="sparse",
        graphics_density="medium",
        audio_target_lufs=-14.0,
        audio_target_tp=-1.0,
        audio_policy="engine_first",
        duck_music_vs_engine_db=-8.0,
        preserve_engine_exhaust=True,
        wind_noise_reduction=True,
        beat_sync_montage=True,
        speed_ramps=SpeedRampDefaults(
            enabled=True,
            high_fps_threshold=48.0,
            mid_fps_threshold=30.0,
            high_fps_speed=0.45,
            mid_fps_speed=0.8,
            max_ramps=6,
        ),
        export_aspect="16:9",
        export_fps=30,
        export_max_duration_s=180,
        platform_hints=["youtube", "instagram_reels"],
        style_keywords=[
            "motorsport",
            "highlight",
            "onboard",
            "helmet",
            "trackside",
            "drone",
            "action",
            "motorcycle",
            "track-day",
        ],
    ),
    PresetDefinition(
        id="motorsport_cinematic",
        name="Motorsport Cinematic",
        description=(
            "Trackside/drone-aware pacing with configurable speed ramps; "
            "preserve exhaust character; sparse graphics; Rec.709 safe grade."
        ),
        pace="medium",
        max_pause_ms=550,
        transition_default="fade",
        allow_jump_cuts=False,
        colour_preset="motorsport_rec709",
        colour_space="rec709",
        captions_enabled=False,
        captions_density="sparse",
        graphics_density="sparse",
        audio_target_lufs=-16.0,
        audio_target_tp=-1.5,
        audio_policy="engine_first",
        duck_music_vs_engine_db=-12.0,
        preserve_engine_exhaust=True,
        wind_noise_reduction=True,
        beat_sync_montage=True,
        speed_ramps=SpeedRampDefaults(
            enabled=True,
            high_fps_threshold=48.0,
            mid_fps_threshold=30.0,
            high_fps_speed=0.35,
            mid_fps_speed=0.65,
            max_ramps=5,
        ),
        export_aspect="16:9",
        export_fps=24,
        platform_hints=["youtube", "brand"],
        style_keywords=[
            "motorsport",
            "cinematic",
            "drone",
            "dslr",
            "trackside",
            "motorcycle",
            "helmet",
            "exhaust",
        ],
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
