"""Typed settings loaded from environment / .env.

One Settings object per process; import `settings` anywhere. Values are validated at
startup so a misconfiguration fails fast instead of at first request.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
REPO_ROOT = BACKEND_DIR.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(REPO_ROOT / ".env", BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # App
    app_env: Literal["development", "test", "staging", "production"] = "development"
    app_name: str = "Chef Bro"
    api_v1_prefix: str = "/api/v1"
    web_origins: str = "http://localhost:3000,http://127.0.0.1:3000"
    public_api_url: str = "http://localhost:8000"
    cookie_secure: bool = False

    # Database
    database_url: str = f"sqlite+aiosqlite:///{BACKEND_DIR / 'var' / 'chefbro.db'}"
    db_echo: bool = False
    db_pool_size: int = 10

    # Auth
    jwt_secret: str = "dev-only-insecure-secret-change-me"
    jwt_algorithm: str = "HS256"
    access_token_ttl_minutes: int = 30
    refresh_token_ttl_days: int = 30
    password_min_length: int = 8

    # Infra
    redis_url: str = ""
    sentry_dsn: str = ""

    # AI
    ai_provider: Literal["openai", "gemini", "none"] = "none"
    ai_chat_model: str = "gpt-4o-mini"
    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    gemini_api_key: str = ""
    gemini_openai_base_url: str = "https://generativelanguage.googleapis.com/v1beta/openai"
    ai_request_timeout_seconds: float = 60.0
    ai_max_tool_rounds: int = 4
    ai_temperature: float = 0.4

    # Embeddings / RAG
    embedding_provider: Literal["openai", "gemini", "local"] = "local"
    embedding_model: str = "text-embedding-3-small"
    embedding_dim: int = 384

    # Vision / uploads
    vision_model: str = "gpt-4o-mini"
    max_upload_bytes: int = 10 * 1024 * 1024
    upload_dir: str = str(BACKEND_DIR / "var" / "uploads")

    # Notifications
    fcm_credentials_file: str = ""
    fcm_project_id: str = ""
    notification_tick_seconds: int = 60

    # Rate limiting
    rate_limit_enabled: bool = True
    rate_limit_per_minute: int = 120
    auth_rate_limit_per_minute: int = 10
    ai_rate_limit_per_minute: int = 30
    vision_rate_limit_per_minute: int = 10

    @field_validator("jwt_secret")
    @classmethod
    def _reject_default_in_production(cls, value: str, info) -> str:
        env = info.data.get("app_env", "development")
        if env == "production" and value.startswith("dev-only"):
            raise ValueError("JWT_SECRET must be set to a strong random value in production")
        if env == "production" and len(value) < 32:
            raise ValueError("JWT_SECRET must be at least 32 characters in production")
        return value

    @property
    def origins(self) -> list[str]:
        return [origin.strip() for origin in self.web_origins.split(",") if origin.strip()]

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")

    @property
    def redis_enabled(self) -> bool:
        return bool(self.redis_url)

    @property
    def ai_enabled(self) -> bool:
        if self.ai_provider == "openai":
            return bool(self.openai_api_key)
        if self.ai_provider == "gemini":
            return bool(self.gemini_api_key)
        return False

    @property
    def ai_base_url(self) -> str:
        return self.openai_base_url if self.ai_provider == "openai" else self.gemini_openai_base_url

    @property
    def ai_api_key(self) -> str:
        return self.openai_api_key if self.ai_provider == "openai" else self.gemini_api_key

    @property
    def upload_path(self) -> Path:
        path = Path(self.upload_dir)
        return path if path.is_absolute() else (BACKEND_DIR / path)

    @property
    def seed_dir(self) -> Path:
        return REPO_ROOT / "data"

    settle_ai_missing_hint: str = Field(
        default=(
            "Set AI_PROVIDER=openai (with OPENAI_API_KEY) or AI_PROVIDER=gemini "
            "(with GEMINI_API_KEY) in your .env file, then restart the API."
        )
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
