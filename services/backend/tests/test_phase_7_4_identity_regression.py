"""Phase 7.4 ROADMAP success criterion 6 — Phase 7.3 identity binding still holds
under richer replayed history.

Asserts that:
1. Every run_items.item_payload JSONB dict carries NO key from
   _FORBIDDEN_TOOL_ARG_FIELDS (the Phase 7.3 D-12 / D-14 set).
2. The assembled input= list (after run_items_to_input_items projection) bytes
   contain NO forbidden substring values.

Pattern: mirrors tests/test_phase_7_3_identity_e2e.py:56-64 + 285-299 (forbidden-
substring sweep). The frozenset is duplicated INLINE per RESEARCH §"Existing
forbidden-substring sweep test" (Phase 8 will extract to a shared fixture
file per AI-SPEC §5 Open Item (c)).
"""
from __future__ import annotations

import json
import types
import uuid
from unittest.mock import MagicMock

import pytest
import pytest_asyncio
from agents.run_internal.items import run_items_to_input_items
from sqlalchemy.ext.asyncio import AsyncSession

from app.chatkit.context import AgentKitContext
from app.chatkit.server import build_input_for_run
from app.persistence.base import SINGLE_TENANT_ORG_ID
from app.persistence.models.conversation import Conversation
from app.persistence.repos.run_items import RunItemRepo

# COPY VERBATIM from tests/test_phase_7_3_identity_e2e.py:56-64.
# Phase 8 will extract to tests/fixtures/identity_binding_forbidden_substrings.json
# per AI-SPEC §5 Open Item (c). Inline duplication is the safe fallback for v1.
_FORBIDDEN_TOOL_ARG_FIELDS = frozenset({
    "customer_id",
    "customer_name",
    "user_id",
    "user_name",
})


def _fake_function_call_item(call_id: str = "call_1") -> types.SimpleNamespace:
    """Build a minimal SDK ToolCallItem stub with realistic arguments JSON."""
    return types.SimpleNamespace(
        type="tool_call_item",
        raw_item=types.SimpleNamespace(
            model_dump=lambda mode=None: {
                "id": f"fc_{call_id}",
                "type": "function_call",
                "call_id": call_id,
                "name": "search_products",
                "arguments": '{"max_results": 3, "category": "electronics"}',
                "status": "completed",
            },
        ),
    )


@pytest_asyncio.fixture
async def conversation(session: AsyncSession) -> Conversation:
    """Seeded Conversation as the FK target.

    WR-02 fix: NO session.refresh(conv) — conv.id is valid after commit
    because conftest's sessionmaker uses expire_on_commit=False
    (services/backend/tests/conftest.py:146). The refresh adds an extra DB
    round-trip AND risks the asyncpg pool teardown race the conftest
    docstring at line 265-285 explicitly warns against.
    """
    conv = Conversation(
        user_name="IdentityTester",
        customer_id=uuid.UUID("00000000-0000-0000-0000-000000000999"),
        is_new_customer=True,
    )
    session.add(conv)
    await session.commit()
    return conv


@pytest.mark.asyncio
async def test_run_items_payload_contains_no_forbidden_identity_fields(
    session: AsyncSession,
    conversation: Conversation,
) -> None:
    """ROADMAP-7.4-6: Phase 7.3 identity binding holds under run_items replay store."""
    repo = RunItemRepo(session)
    # Insert 3 function_call_item rows simulating a 3-turn tool-using conversation.
    items = [_fake_function_call_item(f"call_{i}") for i in range(3)]
    await repo.bulk_insert(
        items=items,
        conversation_id=conversation.id,
        org_id=SINGLE_TENANT_ORG_ID,
        run_id=uuid.uuid4(),
    )

    loaded = await repo.load_for_replay(
        conversation_id=conversation.id,
        org_id=SINGLE_TENANT_ORG_ID,
    )
    assert len(loaded) == 3, "non-vacuous coverage requires >= 1 run_item row"

    # (a) Sweep run_items.item_payload — the persisted JSONB dicts.
    for row in loaded:
        payload = row.item_payload
        assert isinstance(payload, dict), f"item_payload not a dict: {type(payload)}"
        top_keys = set(payload.keys())
        leaks_top = top_keys & _FORBIDDEN_TOOL_ARG_FIELDS
        assert not leaks_top, (
            f"Phase 7.3 D-12 violation: run_items.item_payload top-level keys "
            f"contain forbidden identity field(s): {leaks_top}"
        )
        # Tool calls carry .arguments as a JSON STRING — parse and re-sweep.
        args_str = payload.get("arguments")
        if isinstance(args_str, str):
            try:
                args_dict = json.loads(args_str)
                if isinstance(args_dict, dict):
                    leaks_args = set(args_dict.keys()) & _FORBIDDEN_TOOL_ARG_FIELDS
                    assert not leaks_args, (
                        f"Phase 7.3 D-14 violation: "
                        f"run_items.item_payload.arguments contains forbidden "
                        f"identity field(s): {leaks_args}"
                    )
            except json.JSONDecodeError:
                pass

    # (b) AI-SPEC §6 G1 belt-and-suspenders sweep: project to input=, encode
    # bytes, search for any forbidden substring.
    # The SDK helper run_items_to_input_items expects objects with .type +
    # .raw_item attributes (NOT bare dicts). Wrap each ORM row's persisted
    # payload into the shape the SDK expects.
    row_stubs = [
        types.SimpleNamespace(type=r.item_type, raw_item=r.item_payload)
        for r in loaded
    ]
    input_list = run_items_to_input_items(
        row_stubs,
        reasoning_item_id_policy="omit",
    )
    input_bytes = json.dumps(input_list, default=str).encode()
    for forbidden in _FORBIDDEN_TOOL_ARG_FIELDS:
        assert forbidden.encode() not in input_bytes, (
            f"Phase 7.3 / 7.4 belt-and-suspenders failure: "
            f"replayed input list bytes contain forbidden substring: {forbidden}"
        )


def test_phase_7_3_identity_test_still_exists() -> None:
    """Guard against accidental deletion / rename of the canonical Phase 7.3 test.

    Phase 7.4 success criterion 6 explicitly demands the existing test_phase_7_3_*
    suite stays green; this regression test ensures the file + at least one
    well-known function name still exist.
    """
    import importlib
    try:
        mod = importlib.import_module("tests.test_phase_7_3_identity_e2e")
    except ImportError as exc:
        pytest.fail(
            f"tests/test_phase_7_3_identity_e2e.py missing or unimportable: {exc}"
        )
    # The canonical test name from the existing file (verified 2026-05-07).
    assert hasattr(mod, "test_alice_identity_e2e"), (
        "Phase 7.3 canonical test test_alice_identity_e2e missing — Phase 7.4 "
        "success criterion 6 cannot be verified without it"
    )


# ---- Quick-260517-k7a: G1 narrowing regression -----------------------

@pytest.mark.asyncio
async def test_g1_sweep_ignores_customer_id_in_tool_output_payload(
    session: AsyncSession,
    conversation: Conversation,
) -> None:
    """Quick-260517-k7a: the narrowed G1 sweep MUST NOT trip on a
    ``function_call_output_item`` whose ``output`` string contains
    forbidden identity substrings.

    Tool RESPONSES legitimately carry ``customer_id`` / ``customer_name``
    keys after Phase 7.4 D-12 (the CRM's order / customer responses include
    them by design). The original whole-bytes sweep false-tripped on this;
    the narrowed per-item sweep skips function_call_output_item entirely.
    """
    repo = RunItemRepo(session)
    # Insert a function_call_output_item row whose ``output`` payload string
    # contains BOTH forbidden substrings ("customer_id" + "customer_name").
    fake_output_stub = types.SimpleNamespace(
        type="tool_call_output_item",
        raw_item={
            "type": "function_call_output",
            "call_id": "call_owner_check",
            "output": json.dumps({
                "id": "11111111-1111-1111-1111-111111111111",
                "customer_id": "22222222-2222-2222-2222-222222222222",
                "customer_name": "Alice",
                "status": "shipped",
            }),
        },
    )
    await repo.bulk_insert(
        items=[fake_output_stub],
        conversation_id=conversation.id,
        org_id=SINGLE_TENANT_ORG_ID,
        run_id=uuid.uuid4(),
    )

    # Build a minimal AgentKitContext shim sufficient for build_input_for_run.
    # The helper only reads: ctx.db_session, ctx.user_session.conversation_id.
    user_session_stub = MagicMock()
    user_session_stub.conversation_id = conversation.id
    ctx_stub = MagicMock(spec=AgentKitContext)
    ctx_stub.db_session = session
    ctx_stub.user_session = user_session_stub

    # Should NOT raise — the function_call_output payload's customer_id /
    # customer_name substrings live in tool RESPONSE space, not arguments.
    result = await build_input_for_run(ctx_stub, thread=None, user_message=None)
    assert isinstance(result, list)


@pytest.mark.asyncio
async def test_g1_sweep_trips_on_forbidden_field_in_function_call_arguments(
    session: AsyncSession,
    conversation: Conversation,
) -> None:
    """Quick-260517-k7a: the narrowed G1 sweep MUST raise ValueError when a
    ``function_call_item`` carries a forbidden field name inside its
    ``arguments`` JSON string.

    This is the positive-trip case — an LLM that hallucinated a
    ``customer_name`` argument on a tool call MUST abort the run before
    reaching OpenAI (Phase 7.3 D-12 / D-14 invariant).

    Implementation note: a matching ``function_call_output_item`` is also
    persisted so the SDK's ``drop_orphan_function_calls`` defensive pruner
    (which runs BEFORE the G1 sweep in ``build_input_for_run``) does not
    drop the synthetic ``function_call`` as orphaned. The G1 narrowing
    skips the output payload by design — only the ``arguments`` string on
    the function_call is swept.
    """
    repo = RunItemRepo(session)
    # Forbidden substring literal "customer_name" inside the arguments JSON.
    fake_call_stub = types.SimpleNamespace(
        type="tool_call_item",
        raw_item=types.SimpleNamespace(
            model_dump=lambda mode=None: {
                "id": "fc_leak",
                "type": "function_call",
                "call_id": "call_leak",
                "name": "search_products",
                "arguments": '{"customer_name": "Alice", "limit": 5}',
                "status": "completed",
            },
        ),
    )
    # Matching function_call_output_item so the orphan-pruner keeps the call.
    fake_output_stub = types.SimpleNamespace(
        type="tool_call_output_item",
        raw_item={
            "type": "function_call_output",
            "call_id": "call_leak",
            "output": '{"items": [], "total": 0, "truncated": false, "hint": ""}',
        },
    )
    await repo.bulk_insert(
        items=[fake_call_stub, fake_output_stub],
        conversation_id=conversation.id,
        org_id=SINGLE_TENANT_ORG_ID,
        run_id=uuid.uuid4(),
    )

    user_session_stub = MagicMock()
    user_session_stub.conversation_id = conversation.id
    ctx_stub = MagicMock(spec=AgentKitContext)
    ctx_stub.db_session = session
    ctx_stub.user_session = user_session_stub

    with pytest.raises(ValueError, match="G1 identity-leak guardrail tripped"):
        await build_input_for_run(ctx_stub, thread=None, user_message=None)
