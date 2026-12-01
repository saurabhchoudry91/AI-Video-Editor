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
    return {
        "detected": detected,
        "confidence": round(conf, 3),
        "engine": "opencv_motion",
        "frames_sampled": frames_seen,
        "avg_motion": round(avg, 4),
        "peak_motion": round(peak, 4),
        "note": "Motion heuristic only — does not identify make/model or fabricate telemetry",
    }
