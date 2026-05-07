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

import logging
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

logger = logging.getLogger(__name__)

# D-08 user-facing cap message — locked wording. The user sees the generic
# apology; admin sees the actual ``MaxTurnsExceeded`` class name on the open
# Turn's ``error`` column (T-05-08-04 mitigation: no internal cap leaked).
CAP_MESSAGE_TEXT = (
    "Sorry — I wasn't able to complete that in one go. Could you rephrase "
    "or try again?"
)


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
            "id": f"cap-{uuid.uuid4().hex[:12]}",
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
            "id": f"ctx-{uuid.uuid4().hex[:12]}",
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
        # 1. Load recent history (last 20 items, descending → reverse to chronological).
        items_page = await self.store.load_thread_items(
            thread.id, None, 20, "desc", context,
        )
        items = list(reversed(items_page.data))

        # 2. Convert ChatKit items → Agents-SDK input format.
        input_items = await simple_to_agent_input(items)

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
        try:
            result = Runner.run_streamed(
                triage_agent,
                input_items,
                context=agent_context,
                run_config=RunConfig(
                    model_settings=ModelSettings(temperature=0.0),
                    handoff_input_filter=handoff_filters.remove_all_tools,
                    nest_handoff_history=True,  # D-07 — verified present in 0.15.x
                ),
                hooks=hooks,
                max_turns=MAX_TURNS_PER_RUN,
            )
            # 5. SC5 LOAD-BEARING — chatkit.agents.stream_agent_response calls
            #    Store.add_thread_item exactly once per finalized ThreadItem.
            async for event in stream_agent_response(agent_context, result):
                yield event
        except MaxTurnsExceeded as exc:
            # D-08: close the open Turn with error tag + append a polite cap
            # message AND yield a ThreadItemDoneEvent so the SSE stream
            # terminates with the cap message visible on the user-side
            # ChatKit panel (BL-05). Without the yield, store.add_thread_item
            # writes the row to Postgres but the panel never sees it until
            # the page is reloaded — D-08 explicitly requires "the user
            # sees the generic apology" on the live stream.
            await hooks.close_open_turn_with_error(exc)
            cap_item = _build_cap_message()
            await self.store.add_thread_item(thread.id, cap_item, context)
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
            except Exception:
                logger.exception(
                    "D-10 cleanup failed; original exception preserved",
                )
            raise
