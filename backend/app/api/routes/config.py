"""Public configuration endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.core.config import Settings, get_settings
from app.schemas.common import PublicConfigResponse

router = APIRouter(tags=["config"])


@router.get("/config", response_model=PublicConfigResponse)
def get_public_config(settings: Settings = Depends(get_settings)) -> PublicConfigResponse:
    """Return safe public limits and capability flags (never secrets)."""
    return PublicConfigResponse(
        app_name=settings.app_name,
        environment=settings.app_env,
        auth_required=True,
        max_upload_mb=settings.max_upload_mb,
        max_document_pages=settings.max_document_pages,
        gemini_configured=bool(settings.gemini_api_key.strip()),
        gemini_model=settings.gemini_model,
        libreoffice_available=settings.detect_libreoffice_binary() is not None,
        storage_mode="browser_indexeddb",
        using_dev_default_password=(
            not settings.is_production and not settings.app_access_password
        ),
    )
