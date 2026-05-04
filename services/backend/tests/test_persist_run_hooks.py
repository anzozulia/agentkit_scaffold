"""PersistRunHooks observability writer — populated in plan 05-05 (Wave 2).

Covers: OBS-01 (``PersistRunHooks`` is the only writer of ``Turn`` / ``ToolCall``),
OBS-02 (every AI turn writes a ``Turn`` row with full token + latency metadata),
OBS-03 (every tool call writes a ``ToolCall`` row with parent ``turn_id`` FK).

Stub created in plan 05-01 (Wave 0). Plan 05-05 replaces the
``pytest.skip(...)`` lines in-place with real assertions per 05-PATTERNS.md.
"""
from __future__ import annotations

import pytest


def test_persist_run_hooks_is_only_turn_writer() -> None:
    pytest.skip("Wave 0 stub - populated in plan 05-05")


def test_on_agent_end_writes_turn_with_tokens() -> None:
    pytest.skip("Wave 0 stub - populated in plan 05-05")


def test_on_tool_end_writes_tool_call() -> None:
    pytest.skip("Wave 0 stub - populated in plan 05-05")
