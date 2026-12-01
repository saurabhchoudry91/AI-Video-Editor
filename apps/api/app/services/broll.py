"""B-roll recommendations from project footage / stills by transcript keywords."""

from __future__ import annotations

import json
import re
from typing import Any

from app.db.repository import StudioRepo, new_id, utc_now


_STOP = {
    "the",
    "a",
    "an",
    "and",
    "or",
    "to",
    "of",
    "in",
    "on",
    "for",
    "is",
    "are",
    "was",
    "were",
    "this",
    "that",
    "with",
    "as",
    "at",
    "be",
    "by",
    "it",
    "from",
    "we",
    "you",
    "i",
    "they",
    "he",
    "she",
    "our",
    "your",
}


def recommend_broll(
    repo: StudioRepo,
    *,
    project_id: str,
    primary_asset_id: str | None = None,
    keywords: list[str] | None = None,
    licence_type: str = "project_owned",
    attribution: str | None = None,
) -> dict[str, Any]:
    """Recommend B-roll from project media only — no stock downloads."""
    project = repo.get_project(project_id)
    if not project:
        raise ValueError("Project not found")

    assets = repo.list_assets(project_id)
    videos = [a for a in assets if a.get("kind") == "video"]
    stills = [a for a in assets if a.get("kind") in {"image", "still", "photo"}]

    primary = None
    if primary_asset_id:
        primary = repo.get_asset(primary_asset_id)
    elif videos:
        primary = videos[0]

    extracted = list(keywords or [])
    if not extracted and primary:
        transcript = repo.get_transcript(primary["id"])
        extracted = _keywords_from_transcript(transcript)

    candidates = [a for a in assets if primary is None or a["id"] != primary["id"]]
    # Prefer non-primary videos + stills
    ranked: list[tuple[float, dict[str, Any], str]] = []
    for asset in candidates:
        score, reason = _score_asset(asset, extracted)
        if score > 0:
            ranked.append((score, asset, reason))
    ranked.sort(key=lambda x: -x[0])

    # Clear previous suggestions for project (replace set)
    repo.clear_broll_suggestions(project_id)

    suggestions: list[dict[str, Any]] = []
    for score, asset, reason in ranked[:12]:
        kw = _best_keyword(asset, extracted)
        row = repo.insert_broll_suggestion(
            {
                "id": new_id("brl_"),
                "project_id": project_id,
                "asset_id": asset["id"],
                "keyword": kw,
                "score": round(score, 3),
                "licence_type": licence_type,
                "attribution": attribution or f"Project asset {asset.get('filename')}",
                "reason": reason,
                "created_at": utc_now(),
            }
        )
        suggestions.append(row)

    fallback_a_roll = None
    if not suggestions and primary:
        fallback_a_roll = {
            "asset_id": primary["id"],
            "reason": "No B-roll candidates matched — fall back to A-roll coverage",
            "licence_type": licence_type,
            "attribution": attribution or "Primary A-roll",
        }
        # Record fallback as low-score suggestion pointing at primary
        row = repo.insert_broll_suggestion(
            {
                "id": new_id("brl_"),
                "project_id": project_id,
                "asset_id": primary["id"],
                "keyword": None,
                "score": 0.1,
                "licence_type": licence_type,
                "attribution": fallback_a_roll["attribution"],
                "reason": fallback_a_roll["reason"],
                "created_at": utc_now(),
            }
        )
        suggestions.append(row)

    return {
        "suggestions": suggestions,
        "keywords": extracted,
        "fallback_a_roll": fallback_a_roll,
        "stock_downloads": False,
        "note": "Recommendations use project footage/stills only — no unauthorized stock",
        "pool": {"videos": len(videos), "stills": len(stills), "candidates": len(candidates)},
    }


def _keywords_from_transcript(transcript: dict[str, Any] | None) -> list[str]:
    if not transcript:
        return []
    text = transcript.get("text") or ""
    try:
        segments = json.loads(transcript.get("segments_json") or "[]")
        if not text and segments:
            text = " ".join(str(s.get("text") or "") for s in segments)
    except json.JSONDecodeError:
        pass
    words = re.findall(r"[A-Za-z][A-Za-z0-9'-]{2,}", text.lower())
    counts: dict[str, int] = {}
    for w in words:
        if w in _STOP:
            continue
        counts[w] = counts.get(w, 0) + 1
    ranked = sorted(counts.items(), key=lambda x: (-x[1], x[0]))
    return [w for w, _ in ranked[:16]]


def _score_asset(asset: dict[str, Any], keywords: list[str]) -> tuple[float, str]:
    name = (asset.get("filename") or asset.get("path") or "").lower()
    kind = asset.get("kind") or ""
    score = 0.0
    hits: list[str] = []
    for kw in keywords:
        if kw and kw.lower() in name:
            score += 1.0
            hits.append(kw)
    if kind in {"image", "still", "photo"}:
        score += 0.35
    if kind == "video" and not hits:
        score += 0.15  # weak generic B-roll candidate
    if hits:
        return score, f"Filename matched keyword(s): {', '.join(hits)}"
    if kind in {"image", "still", "photo"}:
        return score, "Still image available as cutaway"
    if kind == "video":
        return score, "Secondary video clip in project pool"
    return 0.0, "Skipped"


def _best_keyword(asset: dict[str, Any], keywords: list[str]) -> str | None:
    name = (asset.get("filename") or "").lower()
    for kw in keywords:
        if kw.lower() in name:
            return kw
    return keywords[0] if keywords else None
