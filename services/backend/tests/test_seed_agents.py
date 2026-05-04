"""Seeded agent_configs row contract — populated in plan 05-04 (Wave 1).

Covers: AI-08 (anti-hallucination directive present at end of every seeded
subagent's instructions), AI-10 (default seed: triage=``gpt-5.4``,
subagents=``gpt-5.4-mini``).

Stub created in plan 05-01 (Wave 0). Plan 05-04 replaces the
``pytest.skip(...)`` lines in-place with real assertions per 05-PATTERNS.md.
"""
from __future__ import annotations

import pytest


def test_default_models() -> None:
    pytest.skip("Wave 0 stub - populated in plan 05-04")


def test_subagent_instructions_have_anti_halluc() -> None:
    pytest.skip("Wave 0 stub - populated in plan 05-04")


def test_upsert_agents_is_idempotent() -> None:
    pytest.skip("Wave 0 stub - populated in plan 05-04")
