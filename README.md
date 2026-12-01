# AI Video Studio Pro

Offline-first desktop video studio (Electron + React/TypeScript + FastAPI + SQLite + FFmpeg).

**Phase 1 status:** foundation shell — desktop app, 22 routed pages, local API `/health` + `/hardware`, SQLite schema bootstrap, automated tests.

> Product target is Windows 10/11. This repository is developed on Linux cloud agents today; Windows packaging is Phase 8.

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
```

## Layout

- `apps/desktop` — Electron + React UI
- `apps/api` — FastAPI local control plane
- `docs/architecture.md` — system design
- `DEVELOPMENT_STATUS.md` — completed / pending / blockers

## Requirements (dev machine)

| Tool | Notes |
|------|--------|
| Node.js ≥ 20 | Present in cloud image |
| Python 3.12 | App-local venv via `uv` or `python3-venv` |
| FFmpeg / FFprobe | Used by `/hardware` and later media phases |

**BLOCKER (if bootstrap fails):** Debian/Ubuntu images without `ensurepip` need either user-local [uv](https://github.com/astral-sh/uv) **or** an approved `apt install python3.12-venv`. Do not install system packages without approval.

## License

Proprietary — all rights reserved unless otherwise stated by the owner.
