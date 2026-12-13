"""Session authentication, signed cookies, and login rate limiting."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
from collections import defaultdict, deque
from dataclasses import dataclass

from fastapi import Depends, HTTPException, Request, status

from app.core.config import Settings, get_settings


@dataclass(frozen=True)
class SessionPayload:
    """Verified stateless session payload."""

    subject: str
    issued_at: int
    expires_at: int


def verify_password(submitted_password: str, expected_password: str) -> bool:
    """Constant-time password comparison."""
    if not submitted_password or not expected_password:
        return False
    return hmac.compare_digest(
        submitted_password.encode("utf-8"),
        expected_password.encode("utf-8"),
    )


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _b64url_decode(encoded: str) -> bytes:
    padding = "=" * (-len(encoded) % 4)
    return base64.urlsafe_b64decode(encoded + padding)


def create_session_token(secret: str, ttl_hours: int, subject: str = "owner") -> tuple[str, int]:
    """Create an HMAC-SHA256 signed stateless session token and return (token, expires_at)."""
    now = int(time.time())
    expires_at = now + ttl_hours * 3600
    payload = {"sub": subject, "iat": now, "exp": expires_at}
    payload_bytes = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    payload_b64 = _b64url_encode(payload_bytes)
    sig = hmac.new(secret.encode("utf-8"), payload_b64.encode("ascii"), hashlib.sha256).digest()
    token = f"{payload_b64}.{_b64url_encode(sig)}"
    return token, expires_at


def verify_session_token(token: str, secret: str) -> SessionPayload | None:
    """Verify HMAC signature and expiry of a session token."""
    if not token or "." not in token or not secret:
        return None
    try:
        payload_b64, sig_b64 = token.split(".", 1)
        expected_sig = hmac.new(
            secret.encode("utf-8"), payload_b64.encode("ascii"), hashlib.sha256
        ).digest()
        provided_sig = _b64url_decode(sig_b64)
        if not hmac.compare_digest(expected_sig, provided_sig):
            return None
        data = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
        expires_at = int(data["exp"])
        issued_at = int(data["iat"])
        subject = str(data["sub"])
        if int(time.time()) >= expires_at:
            return None
        return SessionPayload(subject=subject, issued_at=issued_at, expires_at=expires_at)
    except (ValueError, KeyError, TypeError, json.JSONDecodeError):
        return None


class LoginRateLimiter:
    """Sliding-window rate limiter for failed login attempts."""

    def __init__(self, max_attempts: int = 5, window_seconds: int = 60) -> None:
        self.max_attempts = max_attempts
        self.window_seconds = window_seconds
        self._failures: dict[str, deque[float]] = defaultdict(deque)

    def _prune(self, key: str, now: float) -> deque[float]:
        bucket = self._failures[key]
        cutoff = now - self.window_seconds
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()
        return bucket

    def is_blocked(self, key: str) -> tuple[bool, int]:
        now = time.monotonic()
        bucket = self._prune(key, now)
        if len(bucket) >= self.max_attempts:
            retry_after = max(1, int(self.window_seconds - (now - bucket[0])))
            return True, retry_after
        return False, 0

    def record_failure(self, key: str) -> None:
        now = time.monotonic()
        bucket = self._prune(key, now)
        bucket.append(now)

    def reset(self, key: str) -> None:
        self._failures.pop(key, None)


def get_client_key(request: Request) -> str:
    """Determine client IP key for rate limiting."""
    # Do not trust X-Forwarded-For unless the ASGI server is configured with
    # an explicit trusted-proxy chain; otherwise clients can spoof rate-limit keys.
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


def get_optional_session(
    request: Request,
    settings: Settings = Depends(get_settings),
) -> SessionPayload | None:
    """Extract and validate session cookie if present."""
    token = request.cookies.get(settings.session_cookie_name)
    if not token:
        return None
    return verify_session_token(token, settings.effective_session_secret)


def require_authenticated_session(
    session: SessionPayload | None = Depends(get_optional_session),
) -> SessionPayload:
    """FastAPI dependency enforcing an authenticated session."""
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )
    return session
