"""Job status, logs, cooperative cancel, and re-queue resume."""

from __future__ import annotations

import json

from fastapi import APIRouter, HTTPException

from app.deps import get_job_runner, get_repo

router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.get("")
def list_jobs(project_id: str | None = None) -> dict:
    return {"jobs": get_repo().list_jobs(project_id)}


@router.get("/{job_id}")
def get_job(job_id: str) -> dict:
    job = get_repo().get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    logs = get_repo().list_job_logs(job_id)
    return {"job": job, "logs": logs}


@router.post("/{job_id}/cancel")
def cancel_job(job_id: str) -> dict:
    """Request cooperative cancel — workers poll cancel_requested and exit cleanly."""
    repo = get_repo()
    job = repo.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    if job["status"] in {"completed", "failed", "cancelled"}:
        return {"job": job, "message": "Job already finished"}
    updated = repo.request_cancel(job_id)
    repo.add_job_log(
        job_id,
        "Cancel requested (cooperative — checked by worker)",
        level="warn",
    )
    return {"job": updated, "message": "Cancel requested"}


@router.post("/{job_id}/resume")
def resume_job(job_id: str) -> dict:
    """Re-queue a cancelled/failed job as a new job of the same type (no mid-job resume)."""
    repo = get_repo()
    job = repo.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    if job["status"] not in {"cancelled", "failed"}:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot resume job in status {job['status']}",
        )
    new_job = repo.create_job(
        job_type=job["type"],
        project_id=job.get("project_id"),
        asset_id=job.get("asset_id"),
        payload=json.loads(job.get("payload_json") or "{}"),
        message=f"Resumed from {job_id}",
    )
    get_job_runner().enqueue(new_job["id"])
    repo.add_job_log(new_job["id"], f"Resumed from {job_id}")
    return {"job": new_job, "message": "Re-queued as new job"}
