"""Authentication request and response schemas."""

from __future__ import annotations

from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    """Password login payload."""

    password: str = Field(min_length=1, max_length=256)


class SessionResponse(BaseModel):
    """Current session status."""

    authenticated: bool
    expires_at: int | None = None
    environment: str
