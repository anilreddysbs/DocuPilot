"""Phase 1 foundation tests: health, config, auth, security fail-closed, and CORS."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


def make_test_settings(**overrides) -> Settings:
    defaults = {
        "APP_ENV": "test",
        "APP_ACCESS_PASSWORD": "test-secret-password",
        "SESSION_SECRET": "test-session-signing-secret-123456",
        "FRONTEND_ORIGIN": "http://localhost:5173",
        "GEMINI_API_KEY": "",
    }
    defaults.update(overrides)
    return Settings(**defaults)


def test_health_endpoint():
    app = create_app(make_test_settings())
    with TestClient(app) as client:
        resp = client.get("/api/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"
        assert data["app_name"] == "DocuPilot"
        assert data["stateless_server"] is True

        v1_resp = client.get("/api/v1/health")
        assert v1_resp.status_code == 200


def test_public_config_hides_secrets():
    app = create_app(make_test_settings(GEMINI_API_KEY="super-secret-gemini-key"))
    with TestClient(app) as client:
        resp = client.get("/api/config")
        assert resp.status_code == 200
        body = resp.text
        assert "super-secret-gemini-key" not in body
        assert "test-secret-password" not in body
        assert "test-session-signing-secret" not in body
        data = resp.json()
        assert data["gemini_configured"] is True
        assert data["storage_mode"] == "browser_indexeddb"
        assert data["max_upload_mb"] == 15
        assert data["max_document_pages"] == 60


def test_auth_login_session_logout_and_rate_limit():
    app = create_app(make_test_settings())
    with TestClient(app) as client:
        # Initially unauthenticated
        sess = client.get("/api/auth/session")
        assert sess.status_code == 200
        assert sess.json()["authenticated"] is False

        # Wrong password rejected
        bad = client.post("/api/auth/login", json={"password": "wrong"})
        assert bad.status_code == 401

        # Valid login issues HttpOnly cookie
        good = client.post("/api/auth/login", json={"password": "test-secret-password"})
        assert good.status_code == 200
        assert good.json()["authenticated"] is True
        assert "docupilot_session" in good.cookies

        # Session check now succeeds
        sess2 = client.get("/api/auth/session")
        assert sess2.status_code == 200
        assert sess2.json()["authenticated"] is True

        # Logout clears session
        out = client.post("/api/auth/logout")
        assert out.status_code == 200
        assert out.json()["authenticated"] is False

        sess3 = client.get("/api/auth/session")
        assert sess3.json()["authenticated"] is False


def test_auth_login_rate_limiting():
    app = create_app(make_test_settings())
    with TestClient(app) as client:
        for _ in range(5):
            r = client.post("/api/auth/login", json={"password": "wrong-password"})
            assert r.status_code == 401
        blocked = client.post("/api/auth/login", json={"password": "test-secret-password"})
        assert blocked.status_code == 429
        assert "Retry-After" in blocked.headers


def test_production_fails_closed_without_secrets():
    with pytest.raises(RuntimeError, match="APP_ACCESS_PASSWORD"):
        create_app(
            Settings(
                APP_ENV="production",
                APP_ACCESS_PASSWORD="",
                SESSION_SECRET="",
            )
        )

    with pytest.raises(RuntimeError, match="SESSION_SECRET"):
        create_app(
            Settings(
                APP_ENV="production",
                APP_ACCESS_PASSWORD="strong-password",
                SESSION_SECRET="short",
            )
        )


def test_cors_restricts_to_configured_origin():
    app = create_app(make_test_settings(FRONTEND_ORIGIN="http://localhost:5173"))
    with TestClient(app) as client:
        allowed = client.options(
            "/api/health",
            headers={
                "Origin": "http://localhost:5173",
                "Access-Control-Request-Method": "GET",
            },
        )
        assert allowed.headers.get("access-control-allow-origin") == "http://localhost:5173"

        disallowed = client.options(
            "/api/health",
            headers={
                "Origin": "https://evil.example.com",
                "Access-Control-Request-Method": "GET",
            },
        )
        assert "access-control-allow-origin" not in disallowed.headers
