# Windows packaging

## What ships in-repo

| Artifact | Purpose |
|----------|---------|
| `apps/desktop/electron-builder.yml` | Base NSIS + AppImage/dmg targets, icons, extraResources (excludes `.venv`) |
| `apps/desktop/electron-builder.windows.yml` | Windows CI config pointing at `packaging/staging/api` **including** `.venv` |
| `apps/desktop/build/icon.ico` / `icon.png` | Installer + app icons |
| `apps/desktop/build/installer.nsh` | NSIS post-install notes |
| `packaging/ffmpeg-notes/` | Drop-in folder for `ffmpeg.exe` / `ffprobe.exe` (not vendored) |
| `scripts/package-windows.sh` | Linux helper — **exits BLOCKER** unless `AVSP_FORCE_WINE_WIN_BUILD=1` succeeds |
| `scripts/package-windows.ps1` | Native Windows packaging entrypoint (uses `.windows.yml`; no regex YAML rewrite) |
| `scripts/windows/prepare-api-bundle.ps1` | Creates/stages Windows Python **venv** for `extraResources` |
| `scripts/windows/prepare-ffmpeg.ps1` | Copies FFmpeg into packaging folder when `AVSP_FFMPEG_SRC` is set |
| `.github/workflows/windows-installer.yml` | `windows-latest` CI that builds + uploads the NSIS artifact |
| `docs/LICENSE-PLACEHOLDER.txt` | Installer license stub |

## Python backend packaging strategy

**Chosen approach: bundled venv site-packages + relocatable `python-runtime`** (implemented).

1. On Windows (local or CI), `prepare-api-bundle.ps1` creates `apps/api/.venv`, stages API sources + `.venv` under `packaging/staging/api`, then copies `sys.base_prefix` into `packaging/staging/api/python-runtime` (stdlib/DLLs). It verifies `PYTHONHOME=python-runtime` + `PYTHONPATH=api;.venv\Lib\site-packages` can `import fastapi, uvicorn`.
2. `package-windows.ps1` selects `electron-builder.windows.yml` (checked-in) which points `extraResources` at that staging tree (including `.venv` **and** `python-runtime`). It does **not** rewrite YAML with regex — that previously caused `bad indentation of a sequence entry` in CI. Packaging **fails** if `python-runtime\python.exe` is missing.
3. Packaged Electron prefers `resources/api/python-runtime/python.exe` with `PYTHONHOME` / `PYTHONPATH` (not the CI-path `pyvenv.cfg` home). It sets `AVSP_PACKAGED=1`, `AVSP_DATA_DIR` under `userData`, and `AVSP_FFMPEG_DIR` when `resources/ffmpeg` exists. First-launch waits up to 60s for `/health` and shows a recovery dialog if the API never comes up.

**Why not venv alone?** A venv built on `windows-latest` embeds `home = C:\hostedtoolcache\...` in `pyvenv.cfg`. That path does not exist on user PCs, so `Scripts\python.exe -m uvicorn` dies immediately → UI `Failed to fetch` on New Project.

### app-builder.exe ENOENT (Windows CI)

electron-builder’s “installing production dependencies” step can run `npm install --production` in a way that **prunes workspace `devDependencies`**, deleting `node_modules/app-builder-bin/win/x64/app-builder.exe` before spawn.

Mitigations in-repo:

- Root `dependencies` pin `electron-builder` + `app-builder-bin` (survive production prune)
- `apps/desktop/.npmrc` sets `workspaces=false` for child npm installs
- `npmRebuild: false` in electron-builder configs
- `package-windows.ps1` verifies/restores `app-builder.exe` before packaging
- Windows CI job skips npm cache and verifies the binary after `npm install`

**Not chosen yet: PyInstaller / frozen exe** — Whisper / OpenCV / MediaPipe freezes are fragile and larger than a venv copy. Documented as a future option only; do not claim a frozen API binary exists.

## Honest status on Linux cloud agents

This environment does **not** produce a Windows `.exe` by default (wine/cross skipped unless forced).

**BLOCKER for a verified Windows installer on this host:** no Windows runner / self-hosted worker connected.

**Path to a real artifact:** GitHub Actions `Windows installer` workflow on `windows-latest` (or a Windows 10/11 machine).

## How to download the CI installer

1. Open https://github.com/saurabhchoudry91/AI-Video-Editor/actions/workflows/windows-installer.yml
2. Open the latest successful run on the packaging branch / `main`
3. Download the **`windows-nsis-installer`** artifact (contains `AI Video Studio Pro-Setup-*.exe` when the job succeeded)
4. **Signing:** unsigned unless repository secrets `CSC_LINK` / `CSC_KEY_PASSWORD` (or equivalent) were configured — never assume SmartScreen-trusted

## Build on Windows

```powershell
# From repo root
.\scripts\package-windows.ps1
```

Optional FFmpeg staging:

```powershell
$env:AVSP_FFMPEG_SRC = "C:\path\to\ffmpeg\bin"
.\scripts\windows\prepare-ffmpeg.ps1
.\scripts\package-windows.ps1
```

## Build attempt on Linux

```bash
./scripts/package-windows.sh
# exits 2 with BLOCKER unless AVSP_FORCE_WINE_WIN_BUILD=1 and electron-builder succeeds
```

## First-launch diagnostics

After install / during smoke tests:

```text
GET http://127.0.0.1:8787/health
GET http://127.0.0.1:8787/connectivity
GET http://127.0.0.1:8787/diagnostics/first-launch
```

Or Settings → **First-launch diagnostics** / **Connectivity** in the desktop UI.

Checks: API health, ffmpeg/ffprobe, disk free space, GPU detect, required Python imports, writable data paths, **internet reachability** (warn-only when offline — create project / local edit stay available).

### Install → API up → optional online

1. Install NSIS → launch app (Electron spawns `python-runtime` + waits for `/health` up to 60s).
2. Top bar shows **API v…** (local) and **Online/Offline** (internet probe).
3. Offline: full local workflow. Online: optional cloud provider stubs may show `online_ready` only with key + consent; strategy generation still falls back to rule-based unless a future release enables real cloud calls.

## Local Windows test checklist

Use this when a CI `.exe` (or local NSIS build) is available — **not** claimed from Linux agents:

1. **Install** — run NSIS setup; choose install dir; shortcuts created
2. **Startup** — app window opens; Settings shows API online; first-launch status not `fail`
3. **Import** — add a short MP4; asset appears in library
4. **Auto Edit** — run Auto Edit on the project; decision list non-empty
5. **Preview** — open timeline / preview path without crash
6. **Export** — MP4 lands under exports / userData; file plays

## Remaining limitations

- Code signing / SmartScreen reputation requires a purchased cert + CI secrets
- FFmpeg is not redistributed in git — must be staged at build time or present on PATH
- Bundled venv is large; first CI artifact may be hundreds of MB
- Remotion Node render and live cloud providers remain optional / stubbed
- Linux wine cross-builds are unsupported by default (unreliable)
