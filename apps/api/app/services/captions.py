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


def _fmt_ass_ts(seconds: float) -> str:
    if seconds < 0:
        seconds = 0
    cs = int(round(seconds * 100))
    h, rem = divmod(cs, 360_000)
    m, rem = divmod(rem, 6_000)
    s, centi = divmod(rem, 100)
    return f"{h}:{m:02d}:{s:02d}.{centi:02d}"


def _escape_ass_dialogue(text: str) -> str:
    return (
        text.replace("\\", r"\\")
        .replace("{", "(")
        .replace("}", ")")
        .replace("\n", r"\N")
    )


def segments_to_ass(
    segments: list[dict[str, Any]],
    *,
    play_res: tuple[int, int] = (1280, 720),
    font: str = "Arial",
) -> str:
    """Build a minimal ASS dialogue track for soft / burn-in captions."""
    w, h = play_res
    header = (
        "[Script Info]\n"
        "ScriptType: v4.00+\n"
        f"PlayResX: {w}\n"
        f"PlayResY: {h}\n"
        "WrapStyle: 0\n"
        "ScaledBorderAndShadow: yes\n"
        "\n"
        "[V4+ Styles]\n"
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, "
        "OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, "
        "ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
        "Alignment, MarginL, MarginR, MarginV, Encoding\n"
        f"Style: Default,{font},42,&H00FFFFFF,&H000000FF,&H00000000,&H80000000,"
        "0,0,0,0,100,100,0,0,1,2,1,2,40,40,48,1\n"
        "\n"
        "[Events]\n"
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
    )
    events: list[str] = []
    for seg in segments:
        text = (seg.get("text") or "").strip()
        if not text:
            continue
        start = float(seg.get("start") or 0)
        end = float(seg.get("end") or (start + 1.0))
        if end <= start:
            end = start + 0.5
        events.append(
            f"Dialogue: 0,{_fmt_ass_ts(start)},{_fmt_ass_ts(end)},Default,,0,0,0,,"
            f"{_escape_ass_dialogue(text)}"
        )
    return header + "\n".join(events) + ("\n" if events else "")


def build_captions_for_asset(
    repo: StudioRepo,
    *,
    asset_id: str,
    language: str = "en",
    write_ass: bool = True,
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

    ass_path: Path | None = None
    ass_record = None
    if write_ass:
        width = int(asset.get("width") or 1280)
        height = int(asset.get("height") or 720)
        # Prefer landscape PlayRes for ASS layout; vertical sources keep native.
        if height > width:
            play = (width, height)
        else:
            play = (width or 1280, height or 720)
        ass = segments_to_ass(segments, play_res=play)
        ass_path = out_dir / f"{asset_id}_{language}.ass"
        ass_path.write_text(ass, encoding="utf-8")
        ass_record = repo.insert_caption_track(
            {
                "id": new_id("cap_"),
                "project_id": asset["project_id"],
                "asset_id": asset_id,
                "language": language,
                "format": "ass",
                "path": str(ass_path),
                "source": "transcript",
                "created_at": utc_now(),
            }
        )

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
        "ass_caption": ass_record,
        "ass_path": str(ass_path) if ass_path else None,
        "preview": srt[:500],
        "font_note": INDIC_FONT_NOTES.get(language, INDIC_FONT_NOTES["en"]),
        "editable": True,
        "edit_ui": "Not implemented yet — SRT/ASS files can be edited externally; reload path later.",
    }
