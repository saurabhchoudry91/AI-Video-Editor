"""Low-res proxy generation via FFmpeg."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable

import app.config as config
from app.db.repository import StudioRepo
from app.services.subprocess_util import require_binary, run_argv


ProgressCb = Callable[[float, str], None]
CancelCb = Callable[[], bool]


def needs_proxy(asset: dict[str, Any]) -> bool:
    if asset.get("kind") != "video":
        return False
    height = asset.get("height") or 0
    return height >= config.PROXY_MIN_SOURCE_HEIGHT


def proxy_output_path(asset_id: str) -> Path:
    config.PROXIES_DIR.mkdir(parents=True, exist_ok=True)
    return config.PROXIES_DIR / f"{asset_id}_proxy.mp4"


def generate_proxy(
    repo: StudioRepo,
    *,
    asset_id: str,
    on_progress: ProgressCb | None = None,
    should_cancel: CancelCb | None = None,
) -> dict[str, Any]:
    asset = repo.get_asset(asset_id)
    if not asset:
        raise ValueError(f"Asset not found: {asset_id}")
    if asset["kind"] != "video":
        raise ValueError("Proxy generation only applies to video assets")

    if should_cancel and should_cancel():
        repo.update_asset(asset_id, proxy_status="cancelled")
        return {"status": "cancelled"}

    if not needs_proxy(asset):
        repo.update_asset(asset_id, proxy_status="skipped")
        if on_progress:
            on_progress(1.0, "Source below proxy threshold; skipped")
        return {"status": "skipped", "reason": "below_threshold"}

    src = Path(asset["path"])
    out = proxy_output_path(asset_id)
    ffmpeg = require_binary("ffmpeg")

    repo.update_asset(asset_id, proxy_status="running")
    if on_progress:
        on_progress(0.05, "Starting proxy encode")

    # Scale so height <= PROXY_MAX_HEIGHT, even dimensions, faststart for scrubbing.
    scale = f"scale=-2:{config.PROXY_MAX_HEIGHT}"
    result = run_argv(
        [
            ffmpeg,
            "-y",
            "-i",
            str(src),
            "-vf",
            scale,
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "28",
            "-c:a",
            "aac",
            "-b:a",
            "128k",
            "-movflags",
            "+faststart",
            str(out),
        ],
        timeout=600.0,
    )

    if should_cancel and should_cancel():
        if out.exists():
            out.unlink(missing_ok=True)
        repo.update_asset(asset_id, proxy_status="cancelled")
        return {"status": "cancelled"}

    if result.code != 0 or not out.exists():
        repo.update_asset(asset_id, proxy_status="failed")
        raise RuntimeError(f"Proxy encode failed: {result.stderr or result.stdout}")

    repo.update_asset(
        asset_id,
        proxy_path=str(out),
        proxy_status="ready",
    )
    if on_progress:
        on_progress(1.0, f"Proxy ready: {out.name}")
    return {"status": "ready", "proxy_path": str(out)}
