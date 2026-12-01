"""Bundled procedural MIT/CC0-style SFX (whoosh/impact) — sparse placement only."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import app.config as config
from app.db.repository import StudioRepo, new_id, utc_now
from app.services.subprocess_util import require_binary, run_argv


def _sfx_dir() -> Path:
    return config.DATA_DIR / "sfx"

# Procedural generators — no copyrighted samples
_BUNDLED = [
    {
        "slug": "whoosh_soft",
        "kind": "whoosh",
        "licence": "MIT-procedural",
        "default_volume": 0.28,
        # band-limited noise sweep
        "lavfi": "anoisesrc=color=pink:amplitude=0.15:duration=0.35,afade=t=in:st=0:d=0.05,afade=t=out:st=0.22:d=0.13,aformat=sample_rates=48000:channel_layouts=mono",
    },
    {
        "slug": "whoosh_fast",
        "kind": "whoosh",
        "licence": "MIT-procedural",
        "default_volume": 0.3,
        "lavfi": "anoisesrc=color=white:amplitude=0.12:duration=0.22,afade=t=in:st=0:d=0.02,afade=t=out:st=0.12:d=0.1,aformat=sample_rates=48000:channel_layouts=mono",
    },
    {
        "slug": "impact_soft",
        "kind": "impact",
        "licence": "MIT-procedural",
        "default_volume": 0.32,
        "lavfi": "sine=frequency=80:duration=0.18,afade=t=out:st=0.02:d=0.16,volume=0.8,aformat=sample_rates=48000:channel_layouts=mono",
    },
]


def ensure_bundled_sfx(repo: StudioRepo) -> list[dict[str, Any]]:
    sfx_dir = _sfx_dir()
    sfx_dir.mkdir(parents=True, exist_ok=True)
    ffmpeg = require_binary("ffmpeg")
    created: list[dict[str, Any]] = []
    for spec in _BUNDLED:
        out = sfx_dir / f"{spec['slug']}.wav"
        if not out.exists():
            result = run_argv(
                [
                    ffmpeg,
                    "-y",
                    "-f",
                    "lavfi",
                    "-i",
                    spec["lavfi"],
                    str(out),
                ],
                timeout=30.0,
            )
            if result.code != 0 or not out.exists():
                raise RuntimeError(f"Failed to generate SFX {spec['slug']}: {result.stderr}")
        existing = repo.get_sfx_by_slug(spec["slug"])
        if existing:
            created.append(existing)
            continue
        record = repo.insert_sfx_asset(
            {
                "id": new_id("sfx_"),
                "slug": spec["slug"],
                "path": str(out),
                "kind": spec["kind"],
                "licence": spec["licence"],
                "default_volume": spec["default_volume"],
                "created_at": utc_now(),
            }
        )
        created.append(record)
    return created


def plan_sparse_sfx(
    repo: StudioRepo,
    *,
    project_id: str,
    transition_times_ms: list[int],
    intensity: str = "subtle",
) -> list[dict[str, Any]]:
    """Place whoosh only at earned transitions — never spam."""
    ensure_bundled_sfx(repo)
    assets = {a["kind"]: a for a in repo.list_sfx_assets()}
    whoosh = assets.get("whoosh") or repo.get_sfx_by_slug("whoosh_soft")
    if not whoosh:
        return []

    # Cap density: at most every other transition, max 4
    vol_map = {"subtle": 0.22, "moderate": 0.32, "aggressive": 0.45}
    volume = vol_map.get(intensity, 0.22)
    selected = transition_times_ms[1::2][:4]  # skip first cut; sparse
    placements: list[dict[str, Any]] = []
    for t in selected:
        row = repo.insert_sfx_placement(
            {
                "id": new_id("sxp_"),
                "project_id": project_id,
                "sfx_id": whoosh["id"],
                "at_ms": int(t),
                "volume": volume,
                "fade_in_ms": 15,
                "fade_out_ms": 90,
                "reason": f"Sparse whoosh at transition ({intensity})",
                "created_at": utc_now(),
            }
        )
        placements.append(row)
    return placements
