"""Phase 9 production readiness tests: production config, SPA/PWA serving, and deploy files."""

from __future__ import annotations

import subprocess

from fastapi.testclient import TestClient

from app.core.config import REPO_ROOT, Settings
from app.main import create_app


def test_production_mode_boots_with_valid_secrets_and_serves_pwa_assets():
    app = create_app(
        Settings(
            APP_ENV="production",
            APP_ACCESS_PASSWORD="prod-access-password-example",
            SESSION_SECRET="prod-session-secret-min-16-chars",
            FRONTEND_ORIGIN="",
        )
    )
    with TestClient(app) as client:
        health = client.get("/api/health")
        assert health.status_code == 200
        assert health.json()["environment"] == "production"

        # Swagger docs disabled in production
        assert client.get("/api/docs").status_code == 404

        dist_dir = REPO_ROOT / "frontend" / "dist"
        if dist_dir.is_dir():
            manifest = client.get("/manifest.webmanifest")
            assert manifest.status_code == 200
            assert "application/manifest+json" in manifest.headers["content-type"]

            sw = client.get("/sw.js")
            assert sw.status_code == 200
            assert "javascript" in sw.headers["content-type"]


def test_render_and_docker_configs_contain_no_hardcoded_secrets():
    dockerfile = (REPO_ROOT / "Dockerfile").read_text(encoding="utf-8")
    render_yaml = (REPO_ROOT / "render.yaml").read_text(encoding="utf-8")

    assert "uvicorn app.main:app" in dockerfile
    assert "libreoffice-writer" in dockerfile
    assert "plan: free" in render_yaml
    assert "healthCheckPath: /api/health" in render_yaml
    assert "sync: false" in render_yaml
    assert "AIza" not in dockerfile
    assert "AIza" not in render_yaml
    gitignore = (REPO_ROOT / ".gitignore").read_text(encoding="utf-8")
    assert ".env" in gitignore
    tracked_env = subprocess.run(
        ["git", "ls-files", ".env"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert tracked_env.stdout.strip() == ""
