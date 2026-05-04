"""Tool-schema strict-mode contract — populated in plan 05-07 (Wave 2).

Covers: AI-04 (all `function_tool` JSON schemas pass strict-mode: no
``additionalProperties: true``, no bare ``dict``, no bare arrays, no
``Optional[Union[A,B,C]]``).

Stub created in plan 05-01 (Wave 0). Plan 05-07 replaces the
``pytest.skip(...)`` line in-place with real assertions per 05-PATTERNS.md.
"""
from __future__ import annotations

import pytest


def test_tool_schema_no_additional_properties_true() -> None:
    pytest.skip("Wave 0 stub - populated in plan 05-07")
