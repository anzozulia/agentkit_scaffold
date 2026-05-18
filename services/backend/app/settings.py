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
updated in the same commit. Phase 4 added two entries: `chatkit_domain_key`
(CHAT-06; "domain_pk_local_dev") and `user_session_secret` (D-03 per CONTEXT.md
04; "user-session-secret-change-me"). Phase 8 keeps GRAFANA_ADMIN_PASSWORD out
of this dict — Grafana provisioning owns that gate.

D-06 ENVIRONMENT SEMANTICS
==========================
- development (default): gate skipped; dev defaults are fine
- demo: gate skipped; intentional dev defaults for the local-laptop demo profile
- production: gate enforced; dev defaults raise ValueError before app starts
"""
from __future__ import annotations

import json
from typing import Annotated, Literal

from pydantic import (
    EmailStr,
    HttpUrl,
    PostgresDsn,
    RedisDsn,
    SecretStr,
    field_validator,
    model_validator,
)
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

# Lockstep with .env.example — exact-string match per D-07.
# Update both files in the same commit when placeholders change.
_DEV_DEFAULTS: dict[str, str] = {
    "jwt_secret": "dev-secret-change-me",
    "admin_password": "admin-change-me",
    "openai_api_key": "sk-REPLACE-ME",
    "chatkit_domain_key": "domain_pk_local_dev",                # Phase 4 — CHAT-06 (D-12)
    "user_session_secret": "user-session-secret-change-me",     # Phase 4 — D-03 (D-12)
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

    # ---- Mock-LLM mode (Phase 8 — TEST-04 + POL-01 dual-purpose deterministic-pacing fake) ----
    mock_llm: bool = False   # MOCK_LLM=1 enables deterministic-pacing Runner.run_streamed fake; refused in production by _refuse_dev_defaults_in_production

    # ---- CRM client (Phase 5 — D-15) ----
    # Required HttpUrl; no dev default (in-compose default is wired via .env.example: http://crm:8000).
    # Validation fires loud on a malformed value; per RESEARCH §"Standard Stack" / §"Security Domain",
    # operator-controlled config — agents cannot supply LLM-derived URLs to CrmClient (T-05-03-01).
    crm_base_url: HttpUrl

    # ---- Logging (Plan 09 reads these) ----
    log_level: str = "INFO"
    log_format: Literal["json", "console"] = "json"

    # ---- ChatKit (Phase 4 — D-03, D-08, D-10, D-12, D-15) ----
    # Required + gated in production via _DEV_DEFAULTS.
    chatkit_domain_key: SecretStr        # CHAT-06 — OpenAI ChatKit domain key
    user_session_secret: SecretStr       # D-03 — separate from JWT_SECRET (admin auth secret)
    # Defaults — env-driven for fork flexibility (RESEARCH §9.2 table).
    user_session_ttl_seconds: int = 3600  # D-04 — 1h sliding TTL for the user-session cookie
    # D-10 — CORS allowlist; NoDecode lets _parse_csv handle CSV (Gap 2 fix per Phase 7.1 D-2).
    frontend_origins: Annotated[list[str], NoDecode] = ["http://localhost:5173"]
    max_attachment_bytes: int = 26_214_400  # D-08 — 25MB cap (advisory client; server enforces)

    @field_validator("frontend_origins", mode="before")
    @classmethod
    def _parse_csv(cls, v: str | list[str]) -> list[str]:
        """Parse FRONTEND_ORIGINS env var: CSV or JSON-list string -> list[str].

        Field is annotated with `NoDecode` so pydantic-settings does NOT
        json.loads the env value before this validator runs (Gap 2 fix per
        Phase 7.1 D-2). Without that marker, a CSV value like
        `http://a,http://b` raised JSONDecodeError surfaced as SettingsError.

        Both formats are accepted so .env.example (CSV — ergonomic for humans)
        and the UAT hot-fix shape (JSON-list) keep working:
        - JSON-list string `["http://a","http://b"]` → json.loads path
        - CSV string `http://a,http://b` → comma-split path
        - Default value (already a list) → passes through unchanged
        """
        if isinstance(v, str):
            stripped = v.strip()
            # JSON-list format detection (UAT hot-fix shape) — feed through json.loads
            # so a value like `["http://a","http://b"]` round-trips to list[str].
            if stripped.startswith("["):
                parsed = json.loads(stripped)
                if not isinstance(parsed, list):
                    raise ValueError(
                        "FRONTEND_ORIGINS JSON value must decode to a list, "
                        f"got {type(parsed).__name__}"
                    )
                return [str(origin) for origin in parsed]
            # CSV path (.env.example shape).
            return [origin.strip() for origin in stripped.split(",") if origin.strip()]
        return v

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
        # Phase 8 BEND-08 extension: MOCK_LLM=1 in production is a guaranteed
        # footgun (silent demo-data path, fake LLM responses to real users).
        # RESEARCH §"Security Domain" recommendation.
        if self.mock_llm:
            violations.append("MOCK_LLM")
        if violations:
            raise ValueError(
                f"Refusing to start: ENVIRONMENT=production with dev defaults still set "
                f"for: {', '.join(sorted(violations))}. "
                f"Rotate per FORK_CHECKLIST §2 (vim .env && make seed-admin)."
            )
        return self


settings = Settings()  # type: ignore[call-arg]  # required fields come from .env at runtime
