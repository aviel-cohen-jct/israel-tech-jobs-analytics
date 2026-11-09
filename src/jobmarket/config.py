"""Application settings, loaded from environment variables / .env file."""

from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str
    # Optional separate DB for integration tests. Default: database_url with "_test" appended.
    test_database_url: str | None = None

    environment: Literal["development", "production"] = "development"

    # Storage monitoring (SRS D-13). Neon free plan: 1 GB per project.
    db_size_limit_bytes: int = 1_000_000_000
    db_size_warn_ratio: float = 0.8

    # Collection behaviour
    request_delay_seconds: float = 1.0
    http_timeout_seconds: float = 30.0
    user_agent: str = "israel-tech-jobs-analytics/0.1 (portfolio research project)"


@lru_cache
def get_settings() -> Settings:
    return Settings()
