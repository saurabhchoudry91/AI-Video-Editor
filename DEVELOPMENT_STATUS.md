# DEVELOPMENT_STATUS — AI Video Studio Pro

**Phase:** 7 — Motorsport / Automotive (complete on branch)  
**Branch:** `phase-7-motorsport`  
**Updated:** 2026-12-01 (Asia/Calcutta)  
**Host:** Linux cloud VM (not Windows)

## Environment

| Item | Result |
|------|--------|
| Sibling editorial worktree | Left intact |
| MediaPipe / OpenCV | Vehicle motion via OpenCV; MediaPipe remains available for subject tracking from Phase 6 |

## Completed — Phases 1–6 (preserved)

- Shell through timeline/B-roll/graphics/director unchanged in behavior

## Completed — Phase 7

- [x] Motorsport / automotive mode + presets (`motorsport_highlight`, `motorsport_cinematic`, `automotive_cinematic`)
- [x] Camera tags: action / helmet / onboard / trackside / phone / DSLR / drone
- [x] High-energy highlight selection + OpenCV vehicle motion heuristic
- [x] Wind-noise reduction preference; preserve engine/exhaust over music
- [x] Frame-rate-aware slow-mo / speed ramps; Phase 5 beat-sync reuse when music present
- [x] Multicam sync heuristics (audio waveform / clap / timecode) + switch EDL
- [x] Telemetry overlays from user CSV/JSON only (lap/speed/RPM/map) — never fabricated
- [x] Configurable vehicle info + race title graphics when user provides facts
- [x] UI: Motorsport + Multicam pages; honest missing-telemetry labels
- [x] Schema v7: motorsport_sessions, telemetry_sources, multicam_groups, camera_angles

## Pending (Phase 8+)

- Windows packaging / installer
- Remotion Node render enablement
- Live cloud provider strategy prompts
- Realtime compositor

## Known issues / limitations

- Multicam sync is heuristic — verify before final cut
- Vehicle detection is motion-based, not make/model recognition
- Telemetry overlays are planning metadata (not a full GPU HUD compositor yet)

## Tests

```bash
./scripts/test.sh
```

Latest: **API 43 passed**, **desktop Vitest 3 passed**.

## Blockers

1. Optional apt `python3.12-venv` — workaround `uv`
2. Optional apt `libEGL` for MediaPipe GLES — OpenCV fallback works
3. Windows host for packaging
4. GitHub remote may be unset

## Next (Phase 8)

Windows packaging and release polish.
