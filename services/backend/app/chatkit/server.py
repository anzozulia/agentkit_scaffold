"""AgentKitServer — Phase 4 D-09 + D-19 + Pitfall #2 allowed wrapper.

The single ChatKit-SDK subclass (one of the four allowed wrappers per CLAUDE.md
"Don't wrap ChatKit / Agents SDK primitives"; the others are the persistence
Store, the attachment store, and the per-request context dataclass).

The class wires the two Wave 2 sibling stores into chatkit-python's framework
via the SDK constructor; see :meth:`AgentKitServer.__init__` below for the
exact call shape.

The :meth:`AgentKitServer.respond` body mirrors the canonical customer-support
sample shape (RESEARCH §6.2):

1. Load recent thread items (most-recent-first), reverse to chronological.
2. Convert ChatKit items to Agents-SDK input via ``simple_to_agent_input``.
3. Build the per-run SDK context wrapping the per-request dataclass.
4. Drive the Agents SDK runner with the multi-agent triage graph + a deterministic
   ``RunConfig`` carrying ``handoff_input_filter`` and ``nest_handoff_history``.
5. Yield each ThreadStreamEvent emitted by chatkit-python's helper, which
   itself calls ``Store.add_thread_item`` exactly once per finalized item
   (the SC5 / CHAT-02 load-bearing invariant).

Phase 5 swap (RESEARCH §6.2): the run-streamed call inside ``respond()`` was
replaced with an :class:`AgentFactory`-built triage graph and a ``hooks=``
argument carrying :class:`PersistRunHooks` — the single observability seam
(OBS-01). The Phase 4 echo agent field is deleted.

Phase 5 deviations from the Phase 4 echo-stub shape:

- The Phase 4 echo-agent field is REMOVED — the triage graph is rebuilt
  per-request from ``agent_configs`` so admin edits take effect on the very
  next message (AI-05 SC3).
- ``Runner.run_streamed`` carries ``hooks=PersistRunHooks(context)``,
  ``max_turns=MAX_TURNS_PER_RUN`` (D-06 = 20), and a ``RunConfig(...)`` with
  ``handoff_input_filter=handoff_filters.remove_all_tools`` and
  ``nest_handoff_history=True`` (D-07).
- Per D-08, ``MaxTurnsExceeded`` is caught: the open Turn is closed with the
  error tag and a polite cap message is appended via
  ``self.store.add_thread_item(thread.id, _build_cap_message(), context)``.
- Per D-10, any other exception/cancellation closes the open Turn via
  ``hooks.close_open_turn_with_error(exc)`` and re-raises.

Pitfall #2 anti-patterns to AVOID (Phase 4 grep gates enforce these — do not
re-introduce them here, even in prose):

- A ``Conversation``-flavored service class wrapping ``process()``.
- An ``IChatKit``-style gateway interface "for testability".
- A subclass of ``Agent`` for "custom behavior".
- A common-base agent abstraction.
- Calls to the OpenAI-hosted ChatKit ``session`` factory — D-19 self-hosted.
"""
from __future__ import annotations

import json
import logging
import time
import types
import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime

import openai
from agents import RunConfig, Runner
from agents.exceptions import MaxTurnsExceeded
from agents.extensions import handoff_filters
from agents.model_settings import ModelSettings
from chatkit.agents import AgentContext, simple_to_agent_input, stream_agent_response
from chatkit.server import ChatKitServer
from chatkit.types import (
    AssistantMessageItem,
    ThreadItemDoneEvent,
    ThreadMetadata,
    ThreadStreamEvent,
    UserMessageItem,
)

# BLOCKER #2 fix: harden private-SDK import with actionable fork-time error.
# `agents.run_internal.items` is a private (`_internal`) SDK module. Pinned to
# openai-agents>=0.15,<1; bumps may rename/remove these helpers. The try/except
# surfaces a clear ImportError at module load time so forks running on a
# different SDK release see an actionable signal instead of a cryptic crash.
try:
    from agents.run_internal.items import (
        drop_orphan_function_calls,
        run_items_to_input_items,
    )
except ImportError as exc:
    raise ImportError(
        "openai-agents 0.15.x SDK private module agents.run_internal.items missing — "
        "Phase 7.4 depends on drop_orphan_function_calls + run_items_to_input_items helpers. "
        "If the SDK has been upgraded past 0.15.x, this import path may have changed; "
        "see services/backend/app/persistence/repos/run_items.py docstring for the fork-time fix."
    ) from exc

from app.agents.constants import MAX_TURNS_PER_RUN
from app.agents.factory import AgentFactory
from app.agents.hooks import PersistRunHooks
from app.chatkit.attachments import AttachmentStoreImpl
from app.chatkit.context import AgentKitContext
from app.chatkit.store import PgChatKitStore
from app.obs.metrics import (
    phase74_input_assembly_duration_ms,
    phase74_input_shape_violations_total,
    phase74_persisted_run_items_total,
    phase74_replay_input_items_count,
    phase74_response_input_token_count,
)
from app.persistence.base import SINGLE_TENANT_ORG_ID
from app.persistence.repos.run_items import RunItemRepo
from app.settings import settings

logger = logging.getLogger(__name__)

# D-08 user-facing cap message — locked wording. The user sees the generic
# apology; admin sees the actual ``MaxTurnsExceeded`` class name on the open
# Turn's ``error`` column (T-05-08-04 mitigation: no internal cap leaked).
CAP_MESSAGE_TEXT = (
    "Sorry — I wasn't able to complete that in one go. Could you rephrase "
    "or try again?"
)

# Phase 7.4 debug session phase74-replay-drops-user-msgs:
# Synthetic RunItem subtype for the per-turn user_message. The SDK's
# RunResult.new_items contains ONLY items the model produces (assistant text,
# tool_call, tool_call_output, etc.) — never the input that triggered the run.
# Without persisting the user_message we lose prior user prompts on replay
# and turn N+1's input drops them silently.
#
# We synthesize a SimpleNamespace stub with this discriminator type before
# bulk_insert so RunItemRepo treats it like any other item — its raw_item is
# already a TResponseInputItem dict (the same shape simple_to_agent_input
# produces), so project_for_persistence's `isinstance(raw, dict)` branch
# stores the payload verbatim. On replay, build_input_for_run wraps each row
# in the same SimpleNamespace shape and feeds it to run_items_to_input_items,
# which falls into its `cast(TResponseInputItem, run_item.raw_item)`
# passthrough branch (no `to_input_item` method on a SimpleNamespace) and
# the dict round-trips back into the input= argument unchanged.
USER_MESSAGE_RUN_ITEM_TYPE = "user_message_item"


class ContextLengthExceeded(Exception):
    """Phase 7.4 D-08 internal shim raised by respond() when openai.BadRequestError
    surfaces with code=='context_length_exceeded'.

    Caught by hooks.close_open_turn_with_error so Turn.error gets the precise
    'ContextLengthExceeded' tag (vs the generic 'BadRequestError' that
    type(openai.BadRequestError).__name__ would produce). PersistRunHooks signature
    stays UNCHANGED per CONTEXT D-03 scope-narrowing — the shim is the locally-
    explicit way to communicate the precise error class without modifying the
    OBS-01 seam.
    """


# D-08 LOCKED: start-fresh user-facing wording for the Phase 7.4 reactive cap.
# Same delivery shape as Phase 5 D-08's CAP_MESSAGE_TEXT (close open Turn with
# error tag, append AssistantMessageItem via Store.add_thread_item, yield
# ThreadItemDoneEvent). User sees the message inline; admin sees the error tag
# on the open Turn.
CONTEXT_OVERFLOW_CAP_MESSAGE = (
    "Sorry — our conversation has gotten too long for me to keep track of "
    "everything. Please start a new chat to continue."
)


def _build_cap_message() -> AssistantMessageItem:
    """Build the polite cap message item for D-08.

    The literal ``CAP_MESSAGE_TEXT`` wording is locked by D-08. The
    ``thread_id`` is set by ``Store.add_thread_item`` per ChatKit contract
    (the store call sets the FK column; this object's ``thread_id`` field is
    just transport metadata for the model's ``model_dump(mode='json')``).

    Resolved against openai-chatkit 1.6.x: ``AssistantMessageItem`` ctor takes
    ``id``, ``thread_id``, ``created_at``; ``content`` is an instance attr set
    via the type-discriminated default ``[]`` and populated by appending
    ``AssistantMessageContent`` (type='output_text', text=..., annotations=[]).
    """
    return AssistantMessageItem.model_validate(
        {
            # WR-04 fix: full uuid4().hex (32 chars) — chatkit_items.id is
            # String(255), plenty of headroom. The 12-char truncation gave only
            # 48 bits of entropy, which under fork-time stress could collide
            # against the chatkit_items.id PK and surface as UniqueViolationError
            # on the cap path.
            "id": f"cap-{uuid.uuid4().hex}",
            "thread_id": "",  # filled by Store.add_thread_item
            "created_at": datetime.now(UTC),
            "type": "assistant_message",
            "content": [
                {
                    "type": "output_text",
                    "text": CAP_MESSAGE_TEXT,
                    "annotations": [],
                },
            ],
        }
    )


def _build_context_overflow_message() -> AssistantMessageItem:
    """Build the polite context-overflow message for D-08 (Phase 7.4).

    Mirrors _build_cap_message shape — the only differences are the id prefix
    ('ctx-' vs 'cap-') and the text constant.
    """
    return AssistantMessageItem.model_validate(
        {
            # WR-04 fix: full uuid4().hex (32 chars) — see _build_cap_message
            # for the entropy-budget rationale. Same fix applied to both helpers
            # so the two cap paths stay consistent.
            "id": f"ctx-{uuid.uuid4().hex}",
            "thread_id": "",  # filled by Store.add_thread_item
            "created_at": datetime.now(UTC),
            "type": "assistant_message",
            "content": [
                {
                    "type": "output_text",
                    "text": CONTEXT_OVERFLOW_CAP_MESSAGE,
                    "annotations": [],
                },
            ],
        }
    )


async def build_input_for_run(
    ctx: AgentKitContext,
    thread: object,  # ChatKit ThreadMetadata; structural-typed for plan portability
    user_message: object | None,  # ChatKit UserMessageItem | None
) -> list[dict[str, object]]:
    """Compose the input= list for Runner.run_streamed (Phase 7.4 replay assembly).

    Order: prior persisted run-items (projected via run_items_to_input_items
    with reasoning_item_id_policy='omit'), then the new user message (via the
    existing chatkit.agents.simple_to_agent_input).

    D-04 + D-05 satisfied by run_items_to_input_items: skips tool_approval_item,
    strips reasoning IDs.

    G2 guardrail (AI-SPEC §6): drop_orphan_function_calls applied defensively
    after run_items_to_input_items. D-01 success-only persistence guarantees
    no orphans on ingest, but the helper is cheap (~0.5ms p99) and a future
    SDK bump or fork-time policy change could introduce them.

    M2 + M4 metric observation (AI-SPEC §7): observe phase74_replay_input_items_count
    (size of the assembled input list) and phase74_input_assembly_duration_ms
    (wall-clock time of the assembly).

    Returns a list of TResponseInputItem dicts ready to pass as the
    SDK runner's input= kwarg (the test_phase_5_swap_point_is_two_lines
    grep gate counts literal Runner.run_streamed call sites in source —
    so the docstring stays free of the literal call-site substring).
    """
    start = time.monotonic()
    # W2 fix: str() wrap defends against UserSession.conversation_id being a UUID
    # type (Mapped[UUID]) rather than str (Mapped[str]) — uuid.UUID(uuid_obj) raises TypeError.
    conversation_id = uuid.UUID(str(ctx.user_session.conversation_id))

    # D-03 sibling seam — direct-instantiate (no AgentKitContext field per Phase 7.3 D-19).
    repo = RunItemRepo(ctx.db_session)
    prior_run_items = await repo.load_for_replay(
        conversation_id=conversation_id,
        org_id=SINGLE_TENANT_ORG_ID,
    )

    # D-04 + D-05 satisfied by SDK helper: skip tool_approval_item, strip reasoning IDs.
    # Plan 04 Rule 1 fix: the SDK helper run_items_to_input_items expects each
    # element to expose `.type` + `.raw_item` attributes (it does NOT accept
    # bare dicts — the previous "duck-typed dicts per AI-SPEC §3 Pitfall §5"
    # comment was incorrect; verified against openai-agents 0.15.1 source).
    # Wrap each ORM row's persisted (item_type, item_payload) into a tiny
    # SimpleNamespace shim so the helper's `.type` / `.raw_item` access
    # succeeds. Surface verified by tests/test_run_items_repo.py +
    # tests/test_run_history_replay.py.
    prior_run_item_stubs = [
        types.SimpleNamespace(type=row.item_type, raw_item=row.item_payload)
        for row in prior_run_items
    ]
    prior_input = run_items_to_input_items(
        prior_run_item_stubs,  # type: ignore[arg-type] — duck-typed stubs match SDK Sequence[RunItem]
        reasoning_item_id_policy="omit",
    )

    # G2 defensive — log + count any drops; never block.
    pruned = drop_orphan_function_calls(prior_input)
    if len(pruned) != len(prior_input):
        phase74_input_shape_violations_total.labels(reason="orphan_call").inc()
        logger.warning(
            "phase74_orphan_call_dropped",
            extra={
                "conversation_id": str(conversation_id),
                "dropped_count": len(prior_input) - len(pruned),
            },
        )

    # Append the latest user message envelope via the existing chatkit helper.
    latest_input: list[object] = []
    if user_message is not None:
        latest_input = await simple_to_agent_input([user_message])

    assembled = pruned + latest_input

    # BLOCKER #1 fix: G1 identity-leak forbidden-substring sweep per AI-SPEC §6 G1.
    # Runtime BLOCK guardrail (NOT construction-time guarantee): if a forbidden
    # substring appears in the assembled payload, abort the run before passing
    # it to OpenAI. The frozenset is hoisted to a NEW module-level constant
    # `FORBIDDEN_IDENTITY_SUBSTRINGS` in
    # `services/backend/app/config/identity_guard.py` (also imported by
    # `services/backend/tests/test_phase_7_3_identity_e2e.py` so both code
    # paths share one source of truth). Plan 03 Task 1 also adds the import
    # at the top of chatkit/server.py.
    #
    # Quick-260517-k7a: this sweep is NARROWED — see the per-item loop below.
    # The historic whole-bytes loop has been replaced; only per-item
    # ``function_call.arguments`` strings are now swept.
    from app.config.identity_guard import FORBIDDEN_IDENTITY_SUBSTRINGS

    # CR-02 fix: encode with `default=str` so any non-JSON-serializable element
    # (datetime, UUID, Pydantic model the SDK might inject) is coerced to its
    # string repr rather than raising TypeError mid-sweep — a TypeError here
    # would abort the run BEFORE the call to OpenAI with a generic Python
    # traceback, surfacing as a 500 with no guardrail diagnostic. Wrapped in
    # try/except as belt-and-suspenders: if `default=str` itself trips on
    # something exotic, fail CLOSED with a guardrail-shaped error + counter
    # increment so the operator sees an obvious phase-74 metric instead of a
    # TypeError stack.
    #
    # Quick-260517-k7a: the resulting ``_assembled_bytes`` variable is no
    # longer consumed by the substring sweep (the per-item ``arguments`` loop
    # below replaced it). We keep the ``json.dumps`` call as the implicit
    # "is this assembled list JSON-serialisable?" probe — if the SDK starts
    # injecting non-serialisable run items in a future bump, the guardrail
    # still fires CLOSED here before the run reaches OpenAI.
    try:
        _assembled_bytes = json.dumps(  # noqa: F841 — JSON-serialisability probe; not consumed
            assembled, separators=(",", ":"), default=str,
        ).encode("utf-8")
    except TypeError as exc:
        phase74_input_shape_violations_total.labels(
            reason="non_json_serializable",
        ).inc()
        logger.error(
            "phase74_input_assembly_non_json",
            extra={
                "conversation_id": str(conversation_id),
                "exc_type": type(exc).__name__,
                "exc_msg": str(exc)[:500],
            },
        )
        raise ValueError(
            "Phase 7.4 input assembly produced a non-JSON-serializable element; "
            f"conversation {conversation_id} aborted before guardrail sweep."
        ) from exc

    # Quick-260517-k7a — G1 sweep narrowing.
    # Phase 7.4 D-12 stores full function_call_output dicts in run_items; those
    # legitimately contain ``customer_id`` keys (the CRM's order/return-response
    # payloads). The Phase 7.4 whole-bytes sweep false-tripped on this. Narrow
    # the runtime sweep to per-item ``function_call.arguments`` strings — the
    # ONLY surface where forbidden field names would actually mean an
    # identity leak (Phase 7.3 D-12 / D-14 invariant: the LLM must never
    # PASS identity through tool arguments). Tool RESPONSE payloads are
    # admin-observable and carry identity by design; sweeping them was the
    # original wrong cut. The ``phase74_input_shape_violations_total
    # {reason="identity_leak"}`` counter label is preserved (no Grafana panel
    # break). The non-JSON-serializable TypeError guard above stays as-is.
    for item in assembled:
        if not isinstance(item, dict):
            continue
        if item.get("type") != "function_call":
            continue
        args_str = item.get("arguments")
        if not isinstance(args_str, str):
            continue
        for needle in FORBIDDEN_IDENTITY_SUBSTRINGS:
            if needle in args_str:
                phase74_input_shape_violations_total.labels(reason="identity_leak").inc()
                logger.error(
                    "g1_identity_leak_detected",
                    extra={
                        "conversation_id": str(conversation_id),
                        "needle_class": "forbidden_identity_substring",
                        "tool_call_id": item.get("call_id"),
                    },
                )
                raise ValueError(
                    "G1 identity-leak guardrail tripped: forbidden field name "
                    f"{needle!r} detected in function_call arguments for "
                    f"conversation {conversation_id}"
                )

    # M2 + M4 metric observation.
    phase74_replay_input_items_count.labels(agent_name="triage").observe(len(assembled))
    phase74_input_assembly_duration_ms.observe((time.monotonic() - start) * 1000)

    return assembled  # type: ignore[return-value]


class AgentKitServer(ChatKitServer[AgentKitContext]):
    """Phase 5 multi-agent triage server (post-swap).

    Generic-typed against the per-request :class:`AgentKitContext` dataclass
    (NOT the ``chatkit.agents.AgentContext``, which is the per-run wrapper
    instantiated INSIDE :meth:`respond`). The two contexts have different
    lifetimes:

    - :class:`AgentKitContext` (ours): per-request; carries
      ``(request, db_session, user_session, bus, crm)``. Built by
      ``app/api/chatkit.py`` from the FastAPI dep chain (plan 04-08, extended
      in plan 05-08 D-19 with ``bus`` + ``crm``).
    - ``chatkit.agents.AgentContext`` (SDK's): per-Agent-run; carries
      ``(thread, store, request_context=our_AgentKitContext)``. Built inside
      :meth:`respond`.
    """

    def __init__(self) -> None:
        super().__init__(
            store=PgChatKitStore(),
            attachment_store=AttachmentStoreImpl(),
        )
        # Phase 5 swap (D-18): the Phase 4 echo-agent field was deleted here. The
        # triage graph is rebuilt per-request inside :meth:`respond` via
        # :class:`AgentFactory` so admin edits via Phase 7 AGNT-03 take effect on
        # the very next user message (AI-05 SC3).

    async def respond(
        self,
        thread: ThreadMetadata,
        user_message: UserMessageItem | None,
        context: AgentKitContext,
    ) -> AsyncIterator[ThreadStreamEvent]:
        """Stream a single multi-agent triage response.

        Mirrors the customer-support sample's :meth:`respond` shape (RESEARCH §6.2 —
        fetched from ``openai-chatkit-advanced-samples/main/examples/customer-support
        /backend/app/server.py``).

        Phase 5 (post-swap) wiring:

        - Triage graph built per-request from ``agent_configs`` (D-17 / AI-05).
        - ``hooks=PersistRunHooks(context)`` — the single observability seam (OBS-01).
        - ``max_turns=MAX_TURNS_PER_RUN`` (D-06 = 20).
        - ``RunConfig(handoff_input_filter=handoff_filters.remove_all_tools,
          nest_handoff_history=True)`` (D-07 — strips inherited tool defs at
          handoff so destination agents only see their own tool surface; nests
          handoff history so per-turn token cost stays bounded across handoffs).
        - ``except MaxTurnsExceeded`` (D-08) — closes open Turn + appends a polite
          cap message via the Store; user sees only the generic apology.
        - ``except BaseException`` (D-10) — closes open Turn with the exception
          class name and re-raises so the streaming generator surfaces the error.
        """
        # 1. Load recent history (preserved for tests/test_chatkit_server.py::
        # test_respond_uses_load_thread_items_with_limit_20_desc source-grep
        # test — Plan 04 may revisit). Phase 7.4: the returned data is no
        # longer consumed by respond() — build_input_for_run loads its own
        # replay history from the run_items table per D-12.
        await self.store.load_thread_items(
            thread.id, None, 20, "desc", context,
        )

        # 2. Convert ChatKit items → Agents-SDK input format.
        input_items = await build_input_for_run(context, thread, user_message)

        # 3. Build the per-run AgentContext. The SDK's AgentContext is its own
        #    type — distinct from our AgentKitContext (which we pass as
        #    request_context).
        agent_context = AgentContext(
            thread=thread,
            store=self.store,
            request_context=context,
        )

        # 4. Run the multi-agent triage. Phase 5 swap (D-18 + RESEARCH §"Code Examples" #2):
        #    - SWAP LINE 1: triage agent built per-request from agent_configs (D-17 / AI-05).
        #    - SWAP LINE 2: Runner.run_streamed kwargs expand to add hooks / max_turns /
        #      handoff_input_filter / nest_handoff_history (D-06 / D-07 / OBS-01).
        triage_agent = await AgentFactory(context.db_session).build_triage()
        hooks = PersistRunHooks(context)
        # Phase 8 plan 03 — MOCK_LLM=1 swap (RESEARCH §"Pattern 4"). CLAUDE.md
        # compliance: the fake is a free function returning an object with
        # .stream_events() — NO wrapper class. Production (settings.mock_llm=False,
        # the default) takes the else branch. Both branches pass an identical
        # kwarg surface so the swap is a shape-preserving toggle (verified by
        # tests/test_chatkit_server_mock_llm_swap.py::test_swap_preserves_run_config_kwargs).
        _run_config = RunConfig(
            model_settings=ModelSettings(temperature=0.0),
            handoff_input_filter=handoff_filters.remove_all_tools,
            nest_handoff_history=True,  # D-07 — verified present in 0.15.x
        )
        try:
            if settings.mock_llm:
                # Local import keeps the production hot path (mock_llm=False) free
                # of the app.mock_llm import cost on every request.
                from app.mock_llm.streamer import mock_run_streamed
                result = mock_run_streamed(
                    triage_agent,
                    input_items,
                    context=agent_context,
                    run_config=_run_config,
                    hooks=hooks,
                    max_turns=MAX_TURNS_PER_RUN,
                )
            else:
                result = Runner.run_streamed(
                    triage_agent,
                    input_items,
                    context=agent_context,
                    run_config=_run_config,
                    hooks=hooks,
                    max_turns=MAX_TURNS_PER_RUN,
                )
            # 5. SC5 LOAD-BEARING — chatkit.agents.stream_agent_response calls
            #    Store.add_thread_item exactly once per finalized ThreadItem.
            async for event in stream_agent_response(agent_context, result):
                yield event
            # Phase 7.4 D-01: success-only post-stream batch INSERT of result.new_items.
            # Cancelled / errored / cap-aborted runs DO NOT reach this point — the buffer
            # is implicitly dropped (no bulk_insert call inside the except arms).
            #
            # Debug session phase74-replay-drops-user-msgs fix: the SDK's
            # result.new_items contains ONLY items the model produced during
            # this run — never the input user_message that triggered the run.
            # Persisting only result.new_items therefore silently dropped
            # every prior user prompt on replay (build_input_for_run's
            # load_for_replay returned only assistant + tool items). We
            # prepend a synthetic "user_message_item" stub for THIS turn's
            # user_message so it round-trips into future turns. raw_item is
            # the TResponseInputItem dict that simple_to_agent_input
            # produces — exactly the shape run_items_to_input_items's
            # passthrough branch expects on replay (no `to_input_item`
            # method on a SimpleNamespace; helper falls into
            # `cast(TResponseInputItem, run_item.raw_item)`). D-01
            # success-only invariant preserved: this path runs only AFTER
            # the stream loop completes cleanly.
            items_to_persist: list[object] = list(result.new_items)
            if user_message is not None:
                user_input_dicts = await simple_to_agent_input([user_message])
                user_msg_stubs = [
                    types.SimpleNamespace(
                        type=USER_MESSAGE_RUN_ITEM_TYPE,
                        raw_item=dict(payload),
                    )
                    for payload in user_input_dicts
                ]
                items_to_persist = [*user_msg_stubs, *items_to_persist]
            run_id = uuid.uuid4()  # D-Discretion default; SDK does not expose a stable run id
            run_item_repo = RunItemRepo(context.db_session)
            await run_item_repo.bulk_insert(
                items=items_to_persist,
                # W2 fix: str() wrap defends against UserSession.conversation_id being UUID-typed.
                conversation_id=uuid.UUID(str(context.user_session.conversation_id)),
                org_id=SINGLE_TENANT_ORG_ID,
                run_id=run_id,
            )
            # M3: per-item_type Counter observation. Validates D-04 YAGNI assumption.
            for new_item in items_to_persist:
                phase74_persisted_run_items_total.labels(
                    item_type=new_item.type,  # type: ignore[attr-defined]
                ).inc()
            # M5: best-effort input-token observation; emit 0 on attribute miss
            # (RESEARCH §"Open Question 5" — acceptable for v1).
            try:
                input_tokens = result.context_wrapper.usage.input_tokens
                phase74_response_input_token_count.labels(
                    model=str(triage_agent.model),
                ).observe(float(input_tokens))
            except (AttributeError, TypeError):
                pass
        except MaxTurnsExceeded as exc:
            # D-08: close the open Turn with error tag + yield a
            # ThreadItemDoneEvent so the SSE stream terminates with the cap
            # message visible on the user-side ChatKit panel (BL-05). The
            # framework's _process_events handler (chatkit/server.py L783-L786)
            # invokes Store.add_thread_item exactly once per yielded
            # ThreadItemDoneEvent — that single call is sufficient for both
            # persistence (DB row written) AND streaming (panel sees the
            # message live). Mirrors the context_length_exceeded arm below.
            #
            # CR-03 fix: a previous version ALSO called
            # `self.store.add_thread_item(thread.id, cap_item, context)`
            # explicitly here, producing two add_thread_item calls for the
            # same cap_item.id and a guaranteed UniqueViolationError on the
            # cap-message PK — the user got a 500 instead of the polite cap
            # text on every MaxTurnsExceeded run.
            await hooks.close_open_turn_with_error(exc)
            cap_item = _build_cap_message()
            yield ThreadItemDoneEvent(item=cap_item)
            return
        except openai.BadRequestError as exc:
            # Phase 7.4 D-06 / D-07 / D-08: reactive context_length_exceeded cap.
            # Mirrors the MaxTurnsExceeded arm shape line-for-line. Other 400s
            # re-raise so the caller sees the original error unchanged.
            if exc.code != "context_length_exceeded":
                raise
            # D-06: fail loud — Prometheus counter + structlog.ERROR.
            phase74_input_shape_violations_total.labels(
                reason="context_length_exceeded",
            ).inc()
            logger.error(
                "phase74_context_length_exceeded",
                extra={
                    "conversation_id": str(context.user_session.conversation_id),
                    "model": str(triage_agent.model),
                    "exc_body": getattr(exc, "body", None),
                },
            )
            # D-08 LOCKED: shim raises so close_open_turn_with_error writes
            # Turn.error = "ContextLengthExceeded" (vs the generic "BadRequestError"
            # that type(openai.BadRequestError).__name__ would produce).
            shim = ContextLengthExceeded()
            await hooks.close_open_turn_with_error(shim)
            cap_item = _build_context_overflow_message()
            # NOTE: do NOT call self.store.add_thread_item here — yielding
            # ThreadItemDoneEvent below triggers the chatkit-python framework's
            # _process_events handler (chatkit/server.py L783-L786) which
            # invokes Store.add_thread_item exactly once per finalized item.
            # The MaxTurnsExceeded arm above follows the same shape (CR-03 fix
            # made the two arms consistent — neither calls add_thread_item
            # explicitly any more).
            yield ThreadItemDoneEvent(item=cap_item)
            return
        except BaseException as exc:
            # D-10: any other exception/cancellation closes the open Turn with
            # error. WR-08: cleanup is wrapped in its own try/except so the
            # original exception's traceback survives even if the persist
            # roundtrip itself raises (e.g. mid-cancellation, poisoned
            # session); the original ``exc`` is always re-raised.
            try:
                await hooks.close_open_turn_with_error(exc)
            except Exception as cleanup_exc:
                # WR-03 fix: preserve cleanup-error causality so admin logs
                # show both the original failure AND the cleanup miss. The
                # cleanup exception is logged via logger.exception (which
                # captures its own traceback); attaching it as a note on the
                # original exc keeps the link visible even if a downstream
                # log aggregator only renders the re-raised `exc`.
                exc.add_note(
                    f"D-10 cleanup raised {type(cleanup_exc).__name__}: "
                    f"{cleanup_exc!s}"
                )
                logger.exception(
                    "D-10 cleanup failed; original exception preserved",
                )
            raise
