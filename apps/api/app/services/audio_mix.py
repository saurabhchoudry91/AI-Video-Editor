"""Audio mix helpers — dialogue-first ducking, no loudness spam."""

from __future__ import annotations

from typing import Any


# Music under speech: ~-12 dB relative (volume 0.25)
DEFAULT_DUCK_FACTOR = 0.25
DEFAULT_MUSIC_BED_FACTOR = 0.55
SPEECH_PAD_MS = 120


def speech_windows_from_transcript(
    transcript: dict[str, Any] | None,
) -> list[dict[str, int]]:
    """Extract [start_ms, end_ms] speech windows from stored transcript JSON."""
    if not transcript:
        return []
    import json

    raw = transcript.get("segments_json")
    if not raw:
        # Whole transcript as one window if we only have text
        if (transcript.get("text") or "").strip():
            return [{"start_ms": 0, "end_ms": 10**9}]
        return []
    try:
        segments = json.loads(raw) if isinstance(raw, str) else raw
    except json.JSONDecodeError:
        return []
    windows: list[dict[str, int]] = []
    for seg in segments or []:
        start = seg.get("start_ms")
        end = seg.get("end_ms")
        if start is None and "start" in seg:
            start = int(float(seg["start"]) * 1000)
        if end is None and "end" in seg:
            end = int(float(seg["end"]) * 1000)
        if start is None or end is None:
            continue
        windows.append(
            {
                "start_ms": max(0, int(start) - SPEECH_PAD_MS),
                "end_ms": int(end) + SPEECH_PAD_MS,
            }
        )
    return _merge_windows(windows)


def _merge_windows(windows: list[dict[str, int]]) -> list[dict[str, int]]:
    if not windows:
        return []
    ordered = sorted(windows, key=lambda w: w["start_ms"])
    merged = [ordered[0].copy()]
    for w in ordered[1:]:
        cur = merged[-1]
        if w["start_ms"] <= cur["end_ms"] + 80:
            cur["end_ms"] = max(cur["end_ms"], w["end_ms"])
        else:
            merged.append(w.copy())
    return merged


def build_ducking_plan(
    *,
    has_dialogue: bool,
    has_music: bool,
    speech_windows: list[dict[str, int]] | None = None,
) -> dict[str, Any]:
    """Return an honest mix plan. Sparse — never invent SFX."""
    if not has_music:
        return {
            "enabled": False,
            "mode": "dialogue_only" if has_dialogue else "passthrough",
            "duck_factor": 1.0,
            "music_bed_factor": 1.0,
            "speech_windows": [],
            "confidence": 0.9,
            "reason": "No music bed — leave dialogue/source audio untouched",
        }
    if not has_dialogue:
        return {
            "enabled": False,
            "mode": "music_bed",
            "duck_factor": 1.0,
            "music_bed_factor": DEFAULT_MUSIC_BED_FACTOR,
            "speech_windows": [],
            "confidence": 0.7,
            "reason": "Music present without dialogue — gentle bed level only",
        }
    windows = speech_windows or []
    return {
        "enabled": True,
        "mode": "duck_under_speech",
        "duck_factor": DEFAULT_DUCK_FACTOR,
        "music_bed_factor": DEFAULT_MUSIC_BED_FACTOR,
        "speech_windows": windows,
        "confidence": 0.72 if windows else 0.55,
        "reason": (
            "Duck music under speech windows to protect dialogue intelligibility"
            if windows
            else "Dialogue+music detected; apply conservative continuous duck"
        ),
    }


# Engine / exhaust priority: music under vehicle audio (~-8 to -12 dB)
DEFAULT_ENGINE_DUCK_DB = -8.0
DEFAULT_ENGINE_BED_FACTOR = 0.45
ENGINE_PAD_MS = 80


def _db_to_linear(db: float) -> float:
    return float(10 ** (db / 20.0))


def engine_first_mix_policy(
    *,
    has_music: bool,
    has_engine_audio: bool = True,
    duck_music_vs_engine_db: float = DEFAULT_ENGINE_DUCK_DB,
    engine_windows: list[dict[str, int]] | None = None,
    beat_sync_montage: bool = False,
    wind_noise_reduction: bool = True,
) -> dict[str, Any]:
    """Motorsport/automotive mix: engine/exhaust above music; honest when silent.

    Music may still drive beat-synced montage cuts, but level stays ducked so
    exhaust character is not drowned.
    """
    duck_db = float(duck_music_vs_engine_db)
    duck_factor = _db_to_linear(duck_db)
    windows = engine_windows or []

    if not has_music:
        return {
            "enabled": False,
            "mode": "engine_passthrough" if has_engine_audio else "passthrough",
            "policy": "engine_first",
            "duck_factor": 1.0,
            "duck_music_vs_engine_db": duck_db,
            "music_bed_factor": 1.0,
            "engine_windows": windows,
            "preserve_engine_exhaust": True,
            "wind_noise_reduction": wind_noise_reduction,
            "beat_sync_allowed": False,
            "confidence": 0.9,
            "reason": "No music bed — preserve engine/exhaust source character",
            "ffmpeg_hint": (
                "highpass=f=80,lowpass=f=12000,afftdn=nr=12:nf=-25"
                if wind_noise_reduction
                else None
            ),
        }

    if not has_engine_audio:
        return {
            "enabled": False,
            "mode": "music_bed",
            "policy": "engine_first",
            "duck_factor": 1.0,
            "duck_music_vs_engine_db": duck_db,
            "music_bed_factor": DEFAULT_ENGINE_BED_FACTOR,
            "engine_windows": [],
            "preserve_engine_exhaust": True,
            "wind_noise_reduction": wind_noise_reduction,
            "beat_sync_allowed": beat_sync_montage,
            "confidence": 0.55,
            "reason": (
                "Music present without detected engine windows — gentle bed only; "
                "beat sync may still drive montage cuts"
            ),
            "ffmpeg_hint": None,
        }

    return {
        "enabled": True,
        "mode": "duck_music_under_engine",
        "policy": "engine_first",
        "duck_factor": round(duck_factor, 4),
        "duck_music_vs_engine_db": duck_db,
        "music_bed_factor": DEFAULT_ENGINE_BED_FACTOR,
        "engine_windows": windows,
        "preserve_engine_exhaust": True,
        "wind_noise_reduction": wind_noise_reduction,
        "beat_sync_allowed": beat_sync_montage,
        "confidence": 0.78 if windows else 0.65,
        "reason": (
            "Duck music under engine/exhaust windows; beat-sync montage allowed "
            "without raising music above vehicle audio"
            if beat_sync_montage
            else "Engine/exhaust priority — music stays under vehicle audio"
        ),
        "ffmpeg_hint": (
            "highpass=f=80,lowpass=f=12000,afftdn=nr=12:nf=-25"
            if wind_noise_reduction
            else None
        ),
    }


def volume_expr_for_windows(
    windows: list[dict[str, int]],
    *,
    bed: float,
    duck: float,
    timeline_ms: int,
) -> str:
    """Build an ffmpeg volume expression that ducks during speech windows.

    Outside speech → bed level; inside → duck level.
    """
    if not windows or timeline_ms <= 0:
        return f"{bed}"
    # volume filter eval=frame expression using t in seconds
    parts: list[str] = []
    for w in windows:
        s = w["start_ms"] / 1000.0
        e = min(w["end_ms"], timeline_ms) / 1000.0
        if e <= s:
            continue
        parts.append(f"between(t\\,{s:.3f}\\,{e:.3f})")
    if not parts:
        return f"{bed}"
    cond = "+".join(parts)
    # if any speech window active → duck, else bed
    return f"if(gt({cond}\\,0)\\,{duck}\\,{bed})"
