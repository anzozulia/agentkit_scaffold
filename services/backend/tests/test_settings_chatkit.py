"""Wave 0 stub — Settings prod-secret gate extends with 2 new keys (CHAT-06).

Populated in plan 04-02 (Wave 1). Covers (post-04-02):
  - test_production_with_dev_chatkit_domain_key_raises — leave chatkit_domain_key at
    "domain_pk_local_dev" with environment="production" -> ValidationError matching
    "CHATKIT_DOMAIN_KEY"
  - test_production_with_dev_user_session_secret_raises — leave user_session_secret at
    "user-session-secret-change-me" with environment="production" -> ValidationError matching
    "USER_SESSION_SECRET"
  - test_production_with_all_rotated_succeeds — extend the existing test_settings.py
    analog to also rotate the 2 new keys; Settings constructs without error
  - Demo/development still skip the gate (no new test needed; existing pattern covers it)

Phase 3 PATTERN extended: the @model_validator(mode='after') code in app/settings.py is
UNCHANGED — it iterates over _DEV_DEFAULTS.items(); adding 2 entries to the dict is sufficient.
"""
from __future__ import annotations

import pytest


def test_settings_chatkit_wave_0_stub() -> None:
    """Wave 0 stub. Real assertions land in plan 04-02 Task 2."""
    pytest.skip("Wave 0 stub - populated in plan 04-02")
