"""Schemas for Gemini model discovery, eligibility status, and execution observability."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class DiscoveredModelInfo(BaseModel):
    """Sanitized metadata for an approved, eligible Gemini model."""

    model_id: str
    raw_name: str
    display_name: str = ""
    description: str = ""
    supported_actions: list[str] = Field(default_factory=list)
    input_token_limit: int | None = None
    output_token_limit: int | None = None
    supports_generate_content: bool = True
    is_preview_or_experimental: bool = False
    is_primary: bool = False
    priority_rank: int = 0
    unavailable_reason: str | None = None


class ModelExecutionInfo(BaseModel):
    """Structured observability record for a Gemini planning execution."""

    selected_model: str
    actual_model_used: str
    fallback_occurred: bool = False
    attempts: int = Field(default=1, ge=1)
    last_http_status: int | None = None
    execution_duration_ms: int = Field(default=0, ge=0)
    failure_reason: str | None = None
    status_notice: str | None = None


class AIStatusResponse(BaseModel):
    """Authenticated status report for Gemini model discovery and recent fallback state."""

    gemini_configured: bool
    auto_fallback_enabled: bool
    allow_preview_models: bool
    primary_model: str
    configured_fallbacks: list[str] = Field(default_factory=list)
    allowed_models: list[str] = Field(default_factory=list)
    eligible_models: list[DiscoveredModelInfo] = Field(default_factory=list)
    cached_at: str | None = None
    cache_expires_at: str | None = None
    cache_ttl_seconds: int
    discovery_status: Literal["ready", "unconfigured", "discovery_failed", "empty"]
    discovery_note: str = ""
    quota_disclaimer: str = (
        "Model discovery confirms API visibility and capability, not active project quota."
    )
    last_execution: ModelExecutionInfo | None = None
