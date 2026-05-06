"""PersistRunHooks — the single observability seam (OBS-01) for Phase 5.

This module IS the only place under ``services/backend/app/`` that writes
``Turn`` rows or ``ToolCall`` rows. Plan 05-05 enforces this via a grep gate
in ``tests/test_persist_run_hooks.py::test_persist_run_hooks_is_only_turn_writer``.

Per CLAUDE.md "Don't wrap ChatKit / Agents SDK primitives": ``RunHooks[T]`` is
the OFFICIAL Agents SDK extension point — subclassing IS the API contract. The
single allowed seam.

Per ADR 0001: every ``session.add(Turn(...))`` and ``session.add(ToolCall(...))``
call in this file passes ``org_id=SINGLE_TENANT_ORG_ID`` explicitly so commercial
forks layering multi-tenancy never need a rip-and-replace migration.

Per RESEARCH §"Token attribution across handoffs" (KEY FINDING): we accumulate
per-LLM-call usage from ``on_llm_end``'s ``response.usage`` onto the open Turn
(strategy B). We do NOT read ``context.usage`` at ``on_agent_end`` because that
is run-cumulative across handoffs and would mis-attribute the first agent's
tokens to the second agent's Turn row.

Per RESEARCH Open Q#1 RECOMMENDATION (A): success path leaves ``Turn.error``
NULL by omission from ``UPDATE values()``; ``close_open_turn_with_error`` fills
it with ``type(exc).__name__`` on the D-08/D-10 path.

Per RESEARCH Open Q#3 (resolved Workaround B): SDK 0.15.x's ``on_tool_start``
receives a ``ToolContext`` (subclass of ``RunContextWrapper``) with
``tool_arguments: str`` — but Plan 05-05 explicitly chose to write
``arguments_json = {}`` here. Admin REST will see empty arg JSON until v2
enriches via a tool wrapper. Documented in 05-05-SUMMARY.md.

Per CONTEXT.md D-19: ``self._ctx.bus`` and ``self._ctx.crm`` are typed
``AgentKitContext`` fields after Plan 05-08 (Wave 3) extended the dataclass.
The Plan 05-05 ``# type: ignore[attr-defined]`` markers were removed in
the same Plan 05-08 swap commit.

Per D-20 + Phase 7.1 Gap 5 fix: ``turn_id_var`` (Phase 3 ``app/obs/logging.py``)
is set in ``on_agent_start`` and cleared via ``set(None)`` in
``on_agent_end`` / ``close_open_turn_with_error``. We do NOT use
``Token.reset()`` because the Agents SDK's ``final_output_hooks`` runs
``on_agent_end`` inside ``asyncio.gather(...)`` which copies the current
Context — a Token obtained in ``on_agent_start`` raises
``ValueError: Token was created in a different Context`` on cross-Context
``reset()``. ``set(None)`` works in any Context because no code reads
``turn_id_var`` after a hook completes.
"""
from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime
from typing import Any

from agents import (
    Agent,
    AgentHookContext,
    ModelResponse,
    RunContextWrapper,
    RunHooks,
    Tool,
)
from chatkit.agents import AgentContext
from sqlalchemy import update

from app.chatkit.context import AgentKitContext
from app.obs.logging import turn_id_var
from app.obs.metrics import (
    ai_tool_call_duration_seconds,
    ai_turn_duration_seconds,
    tool_calls_total,
    turns_total,
)
from app.persistence.base import SINGLE_TENANT_ORG_ID
from app.persistence.models.conversation import Conversation
from app.persistence.models.tool_call import ToolCall
from app.persistence.models.turn import TURN_ERROR_MAX_LEN, Turn
from app.pubsub.events import (
    Handoff,
    ToolCallCompleted,
    ToolCallStarted,
    TurnCompleted,
    TurnStarted,
)


def _resolve_tool_call_id(context: Any, tool: Tool) -> str:
    """Pick a stable, unique-per-invocation key for ``_open_tools`` (WR-06).

    Order of preference:
      1. ``context.tool_call_id`` — the SDK's per-invocation id (verified
         required field on ``ToolContext`` at agents/tool_context.py:42-46).
      2. ``str(id(tool))`` — Python object id of the Tool instance. Two
         concurrent tool calls always produce distinct ``id(tool)`` values
         when the SDK constructs separate ``ToolContext`` wrappers, so this
         remains collision-free even if the SDK reverts to plain
         ``RunContextWrapper`` or a test shim drops the ``tool_call_id``
         field.

    Crucially does NOT fall back to ``tool.name``, which would collide on
    two concurrent invocations of the same tool (forward-compatibility issue
    once Phase 7 turns on ``parallel_tool_calls``).
    """
    tool_call_id = getattr(context, "tool_call_id", None)
    if tool_call_id:
        return str(tool_call_id)
    return f"oid-{id(tool)}"


def _model_to_str(model: Any) -> str | None:
    """Normalise ``Agent.model`` to a string for storage.

    ``Agent.model`` is typed ``str | Model | None`` in the SDK. In v1 the admin
    panel always seeds string IDs (e.g. ``"gpt-5.4-mini"``), so the first
    branch is the hot path. The ``Model``-protocol branch is defensive — if a
    fork supplies a custom Model implementation we record the class name so
    admin REST has *something* to display.
    """
    if model is None:
        return None
    if isinstance(model, str):
        return model
    return type(model).__name__


class _OpenTurn:
    """Per-agent state held while a Turn row is open.

    NOT shared between hook instances — each ``Runner.run_streamed`` call gets
    its own ``PersistRunHooks``. A handoff produces TWO Turn rows (D-09); the
    hook tracks the currently open Turn here and switches via
    ``on_agent_end`` (closes from-agent's Turn) -> ``on_handoff`` (publishes
    fan-out event) -> ``on_agent_start`` (opens to-agent's Turn).
    """

    __slots__ = (
        "turn_id",
        "agent_name",
        "model",
        "started_at",
        "input_tokens",
        "output_tokens",
        "total_tokens",
        "reasoning_tokens",
    )

    def __init__(self, *, turn_id: uuid.UUID, agent_name: str, model: str | None) -> None:
        self.turn_id = turn_id
        self.agent_name = agent_name
        self.model = model
        self.started_at = datetime.now(UTC)
        self.input_tokens = 0
        self.output_tokens = 0
        self.total_tokens = 0
        self.reasoning_tokens = 0


class _OpenTool:
    """Per-tool-call state held between ``on_tool_start`` and ``on_tool_end``.

    Keyed by ``tool_call_id`` (from ``ToolContext.tool_call_id``) on the hook
    instance's ``_open_tools`` dict. Multiple concurrent tool calls per Turn
    are NOT possible in v1 (parallel_tool_calls is not enabled), but the
    per-id dict shape is forward-compatible.
    """

    __slots__ = ("turn_id", "tool_name", "started_at", "arguments_json")

    def __init__(self, *, turn_id: uuid.UUID, tool_name: str) -> None:
        self.turn_id = turn_id
        self.tool_name = tool_name
        self.started_at = datetime.now(UTC)
        self.arguments_json: dict[str, Any] = {}


class PersistRunHooks(RunHooks[AgentContext[AgentKitContext]]):
    """The single observability write seam (OBS-01).

    One ``PersistRunHooks`` per ``Runner.run_streamed`` call (per-instance state).
    Plan 05-08 instantiates this inside ``respond()`` and passes it to the
    Runner via ``hooks=...``; Plan 05-08 also calls
    ``close_open_turn_with_error(exc)`` from the ``finally`` block on the D-10
    crash-cleanup path.

    Subclassing ``RunHooks`` IS the API contract — this is NOT a wrapper around
    a SDK primitive (per CLAUDE.md "Don't wrap..."). The constructor receives
    the OUTER ``AgentKitContext`` directly (the request-scoped dataclass with
    ``db_session``, ``user_session``, ``bus``, ``crm``); the SDK's internal
    ``AgentContext[AgentKitContext]`` wraps this same outer context.
    """

    def __init__(self, ctx: AgentKitContext) -> None:
        self._ctx = ctx
        self._open: _OpenTurn | None = None
        self._open_tools: dict[str, _OpenTool] = {}

    # ---- Agent lifecycle ---------------------------------------------------

    async def on_agent_start(
        self,
        context: AgentHookContext[AgentContext[AgentKitContext]],
        agent: Agent[AgentContext[AgentKitContext]],
    ) -> None:
        """Open a new Turn row + set ``turn_id`` contextvar + publish TurnStarted.

        Flushes the session so subsequent ``ToolCall`` FK INSERTs see the row
        (OBS-02 + ADR 0001).
        """
        turn_id = uuid.uuid4()
        model_str = _model_to_str(agent.model)
        self._open = _OpenTurn(turn_id=turn_id, agent_name=agent.name, model=model_str)
        turn_id_var.set(str(turn_id))  # D-20 — set; cleared via set(None) at hook end (Phase 7.1 Gap 5 fix)
        self._ctx.db_session.add(
            Turn(
                id=turn_id,
                org_id=SINGLE_TENANT_ORG_ID,
                conversation_id=self._ctx.user_session.conversation_id,
                agent_name=agent.name,
                role="assistant",  # D-16: only assistant Turns
                content="",  # filled at on_agent_end
                started_at=self._open.started_at,
                model=model_str,
            )
        )
        await self._ctx.db_session.flush()  # populate FK target for ToolCall.turn_id
        await self._ctx.bus.publish(  # Plan 05-08 D-19: bus is now a typed AgentKitContext field
            TurnStarted(
                conversation_id=self._ctx.user_session.conversation_id,
                turn_id=turn_id,
                agent_name=agent.name,
                model=model_str,
                started_at=self._open.started_at,
                # role default "assistant" matches the DB Turn row; FE
                # buildMessages filter requires this to render the bubble.
            )
        )

    async def on_llm_end(
        self,
        context: RunContextWrapper[AgentContext[AgentKitContext]],
        agent: Agent[AgentContext[AgentKitContext]],
        response: ModelResponse,
    ) -> None:
        """Accumulate per-LLM-call usage onto the open Turn.

        Per RESEARCH §"Token attribution across handoffs": ``response.usage``
        is per-LLM-call (NOT cumulative); ``context.usage`` IS cumulative
        across handoffs. Reading ``context.usage`` at ``on_agent_end`` would
        attribute the first agent's tokens to the second agent's Turn row.
        Strategy (B): per-LLM-call accumulation.
        """
        if self._open is None:
            return
        u = response.usage
        self._open.input_tokens += getattr(u, "input_tokens", 0) or 0
        self._open.output_tokens += getattr(u, "output_tokens", 0) or 0
        self._open.total_tokens += getattr(u, "total_tokens", 0) or 0
        details = getattr(u, "output_tokens_details", None)
        if details is not None:
            self._open.reasoning_tokens += getattr(details, "reasoning_tokens", 0) or 0

    async def on_handoff(
        self,
        context: RunContextWrapper[AgentContext[AgentKitContext]],
        from_agent: Agent[AgentContext[AgentKitContext]],
        to_agent: Agent[AgentContext[AgentKitContext]],
    ) -> None:
        """Publish a Handoff event to the bus.

        Does NOT close the source Turn. The SDK fires ``on_agent_end`` for
        the from-agent BEFORE this hook (the source Turn is already closed),
        and will fire ``on_agent_start`` for the to-agent AFTER (which opens
        a new Turn). This hook is purely for the admin live-view fan-out.
        """
        await self._ctx.bus.publish(  # Plan 05-08 D-19: bus is now a typed AgentKitContext field
            Handoff(
                conversation_id=self._ctx.user_session.conversation_id,
                from_agent=from_agent.name,
                to_agent=to_agent.name,
                at=datetime.now(UTC),
            )
        )

    async def on_agent_end(
        self,
        context: AgentHookContext[AgentContext[AgentKitContext]],
        agent: Agent[AgentContext[AgentKitContext]],
        output: Any,
    ) -> None:
        """Close the open Turn (success path).

        UPDATE the open Turn row with content/completed_at/duration_ms/token
        totals; observe Prometheus histograms + counters; publish
        TurnCompleted; clear ``turn_id_var`` via ``set(None)`` (D-20 +
        Phase 7.1 Gap 5 fix — see module docstring for the cross-Context
        rationale).

        Per RESEARCH Open Q#1 RECOMMENDATION (A): leave ``Turn.error`` NULL
        by omitting it from ``values()``. The error column is filled only via
        ``close_open_turn_with_error`` (D-08/D-10 crash path).
        """
        if self._open is None:
            return
        completed_at = datetime.now(UTC)
        duration_ms = int((completed_at - self._open.started_at).total_seconds() * 1000)
        # WR-04: NULL ("no measurement") vs 0 ("zero tokens") — pick NULL
        # uniformly when no LLM call ran (early agent-end before on_llm_end
        # fired). Apply the same coercion to BOTH the DB row AND the bus
        # event so admin REST and the live WS fan-out agree on the same
        # representation.
        input_tokens = self._open.input_tokens or None
        output_tokens = self._open.output_tokens or None
        total_tokens = self._open.total_tokens or None
        reasoning_tokens = self._open.reasoning_tokens or None
        await self._ctx.db_session.execute(
            update(Turn)
            .where(Turn.id == self._open.turn_id)
            .values(
                content=str(output),
                completed_at=completed_at,
                duration_ms=duration_ms,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                total_tokens=total_tokens,
                reasoning_tokens=reasoning_tokens,
            )
        )
        # Bug A fix (260507-0hl): bump Conversation.last_activity_at on every
        # persisted assistant-turn finalisation. Without this, the Phase 7.2
        # lazy idle-promotion (_persist_idle_status_if_needed) collapses
        # ended_at onto created_at because last_activity_at never advances
        # past the row default.
        await self._ctx.db_session.execute(
            update(Conversation)
            .where(
                Conversation.id == self._ctx.user_session.conversation_id,
                Conversation.org_id == SINGLE_TENANT_ORG_ID,
            )
            .values(last_activity_at=completed_at)
        )
        ai_turn_duration_seconds.labels(agent=agent.name).observe(duration_ms / 1000.0)
        turns_total.labels(agent=agent.name).inc()
        await self._ctx.bus.publish(  # Plan 05-08 D-19: bus is now a typed AgentKitContext field
            TurnCompleted(
                conversation_id=self._ctx.user_session.conversation_id,
                turn_id=self._open.turn_id,
                agent_name=agent.name,
                completed_at=completed_at,
                duration_ms=duration_ms,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                total_tokens=total_tokens,
                reasoning_tokens=reasoning_tokens,
                content=str(output),  # admin live bubble text source (07.2 UAT 2026-05-06)
                error=None,
            )
        )
        turn_id_var.set(None)  # D-20 — clear (Phase 7.1 Gap 5: was Token.reset() try/except)
        self._open = None

    # ---- Tool lifecycle ----------------------------------------------------

    async def on_tool_start(
        self,
        context: RunContextWrapper[AgentContext[AgentKitContext]],
        agent: Agent[AgentContext[AgentKitContext]],
        tool: Tool,
    ) -> None:
        """Stash an _OpenTool keyed by tool_call_id; publish ToolCallStarted.

        ``context`` at runtime is a ``ToolContext`` (subclass of
        ``RunContextWrapper``) which exposes ``tool_call_id`` and
        ``tool_arguments`` attributes (verified at agents/tool_context.py:42-46
        — both required fields).

        WR-06: keying by ``tool.name`` was forward-incompatible — two
        concurrent calls of the same tool would overwrite each other's
        ``_open_tools`` entry. Use the SDK's ``tool_call_id`` when available
        and fall back to ``str(id(tool))`` (not ``tool.name``) so test shims
        and any future SDK revert still produce a unique-per-call key.

        IN-01: ``ToolContext.tool_arguments`` carries the raw JSON arguments
        string from the model — populate ``arguments_json`` from it via
        ``json.loads`` so admin REST shows real input rather than ``{}``.
        Falls back to ``{"_raw": ...}`` (capped at 1000 chars) if the string
        is non-JSON or absent (test shims, SDK revert).
        """
        if self._open is None:
            return
        tool_call_id = _resolve_tool_call_id(context, tool)
        ot = _OpenTool(turn_id=self._open.turn_id, tool_name=tool.name)
        # IN-01: extract resolved arguments from ToolContext.tool_arguments.
        raw_args = getattr(context, "tool_arguments", "") or ""
        if raw_args:
            try:
                parsed_args = json.loads(raw_args)
                ot.arguments_json = (
                    parsed_args if isinstance(parsed_args, dict)
                    else {"_value": parsed_args}
                )
            except (TypeError, ValueError):
                ot.arguments_json = {"_raw": raw_args[:1000]}
        else:
            ot.arguments_json = {}
        self._open_tools[tool_call_id] = ot
        await self._ctx.bus.publish(  # Plan 05-08 D-19: bus is now a typed AgentKitContext field
            ToolCallStarted(
                conversation_id=self._ctx.user_session.conversation_id,
                turn_id=self._open.turn_id,
                tool_call_id=tool_call_id,
                tool_name=tool.name,
                started_at=ot.started_at,
            )
        )

    async def on_tool_end(
        self,
        context: RunContextWrapper[AgentContext[AgentKitContext]],
        agent: Agent[AgentContext[AgentKitContext]],
        tool: Tool,
        result: str,
    ) -> None:
        """INSERT ToolCall row; observe Prometheus; publish ToolCallCompleted.

        ``result`` is already serialised to ``str`` by the SDK. We try to
        parse as JSON for the ``result_json`` JSONB column; fall back to
        ``{"raw": result}`` if not. Errors are detected via the D-15
        ``{"error": ..., "message": ...}`` convention emitted by
        ``failure_error_function``.
        """
        tool_call_id = _resolve_tool_call_id(context, tool)
        ot = self._open_tools.pop(tool_call_id, None)
        if ot is None:
            return
        completed_at = datetime.now(UTC)
        duration_ms = int((completed_at - ot.started_at).total_seconds() * 1000)
        # Best-effort JSON parse; fall back to {"raw": result} for non-JSON output.
        try:
            parsed: Any = json.loads(result)
            if isinstance(parsed, dict):
                result_json: dict[str, Any] = parsed
            else:
                result_json = {"value": parsed}
        except (TypeError, ValueError):
            result_json = {"raw": result}
        # D-15 error convention — failure_error_function emits {"error": code, "message": text}.
        error_text: str | None = None
        if "error" in result_json:
            error_text = str(result_json.get("message") or result_json["error"])
        status_label = "error" if error_text else "success"
        self._ctx.db_session.add(
            ToolCall(
                id=uuid.uuid4(),
                org_id=SINGLE_TENANT_ORG_ID,
                turn_id=ot.turn_id,
                tool_name=tool.name,
                arguments_json=ot.arguments_json,
                result_json=result_json,
                started_at=ot.started_at,
                completed_at=completed_at,
                duration_ms=duration_ms,
                error=error_text,
            )
        )
        # Bug A fix (260507-0hl): bump Conversation.last_activity_at on every
        # persisted tool call. Covers the common case of a tool-only turn
        # (handoff / lookup) finalising before any assistant content lands —
        # without this the conversation appears idle to the Phase 7.2 helper.
        await self._ctx.db_session.execute(
            update(Conversation)
            .where(
                Conversation.id == self._ctx.user_session.conversation_id,
                Conversation.org_id == SINGLE_TENANT_ORG_ID,
            )
            .values(last_activity_at=completed_at)
        )
        ai_tool_call_duration_seconds.labels(
            tool=tool.name, status=status_label,
        ).observe(duration_ms / 1000.0)
        tool_calls_total.labels(tool=tool.name, status=status_label).inc()
        await self._ctx.bus.publish(  # Plan 05-08 D-19: bus is now a typed AgentKitContext field
            ToolCallCompleted(
                conversation_id=self._ctx.user_session.conversation_id,
                turn_id=ot.turn_id,
                tool_call_id=tool_call_id,
                tool_name=tool.name,
                completed_at=completed_at,
                duration_ms=duration_ms,
                error=error_text,
            )
        )

    # ---- Crash cleanup helper (called from respond() finally per D-10) -----

    async def close_open_turn_with_error(self, exc: BaseException) -> None:
        """Close any still-open Turn with an error tag.

        Called from ``respond()``'s ``finally`` block on exception or
        cancellation (D-10). Idempotent — no-op if ``on_agent_end`` already
        fired (``self._open`` is None on the success path).

        Writes ``Turn.error = type(exc).__name__`` (Plan 05-01 added this
        column; WR-09 capped it at VARCHAR(64)). Stack traces are NOT
        stored; class-name classification is sufficient for admin operator
        triage and avoids leaking sensitive runtime detail.

        WR-01: drains ``_open_tools`` first — every in-flight tool call gets
        a ``tool_calls`` row with ``error=type(exc).__name__`` and Prometheus
        ``tool_calls_total{status="error"}`` is incremented. Without this,
        the D-10 contract "ToolCall rows still committed" was violated for
        any tool that started before the crash but never reached
        ``on_tool_end``.

        BL-07: does NOT overwrite ``Turn.content``. Previously the helper
        unconditionally set ``content=""`` which destroyed any partial
        assistant text streamed before the failure. The ``error`` tag is
        sufficient signal for the admin path.
        """
        completed_at = datetime.now(UTC)
        # WR-09: defensive truncation in case a future caller passes a longer
        # string. The column is VARCHAR(64); silently truncate rather than
        # let the DB raise.
        error_tag = type(exc).__name__[:TURN_ERROR_MAX_LEN]

        # WR-01: flush every in-flight tool as an error ToolCall row.
        for _tool_call_id, ot in list(self._open_tools.items()):
            tool_duration_ms = int(
                (completed_at - ot.started_at).total_seconds() * 1000,
            )
            self._ctx.db_session.add(
                ToolCall(
                    id=uuid.uuid4(),
                    org_id=SINGLE_TENANT_ORG_ID,
                    turn_id=ot.turn_id,
                    tool_name=ot.tool_name,
                    arguments_json=ot.arguments_json,
                    result_json={"error": "interrupted", "message": error_tag},
                    started_at=ot.started_at,
                    completed_at=completed_at,
                    duration_ms=tool_duration_ms,
                    error=error_tag,
                )
            )
            ai_tool_call_duration_seconds.labels(
                tool=ot.tool_name, status="error",
            ).observe(tool_duration_ms / 1000.0)
            tool_calls_total.labels(tool=ot.tool_name, status="error").inc()
        self._open_tools.clear()

        if self._open is None:
            return
        duration_ms = int((completed_at - self._open.started_at).total_seconds() * 1000)
        # BL-07: drop content="" from values() — keep whatever partial
        # assistant text was streamed before the failure. The error tag
        # alone is sufficient signal.
        await self._ctx.db_session.execute(
            update(Turn)
            .where(Turn.id == self._open.turn_id)
            .values(
                error=error_tag,
                completed_at=completed_at,
                duration_ms=duration_ms,
            )
        )
        # Bug A fix (260507-0hl): bump Conversation.last_activity_at on the
        # error-close path too. A crash mid-turn is still activity from the
        # admin observability standpoint and should keep the conversation
        # out of the Phase 7.2 lazy idle-promotion's "idle for 60min" bucket
        # until the user goes truly silent.
        await self._ctx.db_session.execute(
            update(Conversation)
            .where(
                Conversation.id == self._ctx.user_session.conversation_id,
                Conversation.org_id == SINGLE_TENANT_ORG_ID,
            )
            .values(last_activity_at=completed_at)
        )
        # WR-04: align bus event with the DB row — emit None for "no
        # measurement" rather than 0, matching on_agent_end.
        await self._ctx.bus.publish(  # Plan 05-08 D-19: bus is now a typed AgentKitContext field
            TurnCompleted(
                conversation_id=self._ctx.user_session.conversation_id,
                turn_id=self._open.turn_id,
                agent_name=self._open.agent_name,
                completed_at=completed_at,
                duration_ms=duration_ms,
                input_tokens=self._open.input_tokens or None,
                output_tokens=self._open.output_tokens or None,
                total_tokens=self._open.total_tokens or None,
                error=error_tag,
            )
        )
        turn_id_var.set(None)  # D-20 — clear (Phase 7.1 Gap 5: was Token.reset() try/except)
        self._open = None
