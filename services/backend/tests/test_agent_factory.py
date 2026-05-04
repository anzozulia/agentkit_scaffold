"""AgentFactory contract — populated in plan 05-04 (Wave 1).

Covers: AI-01 (4 native ``Agent`` instances; no wrapper class names),
AI-02 (one-way Triage -> {Order, Catalog, Returns}; no specialist->triage edge),
AI-05 (``AgentFactory`` rebuilds graph from live ``agent_configs`` each call).

Stub created in plan 05-01 (Wave 0). Plan 05-04 replaces the
``pytest.skip(...)`` lines in-place with real assertions per 05-PATTERNS.md.
"""
from __future__ import annotations

import pytest


def test_build_triage_returns_agent_with_3_handoffs() -> None:
    pytest.skip("Wave 0 stub - populated in plan 05-04")


def test_one_way_topology() -> None:
    pytest.skip("Wave 0 stub - populated in plan 05-04")


def test_factory_reads_db_each_call() -> None:
    pytest.skip("Wave 0 stub - populated in plan 05-04")
