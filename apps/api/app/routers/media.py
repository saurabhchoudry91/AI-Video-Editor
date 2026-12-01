"""Media import, assets, scenes, transcription."""

from __future__ import annotations

import mimetypes
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app.deps import get_job_runner, get_repo
from app.services import import_media
from app.services.transcription import transcription_status

router = APIRouter(tags=["media"])


def _safe_media_file(path_str: str | None, *, label: str) -> Path:
    if not path_str:
        raise HTTPException(status_code=404, detail=f"{label} file not found")
    path = Path(path_str).expanduser().resolve()
    if not path.is_file():
        raise HTTPException(status_code=404, detail=f"{label} file missing on disk")
    return path


class ImportBody(BaseModel):
    paths: list[str] = Field(min_length=1)


@router.post("/projects/{project_id}/import")
def import_media_paths(project_id: str, body: ImportBody) -> dict:
    repo = get_repo()
    if not repo.get_project(project_id):
        raise HTTPException(status_code=404, detail="Project not found")
    try:
        result = import_media.import_paths(
            repo, project_id=project_id, paths=body.paths
        )
    except import_media.ImportError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return result


@router.get("/projects/{project_id}/assets")
def list_assets(project_id: str) -> dict:
    repo = get_repo()
    if not repo.get_project(project_id):
        raise HTTPException(status_code=404, detail="Project not found")
    return {"assets": repo.list_assets(project_id)}


@router.get("/assets/{asset_id}")
def get_asset(asset_id: str) -> dict:
    asset = get_repo().get_asset(asset_id)
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")
    return {"asset": asset}


@router.get("/assets/{asset_id}/file")
def stream_asset_file(asset_id: str, prefer_proxy: bool = True) -> FileResponse:
    """Stream an imported asset (or its proxy) for HTML5 preview playback."""
    asset = get_repo().get_asset(asset_id)
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")
    path_str = None
    if prefer_proxy and asset.get("proxy_status") == "ready":
        path_str = asset.get("proxy_path")
    path_str = path_str or asset.get("path")
    path = _safe_media_file(path_str, label="Asset")
    media_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    return FileResponse(
        path,
        media_type=media_type,
        filename=asset.get("filename") or path.name,
        content_disposition_type="inline",
    )


@router.post("/assets/{asset_id}/proxy")
def enqueue_proxy(asset_id: str) -> dict:
    repo = get_repo()
    asset = repo.get_asset(asset_id)
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")
    job = repo.create_job(
        job_type="proxy",
        project_id=asset["project_id"],
        asset_id=asset_id,
        message="Queued proxy generation",
    )
    get_job_runner().enqueue(job["id"])
    return {"job": job}


@router.post("/assets/{asset_id}/scenes")
def enqueue_scenes(asset_id: str) -> dict:
    repo = get_repo()
    asset = repo.get_asset(asset_id)
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")
    job = repo.create_job(
        job_type="scene_detect",
        project_id=asset["project_id"],
        asset_id=asset_id,
        message="Queued scene detection",
    )
    get_job_runner().enqueue(job["id"])
    return {"job": job}


@router.get("/assets/{asset_id}/scenes")
def get_scenes(asset_id: str) -> dict:
    repo = get_repo()
    if not repo.get_asset(asset_id):
        raise HTTPException(status_code=404, detail="Asset not found")
    return {"scenes": repo.list_scenes(asset_id)}


@router.get("/transcription/status")
def get_transcription_status() -> dict:
    return transcription_status()


@router.post("/assets/{asset_id}/transcribe")
def enqueue_transcribe(asset_id: str) -> dict:
    status = transcription_status()
    if not status["available"]:
        raise HTTPException(
            status_code=503,
            detail=status["message"] or "Transcription not available",
        )
    repo = get_repo()
    asset = repo.get_asset(asset_id)
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")
    job = repo.create_job(
        job_type="transcribe",
        project_id=asset["project_id"],
        asset_id=asset_id,
        message="Queued transcription",
    )
    get_job_runner().enqueue(job["id"])
    return {"job": job}


@router.get("/assets/{asset_id}/transcript")
def get_transcript(asset_id: str) -> dict:
    repo = get_repo()
    if not repo.get_asset(asset_id):
        raise HTTPException(status_code=404, detail="Asset not found")
    transcript = repo.get_transcript(asset_id)
    if not transcript:
        return {"transcript": None, "message": "No transcript yet"}
    return {"transcript": transcript}
