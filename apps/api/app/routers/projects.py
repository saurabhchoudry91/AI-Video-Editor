"""Project CRUD."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.deps import get_repo

router = APIRouter(prefix="/projects", tags=["projects"])


class CreateProjectBody(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    root_path: str | None = None


class UpdateProjectBody(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    status: str | None = Field(default=None, min_length=1, max_length=40)
    root_path: str | None = None


@router.get("")
def list_projects() -> dict:
    repo = get_repo()
    projects = repo.list_projects()
    enriched = []
    for project in projects:
        assets = repo.list_assets(project["id"])
        exports = repo.list_exports(project["id"])
        enriched.append(
            {
                **project,
                "asset_count": len(assets),
                "video_count": sum(1 for a in assets if a.get("kind") == "video"),
                "export_count": len(exports),
            }
        )
    return {"projects": enriched}


@router.post("")
def create_project(body: CreateProjectBody) -> dict:
    project = get_repo().create_project(body.name.strip(), body.root_path)
    return {"project": project}


@router.get("/{project_id}")
def get_project(project_id: str) -> dict:
    repo = get_repo()
    project = repo.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    assets = repo.list_assets(project_id)
    exports = repo.list_exports(project_id)
    return {
        "project": {
            **project,
            "asset_count": len(assets),
            "video_count": sum(1 for a in assets if a.get("kind") == "video"),
            "export_count": len(exports),
        }
    }


@router.patch("/{project_id}")
def update_project(project_id: str, body: UpdateProjectBody) -> dict:
    repo = get_repo()
    if not repo.get_project(project_id):
        raise HTTPException(status_code=404, detail="Project not found")
    project = repo.update_project(
        project_id,
        name=body.name.strip() if body.name is not None else None,
        status=body.status,
        root_path=body.root_path,
    )
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return {"project": project}
