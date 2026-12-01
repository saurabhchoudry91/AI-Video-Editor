"""Scene detection via PySceneDetect, with FFmpeg fallback."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable

from app.db.repository import StudioRepo
from app.services.subprocess_util import require_binary, run_argv


ProgressCb = Callable[[float, str], None]


def detect_scenes(
    repo: StudioRepo,
    *,
    asset_id: str,
    threshold: float = 27.0,
    on_progress: ProgressCb | None = None,
) -> list[dict[str, Any]]:
    asset = repo.get_asset(asset_id)
    if not asset:
        raise ValueError(f"Asset not found: {asset_id}")
    if asset["kind"] != "video":
        raise ValueError("Scene detection requires a video asset")

    path = Path(asset["path"])
    if on_progress:
        on_progress(0.1, "Detecting scenes")

    scenes: list[dict[str, Any]]
    engine = "pyscenedetect"
    try:
        scenes = _detect_pyscenedetect(path, threshold=threshold)
    except Exception as primary_exc:  # noqa: BLE001
        engine = "ffmpeg_fallback"
        if on_progress:
            on_progress(0.4, f"PySceneDetect unavailable ({primary_exc}); using FFmpeg")
        scenes = _detect_ffmpeg_fallback(path, asset.get("duration_ms") or 0)

    if not scenes:
        # Single scene covering entire clip
        duration = asset.get("duration_ms") or 0
        scenes = [{"index_num": 0, "start_ms": 0, "end_ms": duration}]

    saved = repo.replace_scenes(asset["project_id"], asset_id, scenes)
    if on_progress:
        on_progress(1.0, f"{len(saved)} scene(s) via {engine}")
    return saved


def _detect_pyscenedetect(path: Path, *, threshold: float) -> list[dict[str, Any]]:
    from scenedetect import SceneManager, open_video  # type: ignore
    from scenedetect.detectors import ContentDetector  # type: ignore

    video = open_video(str(path))
    manager = SceneManager()
    manager.add_detector(ContentDetector(threshold=threshold))
    manager.detect_scenes(video)
    scene_list = manager.get_scene_list()
    scenes: list[dict[str, Any]] = []
    for idx, (start, end) in enumerate(scene_list):
        scenes.append(
            {
                "index_num": idx,
                "start_ms": int(start.get_seconds() * 1000),
                "end_ms": int(end.get_seconds() * 1000),
            }
        )
    return scenes


def _detect_ffmpeg_fallback(path: Path, duration_ms: int) -> list[dict[str, Any]]:
    """Cheap scene cut detection using ffmpeg select filter metadata."""
    ffmpeg = require_binary("ffmpeg")
    result = run_argv(
        [
            ffmpeg,
            "-i",
            str(path),
            "-filter:v",
            "select='gt(scene,0.4)',showinfo",
            "-f",
            "null",
            "-",
        ],
        timeout=180.0,
    )
    # showinfo prints to stderr
    times: list[float] = []
    for line in (result.stderr or "").splitlines():
        if "pts_time:" in line:
            try:
                part = line.split("pts_time:")[1].split(" ")[0]
                times.append(float(part))
            except (IndexError, ValueError):
                continue

    boundaries = [0.0, *times]
    end_s = (duration_ms / 1000.0) if duration_ms else (times[-1] if times else 0.0)
    if end_s and (not boundaries or boundaries[-1] < end_s):
        boundaries.append(end_s)

    scenes: list[dict[str, Any]] = []
    for i in range(len(boundaries) - 1):
        start = boundaries[i]
        end = boundaries[i + 1]
        if end <= start:
            continue
        scenes.append(
            {
                "index_num": len(scenes),
                "start_ms": int(start * 1000),
                "end_ms": int(end * 1000),
            }
        )
    return scenes
