# Windows packaging

## What ships in-repo

| Artifact | Purpose |
|----------|---------|
| `apps/desktop/electron-builder.yml` | NSIS (Windows) + AppImage/dmg targets |
| `scripts/package-windows.sh` | Linux/CI helper — builds only if wine/cross tools work; otherwise exits with BLOCKER |
| `scripts/package-windows.ps1` | Native Windows packaging entrypoint |
| `docs/LICENSE-PLACEHOLDER.txt` | Installer license stub |

## Honest status on Linux cloud agents

This environment does **not** produce a signed Windows `.exe` by default.

**BLOCKER for a signed Windows installer:** a Windows 10/11 build machine (or CI runner) with:

1. Node 20+
2. `npm install` at repo root
3. Optional code-signing certificate
4. Python venv for the bundled API (or ship API separately)

## Build on Windows

```powershell
# From repo root
.\scripts\package-windows.ps1
```

This runs `npm run build --workspace=apps/desktop` then `electron-builder --win nsis`.

## Build attempt on Linux

```bash
./scripts/package-windows.sh
```

If Wine / electron-builder Windows target is unavailable, the script exits non-zero and prints the BLOCKER — it will **not** claim success.
