"""FFprobe metadata extraction (safe argv subprocess)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from app.services.subprocess_util import require_binary, run_argv


def probe_file(path: Path) -> dict[str, Any]:
    ffprobe = require_binary("ffprobe")
    result = run_argv(
        [
            ffprobe,
            "-v",
            "quiet",
            "-print_format",
            "json",
            "-show_format",
            "-show_streams",
            str(path),
        ],
        timeout=60.0,
    )
    if result.code != 0:
        raise RuntimeError(f"ffprobe failed for {path}: {result.stderr or result.stdout}")
    try:
        raw = json.loads(result.stdout or "{}")
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"ffprobe returned invalid JSON for {path}") from exc
    return normalize_probe(raw, path)


def normalize_probe(raw: dict[str, Any], path: Path) -> dict[str, Any]:
    streams = raw.get("streams") or []
    fmt = raw.get("format") or {}
    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio = next((s for s in streams if s.get("codec_type") == "audio"), None)

    duration_s = _first_float(
        fmt.get("duration"),
        video.get("duration") if video else None,
        audio.get("duration") if audio else None,
    )
    duration_ms = int(duration_s * 1000) if duration_s is not None else None

    width = _as_int(video.get("width")) if video else None
    height = _as_int(video.get("height")) if video else None
    fps = _parse_fps(video.get("avg_frame_rate") or video.get("r_frame_rate")) if video else None

    tags = {}
    tags.update(fmt.get("tags") or {})
    if video:
        tags.update(video.get("tags") or {})

    rotation = _first_float(
        tags.get("rotate"),
        (video or {}).get("side_data_list", [{}])[0].get("rotation")
        if video and video.get("side_data_list")
        else None,
    )

    return {
        "path": str(path),
        "duration_ms": duration_ms,
        "width": width,
        "height": height,
        "fps": fps,
        "codec_video": video.get("codec_name") if video else None,
        "codec_audio": audio.get("codec_name") if audio else None,
        "audio_channels": _as_int(audio.get("channels")) if audio else None,
        "sample_rate": _as_int(audio.get("sample_rate")) if audio else None,
        "color_space": video.get("color_space") if video else None,
        "color_transfer": video.get("color_transfer") if video else None,
        "color_primaries": video.get("color_primaries") if video else None,
        "rotation": rotation,
        "bit_rate": _as_int(fmt.get("bit_rate")),
        "camera_make": tags.get("make") or tags.get("com.apple.quicktime.make"),
        "camera_model": tags.get("model") or tags.get("com.apple.quicktime.model"),
        "format_name": fmt.get("format_name"),
        "size_bytes": _as_int(fmt.get("size")) or (path.stat().st_size if path.exists() else None),
        "raw": raw,
    }


def _as_int(value: Any) -> int | None:
    if value is None or value == "N/A":
        return None
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return None


def _first_float(*values: Any) -> float | None:
    for value in values:
        if value is None or value == "N/A":
            continue
        try:
            return float(value)
        except (TypeError, ValueError):
            continue
    return None


def _parse_fps(rate: Any) -> float | None:
    if rate is None or rate in ("0/0", "N/A"):
        return None
    if isinstance(rate, (int, float)):
        return float(rate)
    text = str(rate)
    if "/" in text:
        num, den = text.split("/", 1)
        try:
            d = float(den)
            if d == 0:
                return None
            return float(num) / d
        except ValueError:
            return None
    try:
        return float(text)
    except ValueError:
        return None
