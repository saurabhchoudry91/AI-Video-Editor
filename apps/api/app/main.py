"""FastAPI entrypoint — binds localhost only."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import __version__
from app.config import DB_PATH, HOST, PORT
from app.db import SCHEMA_VERSION, bootstrap_db
from app.routers import health


@asynccontextmanager
async def lifespan(_app: FastAPI):
    version = bootstrap_db(DB_PATH)
    _app.state.schema_version = version
    _app.state.db_path = str(DB_PATH)
    yield


app = FastAPI(
    title="AI Video Studio Pro API",
    version=__version__,
    lifespan=lifespan,
)

# Desktop renderer (Vite/Electron) talks to localhost API during development.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5173",
        "http://localhost:5173",
        "http://127.0.0.1:5174",
        "http://localhost:5174",
        "file://",
    ],
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)

app.include_router(health.router)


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

    # Explicit host default is loopback — never 0.0.0.0 in Phase 1.
    uvicorn.run(
        "app.main:app",
        host=HOST,
        port=PORT,
        reload=False,
    )


if __name__ == "__main__":
    run()
