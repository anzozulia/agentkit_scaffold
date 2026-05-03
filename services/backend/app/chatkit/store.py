"""PgChatKitStore — Phase 4 D-06 + Pitfall #1 + CHAT-02.

THE single write path for ChatKit thread/item/attachment state. No code outside this
module writes to chatkit_threads, chatkit_items, or chatkit_attachments. Pitfall #1
enforces ChatKit-as-transport, Postgres-as-source-of-truth.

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

from typing import Any

from chatkit.store import NotFoundError, Store
from chatkit.types import Attachment, FileAttachment, Page, ThreadItem, ThreadMetadata
from pydantic import TypeAdapter
from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.chatkit.context import AgentKitContext
from app.persistence.models.chatkit_attachment import ChatKitAttachment
from app.persistence.models.chatkit_item import ChatKitItem
from app.persistence.models.chatkit_thread import ChatKitThread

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
        self._enforce_thread_owner(thread_id, context)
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
        query = select(ChatKitThread).order_by(
            ChatKitThread.created_at.desc()
            if order == "desc"
            else ChatKitThread.created_at.asc(),
        )
        if after is not None:
            anchor = await context.db_session.execute(
                select(ChatKitThread.created_at).where(ChatKitThread.id == after),
            )
            anchor_ts = anchor.scalar_one_or_none()
            if anchor_ts is not None:
                query = (
                    query.where(ChatKitThread.created_at < anchor_ts)
                    if order == "desc"
                    else query.where(ChatKitThread.created_at > anchor_ts)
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
        ``limit=20, order='desc'``."""
        self._enforce_thread_owner(thread_id, context)
        query = select(ChatKitItem).where(
            ChatKitItem.thread_id == thread_id,
        ).order_by(
            ChatKitItem.created_at.desc()
            if order == "desc"
            else ChatKitItem.created_at.asc(),
        )
        if after is not None:
            anchor = await context.db_session.execute(
                select(ChatKitItem.created_at).where(ChatKitItem.id == after),
            )
            anchor_ts = anchor.scalar_one_or_none()
            if anchor_ts is not None:
                query = (
                    query.where(ChatKitItem.created_at < anchor_ts)
                    if order == "desc"
                    else query.where(ChatKitItem.created_at > anchor_ts)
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
        row count == 0 before send + row count >= 2 after."""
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
