#!/usr/bin/env bash
# Real media pipeline smoke: synthesize → import → scenes → auto-edit → export → QA
# Writes verified samples to SAMPLE_DIR (default: repo tmp/e2e-samples).
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

SAMPLE_DIR="${SAMPLE_DIR:-$ROOT/tmp/e2e-samples}"
DATA_DIR="${DATA_DIR:-$ROOT/tmp/e2e-data}"
DB_PATH="${DB_PATH:-$DATA_DIR/studio.db}"
mkdir -p "$SAMPLE_DIR" "$DATA_DIR"

export AVSP_DB_PATH="$DB_PATH"
export AVSP_DATA_DIR="$DATA_DIR"
export AVSP_PROXIES_DIR="$DATA_DIR/proxies"
export AVSP_EXPORTS_DIR="$DATA_DIR/exports"
export PATH="${HOME}/.local/bin:${PATH}"

PY="$ROOT/apps/api/.venv/bin/python"
if [[ ! -x "$PY" ]]; then
  echo "BLOCKER: apps/api/.venv missing — run ./scripts/bootstrap.sh" >&2
  exit 1
fi

command -v ffmpeg >/dev/null
command -v ffprobe >/dev/null

echo "==> Synthesize source clip"
SRC="$SAMPLE_DIR/00-source-multiscene.mp4"
ffmpeg -y -hide_banner -loglevel error \
  -f lavfi -i "color=c=0x1a3a5c:s=1280x720:d=1.2:r=30" \
  -f lavfi -i "color=c=0x3ecf8e:s=1280x720:d=1.2:r=30" \
  -f lavfi -i "color=c=0xe0b44e:s=1280x720:d=1.0:r=30" \
  -f lavfi -i "sine=frequency=440:sample_rate=44100:duration=3.4" \
  -filter_complex "[0:v][1:v][2:v]concat=n=3:v=1:a=0[v];[3:a]anull[a]" \
  -map "[v]" -map "[a]" -c:v libx264 -pix_fmt yuv420p -c:a aac -shortest \
  "$SRC"

PROBE_LOG="$SAMPLE_DIR/probes.md"
{
  echo "# E2E media smoke probes"
  echo
  echo "Generated: $(date -u +%Y-%m-%dT%H:%M:%SZ) UTC"
  echo
} > "$PROBE_LOG"

probe_and_decode() {
  local label="$1"
  local file="$2"
  echo "==> Probe + decode: $label"
  local json
  json="$(ffprobe -v error -show_entries format=duration,size:stream=codec_type,codec_name,width,height -of json "$file")"
  ffmpeg -v error -i "$file" -f null -
  {
    echo "## $label"
    echo
    echo "- Path: \`$file\`"
    echo "- ffprobe:"
    echo '```json'
    echo "$json"
    echo '```'
    echo "- decode: OK (\`ffmpeg -f null\`)"
    echo
  } >> "$PROBE_LOG"
}

probe_and_decode "source" "$SRC"

echo "==> Pipeline via FastAPI TestClient"
export PYTHONPATH="$ROOT/apps/api${PYTHONPATH:+:$PYTHONPATH}"
export SAMPLE_DIR
"$PY" - <<'PY'
import json
import os
import shutil
from pathlib import Path

from fastapi.testclient import TestClient

import app.config as config
import app.deps as deps
from app.main import app
from app.services import jobs as jobs_mod
from app.services.ffprobe import probe_file
from app.services.subprocess_util import require_binary, run_argv

sample_dir = Path(os.environ["SAMPLE_DIR"])
data_dir = Path(os.environ["AVSP_DATA_DIR"])
src = sample_dir / "00-source-multiscene.mp4"

config.DB_PATH = Path(os.environ["AVSP_DB_PATH"])
config.DATA_DIR = data_dir
config.PROXIES_DIR = Path(os.environ["AVSP_PROXIES_DIR"])
config.EXPORTS_DIR = Path(os.environ["AVSP_EXPORTS_DIR"])
for d in (config.DATA_DIR, config.PROXIES_DIR, config.EXPORTS_DIR):
    d.mkdir(parents=True, exist_ok=True)
jobs_mod._runner = None
if hasattr(deps.get_repo, "cache_clear"):
    deps.get_repo.cache_clear()

summary = {"steps": []}

with TestClient(app) as client:
    pid = client.post("/projects", json={"name": "E2E Audit Smoke"}).json()["project"]["id"]
    summary["project_id"] = pid

    imported = client.post(
        f"/projects/{pid}/import", json={"paths": [str(src)]}
    ).json()
    assert imported["errors"] == [], imported
    asset = imported["imported"][0]
    summary["steps"].append({"import": asset["id"], "duration_ms": asset["duration_ms"]})

    scenes_job = client.post(f"/assets/{asset['id']}/scenes").json()["job"]
    # sync wait
    import time
    for _ in range(120):
        job = client.get(f"/jobs/{scenes_job['id']}").json()["job"]
        if job["status"] in {"completed", "failed", "cancelled"}:
            break
        time.sleep(0.25)
    assert job["status"] == "completed", job
    scenes = client.get(f"/assets/{asset['id']}/scenes").json()["scenes"]
    summary["steps"].append({"scenes": len(scenes)})

    plain = client.post(
        f"/projects/{pid}/export",
        json={"asset_ids": [asset["id"]], "sync": True},
    ).json()
    plain_path = Path(plain["export"]["output_path"])
    dest_plain = sample_dir / "01-plain-export.mp4"
    shutil.copy2(plain_path, dest_plain)
    summary["steps"].append({"plain_export": str(dest_plain)})

    ae = client.post(
        f"/projects/{pid}/auto-edit",
        json={
            "asset_id": asset["id"],
            "transition": "cut",
            "colour_preset": "natural",
            "soft_captions": False,
            "burn_captions": False,
            "sync": True,
        },
    ).json()
    decision_id = ae["decision"]["id"]
    rendered = client.post(
        f"/edit-decisions/{decision_id}/render?sync=true"
    ).json()
    auto_path = Path(rendered["export"]["output_path"])
    dest_auto = sample_dir / "02-auto-edit-export.mp4"
    shutil.copy2(auto_path, dest_auto)
    (sample_dir / "02-auto-edit-plan.json").write_text(
        json.dumps({"decision": ae["decision"], "edl": ae["edl"], "flags": ae.get("flags")}, indent=2)
    )
    summary["steps"].append({"auto_edit": str(dest_auto), "segments": len(ae["edl"]["segments"])})

    motion = client.post(
        f"/projects/{pid}/motion/preview",
        json={"title": "E2E Audit", "lower_third": "Verified render", "duration_s": 1.5},
    ).json()
    motion_src = Path(motion["render"]["preview_path"])
    dest_motion = sample_dir / "03-motion-preview.mp4"
    shutil.copy2(motion_src, dest_motion)
    summary["steps"].append({"motion": str(dest_motion)})

    # Stream endpoints
    assert client.get(f"/assets/{asset['id']}/file").status_code == 200
    assert client.get(f"/exports/{plain['export']['id']}/file").status_code == 200
    assert client.get(f"/motion/renders/{motion['render']['id']}/file").status_code == 200
    summary["steps"].append({"streams": "asset+export+motion OK"})

    qa = client.post(
        f"/projects/{pid}/qa/run",
        json={"media_path": str(dest_auto), "auto_fix": False},
    ).json()
    (sample_dir / "04-qa-report.json").write_text(json.dumps(qa, indent=2))
    summary["steps"].append({"qa": qa.get("report", {}).get("id") or qa.get("summary") or "ok"})

    # Verify every sample with ffprobe + decode
    ffmpeg = require_binary("ffmpeg")
    verified = []
    for path in [src, dest_plain, dest_auto, dest_motion]:
        probe = probe_file(path)
        decode = run_argv(
            [ffmpeg, "-v", "error", "-i", str(path), "-f", "null", "-"],
            timeout=60.0,
        )
        assert decode.code == 0, decode.stderr
        verified.append(
            {
                "file": path.name,
                "duration_ms": probe.get("duration_ms"),
                "width": probe.get("width"),
                "height": probe.get("height"),
                "codec_video": probe.get("codec_video"),
                "decode": "OK",
            }
        )
    summary["verified"] = verified
    (sample_dir / "smoke-summary.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))
PY

# Append ffprobe details for each sample into probes.md
for f in "$SAMPLE_DIR"/0*.mp4; do
  probe_and_decode "$(basename "$f")" "$f"
done

echo "==> E2E media smoke OK — samples in $SAMPLE_DIR"
ls -lah "$SAMPLE_DIR"
