"""Centralized application configuration using Pydantic Settings."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import AliasChoices, Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

API_DIR = Path(__file__).resolve().parents[2]
API_ENV_FILE = API_DIR / ".env"
REPO_ROOT = Path(__file__).resolve().parents[4]
ROOT_ENV_FILE = REPO_ROOT / ".env"

_DEV_DATABASE_DEFAULT = "postgresql+psycopg://localhost:5432/nexora_dev"
_DEV_DATABASE_MARKER = "localhost:5432/nexora_dev"
_DEV_JWT_SECRET_DEFAULT = "replace_with_generated_secret_key"
_MIN_JWT_SECRET_LENGTH = 32
_PLACEHOLDER_MARKERS = ("change_me", "replace_with", "example_password")


class Settings(BaseSettings):
    """Application settings loaded from environment variables and optional `.env` files.

    Precedence (highest to lowest):
    1. Process environment variables
    2. Service-local `apps/api/.env`
    3. Repository-root `.env`
    4. Safe development defaults
    """

    model_config = SettingsConfigDict(
        env_file=(str(ROOT_ENV_FILE), str(API_ENV_FILE)),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
        hide_input_in_errors=True,
    )

    app_name: str = Field(default="NEXORA", validation_alias=AliasChoices("APP_NAME"))
    app_env: Literal["development", "staging", "production", "test"] = Field(
        default="development",
        validation_alias=AliasChoices("APP_ENV"),
    )
    app_debug: bool = Field(default=False, validation_alias=AliasChoices("APP_DEBUG"))

    api_title: str = Field(default="NEXORA API", validation_alias=AliasChoices("API_TITLE"))
    api_version: str = Field(default="0.1.0", validation_alias=AliasChoices("API_VERSION"))
    api_v1_prefix: str = Field(default="/api/v1", validation_alias=AliasChoices("API_V1_PREFIX"))

    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = Field(
        default="INFO",
        validation_alias=AliasChoices("LOG_LEVEL"),
    )

    # Stored as SecretStr so credentials are masked in repr() and never printed accidentally.
    database_url: SecretStr = Field(
        default=SecretStr(_DEV_DATABASE_DEFAULT),
        validation_alias=AliasChoices("DATABASE_URL"),
    )
    redis_url: SecretStr = Field(
        default=SecretStr("redis://localhost:6379/0"),
        validation_alias=AliasChoices("REDIS_URL"),
    )

    allowed_origins: str = Field(
        default="http://localhost:3000",
        validation_alias=AliasChoices("ALLOWED_ORIGINS", "CORS_ORIGINS"),
    )

    # Authentication & session settings (endpoints/JWT services added in Task 004B.2+)
    jwt_secret_key: SecretStr = Field(
        default=SecretStr(_DEV_JWT_SECRET_DEFAULT),
        validation_alias=AliasChoices("JWT_SECRET_KEY"),
    )
    jwt_algorithm: Literal["HS256", "HS384", "HS512"] = Field(
        default="HS256",
        validation_alias=AliasChoices("JWT_ALGORITHM"),
    )
    access_token_expire_minutes: int = Field(
        default=30,
        ge=1,
        le=1440,
        validation_alias=AliasChoices("ACCESS_TOKEN_EXPIRE_MINUTES"),
    )
    refresh_token_expire_days: int = Field(
        default=7,
        ge=1,
        le=90,
        validation_alias=AliasChoices("REFRESH_TOKEN_EXPIRE_DAYS"),
    )
    cookie_secure: bool = Field(
        default=False,
        validation_alias=AliasChoices("COOKIE_SECURE"),
    )

    @property
    def cors_origins_list(self) -> list[str]:
        """Parse comma-separated CORS origins into a clean list."""
        return [origin.strip() for origin in self.allowed_origins.split(",") if origin.strip()]

    @property
    def docs_enabled(self) -> bool:
        """Expose interactive OpenAPI docs only in non-production environments."""
        return self.app_env in {"development", "test"}

    @model_validator(mode="after")
    def validate_production_settings(self) -> "Settings":
        """Enforce stricter configuration invariants outside development/test."""
        if self.app_env in {"production", "staging"}:
            if self.app_debug:
                raise ValueError("APP_DEBUG must be false in staging and production.")

            db_url = self.database_url.get_secret_value().strip()
            if not db_url:
                raise ValueError("DATABASE_URL must be set in staging and production.")
            if _DEV_DATABASE_MARKER in db_url.lower():
                raise ValueError(
                    "DATABASE_URL cannot use the development default database "
                    "in staging or production."
                )
            if any(marker in db_url.lower() for marker in _PLACEHOLDER_MARKERS):
                raise ValueError(
                    "DATABASE_URL contains a placeholder credential and cannot be used "
                    "in staging or production."
                )

            redis_url = self.redis_url.get_secret_value().strip()
            if not redis_url:
                raise ValueError("REDIS_URL must be set in staging and production.")
            if any(marker in redis_url.lower() for marker in _PLACEHOLDER_MARKERS):
                raise ValueError(
                    "REDIS_URL contains a placeholder credential and cannot be used "
                    "in staging or production."
                )

            if "*" in self.cors_origins_list:
                raise ValueError("Wildcard CORS origins ('*') are forbidden in production.")

            jwt_secret = self.jwt_secret_key.get_secret_value().strip()
            if not jwt_secret:
                raise ValueError("JWT_SECRET_KEY must be set in staging and production.")
            if any(marker in jwt_secret.lower() for marker in _PLACEHOLDER_MARKERS):
                raise ValueError(
                    "JWT_SECRET_KEY contains a placeholder value and cannot be used "
                    "in staging or production."
                )
            if len(jwt_secret) < _MIN_JWT_SECRET_LENGTH:
                raise ValueError(
                    f"JWT_SECRET_KEY must be at least {_MIN_JWT_SECRET_LENGTH} characters "
                    "in staging and production."
                )

            if not self.cookie_secure:
                raise ValueError("COOKIE_SECURE must be true in staging and production.")

        return self


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()
