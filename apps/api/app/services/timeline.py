"""Multitrack timeline engine — V/A tracks, place/move/trim, undo/redo, EDL sync."""

from __future__ import annotations

import copy
import json
from typing import Any, Literal

from app.db.repository import StudioRepo, new_id, utc_now
from app.services.edl_schema import StructuredEDL, validate_edl


DEFAULT_TRACKS = [
    {"id": "v1", "kind": "video", "name": "V1"},
    {"id": "v2", "kind": "video", "name": "V2"},
    {"id": "a1", "kind": "audio", "name": "A1"},
    {"id": "a2", "kind": "audio", "name": "A2"},
]

OpName = Literal[
    "place",
    "move",
    "trim",
    "set_transition",
    "remove",
    "set_playhead",
]


def empty_state() -> dict[str, Any]:
    return {
        "tracks": copy.deepcopy(DEFAULT_TRACKS),
        "clips": [],
        "playhead_ms": 0,
        "version": 1,
    }


def create_timeline(
    repo: StudioRepo,
    *,
    project_id: str,
    name: str = "Main Timeline",
) -> dict[str, Any]:
    if not repo.get_project(project_id):
        raise ValueError("Project not found")
    now = utc_now()
    state = empty_state()
    record = {
        "id": new_id("tl_"),
        "project_id": project_id,
        "name": name,
        "state_json": json.dumps(state),
        "undo_stack_json": "[]",
        "redo_stack_json": "[]",
        "edl_json": None,
        "created_at": now,
        "updated_at": now,
    }
    return repo.insert_timeline(record)


def _load(row: dict[str, Any]) -> tuple[dict[str, Any], list, list]:
    state = json.loads(row.get("state_json") or "{}")
    undo = json.loads(row.get("undo_stack_json") or "[]")
    redo = json.loads(row.get("redo_stack_json") or "[]")
    if "tracks" not in state:
        state = empty_state()
    return state, undo, redo


def _save(
    repo: StudioRepo,
    timeline_id: str,
    state: dict[str, Any],
    undo: list,
    redo: list,
    *,
    edl: dict[str, Any] | None = None,
) -> dict[str, Any]:
    fields: dict[str, Any] = {
        "state_json": json.dumps(state),
        "undo_stack_json": json.dumps(undo[-40:]),  # cap history
        "redo_stack_json": json.dumps(redo[-40:]),
        "updated_at": utc_now(),
    }
    if edl is not None:
        fields["edl_json"] = json.dumps(edl)
    return repo.update_timeline(timeline_id, **fields)  # type: ignore[return-value]


def get_timeline_view(row: dict[str, Any]) -> dict[str, Any]:
    state, undo, redo = _load(row)
    return {
        "timeline": {
            "id": row["id"],
            "project_id": row["project_id"],
            "name": row["name"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        },
        "state": state,
        "undo_depth": len(undo),
        "redo_depth": len(redo),
        "edl": json.loads(row["edl_json"]) if row.get("edl_json") else None,
        "limits": {
            "playback": (
                "Linux cloud: scrub playhead + HTML5 preview of source clips when "
                "browser can decode; no GPU compositor / realtime A-V mix yet."
            ),
            "tracks": "V1/V2 + A1/A2; transitions stored per clip (cut/fade/dissolve)",
        },
    }


def apply_op(
    repo: StudioRepo,
    timeline_id: str,
    *,
    op: OpName,
    payload: dict[str, Any],
) -> dict[str, Any]:
    row = repo.get_timeline(timeline_id)
    if not row:
        raise ValueError("Timeline not found")
    state, undo, redo = _load(row)
    snapshot = copy.deepcopy(state)

    if op == "place":
        asset_id = payload["asset_id"]
        asset = repo.get_asset(asset_id)
        if not asset:
            raise ValueError("Asset not found")
        track_id = payload.get("track_id") or "v1"
        if track_id not in {t["id"] for t in state["tracks"]}:
            raise ValueError(f"Unknown track {track_id}")
        dur = int(payload.get("duration_ms") or asset.get("duration_ms") or 2000)
        src_in = int(payload.get("source_in_ms") or 0)
        src_out = int(payload.get("source_out_ms") or (src_in + dur))
        tl_in = int(payload.get("timeline_in_ms") or _end_of_track(state, track_id))
        clip = {
            "id": new_id("tc_"),
            "track_id": track_id,
            "asset_id": asset_id,
            "source_in_ms": src_in,
            "source_out_ms": src_out,
            "timeline_in_ms": tl_in,
            "timeline_out_ms": tl_in + max(1, src_out - src_in),
            "transition": payload.get("transition") or "cut",
        }
        state["clips"].append(clip)

    elif op == "move":
        clip = _find_clip(state, payload["clip_id"])
        if "timeline_in_ms" in payload:
            dur = clip["timeline_out_ms"] - clip["timeline_in_ms"]
            clip["timeline_in_ms"] = int(payload["timeline_in_ms"])
            clip["timeline_out_ms"] = clip["timeline_in_ms"] + dur
        if "track_id" in payload:
            track_id = payload["track_id"]
            if track_id not in {t["id"] for t in state["tracks"]}:
                raise ValueError(f"Unknown track {track_id}")
            clip["track_id"] = track_id

    elif op == "trim":
        clip = _find_clip(state, payload["clip_id"])
        if "source_in_ms" in payload:
            clip["source_in_ms"] = max(0, int(payload["source_in_ms"]))
        if "source_out_ms" in payload:
            clip["source_out_ms"] = max(
                clip["source_in_ms"] + 1, int(payload["source_out_ms"])
            )
        src_dur = clip["source_out_ms"] - clip["source_in_ms"]
        clip["timeline_out_ms"] = clip["timeline_in_ms"] + src_dur

    elif op == "set_transition":
        clip = _find_clip(state, payload["clip_id"])
        clip["transition"] = payload.get("transition") or "cut"

    elif op == "remove":
        cid = payload["clip_id"]
        state["clips"] = [c for c in state["clips"] if c["id"] != cid]

    elif op == "set_playhead":
        state["playhead_ms"] = max(0, int(payload.get("playhead_ms") or 0))

    else:
        raise ValueError(f"Unknown op {op}")

    undo.append(snapshot)
    redo.clear()
    edl = timeline_to_edl_dict(state, project_id=row["project_id"])
    updated = _save(repo, timeline_id, state, undo, redo, edl=edl)
    return get_timeline_view(updated)


def undo(repo: StudioRepo, timeline_id: str) -> dict[str, Any]:
    row = repo.get_timeline(timeline_id)
    if not row:
        raise ValueError("Timeline not found")
    state, undo_stack, redo = _load(row)
    if not undo_stack:
        raise ValueError("Nothing to undo")
    redo.append(copy.deepcopy(state))
    state = undo_stack.pop()
    edl = timeline_to_edl_dict(state, project_id=row["project_id"])
    updated = _save(repo, timeline_id, state, undo_stack, redo, edl=edl)
    return get_timeline_view(updated)


def redo(repo: StudioRepo, timeline_id: str) -> dict[str, Any]:
    row = repo.get_timeline(timeline_id)
    if not row:
        raise ValueError("Timeline not found")
    state, undo_stack, redo_stack = _load(row)
    if not redo_stack:
        raise ValueError("Nothing to redo")
    undo_stack.append(copy.deepcopy(state))
    state = redo_stack.pop()
    edl = timeline_to_edl_dict(state, project_id=row["project_id"])
    updated = _save(repo, timeline_id, state, undo_stack, redo_stack, edl=edl)
    return get_timeline_view(updated)


def sync_from_edl(
    repo: StudioRepo,
    timeline_id: str,
    edl_data: dict[str, Any] | StructuredEDL,
) -> dict[str, Any]:
    row = repo.get_timeline(timeline_id)
    if not row:
        raise ValueError("Timeline not found")
    edl = validate_edl(edl_data)
    state, undo, redo = _load(row)
    undo.append(copy.deepcopy(state))
    redo.clear()
    state = empty_state()
    for c in edl.clips:
        track = c.track if c.track in {"v1", "v2", "a1", "a2"} else "v1"
        state["clips"].append(
            {
                "id": c.clip_id if c.clip_id.startswith("tc_") else new_id("tc_"),
                "track_id": track,
                "asset_id": c.asset_id,
                "source_in_ms": c.source_in_ms,
                "source_out_ms": c.source_out_ms,
                "timeline_in_ms": c.timeline_in_ms,
                "timeline_out_ms": c.timeline_out_ms,
                "transition": c.transition if c.transition != "crossfade" else "fade",
            }
        )
    edl_dict = edl.model_dump()
    updated = _save(repo, timeline_id, state, undo, redo, edl=edl_dict)
    return get_timeline_view(updated)


def timeline_to_edl_dict(state: dict[str, Any], *, project_id: str) -> dict[str, Any] | None:
    clips = state.get("clips") or []
    if not clips:
        return None
    ordered = sorted(clips, key=lambda c: (c["timeline_in_ms"], c["track_id"]))
    primary = ordered[0]["asset_id"]
    edl_clips = []
    for c in ordered:
        track = c["track_id"] if c["track_id"] in {"v1", "v2", "a1", "a2"} else "v1"
        transition = c.get("transition") or "cut"
        if transition not in {"cut", "fade", "crossfade", "dissolve"}:
            transition = "cut"
        edl_clips.append(
            {
                "clip_id": c["id"],
                "asset_id": c["asset_id"],
                "source_in_ms": c["source_in_ms"],
                "source_out_ms": c["source_out_ms"],
                "timeline_in_ms": c["timeline_in_ms"],
                "timeline_out_ms": c["timeline_out_ms"],
                "track": track,
                "transition": transition,
                "rationale": "Timeline editor",
                "confidence": 0.75,
            }
        )
    try:
        return validate_edl(
            {
                "version": 1,
                "project_id": project_id,
                "primary_asset_id": primary,
                "provider": "timeline",
                "clips": edl_clips,
            }
        ).model_dump()
    except Exception:  # noqa: BLE001
        return {"project_id": project_id, "clips": edl_clips, "provider": "timeline"}


def _find_clip(state: dict[str, Any], clip_id: str) -> dict[str, Any]:
    for c in state["clips"]:
        if c["id"] == clip_id:
            return c
    raise ValueError(f"Clip not found: {clip_id}")


def _end_of_track(state: dict[str, Any], track_id: str) -> int:
    ends = [
        c["timeline_out_ms"]
        for c in state["clips"]
        if c["track_id"] == track_id
    ]
    return max(ends) if ends else 0
