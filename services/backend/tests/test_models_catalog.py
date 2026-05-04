"""OpenAI models catalog lifespan loader — populated in plan 05-06 (Wave 2).

Covers: AI-09 (``/v1/models`` fetched at startup; fallback ``["gpt-5.4","gpt-5.4-mini"]``
bound on failure; gpt-5 family filter applied).

Stub created in plan 05-01 (Wave 0). Plan 05-06 replaces the
``pytest.skip(...)`` lines in-place with real assertions per 05-PATTERNS.md.
"""
from __future__ import annotations

import pytest


def test_lifespan_filters_to_gpt_5_family() -> None:
    pytest.skip("Wave 0 stub - populated in plan 05-06")


def test_lifespan_falls_back_when_models_list_raises() -> None:
    pytest.skip("Wave 0 stub - populated in plan 05-06")
