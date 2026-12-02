"""Phase 3 Auto Edit / captions / colour / audio endpoints."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.deps import get_job_runner, get_repo
from app.services.colour import list_presets, resolve_grade

router = APIRouter(tags=["edit"])


class AutoEditBody(BaseModel):
    asset_id: str
    transition: str = "cut"
    colour_preset: str = "natural"
    burn_captions: bool = False
    soft_captions: bool = True
    music_asset_id: str | None = None
    export_aspect: str | None = None
    platform: str | None = None
    target_lufs: float = -14.0
    target_tp: float = -1.0
    ducking_db: float = -10.0
    protect_speech: bool = True
    sync: bool = False


class CaptionsBody(BaseModel):
    language: str = Field(default="en", min_length=2, max_length=8)
    write_ass: bool = True


class ColourBody(BaseModel):
    preset: str = "natural"
    brightness: float | None = None
    contrast: float | None = None
    saturation: float | None = None
    temperature: float | None = None


class PatchDecisionBody(BaseModel):
    transition: str | None = None
    colour_preset: str | None = None
    burn_captions: bool | None = None
    soft_captions: bool | None = None
    music_asset_id: str | None = None
    ducking_db: float | None = None
    target_lufs: float | None = None
    target_tp: float | None = None
    export_aspect: str | None = None
    platform: str | None = None


@router.get("/colour/presets")
def colour_presets() -> dict:
    return {"presets": list_presets()}


@router.post("/colour/preview")
def colour_preview(body: ColourBody) -> dict:
    return {"grade": resolve_grade(
        body.preset,
        brightness=body.brightness,
        contrast=body.contrast,
        saturation=body.saturation,
        temperature=body.temperature,
    )}


@router.get("/audio/targets")
def audio_targets() -> dict:
    return {
        "social_preset": {
            "target_lufs": -14.0,
            "target_true_peak_dbtp": -1.0,
            "lra": 11,
        },
        "ducking": {
            "available": True,
            "note": "Provide a user/licensed music asset_id on the edit decision.",
        },
        "fades": {"available": True, "default_seconds": 0.25},
    }


@router.post("/projects/{project_id}/auto-edit")
def run_auto_edit(project_id: str, body: AutoEditBody) -> dict:
    repo = get_repo()
    if not repo.get_project(project_id):
        raise HTTPException(status_code=404, detail="Project not found")
    if not repo.get_asset(body.asset_id):
        raise HTTPException(status_code=404, detail="Asset not found")

    if body.sync:
        from app.services.auto_edit import create_auto_edit

        try:
            result = create_auto_edit(
                repo,
                project_id=project_id,
                asset_id=body.asset_id,
                transition=body.transition,
                colour_preset=body.colour_preset,
                burn_captions=body.burn_captions,
                soft_captions=body.soft_captions,
                music_asset_id=body.music_asset_id,
                export_aspect=body.export_aspect,
                platform=body.platform,
                target_lufs=body.target_lufs,
                target_tp=body.target_tp,
                ducking_db=body.ducking_db,
                protect_speech=body.protect_speech,
            )
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return result

    job = repo.create_job(
        job_type="auto_edit",
        project_id=project_id,
        asset_id=body.asset_id,
        payload=body.model_dump(),
        message="Queued auto edit",
    )
    get_job_runner().enqueue(job["id"])
    return {"job": job}


@router.get("/projects/{project_id}/edit-decisions")
def list_decisions(project_id: str) -> dict:
    repo = get_repo()
    if not repo.get_project(project_id):
        raise HTTPException(status_code=404, detail="Project not found")
    return {"decisions": repo.list_edit_decisions(project_id)}


@router.get("/edit-decisions/{decision_id}")
def get_decision(decision_id: str) -> dict:
    decision = get_repo().get_edit_decision(decision_id)
    if not decision:
        raise HTTPException(status_code=404, detail="Not found")
    return {"decision": decision}


@router.patch("/edit-decisions/{decision_id}")
def patch_decision(decision_id: str, body: PatchDecisionBody) -> dict:
    import json

    from app.services.formats import resolve_export_aspect

    repo = get_repo()
    decision = repo.get_edit_decision(decision_id)
    if not decision:
        raise HTTPException(status_code=404, detail="Not found")
    payload = body.model_dump()
    aspect_in = payload.pop("export_aspect", None)
    platform_in = payload.pop("platform", None)
    fields = {k: v for k, v in payload.items() if v is not None}
    if "burn_captions" in fields:
        fields["burn_captions"] = 1 if fields["burn_captions"] else 0
    if "soft_captions" in fields:
        fields["soft_captions"] = 1 if fields["soft_captions"] else 0
    if aspect_in is not None or platform_in is not None:
        edl = json.loads(decision.get("edl_json") or "{}")
        if platform_in is not None:
            edl["platform"] = platform_in
        resolved = resolve_export_aspect(
            export_aspect=aspect_in if aspect_in is not None else edl.get("export_aspect"),
            platform=platform_in if platform_in is not None else edl.get("platform"),
            fallback=None,
        )
        edl["export_aspect"] = resolved
        fields["edl_json"] = json.dumps(edl)
    updated = repo.update_edit_decision(decision_id, **fields)
    return {"decision": updated}


@router.post("/edit-decisions/{decision_id}/render")
def render_decision(decision_id: str, sync: bool = True) -> dict:
    repo = get_repo()
    decision = repo.get_edit_decision(decision_id)
    if not decision:
        raise HTTPException(status_code=404, detail="Not found")
    if sync:
        from app.services.render import render_edit_decision

        try:
            return render_edit_decision(repo, decision_id=decision_id)
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    job = repo.create_job(
        job_type="render_edit",
        project_id=decision["project_id"],
        asset_id=decision["asset_id"],
        payload={"decision_id": decision_id},
        message="Queued render",
    )
    get_job_runner().enqueue(job["id"])
    return {"job": job}


@router.post("/assets/{asset_id}/captions")
def build_captions(asset_id: str, body: CaptionsBody) -> dict:
    repo = get_repo()
    if not repo.get_asset(asset_id):
        raise HTTPException(status_code=404, detail="Asset not found")
    from app.services.captions import INDIC_FONT_NOTES, build_captions_for_asset

    if body.language not in {"en", "hi", "te"}:
        raise HTTPException(
            status_code=400,
            detail="Supported languages: en (ready), hi/te (font path noted)",
        )
    try:
        result = build_captions_for_asset(
            repo,
            asset_id=asset_id,
            language=body.language,
            write_ass=body.write_ass,
        )
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if body.language in {"hi", "te"}:
        result["font_note"] = INDIC_FONT_NOTES[body.language]
    return result


@router.get("/assets/{asset_id}/captions")
def list_captions(asset_id: str) -> dict:
    repo = get_repo()
    if not repo.get_asset(asset_id):
        raise HTTPException(status_code=404, detail="Asset not found")
    return {"captions": repo.list_caption_tracks(asset_id)}
