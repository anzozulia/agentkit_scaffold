"""PgChatKitStore — Phase 4 D-06 + Pitfall #1 + CHAT-02.

THE single write path for ChatKit thread/item/attachment state. No code outside this
module writes to chatkit_threads, chatkit_items, or chatkit_attachments. Pitfall #1
enforces ChatKit-as-transport, Postgres-as-source-of-truth.

CR-04 mitigation lives in ``delete_thread``: when a thread is deleted, all
``chatkit_attachments`` rows for that conversation are removed AND best-effort
on-disk byte cleanup runs against ``ATTACHMENT_DIR`` (D-05 local volume). This
closes the orphan-rows + privacy-regression hole the standard-depth review
identified — without it, a user who deletes their thread still has their
uploaded PDFs/images on disk and orphaned in ``chatkit_attachments``. The
on-disk wipe uses ``asyncio.to_thread(unlink, missing_ok=True)`` and is
best-effort by design; a failed unlink should not block the row deletion (the
DB is the source of truth for what is "live" — D-18 WRITE-only retention).

SC5 satisfaction lives partly here (the actual ``add_thread_item`` INSERT) and partly
in ``chatkit.agents.stream_agent_response`` (which calls ``add_thread_item`` exactly
once per finalized ThreadItem). Together they guarantee "thread + item rows persist
exactly once."

Design notes (RESEARCH §4):

- **Stateless** — no ``__init__`` taking sessionmaker. Phase 5 keeps this design.
- **Session via context** — every method receives ``context: AgentKitContext`` and
  reads ``context.db_session``. NO commit/rollback inside Store methods (SessionDep
  in ``app/db.py`` handles transaction lifecycle).
- ``generate_thread_id`` returns ``str(user_session.conversation_id)`` — single ID,
  two views per ARCHITECTURE §3.5.
- UPSERT pattern for ``save_thread`` / ``save_item`` — PostgreSQL
  ``ON CONFLICT (id) DO UPDATE`` via ``sqlalchemy.dialects.postgresql.insert``.

ChatKit type notes:

- ``ThreadItem`` and ``Attachment`` are *discriminated unions* (``UserMessageItem |
  AssistantMessageItem | ...`` and ``FileAttachment | ImageAttachment``
  respectively). Reconstruction from the JSONB blob therefore goes through a
  ``pydantic.TypeAdapter`` rather than a ``.model_validate`` classmethod.
- ``ThreadMetadata`` is a concrete Pydantic model and uses ``.model_validate``
  directly.

Phase 5 swap point: this file is UNCHANGED in Phase 5. Plan 04-07 mounts the
single global ``PgChatKitStore()`` instance on ``app.state.chatkit_server.store``;
Phase 5 only edits ``respond()`` inside ``AgentKitServer``.
"""
from __future__ import annotations

import asyncio
import logging
import uuid
from datetime import UTC, datetime
from typing import Any

from chatkit.store import NotFoundError, Store
from chatkit.types import Attachment, FileAttachment, Page, ThreadItem, ThreadMetadata
from pydantic import TypeAdapter
from sqlalchemy import delete, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.chatkit.context import AgentKitContext
from app.persistence.base import SINGLE_TENANT_ORG_ID
from app.persistence.models.chatkit_attachment import ChatKitAttachment
from app.persistence.models.chatkit_item import ChatKitItem
from app.persistence.models.chatkit_thread import ChatKitThread
from app.persistence.models.conversation import Conversation

logger = logging.getLogger(__name__)

# Discriminated unions can't use ``.model_validate``; build TypeAdapters once at
# import time so each call to load_item / load_thread_items pays only the
# validate-Python cost (no per-call adapter construction).
_THREAD_ITEM_ADAPTER: TypeAdapter[ThreadItem] = TypeAdapter(ThreadItem)


class PgChatKitStore(Store[AgentKitContext]):
    """The ONLY write path to chatkit_threads / chatkit_items / chatkit_attachments.

    Generic over :class:`AgentKitContext`. **Stateless** — single instance lives
    on ``app.state.chatkit_server.store``; the AsyncSession arrives via
    ``context.db_session`` per call.
    """

    # ---------------------------------------------------------------
    # ID generators
    # ---------------------------------------------------------------

    def generate_thread_id(self, context: AgentKitContext) -> str:
        """Return the ALREADY-MINTED conversation_id (ARCHITECTURE §3.5 — single
        ID, two views).

        ChatKit's default would mint a random ``thread_<uuid>`` string and break
        the join with the ``conversations`` table. AgentKit's session endpoint
        (plan 04-08) inserts the ``Conversation`` row first, binds the cookie,
        then ChatKit's protocol POST runs against the same UUID. The Store sees
        that ID via ``context.user_session.conversation_id`` and returns it
        verbatim.
        """
        return str(context.user_session.conversation_id)

    # ``generate_item_id`` is inherited from the Store base (default = e.g.
    # ``msg_<uuid_hex>``); acceptable for ``chatkit_items.id`` (String(255) PK).

    # ---------------------------------------------------------------
    # CR-02 mitigation — cross-conversation authorization helper
    # ---------------------------------------------------------------
    #
    # The ChatKit-protocol POST body carries a client-specified ``thread_id``;
    # without a per-method check, a session cookie for conversation A could
    # drive ``add_thread_item`` / ``load_thread_items`` against conversation
    # B's thread (T-04-05 class, but on the thread/item surface — symmetric to
    # the read_file per-conv guard at app/chatkit/attachments.py L351).
    #
    # ``generate_thread_id`` already pins create-flow to the cookie (returns
    # ``str(context.user_session.conversation_id)``); this helper closes the
    # existing-thread surface. We raise ``NotFoundError`` rather than a 403 so
    # the response does not leak whether the foreign thread exists.
    @staticmethod
    def _enforce_thread_owner(thread_id: str, context: AgentKitContext) -> None:
        if thread_id != str(context.user_session.conversation_id):
            raise NotFoundError(f"Thread {thread_id} not found")

    # ---------------------------------------------------------------
    # Thread methods (4)
    # ---------------------------------------------------------------

    async def load_thread(
        self, thread_id: str, context: AgentKitContext,
    ) -> ThreadMetadata:
        self._enforce_thread_owner(thread_id, context)
        row = await context.db_session.execute(
            select(ChatKitThread).where(ChatKitThread.id == thread_id),
        )
        instance = row.scalar_one_or_none()
        if instance is None:
            raise NotFoundError(f"Thread {thread_id} not found")
        return ThreadMetadata.model_validate(instance.data)

    async def save_thread(
        self, thread: ThreadMetadata, context: AgentKitContext,
    ) -> None:
        self._enforce_thread_owner(thread.id, context)
        data_blob: dict[str, Any] = thread.model_dump(mode="json")
        stmt = pg_insert(ChatKitThread).values(
            id=thread.id,
            user_id=context.user_session.user_name,
            data=data_blob,
        ).on_conflict_do_update(
            index_elements=["id"],
            set_={"data": data_blob},
        )
        await context.db_session.execute(stmt)

    async def delete_thread(
        self, thread_id: str, context: AgentKitContext,
    ) -> None:
        """Delete the thread + all associated state.

        CR-04 mitigation: also wipes ``chatkit_attachments`` rows AND on-disk
        bytes for the conversation. ``thread_id == str(conversation_id)``
        (single ID, two views per ARCHITECTURE §3.5) so the attachments filter
        is by ``conversation_id``.

        On-disk byte deletion is best-effort: a failed unlink is logged but
        does not block the row deletion (D-18 WRITE-only retention treats DB
        as source of truth for "live" attachments). The lazy import of
        ``ATTACHMENT_DIR`` avoids a circular import (``app.chatkit.attachments``
        imports from ``app.chatkit.context``; this module also imports that
        same context module).
        """
        self._enforce_thread_owner(thread_id, context)

        # CR-04: wipe attachments rows + on-disk bytes BEFORE deleting items/thread.
        # thread_id IS str(conversation_id) per generate_thread_id contract.
        from app.chatkit.attachments import ATTACHMENT_DIR  # lazy — no cycle

        try:
            conv_id = uuid.UUID(thread_id)
        except ValueError:
            # Defensive: if thread_id isn't a UUID we still need to clean up
            # items + thread but skip the attachment wipe (no rows can match).
            conv_id = None

        if conv_id is not None:
            att_rows = await context.db_session.execute(
                select(ChatKitAttachment).where(
                    ChatKitAttachment.conversation_id == conv_id,
                ),
            )
            attachment_ids = [att.id for att in att_rows.scalars()]

            # Best-effort on-disk byte cleanup. asyncio.to_thread + missing_ok=True
            # keeps unlink off the event loop and tolerates already-removed files.
            for attachment_id in attachment_ids:
                for candidate in ATTACHMENT_DIR.glob(f"{attachment_id}.*"):
                    try:
                        await asyncio.to_thread(candidate.unlink, missing_ok=True)
                    except OSError:
                        logger.warning(
                            "delete_thread: failed to unlink attachment bytes",
                            extra={"attachment_id": attachment_id, "path": str(candidate)},
                            exc_info=True,
                        )

            await context.db_session.execute(
                delete(ChatKitAttachment).where(
                    ChatKitAttachment.conversation_id == conv_id,
                ),
            )

        await context.db_session.execute(
            delete(ChatKitItem).where(ChatKitItem.thread_id == thread_id),
        )
        await context.db_session.execute(
            delete(ChatKitThread).where(ChatKitThread.id == thread_id),
        )

    async def load_threads(
        self,
        limit: int,
        after: str | None,
        order: str,
        context: AgentKitContext,
    ) -> Page[ThreadMetadata]:
        """List threads with composite-cursor pagination.

        WR-07: cursor is ``(created_at, id)`` not just ``created_at``. Two
        threads can share the same ``created_at`` microsecond under
        burst-create scenarios (Python-side ``datetime.now(UTC)`` resolution
        is microseconds, but timing windows still produce ties). A
        timestamp-only cursor either skips or duplicates rows on the tie. The
        composite cursor breaks ties by ``id`` (string PK; lexicographic
        order is stable and deterministic).
        """
        # Order by (created_at, id) so the tiebreaker is part of the SQL sort
        # itself — cursor comparisons below use the same ordering.
        if order == "desc":
            query = select(ChatKitThread).order_by(
                ChatKitThread.created_at.desc(), ChatKitThread.id.desc(),
            )
        else:
            query = select(ChatKitThread).order_by(
                ChatKitThread.created_at.asc(), ChatKitThread.id.asc(),
            )
        if after is not None:
            anchor = await context.db_session.execute(
                select(ChatKitThread.created_at).where(ChatKitThread.id == after),
            )
            anchor_ts = anchor.scalar_one_or_none()
            if anchor_ts is not None:
                # WR-07 composite cursor: row is "after" the anchor when
                # (created_at, id) compares strictly past (anchor_ts, after).
                if order == "desc":
                    query = query.where(
                        (ChatKitThread.created_at < anchor_ts)
                        | (
                            (ChatKitThread.created_at == anchor_ts)
                            & (ChatKitThread.id < after)
                        ),
                    )
                else:
                    query = query.where(
                        (ChatKitThread.created_at > anchor_ts)
                        | (
                            (ChatKitThread.created_at == anchor_ts)
                            & (ChatKitThread.id > after)
                        ),
                    )
        query = query.limit(limit + 1)
        rows = (await context.db_session.execute(query)).scalars().all()
        has_more = len(rows) > limit
        data_rows = list(rows[:limit])
        page_data = [ThreadMetadata.model_validate(r.data) for r in data_rows]
        return Page(
            data=page_data,
            has_more=has_more,
            after=str(data_rows[-1].id) if data_rows and has_more else None,
        )

    # ---------------------------------------------------------------
    # Item methods (5)
    # ---------------------------------------------------------------

    async def load_thread_items(
        self,
        thread_id: str,
        after: str | None,
        limit: int,
        order: str,
        context: AgentKitContext,
    ) -> Page[ThreadItem]:
        """Used by ``respond()`` (plan 04-07) to load history. Sample uses
        ``limit=20, order='desc'``.

        WR-07: same composite-cursor fix as ``load_threads`` — the timestamp
        is broken by ``id`` so burst-inserted items with the same
        microsecond-precision ``created_at`` paginate cleanly.
        """
        self._enforce_thread_owner(thread_id, context)
        if order == "desc":
            query = select(ChatKitItem).where(
                ChatKitItem.thread_id == thread_id,
            ).order_by(
                ChatKitItem.created_at.desc(), ChatKitItem.id.desc(),
            )
        else:
            query = select(ChatKitItem).where(
                ChatKitItem.thread_id == thread_id,
            ).order_by(
                ChatKitItem.created_at.asc(), ChatKitItem.id.asc(),
            )
        if after is not None:
            anchor = await context.db_session.execute(
                select(ChatKitItem.created_at).where(ChatKitItem.id == after),
            )
            anchor_ts = anchor.scalar_one_or_none()
            if anchor_ts is not None:
                if order == "desc":
                    query = query.where(
                        (ChatKitItem.created_at < anchor_ts)
                        | (
                            (ChatKitItem.created_at == anchor_ts)
                            & (ChatKitItem.id < after)
                        ),
                    )
                else:
                    query = query.where(
                        (ChatKitItem.created_at > anchor_ts)
                        | (
                            (ChatKitItem.created_at == anchor_ts)
                            & (ChatKitItem.id > after)
                        ),
                    )
        query = query.limit(limit + 1)
        rows = (await context.db_session.execute(query)).scalars().all()
        has_more = len(rows) > limit
        data_rows = list(rows[:limit])
        page_data = [_THREAD_ITEM_ADAPTER.validate_python(r.data) for r in data_rows]
        return Page(
            data=page_data,
            has_more=has_more,
            after=str(data_rows[-1].id) if data_rows and has_more else None,
        )

    async def add_thread_item(
        self,
        thread_id: str,
        item: ThreadItem,
        context: AgentKitContext,
    ) -> None:
        """SC5 LOAD-BEARING — ``chatkit.agents.stream_agent_response`` calls this
        exactly once per finalized ThreadItem. Plan 04-08's smoke test asserts
        row count == 0 before send + row count >= 2 after.

        Plan 07.2-14: when the item is a user_message, publish a UserMessageAdded
        event to the ConversationBus so admin Conversation Detail can render the
        user bubble live without a REST refetch. The lossy-by-design semantics
        from Phase 5 D-21 still apply — if no admin WS is subscribed, the event
        is silently dropped (next admin connect picks up the message via the
        snapshot). Publish is best-effort: failures are logged and swallowed
        so the chatkit response stream is never broken by an observability
        side-effect.
        """
        self._enforce_thread_owner(thread_id, context)
        data_blob: dict[str, Any] = item.model_dump(mode="json")
        stmt = pg_insert(ChatKitItem).values(
            id=item.id,
            thread_id=thread_id,
            user_id=context.user_session.user_name,
            data=data_blob,
        )
        # No ON CONFLICT — ``add_thread_item`` is for NEW items; ``save_item``
        # handles UPDATE.
        await context.db_session.execute(stmt)
        # Bug A fix (260507-0hl): bump Conversation.last_activity_at on every
        # persisted ChatKit item. Covers BOTH the user_message path (which
        # doesn't go through PersistRunHooks) AND the assistant-item path —
        # either bump leaves last_activity_at correctly past the row default,
        # unblocking the Phase 7.2 lazy idle-promotion in
        # ConversationRepo._persist_idle_status_if_needed. We use
        # datetime.now(UTC) (not item.created_at) because ChatKit emits
        # naive timestamps at this surface (see the existing tz-aware coercion
        # block below for the user_message branch); using now(UTC) keeps the
        # column tz-aware and matches the row default plus the PersistRunHooks
        # bumps elsewhere in the codebase.
        await context.db_session.execute(
            update(Conversation)
            .where(
                Conversation.id == context.user_session.conversation_id,
                Conversation.org_id == SINGLE_TENANT_ORG_ID,
            )
            .values(last_activity_at=datetime.now(UTC))
        )
        # 07.2-14: live-publish user messages so admin sees them without refresh.
        if data_blob.get("type") == "user_message":
            try:
                from app.pubsub.events import UserMessageAdded
                # ChatKit's item.created_at is naive (no tzinfo). REST snapshot
                # path produces Z-suffixed UTC, but a naive datetime serialised
                # to JSON loses the implicit-UTC info → JS new Date() reads it
                # as local time, off-by-N-hours, and sorts the user bubble to
                # the wrong position (top instead of bottom). Force tz-aware
                # UTC before publish so the wire format matches REST.
                created_at_raw = getattr(item, "created_at", None) or datetime.now(UTC)
                created_at_utc = (
                    created_at_raw.replace(tzinfo=UTC)
                    if created_at_raw.tzinfo is None
                    else created_at_raw
                )
                ev = UserMessageAdded(
                    conversation_id=context.user_session.conversation_id,
                    chatkit_item_id=item.id,
                    created_at=created_at_utc,
                    data=data_blob,
                )
                await context.bus.publish(ev)
            except Exception:
                logger.exception("UserMessageAdded publish failed", extra={"thread_id": thread_id, "item_id": item.id})

    async def save_item(
        self,
        thread_id: str,
        item: ThreadItem,
        context: AgentKitContext,
    ) -> None:
        """UPSERT — used when ChatKit replays an item (e.g. ``ThreadItemReplacedEvent``)."""
        self._enforce_thread_owner(thread_id, context)
        data_blob: dict[str, Any] = item.model_dump(mode="json")
        stmt = pg_insert(ChatKitItem).values(
            id=item.id,
            thread_id=thread_id,
            user_id=context.user_session.user_name,
            data=data_blob,
        ).on_conflict_do_update(
            index_elements=["id"],
            set_={"data": data_blob},
        )
        await context.db_session.execute(stmt)

    async def load_item(
        self,
        thread_id: str,
        item_id: str,
        context: AgentKitContext,
    ) -> ThreadItem:
        self._enforce_thread_owner(thread_id, context)
        row = await context.db_session.execute(
            select(ChatKitItem).where(
                ChatKitItem.thread_id == thread_id,
                ChatKitItem.id == item_id,
            ),
        )
        instance = row.scalar_one_or_none()
        if instance is None:
            raise NotFoundError(
                f"Item {item_id} on thread {thread_id} not found",
            )
        return _THREAD_ITEM_ADAPTER.validate_python(instance.data)

    async def delete_thread_item(
        self,
        thread_id: str,
        item_id: str,
        context: AgentKitContext,
    ) -> None:
        self._enforce_thread_owner(thread_id, context)
        await context.db_session.execute(
            delete(ChatKitItem).where(
                ChatKitItem.thread_id == thread_id,
                ChatKitItem.id == item_id,
            ),
        )

    # ---------------------------------------------------------------
    # Attachment methods (3) — operate on chatkit_attachments (plan 04-04)
    # ---------------------------------------------------------------

    async def save_attachment(
        self,
        attachment: Attachment,
        context: AgentKitContext,
    ) -> None:
        """UPDATE-only — :class:`AttachmentStoreImpl` (plan 04-06) does the initial
        INSERT inside ``write_file`` with all 8 typed columns. This method handles
        ChatKit-driven metadata updates (e.g. filename rename). The typed columns
        (sniffed/claimed/size) are immutable post-validation."""
        existing = await context.db_session.execute(
            select(ChatKitAttachment).where(ChatKitAttachment.id == attachment.id),
        )
        instance = existing.scalar_one_or_none()
        if instance is not None:
            new_filename = getattr(attachment, "name", None)
            if new_filename:
                instance.filename = new_filename
            return
        raise NotFoundError(
            f"Attachment {attachment.id} has no chatkit_attachments row — "
            "AttachmentStoreImpl.write_file must INSERT first.",
        )

    async def load_attachment(
        self,
        attachment_id: str,
        context: AgentKitContext,
    ) -> Attachment:
        row = await context.db_session.execute(
            select(ChatKitAttachment).where(ChatKitAttachment.id == attachment_id),
        )
        instance = row.scalar_one_or_none()
        if instance is None:
            raise NotFoundError(f"Attachment {attachment_id} not found")
        # Reconstruct as FileAttachment — the discriminated-union default
        # carries the same id/name/mime_type slots as ImageAttachment. Plan
        # 04-06 may upgrade this to branch on sniffed_mime if image-preview
        # rendering needs ImageAttachment specifically; for the Phase 4 demo
        # FileAttachment is the safe default (downloads via attachment URL).
        return FileAttachment(
            id=instance.id,
            name=instance.filename,
            mime_type=instance.sniffed_mime,
        )

    async def delete_attachment(
        self,
        attachment_id: str,
        context: AgentKitContext,
    ) -> None:
        """Phase 4 D-18: WRITE-only retention (no cleanup job). ChatKit may still
        invoke this via item-cascade — implement row deletion (on-disk bytes
        cleanup is :class:`AttachmentStoreImpl`'s concern in plan 04-06)."""
        await context.db_session.execute(
            delete(ChatKitAttachment).where(ChatKitAttachment.id == attachment_id),
        )
