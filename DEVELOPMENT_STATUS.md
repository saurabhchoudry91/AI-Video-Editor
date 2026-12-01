# DEVELOPMENT_STATUS — AI Video Studio Pro

**Phase:** 3 — Auto Edit (complete on branch)  
**Branch:** `phase-3-auto-edit`  
**Updated:** 2026-12-01 (Asia/Calcutta)  
**Host:** Linux cloud VM (not Windows)

## Environment inspection

| Item | Result |
|------|--------|
| OS | Linux 6.12 (KVM), x86_64 |
| CPU | 4 × Intel Xeon |
| RAM | ~15 GiB |
| Node / Python | v22 / 3.12.3 (app-local `.venv` via `uv`) |
| FFmpeg | 6.1.1 — loudnorm, silencedetect, eq, colortemperature, fade, subtitles |
| Sibling worktree | `/agent/repos/ai-video-studio-pro-editorial` (untouched) |

## Completed — Phase 1 & 2 (preserved)

- [x] Electron shell, 22 routes, `/health` `/hardware`, media import/metadata/proxy/scenes/transcription/export

## Completed — Phase 3

- [x] Auto Edit: silence/long-pause removal with transcript speech protection; uncertain cuts flagged
- [x] Scene-aware keep segments + jump-cut assembly
- [x] Transitions: cut / fade / crossfade-style edge fades
- [x] Captions from transcripts → SRT; soft sidecar + optional burn-in; EN ready; HI/TE font path noted
- [x] Audio: loudnorm toward −14 LUFS / −1 dBTP; fades; music ducking hook (user/licensed asset only)
- [x] Colour: exposure/contrast/sat/temp + Natural/Cinematic/Cool/Warm (no log conversions)
- [x] Schema v3: `edit_decisions`, `caption_tracks`
- [x] UI wired: Auto Edit, Captions, Colour, Audio, Transitions (unfinished controls labeled)
- [x] Tests including FFmpeg decode of auto-edit output

## In progress

- None for Phase 3 acceptance on this branch.

## Pending (Phase 4+)

- AI Director / NL chat edits / EDL presets
- True multi-input xfade polish, caption timeline editor, mixer UI
- Windows installer (Phase 8)

## Known issues / limitations

- Crossfade uses per-segment edge fades (not full `xfade` graph) — labeled in Transitions UI.
- Hindi/Telugu burn-in needs fonts under `data/fonts/` (noted in API/UI).
- Loudnorm applied post-concat (safer than per-silent-slice).
- Editorial sibling worktree may experiment separately — do not overwrite `cursor/editorial-quality-engine-9c02`.

## Tests

```bash
./scripts/test.sh
```

Latest: **API 17 passed**, **desktop Vitest 3 passed**.

## Blockers

1. Optional apt `python3.12-venv` — workaround: `uv`
2. Windows GUI/installer needs Windows host
3. GitHub remote may be unset

## Next steps (Phase 4)

1. AI Director + EDL JSON presets  
2. Natural-language edit chat on edit decisions  
3. Richer caption editing path  
