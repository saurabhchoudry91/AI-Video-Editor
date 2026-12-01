# DEVELOPMENT_STATUS — AI Video Studio Pro

**Phase:** 8 + e2e audit + Motorsport preset polish  
**Branch:** `cursor/motorsport-preset-polish-1c49`  
**Updated:** 2026-12-02 (Asia/Calcutta)  
**Host:** Linux cloud VM (not Windows)

## Environment

| Item | Result |
|------|--------|
| Sibling editorial worktree | Left intact |
| Windows NSIS signed .exe | **Not produced on this Linux host** — config + scripts shipped; **BLOCKER: Windows/CI + signing certs** |

## Completed — Phases 1–8 (preserved)

- Foundation through QA/publish/packaging remain green under full `./scripts/test.sh`
- Phase 7 motorsport / multicam / user telemetry pipelines unchanged in contract

## Completed — E2E audit hardening (merged to main)

- [x] Catalog of stubs / partials / blockers (user-facing audit doc in project store)
- [x] Projects page (list / open / rename) — was full-page stub
- [x] Preview page with HTML5 playback via local API streams — was full-page stub
- [x] `GET /assets/{id}/file`, `/exports/{id}/file`, `/motion/renders/{id}/file`
- [x] `PATCH /projects/{id}` + enriched project counts
- [x] Stale UI/docs copy cleaned (Auto Edit ≠ missing Phase 4; architecture updated)
- [x] Cooperative job cancel messaging clarified; resume re-queues honestly
- [x] `scripts/e2e-media-smoke.sh` — import → scenes → export → auto-edit → motion → QA
- [x] Real sample MP4s rendered and verified (ffprobe + decode)

## Completed — Motorsport / Automotive preset polish (this branch)

- [x] Strengthened **Automotive Cinematic**, **Motorsport Highlight**, **Motorsport Cinematic** presets (pace, transitions, Rec.709 colour, engine-first audio, captions/graphics density, export defaults)
- [x] Engine/exhaust priority mix policy; music ducks under vehicle audio; beat-sync montage without drowning exhaust
- [x] Configurable speed ramps + frame-rate-aware slow-mo (`SpeedRampDefaults`, `/motorsport/speed-ramps/configure`)
- [x] Beat-synchronized cuts for montage sections (preset-gated)
- [x] Vehicle tracking hooks (OpenCV / MediaPipe) feeding punch-in / reframing when confidence allows
- [x] Rec.709 cinematic grades (`automotive_rec709`, `motorsport_rec709`) — no unknown log conversions
- [x] Telemetry overlays still require user CSV/JSON only; honest UI when missing
- [x] Multicam sync + onboard/helmet/trackside mix-cycle switch decisions
- [x] Tests for presets, engine-first mix, telemetry-requires-data, speed ramp config
- [x] Full suite green

## Pending / blockers

- [ ] **Signed Windows installer artifact** — requires Windows 10/11 (or CI) + optional code-signing cert (`docs/packaging-windows.md`)
- [ ] Optional apt `libEGL` for MediaPipe GLES (OpenCV fallback works)
- [ ] Optional apt `python3.12-venv` (uv workaround used)
- [ ] Live cloud provider strategy execution (still consent-gated stubs)
- [ ] Remotion Node render enablement (scaffold pending; ASS/ffmpeg is the live path)
- [ ] Caption cue editor UI; multi-track mixer / stem export UI; colour scopes
- [ ] Tracking text-behind / full punch-in composite (plan hooks exist when confidence allows; finished composite still pending)

## Known limitations

- Preview is an HTML5 scrubber, not a frame-accurate NLE monitor
- QA black/freeze and caption safe-area are sampled heuristics — creative review still needed
- Auto-fix records suggestions; it does not mutate the export file in place
- Linux packaging script exits with BLOCKER rather than claiming a fake .exe
- Punch-in / reframe are confidence-gated plan hooks (not a full finished composite pass)
- Telemetry numbers are never fabricated — missing overlays stay labeled unavailable

## Tests

```bash
./scripts/test.sh
SAMPLE_DIR=/path/to/samples ./scripts/e2e-media-smoke.sh
```

Latest (this branch before rebase): **API 52 passed**, **desktop Vitest 3 passed**.  
Main (E2E audit): **API 51 passed**, **desktop Vitest 3 passed**, **e2e media smoke verified**.

## Docs

- `docs/user-guide.md`
- `docs/troubleshooting.md`
- `docs/packaging-windows.md`
- `docs/architecture.md`
