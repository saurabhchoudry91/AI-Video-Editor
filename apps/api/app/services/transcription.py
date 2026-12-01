"""Transcription via Faster-Whisper when available."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable

import app.config as config
from app.db.repository import StudioRepo


ProgressCb = Callable[[float, str], None]

_WHISPER_IMPORT_ERROR: str | None = None
try:
    from faster_whisper import WhisperModel  # type: ignore

    WHISPER_AVAILABLE = True
except Exception as exc:  # noqa: BLE001
    WhisperModel = None  # type: ignore
    WHISPER_AVAILABLE = False
    _WHISPER_IMPORT_ERROR = str(exc)


def transcription_status() -> dict[str, Any]:
    return {
        "available": WHISPER_AVAILABLE,
        "engine": "faster-whisper" if WHISPER_AVAILABLE else None,
        "default_model": config.WHISPER_MODEL,
        "message": None
        if WHISPER_AVAILABLE
        else (
            "Not available: faster-whisper failed to import in the project venv. "
            f"Detail: {_WHISPER_IMPORT_ERROR or 'unknown'}"
        ),
    }


def transcribe_asset(
    repo: StudioRepo,
    *,
    asset_id: str,
    model_size: str | None = None,
    on_progress: ProgressCb | None = None,
) -> dict[str, Any]:
    if not WHISPER_AVAILABLE:
        raise RuntimeError(
            "Not available: Faster-Whisper is not installed or failed to import. "
            "Install into apps/api/.venv to enable local transcription."
        )

    asset = repo.get_asset(asset_id)
    if not asset:
        raise ValueError(f"Asset not found: {asset_id}")
    if asset["kind"] not in {"video", "audio"}:
        raise ValueError("Transcription requires video or audio")

    path = Path(asset["path"])
    size = model_size or config.WHISPER_MODEL
    if on_progress:
        on_progress(0.1, f"Loading Whisper model '{size}'")

    model = WhisperModel(size, device="cpu", compute_type="int8")
    if on_progress:
        on_progress(0.3, "Transcribing")

    segments_iter, info = model.transcribe(str(path), beam_size=1)
    segments: list[dict[str, Any]] = []
    texts: list[str] = []
    for seg in segments_iter:
        item = {
            "start": seg.start,
            "end": seg.end,
            "text": seg.text.strip(),
        }
        segments.append(item)
        texts.append(item["text"])

    record = repo.upsert_transcript(
        {
            "asset_id": asset_id,
            "project_id": asset["project_id"],
            "engine": f"faster-whisper:{size}",
            "language": getattr(info, "language", None),
            "text": " ".join(texts).strip(),
            "segments_json": json.dumps(segments),
        }
    )
    if on_progress:
        on_progress(1.0, "Transcription complete")
    return record
