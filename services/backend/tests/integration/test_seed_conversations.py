"""Phase 8 POL-01 + POL-02 — demo conversation seeder count + idempotency.

Runs the seeder against the live integration Postgres (compose-managed).
Tests the contract that:
  - >=50 conversations produced (POL-01)
  - Re-running keeps count stable (POL-02 idempotency)
  - first_name() is deterministic across runs (THREE-source seed correctness)
  - Outliers planted at expected indices
  - turns table NOT empty (Pitfall #3 contract)

The Faker seed (FAKER_SEED=42) + the THREE-source pattern (Faker.seed +
fake.seed_instance + random.seed) is what makes the seeder idempotent in
practice. The recipe-builder tests below stress this contract directly so
a regression (e.g. dropping the ``random.seed(FAKER_SEED)`` line) gets
caught in CI rather than at demo time.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.mock_llm.scenarios import SCENARIO_SEARCH_PRODUCT
from app.persistence.base import SINGLE_TENANT_ORG_ID
from app.persistence.models.conversation import Conversation
from app.persistence.models.tool_call import ToolCall
from app.persistence.models.turn import Turn
from app.seed.conversations import (
    DEMO_NAMESPACE,
    build_recipes,
    upsert_demo_conversations,
)


@pytest.mark.asyncio
async def test_count_at_least_50(session: AsyncSession) -> None:
    """POL-01: >=50 conversations after seeding."""
    await upsert_demo_conversations(session)
    await session.commit()
    count = await session.scalar(
        select(func.count(Conversation.id)).where(
            Conversation.org_id == SINGLE_TENANT_ORG_ID,
        ),
    )
    assert count is not None and count >= 50, (
        f"POL-01: expected >=50 conversations, got {count}"
    )


@pytest.mark.asyncio
async def test_idempotent_count(session: AsyncSession) -> None:
    """POL-02: re-running seeder keeps count stable."""
    await upsert_demo_conversations(session)
    await session.commit()
    count_after_first = await session.scalar(
        select(func.count(Conversation.id)).where(
            Conversation.org_id == SINGLE_TENANT_ORG_ID,
        ),
    )
    await upsert_demo_conversations(session)
    await session.commit()
    count_after_second = await session.scalar(
        select(func.count(Conversation.id)).where(
            Conversation.org_id == SINGLE_TENANT_ORG_ID,
        ),
    )
    assert count_after_first == count_after_second, (
        f"POL-02 idempotency: count drifted from {count_after_first} to "
        f"{count_after_second} between runs"
    )


def test_idempotent_first_user_name() -> None:
    """THREE-source seed (Additive Pitfall A): build_recipes(now) produces
    deterministic first_name() for index 0 across separate calls (different
    ``now`` values).

    This is a pure unit test on the recipe builder — no DB needed. If a
    regression drops any of the three seed calls (``Faker.seed`` /
    ``fake.seed_instance`` / ``random.seed``), the names will drift between
    runs and this test fails immediately.
    """
    recipes_a = build_recipes(datetime(2025, 1, 1, tzinfo=timezone.utc))
    recipes_b = build_recipes(datetime(2026, 5, 18, tzinfo=timezone.utc))
    assert recipes_a[0].user_name == recipes_b[0].user_name, (
        "Faker seed broken: first_name() differs across runs "
        f"({recipes_a[0].user_name!r} vs {recipes_b[0].user_name!r})"
    )


@pytest.mark.asyncio
async def test_outlier_at_index_4_is_cancel_nonexistent(
    session: AsyncSession,
) -> None:
    """RESEARCH Example 3 outlier: index 4 plants SCENARIO_CANCEL_NONEXISTENT
    (graceful CRM 404). Assert the conversation's turn has cancel_order tool
    call."""
    await upsert_demo_conversations(session)
    await session.commit()
    conv_id = uuid.uuid5(DEMO_NAMESPACE, "demo-conv-4")
    tool_call_rows = (
        await session.execute(
            select(ToolCall)
            .join(Turn, ToolCall.turn_id == Turn.id)
            .where(Turn.conversation_id == conv_id),
        )
    ).scalars().all()
    tool_names = {tc.tool_name for tc in tool_call_rows}
    assert "cancel_order" in tool_names, (
        f"D-02 outlier (index 4): expected cancel_order in tool_calls, "
        f"got {tool_names}"
    )


@pytest.mark.asyncio
async def test_turns_table_not_empty(session: AsyncSession) -> None:
    """Pitfall #3 contract: every conversation has >=1 Turn row
    (PersistRunHooks fired)."""
    await upsert_demo_conversations(session)
    await session.commit()
    conv_count = await session.scalar(
        select(func.count(Conversation.id)).where(
            Conversation.org_id == SINGLE_TENANT_ORG_ID,
        ),
    )
    turn_count = await session.scalar(
        select(func.count(Turn.id)).where(
            Turn.conversation_id.in_(
                select(Conversation.id).where(
                    Conversation.org_id == SINGLE_TENANT_ORG_ID,
                ),
            ),
        ),
    )
    assert conv_count is not None and turn_count is not None
    assert turn_count >= conv_count, (
        f"Pitfall #3: {conv_count} conversations but only {turn_count} turns "
        "- PersistRunHooks integration broken"
    )


def test_weekend_cluster_indices_use_search_product() -> None:
    """WARNING 2 fix: indices 31..34 plant SCENARIO_SEARCH_PRODUCT per D-02
    docstring.

    The if/elif ladder in build_recipes() must include an explicit
    weekend-cluster arm BEFORE the i%3==0 fallback; this test catches a
    regression where the arm is missing (the bug the checker found in the
    original plan).
    """
    recipes = build_recipes(datetime(2026, 5, 18, tzinfo=timezone.utc))
    for i in (31, 32, 33, 34):
        assert recipes[i].scenario is SCENARIO_SEARCH_PRODUCT, (
            f"D-02 weekend cluster: index {i} must plant "
            f"SCENARIO_SEARCH_PRODUCT, got {recipes[i].scenario.name}"
        )
