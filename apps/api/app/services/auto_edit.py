"""Automatic editing: silence removal + scene-aware keep segments.

Never removes important speech (transcript-protected). Uncertain cuts are flagged.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable

from app.db.repository import StudioRepo, new_id, utc_now
from app.services.silence import detect_silences


ProgressCb = Callable[[float, str], None]

SPEECH_PAD_MS = 180
MIN_KEEP_MS = 350
MIN_SILENCE_CUT_MS = 500
EDGE_UNCERTAIN_MS = 250


def _speech_ranges(transcript: dict[str, Any] | None) -> list[tuple[int, int]]:
    if not transcript:
        return []
    segments = json.loads(transcript.get("segments_json") or "[]")
    ranges: list[tuple[int, int]] = []
    for seg in segments:
        text = (seg.get("text") or "").strip()
        if not text:
            continue
        start = int(float(seg.get("start") or 0) * 1000)
        end = int(float(seg.get("end") or 0) * 1000)
        if end > start:
            ranges.append((start, end))
    return ranges


def _overlaps(a0: int, a1: int, b0: int, b1: int) -> bool:
    return a0 < b1 and b0 < a1


def _near_edge(silence: tuple[int, int], speech: tuple[int, int], pad: int) -> bool:
    s0, s1 = silence
    p0, p1 = speech
    return abs(s0 - p1) <= pad or abs(s1 - p0) <= pad or abs(s0 - p0) <= pad or abs(s1 - p1) <= pad


def build_keep_segments(
    *,
    duration_ms: int,
    silences: list[dict[str, Any]],
    speech: list[tuple[int, int]],
    scenes: list[dict[str, Any]] | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Return (keep_segments, flags)."""
    removable: list[tuple[int, int]] = []
    flags: list[dict[str, Any]] = []

    for sil in silences:
        s0, s1 = int(sil["start_ms"]), int(sil["end_ms"])
        if s1 - s0 < MIN_SILENCE_CUT_MS:
            continue
        # Expand cut inward only; protect speech with padding
        cut0, cut1 = s0, s1
        blocked = False
        uncertain = False
        for sp0, sp1 in speech:
            padded = (sp0 - SPEECH_PAD_MS, sp1 + SPEECH_PAD_MS)
            if _overlaps(cut0, cut1, padded[0], padded[1]):
                # Shrink cut away from speech
                if cut0 < padded[1] and cut1 > padded[1]:
                    cut0 = padded[1]
                    uncertain = True
                if cut1 > padded[0] and cut0 < padded[0]:
                    cut1 = padded[0]
                    uncertain = True
                if cut1 - cut0 < MIN_SILENCE_CUT_MS or _overlaps(cut0, cut1, padded[0], padded[1]):
                    blocked = True
                    flags.append(
                        {
                            "type": "speech_protected",
                            "start_ms": s0,
                            "end_ms": s1,
                            "message": "Silence overlaps speech — cut skipped",
                        }
                    )
                    break
            elif _near_edge((s0, s1), (sp0, sp1), EDGE_UNCERTAIN_MS):
                uncertain = True
        if blocked:
            continue
        if cut1 - cut0 >= MIN_SILENCE_CUT_MS:
            removable.append((cut0, cut1))
            if uncertain:
                flags.append(
                    {
                        "type": "uncertain_cut",
                        "start_ms": cut0,
                        "end_ms": cut1,
                        "message": "Cut near speech boundary — review recommended",
                    }
                )

    removable.sort()
    # Merge overlapping removals
    merged: list[tuple[int, int]] = []
    for a, b in removable:
        if not merged or a > merged[-1][1]:
            merged.append((a, b))
        else:
            merged[-1] = (merged[-1][0], max(merged[-1][1], b))

    keep: list[dict[str, Any]] = []
    cursor = 0
    for a, b in merged:
        if a > cursor and (a - cursor) >= MIN_KEEP_MS:
            keep.append({"start_ms": cursor, "end_ms": a, "kind": "keep"})
        cursor = max(cursor, b)
    if duration_ms > cursor and (duration_ms - cursor) >= MIN_KEEP_MS:
        keep.append({"start_ms": cursor, "end_ms": duration_ms, "kind": "keep"})
    if not keep:
        keep = [{"start_ms": 0, "end_ms": duration_ms, "kind": "keep"}]
        flags.append(
            {
                "type": "no_cuts",
                "message": "No safe silence cuts — full clip retained",
            }
        )

    # Annotate scene boundaries crossed (informational)
    if scenes:
        for seg in keep:
            crossed = [
                sc["index_num"]
                for sc in scenes
                if seg["start_ms"] < sc["end_ms"] and sc["start_ms"] < seg["end_ms"]
            ]
            seg["scene_indexes"] = crossed

    return keep, flags


def create_auto_edit(
    repo: StudioRepo,
    *,
    project_id: str,
    asset_id: str,
    transition: str = "cut",
    colour_preset: str = "natural",
    burn_captions: bool = False,
    soft_captions: bool = True,
    music_asset_id: str | None = None,
    export_aspect: str | None = None,
    platform: str | None = None,
    target_lufs: float = -14.0,
    target_tp: float = -1.0,
    ducking_db: float = -10.0,
    protect_speech: bool = True,
    on_progress: ProgressCb | None = None,
) -> dict[str, Any]:
    from app.services.formats import resolve_export_aspect

    if transition not in {"cut", "fade", "crossfade"}:
        transition = "cut"

    asset = repo.get_asset(asset_id)
    if not asset or asset["project_id"] != project_id:
        raise ValueError("Asset not found in project")
    if asset["kind"] != "video":
        raise ValueError("Auto Edit requires a video asset")

    duration_ms = int(asset.get("duration_ms") or 0)
    if duration_ms <= 0:
        raise ValueError("Asset has unknown duration")

    if on_progress:
        on_progress(0.1, "Detecting silence")
    silences = detect_silences(Path(asset["path"]))

    if on_progress:
        on_progress(0.35, "Loading speech protection")
    transcript = repo.get_transcript(asset_id)
    speech = _speech_ranges(transcript) if protect_speech else []
    if not protect_speech and transcript:
        flags_pre = [
            {
                "type": "speech_protection_disabled",
                "message": "protect_speech=false — silence cuts may remove dialogue",
            }
        ]
    else:
        flags_pre = []
    scenes = repo.list_scenes(asset_id)

    if on_progress:
        on_progress(0.55, "Building edit decisions")
    keep, flags = build_keep_segments(
        duration_ms=duration_ms,
        silences=silences,
        speech=speech,
        scenes=scenes or None,
    )
    flags = flags_pre + flags

    resolved_aspect = resolve_export_aspect(
        export_aspect=export_aspect,
        platform=platform,
        fallback=None,
    )

    edl = {
        "version": 1,
        "asset_id": asset_id,
        "source_path": asset["path"],
        "duration_ms": duration_ms,
        "segments": keep,
        "silences": silences,
        "speech_protected": [{"start_ms": a, "end_ms": b} for a, b in speech],
        "protect_speech": protect_speech,
        "transition": transition,
        "jump_cuts": len(keep) > 1,
        "platform": platform,
        "export_aspect": resolved_aspect,
    }

    now = utc_now()
    decision = repo.upsert_edit_decision(
        {
            "id": new_id("edl_"),
            "project_id": project_id,
            "asset_id": asset_id,
            "created_at": now,
            "updated_at": now,
            "status": "ready",
            "transition": transition,
            "colour_preset": colour_preset,
            "burn_captions": 1 if burn_captions else 0,
            "soft_captions": 1 if soft_captions else 0,
            "target_lufs": float(target_lufs),
            "target_tp": float(target_tp),
            "edl_json": json.dumps(edl),
            "flags_json": json.dumps(flags),
            "caption_path": None,
            "music_asset_id": music_asset_id,
            "ducking_db": float(ducking_db),
        }
    )
    if on_progress:
        on_progress(1.0, f"{len(keep)} segment(s), {len(flags)} flag(s)")
    return {"decision": decision, "edl": edl, "flags": flags}
