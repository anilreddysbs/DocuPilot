"""Single-user session authentication endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status

from app.core.config import Settings, get_settings
from app.core.logging import get_logger
from app.core.security import (
    LoginRateLimiter,
    SessionPayload,
    create_session_token,
    get_client_key,
    get_optional_session,
    verify_password,
)
from app.schemas.auth import LoginRequest, SessionResponse

logger = get_logger(__name__)
router = APIRouter(prefix="/auth", tags=["auth"])


def get_rate_limiter(request: Request) -> LoginRateLimiter:
    return request.app.state.login_rate_limiter


@router.get("/session", response_model=SessionResponse)
def get_session_status(
    session: SessionPayload | None = Depends(get_optional_session),
    settings: Settings = Depends(get_settings),
) -> SessionResponse:
    """Return whether the caller currently holds a valid session cookie."""
    return SessionResponse(
        authenticated=session is not None,
        expires_at=session.expires_at if session else None,
        environment=settings.app_env,
    )


@router.post("/login", response_model=SessionResponse)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    settings: Settings = Depends(get_settings),
    limiter: LoginRateLimiter = Depends(get_rate_limiter),
) -> SessionResponse:
    """Authenticate using the shared access password and issue an HttpOnly session cookie."""
    client_key = get_client_key(request)
    blocked, retry_after = limiter.is_blocked(client_key)
    if blocked:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Too many failed login attempts. Try again in {retry_after} seconds.",
            headers={"Retry-After": str(retry_after)},
        )

    expected = settings.effective_access_password
    if not verify_password(payload.password, expected):
        limiter.record_failure(client_key)
        logger.warning("Failed login attempt from client=%s", client_key)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid access password.",
        )

    limiter.reset(client_key)
    token, expires_at = create_session_token(
        secret=settings.effective_session_secret,
        ttl_hours=settings.session_ttl_hours,
    )
    response.set_cookie(
        key=settings.session_cookie_name,
        value=token,
        max_age=settings.session_ttl_hours * 3600,
        httponly=True,
        samesite="lax",
        secure=settings.is_production,
        path="/",
    )
    logger.info("Authenticated session issued for client=%s", client_key)
    return SessionResponse(
        authenticated=True,
        expires_at=expires_at,
        environment=settings.app_env,
    )


@router.post("/logout", response_model=SessionResponse)
def logout(
    response: Response,
    settings: Settings = Depends(get_settings),
) -> SessionResponse:
    """Clear the session cookie."""
    response.delete_cookie(
        key=settings.session_cookie_name,
        httponly=True,
        samesite="lax",
        secure=settings.is_production,
        path="/",
    )
    return SessionResponse(
        authenticated=False,
        expires_at=None,
        environment=settings.app_env,
    )
