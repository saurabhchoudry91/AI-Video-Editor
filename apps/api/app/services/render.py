"""Render Auto Edit EDL to MP4 with colour, loudness, transitions, captions."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any, Callable

import app.config as config
from app.db.repository import StudioRepo, new_id
from app.services.colour import resolve_grade, video_filter_chain
from app.services.ffprobe import probe_file
from app.services.formats import aspect_scale_crop_filter, resolve_export_aspect
from app.services.subprocess_util import require_binary, run_argv


ProgressCb = Callable[[float, str], None]


def render_edit_decision(
    repo: StudioRepo,
    *,
    decision_id: str,
    on_progress: ProgressCb | None = None,
) -> dict[str, Any]:
    decision = repo.get_edit_decision(decision_id)
    if not decision:
        raise ValueError(f"Edit decision not found: {decision_id}")

    edl = json.loads(decision["edl_json"])
    segments: list[dict[str, Any]] = edl.get("segments") or []
    if not segments:
        raise ValueError("EDL has no segments")

    src = Path(edl["source_path"])
    if not src.exists():
        raise ValueError(f"Source missing: {src}")

    grade = resolve_grade(decision.get("colour_preset") or "natural")
    vfilter = video_filter_chain(grade)
    export_aspect = resolve_export_aspect(
        export_aspect=edl.get("export_aspect"),
        platform=edl.get("platform"),
        fallback=None,
    )
    aspect_vf = aspect_scale_crop_filter(export_aspect)
    transition = decision.get("transition") or "cut"
    target_lufs = float(decision.get("target_lufs") or -14.0)
    target_tp = float(decision.get("target_tp") or -1.0)

    config.EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
    work = config.EXPORTS_DIR / f"work_{decision_id}"
    if work.exists():
        shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True, exist_ok=True)

    export_id = new_id("exp_")
    out = config.EXPORTS_DIR / f"{decision['project_id']}_{export_id}_autoedit.mp4"
    export = repo.create_export(
        {
            "id": export_id,
            "project_id": decision["project_id"],
            "output_path": str(out),
            "status": "running",
            "asset_ids": [decision["asset_id"]],
            "message": "Rendering auto edit",
        }
    )

    ffmpeg = require_binary("ffmpeg")
    try:
        if on_progress:
            on_progress(0.1, "Cutting keep segments")

        part_paths: list[Path] = []
        for i, seg in enumerate(segments):
            start_ms = int(seg["start_ms"])
            end_ms = int(seg["end_ms"])
            dur_s = max(0.05, (end_ms - start_ms) / 1000.0)
            part = work / f"part_{i:03d}.mp4"

            # Per-segment colour + optional aspect + fades. Loudnorm applied once after
            # concat (loudnorm on near-silent slices can emit NaN and break AAC).
            vf_parts = [vfilter]
            if aspect_vf:
                vf_parts.append(aspect_vf)
            vf_parts.append("format=yuv420p")
            af_parts: list[str] = ["aresample=48000", "aformat=channel_layouts=stereo"]
            if transition in {"fade", "crossfade"} and dur_s > 0.4:
                fade_d = min(0.25, dur_s / 4)
                vf_parts.insert(-1, f"fade=t=in:st=0:d={fade_d}")
                vf_parts.insert(
                    -1,
                    f"fade=t=out:st={max(0, dur_s - fade_d)}:d={fade_d}",
                )
                af_parts.append(f"afade=t=in:st=0:d={fade_d}")
                af_parts.append(
                    f"afade=t=out:st={max(0, dur_s - fade_d)}:d={fade_d}"
                )

            args = [
                ffmpeg,
                "-y",
                "-ss",
                f"{start_ms / 1000.0}",
                "-i",
                str(src),
                "-t",
                f"{dur_s}",
                "-vf",
                ",".join(vf_parts),
                "-af",
                ",".join(af_parts),
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                "-crf",
                "23",
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                "aac",
                "-ar",
                "48000",
                "-ac",
                "2",
                "-movflags",
                "+faststart",
                str(part),
            ]
            result = run_argv(args, timeout=300.0)
            if result.code != 0 or not part.exists():
                raise RuntimeError(
                    f"Segment encode failed: {result.stderr or result.stdout}"
                )
            part_paths.append(part)
            if on_progress:
                on_progress(0.1 + 0.6 * ((i + 1) / len(segments)), f"Encoded part {i + 1}")

        # Optional music ducking hook: mix user-provided music under dialogue
        music_id = decision.get("music_asset_id")
        music_path: Path | None = None
        if music_id:
            music = repo.get_asset(music_id)
            if music and Path(music["path"]).exists():
                music_path = Path(music["path"])

        if on_progress:
            on_progress(0.75, "Concatenating")

        if len(part_paths) == 1 and not music_path:
            assembled = part_paths[0]
        else:
            assembled = work / "assembled.mp4"
            list_file = work / "concat.txt"
            lines = []
            for p in part_paths:
                escaped = str(p.resolve()).replace("'", r"'\''")
                lines.append(f"file '{escaped}'\n")
            list_file.write_text("".join(lines), encoding="utf-8")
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
                    "-c",
                    "copy",
                    str(assembled),
                ],
                timeout=180.0,
            )
            if result.code != 0 or not assembled.exists():
                # Re-encode concat fallback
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
                        str(assembled),
                    ],
                    timeout=300.0,
                )
                if result.code != 0 or not assembled.exists():
                    raise RuntimeError(
                        f"Concat failed: {result.stderr or result.stdout}"
                    )

        # Normalize loudness once on the assembled timeline
        if on_progress:
            on_progress(0.78, "Normalizing loudness (~-14 LUFS)")
        normalized = work / "loudnorm.mp4"
        ln = run_argv(
            [
                ffmpeg,
                "-y",
                "-i",
                str(assembled),
                "-af",
                f"loudnorm=I={target_lufs}:TP={target_tp}:LRA=11:print_format=summary",
                "-c:v",
                "copy",
                "-c:a",
                "aac",
                "-ar",
                "48000",
                "-ac",
                "2",
                str(normalized),
            ],
            timeout=300.0,
        )
        if ln.code == 0 and normalized.exists():
            current = normalized
        else:
            # Fallback: keep assembled audio if loudnorm chokes on edge cases
            current = assembled

        if music_path:
            if on_progress:
                on_progress(0.82, "Mixing music with ducking hook")
            ducked = work / "ducked.mp4"
            duck_db = float(decision.get("ducking_db") or -10.0)
            # Sidechain-ish approximation: lower music gain under dialogue via volume
            result = run_argv(
                [
                    ffmpeg,
                    "-y",
                    "-i",
                    str(current),
                    "-stream_loop",
                    "-1",
                    "-i",
                    str(music_path),
                    "-filter_complex",
                    (
                        f"[1:a]volume={10 ** (duck_db / 20):.4f},aloop=loop=-1:size=2e+09[m];"
                        f"[0:a][m]amix=inputs=2:duration=first:dropout_transition=2[a]"
                    ),
                    "-map",
                    "0:v",
                    "-map",
                    "[a]",
                    "-c:v",
                    "copy",
                    "-c:a",
                    "aac",
                    "-shortest",
                    str(ducked),
                ],
                timeout=300.0,
            )
            if result.code != 0 or not ducked.exists():
                raise RuntimeError(
                    f"Music ducking failed: {result.stderr or result.stdout}"
                )
            current = ducked

        # Captions: soft sidecar copy + optional burn-in
        caption_path = decision.get("caption_path")
        if not caption_path:
            caps = repo.list_caption_tracks(decision["asset_id"])
            if caps:
                caption_path = caps[0]["path"]

        soft_out = None
        if caption_path and decision.get("soft_captions"):
            soft_out = out.with_suffix(".srt")
            shutil.copy2(caption_path, soft_out)

        if caption_path and decision.get("burn_captions"):
            if on_progress:
                on_progress(0.9, "Burning captions")
            # Escape path for subtitles/ass filters; choose filter by extension.
            cap_path = Path(caption_path)
            sub = str(cap_path.resolve()).replace("\\", "/").replace(":", "\\:")
            burned = work / "burned.mp4"
            vf = f"ass='{sub}'" if cap_path.suffix.lower() == ".ass" else f"subtitles='{sub}'"
            result = run_argv(
                [
                    ffmpeg,
                    "-y",
                    "-i",
                    str(current),
                    "-vf",
                    vf,
                    "-c:a",
                    "copy",
                    str(burned),
                ],
                timeout=300.0,
            )
            if result.code != 0 or not burned.exists():
                # Fallback: try the other filter once
                alt = f"subtitles='{sub}'" if vf.startswith("ass=") else f"ass='{sub}'"
                result = run_argv(
                    [
                        ffmpeg,
                        "-y",
                        "-i",
                        str(current),
                        "-vf",
                        alt,
                        "-c:a",
                        "copy",
                        str(burned),
                    ],
                    timeout=300.0,
                )
            if result.code != 0 or not burned.exists():
                raise RuntimeError(
                    f"Caption burn-in failed: {result.stderr or result.stdout}"
                )
            current = burned

        shutil.copy2(current, out)
        probe = probe_file(out)
        if not probe.get("duration_ms"):
            raise RuntimeError("Rendered MP4 has no duration")

        # Decode check
        decode = run_argv(
            [ffmpeg, "-v", "error", "-i", str(out), "-f", "null", "-"],
            timeout=60.0,
        )
        if decode.code != 0:
            raise RuntimeError(f"Decode check failed: {decode.stderr}")

        repo.update_export(
            export_id,
            status="completed",
            message=f"Auto-edit export ready ({probe.get('duration_ms')} ms)",
        )
        repo.update_edit_decision(
            decision_id,
            status="rendered",
            caption_path=caption_path,
        )
        if on_progress:
            on_progress(1.0, "Render complete")

        return {
            "export": repo.get_export(export_id),
            "probe": {
                "duration_ms": probe.get("duration_ms"),
                "width": probe.get("width"),
                "height": probe.get("height"),
                "codec_video": probe.get("codec_video"),
            },
            "soft_captions_path": str(soft_out) if soft_out else None,
            "flags": json.loads(decision.get("flags_json") or "[]"),
            "grade": grade,
            "transition": transition,
            "export_aspect": export_aspect,
        }
    except Exception as exc:
        repo.update_export(export_id, status="failed", message=str(exc))
        raise
    finally:
        shutil.rmtree(work, ignore_errors=True)
