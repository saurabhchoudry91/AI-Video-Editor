#!/usr/bin/env bash
# Comprehensive E2E QA pass: varied platforms/presets + motorsport + QA.
# Writes verified samples to SAMPLE_DIR (default: repo tmp/e2e-qa-pass).
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

SAMPLE_DIR="${SAMPLE_DIR:-$ROOT/tmp/e2e-qa-pass}"
DATA_DIR="${DATA_DIR:-$ROOT/tmp/e2e-qa-data}"
DB_PATH="${DB_PATH:-$DATA_DIR/studio.db}"
MEDIA_STORE="${MEDIA_STORE:-}"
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

echo "==> Synthesize multi-scene source"
SRC="$SAMPLE_DIR/00-source-multiscene.mp4"
ffmpeg -y -hide_banner -loglevel error \
  -f lavfi -i "color=c=0x1a3a5c:s=1280x720:d=1.4:r=30" \
  -f lavfi -i "color=c=0x3ecf8e:s=1280x720:d=1.4:r=30" \
  -f lavfi -i "color=c=0xe0b44e:s=1280x720:d=1.2:r=30" \
  -f lavfi -i "sine=frequency=440:sample_rate=44100:duration=4.0" \
  -filter_complex "[0:v][1:v][2:v]concat=n=3:v=1:a=0[v];[3:a]anull[a]" \
  -map "[v]" -map "[a]" -c:v libx264 -pix_fmt yuv420p -c:a aac -shortest \
  "$SRC"

PROBE_LOG="$SAMPLE_DIR/probes.md"
{
  echo "# E2E QA pass probes"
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

# Optional motorsport samples from project store
ONBOARD=""
TRACKSIDE=""
TELEM_CSV=""
TELEM_JSON=""
if [[ -n "$MEDIA_STORE" ]]; then
  [[ -f "$MEDIA_STORE/motorsport-preset-samples/onboard-60fps.mp4" ]] && ONBOARD="$MEDIA_STORE/motorsport-preset-samples/onboard-60fps.mp4"
  [[ -f "$MEDIA_STORE/motorsport-preset-samples/trackside-30fps.mp4" ]] && TRACKSIDE="$MEDIA_STORE/motorsport-preset-samples/trackside-30fps.mp4"
  [[ -f "$MEDIA_STORE/motorsport-preset-samples/telemetry.csv" ]] && TELEM_CSV="$MEDIA_STORE/motorsport-preset-samples/telemetry.csv"
  [[ -f "$MEDIA_STORE/motorsport-preset-samples/telemetry.json" ]] && TELEM_JSON="$MEDIA_STORE/motorsport-preset-samples/telemetry.json"
fi

echo "==> Full API parameter matrix via TestClient"
export PYTHONPATH="$ROOT/apps/api${PYTHONPATH:+:$PYTHONPATH}"
export SAMPLE_DIR ONBOARD TRACKSIDE TELEM_CSV TELEM_JSON
"$PY" - <<'PY'
import json
import os
import shutil
import time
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

summary: dict = {"steps": [], "matrix": [], "verified": []}
ffmpeg = require_binary("ffmpeg")


def wait_job(client, job_id, timeout=90):
    deadline = time.time() + timeout
    job = None
    while time.time() < deadline:
        job = client.get(f"/jobs/{job_id}").json()["job"]
        if job["status"] in {"completed", "failed", "cancelled"}:
            return job
        time.sleep(0.2)
    return job


def copy_verify(label, path: Path, dest_name: str):
    dest = sample_dir / dest_name
    shutil.copy2(path, dest)
    probe = probe_file(dest)
    decode = run_argv([ffmpeg, "-v", "error", "-i", str(dest), "-f", "null", "-"], timeout=60)
    assert decode.code == 0, decode.stderr
    entry = {
        "label": label,
        "file": dest.name,
        "duration_ms": probe.get("duration_ms"),
        "width": probe.get("width"),
        "height": probe.get("height"),
        "codec_video": probe.get("codec_video"),
        "decode": "OK",
    }
    summary["verified"].append(entry)
    return dest


with TestClient(app) as client:
    # Bootstrap / health / diagnostics
    assert client.get("/").json()["name"]
    assert client.get("/health").json()["status"] == "ok"
    assert client.get("/hardware").status_code == 200
    fl = client.get("/diagnostics/first-launch").json()
    summary["steps"].append({"first_launch": fl.get("status")})

    pid = client.post("/projects", json={"name": "E2E QA Pass"}).json()["project"]["id"]
    renamed = client.patch(f"/projects/{pid}", json={"name": "E2E QA Pass Renamed"}).json()
    assert renamed["project"]["name"] == "E2E QA Pass Renamed"

    # Import — originals must remain untouched
    src_stat = src.stat()
    imported = client.post(f"/projects/{pid}/import", json={"paths": [str(src)]}).json()
    assert imported["errors"] == []
    assert src.stat().st_mtime_ns == src_stat.st_mtime_ns
    assert src.stat().st_size == src_stat.st_size
    asset = imported["imported"][0]
    asset_id = asset["id"]
    summary["steps"].append({"import": asset_id, "original_untouched": True})

    # Scenes
    scenes_job = client.post(f"/assets/{asset_id}/scenes").json()["job"]
    job = wait_job(client, scenes_job["id"])
    assert job["status"] == "completed", job
    scenes = client.get(f"/assets/{asset_id}/scenes").json()["scenes"]
    summary["steps"].append({"scenes": len(scenes)})

    # Transcription status (honest when missing)
    tx = client.get("/transcription/status").json()
    summary["steps"].append({"transcription_available": tx.get("available")})

    # Inject transcript for captions / speech protection demos
    from app.db.repository import new_id, utc_now

    repo = deps.get_repo()
    repo.upsert_transcript(
        {
            "id": new_id("tr_"),
            "asset_id": asset_id,
            "project_id": pid,
            "engine": "e2e-fixture",
            "language": "en",
            "text": "QA pass dialogue line for speech protection.",
            "segments_json": json.dumps(
                [
                    {
                        "start": 0.3,
                        "end": 1.8,
                        "text": "QA pass dialogue line for speech protection.",
                    }
                ]
            ),
            "created_at": utc_now(),
        }
    )

    # Captions SRT + ASS
    caps = client.post(
        f"/assets/{asset_id}/captions", json={"language": "en", "write_ass": True}
    ).json()
    assert Path(caps["caption"]["path"]).is_file()
    assert caps.get("ass_path") and Path(caps["ass_path"]).is_file()
    shutil.copy2(caps["caption"]["path"], sample_dir / "05-captions.srt")
    shutil.copy2(caps["ass_path"], sample_dir / "05-captions.ass")
    summary["steps"].append({"captions": ["srt", "ass"]})

    # Plain export
    plain = client.post(
        f"/projects/{pid}/export", json={"asset_ids": [asset_id], "sync": True}
    ).json()
    copy_verify("plain-export", Path(plain["export"]["output_path"]), "01-plain-export.mp4")

    # Platform matrix renders
    platforms = [
        ("youtube", "02-auto-edit-youtube-16x9.mp4", "natural"),
        ("youtube_shorts", "03-auto-edit-shorts-9x16.mp4", "cool"),
        ("instagram_reels", "04-auto-edit-reel-9x16.mp4", "warm"),
        ("facebook", "06-auto-edit-facebook-16x9.mp4", "cinematic"),
        ("facebook_feed", "07-auto-edit-facebook-1x1.mp4", "natural"),
    ]
    for platform, dest_name, colour in platforms:
        ae = client.post(
            f"/projects/{pid}/auto-edit",
            json={
                "asset_id": asset_id,
                "platform": platform,
                "transition": "cut" if "short" in platform or "reel" in platform else "fade",
                "colour_preset": colour,
                "protect_speech": True,
                "target_lufs": -14.0,
                "target_tp": -1.0,
                "soft_captions": True,
                "burn_captions": False,
                "sync": True,
            },
        ).json()
        rendered = client.post(
            f"/edit-decisions/{ae['decision']['id']}/render?sync=true"
        ).json()
        dest = copy_verify(f"auto-edit-{platform}", Path(rendered["export"]["output_path"]), dest_name)
        summary["matrix"].append(
            {
                "platform": platform,
                "export_aspect": ae["edl"].get("export_aspect"),
                "file": dest.name,
                "width": rendered["probe"]["width"],
                "height": rendered["probe"]["height"],
            }
        )

    # Director + chat undo/redo + materialize
    plan = client.post(
        f"/projects/{pid}/director/plan",
        json={
            "asset_id": asset_id,
            "preset_id": "youtube_shorts",
            "platform": "youtube_shorts",
            "style_notes": "punchy vertical social cut",
            "sync": True,
        },
    ).json()
    (sample_dir / "08-director-edl.json").write_text(
        json.dumps({"plan": plan["plan"], "edl": plan["edl"], "strategy": plan.get("strategy")}, indent=2)
    )
    chat = client.post(
        "/chat/sessions",
        json={"project_id": pid, "plan_id": plan["plan"]["id"]},
    ).json()
    sid = chat["session"]["id"]
    client.post(f"/chat/sessions/{sid}/message", json={"message": "make it cinematic with fades"})
    client.post(f"/chat/sessions/{sid}/undo")
    client.post(f"/chat/sessions/{sid}/redo")
    mat = client.post(f"/director/plans/{plan['plan']['id']}/materialize").json()
    dir_render = client.post(
        f"/edit-decisions/{mat['decision']['id']}/render?sync=true"
    ).json()
    copy_verify(
        "director-shorts",
        Path(dir_render["export"]["output_path"]),
        "08-director-shorts-9x16.mp4",
    )
    assert dir_render["probe"]["width"] == 720 and dir_render["probe"]["height"] == 1280

    # Colour / audio / transitions catalog
    assert client.get("/colour/presets").status_code == 200
    assert client.get("/audio/targets").json()["social_preset"]["target_lufs"] == -14.0
    assert client.get("/transitions/catalog").status_code == 200
    assert client.get("/presets").status_code == 200

    # Motion preview
    motion = client.post(
        f"/projects/{pid}/motion/preview",
        json={"title": "E2E QA Pass", "lower_third": "Verified", "duration_s": 1.5},
    ).json()
    copy_verify("motion", Path(motion["render"]["preview_path"]), "09-motion-preview.mp4")

    # Timeline
    tl = client.post(f"/projects/{pid}/timelines", json={"name": "QA Timeline"}).json()
    tid = tl["timeline"]["id"] if "timeline" in tl else tl.get("id") or list(tl.values())[0].get("id")
    # tolerate response shapes
    if isinstance(tl.get("timeline"), dict):
        tid = tl["timeline"]["id"]
    else:
        # try list
        listed = client.get(f"/projects/{pid}/timelines").json()["timelines"]
        tid = listed[0]["id"]
    client.post(
        f"/timelines/{tid}/op",
        json={
            "op": "place",
            "payload": {"asset_id": asset_id, "track": "v1", "timeline_in_ms": 0},
        },
    )
    client.post(f"/timelines/{tid}/undo")
    client.post(f"/timelines/{tid}/redo")
    summary["steps"].append({"timeline": tid})

    # Reference / broll
    ref = client.post(
        f"/projects/{pid}/reference/analyze",
        json={"asset_id": asset_id, "owner_attested": True, "name": "QA ref"},
    )
    assert ref.status_code == 200, ref.text
    broll = client.post(
        f"/projects/{pid}/broll/recommend",
        json={"primary_asset_id": asset_id},
    )
    assert broll.status_code == 200, broll.text

    # Streams
    assert client.get(f"/assets/{asset_id}/file").status_code == 200
    assert client.get(f"/exports/{plain['export']['id']}/file").status_code == 200
    assert client.get(f"/motion/renders/{motion['render']['id']}/file").status_code == 200

    # Motorsport / telemetry (real CSV/JSON only)
    telem_csv = os.environ.get("TELEM_CSV") or ""
    onboard = os.environ.get("ONBOARD") or ""
    trackside = os.environ.get("TRACKSIDE") or ""
    if telem_csv and Path(telem_csv).is_file():
        # missing attestation must fail
        bad = client.post(
            f"/projects/{pid}/telemetry/import",
            json={"path": telem_csv, "owner_attested": False},
        )
        assert bad.status_code == 400
        ok = client.post(
            f"/projects/{pid}/telemetry/import",
            json={"path": telem_csv, "owner_attested": True},
        )
        assert ok.status_code == 200, ok.text
        overlays = client.post(
            f"/projects/{pid}/telemetry/overlays",
            json={"telemetry_id": ok.json()["source"]["id"]},
        )
        assert overlays.status_code == 200
        summary["steps"].append({"telemetry": "csv_imported"})
    else:
        summary["steps"].append({"telemetry": "skipped_no_csv"})

    motor_assets = []
    for path in (onboard, trackside):
        if path and Path(path).is_file():
            imp = client.post(f"/projects/{pid}/import", json={"paths": [path]}).json()
            if imp["imported"]:
                motor_assets.append(imp["imported"][0]["id"])
    if len(motor_assets) >= 1:
        client.post(
            f"/projects/{pid}/motorsport/tag-camera",
            json={"asset_id": motor_assets[0], "tag": "onboard"},
        )
        if len(motor_assets) >= 2:
            client.post(
                f"/projects/{pid}/motorsport/tag-camera",
                json={"asset_id": motor_assets[1], "tag": "trackside"},
            )
            sync = client.post(
                f"/projects/{pid}/multicam/sync",
                json={"asset_ids": motor_assets, "prefer": "audio"},
            )
            summary["steps"].append({"multicam": sync.status_code})
        plan_m = client.post(
            f"/projects/{pid}/motorsport/plan",
            json={
                "asset_ids": motor_assets,
                "preset_id": "motorsport_highlight",
                "enable_slowmo": True,
            },
        )
        assert plan_m.status_code == 200, plan_m.text
        (sample_dir / "10-motorsport-plan.json").write_text(json.dumps(plan_m.json(), indent=2))
        summary["steps"].append({"motorsport_plan": plan_m.json().get("session", {}).get("id")})
        # Director automotive preset render from synthetic if needed
        auto_plan = client.post(
            f"/projects/{pid}/director/plan",
            json={
                "asset_id": asset_id,
                "preset_id": "automotive_cinematic",
                "platform": "youtube",
                "sync": True,
            },
        ).json()
        auto_mat = client.post(
            f"/director/plans/{auto_plan['plan']['id']}/materialize"
        ).json()
        auto_r = client.post(
            f"/edit-decisions/{auto_mat['decision']['id']}/render?sync=true"
        ).json()
        copy_verify(
            "automotive-director",
            Path(auto_r["export"]["output_path"]),
            "10-automotive-director.mp4",
        )

    # Speed ramps configure
    sr = client.post(
        "/motorsport/speed-ramps/configure",
        json={"enabled": True, "high_fps_speed": 0.4},
    )
    assert sr.status_code == 200

    # QA report on vertical short
    short_path = sample_dir / "03-auto-edit-shorts-9x16.mp4"
    qa = client.post(
        f"/projects/{pid}/qa/run",
        json={
            "media_path": str(short_path),
            "expected_aspect": "9:16",
            "auto_fix": False,
            "caption_path": str(sample_dir / "05-captions.srt"),
        },
    ).json()
    (sample_dir / "11-qa-report.json").write_text(json.dumps(qa, indent=2))
    summary["steps"].append({"qa": qa.get("report", {}).get("id") or "ok"})

    # Publish draft (never uploads)
    pub = client.post(
        f"/projects/{pid}/publish/prepare",
        json={"title_hint": "E2E QA Pass", "platform": "youtube_shorts"},
    )
    assert pub.status_code == 200, pub.text

    # Optimize diagnostics
    assert client.get("/optimize/diagnostics").status_code == 200

    (sample_dir / "smoke-summary.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))
PY

for f in "$SAMPLE_DIR"/*.mp4; do
  [[ -f "$f" ]] || continue
  probe_and_decode "$(basename "$f")" "$f"
done

echo "==> E2E QA pass OK — samples in $SAMPLE_DIR"
ls -lah "$SAMPLE_DIR"
