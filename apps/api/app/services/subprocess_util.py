"""Safe subprocess helpers — argv arrays only, never shell=True."""

from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass
from typing import Sequence


@dataclass
class CommandResult:
    code: int
    stdout: str
    stderr: str


def which(binary: str) -> str | None:
    return shutil.which(binary)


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
    path = which(name)
    if not path:
        raise RuntimeError(f"Required binary not found on PATH: {name}")
    return path
