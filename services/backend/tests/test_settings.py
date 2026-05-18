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


# ============================================================================
# Phase 7.1 Gap 2 — frontend_origins CSV/JSON parsing regression
# ============================================================================
# Root cause (per 07-HUMAN-UAT.md gap 2): pydantic-settings tries `json.loads()`
# on `list[str]` env vars BEFORE the existing `_parse_csv` field_validator runs.
# A CSV value like `http://a,http://b` raises JSONDecodeError surfaced as
# `SettingsError`. The validator-only approach was dead code unless the field
# is annotated `Annotated[list[str], NoDecode]` (a marker from
# pydantic_settings that suppresses the JSON-decode attempt before validators).
#
# After the fix (this plan): the field is `Annotated[list[str], NoDecode]` and
# the `_parse_csv` validator handles both CSV strings AND JSON-list strings —
# the latter detected by leading-bracket heuristic + `json.loads`. Default
# (already a list) passes through unchanged.
#
# Test 1 (CSV) is the literal UAT-blocker symptom (would have raised
# SettingsError before the fix). Tests 2 (JSON-list) and 3 (default) lock
# the must_haves contract: both formats and unset must produce a sane
# `list[str]`.
#
# All three rely on `_env_file=None` to disable the symlinked .env so the
# host's FRONTEND_ORIGINS (set in repo .env for compose) doesn't leak in.
# Per the existing Phase 4 Plan 02 learning ("pydantic-settings reads
# os.environ even with _env_file=None"), monkeypatch.setenv / delenv is
# the right knob to control the env-var visible to pydantic-settings.


def test_frontend_origins_accepts_csv(monkeypatch: pytest.MonkeyPatch) -> None:
    """Gap 2 regression: CSV-format FRONTEND_ORIGINS env var produces list[str].

    Before the Annotated[list[str], NoDecode] fix, pydantic-settings would
    json.loads(`http://a.example,http://b.example`) → JSONDecodeError →
    SettingsError on Settings() construction.
    """
    monkeypatch.setenv("FRONTEND_ORIGINS", "http://a.example,http://b.example")
    s = _build_settings()
    assert s.frontend_origins == ["http://a.example", "http://b.example"]


def test_frontend_origins_accepts_json_list(monkeypatch: pytest.MonkeyPatch) -> None:
    """Gap 2 regression: JSON-list-format FRONTEND_ORIGINS env var produces list[str].

    With NoDecode, pydantic-settings passes the raw env string straight to the
    `_parse_csv` validator. The validator detects the leading `[` and falls
    through to `json.loads`, so JSON-list inputs continue to work as they did
    during the UAT hot-fix (where JSON-list was the temporary workaround for
    the CSV-parse crash).
    """
    monkeypatch.setenv(
        "FRONTEND_ORIGINS",
        '["http://a.example","http://b.example"]',
    )
    s = _build_settings()
    assert s.frontend_origins == ["http://a.example", "http://b.example"]


def test_frontend_origins_default_when_unset(monkeypatch: pytest.MonkeyPatch) -> None:
    """Gap 2 regression: unset FRONTEND_ORIGINS uses the declared default list."""
    monkeypatch.delenv("FRONTEND_ORIGINS", raising=False)
    s = _build_settings()
    assert s.frontend_origins == ["http://localhost:5173"]


# ============================================================================
# Phase 8 (Plan 08-01) — MOCK_LLM field + BEND-08 production guard extension
# ============================================================================
# RESEARCH §"Security Domain" L1360 recommendation: refuse to boot with
# MOCK_LLM=True AND ENVIRONMENT=production. The mock_llm field is a `bool`
# (not a SecretStr), so it lives outside _DEV_DEFAULTS and is checked as
# a separate condition inside _refuse_dev_defaults_in_production.
#
# Tests mirror the existing _BASE_KWARGS / _build_settings pattern above so
# the production-rotation overrides stay in lockstep with the 5-secret gate
# (test_production_with_all_rotated_succeeds is the reference shape).
#
# Note: these tests do NOT monkeypatch MOCK_LLM in os.environ — we pass
# mock_llm directly as a kwarg to _build_settings, which forwards to
# Settings(...). pydantic-settings still reads os.environ for unset fields,
# but mock_llm has a documented `False` default so omitting the kwarg is
# the explicit "MOCK_LLM not set" case (test 1 below).


def test_mock_llm_default_is_false(monkeypatch: pytest.MonkeyPatch) -> None:
    """Phase 8 — MOCK_LLM defaults to False so production deploys without explicit override stay safe."""
    monkeypatch.delenv("MOCK_LLM", raising=False)
    s = _build_settings()
    assert s.mock_llm is False


def test_mock_llm_true_in_production_refused() -> None:
    """Phase 8 — _refuse_dev_defaults_in_production rejects MOCK_LLM=True even if all other secrets rotated."""
    with pytest.raises(ValidationError, match="MOCK_LLM"):
        _build_settings(
            environment="production",
            jwt_secret="real-prod-secret-32-bytes-min",
            admin_password="real-prod-password",
            openai_api_key="sk-real-key-from-openai-dashboard",
            chatkit_domain_key="real-prod-chatkit-domain-key",
            user_session_secret="real-prod-user-session-secret-32-bytes",
            mock_llm=True,
        )


def test_mock_llm_true_in_development_allowed() -> None:
    """Phase 8 — MOCK_LLM=True is the whole point of dev mode (TEST-04 + POL-01)."""
    s = _build_settings(environment="development", mock_llm=True)
    assert s.environment == "development"
    assert s.mock_llm is True


def test_production_safe_without_mock_llm() -> None:
    """Phase 8 regression — guard does not fire when MOCK_LLM=False + secrets rotated."""
    s = _build_settings(
        environment="production",
        jwt_secret="real-prod-secret-32-bytes-min",
        admin_password="real-prod-password",
        openai_api_key="sk-real-key-from-openai-dashboard",
        chatkit_domain_key="real-prod-chatkit-domain-key",
        user_session_secret="real-prod-user-session-secret-32-bytes",
        mock_llm=False,
    )
    assert s.environment == "production"
    assert s.mock_llm is False
