# AI Video Studio Pro

Offline-first desktop video studio (Electron + React/TypeScript + FastAPI + SQLite + FFmpeg).

**Status:** Phases 1–8 on `main`, plus e2e audit hardening (#3) and Motorsport/Automotive preset polish (#2). **Windows distribution** (NSIS config, bundled-venv packaging, first-launch diagnostics, Actions `windows-latest` workflow) ships on the packaging branch. A signed Windows `.exe` is **not** claimed from Linux agents — download the CI artifact after a green run (unsigned unless CSC secrets). See `docs/packaging-windows.md`.

> Product target is Windows 10/11. Developed on Linux cloud agents today.

## Quick start

```bash
./scripts/bootstrap.sh   # npm + apps/api/.venv
./scripts/dev-api.sh     # http://127.0.0.1:8787
./scripts/dev-desktop.sh # Vite + Electron (also spawns API)
./scripts/test.sh
SAMPLE_DIR=./tmp/e2e-samples ./scripts/e2e-media-smoke.sh  # real render smoke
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

## Deliverables (Phases 1–8)

| Area | Status |
|------|--------|
| Electron shell + 22-page navigation | Done (Projects + Preview wired) |
| Media import / proxy / scenes / export | Done (+ Preview file streams) |
| Auto Edit + captions + colour + loudness | Done |
| AI Director EDL + chat undo/redo + presets | Done |
| Motion graphics (ASS) + music/SFX/beat-sync | Done (Remotion pending) |
| Timeline + reference + B-roll + tracking | Done |
| Motorsport mode + multicam + user telemetry | Done |
| QA engine + publish text drafts | Done |
| Cache diagnostics / safe cleanup | Done |
| Windows NSIS electron-builder config + scripts + icons | Done |
| First-launch diagnostics (`/diagnostics/first-launch`) | Done |
| GitHub Actions windows-latest installer workflow | Done |
| Windows installer binary (CI artifact) | Build via Actions — **not produced on Linux agents** |
| Signed Windows installer | **BLOCKER: CSC cert / secrets** |

## Layout

- `apps/desktop` — Electron + React UI (+ `electron-builder.yml`)
- `apps/api` — FastAPI local control plane
- `apps/motion-graphics` — Remotion composition scaffold (render pending)
- `docs/user-guide.md` — end-user workflow
- `docs/troubleshooting.md` — common failures
- `docs/packaging-windows.md` — installer honesty / CI download / BLOCKER
- `docs/architecture.md` — system design
- `DEVELOPMENT_STATUS.md` — completed / pending / blockers
- `scripts/package-windows.ps1` / `scripts/package-windows.sh` — packaging entrypoints
- `scripts/windows/prepare-api-bundle.ps1` — Windows API venv staging
- `.github/workflows/windows-installer.yml` — NSIS CI artifact
- `packaging/ffmpeg-notes/` — FFmpeg drop-in notes (binaries not in git)
- `data/` — SQLite DB, proxies, exports (gitignored)

## Requirements (dev machine)

| Tool | Notes |
|------|--------|
| Node.js ≥ 20 | Present in cloud image |
| Python 3.12 | App-local venv via `uv` or `python3-venv` |
| FFmpeg / FFprobe | Required for metadata, proxy, export, QA |

**BLOCKER (if bootstrap fails):** Debian/Ubuntu images without `ensurepip` need either user-local [uv](https://github.com/astral-sh/uv) **or** an approved `apt install python3.12-venv`. Do not install system packages without approval.

**BLOCKER (Windows installer):** build and optionally sign on Windows 10/11 or CI — Linux agents ship config only unless wine/cross-build actually succeeds.

## License

Proprietary — all rights reserved unless otherwise stated by the owner.
