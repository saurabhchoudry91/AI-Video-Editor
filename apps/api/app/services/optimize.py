"""Cache cleanup + performance diagnostics — never deletes originals."""

from __future__ import annotations

import os
import shutil
from pathlib import Path
from typing import Any

import app.config as config
from app.services import hardware
from app.services.subprocess_util import run_argv


SAFE_CACHE_DIRNAMES = {"proxies", "motion", "sfx", "tmp", ".avsp_cache"}


def diagnostics() -> dict[str, Any]:
    hw = hardware.detect_hardware()
    encoders = _list_encoders()
    preferred = _prefer_encoder(encoders)
    conc = int(os.environ.get("AVSP_JOB_CONCURRENCY", "2"))
    return {
        "hardware": hw,
        "encoders": encoders,
        "preferred_encoder": preferred,
        "concurrency": {
            "job_workers": conc,
            "env": "AVSP_JOB_CONCURRENCY",
            "note": "Increase cautiously; media encode is usually GPU/IO bound",
        },
        "paths": {
            "data_dir": str(config.DATA_DIR),
            "proxies_dir": str(config.PROXIES_DIR),
            "exports_dir": str(config.EXPORTS_DIR),
        },
        "cleanup_policy": {
            "deletes_originals": False,
            "allowed_targets": sorted(SAFE_CACHE_DIRNAMES),
            "note": "Cleanup only touches proxy/cache/temp under data dirs",
        },
    }


def cleanup_caches(
    *,
    dry_run: bool = True,
    include_proxies: bool = True,
    include_motion_previews: bool = True,
    include_tmp: bool = True,
) -> dict[str, Any]:
    """Remove regenerable caches only — never project originals or exports."""
    targets: list[Path] = []
    if include_proxies:
        targets.append(config.PROXIES_DIR)
    if include_motion_previews:
        targets.append(config.DATA_DIR / "motion")
    if include_tmp:
        targets.append(config.DATA_DIR / "tmp")
        targets.append(config.DATA_DIR / ".avsp_cache")

    planned: list[dict[str, Any]] = []
    freed = 0
    for folder in targets:
        if not folder.exists():
            continue
        # Safety: must be under DATA_DIR or PROXIES_DIR
        try:
            folder.resolve().relative_to(config.DATA_DIR.resolve())
        except ValueError:
            if folder.resolve() != config.PROXIES_DIR.resolve():
                planned.append(
                    {
                        "path": str(folder),
                        "skipped": True,
                        "reason": "Outside data/proxies — refused",
                    }
                )
                continue
        size = _dir_size(folder)
        planned.append(
            {
                "path": str(folder),
                "bytes": size,
                "action": "delete_tree" if not dry_run else "would_delete_tree",
            }
        )
        if not dry_run:
            shutil.rmtree(folder, ignore_errors=True)
            folder.mkdir(parents=True, exist_ok=True)
            freed += size
        else:
            freed += size

    return {
        "dry_run": dry_run,
        "items": planned,
        "bytes_freed_or_reclaimable": freed,
        "deleted_originals": False,
        "deleted_exports": False,
        "note": "Originals and exports are never deleted by this API",
    }


def _dir_size(path: Path) -> int:
    total = 0
    for root, _dirs, files in os.walk(path):
        for name in files:
            try:
                total += (Path(root) / name).stat().st_size
            except OSError:
                pass
    return total


def _list_encoders() -> dict[str, bool]:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return {}
    result = run_argv([ffmpeg, "-hide_banner", "-encoders"], timeout=15.0)
    text = (result.stdout or "") + (result.stderr or "")
    names = [
        "libx264",
        "h264_nvenc",
        "hevc_nvenc",
        "h264_qsv",
        "h264_amf",
        "h264_videotoolbox",
        "aac",
    ]
    return {n: (n in text) for n in names}


def _prefer_encoder(encoders: dict[str, bool]) -> dict[str, Any]:
    order = [
        "h264_nvenc",
        "h264_qsv",
        "h264_amf",
        "h264_videotoolbox",
        "libx264",
    ]
    for name in order:
        if encoders.get(name):
            return {
                "video": name,
                "audio": "aac" if encoders.get("aac") else "unknown",
                "reason": "First available hardware-preferring encoder",
            }
    return {
        "video": "libx264",
        "audio": "aac",
        "reason": "Fallback software encoder",
    }
