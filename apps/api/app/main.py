"""FastAPI entrypoint — binds localhost only."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import __version__
import app.config as config
from app.db import SCHEMA_VERSION, bootstrap_db
from app.deps import current_db_path
from app.routers import (
    deliver,
    director,
    edit,
    export,
    graphics,
    health,
    jobs,
    media,
    motorsport,
    projects,
    timeline,
)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    config.PROXIES_DIR.mkdir(parents=True, exist_ok=True)
    config.EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
    db_path = current_db_path()
    version = bootstrap_db(db_path)
    _app.state.schema_version = version
    _app.state.db_path = str(db_path)
    yield


app = FastAPI(
    title="AI Video Studio Pro API",
    version=__version__,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5173",
        "http://localhost:5173",
        "http://127.0.0.1:5174",
        "http://localhost:5174",
        # Packaged Electron / sandboxed file origins often send Origin: null
        # (not "file://"). Without this, POST preflights fail with Failed to fetch.
        "null",
        "file://",
    ],
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(projects.router)
app.include_router(media.router)
app.include_router(jobs.router)
app.include_router(export.router)
app.include_router(edit.router)
app.include_router(director.router)
app.include_router(graphics.router)
app.include_router(timeline.router)
app.include_router(motorsport.router)
app.include_router(deliver.router)


@app.get("/")
def root() -> dict:
    return {
        "name": "AI Video Studio Pro API",
        "version": __version__,
        "schema_version": SCHEMA_VERSION,
        "docs": "/docs",
    }


def run() -> None:
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host=config.HOST,
        port=config.PORT,
        reload=False,
    )


if __name__ == "__main__":
    run()
