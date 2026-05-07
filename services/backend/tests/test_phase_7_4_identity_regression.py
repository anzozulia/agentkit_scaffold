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

import pytest
import pytest_asyncio
from agents.run_internal.items import run_items_to_input_items
from sqlalchemy.ext.asyncio import AsyncSession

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
