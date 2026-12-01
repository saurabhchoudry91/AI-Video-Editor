# AI Video Studio Pro

Offline-first desktop video studio (Electron + React/TypeScript + FastAPI + SQLite + FFmpeg).

**Phase 5 status:** Graphics & Music — ASS/ffmpeg motion previews, user-owned music library (licence attestation), beat sync, procedural SFX, advanced transitions. Remotion scaffold pending. Phases 1–4 preserved.

> Product target is Windows 10/11. Developed on Linux cloud agents today; Windows packaging is Phase 8.

## Quick start

```bash
./scripts/bootstrap.sh   # npm + apps/api/.venv
./scripts/dev-api.sh     # http://127.0.0.1:8787
./scripts/dev-desktop.sh # Vite + Electron (also spawns API)
./scripts/test.sh
```

Windows API helper: `scripts/dev-api.ps1`.

### Manual API smoke

```bash
curl -s http://127.0.0.1:8787/health
curl -s http://127.0.0.1:8787/hardware
curl -s http://127.0.0.1:8787/transcription/status

# Create project → import → export (paths must exist on this machine)
curl -s -X POST http://127.0.0.1:8787/projects \
  -H 'Content-Type: application/json' -d '{"name":"Demo"}'
curl -s -X POST http://127.0.0.1:8787/projects/<PROJECT_ID>/import \
  -H 'Content-Type: application/json' -d '{"paths":["/abs/path/clip.mp4"]}'
curl -s -X POST http://127.0.0.1:8787/projects/<PROJECT_ID>/export \
  -H 'Content-Type: application/json' -d '{"sync":true}'
```

## Layout

- `apps/desktop` — Electron + React UI
- `apps/api` — FastAPI local control plane
- `apps/motion-graphics` — Remotion composition scaffold (render pending)
- `docs/architecture.md` — system design
- `DEVELOPMENT_STATUS.md` — completed / pending / blockers
- `data/` — SQLite DB, proxies, exports (gitignored)

## Requirements (dev machine)

| Tool | Notes |
|------|--------|
| Node.js ≥ 20 | Present in cloud image |
| Python 3.12 | App-local venv via `uv` or `python3-venv` |
| FFmpeg / FFprobe | Required for metadata, proxy, export |

**BLOCKER (if bootstrap fails):** Debian/Ubuntu images without `ensurepip` need either user-local [uv](https://github.com/astral-sh/uv) **or** an approved `apt install python3.12-venv`. Do not install system packages without approval.

## License

Proprietary — all rights reserved unless otherwise stated by the owner.
