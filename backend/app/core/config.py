"""Application configuration loaded from environment variables."""

from __future__ import annotations

import os
import secrets
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_TEMP_DIR = REPO_ROOT / ".tmp" / "docupilot"


class Settings(BaseSettings):
    """Typed application settings loaded from environment variables and optional .env."""

    model_config = SettingsConfigDict(
        env_file=(str(REPO_ROOT / ".env"), str(REPO_ROOT / "backend" / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: Literal["development", "test", "production"] = Field(
        default="development", alias="APP_ENV"
    )
    app_name: str = Field(default="DocuPilot", alias="APP_NAME")
    app_version: str = "0.1.0"
    api_host: str = Field(default="127.0.0.1", alias="API_HOST")
    api_port: int = Field(default=8000, alias="API_PORT")
    frontend_origin: str = Field(default="http://localhost:5173", alias="FRONTEND_ORIGIN")

    app_access_password: str = Field(default="", alias="APP_ACCESS_PASSWORD")
    session_secret: str = Field(default="", alias="SESSION_SECRET")
    session_ttl_hours: int = Field(default=24, ge=1, le=168, alias="SESSION_TTL_HOURS")
    session_cookie_name: str = "docupilot_session"
    login_rate_limit_attempts: int = Field(default=5, ge=1, le=100)
    login_rate_limit_window_seconds: int = Field(default=60, ge=10, le=3600)

    gemini_api_key: str = Field(default="", alias="GEMINI_API_KEY")
    gemini_model: str = Field(default="gemini-3.8-flash", alias="GEMINI_MODEL")
    gemini_fallback_models: str = Field(
        default="gemini-3.6-flash,gemini-3.1-flash-lite",
        alias="GEMINI_FALLBACK_MODELS",
    )
    gemini_allowed_models: str = Field(
        default="gemini-3.8-flash,gemini-3.6-flash,gemini-3.1-flash-lite",
        alias="GEMINI_ALLOWED_MODELS",
    )
    gemini_model_cache_ttl_seconds: int = Field(
        default=21600, ge=60, le=86400, alias="GEMINI_MODEL_CACHE_TTL_SECONDS"
    )
    gemini_auto_fallback: bool = Field(default=True, alias="GEMINI_AUTO_FALLBACK")
    gemini_allow_preview_models: bool = Field(default=False, alias="GEMINI_ALLOW_PREVIEW_MODELS")
    gemini_timeout_seconds: int = Field(default=45, ge=5, le=180, alias="GEMINI_TIMEOUT_SECONDS")

    docupilot_temp_dir: Path = Field(default=DEFAULT_TEMP_DIR, alias="DOCPILOT_TEMP_DIR")
    max_upload_mb: int = Field(default=15, ge=1, le=50, alias="MAX_UPLOAD_MB")
    max_document_pages: int = Field(default=60, ge=1, le=200, alias="MAX_DOCUMENT_PAGES")
    max_concurrent_conversions: int = Field(
        default=1, ge=1, le=4, alias="MAX_CONCURRENT_CONVERSIONS"
    )
    conversion_timeout_seconds: int = Field(
        default=60, ge=10, le=300, alias="CONVERSION_TIMEOUT_SECONDS"
    )
    libreoffice_path: str = Field(default="", alias="LIBREOFFICE_PATH")

    @field_validator("docupilot_temp_dir", mode="before")
    @classmethod
    def _resolve_temp_dir(cls, value: str | Path) -> Path:
        path = Path(value) if isinstance(value, str) else value
        if not path.is_absolute():
            return (REPO_ROOT / path).resolve()
        return path

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @property
    def allowed_origins(self) -> list[str]:
        origins = [origin.strip() for origin in self.frontend_origin.split(",") if origin.strip()]
        return origins

    @staticmethod
    def _parse_model_csv(raw: str) -> list[str]:
        seen: set[str] = set()
        result: list[str] = []
        for item in raw.split(","):
            cleaned = item.strip().removeprefix("models/")
            if cleaned and cleaned not in seen:
                seen.add(cleaned)
                result.append(cleaned)
        return result

    @property
    def gemini_fallback_models_list(self) -> list[str]:
        return self._parse_model_csv(self.gemini_fallback_models)

    @property
    def gemini_allowed_models_list(self) -> list[str]:
        return self._parse_model_csv(self.gemini_allowed_models)

    @property
    def gemini_candidate_order(self) -> list[str]:
        allowed = set(self.gemini_allowed_models_list)
        primary = self.gemini_model.strip().removeprefix("models/")
        ordered: list[str] = []
        for candidate in [primary, *self.gemini_fallback_models_list]:
            if candidate and candidate in allowed and candidate not in ordered:
                ordered.append(candidate)
        return ordered

    @property
    def effective_access_password(self) -> str:
        if self.app_access_password:
            return self.app_access_password
        if self.is_production:
            raise RuntimeError("APP_ACCESS_PASSWORD must be configured in production.")
        return "docupilot-dev"

    @property
    def effective_session_secret(self) -> str:
        if self.session_secret:
            return self.session_secret
        if self.is_production:
            raise RuntimeError("SESSION_SECRET must be configured in production.")
        return _DEV_EPHEMERAL_SECRET

    def validate_runtime_security(self) -> None:
        """Fail closed in production when mandatory security secrets are absent."""
        if self.is_production:
            missing = []
            if not self.app_access_password.strip():
                missing.append("APP_ACCESS_PASSWORD")
            if not self.session_secret.strip() or len(self.session_secret.strip()) < 16:
                missing.append("SESSION_SECRET (min 16 chars)")
            if missing:
                raise RuntimeError(
                    f"Missing required production security settings: {', '.join(missing)}"
                )

    def detect_libreoffice_binary(self) -> str | None:
        """Locate LibreOffice soffice binary without relying solely on PATH."""
        candidates = []
        if self.libreoffice_path.strip():
            candidates.append(self.libreoffice_path.strip())
        if os.name == "nt":
            candidates.extend(
                [
                    r"C:\Program Files\LibreOffice\program\soffice.com",
                    r"C:\Program Files\LibreOffice\program\soffice.exe",
                    r"C:\Program Files (x86)\LibreOffice\program\soffice.com",
                    r"C:\Program Files (x86)\LibreOffice\program\soffice.exe",
                ]
            )
        else:
            candidates.extend(["/usr/bin/soffice", "/usr/local/bin/soffice"])

        for candidate in candidates:
            if Path(candidate).is_file():
                return candidate

        import shutil

        return shutil.which("soffice")


_DEV_EPHEMERAL_SECRET = secrets.token_hex(32)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
