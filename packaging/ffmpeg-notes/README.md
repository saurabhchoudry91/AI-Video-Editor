# Bundled FFmpeg notes (Windows)

This folder is copied into the Electron `resources/ffmpeg` directory by
`electron-builder` (`extraResources`).

## What is NOT shipped in git

FFmpeg binaries are **not** vendored in this repository (licence + size). The
installer build must place Windows binaries here (or into the staging folder
used by `scripts/windows/prepare-ffmpeg.ps1`) before packaging:

| File | Required |
|------|----------|
| `ffmpeg.exe` | Yes |
| `ffprobe.exe` | Yes |

## Runtime resolution order

1. `AVSP_FFMPEG_PATH` / `AVSP_FFPROBE_PATH` (explicit)
2. `AVSP_FFMPEG_DIR` (Electron sets this to `resources/ffmpeg` when present)
3. System `PATH`

## Obtaining binaries

Use an official or reputable static Windows build that matches your legal /
licence requirements, then copy `ffmpeg.exe` and `ffprobe.exe` into this
directory (or the CI staging path) **before** `electron-builder --win nsis`.

## Verify after install

```text
GET http://127.0.0.1:8787/diagnostics/first-launch
GET http://127.0.0.1:8787/connectivity
```

Check `checks.ffmpeg` and `checks.ffprobe` are `"pass"`. Connectivity is
warn-only when offline — create project / local edit never require internet.
The desktop top bar shows **API** + **Online/Offline** after the connectivity
build (main includes PR #8).

## Rebuild marker

Touched to force a Windows NSIS Actions rebuild after #8 (Online/Offline) so
the published `windows-nsis-installer` artifact includes that UI. See
`.github/workflows/windows-installer.yml`.
