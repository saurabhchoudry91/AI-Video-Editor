"""Structured EDL JSON schema + validation (planning layer, not FFmpeg)."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, ValidationError, field_validator, model_validator


TransitionName = Literal["cut", "fade", "crossfade", "dissolve"]
TrackName = Literal["v1", "v2", "a1", "a2", "caption", "overlay"]


class ColourGrade(BaseModel):
    preset: str = "natural"
    brightness: float = 0.0
    contrast: float = 1.0
    saturation: float = 1.0
    temperature: float = 6500


class AudioParams(BaseModel):
    gain_db: float = 0.0
    fade_in_ms: int = 0
    fade_out_ms: int = 0
    ducking_db: float | None = None
    target_lufs: float = -14.0
    target_tp: float = -1.0


class CropParams(BaseModel):
    x: float = 0.0
    y: float = 0.0
    w: float = 1.0
    h: float = 1.0

    @model_validator(mode="after")
    def _bounds(self) -> CropParams:
        if not (0 <= self.x <= 1 and 0 <= self.y <= 1):
            raise ValueError("crop x/y must be 0..1")
        if not (0 < self.w <= 1 and 0 < self.h <= 1):
            raise ValueError("crop w/h must be in (0,1]")
        if self.x + self.w > 1.0001 or self.y + self.h > 1.0001:
            raise ValueError("crop exceeds frame")
        return self


class CaptionRef(BaseModel):
    enabled: bool = True
    burn_in: bool = False
    language: str = "en"
    path: str | None = None


class OverlayRef(BaseModel):
    kind: str = "none"
    text: str | None = None
    asset_id: str | None = None


class MusicSync(BaseModel):
    enabled: bool = False
    music_asset_id: str | None = None
    offset_ms: int = 0
    ducking_db: float = -10.0


class EDLClip(BaseModel):
    clip_id: str
    asset_id: str
    source_in_ms: int = Field(ge=0)
    source_out_ms: int = Field(gt=0)
    timeline_in_ms: int = Field(ge=0)
    timeline_out_ms: int = Field(gt=0)
    track: TrackName = "v1"
    speed: float = Field(default=1.0, gt=0.1, le=4.0)
    transition: TransitionName = "cut"
    crop: CropParams | None = None
    colour: ColourGrade = Field(default_factory=ColourGrade)
    audio: AudioParams = Field(default_factory=AudioParams)
    music_sync: MusicSync | None = None
    captions: CaptionRef | None = None
    overlays: list[OverlayRef] = Field(default_factory=list)
    rationale: str = ""
    confidence: float = Field(default=0.7, ge=0.0, le=1.0)

    @model_validator(mode="after")
    def _ordering(self) -> EDLClip:
        if self.source_out_ms <= self.source_in_ms:
            raise ValueError("source_out_ms must be > source_in_ms")
        if self.timeline_out_ms <= self.timeline_in_ms:
            raise ValueError("timeline_out_ms must be > timeline_in_ms")
        return self


class StructuredEDL(BaseModel):
    version: Literal[1] = 1
    project_id: str
    primary_asset_id: str
    preset_id: str | None = None
    platform: str | None = None
    provider: str = "rule_based"
    clips: list[EDLClip]
    global_colour: ColourGrade = Field(default_factory=ColourGrade)
    global_audio: AudioParams = Field(default_factory=AudioParams)
    music_sync: MusicSync = Field(default_factory=MusicSync)
    captions: CaptionRef = Field(default_factory=CaptionRef)
    notes: str = ""
    representations_used: list[str] = Field(default_factory=list)

    @field_validator("clips")
    @classmethod
    def _nonempty(cls, clips: list[EDLClip]) -> list[EDLClip]:
        if not clips:
            raise ValueError("EDL must contain at least one clip")
        ids = [c.clip_id for c in clips]
        if len(ids) != len(set(ids)):
            raise ValueError("clip_id values must be unique")
        return clips


class EDLPatch(BaseModel):
    """Validated chat/timeline patch ops (no shell)."""

    op: Literal[
        "set_transition",
        "set_colour_preset",
        "set_speed",
        "trim_clip",
        "remove_clip",
        "set_captions",
        "set_platform_note",
    ]
    clip_id: str | None = None
    value: Any = None
    rationale: str = ""


def validate_edl(data: dict[str, Any] | StructuredEDL) -> StructuredEDL:
    if isinstance(data, StructuredEDL):
        return data
    return StructuredEDL.model_validate(data)


def validate_edl_or_errors(data: dict[str, Any]) -> tuple[StructuredEDL | None, list[str]]:
    try:
        return validate_edl(data), []
    except ValidationError as exc:
        return None, [e["msg"] for e in exc.errors()]


def edl_to_phase3_segments(edl: StructuredEDL) -> list[dict[str, Any]]:
    """Project structured EDL v1 clips onto Phase 3 keep-segment render input."""
    segs: list[dict[str, Any]] = []
    for clip in edl.clips:
        if clip.track not in {"v1", "v2"}:
            continue
        segs.append(
            {
                "start_ms": clip.source_in_ms,
                "end_ms": clip.source_out_ms,
                "kind": "keep",
                "clip_id": clip.clip_id,
                "transition": clip.transition,
                "confidence": clip.confidence,
            }
        )
    return segs
