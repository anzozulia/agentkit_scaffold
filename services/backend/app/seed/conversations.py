"""Demo conversation seeder — POL-01 + POL-02 (Phase 8).

Seeds 55 Ukrainian-locale conversations across the last 30 days through the
MOCK_LLM=1 ChatKit + Agents pipeline so admin observability sees realistic
turn/tool_call shapes, the Grafana Postgres-backed panels populate immediately,
and Pitfall #17 (fake-looking flat seed) is mitigated by planted outliers.

D-01 IDEMPOTENCY (POL-02)
=========================
Conversation IDs are deterministic UUID5(DEMO_NAMESPACE, "demo-conv-{i}") for
i in [0, 55). Re-running ``make seed-conversations`` UPSERTS each row:
  - Found by id -> DELETE existing children (tool_calls, run_items, turns,
    chatkit_items, chatkit_threads) THEN DELETE conversation row.
  - Always re-INSERT fresh.
Faker uses the THREE-source seed pattern (services/crm/app/seed/run.py:40-43):
  Faker.seed(SEED) + fake.seed_instance(SEED) + random.seed(SEED) - the
  random.* call is required because random.choices/random.sample doesn't
  honour Faker's RNG (CRM Additive Pitfall A).

D-02 OUTLIERS (POL-01, Pitfall #17)
===================================
Planted at fixed indices to make the seed obviously real (not flat):
  i=4   -> SCENARIO_CANCEL_NONEXISTENT (graceful CRM 404 path)
  i=7   -> SCENARIO_LONG_MULTI_TURN (4 tool calls; long assistant text)
  i=12  -> SCENARIO_ATTACHMENT (zero tool calls; attachment-like flow)
  i=17  -> SCENARIO_SLOW_TOOL (2s jitter feeds latency-histogram tail)
  i=23  -> SCENARIO_RETURN_INITIATE (multi-step)
  i=31..34 -> SCENARIO_SEARCH_PRODUCT in a weekend cluster (Sat/Sun)
  every other index -> rotating choice from order-status / search-product

WARNING 2 fix: the if/elif ladder in ``build_recipes()`` has an explicit
weekend-cluster arm matching indices {31, 32, 33, 34} BEFORE the i%3==0
fallback (33 satisfies both predicates; the explicit weekend-cluster arm
locks D-02 in place).
``test_weekend_cluster_indices_use_search_product`` enforces this contract.

D-03 TIME DISTRIBUTION (POL-01)
===============================
``started_at`` distributed across last 30 days, weighted toward business hours
(9-18 weekdays) with deliberate weekend cluster at indices 31-34. Pitfall #17:
flat line is the failure mode.

The MOCK_LLM pipeline fires PersistRunHooks which writes Turn rows with
``started_at=datetime.now(UTC)`` — i.e. all NOW. After the scenario runs,
this module BACKDATES the Turn + ToolCall + Conversation rows so their
absolute timestamps reflect the historical distribution (relative durations
preserved). Grafana's 30-day panels therefore populate immediately.

D-04 DEPENDENCY ORDER
======================
This seeder REQUIRES:
  1. CRM seeded (``make seed-crm``) - scenarios reference tool calls but the
     mock pipeline never actually hits CRM; nevertheless the customer_id
     populated below is constant SEED_CUSTOMER_ID so admin "New customer"
     badge stays consistent.
  2. Admin + agents seeded (``make seed-admin && make seed-agents``).
  3. MOCK_LLM=1 in the backend container's environment for the duration of
     the seed run. ``make seed-conversations`` sets it via
     ``-e MOCK_LLM=1`` per ``docker compose exec``.

D-05 ORG_ID INVARIANT (ADR 0001)
=================================
Every seeded Conversation row carries ``org_id=SINGLE_TENANT_ORG_ID``. The
repository-side org_id filter (Phase 6 D-49) sees these rows correctly.

Security: no real PII (faker ``uk_UA`` only). FORK_CHECKLIST §3 truncates
this table post-fork.
"""
from __future__ import annotations

import random
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

from faker import Faker
from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.hooks import PersistRunHooks
from app.auth.user_session import UserSession
from app.chatkit.context import AgentKitContext
from app.mock_llm.scenarios import (
    SCENARIO_ATTACHMENT,
    SCENARIO_CANCEL_NONEXISTENT,
    SCENARIO_LONG_MULTI_TURN,
    SCENARIO_ORDER_STATUS,
    SCENARIO_RETURN_INITIATE,
    SCENARIO_SEARCH_PRODUCT,
    SCENARIO_SLOW_TOOL,
)
from app.mock_llm.streamer import MockScenario, mock_run_streamed
from app.persistence.base import SINGLE_TENANT_ORG_ID
from app.persistence.models.chatkit_item import ChatKitItem
from app.persistence.models.chatkit_thread import ChatKitThread
from app.persistence.models.conversation import Conversation
from app.persistence.models.run_item import RunItem
from app.persistence.models.tool_call import ToolCall
from app.persistence.models.turn import Turn
from app.pubsub.bus import ConversationBus

# Locked seed constants. Mirrors services/crm/app/seed/run.py:34 (SEED = 42).
FAKER_SEED = 42

# >=50 per POL-01; 55 leaves a 10% headroom over the floor.
CONVERSATION_COUNT = 55

# Stable UUID namespace for uuid5 derivation of conversation ids. The literal
# value ("d3e") = "demo" to make grep-trailers easy. NEVER change without
# coordinating the POL-02 idempotency story (every fork would resync ids).
DEMO_NAMESPACE = uuid.UUID("00000000-0000-0000-0000-000000000d3e")

# Stable seeded customer_id. Phase 7.3 made conversations.customer_id NOT NULL
# (D-15); the demo seed does not consult the CRM (Mock pipeline never hits it),
# so we pick a single sentinel customer_id and reuse it across every row.
# Forks that want per-conversation customer_id linkage can swap this for a
# round-robin over the CRM customers table.
SEED_CUSTOMER_ID = uuid.UUID("00000000-0000-0000-0000-000000000111")

# Agent name recorded in Turn.agent_name. Matches the AgentFactory mono path
# (services/backend/app/agents/factory.py:95) so admin REST aggregations
# (e.g. Turn.agent_name group-bys) look identical to live production data.
SEED_AGENT_NAME = "SupportAgent"


@dataclass(frozen=True, slots=True)
class SeedRecipe:
    """Per-conversation seed spec — what to mint, when, and how.

    Attributes:
        index: 0..CONVERSATION_COUNT-1; drives both the deterministic
            ``conv_id`` (uuid5) and the outlier-planting if/elif ladder.
        started_at: historical Conversation.started_at; the seeder backdates
            Turn + ToolCall rows relative to this timestamp.
        user_name: Faker ``uk_UA`` first name. Deterministic per ``index``
            once the THREE-source seed is set.
        scenario: MockScenario the MOCK_LLM pipeline replays for this row.
    """

    index: int
    started_at: datetime
    user_name: str
    scenario: MockScenario


def build_recipes(now: datetime) -> list[SeedRecipe]:
    """Generate the deterministic recipe list (CRM Additive Pitfall A mitigation).

    THREE-source seed call: Faker.seed (class-level) +
    fake.seed_instance (instance-level) + random.seed (stdlib for the
    business-hours arithmetic below in case future revisions add
    ``random.choices`` outlier planting). Dropping any one of the three
    re-introduces drift between runs and breaks POL-02 idempotency.
    """
    Faker.seed(FAKER_SEED)
    fake = Faker(["uk_UA"])
    fake.seed_instance(FAKER_SEED)
    random.seed(FAKER_SEED)

    recipes: list[SeedRecipe] = []
    for i in range(CONVERSATION_COUNT):
        # Time distribution — deliberately weighted toward business hours +
        # weekend cluster at 31..34.
        if i in (31, 32, 33, 34):
            # Weekend cluster — Sat/Sun afternoons.
            days_ago = 6 + (i - 31) * 7
            hour = 11 + (i % 4)
        else:
            days_ago = (i * 31) % 30          # spread; deterministic
            hour = 9 + (i % 9)                # 9-17 business hours
        started_at = now - timedelta(days=days_ago, hours=hour)

        # Outlier planting (RESEARCH Example 3 indices). Order matters: the
        # weekend-cluster check (31..34) must precede the ``i % 3 == 0``
        # fallback because 33 satisfies both predicates; the docstring (D-02)
        # locks the weekend cluster to SCENARIO_SEARCH_PRODUCT.
        if i == 4:
            scenario: MockScenario = SCENARIO_CANCEL_NONEXISTENT
        elif i == 7:
            scenario = SCENARIO_LONG_MULTI_TURN
        elif i == 12:
            scenario = SCENARIO_ATTACHMENT
        elif i == 17:
            scenario = SCENARIO_SLOW_TOOL
        elif i == 23:
            scenario = SCENARIO_RETURN_INITIATE
        elif i in (31, 32, 33, 34):
            # WARNING 2 fix: explicit weekend-cluster arm BEFORE the
            # ``i % 3 == 0`` fallback (33 satisfies both predicates).
            scenario = SCENARIO_SEARCH_PRODUCT
        elif i % 3 == 0:
            scenario = SCENARIO_SEARCH_PRODUCT
        else:
            scenario = SCENARIO_ORDER_STATUS

        recipes.append(
            SeedRecipe(
                index=i,
                started_at=started_at,
                user_name=fake.first_name(),
                scenario=scenario,
            ),
        )
    return recipes


async def upsert_demo_conversations(session: AsyncSession) -> None:
    """Idempotent upsert: delete-then-recreate every recipe.

    For each recipe:
      1. Compute deterministic conv_id via uuid5(DEMO_NAMESPACE, "demo-conv-{i}").
      2. DELETE child rows in FK-reverse order, then DELETE the conversation.
      3. INSERT Conversation row with frozen started_at, SINGLE_TENANT_ORG_ID,
         and the constant SEED_CUSTOMER_ID.
      4. Drive the MOCK_LLM scenario to mint Turn + ToolCall via PersistRunHooks.
      5. BACKDATE the Turn + ToolCall rows so their absolute timestamps reflect
         ``recipe.started_at`` (relative durations preserved).
      6. flush() so the next recipe's queries see fresh state.

    The caller (``app/seed/run.py::_run_conversations``) owns ``session.commit()``.
    Per-recipe flush keeps the working set small and lets a failure on one
    recipe surface immediately rather than masking inside a 55-row commit.
    """
    now = datetime.now(UTC)
    recipes = build_recipes(now)

    for recipe in recipes:
        conv_id = uuid.uuid5(DEMO_NAMESPACE, f"demo-conv-{recipe.index}")
        await _delete_if_exists(session, conv_id)
        await _insert_conversation_row(session, conv_id, recipe)
        await _drive_mock_scenario(session, conv_id, recipe)
        await _backdate_rows(session, conv_id, recipe)
        await session.flush()
        print(
            f"[seed-conversations] upserted {recipe.index}: "
            f"{recipe.user_name} @ {recipe.started_at.isoformat()} "
            f"({recipe.scenario.name})",
        )


async def _delete_if_exists(session: AsyncSession, conv_id: uuid.UUID) -> None:
    """FK-reverse delete: tool_calls -> run_items -> turns -> chatkit_items ->
    chatkit_threads -> conversation.

    No-op if no rows match. ``session.execute(delete(...))`` is safe to call on
    empty selectors — Postgres returns rowcount=0 and the statement succeeds.
    """
    # tool_calls: FK to turns.id; turn_ids resolved via subquery
    turn_id_subq = select(Turn.id).where(Turn.conversation_id == conv_id)
    await session.execute(delete(ToolCall).where(ToolCall.turn_id.in_(turn_id_subq)))

    # run_items: FK to conversations.id (Phase 7.4 replay store)
    await session.execute(delete(RunItem).where(RunItem.conversation_id == conv_id))

    # turns: FK to conversations.id
    await session.execute(delete(Turn).where(Turn.conversation_id == conv_id))

    # chatkit_items: FK to chatkit_threads.id (==str(conv.id) by ARCHITECTURE
    # §3.5). The mock pipeline does NOT mint chatkit_items (no ChatKitServer
    # round-trip), but be defensive in case a fork extends the seeder.
    thread_id_str = str(conv_id)
    await session.execute(
        delete(ChatKitItem).where(ChatKitItem.thread_id == thread_id_str),
    )
    await session.execute(
        delete(ChatKitThread).where(ChatKitThread.id == thread_id_str),
    )

    # conversation
    await session.execute(delete(Conversation).where(Conversation.id == conv_id))
    await session.flush()


async def _insert_conversation_row(
    session: AsyncSession,
    conv_id: uuid.UUID,
    recipe: SeedRecipe,
) -> None:
    """Insert the Conversation row with frozen timestamps + ADR 0001 org_id.

    Phase 7.3 made ``customer_id`` + ``is_new_customer`` NOT NULL. Populate
    with ``SEED_CUSTOMER_ID`` + ``True`` so the row passes constraints
    without consulting the CRM (MOCK_LLM pipeline doesn't hit it).
    """
    conv = Conversation(
        id=conv_id,
        org_id=SINGLE_TENANT_ORG_ID,
        user_name=recipe.user_name,
        customer_id=SEED_CUSTOMER_ID,
        is_new_customer=True,
        created_at=recipe.started_at,
        last_activity_at=recipe.started_at,
    )
    session.add(conv)
    await session.flush()


async def _drive_mock_scenario(
    session: AsyncSession,
    conv_id: uuid.UUID,
    recipe: SeedRecipe,
) -> None:
    """Run the MOCK_LLM pipeline so PersistRunHooks writes Turn + ToolCall rows.

    Builds an ``AgentKitContext`` bound to the session + a synthetic
    ``UserSession`` for ``conv_id``, constructs ``PersistRunHooks``, calls
    ``mock_run_streamed`` with the recipe's scenario, then drains
    ``stream_events()`` to fire all hook callbacks.

    Hook contract enforced by Plan 03's
    ``tests/integration/test_mock_llm_streamer.py``: this call produces >=1
    Turn row (and >=1 ToolCall row for scenarios with non-empty tool_calls).
    """
    # WR-02 (Phase 8 gap closure): iat is bound to the conversation's
    # backdated start time (recipe.started_at), not wall-clock now. PersistRunHooks
    # currently does not read user_session.iat, but the seeder backdates
    # Turn.started_at to recipe.started_at; future telemetry that reads
    # (iat - started_at) for session-age deltas would otherwise see 30-day
    # offsets on day-1 metrics. exp = iat + 3600 preserves the existing
    # 1-hour TTL semantic.
    session_iat = int(recipe.started_at.timestamp())
    user_session = UserSession(
        conversation_id=conv_id,
        user_name=recipe.user_name,
        iat=session_iat,
        exp=session_iat + 3600,
    )
    # PersistRunHooks reads only ``db_session`` / ``user_session.conversation_id`` /
    # ``bus`` (verified in app/agents/hooks.py). The ``request`` and ``crm`` fields
    # are unused on the seed path; the SimpleNamespace stubs satisfy the dataclass
    # constructor and never get touched. ``# type: ignore[arg-type]`` per field
    # keeps the load-bearing typed fields (db_session, user_session, bus) strictly
    # checked while allowing the unused stubs through. Mirrors
    # ``tests/integration/test_mock_llm_streamer.py::_build_agent_kit_context``.
    agent_context = AgentKitContext(
        request=SimpleNamespace(),  # type: ignore[arg-type]
        db_session=session,
        user_session=user_session,
        customer_id=SEED_CUSTOMER_ID,
        bus=ConversationBus(),
        crm=SimpleNamespace(),  # type: ignore[arg-type]
    )
    hooks = PersistRunHooks(agent_context)

    # Minimal agent stub — PersistRunHooks reads only ``.name`` and ``.model``.
    # Mirrors Plan 03's test_mock_llm_streamer.py::_build_stub_agent shape
    # (free-standing SimpleNamespace with the same two attributes).
    agent_stub = SimpleNamespace(name=SEED_AGENT_NAME, model="gpt-5.4")
    run_config_stub = SimpleNamespace()  # MOCK_LLM streamer doesn't introspect

    result = mock_run_streamed(
        agent_stub,
        [],
        context=agent_context,
        run_config=run_config_stub,
        hooks=hooks,
        max_turns=10,
        scenario=recipe.scenario,
    )
    async for _ in result.stream_events():
        pass


async def _backdate_rows(
    session: AsyncSession,
    conv_id: uuid.UUID,
    recipe: SeedRecipe,
) -> None:
    """Shift Turn + ToolCall absolute timestamps to ``recipe.started_at``.

    PersistRunHooks uses ``datetime.now(UTC)`` for every Turn/ToolCall row;
    without backdating, all 55 conversations would have their Turn rows
    timestamped NOW and Grafana's 30-day distribution panels would be flat.

    Strategy: find the earliest Turn.started_at recorded by the hooks
    (call it ``hook_t0``), compute ``delta = hook_t0 - recipe.started_at``,
    then subtract ``delta`` from EVERY Turn + ToolCall row in this
    conversation (and the Conversation.last_activity_at field bumped by
    on_agent_end). Relative durations stay exact; absolute timestamps move.
    """
    await session.flush()  # ensure hook writes are visible to our SELECT

    earliest_turn_t0 = await session.scalar(
        select(Turn.started_at).where(Turn.conversation_id == conv_id)
        .order_by(Turn.started_at.asc()).limit(1),
    )
    if earliest_turn_t0 is None:
        # Defensive: no Turn rows minted (would mean the hook contract broke
        # for this scenario). Leave the Conversation.last_activity_at frozen
        # at recipe.started_at (already set on INSERT) and bail.
        return
    delta = earliest_turn_t0 - recipe.started_at

    # Backdate Turn.started_at + completed_at
    await session.execute(
        update(Turn)
        .where(Turn.conversation_id == conv_id)
        .values(
            started_at=Turn.started_at - delta,
            completed_at=Turn.completed_at - delta,
        ),
    )

    # Backdate ToolCall.started_at + completed_at (only this conv's tool_calls
    # via turn_id subquery)
    turn_id_subq = select(Turn.id).where(Turn.conversation_id == conv_id)
    await session.execute(
        update(ToolCall)
        .where(ToolCall.turn_id.in_(turn_id_subq))
        .values(
            started_at=ToolCall.started_at - delta,
            completed_at=ToolCall.completed_at - delta,
        ),
    )

    # Backdate Conversation.last_activity_at (bumped by on_agent_end to NOW).
    # Use the latest turn completed_at after the shift so admin REST sees a
    # value consistent with the underlying turns. created_at was already set
    # to recipe.started_at on INSERT — leave it.
    latest_completed_at = await session.scalar(
        select(Turn.completed_at).where(Turn.conversation_id == conv_id)
        .order_by(Turn.completed_at.desc()).limit(1),
    )
    if latest_completed_at is not None:
        await session.execute(
            update(Conversation)
            .where(Conversation.id == conv_id)
            .values(last_activity_at=latest_completed_at),
        )
