# Troubleshooting

## API offline

- Start `./scripts/dev-api.sh` and open `http://127.0.0.1:8787/health`.
- Confirm `AVSP_API_HOST` / `AVSP_API_PORT` match the desktop preload base URL.

## FFmpeg / ffprobe missing

- Install FFmpeg on PATH. Hardware report shows availability in Settings.

## python3-venv missing (Linux)

- **BLOCKER** for apt without approval. Workaround: use `uv` as in `scripts/bootstrap.sh`.

## MediaPipe / libEGL errors

- Subject tracking falls back to OpenCV automatically on headless hosts.
- Optional apt `libEGL` improves MediaPipe GLES — not required.

## Whisper / transcription unavailable

- `faster-whisper` must be installed in `apps/api/.venv`. Large models need disk/RAM.
- Status endpoint: `/transcription/status`.

## Export / QA file not found

- Run Export first, or pass an absolute `media_path` to QA.
- QA never invents media paths.

## Cache cleanup refused a folder

- Cleanup only allows regenerable caches under data/proxies. Originals and exports are never deleted.

## Windows installer not produced on Linux

- Expected. Use `scripts/package-windows.ps1` on Windows or CI.
- See `docs/packaging-windows.md` (**BLOCKER**: Windows machine / signing certs).

## Git remote missing

- Local phase branches may exist without `origin`. Add a remote before push/PR.
