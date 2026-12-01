"""Project CRUD."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.deps import get_repo

router = APIRouter(prefix="/projects", tags=["projects"])


class CreateProjectBody(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    root_path: str | None = None


@router.get("")
def list_projects() -> dict:
    return {"projects": get_repo().list_projects()}


@router.post("")
def create_project(body: CreateProjectBody) -> dict:
    project = get_repo().create_project(body.name.strip(), body.root_path)
    return {"project": project}


@router.get("/{project_id}")
def get_project(project_id: str) -> dict:
    project = get_repo().get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return {"project": project}
