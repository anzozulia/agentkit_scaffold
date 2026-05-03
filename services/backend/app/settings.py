"""Settings via pydantic-settings — single source of config for the backend (FOUND-04).

Eager module-level Settings construction fails loud at first import if any required
env var is missing or unparseable. BACKEND_DATABASE_URL, JWT_SECRET, ADMIN_EMAIL,
ADMIN_PASSWORD, and OPENAI_API_KEY are REQUIRED.

D-04..D-07 PROD-SECRET GATE — `_DEV_DEFAULTS` lockstep with .env.example
==========================================================================
The `_DEV_DEFAULTS` dict below maps Settings field name → the EXACT dev
placeholder string in .env.example. When ENVIRONMENT=production, the
post-init validator refuses to construct Settings if any of those three
fields still equals its placeholder (substring matching is rejected as too
brittle — D-07).

If a future phase changes a placeholder in .env.example, this dict MUST be
updated in the same commit. Phase 4 will add the ChatKit domain key entry
("domain_pk_local_dev") when CHAT-06 lands. Phase 8 keeps GRAFANA_ADMIN_PASSWORD
out of this dict — Grafana provisioning owns that gate.

D-06 ENVIRONMENT SEMANTICS
==========================
- development (default): gate skipped; dev defaults are fine
- demo: gate skipped; intentional dev defaults for the local-laptop demo profile
- production: gate enforced; dev defaults raise ValueError before app starts
"""
from __future__ import annotations

from typing import Literal

from pydantic import EmailStr, PostgresDsn, RedisDsn, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Lockstep with .env.example — exact-string match per D-07.
# Update both files in the same commit when placeholders change.
_DEV_DEFAULTS: dict[str, str] = {
    "jwt_secret": "dev-secret-change-me",
    "admin_password": "admin-change-me",
    "openai_api_key": "sk-REPLACE-ME",
}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",  # other services' env vars present in .env are fine (CRM, Grafana, etc.)
    )

    # ---- Persistence (Plan 03 reads these) ----
    backend_database_url: PostgresDsn  # Required — KeyError on startup if missing
    backend_test_database_url: PostgresDsn | None = None  # Used by tests/conftest.py only
    redis_url: RedisDsn | None = None  # Pre-staged for Phase 5/6 (D-18)

    # ---- Environment posture (D-06) ----
    environment: Literal["development", "demo", "production"] = "development"

    # ---- Auth (Plans 07-08 read these; D-09) ----
    jwt_secret: SecretStr
    jwt_ttl_seconds: int = 43200  # 12h calcified default per .env.example
    admin_email: EmailStr
    admin_password: SecretStr

    # ---- OpenAI (Phase 4/5 read this; D-04 gates it now) ----
    openai_api_key: SecretStr

    # ---- Logging (Plan 09 reads these) ----
    log_level: str = "INFO"
    log_format: Literal["json", "console"] = "json"

    @model_validator(mode="after")
    def _refuse_dev_defaults_in_production(self) -> Settings:
        """D-04..D-07: refuse production boot when any gated secret still equals
        its dev-default placeholder.

        Exact-string match (D-07): substring matching like 'change-me' in value
        was rejected as too brittle (false positives on legit prod secrets that
        happen to contain those substrings).
        """
        if self.environment != "production":
            return self
        violations: list[str] = []
        for field_name, dev_default in _DEV_DEFAULTS.items():
            attr = getattr(self, field_name)
            # All three gated fields are SecretStr — extract via get_secret_value().
            value = attr.get_secret_value()
            if value == dev_default:
                violations.append(field_name.upper())
        if violations:
            raise ValueError(
                f"Refusing to start: ENVIRONMENT=production with dev defaults still set "
                f"for: {', '.join(sorted(violations))}. "
                f"Rotate per FORK_CHECKLIST §2 (vim .env && make seed-admin)."
            )
        return self


settings = Settings()  # type: ignore[call-arg]  # required fields come from .env at runtime
