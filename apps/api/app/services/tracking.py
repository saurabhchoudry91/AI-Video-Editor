"""Subject tracking hooks — MediaPipe Tasks when model present, else OpenCV."""

from __future__ import annotations

import json
import urllib.request
from pathlib import Path
from typing import Any

import cv2
import numpy as np

import app.config as config
from app.db.repository import StudioRepo, new_id, utc_now

_MEDIAPIPE_OK = False
try:
    from mediapipe.tasks import python as mp_python
    from mediapipe.tasks.python import vision as mp_vision
    import mediapipe as mp

    _MEDIAPIPE_OK = True
except Exception:  # noqa: BLE001
    mp_python = None  # type: ignore
    mp_vision = None  # type: ignore
    mp = None  # type: ignore

_POSE_MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/pose_landmarker/"
    "pose_landmarker_lite/float16/1/pose_landmarker_lite.task"
)


def _model_path() -> Path:
    return config.DATA_DIR / "models" / "pose_landmarker_lite.task"


def ensure_pose_model() -> Path | None:
    path = _model_path()
    if path.exists() and path.stat().st_size > 1000:
        return path
    # Also accept repo-bundled copy if present
    bundled = Path(__file__).resolve().parents[2] / "data" / "models" / "pose_landmarker_lite.task"
    if bundled.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(bundled.read_bytes())
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        urllib.request.urlretrieve(_POSE_MODEL_URL, str(path))
        if path.exists() and path.stat().st_size > 1000:
            return path
    except Exception:  # noqa: BLE001
        return None
    return None


def capabilities() -> dict[str, Any]:
    model = _model_path()
    model_ready = model.exists() or (
        Path(__file__).resolve().parents[2]
        / "data"
        / "models"
        / "pose_landmarker_lite.task"
    ).exists()
    return {
        "mediapipe_package": _MEDIAPIPE_OK,
        "mediapipe_pose_model": model_ready,
        "opencv_tracker": True,
        "text_behind_subject": "stub_if_confident",
        "punch_in": "stub_if_confident",
        "note": (
            "Uses MediaPipe PoseLandmarker when package+model available; "
            "otherwise OpenCV CSRT/KCF/HOG. Text-behind / punch-in are stubs "
            "gated on tracking confidence."
        ),
    }


def track_subject(
    repo: StudioRepo,
    *,
    project_id: str,
    asset_id: str,
    max_frames: int = 24,
) -> dict[str, Any]:
    asset = repo.get_asset(asset_id)
    if not asset or asset["project_id"] != project_id:
        raise ValueError("Asset not found in project")
    if asset.get("kind") != "video":
        raise ValueError("Tracking requires a video asset")

    path = Path(asset["path"])
    caps = capabilities()
    engine = "opencv"
    result: dict[str, Any]
    if _MEDIAPIPE_OK:
        model = ensure_pose_model()
        if model is not None:
            try:
                result = _track_mediapipe(path, model, max_frames=max_frames)
                engine = "mediapipe"
            except Exception as exc:  # noqa: BLE001
                # Common on headless VMs missing libEGL / GPU GLES
                result = _track_opencv(path, max_frames=max_frames)
                result["warning"] = f"MediaPipe failed ({exc}); OpenCV fallback used"
                caps = {
                    **caps,
                    "mediapipe_runtime": False,
                    "mediapipe_runtime_error": str(exc),
                }
        else:
            result = _track_opencv(path, max_frames=max_frames)
            result["warning"] = "MediaPipe installed but pose model unavailable — OpenCV used"
    else:
        result = _track_opencv(path, max_frames=max_frames)

    confidence = float(result.get("confidence") or 0)
    result["stubs"] = {
        "text_behind_subject": {
            "available": confidence >= 0.55,
            "status": "stub" if confidence >= 0.55 else "blocked_low_confidence",
            "note": "Would composite captions behind subject mask — not rendered in Phase 6",
        },
        "punch_in": {
            "available": confidence >= 0.55,
            "status": "stub" if confidence >= 0.55 else "blocked_low_confidence",
            "crop_hint": result.get("bbox_norm"),
            "note": "Would apply gentle punch-in crop — stub only",
        },
    }
    result["capabilities"] = capabilities()

    record = repo.insert_tracking_run(
        {
            "id": new_id("trk_"),
            "project_id": project_id,
            "asset_id": asset_id,
            "engine": engine,
            "capability_json": json.dumps(result["capabilities"]),
            "result_json": json.dumps(result),
            "created_at": utc_now(),
        }
    )
    return {"run": record, "result": result, "engine": engine, "capabilities": result["capabilities"]}


def _track_mediapipe(path: Path, model: Path, *, max_frames: int) -> dict[str, Any]:
    options = mp_vision.PoseLandmarkerOptions(
        base_options=mp_python.BaseOptions(model_asset_path=str(model)),
        running_mode=mp_vision.RunningMode.IMAGE,
        num_poses=1,
        min_pose_detection_confidence=0.5,
    )
    landmarker = mp_vision.PoseLandmarker.create_from_options(options)
    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        landmarker.close()
        return {"confidence": 0.0, "error": "cannot open video", "frames_sampled": 0}

    detections = 0
    boxes: list[list[float]] = []
    frames_seen = 0
    try:
        while frames_seen < max_frames:
            ok, frame = cap.read()
            if not ok:
                break
            frames_seen += 1
            if frames_seen % 2 == 0:
                continue
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
            res = landmarker.detect(mp_image)
            if res.pose_landmarks:
                detections += 1
                lms = res.pose_landmarks[0]
                xs = [lm.x for lm in lms]
                ys = [lm.y for lm in lms]
                boxes.append(
                    [
                        max(0.0, min(xs)),
                        max(0.0, min(ys)),
                        min(1.0, max(xs)),
                        min(1.0, max(ys)),
                    ]
                )
    finally:
        cap.release()
        landmarker.close()

    sampled = max(1, (frames_seen + 1) // 2)
    conf = detections / sampled
    return {
        "engine": "mediapipe",
        "confidence": round(min(1.0, conf), 3),
        "frames_sampled": frames_seen,
        "detections": detections,
        "bbox_norm": _average_box(boxes),
        "note": "MediaPipe PoseLandmarker subject bbox summary",
    }


def _track_opencv(path: Path, *, max_frames: int) -> dict[str, Any]:
    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        return {"confidence": 0.0, "error": "cannot open video", "frames_sampled": 0}

    ok, frame = cap.read()
    if not ok:
        cap.release()
        return {"confidence": 0.0, "error": "empty video", "frames_sampled": 0}

    h, w = frame.shape[:2]
    bw, bh = int(w * 0.35), int(h * 0.55)
    x, y = (w - bw) // 2, (h - bh) // 3
    init_box = (x, y, bw, bh)

    tracker = None
    tracker_name = "none"
    for name in ("CSRT", "KCF"):
        factory = getattr(cv2, f"Tracker{name}_create", None)
        if factory is None:
            legacy = getattr(cv2, "legacy", None)
            if legacy is not None:
                factory = getattr(legacy, f"Tracker{name}_create", None)
        if factory is None:
            continue
        try:
            tracker = factory()
            tracker.init(frame, init_box)
            tracker_name = name
            break
        except Exception:  # noqa: BLE001
            tracker = None

    if tracker is None:
        hog = cv2.HOGDescriptor()
        hog.setSVMDetector(cv2.HOGDescriptor_getDefaultPeopleDetector())
        detections = 0
        boxes: list[list[float]] = []
        frames_seen = 1
        while frames_seen < max_frames:
            ok, frame = cap.read()
            if not ok:
                break
            frames_seen += 1
            rects, _ = hog.detectMultiScale(frame, winStride=(8, 8))
            if len(rects):
                detections += 1
                x, y, bw, bh = [int(v) for v in rects[0]]
                boxes.append([x / w, y / h, (x + bw) / w, (y + bh) / h])
        cap.release()
        conf = detections / max(1, frames_seen)
        return {
            "engine": "opencv_hog",
            "confidence": round(min(1.0, conf * 0.9), 3),
            "frames_sampled": frames_seen,
            "detections": detections,
            "bbox_norm": _average_box(boxes) or [0.3, 0.2, 0.7, 0.8],
            "note": "OpenCV HOG person detector fallback",
        }

    successes = 1
    frames_seen = 1
    boxes = [[x / w, y / h, (x + bw) / w, (y + bh) / h]]
    while frames_seen < max_frames:
        ok, frame = cap.read()
        if not ok:
            break
        frames_seen += 1
        ok_t, box = tracker.update(frame)
        if ok_t:
            successes += 1
            tx, ty, tw, th = [float(v) for v in box]
            boxes.append([tx / w, ty / h, (tx + tw) / w, (ty + th) / h])
    cap.release()
    conf = successes / max(1, frames_seen)
    return {
        "engine": f"opencv_{tracker_name.lower()}",
        "confidence": round(min(1.0, conf), 3),
        "frames_sampled": frames_seen,
        "detections": successes,
        "bbox_norm": _average_box(boxes),
        "note": f"OpenCV {tracker_name} tracker from center seed",
    }


def _average_box(boxes: list[list[float]]) -> list[float] | None:
    if not boxes:
        return None
    arr = np.array(boxes, dtype=float)
    return [round(float(v), 4) for v in arr.mean(axis=0)]
