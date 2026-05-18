"""Phase 8 TEST-04 — Playwright E2E base fixtures.

Assumes ``docker compose up -d --wait`` has completed before pytest is invoked
(``make e2e`` sequences this — see ``Makefile`` ``e2e:`` target + RESEARCH
§"Pattern 7" + Pitfall #7).

WARNING 3 (revision) — Sync API choice: this e2e suite uses pytest-playwright's
default SYNC ``page`` fixture. Test files MUST import from ``playwright.sync_api``
(NOT the async-API sibling module) and MUST NOT carry the pytest asyncio mark
decorator. Async path would need the separate pytest-playwright-asyncio package.
"""

from __future__ import annotations

import pytest


@pytest.fixture(scope="session")
def user_frontend_url() -> str:
    """Compose external port for the user frontend (override.yml: 5173:80)."""
    return "http://localhost:5173"


@pytest.fixture(scope="session")
def admin_frontend_url() -> str:
    """Compose external port for the admin frontend (override.yml: 5174:80)."""
    return "http://localhost:5174"


@pytest.fixture(scope="session")
def backend_url() -> str:
    """Compose external port for the FastAPI backend."""
    return "http://localhost:8000"
