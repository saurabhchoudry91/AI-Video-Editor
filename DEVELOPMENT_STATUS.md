# DEVELOPMENT_STATUS — AI Video Studio Pro

**Phase:** 6 — Timeline & B-roll (complete on branch)  
**Branch:** `phase-6-timeline-broll`  
**Updated:** 2026-12-01 (Asia/Calcutta)  
**Host:** Linux cloud VM (not Windows)

## Environment

| Item | Result |
|------|--------|
| Sibling editorial worktree | Left intact |
| MediaPipe | Package installable; pose runtime may need libEGL — OpenCV fallback automatic |

## Completed — Phases 1–5 (preserved)

- Shell, media pipeline, Auto Edit, AI Director, graphics/music unchanged in behavior

## Completed — Phase 6

- [x] Multitrack timeline engine (V1/V2/A1/A2): place/move/trim/transitions + SQLite undo/redo
- [x] EDL sync to/from timeline state when clips exist
- [x] Timeline Editor UI with real track board + playhead scrub; honest Linux playback limits
- [x] Reference style profiles (owner-attested): shot duration, rhythm, transitions, palette, captions, aspect, audio balance — never copy logos/music
- [x] B-roll recommend from project footage/stills by transcript keywords; licence/attribution; A-roll fallback; no stock downloads
- [x] Subject tracking: MediaPipe when usable, OpenCV CSRT/KCF/HOG fallback; text-behind / punch-in stubs gated on confidence
- [x] UI: Timeline, Reference (Analysis route), B-Roll pages wired
- [x] Schema v6: timelines, style_profiles, broll_suggestions, tracking_runs

## Pending (Phase 7+)

- Remotion Node render enablement
- Live Ollama/OpenAI strategy prompts
- Realtime compositor / richer preview
- Windows packaging (Phase 8)

## Known issues / limitations

- Timeline preview is HTML5 source scrub, not a GPU multitrack compositor
- MediaPipe PoseLandmarker may fail on headless VMs without libEGL — OpenCV used
- Cloud providers remain consent-gated stubs

## Tests

```bash
./scripts/test.sh
```

Latest: **API 38 passed**, **desktop Vitest 3 passed**.

## Blockers

1. Optional apt `python3.12-venv` — workaround `uv`
2. Optional apt `libEGL` for MediaPipe GPU/GLES on headless — OpenCV fallback works without it
3. Windows host for packaging
4. GitHub remote may be unset

## Next (Phase 7+)

Remotion enablement, deeper preview, provider integration, packaging.
