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

**Interactive (Phase 1+2):** Home, New Project, Import, Media Library, Analysis (partial), Transcription, Export, Settings.

**Still stubbed:** remaining product pages show “Not implemented yet”.

## Security defaults

- API binds `127.0.0.1` only.
- Electron: `contextIsolation`, no `nodeIntegration`, sandboxed renderer.
- No paid API keys required; offline path is the default.

## Schema (v2)

Phase 1 tables retained. Added: asset metadata columns, `job_logs`, `scenes`, `transcripts`, `exports`, job payload/result/cancel fields. Migrations in `apps/api/app/db/schema.py`.

## Platform notes

- **Target product:** Windows 10/11 x64.
- **Current host:** Linux cloud VM — Windows installer deferred to Phase 8.
- Heavy Python deps (OpenCV / Faster-Whisper) install into `apps/api/.venv` only.

## Auto Edit layer (Phase 3)

1. **Silence detect** → candidate cuts  
2. **Speech protection** from transcript segments (never remove important speech; flag uncertain)  
3. **EDL** stored in `edit_decisions`  
4. **Render** applies colour presets, post-concat loudnorm (−14 LUFS / −1 dBTP), fades, optional music ducking + captions  

## Next (Phase 4)

AI Director, EDL presets, natural-language edit chat.
