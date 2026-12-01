# Architecture — AI Video Studio Pro (Phase 1)

## Goals

Local-first desktop studio: Electron shell + React UI + FastAPI control plane + SQLite project DB + FFmpeg media tooling. Cloud AI is optional and consent-gated in later phases.

## Process topology

```
┌─────────────────────────────────────────────┐
│ Electron main                               │
│  - BrowserWindow (React renderer)           │
│  - Spawns local API (uvicorn, 127.0.0.1)     │
│  - Preload bridge (contextIsolation)        │
└─────────────────┬───────────────────────────┘
                  │ HTTP localhost:8787
┌─────────────────▼───────────────────────────┐
│ FastAPI (apps/api)                          │
│  GET /health   GET /hardware                │
│  SQLite bootstrap (schema v1)               │
│  Safe argv-only subprocess helpers          │
└─────────────────────────────────────────────┘
```

## Repository layout

| Path | Role |
|------|------|
| `apps/desktop` | Electron + Vite + React + TypeScript UI |
| `apps/api` | FastAPI service, SQLite, hardware detect |
| `scripts/` | bootstrap / dev / test launchers |
| `docs/` | Architecture and design notes |
| `data/` | Runtime SQLite DB (gitignored) |

## UI navigation (22 pages)

All routes exist in `apps/desktop/src/renderer/lib/pages.ts`. Phase 1 interactive shells: **Home**, **Settings** (hardware panel). Remaining pages render an explicit **Not implemented yet** state — no fake actions.

## Security defaults (Phase 1)

- API binds `127.0.0.1` only (`AVSP_API_HOST` / `AVSP_API_PORT`).
- Electron: `contextIsolation`, no `nodeIntegration`, sandboxed renderer.
- Subprocess calls use argv arrays (`shell=False`); never interpolate user text into a shell string.
- No paid API keys required; offline path is the default.

## Platform notes

- **Target product:** Windows 10/11 x64.
- **Current CI/dev host:** Linux cloud VM — Electron runs for shell validation; Windows installer / code signing is Phase 8.
- Python deps live in `apps/api/.venv` (created via `uv` or `python -m venv`). System-wide apt/brew installs require explicit approval.

## Schema stub (v1)

Tables: `schema_meta`, `projects`, `assets`, `jobs`. Migrations are ordered integers in `apps/api/app/db/schema.py`.

## Next architecture increments (Phase 2+)

Import pipeline → analysis workers → transcription → Auto Edit decisions → render queue with cancel/resume → Remotion motion layer.
