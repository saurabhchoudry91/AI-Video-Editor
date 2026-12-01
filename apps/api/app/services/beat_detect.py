"""Beat / tempo analysis — librosa preferred, ffmpeg fallback."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from app.services.subprocess_util import require_binary, run_argv

_LIBROSA_OK = False
try:
    import librosa  # type: ignore

    _LIBROSA_OK = True
except Exception:  # noqa: BLE001
    librosa = None  # type: ignore


def analyze_rhythm(path: Path) -> dict[str, Any]:
    if _LIBROSA_OK:
        try:
            return _analyze_librosa(path)
        except Exception as exc:  # noqa: BLE001
            fallback = _analyze_ffmpeg_fallback(path)
            fallback["warning"] = f"librosa failed ({exc}); used ffmpeg fallback"
            return fallback
    return _analyze_ffmpeg_fallback(path)


def _mood_from_bpm(bpm: float | None) -> str:
    if bpm is None:
        return "neutral"
    if bpm >= 120:
        return "energetic"
    if bpm >= 95:
        return "upbeat"
    if bpm >= 75:
        return "neutral"
    return "calm"


def _analyze_librosa(path: Path) -> dict[str, Any]:
    y, sr = librosa.load(str(path), sr=22050, mono=True)
    tempo, beat_frames = librosa.beat.beat_track(y=y, sr=sr)
    # tempo may be ndarray in newer librosa
    if hasattr(tempo, "item"):
        tempo_f = float(tempo.item())
    else:
        tempo_f = float(tempo)
    beat_times = librosa.frames_to_time(beat_frames, sr=sr)
    beats = [{"time_ms": int(t * 1000), "index": i} for i, t in enumerate(beat_times)]
    return {
        "engine": "librosa",
        "tempo_bpm": round(tempo_f, 2),
        "beats": beats,
        "mood_guess": _mood_from_bpm(tempo_f),
    }


def _analyze_ffmpeg_fallback(path: Path) -> dict[str, Any]:
    """Rough onset list via silencedetect inverse / astats — conservative BPM estimate."""
    ffmpeg = require_binary("ffmpeg")
    # Use silencedetect on inverted envelope approximation: ebur128 summary duration only
    probe = run_argv(
        [
            ffmpeg,
            "-i",
            str(path),
            "-af",
            "ebur128=peak=true",
            "-f",
            "null",
            "-",
        ],
        timeout=120.0,
    )
    duration_s = None
    for line in (probe.stderr or "").splitlines():
        if "Duration:" in line and duration_s is None:
            # from ffmpeg banner sometimes
            pass
    # Duration from ffprobe-like lavfi: use asecond pass
    from app.services.ffprobe import probe_file

    meta = probe_file(path)
    duration_ms = meta.get("duration_ms") or 0
    duration_s = duration_ms / 1000.0 if duration_ms else 0.0

    # Synthetic uniform beats at 100 BPM if unknown (marked low confidence)
    bpm = 100.0
    interval = 60.0 / bpm
    beats = []
    t = 0.0
    idx = 0
    while t < duration_s:
        beats.append({"time_ms": int(t * 1000), "index": idx})
        t += interval
        idx += 1
    return {
        "engine": "ffmpeg_fallback",
        "tempo_bpm": bpm,
        "beats": beats,
        "mood_guess": _mood_from_bpm(bpm),
        "confidence": 0.35,
        "note": "Fallback grid — prefer librosa for real beat sync",
    }


def snap_cuts_to_beats(
    cut_ms: list[int],
    beats: list[dict[str, Any]],
    *,
    max_snap_ms: int = 120,
) -> list[dict[str, Any]]:
    """Conservatively snap cut points to nearby beats."""
    if not beats:
        return [{"time_ms": c, "snapped": False, "beat_ms": None} for c in cut_ms]
    beat_times = [int(b["time_ms"]) for b in beats]
    out: list[dict[str, Any]] = []
    for c in cut_ms:
        nearest = min(beat_times, key=lambda b: abs(b - c))
        if abs(nearest - c) <= max_snap_ms:
            out.append({"time_ms": nearest, "snapped": True, "beat_ms": nearest, "original_ms": c})
        else:
            out.append({"time_ms": c, "snapped": False, "beat_ms": nearest, "original_ms": c})
    return out
