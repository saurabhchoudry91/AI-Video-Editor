# DEVELOPMENT_STATUS — AI Video Studio Pro

**Phase:** 8+ — E2E QA bugfix pass on `cursor/e2e-qa-bugfix-bae5`  
**Updated:** 2026-12-02 (Asia/Calcutta)  
**Host:** Linux cloud VM (not Windows)

## Environment

| Item | Result |
|------|--------|
| Sibling editorial worktree | Left intact |
| Windows NSIS signed .exe | **Not produced on this Linux host** — packaging + CI workflow exist; unsigned artifact via Actions when green |
| Self-hosted Windows worker | None connected |
| Windows install smoke | **Not run** (no Windows) |

## Completed — Phases 1–8 (preserved)

- Foundation through QA/publish/packaging remain green under full `./scripts/test.sh`
- Phase 7 motorsport / multicam / user telemetry pipelines unchanged in contract

## Completed — E2E QA + bugfix (this branch)

- [x] Systematic API matrix: platforms (YouTube / Shorts / Reel / Facebook / 1:1), colour, transitions, LUFS −14 / −1 dBTP, speech protection, director EDL + chat undo/redo, timeline, reference, B-roll, motorsport/telemetry (real CSV only), QA, publish drafts
- [x] **Bugfix:** platform `export_aspect` now applied on FFmpeg render (scale+crop)
- [x] **Bugfix:** caption tracks keep SRT **and** ASS (delete keyed by language+format)
- [x] **Bugfix:** ASS caption generation + burn-in filter selection
- [x] **Bugfix:** Auto Edit / AI Director platform + colour UI wiring; timeline trim-in; nav active state for `/projects` vs `/projects/new`
- [x] `scripts/e2e-qa-pass.sh` — verified MP4s + `probes.md`
- [x] Tests: API **67**, desktop Vitest **4**
- [x] 22 desktop pages walked (Vite + live API on Linux)

## Pending / blockers

- [ ] **Windows NSIS CI artifact + signing** — Linux cannot smoke-test the installer; needs `windows-latest` + optional `CSC_*`
- [ ] FFmpeg redistributable binaries (licence) — staged at build time, not in git
- [ ] Live cloud provider strategy execution (still consent-gated stubs)
- [ ] Remotion Node render enablement (scaffold pending; ASS/ffmpeg is the live path)
- [ ] Caption cue editor UI; multi-track mixer / stem export UI; colour scopes
- [ ] Tracking text-behind / full punch-in composite (plan hooks exist when confidence allows)

## Known limitations

- Preview is an HTML5 scrubber, not a frame-accurate NLE monitor
- QA black/freeze and caption safe-area are sampled heuristics — creative review still needed
- Auto-fix records suggestions; it does not mutate the export file in place
- Linux packaging script exits with BLOCKER rather than claiming a fake .exe
- Telemetry numbers are never fabricated — missing overlays stay labeled unavailable
