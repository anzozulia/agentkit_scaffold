"""Plan 04-07 — pin AgentKitServer contract (CHAT-01 server-side).
   Plan 05-08 — Phase 5 swap landed: echo agent deleted, multi-agent triage wired.

RED before GREEN. AgentKitServer is the single allowed ChatKit-SDK subclass
(Pitfall #2 / CLAUDE.md "Don't wrap ChatKit/Agents primitives" — one of the
four allowed wrappers along with PgChatKitStore, AttachmentStoreImpl, and
the AgentKitContext dataclass).

This test file pins the structural contract:

- Subclass relationship: AgentKitServer is ``ChatKitServer[AgentKitContext]``.
- ``__init__`` instantiates PgChatKitStore + AttachmentStoreImpl and threads
  them through ``super().__init__(store=..., attachment_store=...)``.
- After Plan 05-08 swap: ``_echo_agent`` field is GONE; the triage graph is
  built per-request via :class:`AgentFactory` inside ``respond()``.
- ``respond`` exists, is async, has the correct signature (thread, user_message,
  context), and returns an ``AsyncIterator[ThreadStreamEvent]`` (annotated).
- Anti-pattern grep: source has NO ``ConversationService`` / ``IChatKitGateway`` /
  ``MyAgent`` / ``BaseAgent`` / ``sessions.create`` (Pitfall #2 + D-19).
- Plan 05-08 inversions: ``PersistRunHooks`` is now REQUIRED to be imported and
  wired into ``respond()``; ``settings.echo_stub_model`` reference must NOT
  appear (Plan 05-03 deleted the field).
- The Phase 5 swap point invariant ``test_phase_5_swap_point_is_two_lines`` is
  preserved post-swap (exactly one Runner.run_streamed + one
  stream_agent_response call site).
- AI-06 / AI-07 / D-08 / D-10 source-grep invariants: no ``session=`` kwarg on
  Runner.run_streamed (D-05); ``max_turns=MAX_TURNS_PER_RUN`` +
  ``handoff_input_filter=handoff_filters.remove_all_tools`` are present (D-06,
  D-07); ``except MaxTurnsExceeded`` + ``_build_cap_message()`` (D-08);
  ``except BaseException`` + ``hooks.close_open_turn_with_error`` + ``raise``
  (D-10).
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
# Phase 5 swap (Plan 05-08): echo agent field is GONE; triage graph is built
# per-request inside respond() via AgentFactory.
# --------------------------------------------------------------------------


def test_no_echo_agent_field_post_swap() -> None:
    """Plan 05-08 deleted the ``self._echo_agent`` field. The triage graph is
    built per-request inside ``respond()`` so admin edits via Phase 7 AGNT-03
    take effect on the next user message (AI-05 SC3).
    """
    from app.chatkit.server import AgentKitServer

    server = AgentKitServer()
    assert not hasattr(server, "_echo_agent"), (
        "Plan 05-08 must delete the _echo_agent field; AgentFactory builds the "
        "triage graph per-request inside respond()"
    )


def test_no_settings_echo_stub_model_reference() -> None:
    """Plan 05-03 (D-18) removed the ``settings.echo_stub_model`` field; Plan
    05-08 swap also strips any literal echo model reference from the source.
    """
    src = _read_server_source()
    assert "settings.echo_stub_model" not in src, (
        "Plan 05-03 deleted settings.echo_stub_model; reference must not return"
    )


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


def test_respond_calls_build_input_for_run() -> None:
    """Phase 7.4: respond() calls build_input_for_run (NOT simple_to_agent_input)
    as the input-list assembly seam. simple_to_agent_input STAYS imported because
    build_input_for_run still uses it for the latest user message envelope per
    RESEARCH §'Replay Assembly Seam' step 5.
    """
    src = _read_server_source()
    assert "build_input_for_run(context, thread, user_message)" in src, (
        "Phase 7.4 line-181 swap missing: respond() should call "
        "build_input_for_run(context, thread, user_message)"
    )
    # The OLD call site MUST be removed (D-Discretion 'removals are removals').
    assert "simple_to_agent_input(items)" not in src, (
        "Phase 7.4 'removals are removals' violation: "
        "old simple_to_agent_input(items) call site still present"
    )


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
    """Source calls Runner.run_streamed with the triage agent + RunConfig.

    Plan 05-08 post-swap: the echo agent is gone; the source builds a
    ``triage_agent`` per-request via :class:`AgentFactory`. RunConfig + ModelSettings
    still apply (deterministic temperature; D-07 handoff_input_filter +
    nest_handoff_history added by Plan 05-08).
    """
    src = _read_server_source()
    assert "Runner.run_streamed(" in src
    # Plan 05-08: triage_agent is the starting agent (built by AgentFactory)
    assert "triage_agent" in src
    assert "AgentFactory" in src
    # RunConfig + ModelSettings still appear (deterministic temperature)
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


def test_persistrunhooks_imported_post_swap() -> None:
    """Plan 05-08 swap (post-Phase-5): PersistRunHooks MUST be imported and
    wired into respond() — the single observability seam (OBS-01)."""
    src = _read_server_source()
    assert "PersistRunHooks" in src, (
        "Phase 5 swap regression: PersistRunHooks must be imported + wired into respond()"
    )
    assert "from app.agents.hooks import PersistRunHooks" in src
    assert "hooks=hooks" in src or "hooks=PersistRunHooks(" in src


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
    """AI-06: respond() never passes ``session=...`` to ``Runner.run_streamed``
    — D-05 (ChatKit history is the only memory)."""
    src = _read_server_source()
    # Strict regex check — match `session=` only when it appears as a kwarg
    # inside Runner.run_streamed(...) (multi-line tolerant).
    pattern = re.compile(r"Runner\.run_streamed\([^)]*\bsession\s*=", re.DOTALL)
    assert not pattern.search(src), (
        "AI-06 violation: Runner.run_streamed(session=...) — D-05 forbids the SDK Session kwarg"
    )


def test_runner_call_has_max_turns_and_filter() -> None:
    """AI-07: Runner.run_streamed receives ``max_turns=MAX_TURNS_PER_RUN`` and
    the ``handoff_input_filter`` kwarg (D-06 + D-07)."""
    src = _read_server_source()
    assert "max_turns=MAX_TURNS_PER_RUN" in src, (
        "D-06 violation: max_turns=MAX_TURNS_PER_RUN missing from Runner.run_streamed call"
    )
    assert "handoff_input_filter=handoff_filters.remove_all_tools" in src, (
        "D-07 violation: handoff_input_filter=handoff_filters.remove_all_tools "
        "missing from RunConfig"
    )


def test_runner_call_uses_nest_handoff_history() -> None:
    """AI-07 (D-07 nest_handoff_history): when the SDK 0.15.x exposes the
    ``nest_handoff_history`` field, respond() sets it to True. If a 0.15.x
    patch renamed the field, this test SKIPs with the rename cited (RESEARCH
    §'Open Questions' #4 fallback).
    """
    from agents import RunConfig
    if "nest_handoff_history" not in dir(RunConfig):
        pytest.skip(
            "RunConfig.nest_handoff_history field not present in this 0.15.x "
            "patch — fallback path active (handoff_input_filter alone)"
        )
    src = _read_server_source()
    assert "nest_handoff_history=True" in src, (
        "D-07 violation: nest_handoff_history=True missing from RunConfig"
    )


def test_respond_catches_max_turns_exceeded_and_appends_cap_message() -> None:
    """D-08: respond() wraps Runner.run_streamed in ``except MaxTurnsExceeded``
    and yields a ``ThreadItemDoneEvent(item=_build_cap_message())``.

    The chatkit-python framework's _process_events handler invokes
    ``Store.add_thread_item`` exactly once per yielded ThreadItemDoneEvent —
    the explicit ``self.store.add_thread_item`` call was removed in the CR-03
    fix because it produced a double-insert + UniqueViolationError on the
    cap-message PK (see app/chatkit/server.py MaxTurnsExceeded arm).
    """
    src = _read_server_source()
    assert "from agents.exceptions import MaxTurnsExceeded" in src
    assert "except MaxTurnsExceeded" in src
    assert "_build_cap_message()" in src
    # The literal cap message wording is locked by D-08 — match a stable substring.
    assert "rephrase" in src.lower() and "try again" in src.lower(), (
        "D-08 cap message wording must contain 'rephrase' and 'try again'"
    )


def test_respond_closes_open_turn_in_finally_path() -> None:
    """D-10: respond() catches BaseException and calls
    ``hooks.close_open_turn_with_error(exc)`` before re-raising.
    """
    src = _read_server_source()
    assert "except BaseException" in src
    assert "hooks.close_open_turn_with_error(" in src
    # The BaseException path must close the open Turn AND re-raise (multi-line tolerant).
    pattern = re.compile(
        r"except BaseException.*?:.*?await\s+hooks\.close_open_turn_with_error\(.*?\).*?\braise\b",
        re.DOTALL,
    )
    assert pattern.search(src), (
        "D-10 violation: BaseException path must close the open Turn AND re-raise"
    )
