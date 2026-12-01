"""Vehicle presence heuristics via OpenCV (MediaPipe unused for vehicles)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import cv2
import numpy as np


def detect_vehicle_activity(
    path: Path,
    *,
    max_frames: int = 36,
) -> dict[str, Any]:
    """Score motion / blob activity consistent with a moving vehicle.

    This is a conservative heuristic — not a branded car recognizer.
    """
    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        return {
            "detected": False,
            "confidence": 0.0,
            "engine": "opencv",
            "error": "cannot open video",
            "frames_sampled": 0,
        }

    prev_gray = None
    motion_scores: list[float] = []
    frames_seen = 0
    strong = 0
    try:
        while frames_seen < max_frames:
            ok, frame = cap.read()
            if not ok:
                break
            frames_seen += 1
            if frames_seen % 2 == 0:
                continue
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            gray = cv2.GaussianBlur(gray, (5, 5), 0)
            if prev_gray is not None:
                diff = cv2.absdiff(prev_gray, gray)
                score = float(np.mean(diff)) / 255.0
                motion_scores.append(score)
                if score > 0.04:
                    strong += 1
            prev_gray = gray
    finally:
        cap.release()

    if not motion_scores:
        return {
            "detected": False,
            "confidence": 0.0,
            "engine": "opencv_motion",
            "frames_sampled": frames_seen,
            "note": "Insufficient frames for vehicle motion heuristic",
        }

    avg = sum(motion_scores) / len(motion_scores)
    peak = max(motion_scores)
    conf = min(1.0, avg * 8.0 + (strong / max(1, len(motion_scores))) * 0.5)
    detected = conf >= 0.35 and peak >= 0.03
    # Optional dense optical-flow centroid as a weak punch-in hint (OpenCV only)
    punch_hint = None
    if detected and frames_seen >= 4:
        punch_hint = _motion_centroid_hint(path, max_frames=min(16, max_frames))
    return {
        "detected": detected,
        "confidence": round(conf, 3),
        "engine": "opencv_motion",
        "frames_sampled": frames_seen,
        "avg_motion": round(avg, 4),
        "peak_motion": round(peak, 4),
        "punch_in_hint": punch_hint,
        "note": "Motion heuristic only — does not identify make/model or fabricate telemetry",
    }


def _motion_centroid_hint(path: Path, *, max_frames: int = 16) -> dict[str, Any] | None:
    """Estimate a normalized motion centroid for gentle reframing when confident."""
    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        return None
    prev = None
    xs: list[float] = []
    ys: list[float] = []
    seen = 0
    try:
        while seen < max_frames:
            ok, frame = cap.read()
            if not ok:
                break
            seen += 1
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            gray = cv2.GaussianBlur(gray, (5, 5), 0)
            if prev is not None:
                diff = cv2.absdiff(prev, gray)
                _, mask = cv2.threshold(diff, 18, 255, cv2.THRESH_BINARY)
                ys_idx, xs_idx = np.where(mask > 0)
                if xs_idx.size > 40:
                    h, w = mask.shape
                    xs.append(float(np.mean(xs_idx)) / max(1, w))
                    ys.append(float(np.mean(ys_idx)) / max(1, h))
            prev = gray
    finally:
        cap.release()
    if len(xs) < 2:
        return None
    cx = float(sum(xs) / len(xs))
    cy = float(sum(ys) / len(ys))
    return {
        "center_norm": [round(cx, 4), round(cy, 4)],
        "confidence": round(min(0.7, 0.35 + 0.05 * len(xs)), 3),
        "engine": "opencv_motion_centroid",
        "note": "Weak motion centroid — use only when tracking confidence also allows punch-in",
    }
