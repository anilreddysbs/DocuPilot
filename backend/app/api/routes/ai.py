"""Authenticated AI model discovery and status endpoints."""

from __future__ import annotations

import anyio
from fastapi import APIRouter, Depends, Request

from app.core.security import SessionPayload, require_authenticated_session
from app.schemas.ai import AIStatusResponse, DiscoveredModelInfo
from app.services.gemini_model_registry import GeminiModelRegistry

router = APIRouter(prefix="/ai", tags=["ai"])


def get_model_registry(request: Request) -> GeminiModelRegistry:
    return request.app.state.gemini_registry


@router.get("/status", response_model=AIStatusResponse)
async def get_ai_status(
    _session: SessionPayload = Depends(require_authenticated_session),
    registry: GeminiModelRegistry = Depends(get_model_registry),
) -> AIStatusResponse:
    """Return Gemini discovery status, eligible models, cache expiry, and last execution info."""
    return await anyio.to_thread.run_sync(registry.get_status, True)


@router.post("/refresh-models", response_model=AIStatusResponse)
async def refresh_ai_models(
    _session: SessionPayload = Depends(require_authenticated_session),
    registry: GeminiModelRegistry = Depends(get_model_registry),
) -> AIStatusResponse:
    """Force-refresh eligible Gemini models from the server-side API key."""
    await anyio.to_thread.run_sync(registry.refresh_models, True)
    return await anyio.to_thread.run_sync(registry.get_status, False)


@router.get("/models", response_model=list[DiscoveredModelInfo])
async def list_eligible_ai_models(
    _session: SessionPayload = Depends(require_authenticated_session),
    registry: GeminiModelRegistry = Depends(get_model_registry),
) -> list[DiscoveredModelInfo]:
    """Return sanitized metadata for discovered, allowlisted Gemini models."""
    return await anyio.to_thread.run_sync(registry.get_eligible_models, False)
