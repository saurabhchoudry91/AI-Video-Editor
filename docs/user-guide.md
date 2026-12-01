# AI Video Studio Pro — User Guide

Offline-first desktop video studio: Electron UI + local FastAPI + SQLite + FFmpeg.

## Start

```bash
./scripts/bootstrap.sh
./scripts/dev-api.sh      # http://127.0.0.1:8787
./scripts/dev-desktop.sh  # Vite + Electron
```

Windows API helper: `scripts/dev-api.ps1`.

## Typical workflows

1. **Import & analyze** — New Project → Import → Media Library (proxy/scenes/transcribe).
2. **Edit** — Auto Edit or AI Director → Timeline refine → Captions / Color / Audio.
3. **Graphics & music** — Motion Graphics preview; import **user-owned** music with licence attestation; SFX/transitions.
4. **Reference / B-roll** — Reference style profiles; B-roll from project footage only.
5. **Motorsport** — Tag cameras, import telemetry (never invented), plan highlights, multicam sync.
6. **Deliver** — Export → **QA Review** → Publication drafts (manual upload only).

## Licence rules (important)

- Music, reference footage, and telemetry require owner attestation.
- Public downloads are never assumed free.
- Publication credits list known attribution gaps.

## QA Review

QA checks decode, black/freeze samples, audio presence/clipping/loudness, A/V duration drift, resolution/aspect/duration, captions when a sidecar exists, and licence gaps. Skipped checks are labeled. Creative issues are flagged, not auto-fixed.

## Publication assistant

Writes `title.txt`, `description.txt`, `hashtags.txt`, `chapters.txt`, etc. next to the export. **Never auto-publishes.**

## Packaging (Windows)

See `docs/packaging-windows.md`. Building a signed installer requires a Windows host or CI — not claimed from Linux agents without a successful cross-build.
