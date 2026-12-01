"""Versioned SQLite schema bootstrap for project metadata."""

from __future__ import annotations

import sqlite3
from pathlib import Path

SCHEMA_VERSION = 8

_MIGRATIONS: dict[int, str] = {
    1: """
    CREATE TABLE IF NOT EXISTS schema_meta (
        key TEXT PRIMARY KEY,
        value TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS projects (
        id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'draft',
        root_path TEXT
    );

    CREATE TABLE IF NOT EXISTS assets (
        id TEXT PRIMARY KEY,
        project_id TEXT NOT NULL,
        path TEXT NOT NULL,
        kind TEXT NOT NULL,
        duration_ms INTEGER,
        width INTEGER,
        height INTEGER,
        created_at TEXT NOT NULL,
        FOREIGN KEY (project_id) REFERENCES projects(id)
    );

    CREATE TABLE IF NOT EXISTS jobs (
        id TEXT PRIMARY KEY,
        project_id TEXT,
        type TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'queued',
        progress REAL NOT NULL DEFAULT 0,
        message TEXT,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        FOREIGN KEY (project_id) REFERENCES projects(id)
    );

    CREATE INDEX IF NOT EXISTS idx_assets_project ON assets(project_id);
    CREATE INDEX IF NOT EXISTS idx_jobs_project ON jobs(project_id);
    CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status);
    """,
    2: """
    ALTER TABLE assets ADD COLUMN filename TEXT;
    ALTER TABLE assets ADD COLUMN ext TEXT;
    ALTER TABLE assets ADD COLUMN size_bytes INTEGER;
    ALTER TABLE assets ADD COLUMN fps REAL;
    ALTER TABLE assets ADD COLUMN codec_video TEXT;
    ALTER TABLE assets ADD COLUMN codec_audio TEXT;
    ALTER TABLE assets ADD COLUMN audio_channels INTEGER;
    ALTER TABLE assets ADD COLUMN sample_rate INTEGER;
    ALTER TABLE assets ADD COLUMN color_space TEXT;
    ALTER TABLE assets ADD COLUMN color_transfer TEXT;
    ALTER TABLE assets ADD COLUMN color_primaries TEXT;
    ALTER TABLE assets ADD COLUMN rotation REAL;
    ALTER TABLE assets ADD COLUMN bit_rate INTEGER;
    ALTER TABLE assets ADD COLUMN camera_make TEXT;
    ALTER TABLE assets ADD COLUMN camera_model TEXT;
    ALTER TABLE assets ADD COLUMN metadata_json TEXT;
    ALTER TABLE assets ADD COLUMN proxy_path TEXT;
    ALTER TABLE assets ADD COLUMN proxy_status TEXT DEFAULT 'none';

    CREATE TABLE IF NOT EXISTS job_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        job_id TEXT NOT NULL,
        created_at TEXT NOT NULL,
        level TEXT NOT NULL DEFAULT 'info',
        message TEXT NOT NULL,
        FOREIGN KEY (job_id) REFERENCES jobs(id)
    );

    CREATE TABLE IF NOT EXISTS scenes (
        id TEXT PRIMARY KEY,
        asset_id TEXT NOT NULL,
        project_id TEXT NOT NULL,
        index_num INTEGER NOT NULL,
        start_ms INTEGER NOT NULL,
        end_ms INTEGER NOT NULL,
        created_at TEXT NOT NULL,
        FOREIGN KEY (asset_id) REFERENCES assets(id),
        FOREIGN KEY (project_id) REFERENCES projects(id)
    );

    CREATE TABLE IF NOT EXISTS transcripts (
        id TEXT PRIMARY KEY,
        asset_id TEXT NOT NULL,
        project_id TEXT NOT NULL,
        engine TEXT NOT NULL,
        language TEXT,
        text TEXT NOT NULL,
        segments_json TEXT,
        created_at TEXT NOT NULL,
        FOREIGN KEY (asset_id) REFERENCES assets(id),
        FOREIGN KEY (project_id) REFERENCES projects(id)
    );

    CREATE TABLE IF NOT EXISTS exports (
        id TEXT PRIMARY KEY,
        project_id TEXT NOT NULL,
        output_path TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'queued',
        asset_ids_json TEXT NOT NULL,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        message TEXT,
        FOREIGN KEY (project_id) REFERENCES projects(id)
    );

    ALTER TABLE jobs ADD COLUMN payload_json TEXT;
    ALTER TABLE jobs ADD COLUMN result_json TEXT;
    ALTER TABLE jobs ADD COLUMN cancel_requested INTEGER NOT NULL DEFAULT 0;
    ALTER TABLE jobs ADD COLUMN asset_id TEXT;

    CREATE INDEX IF NOT EXISTS idx_scenes_asset ON scenes(asset_id);
    CREATE INDEX IF NOT EXISTS idx_transcripts_asset ON transcripts(asset_id);
    CREATE INDEX IF NOT EXISTS idx_exports_project ON exports(project_id);
    CREATE INDEX IF NOT EXISTS idx_job_logs_job ON job_logs(job_id);
    """,
    3: """
    CREATE TABLE IF NOT EXISTS edit_decisions (
        id TEXT PRIMARY KEY,
        project_id TEXT NOT NULL,
        asset_id TEXT NOT NULL,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'draft',
        transition TEXT NOT NULL DEFAULT 'cut',
        colour_preset TEXT NOT NULL DEFAULT 'natural',
        burn_captions INTEGER NOT NULL DEFAULT 0,
        soft_captions INTEGER NOT NULL DEFAULT 1,
        target_lufs REAL NOT NULL DEFAULT -14.0,
        target_tp REAL NOT NULL DEFAULT -1.0,
        edl_json TEXT NOT NULL,
        flags_json TEXT,
        caption_path TEXT,
        music_asset_id TEXT,
        ducking_db REAL NOT NULL DEFAULT -10.0,
        FOREIGN KEY (project_id) REFERENCES projects(id),
        FOREIGN KEY (asset_id) REFERENCES assets(id)
    );

    CREATE TABLE IF NOT EXISTS caption_tracks (
        id TEXT PRIMARY KEY,
        project_id TEXT NOT NULL,
        asset_id TEXT NOT NULL,
        language TEXT NOT NULL DEFAULT 'en',
        format TEXT NOT NULL DEFAULT 'srt',
        path TEXT NOT NULL,
        source TEXT NOT NULL DEFAULT 'transcript',
        created_at TEXT NOT NULL,
        FOREIGN KEY (project_id) REFERENCES projects(id),
        FOREIGN KEY (asset_id) REFERENCES assets(id)
    );

    CREATE INDEX IF NOT EXISTS idx_edit_decisions_project ON edit_decisions(project_id);
    CREATE INDEX IF NOT EXISTS idx_caption_tracks_asset ON caption_tracks(asset_id);
    """,
    4: """
    CREATE TABLE IF NOT EXISTS presets (
        id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        builtin INTEGER NOT NULL DEFAULT 0,
        project_id TEXT,
        definition_json TEXT NOT NULL,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        FOREIGN KEY (project_id) REFERENCES projects(id)
    );

    CREATE TABLE IF NOT EXISTS director_plans (
        id TEXT PRIMARY KEY,
        project_id TEXT NOT NULL,
        asset_id TEXT NOT NULL,
        preset_id TEXT,
        provider TEXT NOT NULL DEFAULT 'rule_based',
        platform TEXT,
        style_notes TEXT,
        plan_json TEXT NOT NULL,
        edl_json TEXT NOT NULL,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        FOREIGN KEY (project_id) REFERENCES projects(id),
        FOREIGN KEY (asset_id) REFERENCES assets(id)
    );

    CREATE TABLE IF NOT EXISTS chat_sessions (
        id TEXT PRIMARY KEY,
        project_id TEXT NOT NULL,
        plan_id TEXT,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        undo_stack_json TEXT NOT NULL DEFAULT '[]',
        redo_stack_json TEXT NOT NULL DEFAULT '[]',
        edl_json TEXT NOT NULL,
        FOREIGN KEY (project_id) REFERENCES projects(id),
        FOREIGN KEY (plan_id) REFERENCES director_plans(id)
    );

    CREATE TABLE IF NOT EXISTS chat_messages (
        id TEXT PRIMARY KEY,
        session_id TEXT NOT NULL,
        role TEXT NOT NULL,
        content TEXT NOT NULL,
        patch_json TEXT,
        created_at TEXT NOT NULL,
        FOREIGN KEY (session_id) REFERENCES chat_sessions(id)
    );

    CREATE TABLE IF NOT EXISTS provider_settings (
        id TEXT PRIMARY KEY,
        provider TEXT NOT NULL UNIQUE,
        enabled INTEGER NOT NULL DEFAULT 0,
        consent_external INTEGER NOT NULL DEFAULT 0,
        endpoint TEXT,
        model TEXT,
        has_credential INTEGER NOT NULL DEFAULT 0,
        updated_at TEXT NOT NULL
    );

    -- Editorial quality engine (additive from sibling worktree; separate from director_plans)
    CREATE TABLE IF NOT EXISTS edit_plans (
        id TEXT PRIMARY KEY,
        project_id TEXT NOT NULL,
        style TEXT NOT NULL DEFAULT 'social',
        status TEXT NOT NULL DEFAULT 'planned',
        plan_json TEXT NOT NULL,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        message TEXT,
        FOREIGN KEY (project_id) REFERENCES projects(id)
    );

    CREATE INDEX IF NOT EXISTS idx_presets_builtin ON presets(builtin);
    CREATE INDEX IF NOT EXISTS idx_director_plans_project ON director_plans(project_id);
    CREATE INDEX IF NOT EXISTS idx_chat_sessions_project ON chat_sessions(project_id);
    CREATE INDEX IF NOT EXISTS idx_chat_messages_session ON chat_messages(session_id);
    CREATE INDEX IF NOT EXISTS idx_edit_plans_project ON edit_plans(project_id);
    """,
    5: """
    CREATE TABLE IF NOT EXISTS music_tracks (
        id TEXT PRIMARY KEY,
        project_id TEXT,
        path TEXT NOT NULL,
        title TEXT,
        artist TEXT,
        mood TEXT,
        tempo_bpm REAL,
        duration_ms INTEGER,
        licence_type TEXT NOT NULL,
        licence_notes TEXT,
        owner_attested INTEGER NOT NULL DEFAULT 0,
        beat_map_json TEXT,
        created_at TEXT NOT NULL,
        FOREIGN KEY (project_id) REFERENCES projects(id)
    );

    CREATE TABLE IF NOT EXISTS sfx_assets (
        id TEXT PRIMARY KEY,
        slug TEXT NOT NULL UNIQUE,
        path TEXT NOT NULL,
        kind TEXT NOT NULL,
        licence TEXT NOT NULL DEFAULT 'MIT',
        default_volume REAL NOT NULL DEFAULT 0.35,
        created_at TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS sfx_placements (
        id TEXT PRIMARY KEY,
        project_id TEXT NOT NULL,
        sfx_id TEXT NOT NULL,
        at_ms INTEGER NOT NULL,
        volume REAL NOT NULL DEFAULT 0.35,
        fade_in_ms INTEGER NOT NULL DEFAULT 20,
        fade_out_ms INTEGER NOT NULL DEFAULT 80,
        reason TEXT,
        created_at TEXT NOT NULL,
        FOREIGN KEY (project_id) REFERENCES projects(id),
        FOREIGN KEY (sfx_id) REFERENCES sfx_assets(id)
    );

    CREATE TABLE IF NOT EXISTS motion_templates (
        id TEXT PRIMARY KEY,
        slug TEXT NOT NULL UNIQUE,
        name TEXT NOT NULL,
        engine TEXT NOT NULL,
        definition_json TEXT NOT NULL,
        created_at TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS motion_renders (
        id TEXT PRIMARY KEY,
        project_id TEXT NOT NULL,
        template_id TEXT,
        output_path TEXT NOT NULL,
        preview_path TEXT,
        params_json TEXT NOT NULL,
        created_at TEXT NOT NULL,
        FOREIGN KEY (project_id) REFERENCES projects(id)
    );

    CREATE INDEX IF NOT EXISTS idx_music_project ON music_tracks(project_id);
    CREATE INDEX IF NOT EXISTS idx_sfx_placements_project ON sfx_placements(project_id);
    CREATE INDEX IF NOT EXISTS idx_motion_renders_project ON motion_renders(project_id);
    """,
    6: """
    CREATE TABLE IF NOT EXISTS timelines (
        id TEXT PRIMARY KEY,
        project_id TEXT NOT NULL,
        name TEXT NOT NULL,
        state_json TEXT NOT NULL,
        undo_stack_json TEXT NOT NULL DEFAULT '[]',
        redo_stack_json TEXT NOT NULL DEFAULT '[]',
        edl_json TEXT,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        FOREIGN KEY (project_id) REFERENCES projects(id)
    );

    CREATE TABLE IF NOT EXISTS style_profiles (
        id TEXT PRIMARY KEY,
        project_id TEXT NOT NULL,
        source_asset_id TEXT NOT NULL,
        name TEXT NOT NULL,
        profile_json TEXT NOT NULL,
        owner_attested INTEGER NOT NULL DEFAULT 0,
        created_at TEXT NOT NULL,
        FOREIGN KEY (project_id) REFERENCES projects(id),
        FOREIGN KEY (source_asset_id) REFERENCES assets(id)
    );

    CREATE TABLE IF NOT EXISTS broll_suggestions (
        id TEXT PRIMARY KEY,
        project_id TEXT NOT NULL,
        asset_id TEXT NOT NULL,
        keyword TEXT,
        score REAL NOT NULL DEFAULT 0,
        licence_type TEXT,
        attribution TEXT,
        reason TEXT,
        created_at TEXT NOT NULL,
        FOREIGN KEY (project_id) REFERENCES projects(id),
        FOREIGN KEY (asset_id) REFERENCES assets(id)
    );

    CREATE TABLE IF NOT EXISTS tracking_runs (
        id TEXT PRIMARY KEY,
        project_id TEXT NOT NULL,
        asset_id TEXT NOT NULL,
        engine TEXT NOT NULL,
        capability_json TEXT NOT NULL,
        result_json TEXT NOT NULL,
        created_at TEXT NOT NULL,
        FOREIGN KEY (project_id) REFERENCES projects(id),
        FOREIGN KEY (asset_id) REFERENCES assets(id)
    );

    CREATE INDEX IF NOT EXISTS idx_timelines_project ON timelines(project_id);
    CREATE INDEX IF NOT EXISTS idx_style_profiles_project ON style_profiles(project_id);
    CREATE INDEX IF NOT EXISTS idx_broll_project ON broll_suggestions(project_id);
    CREATE INDEX IF NOT EXISTS idx_tracking_project ON tracking_runs(project_id);
    """,
    7: """
    CREATE TABLE IF NOT EXISTS motorsport_sessions (
        id TEXT PRIMARY KEY,
        project_id TEXT NOT NULL,
        name TEXT NOT NULL,
        mode TEXT NOT NULL DEFAULT 'motorsport',
        preset_id TEXT,
        vehicle_info_json TEXT,
        race_title TEXT,
        plan_json TEXT NOT NULL,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        FOREIGN KEY (project_id) REFERENCES projects(id)
    );

    CREATE TABLE IF NOT EXISTS telemetry_sources (
        id TEXT PRIMARY KEY,
        project_id TEXT NOT NULL,
        path TEXT NOT NULL,
        format TEXT NOT NULL,
        fields_json TEXT NOT NULL,
        sample_count INTEGER NOT NULL DEFAULT 0,
        owner_attested INTEGER NOT NULL DEFAULT 0,
        notes TEXT,
        created_at TEXT NOT NULL,
        FOREIGN KEY (project_id) REFERENCES projects(id)
    );

    CREATE TABLE IF NOT EXISTS multicam_groups (
        id TEXT PRIMARY KEY,
        project_id TEXT NOT NULL,
        name TEXT NOT NULL,
        sync_method TEXT,
        sync_json TEXT NOT NULL,
        edl_json TEXT,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        FOREIGN KEY (project_id) REFERENCES projects(id)
    );

    CREATE TABLE IF NOT EXISTS camera_angles (
        id TEXT PRIMARY KEY,
        project_id TEXT NOT NULL,
        asset_id TEXT NOT NULL,
        tag TEXT NOT NULL,
        multicam_group_id TEXT,
        metadata_json TEXT,
        created_at TEXT NOT NULL,
        FOREIGN KEY (project_id) REFERENCES projects(id),
        FOREIGN KEY (asset_id) REFERENCES assets(id),
        FOREIGN KEY (multicam_group_id) REFERENCES multicam_groups(id)
    );

    CREATE INDEX IF NOT EXISTS idx_motorsport_project ON motorsport_sessions(project_id);
    CREATE INDEX IF NOT EXISTS idx_telemetry_project ON telemetry_sources(project_id);
    CREATE INDEX IF NOT EXISTS idx_multicam_project ON multicam_groups(project_id);
    CREATE INDEX IF NOT EXISTS idx_camera_angles_project ON camera_angles(project_id);
    """,
    8: """
    CREATE TABLE IF NOT EXISTS qa_reports (
        id TEXT PRIMARY KEY,
        project_id TEXT NOT NULL,
        export_id TEXT,
        media_path TEXT NOT NULL,
        status TEXT NOT NULL,
        summary TEXT NOT NULL,
        report_json TEXT NOT NULL,
        auto_fixed_json TEXT,
        created_at TEXT NOT NULL,
        FOREIGN KEY (project_id) REFERENCES projects(id)
    );

    CREATE TABLE IF NOT EXISTS publish_packages (
        id TEXT PRIMARY KEY,
        project_id TEXT NOT NULL,
        export_id TEXT,
        output_dir TEXT NOT NULL,
        files_json TEXT NOT NULL,
        created_at TEXT NOT NULL,
        FOREIGN KEY (project_id) REFERENCES projects(id)
    );

    CREATE INDEX IF NOT EXISTS idx_qa_reports_project ON qa_reports(project_id);
    CREATE INDEX IF NOT EXISTS idx_publish_packages_project ON publish_packages(project_id);
    """,
}


def get_connection(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def _current_version(conn: sqlite3.Connection) -> int:
    try:
        row = conn.execute(
            "SELECT value FROM schema_meta WHERE key = 'schema_version'"
        ).fetchone()
    except sqlite3.OperationalError:
        return 0
    if row is None:
        return 0
    return int(row["value"])


def bootstrap_db(db_path: Path) -> int:
    """Apply pending migrations and return the active schema version."""
    conn = get_connection(db_path)
    try:
        version = _current_version(conn)
        for target in sorted(_MIGRATIONS):
            if target <= version:
                continue
            conn.executescript(_MIGRATIONS[target])
            conn.execute(
                """
                INSERT INTO schema_meta(key, value) VALUES('schema_version', ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value
                """,
                (str(target),),
            )
            conn.commit()
            version = target
        return version
    finally:
        conn.close()
