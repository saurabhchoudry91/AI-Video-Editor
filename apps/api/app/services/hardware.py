"""Local hardware and toolchain detection (safe subprocess patterns)."""

from __future__ import annotations

import os
import platform
import shutil
import subprocess
from pathlib import Path
from typing import Any

import psutil

from app.services.subprocess_util import resolve_binary


def _run_capture(args: list[str], timeout: float = 5.0) -> tuple[int, str, str]:
    """Run a command with an explicit argv list (never shell=True)."""
    try:
        completed = subprocess.run(
            args,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
            shell=False,
        )
        return completed.returncode, completed.stdout.strip(), completed.stderr.strip()
    except FileNotFoundError:
        return 127, "", "not found"
    except subprocess.TimeoutExpired:
        return 124, "", "timeout"


def _ffmpeg_info(binary: str) -> dict[str, Any]:
    path = resolve_binary(binary)
    if not path:
        return {"available": False, "path": None, "version": None}
    code, out, _err = _run_capture([path, "-version"])
    version = None
    if code == 0 and out:
        version = out.splitlines()[0]
    return {"available": code == 0, "path": path, "version": version}


def _disk_root() -> str:
    """Pick a filesystem root that works on Windows and POSIX."""
    override = os.environ.get("AVSP_DISK_PATH")
    if override:
        return override
    if platform.system() == "Windows":
        # Prefer the drive hosting the data directory when available.
        try:
            from app import config as app_config

            drive = Path(app_config.DATA_DIR).resolve().drive
            if drive:
                return f"{drive}\\"
        except Exception:  # noqa: BLE001 — fall back below
            pass
        system_drive = os.environ.get("SystemDrive", "C:")
        return f"{system_drive}\\"
    return "/"


def _gpu_info() -> list[dict[str, Any]]:
    gpus: list[dict[str, Any]] = []

    # NVIDIA via nvidia-smi when present
    if shutil.which("nvidia-smi"):
        code, out, _err = _run_capture(
            [
                "nvidia-smi",
                "--query-gpu=name,memory.total,driver_version",
                "--format=csv,noheader,nounits",
            ]
        )
        if code == 0 and out:
            for line in out.splitlines():
                parts = [p.strip() for p in line.split(",")]
                if len(parts) >= 3:
                    gpus.append(
                        {
                            "vendor": "nvidia",
                            "name": parts[0],
                            "memory_mb": float(parts[1]) if parts[1] else None,
                            "driver": parts[2],
                        }
                    )

    # Linux PCI VGA/3D devices (informational; may include virtual GPUs)
    if platform.system() == "Linux" and shutil.which("lspci"):
        code, out, _err = _run_capture(["lspci"])
        if code == 0 and out:
            for line in out.splitlines():
                lower = line.lower()
                if "vga" in lower or "3d" in lower or "display" in lower:
                    # Avoid duplicate nvidia entries when nvidia-smi already reported
                    if "nvidia" in lower and any(g.get("vendor") == "nvidia" for g in gpus):
                        continue
                    gpus.append(
                        {
                            "vendor": "pci",
                            "name": line.split(":", 1)[-1].strip() if ":" in line else line,
                            "memory_mb": None,
                            "driver": None,
                        }
                    )

    # Windows CIM / PowerShell probe (best-effort; never shell=True)
    if platform.system() == "Windows" and not gpus and shutil.which("powershell"):
        code, out, _err = _run_capture(
            [
                "powershell",
                "-NoProfile",
                "-Command",
                "Get-CimInstance Win32_VideoController | "
                "Select-Object -ExpandProperty Name",
            ],
            timeout=8.0,
        )
        if code == 0 and out:
            for line in out.splitlines():
                name = line.strip()
                if not name:
                    continue
                vendor = "unknown"
                lower = name.lower()
                if "nvidia" in lower:
                    vendor = "nvidia"
                elif "amd" in lower or "radeon" in lower:
                    vendor = "amd"
                elif "intel" in lower:
                    vendor = "intel"
                gpus.append(
                    {
                        "vendor": vendor,
                        "name": name,
                        "memory_mb": None,
                        "driver": None,
                    }
                )

    return gpus


def detect_hardware() -> dict[str, Any]:
    mem = psutil.virtual_memory()
    disk_path = _disk_root()
    disk = psutil.disk_usage(disk_path)
    cpu_freq = psutil.cpu_freq()

    return {
        "platform": {
            "system": platform.system(),
            "release": platform.release(),
            "machine": platform.machine(),
            "python": platform.python_version(),
        },
        "cpu": {
            "physical_cores": psutil.cpu_count(logical=False),
            "logical_cores": psutil.cpu_count(logical=True),
            "model": platform.processor() or None,
            "freq_mhz": round(cpu_freq.current, 1) if cpu_freq else None,
        },
        "memory": {
            "total_bytes": mem.total,
            "available_bytes": mem.available,
            "used_percent": mem.percent,
        },
        "disk": {
            "path": disk_path,
            "total_bytes": disk.total,
            "free_bytes": disk.free,
            "used_percent": round((disk.used / disk.total) * 100, 1) if disk.total else None,
        },
        "gpu": _gpu_info(),
        "ffmpeg": _ffmpeg_info("ffmpeg"),
        "ffprobe": _ffmpeg_info("ffprobe"),
    }
