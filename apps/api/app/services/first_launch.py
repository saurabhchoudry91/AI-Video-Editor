"""First-launch diagnostics for packaged Windows installs.

Checks health-related toolchain, disk headroom, GPU detect, and importable
Python dependencies without mutating user media.
"""

from __future__ import annotations

import importlib
import os
import platform
import shutil
import sys
from pathlib import Path
from typing import Any

import app.config as config
from app.services import hardware
from app.services.connectivity import probe_internet
from app.services.subprocess_util import resolve_binary

# Soft thresholds — informational only (never block the API).
MIN_FREE_DISK_BYTES = 5 * 1024 * 1024 * 1024  # 5 GiB recommended for proxies/export
CRITICAL_MODULES = (
    "fastapi",
    "uvicorn",
    "pydantic",
    "psutil",
    "cv2",
)


def run_first_launch_diagnostics() -> dict[str, Any]:
    hw = hardware.detect_hardware()
    ffmpeg = _tool_check("ffmpeg", hw.get("ffmpeg") or {})
    ffprobe = _tool_check("ffprobe", hw.get("ffprobe") or {})
    disk = _disk_check(hw.get("disk") or {})
    gpu = _gpu_check(hw.get("gpu") or [])
    deps = _dependency_checks()
    paths = _path_checks()
    net = _connectivity_check()

    checks = [ffmpeg, ffprobe, disk, gpu, deps, paths, net]
    overall = _overall_status(checks)

    return {
        "ok": overall == "pass",
        "status": overall,
        "summary": _summary(overall, checks),
        "platform": hw.get("platform"),
        "checks": {
            "health": {
                "id": "health",
                "status": "pass",
                "message": "Local API responded to first-launch diagnostics",
            },
            "ffmpeg": ffmpeg,
            "ffprobe": ffprobe,
            "disk": disk,
            "gpu": gpu,
            "dependencies": deps,
            "paths": paths,
            "connectivity": net,
        },
        "connectivity": {
            "online": net.get("online"),
            "status": net.get("net_status"),
            "message": net.get("message"),
        },
        "hardware": hw,
        "runtime": {
            "python_executable": sys.executable,
            "python_version": platform.python_version(),
            "cwd": str(Path.cwd()),
            "packaged_hint": bool(os.environ.get("AVSP_PACKAGED")),
            "ffmpeg_dir_env": os.environ.get("AVSP_FFMPEG_DIR"),
            "python_runtime_present": (
                (Path.cwd() / "python-runtime" / ("python.exe" if platform.system() == "Windows" else "bin/python")).exists()
                or (Path(sys.executable).resolve().parent.parent.name == "python-runtime")
            ),
        },
        "recommendations": _recommendations(checks),
    }


def _connectivity_check() -> dict[str, Any]:
    probe = probe_internet()
    online = bool(probe.get("online"))
    return {
        "id": "connectivity",
        "status": "pass" if online else "warn",
        "online": online,
        "net_status": probe.get("status"),
        "latency_ms": probe.get("latency_ms"),
        "probe_url": probe.get("probe_url"),
        "message": probe.get("message"),
        # Offline is never a hard failure — local create/edit must keep working.
    }


def _tool_check(name: str, info: dict[str, Any]) -> dict[str, Any]:
    available = bool(info.get("available"))
    resolved = resolve_binary(name)
    return {
        "id": name,
        "status": "pass" if available else "fail",
        "available": available,
        "path": info.get("path") or resolved,
        "version": info.get("version"),
        "message": (
            f"{name} available"
            if available
            else f"{name} not found on PATH or AVSP_FFMPEG_DIR"
        ),
    }


def _disk_check(disk: dict[str, Any]) -> dict[str, Any]:
    free = int(disk.get("free_bytes") or 0)
    path = disk.get("path")
    if free <= 0:
        return {
            "id": "disk",
            "status": "warn",
            "path": path,
            "free_bytes": free,
            "message": "Could not determine free disk space",
        }
    if free < MIN_FREE_DISK_BYTES:
        return {
            "id": "disk",
            "status": "warn",
            "path": path,
            "free_bytes": free,
            "recommended_free_bytes": MIN_FREE_DISK_BYTES,
            "message": (
                f"Low free disk space ({free} bytes). "
                f"Recommend at least {MIN_FREE_DISK_BYTES} bytes for proxies/exports."
            ),
        }
    return {
        "id": "disk",
        "status": "pass",
        "path": path,
        "free_bytes": free,
        "recommended_free_bytes": MIN_FREE_DISK_BYTES,
        "message": "Sufficient free disk space for typical edits",
    }


def _gpu_check(gpus: list[dict[str, Any]]) -> dict[str, Any]:
    if not gpus:
        return {
            "id": "gpu",
            "status": "warn",
            "devices": [],
            "message": (
                "No GPU detected via nvidia-smi / platform probes. "
                "CPU encoding still works; GPU acceleration unavailable."
            ),
        }
    return {
        "id": "gpu",
        "status": "pass",
        "devices": gpus,
        "message": f"Detected {len(gpus)} GPU device(s)",
    }


def _dependency_checks() -> dict[str, Any]:
    results: list[dict[str, Any]] = []
    for mod in CRITICAL_MODULES:
        try:
            importlib.import_module(mod)
            results.append({"module": mod, "ok": True, "error": None})
        except Exception as exc:  # noqa: BLE001 — report any import failure
            results.append({"module": mod, "ok": False, "error": str(exc)})

    # Optional / heavy — warn only
    optional = []
    for mod in ("scenedetect", "faster_whisper", "librosa", "mediapipe"):
        try:
            importlib.import_module(mod)
            optional.append({"module": mod, "ok": True, "error": None})
        except Exception as exc:  # noqa: BLE001
            optional.append({"module": mod, "ok": False, "error": str(exc)})

    failed = [r for r in results if not r["ok"]]
    status = "fail" if failed else "pass"
    if not failed and any(not o["ok"] for o in optional):
        status = "warn"

    return {
        "id": "dependencies",
        "status": status,
        "required": results,
        "optional": optional,
        "message": (
            "All required Python modules importable"
            if not failed
            else f"Missing required modules: {', '.join(r['module'] for r in failed)}"
        ),
    }


def _path_checks() -> dict[str, Any]:
    issues: list[str] = []
    for label, path in (
        ("data_dir", config.DATA_DIR),
        ("proxies_dir", config.PROXIES_DIR),
        ("exports_dir", config.EXPORTS_DIR),
    ):
        try:
            path.mkdir(parents=True, exist_ok=True)
            probe = path / ".avsp_write_probe"
            probe.write_text("ok", encoding="utf-8")
            probe.unlink(missing_ok=True)
        except OSError as exc:
            issues.append(f"{label} ({path}): {exc}")

    api_root = Path(__file__).resolve().parents[2]
    venv_python = _expected_venv_python(api_root)
    venv_ok = venv_python is not None and Path(venv_python).exists()

    status = "fail" if issues else ("pass" if venv_ok else "warn")
    return {
        "id": "paths",
        "status": status,
        "data_dir": str(config.DATA_DIR),
        "proxies_dir": str(config.PROXIES_DIR),
        "exports_dir": str(config.EXPORTS_DIR),
        "api_root": str(api_root),
        "venv_python": venv_python,
        "venv_present": venv_ok,
        "writable_ok": not issues,
        "issues": issues,
        "message": (
            "Data directories writable"
            + ("" if venv_ok else "; bundled/dev venv python not found beside API")
            if not issues
            else "; ".join(issues)
        ),
    }


def _expected_venv_python(api_root: Path) -> str | None:
    win = platform.system() == "Windows"
    runtime = api_root / "python-runtime" / ("python.exe" if win else "bin/python")
    if runtime.exists():
        return str(runtime)
    candidate = api_root / ".venv" / ("Scripts" if win else "bin") / (
        "python.exe" if win else "python"
    )
    return str(candidate)


def _overall_status(checks: list[dict[str, Any]]) -> str:
    statuses = [c.get("status") for c in checks]
    if "fail" in statuses:
        return "fail"
    if "warn" in statuses:
        return "warn"
    return "pass"


def _summary(overall: str, checks: list[dict[str, Any]]) -> str:
    fails = [c["id"] for c in checks if c.get("status") == "fail"]
    warns = [c["id"] for c in checks if c.get("status") == "warn"]
    if overall == "pass":
        return "First-launch diagnostics passed"
    if fails:
        return f"First-launch diagnostics failed: {', '.join(fails)}"
    return f"First-launch diagnostics warnings: {', '.join(warns)}"


def _recommendations(checks: list[dict[str, Any]]) -> list[str]:
    tips: list[str] = []
    by_id = {c["id"]: c for c in checks}
    if by_id.get("ffmpeg", {}).get("status") == "fail":
        tips.append(
            "Install FFmpeg or place ffmpeg.exe/ffprobe.exe under the bundled "
            "resources/ffmpeg folder (see packaging/ffmpeg-notes/README.md)."
        )
    if by_id.get("disk", {}).get("status") == "warn":
        tips.append("Free disk space before large imports or exports.")
    if by_id.get("gpu", {}).get("status") == "warn":
        tips.append("GPU not detected — exports will use CPU encoders.")
    if by_id.get("dependencies", {}).get("status") == "fail":
        tips.append(
            "Re-run packaging bootstrap so the bundled Python venv includes "
            "apps/api/requirements.txt."
        )
    if by_id.get("paths", {}).get("status") != "pass":
        tips.append(
            "Ensure the install directory is writable or set AVSP_DATA_DIR to a "
            "user-writable folder."
        )
    if by_id.get("connectivity", {}).get("online") is False:
        tips.append(
            "Internet offline — local create/edit still works. Optional cloud "
            "providers (OpenAI/Anthropic) need network + explicit consent when online."
        )
    if not tips:
        tips.append("No action required — ready for import → Auto Edit → export.")
    return tips
