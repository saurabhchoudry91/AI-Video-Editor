"""User-owned music library — licence attestation required; no stock downloads."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import app.config as config
from app.db.repository import StudioRepo, new_id, utc_now
from app.services.formats import AUDIO_EXTS
from app.services.ffprobe import probe_file
from app.services.beat_detect import analyze_rhythm


LICENCE_TYPES = {
    "owned",
    "licensed",
    "cc0",
    "cc-by",
    "custom",
}


def import_music_track(
    repo: StudioRepo,
    *,
    path: str,
    licence_type: str,
    licence_notes: str | None = None,
    owner_attested: bool = False,
    title: str | None = None,
    artist: str | None = None,
    mood: str | None = None,
    project_id: str | None = None,
) -> dict[str, Any]:
    if not owner_attested:
        raise ValueError(
            "owner_attested must be true — only import music you own or are licensed to use. "
            "Public streaming/download sites are never assumed free."
        )
    lt = (licence_type or "").strip().lower()
    if lt not in LICENCE_TYPES:
        raise ValueError(f"licence_type must be one of {sorted(LICENCE_TYPES)}")

    src = Path(path).expanduser().resolve()
    if not src.is_file():
        raise ValueError(f"File not found: {src}")
    if src.suffix.lower() not in AUDIO_EXTS and src.suffix.lower() not in {".mp4", ".mov"}:
        raise ValueError(f"Unsupported music format: {src.suffix}")

    meta = probe_file(src)
    rhythm = analyze_rhythm(src)
    mood_guess = mood or rhythm.get("mood_guess") or "neutral"

    record = {
        "id": new_id("mus_"),
        "project_id": project_id,
        "path": str(src),
        "title": title or src.stem,
        "artist": artist,
        "mood": mood_guess,
        "tempo_bpm": rhythm.get("tempo_bpm"),
        "duration_ms": meta.get("duration_ms"),
        "licence_type": lt,
        "licence_notes": licence_notes,
        "owner_attested": 1,
        "beat_map_json": json.dumps(rhythm.get("beats") or []),
        "created_at": utc_now(),
    }
    return repo.insert_music_track(record)


def recommend_tracks(
    repo: StudioRepo,
    *,
    project_id: str | None,
    preset_id: str | None = None,
    mood: str | None = None,
) -> list[dict[str, Any]]:
    tracks = repo.list_music_tracks(project_id)
    preset_moods = {
        "youtube_shorts": {"energetic", "upbeat", "neutral"},
        "instagram_viral": {"energetic", "upbeat"},
        "cinematic_travel": {"calm", "cinematic", "neutral"},
        "automotive_cinematic": {"cinematic", "energetic"},
        "documentary": {"calm", "neutral"},
        "talking_head": {"calm", "neutral"},
        "minimal_professional": {"calm", "neutral"},
    }
    wanted = set()
    if mood:
        wanted.add(mood.lower())
    if preset_id:
        wanted |= preset_moods.get(preset_id, set())

    scored: list[tuple[float, dict[str, Any]]] = []
    for t in tracks:
        score = 0.5
        tm = (t.get("mood") or "").lower()
        if wanted and tm in wanted:
            score += 0.4
        if t.get("tempo_bpm"):
            bpm = float(t["tempo_bpm"])
            if preset_id in {"youtube_shorts", "instagram_viral"} and 100 <= bpm <= 140:
                score += 0.2
            if preset_id in {"cinematic_travel", "documentary"} and 60 <= bpm <= 100:
                score += 0.2
        scored.append((score, t))
    scored.sort(key=lambda x: -x[0])
    return [t for _, t in scored]


def music_status() -> dict[str, Any]:
    return {
        "accepts_user_owned_only": True,
        "licence_types": sorted(LICENCE_TYPES),
        "stock_downloads": False,
        "note": "Never assume publicly available music is free to use.",
        "analysis": "librosa when available; ffmpeg onset/BPM fallback otherwise",
        "data_dir": str(config.DATA_DIR / "music"),
    }
