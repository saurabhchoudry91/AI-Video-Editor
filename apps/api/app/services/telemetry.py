"""User-supplied telemetry / map overlays — never fabricate numbers."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

from app.db.repository import StudioRepo, new_id, utc_now


KNOWN_FIELDS = {
    "t": "time_s",
    "time": "time_s",
    "time_s": "time_s",
    "timestamp": "time_s",
    "lap": "lap",
    "lap_time": "lap_time_s",
    "lap_time_s": "lap_time_s",
    "speed": "speed",
    "speed_kph": "speed",
    "speed_mph": "speed_mph",
    "rpm": "rpm",
    "lat": "lat",
    "lon": "lon",
    "lng": "lon",
    "longitude": "lon",
    "latitude": "lat",
}


def import_telemetry(
    repo: StudioRepo,
    *,
    project_id: str,
    path: str,
    owner_attested: bool = False,
    notes: str | None = None,
) -> dict[str, Any]:
    if not owner_attested:
        raise ValueError(
            "owner_attested must be true — only import telemetry you own or are licensed to use. "
            "Overlays never invent lap/speed/RPM values."
        )
    if not repo.get_project(project_id):
        raise ValueError("Project not found")

    src = Path(path).expanduser().resolve()
    if not src.is_file():
        raise ValueError(f"Telemetry file not found: {src}")

    suffix = src.suffix.lower()
    if suffix == ".json":
        fmt, samples, fields = _parse_json(src)
    elif suffix in {".csv", ".tsv"}:
        fmt, samples, fields = _parse_csv(src, delimiter="\t" if suffix == ".tsv" else ",")
    else:
        raise ValueError("Telemetry must be .csv, .tsv, or .json with user-supplied fields")

    if not samples:
        raise ValueError("Telemetry file contained no samples")

    record = repo.insert_telemetry_source(
        {
            "id": new_id("tel_"),
            "project_id": project_id,
            "path": str(src),
            "format": fmt,
            "fields_json": json.dumps(
                {"fields": fields, "samples": samples[:5000], "total": len(samples)}
            ),
            "sample_count": len(samples),
            "owner_attested": 1,
            "notes": notes,
            "created_at": utc_now(),
        }
    )
    return {
        "source": record,
        "fields": fields,
        "sample_count": len(samples),
        "preview": samples[:5],
        "overlays_available": _overlay_availability(fields),
        "fabricated": False,
        "note": "Overlay values come only from this file — missing fields stay unavailable",
    }


def overlay_plan(
    repo: StudioRepo,
    *,
    project_id: str,
    telemetry_id: str | None = None,
    vehicle_info: dict[str, Any] | None = None,
    race_title: str | None = None,
) -> dict[str, Any]:
    """Build overlay instructions from user telemetry + optional user facts."""
    sources = repo.list_telemetry_sources(project_id)
    source = None
    if telemetry_id:
        source = repo.get_telemetry_source(telemetry_id)
    elif sources:
        source = sources[0]

    if not source:
        return {
            "enabled": False,
            "overlays": [],
            "missing_telemetry": True,
            "note": "No user telemetry imported — lap timer / speed / RPM / map overlays unavailable",
            "vehicle_info": vehicle_info or {},
            "race_title": race_title,
            "fabricated": False,
        }

    payload = json.loads(source.get("fields_json") or "{}")
    fields = payload.get("fields") or []
    samples = payload.get("samples") or []
    avail = _overlay_availability(fields)

    overlays: list[dict[str, Any]] = []
    if avail["lap_timer"]:
        overlays.append(
            {
                "kind": "lap_timer",
                "source_fields": ["lap", "lap_time_s", "time_s"],
                "samples_used": min(len(samples), 5000),
                "note": "Values from user telemetry only",
            }
        )
    if avail["speed"]:
        overlays.append(
            {
                "kind": "speed",
                "source_fields": [f for f in ("speed", "speed_mph") if f in fields],
                "samples_used": min(len(samples), 5000),
            }
        )
    if avail["rpm"]:
        overlays.append(
            {
                "kind": "rpm",
                "source_fields": ["rpm"],
                "samples_used": min(len(samples), 5000),
            }
        )
    if avail["track_map"]:
        overlays.append(
            {
                "kind": "track_map",
                "source_fields": ["lat", "lon"],
                "samples_used": min(len(samples), 5000),
                "note": "Polyline from user lat/lon only",
            }
        )

    graphics: list[dict[str, Any]] = []
    if race_title and str(race_title).strip():
        graphics.append({"kind": "race_title", "text": str(race_title).strip(), "user_provided": True})
    vi = vehicle_info or {}
    if any(str(vi.get(k) or "").strip() for k in ("make", "model", "number", "driver", "class")):
        graphics.append(
            {
                "kind": "vehicle_info",
                "facts": {k: vi[k] for k in ("make", "model", "number", "driver", "class") if vi.get(k)},
                "user_provided": True,
            }
        )

    return {
        "enabled": bool(overlays or graphics),
        "overlays": overlays,
        "graphics": graphics,
        "telemetry_id": source["id"],
        "missing_fields": [k for k, v in avail.items() if not v],
        "missing_telemetry": False,
        "fabricated": False,
        "note": (
            "Overlays bound to imported telemetry; unavailable fields are labeled missing — "
            "never invented"
        ),
    }


def _overlay_availability(fields: list[str]) -> dict[str, bool]:
    fs = set(fields)
    return {
        "lap_timer": bool(fs & {"lap", "lap_time_s", "time_s"}),
        "speed": bool(fs & {"speed", "speed_mph"}),
        "rpm": "rpm" in fs,
        "track_map": "lat" in fs and "lon" in fs,
    }


def _normalize_key(key: str) -> str | None:
    k = key.strip().lower().replace(" ", "_")
    return KNOWN_FIELDS.get(k)


def _parse_csv(path: Path, *, delimiter: str) -> tuple[str, list[dict[str, Any]], list[str]]:
    with path.open(newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh, delimiter=delimiter)
        if not reader.fieldnames:
            raise ValueError("CSV has no header row")
        mapping: dict[str, str] = {}
        for raw in reader.fieldnames:
            norm = _normalize_key(raw)
            if norm:
                mapping[raw] = norm
        if not mapping:
            raise ValueError(
                "CSV headers must include known telemetry fields "
                "(time/speed/rpm/lap/lat/lon) — refusing unknown-only files"
            )
        samples: list[dict[str, Any]] = []
        for row in reader:
            sample: dict[str, Any] = {}
            for raw, norm in mapping.items():
                val = row.get(raw)
                if val is None or str(val).strip() == "":
                    continue
                sample[norm] = _coerce(val)
            if sample:
                samples.append(sample)
        fields = sorted({mapping[k] for k in mapping})
        return "csv", samples, fields


def _parse_json(path: Path) -> tuple[str, list[dict[str, Any]], list[str]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    rows = data if isinstance(data, list) else data.get("samples") or data.get("points") or []
    if not isinstance(rows, list):
        raise ValueError("JSON telemetry must be a list or {samples:[...]}")
    samples: list[dict[str, Any]] = []
    fields: set[str] = set()
    for row in rows:
        if not isinstance(row, dict):
            continue
        sample: dict[str, Any] = {}
        for raw, val in row.items():
            norm = _normalize_key(str(raw))
            if not norm or val is None or val == "":
                continue
            sample[norm] = _coerce(val)
            fields.add(norm)
        if sample:
            samples.append(sample)
    if not fields:
        raise ValueError("JSON telemetry had no recognized fields")
    return "json", samples, sorted(fields)


def _coerce(val: Any) -> Any:
    if isinstance(val, (int, float, bool)):
        return val
    s = str(val).strip()
    try:
        if "." in s:
            return float(s)
        return int(s)
    except ValueError:
        return s
