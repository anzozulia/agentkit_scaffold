"""Plan 04-05 Task 2 — pin PgChatKitStore contract + behavior.

RED before GREEN. The Store ABC contract (RESEARCH §4) enumerates 13 abstract
methods + 1 ID-generation override; this test file pins them all. Behavioral
tests use the real Postgres test DB via the ``session`` conftest fixture.

Coverage:
- Subclass relationship: ``PgChatKitStore`` is ``Store[AgentKitContext]``.
- Method count: 12 async + 1 sync override + 1 inherited sync = 14 callable members.
- ``generate_thread_id`` returns ``str(context.user_session.conversation_id)``
  (ARCHITECTURE §3.5 — single ID, two views).
- Stateless: instantiable with no args (no sessionmaker on __init__).
- Thread round-trip: save_thread → load_thread reconstructs ThreadMetadata.
- Thread UPSERT: save_thread twice with same id updates data blob (no PK conflict).
- Thread missing → NotFoundError (NOT FastAPI HTTPException).
- Item round-trip: add_thread_item → load_item.
- Item missing → NotFoundError.
- Attachment round-trip via direct ORM seeding (PgChatKitStore.save_attachment is
  UPDATE-only; the INSERT lives in plan 04-06's AttachmentStoreImpl.write_file).
- Attachment missing → NotFoundError.
- delete_thread cascades items.
- Pitfall #1 grep: no ``.commit()`` / ``.rollback()`` in store.py (SessionDep owns).
"""
from __future__ import annotations

import inspect
import uuid
from datetime import UTC, datetime

import pytest
from sqlalchemy.ext.asyncio import AsyncSession


def _build_thread_metadata(thread_id: str) -> object:
    """Construct a minimally-valid ChatKit ThreadMetadata for round-trip tests."""
    from chatkit.types import ThreadMetadata

    return ThreadMetadata(id=thread_id, created_at=datetime.now(UTC))


def _build_user_message_item(item_id: str, thread_id: str) -> object:
    """Construct a minimally-valid UserMessageItem for round-trip tests."""
    from chatkit.types import InferenceOptions, UserMessageItem

    return UserMessageItem(
        id=item_id,
        thread_id=thread_id,
        created_at=datetime.now(UTC),
        content=[],
        attachments=[],
        inference_options=InferenceOptions(),
    )


async def _seed_conversation(session: AsyncSession, conversation_id: uuid.UUID) -> None:
    """Insert a conversations row so chatkit_attachments FK satisfies."""
    from app.persistence.models.conversation import Conversation

    session.add(
        Conversation(
            id=conversation_id,
            user_name="alice",
            customer_id=uuid.UUID('00000000-0000-0000-0000-000000000999'),
            is_new_customer=True,
        )
    )
    await session.flush()


async def _seed_attachment_row(
    session: AsyncSession,
    *,
    attachment_id: str,
    conversation_id: uuid.UUID,
    filename: str = "doc.pdf",
    mime: str = "application/pdf",
    size: int = 1024,
) -> None:
    """Insert a chatkit_attachments row directly via ORM — mimics what plan
    04-06's AttachmentStoreImpl.write_file will do at INSERT time."""
    from app.persistence.models.chatkit_attachment import ChatKitAttachment

    session.add(
        ChatKitAttachment(
            id=attachment_id,
            conversation_id=conversation_id,
            filename=filename,
            sniffed_mime=mime,
            claimed_mime=mime,
            size_bytes=size,
        )
    )
    await session.flush()


def _build_context(
    session: AsyncSession,
    conversation_id: uuid.UUID | None = None,
    user_name: str = "alice",
) -> object:
    """Build an AgentKitContext for store calls. ``request`` is a sentinel — no
    Store method on this plan touches it."""
    import httpx

    from app.auth.user_session import UserSession
    from app.chatkit.context import AgentKitContext
    from app.crm.client import CrmClient
    from app.pubsub.bus import ConversationBus

    cid = conversation_id or uuid.uuid4()
    return AgentKitContext(
        request=object(),  # type: ignore[arg-type]
        db_session=session,
        user_session=UserSession(
            conversation_id=cid,
            user_name=user_name,
            iat=0,
            exp=2_000_000_000,
        ),
        bus=ConversationBus(),
        crm=CrmClient(http=httpx.AsyncClient()),
        customer_id=uuid.uuid4(),
    )


# ---------------------------------------------------------------------------
# Static contract tests — no DB required
# ---------------------------------------------------------------------------


def test_pgchatkit_store_subclasses_chatkit_store() -> None:
    """Per plan must_haves: PgChatKitStore subclasses chatkit.server.Store[AgentKitContext]."""
    from chatkit.store import Store

    from app.chatkit.store import PgChatKitStore

    assert issubclass(PgChatKitStore, Store), (
        "PgChatKitStore must subclass chatkit.server.Store"
    )


def test_pgchatkit_store_implements_all_thirteen_methods() -> None:
    """13 method bodies (12 async + 1 sync override) per RESEARCH §4.1."""
    from app.chatkit.store import PgChatKitStore

    expected = {
        # Thread (4)
        "load_thread", "save_thread", "delete_thread", "load_threads",
        # Item (5)
        "load_thread_items", "add_thread_item", "save_item", "load_item", "delete_thread_item",
        # Attachment (3)
        "save_attachment", "load_attachment", "delete_attachment",
        # ID gen (1)
        "generate_thread_id",
    }
    have = {name for name in expected if hasattr(PgChatKitStore, name)}
    assert have == expected, f"missing methods: {expected - have}"


def test_pgchatkit_store_is_stateless_instantiable() -> None:
    """No __init__ taking sessionmaker — stateless design (RESEARCH §4.2)."""
    from app.chatkit.store import PgChatKitStore

    store = PgChatKitStore()  # MUST construct with no args
    assert store is not None
    # Sanity: the subclass-of-ABC instantiation succeeds, meaning all abstract
    # methods are implemented.
    assert isinstance(store, PgChatKitStore)


def test_generate_thread_id_returns_conversation_id_string() -> None:
    """ARCHITECTURE §3.5 single-ID two-views: return str(user_session.conversation_id)."""
    import httpx

    from app.auth.user_session import UserSession
    from app.chatkit.context import AgentKitContext
    from app.chatkit.store import PgChatKitStore
    from app.crm.client import CrmClient
    from app.pubsub.bus import ConversationBus

    cid = uuid.uuid4()
    ctx = AgentKitContext(
        request=object(),  # type: ignore[arg-type]
        db_session=object(),  # type: ignore[arg-type]
        user_session=UserSession(
            conversation_id=cid,
            user_name="alice",
            iat=0,
            exp=2_000_000_000,
        ),
        bus=ConversationBus(),
        crm=CrmClient(http=httpx.AsyncClient()),
        customer_id=uuid.uuid4(),
    )
    store = PgChatKitStore()
    assert store.generate_thread_id(ctx) == str(cid)


def test_no_commit_or_rollback_in_store_module() -> None:
    """Pitfall #1 / SessionDep contract: Store methods MUST NOT commit/rollback."""
    import pathlib

    store_path = (
        pathlib.Path(__file__).resolve().parents[1] / "app" / "chatkit" / "store.py"
    )
    text = store_path.read_text()
    assert ".commit()" not in text, "Store methods MUST NOT call .commit() (SessionDep owns)"
    assert ".rollback()" not in text, "Store methods MUST NOT call .rollback() (SessionDep owns)"


def test_no_pitfall_2_anti_patterns_in_store_module() -> None:
    """No ConversationService / IChatKitGateway / MyAgent — must_haves enforces."""
    import pathlib

    store_path = (
        pathlib.Path(__file__).resolve().parents[1] / "app" / "chatkit" / "store.py"
    )
    text = store_path.read_text()
    for forbidden in ("ConversationService", "IChatKitGateway", "MyAgent"):
        assert f"class {forbidden}" not in text, (
            f"Pitfall #2 anti-pattern '{forbidden}' must not exist in store.py"
        )


def test_uses_upsert_pattern_for_save_methods() -> None:
    """save_thread + save_item must use postgresql.insert(...).on_conflict_do_update."""
    import pathlib

    store_path = (
        pathlib.Path(__file__).resolve().parents[1] / "app" / "chatkit" / "store.py"
    )
    text = store_path.read_text()
    # at least 2 UPSERT calls (one each in save_thread + save_item)
    assert text.count("on_conflict_do_update") >= 2, (
        "Expected >= 2 on_conflict_do_update calls (save_thread + save_item)"
    )


def test_imports_notfounderror_from_chatkit_store_module() -> None:
    """Per plan: ``from chatkit.store import NotFoundError``."""
    import pathlib

    store_path = (
        pathlib.Path(__file__).resolve().parents[1] / "app" / "chatkit" / "store.py"
    )
    text = store_path.read_text()
    assert "from chatkit.store import NotFoundError" in text or (
        "NotFoundError" in text and "from chatkit" in text
    ), "Store module must import NotFoundError from chatkit"


def test_async_method_count_at_least_twelve() -> None:
    """12 async methods (4 thread + 5 item + 3 attachment)."""
    from app.chatkit.store import PgChatKitStore

    async_count = sum(
        1
        for name, member in inspect.getmembers(PgChatKitStore, predicate=inspect.isfunction)
        if inspect.iscoroutinefunction(member) and not name.startswith("_")
    )
    assert async_count >= 12, f"Expected >= 12 async methods on PgChatKitStore; got {async_count}"


# ---------------------------------------------------------------------------
# Behavioral tests — real Postgres via the ``session`` fixture
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_save_thread_then_load_thread_round_trip(session: AsyncSession) -> None:
    """save_thread persists JSONB blob; load_thread reconstructs ThreadMetadata."""
    from chatkit.types import ThreadMetadata

    from app.chatkit.store import PgChatKitStore

    store = PgChatKitStore()
    cid = uuid.uuid4()
    ctx = _build_context(session, conversation_id=cid)
    thread_id = str(cid)

    thread = _build_thread_metadata(thread_id)
    await store.save_thread(thread, ctx)  # type: ignore[arg-type]
    await session.flush()

    loaded = await store.load_thread(thread_id, ctx)  # type: ignore[arg-type]
    assert isinstance(loaded, ThreadMetadata)
    assert loaded.id == thread_id


@pytest.mark.asyncio
async def test_add_thread_item_bumps_conversation_last_activity_at(
    session: AsyncSession,
) -> None:
    """Bug A (260507-0hl): add_thread_item UPDATEs Conversation.last_activity_at.

    Covers the user_message INSERT path that does NOT go through
    PersistRunHooks. Without this bump the conversation appears idle to the
    Phase 7.2 lazy idle-promotion in
    ConversationRepo._persist_idle_status_if_needed.
    """
    from sqlalchemy import select

    from app.chatkit.store import PgChatKitStore
    from app.persistence.models.conversation import Conversation

    store = PgChatKitStore()
    cid = uuid.uuid4()
    ctx = _build_context(session, conversation_id=cid)
    thread_id = str(cid)

    # Seed conversations row first — the new add_thread_item UPDATE filters by
    # Conversation.id and would silently no-op without it.
    await _seed_conversation(session, cid)
    # Seed thread (FK target for chatkit_items.thread_id) via save_thread.
    await store.save_thread(_build_thread_metadata(thread_id), ctx)  # type: ignore[arg-type]
    await session.flush()

    # Snapshot last_activity_at BEFORE add_thread_item so we can assert the bump.
    conv_before = (
        await session.execute(
            select(Conversation).where(Conversation.id == cid)
        )
    ).scalar_one()
    before = conv_before.last_activity_at

    item = _build_user_message_item(
        item_id=f"msg_{uuid.uuid4().hex}", thread_id=thread_id,
    )
    await store.add_thread_item(thread_id, item, ctx)  # type: ignore[arg-type]
    await session.commit()

    conv_after = (
        await session.execute(
            select(Conversation).where(Conversation.id == cid)
        )
    ).scalar_one()
    assert conv_after.last_activity_at > before


@pytest.mark.asyncio
async def test_load_thread_raises_notfound_when_missing(session: AsyncSession) -> None:
    """Missing row → chatkit.store.NotFoundError (NOT FastAPI HTTPException)."""
    from chatkit.store import NotFoundError

    from app.chatkit.store import PgChatKitStore

    store = PgChatKitStore()
    ctx = _build_context(session)

    with pytest.raises(NotFoundError):
        await store.load_thread("thread-does-not-exist", ctx)  # type: ignore[arg-type]


@pytest.mark.asyncio
async def test_save_thread_is_upsert(session: AsyncSession) -> None:
    """Calling save_thread twice with same id must UPDATE, not raise PK conflict."""
    from app.chatkit.store import PgChatKitStore

    store = PgChatKitStore()
    cid = uuid.uuid4()
    ctx = _build_context(session, conversation_id=cid)
    thread_id = str(cid)

    thread1 = _build_thread_metadata(thread_id)
    await store.save_thread(thread1, ctx)  # type: ignore[arg-type]
    await session.flush()

    # Second save with same id — should UPDATE not raise.
    thread2 = _build_thread_metadata(thread_id)
    await store.save_thread(thread2, ctx)  # type: ignore[arg-type]
    await session.flush()

    # Still loadable after the second save.
    loaded = await store.load_thread(thread_id, ctx)  # type: ignore[arg-type]
    assert loaded.id == thread_id  # type: ignore[attr-defined]


@pytest.mark.asyncio
async def test_add_thread_item_then_load_item_round_trip(session: AsyncSession) -> None:
    """add_thread_item INSERTs; load_item retrieves + reconstructs ThreadItem."""
    from chatkit.types import UserMessageItem

    from app.chatkit.store import PgChatKitStore

    store = PgChatKitStore()
    cid = uuid.uuid4()
    ctx = _build_context(session, conversation_id=cid)
    thread_id = str(cid)

    # Save thread first (FK target).
    await store.save_thread(_build_thread_metadata(thread_id), ctx)  # type: ignore[arg-type]
    item = _build_user_message_item("msg_test_1", thread_id)
    await store.add_thread_item(thread_id, item, ctx)  # type: ignore[arg-type]
    await session.flush()

    loaded = await store.load_item(thread_id, "msg_test_1", ctx)  # type: ignore[arg-type]
    assert isinstance(loaded, UserMessageItem)
    assert loaded.id == "msg_test_1"
    assert loaded.thread_id == thread_id


@pytest.mark.asyncio
async def test_load_item_raises_notfound_when_missing(session: AsyncSession) -> None:
    """Missing item → NotFoundError."""
    from chatkit.store import NotFoundError

    from app.chatkit.store import PgChatKitStore

    store = PgChatKitStore()
    ctx = _build_context(session)

    with pytest.raises(NotFoundError):
        await store.load_item("thread_x", "msg_does_not_exist", ctx)  # type: ignore[arg-type]


@pytest.mark.asyncio
async def test_save_item_is_upsert(session: AsyncSession) -> None:
    """save_item with existing id must UPDATE, not raise PK conflict."""
    from app.chatkit.store import PgChatKitStore

    store = PgChatKitStore()
    cid = uuid.uuid4()
    ctx = _build_context(session, conversation_id=cid)
    thread_id = str(cid)

    await store.save_thread(_build_thread_metadata(thread_id), ctx)  # type: ignore[arg-type]
    item1 = _build_user_message_item("msg_upsert", thread_id)
    await store.add_thread_item(thread_id, item1, ctx)  # type: ignore[arg-type]
    await session.flush()

    # save_item with same id — should UPDATE not raise.
    item2 = _build_user_message_item("msg_upsert", thread_id)
    await store.save_item(thread_id, item2, ctx)  # type: ignore[arg-type]
    await session.flush()

    loaded = await store.load_item(thread_id, "msg_upsert", ctx)  # type: ignore[arg-type]
    assert loaded.id == "msg_upsert"  # type: ignore[attr-defined]


@pytest.mark.asyncio
async def test_delete_thread_removes_items_too(session: AsyncSession) -> None:
    """delete_thread cascade-deletes items in the same transaction."""
    from chatkit.store import NotFoundError

    from app.chatkit.store import PgChatKitStore

    store = PgChatKitStore()
    cid = uuid.uuid4()
    ctx = _build_context(session, conversation_id=cid)
    thread_id = str(cid)

    await store.save_thread(_build_thread_metadata(thread_id), ctx)  # type: ignore[arg-type]
    await store.add_thread_item(  # type: ignore[arg-type]
        thread_id, _build_user_message_item("msg_a", thread_id), ctx,
    )
    await session.flush()

    await store.delete_thread(thread_id, ctx)  # type: ignore[arg-type]
    await session.flush()

    with pytest.raises(NotFoundError):
        await store.load_thread(thread_id, ctx)  # type: ignore[arg-type]
    with pytest.raises(NotFoundError):
        await store.load_item(thread_id, "msg_a", ctx)  # type: ignore[arg-type]


@pytest.mark.asyncio
async def test_load_attachment_returns_attachment_when_present(
    session: AsyncSession,
) -> None:
    """ChatKit's Attachment is a FileAttachment | ImageAttachment union; load_attachment
    returns one of those concrete subclasses with id + name + mime_type populated."""
    from chatkit.types import FileAttachment, ImageAttachment

    from app.chatkit.store import PgChatKitStore

    store = PgChatKitStore()
    cid = uuid.uuid4()
    ctx = _build_context(session, conversation_id=cid)

    await _seed_conversation(session, cid)
    await _seed_attachment_row(
        session, attachment_id="att_test", conversation_id=cid,
        filename="invoice.pdf", mime="application/pdf",
    )

    loaded = await store.load_attachment("att_test", ctx)  # type: ignore[arg-type]
    assert isinstance(loaded, (FileAttachment, ImageAttachment))
    assert loaded.id == "att_test"
    assert loaded.name == "invoice.pdf"
    assert loaded.mime_type == "application/pdf"


@pytest.mark.asyncio
async def test_load_attachment_raises_notfound_when_missing(session: AsyncSession) -> None:
    """Missing attachment → NotFoundError."""
    from chatkit.store import NotFoundError

    from app.chatkit.store import PgChatKitStore

    store = PgChatKitStore()
    ctx = _build_context(session)
    with pytest.raises(NotFoundError):
        await store.load_attachment("att_does_not_exist", ctx)  # type: ignore[arg-type]


@pytest.mark.asyncio
async def test_delete_attachment_removes_row(session: AsyncSession) -> None:
    """delete_attachment removes the chatkit_attachments row."""
    from chatkit.store import NotFoundError

    from app.chatkit.store import PgChatKitStore

    store = PgChatKitStore()
    cid = uuid.uuid4()
    ctx = _build_context(session, conversation_id=cid)
    await _seed_conversation(session, cid)
    await _seed_attachment_row(session, attachment_id="att_to_delete", conversation_id=cid)

    await store.delete_attachment("att_to_delete", ctx)  # type: ignore[arg-type]
    await session.flush()

    with pytest.raises(NotFoundError):
        await store.load_attachment("att_to_delete", ctx)  # type: ignore[arg-type]


# ---------------------------------------------------------------------------
# CR-02 regression — cross-conversation thread access denied
# ---------------------------------------------------------------------------
#
# Without ``_enforce_thread_owner`` (added in fix(04-CR-02)), a session cookie
# bound to conversation A could drive PgChatKitStore methods (load_thread,
# load_thread_items, add_thread_item, save_item, load_item, delete_thread,
# delete_thread_item) against conversation B's thread_id by crafting a
# ChatKit-protocol payload — the SDK passes the client-supplied thread_id
# through to the Store unchanged. The fix raises ``NotFoundError`` (not
# 403/Forbidden) so the response does not leak whether the foreign thread
# exists.


@pytest.mark.asyncio
async def test_load_thread_rejects_cross_conversation_thread_id(
    session: AsyncSession,
) -> None:
    """CR-02: cookie A using thread_id of conversation B → NotFoundError.

    Seeds two conversations + their thread rows in the database. Builds an
    AgentKitContext for conversation A, then passes conversation B's thread_id
    to every Store method that accepts a thread_id parameter. Each call must
    raise ``chatkit.store.NotFoundError`` regardless of whether the foreign
    thread row actually exists in the DB.
    """
    from chatkit.store import NotFoundError
    from chatkit.types import InferenceOptions, UserMessageItem

    from app.chatkit.store import PgChatKitStore

    store = PgChatKitStore()

    # Two distinct conversations, two distinct contexts.
    cid_a = uuid.uuid4()
    cid_b = uuid.uuid4()
    ctx_a = _build_context(session, conversation_id=cid_a, user_name="alice")
    thread_a = str(cid_a)
    thread_b = str(cid_b)

    # Seed B's thread + item via a temporary B-context so the row exists in
    # the DB. The cross-conv guard must still reject A→B regardless.
    ctx_b = _build_context(session, conversation_id=cid_b, user_name="bob")
    await store.save_thread(_build_thread_metadata(thread_b), ctx_b)  # type: ignore[arg-type]
    item_b = _build_user_message_item("msg_b1", thread_b)
    await store.add_thread_item(thread_b, item_b, ctx_b)  # type: ignore[arg-type]
    await session.flush()

    # Also seed A's thread (so the test confirms the guard fires on the
    # thread_id MISMATCH, not on missing rows on A's side).
    await store.save_thread(_build_thread_metadata(thread_a), ctx_a)  # type: ignore[arg-type]
    await session.flush()

    # Every Store method that takes a thread_id must reject A-context + B-thread_id.
    with pytest.raises(NotFoundError):
        await store.load_thread(thread_b, ctx_a)  # type: ignore[arg-type]

    with pytest.raises(NotFoundError):
        await store.load_thread_items(thread_b, None, 10, "desc", ctx_a)  # type: ignore[arg-type]

    cross_item = UserMessageItem(
        id="msg_cross_attempt",
        thread_id=thread_b,
        created_at=datetime.now(UTC),
        content=[],
        attachments=[],
        inference_options=InferenceOptions(),
    )
    with pytest.raises(NotFoundError):
        await store.add_thread_item(thread_b, cross_item, ctx_a)  # type: ignore[arg-type]

    with pytest.raises(NotFoundError):
        await store.save_item(thread_b, cross_item, ctx_a)  # type: ignore[arg-type]

    with pytest.raises(NotFoundError):
        await store.load_item(thread_b, "msg_b1", ctx_a)  # type: ignore[arg-type]

    with pytest.raises(NotFoundError):
        await store.delete_thread_item(thread_b, "msg_b1", ctx_a)  # type: ignore[arg-type]

    with pytest.raises(NotFoundError):
        await store.delete_thread(thread_b, ctx_a)  # type: ignore[arg-type]

    # save_thread takes a ThreadMetadata — same guard applies via thread.id.
    cross_meta = _build_thread_metadata(thread_b)
    with pytest.raises(NotFoundError):
        await store.save_thread(cross_meta, ctx_a)  # type: ignore[arg-type]

    # And confirm B's row was NOT touched by any of the rejected calls.
    await session.flush()
    survivor = await store.load_thread(thread_b, ctx_b)  # type: ignore[arg-type]
    assert survivor.id == thread_b  # type: ignore[attr-defined]
