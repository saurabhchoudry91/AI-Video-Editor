"""User-owned reference video → reusable style profile (no logo/music copy)."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from app.db.repository import StudioRepo, new_id, utc_now
from app.services.ffprobe import probe_file
from app.services.scene_detect import detect_scenes


def analyze_reference(
    repo: StudioRepo,
    *,
    project_id: str,
    asset_id: str,
    name: str | None = None,
    owner_attested: bool = False,
) -> dict[str, Any]:
    if not owner_attested:
        raise ValueError(
            "owner_attested must be true — only analyze reference footage you own "
            "or are licensed to use. Profiles never copy logos or music."
        )
    project = repo.get_project(project_id)
    asset = repo.get_asset(asset_id)
    if not project or not asset:
        raise ValueError("Project or asset not found")
    if asset["project_id"] != project_id:
        raise ValueError("Asset does not belong to project")

    path = Path(asset["path"])
    meta = probe_file(path)
    scenes = repo.list_scenes(asset_id)
    if not scenes:
        scenes = detect_scenes(repo, asset_id=asset_id)

    shot_durs = []
    for s in scenes:
        start = int(s.get("start_ms") or 0)
        end = int(s.get("end_ms") or start)
        shot_durs.append(max(1, end - start))
    avg_shot = sum(shot_durs) / len(shot_durs) if shot_durs else None
    median_shot = float(sorted(shot_durs)[len(shot_durs) // 2]) if shot_durs else None

    # Rhythm: cuts per minute
    duration_ms = meta.get("duration_ms") or asset.get("duration_ms") or 1
    cuts = max(0, len(scenes) - 1)
    cuts_per_min = (cuts / (duration_ms / 60000.0)) if duration_ms else 0.0

    palette = _sample_palette(path, max_frames=8)
    transcript = repo.get_transcript(asset_id)
    caption_density = _caption_density(transcript, duration_ms)

    w = meta.get("width") or asset.get("width") or 0
    h = meta.get("height") or asset.get("height") or 0
    aspect = round(w / h, 3) if w and h else None
    aspect_label = _aspect_label(aspect)

    audio_balance = _audio_balance(meta)

    profile = {
        "shot_duration": {
            "avg_ms": round(avg_shot, 1) if avg_shot else None,
            "median_ms": median_shot,
            "min_ms": min(shot_durs) if shot_durs else None,
            "max_ms": max(shot_durs) if shot_durs else None,
            "scene_count": len(scenes),
        },
        "rhythm": {
            "cuts": cuts,
            "cuts_per_minute": round(cuts_per_min, 2),
            "pace": (
                "fast"
                if cuts_per_min >= 20
                else "moderate"
                if cuts_per_min >= 8
                else "slow"
            ),
        },
        "transitions": {
            "observed": "cut",  # scene detect implies hard cuts; soft dissolves not inferred
            "note": "Reference profiles prefer cut cadence; do not invent fancy transitions",
        },
        "colour_palette": palette,
        "caption_density": caption_density,
        "aspect": {"ratio": aspect, "label": aspect_label, "width": w, "height": h},
        "audio_balance": audio_balance,
        "ethics": {
            "copies_logos": False,
            "copies_music": False,
            "note": "Style profile only — never extract or reuse logos/music from reference",
        },
    }

    record = repo.insert_style_profile(
        {
            "id": new_id("spf_"),
            "project_id": project_id,
            "source_asset_id": asset_id,
            "name": name or f"Style from {asset.get('filename') or asset_id}",
            "profile_json": json.dumps(profile),
            "owner_attested": 1,
            "created_at": utc_now(),
        }
    )
    return {"profile": record, "analysis": profile}


def _aspect_label(ratio: float | None) -> str | None:
    if ratio is None:
        return None
    if abs(ratio - 16 / 9) < 0.08:
        return "16:9"
    if abs(ratio - 9 / 16) < 0.08:
        return "9:16"
    if abs(ratio - 1.0) < 0.08:
        return "1:1"
    if abs(ratio - 4 / 5) < 0.08:
        return "4:5"
    return "custom"


def _caption_density(transcript: dict[str, Any] | None, duration_ms: int) -> dict[str, Any]:
    if not transcript:
        return {"words_per_minute": 0, "has_transcript": False, "segments": 0}
    text = transcript.get("text") or ""
    segments = []
    try:
        segments = json.loads(transcript.get("segments_json") or "[]")
    except json.JSONDecodeError:
        segments = []
    words = len(text.split())
    minutes = max(duration_ms / 60000.0, 0.01)
    return {
        "words_per_minute": round(words / minutes, 1),
        "has_transcript": True,
        "segments": len(segments),
        "density": (
            "high" if words / minutes > 140 else "moderate" if words / minutes > 70 else "low"
        ),
    }


def _audio_balance(meta: dict[str, Any]) -> dict[str, Any]:
    channels = meta.get("audio_channels")
    sample_rate = meta.get("sample_rate")
    has_audio = bool(meta.get("codec_audio"))
    return {
        "has_audio": has_audio,
        "channels": channels,
        "sample_rate": sample_rate,
        "balance_guess": (
            "stereo_dialogue_bias"
            if channels and int(channels) >= 2
            else "mono"
            if channels == 1
            else "unknown"
        ),
        "note": "Summary only — not a loudness master from reference audio",
    }


def _sample_palette(path: Path, *, max_frames: int = 8) -> dict[str, Any]:
    """Dominant colours via OpenCV k-means — summary only, not LUT copy."""
    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        return {"swatches": [], "temperature_guess": "unknown", "error": "cannot open"}
    frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    indices = (
        [int(i * frame_count / (max_frames + 1)) for i in range(1, max_frames + 1)]
        if frame_count > max_frames
        else list(range(max(1, frame_count)))
    )
    samples: list[np.ndarray] = []
    for idx in indices:
        cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
        ok, frame = cap.read()
        if not ok or frame is None:
            continue
        small = cv2.resize(frame, (96, 54))
        samples.append(small.reshape(-1, 3))
    cap.release()
    if not samples:
        return {"swatches": [], "temperature_guess": "unknown"}

    pixels = np.vstack(samples).astype(np.float32)
    k = 5
    criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 20, 1.0)
    _compact, labels, centers = cv2.kmeans(
        pixels, k, None, criteria, 3, cv2.KMEANS_PP_CENTERS
    )
    counts = Counter(int(x) for x in labels.flatten())
    ordered = sorted(counts.items(), key=lambda x: -x[1])
    swatches = []
    for label, count in ordered[:5]:
        b, g, r = [int(v) for v in centers[label]]
        swatches.append(
            {
                "hex": f"#{r:02x}{g:02x}{b:02x}",
                "rgb": [r, g, b],
                "weight": round(count / len(labels), 3),
            }
        )
    # Temperature guess from average R vs B
    avg = pixels.mean(axis=0)  # BGR
    temp = "warm" if avg[2] > avg[0] + 8 else "cool" if avg[0] > avg[2] + 8 else "neutral"
    return {
        "swatches": swatches,
        "temperature_guess": temp,
        "note": "Palette summary only — not a copied grade/LUT",
    }
