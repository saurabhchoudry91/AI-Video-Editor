"""Phase 5 music / SFX / motion graphics / transitions / beat-sync APIs."""

from __future__ import annotations

import mimetypes
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app.deps import get_repo
from app.services import beat_detect, motion_graphics, music_library, sfx_library, transitions

router = APIRouter(tags=["graphics"])


class MusicImportBody(BaseModel):
    path: str
    licence_type: str
    licence_notes: str | None = None
    owner_attested: bool = False
    title: str | None = None
    artist: str | None = None
    mood: str | None = None
    project_id: str | None = None


class BeatSyncBody(BaseModel):
    cut_times_ms: list[int] = Field(min_length=1)
    music_track_id: str | None = None
    beats: list[dict[str, Any]] | None = None
    max_snap_ms: int = 120
    montage: bool = False
    transition_kind: str = "cut"
    intensity: str = "subtle"


class SfxPlanBody(BaseModel):
    transition_times_ms: list[int] = Field(default_factory=list)
    intensity: str = "subtle"


class MotionPreviewBody(BaseModel):
    title: str | None = None
    lower_third: str | None = None
    end_card: str | None = None
    style: str = "social"
    duration_s: float = 5.0


class TransitionQuery(BaseModel):
    kind: str = "fade"
    intensity: str = "subtle"


@router.get("/music/status")
def music_status() -> dict:
    return music_library.music_status()


@router.post("/music/import")
def import_music(body: MusicImportBody) -> dict:
    try:
        track = music_library.import_music_track(
            get_repo(),
            path=body.path,
            licence_type=body.licence_type,
            licence_notes=body.licence_notes,
            owner_attested=body.owner_attested,
            title=body.title,
            artist=body.artist,
            mood=body.mood,
            project_id=body.project_id,
        )
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"track": track}


@router.get("/music/tracks")
def list_music(project_id: str | None = None) -> dict:
    return {"tracks": get_repo().list_music_tracks(project_id)}


@router.get("/music/recommend")
def recommend_music(
    project_id: str | None = None,
    preset_id: str | None = None,
    mood: str | None = None,
) -> dict:
    return {
        "tracks": music_library.recommend_tracks(
            get_repo(), project_id=project_id, preset_id=preset_id, mood=mood
        )
    }


@router.post("/music/beat-sync")
def beat_sync(body: BeatSyncBody) -> dict:
    repo = get_repo()
    beats = body.beats
    if body.music_track_id:
        track = repo.get_music_track(body.music_track_id)
        if not track:
            raise HTTPException(status_code=404, detail="Music track not found")
        import json

        beats = json.loads(track.get("beat_map_json") or "[]")
    if beats is None:
        raise HTTPException(status_code=400, detail="beats or music_track_id required")
    snapped = beat_detect.snap_cuts_to_beats(
        body.cut_times_ms, beats, max_snap_ms=body.max_snap_ms
    )
    tx = transitions.beat_synced_transitions(
        [s["time_ms"] for s in snapped],
        kind=body.transition_kind,  # type: ignore[arg-type]
        intensity=body.intensity,  # type: ignore[arg-type]
        montage=body.montage,
    )
    return {"snapped_cuts": snapped, "transitions": tx}


@router.get("/sfx")
def list_sfx() -> dict:
    repo = get_repo()
    assets = sfx_library.ensure_bundled_sfx(repo)
    return {"assets": assets, "licence_note": "Procedural MIT-style whoosh/impact only"}


@router.post("/projects/{project_id}/sfx/plan")
def plan_sfx(project_id: str, body: SfxPlanBody) -> dict:
    repo = get_repo()
    if not repo.get_project(project_id):
        raise HTTPException(status_code=404, detail="Project not found")
    placements = sfx_library.plan_sparse_sfx(
        repo,
        project_id=project_id,
        transition_times_ms=body.transition_times_ms,
        intensity=body.intensity,
    )
    return {"placements": placements}


@router.get("/projects/{project_id}/sfx/placements")
def list_placements(project_id: str) -> dict:
    return {"placements": get_repo().list_sfx_placements(project_id)}


@router.get("/transitions/catalog")
def transition_catalog() -> dict:
    return {
        "transitions": transitions.list_transition_catalog(),
        "default_intensity": "subtle",
        "note": "Defaults restrained; aggressive is opt-in",
    }


@router.post("/transitions/describe")
def describe_transition(body: TransitionQuery) -> dict:
    try:
        return {
            "transition": transitions.advanced_transition(
                body.kind, intensity=body.intensity  # type: ignore[arg-type]
            )
        }
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/motion/templates")
def motion_templates() -> dict:
    repo = get_repo()
    templates = motion_graphics.seed_motion_templates(repo)
    return {"templates": templates, "remotion": motion_graphics.REMOTION_STATUS}


@router.post("/projects/{project_id}/motion/preview")
def motion_preview(project_id: str, body: MotionPreviewBody) -> dict:
    repo = get_repo()
    if not repo.get_project(project_id):
        raise HTTPException(status_code=404, detail="Project not found")
    try:
        return motion_graphics.render_motion_preview(
            repo,
            project_id=project_id,
            title=body.title,
            lower_third=body.lower_third,
            end_card=body.end_card,
            style=body.style,
            duration_s=body.duration_s,
        )
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/projects/{project_id}/motion/renders")
def list_motion_renders(project_id: str) -> dict:
    return {"renders": get_repo().list_motion_renders(project_id)}


@router.get("/motion/renders/{render_id}/file")
def stream_motion_render(render_id: str) -> FileResponse:
    """Stream a deterministic ASS/ffmpeg motion preview MP4."""
    render = get_repo().get_motion_render(render_id)
    if not render:
        raise HTTPException(status_code=404, detail="Motion render not found")
    path_str = render.get("preview_path") or render.get("output_path")
    if not path_str:
        raise HTTPException(status_code=404, detail="Motion preview path missing")
    path = Path(path_str).expanduser().resolve()
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Motion preview file missing on disk")
    media_type = mimetypes.guess_type(path.name)[0] or "video/mp4"
    return FileResponse(
        path,
        media_type=media_type,
        filename=path.name,
        content_disposition_type="inline",
    )
