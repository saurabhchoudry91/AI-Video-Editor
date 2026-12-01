"""MP4 export via FFmpeg — copy/trim/concatenate imported clips."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable

import app.config as config
from app.db.repository import StudioRepo, new_id
from app.services.ffprobe import probe_file
from app.services.subprocess_util import require_binary, run_argv


ProgressCb = Callable[[float, str], None]


def export_project_mp4(
    repo: StudioRepo,
    *,
    project_id: str,
    asset_ids: list[str] | None = None,
    trim_start_ms: int | None = None,
    trim_end_ms: int | None = None,
    on_progress: ProgressCb | None = None,
) -> dict[str, Any]:
    project = repo.get_project(project_id)
    if not project:
        raise ValueError(f"Project not found: {project_id}")

    assets = repo.list_assets(project_id)
    videos = [a for a in assets if a["kind"] == "video"]
    if asset_ids:
        id_set = set(asset_ids)
        videos = [a for a in videos if a["id"] in id_set]
        # Preserve requested order
        order = {aid: i for i, aid in enumerate(asset_ids)}
        videos.sort(key=lambda a: order.get(a["id"], 10_000))

    if not videos:
        raise ValueError("No video assets to export")

    config.EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
    export_id = new_id("exp_")
    out = config.EXPORTS_DIR / f"{project_id}_{export_id}.mp4"
    export = repo.create_export(
        {
            "id": export_id,
            "project_id": project_id,
            "output_path": str(out),
            "status": "running",
            "asset_ids": [a["id"] for a in videos],
            "message": "Encoding",
        }
    )

    try:
        if on_progress:
            on_progress(0.1, "Preparing export")
        ffmpeg = require_binary("ffmpeg")

        if len(videos) == 1 and trim_start_ms is None and trim_end_ms is None:
            # Remux/transcode single clip to portable MP4
            src = videos[0]["path"]
            result = run_argv(
                [
                    ffmpeg,
                    "-y",
                    "-i",
                    src,
                    "-c:v",
                    "libx264",
                    "-preset",
                    "veryfast",
                    "-crf",
                    "23",
                    "-c:a",
                    "aac",
                    "-movflags",
                    "+faststart",
                    str(out),
                ],
                timeout=600.0,
            )
        elif len(videos) == 1:
            src = videos[0]["path"]
            args = [ffmpeg, "-y"]
            if trim_start_ms is not None:
                args += ["-ss", f"{trim_start_ms / 1000.0}"]
            args += ["-i", src]
            if trim_end_ms is not None:
                # duration relative to start
                start = trim_start_ms or 0
                dur = max(0, trim_end_ms - start) / 1000.0
                args += ["-t", f"{dur}"]
            args += [
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                "-crf",
                "23",
                "-c:a",
                "aac",
                "-movflags",
                "+faststart",
                str(out),
            ]
            result = run_argv(args, timeout=600.0)
        else:
            # Concat demuxer — re-encode for safety across codecs
            list_file = config.EXPORTS_DIR / f"{export_id}_concat.txt"
            lines: list[str] = []
            for a in videos:
                p = str(Path(a["path"]).resolve()).replace("'", r"'\''")
                lines.append(f"file '{p}'\n")
            list_file.write_text("".join(lines), encoding="utf-8")
            try:
                result = run_argv(
                    [
                        ffmpeg,
                        "-y",
                        "-f",
                        "concat",
                        "-safe",
                        "0",
                        "-i",
                        str(list_file),
                        "-c:v",
                        "libx264",
                        "-preset",
                        "veryfast",
                        "-crf",
                        "23",
                        "-c:a",
                        "aac",
                        "-movflags",
                        "+faststart",
                        str(out),
                    ],
                    timeout=900.0,
                )
            finally:
                list_file.unlink(missing_ok=True)

        if result.code != 0 or not out.exists():
            raise RuntimeError(result.stderr or result.stdout or "ffmpeg export failed")

        # Validate with ffprobe
        probe = probe_file(out)
        if not probe.get("duration_ms"):
            raise RuntimeError("Exported MP4 has no duration (ffprobe)")

        updated = repo.update_export(
            export_id,
            status="completed",
            message=f"Exported {out.name} ({probe.get('duration_ms')} ms)",
        )
        if on_progress:
            on_progress(1.0, "Export complete")
        return {
            "export": updated,
            "probe": {
                "duration_ms": probe.get("duration_ms"),
                "width": probe.get("width"),
                "height": probe.get("height"),
                "codec_video": probe.get("codec_video"),
            },
        }
    except Exception as exc:
        repo.update_export(export_id, status="failed", message=str(exc))
        raise
