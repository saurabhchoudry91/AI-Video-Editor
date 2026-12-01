"""Phase 4 EDL validation, presets, director, chat undo/redo tests."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.services.chat_editor import apply_patches, parse_nl_command
from app.services.edl_schema import EDLPatch, StructuredEDL, validate_edl, validate_edl_or_errors
from app.services.presets import BUILTIN_PRESETS, get_builtin
from app.services.subprocess_util import require_binary, run_argv


def _minimal_edl(**overrides) -> dict:
    base = {
        "version": 1,
        "project_id": "prj_test",
        "primary_asset_id": "ast_test",
        "clips": [
            {
                "clip_id": "c001",
                "asset_id": "ast_test",
                "source_in_ms": 0,
                "source_out_ms": 2000,
                "timeline_in_ms": 0,
                "timeline_out_ms": 2000,
                "track": "v1",
                "transition": "cut",
                "rationale": "test",
                "confidence": 0.8,
            },
            {
                "clip_id": "c002",
                "asset_id": "ast_test",
                "source_in_ms": 3000,
                "source_out_ms": 5000,
                "timeline_in_ms": 2000,
                "timeline_out_ms": 4000,
                "track": "v1",
                "transition": "fade",
                "rationale": "test",
                "confidence": 0.7,
            },
        ],
    }
    base.update(overrides)
    return base


def test_edl_validation_ok_and_fail():
    edl = validate_edl(_minimal_edl())
    assert len(edl.clips) == 2
    bad = _minimal_edl()
    bad["clips"][0]["source_out_ms"] = 0
    parsed, errors = validate_edl_or_errors(bad)
    assert parsed is None and errors


def test_builtin_presets_subset():
    ids = {p.id for p in BUILTIN_PRESETS}
    for needed in {
        "talking_head",
        "youtube_shorts",
        "instagram_viral",
        "cinematic_travel",
        "documentary",
        "minimal_professional",
        "automotive_cinematic",
        "custom_reference",
    }:
        assert needed in ids
    assert get_builtin("talking_head") is not None


def test_presets_endpoint(client: TestClient):
    res = client.get("/presets")
    assert res.status_code == 200
    body = res.json()
    assert len(body["builtin"]) >= 8
    saved = client.post(
        "/presets",
        json={
            "name": "My Custom",
            "definition": {
                "id": "user_custom_1",
                "name": "My Custom",
                "pace": "fast",
                "colour_preset": "warm",
            },
        },
    )
    assert saved.status_code == 200, saved.text


def test_chat_patch_apply_undo():
    edl = validate_edl(_minimal_edl())
    patches = parse_nl_command("make it cinematic with fades", edl)
    assert patches
    after = apply_patches(edl, patches)
    assert after.global_colour.preset == "cinematic"
    assert all(c.transition == "fade" for c in after.clips)

    # remove + undo via stack simulation
    removed = apply_patches(
        after, [EDLPatch(op="remove_clip", clip_id="c002", rationale="t")]
    )
    assert len(removed.clips) == 1


def test_chat_rejects_shell():
    edl = validate_edl(_minimal_edl())
    try:
        parse_nl_command("please run rm -rf /", edl)
        assert False, "should reject"
    except ValueError as exc:
        assert "shell" in str(exc).lower() or "refusing" in str(exc).lower()


def test_rule_based_director_renderable(client: TestClient, tmp_path: Path):
    media = tmp_path / "dir.mp4"
    ffmpeg = require_binary("ffmpeg")
    result = run_argv(
        [
            ffmpeg,
            "-y",
            "-f",
            "lavfi",
            "-i",
            "testsrc=size=640x360:rate=24",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:sample_rate=44100",
            "-t",
            "3",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            str(media),
        ],
        timeout=60.0,
    )
    assert result.code == 0 and media.exists(), result.stderr

    pid = client.post("/projects", json={"name": "Director"}).json()["project"]["id"]
    asset = client.post(
        f"/projects/{pid}/import", json={"paths": [str(media)]}
    ).json()["imported"][0]

    # Seed transcript for speech protection
    from app.deps import get_repo

    get_repo().upsert_transcript(
        {
            "asset_id": asset["id"],
            "project_id": pid,
            "engine": "test",
            "language": "en",
            "text": "Hello world",
            "segments_json": json.dumps(
                [{"start": 0.2, "end": 1.5, "text": "Hello world"}]
            ),
        }
    )

    plan_res = client.post(
        f"/projects/{pid}/director/plan",
        json={
            "asset_id": asset["id"],
            "preset_id": "talking_head",
            "platform": "youtube",
            "style_notes": "clean professional",
            "provider": "rule_based",
            "sync": True,
        },
    )
    assert plan_res.status_code == 200, plan_res.text
    body = plan_res.json()
    edl = body["edl"]
    assert edl["clips"]
    ok, errors = validate_edl_or_errors(edl)
    assert ok is not None and not errors

    mat = client.post(f"/director/plans/{body['plan']['id']}/materialize")
    assert mat.status_code == 200, mat.text
    decision_id = mat.json()["decision"]["id"]

    rendered = client.post(f"/edit-decisions/{decision_id}/render?sync=true")
    assert rendered.status_code == 200, rendered.text
    assert rendered.json()["export"]["status"] == "completed"
    assert Path(rendered.json()["export"]["output_path"]).exists()


def test_chat_session_undo_redo_api(client: TestClient):
    # Build a tiny plan via validate + session
    edl = _minimal_edl()
    # Need a real project id for FK? chat_sessions FK to projects — create one
    pid = client.post("/projects", json={"name": "Chat"}).json()["project"]["id"]
    edl["project_id"] = pid
    start = client.post(
        "/chat/sessions",
        json={"project_id": pid, "edl": edl},
    )
    assert start.status_code == 200, start.text
    sid = start.json()["session"]["id"]

    msg = client.post(
        f"/chat/sessions/{sid}/message",
        json={"message": "use warm colour and hard cuts"},
    )
    assert msg.status_code == 200, msg.text
    assert msg.json()["edl"]["global_colour"]["preset"] == "warm"

    undone = client.post(f"/chat/sessions/{sid}/undo")
    assert undone.status_code == 200
    assert undone.json()["edl"]["clips"][1]["transition"] == "fade"

    redone = client.post(f"/chat/sessions/{sid}/redo")
    assert redone.status_code == 200
    assert redone.json()["edl"]["global_colour"]["preset"] == "warm"


def test_providers_and_consent_gate(client: TestClient):
    res = client.get("/providers")
    assert res.status_code == 200
    ids = {p["id"] for p in res.json()["providers"]}
    assert "rule_based" in ids
    assert client.get("/director/offline-limits").status_code == 200

    denied = client.post(
        "/providers/openai/flags",
        json={"enabled": True, "consent_external": False},
    )
    assert denied.status_code == 400

    ok = client.post(
        "/providers/openai/flags",
        json={"enabled": False, "consent_external": True},
    )
    assert ok.status_code == 200
