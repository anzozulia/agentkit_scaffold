"""Unit tests for Settings prod-secret validator (D-04..D-07).

7 cases per PATTERNS.md (lines 1185-1195):
  1. ENVIRONMENT=production + dev JWT_SECRET → ValidationError
  2. ENVIRONMENT=production + dev ADMIN_PASSWORD → ValidationError
  3. ENVIRONMENT=production + dev OPENAI_API_KEY → ValidationError
  4. ENVIRONMENT=production + ALL secrets rotated → no error (Settings constructs)
  5. ENVIRONMENT=development + dev secrets → no error (gate skipped, D-06)
  6. ENVIRONMENT=demo + dev secrets → no error (gate skipped, D-06)
  7. ENVIRONMENT=production + substring 'change-me' (NOT exact dev-default) → no error (D-07)

Strategy: instantiate Settings directly with the canonical pydantic-settings
v2 disable knob (passing the env-file kwarg as None) plus explicit overrides.
That overrides the model_config env_file without touching the host environment
or relying on path tricks (e.g. an empty-file env override env var was rejected
during planning as non-portable and not pydantic's documented disable hook).
"""
from __future__ import annotations

from typing import Any

import pytest
from pydantic import ValidationError

from app.settings import Settings

# A complete kwarg fixture that satisfies all REQUIRED Settings fields.
# Tests override individual values via **overrides.
#
# Note on `admin_email`: uses `admin@example.com` (RFC 2606 reserved-for-examples
# TLD) rather than the project's `.env.example` `admin@demo.local` value because
# `email-validator` rejects the `.local` reserved/special-use TLD at syntax time.
# These unit tests construct Settings via kwargs (bypassing .env entirely), so
# the test fixture is independent of the project-wide ADMIN_EMAIL value.
#
# Typed `dict[str, Any]` rather than `dict[str, str]` because pydantic-settings
# parses string inputs into PostgresDsn / SecretStr / Literal[...] at runtime;
# strict mypy would otherwise reject **-spread into the Settings constructor.
_BASE_KWARGS: dict[str, Any] = {
    "backend_database_url": "postgresql+asyncpg://u:p@host:5432/db",
    "jwt_secret": "dev-secret-change-me",
    "jwt_ttl_seconds": "43200",
    "admin_email": "admin@example.com",
    "admin_password": "admin-change-me",
    "openai_api_key": "sk-REPLACE-ME",
    # Phase 4 (D-12) — required SecretStr fields; dev placeholders match _DEV_DEFAULTS.
    # Tests below that assert prod-rotation success must override these too.
    "chatkit_domain_key": "domain_pk_local_dev",
    "user_session_secret": "user-session-secret-change-me",
    # Phase 5 (D-15) — required HttpUrl. No prod-gate (URL is operator-controlled config,
    # not a secret); dev fixture uses the in-compose default.
    "crm_base_url": "http://crm:8000",
    # environment not set here — each test passes its own.
}


def _build_settings(**overrides: Any) -> Settings:
    """Construct Settings() with .env disabled and the provided kwargs.

    The `_env_file=None` kwarg is pydantic-settings v2's canonical mechanism
    for disabling the env file at instantiation time (per pydantic-settings
    docs: "BaseSettings accepts ``_env_file`` to override the configured
    env_file"). Result: tests are deterministic regardless of the host's
    .env contents.

    `# type: ignore[call-arg]` — `_env_file` is a private/dynamic kwarg
    pydantic-settings accepts but does not declare in its public Settings
    signature, so strict mypy flags the call.
    """
    return Settings(_env_file=None, **{**_BASE_KWARGS, **overrides})  # type: ignore[call-arg]


def test_production_with_dev_jwt_secret_raises() -> None:
    with pytest.raises(ValidationError, match="JWT_SECRET"):
        _build_settings(environment="production")


def test_production_with_dev_admin_password_raises() -> None:
    with pytest.raises(ValidationError, match="ADMIN_PASSWORD"):
        _build_settings(
            environment="production",
            jwt_secret="real-prod-secret-32-bytes-min",
        )


def test_production_with_dev_openai_api_key_raises() -> None:
    with pytest.raises(ValidationError, match="OPENAI_API_KEY"):
        _build_settings(
            environment="production",
            jwt_secret="real-prod-secret-32-bytes-min",
            admin_password="real-prod-password",
        )


def test_production_with_all_rotated_succeeds() -> None:
    s = _build_settings(
        environment="production",
        jwt_secret="real-prod-secret-32-bytes-min",
        admin_password="real-prod-password",
        openai_api_key="sk-real-key-from-openai-dashboard",
        # Phase 4 D-12 additions — also rotated so the 5-key gate passes.
        chatkit_domain_key="real-prod-chatkit-domain-key",
        user_session_secret="real-prod-user-session-secret-32-bytes",
    )
    assert s.environment == "production"
    assert s.jwt_secret.get_secret_value() == "real-prod-secret-32-bytes-min"


def test_development_with_dev_secrets_succeeds() -> None:
    """D-06: development is the default and skips the gate."""
    s = _build_settings(environment="development")
    assert s.environment == "development"
    assert s.jwt_secret.get_secret_value() == "dev-secret-change-me"


def test_demo_with_dev_secrets_succeeds() -> None:
    """D-06: demo is the local-laptop / hosted-demo posture; gate skipped."""
    s = _build_settings(environment="demo")
    assert s.environment == "demo"


def test_production_with_partial_substring_match_succeeds() -> None:
    """D-07: exact-string match only — substring 'change-me' on its own does NOT trip."""
    s = _build_settings(
        environment="production",
        # NOT the dev default; just contains 'change-me' substring.
        jwt_secret="my-real-prod-secret-change-me-please",
        admin_password="real-prod-password",
        openai_api_key="sk-real-key",
        # Phase 4 D-12 additions — rotate to non-defaults; substring "change-me" remains in
        # user_session_secret to also exercise D-07 exact-vs-substring distinction here.
        chatkit_domain_key="real-prod-chatkit-domain-key",
        user_session_secret="real-prod-user-session-secret-change-me-extras",
    )
    assert s.environment == "production"


# ============================================================================
# Phase 5 (D-15) — crm_base_url required HttpUrl tests
# ============================================================================


def test_crm_base_url_is_required(monkeypatch: pytest.MonkeyPatch) -> None:
    """D-15: settings.crm_base_url is required (HttpUrl).

    Per Phase 4 Plan 02 learning ("pydantic-settings reads os.environ even with
    _env_file=None"): the running container's env may have CRM_BASE_URL set
    from the .env file. Use monkeypatch.delenv to clear it for this test so
    pydantic actually sees the field as missing.
    """
    monkeypatch.delenv("CRM_BASE_URL", raising=False)
    base = {k: v for k, v in _BASE_KWARGS.items() if k != "crm_base_url"}
    with pytest.raises(ValidationError):
        Settings(_env_file=None, **base)  # type: ignore[call-arg]


def test_crm_base_url_validates_format() -> None:
    """HttpUrl rejects malformed strings (e.g. missing scheme)."""
    with pytest.raises(ValidationError):
        _build_settings(crm_base_url="not-a-url")


def test_crm_base_url_accepts_compose_default() -> None:
    """Default compose value 'http://crm:8000' validates as HttpUrl."""
    s = _build_settings(crm_base_url="http://crm:8000")
    # pydantic HttpUrl __str__ may append a trailing slash; rstrip for stable assertion.
    assert str(s.crm_base_url).rstrip("/") == "http://crm:8000"
