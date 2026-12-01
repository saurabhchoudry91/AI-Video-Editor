# DEVELOPMENT_STATUS — AI Video Studio Pro

**Phase:** 1 — Foundation  
**Branch:** `phase-1-foundation`  
**Updated:** 2026-12-01 (Asia/Calcutta)  
**Host:** Linux cloud VM (not Windows)

## Environment inspection

| Item | Result |
|------|--------|
| OS | Linux 6.12 (KVM), x86_64 |
| CPU | 4 × Intel Xeon (logical) |
| RAM | ~15 GiB total |
| Disk | ~254 GB, ~246 GB free on `/` |
| Node | v22.23.4 / npm 10.9.9 |
| Python | 3.12.3 |
| FFmpeg | 6.1.1 (`/usr/bin/ffmpeg`) |
| FFprobe | present (`/usr/bin/ffprobe`) |
| GPU | No NVIDIA driver/`nvidia-smi`; PCI display device may appear via `lspci` |
| `python3-venv` / ensurepip | **Missing on image** — worked around with user-local `uv` |

## Completed

- [x] Monorepo scaffold: `apps/desktop`, `apps/api`, `scripts/`, `docs/`
- [x] FastAPI localhost-only server with `GET /health` and `GET /hardware`
- [x] SQLite schema v1 bootstrap (`projects`, `assets`, `jobs`, `schema_meta`)
- [x] Electron + Vite + React + TypeScript desktop shell
- [x] Dark professional editor-inspired theme (original; not a proprietary clone)
- [x] All 22 product pages with real routing; stubs show “Not implemented yet”
- [x] Electron main spawns local API with safe argv subprocess
- [x] Launch scripts: `bootstrap`, `dev-api`, `dev-desktop`, `test` (+ Windows `dev-api.ps1`)
- [x] README + `docs/architecture.md` + this status doc
- [x] Automated tests: API health/hardware/db + desktop page registry smoke

## In progress

- None for Phase 1 acceptance (implementation complete on this branch).

## Pending (later phases)

- Media import, proxies, scene detect, transcription, MP4 export (Phase 2)
- Auto Edit / captions / audio / colour (Phase 3)
- AI Director + EDL (Phase 4)
- Motion graphics / Remotion (Phase 5+)
- Windows installer / code signing (Phase 8)

## Known issues / limitations

- Cloud host is **Linux**, not Windows — full Electron GUI smoke may require a display; headless Vitest covers routing registry.
- No dedicated GPU acceleration available on this VM.
- Debian `python3-venv` not installed; bootstrap depends on `uv` (user-local) unless apt is approved.
- GitHub remote may still be unset until the empty repo is created/pushed.

## Dependencies (pinned)

**API (`apps/api/requirements.txt`):** fastapi 0.115.6, uvicorn 0.34.0, pydantic 2.10.4, psutil 6.1.1, httpx 0.28.1, pytest 8.3.4  

**Desktop (`apps/desktop/package.json`):** electron 33.2.1, react 18.3.1, react-router-dom 6.28.1, vite 6.0.5, typescript 5.7.2, vitest 2.1.8

## Tests

```bash
./scripts/test.sh
# or: npm run test:api && npm run test:desktop
```

Expect: API pytest green; Vitest asserts 22 unique routes.

## Decisions

1. FastAPI on `127.0.0.1:8787` as the control plane (never `0.0.0.0` in Phase 1).
2. Electron starts the API child process; `scripts/dev-api.sh` remains available for API-only work.
3. Stub pages are honest — no fake working controls.
4. Use `uv` for app-local venvs when system `ensurepip` is absent (no silent apt).

## Blockers

1. **Optional apt:** `python3.12-venv` would allow bootstrap without `uv`. **Do not install without approval.** Current workaround: Astral `uv` in `~/.local/bin`.
2. **Windows packaging / GUI validation** needs a Windows machine or self-hosted Windows worker (not connected).
3. **GitHub remote** for `saurabhchoudry91/ai-video-studio-pro` — push when remote exists.

## Next steps (Phase 2)

1. Media import API + file picker IPC  
2. FFprobe metadata ingestion into `assets`  
3. Proxy generation job queue  
4. Scene detection stub → real PySceneDetect path  
5. Minimal transcription hook (faster-whisper optional)  
6. First working MP4 export via FFmpeg argv helpers  
