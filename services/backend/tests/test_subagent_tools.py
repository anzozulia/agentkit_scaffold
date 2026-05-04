"""Subagent function-tool registration — populated in plan 05-04 (Wave 1).

Covers: AI-03 (subagent tool subset matches map; tools wrap ``httpx`` ``CrmClient``).

Stub created in plan 05-01 (Wave 0). Plan 05-04 replaces the
``pytest.skip(...)`` lines in-place with real assertions per 05-PATTERNS.md.
"""
from __future__ import annotations

import pytest


def test_order_agent_tools_are_read_only_only() -> None:
    pytest.skip("Wave 0 stub - populated in plan 05-04")


def test_returns_agent_owns_the_only_mutating_tools() -> None:
    pytest.skip("Wave 0 stub - populated in plan 05-04")


def test_catalog_agent_is_read_only() -> None:
    pytest.skip("Wave 0 stub - populated in plan 05-04")
