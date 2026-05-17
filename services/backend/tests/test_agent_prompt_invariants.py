"""D-14 LOCKED forbidden-substring regression — runs after seed-agents.

Plan-spec drift guard (carried from Phase 7.1): reads from a session that has
seed-agents APPLIED via the live ``upsert_agents`` import; never from a
hard-coded copy of ``_*_instructions()`` output.

The FORBIDDEN_SUBSTRINGS list is LOCKED per CONTEXT.md D-14 — adding to it
is a future-phase amendment, not a planner-discretion change.

Scope note (Rule 1 fix): the IDENTITY_BINDING_DIRECTIVE itself (D-12 LOCKED)
contains negative-example phrasing such as
``do not say 'What is your name?' or 'Can I have your customer id?'`` —
those are the LOCKED demonstrations that drive the directive's effectiveness.
Two LOCKED specs (D-12 negative examples, D-14 forbidden list) overlap by
construction; the regression test honours both by stripping the LOCKED
directive prefix from each agent's instructions BEFORE the substring scan,
so what the test catches is *role-description drift*, not the directive
itself. Rewordings of the directive would still be caught: the directive
is a verbatim constant; if anyone replaces it, ``startswith`` would fail
in tests/test_seed_agents.py::test_every_agent_starts_with_identity_binding_directive
first, and the strip below would no longer match — the unstripped tail
(starting with the role text) would then be scanned in full.
"""
from __future__ import annotations

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.constants import (
    IDENTITY_BINDING_DIRECTIVE,
    IDENTITY_BINDING_DIRECTIVE_UK,
)
from app.agents.seed import upsert_agents
from app.persistence.models.agent_config import AgentConfig

# D-14 LOCKED — see CONTEXT.md decision rows 82–97. Order is preserved verbatim.
FORBIDDEN_SUBSTRINGS = [
    "ask the customer for",
    "what is your name",
    "can i have your",
    "pass the customer_id",
    "pass the user_id",
    "pass the user_name",
    "pass the customer name",
    "pass the user name",
    "free-text query",
    "free text query",
    "q parameter",
    "search query",
]


# D-13 LOCKED catalog negation phrase — verbatim from CONTEXT.md decision row 76
# ("...and reason about names/descriptions yourself — do NOT pass a search query.").
# This phrase is NOT itself a regression — it's the LOCKED guidance to the model.
# The forbidden-substring scan strips it before checking, so D-13 (locked positive
# wording) and D-14 (locked forbidden list) coexist without contradiction.
_D13_LOCKED_NEGATION_PHRASES = (
    "do NOT pass a search query",
)


def _strip_locked_directive(instructions: str) -> str:
    """Remove the LOCKED IDENTITY_BINDING_DIRECTIVE paragraph from the START
    of the instructions, then strip the LOCKED D-13 negation phrase(s) from
    the tail, BEFORE scanning for forbidden substrings.

    Co-locked-spec coexistence: D-12's negative examples ("What is your name?",
    "Can I have your customer id?") and D-13's negation ("do NOT pass a search
    query") would otherwise collide with D-14's forbidden list. Each locked
    phrase is a single constant; everything ELSE in the role text is where
    drift would actually be a regression. If a future commit replaces these
    constants with rephrased wording,
    ``test_every_agent_starts_with_identity_binding_directive`` (for D-12) or
    ``test_catalog_instructions_use_structured_filter_wording`` (for D-13)
    fails first; the strip below would no longer match — the unstripped tail
    would then be scanned in full.

    WR-05: defensive LOUD assertion. The cascade-failure assumption above
    ("the other test fails first") only holds when the full suite runs
    together. If THIS file is selected in isolation (e.g.
    ``pytest -k forbidden`` or ``pytest tests/test_agent_prompt_invariants.py``),
    a missing prefix anchor would silently turn the strip into a no-op and
    the directive's own negative-example wording would (correctly) match the
    forbidden list — producing a false positive that masks the real bug
    (directive refactor without anchor update). Assert the anchor is present
    so the failure mode is loud and points at THIS file's invariant.
    """
    # Quick-260517-i8g: the seeded mono agent uses the Ukrainian variant
    # ``IDENTITY_BINDING_DIRECTIVE_UK`` as its anchor; the original English
    # ``IDENTITY_BINDING_DIRECTIVE`` is still LOCKED in constants.py for
    # forks that re-seed the multi-agent graph. Strip whichever anchor is
    # present so this invariant test honours both seeding postures.
    if instructions.startswith(IDENTITY_BINDING_DIRECTIVE_UK):
        anchor = IDENTITY_BINDING_DIRECTIVE_UK
    elif instructions.startswith(IDENTITY_BINDING_DIRECTIVE):
        anchor = IDENTITY_BINDING_DIRECTIVE
    else:
        anchor = ""
    assert anchor, (
        "WR-05 anchor failure: agent instructions no longer start with "
        "EITHER the LOCKED IDENTITY_BINDING_DIRECTIVE (English Phase 7.3 "
        "D-12) OR the LOCKED IDENTITY_BINDING_DIRECTIVE_UK (Ukrainian "
        "Quick-260517-i8g) constant. The strip below has silently become "
        "a no-op, which would either (a) mis-fire the forbidden-substring "
        "scan against the directive's own negative examples (false "
        "positive) or (b) hide a real prompt-drift regression. Update "
        "either app/agents/seed.py to re-anchor the directive at the "
        "start, or this strip helper to match the new anchor."
    )
    out = instructions[len(anchor):]
    for phrase in _D13_LOCKED_NEGATION_PHRASES:
        out = out.replace(phrase, "")
    return out


@pytest.mark.asyncio
async def test_no_forbidden_substring_in_seeded_prompts(
    session: AsyncSession,
) -> None:
    """Every seeded agent_configs.instructions must not contain any forbidden
    phrase (case-insensitive substring match) OUTSIDE the LOCKED
    IDENTITY_BINDING_DIRECTIVE prefix.

    Reads from a session that has had ``upsert_agents`` applied — drift guard
    per Phase 7.1.
    """
    await upsert_agents(session)
    await session.commit()

    rows = (await session.execute(select(AgentConfig))).scalars().all()
    assert rows, "expected at least one agent_configs row after seeding"
    for row in rows:
        instructions_lower = _strip_locked_directive(row.instructions).lower()
        for needle in FORBIDDEN_SUBSTRINGS:
            assert needle not in instructions_lower, (
                f"Agent {row.key!r}: forbidden substring {needle!r} found "
                f"in instructions (after stripping the LOCKED "
                f"IDENTITY_BINDING_DIRECTIVE). Edit the prompt builder in "
                f"app/agents/seed.py to remove it (D-14 LOCKED)."
            )


@pytest.mark.asyncio
async def test_forbidden_list_is_exactly_d14_locked(
    session: AsyncSession,    # session fixture preserves test ordering signal
) -> None:
    """The list itself is LOCKED at 12 entries (CONTEXT D-14). Adding to it
    is a future-phase amendment, not a planner-discretion change. This test
    ensures future plan executors don't silently extend the list."""
    assert len(FORBIDDEN_SUBSTRINGS) == 12, (
        f"FORBIDDEN_SUBSTRINGS should be exactly 12 entries per D-14; "
        f"got {len(FORBIDDEN_SUBSTRINGS)}: {FORBIDDEN_SUBSTRINGS}"
    )
