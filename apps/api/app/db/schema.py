"""Versioned SQLite schema bootstrap for project metadata."""

from __future__ import annotations

import sqlite3
from pathlib import Path

SCHEMA_VERSION = 3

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
