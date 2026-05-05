"""Application configuration loaded from environment variables.

This module uses pydantic-settings to validate and type-check
all runtime configuration. Secrets must be injected via env vars
or a .env file (ignored by git).
"""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import PostgresDsn, RedisDsn, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """CMDB API runtime settings.

    All fields can be overridden by environment variables using the
    same UPPER_CASE name.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Application
    APP_NAME: str = "cmdb-api"
    APP_VERSION: str = "0.1.0"
    DEBUG: bool = False
    ENVIRONMENT: Literal["dev", "test", "prod"] = "dev"

    # Server
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    WORKERS: int = 1

    # Database - PostgreSQL (async)
    DATABASE_URL: PostgresDsn = "postgresql+asyncpg://cmdb:cmdb@localhost:5432/cmdb"
    DATABASE_POOL_SIZE: int = 20
    DATABASE_MAX_OVERFLOW: int = 10
    DATABASE_ECHO: bool = False

    # Graph Database - Neo4j
    NEO4J_URI: str = "bolt://localhost:7687"
    NEO4J_USER: str = "neo4j"
    NEO4J_PASSWORD: str = "neo4j"

    # Cache - Redis
    REDIS_URL: RedisDsn = "redis://localhost:6379/0"
    REDIS_POOL_MAX_CONNECTIONS: int = 50

    # Security
    SECRET_KEY: str = "change-me-in-production"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    ALGORITHM: str = "HS256"

    # Audit
    AUDIT_LOG_ENABLED: bool = True
    AUDIT_LOG_RETENTION_DAYS: int = 90

    # Discovery
    DISCOVERY_MAX_CONCURRENT: int = 100
    DISCOVERY_TIMEOUT_SECONDS: int = 30
    DISCOVERY_SNMP_COMMUNITY: str = "public"

    # Celery
    CELERY_BROKER_URL: str = "redis://localhost:6379/1"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/2"

    @field_validator("SECRET_KEY")
    @classmethod
    def _validate_secret_key(cls, v: str) -> str:  # noqa: N805
        """Warn if default secret key is used outside dev."""
        if v == "change-me-in-production":
            import warnings

            warnings.warn(
                "Default SECRET_KEY detected. Override it in production.",
                stacklevel=2,
            )
        return v


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance.

    Using ``lru_cache`` avoids re-parsing the environment on every call
    and makes the object safe to use as a FastAPI dependency.
    """
    return Settings()
