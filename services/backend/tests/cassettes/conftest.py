"""VCR config for the surgical cassette layer (Phase 8 TEST-05 + Pitfall #19).

CRITICAL: filter_headers redacts the Authorization header BEFORE the cassette
is written to disk. NEVER record a real OpenAI call without this fixture
active — a leaked API key in a cassette is a catastrophe.

The pre-commit gitleaks hook (FOUND-05) is the second line of defence; this
fixture is the first. The autouse `_enforce_redaction_on_commit` asserts the
filter is in place — a future contributor accidentally removing it triggers
a test failure on every cassette test.

Scope: ONLY services/backend/tests/cassettes/ — the redaction fixture must NOT
cascade to other test directories (would slow them down).
"""
from __future__ import annotations

import pytest


@pytest.fixture(scope="session")
def vcr_config():
    return {
        "filter_headers": [
            ("authorization", "REDACTED"),
            ("openai-organization", "REDACTED"),
            ("x-api-key", "REDACTED"),
            "cookie",
            "set-cookie",
        ],
        "filter_query_parameters": [
            ("api_key", "REDACTED"),
        ],
        # Only re-record on intentional model upgrade. Default: replay.
        "record_mode": "once",
        # Match on method + URL only — body may contain timestamps.
        "match_on": ["method", "scheme", "host", "port", "path", "query"],
    }


@pytest.fixture(autouse=True, scope="module")
def _enforce_redaction_on_commit(vcr_config):
    """Sanity-check: assert vcr_config has filter_headers set with authorization.

    A future contributor removing the filter accidentally would trigger this
    on every cassette test. Pairs with the gitleaks pre-commit hook.
    """
    headers = vcr_config.get("filter_headers", [])
    assert any(
        (isinstance(h, tuple) and h[0] == "authorization") or h == "authorization"
        for h in headers
    ), (
        "Phase 8 TEST-05 / Pitfall #19: vcr_config must redact 'authorization' "
        "header before cassette commit. Do not remove this filter."
    )
