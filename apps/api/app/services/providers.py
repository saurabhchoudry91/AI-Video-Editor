"""AI provider abstraction — rule-based offline required; cloud optional with consent."""

from __future__ import annotations

import json
import os
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

import app.config as config
from app.db.repository import StudioRepo, utc_now


OFFLINE_LIMITS = (
    "Offline rule-based director uses scenes, transcript segments, silence cues, "
    "and preset heuristics only. It does not watch full video frames or invent "
    "visual events. Cloud providers are optional and require explicit consent "
    "before any project text/summaries leave this machine."
)


class ProviderError(RuntimeError):
    pass


class DirectorProvider(ABC):
    name: str

    @abstractmethod
    def available(self) -> bool: ...

    @abstractmethod
    def describe(self) -> dict[str, Any]: ...

    @abstractmethod
    def propose_strategy(self, context: dict[str, Any]) -> dict[str, Any]:
        """Return strategy hints (not raw shell)."""


class RuleBasedProvider(DirectorProvider):
    name = "rule_based"

    def available(self) -> bool:
        return True

    def describe(self) -> dict[str, Any]:
        return {
            "id": self.name,
            "label": "Rule-based (offline)",
            "available": True,
            "requires_consent": False,
            "requires_network": False,
            "limits": OFFLINE_LIMITS,
        }

    def propose_strategy(self, context: dict[str, Any]) -> dict[str, Any]:
        preset = context.get("preset") or {}
        transcript = context.get("transcript_text") or ""
        scenes = context.get("scenes") or []
        silences = context.get("silences") or []
        style = (context.get("style_notes") or "").lower()
        platform = (context.get("platform") or "").lower()

        pace = preset.get("pace", "medium")
        if "fast" in style or "viral" in style or "short" in platform:
            pace = "fast"
        if "slow" in style or "cinematic" in style or "calm" in style:
            pace = "slow"

        return {
            "provider": self.name,
            "pace": pace,
            "max_pause_ms": preset.get("max_pause_ms", 600),
            "transition_default": preset.get("transition_default", "cut"),
            "colour_preset": preset.get("colour_preset", "natural"),
            "captions_enabled": bool(preset.get("captions_enabled", True)),
            "captions_burn_in": bool(preset.get("captions_burn_in", False)),
            "prefer_speech_protection": True,
            "scene_count": len(scenes),
            "silence_count": len(silences),
            "has_transcript": bool(transcript.strip()),
            "representations": (
                f"Rule-based plan for preset={preset.get('id')} platform={platform or 'generic'} "
                f"using {len(scenes)} scene(s), {len(silences)} silence cue(s), "
                f"transcript={'yes' if transcript.strip() else 'no'}."
            ),
            "representations_used": [
                "scenes",
                "transcript_segments" if transcript else None,
                "silence_cues",
                "preset_heuristics",
                "user_style_notes",
            ],
        }


class OllamaProvider(DirectorProvider):
    name = "ollama"

    def __init__(self, endpoint: str | None = None, model: str | None = None):
        self.endpoint = endpoint or os.environ.get("AVSP_OLLAMA_URL", "http://127.0.0.1:11434")
        self.model = model or os.environ.get("AVSP_OLLAMA_MODEL", "llama3.2")

    def available(self) -> bool:
        # Local probe without sending project content
        try:
            import urllib.request

            with urllib.request.urlopen(f"{self.endpoint}/api/tags", timeout=0.5) as resp:
                return resp.status == 200
        except Exception:  # noqa: BLE001
            return False

    def describe(self) -> dict[str, Any]:
        return {
            "id": self.name,
            "label": "Ollama (local)",
            "available": self.available(),
            "requires_consent": False,
            "requires_network": False,
            "endpoint": self.endpoint,
            "model": self.model,
            "limits": "Optional local LLM. Not required; falls back to rule-based if unavailable.",
            "status": "stub_ready" if not self.available() else "reachable",
        }

    def propose_strategy(self, context: dict[str, Any]) -> dict[str, Any]:
        # Phase 4: do not call remote/local LLM with project data unless explicitly enabled later.
        # Always fall through to rule-based semantics with an ollama tag.
        base = RuleBasedProvider().propose_strategy(context)
        base["provider"] = self.name
        base["note"] = (
            "Ollama strategy generation is stubbed in Phase 4 — using rule-based "
            "strategy shape. Full local prompt wiring comes later."
        )
        return base


def _cloud_status(*, has_key: bool, online: bool) -> str:
    if not online:
        return "offline — local rule-based path remains available"
    if not has_key:
        return "online — set API key env to enable stub readiness"
    return "online_ready — consent still required before any cloud call"


class OpenAIProvider(DirectorProvider):
    name = "openai"

    def available(self) -> bool:
        return bool(os.environ.get("AVSP_OPENAI_API_KEY"))

    def describe(self) -> dict[str, Any]:
        from app.services.connectivity import probe_internet

        online = bool(probe_internet(timeout_s=1.5).get("online"))
        has_key = self.available()
        return {
            "id": self.name,
            "label": "OpenAI (optional)",
            "available": has_key and online,
            "requires_consent": True,
            "requires_network": True,
            "has_credential": has_key,
            "internet_online": online,
            "limits": "Cloud. Requires internet + consent gate. Credentials via env/secure store only — never logged.",
            "status": _cloud_status(has_key=has_key, online=online),
        }

    def propose_strategy(self, context: dict[str, Any]) -> dict[str, Any]:
        raise ProviderError(
            "OpenAI provider stub: enable only after consent; not executed in Phase 4 offline path."
        )


class AnthropicProvider(DirectorProvider):
    name = "anthropic"

    def available(self) -> bool:
        return bool(os.environ.get("AVSP_ANTHROPIC_API_KEY"))

    def describe(self) -> dict[str, Any]:
        from app.services.connectivity import probe_internet

        online = bool(probe_internet(timeout_s=1.5).get("online"))
        has_key = self.available()
        return {
            "id": self.name,
            "label": "Anthropic (optional)",
            "available": has_key and online,
            "requires_consent": True,
            "requires_network": True,
            "has_credential": has_key,
            "internet_online": online,
            "limits": "Cloud. Requires internet + consent gate. Credentials via env/secure store only — never logged.",
            "status": _cloud_status(has_key=has_key, online=online),
        }

    def propose_strategy(self, context: dict[str, Any]) -> dict[str, Any]:
        raise ProviderError(
            "Anthropic provider stub: enable only after consent; not executed in Phase 4 offline path."
        )


PROVIDERS: dict[str, DirectorProvider] = {
    "rule_based": RuleBasedProvider(),
    "ollama": OllamaProvider(),
    "openai": OpenAIProvider(),
    "anthropic": AnthropicProvider(),
}


def list_providers() -> list[dict[str, Any]]:
    return [p.describe() for p in PROVIDERS.values()]


def get_provider(name: str) -> DirectorProvider:
    if name not in PROVIDERS:
        raise ProviderError(f"Unknown provider: {name}")
    return PROVIDERS[name]


def credential_store_path() -> Path:
    path = config.DATA_DIR / "secrets"
    path.mkdir(parents=True, exist_ok=True)
    return path / "provider_flags.json"


def save_provider_flags(repo: StudioRepo, provider: str, *, enabled: bool, consent: bool) -> dict[str, Any]:
    """Persist enable/consent flags only — never API key material."""
    now = utc_now()
    with repo.connect() as conn:
        row = conn.execute(
            "SELECT id FROM provider_settings WHERE provider = ?", (provider,)
        ).fetchone()
        if row:
            conn.execute(
                """
                UPDATE provider_settings
                SET enabled = ?, consent_external = ?, updated_at = ?,
                    has_credential = ?
                WHERE provider = ?
                """,
                (
                    1 if enabled else 0,
                    1 if consent else 0,
                    now,
                    1 if PROVIDERS[provider].available() else 0,
                    provider,
                ),
            )
        else:
            from app.db.repository import new_id

            conn.execute(
                """
                INSERT INTO provider_settings(
                    id, provider, enabled, consent_external, endpoint, model,
                    has_credential, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    new_id("prv_"),
                    provider,
                    1 if enabled else 0,
                    1 if consent else 0,
                    None,
                    None,
                    1 if PROVIDERS[provider].available() else 0,
                    now,
                ),
            )
        conn.commit()
    # Mirror non-secret flags to disk for transparency
    flags_path = credential_store_path()
    existing: dict[str, Any] = {}
    if flags_path.exists():
        existing = json.loads(flags_path.read_text(encoding="utf-8"))
    existing[provider] = {
        "enabled": enabled,
        "consent_external": consent,
        "updated_at": now,
        # Explicitly do not store secrets
    }
    flags_path.write_text(json.dumps(existing, indent=2), encoding="utf-8")
    return existing[provider]
