"""httpx CrmClient happy + error path — populated in plan 05-02 (Wave 1).

Covers: D-15 (no requirement-id; supports AI-03 by guaranteeing the CRM
HTTP wrapper used by subagent function_tools is exercised independently).

Stub created in plan 05-01 (Wave 0). Plan 05-02 replaces the
``pytest.skip(...)`` lines in-place with real assertions per 05-PATTERNS.md.
"""
from __future__ import annotations

import pytest


def test_get_order_returns_order_dict() -> None:
    pytest.skip("Wave 0 stub - populated in plan 05-02")


def test_get_order_404_returns_error_dict() -> None:
    pytest.skip("Wave 0 stub - populated in plan 05-02")
