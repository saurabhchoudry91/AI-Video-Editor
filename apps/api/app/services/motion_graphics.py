"""Deterministic motion graphics — ASS/ffmpeg templates + Remotion scaffold notes.

Remotion React compositions live under apps/motion-graphics/ but are not
required for Phase 5 offline renders (Node Remotion install is optional).
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import app.config as config
from app.db.repository import StudioRepo, new_id, utc_now
from app.services.subprocess_util import require_binary, run_argv


REMOTION_STATUS = {
    "engine": "remotion",
    "status": "pending",
    "path": "apps/motion-graphics",
    "note": (
        "Remotion project scaffold is present for deterministic titles/lower-thirds/"
        "end cards, but full Node Remotion render is optional. Phase 5 offline path "
        "uses ASS + ffmpeg drawtext/ass filters for previewable deterministic output."
    ),
}


def _escape_drawtext(text: str) -> str:
    return (
        text.replace("\\", "\\\\")
        .replace(":", "\\:")
        .replace("'", "\\'")
        .replace("%", "%%")
    )


def _escape_ass(text: str) -> str:
    return text.replace("\\", r"\\").replace("{", "(").replace("}", ")")


def sanitize_title(text: str | None, *, max_len: int = 48) -> str | None:
    if not text:
        return None
    cleaned = re.sub(r"\s+", " ", text.strip())
    if len(cleaned) < 2:
        return None
    if len(cleaned) > max_len:
        cleaned = cleaned[: max_len - 1].rstrip() + "…"
    return cleaned


def plan_motion_graphics(
    *,
    project_name: str | None,
    style: str,
    title_override: str | None = None,
    lower_third: str | None = None,
    end_card: str | None = None,
    has_meaningful_content: bool = True,
) -> dict[str, Any]:
    style_l = (style or "social").lower()
    title = sanitize_title(title_override or project_name)
    if title and title.lower() in {"untitled", "new project", "test", "project"}:
        title = None

    items: list[dict[str, Any]] = []
    if title and has_meaningful_content:
        items.append(
            {
                "kind": "title",
                "text": title,
                "start_ms": 200,
                "duration_ms": 2200 if style_l != "cinematic" else 2800,
                "x": "(w-text_w)/2",
                "y": "h*0.12",
                "fontsize": 42,
                "confidence": 0.7,
                "reason": "Opening title — deterministic",
            }
        )

    lt = sanitize_title(lower_third, max_len=40)
    if lt:
        items.append(
            {
                "kind": "lower_third",
                "text": lt,
                "start_ms": 900,
                "duration_ms": 3000,
                "x": "w*0.08",
                "y": "h*0.82",
                "fontsize": 28,
                "confidence": 0.65,
                "reason": "Explicit lower-third",
            }
        )

    ec = sanitize_title(end_card, max_len=42)
    if ec:
        items.append(
            {
                "kind": "end_card",
                "text": ec,
                "start_ms": None,  # resolved at render vs duration
                "duration_ms": 2500,
                "x": "(w-text_w)/2",
                "y": "(h-text_h)/2",
                "fontsize": 40,
                "confidence": 0.7,
                "reason": "End card placard",
            }
        )

    return {
        "enabled": bool(items),
        "items": items,
        "confidence": 0.7 if items else 0.85,
        "remotion": REMOTION_STATUS,
        "reason": (
            f"{len(items)} motion-graphics placard(s)"
            if items
            else "No title/lower-third/end-card warranted"
        ),
    }


def drawtext_filters(items: list[dict[str, Any]], *, fontfile: str | None = None) -> list[str]:
    filters: list[str] = []
    font = f"fontfile={fontfile}:" if fontfile else ""
    for item in items:
        if item.get("start_ms") is None:
            continue
        text = _escape_drawtext(str(item["text"]))
        start = item["start_ms"] / 1000.0
        end = (item["start_ms"] + item["duration_ms"]) / 1000.0
        enable = f"between(t\\,{start:.2f}\\,{end:.2f})"
        box = ""
        if item["kind"] in {"lower_third", "end_card"}:
            box = "box=1:boxcolor=black@0.45:boxborderw=10:"
        filters.append(
            "drawtext="
            f"{font}"
            f"text='{text}':"
            f"fontsize={int(item['fontsize'])}:"
            "fontcolor=white:"
            "borderw=2:bordercolor=black@0.55:"
            f"{box}"
            f"x={item['x']}:y={item['y']}:"
            f"enable='{enable}'"
        )
    return filters


def write_ass_template(
    items: list[dict[str, Any]],
    *,
    duration_ms: int,
    out_path: Path,
    play_res: tuple[int, int] = (1920, 1080),
) -> Path:
    """Deterministic ASS subtitle overlays (previewable in players / ffmpeg)."""
    w, h = play_res
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {w}
PlayResY: {h}
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Title,Arial,64,&H00FFFFFF,&H000000FF,&H80000000,&H80000000,-1,0,0,0,100,100,0,0,1,3,1,8,40,40,60,1
Style: Lower,Arial,42,&H00FFFFFF,&H000000FF,&H80000000,&H80000000,-1,0,0,0,100,100,0,0,3,2,0,1,60,60,50,1
Style: End,Arial,58,&H00FFFFFF,&H000000FF,&H80000000,&H80000000,-1,0,0,0,100,100,0,0,1,3,1,5,40,40,40,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""

    def ts(ms: int) -> str:
        ms = max(0, ms)
        h_, rem = divmod(ms, 3_600_000)
        m, rem = divmod(rem, 60_000)
        s, milli = divmod(rem, 1000)
        cs = milli // 10
        return f"{h_}:{m:02d}:{s:02d}.{cs:02d}"

    events: list[str] = []
    for item in items:
        start = item.get("start_ms")
        dur = int(item.get("duration_ms") or 2000)
        if start is None and item["kind"] == "end_card":
            start = max(0, duration_ms - dur)
        if start is None:
            continue
        style = {"title": "Title", "lower_third": "Lower", "end_card": "End"}.get(
            item["kind"], "Title"
        )
        text = _escape_ass(str(item["text"]))
        events.append(
            f"Dialogue: 0,{ts(int(start))},{ts(int(start) + dur)},{style},,0,0,0,,{text}"
        )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(header + "\n".join(events) + "\n", encoding="utf-8")
    return out_path


def render_motion_preview(
    repo: StudioRepo,
    *,
    project_id: str,
    title: str | None,
    lower_third: str | None = None,
    end_card: str | None = None,
    style: str = "social",
    width: int = 1280,
    height: int = 720,
    duration_s: float = 5.0,
) -> dict[str, Any]:
    """Render a deterministic preview slate with ASS overlays (no Remotion required)."""
    plan = plan_motion_graphics(
        project_name=title,
        style=style,
        title_override=title,
        lower_third=lower_third,
        end_card=end_card,
    )
    out_dir = config.DATA_DIR / "motion"
    out_dir.mkdir(parents=True, exist_ok=True)
    rid = new_id("mgr_")
    ass_path = out_dir / f"{rid}.ass"
    mp4_path = out_dir / f"{rid}_preview.mp4"
    duration_ms = int(duration_s * 1000)
    # Resolve end cards against duration
    items = []
    for it in plan["items"]:
        it = dict(it)
        if it.get("start_ms") is None and it["kind"] == "end_card":
            it["start_ms"] = max(0, duration_ms - int(it["duration_ms"]))
        items.append(it)
    write_ass_template(items, duration_ms=duration_ms, out_path=ass_path, play_res=(width, height))

    ffmpeg = require_binary("ffmpeg")
    ass_esc = str(ass_path.resolve()).replace("\\", "/").replace(":", "\\:")
    result = run_argv(
        [
            ffmpeg,
            "-y",
            "-f",
            "lavfi",
            "-i",
            f"color=c=0x10151d:s={width}x{height}:d={duration_s}:r=30",
            "-f",
            "lavfi",
            "-i",
            "anullsrc=r=48000:cl=stereo",
            "-vf",
            f"ass='{ass_esc}'",
            "-t",
            str(duration_s),
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-shortest",
            str(mp4_path),
        ],
        timeout=120.0,
    )
    if result.code != 0 or not mp4_path.exists():
        raise RuntimeError(f"Motion preview failed: {result.stderr or result.stdout}")

    # Decode check
    decode = run_argv(
        [ffmpeg, "-v", "error", "-i", str(mp4_path), "-f", "null", "-"],
        timeout=30.0,
    )
    if decode.code != 0:
        raise RuntimeError(f"Preview decode failed: {decode.stderr}")

    record = repo.insert_motion_render(
        {
            "id": rid,
            "project_id": project_id,
            "template_id": None,
            "output_path": str(mp4_path),
            "preview_path": str(mp4_path),
            "params_json": json.dumps(
                {"plan": plan, "ass": str(ass_path), "remotion": REMOTION_STATUS}
            ),
            "created_at": utc_now(),
        }
    )
    return {
        "render": record,
        "plan": plan,
        "ass_path": str(ass_path),
        "remotion": REMOTION_STATUS,
    }


def seed_motion_templates(repo: StudioRepo) -> list[dict[str, Any]]:
    templates = [
        {
            "slug": "title_card_ass",
            "name": "Title Card (ASS)",
            "engine": "ass",
            "definition": {"kinds": ["title"], "remotion": False},
        },
        {
            "slug": "lower_third_ass",
            "name": "Lower Third (ASS)",
            "engine": "ass",
            "definition": {"kinds": ["lower_third"], "remotion": False},
        },
        {
            "slug": "end_card_ass",
            "name": "End Card (ASS)",
            "engine": "ass",
            "definition": {"kinds": ["end_card"], "remotion": False},
        },
        {
            "slug": "remotion_title_pending",
            "name": "Remotion Title (pending)",
            "engine": "remotion",
            "definition": {"status": "pending", **REMOTION_STATUS},
        },
    ]
    out = []
    for t in templates:
        existing = repo.get_motion_template_by_slug(t["slug"])
        if existing:
            out.append(existing)
            continue
        out.append(
            repo.insert_motion_template(
                {
                    "id": new_id("mtl_"),
                    "slug": t["slug"],
                    "name": t["name"],
                    "engine": t["engine"],
                    "definition_json": json.dumps(t["definition"]),
                    "created_at": utc_now(),
                }
            )
        )
    return out
