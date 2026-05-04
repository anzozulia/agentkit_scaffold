"""Plan 04-05 Task 1 — pin AgentKitContext shape (UPDATED Plan 05-08 D-19).

Phase 4 wraps the per-request data carrier as one of the four allowed Pitfall #2
wrappers (RequestContext role). This test file pins the shape so future commits
can't drift the contract:

- 5 typed fields (Plan 05-08 D-19 added bus + crm): ``request: Request``,
  ``db_session: AsyncSession``, ``user_session: UserSession``,
  ``bus: ConversationBus``, ``crm: CrmClient``.
- ``slots=True`` (NOT ``frozen=True``) — Plan 05-08 (D-19) extended with ``bus`` +
  ``crm`` fields; the slots/not-frozen invariant remains so future field additions
  don't require a rewrite.
- No business-logic methods on the dataclass — passive data carrier (Pitfall #2:
  no ``ConversationContextService`` shape).

Per RESEARCH §4.2 + PATTERNS.md L397-422 + Plan 05-08 D-19 (bus + crm extension).
"""
from __future__ import annotations

import inspect
import uuid
from dataclasses import fields, is_dataclass

import pytest


def test_agentkit_context_is_dataclass_with_five_typed_fields() -> None:
    """The 5 typed fields are: request, db_session, user_session, bus, crm
    (RESEARCH §4.2 + Plan 05-08 D-19 added bus + crm)."""
    from app.chatkit.context import AgentKitContext

    assert is_dataclass(AgentKitContext), "AgentKitContext must be a dataclass"
    field_names = {f.name for f in fields(AgentKitContext)}
    assert field_names == {"request", "db_session", "user_session", "bus", "crm"}, (
        f"Expected 5 fields (request, db_session, user_session, bus, crm); got {field_names}"
    )


def test_agentkit_context_uses_slots_not_frozen() -> None:
    """Phase 5 will extend with bus + crm — slots gives memory efficiency,
    frozen would lock the schema. PATTERNS L412 + CONTEXT.md L438-441."""
    from app.chatkit.context import AgentKitContext

    # slots=True manifests as the dataclass having __slots__ defined.
    assert hasattr(AgentKitContext, "__slots__"), (
        "AgentKitContext must use slots=True (Phase 5 forward-compat)"
    )
    # frozen=True would set __dataclass_params__.frozen = True.
    params = AgentKitContext.__dataclass_params__  # type: ignore[attr-defined]
    assert params.frozen is False, (
        "AgentKitContext must NOT be frozen=True — Phase 5 needs to extend"
    )


def test_agentkit_context_field_types_match_research() -> None:
    """Pin the type annotations so Phase 5's extension landed cleanly.

    Plan 05-08 D-19 added ``bus: ConversationBus`` and ``crm: CrmClient``.
    """
    from fastapi import Request
    from sqlalchemy.ext.asyncio import AsyncSession

    from app.auth.user_session import UserSession
    from app.chatkit.context import AgentKitContext
    from app.crm.client import CrmClient
    from app.pubsub.bus import ConversationBus

    # eval_str=True resolves the PEP-563 string-form annotations produced by
    # ``from __future__ import annotations`` in app/chatkit/context.py.
    annotations = inspect.get_annotations(AgentKitContext, eval_str=True)
    assert annotations["request"] is Request
    assert annotations["db_session"] is AsyncSession
    assert annotations["user_session"] is UserSession
    assert annotations["bus"] is ConversationBus
    assert annotations["crm"] is CrmClient


def test_agentkit_context_has_no_business_logic_methods() -> None:
    """Pitfall #2: dataclass is a PASSIVE carrier. No ContextService wrapping it,
    no methods carrying behavior. PATTERNS L416-417."""
    from app.chatkit.context import AgentKitContext

    # Allowed dataclass-internal methods we ignore: dunder methods + __slots__-related.
    user_methods = [
        name
        for name, member in inspect.getmembers(AgentKitContext, predicate=inspect.isfunction)
        if not name.startswith("_")
    ]
    assert user_methods == [], (
        f"AgentKitContext must have no business-logic methods; found {user_methods}"
    )


def test_agentkit_context_can_be_instantiated_with_five_args() -> None:
    """Smoke test: construct an instance using lightweight stand-ins for each field
    (the dataclass itself doesn't enforce runtime types — annotations only).

    Plan 05-08 D-19: bus + crm are now required fields; smoke uses
    ``ConversationBus()`` (no-arg ctor) and ``CrmClient(http=AsyncMock())``.
    """
    import uuid as _uuid  # avoid masking outer import
    from unittest.mock import AsyncMock

    from app.auth.user_session import UserSession
    from app.chatkit.context import AgentKitContext
    from app.crm.client import CrmClient
    from app.pubsub.bus import ConversationBus

    user_session = UserSession(
        conversation_id=_uuid.uuid4(),
        user_name="alice",
        iat=0,
        exp=1,
    )

    # Use simple sentinels for request + db_session — dataclass doesn't validate.
    sentinel_request = object()
    sentinel_session = object()
    bus = ConversationBus()
    crm = CrmClient(http=AsyncMock())

    ctx = AgentKitContext(
        request=sentinel_request,  # type: ignore[arg-type]
        db_session=sentinel_session,  # type: ignore[arg-type]
        user_session=user_session,
        bus=bus,
        crm=crm,
    )
    assert ctx.request is sentinel_request
    assert ctx.db_session is sentinel_session
    assert ctx.user_session.conversation_id == user_session.conversation_id
    assert ctx.bus is bus
    assert ctx.crm is crm


@pytest.mark.parametrize(
    "anti_pattern_class",
    [
        "ConversationContextService",
        "IChatKitGateway",
        "MyAgent",
    ],
)
def test_no_pitfall_2_anti_patterns_in_chatkit_package(anti_pattern_class: str) -> None:
    """Grep gate (in-test): Pitfall #2 anti-patterns must not appear in app/chatkit/.

    The plan's must_haves explicitly list these as forbidden. We assert via
    file-system scan rather than import, since the anti-pattern would be
    detectable BEFORE its containing file is importable.
    """
    import pathlib

    chatkit_dir = pathlib.Path(__file__).resolve().parents[1] / "app" / "chatkit"
    if not chatkit_dir.exists():
        pytest.fail(f"app/chatkit/ does not exist yet (plan 04-05 must create it): {chatkit_dir}")

    for py_file in chatkit_dir.rglob("*.py"):
        text = py_file.read_text()
        assert f"class {anti_pattern_class}" not in text, (
            f"Pitfall #2 anti-pattern '{anti_pattern_class}' found in {py_file}"
        )


def test_agentkit_context_module_docstring_documents_phase_5_extension() -> None:
    """Forward-compat note must be present so Phase 5 maintainers know the
    extension is intentional. CONTEXT.md L438-441."""
    import app.chatkit.context as ctx_mod

    docstring = ctx_mod.__doc__ or ""
    # We don't pin the exact wording — just that "Phase 5" is mentioned somewhere
    # in the module docstring with hints about extension (bus / crm / extend).
    assert "Phase 5" in docstring, (
        "AgentKitContext module docstring must document the Phase 5 extension path"
    )


# Reference imports so the module is loadable post-implementation; these never
# execute at collection time but pin the fully-qualified names tests assert on.
_REQUIRED_IMPORTS = (
    "app.chatkit",
    "app.chatkit.context",
)


@pytest.mark.parametrize("module_name", _REQUIRED_IMPORTS)
def test_chatkit_subpackage_modules_importable(module_name: str) -> None:
    """Smoke test: app.chatkit + app.chatkit.context import cleanly."""
    import importlib

    mod = importlib.import_module(module_name)
    assert mod is not None


# Suppress the unused-import lint warning for uuid (kept for callers extending these tests).
_ = uuid
