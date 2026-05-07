"""RunItemRepo — Phase 7.4 D-03 sibling persistence seam for the run_items table.

This is a SECOND persistence seam alongside PersistRunHooks (which owns Turn +
ToolCall per D-09 / OBS-01). The OBS-01 grep gate at
tests/test_persist_run_hooks.py::test_persist_run_hooks_is_only_turn_writer
scans for the legacy ORM-instance bulk-write idiom (the literal substrings
that match Turn / ToolCall instance writes through Session.add) — RunItemRepo's
bulk_insert uses the SQLAlchemy 2.0 Core Insert idiom via session.execute on a
NEW table (RunItem), so the gate stays valid (the regex is anchored on the
two pre-existing model class names and does NOT match RunItem). PersistRunHooks's
docstring claim "the only place that writes Turn rows or ToolCall rows" stays
accurate because RunItem is a DIFFERENT table.

D-01 LOCKED: rows written ONLY on stream-completion success. Cancelled / errored /
MaxTurnsExceeded runs persist nothing. The caller (respond() in chatkit/server.py)
enforces this by only calling bulk_insert AFTER the async-for-event loop completes
cleanly — see Plan 03.

D-04 LOCKED YAGNI scope: only the 6 RunItem subtypes the seeded agents emit are
supported. The other 7 (MCP*, ToolSearch*, Compaction, ToolApproval) raise
NotImplementedError from project_for_persistence with a fork-extension hint.
CR-04 fix: bulk_insert SKIPS those subtypes (logs at WARN + increments
phase74_input_shape_violations_total{reason="yagni_persist_skipped:<type>"})
rather than aborting the whole batch — preserves YAGNI without the silent
context-loss footgun. Forks adding any of those subtypes extend
project_for_persistence per the log's fork-extension hint.

D-05 reasoning-id strip happens at LOAD time via the SDK helper
run_items_to_input_items(items, reasoning_item_id_policy="omit") — applied by the
caller (build_input_for_run in chatkit/server.py per Plan 03). This repo only
persists the raw model_dump(mode='json') payload (forensic fidelity per D-12).
"""
from __future__ import annotations

import logging
import uuid
from collections.abc import Sequence
from typing import Any

from sqlalchemy import insert, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.obs.metrics import phase74_input_shape_violations_total
from app.persistence.base import (
    SINGLE_TENANT_ORG_ID,  # noqa: F401  — re-export for ADR 0001 documentation
)
from app.persistence.models.run_item import RunItem

logger = logging.getLogger(__name__)

# D-04 LOCKED: the 7 RunItem subtypes that raise NotImplementedError. The set is
# the literal `type` discriminator string from the SDK (verified against
# openai-agents 0.15.1 src/agents/items.py on 2026-05-07).
_UNSUPPORTED_ITEM_TYPES: frozenset[str] = frozenset({
    "mcp_list_tools_item",
    "mcp_approval_request_item",
    "mcp_approval_response_item",
    "tool_search_call_item",
    "tool_search_output_item",
    "compaction_item",
    "tool_approval_item",
})


class RunItemRepo:
    """Phase 7.4 D-03 sibling persistence seam for run_items.

    Plain CRUD over a NEW table — NOT a wrapper around any SDK primitive. The
    four CLAUDE.md-allowed wrappers (Store impl, function_tool defs,
    RequestContext, AdminAuthService) stay intact.
    """

    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def bulk_insert(
        self,
        *,
        items: Sequence[Any],
        conversation_id: uuid.UUID,
        org_id: uuid.UUID,
        run_id: uuid.UUID,
    ) -> int:
        """Insert one row per RunItem in seq order. Returns inserted row count.

        D-01 success-only invariant: caller guarantees `items` is the list of
        RunItems from a SUCCESSFUL Runner.run_streamed run (i.e. result.new_items
        after the async-for-event loop completes cleanly). Cancelled / errored /
        cap-aborted runs MUST NOT call this method (their RunItems are dropped).

        Empty items is a no-op (returns 0).

        Transaction discipline (CR-01 fix): this method does NOT commit. The
        FastAPI session dependency (app/db.py:30) commits at request end, so
        the run_items INSERT lands in the SAME transaction as the post-stream
        metric loop and any D-10 close_open_turn_with_error UPDATE that may
        fire if work after the INSERT raises. A previous version called
        ``await self._db.commit()`` here — that split the request into two
        transactions and made the D-10 error-tag UPDATE land in a DIFFERENT
        transaction than the run_items rows.

        D-04 enforcement (CR-04 fix): each item is projected through
        project_for_persistence; subtypes that raise NotImplementedError are
        skipped (logged + counted via phase74_input_shape_violations_total
        labelled ``yagni_persist_skipped:<item_type>``) so a single unsupported
        item does NOT abort the entire batch and silently drop already-projected
        rows. Forks adding MCP/tool-search/compaction extend
        project_for_persistence; until they do, the seq numbers of persisted
        rows stay contiguous because we increment seq only for kept rows.

        OBS-01 compliance: this method uses the SQLAlchemy 2.0 Core Insert idiom
        (session.execute(insert(RunItem), rows)) NOT the legacy ORM-instance
        Session.add idiom that the grep gate at
        tests/test_persist_run_hooks.py::test_persist_run_hooks_is_only_turn_writer
        scans for on the Turn / ToolCall model class names. The gate stays green.
        """
        if not items:
            return 0
        rows: list[dict[str, Any]] = []
        next_seq = 0
        for item in items:
            try:
                payload = self.project_for_persistence(item)
            except NotImplementedError:
                # CR-04 fix: skip unsupported subtypes rather than aborting the
                # whole batch. The previous behaviour raised mid-loop, abandoning
                # every row already projected — a "successful" run on the wire
                # produced ZERO persisted run_items, and the next turn replayed
                # nothing (silent context loss). Logging at WARN + a labelled
                # Prometheus counter make the YAGNI miss loud so a fork's first
                # MCP/tool-search/compaction emission surfaces as an admin alert
                # instead of a silently-broken replay store.
                phase74_input_shape_violations_total.labels(
                    reason=f"yagni_persist_skipped:{item.type}",
                ).inc()
                logger.warning(
                    "phase74_run_item_subtype_skipped",
                    extra={
                        "item_type": item.type,
                        "conversation_id": str(conversation_id),
                        "run_id": str(run_id),
                        "fork_extension_hint": (
                            "services/backend/app/persistence/repos/run_items.py"
                            ":project_for_persistence"
                        ),
                    },
                )
                continue
            rows.append({
                "id": uuid.uuid4(),
                "org_id": org_id,
                "conversation_id": conversation_id,
                "run_id": run_id,
                "seq": next_seq,
                "item_type": item.type,
                "item_payload": payload,
            })
            next_seq += 1
        if not rows:
            return 0
        await self._db.execute(insert(RunItem), rows)
        # CR-01 fix: do NOT commit here — caller's request-scoped session
        # commits at request end (app/db.py). Premature commit splits the
        # request into two transactions, breaking error-path atomicity for D-10.
        return len(rows)

    async def load_for_replay(
        self,
        *,
        conversation_id: uuid.UUID,
        org_id: uuid.UUID,
    ) -> list[RunItem]:
        """Load all prior RunItems for replay, ordered by (created_at, seq).

        ADR 0001: every SELECT includes the org_id filter — explicit even on
        single-tenant v1 because the index (org_id, conversation_id, seq) is
        shaped for org_id-first lookups and forks running multi-tenant deployments
        need this code path to be invariant-correct.

        Returns RunItem ORM instances; the caller (build_input_for_run in
        chatkit/server.py per Plan 03) is responsible for projecting each item's
        item_payload back to a TResponseInputItem dict via the SDK helper
        run_items_to_input_items(items, reasoning_item_id_policy="omit") which
        satisfies D-04 (skips tool_approval_item) AND D-05 (strips reasoning IDs).

        Empty result is correct for new conversations (no prior runs to replay).
        """
        stmt = (
            select(RunItem)
            .where(
                RunItem.conversation_id == conversation_id,
                RunItem.org_id == org_id,
            )
            .order_by(RunItem.created_at.asc(), RunItem.seq.asc())
        )
        result = await self._db.execute(stmt)
        return list(result.scalars().all())

    def project_for_persistence(self, item: Any) -> dict[str, Any]:
        """Project a RunItem to its JSONB persistence payload.

        D-04 LOCKED: only the 6 supported subtypes pass through; the other 7 raise
        NotImplementedError with a fork-extension hint pointing to THIS file.

        For supported subtypes, the projection is:
        - If item.raw_item is a Pydantic model (MessageOutputItem, ToolCallItem,
          HandoffCallItem, ReasoningItem): call item.raw_item.model_dump(mode="json").
        - If item.raw_item is already a dict (ToolCallOutputItem, HandoffOutputItem):
          return it directly (defensive shallow copy).

        The repo persists the RAW payload (forensic fidelity per D-12). The
        to_input_item() projection — including the D-05 reasoning-id strip — happens
        at LOAD time via the SDK helper run_items_to_input_items.
        """
        item_type = item.type
        if item_type in _UNSUPPORTED_ITEM_TYPES:
            raise NotImplementedError(
                f"Phase 7.4 YAGNI: {item_type} not seeded in v1; commercial forks "
                f"adding MCP/tool-search/compaction extend "
                f"services/backend/app/persistence/repos/run_items.py:project_for_persistence"
            )
        raw = item.raw_item
        if isinstance(raw, dict):
            return dict(raw)
        return raw.model_dump(mode="json")
