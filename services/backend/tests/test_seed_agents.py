"""Seed-agents tests — covers AI-08, AI-10, D-22 idempotency.

Populated in plan 05-04 (Wave 2). Mirrors ``test_seed_admin.py`` shape.

Quick-260517-i8g lockstep: ``upsert_agents`` now seeds a single Ukrainian
mono ``triage`` row (was: 4 Phase-5 rows). The tests in this file therefore
assert mono-seed invariants:

- single ``triage`` row with ``display_name='Підтримка'``
- ``model=gpt-5.4`` (D-04 / DEFAULT_TRIAGE_MODEL)
- instructions start with the LOCKED ``IDENTITY_BINDING_DIRECTIVE_UK``
- instructions end with the LOCKED ``ANTI_HALLUC_MONO_UK``
- instructions include the verbatim Ukrainian body with the ``search_products``
  ``limit=1000`` guidance (replaces the Phase 7.3 D-13 catalog wording test)
- re-running keeps row count at 1 with stable id (D-22 idempotency)
"""
from __future__ import annotations

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.constants import (
    ANTI_HALLUC_MONO_UK,
    IDENTITY_BINDING_DIRECTIVE_UK,
)
from app.agents.seed import upsert_agents
from app.persistence.base import SINGLE_TENANT_ORG_ID
from app.persistence.models.agent_config import AgentConfig


@pytest.mark.asyncio
async def test_default_model(session: AsyncSession) -> None:
    """AI-10 + Quick-260517-i8g: single triage row with the flagship model."""
    await upsert_agents(session)
    await session.commit()
    rows = {
        r.key: r
        for r in (await session.execute(select(AgentConfig))).scalars().all()
    }
    assert set(rows.keys()) == {"triage"}, (
        f"expected single 'triage' row after mono seed; got {sorted(rows.keys())}"
    )
    assert rows["triage"].model == "gpt-5.4"
    assert rows["triage"].display_name == "Підтримка"
    # ADR 0001
    assert rows["triage"].org_id == SINGLE_TENANT_ORG_ID


@pytest.mark.asyncio
async def test_mono_instructions_have_anti_halluc(session: AsyncSession) -> None:
    """AI-08 + Quick-260517-i8g: seeded triage row carries the Ukrainian
    anti-hallucination directive at the end."""
    await upsert_agents(session)
    await session.commit()
    rows = (await session.execute(select(AgentConfig))).scalars().all()
    assert len(rows) == 1
    triage = rows[0]
    assert ANTI_HALLUC_MONO_UK in triage.instructions, (
        "triage missing Ukrainian anti-halluc directive (ANTI_HALLUC_MONO_UK)"
    )
    assert triage.instructions.endswith(ANTI_HALLUC_MONO_UK), (
        "ANTI_HALLUC_MONO_UK should anchor the end of the prompt (D-03 position)"
    )


@pytest.mark.asyncio
async def test_triage_starts_with_identity_binding_directive_uk(
    session: AsyncSession,
) -> None:
    """Quick-260517-i8g: the mono triage row's instructions begin with the
    LOCKED Ukrainian ``IDENTITY_BINDING_DIRECTIVE_UK``.

    Reads from a live ``upsert_agents(session)`` invocation per the plan-spec
    drift guard — never from a hard-coded copy of the prompts."""
    await upsert_agents(session)
    await session.commit()
    rows = (await session.execute(select(AgentConfig))).scalars().all()
    assert len(rows) == 1, f"expected 1 mono row seeded; got {len(rows)}"
    triage = rows[0]
    assert triage.instructions.startswith(IDENTITY_BINDING_DIRECTIVE_UK), (
        "triage prompt does not start with IDENTITY_BINDING_DIRECTIVE_UK; "
        f"first 80 chars: {triage.instructions[:80]!r}"
    )


@pytest.mark.asyncio
async def test_mono_instructions_include_catalog_limit_guidance(
    session: AsyncSession,
) -> None:
    """Quick-260517-i8g: the mono triage prompt instructs the model to use
    ``limit=1000`` for broad catalog questions (replaces the Phase 7.3 D-13
    structured-filter wording test now that there is no separate catalog row).

    Reads from a live ``upsert_agents`` row."""
    await upsert_agents(session)
    await session.commit()
    triage = (await session.execute(
        select(AgentConfig).where(AgentConfig.key == "triage"),
    )).scalar_one()
    text = triage.instructions
    assert "limit=1000" in text, (
        "mono prompt missing the 'limit=1000' catalog directive; the demo "
        "relies on this to fetch the full catalog in one tool call."
    )
    assert "`search_products`" in text, (
        "mono prompt missing the `search_products` tool reference"
    )


@pytest.mark.asyncio
async def test_upsert_agents_is_idempotent(session: AsyncSession) -> None:
    """D-22 + Quick-260517-i8g: re-running ``upsert_agents`` keeps row count
    at 1 with a stable id (UPDATE not INSERT)."""
    await upsert_agents(session)
    await session.commit()
    rows_first = (
        await session.execute(select(AgentConfig))
    ).scalars().all()
    assert len(rows_first) == 1
    ids_first = {r.key: r.id for r in rows_first}

    await upsert_agents(session)
    await session.commit()
    rows_second = (
        await session.execute(select(AgentConfig))
    ).scalars().all()
    assert len(rows_second) == 1
    ids_second = {r.key: r.id for r in rows_second}
    assert ids_first == ids_second, (
        "ids changed on re-seed (would be INSERT, not UPDATE)"
    )
