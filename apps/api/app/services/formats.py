"""Supported media formats for import validation + platform aspect helpers."""

from __future__ import annotations

from pathlib import Path

VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".avi", ".mts", ".m2ts", ".webm", ".hevc", ".h265"}
AUDIO_EXTS = {".mp3", ".wav", ".aac", ".flac", ".m4a", ".ogg"}
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff"}

ALL_MEDIA_EXTS = VIDEO_EXTS | AUDIO_EXTS | IMAGE_EXTS

# Normalized aspect labels → (width, height) delivery targets (even dims for H.264).
ASPECT_TARGETS: dict[str, tuple[int, int]] = {
    "16:9": (1280, 720),
    "9:16": (720, 1280),
    "1:1": (1080, 1080),
    "4:5": (1080, 1350),
}

PLATFORM_ASPECT: dict[str, str] = {
    "youtube": "16:9",
    "youtube_shorts": "9:16",
    "shorts": "9:16",
    "instagram_reels": "9:16",
    "instagram": "9:16",
    "reel": "9:16",
    "reels": "9:16",
    "tiktok": "9:16",
    "facebook": "16:9",
    "facebook_feed": "1:1",
    "linkedin": "16:9",
    "brand": "16:9",
    "broadcast": "16:9",
    "corporate": "16:9",
}


def classify_path(path: Path) -> str | None:
    ext = path.suffix.lower()
    if ext in VIDEO_EXTS or ext in {".hevc", ".h265"}:
        return "video"
    if ext in AUDIO_EXTS:
        return "audio"
    if ext in IMAGE_EXTS:
        return "image"
    return None


def is_supported(path: Path) -> bool:
    return classify_path(path) is not None


def normalize_aspect(aspect: str | None) -> str | None:
    if not aspect:
        return None
    key = aspect.strip().lower().replace(" ", "")
    aliases = {
        "16x9": "16:9",
        "9x16": "9:16",
        "1x1": "1:1",
        "4x5": "4:5",
        "vertical": "9:16",
        "portrait": "9:16",
        "landscape": "16:9",
        "square": "1:1",
    }
    key = aliases.get(key, key)
    return key if key in ASPECT_TARGETS else None


def resolve_export_aspect(
    *,
    export_aspect: str | None = None,
    platform: str | None = None,
    fallback: str | None = "16:9",
) -> str | None:
    """Resolve a delivery aspect from explicit aspect or platform hint."""
    direct = normalize_aspect(export_aspect)
    if direct:
        return direct
    if platform:
        plat = platform.strip().lower().replace("-", "_").replace(" ", "_")
        mapped = PLATFORM_ASPECT.get(plat)
        if mapped:
            return mapped
        # Fuzzy: anything containing short/reel/tiktok → vertical
        if any(tok in plat for tok in ("short", "reel", "tiktok", "vertical")):
            return "9:16"
        if "facebook" in plat and "feed" in plat:
            return "1:1"
    return normalize_aspect(fallback)


def aspect_scale_crop_filter(aspect: str | None) -> str | None:
    """FFmpeg vf fragment: cover-scale then center-crop to target aspect."""
    key = normalize_aspect(aspect)
    if not key:
        return None
    w, h = ASPECT_TARGETS[key]
    return (
        f"scale={w}:{h}:force_original_aspect_ratio=increase,"
        f"crop={w}:{h},setsar=1"
    )
