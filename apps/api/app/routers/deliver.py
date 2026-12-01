"""Phase 8 QA / publish assistant / optimization APIs."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.deps import get_repo
from app.services import optimize, publish_assistant, qa_engine

router = APIRouter(tags=["deliver"])


class QaBody(BaseModel):
    media_path: str | None = None
    export_id: str | None = None
    expected_aspect: str | None = None
    expected_min_duration_ms: int | None = None
    caption_path: str | None = None
    auto_fix: bool = True


class PublishBody(BaseModel):
    export_id: str | None = None
    title_hint: str | None = None
    platform: str = "youtube"
    include_hashtags: bool = True


class CleanupBody(BaseModel):
    dry_run: bool = True
    include_proxies: bool = True
    include_motion_previews: bool = True
    include_tmp: bool = True


@router.post("/projects/{project_id}/qa/run")
def run_qa(project_id: str, body: QaBody) -> dict:
    try:
        return qa_engine.run_qa(
            get_repo(),
            project_id=project_id,
            media_path=body.media_path,
            export_id=body.export_id,
            expected_aspect=body.expected_aspect,
            expected_min_duration_ms=body.expected_min_duration_ms,
            caption_path=body.caption_path,
            auto_fix=body.auto_fix,
        )
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/projects/{project_id}/qa")
def list_qa(project_id: str) -> dict:
    return {"reports": get_repo().list_qa_reports(project_id)}


@router.get("/qa/{report_id}")
def get_qa(report_id: str) -> dict:
    row = get_repo().get_qa_report(report_id)
    if not row:
        raise HTTPException(status_code=404, detail="QA report not found")
    return {"report": row}


@router.post("/projects/{project_id}/publish/prepare")
def prepare_publish(project_id: str, body: PublishBody) -> dict:
    try:
        return publish_assistant.generate_publish_package(
            get_repo(),
            project_id=project_id,
            export_id=body.export_id,
            title_hint=body.title_hint,
            platform=body.platform,
            include_hashtags=body.include_hashtags,
        )
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/projects/{project_id}/publish")
def list_publish(project_id: str) -> dict:
    return {
        "packages": get_repo().list_publish_packages(project_id),
        "auto_publish": False,
        "note": "Publication assistant never uploads to platforms",
    }


@router.get("/optimize/diagnostics")
def optimize_diagnostics() -> dict:
    return optimize.diagnostics()


@router.post("/optimize/cleanup")
def optimize_cleanup(body: CleanupBody) -> dict:
    try:
        return optimize.cleanup_caches(
            dry_run=body.dry_run,
            include_proxies=body.include_proxies,
            include_motion_previews=body.include_motion_previews,
            include_tmp=body.include_tmp,
        )
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=str(exc)) from exc
