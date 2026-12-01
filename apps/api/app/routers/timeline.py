"""Phase 6 timeline / reference style / B-roll / tracking APIs."""

from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.deps import get_repo
from app.services import broll, reference_style, timeline, tracking

router = APIRouter(tags=["timeline"])


class CreateTimelineBody(BaseModel):
    name: str = "Main Timeline"


class TimelineOpBody(BaseModel):
    op: Literal["place", "move", "trim", "set_transition", "remove", "set_playhead"]
    payload: dict[str, Any] = Field(default_factory=dict)


class SyncEdlBody(BaseModel):
    edl: dict[str, Any]


class ReferenceAnalyzeBody(BaseModel):
    asset_id: str
    name: str | None = None
    owner_attested: bool = False


class BrollBody(BaseModel):
    primary_asset_id: str | None = None
    keywords: list[str] | None = None
    licence_type: str = "project_owned"
    attribution: str | None = None


class TrackBody(BaseModel):
    asset_id: str
    max_frames: int = 24


@router.post("/projects/{project_id}/timelines")
def create_timeline(project_id: str, body: CreateTimelineBody) -> dict:
    try:
        row = timeline.create_timeline(get_repo(), project_id=project_id, name=body.name)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return timeline.get_timeline_view(row)


@router.get("/projects/{project_id}/timelines")
def list_timelines(project_id: str) -> dict:
    rows = get_repo().list_timelines(project_id)
    return {
        "timelines": [
            {"id": r["id"], "name": r["name"], "updated_at": r["updated_at"]}
            for r in rows
        ]
    }


@router.get("/timelines/{timeline_id}")
def get_timeline(timeline_id: str) -> dict:
    row = get_repo().get_timeline(timeline_id)
    if not row:
        raise HTTPException(status_code=404, detail="Timeline not found")
    return timeline.get_timeline_view(row)


@router.post("/timelines/{timeline_id}/op")
def timeline_op(timeline_id: str, body: TimelineOpBody) -> dict:
    try:
        return timeline.apply_op(
            get_repo(), timeline_id, op=body.op, payload=body.payload
        )
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/timelines/{timeline_id}/undo")
def timeline_undo(timeline_id: str) -> dict:
    try:
        return timeline.undo(get_repo(), timeline_id)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/timelines/{timeline_id}/redo")
def timeline_redo(timeline_id: str) -> dict:
    try:
        return timeline.redo(get_repo(), timeline_id)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/timelines/{timeline_id}/sync-edl")
def timeline_sync_edl(timeline_id: str, body: SyncEdlBody) -> dict:
    try:
        return timeline.sync_from_edl(get_repo(), timeline_id, body.edl)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/projects/{project_id}/reference/analyze")
def analyze_reference(project_id: str, body: ReferenceAnalyzeBody) -> dict:
    try:
        return reference_style.analyze_reference(
            get_repo(),
            project_id=project_id,
            asset_id=body.asset_id,
            name=body.name,
            owner_attested=body.owner_attested,
        )
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/projects/{project_id}/reference/profiles")
def list_profiles(project_id: str) -> dict:
    rows = get_repo().list_style_profiles(project_id)
    out = []
    for r in rows:
        item = dict(r)
        try:
            item["profile"] = __import__("json").loads(r.get("profile_json") or "{}")
        except Exception:  # noqa: BLE001
            item["profile"] = {}
        out.append(item)
    return {"profiles": out, "ethics": "Profiles never copy logos or music"}


@router.post("/projects/{project_id}/broll/recommend")
def recommend_broll(project_id: str, body: BrollBody) -> dict:
    try:
        return broll.recommend_broll(
            get_repo(),
            project_id=project_id,
            primary_asset_id=body.primary_asset_id,
            keywords=body.keywords,
            licence_type=body.licence_type,
            attribution=body.attribution,
        )
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/projects/{project_id}/broll")
def list_broll(project_id: str) -> dict:
    return {
        "suggestions": get_repo().list_broll_suggestions(project_id),
        "stock_downloads": False,
    }


@router.get("/tracking/capabilities")
def tracking_caps() -> dict:
    return tracking.capabilities()


@router.post("/projects/{project_id}/tracking/run")
def run_tracking(project_id: str, body: TrackBody) -> dict:
    try:
        return tracking.track_subject(
            get_repo(),
            project_id=project_id,
            asset_id=body.asset_id,
            max_frames=body.max_frames,
        )
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/projects/{project_id}/tracking")
def list_tracking(project_id: str) -> dict:
    return {"runs": get_repo().list_tracking_runs(project_id)}
