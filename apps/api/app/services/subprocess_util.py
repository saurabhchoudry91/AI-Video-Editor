"""Safe subprocess helpers — argv arrays only, never shell=True."""

from __future__ import annotations

import os
import platform
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence


@dataclass
class CommandResult:
    code: int
    stdout: str
    stderr: str


def which(binary: str) -> str | None:
    return shutil.which(binary)


def resolve_binary(name: str) -> str | None:
    """Resolve ffmpeg/ffprobe (and peers) via env override, bundle dir, then PATH.

    Windows packaged installs set ``AVSP_FFMPEG_DIR`` to ``resources/ffmpeg``.
    Explicit ``AVSP_FFMPEG_PATH`` / ``AVSP_FFPROBE_PATH`` win when set.
    """
    env_key = {
        "ffmpeg": "AVSP_FFMPEG_PATH",
        "ffprobe": "AVSP_FFPROBE_PATH",
    }.get(name)
    if env_key:
        override = os.environ.get(env_key)
        if override and Path(override).exists():
            return override

    ffmpeg_dir = os.environ.get("AVSP_FFMPEG_DIR")
    if ffmpeg_dir:
        win = platform.system() == "Windows"
        candidate = Path(ffmpeg_dir) / (f"{name}.exe" if win else name)
        if candidate.exists():
            return str(candidate)

    return which(name)


def run_argv(
    args: Sequence[str],
    *,
    timeout: float | None = 120.0,
    cwd: str | None = None,
) -> CommandResult:
    """Run a command with an explicit argv list (shell=False)."""
    if not args:
        raise ValueError("args must not be empty")
    try:
        completed = subprocess.run(
            list(args),
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
            shell=False,
            cwd=cwd,
        )
        return CommandResult(
            code=completed.returncode,
            stdout=(completed.stdout or "").strip(),
            stderr=(completed.stderr or "").strip(),
        )
    except FileNotFoundError:
        return CommandResult(code=127, stdout="", stderr=f"not found: {args[0]}")
    except subprocess.TimeoutExpired as exc:
        return CommandResult(
            code=124,
            stdout=(exc.stdout or "") if isinstance(exc.stdout, str) else "",
            stderr="timeout",
        )


def require_binary(name: str) -> str:
    path = resolve_binary(name)
    if not path:
        raise RuntimeError(
            f"Required binary not found on PATH or AVSP_FFMPEG_DIR: {name}"
        )
    return path
