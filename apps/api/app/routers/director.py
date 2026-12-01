"""Phase 4 AI Director / presets / providers / chat endpoints."""

from __future__ import annotations

import json

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.deps import get_job_runner, get_repo
from app.db.repository import new_id, utc_now
from app.services.edl_schema import validate_edl_or_errors
from app.services.presets import PresetDefinition, builtin_as_dicts, get_builtin
from app.services.providers import OFFLINE_LIMITS, list_providers, save_provider_flags
from app.services import chat_editor
from app.services import director as director_svc

router = APIRouter(tags=["director"])


class DirectorBody(BaseModel):
    asset_id: str
    preset_id: str = "talking_head"
    platform: str | None = None
    style_notes: str | None = None
    provider: str = "rule_based"
    consent_external: bool = False
    sync: bool = True


class SavePresetBody(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    definition: dict
    project_id: str | None = None


class ProviderFlagsBody(BaseModel):
    enabled: bool = False
    consent_external: bool = False


class ChatStartBody(BaseModel):
    project_id: str
    plan_id: str | None = None
    edl: dict | None = None


class ChatMessageBody(BaseModel):
    message: str = Field(min_length=1, max_length=2000)


class ValidateEdlBody(BaseModel):
    edl: dict


@router.get("/director/offline-limits")
def offline_limits() -> dict:
    return {"limits": OFFLINE_LIMITS}


@router.get("/providers")
def providers() -> dict:
    return {"providers": list_providers(), "offline_limits": OFFLINE_LIMITS}


@router.post("/providers/{provider}/flags")
def set_provider_flags(provider: str, body: ProviderFlagsBody) -> dict:
    if provider not in {"rule_based", "ollama", "openai", "anthropic"}:
        raise HTTPException(status_code=404, detail="Unknown provider")
    if provider in {"openai", "anthropic"} and body.enabled and not body.consent_external:
        raise HTTPException(
            status_code=400,
            detail="Cloud providers require consent_external=true before enable",
        )
    flags = save_provider_flags(
        get_repo(),
        provider,
        enabled=body.enabled,
        consent=body.consent_external,
    )
    return {"provider": provider, "flags": flags}


@router.get("/presets")
def list_all_presets(project_id: str | None = None) -> dict:
    repo = get_repo()
    custom = repo.list_presets(project_id)
    return {
        "builtin": builtin_as_dicts(),
        "custom": [
            {
                "id": c["id"],
                "name": c["name"],
                "builtin": bool(c["builtin"]),
                "definition": json.loads(c["definition_json"]),
            }
            for c in custom
            if not c["builtin"]
        ],
    }


@router.post("/presets")
def save_preset(body: SavePresetBody) -> dict:
    try:
        definition = PresetDefinition.model_validate(
            {**body.definition, "id": body.definition.get("id") or new_id("pst_"), "name": body.name}
        )
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    now = utc_now()
    record = get_repo().insert_preset(
        {
            "id": definition.id,
            "name": body.name,
            "builtin": 0,
            "project_id": body.project_id,
            "definition_json": definition.model_dump_json(),
            "created_at": now,
            "updated_at": now,
        }
    )
    return {"preset": record}


@router.get("/presets/{preset_id}")
def get_preset(preset_id: str) -> dict:
    builtin = get_builtin(preset_id)
    if builtin:
        return {"preset": builtin.model_dump(), "source": "builtin"}
    row = get_repo().get_preset(preset_id)
    if not row:
        raise HTTPException(status_code=404, detail="Preset not found")
    return {
        "preset": json.loads(row["definition_json"]),
        "source": "custom",
        "record": row,
    }


@router.post("/edl/validate")
def validate_edl_endpoint(body: ValidateEdlBody) -> dict:
    edl, errors = validate_edl_or_errors(body.edl)
    if errors:
        return {"ok": False, "errors": errors}
    return {"ok": True, "edl": edl.model_dump()}


@router.post("/projects/{project_id}/director/plan")
def create_plan(project_id: str, body: DirectorBody) -> dict:
    repo = get_repo()
    if not repo.get_project(project_id):
        raise HTTPException(status_code=404, detail="Project not found")
    if body.sync:
        try:
            return director_svc.build_director_plan(
                repo,
                project_id=project_id,
                asset_id=body.asset_id,
                preset_id=body.preset_id,
                platform=body.platform,
                style_notes=body.style_notes,
                provider_name=body.provider,
                consent_external=body.consent_external,
            )
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    job = repo.create_job(
        job_type="director_plan",
        project_id=project_id,
        asset_id=body.asset_id,
        payload=body.model_dump(),
        message="Queued director plan",
    )
    get_job_runner().enqueue(job["id"])
    return {"job": job}


@router.get("/projects/{project_id}/director/plans")
def list_plans(project_id: str) -> dict:
    repo = get_repo()
    if not repo.get_project(project_id):
        raise HTTPException(status_code=404, detail="Project not found")
    return {"plans": repo.list_director_plans(project_id)}


@router.get("/director/plans/{plan_id}")
def get_plan(plan_id: str) -> dict:
    plan = get_repo().get_director_plan(plan_id)
    if not plan:
        raise HTTPException(status_code=404, detail="Not found")
    return {"plan": plan, "edl": json.loads(plan["edl_json"])}


@router.post("/director/plans/{plan_id}/materialize")
def materialize_plan(plan_id: str) -> dict:
    try:
        return director_svc.materialize_plan_to_edit_decision(get_repo(), plan_id)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/chat/sessions")
def start_chat(body: ChatStartBody) -> dict:
    try:
        session = chat_editor.create_chat_session(
            get_repo(),
            project_id=body.project_id,
            plan_id=body.plan_id,
            edl=body.edl,
        )
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"session": session}


@router.get("/chat/sessions/{session_id}")
def get_chat(session_id: str) -> dict:
    repo = get_repo()
    session = repo.get_chat_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Not found")
    return {
        "session": session,
        "edl": json.loads(session["edl_json"]),
        "messages": repo.list_chat_messages(session_id),
    }


@router.post("/chat/sessions/{session_id}/message")
def chat_message(session_id: str, body: ChatMessageBody) -> dict:
    try:
        return chat_editor.chat_apply(
            get_repo(), session_id=session_id, message=body.message
        )
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/chat/sessions/{session_id}/undo")
def chat_undo(session_id: str) -> dict:
    try:
        return chat_editor.chat_undo(get_repo(), session_id)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/chat/sessions/{session_id}/redo")
def chat_redo(session_id: str) -> dict:
    try:
        return chat_editor.chat_redo(get_repo(), session_id)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=str(exc)) from exc
