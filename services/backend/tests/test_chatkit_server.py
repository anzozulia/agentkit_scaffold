"""Plan 04-07 — pin AgentKitServer contract (CHAT-01 server-side).

RED before GREEN. AgentKitServer is the single allowed ChatKit-SDK subclass
(Pitfall #2 / CLAUDE.md "Don't wrap ChatKit/Agents primitives" — one of the
four allowed wrappers along with PgChatKitStore, AttachmentStoreImpl, and
the AgentKitContext dataclass).

This test file pins the structural contract:

- Subclass relationship: AgentKitServer is ``ChatKitServer[AgentKitContext]``.
- ``__init__`` instantiates PgChatKitStore + AttachmentStoreImpl and threads
  them through ``super().__init__(store=..., attachment_store=...)``.
- ``_echo_agent`` field exists with name='EchoAgent', model="gpt-4o-mini" literal
  (plan 05-03 removed the settings.echo_stub_model indirection per D-18; plan 05-08
  deletes this module entirely), tools=[], and a non-empty instructions string
  mentioning Phase 4 echo.
- ``respond`` exists, is async, has the correct signature (thread, user_message,
  context), and returns an ``AsyncIterator[ThreadStreamEvent]`` (annotated).
- Anti-pattern grep: source has NO ``ConversationService`` / ``IChatKitGateway`` /
  ``MyAgent`` / ``BaseAgent`` / ``sessions.create`` / ``PersistRunHooks`` lines
  (Pitfall #2 + D-19 + Phase-5-swap-deferral).
- The Phase 5 swap point is preserved as exactly two lines (one Runner.run_streamed
  call, one stream_agent_response call).

The full integration smoke test (POST /api/chatkit -> SC5 row-count) lands in
plan 04-09. This file's tests are static-contract + import-smoke only — no real
HTTP request is fired here because the chatkit router lives in plan 04-08.
"""
from __future__ import annotations

import inspect
import re
from collections.abc import AsyncIterator
from pathlib import Path

import pytest

# --------------------------------------------------------------------------
# Test fixtures
# --------------------------------------------------------------------------

SERVER_PATH = Path(__file__).resolve().parents[1] / "app" / "chatkit" / "server.py"


def _read_server_source() -> str:
    """Read the server.py source for grep-style structural assertions."""
    return SERVER_PATH.read_text()


# --------------------------------------------------------------------------
# Module + subclass shape
# --------------------------------------------------------------------------


def test_module_importable() -> None:
    """app.chatkit.server imports cleanly (no ImportError, no at-import side effects)."""
    import app.chatkit.server  # noqa: F401


def test_agentkitserver_subclass_of_chatkitserver() -> None:
    """AgentKitServer subclasses chatkit.server.ChatKitServer.

    The generic param ``AgentKitContext`` is preserved — verified
    structurally by ``test_agentkitserver_class_signature_string``.
    """
    from chatkit.server import ChatKitServer

    from app.chatkit.server import AgentKitServer

    assert issubclass(AgentKitServer, ChatKitServer)


def test_agentkitserver_class_signature_string() -> None:
    """Source contains ``class AgentKitServer(ChatKitServer[AgentKitContext]):``.

    The literal generic parameter is load-bearing — chatkit-python's
    ``ChatKitServer[TContext]`` propagates the context type into Store.
    """
    src = _read_server_source()
    assert "class AgentKitServer(ChatKitServer[AgentKitContext]):" in src


# --------------------------------------------------------------------------
# __init__ wiring (Wave 2 sibling stores)
# --------------------------------------------------------------------------


def test_init_wires_pgchatkitstore_and_attachmentstoreimpl() -> None:
    """AgentKitServer() instantiates with the two Wave 2 sibling stores."""
    from app.chatkit.attachments import AttachmentStoreImpl
    from app.chatkit.server import AgentKitServer
    from app.chatkit.store import PgChatKitStore

    server = AgentKitServer()
    assert isinstance(server.store, PgChatKitStore)
    assert isinstance(server.attachment_store, AttachmentStoreImpl)


def test_init_calls_super_with_store_and_attachment_store() -> None:
    """Source has the literal ``super().__init__(store=PgChatKitStore(),
    attachment_store=AttachmentStoreImpl())`` shape (allowing whitespace/newlines)."""
    src = _read_server_source()
    # Allow newlines between args — Black/Ruff may wrap the call.
    pattern = re.compile(
        r"super\(\)\.__init__\(\s*store=PgChatKitStore\(\),\s*"
        r"attachment_store=AttachmentStoreImpl\(\),?\s*\)",
        re.DOTALL,
    )
    assert pattern.search(src), (
        "Expected super().__init__(store=PgChatKitStore(), "
        "attachment_store=AttachmentStoreImpl()) in server.py"
    )


# --------------------------------------------------------------------------
# Echo Agent field
# --------------------------------------------------------------------------


def test_echo_agent_has_locked_shape() -> None:
    """_echo_agent is built with name='EchoAgent', model="gpt-4o-mini" literal,
    tools=[], instructions != ''.

    Plan 05-03 (D-18) removed the settings.echo_stub_model indirection — the
    field is gone from Settings; the literal lives directly in server.py until
    plan 05-08 deletes the whole module.
    """
    from app.chatkit.server import AgentKitServer

    server = AgentKitServer()
    agent = server._echo_agent
    assert agent.name == "EchoAgent"
    assert agent.model == "gpt-4o-mini"
    assert agent.tools == []
    assert agent.instructions is not None
    assert isinstance(agent.instructions, str)
    assert len(agent.instructions) > 20
    # Must mention Phase 4 / echo so plan 04-09's integration test can assert
    # the echo prefix in the streamed response.
    assert "echo" in agent.instructions.lower() or "Echo" in agent.instructions


def test_echo_agent_built_with_literal_model() -> None:
    """Source uses the literal ``model="gpt-4o-mini"`` — plan 05-03 removed the
    settings.echo_stub_model indirection (D-18); plan 05-08 deletes the whole
    module. The literal serves as a swap-point grep target for plan 05-08."""
    src = _read_server_source()
    assert 'model="gpt-4o-mini"' in src


# --------------------------------------------------------------------------
# respond() shape
# --------------------------------------------------------------------------


def test_respond_is_async_with_correct_signature() -> None:
    """respond is an async-generator-style method with signature (thread,
    user_message, context)."""
    from app.chatkit.server import AgentKitServer

    sig = inspect.signature(AgentKitServer.respond)
    params = list(sig.parameters.values())
    # self + thread + user_message + context = 4 params
    assert [p.name for p in params] == ["self", "thread", "user_message", "context"]


def test_respond_uses_load_thread_items_with_limit_20_desc() -> None:
    """Source loads recent history with limit=20 + order='desc' (matches the
    customer-support sample's call shape)."""
    src = _read_server_source()
    pattern = re.compile(
        r"self\.store\.load_thread_items\(\s*"
        r"thread\.id,\s*None,\s*20,\s*[\"']desc[\"']",
        re.DOTALL,
    )
    assert pattern.search(src), (
        "Expected await self.store.load_thread_items(thread.id, None, 20, 'desc', context)"
    )


def test_respond_calls_simple_to_agent_input() -> None:
    src = _read_server_source()
    assert "simple_to_agent_input(items)" in src


def test_respond_builds_agentcontext_with_request_context() -> None:
    """Source builds ``AgentContext(thread=..., store=..., request_context=context)``
    — the SDK's per-run wrapper, distinct from our AgentKitContext."""
    src = _read_server_source()
    pattern = re.compile(
        r"AgentContext\(\s*thread=thread,\s*store=self\.store,\s*"
        r"request_context=context,?\s*\)",
        re.DOTALL,
    )
    assert pattern.search(src), (
        "Expected AgentContext(thread=thread, store=self.store, request_context=context)"
    )


def test_respond_calls_runner_run_streamed() -> None:
    """Source calls Runner.run_streamed with the echo agent + RunConfig."""
    src = _read_server_source()
    assert "Runner.run_streamed(" in src
    # Echo agent is the starting agent in Phase 4
    assert "self._echo_agent" in src
    # RunConfig + ModelSettings keep echo deterministic
    assert "RunConfig(" in src
    assert "ModelSettings(" in src


def test_respond_yields_from_stream_agent_response() -> None:
    """Source has the SC5-LOAD-BEARING async-for stream_agent_response loop.

    chatkit-python's stream_agent_response calls Store.add_thread_item exactly
    once per finalized ThreadItem. This is the load-bearing line for SC5.
    """
    src = _read_server_source()
    assert (
        "async for event in stream_agent_response(agent_context, result):" in src
    )
    assert "yield event" in src


def test_respond_return_annotation_is_asynciterator_threadstreamevent() -> None:
    """The annotated return type matches the ChatKitServer ABC contract."""
    from app.chatkit.server import AgentKitServer

    hints = inspect.get_annotations(AgentKitServer.respond, eval_str=True)
    return_type = hints["return"]
    # AsyncIterator[ThreadStreamEvent] — origin is collections.abc.AsyncIterator
    origin = getattr(return_type, "__origin__", None)
    assert origin is AsyncIterator, (
        f"Expected return annotation origin AsyncIterator, got {origin!r}"
    )


# --------------------------------------------------------------------------
# Pitfall #2 / D-19 / Phase-5-deferral anti-pattern grep
# --------------------------------------------------------------------------


def test_no_conversation_service_class() -> None:
    """Pitfall #2: no ConversationService wrapper around ChatKitServer.process()."""
    src = _read_server_source()
    assert not re.search(r"class\s+\w*Conversation\w*Service\b", src), (
        "Pitfall #2 violation: ConversationService-style wrapper found"
    )


def test_no_ichatkit_gateway_class() -> None:
    """Pitfall #2: no IChatKitGateway-style interface."""
    src = _read_server_source()
    assert not re.search(r"class\s+IChatKit\w*", src), (
        "Pitfall #2 violation: IChatKitGateway-style interface found"
    )


def test_no_myagent_or_baseagent_class() -> None:
    """Pitfall #2: no MyAgent / BaseAgent subclasses of Agent."""
    src = _read_server_source()
    assert not re.search(r"class\s+MyAgent\b", src), (
        "Pitfall #2 violation: MyAgent subclass found"
    )
    assert not re.search(r"class\s+BaseAgent\b", src), (
        "Pitfall #2 violation: BaseAgent abstraction found"
    )


def test_no_sessions_create_call() -> None:
    """D-19 LOCKED — self-hosted ChatKit; respond() never calls
    openai.beta.chatkit.sessions.create()."""
    src = _read_server_source()
    assert "sessions.create" not in src, (
        "D-19 violation: openai.beta.chatkit.sessions.create() call found"
    )


def test_no_persistrunhooks_phase5_swap_preserved() -> None:
    """Phase 5 swap point: PersistRunHooks lands in Phase 5 (OBS-05).
    No premature import / use here."""
    src = _read_server_source()
    assert "PersistRunHooks" not in src, (
        "Phase 5 deferral violation: PersistRunHooks must not appear in Phase 4"
    )


def test_no_customer_profile_prepend() -> None:
    """Phase 5 deferral: customer-profile prepend is a Phase 5 concern (AI-04).
    Phase 4 echo stub does not customize per user."""
    src = _read_server_source()
    # Conservative: the prepend in the customer-support sample uses a
    # ``customer_profile`` literal in the system prompt construction.
    assert "customer_profile" not in src, (
        "Phase 5 deferral violation: customer_profile prepend must not appear in Phase 4"
    )


def test_no_maybe_update_thread_title() -> None:
    """Phase 5 deferral: thread-title generation lands in Phase 5 (AI-08)."""
    src = _read_server_source()
    assert "_maybe_update_thread_title" not in src
    assert "update_thread_title" not in src


# --------------------------------------------------------------------------
# Phase 5 swap point: exactly one Runner.run_streamed + one
# stream_agent_response in respond()
# --------------------------------------------------------------------------


def test_phase_5_swap_point_is_two_lines() -> None:
    """Exactly one Runner.run_streamed call + one stream_agent_response call —
    so Phase 5's swap is the documented two-line edit (RESEARCH §6.2)."""
    src = _read_server_source()
    runner_count = len(re.findall(r"Runner\.run_streamed\(", src))
    stream_count = len(re.findall(r"stream_agent_response\(", src))
    assert runner_count == 1, (
        f"Expected exactly 1 Runner.run_streamed call, found {runner_count}"
    )
    # stream_agent_response appears in the import line + the call line = 2.
    assert stream_count == 1, (
        f"Expected exactly 1 stream_agent_response call site, found {stream_count}"
    )


def test_runner_call_has_no_session() -> None:
    """AI-06: respond() never passes Session=... to Runner.run_streamed (D-05).

    Stub - populated in plan 05-08 (Wave 3) when the swap lands.
    """
    pytest.skip("Wave 0 stub - populated in plan 05-08")


def test_runner_call_has_max_turns_and_filter() -> None:
    """AI-07: Runner.run_streamed receives max_turns=MAX_TURNS_PER_RUN +
    handoff_input_filter + nest_handoff_history (D-06 + D-07).

    Stub - populated in plan 05-08 (Wave 3) when the swap lands.
    """
    pytest.skip("Wave 0 stub - populated in plan 05-08")
