"""Caption generation from transcripts (SRT) — English first."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import app.config as config
from app.db.repository import StudioRepo, new_id, utc_now


# Font notes for future Hindi/Telugu burn-in (not fully wired):
# - Hindi: Noto Sans Devanagari / Lohit Devanagari
# - Telugu: Noto Sans Telugu / Lohit Telugu
# Place TTF under data/fonts/ and set ASS Style Fontname when enabling those languages.
INDIC_FONT_NOTES = {
    "hi": "Not fully ready — place Noto Sans Devanagari under data/fonts/ for burn-in.",
    "te": "Not fully ready — place Noto Sans Telugu under data/fonts/ for burn-in.",
    "en": "Default Latin ASS/SRT path ready.",
}


def _fmt_ts(seconds: float) -> str:
    if seconds < 0:
        seconds = 0
    ms = int(round(seconds * 1000))
    h, rem = divmod(ms, 3_600_000)
    m, rem = divmod(rem, 60_000)
    s, milli = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{milli:03d}"


def segments_to_srt(segments: list[dict[str, Any]]) -> str:
    lines: list[str] = []
    idx = 1
    for seg in segments:
        text = (seg.get("text") or "").strip()
        if not text:
            continue
        start = float(seg.get("start") or 0)
        end = float(seg.get("end") or (start + 1.0))
        if end <= start:
            end = start + 0.5
        lines.append(str(idx))
        lines.append(f"{_fmt_ts(start)} --> {_fmt_ts(end)}")
        lines.append(text)
        lines.append("")
        idx += 1
    return "\n".join(lines).strip() + ("\n" if lines else "")


def build_captions_for_asset(
    repo: StudioRepo,
    *,
    asset_id: str,
    language: str = "en",
) -> dict[str, Any]:
    asset = repo.get_asset(asset_id)
    if not asset:
        raise ValueError(f"Asset not found: {asset_id}")
    transcript = repo.get_transcript(asset_id)
    if not transcript or not (transcript.get("text") or "").strip():
        raise ValueError("No transcript available — run transcription first")

    segments = json.loads(transcript.get("segments_json") or "[]")
    if not segments and transcript.get("text"):
        # Sentence-level fallback: single cue covering full duration
        duration_s = (asset.get("duration_ms") or 3000) / 1000.0
        segments = [{"start": 0.0, "end": duration_s, "text": transcript["text"]}]

    srt = segments_to_srt(segments)
    if not srt.strip():
        raise ValueError("Transcript produced empty captions")

    out_dir = config.DATA_DIR / "captions"
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{asset_id}_{language}.srt"
    path.write_text(srt, encoding="utf-8")

    record = repo.insert_caption_track(
        {
            "id": new_id("cap_"),
            "project_id": asset["project_id"],
            "asset_id": asset_id,
            "language": language,
            "format": "srt",
            "path": str(path),
            "source": "transcript",
            "created_at": utc_now(),
        }
    )
    return {
        "caption": record,
        "preview": srt[:500],
        "font_note": INDIC_FONT_NOTES.get(language, INDIC_FONT_NOTES["en"]),
        "editable": True,
        "edit_ui": "Not implemented yet — SRT file can be edited externally; reload path later.",
    }
