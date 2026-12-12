"""DocuPilot FastAPI application entry point."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes import ai, auth, config, documents, edits, exports, health, plans
from app.core.config import REPO_ROOT, Settings, get_settings
from app.core.logging import configure_logging, get_logger
from app.core.security import LoginRateLimiter
from app.services.gemini_model_registry import GeminiModelRegistry

logger = get_logger(__name__)


def create_app(custom_settings: Settings | None = None) -> FastAPI:
    """Create and configure the DocuPilot FastAPI application."""
    configure_logging()
    settings = custom_settings or get_settings()
    settings.validate_runtime_security()

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        settings.docupilot_temp_dir.mkdir(parents=True, exist_ok=True)
        if not settings.is_production and not settings.app_access_password:
            logger.warning(
                "APP_ACCESS_PASSWORD not set in %s mode; using local dev fallback.",
                settings.app_env,
            )
        yield

    application = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        docs_url="/api/docs" if not settings.is_production else None,
        redoc_url=None,
        lifespan=lifespan,
    )

    application.dependency_overrides[get_settings] = lambda: settings
    application.state.settings = settings
    application.state.gemini_registry = GeminiModelRegistry(settings=settings)
    application.state.login_rate_limiter = LoginRateLimiter(
        max_attempts=settings.login_rate_limit_attempts,
        window_seconds=settings.login_rate_limit_window_seconds,
    )

    if settings.allowed_origins:
        application.add_middleware(
            CORSMiddleware,
            allow_origins=settings.allowed_origins,
            allow_credentials=True,
            allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
            allow_headers=["Content-Type", "Authorization"],
        )

    @application.middleware("http")
    async def origin_and_security_headers_middleware(request: Request, call_next):
        if request.method in {"POST", "PUT", "DELETE", "PATCH"}:
            origin = request.headers.get("origin")
            if origin:
                host = request.headers.get("host", "")
                same_origin = host and origin in {f"http://{host}", f"https://{host}"}
                if not same_origin and origin not in settings.allowed_origins:
                    return JSONResponse(
                        status_code=403,
                        content={
                            "detail": "Cross-origin state-changing request blocked.",
                            "code": "csrf_origin_blocked",
                        },
                    )
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        return response

    # Primary /api routes plus /api/v1 compatibility prefix
    for prefix in ("/api", "/api/v1"):
        application.include_router(health.router, prefix=prefix)
        application.include_router(ai.router, prefix=prefix)
        application.include_router(config.router, prefix=prefix)
        application.include_router(auth.router, prefix=prefix)
        application.include_router(documents.router, prefix=prefix)
        application.include_router(plans.router, prefix=prefix)
        application.include_router(edits.router, prefix=prefix)
        application.include_router(exports.router, prefix=prefix)

    @application.exception_handler(Exception)
    async def unhandled_exception_handler(_request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled server error: %s", type(exc).__name__)
        return JSONResponse(
            status_code=500,
            content={"detail": "An internal server error occurred.", "code": "internal_error"},
        )

    frontend_dist = REPO_ROOT / "frontend" / "dist"
    if frontend_dist.is_dir():
        assets_dir = frontend_dist / "assets"
        if assets_dir.is_dir():
            application.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

        @application.get("/{full_path:path}", include_in_schema=False)
        async def serve_spa(full_path: str) -> FileResponse:
            if full_path.startswith("api/"):
                raise HTTPException(status_code=404, detail="API endpoint not found.")
            candidate = (frontend_dist / full_path).resolve()
            dist_root = frontend_dist.resolve()
            if full_path and candidate.is_file() and candidate.is_relative_to(dist_root):
                if full_path == "manifest.webmanifest":
                    return FileResponse(candidate, media_type="application/manifest+json")
                if full_path == "sw.js":
                    return FileResponse(
                        candidate,
                        media_type="application/javascript",
                        headers={"Cache-Control": "no-cache"},
                    )
                return FileResponse(candidate)
            return FileResponse(frontend_dist / "index.html")

    return application


app = create_app()
