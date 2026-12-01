"""SQLite schema bootstrap tests."""

from __future__ import annotations

from pathlib import Path

from app.db import SCHEMA_VERSION, bootstrap_db, get_connection


def test_bootstrap_creates_tables(tmp_path: Path):
    db = tmp_path / "studio.db"
    version = bootstrap_db(db)
    assert version == SCHEMA_VERSION == 8
    conn = get_connection(db)
    try:
        tables = {
            row["name"]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        assert "schema_meta" in tables
        assert "projects" in tables
        assert "assets" in tables
        assert "jobs" in tables
        assert "job_logs" in tables
        assert "scenes" in tables
        assert "transcripts" in tables
        assert "exports" in tables
        assert "edit_decisions" in tables
        assert "caption_tracks" in tables
        assert "presets" in tables
        assert "director_plans" in tables
        assert "chat_sessions" in tables
        assert "edit_plans" in tables
        assert "music_tracks" in tables
        assert "sfx_assets" in tables
        assert "sfx_placements" in tables
        assert "motion_templates" in tables
        assert "motion_renders" in tables
        assert "timelines" in tables
        assert "style_profiles" in tables
        assert "broll_suggestions" in tables
        assert "tracking_runs" in tables
        assert "motorsport_sessions" in tables
        assert "telemetry_sources" in tables
        assert "multicam_groups" in tables
        assert "camera_angles" in tables
        assert "qa_reports" in tables
        assert "publish_packages" in tables
        row = conn.execute(
            "SELECT value FROM schema_meta WHERE key='schema_version'"
        ).fetchone()
        assert int(row["value"]) == SCHEMA_VERSION
    finally:
        conn.close()


def test_bootstrap_idempotent(tmp_path: Path):
    db = tmp_path / "studio.db"
    assert bootstrap_db(db) == SCHEMA_VERSION
    assert bootstrap_db(db) == SCHEMA_VERSION
