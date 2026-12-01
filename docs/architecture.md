# Architecture — AI Video Studio Pro (Phase 3)

## Goals

Local-first desktop studio: Electron shell + React UI + FastAPI control plane + SQLite project DB + FFmpeg media tooling. Cloud AI is optional and consent-gated in later phases.

## Process topology

```
┌─────────────────────────────────────────────┐
│ Electron main                               │
│  - BrowserWindow (React renderer)           │
│  - Spawns local API (uvicorn, 127.0.0.1)     │
│  - Preload bridge + open-file IPC           │
└─────────────────┬───────────────────────────┘
                  │ HTTP localhost:8787
┌─────────────────▼───────────────────────────┐
│ FastAPI (apps/api)                          │
│  /health /hardware                          │
│  /projects /import /assets /jobs /export    │
│  Background JobRunner (proxy/scene/tx/export)│
│  SQLite schema v2 + FFmpeg/FFprobe argv     │
└─────────────────────────────────────────────┘
```

## Repository layout

| Path | Role |
|------|------|
| `apps/desktop` | Electron + Vite + React + TypeScript UI |
| `apps/api` | FastAPI service, SQLite, media pipeline |
| `scripts/` | bootstrap / dev / test launchers |
| `docs/` | Architecture and design notes |
| `data/` | Runtime SQLite DB, proxies, exports (gitignored) |

## Media pipeline (Phase 2)

1. **Import** — validate extensions; register absolute paths; never modify originals.
2. **FFprobe** — resolution, fps, duration, codecs, colour, rotation, camera tags → `assets`.
3. **Proxy** — background job; scale ≤720p when source ≥1080p; progress + cancel stub.
4. **Scenes** — PySceneDetect ContentDetector; FFmpeg `select=scene` fallback.
5. **Transcription** — Faster-Whisper when importable; else `/transcription/status` reports Not available.
6. **Export** — FFmpeg libx264/aac MP4 (single, trim, or concat); validate with FFprobe + decode.

All media subprocesses use explicit argv arrays (`shell=False`).

## UI navigation (22 pages)

Routes in `apps/desktop/src/renderer/lib/pages.ts`.

**Interactive (Phases 1–8):** all 22 product routes are wired shell pages (Projects list, Preview player, Auto Edit, AI Director, Timeline, Motorsport, QA, etc.). Partial depth is labeled in-page with honest “Not implemented yet” notes (e.g. caption cue editor, Remotion Node render, live cloud strategy, multi-track mixer UI).

**Media streams:** `GET /assets/{id}/file`, `GET /exports/{id}/file`, `GET /motion/renders/{id}/file` for HTML5 Preview.

## Security defaults

- API binds `127.0.0.1` only.
- Electron: `contextIsolation`, no `nodeIntegration`, sandboxed renderer.
- No paid API keys required; offline path is the default.
- File streams only serve paths recorded in SQLite for that asset/export/render.

## Schema (v8)

Phase 1–8 tables via migrations in `apps/api/app/db/schema.py` (through `qa_reports`, `publish_packages`).

## Platform notes

- **Target product:** Windows 10/11 x64.
- **Current host:** Linux cloud VM — signed Windows `.exe` remains a Windows/CI blocker (`docs/packaging-windows.md`).
- Heavy Python deps (OpenCV / Faster-Whisper) install into `apps/api/.venv` only.

## Auto Edit layer (Phase 3)

1. **Silence detect** → candidate cuts  
2. **Speech protection** from transcript segments (never remove important speech; flag uncertain)  
3. **EDL** stored in `edit_decisions`  
4. **Render** applies colour presets, post-concat loudnorm (−14 LUFS / −1 dBTP), fades, optional music ducking + captions  

## Next (Phase 4)

AI Director, EDL presets, natural-language edit chat.
