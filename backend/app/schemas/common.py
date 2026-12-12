"""Common health, config, and error response schemas."""

from __future__ import annotations

from pydantic import BaseModel


class HealthResponse(BaseModel):
    """Health check payload."""

    status: str
    app_name: str
    version: str
    environment: str
    stateless_server: bool = True


class PublicConfigResponse(BaseModel):
    """Non-sensitive runtime configuration exposed to the frontend."""

    app_name: str
    environment: str
    auth_required: bool
    max_upload_mb: int
    max_document_pages: int
    gemini_configured: bool
    gemini_model: str
    libreoffice_available: bool
    storage_mode: str = "browser_indexeddb"
    using_dev_default_password: bool = False


class ErrorResponse(BaseModel):
    """Standardized API error response."""

    detail: str
    code: str = "request_error"
