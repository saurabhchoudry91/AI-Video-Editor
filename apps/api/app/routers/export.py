"""Export endpoints."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.deps import get_job_runner, get_repo

router = APIRouter(tags=["export"])


class ExportBody(BaseModel):
    asset_ids: list[str] | None = None
    trim_start_ms: int | None = Field(default=None, ge=0)
    trim_end_ms: int | None = Field(default=None, ge=0)
    sync: bool = False


@router.post("/projects/{project_id}/export")
def export_project(project_id: str, body: ExportBody) -> dict:
    repo = get_repo()
    if not repo.get_project(project_id):
        raise HTTPException(status_code=404, detail="Project not found")

    payload = {
        "project_id": project_id,
        "asset_ids": body.asset_ids,
        "trim_start_ms": body.trim_start_ms,
        "trim_end_ms": body.trim_end_ms,
    }

    if body.sync:
        from app.services.export import export_project_mp4

        try:
            result = export_project_mp4(
                repo,
                project_id=project_id,
                asset_ids=body.asset_ids,
                trim_start_ms=body.trim_start_ms,
                trim_end_ms=body.trim_end_ms,
            )
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return result

    job = repo.create_job(
        job_type="export",
        project_id=project_id,
        payload=payload,
        message="Queued export",
    )
    get_job_runner().enqueue(job["id"])
    return {"job": job}


@router.get("/projects/{project_id}/exports")
def list_exports(project_id: str) -> dict:
    repo = get_repo()
    if not repo.get_project(project_id):
        raise HTTPException(status_code=404, detail="Project not found")
    return {"exports": repo.list_exports(project_id)}


@router.get("/exports/{export_id}")
def get_export(export_id: str) -> dict:
    export = get_repo().get_export(export_id)
    if not export:
        raise HTTPException(status_code=404, detail="Export not found")
    return {"export": export}
