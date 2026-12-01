# DEVELOPMENT_STATUS — AI Video Studio Pro

**Phase:** 2 — Media pipeline (complete on branch)  
**Branch:** `phase-2-media-pipeline`  
**Updated:** 2026-12-01 (Asia/Calcutta)  
**Host:** Linux cloud VM (not Windows)

## Environment inspection

| Item | Result |
|------|--------|
| OS | Linux 6.12 (KVM), x86_64 |
| CPU | 4 × Intel Xeon (logical) |
| RAM | ~15 GiB total |
| Disk | ~254 GB free on `/` |
| Node | v22.23.4 / npm 10.9.9 |
| Python | 3.12.3 + app-local `.venv` via `uv` |
| FFmpeg / FFprobe | 6.1.1 present |
| GPU | None (`nvidia-smi` absent) |
| PySceneDetect | Installed in project venv (`scenedetect[opencv]==0.6.5.2`) |
| Faster-Whisper | Installed in project venv (`faster-whisper==1.1.1` + `requests`) |

## Completed — Phase 1 (preserved)

- [x] Electron + React + TS desktop shell, 22 routed pages
- [x] FastAPI localhost-only `/health` + `/hardware`
- [x] SQLite bootstrap, launch scripts, dark editor theme
- [x] Safe argv subprocess helpers from day one

## Completed — Phase 2

- [x] Media import engine (register paths; no original mutation; format validation)
- [x] FFprobe metadata → SQLite (`duration`, resolution, fps, codecs, colour, rotation, camera tags)
- [x] Low-res proxy jobs (progress + cancel/resume stubs; skip below 1080p threshold)
- [x] Scene detection (PySceneDetect primary, FFmpeg fallback)
- [x] Transcription hook (Faster-Whisper available in this venv; `/transcription/status`)
- [x] Working MP4 export (single/concat/trim) with FFprobe decode validation
- [x] Job table + `job_logs`; schema v2 (`scenes`, `transcripts`, `exports`, asset metadata cols)
- [x] UI wired: New Project, Import, Media Library, Analysis (partial), Transcription, Export
- [x] Electron open-file dialog IPC for import
- [x] Tests: import/metadata/proxy/scenes/export (+ Phase 1 health/db)

## In progress

- None for Phase 2 acceptance on this branch.

## Pending (Phase 3+)

- Auto Edit basics, captions, transitions, audio mix, colour correction
- Richer analysis dashboards / transcript editor UI
- Windows installer (Phase 8)

## Known issues / limitations

- Linux cloud host — Electron GUI smoke limited; Vitest covers route registry.
- Proxy/export encode uses CPU `libx264` (no GPU on this VM).
- Transcription uses Whisper `tiny` by default (`AVSP_WHISPER_MODEL`); first run may download model weights into HuggingFace cache.
- Analysis page is a thin pointer to Media Library scene actions (honest partial).
- `python3-venv` still absent system-wide — bootstrap uses `uv` (no apt without approval).

## Dependencies (pinned extras for Phase 2)

See `apps/api/requirements.txt`: fastapi, uvicorn, pydantic, psutil, httpx, pytest, scenedetect[opencv], faster-whisper, requests.

## Tests

```bash
./scripts/test.sh
```

Latest local run: **API 12 passed**, **desktop Vitest 3 passed**, live import→export smoke OK, `/transcription/status` → `available: true`.

## Decisions

1. Extend schema to v2 rather than replace Phase 1 tables.
2. Prefer app-local pip (`uv`) for PySceneDetect / Faster-Whisper; FFmpeg fallback if scene detect import fails.
3. Export supports sync (`sync=true`) for tests and async jobs for UI.
4. UI accepts Electron file picker **or** pasted absolute paths (browser/Vite without Electron).

## Blockers

1. **Optional apt:** `python3.12-venv` — workaround remains user-local `uv`. Do not install without approval.
2. **Windows packaging / GUI validation** — needs Windows host (Phase 8).
3. **GitHub remote** may still be unset for push.

## Next steps (Phase 3)

1. Auto Edit rule engine on top of scenes + transcripts  
2. Captions burn-in / sidecar  
3. Simple transitions + audio ducking  
4. Colour correction presets  
5. Wire Auto Edit page to real jobs (keep unfinished controls labeled)
