"""ConversationRepo — admin list + detail SQL (Phase 6 D-26..D-30, D-40).

Single-SELECT-fat-repo idiom mirroring app/agents/repo.py. ADR 0001 org_id filter
on every query. Three public methods:

- get_by_id(conv_id)
  Lightweight existence check used by the WS handler (Plan 06-06) BEFORE the full
  snapshot read. Returns Conversation | None, org_id-filtered (ADR 0001). Used to
  avoid leaking cross-org existence via the snapshot read path.

- list_with_filters(*, from_, to, status, has_tool_calls, agent, user_name, page, page_size)
  Returns (items: list[ConversationListItem], total: int). Caller computes has_next.

- get_full_detail(conv_id)
  Returns ConversationDetailResponse | None (None when row missing or org mismatch).
  3 round-trips per Pattern 2 Option A:
    1) Conversation row + aggregate counters (subqueries)
    2) Turns + their ToolCalls via LEFT JOIN
    3) ChatKitItems for the same thread_id
"""
from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from typing import Literal

from sqlalchemy import and_, exists, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.admin.schemas import (
    ChatKitItemSummary,
    ConversationDetailResponse,
    ConversationListItem,
    ConversationSummary,
    ToolCallDetail,
    TurnDetail,
)
from app.chatkit.decode import _derive_role
from app.persistence.base import SINGLE_TENANT_ORG_ID
from app.persistence.models.chatkit_item import ChatKitItem
from app.persistence.models.conversation import Conversation
from app.persistence.models.tool_call import ToolCall
from app.persistence.models.turn import Turn


def _derive_status(ended_at: datetime | None) -> Literal["active", "ended"]:
    """D-26: status = 'active' if ended_at is None else 'ended'."""
    return "ended" if ended_at is not None else "active"


# Phase 7.2 D-01 LOCKED: idle threshold = 60 minutes. Symmetric with Phase 4
# D-19 LOCKED user-session sliding-1h cookie: a conversation whose user-side
# cookie has expired is no longer reachable by the user; admin labelling it
# 'active' would be a UX lie.
IDLE_THRESHOLD = timedelta(minutes=60)


class ConversationRepo:
    """Admin conversation read repo (D-49)."""

    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def _persist_idle_status_if_needed(self, conv: Conversation) -> None:
        """D-01/D-02 (Phase 7.2 item 21): lazy ended_at write on REST/WS read paths.

        Idempotent under WHERE ended_at IS NULL guard (D-02; belt-and-suspenders
        for any future multi-worker fork — single-worker uvicorn per CLAUDE.md
        C-01 makes the race impossible today). Mutates conv in-place so the
        caller's _derive_status sees the new ended_at without a refetch.

        Stats overview (StatsRepo) does NOT call this helper (per CONTEXT D-02
        — aggregate path is read-only; per-conversation REST/WS paths own the write).
        """
        if conv.ended_at is None and (
            datetime.now(UTC) - conv.last_activity_at > IDLE_THRESHOLD
        ):
            await self._db.execute(
                update(Conversation)
                .where(
                    Conversation.id == conv.id,
                    Conversation.org_id == SINGLE_TENANT_ORG_ID,  # ADR 0001
                    Conversation.ended_at.is_(None),  # D-02 idempotent guard
                )
                .values(ended_at=conv.last_activity_at)  # D-02: NOT now()
            )
            await self._db.flush()
            conv.ended_at = conv.last_activity_at  # in-memory mirror

    async def get_by_id(self, conv_id: uuid.UUID) -> Conversation | None:
        """Lightweight existence check (ADR 0001 / Plan 06-06 B2 mitigation).

        Used by the WS handler to verify the conversation exists BEFORE issuing
        the full snapshot read; routing through this repo (rather than a raw
        SELECT in the WS handler) ensures the org_id filter is applied uniformly
        and prevents cross-org existence leakage to authenticated admins.
        """
        stmt = select(Conversation).where(
            Conversation.id == conv_id,
            Conversation.org_id == SINGLE_TENANT_ORG_ID,
        )
        return (await self._db.execute(stmt)).scalar_one_or_none()

    async def list_with_filters(
        self,
        *,
        from_: datetime | None = None,
        to: datetime | None = None,
        status: Literal["active", "ended"] | None = None,
        has_tool_calls: bool | None = None,
        agent: str | None = None,
        user_name: str | None = None,
        page: int = 1,
        page_size: int = 50,
    ) -> tuple[list[ConversationListItem], int]:
        """List + filter + paginate; returns (items, total). D-27 / D-28 / D-30.

        Single COUNT(*) over filtered set + single SELECT with subqueries for
        per-row aggregate counters. Sort = last_activity_at DESC (D-28).
        """
        # Base WHERE — org_id (ADR 0001) + optional D-27 filters.
        where = [Conversation.org_id == SINGLE_TENANT_ORG_ID]
        if from_ is not None:
            where.append(Conversation.created_at >= from_)
        if to is not None:
            where.append(Conversation.created_at < to)  # right-open
        if status == "active":
            where.append(Conversation.ended_at.is_(None))
        elif status == "ended":
            where.append(Conversation.ended_at.is_not(None))
        if user_name is not None:
            # BL-04: escape LIKE metacharacters before wrapping in %...% so the
            # admin-supplied string is treated as a literal substring, NOT as a
            # LIKE pattern. ADR 0001's "filter on every SELECT" + treat admin
            # input as untrusted at the data layer; on a commercial fork that
            # exposes search to a less-trusted role this would be an
            # enumeration / regex-DoS vector. ``icontains(..., autoescape=True)``
            # uses LIKE's ESCAPE clause under the hood (SQLAlchemy 2.0+).
            where.append(
                Conversation.user_name.icontains(user_name, autoescape=True)
            )
        # BL-01: every Turn / ToolCall reference here MUST also filter by
        # org_id == SINGLE_TENANT_ORG_ID (ADR 0001 "filter on EVERY SELECT").
        # Without it, a fork that introduces a second org leaks cross-org
        # Turn / ToolCall rows into has_tool_calls and `agent` filter
        # semantics — the conversations list would silently surface rows
        # whose underlying turns / tool_calls belong to another tenant.
        if has_tool_calls is True:
            where.append(
                exists().where(
                    and_(
                        Turn.conversation_id == Conversation.id,
                        Turn.org_id == SINGLE_TENANT_ORG_ID,
                        ToolCall.turn_id == Turn.id,
                        ToolCall.org_id == SINGLE_TENANT_ORG_ID,
                    )
                )
            )
        elif has_tool_calls is False:
            where.append(
                ~exists().where(
                    and_(
                        Turn.conversation_id == Conversation.id,
                        Turn.org_id == SINGLE_TENANT_ORG_ID,
                        ToolCall.turn_id == Turn.id,
                        ToolCall.org_id == SINGLE_TENANT_ORG_ID,
                    )
                )
            )
        if agent is not None:
            # WR-04: case-insensitive exact-match (NOT ilike — the contract
            # per D-27 is 'exact agent name'). Aligns with the sibling
            # user_name filter's case-insensitive semantics so
            # ?agent=triageagent finds 'TriageAgent' rows. The seeded
            # values are PascalCase (TriageAgent / OrderLookupAgent / ...);
            # admins typing lowercase no longer get a silent empty result.
            where.append(
                exists().where(
                    and_(
                        Turn.conversation_id == Conversation.id,
                        Turn.org_id == SINGLE_TENANT_ORG_ID,
                        func.lower(Turn.agent_name) == agent.lower(),
                    )
                )
            )

        # Total count.
        count_stmt = select(func.count()).select_from(Conversation).where(*where)
        total = (await self._db.execute(count_stmt)).scalar_one()

        # Per-row aggregate subqueries — BL-01 cross-org leak fix.
        # ADR 0001 / SINGLE_TENANT_ORG_ID filter on Turn / ToolCall keeps
        # per-conversation counters scoped to this org, preventing leaks
        # via cross-org rows on a multi-tenant fork.
        turn_count_sq = (
            select(func.count(Turn.id))
            .where(
                Turn.conversation_id == Conversation.id,
                Turn.org_id == SINGLE_TENANT_ORG_ID,
            )
            .correlate(Conversation)
            .scalar_subquery()
            .label("total_turns")
        )
        tool_count_sq = (
            select(func.count(ToolCall.id))
            .join(Turn, ToolCall.turn_id == Turn.id)
            .where(
                Turn.conversation_id == Conversation.id,
                Turn.org_id == SINGLE_TENANT_ORG_ID,
                ToolCall.org_id == SINGLE_TENANT_ORG_ID,
            )
            .correlate(Conversation)
            .scalar_subquery()
            .label("total_tool_calls")
        )
        agents_sq = (
            select(func.array_agg(func.distinct(Turn.agent_name)))
            .where(
                Turn.conversation_id == Conversation.id,
                Turn.org_id == SINGLE_TENANT_ORG_ID,
            )
            .correlate(Conversation)
            .scalar_subquery()
            .label("agents")
        )

        # Page query.
        list_stmt = (
            select(Conversation, turn_count_sq, tool_count_sq, agents_sq)
            .where(*where)
            .order_by(Conversation.last_activity_at.desc())  # D-28
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        rows = (await self._db.execute(list_stmt)).all()

        # D-01/D-02 (Phase 7.2 item 21): list-comprehension converted to
        # explicit for-loop so the lazy ended_at write helper can be awaited
        # before each _derive_status call. Mirrors the get_full_detail
        # cascade. Per RESEARCH Pitfall 8: making _derive_status itself
        # async would risk missing-await sites bubbling coroutine objects
        # into Pydantic; the wrapper-helper preserves the synchronous
        # _derive_status signature.
        items: list[ConversationListItem] = []
        for conv, turns_n, tools_n, agents_arr in rows:
            await self._persist_idle_status_if_needed(conv)
            items.append(
                ConversationListItem(
                    id=conv.id,
                    user_name=conv.user_name,
                    customer_id=conv.customer_id,         # Phase 7.3 D-17
                    is_new_customer=conv.is_new_customer, # Phase 7.3 D-18
                    created_at=conv.created_at,
                    last_activity_at=conv.last_activity_at,
                    ended_at=conv.ended_at,  # may have been mutated by helper
                    status=_derive_status(conv.ended_at),
                    total_turns=int(turns_n or 0),
                    total_tool_calls=int(tools_n or 0),
                    agents=list(agents_arr or []),
                )
            )
        return items, int(total)

    async def get_full_detail(
        self, conv_id: uuid.UUID
    ) -> ConversationDetailResponse | None:
        """Full detail (D-40). 3 round-trips:

        1) conversation row + 3 aggregates (turns count, tool_calls count, agents_involved,
           token totals)
        2) turns + their tool_calls via LEFT JOIN, sorted by Turn.started_at asc
        3) chatkit_items for thread_id == str(conv_id), sorted by created_at asc

        Returns None if the conversation doesn't exist OR its org_id doesn't match
        SINGLE_TENANT_ORG_ID (ADR 0001 / Spoofing T-06-03-02).
        """
        # Step 1: conversation row.
        conv = (
            await self._db.execute(
                select(Conversation).where(
                    Conversation.id == conv_id,
                    Conversation.org_id == SINGLE_TENANT_ORG_ID,
                )
            )
        ).scalar_one_or_none()
        if conv is None:
            return None

        # D-01/D-02 (Phase 7.2 item 21): cascade the lazy ended_at write so the
        # detail path (and the WS snapshot frame, which reuses get_full_detail)
        # transitions idle conversations to status='ended' before building the
        # ConversationSummary below. Mutation is in-place; _derive_status
        # observes the new ended_at without a refetch.
        await self._persist_idle_status_if_needed(conv)

        # Aggregate counters for the ConversationSummary.
        # BL-02: Turn / ToolCall org_id filters are required by ADR 0001
        # ("filter on EVERY SELECT") even though the parent Conversation row
        # was already org-filtered above — a fork-induced data inconsistency
        # (e.g., buggy migration that mismatches Turn.org_id from
        # Conversation.org_id) would otherwise overcount tokens / agents
        # involved by including cross-org Turn rows.
        agg_stmt = select(
            func.count(Turn.id).label("total_turns"),
            func.coalesce(func.sum(Turn.input_tokens), 0).label("total_input_tokens"),
            func.coalesce(func.sum(Turn.output_tokens), 0).label("total_output_tokens"),
            func.coalesce(func.sum(Turn.total_tokens), 0).label("total_tokens"),
            func.array_agg(func.distinct(Turn.agent_name)).label("agents_involved"),
        ).where(
            Turn.conversation_id == conv.id,
            Turn.org_id == SINGLE_TENANT_ORG_ID,
        )
        agg = (await self._db.execute(agg_stmt)).one()

        tools_count_stmt = (
            select(func.count(ToolCall.id))
            .join(Turn, ToolCall.turn_id == Turn.id)
            .where(
                Turn.conversation_id == conv.id,
                Turn.org_id == SINGLE_TENANT_ORG_ID,
                ToolCall.org_id == SINGLE_TENANT_ORG_ID,
            )
        )
        total_tool_calls = (
            await self._db.execute(tools_count_stmt)
        ).scalar_one()

        # Step 2: turns + tool_calls.
        turns_stmt = (
            select(Turn, ToolCall)
            .where(
                Turn.conversation_id == conv_id,
                Turn.org_id == SINGLE_TENANT_ORG_ID,
            )
            .outerjoin(ToolCall, ToolCall.turn_id == Turn.id)
            .order_by(Turn.started_at.asc(), ToolCall.started_at.asc())
        )
        rows = (await self._db.execute(turns_stmt)).all()

        turn_map: dict[uuid.UUID, tuple[Turn, list[ToolCall]]] = {}
        for turn, tool_call in rows:
            if turn.id not in turn_map:
                turn_map[turn.id] = (turn, [])
            if tool_call is not None:
                turn_map[turn.id][1].append(tool_call)

        # Step 3: chatkit_items (string-PK thread).
        items_stmt = (
            select(ChatKitItem)
            .where(
                ChatKitItem.thread_id == str(conv_id),
                ChatKitItem.org_id == SINGLE_TENANT_ORG_ID,
            )
            .order_by(ChatKitItem.created_at.asc())
        )
        items = list((await self._db.execute(items_stmt)).scalars().all())

        # Map to Pydantic.
        summary = ConversationSummary(
            id=conv.id,
            user_name=conv.user_name,
            customer_id=conv.customer_id,             # Phase 7.3 D-17
            is_new_customer=conv.is_new_customer,     # Phase 7.3 D-18
            created_at=conv.created_at,
            last_activity_at=conv.last_activity_at,
            ended_at=conv.ended_at,
            title=conv.title,
            status=_derive_status(conv.ended_at),
            total_turns=int(agg.total_turns or 0),
            total_tool_calls=int(total_tool_calls or 0),
            total_input_tokens=int(agg.total_input_tokens) if agg.total_input_tokens else None,
            total_output_tokens=int(agg.total_output_tokens) if agg.total_output_tokens else None,
            total_tokens=int(agg.total_tokens) if agg.total_tokens else None,
            agents_involved=list(agg.agents_involved or []),
        )
        turn_details = [
            TurnDetail.model_validate(
                {
                    **{
                        col: getattr(t, col)
                        for col in (
                            "id", "agent_name", "role", "content",
                            "started_at", "completed_at", "duration_ms",
                            "input_tokens", "output_tokens", "total_tokens",
                            "reasoning_tokens", "model", "error",
                        )
                    },
                    "tool_calls": [
                        ToolCallDetail.model_validate(tc, from_attributes=True)
                        for tc in tcs
                    ],
                }
            )
            for t, tcs in turn_map.values()
        ]
        # ChatKit items store messages with type="user_message"|"assistant_message"
        # (not a top-level "role" field — that's a Phase 5 plan-spec drift).
        # Map type → role for the admin Detail page chat-history rendering.
        # _derive_role lives in app.chatkit.decode (Phase 7.1 Plan 05 / Gap 6
        # extraction per CONTEXT D-6).
        item_summaries = [
            ChatKitItemSummary(
                id=it.id,
                role=_derive_role(it.data),
                content=it.data if isinstance(it.data, dict) else {},
                created_at=it.created_at,
            )
            for it in items
        ]
        return ConversationDetailResponse(
            conversation=summary,
            turns=turn_details,
            chatkit_items=item_summaries,
        )
