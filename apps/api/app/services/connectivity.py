"""Internet reachability probes — optional online path; never required for local edit."""

from __future__ import annotations

import socket
import time
import urllib.error
import urllib.request
from typing import Any

# Lightweight public endpoints used only to detect "internet up".
# No project content is sent; GET/HEAD bodies are discarded.
_PROBE_URLS = (
    "https://www.msftconnecttest.com/connecttest.txt",
    "https://connectivitycheck.gstatic.com/generate_204",
    "https://cloudflare.com/cdn-cgi/trace",
)

_CACHE: dict[str, Any] | None = None
_CACHE_AT = 0.0
_CACHE_TTL_S = 20.0


def probe_internet(*, timeout_s: float = 2.0, use_cache: bool = True) -> dict[str, Any]:
    """Return online/offline status for diagnostics and cloud feature gating."""
    global _CACHE, _CACHE_AT
    if use_cache and _CACHE is not None and (time.monotonic() - _CACHE_AT) < _CACHE_TTL_S:
        return dict(_CACHE)

    started = time.monotonic()
    errors: list[str] = []
    for url in _PROBE_URLS:
        try:
            req = urllib.request.Request(
                url,
                method="GET",
                headers={"User-Agent": "AI-Video-Studio-Pro/connectivity-probe"},
            )
            with urllib.request.urlopen(req, timeout=timeout_s) as resp:
                # Any HTTP response means the network path works.
                code = getattr(resp, "status", None) or resp.getcode()
                latency_ms = int((time.monotonic() - started) * 1000)
                result = {
                    "online": True,
                    "status": "online",
                    "checked_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                    "latency_ms": latency_ms,
                    "probe_url": url,
                    "http_status": code,
                    "message": "Internet reachability OK — optional cloud features may be used with consent",
                    "errors": errors,
                    "offline_first": True,
                }
                _CACHE = dict(result)
                _CACHE_AT = time.monotonic()
                return result
        except (urllib.error.URLError, TimeoutError, socket.timeout, OSError) as exc:
            errors.append(f"{url}: {exc.__class__.__name__}")
            continue

    latency_ms = int((time.monotonic() - started) * 1000)
    result = {
        "online": False,
        "status": "offline",
        "checked_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "latency_ms": latency_ms,
        "probe_url": None,
        "http_status": None,
        "message": (
            "No internet reachability detected — local API, create project, and "
            "offline edit continue to work"
        ),
        "errors": errors,
        "offline_first": True,
    }
    _CACHE = dict(result)
    _CACHE_AT = time.monotonic()
    return result
