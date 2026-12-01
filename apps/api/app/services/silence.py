"""Silence / long-pause detection via FFmpeg silencedetect."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from app.services.subprocess_util import require_binary, run_argv

_SILENCE_START = re.compile(r"silence_start:\s*([0-9.]+)")
_SILENCE_END = re.compile(r"silence_end:\s*([0-9.]+)")


def detect_silences(
    path: Path,
    *,
    noise_db: float = -30.0,
    min_duration_s: float = 0.45,
) -> list[dict[str, Any]]:
    """Return silence intervals in milliseconds."""
    ffmpeg = require_binary("ffmpeg")
    result = run_argv(
        [
            ffmpeg,
            "-i",
            str(path),
            "-af",
            f"silencedetect=noise={noise_db}dB:d={min_duration_s}",
            "-f",
            "null",
            "-",
        ],
        timeout=180.0,
    )
    # silencedetect logs to stderr
    text = result.stderr or ""
    starts: list[float] = []
    intervals: list[dict[str, Any]] = []
    for line in text.splitlines():
        m_start = _SILENCE_START.search(line)
        if m_start:
            starts.append(float(m_start.group(1)))
            continue
        m_end = _SILENCE_END.search(line)
        if m_end and starts:
            start_s = starts.pop(0)
            end_s = float(m_end.group(1))
            if end_s > start_s:
                intervals.append(
                    {
                        "start_ms": int(start_s * 1000),
                        "end_ms": int(end_s * 1000),
                        "duration_ms": int((end_s - start_s) * 1000),
                    }
                )
    return intervals
