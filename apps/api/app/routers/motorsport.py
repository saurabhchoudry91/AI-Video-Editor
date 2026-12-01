"""Phase 7 motorsport / multicam / telemetry APIs."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.deps import get_repo
from app.services import motorsport, multicam, telemetry
from app.services.presets import CAMERA_TAGS

router = APIRouter(tags=["motorsport"])


class TagCameraBody(BaseModel):
    asset_id: str
    tag: str


class MulticamSyncBody(BaseModel):
    asset_ids: list[str] = Field(min_length=2)
    name: str = "Multicam Group"
    prefer: str | None = None


class TelemetryImportBody(BaseModel):
    path: str
    owner_attested: bool = False
    notes: str | None = None


class OverlayBody(BaseModel):
    telemetry_id: str | None = None
    vehicle_info: dict[str, Any] | None = None
    race_title: str | None = None


class MotorsportPlanBody(BaseModel):
    asset_ids: list[str] = Field(min_length=1)
    preset_id: str = "motorsport_highlight"
    name: str = "Motorsport Session"
    music_track_id: str | None = None
    telemetry_id: str | None = None
    vehicle_info: dict[str, Any] | None = None
    race_title: str | None = None
    enable_slowmo: bool = True
    speed_ramp_overrides: dict[str, Any] | None = None
    enable_vehicle_tracking: bool = True


class SpeedRampConfigBody(BaseModel):
    enabled: bool = True
    high_fps_threshold: float = 48.0
    mid_fps_threshold: float = 30.0
    high_fps_speed: float = 0.4
    mid_fps_speed: float = 0.75
    low_fps_speed: float | None = None
    max_ramps: int = 5


@router.get("/motorsport/status")
def motorsport_status() -> dict:
    return motorsport.mode_status()


@router.post("/motorsport/speed-ramps/configure")
def configure_speed_ramps(body: SpeedRampConfigBody) -> dict:
    cfg = motorsport.configure_speed_ramps(**body.model_dump())
    return {"config": cfg.model_dump(), "frame_rate_aware": True}


@router.get("/motorsport/camera-tags")
def camera_tags() -> dict:
    return {"tags": list(CAMERA_TAGS)}


@router.post("/projects/{project_id}/motorsport/tag-camera")
def tag_camera(project_id: str, body: TagCameraBody) -> dict:
    try:
        angle = motorsport.tag_asset_camera(
            get_repo(), project_id=project_id, asset_id=body.asset_id, tag=body.tag
        )
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"angle": angle}


@router.get("/projects/{project_id}/motorsport/camera-angles")
def list_angles(project_id: str) -> dict:
    return {"angles": get_repo().list_camera_angles(project_id)}


@router.post("/projects/{project_id}/motorsport/plan")
def plan_motorsport(project_id: str, body: MotorsportPlanBody) -> dict:
    try:
        return motorsport.plan_session(
            get_repo(),
            project_id=project_id,
            asset_ids=body.asset_ids,
            preset_id=body.preset_id,
            name=body.name,
            music_track_id=body.music_track_id,
            telemetry_id=body.telemetry_id,
            vehicle_info=body.vehicle_info,
            race_title=body.race_title,
            enable_slowmo=body.enable_slowmo,
            speed_ramp_overrides=body.speed_ramp_overrides,
            enable_vehicle_tracking=body.enable_vehicle_tracking,
        )
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/projects/{project_id}/motorsport/sessions")
def list_sessions(project_id: str) -> dict:
    rows = get_repo().list_motorsport_sessions(project_id)
    out = []
    for r in rows:
        item = dict(r)
        try:
            item["plan"] = __import__("json").loads(r.get("plan_json") or "{}")
        except Exception:  # noqa: BLE001
            item["plan"] = {}
        out.append(item)
    return {"sessions": out}


@router.post("/projects/{project_id}/multicam/sync")
def sync_multicam(project_id: str, body: MulticamSyncBody) -> dict:
    try:
        return multicam.sync_multicam(
            get_repo(),
            project_id=project_id,
            asset_ids=body.asset_ids,
            name=body.name,
            prefer=body.prefer,
        )
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/projects/{project_id}/multicam")
def list_multicam(project_id: str) -> dict:
    return {"groups": get_repo().list_multicam_groups(project_id)}


@router.post("/projects/{project_id}/telemetry/import")
def import_telemetry(project_id: str, body: TelemetryImportBody) -> dict:
    try:
        return telemetry.import_telemetry(
            get_repo(),
            project_id=project_id,
            path=body.path,
            owner_attested=body.owner_attested,
            notes=body.notes,
        )
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/projects/{project_id}/telemetry")
def list_telemetry(project_id: str) -> dict:
    return {
        "sources": get_repo().list_telemetry_sources(project_id),
        "fabricates_numbers": False,
    }


@router.post("/projects/{project_id}/telemetry/overlays")
def telemetry_overlays(project_id: str, body: OverlayBody) -> dict:
    try:
        return telemetry.overlay_plan(
            get_repo(),
            project_id=project_id,
            telemetry_id=body.telemetry_id,
            vehicle_info=body.vehicle_info,
            race_title=body.race_title,
        )
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=str(exc)) from exc
