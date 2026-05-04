"""AgentKitServer — Phase 4 D-09 + D-19 + Pitfall #2 allowed wrapper.

The single ChatKit-SDK subclass (one of the four allowed wrappers per CLAUDE.md
"Don't wrap ChatKit / Agents SDK primitives"; the others are the persistence
Store, the attachment store, and the per-request context dataclass).

The class wires the two Wave 2 sibling stores into chatkit-python's framework
via the SDK constructor; see :meth:`AgentKitServer.__init__` below for the
exact call shape. The echo-stub agent is built once at construction time with
a hardcoded model literal (``"gpt-4o-mini"``); the previous indirection through
``settings.echo_stub_model`` was removed in plan 05-03 (D-18 — the Settings
field is gone). Plan 05-08 deletes this whole module and replaces it with
admin-configurable per-agent configs.

The :meth:`AgentKitServer.respond` body mirrors the canonical customer-support
sample shape (RESEARCH §6.2):

1. Load recent thread items (most-recent-first), reverse to chronological.
2. Convert ChatKit items to Agents-SDK input via ``simple_to_agent_input``.
3. Build the per-run SDK context wrapping the per-request dataclass.
4. Drive the Agents SDK runner with the echo agent + a deterministic RunConfig.
5. Yield each ThreadStreamEvent emitted by chatkit-python's helper, which
   itself calls ``Store.add_thread_item`` exactly once per finalized item
   (the SC5 / CHAT-02 load-bearing invariant).

Phase 5 swap (TWO LINES; RESEARCH §6.2): the run-streamed call inside respond()
is replaced with a triage-agent lookup + a ``hooks=`` argument that wires the
Phase-5 observability hook class. Both lines live inside :meth:`respond` —
no other edits to this module.

Pitfall #2 anti-patterns to AVOID (Phase 4 grep gates enforce these — do not
re-introduce them here, even in prose):

- A ``Conversation``-flavored service class wrapping ``process()``.
- An ``IChatKit``-style gateway interface "for testability".
- An ``Agent`` subclass for "custom behavior".
- A common-base agent abstraction.
- Calls to the OpenAI-hosted ChatKit ``session`` factory — D-19 self-hosted.
"""
from __future__ import annotations

from collections.abc import AsyncIterator

from agents import Agent, RunConfig, Runner
from agents.model_settings import ModelSettings
from chatkit.agents import AgentContext, simple_to_agent_input, stream_agent_response
from chatkit.server import ChatKitServer
from chatkit.types import ThreadMetadata, ThreadStreamEvent, UserMessageItem

from app.chatkit.attachments import AttachmentStoreImpl
from app.chatkit.context import AgentKitContext
from app.chatkit.store import PgChatKitStore


class AgentKitServer(ChatKitServer[AgentKitContext]):
    """Phase 4: echo stub. Phase 5 swaps in the real triage Agent + the
    Phase-5 observability hook class.

    Generic-typed against the per-request :class:`AgentKitContext` dataclass
    (NOT the ``chatkit.agents.AgentContext``, which is the per-run wrapper
    instantiated INSIDE :meth:`respond`). The two contexts have different
    lifetimes:

    - :class:`AgentKitContext` (ours): per-request; carries
      ``(request, db_session, user_session)``. Built by ``app/api/chatkit.py``
      from the FastAPI dep chain (plan 04-08).
    - ``chatkit.agents.AgentContext`` (SDK's): per-Agent-run; carries
      ``(thread, store, request_context=our_AgentKitContext)``. Built inside
      :meth:`respond`.
    """

    def __init__(self) -> None:
        super().__init__(
            store=PgChatKitStore(),
            attachment_store=AttachmentStoreImpl(),
        )
        # Phase 4: hardcoded echo Agent. Phase 5 deletes this field and replaces
        # the run-streamed call inside respond() with an agents-factory lookup
        # of the triage agent.
        self._echo_agent: Agent[AgentContext[AgentKitContext]] = Agent[
            AgentContext[AgentKitContext]
        ](
            name="EchoAgent",
            model="gpt-4o-mini",  # plan 05-03 (D-18): literal; settings.echo_stub_model removed; whole module deleted in plan 05-08
            instructions=(
                "You are a Phase 4 echo stub. Return the user's last message verbatim, "
                "prefixed with '[Phase 4 echo] '. Phase 5 will replace you with a real "
                "triage agent."
            ),
            tools=[],
        )

    async def respond(
        self,
        thread: ThreadMetadata,
        user_message: UserMessageItem | None,
        context: AgentKitContext,
    ) -> AsyncIterator[ThreadStreamEvent]:
        """Stream a single echo-style assistant response.

        Mirrors the customer-support sample's :meth:`respond` shape (RESEARCH §6.2 —
        fetched from ``openai-chatkit-advanced-samples/main/examples/customer-support
        /backend/app/server.py``). Phase 4 strips the customer-profile prepend and
        the title-generation task — both are Phase 5 concerns layered on top of
        this same code path.
        """
        # 1. Load recent history (last 20 items, descending → reverse to chronological).
        #    PgChatKitStore.load_thread_items reads from chatkit_items via context.db_session.
        items_page = await self.store.load_thread_items(
            thread.id, None, 20, "desc", context,
        )
        items = list(reversed(items_page.data))

        # 2. Convert ChatKit items → Agents-SDK input format. Phase 5 will swap
        #    this for a custom ThreadItemConverter when attachment-handling lands
        #    inside the agent input (RESEARCH §7.4 — Phase 5 concern).
        input_items = await simple_to_agent_input(items)

        # 3. Build the per-run AgentContext. The SDK's AgentContext is its own
        #    type — distinct from our AgentKitContext (which we pass as
        #    request_context).
        agent_context = AgentContext(
            thread=thread,
            store=self.store,
            request_context=context,
        )

        # 4. Run the Agent. Phase 5 adds the ``hooks=`` observability arg
        #    pointing at the Phase-5 hook class (see module docstring).
        result = Runner.run_streamed(
            self._echo_agent,
            input_items,
            context=agent_context,
            run_config=RunConfig(model_settings=ModelSettings(temperature=0.0)),
        )

        # 5. SC5 LOAD-BEARING — chatkit.agents.stream_agent_response calls
        #    Store.add_thread_item exactly once per finalized ThreadItem. Do NOT
        #    add parallel writes to chatkit_items from anywhere else (Pitfall #1).
        async for event in stream_agent_response(agent_context, result):
            yield event
