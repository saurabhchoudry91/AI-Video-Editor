"""SQLite repository helpers for projects, assets, jobs, scenes, transcripts, exports."""

from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.db.schema import get_connection


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def new_id(prefix: str = "") -> str:
    return f"{prefix}{uuid.uuid4().hex}" if prefix else uuid.uuid4().hex


def row_to_dict(row: sqlite3.Row | None) -> dict[str, Any] | None:
    if row is None:
        return None
    return dict(row)


class StudioRepo:
    def __init__(self, db_path: Path):
        self.db_path = db_path

    def connect(self) -> sqlite3.Connection:
        return get_connection(self.db_path)

    # --- projects ---
    def create_project(self, name: str, root_path: str | None = None) -> dict[str, Any]:
        pid = new_id("prj_")
        now = utc_now()
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO projects(id, name, created_at, updated_at, status, root_path)
                VALUES (?, ?, ?, ?, 'draft', ?)
                """,
                (pid, name, now, now, root_path),
            )
            conn.commit()
        return self.get_project(pid)  # type: ignore[return-value]

    def list_projects(self) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM projects ORDER BY updated_at DESC"
            ).fetchall()
        return [dict(r) for r in rows]

    def get_project(self, project_id: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM projects WHERE id = ?", (project_id,)
            ).fetchone()
        return row_to_dict(row)

    def update_project(
        self,
        project_id: str,
        *,
        name: str | None = None,
        status: str | None = None,
        root_path: str | None = None,
    ) -> dict[str, Any] | None:
        project = self.get_project(project_id)
        if not project:
            return None
        fields: dict[str, Any] = {"updated_at": utc_now()}
        if name is not None:
            fields["name"] = name
        if status is not None:
            fields["status"] = status
        if root_path is not None:
            fields["root_path"] = root_path
        assignments = ", ".join(f"{k} = ?" for k in fields)
        values = list(fields.values()) + [project_id]
        with self.connect() as conn:
            conn.execute(
                f"UPDATE projects SET {assignments} WHERE id = ?",
                values,
            )
            conn.commit()
        return self.get_project(project_id)

    def touch_project(self, project_id: str) -> None:
        with self.connect() as conn:
            conn.execute(
                "UPDATE projects SET updated_at = ? WHERE id = ?",
                (utc_now(), project_id),
            )
            conn.commit()

    # --- assets ---
    def insert_asset(self, data: dict[str, Any]) -> dict[str, Any]:
        cols = [
            "id",
            "project_id",
            "path",
            "kind",
            "filename",
            "ext",
            "size_bytes",
            "duration_ms",
            "width",
            "height",
            "fps",
            "codec_video",
            "codec_audio",
            "audio_channels",
            "sample_rate",
            "color_space",
            "color_transfer",
            "color_primaries",
            "rotation",
            "bit_rate",
            "camera_make",
            "camera_model",
            "metadata_json",
            "proxy_path",
            "proxy_status",
            "created_at",
        ]
        values = [data.get(c) for c in cols]
        placeholders = ", ".join("?" for _ in cols)
        with self.connect() as conn:
            conn.execute(
                f"INSERT INTO assets({', '.join(cols)}) VALUES ({placeholders})",
                values,
            )
            conn.commit()
        self.touch_project(data["project_id"])
        return self.get_asset(data["id"])  # type: ignore[return-value]

    def get_asset(self, asset_id: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM assets WHERE id = ?", (asset_id,)
            ).fetchone()
        return row_to_dict(row)

    def list_assets(self, project_id: str) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM assets WHERE project_id = ? ORDER BY created_at DESC",
                (project_id,),
            ).fetchall()
        return [dict(r) for r in rows]

    def update_asset(self, asset_id: str, **fields: Any) -> dict[str, Any] | None:
        if not fields:
            return self.get_asset(asset_id)
        cols = ", ".join(f"{k} = ?" for k in fields)
        with self.connect() as conn:
            conn.execute(
                f"UPDATE assets SET {cols} WHERE id = ?",
                [*fields.values(), asset_id],
            )
            conn.commit()
        return self.get_asset(asset_id)

    # --- jobs ---
    def create_job(
        self,
        *,
        job_type: str,
        project_id: str | None = None,
        asset_id: str | None = None,
        payload: dict[str, Any] | None = None,
        message: str | None = None,
    ) -> dict[str, Any]:
        jid = new_id("job_")
        now = utc_now()
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO jobs(
                    id, project_id, asset_id, type, status, progress, message,
                    created_at, updated_at, payload_json, cancel_requested
                ) VALUES (?, ?, ?, ?, 'queued', 0, ?, ?, ?, ?, 0)
                """,
                (
                    jid,
                    project_id,
                    asset_id,
                    job_type,
                    message,
                    now,
                    now,
                    json.dumps(payload or {}),
                ),
            )
            conn.commit()
        return self.get_job(jid)  # type: ignore[return-value]

    def get_job(self, job_id: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
        return row_to_dict(row)

    def list_jobs(self, project_id: str | None = None) -> list[dict[str, Any]]:
        with self.connect() as conn:
            if project_id:
                rows = conn.execute(
                    "SELECT * FROM jobs WHERE project_id = ? ORDER BY created_at DESC",
                    (project_id,),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM jobs ORDER BY created_at DESC LIMIT 100"
                ).fetchall()
        return [dict(r) for r in rows]

    def update_job(self, job_id: str, **fields: Any) -> dict[str, Any] | None:
        fields = {**fields, "updated_at": utc_now()}
        if "result" in fields:
            fields["result_json"] = json.dumps(fields.pop("result"))
        if "payload" in fields:
            fields["payload_json"] = json.dumps(fields.pop("payload"))
        cols = ", ".join(f"{k} = ?" for k in fields)
        with self.connect() as conn:
            conn.execute(
                f"UPDATE jobs SET {cols} WHERE id = ?",
                [*fields.values(), job_id],
            )
            conn.commit()
        return self.get_job(job_id)

    def add_job_log(self, job_id: str, message: str, level: str = "info") -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO job_logs(job_id, created_at, level, message)
                VALUES (?, ?, ?, ?)
                """,
                (job_id, utc_now(), level, message),
            )
            conn.commit()

    def list_job_logs(self, job_id: str) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM job_logs WHERE job_id = ? ORDER BY id ASC",
                (job_id,),
            ).fetchall()
        return [dict(r) for r in rows]

    def request_cancel(self, job_id: str) -> dict[str, Any] | None:
        return self.update_job(job_id, cancel_requested=1, message="Cancel requested")

    def is_cancel_requested(self, job_id: str) -> bool:
        job = self.get_job(job_id)
        return bool(job and job.get("cancel_requested"))

    # --- scenes / transcripts / exports ---
    def replace_scenes(
        self, project_id: str, asset_id: str, scenes: list[dict[str, Any]]
    ) -> list[dict[str, Any]]:
        now = utc_now()
        with self.connect() as conn:
            conn.execute("DELETE FROM scenes WHERE asset_id = ?", (asset_id,))
            for scene in scenes:
                conn.execute(
                    """
                    INSERT INTO scenes(
                        id, asset_id, project_id, index_num, start_ms, end_ms, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        new_id("scn_"),
                        asset_id,
                        project_id,
                        scene["index_num"],
                        scene["start_ms"],
                        scene["end_ms"],
                        now,
                    ),
                )
            conn.commit()
        return self.list_scenes(asset_id)

    def list_scenes(self, asset_id: str) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM scenes WHERE asset_id = ? ORDER BY index_num ASC",
                (asset_id,),
            ).fetchall()
        return [dict(r) for r in rows]

    def upsert_transcript(self, data: dict[str, Any]) -> dict[str, Any]:
        tid = data.get("id") or new_id("tr_")
        with self.connect() as conn:
            conn.execute("DELETE FROM transcripts WHERE asset_id = ?", (data["asset_id"],))
            conn.execute(
                """
                INSERT INTO transcripts(
                    id, asset_id, project_id, engine, language, text,
                    segments_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    tid,
                    data["asset_id"],
                    data["project_id"],
                    data["engine"],
                    data.get("language"),
                    data["text"],
                    data.get("segments_json"),
                    data.get("created_at") or utc_now(),
                ),
            )
            conn.commit()
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM transcripts WHERE id = ?", (tid,)
            ).fetchone()
        return dict(row)

    def get_transcript(self, asset_id: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM transcripts WHERE asset_id = ? ORDER BY created_at DESC LIMIT 1",
                (asset_id,),
            ).fetchone()
        return row_to_dict(row)

    def create_export(self, data: dict[str, Any]) -> dict[str, Any]:
        eid = data.get("id") or new_id("exp_")
        now = utc_now()
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO exports(
                    id, project_id, output_path, status, asset_ids_json,
                    created_at, updated_at, message
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    eid,
                    data["project_id"],
                    data["output_path"],
                    data.get("status", "queued"),
                    json.dumps(data["asset_ids"]),
                    now,
                    now,
                    data.get("message"),
                ),
            )
            conn.commit()
        return self.get_export(eid)  # type: ignore[return-value]

    def get_export(self, export_id: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM exports WHERE id = ?", (export_id,)
            ).fetchone()
        return row_to_dict(row)

    def list_exports(self, project_id: str) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM exports WHERE project_id = ? ORDER BY created_at DESC",
                (project_id,),
            ).fetchall()
        return [dict(r) for r in rows]

    def update_export(self, export_id: str, **fields: Any) -> dict[str, Any] | None:
        fields = {**fields, "updated_at": utc_now()}
        cols = ", ".join(f"{k} = ?" for k in fields)
        with self.connect() as conn:
            conn.execute(
                f"UPDATE exports SET {cols} WHERE id = ?",
                [*fields.values(), export_id],
            )
            conn.commit()
        return self.get_export(export_id)

    # --- edit decisions / captions (Phase 3) ---
    def upsert_edit_decision(self, data: dict[str, Any]) -> dict[str, Any]:
        eid = data["id"]
        cols = [
            "id",
            "project_id",
            "asset_id",
            "created_at",
            "updated_at",
            "status",
            "transition",
            "colour_preset",
            "burn_captions",
            "soft_captions",
            "target_lufs",
            "target_tp",
            "edl_json",
            "flags_json",
            "caption_path",
            "music_asset_id",
            "ducking_db",
        ]
        # Replace prior ready decisions for same asset (keep history optional later)
        with self.connect() as conn:
            conn.execute(
                "DELETE FROM edit_decisions WHERE asset_id = ? AND status IN ('draft','ready')",
                (data["asset_id"],),
            )
            placeholders = ", ".join("?" for _ in cols)
            conn.execute(
                f"INSERT INTO edit_decisions({', '.join(cols)}) VALUES ({placeholders})",
                [data.get(c) for c in cols],
            )
            conn.commit()
        return self.get_edit_decision(eid)  # type: ignore[return-value]

    def get_edit_decision(self, decision_id: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM edit_decisions WHERE id = ?", (decision_id,)
            ).fetchone()
        return row_to_dict(row)

    def list_edit_decisions(self, project_id: str) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM edit_decisions WHERE project_id = ? ORDER BY created_at DESC",
                (project_id,),
            ).fetchall()
        return [dict(r) for r in rows]

    def latest_edit_decision(self, asset_id: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute(
                """
                SELECT * FROM edit_decisions
                WHERE asset_id = ?
                ORDER BY created_at DESC LIMIT 1
                """,
                (asset_id,),
            ).fetchone()
        return row_to_dict(row)

    def update_edit_decision(
        self, decision_id: str, **fields: Any
    ) -> dict[str, Any] | None:
        fields = {**fields, "updated_at": utc_now()}
        cols = ", ".join(f"{k} = ?" for k in fields)
        with self.connect() as conn:
            conn.execute(
                f"UPDATE edit_decisions SET {cols} WHERE id = ?",
                [*fields.values(), decision_id],
            )
            conn.commit()
        return self.get_edit_decision(decision_id)

    def insert_caption_track(self, data: dict[str, Any]) -> dict[str, Any]:
        cols = [
            "id",
            "project_id",
            "asset_id",
            "language",
            "format",
            "path",
            "source",
            "created_at",
        ]
        with self.connect() as conn:
            # Replace only the same language+format track so SRT and ASS can coexist.
            conn.execute(
                "DELETE FROM caption_tracks WHERE asset_id = ? AND language = ? AND format = ?",
                (
                    data["asset_id"],
                    data.get("language") or "en",
                    data.get("format") or "srt",
                ),
            )
            placeholders = ", ".join("?" for _ in cols)
            conn.execute(
                f"INSERT INTO caption_tracks({', '.join(cols)}) VALUES ({placeholders})",
                [data.get(c) for c in cols],
            )
            conn.commit()
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM caption_tracks WHERE id = ?", (data["id"],)
            ).fetchone()
        return dict(row)

    def list_caption_tracks(self, asset_id: str) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM caption_tracks WHERE asset_id = ? ORDER BY created_at DESC",
                (asset_id,),
            ).fetchall()
        return [dict(r) for r in rows]

    # --- Phase 4: presets / director / chat ---
    def insert_preset(self, data: dict[str, Any]) -> dict[str, Any]:
        cols = [
            "id",
            "name",
            "builtin",
            "project_id",
            "definition_json",
            "created_at",
            "updated_at",
        ]
        with self.connect() as conn:
            placeholders = ", ".join("?" for _ in cols)
            conn.execute(
                f"INSERT INTO presets({', '.join(cols)}) VALUES ({placeholders})",
                [data.get(c) for c in cols],
            )
            conn.commit()
        return self.get_preset(data["id"])  # type: ignore[return-value]

    def get_preset(self, preset_id: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM presets WHERE id = ?", (preset_id,)
            ).fetchone()
        return row_to_dict(row)

    def list_presets(self, project_id: str | None = None) -> list[dict[str, Any]]:
        with self.connect() as conn:
            if project_id:
                rows = conn.execute(
                    """
                    SELECT * FROM presets
                    WHERE builtin = 1 OR project_id = ?
                    ORDER BY builtin DESC, name ASC
                    """,
                    (project_id,),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM presets ORDER BY builtin DESC, name ASC"
                ).fetchall()
        return [dict(r) for r in rows]

    def insert_director_plan(self, data: dict[str, Any]) -> dict[str, Any]:
        cols = [
            "id",
            "project_id",
            "asset_id",
            "preset_id",
            "provider",
            "platform",
            "style_notes",
            "plan_json",
            "edl_json",
            "created_at",
            "updated_at",
        ]
        with self.connect() as conn:
            placeholders = ", ".join("?" for _ in cols)
            conn.execute(
                f"INSERT INTO director_plans({', '.join(cols)}) VALUES ({placeholders})",
                [data.get(c) for c in cols],
            )
            conn.commit()
        return self.get_director_plan(data["id"])  # type: ignore[return-value]

    def get_director_plan(self, plan_id: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM director_plans WHERE id = ?", (plan_id,)
            ).fetchone()
        return row_to_dict(row)

    def list_director_plans(self, project_id: str) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM director_plans
                WHERE project_id = ?
                ORDER BY created_at DESC
                """,
                (project_id,),
            ).fetchall()
        return [dict(r) for r in rows]

    def insert_chat_session(self, data: dict[str, Any]) -> dict[str, Any]:
        cols = [
            "id",
            "project_id",
            "plan_id",
            "created_at",
            "updated_at",
            "undo_stack_json",
            "redo_stack_json",
            "edl_json",
        ]
        with self.connect() as conn:
            placeholders = ", ".join("?" for _ in cols)
            conn.execute(
                f"INSERT INTO chat_sessions({', '.join(cols)}) VALUES ({placeholders})",
                [data.get(c) for c in cols],
            )
            conn.commit()
        return self.get_chat_session(data["id"])  # type: ignore[return-value]

    def get_chat_session(self, session_id: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM chat_sessions WHERE id = ?", (session_id,)
            ).fetchone()
        return row_to_dict(row)

    def update_chat_session(self, session_id: str, **fields: Any) -> dict[str, Any] | None:
        cols = ", ".join(f"{k} = ?" for k in fields)
        with self.connect() as conn:
            conn.execute(
                f"UPDATE chat_sessions SET {cols} WHERE id = ?",
                [*fields.values(), session_id],
            )
            conn.commit()
        return self.get_chat_session(session_id)

    def insert_chat_message(self, data: dict[str, Any]) -> dict[str, Any]:
        cols = ["id", "session_id", "role", "content", "patch_json", "created_at"]
        with self.connect() as conn:
            placeholders = ", ".join("?" for _ in cols)
            conn.execute(
                f"INSERT INTO chat_messages({', '.join(cols)}) VALUES ({placeholders})",
                [data.get(c) for c in cols],
            )
            conn.commit()
            row = conn.execute(
                "SELECT * FROM chat_messages WHERE id = ?", (data["id"],)
            ).fetchone()
        return dict(row)

    def list_chat_messages(self, session_id: str) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM chat_messages
                WHERE session_id = ?
                ORDER BY created_at ASC
                """,
                (session_id,),
            ).fetchall()
        return [dict(r) for r in rows]

    # --- Editorial edit_plans (sibling quality engine, additive) ---
    def create_edit_plan(self, data: dict[str, Any]) -> dict[str, Any]:
        eid = data.get("id") or new_id("epl_")
        now = utc_now()
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO edit_plans(
                    id, project_id, style, status, plan_json,
                    created_at, updated_at, message
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    eid,
                    data["project_id"],
                    data.get("style", "social"),
                    data.get("status", "planned"),
                    data["plan_json"]
                    if isinstance(data.get("plan_json"), str)
                    else json.dumps(data.get("plan") or data.get("plan_json") or {}),
                    data.get("created_at") or now,
                    data.get("updated_at") or now,
                    data.get("message"),
                ),
            )
            conn.commit()
        return self.get_edit_plan(eid)  # type: ignore[return-value]

    def get_edit_plan(self, plan_id: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM edit_plans WHERE id = ?", (plan_id,)
            ).fetchone()
        return row_to_dict(row)

    def list_edit_plans(self, project_id: str) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM edit_plans
                WHERE project_id = ?
                ORDER BY created_at DESC
                """,
                (project_id,),
            ).fetchall()
        return [dict(r) for r in rows]

    def update_edit_plan(self, plan_id: str, **fields: Any) -> dict[str, Any] | None:
        fields = {**fields, "updated_at": utc_now()}
        if "plan" in fields and "plan_json" not in fields:
            fields["plan_json"] = json.dumps(fields.pop("plan"))
        cols = ", ".join(f"{k} = ?" for k in fields)
        with self.connect() as conn:
            conn.execute(
                f"UPDATE edit_plans SET {cols} WHERE id = ?",
                [*fields.values(), plan_id],
            )
            conn.commit()
        return self.get_edit_plan(plan_id)

    # --- Phase 5: music / sfx / motion ---
    def insert_music_track(self, data: dict[str, Any]) -> dict[str, Any]:
        cols = [
            "id",
            "project_id",
            "path",
            "title",
            "artist",
            "mood",
            "tempo_bpm",
            "duration_ms",
            "licence_type",
            "licence_notes",
            "owner_attested",
            "beat_map_json",
            "created_at",
        ]
        with self.connect() as conn:
            placeholders = ", ".join("?" for _ in cols)
            conn.execute(
                f"INSERT INTO music_tracks({', '.join(cols)}) VALUES ({placeholders})",
                [data.get(c) for c in cols],
            )
            conn.commit()
        return self.get_music_track(data["id"])  # type: ignore[return-value]

    def get_music_track(self, track_id: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM music_tracks WHERE id = ?", (track_id,)
            ).fetchone()
        return row_to_dict(row)

    def list_music_tracks(self, project_id: str | None = None) -> list[dict[str, Any]]:
        with self.connect() as conn:
            if project_id:
                rows = conn.execute(
                    """
                    SELECT * FROM music_tracks
                    WHERE project_id IS NULL OR project_id = ?
                    ORDER BY created_at DESC
                    """,
                    (project_id,),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM music_tracks ORDER BY created_at DESC"
                ).fetchall()
        return [dict(r) for r in rows]

    def insert_sfx_asset(self, data: dict[str, Any]) -> dict[str, Any]:
        cols = [
            "id",
            "slug",
            "path",
            "kind",
            "licence",
            "default_volume",
            "created_at",
        ]
        with self.connect() as conn:
            placeholders = ", ".join("?" for _ in cols)
            conn.execute(
                f"INSERT INTO sfx_assets({', '.join(cols)}) VALUES ({placeholders})",
                [data.get(c) for c in cols],
            )
            conn.commit()
        return self.get_sfx_by_slug(data["slug"])  # type: ignore[return-value]

    def get_sfx_by_slug(self, slug: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM sfx_assets WHERE slug = ?", (slug,)
            ).fetchone()
        return row_to_dict(row)

    def list_sfx_assets(self) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM sfx_assets ORDER BY kind, slug"
            ).fetchall()
        return [dict(r) for r in rows]

    def insert_sfx_placement(self, data: dict[str, Any]) -> dict[str, Any]:
        cols = [
            "id",
            "project_id",
            "sfx_id",
            "at_ms",
            "volume",
            "fade_in_ms",
            "fade_out_ms",
            "reason",
            "created_at",
        ]
        with self.connect() as conn:
            placeholders = ", ".join("?" for _ in cols)
            conn.execute(
                f"INSERT INTO sfx_placements({', '.join(cols)}) VALUES ({placeholders})",
                [data.get(c) for c in cols],
            )
            conn.commit()
            row = conn.execute(
                "SELECT * FROM sfx_placements WHERE id = ?", (data["id"],)
            ).fetchone()
        return dict(row)

    def list_sfx_placements(self, project_id: str) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM sfx_placements
                WHERE project_id = ?
                ORDER BY at_ms ASC
                """,
                (project_id,),
            ).fetchall()
        return [dict(r) for r in rows]

    def insert_motion_template(self, data: dict[str, Any]) -> dict[str, Any]:
        cols = ["id", "slug", "name", "engine", "definition_json", "created_at"]
        with self.connect() as conn:
            placeholders = ", ".join("?" for _ in cols)
            conn.execute(
                f"INSERT INTO motion_templates({', '.join(cols)}) VALUES ({placeholders})",
                [data.get(c) for c in cols],
            )
            conn.commit()
        return self.get_motion_template_by_slug(data["slug"])  # type: ignore[return-value]

    def get_motion_template_by_slug(self, slug: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM motion_templates WHERE slug = ?", (slug,)
            ).fetchone()
        return row_to_dict(row)

    def list_motion_templates(self) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM motion_templates ORDER BY name"
            ).fetchall()
        return [dict(r) for r in rows]

    def insert_motion_render(self, data: dict[str, Any]) -> dict[str, Any]:
        cols = [
            "id",
            "project_id",
            "template_id",
            "output_path",
            "preview_path",
            "params_json",
            "created_at",
        ]
        with self.connect() as conn:
            placeholders = ", ".join("?" for _ in cols)
            conn.execute(
                f"INSERT INTO motion_renders({', '.join(cols)}) VALUES ({placeholders})",
                [data.get(c) for c in cols],
            )
            conn.commit()
            row = conn.execute(
                "SELECT * FROM motion_renders WHERE id = ?", (data["id"],)
            ).fetchone()
        return dict(row)

    def list_motion_renders(self, project_id: str) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM motion_renders
                WHERE project_id = ?
                ORDER BY created_at DESC
                """,
                (project_id,),
            ).fetchall()
        return [dict(r) for r in rows]

    def get_motion_render(self, render_id: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM motion_renders WHERE id = ?",
                (render_id,),
            ).fetchone()
        return row_to_dict(row)

    # --- Phase 6: timeline / style / broll / tracking ---
    def insert_timeline(self, data: dict[str, Any]) -> dict[str, Any]:
        cols = [
            "id",
            "project_id",
            "name",
            "state_json",
            "undo_stack_json",
            "redo_stack_json",
            "edl_json",
            "created_at",
            "updated_at",
        ]
        with self.connect() as conn:
            placeholders = ", ".join("?" for _ in cols)
            conn.execute(
                f"INSERT INTO timelines({', '.join(cols)}) VALUES ({placeholders})",
                [data.get(c) for c in cols],
            )
            conn.commit()
        return self.get_timeline(data["id"])  # type: ignore[return-value]

    def get_timeline(self, timeline_id: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM timelines WHERE id = ?", (timeline_id,)
            ).fetchone()
        return row_to_dict(row)

    def list_timelines(self, project_id: str) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM timelines
                WHERE project_id = ?
                ORDER BY updated_at DESC
                """,
                (project_id,),
            ).fetchall()
        return [dict(r) for r in rows]

    def update_timeline(self, timeline_id: str, **fields: Any) -> dict[str, Any] | None:
        cols = ", ".join(f"{k} = ?" for k in fields)
        with self.connect() as conn:
            conn.execute(
                f"UPDATE timelines SET {cols} WHERE id = ?",
                [*fields.values(), timeline_id],
            )
            conn.commit()
        return self.get_timeline(timeline_id)

    def insert_style_profile(self, data: dict[str, Any]) -> dict[str, Any]:
        cols = [
            "id",
            "project_id",
            "source_asset_id",
            "name",
            "profile_json",
            "owner_attested",
            "created_at",
        ]
        with self.connect() as conn:
            placeholders = ", ".join("?" for _ in cols)
            conn.execute(
                f"INSERT INTO style_profiles({', '.join(cols)}) VALUES ({placeholders})",
                [data.get(c) for c in cols],
            )
            conn.commit()
            row = conn.execute(
                "SELECT * FROM style_profiles WHERE id = ?", (data["id"],)
            ).fetchone()
        return dict(row)

    def list_style_profiles(self, project_id: str) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM style_profiles
                WHERE project_id = ?
                ORDER BY created_at DESC
                """,
                (project_id,),
            ).fetchall()
        return [dict(r) for r in rows]

    def get_style_profile(self, profile_id: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM style_profiles WHERE id = ?", (profile_id,)
            ).fetchone()
        return row_to_dict(row)

    def insert_broll_suggestion(self, data: dict[str, Any]) -> dict[str, Any]:
        cols = [
            "id",
            "project_id",
            "asset_id",
            "keyword",
            "score",
            "licence_type",
            "attribution",
            "reason",
            "created_at",
        ]
        with self.connect() as conn:
            placeholders = ", ".join("?" for _ in cols)
            conn.execute(
                f"INSERT INTO broll_suggestions({', '.join(cols)}) VALUES ({placeholders})",
                [data.get(c) for c in cols],
            )
            conn.commit()
            row = conn.execute(
                "SELECT * FROM broll_suggestions WHERE id = ?", (data["id"],)
            ).fetchone()
        return dict(row)

    def clear_broll_suggestions(self, project_id: str) -> None:
        with self.connect() as conn:
            conn.execute(
                "DELETE FROM broll_suggestions WHERE project_id = ?", (project_id,)
            )
            conn.commit()

    def list_broll_suggestions(self, project_id: str) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM broll_suggestions
                WHERE project_id = ?
                ORDER BY score DESC, created_at DESC
                """,
                (project_id,),
            ).fetchall()
        return [dict(r) for r in rows]

    def insert_tracking_run(self, data: dict[str, Any]) -> dict[str, Any]:
        cols = [
            "id",
            "project_id",
            "asset_id",
            "engine",
            "capability_json",
            "result_json",
            "created_at",
        ]
        with self.connect() as conn:
            placeholders = ", ".join("?" for _ in cols)
            conn.execute(
                f"INSERT INTO tracking_runs({', '.join(cols)}) VALUES ({placeholders})",
                [data.get(c) for c in cols],
            )
            conn.commit()
            row = conn.execute(
                "SELECT * FROM tracking_runs WHERE id = ?", (data["id"],)
            ).fetchone()
        return dict(row)

    def list_tracking_runs(self, project_id: str) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM tracking_runs
                WHERE project_id = ?
                ORDER BY created_at DESC
                """,
                (project_id,),
            ).fetchall()
        return [dict(r) for r in rows]

    # --- Phase 7: motorsport / telemetry / multicam ---
    def insert_motorsport_session(self, data: dict[str, Any]) -> dict[str, Any]:
        cols = [
            "id",
            "project_id",
            "name",
            "mode",
            "preset_id",
            "vehicle_info_json",
            "race_title",
            "plan_json",
            "created_at",
            "updated_at",
        ]
        with self.connect() as conn:
            placeholders = ", ".join("?" for _ in cols)
            conn.execute(
                f"INSERT INTO motorsport_sessions({', '.join(cols)}) VALUES ({placeholders})",
                [data.get(c) for c in cols],
            )
            conn.commit()
        return self.get_motorsport_session(data["id"])  # type: ignore[return-value]

    def get_motorsport_session(self, session_id: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM motorsport_sessions WHERE id = ?", (session_id,)
            ).fetchone()
        return row_to_dict(row)

    def list_motorsport_sessions(self, project_id: str) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM motorsport_sessions
                WHERE project_id = ?
                ORDER BY created_at DESC
                """,
                (project_id,),
            ).fetchall()
        return [dict(r) for r in rows]

    def insert_telemetry_source(self, data: dict[str, Any]) -> dict[str, Any]:
        cols = [
            "id",
            "project_id",
            "path",
            "format",
            "fields_json",
            "sample_count",
            "owner_attested",
            "notes",
            "created_at",
        ]
        with self.connect() as conn:
            placeholders = ", ".join("?" for _ in cols)
            conn.execute(
                f"INSERT INTO telemetry_sources({', '.join(cols)}) VALUES ({placeholders})",
                [data.get(c) for c in cols],
            )
            conn.commit()
        return self.get_telemetry_source(data["id"])  # type: ignore[return-value]

    def get_telemetry_source(self, source_id: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM telemetry_sources WHERE id = ?", (source_id,)
            ).fetchone()
        return row_to_dict(row)

    def list_telemetry_sources(self, project_id: str) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM telemetry_sources
                WHERE project_id = ?
                ORDER BY created_at DESC
                """,
                (project_id,),
            ).fetchall()
        return [dict(r) for r in rows]

    def insert_multicam_group(self, data: dict[str, Any]) -> dict[str, Any]:
        cols = [
            "id",
            "project_id",
            "name",
            "sync_method",
            "sync_json",
            "edl_json",
            "created_at",
            "updated_at",
        ]
        with self.connect() as conn:
            placeholders = ", ".join("?" for _ in cols)
            conn.execute(
                f"INSERT INTO multicam_groups({', '.join(cols)}) VALUES ({placeholders})",
                [data.get(c) for c in cols],
            )
            conn.commit()
        return self.get_multicam_group(data["id"])  # type: ignore[return-value]

    def get_multicam_group(self, group_id: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM multicam_groups WHERE id = ?", (group_id,)
            ).fetchone()
        return row_to_dict(row)

    def list_multicam_groups(self, project_id: str) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM multicam_groups
                WHERE project_id = ?
                ORDER BY created_at DESC
                """,
                (project_id,),
            ).fetchall()
        return [dict(r) for r in rows]

    def insert_camera_angle(self, data: dict[str, Any]) -> dict[str, Any]:
        cols = [
            "id",
            "project_id",
            "asset_id",
            "tag",
            "multicam_group_id",
            "metadata_json",
            "created_at",
        ]
        with self.connect() as conn:
            placeholders = ", ".join("?" for _ in cols)
            conn.execute(
                f"INSERT INTO camera_angles({', '.join(cols)}) VALUES ({placeholders})",
                [data.get(c) for c in cols],
            )
            conn.commit()
            row = conn.execute(
                "SELECT * FROM camera_angles WHERE id = ?", (data["id"],)
            ).fetchone()
        return dict(row)

    def update_camera_angle(self, angle_id: str, **fields: Any) -> dict[str, Any] | None:
        cols = ", ".join(f"{k} = ?" for k in fields)
        with self.connect() as conn:
            conn.execute(
                f"UPDATE camera_angles SET {cols} WHERE id = ?",
                [*fields.values(), angle_id],
            )
            conn.commit()
            row = conn.execute(
                "SELECT * FROM camera_angles WHERE id = ?", (angle_id,)
            ).fetchone()
        return row_to_dict(row)

    def list_camera_angles(self, project_id: str) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM camera_angles
                WHERE project_id = ?
                ORDER BY created_at DESC
                """,
                (project_id,),
            ).fetchall()
        return [dict(r) for r in rows]

    # --- Phase 8: QA / publish ---
    def insert_qa_report(self, data: dict[str, Any]) -> dict[str, Any]:
        cols = [
            "id",
            "project_id",
            "export_id",
            "media_path",
            "status",
            "summary",
            "report_json",
            "auto_fixed_json",
            "created_at",
        ]
        with self.connect() as conn:
            placeholders = ", ".join("?" for _ in cols)
            conn.execute(
                f"INSERT INTO qa_reports({', '.join(cols)}) VALUES ({placeholders})",
                [data.get(c) for c in cols],
            )
            conn.commit()
            row = conn.execute(
                "SELECT * FROM qa_reports WHERE id = ?", (data["id"],)
            ).fetchone()
        return dict(row)

    def list_qa_reports(self, project_id: str) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM qa_reports
                WHERE project_id = ?
                ORDER BY created_at DESC
                """,
                (project_id,),
            ).fetchall()
        return [dict(r) for r in rows]

    def get_qa_report(self, report_id: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM qa_reports WHERE id = ?", (report_id,)
            ).fetchone()
        return row_to_dict(row)

    def insert_publish_package(self, data: dict[str, Any]) -> dict[str, Any]:
        cols = [
            "id",
            "project_id",
            "export_id",
            "output_dir",
            "files_json",
            "created_at",
        ]
        with self.connect() as conn:
            placeholders = ", ".join("?" for _ in cols)
            conn.execute(
                f"INSERT INTO publish_packages({', '.join(cols)}) VALUES ({placeholders})",
                [data.get(c) for c in cols],
            )
            conn.commit()
            row = conn.execute(
                "SELECT * FROM publish_packages WHERE id = ?", (data["id"],)
            ).fetchone()
        return dict(row)

    def list_publish_packages(self, project_id: str) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM publish_packages
                WHERE project_id = ?
                ORDER BY created_at DESC
                """,
                (project_id,),
            ).fetchall()
        return [dict(r) for r in rows]

