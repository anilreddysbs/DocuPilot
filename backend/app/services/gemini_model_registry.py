"""Dynamic Gemini model discovery, free-tier filtering, ranking, and 6h cache."""

from __future__ import annotations

import threading
import time
from collections.abc import Iterable
from datetime import UTC, datetime
from typing import Any, Protocol

from google import genai
from google.genai import types

from app.core.config import Settings
from app.core.logging import get_logger
from app.schemas.ai import AIStatusResponse, DiscoveredModelInfo, ModelExecutionInfo

logger = get_logger(__name__)

DISALLOWED_MODEL_KEYWORDS = (
    "embedding",
    "imagen",
    "veo",
    "lyria",
    "tts",
    "audio",
    "aqa",
    "robotics",
    "bison",
    "gecko",
    "learnlm",
    "gemma",
)

PREVIEW_OR_EXPERIMENTAL_KEYWORDS = (
    "-exp",
    "experimental",
    "-preview",
    "preview",
    "deprecated",
    "retired",
)


class ModelDiscoveryClientProtocol(Protocol):
    """Protocol for listing Gemini models (mockable in tests without a live API key)."""

    def list_models(self) -> Iterable[Any]: ...


class GoogleGenAIModelDiscoveryClient:
    """Official google-genai SDK model listing adapter."""

    def __init__(self, api_key: str, timeout_seconds: int = 20) -> None:
        self._client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(
                timeout=timeout_seconds * 1000,
                retry_options=types.HttpRetryOptions(attempts=1),
            ),
        )

    def list_models(self) -> Iterable[types.Model]:
        # Iterating the SDK Pager walks all paginated pages transparently.
        return list(self._client.models.list())


def normalize_model_id(raw_name: str | None) -> str:
    """Normalize resource names such as 'models/gemini-3.8-flash' -> 'gemini-3.8-flash'."""
    name = (raw_name or "").strip()
    for prefix in ("publishers/google/models/", "models/"):
        if name.startswith(prefix):
            name = name[len(prefix) :]
    return name.strip()


def is_disallowed_model_family(model_id: str, display_name: str, description: str) -> bool:
    """Exclude embedding, image-only, audio-only, TTS, and unrelated model families."""
    haystack = f"{model_id} {display_name}".lower()
    if any(tok in haystack for tok in DISALLOWED_MODEL_KEYWORDS):
        return True
    if "image generation" in description.lower() or "text-to-speech" in description.lower():
        return True
    return False


def is_preview_or_retired_model(model_id: str, display_name: str, description: str) -> bool:
    """Detect preview, experimental, deprecated, or retired models."""
    id_lower = model_id.lower()
    if any(tok in id_lower for tok in ("-exp", "-preview", "experimental", "preview")):
        return True
    meta_lower = f"{display_name} {description}".lower()
    return any(tok in meta_lower for tok in ("deprecated", "retired", "experimental"))


def supports_generate_content(supported_actions: list[str] | None) -> bool:
    """Inspect Model.supported_actions from google-genai for generateContent support."""
    if not supported_actions:
        return False
    return any(action.strip().lower() == "generatecontent" for action in supported_actions)


class GeminiModelRegistry:
    """Thread-safe model discovery cache, free-tier allowlist filter, and execution tracker."""

    def __init__(
        self,
        settings: Settings,
        discovery_client: ModelDiscoveryClientProtocol | None = None,
    ) -> None:
        self._settings = settings
        self._discovery_client = discovery_client
        self._lock = threading.RLock()
        self._cached_models: list[DiscoveredModelInfo] = []
        self._cached_at_epoch: float | None = None
        self._cached_at_iso: str | None = None
        self._expires_at_iso: str | None = None
        self._discovery_status: str = "unconfigured"
        self._discovery_note: str = ""
        self._unavailable_reasons: dict[str, str] = {}
        self._rate_limited_until: dict[str, float] = {}
        self._last_execution: ModelExecutionInfo | None = None

    def _resolve_discovery_client(self) -> ModelDiscoveryClientProtocol | None:
        if self._discovery_client is not None:
            return self._discovery_client
        api_key = self._settings.gemini_api_key.strip()
        if not api_key:
            return None
        return GoogleGenAIModelDiscoveryClient(
            api_key=api_key,
            timeout_seconds=min(20, self._settings.gemini_timeout_seconds),
        )

    def _is_cache_valid(self) -> bool:
        if self._cached_at_epoch is None:
            return False
        return (time.time() - self._cached_at_epoch) < self._settings.gemini_model_cache_ttl_seconds

    def _primary_id(self) -> str:
        return normalize_model_id(self._settings.gemini_model)

    def _build_ranked_candidates(self, raw_models: Iterable[Any]) -> list[DiscoveredModelInfo]:
        allowed = set(self._settings.gemini_allowed_models_list)
        candidate_order = self._settings.gemini_candidate_order
        rank_map = {model_id: idx for idx, model_id in enumerate(candidate_order)}
        primary_id = self._primary_id()

        discovered_by_id: dict[str, DiscoveredModelInfo] = {}
        for item in raw_models:
            raw_name = getattr(item, "name", "") or ""
            model_id = normalize_model_id(raw_name)
            if not model_id or model_id not in allowed or model_id not in rank_map:
                continue

            display_name = getattr(item, "display_name", None) or ""
            description = getattr(item, "description", None) or ""
            supported_actions = list(getattr(item, "supported_actions", None) or [])

            if not supports_generate_content(supported_actions):
                continue
            if is_disallowed_model_family(model_id, display_name, description):
                continue

            preview_flag = is_preview_or_retired_model(model_id, display_name, description)
            if preview_flag and not self._settings.gemini_allow_preview_models:
                continue

            discovered_by_id[model_id] = DiscoveredModelInfo(
                model_id=model_id,
                raw_name=raw_name or f"models/{model_id}",
                display_name=display_name or model_id,
                description=description[:240],
                supported_actions=supported_actions,
                input_token_limit=getattr(item, "input_token_limit", None),
                output_token_limit=getattr(item, "output_token_limit", None),
                supports_generate_content=True,
                is_preview_or_experimental=preview_flag,
                is_primary=(model_id == primary_id),
                priority_rank=rank_map[model_id],
                unavailable_reason=self._unavailable_reasons.get(model_id),
            )

        ordered = sorted(discovered_by_id.values(), key=lambda m: m.priority_rank)
        return ordered

    def refresh_models(self, clear_unavailable: bool = True) -> list[DiscoveredModelInfo]:
        """Query Gemini models.list(), filter against free-tier allowlist, and update cache."""
        with self._lock:
            if clear_unavailable:
                self._unavailable_reasons.clear()
                self._rate_limited_until.clear()

            client = self._resolve_discovery_client()
            if client is None:
                self._cached_models = []
                self._cached_at_epoch = None
                self._cached_at_iso = None
                self._expires_at_iso = None
                self._discovery_status = "unconfigured"
                self._discovery_note = "GEMINI_API_KEY is not configured."
                return []

            try:
                raw_models = list(client.list_models())
                ranked = self._build_ranked_candidates(raw_models)
                now = time.time()
                ttl = self._settings.gemini_model_cache_ttl_seconds
                self._cached_models = ranked
                self._cached_at_epoch = now
                self._cached_at_iso = datetime.fromtimestamp(now, tz=UTC).isoformat()
                self._expires_at_iso = datetime.fromtimestamp(now + ttl, tz=UTC).isoformat()
                if ranked:
                    self._discovery_status = "ready"
                    self._discovery_note = (
                        f"Discovered {len(ranked)} eligible allowlisted Flash model(s)."
                    )
                else:
                    self._discovery_status = "empty"
                    self._discovery_note = (
                        "Model discovery returned no eligible allowlisted models."
                    )
                logger.info(
                    "Refreshed Gemini model registry: eligible=%s",
                    [m.model_id for m in ranked],
                )
                return list(ranked)
            except Exception as exc:
                err_name = type(exc).__name__
                logger.warning(
                    "Gemini model discovery failed (%s); keeping safe fallback.",
                    err_name,
                )
                self._discovery_status = "discovery_failed"
                self._discovery_note = (
                    "Model discovery temporarily unavailable; falling back to configured primary."
                )
                if self._cached_models:
                    return [
                        m.model_copy(
                            update={"unavailable_reason": self._unavailable_reasons.get(m.model_id)}
                        )
                        for m in self._cached_models
                    ]
                return []

    def get_eligible_models(self, force_refresh: bool = False) -> list[DiscoveredModelInfo]:
        """Return cached eligible models, refreshing if expired or requested."""
        with self._lock:
            if not force_refresh and self._is_cache_valid():
                return [
                    m.model_copy(
                        update={"unavailable_reason": self._unavailable_reasons.get(m.model_id)}
                    )
                    for m in self._cached_models
                ]
        return self.refresh_models(clear_unavailable=force_refresh)

    def get_candidate_model_ids(self) -> list[str]:
        """Return ordered candidate model IDs for planner execution (without unavailable ones)."""
        eligible = self.get_eligible_models(force_refresh=False)
        with self._lock:
            now = time.monotonic()
            expired = [
                model_id for model_id, until in self._rate_limited_until.items()
                if until <= now
            ]
            for model_id in expired:
                self._rate_limited_until.pop(model_id, None)
            usable = [
                m.model_id for m in eligible
                if m.model_id not in self._unavailable_reasons
                and m.model_id not in self._rate_limited_until
            ]
            if usable:
                return usable if self._settings.gemini_auto_fallback else usable[:1]

            # If discovery failed and no cache exists, attempt configured primary model safely
            if self._discovery_status == "discovery_failed":
                primary = self._primary_id()
                if (
                    primary in set(self._settings.gemini_allowed_models_list)
                    and primary not in self._unavailable_reasons
                    and primary not in self._rate_limited_until
                ):
                    return [primary]

            return []

    def mark_model_unavailable(self, model_id: str, reason: str) -> None:
        """Mark a candidate temporarily unavailable (e.g. 404 or schema incompatibility)."""
        norm_id = normalize_model_id(model_id)
        with self._lock:
            self._unavailable_reasons[norm_id] = reason
            self._cached_models = [
                m.model_copy(
                    update={"unavailable_reason": reason}
                    if m.model_id == norm_id
                    else {}
                )
                for m in self._cached_models
            ]

    def mark_model_rate_limited(self, model_id: str, cooldown_seconds: int = 60) -> None:
        """Temporarily skip a model after a model-specific 429 without disabling it forever."""
        norm_id = normalize_model_id(model_id)
        with self._lock:
            self._rate_limited_until[norm_id] = time.monotonic() + max(1, cooldown_seconds)

    def record_execution(self, execution: ModelExecutionInfo) -> None:
        """Record the latest execution outcome for diagnostics and /api/ai/status."""
        with self._lock:
            self._last_execution = execution

    def get_status(self, trigger_discovery: bool = False) -> AIStatusResponse:
        """Return sanitized AI model registry status without exposing secrets."""
        with self._lock:
            configured = bool(self._settings.gemini_api_key.strip()) or (
                self._discovery_client is not None
            )
            if not configured:
                eligible: list[DiscoveredModelInfo] = []
                status_val = "unconfigured"
                note = "GEMINI_API_KEY is not configured on the backend."
            else:
                if trigger_discovery or not self._is_cache_valid():
                    eligible = self.get_eligible_models(force_refresh=False)
                else:
                    eligible = [
                        m.model_copy(
                            update={"unavailable_reason": self._unavailable_reasons.get(m.model_id)}
                        )
                        for m in self._cached_models
                    ]
                status_val = self._discovery_status  # type: ignore[assignment]
                note = self._discovery_note

            return AIStatusResponse(
                gemini_configured=configured,
                auto_fallback_enabled=self._settings.gemini_auto_fallback,
                allow_preview_models=self._settings.gemini_allow_preview_models,
                primary_model=self._primary_id(),
                configured_fallbacks=self._settings.gemini_fallback_models_list,
                allowed_models=self._settings.gemini_allowed_models_list,
                eligible_models=eligible,
                cached_at=self._cached_at_iso,
                cache_expires_at=self._expires_at_iso,
                cache_ttl_seconds=self._settings.gemini_model_cache_ttl_seconds,
                discovery_status=status_val,  # type: ignore[arg-type]
                discovery_note=note,
                last_execution=self._last_execution,
            )
