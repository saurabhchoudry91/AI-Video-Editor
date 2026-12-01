"""Minimal deterministic titles / lower-thirds via ffmpeg drawtext.

No animated spam — only when content warrants a label.
"""

from __future__ import annotations

import re
from typing import Any


def _escape_drawtext(text: str) -> str:
    # Escape characters special to drawtext
    return (
        text.replace("\\", "\\\\")
        .replace(":", "\\:")
        .replace("'", "\\'")
        .replace("%", "%%")
    )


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
    has_meaningful_content: bool = True,
) -> dict[str, Any]:
    """Decide whether to place a title and/or lower-third.

    Titles appear only when a real name/title is provided.
    Lower-thirds only when an explicit label is supplied (never invented).
    """
    style_l = (style or "social").lower()
    title = sanitize_title(title_override or project_name)
    # Skip generic placeholder project names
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
                "fontsize": 36,
                "confidence": 0.65,
                "reason": "Opening title from project/name — deterministic, no animation spam",
            }
        )

    lt = sanitize_title(lower_third, max_len=40)
    if lt:
        items.append(
            {
                "kind": "lower_third",
                "text": lt,
                "start_ms": 800,
                "duration_ms": 3000,
                "x": "w*0.08",
                "y": "h*0.82",
                "fontsize": 28,
                "confidence": 0.6,
                "reason": "Explicit lower-third label provided by user/plan",
            }
        )

    return {
        "enabled": bool(items),
        "items": items,
        "confidence": 0.65 if items else 0.85,
        "reason": (
            f"{len(items)} motion-graphics placard(s)"
            if items
            else "No title/lower-third warranted — keep picture clean"
        ),
    }


def drawtext_filters(items: list[dict[str, Any]], *, fontfile: str | None = None) -> list[str]:
    """Build drawtext filter strings for planned items."""
    filters: list[str] = []
    font = f"fontfile={fontfile}:" if fontfile else ""
    for item in items:
        text = _escape_drawtext(str(item["text"]))
        start = item["start_ms"] / 1000.0
        end = (item["start_ms"] + item["duration_ms"]) / 1000.0
        enable = f"between(t\\,{start:.2f}\\,{end:.2f})"
        # Soft shadow via borderw; box for lower-thirds only
        box = ""
        if item["kind"] == "lower_third":
            box = "box=1:boxcolor=black@0.45:boxborderw=8:"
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
