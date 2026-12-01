"""Multicamera sync heuristics — audio / timecode / clap where feasible."""

from __future__ import annotations

import json
import wave
from pathlib import Path
from typing import Any

import numpy as np

from app.db.repository import StudioRepo, new_id, utc_now
from app.services.presets import CAMERA_TAGS
from app.services.subprocess_util import require_binary, run_argv


def tag_camera_angle(
    repo: StudioRepo,
    *,
    project_id: str,
    asset_id: str,
    tag: str,
    multicam_group_id: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    tag_l = tag.strip().lower()
    if tag_l not in CAMERA_TAGS:
        raise ValueError(f"tag must be one of {CAMERA_TAGS}")
    asset = repo.get_asset(asset_id)
    if not asset or asset["project_id"] != project_id:
        raise ValueError("Asset not found in project")
    return repo.insert_camera_angle(
        {
            "id": new_id("cam_"),
            "project_id": project_id,
            "asset_id": asset_id,
            "tag": tag_l,
            "multicam_group_id": multicam_group_id,
            "metadata_json": json.dumps(metadata or {}),
            "created_at": utc_now(),
        }
    )


def sync_multicam(
    repo: StudioRepo,
    *,
    project_id: str,
    asset_ids: list[str],
    name: str = "Multicam Group",
    prefer: str | None = None,
) -> dict[str, Any]:
    if len(asset_ids) < 2:
        raise ValueError("Multicam sync needs at least two camera assets")
    if not repo.get_project(project_id):
        raise ValueError("Project not found")

    assets = []
    for aid in asset_ids:
        a = repo.get_asset(aid)
        if not a or a["project_id"] != project_id:
            raise ValueError(f"Asset not found: {aid}")
        if a.get("kind") != "video":
            raise ValueError(f"Multicam asset must be video: {aid}")
        assets.append(a)

    methods_tried: list[str] = []
    offsets: dict[str, int] = {assets[0]["id"]: 0}
    method = "timeline_zero"
    confidence = 0.35
    details: dict[str, Any] = {}

    # 1) Timecode from metadata if present
    tc_offsets = _timecode_offsets(assets)
    methods_tried.append("timecode")
    if tc_offsets and prefer in {None, "timecode"}:
        offsets = tc_offsets["offsets"]
        method = "timecode"
        confidence = tc_offsets["confidence"]
        details = tc_offsets
    else:
        # 2) Clap / transient alignment via audio
        clap = _clap_or_waveform_offsets(assets)
        methods_tried.append("audio_waveform")
        methods_tried.append("clap_detection")
        if clap and (prefer in {None, "audio", "clap"} or confidence < clap["confidence"]):
            offsets = clap["offsets"]
            method = clap["method"]
            confidence = clap["confidence"]
            details = clap

    # Camera switch EDL decisions — alternate by energy / tag priority
    switch_plan = _camera_switch_edl(repo, assets, offsets)

    record = repo.insert_multicam_group(
        {
            "id": new_id("mcg_"),
            "project_id": project_id,
            "name": name,
            "sync_method": method,
            "sync_json": json.dumps(
                {
                    "offsets_ms": offsets,
                    "confidence": confidence,
                    "methods_tried": methods_tried,
                    "details": details,
                    "asset_ids": asset_ids,
                }
            ),
            "edl_json": json.dumps(switch_plan),
            "created_at": utc_now(),
            "updated_at": utc_now(),
        }
    )
    # Attach angles to group when tagged
    for angle in repo.list_camera_angles(project_id):
        if angle["asset_id"] in asset_ids and not angle.get("multicam_group_id"):
            repo.update_camera_angle(angle["id"], multicam_group_id=record["id"])

    return {
        "group": record,
        "sync_method": method,
        "confidence": confidence,
        "offsets_ms": offsets,
        "methods_tried": methods_tried,
        "switch_edl": switch_plan,
        "note": "Sync is heuristic — verify clap/timecode before final cut",
    }


def _timecode_offsets(assets: list[dict[str, Any]]) -> dict[str, Any] | None:
    times: dict[str, float] = {}
    for a in assets:
        meta = {}
        try:
            meta = json.loads(a.get("metadata_json") or "{}")
        except json.JSONDecodeError:
            meta = {}
        tc = meta.get("timecode") or meta.get("timecode_start")
        if tc is None:
            continue
        try:
            times[a["id"]] = float(tc)
        except (TypeError, ValueError):
            continue
    if len(times) < 2:
        return None
    base_id = assets[0]["id"]
    if base_id not in times:
        base_id = next(iter(times))
    base = times[base_id]
    offsets = {aid: int(round((t - base) * 1000)) for aid, t in times.items()}
    for a in assets:
        offsets.setdefault(a["id"], 0)
    return {"offsets": offsets, "confidence": 0.7, "method": "timecode"}


def _clap_or_waveform_offsets(assets: list[dict[str, Any]]) -> dict[str, Any] | None:
    peaks: dict[str, int] = {}
    for a in assets:
        peak = _first_loud_transient_ms(Path(a["path"]))
        if peak is None:
            continue
        peaks[a["id"]] = peak
    if len(peaks) < 2:
        return None
    base_id = assets[0]["id"]
    if base_id not in peaks:
        base_id = next(iter(peaks))
    base = peaks[base_id]
    offsets = {aid: base - p for aid, p in peaks.items()}
    for a in assets:
        offsets.setdefault(a["id"], 0)
    # If peaks are very close, call it clap; else waveform
    spread = max(peaks.values()) - min(peaks.values())
    method = "clap_detection" if spread < 5000 else "audio_waveform"
    conf = 0.62 if method == "clap_detection" else 0.5
    return {
        "offsets": offsets,
        "confidence": conf,
        "method": method,
        "peaks_ms": peaks,
    }


def _first_loud_transient_ms(path: Path) -> int | None:
    """Extract mono wav via ffmpeg and find first high-energy transient."""
    ffmpeg = require_binary("ffmpeg")
    tmp = path.with_suffix(".avsp_sync.wav")
    try:
        result = run_argv(
            [
                ffmpeg,
                "-y",
                "-i",
                str(path),
                "-vn",
                "-ac",
                "1",
                "-ar",
                "8000",
                "-t",
                "15",
                str(tmp),
            ],
            timeout=60.0,
        )
        if result.code != 0 or not tmp.exists():
            return None
        with wave.open(str(tmp), "rb") as wf:
            frames = wf.readframes(wf.getnframes())
            audio = np.frombuffer(frames, dtype=np.int16).astype(np.float32)
        if audio.size < 100:
            return None
        audio = np.abs(audio)
        # Smooth
        win = 80
        kernel = np.ones(win) / win
        env = np.convolve(audio, kernel, mode="same")
        thresh = float(np.percentile(env, 95))
        idx = int(np.argmax(env > thresh))
        return int(idx / 8000 * 1000)
    except Exception:  # noqa: BLE001
        return None
    finally:
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass


def _camera_switch_edl(
    repo: StudioRepo,
    assets: list[dict[str, Any]],
    offsets: dict[str, int],
) -> dict[str, Any]:
    """Propose camera switches for onboard / helmet / trackside mixes."""
    angles = {a["asset_id"]: a for a in repo.list_camera_angles(assets[0]["project_id"])}
    priority = {
        "onboard": 5,
        "helmet": 4,
        "action": 4,
        "trackside": 3,
        "drone": 3,
        "dslr": 2,
        "phone": 1,
    }
    # Preferred motorsport mix order when tags are present
    mix_cycle = ("onboard", "trackside", "helmet", "drone", "action")
    by_tag: dict[str, list[dict[str, Any]]] = {}
    for a in assets:
        tag = (angles.get(a["id"]) or {}).get("tag") or "untagged"
        by_tag.setdefault(tag, []).append(a)

    ranked = sorted(
        assets,
        key=lambda a: -priority.get((angles.get(a["id"]) or {}).get("tag", ""), 0),
    )
    duration = min(int(a.get("duration_ms") or 2000) for a in assets)
    # Shorter segments for energetic onboard/helmet mixes
    has_energy = any(
        (angles.get(a["id"]) or {}).get("tag") in {"onboard", "helmet", "action"}
        for a in assets
    )
    segment = max(700 if has_energy else 900, duration // max(2, len(assets)))
    clips = []
    t = 0
    i = 0
    last_tag: str | None = None
    tag_rr: dict[str, int] = {k: 0 for k in by_tag}

    def _pick_asset() -> tuple[dict[str, Any], str | None]:
        nonlocal last_tag
        # Prefer alternating through mix_cycle without repeating the same tag
        for tag in mix_cycle:
            candidates = by_tag.get(tag) or []
            if not candidates:
                continue
            if tag == last_tag and len(by_tag) > 1:
                continue
            idx = tag_rr[tag] % len(candidates)
            tag_rr[tag] += 1
            return candidates[idx], tag
        # Fallback: ranked round-robin avoiding immediate same asset when possible
        for offset in range(len(ranked)):
            asset = ranked[(i + offset) % len(ranked)]
            tag = (angles.get(asset["id"]) or {}).get("tag")
            if tag != last_tag or len(ranked) == 1:
                return asset, tag
        asset = ranked[i % len(ranked)]
        return asset, (angles.get(asset["id"]) or {}).get("tag")

    while t < duration and i < 14:
        asset, tag = _pick_asset()
        # Trackside / drone get slightly longer holds; onboard/helmet punchier
        hold = segment
        if tag in {"trackside", "drone", "dslr"}:
            hold = int(segment * 1.25)
        elif tag in {"onboard", "helmet"}:
            hold = int(segment * 0.9)
        end = min(duration, t + max(600, hold))
        src_in = max(0, t - offsets.get(asset["id"], 0))
        src_out = max(src_in + 1, end - offsets.get(asset["id"], 0))
        clips.append(
            {
                "clip_id": f"sw_{i}",
                "asset_id": asset["id"],
                "camera_tag": tag,
                "source_in_ms": src_in,
                "source_out_ms": src_out,
                "timeline_in_ms": t,
                "timeline_out_ms": end,
                "track": "v1",
                "transition": "cut",
                "rationale": (
                    f"Multicam switch ({tag or 'untagged'}) — "
                    f"onboard/helmet/trackside mix, avoid back-to-back same angle"
                ),
                "confidence": 0.62 if tag in {"onboard", "helmet", "trackside"} else 0.55,
            }
        )
        last_tag = tag
        t = end
        i += 1
    return {
        "version": 1,
        "provider": "multicam",
        "clips": clips,
        "mix_strategy": "onboard_helmet_trackside_cycle",
        "notes": (
            "Camera switch decisions from sync offsets + tag-aware mix cycle "
            "(onboard → trackside → helmet → drone); verify before final cut"
        ),
    }
