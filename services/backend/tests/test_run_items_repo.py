"""Phase 7.4 unit tests for RunItemRepo (Plan 02 output).

Covers:
- ROADMAP-7.4-1: bulk_insert + load_for_replay correctness for the 6 supported subtypes
- D-04: NotImplementedError for the 7 unsupported subtypes
- D-05: reasoning-id strip happens at LOAD time via SDK helper (verified by checking that
  project_for_persistence persists the RAW dict including the id field; the strip happens
  at replay time in build_input_for_run, NOT in the repo)
- ADR 0001: load_for_replay filters by org_id

Pattern: mirrors tests/test_persist_run_hooks.py (lines 20-179) for fixture setup +
drive-the-seam -> commit -> SELECT-and-assert assertion shape.
"""
from __future__ import annotations

import types
import uuid
from datetime import UTC, datetime, timedelta

import pytest
import pytest_asyncio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.persistence.base import SINGLE_TENANT_ORG_ID
from app.persistence.models.conversation import Conversation
from app.persistence.models.run_item import RunItem
from app.persistence.repos.run_items import (
    _UNSUPPORTED_ITEM_TYPES,
    RunItemRepo,
)


@pytest_asyncio.fixture
async def conversation(session: AsyncSession) -> Conversation:
    """A single seeded Conversation as the FK target for run_items.

    WR-02 fix: NO session.refresh(conv) — conv.id is valid after commit
    because conftest's sessionmaker uses expire_on_commit=False
    (services/backend/tests/conftest.py:146). The refresh adds an extra DB
    round-trip AND risks the asyncpg pool teardown race the conftest
    docstring at line 265-285 explicitly warns against.
    """
    conv = Conversation(
        user_name="TestUser",
        customer_id=uuid.UUID("00000000-0000-0000-0000-000000000999"),
        is_new_customer=True,
    )
    session.add(conv)
    await session.commit()
    return conv


def _fake_supported_item(item_type: str) -> types.SimpleNamespace:
    """Build a minimal SDK RunItem stub for the 6 supported subtypes.

    For dict-raw_item subtypes (tool_call_output_item, handoff_output_item),
    raw_item is a dict. For Pydantic-raw_item subtypes, raw_item is a stub
    exposing model_dump(mode='json') -> dict.
    """
    if item_type in ("tool_call_output_item", "handoff_output_item"):
        return types.SimpleNamespace(
            type=item_type,
            raw_item={
                "type": "function_call_output",
                "call_id": f"call_{item_type}",
                "output": "{}",
            },
        )
    # Pydantic-shaped raw_item: provide model_dump(mode='json').
    payload = {"type": item_type, "id": f"id_{item_type}"}
    return types.SimpleNamespace(
        type=item_type,
        raw_item=types.SimpleNamespace(
            model_dump=lambda mode=None, _p=payload: dict(_p),
        ),
    )


@pytest.mark.asyncio
async def test_bulk_insert_persists_rows_in_seq_order(
    session: AsyncSession,
    conversation: Conversation,
) -> None:
    """Three items inserted produce 3 rows with seq=[0,1,2] in order."""
    repo = RunItemRepo(session)
    items = [
        _fake_supported_item("message_output_item"),
        _fake_supported_item("tool_call_item"),
        _fake_supported_item("tool_call_output_item"),
    ]
    run_id = uuid.uuid4()
    inserted = await repo.bulk_insert(
        items=items,
        conversation_id=conversation.id,
        org_id=SINGLE_TENANT_ORG_ID,
        run_id=run_id,
    )
    assert inserted == 3

    rows = (await session.execute(
        select(RunItem).where(RunItem.run_id == run_id).order_by(RunItem.seq)
    )).scalars().all()
    assert [r.seq for r in rows] == [0, 1, 2]
    assert [r.item_type for r in rows] == [
        "message_output_item", "tool_call_item", "tool_call_output_item",
    ]

    # W5 fix: ALSO call load_for_replay and assert the returned list is in
    # (seq=0, seq=1, seq=2) order — catches the case where Postgres returns
    # same-timestamp rows in non-deterministic order without the seq tie-break.
    loaded = await repo.load_for_replay(
        conversation_id=conversation.id,
        org_id=SINGLE_TENANT_ORG_ID,
    )
    assert [r.seq for r in loaded] == [0, 1, 2]


@pytest.mark.asyncio
async def test_bulk_insert_with_empty_list_is_noop(
    session: AsyncSession,
    conversation: Conversation,
) -> None:
    """Empty items returns 0 and writes nothing."""
    repo = RunItemRepo(session)
    result = await repo.bulk_insert(
        items=[],
        conversation_id=conversation.id,
        org_id=SINGLE_TENANT_ORG_ID,
        run_id=uuid.uuid4(),
    )
    assert result == 0
    rows = (await session.execute(select(RunItem))).scalars().all()
    assert rows == []


@pytest.mark.asyncio
async def test_bulk_insert_persists_each_supported_subtype(
    session: AsyncSession,
    conversation: Conversation,
) -> None:
    """All 6 D-04 supported subtypes round-trip through the repo."""
    repo = RunItemRepo(session)
    supported = [
        "message_output_item", "tool_call_item", "tool_call_output_item",
        "handoff_call_item", "handoff_output_item", "reasoning_item",
    ]
    items = [_fake_supported_item(t) for t in supported]
    await repo.bulk_insert(
        items=items,
        conversation_id=conversation.id,
        org_id=SINGLE_TENANT_ORG_ID,
        run_id=uuid.uuid4(),
    )
    rows = (await session.execute(
        select(RunItem).order_by(RunItem.seq)
    )).scalars().all()
    assert {r.item_type for r in rows} == set(supported)


@pytest.mark.asyncio
async def test_load_for_replay_filters_by_org_id(
    session: AsyncSession,
    conversation: Conversation,
) -> None:
    """ADR 0001: only matching-org_id rows returned."""
    other_org = uuid.UUID("99999999-9999-9999-9999-999999999999")
    repo = RunItemRepo(session)
    # Insert 2 rows under SINGLE_TENANT_ORG_ID
    await repo.bulk_insert(
        items=[_fake_supported_item("message_output_item")] * 2,
        conversation_id=conversation.id,
        org_id=SINGLE_TENANT_ORG_ID,
        run_id=uuid.uuid4(),
    )
    # Insert 1 row under other_org
    await repo.bulk_insert(
        items=[_fake_supported_item("message_output_item")],
        conversation_id=conversation.id,
        org_id=other_org,
        run_id=uuid.uuid4(),
    )
    loaded = await repo.load_for_replay(
        conversation_id=conversation.id,
        org_id=SINGLE_TENANT_ORG_ID,
    )
    assert len(loaded) == 2
    assert all(r.org_id == SINGLE_TENANT_ORG_ID for r in loaded)


@pytest.mark.asyncio
async def test_load_for_replay_orders_by_created_at_then_seq(
    session: AsyncSession,
    conversation: Conversation,
) -> None:
    """Rows from earlier runs come first; within a run, seq order."""
    repo = RunItemRepo(session)
    run_a = uuid.uuid4()
    run_b = uuid.uuid4()
    # Insert run_a first (2 items)
    await repo.bulk_insert(
        items=[
            _fake_supported_item("message_output_item"),
            _fake_supported_item("tool_call_item"),
        ],
        conversation_id=conversation.id,
        org_id=SINGLE_TENANT_ORG_ID,
        run_id=run_a,
    )
    # Backdate run_a rows so the (created_at, seq) ordering is deterministic
    # against the much-faster-than-clock-tick run_b insert.
    earlier = datetime.now(UTC) - timedelta(seconds=60)
    run_a_rows = (await session.execute(
        select(RunItem).where(RunItem.run_id == run_a)
    )).scalars().all()
    for r in run_a_rows:
        r.created_at = earlier
    await session.commit()
    # Insert run_b (1 item)
    await repo.bulk_insert(
        items=[_fake_supported_item("message_output_item")],
        conversation_id=conversation.id,
        org_id=SINGLE_TENANT_ORG_ID,
        run_id=run_b,
    )
    loaded = await repo.load_for_replay(
        conversation_id=conversation.id,
        org_id=SINGLE_TENANT_ORG_ID,
    )
    # 2 from run_a (older) come before 1 from run_b
    assert [r.run_id for r in loaded] == [run_a, run_a, run_b]
    # Within run_a, seq order
    assert [r.seq for r in loaded[:2]] == [0, 1]


def test_project_raises_notimplemented_for_unsupported_subtypes() -> None:
    """D-04: each of the 7 unsupported subtypes raises with the verbatim message."""
    repo = RunItemRepo(db=None)  # type: ignore[arg-type]  # repo is stateless for project_for_persistence
    for subtype in _UNSUPPORTED_ITEM_TYPES:
        stub = types.SimpleNamespace(type=subtype, raw_item=None)
        with pytest.raises(NotImplementedError) as exc_info:
            repo.project_for_persistence(stub)
        msg = str(exc_info.value)
        assert "Phase 7.4 YAGNI" in msg, f"missing YAGNI marker for {subtype}: {msg}"
        assert subtype in msg, f"missing subtype name in message: {msg}"
        fork_hint = (
            "services/backend/app/persistence/repos/run_items.py"
            ":project_for_persistence"
        )
        assert fork_hint in msg, (
            f"missing fork-extension hint for {subtype}: {msg}"
        )


@pytest.mark.asyncio
async def test_bulk_insert_skips_unsupported_subtypes_in_mixed_batch(
    session: AsyncSession,
    conversation: Conversation,
) -> None:
    """CR-04 fix regression: bulk_insert must skip unsupported subtypes rather
    than aborting the whole batch.

    Pre-CR-04 behaviour: a single unsupported item raised mid-loop, abandoning
    every row already projected — a "successful" run on the wire produced ZERO
    persisted run_items, and the next turn replayed nothing (silent context loss).

    Post-CR-04 behaviour: unsupported subtypes are skipped + counted via
    phase74_input_shape_violations_total{reason="yagni_persist_skipped:<type>"};
    supported items in the same batch persist successfully and seq numbers stay
    contiguous because we only increment seq for kept rows.
    """
    from prometheus_client import REGISTRY

    repo = RunItemRepo(session)
    # Mix supported + unsupported subtypes in one batch. The unsupported one
    # in the MIDDLE is the worst-case: pre-fix it would have committed nothing
    # (the first supported row was already in `rows` but execute() never fired).
    unsupported_subtype = "mcp_list_tools_item"
    items = [
        _fake_supported_item("message_output_item"),         # seq=0, kept
        types.SimpleNamespace(type=unsupported_subtype, raw_item=None),  # skipped
        _fake_supported_item("tool_call_item"),              # seq=1, kept
        _fake_supported_item("tool_call_output_item"),       # seq=2, kept
    ]

    counter_label = f"yagni_persist_skipped:{unsupported_subtype}"
    before = REGISTRY.get_sample_value(
        "phase74_input_shape_violations_total",
        {"reason": counter_label},
    ) or 0.0

    run_id = uuid.uuid4()
    inserted = await repo.bulk_insert(
        items=items,
        conversation_id=conversation.id,
        org_id=SINGLE_TENANT_ORG_ID,
        run_id=run_id,
    )

    # 3 supported items kept, 1 unsupported skipped
    assert inserted == 3, (
        f"expected 3 rows inserted (1 unsupported skipped); got {inserted}"
    )

    rows = (await session.execute(
        select(RunItem).where(RunItem.run_id == run_id).order_by(RunItem.seq)
    )).scalars().all()
    # Persisted seq is contiguous 0,1,2 across the supported items only.
    assert [r.seq for r in rows] == [0, 1, 2]
    assert [r.item_type for r in rows] == [
        "message_output_item", "tool_call_item", "tool_call_output_item",
    ]

    # Counter incremented exactly once for the skipped subtype.
    after = REGISTRY.get_sample_value(
        "phase74_input_shape_violations_total",
        {"reason": counter_label},
    ) or 0.0
    assert after == before + 1, (
        f"phase74_input_shape_violations_total{{reason={counter_label!r}}} "
        f"did not increment by 1; before={before}, after={after}"
    )


@pytest.mark.asyncio
async def test_bulk_insert_all_unsupported_returns_zero_no_insert(
    session: AsyncSession,
    conversation: Conversation,
) -> None:
    """CR-04 edge case: a batch of ONLY unsupported subtypes returns 0 and
    does NOT issue an empty INSERT (which Postgres would reject)."""
    repo = RunItemRepo(session)
    items = [
        types.SimpleNamespace(type="mcp_list_tools_item", raw_item=None),
        types.SimpleNamespace(type="compaction_item", raw_item=None),
    ]
    inserted = await repo.bulk_insert(
        items=items,
        conversation_id=conversation.id,
        org_id=SINGLE_TENANT_ORG_ID,
        run_id=uuid.uuid4(),
    )
    assert inserted == 0
    rows = (await session.execute(select(RunItem))).scalars().all()
    assert rows == []


def test_project_returns_dict_for_dict_raw_item() -> None:
    """tool_call_output_item / handoff_output_item carry raw_item as dict already."""
    repo = RunItemRepo(db=None)  # type: ignore[arg-type]
    stub = types.SimpleNamespace(
        type="tool_call_output_item",
        raw_item={"type": "function_call_output", "call_id": "call_1", "output": "{}"},
    )
    result = repo.project_for_persistence(stub)
    assert result == {"type": "function_call_output", "call_id": "call_1", "output": "{}"}
    # Defensive copy: mutating the returned dict must not mutate raw_item
    result["call_id"] = "call_2"
    assert stub.raw_item["call_id"] == "call_1"


def test_project_returns_model_dump_for_pydantic_raw_item() -> None:
    """message_output_item / tool_call_item / etc. carry raw_item as Pydantic model."""
    repo = RunItemRepo(db=None)  # type: ignore[arg-type]
    stub = types.SimpleNamespace(
        type="message_output_item",
        raw_item=types.SimpleNamespace(
            model_dump=lambda mode=None: {"type": "message", "id": "msg_1"},
        ),
    )
    result = repo.project_for_persistence(stub)
    assert result == {"type": "message", "id": "msg_1"}


@pytest.mark.asyncio
async def test_load_for_replay_drops_orphan_function_calls(
    session: AsyncSession,
    conversation: Conversation,
) -> None:
    """BLOCKER #4(b) fix: orphan function_call_item (no paired
    function_call_output_item) is dropped from the replay payload via the
    `drop_orphan_function_calls` SDK helper invoked in build_input_for_run.

    This test verifies the helper's invariant on real persisted rows:
    load_for_replay returns the rows; passing them through
    `drop_orphan_function_calls(run_items_to_input_items(rows, ...))`
    eliminates the orphan tool-call dict before it would be sent to OpenAI.
    Mitigates AI-SPEC §6 G2 (orphan-call drop) — referenced by Plan 02
    threat-model row T-7.4-OBS-01-NARROWING and Plan 03 build_input_for_run
    step 5a.
    """
    from agents.run_internal.items import (
        drop_orphan_function_calls,
        run_items_to_input_items,
    )

    repo = RunItemRepo(session)
    # Insert a function_call_item WITHOUT its paired function_call_output_item.
    orphan_call = types.SimpleNamespace(
        type="tool_call_item",
        raw_item={
            "type": "function_call",
            "call_id": "call_orphan_1",
            "name": "search_products",
            "arguments": '{"query":"test"}',
        },
    )
    # Insert one paired (call + output) for contrast — this pair must SURVIVE.
    paired_call = types.SimpleNamespace(
        type="tool_call_item",
        raw_item={
            "type": "function_call",
            "call_id": "call_paired_2",
            "name": "search_products",
            "arguments": '{"query":"paired"}',
        },
    )
    paired_output = types.SimpleNamespace(
        type="tool_call_output_item",
        raw_item={
            "type": "function_call_output",
            "call_id": "call_paired_2",
            "output": '{"results":[]}',
        },
    )
    await repo.bulk_insert(
        items=[orphan_call, paired_call, paired_output],
        conversation_id=conversation.id,
        org_id=SINGLE_TENANT_ORG_ID,
        run_id=uuid.uuid4(),
    )

    rows = await repo.load_for_replay(
        conversation_id=conversation.id,
        org_id=SINGLE_TENANT_ORG_ID,
    )
    assert len(rows) == 3, "all 3 rows persisted (drop happens at REPLAY time)"

    # Project to input shape, then apply the orphan-drop helper.
    # The SDK helper run_items_to_input_items expects objects with .type +
    # .raw_item attributes (NOT bare dicts). Wrap each ORM row's persisted
    # payload into the shape the SDK expects.
    row_stubs = [
        types.SimpleNamespace(type=r.item_type, raw_item=r.item_payload)
        for r in rows
    ]
    input_items = run_items_to_input_items(
        row_stubs,
        reasoning_item_id_policy="omit",
    )
    pruned = drop_orphan_function_calls(input_items)

    # The orphan call_orphan_1 is dropped; the paired call+output survive.
    call_ids = {item.get("call_id") for item in pruned if "call_id" in item}
    assert "call_orphan_1" not in call_ids, "orphan function_call should be dropped"
    assert "call_paired_2" in call_ids, "paired function_call must survive"
    assert len(pruned) < len(input_items), "drop must reduce the input list"


@pytest.mark.asyncio
async def test_reasoning_item_id_stripped_on_replay(
    session: AsyncSession,
    conversation: Conversation,
) -> None:
    """BLOCKER #5 fix: D-05 / AI-SPEC §3 Pitfall #2 / SDK issue #2063 —
    reasoning_item.id (`rs_*`) is non-portable across Responses API
    instances. The repo persists raw payload (including id) for forensics,
    but the LOAD-time projection via `run_items_to_input_items(rows,
    reasoning_item_id_policy='omit')` MUST strip the id before it is
    passed back as `input=` to the SDK runner.

    This is the ONLY test that proves D-05 actually works end-to-end.
    Without it, the planner-level claim "reasoning ids stripped at replay
    time" has zero verification.
    """
    from agents.run_internal.items import run_items_to_input_items

    repo = RunItemRepo(session)
    reasoning_stub = types.SimpleNamespace(
        type="reasoning_item",
        raw_item=types.SimpleNamespace(
            model_dump=lambda mode=None: {
                "type": "reasoning",
                "id": "rs_test_1234",  # non-portable id — must be stripped
                "summary": [{"text": "thought"}],
            },
        ),
    )
    await repo.bulk_insert(
        items=[reasoning_stub],
        conversation_id=conversation.id,
        org_id=SINGLE_TENANT_ORG_ID,
        run_id=uuid.uuid4(),
    )

    rows = await repo.load_for_replay(
        conversation_id=conversation.id,
        org_id=SINGLE_TENANT_ORG_ID,
    )
    assert len(rows) == 1
    # Persisted row STILL has the id (forensic fidelity per D-12).
    assert rows[0].item_payload.get("id") == "rs_test_1234"

    # But the projected input list must NOT contain the id.
    # Wrap the ORM row into the shape the SDK helper expects.
    row_stubs = [
        types.SimpleNamespace(type=r.item_type, raw_item=r.item_payload)
        for r in rows
    ]
    input_items = run_items_to_input_items(
        row_stubs,
        reasoning_item_id_policy="omit",
    )
    for item in input_items:
        assert item.get("id") != "rs_test_1234", (
            "reasoning_item.id must be stripped at REPLAY time per D-05 "
            "(SDK issue #2063 / AI-SPEC §3 Pitfall #2)"
        )
    assert "rs_test_1234" not in str(input_items), (
        "rs_test_1234 must not appear anywhere in the replay payload"
    )
