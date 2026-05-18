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
            ("openai-project", "REDACTED"),     # WR-03 — Pitfall #19 fourth credentialed header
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
    """Sanity-check: assert vcr_config has filter_headers set with ALL four credentialed headers.

    A future contributor removing any of these filters accidentally would trigger
    this on every cassette test. Pairs with the gitleaks pre-commit hook.

    WR-03 (Phase 8 gap closure): widened from authorization-only to the four
    headers docs/testing/llm-mocking.md §3 Layer 3 + Pitfall #19 name as
    credentialed:
      - authorization
      - openai-organization
      - openai-project
      - x-api-key
    """
    headers = vcr_config.get("filter_headers", [])

    def _has(name: str) -> bool:
        return any(
            (isinstance(h, tuple) and h[0] == name) or h == name
            for h in headers
        )

    required = ("authorization", "openai-organization", "openai-project", "x-api-key")
    missing = [h for h in required if not _has(h)]
    assert not missing, (
        "Phase 8 TEST-05 / Pitfall #19 / WR-03: vcr_config must redact ALL of "
        f"{required} before cassette commit. Missing: {missing}. Do not remove these filters."
    )
