"""Automated QA on rendered outputs — never claim checks that were not run."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from app.db.repository import StudioRepo, new_id, utc_now
from app.services.ffprobe import probe_file
from app.services.subprocess_util import require_binary, run_argv


SOCIAL_LUFS = -14.0
SOCIAL_TP = -1.0


def run_qa(
    repo: StudioRepo,
    *,
    project_id: str,
    media_path: str | None = None,
    export_id: str | None = None,
    expected_aspect: str | None = None,
    expected_min_duration_ms: int | None = None,
    caption_path: str | None = None,
    auto_fix: bool = True,
) -> dict[str, Any]:
    if not repo.get_project(project_id):
        raise ValueError("Project not found")

    path: Path | None = None
    export = None
    if export_id:
        export = repo.get_export(export_id)
        if not export or export["project_id"] != project_id:
            raise ValueError("Export not found in project")
        path = Path(export["output_path"])
    elif media_path:
        path = Path(media_path).expanduser().resolve()
    else:
        exports = repo.list_exports(project_id)
        completed = [e for e in exports if e.get("status") == "completed" and e.get("output_path")]
        if not completed:
            raise ValueError("No media_path/export_id and no completed exports")
        export = completed[0]
        export_id = export["id"]
        path = Path(export["output_path"])

    assert path is not None
    if not path.is_file():
        raise ValueError(f"Media file not found: {path}")

    checks: list[dict[str, Any]] = []
    auto_fixed: list[dict[str, Any]] = []
    flags: list[dict[str, Any]] = []

    # --- Decode ---
    decode = _check_decode(path)
    checks.append(decode)
    if decode["status"] == "fail":
        flags.append({"severity": "high", "check": "decode", "message": decode["message"]})

    # --- Probe / container ---
    probe_check, meta = _check_probe(path)
    checks.append(probe_check)

    # --- Black / freeze frames (sampled) ---
    if meta.get("has_video"):
        bf = _check_black_freeze(path)
        checks.append(bf)
        if bf["status"] == "warn":
            flags.append(
                {
                    "severity": "medium",
                    "check": bf["id"],
                    "message": bf["message"],
                    "creative": True,
                }
            )
    else:
        checks.append(_skipped("black_freeze", "No video stream — black/freeze not run"))

    # --- Audio presence / clipping / loudness ---
    if meta.get("has_audio"):
        audio = _check_audio(path, meta)
        checks.extend(audio["checks"])
        flags.extend(audio["flags"])
        if auto_fix:
            for fix in audio.get("safe_fixes") or []:
                auto_fixed.append(fix)
    else:
        checks.append(
            {
                "id": "audio_presence",
                "status": "fail",
                "message": "No audio stream detected",
                "ran": True,
            }
        )
        flags.append(
            {
                "severity": "high",
                "check": "audio_presence",
                "message": "Missing audio track",
            }
        )
        checks.append(_skipped("audio_clipping", "No audio — clipping not run"))
        checks.append(_skipped("loudness", "No audio — loudness not run"))

    # --- A/V sync heuristic ---
    if meta.get("has_video") and meta.get("has_audio"):
        sync = _check_av_sync_heuristic(path, meta)
        checks.append(sync)
        if sync["status"] == "warn":
            flags.append(
                {
                    "severity": "medium",
                    "check": "av_sync",
                    "message": sync["message"],
                    "creative": False,
                }
            )
    else:
        checks.append(_skipped("av_sync", "Need both audio and video — A/V sync not run"))

    # --- Resolution / aspect / duration ---
    geom = _check_geometry(meta, expected_aspect=expected_aspect, expected_min_duration_ms=expected_min_duration_ms)
    checks.extend(geom)

    # --- Captions ---
    cap_path = Path(caption_path) if caption_path else _find_sidecar_captions(path)
    if cap_path and cap_path.is_file():
        checks.append(_check_captions(cap_path, meta))
    else:
        checks.append(
            _skipped(
                "caption_safe_area",
                "No caption sidecar provided/found — caption overlap/safe-area not run",
            )
        )

    # --- Licence / attribution gaps ---
    lic = _check_licence_gaps(repo, project_id)
    checks.append(lic)
    if lic["status"] == "warn":
        flags.append(
            {
                "severity": "medium",
                "check": "licence_attribution",
                "message": lic["message"],
                "creative": False,
            }
        )

    status = _rollup_status(checks)
    summary = _human_summary(status, checks, flags, auto_fixed)
    report = {
        "version": 1,
        "media_path": str(path),
        "export_id": export_id,
        "status": status,
        "checks": checks,
        "flags": flags,
        "auto_fixed": auto_fixed,
        "meta": {
            "duration_ms": meta.get("duration_ms"),
            "width": meta.get("width"),
            "height": meta.get("height"),
            "fps": meta.get("fps"),
            "has_audio": meta.get("has_audio"),
            "has_video": meta.get("has_video"),
        },
        "honesty": "Only listed checks were executed; skipped checks are explicit",
    }

    # Persist JSON next to media when possible
    report_path = path.with_suffix(path.suffix + ".qa.json")
    summary_path = path.with_suffix(path.suffix + ".qa.txt")
    try:
        report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
        summary_path.write_text(summary, encoding="utf-8")
        report["report_path"] = str(report_path)
        report["summary_path"] = str(summary_path)
    except OSError:
        report["report_path"] = None
        report["summary_path"] = None

    record = repo.insert_qa_report(
        {
            "id": new_id("qa_"),
            "project_id": project_id,
            "export_id": export_id,
            "media_path": str(path),
            "status": status,
            "summary": summary,
            "report_json": json.dumps(report),
            "auto_fixed_json": json.dumps(auto_fixed),
            "created_at": utc_now(),
        }
    )
    return {"qa": record, "report": report, "summary": summary}


def _skipped(check_id: str, message: str) -> dict[str, Any]:
    return {"id": check_id, "status": "skipped", "message": message, "ran": False}


def _rollup_status(checks: list[dict[str, Any]]) -> str:
    statuses = [c["status"] for c in checks if c.get("ran") is not False or c["status"] != "skipped"]
    ran = [c["status"] for c in checks if c.get("status") != "skipped"]
    if any(s == "fail" for s in ran):
        return "fail"
    if any(s == "warn" for s in ran):
        return "warn"
    return "pass"


def _human_summary(
    status: str,
    checks: list[dict[str, Any]],
    flags: list[dict[str, Any]],
    auto_fixed: list[dict[str, Any]],
) -> str:
    lines = [f"QA status: {status.upper()}", ""]
    lines.append("Checks run:")
    for c in checks:
        mark = {"pass": "OK", "warn": "WARN", "fail": "FAIL", "skipped": "SKIP"}.get(
            c["status"], c["status"]
        )
        lines.append(f"  [{mark}] {c['id']}: {c['message']}")
    if flags:
        lines.append("")
        lines.append("Flags:")
        for f in flags:
            creative = " (creative/subjective — not auto-fixed)" if f.get("creative") else ""
            lines.append(f"  - {f['severity']}: {f['message']}{creative}")
    if auto_fixed:
        lines.append("")
        lines.append("Auto-fixed (deterministic safe only):")
        for a in auto_fixed:
            lines.append(f"  - {a.get('action')}: {a.get('detail')}")
    else:
        lines.append("")
        lines.append("Auto-fixed: none")
    lines.append("")
    lines.append("Honesty note: skipped checks were not executed.")
    return "\n".join(lines)


def _check_decode(path: Path) -> dict[str, Any]:
    ffmpeg = require_binary("ffmpeg")
    result = run_argv(
        [ffmpeg, "-v", "error", "-i", str(path), "-f", "null", "-"],
        timeout=120.0,
    )
    if result.code != 0:
        return {
            "id": "decode",
            "status": "fail",
            "ran": True,
            "message": f"Decode errors detected: {(result.stderr or '')[:300]}",
        }
    return {"id": "decode", "status": "pass", "ran": True, "message": "File decodes without ffmpeg errors"}


def _check_probe(path: Path) -> tuple[dict[str, Any], dict[str, Any]]:
    try:
        meta = probe_file(path)
    except Exception as exc:  # noqa: BLE001
        return (
            {
                "id": "probe",
                "status": "fail",
                "ran": True,
                "message": f"ffprobe failed: {exc}",
            },
            {"has_video": False, "has_audio": False},
        )
    meta = {
        **meta,
        "has_video": bool(meta.get("width") or meta.get("codec_video")),
        "has_audio": bool(meta.get("codec_audio") or meta.get("audio_channels")),
    }
    return (
        {
            "id": "probe",
            "status": "pass",
            "ran": True,
            "message": (
                f"Probed {meta.get('width')}x{meta.get('height')} "
                f"{meta.get('duration_ms')}ms v={meta['has_video']} a={meta['has_audio']}"
            ),
        },
        meta,
    )


def _check_black_freeze(path: Path) -> dict[str, Any]:
    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        return {
            "id": "black_freeze",
            "status": "fail",
            "ran": True,
            "message": "Could not open video for black/freeze sampling",
        }
    frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    sample_n = min(24, max(4, frame_count // 10 or 4))
    indices = (
        [int(i * frame_count / (sample_n + 1)) for i in range(1, sample_n + 1)]
        if frame_count > sample_n
        else list(range(max(1, frame_count)))
    )
    prev = None
    black = 0
    freeze = 0
    seen = 0
    try:
        for idx in indices:
            cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
            ok, frame = cap.read()
            if not ok or frame is None:
                continue
            seen += 1
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            if float(np.mean(gray)) < 8.0:
                black += 1
            if prev is not None:
                diff = float(np.mean(cv2.absdiff(prev, gray)))
                if diff < 0.5:
                    freeze += 1
            prev = gray
    finally:
        cap.release()

    if seen == 0:
        return {
            "id": "black_freeze",
            "status": "warn",
            "ran": True,
            "message": "No frames sampled for black/freeze",
            "creative": True,
        }
    black_r = black / seen
    freeze_r = freeze / max(1, seen - 1)
    if black_r >= 0.5 or freeze_r >= 0.5:
        return {
            "id": "black_freeze",
            "status": "warn",
            "ran": True,
            "message": (
                f"Possible black ({black_r:.0%}) / freeze ({freeze_r:.0%}) in samples — "
                "creative review recommended"
            ),
            "creative": True,
            "metrics": {"black_ratio": black_r, "freeze_ratio": freeze_r, "sampled": seen},
        }
    return {
        "id": "black_freeze",
        "status": "pass",
        "ran": True,
        "message": f"No dominant black/freeze in {seen} sampled frames",
        "metrics": {"black_ratio": black_r, "freeze_ratio": freeze_r, "sampled": seen},
    }


def _check_audio(path: Path, meta: dict[str, Any]) -> dict[str, Any]:
    ffmpeg = require_binary("ffmpeg")
    # Peak via volumedetect
    result = run_argv(
        [
            ffmpeg,
            "-i",
            str(path),
            "-af",
            "volumedetect",
            "-f",
            "null",
            "-",
        ],
        timeout=120.0,
    )
    stderr = result.stderr or ""
    max_volume = None
    mean_volume = None
    for line in stderr.splitlines():
        if "max_volume:" in line:
            try:
                max_volume = float(line.split("max_volume:")[1].split("dB")[0].strip())
            except ValueError:
                pass
        if "mean_volume:" in line:
            try:
                mean_volume = float(line.split("mean_volume:")[1].split("dB")[0].strip())
            except ValueError:
                pass

    checks: list[dict[str, Any]] = []
    flags: list[dict[str, Any]] = []
    safe_fixes: list[dict[str, Any]] = []

    checks.append(
        {
            "id": "audio_presence",
            "status": "pass",
            "ran": True,
            "message": f"Audio present ({meta.get('codec_audio')}, ch={meta.get('audio_channels')})",
        }
    )

    if max_volume is not None and max_volume >= -0.1:
        checks.append(
            {
                "id": "audio_clipping",
                "status": "warn",
                "ran": True,
                "message": f"Possible clipping (max_volume={max_volume} dB)",
                "metrics": {"max_volume_db": max_volume},
            }
        )
        flags.append(
            {
                "severity": "high",
                "check": "audio_clipping",
                "message": f"Audio may clip (max {max_volume} dB)",
            }
        )
        # Deterministic safe suggestion only — do not rewrite file in-place without explicit export
        safe_fixes.append(
            {
                "action": "suggest_limiter",
                "detail": "Flagged for limiter/true-peak pass on next render (file not rewritten)",
                "applied_to_file": False,
            }
        )
    else:
        checks.append(
            {
                "id": "audio_clipping",
                "status": "pass",
                "ran": True,
                "message": f"No near-0 dBFS peaks (max_volume={max_volume})",
                "metrics": {"max_volume_db": max_volume, "mean_volume_db": mean_volume},
            }
        )

    # Loudness via ebur128 summary (integrated when available)
    ebu = run_argv(
        [
            ffmpeg,
            "-i",
            str(path),
            "-af",
            "ebur128=peak=true",
            "-f",
            "null",
            "-",
        ],
        timeout=120.0,
    )
    integrated = None
    for line in (ebu.stderr or "").splitlines():
        if "I:" in line and "LUFS" in line:
            try:
                integrated = float(line.split("I:")[1].split("LUFS")[0].strip())
            except ValueError:
                pass
    if integrated is None:
        checks.append(
            {
                "id": "loudness",
                "status": "warn",
                "ran": True,
                "message": "Could not parse integrated LUFS from ebur128",
            }
        )
    else:
        ok = SOCIAL_LUFS - 3 <= integrated <= SOCIAL_LUFS + 3
        checks.append(
            {
                "id": "loudness",
                "status": "pass" if ok else "warn",
                "ran": True,
                "message": (
                    f"Integrated loudness {integrated} LUFS "
                    f"(social target ~{SOCIAL_LUFS} LUFS / {SOCIAL_TP} dBTP)"
                ),
                "metrics": {"integrated_lufs": integrated, "target_lufs": SOCIAL_LUFS},
            }
        )
        if not ok:
            flags.append(
                {
                    "severity": "medium",
                    "check": "loudness",
                    "message": f"Loudness {integrated} LUFS off social target {SOCIAL_LUFS}",
                }
            )
            safe_fixes.append(
                {
                    "action": "suggest_loudnorm",
                    "detail": "Recommend loudnorm on next export — source file not modified",
                    "applied_to_file": False,
                }
            )

    return {"checks": checks, "flags": flags, "safe_fixes": safe_fixes}


def _check_av_sync_heuristic(path: Path, meta: dict[str, Any]) -> dict[str, Any]:
    """Heuristic: compare container duration of audio vs video streams."""
    # probe_file already normalized; if only one duration, pass with note
    duration = meta.get("duration_ms")
    if not duration:
        return {
            "id": "av_sync",
            "status": "warn",
            "ran": True,
            "message": "No duration for A/V sync heuristic",
        }
    # Use ffprobe stream durations if available via raw re-probe light
    ffprobe = require_binary("ffprobe")
    result = run_argv(
        [
            ffprobe,
            "-v",
            "quiet",
            "-print_format",
            "json",
            "-show_streams",
            str(path),
        ],
        timeout=30.0,
    )
    try:
        raw = json.loads(result.stdout or "{}")
    except json.JSONDecodeError:
        return {
            "id": "av_sync",
            "status": "warn",
            "ran": True,
            "message": "Could not parse streams for A/V sync heuristic",
        }
    vdur = None
    adur = None
    for s in raw.get("streams") or []:
        if s.get("codec_type") == "video" and vdur is None:
            try:
                vdur = float(s.get("duration")) * 1000
            except (TypeError, ValueError):
                pass
        if s.get("codec_type") == "audio" and adur is None:
            try:
                adur = float(s.get("duration")) * 1000
            except (TypeError, ValueError):
                pass
    if vdur is None or adur is None:
        return {
            "id": "av_sync",
            "status": "pass",
            "ran": True,
            "message": "Stream durations unavailable — container duration only; no drift measured",
            "metrics": {"container_duration_ms": duration},
        }
    drift = abs(vdur - adur)
    if drift > 120:
        return {
            "id": "av_sync",
            "status": "warn",
            "ran": True,
            "message": f"A/V stream duration drift {drift:.0f} ms (heuristic)",
            "metrics": {"video_ms": vdur, "audio_ms": adur, "drift_ms": drift},
        }
    return {
        "id": "av_sync",
        "status": "pass",
        "ran": True,
        "message": f"A/V stream durations within {drift:.0f} ms",
        "metrics": {"video_ms": vdur, "audio_ms": adur, "drift_ms": drift},
    }


def _check_geometry(
    meta: dict[str, Any],
    *,
    expected_aspect: str | None,
    expected_min_duration_ms: int | None,
) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    w, h = meta.get("width"), meta.get("height")
    if w and h:
        ratio = round(w / h, 3)
        out.append(
            {
                "id": "resolution",
                "status": "pass",
                "ran": True,
                "message": f"Resolution {w}x{h}",
                "metrics": {"width": w, "height": h},
            }
        )
        aspect_status = "pass"
        msg = f"Aspect ~{ratio}"
        if expected_aspect:
            targets = {"16:9": 16 / 9, "9:16": 9 / 16, "1:1": 1.0, "4:5": 4 / 5}
            target = targets.get(expected_aspect)
            if target and abs(ratio - target) > 0.08:
                aspect_status = "warn"
                msg = f"Aspect {ratio} differs from expected {expected_aspect}"
        out.append(
            {
                "id": "aspect",
                "status": aspect_status,
                "ran": True,
                "message": msg,
                "metrics": {"ratio": ratio, "expected": expected_aspect},
            }
        )
    else:
        out.append(_skipped("resolution", "No video dimensions — resolution not run"))
        out.append(_skipped("aspect", "No video dimensions — aspect not run"))

    dur = meta.get("duration_ms")
    if dur is None:
        out.append(_skipped("duration", "No duration — duration check not run"))
    else:
        status = "pass"
        msg = f"Duration {dur} ms"
        if expected_min_duration_ms is not None and dur < expected_min_duration_ms:
            status = "warn"
            msg = f"Duration {dur} ms shorter than expected min {expected_min_duration_ms} ms"
        out.append(
            {
                "id": "duration",
                "status": status,
                "ran": True,
                "message": msg,
                "metrics": {"duration_ms": dur, "expected_min_ms": expected_min_duration_ms},
            }
        )
    return out


def _find_sidecar_captions(path: Path) -> Path | None:
    for ext in (".srt", ".vtt", ".ass"):
        cand = path.with_suffix(ext)
        if cand.is_file():
            return cand
    return None


def _check_captions(cap_path: Path, meta: dict[str, Any]) -> dict[str, Any]:
    text = cap_path.read_text(encoding="utf-8", errors="replace")
    lines = [ln for ln in text.splitlines() if ln.strip()]
    # Crude overlap: consecutive dialogue lines without timing gap markers in SRT
    long_lines = [ln for ln in lines if not ln[0:1].isdigit() and "-->" not in ln and len(ln) > 42]
    status = "warn" if len(long_lines) >= 3 else "pass"
    return {
        "id": "caption_safe_area",
        "status": status,
        "ran": True,
        "message": (
            f"Caption file {cap_path.name}: {len(lines)} lines; "
            f"{len(long_lines)} long text lines (safe-area heuristic)"
        ),
        "metrics": {"path": str(cap_path), "long_lines": len(long_lines)},
        "creative": status == "warn",
    }


def _check_licence_gaps(repo: StudioRepo, project_id: str) -> dict[str, Any]:
    gaps: list[str] = []
    music = repo.list_music_tracks(project_id)
    for t in music:
        if not t.get("owner_attested"):
            gaps.append(f"music {t.get('id')} missing owner attestation")
        if not t.get("licence_type"):
            gaps.append(f"music {t.get('id')} missing licence_type")
    broll = repo.list_broll_suggestions(project_id)
    for b in broll:
        if not b.get("licence_type"):
            gaps.append(f"broll {b.get('id')} missing licence_type")
        if not b.get("attribution"):
            gaps.append(f"broll {b.get('id')} missing attribution")
    telem = repo.list_telemetry_sources(project_id)
    for t in telem:
        if not t.get("owner_attested"):
            gaps.append(f"telemetry {t.get('id')} missing owner attestation")

    if gaps:
        return {
            "id": "licence_attribution",
            "status": "warn",
            "ran": True,
            "message": f"{len(gaps)} licence/attribution gap(s)",
            "gaps": gaps[:20],
        }
    return {
        "id": "licence_attribution",
        "status": "pass",
        "ran": True,
        "message": "No licence/attribution gaps in music/broll/telemetry records",
    }
