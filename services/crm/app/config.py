"""Settings via pydantic-settings — single source of config for CRM (FOUND-04).

Eager `settings = Settings()` fails loud at first import if any required env var
is missing or unparseable. The CRM_DATABASE_URL is REQUIRED; runtime_images_dir +
seed_images_dir have sensible Docker defaults.
"""
from __future__ import annotations

from pathlib import Path

from pydantic import PostgresDsn
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",  # other services' env vars present in .env are fine
    )

    crm_database_url: PostgresDsn  # Required — KeyError on startup if missing
    runtime_images_dir: Path = Path("/app/runtime_images")
    seed_images_dir: Path = Path("/app/seed/images")


settings = Settings()  # type: ignore[call-arg]  # crm_database_url comes from .env at runtime

