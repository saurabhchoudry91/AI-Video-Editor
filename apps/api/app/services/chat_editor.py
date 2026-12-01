"""AI Chat Editor — NL commands to validated EDL patches with undo/redo.

Never emits shell commands. Patches are structured ops only.
"""

from __future__ import annotations

import json
import re
from typing import Any

from app.db.repository import StudioRepo, new_id, utc_now
from app.services.edl_schema import EDLPatch, StructuredEDL, validate_edl


_SHELL_HINT = re.compile(
    r"(?i)(\brm\s+-|sudo\s+|curl\s+|wget\s+|powershell|cmd\.exe|/bin/sh|bash\s+-c)",
)


def parse_nl_command(text: str, edl: StructuredEDL) -> list[EDLPatch]:
    """Rule-based NL → patches (offline). Reject shell-like content."""
    raw = (text or "").strip()
    if not raw:
        raise ValueError("Empty command")
    if _SHELL_HINT.search(raw):
        raise ValueError("Refusing command that looks like a shell invocation")

    lower = raw.lower()
    patches: list[EDLPatch] = []
    clip_id = edl.clips[0].clip_id if edl.clips else None

    if "fade" in lower and "cross" not in lower:
        patches.append(
            EDLPatch(
                op="set_transition",
                clip_id=None,
                value="fade",
                rationale="NL: prefer fade transitions",
            )
        )
    elif "crossfade" in lower or "dissolve" in lower:
        patches.append(
            EDLPatch(
                op="set_transition",
                clip_id=None,
                value="crossfade",
                rationale="NL: prefer crossfade/dissolve",
            )
        )
    elif re.search(r"\bhard cuts?\b|\bcut only\b|\bno fades?\b", lower):
        patches.append(
            EDLPatch(
                op="set_transition",
                clip_id=None,
                value="cut",
                rationale="NL: hard cuts only",
            )
        )

    colour_map = {
        "cinematic": "cinematic",
        "warm": "warm",
        "cool": "cool",
        "natural": "natural",
    }
    for key, preset in colour_map.items():
        if key in lower:
            patches.append(
                EDLPatch(
                    op="set_colour_preset",
                    value=preset,
                    rationale=f"NL: colour {preset}",
                )
            )
            break

    if "caption" in lower or "subtitle" in lower:
        burn = "burn" in lower
        enable = not any(x in lower for x in ("no caption", "without caption", "remove caption"))
        patches.append(
            EDLPatch(
                op="set_captions",
                value={"enabled": enable, "burn_in": burn and enable},
                rationale="NL: caption preference",
            )
        )

    speed_m = re.search(r"(?:speed|playback)\s*(?:to\s*)?([0-9]*\.?[0-9]+)x?", lower)
    if speed_m and clip_id:
        patches.append(
            EDLPatch(
                op="set_speed",
                clip_id=clip_id,
                value=float(speed_m.group(1)),
                rationale="NL: set clip speed",
            )
        )

    trim_m = re.search(
        r"trim\s+(?:clip\s+)?(\w+)?\s*(?:to\s*)?(\d+)\s*-\s*(\d+)\s*ms",
        lower,
    )
    if trim_m:
        patches.append(
            EDLPatch(
                op="trim_clip",
                clip_id=trim_m.group(1) or clip_id,
                value={"source_in_ms": int(trim_m.group(2)), "source_out_ms": int(trim_m.group(3))},
                rationale="NL: trim clip",
            )
        )

    rem_m = re.search(r"remove\s+clip\s+(\w+)", lower)
    if rem_m:
        patches.append(
            EDLPatch(
                op="remove_clip",
                clip_id=rem_m.group(1),
                rationale="NL: remove clip",
            )
        )

    if "shorts" in lower or "vertical" in lower or "reels" in lower:
        patches.append(
            EDLPatch(
                op="set_platform_note",
                value="short_form",
                rationale="NL: short-form platform hint",
            )
        )

    if not patches:
        raise ValueError(
            "Could not map command to a supported patch. Try: "
            "'use fades', 'make it cinematic', 'enable burned captions', "
            "'speed 1.25', 'trim c001 to 0-2000ms', 'remove clip c002'."
        )
    return patches


def apply_patches(edl: StructuredEDL, patches: list[EDLPatch]) -> StructuredEDL:
    data = edl.model_dump()
    clips = {c["clip_id"]: c for c in data["clips"]}

    for patch in patches:
        if patch.op == "set_transition":
            value = patch.value
            if patch.clip_id:
                if patch.clip_id not in clips:
                    raise ValueError(f"Unknown clip_id {patch.clip_id}")
                clips[patch.clip_id]["transition"] = value
            else:
                for c in clips.values():
                    c["transition"] = value
        elif patch.op == "set_colour_preset":
            data["global_colour"]["preset"] = patch.value
            targets = [clips[patch.clip_id]] if patch.clip_id else list(clips.values())
            for c in targets:
                c.setdefault("colour", {})["preset"] = patch.value
        elif patch.op == "set_speed":
            if not patch.clip_id or patch.clip_id not in clips:
                raise ValueError("set_speed requires valid clip_id")
            clips[patch.clip_id]["speed"] = float(patch.value)
        elif patch.op == "trim_clip":
            if not patch.clip_id or patch.clip_id not in clips:
                raise ValueError("trim_clip requires valid clip_id")
            c = clips[patch.clip_id]
            c["source_in_ms"] = int(patch.value["source_in_ms"])
            c["source_out_ms"] = int(patch.value["source_out_ms"])
            dur = c["source_out_ms"] - c["source_in_ms"]
            c["timeline_out_ms"] = c["timeline_in_ms"] + dur
        elif patch.op == "remove_clip":
            if not patch.clip_id or patch.clip_id not in clips:
                raise ValueError("remove_clip requires valid clip_id")
            if len(clips) <= 1:
                raise ValueError("Cannot remove the last clip")
            del clips[patch.clip_id]
        elif patch.op == "set_captions":
            data["captions"].update(patch.value or {})
        elif patch.op == "set_platform_note":
            data["platform"] = str(patch.value)
            data["notes"] = (data.get("notes") or "") + f"\nplatform:{patch.value}"
        else:
            raise ValueError(f"Unsupported op {patch.op}")

    # Re-pack clips preserving timeline order by timeline_in_ms
    ordered = sorted(clips.values(), key=lambda c: c["timeline_in_ms"])
    # Re-pack contiguous timeline after removals/trims
    cursor = 0
    for c in ordered:
        dur = c["source_out_ms"] - c["source_in_ms"]
        c["timeline_in_ms"] = cursor
        c["timeline_out_ms"] = cursor + dur
        cursor += dur
    data["clips"] = ordered
    return validate_edl(data)


def create_chat_session(
    repo: StudioRepo,
    *,
    project_id: str,
    plan_id: str | None = None,
    edl: dict[str, Any] | None = None,
) -> dict[str, Any]:
    if plan_id and not edl:
        plan = repo.get_director_plan(plan_id)
        if not plan:
            raise ValueError("Plan not found")
        edl = json.loads(plan["edl_json"])
    if not edl:
        raise ValueError("edl or plan_id required")
    validate_edl(edl)
    now = utc_now()
    sid = new_id("chat_")
    return repo.insert_chat_session(
        {
            "id": sid,
            "project_id": project_id,
            "plan_id": plan_id,
            "created_at": now,
            "updated_at": now,
            "undo_stack_json": "[]",
            "redo_stack_json": "[]",
            "edl_json": json.dumps(edl),
        }
    )


def chat_apply(
    repo: StudioRepo,
    *,
    session_id: str,
    message: str,
) -> dict[str, Any]:
    session = repo.get_chat_session(session_id)
    if not session:
        raise ValueError("Session not found")
    before = validate_edl(json.loads(session["edl_json"]))
    patches = parse_nl_command(message, before)
    after = apply_patches(before, patches)

    undo = json.loads(session.get("undo_stack_json") or "[]")
    undo.append(before.model_dump())
    repo.update_chat_session(
        session_id,
        edl_json=after.model_dump_json(),
        undo_stack_json=json.dumps(undo),
        redo_stack_json="[]",
        updated_at=utc_now(),
    )
    user_msg = repo.insert_chat_message(
        {
            "id": new_id("msg_"),
            "session_id": session_id,
            "role": "user",
            "content": message,
            "patch_json": None,
            "created_at": utc_now(),
        }
    )
    assistant = repo.insert_chat_message(
        {
            "id": new_id("msg_"),
            "session_id": session_id,
            "role": "assistant",
            "content": f"Applied {len(patches)} patch(es).",
            "patch_json": json.dumps([p.model_dump() for p in patches]),
            "created_at": utc_now(),
        }
    )
    return {
        "session": repo.get_chat_session(session_id),
        "edl": after.model_dump(),
        "patches": [p.model_dump() for p in patches],
        "messages": [user_msg, assistant],
    }


def chat_undo(repo: StudioRepo, session_id: str) -> dict[str, Any]:
    session = repo.get_chat_session(session_id)
    if not session:
        raise ValueError("Session not found")
    undo = json.loads(session.get("undo_stack_json") or "[]")
    redo = json.loads(session.get("redo_stack_json") or "[]")
    if not undo:
        raise ValueError("Nothing to undo")
    current = json.loads(session["edl_json"])
    previous = undo.pop()
    redo.append(current)
    validate_edl(previous)
    repo.update_chat_session(
        session_id,
        edl_json=json.dumps(previous),
        undo_stack_json=json.dumps(undo),
        redo_stack_json=json.dumps(redo),
        updated_at=utc_now(),
    )
    repo.insert_chat_message(
        {
            "id": new_id("msg_"),
            "session_id": session_id,
            "role": "assistant",
            "content": "Undo applied.",
            "patch_json": None,
            "created_at": utc_now(),
        }
    )
    return {"session": repo.get_chat_session(session_id), "edl": previous}


def chat_redo(repo: StudioRepo, session_id: str) -> dict[str, Any]:
    session = repo.get_chat_session(session_id)
    if not session:
        raise ValueError("Session not found")
    undo = json.loads(session.get("undo_stack_json") or "[]")
    redo = json.loads(session.get("redo_stack_json") or "[]")
    if not redo:
        raise ValueError("Nothing to redo")
    current = json.loads(session["edl_json"])
    nxt = redo.pop()
    undo.append(current)
    validate_edl(nxt)
    repo.update_chat_session(
        session_id,
        edl_json=json.dumps(nxt),
        undo_stack_json=json.dumps(undo),
        redo_stack_json=json.dumps(redo),
        updated_at=utc_now(),
    )
    repo.insert_chat_message(
        {
            "id": new_id("msg_"),
            "session_id": session_id,
            "role": "assistant",
            "content": "Redo applied.",
            "patch_json": None,
            "created_at": utc_now(),
        }
    )
    return {"session": repo.get_chat_session(session_id), "edl": nxt}
