"""Background job runner with progress, logs, and cancel stubs."""

from __future__ import annotations

import json
import threading
from typing import Any, Callable

from app.db.repository import StudioRepo
from app.services import auto_edit as auto_edit_svc
from app.services import director as director_svc
from app.services import export as export_svc
from app.services import proxy as proxy_svc
from app.services import render as render_svc
from app.services import scene_detect as scene_svc
from app.services import transcription as tx_svc


class JobRunner:
    def __init__(self, repo: StudioRepo):
        self.repo = repo
        self._lock = threading.Lock()
        self._threads: dict[str, threading.Thread] = {}

    def enqueue(self, job_id: str) -> None:
        with self._lock:
            existing = self._threads.get(job_id)
            if existing and existing.is_alive():
                return
            thread = threading.Thread(
                target=self._run_job,
                args=(job_id,),
                name=f"job-{job_id}",
                daemon=True,
            )
            self._threads[job_id] = thread
            thread.start()

    def _run_job(self, job_id: str) -> None:
        job = self.repo.get_job(job_id)
        if not job:
            return
        self.repo.update_job(job_id, status="running", progress=0.01, message="Started")
        self.repo.add_job_log(job_id, f"Started {job['type']}")

        def on_progress(p: float, msg: str) -> None:
            self.repo.update_job(job_id, progress=min(max(p, 0.0), 1.0), message=msg)
            self.repo.add_job_log(job_id, msg)

        def should_cancel() -> bool:
            return self.repo.is_cancel_requested(job_id)

        try:
            payload = json.loads(job.get("payload_json") or "{}")
            result = self._dispatch(
                job["type"],
                job=job,
                payload=payload,
                on_progress=on_progress,
                should_cancel=should_cancel,
            )
            if should_cancel():
                self.repo.update_job(
                    job_id,
                    status="cancelled",
                    progress=1.0,
                    message="Cancelled",
                    result=result or {},
                )
                self.repo.add_job_log(job_id, "Cancelled", level="warn")
            else:
                self.repo.update_job(
                    job_id,
                    status="completed",
                    progress=1.0,
                    message="Completed",
                    result=result if isinstance(result, dict) else {"value": result},
                )
                self.repo.add_job_log(job_id, "Completed")
        except Exception as exc:  # noqa: BLE001
            self.repo.update_job(
                job_id,
                status="failed",
                message=str(exc),
                result={"error": str(exc)},
            )
            self.repo.add_job_log(job_id, str(exc), level="error")

    def _dispatch(
        self,
        job_type: str,
        *,
        job: dict[str, Any],
        payload: dict[str, Any],
        on_progress: Callable[[float, str], None],
        should_cancel: Callable[[], bool],
    ) -> Any:
        asset_id = job.get("asset_id") or payload.get("asset_id")
        project_id = job.get("project_id") or payload.get("project_id")

        if job_type == "proxy":
            return proxy_svc.generate_proxy(
                self.repo,
                asset_id=asset_id,
                on_progress=on_progress,
                should_cancel=should_cancel,
            )
        if job_type == "scene_detect":
            return {
                "scenes": scene_svc.detect_scenes(
                    self.repo,
                    asset_id=asset_id,
                    threshold=float(payload.get("threshold", 27.0)),
                    on_progress=on_progress,
                )
            }
        if job_type == "transcribe":
            return tx_svc.transcribe_asset(
                self.repo,
                asset_id=asset_id,
                model_size=payload.get("model_size"),
                on_progress=on_progress,
            )
        if job_type == "export":
            return export_svc.export_project_mp4(
                self.repo,
                project_id=project_id,
                asset_ids=payload.get("asset_ids"),
                trim_start_ms=payload.get("trim_start_ms"),
                trim_end_ms=payload.get("trim_end_ms"),
                on_progress=on_progress,
            )
        if job_type == "auto_edit":
            return auto_edit_svc.create_auto_edit(
                self.repo,
                project_id=project_id,
                asset_id=asset_id,
                transition=payload.get("transition") or "cut",
                colour_preset=payload.get("colour_preset") or "natural",
                burn_captions=bool(payload.get("burn_captions")),
                soft_captions=bool(payload.get("soft_captions", True)),
                music_asset_id=payload.get("music_asset_id"),
                export_aspect=payload.get("export_aspect"),
                platform=payload.get("platform"),
                target_lufs=float(payload.get("target_lufs") or -14.0),
                target_tp=float(payload.get("target_tp") or -1.0),
                ducking_db=float(payload.get("ducking_db") or -10.0),
                protect_speech=bool(payload.get("protect_speech", True)),
                on_progress=on_progress,
            )
        if job_type == "render_edit":
            return render_svc.render_edit_decision(
                self.repo,
                decision_id=payload.get("decision_id"),
                on_progress=on_progress,
            )
        if job_type == "director_plan":
            return director_svc.build_director_plan(
                self.repo,
                project_id=project_id,
                asset_id=asset_id,
                preset_id=payload.get("preset_id") or "talking_head",
                platform=payload.get("platform"),
                style_notes=payload.get("style_notes"),
                provider_name=payload.get("provider") or "rule_based",
                consent_external=bool(payload.get("consent_external")),
                on_progress=on_progress,
            )
        raise ValueError(f"Unknown job type: {job_type}")


_runner: JobRunner | None = None


def get_runner(repo: StudioRepo) -> JobRunner:
    global _runner
    if _runner is None or _runner.repo.db_path != repo.db_path:
        _runner = JobRunner(repo)
    return _runner
