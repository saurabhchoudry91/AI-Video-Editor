"""Media import — register paths without modifying originals."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from app.db.repository import StudioRepo, new_id, utc_now
from app.services.ffprobe import probe_file
from app.services.formats import classify_path, is_supported


class ImportError(ValueError):
    pass


def import_paths(
    repo: StudioRepo,
    *,
    project_id: str,
    paths: list[str],
) -> dict[str, Any]:
    project = repo.get_project(project_id)
    if not project:
        raise ImportError(f"Project not found: {project_id}")

    imported: list[dict[str, Any]] = []
    errors: list[dict[str, str]] = []

    for raw in paths:
        path = Path(raw).expanduser().resolve()
        try:
            asset = import_one(repo, project_id=project_id, path=path)
            imported.append(asset)
        except Exception as exc:  # noqa: BLE001 — collect per-file errors
            errors.append({"path": str(path), "error": str(exc)})

    return {"imported": imported, "errors": errors}


def import_one(repo: StudioRepo, *, project_id: str, path: Path) -> dict[str, Any]:
    if not path.exists() or not path.is_file():
        raise ImportError(f"File not found: {path}")
    if not is_supported(path):
        raise ImportError(f"Unsupported media format: {path.suffix}")

    kind = classify_path(path)
    assert kind is not None

    meta: dict[str, Any] = {}
    if kind in {"video", "audio", "image"}:
        try:
            meta = probe_file(path)
        except Exception as exc:  # noqa: BLE001
            # Images without streams / exotic containers still register with basic info
            if kind != "image":
                raise ImportError(f"Metadata probe failed: {exc}") from exc
            meta = {
                "size_bytes": path.stat().st_size,
                "width": None,
                "height": None,
                "duration_ms": None,
            }

    asset_id = new_id("ast_")
    record = {
        "id": asset_id,
        "project_id": project_id,
        "path": str(path),
        "kind": kind,
        "filename": path.name,
        "ext": path.suffix.lower(),
        "size_bytes": meta.get("size_bytes") or path.stat().st_size,
        "duration_ms": meta.get("duration_ms"),
        "width": meta.get("width"),
        "height": meta.get("height"),
        "fps": meta.get("fps"),
        "codec_video": meta.get("codec_video"),
        "codec_audio": meta.get("codec_audio"),
        "audio_channels": meta.get("audio_channels"),
        "sample_rate": meta.get("sample_rate"),
        "color_space": meta.get("color_space"),
        "color_transfer": meta.get("color_transfer"),
        "color_primaries": meta.get("color_primaries"),
        "rotation": meta.get("rotation"),
        "bit_rate": meta.get("bit_rate"),
        "camera_make": meta.get("camera_make"),
        "camera_model": meta.get("camera_model"),
        "metadata_json": json.dumps(
            {k: v for k, v in meta.items() if k != "raw"},
            default=str,
        ),
        "proxy_path": None,
        "proxy_status": "none",
        "created_at": utc_now(),
    }
    return repo.insert_asset(record)
