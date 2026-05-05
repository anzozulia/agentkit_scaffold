"""Unit tests for Settings prod-secret validator — Phase 4 extension (CHAT-06 + D-12).

EXTENDS services/backend/tests/test_settings.py (Phase 3 D-04..D-07 pattern). Phase 3
landed 7 cases against 3 gated keys. Phase 4 adds 2 cases for the 2 new gated keys
(chatkit_domain_key, user_session_secret) plus 2 cross-cutting cases (all-rotated +
development-still-skip) that exercise the extended _DEV_DEFAULTS dict.

Strategy: instantiate Settings directly with `_env_file=None` + explicit kwargs (per
Phase 3's documented pattern) so tests are deterministic regardless of host .env.

Per CONTEXT.md `<post_research_reconciliation>` D-19 LOCKED: even with self-hosted
ChatKit (no client_secret minting), CHATKIT_DOMAIN_KEY remains gated — the production
embed flow still requires a real domain key for OpenAI's hostname allowlist check.
"""
from __future__ import annotations

from typing import Any

import pytest
from pydantic import ValidationError

from app.settings import Settings

# Phase 4 extension of Phase 3's _BASE_KWARGS — adds the 2 new required-and-gated keys
# so Settings can construct in development without env vars (test isolation per D-16).
_BASE_KWARGS: dict[str, Any] = {
    "backend_database_url": "postgresql+asyncpg://u:p@host:5432/db",
    "jwt_secret": "dev-secret-change-me",
    "jwt_ttl_seconds": "43200",
    "admin_email": "admin@example.com",
    "admin_password": "admin-change-me",
    "openai_api_key": "sk-REPLACE-ME",
    # Phase 4 (D-12) — required SecretStr fields; dev placeholders match _DEV_DEFAULTS.
    "chatkit_domain_key": "domain_pk_local_dev",
    "user_session_secret": "user-session-secret-change-me",
    # Phase 5 (D-15) — required HttpUrl; in-compose default.
    "crm_base_url": "http://crm:8000",
}


def _build_settings(**overrides: Any) -> Settings:
    """Construct Settings() with .env disabled and the provided kwargs.

    Mirrors test_settings.py::_build_settings — same `_env_file=None` knob.
    """
    return Settings(_env_file=None, **{**_BASE_KWARGS, **overrides})  # type: ignore[call-arg]


def test_production_with_dev_chatkit_domain_key_raises() -> None:
    """ENVIRONMENT=production + chatkit_domain_key still 'domain_pk_local_dev' → fail loud.

    CHAT-06 / SC4: backend startup MUST refuse to start.
    Per D-19 LOCKED: even with self-hosted ChatKit, the domain key remains gated
    (OpenAI's hostname allowlist enforcement runs against this value at iframe load).
    """
    with pytest.raises(ValidationError, match="CHATKIT_DOMAIN_KEY"):
        _build_settings(
            environment="production",
            jwt_secret="real-prod-jwt-secret-32-bytes-min",
            admin_password="real-prod-admin-password",
            openai_api_key="sk-real-key-from-openai-dashboard",
            user_session_secret="real-prod-user-session-secret-32-bytes",
            # chatkit_domain_key NOT overridden — stays at dev default
        )


def test_production_with_dev_user_session_secret_raises() -> None:
    """ENVIRONMENT=production + dev user_session_secret value → fail loud.

    D-03 + D-12: separate-from-JWT_SECRET secret for the user-session cookie. Independent
    rotation per FORK_CHECKLIST §2.
    """
    with pytest.raises(ValidationError, match="USER_SESSION_SECRET"):
        _build_settings(
            environment="production",
            jwt_secret="real-prod-jwt-secret-32-bytes-min",
            admin_password="real-prod-admin-password",
            openai_api_key="sk-real-key-from-openai-dashboard",
            chatkit_domain_key="real-prod-chatkit-domain-key",
            # user_session_secret NOT overridden — stays at dev default
        )


def test_production_with_all_rotated_succeeds_phase_4(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """ENVIRONMENT=production + all 5 _DEV_DEFAULTS keys rotated → Settings constructs.

    Verifies the full Phase 4 _DEV_DEFAULTS extension (5 entries) works correctly when
    every gated key has a real prod value.
    """
    # _env_file=None disables .env reading but pydantic-settings still reads
    # os.environ. In dev containers FRONTEND_ORIGINS is set, so explicitly clear
    # it to assert the default value below (Phase 7.1 Gap 2 surfaced this when
    # the validator started successfully parsing the env value).
    monkeypatch.delenv("FRONTEND_ORIGINS", raising=False)
    s = _build_settings(
        environment="production",
        jwt_secret="real-prod-jwt-secret-32-bytes-min",
        admin_password="real-prod-admin-password",
        openai_api_key="sk-real-key-from-openai-dashboard",
        chatkit_domain_key="real-prod-chatkit-domain-key",
        user_session_secret="real-prod-user-session-secret-32-bytes",
    )
    assert s.environment == "production"
    assert s.chatkit_domain_key.get_secret_value() == "real-prod-chatkit-domain-key"
    assert s.user_session_secret.get_secret_value() == "real-prod-user-session-secret-32-bytes"
    # Confirm the new defaults (D-04, D-08, D-10) are accessible.
    # Phase 5 (D-18): echo_stub_model field was DELETED — admin DB now drives the model.
    assert s.user_session_ttl_seconds == 3600
    assert s.max_attachment_bytes == 26_214_400
    assert s.frontend_origins == ["http://localhost:5173"]


def test_development_with_phase_4_dev_defaults_succeeds() -> None:
    """ENVIRONMENT=development + all 5 dev defaults still set → Settings constructs.

    D-06: development is the default and skips the gate. The 2 new gated keys must NOT
    trip the validator when environment != production. Verifies Phase 3's gate-skip
    semantics still hold after the dict extension.
    """
    s = _build_settings(environment="development")
    assert s.environment == "development"
    assert s.chatkit_domain_key.get_secret_value() == "domain_pk_local_dev"
    assert s.user_session_secret.get_secret_value() == "user-session-secret-change-me"
