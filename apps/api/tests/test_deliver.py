"""Phase 8 QA / publish / optimize tests."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.services.subprocess_util import require_binary, run_argv


def _make_video(path: Path) -> Path:
    ffmpeg = require_binary("ffmpeg")
    result = run_argv(
        [
            ffmpeg,
            "-y",
            "-f",
            "lavfi",
            "-i",
            "testsrc=size=1280x720:rate=30",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:sample_rate=44100",
            "-t",
            "1.5",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            str(path),
        ],
        timeout=60.0,
    )
    assert result.code == 0 and path.exists(), result.stderr
    return path


def test_qa_report_on_media(client: TestClient, tmp_path: Path):
    proj = client.post("/projects", json={"name": "QA Proj"}).json()["project"]
    media = _make_video(tmp_path / "out.mp4")
    # Sidecar captions so caption check runs
    (tmp_path / "out.srt").write_text(
        "1\n00:00:00,000 --> 00:00:01,000\nHello world caption line that is fairly long for safe-area heuristic\n",
        encoding="utf-8",
    )

    res = client.post(
        f"/projects/{proj['id']}/qa/run",
        json={
            "media_path": str(media),
            "expected_aspect": "16:9",
            "expected_min_duration_ms": 500,
            "auto_fix": True,
        },
    )
    assert res.status_code == 200, res.text
    body = res.json()
    report = body["report"]
    assert report["honesty"]
    ids = {c["id"]: c for c in report["checks"]}
    assert ids["decode"]["ran"] is True
    assert ids["decode"]["status"] in {"pass", "fail"}
    assert ids["probe"]["ran"] is True
    assert ids["audio_presence"]["ran"] is True
    assert ids["caption_safe_area"]["ran"] is True
    # Skipped checks must be explicit when they occur — none expected here for core set
    assert "status" in report
    assert "QA status:" in body["summary"]
    assert Path(report["report_path"]).is_file()
    assert Path(report["summary_path"]).is_file()

    listed = client.get(f"/projects/{proj['id']}/qa")
    assert listed.status_code == 200
    assert len(listed.json()["reports"]) >= 1


def test_qa_skips_captions_when_absent(client: TestClient, tmp_path: Path):
    proj = client.post("/projects", json={"name": "QA Skip"}).json()["project"]
    media = _make_video(tmp_path / "plain.mp4")
    res = client.post(
        f"/projects/{proj['id']}/qa/run",
        json={"media_path": str(media)},
    )
    assert res.status_code == 200
    caps = next(c for c in res.json()["report"]["checks"] if c["id"] == "caption_safe_area")
    assert caps["status"] == "skipped"
    assert caps["ran"] is False


def test_publish_assistant_never_autopublishes(client: TestClient, tmp_path: Path):
    proj = client.post("/projects", json={"name": "Publish Me"}).json()["project"]
    media = _make_video(tmp_path / "export.mp4")
    # Create export row via sync export of imported asset
    imported = client.post(
        f"/projects/{proj['id']}/import",
        json={"paths": [str(media)]},
    ).json()["imported"][0]
    exported = client.post(
        f"/projects/{proj['id']}/export",
        json={"asset_ids": [imported["id"]], "sync": True},
    )
    assert exported.status_code == 200, exported.text
    export_id = exported.json()["export"]["id"]

    prep = client.post(
        f"/projects/{proj['id']}/publish/prepare",
        json={
            "export_id": export_id,
            "title_hint": "Race Day",
            "platform": "youtube",
            "include_hashtags": True,
        },
    )
    assert prep.status_code == 200, prep.text
    body = prep.json()
    assert body["auto_publish"] is False
    assert Path(body["output_dir"]).is_dir()
    names = {Path(p).name for p in body["files"]}
    assert "title.txt" in names
    assert "description.txt" in names
    assert "hashtags.txt" in names
    assert "chapters.txt" in names
    assert "thumbnail.txt" in names
    assert "cta.txt" in names
    assert "credits.txt" in names
    assert "README_PUBLISH.txt" in names
    readme = (Path(body["output_dir"]) / "README_PUBLISH.txt").read_text(encoding="utf-8")
    assert "NEVER auto-publishes" in readme


def test_optimize_diagnostics_and_cleanup_safe(client: TestClient, tmp_path: Path, monkeypatch):
    diag = client.get("/optimize/diagnostics")
    assert diag.status_code == 200
    body = diag.json()
    assert body["cleanup_policy"]["deletes_originals"] is False
    assert "preferred_encoder" in body
    assert "concurrency" in body

    # Point data dirs at tmp via env already set by conftest — create a proxy file
    from app import config as config

    proxy = config.PROXIES_DIR / "junk.bin"
    proxy.parent.mkdir(parents=True, exist_ok=True)
    proxy.write_bytes(b"cache")

    dry = client.post("/optimize/cleanup", json={"dry_run": True, "include_proxies": True})
    assert dry.status_code == 200
    assert dry.json()["deleted_originals"] is False
    assert dry.json()["dry_run"] is True
    assert proxy.exists()

    wet = client.post("/optimize/cleanup", json={"dry_run": False, "include_proxies": True})
    assert wet.status_code == 200
    assert wet.json()["deleted_exports"] is False
    assert wet.json()["deleted_originals"] is False
