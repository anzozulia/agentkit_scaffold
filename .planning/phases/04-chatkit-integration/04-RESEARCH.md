# Phase 4: ChatKit Integration - Research

**Researched:** 2026-05-03
**Domain:** OpenAI ChatKit Python self-hosted server + Agents SDK + FastAPI cookie auth + attachment validation
**Confidence:** HIGH (every load-bearing claim verified against the openai-chatkit, openai-chatkit-advanced-samples, and chatkit-js source on GitHub or via Context7-indexed docs)

---

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions

- **D-01:** HttpOnly cookie identity model. Backend issues `Set-Cookie` at `/api/chatkit/session` time. Subsequent `/api/chatkit*` requests carry the cookie automatically. NOT bearer token, NOT localStorage.
- **D-02:** One-call mint at `/api/chatkit/session` — atomic. Single endpoint validates body `{user_name}`, INSERTs `Conversation` row, issues `Set-Cookie`, mints `client_secret`, returns `{client_secret, conversation_id}`. **Researcher MUST NOT introduce a separate `/api/users/session` endpoint.**
- **D-03:** Cookie payload = signed JWT (HS256), separate `USER_SESSION_SECRET`. Reuses Phase 3's PyJWT helper at `services/backend/app/auth/jwt.py` (algorithms=["HS256"] list defense + options={"require": [...]} required-claim enforcement). Required claims for user session: `["sub", "user_name", "iat", "exp"]`. Separate USER_SESSION_SECRET (NOT JWT_SECRET reuse).
- **D-04:** Sliding 1h TTL refreshed on `/api/chatkit` activity. Every successful `/api/chatkit*` request reissues `Set-Cookie` with `exp = now + 3600s`. Idle ≥1h → 401 → FE re-prompts name screen.
- **D-05:** Local Docker volume for byte storage. Named volume `backend_attachments` mounted at `/app/runtime_attachments/`. **Researcher MUST NOT pick MinIO or Postgres bytea.**
- **D-06:** Dedicated `chatkit_attachments` table. Phase 4 owns its own Alembic migration. **Researcher MUST NOT pick "JSONB-only on `chatkit_items`" or "both."**
- **D-07:** `filetype.py` for MIME sniffing (pure-Python, NO libmagic). 4 reject paths (oversize 413, allowlist miss 415, MIME mismatch 415, accepted). **Researcher MUST NOT pick `python-magic`.**
- **D-08:** 25MB attachment cap. `MAX_ATTACHMENT_BYTES = 26_214_400`. Allowlist: `image/png`, `image/jpeg`, `image/webp`, `application/pdf`.

### Claude's Discretion

- **D-09:** Stub `respond()` shape — closest-to-Phase-5 echo Agent piped through `chatkit.agents.stream_agent_response`. Researcher confirms exact shape + tests-vs-real-OpenAI posture.
- **D-10:** CORSMiddleware with env-driven `FRONTEND_ORIGINS` allowlist. `allow_credentials=True` mandatory.
- **D-11:** `/api/chatkit/refresh` wire shape — verify exact `openai-chatkit==1.6.3` refresh API name + req/res shape.
- **D-12:** `_DEV_DEFAULTS` extension with `chatkit_domain_key` + `user_session_secret` entries.
- **D-13:** Test posture mirrors Phase 3 D-16. Mock `openai.chatkit.sessions.create/refresh` + `Runner.run_streamed` at fixture level.
- **D-14:** `pyproject.toml` deps: `openai-chatkit`, `openai-agents`, `openai`, `filetype`, verify `python-multipart`.
- **D-15:** `.env.example` adds `USER_SESSION_SECRET`, `USER_SESSION_TTL_SECONDS`, `FRONTEND_ORIGINS`, optional `MAX_ATTACHMENT_BYTES`, optional `ECHO_STUB_MODEL`.
- **D-16:** Prompt-injection guardrail deferred to Phase 5 (AI-08).
- **D-17:** Per-conversation auth + Cache-Control on attachment content endpoint.
- **D-18:** Write-only attachment lifecycle in Phase 4 (no cleanup).

### Deferred Ideas (OUT OF SCOPE)

- Real Agents SDK orchestration (triage + 3 subagents) — **Phase 5**
- `PersistRunHooks` + Prometheus turn metrics + `ConversationBus` — **Phase 5**
- Per-agent `input_guardrail` for prompt injection — **Phase 5**
- Per-agent least-privilege tool subsets — **Phase 5**
- Admin REST + WebSocket — **Phase 6**
- User frontend pre-chat name screen + ChatKit panel — **Phase 7** (Phase 4 produces the backend contract only)
- Grafana provisioning + offline LLM cassettes — **Phase 8**
- Attachment retention/cleanup — **Phase 8** demo seed or fork-time
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| **CHAT-01** | Mount `ChatKitServer` (subclass `AgentKitServer`) as single `POST /api/chatkit` | §3 (idiomatic FastAPI mount), §4 (ChatKitServer subclass), §6 (echo stub respond) |
| **CHAT-02** | `PgChatKitStore` against Postgres = only write path for thread/item state | §5 (Store ABC contract + 13 abstract methods to implement) |
| **CHAT-03** | `POST /api/chatkit/session` mints `client_secret` server-side, binds to user name | §6 (revised wire shape after self-hosted-vs-hosted clarification), §7 (cookie posture) |
| **CHAT-04** | `POST /api/chatkit/refresh` for near-expiry rotation | §6 (refresh contract — see "CRITICAL Self-Hosted vs Hosted Clarification") |
| **CHAT-05** | Image + document attachments validated by size + MIME sniff + allowlist | §7 (filetype.py pipeline), §8 (LocalAttachmentStore reference + custom validator overlay) |
| **CHAT-06** | Startup fails loudly if `CHATKIT_DOMAIN_KEY` missing or `domain_pk_local_dev` in production | §9 (`_DEV_DEFAULTS` extension; no validator code change) |
</phase_requirements>

---

## 1. Executive Summary

Five things the planner needs to know before writing PLAN.md files:

1. **CRITICAL — Self-hosted vs OpenAI-hosted ChatKit are TWO different patterns, and CONTEXT.md conflates them.** This project uses the **self-hosted** pattern: `openai-chatkit==1.6.3` Python SDK with our own `ChatKitServer` subclass and `Store` impl. In that pattern, the FE points `useChatKit({ api: { url: "/api/chatkit", domainKey } })` directly at our backend — NO `client_secret`, NO `getClientSecret`, NO `openai.chatkit.sessions.create()` server call. The `client_secret` mechanism (which CHAT-03 / CHAT-04 / D-11 reference) is for the **OpenAI-hosted** pattern (Agent Builder workflows). The planner must reconcile this in plan-write: either (a) drop `client_secret` minting entirely and treat `/api/chatkit/session` as a pure cookie-issuance endpoint that returns `{conversation_id}` only (RECOMMENDED — matches the architecture's "self-hosted ChatKit" decision), or (b) implement a synthetic server-issued opaque token for the FE to pass back, with the server validating it's tied to an active cookie (over-engineered for a project that already has cookie auth). See §6 for the full analysis and recommendation.

2. **`Store` is generic over `TContext`; PgChatKitStore receives the DB session through the per-request `context` argument** that ChatKit threads through every Store method. This means PgChatKitStore does NOT need to manage its own sessionmaker or be sessionmaker-bound at startup — it just calls `await context.session.execute(...)` inside each method. This dramatically simplifies the wiring: one global `app.state.chatkit_server` constructed at lifespan startup with `PgChatKitStore()` (stateless), and the FastAPI POST handler builds an `AgentKitContext` with the request-scoped session before passing it to `server.process()`.

3. **The customer-support sample's `LocalAttachmentStore` is a reference shape, NOT a drop-in.** It uses an in-memory `_files: dict[str, bytes]` and a 5MB image-only validator. Phase 4's local-volume + 25MB cap + 4-type allowlist + filetype-sniff overlay is a custom subclass that overrides `_validate_size`, `_validate_mime_type`, plus `write_file` (to stream-to-disk and re-validate via filetype on the bytes ChatKit hands us). The 13 Store abstract methods are unchanged — implement all of them; 9 of them are pure JSONB read/write against `chatkit_threads` + `chatkit_items`, and 3 of them write to `chatkit_attachments`.

4. **The echo-stub respond() shape that satisfies SC5 ("thread + item rows persist exactly once via the Store") is exactly the customer-support sample's respond() body, minus the customer-profile prepend and minus the title-generation task.** Three lines of substance: `Runner.run_streamed(echo_agent, input_items, context=AgentContext(...))`, `async for ev in stream_agent_response(...)`, `yield ev`. `stream_agent_response` is the helper that calls `Store.add_thread_item` once per `ThreadItem` — that's where SC5's "exactly once" semantics live. We do NOT need to reimplement the bridge.

5. **Test posture: monkeypatch `Runner.run_streamed` to return a fake async iterator of pre-baked `ThreadStreamEvent` items.** The Agents SDK has no built-in fake model adapter; the cleanest way to test "respond() persists thread + item rows exactly once" is to swap the LLM call entirely and verify Store side-effects via direct SQL count assertions on `chatkit_threads` + `chatkit_items`. This matches Phase 1 D-14's "unit-mocks layer" of the layered LLM-mocking strategy.

**Primary recommendation:** Reconcile self-hosted-vs-hosted upfront in plan-write (§6), then mirror the customer-support sample's file structure (`app/chatkit/{server.py, store.py, attachments.py, context.py}` + `app/api/chatkit.py` two-router pattern from CONTEXT.md), with PgChatKitStore stateless and session-acquired-via-context.

---

## 2. SDK Verification

Verified against PyPI on 2026-05-03 (today).

| Package | Pinned in STACK.md | Latest on PyPI 2026-05-03 | Action | Source |
|---------|--------------------|----------------------------|--------|--------|
| `openai-chatkit` | `>=1.6,<2` (1.6.3) | **1.6.3** (Mar 4, 2026) | Pin matches; no bump needed | [PyPI: openai-chatkit](https://pypi.org/project/openai-chatkit/) |
| `openai-agents` | `>=0.15,<1` (0.15.0) | **0.15.1** (May 2, 2026) | Bump compatible — `>=0.15,<1` covers it. The 0.15.1 patch shipped yesterday. No breaking changes documented. | [PyPI: openai-agents](https://pypi.org/project/openai-agents/) |
| `openai` | `>=2.33` | (transitive — version verified at install time by openai-chatkit + openai-agents) | Use `>=2.33` floor as locked | [PyPI: openai](https://pypi.org/project/openai/) |
| `filetype` | not yet pinned | **1.2.0** (Nov 2, 2022 — stable) | Add `filetype>=1.2,<2` | [PyPI: filetype](https://pypi.org/project/filetype/) |
| `python-multipart` | (Phase 1 confirmed transitive via fastapi[standard]) | **0.0.20+** | Verify in pyproject; explicit pin `python-multipart>=0.0.20` if not present | (Phase 1 stack lock) |

**Breaking change check:** No openai-chatkit 1.6.x → 1.6.3 changelog entries indicate breaking API changes to `Store`, `ChatKitServer`, `AttachmentStore`, or `chatkit.agents.stream_agent_response`. The customer-support sample on `main` branch as of today imports `from chatkit.server import ChatKitServer, StreamingResult` and `from chatkit.agents import AgentContext, stream_agent_response` — exactly the same imports openai-chatkit 1.6.3 ships.

**openai-chatkit-advanced-samples customer-support pyproject** [VERIFIED: GitHub raw fetch 2026-05-03] pins:
- `openai-chatkit>=1.6.0,<1.7.0` ✓ (matches our `>=1.6,<2`)
- `fastapi>=0.114.1,<0.116` (older than ours — our 0.136.x is fine; ChatKit's API is fastapi-version-agnostic per the Request/Response.body() pattern)
- `uvicorn[standard]>=0.36,<0.37` (older than ours — our 0.46.x is fine)
- `openai>=1.40` (older — our `>=2.33` is the GPT-5 floor)

**The customer-support sample does NOT depend on `openai-agents` directly** — that's a deliberate choice for that sample's narrower scope. AgentKit Phase 5 needs Agents SDK; Phase 4 brings it in for the echo stub Agent class. Our Phase 4 pyproject correctly differs from the sample by adding `openai-agents` and `filetype` (D-14).

**`echo_stub_model` recommendation:** The locked default `gpt-5.4-mini` from STACK.md is current as of 2026-04 per the OpenAI models page (verified in STACK.md §"GPT-5 Model Identifiers"). Phase 4 hardcodes that string in `_DEV_DEFAULTS` for `echo_stub_model: str = "gpt-5.4-mini"` and exposes via env var `ECHO_STUB_MODEL=gpt-5.4-mini` per D-15. Recommended over hardcoding-in-code because it keeps the swap-for-Phase-5 story in one place (just `agent_configs.model`) and lets test fixtures override via env without monkeypatching.

---

## 3. Idiomatic ChatKit Mount

### 3.1 Customer-support sample reference shape

[VERIFIED: github.com/openai/openai-chatkit-advanced-samples — main/examples/customer-support/backend/app/main.py — fetched raw 2026-05-03]

The sample's `main.py` is ~120 lines. The load-bearing portions:

```python
# Lines 1-12 — imports
from __future__ import annotations
from typing import Any
from chatkit.server import StreamingResult
from fastapi import Depends, FastAPI, HTTPException, Query, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response, StreamingResponse
from starlette.responses import JSONResponse
from .server import CustomerSupportServer, create_chatkit_server

# Lines 16-22 — CORS (note: wildcard origins for the demo)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Lines 24-30 — ChatKitServer construction at module load + DI helper
customer_support_server: CustomerSupportServer = create_chatkit_server()

def get_server() -> CustomerSupportServer:
    return customer_support_server

# Lines 33-42 — THE chat endpoint
@app.post("/support/chatkit")
async def chatkit_endpoint(
    request: Request, server: CustomerSupportServer = Depends(get_server)
) -> Response:
    payload = await request.body()
    result = await server.process(payload, {"request": request})
    if isinstance(result, StreamingResult):
        return StreamingResponse(result, media_type="text/event-stream")
    if hasattr(result, "json"):
        return Response(content=result.json, media_type="application/json")
    return JSONResponse(result)
```

### 3.2 AgentKit translation

Phase 4's mount in `services/backend/app/api/chatkit.py` mirrors this shape with two key differences enforced by CONTEXT.md:

1. **Two routers, not one** (D-01 + D-04): `chatkit_session_router` (no cookie dep — `/api/chatkit/session` ISSUES the cookie) + `chatkit_protected_router` (router-level `Depends(get_user_session)` — `/api/chatkit`, `/api/chatkit/refresh`, attachment upload/content). Mirrors Phase 3's `public_router(/login)` + `protected_router(/logout, /me)` pattern from `app/api/admin.py`.
2. **Lifespan-managed server, not module-level** (Phase 3 D-13): The Phase 3 lifespan already constructs the engine + sessionmaker on `app.state`. Phase 4 extends it to construct `app.state.chatkit_server: AgentKitServer` once at startup. The FastAPI dep `get_chatkit_server(request: Request) -> AgentKitServer` reads from `request.app.state.chatkit_server`.

```python
# services/backend/app/api/chatkit.py — sketch (planner refines)
from chatkit.server import StreamingResult
from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import StreamingResponse, JSONResponse

from app.auth.user_session import get_user_session, UserSession
from app.chatkit.server import AgentKitServer
from app.chatkit.context import AgentKitContext
from app.db import SessionDep

# Public sibling — NO cookie dep (this endpoint ISSUES the cookie)
chatkit_session_router = APIRouter(prefix="/chatkit", tags=["chatkit"])

@chatkit_session_router.post("/session")
async def create_session(
    body: SessionCreateRequest,  # {user_name: str (1..255 stripped non-empty)}
    response: Response,
    session: SessionDep,
) -> SessionCreateResponse:
    # 1. Validate body (Pydantic v2 + StringConstraints)
    # 2. INSERT Conversation row -> conversation_id
    # 3. encode_user_session(conversation_id, user_name) -> jwt_str
    # 4. response.set_cookie("agentkit_user_session", jwt_str, ...)
    # 5. (See §6 for client_secret handling — recommend NO client_secret in self-hosted)
    # 6. return {conversation_id: str(uuid)}  # +client_secret if hosted-mode

# Protected — router-level cookie dep (mirrors Phase 3 admin pattern)
chatkit_protected_router = APIRouter(
    prefix="/chatkit",
    tags=["chatkit"],
    dependencies=[Depends(get_user_session)],
)

@chatkit_protected_router.post("")  # POST /api/chatkit
async def chatkit_endpoint(
    request: Request,
    response: Response,
    user_session: UserSession = Depends(get_user_session),
    session: SessionDep,
) -> Response:
    server: AgentKitServer = request.app.state.chatkit_server
    payload = await request.body()
    # AgentKitContext threads (request, db_session, user_session) into Store/respond
    context = AgentKitContext(
        request=request,
        db_session=session,
        user_session=user_session,
    )
    result = await server.process(payload, context)
    if isinstance(result, StreamingResult):
        return StreamingResponse(result, media_type="text/event-stream")
    if hasattr(result, "json"):
        return Response(content=result.json, media_type="application/json")
    return JSONResponse(result)
```

`app.include_router(chatkit_session_router, prefix="/api")` and `app.include_router(chatkit_protected_router, prefix="/api")` are added to `app/main.py` next to the existing `app.include_router(admin_router, prefix="/api")` line.

---

## 4. Store ABC Contract

### 4.1 Methods

[VERIFIED: deepwiki.com/openai/chatkit-python/3.2-storage-interfaces + Context7 /openai/chatkit-python InMemoryStore reference + chatkit-python/docs/quickstart.md] — 13 abstract async methods + 2 sync ID-generation methods on `Store[TContext]`:

| Group | Method | Phase 4 implementation strategy |
|-------|--------|---------------------------------|
| Thread | `async load_thread(thread_id: str, context: TContext) -> ThreadMetadata` | SELECT from `chatkit_threads` by id; raise `chatkit.store.NotFoundError` if missing |
| Thread | `async save_thread(thread: ThreadMetadata, context: TContext) -> None` | UPSERT to `chatkit_threads` (id PK; user_id from cookie; data = thread.model_dump_json) |
| Thread | `async delete_thread(thread_id: str, context: TContext) -> None` | DELETE FROM chatkit_threads WHERE id=...; CASCADE removes items |
| Thread | `async load_threads(limit: int, after: str \| None, order: str, context: TContext) -> Page[ThreadMetadata]` | Paginated SELECT; `after` is cursor. NOT used by self-hosted FE in v1 — admin Phase 6 may need this; safe to implement now. |
| Item | `async load_thread_items(thread_id: str, after: str \| None, limit: int, order: str, context: TContext) -> Page[ThreadItem]` | Paginated SELECT from chatkit_items WHERE thread_id=...; ChatKit calls this from inside respond() to load history (the customer-support sample uses limit=20, order="desc") |
| Item | `async add_thread_item(thread_id: str, item: ThreadItem, context: TContext) -> None` | INSERT into chatkit_items. **THIS IS THE LOAD-BEARING METHOD FOR SC5** — `stream_agent_response` calls it once per `ThreadItem` |
| Item | `async save_item(thread_id: str, item: ThreadItem, context: TContext) -> None` | UPSERT (UPDATE if id exists). Used when ChatKit replays/replaces an item (e.g. `ThreadItemReplacedEvent`) |
| Item | `async load_item(thread_id: str, item_id: str, context: TContext) -> ThreadItem` | SELECT one; raise NotFoundError |
| Item | `async delete_thread_item(thread_id: str, item_id: str, context: TContext) -> None` | DELETE one; used during retries/regenerate |
| Attachment | `async save_attachment(attachment: Attachment, context: TContext) -> None` | UPSERT to chatkit_attachments — called by AttachmentStore.write_file in Phase 4 |
| Attachment | `async load_attachment(attachment_id: str, context: TContext) -> Attachment` | SELECT one; raise NotFoundError |
| Attachment | `async delete_attachment(attachment_id: str, context: TContext) -> None` | DELETE from chatkit_attachments — Phase 4 D-18 says "no cleanup," but ChatKit may still call this on item-delete cascade. Implement; just don't add a retention job. |
| ID gen | `generate_thread_id(context: TContext) -> str` | **CRITICAL OVERRIDE** — return `str(context.conversation_id)` so `ChatKit thread_id == Conversation.id` per ARCHITECTURE.md §3.5 (single ID, two views). Default would generate a random `thread_*` string. |
| ID gen | `generate_item_id(item_type: StoreItemType, thread: ThreadMetadata, context: TContext) -> str` | Default impl returns e.g. `msg_<uuid_hex>`. Acceptable to use the default; chatkit_items.id is a String(255) PK. |

### 4.2 Session acquisition strategy

`Store` is generic over `TContext`. ChatKit passes whatever `context` value the caller hands to `ChatKitServer.process(payload, context)` through to every Store method. **The Store does NOT manage its own sessionmaker.** This is the cleanest possible session story: the request handler owns the AsyncSession, builds an `AgentKitContext` carrying it, hands it to `server.process(...)`, and ChatKit threads it into every Store call.

```python
# services/backend/app/chatkit/context.py
from dataclasses import dataclass
from typing import Any
from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncSession
from app.auth.user_session import UserSession

@dataclass(slots=True)
class AgentKitContext:
    """Per-request context threaded through ChatKitServer.process() into Store + respond()."""
    request: Request
    db_session: AsyncSession   # request-scoped via SessionDep — released when request ends
    user_session: UserSession  # decoded JWT from agentkit_user_session cookie
    # Phase 5 will add: bus: ConversationBus, crm: CrmClient
```

```python
# services/backend/app/chatkit/store.py — sketch
from chatkit.store import Store, NotFoundError
from chatkit.types import (
    Attachment, Page, ThreadItem, ThreadMetadata,
)
from sqlalchemy import select
from app.persistence.models.chatkit_thread import ChatKitThread
from app.persistence.models.chatkit_item import ChatKitItem
from app.persistence.models.chatkit_attachment import ChatKitAttachment
from app.chatkit.context import AgentKitContext

class PgChatKitStore(Store[AgentKitContext]):
    """The ONLY thread-state write path (Pitfall #1)."""

    def generate_thread_id(self, context: AgentKitContext) -> str:
        # ARCHITECTURE.md §3.5 — Conversation.id == ChatKit thread_id (str form)
        return str(context.user_session.conversation_id)

    async def load_thread(self, thread_id: str, context: AgentKitContext) -> ThreadMetadata:
        row = await context.db_session.execute(
            select(ChatKitThread).where(ChatKitThread.id == thread_id)
        )
        instance = row.scalar_one_or_none()
        if instance is None:
            raise NotFoundError(f"Thread {thread_id} not found")
        # Reconstruct ThreadMetadata from JSONB blob
        return ThreadMetadata.model_validate(instance.data)

    async def save_thread(self, thread: ThreadMetadata, context: AgentKitContext) -> None:
        # UPSERT — INSERT ... ON CONFLICT (id) DO UPDATE
        from sqlalchemy.dialects.postgresql import insert
        stmt = insert(ChatKitThread).values(
            id=thread.id,
            user_id=context.user_session.user_name,
            data=thread.model_dump(mode="json"),
            # org_id default = SINGLE_TENANT_ORG_ID via ADR 0001
        ).on_conflict_do_update(
            index_elements=["id"],
            set_={"data": thread.model_dump(mode="json")},
        )
        await context.db_session.execute(stmt)
        # Note: NO commit here — SessionDep async-generator commits on success in app/db.py

    # ... 11 more methods analogously
```

**Key design note:** PgChatKitStore is **stateless** — no `__init__` that takes a sessionmaker. One instance lives on `app.state.chatkit_server.store`. This means tests can use the same instance with a test-DB-bound `AgentKitContext`.

### 4.3 What about lifespan-scoped writes?

There aren't any in Phase 4. The only writes happen during request handling (POST `/api/chatkit` triggers respond() → stream_agent_response → store.add_thread_item). If a future phase needs lifespan-scoped writes (e.g. a startup migration of legacy data), it would build its own `AgentKitContext` from `app.state.sessionmaker()` directly — but that's a Phase 5+ concern.

---

## 5. Session Minting + Refresh — CRITICAL Self-Hosted vs Hosted Clarification

### 5.1 The two ChatKit auth patterns

The chatkit-js docs explicitly list ["Managed vs. self-hosted backend"](https://openai.github.io/chatkit-js) as a top-level architecture decision. The two patterns have different FE configurations and different backend contracts:

| Aspect | OpenAI-hosted (Agent Builder) | Self-hosted (THIS PROJECT) |
|--------|------------------------------|----------------------------|
| FE configuration | `useChatKit({ api: { getClientSecret } })` | `useChatKit({ api: { url, domainKey } })` |
| Where is the chat endpoint? | `https://api.openai.com/...` (OpenAI's hosted ChatKit) | `https://your-domain/api/chatkit` (our backend) |
| Server-side mint | `client.beta.chatkit.sessions.create({user, workflow})` returns `client_secret` | Not needed — FE talks directly to our `/api/chatkit` |
| Refresh mechanism | `POST /api/chatkit/refresh` re-mints `client_secret` (typically by calling `sessions.create` again with same user+workflow) | Not needed — connection is stateless HTTP/SSE; auth is via cookie/Bearer/etc. on each request |
| `domainKey` role | Optional — additional embedding allowlist | Required — hostname allowlist token |
| `client_secret` role | OpenAI-hosted session token | Doesn't exist in this pattern |

[VERIFIED: chatkit-js README + chatkit-js authentication.mdx via Context7 /openai/chatkit-js, fetched 2026-05-03] — the customer-support sample uses the self-hosted pattern: `useChatKit({ api: { url: CHATKIT_API_URL, domainKey: CHATKIT_API_DOMAIN_KEY } })` with NO `getClientSecret` and NO `client_secret`. This matches what `chatkit-python` is built for.

[CITED: openai.github.io/chatkit-js — "Managed vs. self-hosted backend" section] — "Choosing a self-hosted backend allows for more advanced capabilities such as direct injection of user context, response cancelling, and **custom authentication handling** through the ChatKit Python SDK." That's our path.

### 5.2 Reconciling with REQUIREMENTS.md and CONTEXT.md

CHAT-03 says "mints a ChatKit `client_secret` server-side" and CHAT-04 says "for ChatKit's near-expiry token refresh flow." CONTEXT.md D-02 says "calls `openai.chatkit.sessions.create(...)` to mint a `client_secret`." These specs reflect the OpenAI-hosted pattern, but the architecture (custom `Store`, custom `ChatKitServer` subclass, native chatkit-python mount) is the self-hosted pattern.

**The mismatch is real and must be resolved at plan-write time.** Two options for the planner:

**Option A — Drop client_secret minting (RECOMMENDED).** Aligns with the self-hosted architecture. Treat CHAT-03/04's wording as "establish + refresh authenticated session," which the cookie posture (D-01..D-04) already accomplishes. Plan changes:
- `/api/chatkit/session` returns `{conversation_id: str}` ONLY (no `client_secret`). The Set-Cookie header is the credential.
- `/api/chatkit/refresh` returns `{ok: true}` + sliding cookie reissue (or just delete the endpoint and let the sliding-cookie behavior on `/api/chatkit` itself handle TTL extension; the FE doesn't need a separate refresh — the cookie carries it).
- The FE (Phase 7) does NOT use `getClientSecret`. It uses `useChatKit({ api: { url, domainKey, fetch: customFetch } })` where `customFetch` ensures `credentials: 'include'` for cross-origin cookie traversal. This is the [Context7-verified custom-backend pattern](https://openai.github.io/chatkit-js).
- ARCHITECTURE.md §3.8 gets a clarifying edit (see §13 below).

**Option B — Keep a synthetic `client_secret`.** Mints an opaque server-issued token (e.g. another short-lived JWT) at `/api/chatkit/session`, returns it as `client_secret`, FE passes it back via `getClientSecret`. The backend validates that token AND the cookie together. **Significant downsides:** double auth (cookie + bearer), tests become harder (two tokens to mock), the FE picks up an indirection that the backend doesn't actually need, and we ship a non-standard pattern that future commercial forks must understand. The only argument for Option B is "REQUIREMENTS literally says client_secret" — but REQUIREMENTS is a v1 spec drafted before the self-hosted architecture was nailed down (the architecture decision came later in PROJECT.md "Backend DB is source of truth"). The intent of CHAT-03/04 ("authenticated chat session that survives token rotation") is satisfied by the sliding cookie.

**Recommendation: Option A.** Update REQUIREMENTS.md CHAT-03 wording in the same commit as the plan-write to read: *"Backend exposes `POST /api/chatkit/session` that establishes an authenticated chat session bound to the user's name captured from the FE (HttpOnly cookie posture per Pitfall #11)"* — preserving the ID and the intent. CHAT-04 becomes: *"Backend implements sliding-TTL cookie reissue on `/api/chatkit*` requests; idle-expiry → 401 → FE re-prompts the name screen."* The verb "client_secret" disappears.

### 5.3 If Option B is selected anyway

The exact OpenAI hosted-mode API names — verified via [OpenAI Developer Community thread #1361276](https://community.openai.com/t/chatkit-session-create-where-is-openai-chatkit-sessions-create/1361276) and [chatkit-js authentication guide](https://openai.github.io/chatkit-js):

- **Create:** `client.beta.chatkit.sessions.create(user="...", workflow={"id": "wf_..."})` — returns `Session` with `.client_secret` and `.expires_at` (default 600s = 10min). Note: `client.beta.chatkit` (NOT `client.chatkit`) — the API is in beta in openai-python 2.x.
- **Refresh:** No dedicated `sessions.refresh()` method exists on the openai-python SDK as of 2.x. The community-recommended pattern is to call `sessions.create()` again with the same `user` + `workflow.id` before `expires_at` — OpenAI returns a fresh `client_secret`. The FE's `getClientSecret(currentClientSecret)` callback is fed the new value.
- **Workflow ID:** Required. This requires the team to register an Agent Builder workflow at platform.openai.com/agent-builder, copy the `wf_...` id into env, and gate it in `_DEV_DEFAULTS` along with `CHATKIT_DOMAIN_KEY`. **This adds a non-trivial ops step** that's not currently planned in the project.

**The workflow-id requirement is the strongest argument for Option A.** Self-hosted ChatKit DOES NOT need an Agent Builder workflow — the agent runs in our backend via Agents SDK. Adding a workflow-id requirement creates an OpenAI Agent Builder ↔ our-backend coordination problem that doesn't exist in the self-hosted pattern.

---

## 6. Echo Stub respond() Shape

### 6.1 Reference shape from customer-support sample

[VERIFIED: github.com/openai/openai-chatkit-advanced-samples — main/examples/customer-support/backend/app/server.py respond() — fetched raw 2026-05-03]

```python
async def respond(
    self,
    thread: ThreadMetadata,
    user_message: UserMessageItem | None,
    context: dict[str, Any],
) -> AsyncIterator[ThreadStreamEvent]:
    title_task: asyncio.Task[None] | None = None
    if user_message is not None and thread.title is None:
        title_task = asyncio.create_task(
            self._maybe_update_thread_title(thread, user_message)
        )

    items_page = await self.store.load_thread_items(
        thread.id, None, 20, "desc", context,
    )
    items = list(reversed(items_page.data))

    profile_item = _profile_to_input_item(
        self.agent_state.get_profile(thread.id)
    )
    input_items = [profile_item] + (
        await self.thread_item_converter.to_agent_input(items)
    )

    agent_context = AgentContext(
        thread=thread,
        store=self.store,
        request_context=context,
    )

    result = Runner.run_streamed(
        self.agent,
        input_items,
        context=agent_context,
        run_config=RunConfig(model_settings=ModelSettings(temperature=0.4)),
    )

    async for event in stream_agent_response(agent_context, result):
        yield event

    if title_task:
        await title_task
```

Imports at top of server.py:
```python
from agents import RunConfig, Runner
from agents.model_settings import ModelSettings
from chatkit.agents import AgentContext, stream_agent_response
```

### 6.2 Phase 4 echo stub — minimal Phase-5-swap shape

Strip the customer-profile prepend (Phase 5 concern), strip the title-generation task (Phase 5 concern via `_maybe_update_thread_title`), keep everything else. Use `chatkit.agents.simple_to_agent_input` instead of a custom `ThreadItemConverter` (Phase 5 will subclass for attachment handling per §7).

```python
# services/backend/app/chatkit/server.py
from collections.abc import AsyncIterator
from agents import Agent, RunConfig, Runner
from agents.model_settings import ModelSettings
from chatkit.agents import AgentContext, stream_agent_response, simple_to_agent_input
from chatkit.server import ChatKitServer
from chatkit.types import ThreadMetadata, UserMessageItem, ThreadStreamEvent

from app.chatkit.context import AgentKitContext
from app.chatkit.store import PgChatKitStore
from app.chatkit.attachments import AttachmentStoreImpl  # see §7
from app.settings import settings


class AgentKitServer(ChatKitServer[AgentKitContext]):
    """Phase 4: echo stub. Phase 5 swaps in real triage + PersistRunHooks."""

    def __init__(self) -> None:
        super().__init__(
            store=PgChatKitStore(),
            attachment_store=AttachmentStoreImpl(),
        )
        # Phase 4: hardcoded echo Agent. Phase 5 replaces with build_triage(db) + PersistRunHooks.
        self._echo_agent: Agent[AgentContext] = Agent[AgentContext](
            name="EchoAgent",
            model=settings.echo_stub_model,  # "gpt-5.4-mini" (env-driven)
            instructions=(
                "You are a Phase 4 echo stub. Return the user's last message verbatim, "
                "prefixed with '[Phase 4 echo] '. Phase 5 will replace you with a real triage agent."
            ),
            tools=[],
        )

    async def respond(
        self,
        thread: ThreadMetadata,
        user_message: UserMessageItem | None,
        context: AgentKitContext,
    ) -> AsyncIterator[ThreadStreamEvent]:
        # Load recent history (last 20 items, desc → reversed for chronological order)
        items_page = await self.store.load_thread_items(
            thread.id, None, 20, "desc", context,
        )
        items = list(reversed(items_page.data))

        # Convert ChatKit items -> Agents-SDK input format (no profile prepend in Phase 4)
        input_items = await simple_to_agent_input(items)

        # AgentContext is the chatkit.agents wrapper around (thread, store, request_context)
        agent_context = AgentContext(
            thread=thread,
            store=self.store,
            request_context=context,
        )

        # Phase 4: no PersistRunHooks. Phase 5 will pass hooks=PersistRunHooks(agent_context).
        result = Runner.run_streamed(
            self._echo_agent,
            input_items,
            context=agent_context,
            run_config=RunConfig(model_settings=ModelSettings(temperature=0.0)),
        )

        # SC5 satisfaction lives HERE — stream_agent_response calls
        # store.add_thread_item once per ThreadItem. No parallel writes.
        async for event in stream_agent_response(agent_context, result):
            yield event
```

Phase 5 swap is exactly two lines:
```python
# Replace:
result = Runner.run_streamed(self._echo_agent, input_items, context=agent_context, run_config=...)
# With:
triage = await self._agents_factory.build_triage(context.db_session)
result = Runner.run_streamed(triage, input_items, context=agent_context, hooks=PersistRunHooks(agent_context))
```

### 6.3 Why this satisfies SC5 ("persists thread + item rows in Postgres exactly once")

`chatkit.agents.stream_agent_response` is the SDK-provided helper. It's the single code path that:
1. Receives `result: RunStreamingResult` from `Runner.run_streamed`.
2. As the model streams output, builds `ThreadItem` records (UserMessageItem, AssistantMessageItem, ToolCallItem, etc.).
3. **Calls `await self.store.add_thread_item(thread.id, item, context)` exactly once per finalized item.**
4. Yields `ThreadStreamEvent` to the SSE consumer.

Because PgChatKitStore.add_thread_item is the only method that INSERTs to `chatkit_items`, and `respond()` is invoked exactly once per `POST /api/chatkit` user-message turn, the row count grows by exactly the number of `ThreadItem`s the run emitted — no parallel writes, no duplicate writes. `save_thread` is also called by chatkit-python internals when thread metadata changes (e.g. on first-message thread creation), exactly once per change.

[CITED: docs/guides/respond-to-user-message.md and chatkit.agents source via Context7 /openai/chatkit-python]

### 6.4 Test posture for SC5

Mock `Runner.run_streamed` with a fake async-iterable that yields pre-baked Agents-SDK events. The Agents SDK has no built-in fake model adapter, but pytest can monkeypatch:

```python
# tests/test_chatkit_endpoint_smoke.py — sketch
import pytest
from unittest.mock import patch
from sqlalchemy import text

@pytest.mark.asyncio
async def test_post_chatkit_persists_thread_and_item_exactly_once(client, session):
    # 1. Create session (issues cookie + Conversation row)
    res = await client.post("/api/chatkit/session", json={"user_name": "Alice"})
    assert res.status_code == 200
    conversation_id = res.json()["conversation_id"]

    # 2. Pre-count thread + item rows
    pre_threads = (await session.execute(text("SELECT COUNT(*) FROM chatkit_threads"))).scalar()
    pre_items = (await session.execute(text("SELECT COUNT(*) FROM chatkit_items"))).scalar()
    assert pre_threads == 0  # truncated by fixture
    assert pre_items == 0

    # 3. Send a message via ChatKit protocol with monkeypatched Runner.run_streamed
    with patch("agents.Runner.run_streamed") as mock_runner:
        mock_runner.return_value = _fake_run_result_yielding_one_assistant_message()
        # The cookie was set by step 1 — httpx.AsyncClient automatically sends it
        res = await client.post("/api/chatkit", content=_chatkit_user_message_payload(conversation_id, "hi"))
        assert res.status_code == 200

    # 4. Post-count assertions — SC5
    post_threads = (await session.execute(text("SELECT COUNT(*) FROM chatkit_threads"))).scalar()
    post_items = (await session.execute(text("SELECT COUNT(*) FROM chatkit_items"))).scalar()
    assert post_threads == 1  # save_thread was called once
    assert post_items >= 2    # 1 user msg + 1 assistant msg minimum (echo stub)
```

The monkeypatch level matters:
- **At `agents.Runner.run_streamed`** (recommended) — clean. Tests "respond() correctly invokes stream_agent_response on whatever Runner returns."
- At `chatkit.agents.stream_agent_response` — testable but bypasses the Store wiring; defeats the point of SC5 verification.
- At `openai` HTTP client — Phase 8 cassettes do this; too heavy for Phase 4 unit tests.

[CITED: Phase 1 D-14 layered LLM-mocking strategy — `docs/testing/llm-mocking.md`]

---

## 7. Attachment Validation Pipeline

### 7.1 filetype.py API

[VERIFIED: pypi.org/project/filetype 1.2.0]

- **Buffer size:** "Only first 261 bytes representing the max file header is required." Standard practice is to read 262 bytes (the +1 is harmless). Phase 4 uses **262 bytes**.
- **Primary call:** `filetype.guess(buffer: bytes | bytearray) -> Type | None`. Returns `None` if no signature matches.
- **Type attributes:** `.mime` (e.g. `"image/png"`), `.extension` (e.g. `"png"`).
- **Other helpers:** `filetype.guess_mime(buf) -> str | None` (just the MIME), `filetype.is_image(buf) -> bool`.
- **Failure modes:** None of these raise on short buffers — they return `None`. A `None`-buffer call raises `TypeError`. Phase 4 must check `buffer is None or len(buffer) == 0` upfront.

### 7.2 Stream-write-with-early-sniff pattern

The customer-support sample's `LocalAttachmentStore.write_file()` accepts the FULL bytes (in-memory) and writes them. For a 25MB cap, in-memory is acceptable but stream-to-disk is cleaner. The pattern:

```python
# services/backend/app/chatkit/attachments.py — sketch
import asyncio
import filetype
from pathlib import Path
from chatkit.store import AttachmentStore, NotFoundError
from chatkit.types import (
    Attachment, AttachmentCreateParams, AttachmentUploadDescriptor,
)
from fastapi import HTTPException, status
from sqlalchemy import select
from app.chatkit.context import AgentKitContext
from app.persistence.models.chatkit_attachment import ChatKitAttachment
from app.settings import settings

ATTACHMENT_DIR = Path("/app/runtime_attachments")
ALLOWED_MIME = {"image/png", "image/jpeg", "image/webp", "application/pdf"}
SNIFF_BUFFER_BYTES = 262


class AttachmentStoreImpl(AttachmentStore[AgentKitContext]):
    """Local-volume + filetype-sniff + size-cap + allowlist."""

    def generate_attachment_id(self, mime_type: str, context: AgentKitContext) -> str:
        from uuid import uuid4
        return f"att_{uuid4().hex}"

    async def create_attachment(
        self,
        input: AttachmentCreateParams,
        context: AgentKitContext,
    ) -> Attachment:
        # Pre-validate (client-claim) — clients lie per Pitfall #10, real check is on write_file
        self._validate_size(input.size)
        self._validate_claimed_mime(input.mime_type)

        attachment_id = self.generate_attachment_id(input.mime_type, context)
        # Build URL via Starlette url_for — ChatKit FE will POST bytes here
        upload_url = str(context.request.url_for("upload_attachment", attachment_id=attachment_id))

        attachment = Attachment(
            id=attachment_id,
            name=input.name,
            mime_type=input.mime_type,
            upload_descriptor=AttachmentUploadDescriptor(url=upload_url, method="POST"),
        )
        # NOTE: NOT calling self.store.save_attachment yet — bytes haven't arrived.
        # The sample defers persist to write_file. See §7.4 tradeoff.
        return attachment

    async def write_file(
        self,
        attachment_id: str,
        data: bytes,
        context: AgentKitContext,
    ) -> Attachment:
        # 1. Hard size cap (server-side; client is advisory)
        self._validate_size(len(data))

        # 2. MIME sniff via filetype.py
        head = data[:SNIFF_BUFFER_BYTES] if len(data) >= SNIFF_BUFFER_BYTES else data
        if not head:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Empty payload")
        guess = filetype.guess(head)
        if guess is None:
            raise HTTPException(
                status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                detail="Unrecognized file format",
            )
        if guess.mime not in ALLOWED_MIME:
            raise HTTPException(
                status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                detail=f"File type {guess.mime!r} not in allowlist",
            )

        # 3. Cross-check claimed vs sniffed (Pitfall #10 — client lies)
        attachment = await self._load_pending_attachment(attachment_id, context)
        if attachment.mime_type != guess.mime:
            raise HTTPException(
                status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                detail=f"Claimed MIME {attachment.mime_type!r} != sniffed {guess.mime!r}",
            )

        # 4. Persist bytes to disk
        path = ATTACHMENT_DIR / f"{attachment_id}.{guess.extension}"
        await asyncio.to_thread(path.write_bytes, data)

        # 5. Persist row in chatkit_attachments
        row = ChatKitAttachment(
            id=attachment_id,
            conversation_id=context.user_session.conversation_id,
            filename=attachment.name or attachment_id,
            sniffed_mime=guess.mime,
            claimed_mime=attachment.mime_type,
            size_bytes=len(data),
        )
        context.db_session.add(row)
        await context.db_session.flush()  # commit happens via SessionDep

        # 6. Update Attachment via Store.save_attachment
        await self.store.save_attachment(attachment, context=context)
        return attachment

    async def read_file(
        self,
        attachment_id: str,
        context: AgentKitContext,
    ) -> tuple[Attachment, bytes]:
        # Per-conversation auth (D-17)
        row = await context.db_session.execute(
            select(ChatKitAttachment).where(ChatKitAttachment.id == attachment_id)
        )
        instance = row.scalar_one_or_none()
        if instance is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Attachment not found")
        if instance.conversation_id != context.user_session.conversation_id:
            raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Cross-conversation attachment access denied")

        path = ATTACHMENT_DIR / f"{attachment_id}.{filetype.get_type(mime=instance.sniffed_mime).extension}"
        data = await asyncio.to_thread(path.read_bytes)
        attachment = await self.store.load_attachment(attachment_id, context=context)
        return attachment, data

    async def delete_attachment(self, attachment_id: str, context: AgentKitContext) -> None:
        # Phase 4 D-18: write-only. ChatKit may still call this on item-delete cascade.
        # Implement deletion (file + row) for correctness; just don't add a retention job.
        # ... (remove file via asyncio.to_thread, remove row via context.db_session)

    def _validate_size(self, size: int) -> None:
        if size > settings.max_attachment_bytes:
            raise HTTPException(
                status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=f"Attachment exceeds {settings.max_attachment_bytes} bytes",
            )

    def _validate_claimed_mime(self, mime: str) -> None:
        if mime not in ALLOWED_MIME:
            raise HTTPException(
                status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                detail=f"Claimed MIME {mime!r} not in allowlist",
            )

    async def _load_pending_attachment(self, attachment_id: str, context: AgentKitContext) -> Attachment:
        # The customer-support sample stores attachments in self.store via save_attachment in
        # create_attachment, so write_file can load them back. Phase 4 mirrors.
        try:
            return await self.store.load_attachment(attachment_id, context=context)
        except NotFoundError as exc:
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
```

### 7.3 The customer-support sample's reference upload/download endpoints

[VERIFIED: github.com/openai/openai-chatkit-advanced-samples — main/examples/customer-support/backend/app/main.py lines 44-108 — fetched raw 2026-05-03]

```python
@app.api_route(
    "/support/attachments/{attachment_id}/upload",
    methods=["POST", "PUT"],
    name="upload_attachment",
)
async def upload_attachment(
    attachment_id: str,
    request: Request,
    server: CustomerSupportServer = Depends(get_server),
) -> dict[str, Any]:
    content_type = request.headers.get("content-type", "").lower()
    data: bytes | None = None
    if content_type.startswith("multipart/form-data"):
        form = await request.form()
        file = form.get("file")
        if file is None or not hasattr(file, "read"):
            raise HTTPException(status_code=400, detail="Multipart uploads must include a 'file' field.")
        data = await file.read()
    else:
        data = await request.body()
    if not data:
        raise HTTPException(status_code=400, detail="Attachment payload is required.")
    attachment = await server.attachment_uploader.write_file(
        attachment_id, data, {"request": request}
    )
    return attachment.model_dump()


@app.get(
    "/support/attachments/{attachment_id}/content",
    name="download_attachment",
)
async def download_attachment(
    attachment_id: str,
    request: Request,
    server: CustomerSupportServer = Depends(get_server),
) -> Response:
    attachment, data = await server.attachment_uploader.read_file(
        attachment_id, {"request": request}
    )
    return Response(
        content=data,
        media_type=attachment.mime_type,
        headers={
            "Cache-Control": "private, max-age=600",  # 10min — Phase 4 D-17 picks 5min (300)
            "Content-Disposition": f'inline; filename="{attachment.name}"',
            "Access-Control-Allow-Origin": "*",  # Phase 4 D-10 uses CSV allowlist instead
        },
    )
```

**Phase 4 deviations:**
- Mount on `chatkit_protected_router` (cookie required — D-17 per-conversation auth)
- Path is `/api/chatkit/attachments/{id}/upload` and `/api/chatkit/attachments/{id}/content` (D-05/D-06)
- `Cache-Control: private, max-age=300` per D-17 (5min FE-side cache)
- No `Access-Control-Allow-Origin: *` — CORSMiddleware (D-10) handles origin matching against `FRONTEND_ORIGINS`
- The `read_file` per-conversation auth check (`conversation_id` from cookie matches attachment row) is implemented inside `AttachmentStoreImpl.read_file` (§7.2) — the dep is the entry point, the row check is the per-resource gate

### 7.4 Two-phase upload trade-off

ChatKit supports two upload strategies:
- **Direct** (`uploadStrategy: { type: "direct", uploadUrl: "..." }`) — FE sends multipart-form to a single URL; backend handles it.
- **Two-phase** (`uploadStrategy: { type: "two_phase" }`) — FE first calls `chatkit.attachments.create({...})` which calls our `AttachmentStore.create_attachment` to get an `upload_url` per-attachment, then POSTs bytes to that URL.

The customer-support sample uses **two-phase** (per [Context7-verified ChatKitPanel.tsx]: `uploadStrategy: { type: "two_phase" }`). Phase 4 follows the sample.

The code shape above (§7.2) implements two-phase: `create_attachment` issues an upload URL, FE POSTs bytes there, `write_file` validates and persists. **`save_attachment` is called twice** in this flow (once at create_attachment to register the pending Attachment, once at write_file to update with final data) — the customer-support `LocalAttachmentStore` defers `save_attachment` until write_file (in-memory pre-storage), but our DB-backed store needs the row up-front so the upload endpoint can verify the attachment exists. The planner picks one of:

(a) Save row in `create_attachment` with `pending=True` flag, update to `pending=False` in `write_file`. Add a `pending: bool` column to `chatkit_attachments`.
(b) Save row only in `write_file`. The `_load_pending_attachment` call in §7.2 instead reads from an in-memory dict held by the AttachmentStoreImpl. Simpler row schema, but loses crash-recovery (server restart between create and write loses the upload-in-flight metadata).

Recommendation: **(b)** — keep the row schema clean. The crash-recovery edge case is irrelevant for v1 (single-process backend, FE retries on connection drops via ChatKit's own SSE retry).

---

## 8. User-Session Cookie Posture

### 8.1 Cookie attributes (dev vs prod)

[CITED: Phase 3 03-11 gap closure pattern — services/backend/app/auth/dependencies.py defensive jwt.InvalidTokenError + ValueError catch]

```python
# services/backend/app/auth/user_session.py — sketch
import time
import uuid
from dataclasses import dataclass
from typing import Annotated
import jwt
from fastapi import Depends, HTTPException, Request, Response, status
from app.settings import settings


@dataclass(frozen=True)
class UserSession:
    conversation_id: uuid.UUID
    user_name: str
    iat: int
    exp: int


COOKIE_NAME = "agentkit_user_session"


def encode_user_session(conversation_id: uuid.UUID, user_name: str) -> tuple[str, int]:
    iat = int(time.time())
    exp = iat + settings.user_session_ttl_seconds
    payload = {
        "sub": str(conversation_id),
        "user_name": user_name,
        "iat": iat,
        "exp": exp,
    }
    token = jwt.encode(payload, settings.user_session_secret.get_secret_value(), algorithm="HS256")
    return token, exp


def decode_user_session(token: str) -> UserSession:
    """Defense-in-depth: list-form algorithms + required claims (Phase 3 D-09 pattern)."""
    raw = jwt.decode(
        token,
        settings.user_session_secret.get_secret_value(),
        algorithms=["HS256"],  # list-form blocks alg=none / alg=RS256 confusion
        options={"require": ["sub", "user_name", "iat", "exp"]},  # required claims
    )
    return UserSession(
        conversation_id=uuid.UUID(raw["sub"]),  # uuid.UUID raises ValueError on bad sub
        user_name=raw["user_name"],
        iat=raw["iat"],
        exp=raw["exp"],
    )


def set_user_session_cookie(response: Response, token: str) -> None:
    """Sliding TTL: every successful /api/chatkit* hit reissues with fresh exp."""
    response.set_cookie(
        key=COOKIE_NAME,
        value=token,
        max_age=settings.user_session_ttl_seconds,
        httponly=True,        # MANDATORY — XSS protection
        secure=(settings.environment == "production"),  # HTTP in dev, HTTPS in prod
        samesite="lax",       # Cross-origin :5173 → :8000 in dev; not "strict" (breaks redirect),
                              # not "none" (would force secure=True everywhere)
        path="/api/chatkit",  # Scoped — does NOT bleed into /api/admin
    )


async def get_user_session(
    request: Request,
    response: Response,  # so we can reissue the cookie
) -> UserSession:
    """Router-level dep on chatkit_protected_router. Mirrors Phase 3 get_current_admin
    defensive shape (jwt.InvalidTokenError + ValueError)."""
    token = request.cookies.get(COOKIE_NAME)
    if token is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)
    try:
        user_session = decode_user_session(token)
    except (jwt.InvalidTokenError, ValueError):  # Phase 3 03-11 defense-in-depth
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED) from None

    # Sliding refresh — issue a fresh token on every successful request
    new_token, _exp = encode_user_session(user_session.conversation_id, user_session.user_name)
    set_user_session_cookie(response, new_token)

    return user_session


# Type alias mirroring Phase 3 AdminDep
UserSessionDep = Annotated[UserSession, Depends(get_user_session)]
```

### 8.2 SameSite=Lax recommendation

[VERIFIED: MDN "Set-Cookie" + Chromium SameSite policy 2026]

| Attribute | Dev (`localhost:5173 → localhost:8000`) | Prod (HTTPS same-origin or subdomain) | Why this choice |
|-----------|------------------------------------------|---------------------------------------|-----------------|
| `SameSite=Lax` | ✓ Cross-port localhost is treated as same-site by all major browsers | ✓ Same-origin or eTLD+1 subdomain | Strict breaks the pre-chat → chat redirect (the redirect from name screen back to chat panel may fail to send the cookie); None requires Secure=True which we can't have in dev HTTP. |
| `Secure` | ✗ (HTTP localhost) | ✓ (HTTPS only) | Browsers reject `Secure` cookies on plain HTTP. Gating on `settings.environment == "production"` handles both. |
| `HttpOnly` | ✓ | ✓ | Mandatory — `document.cookie` can't read it; XSS protection. |
| `Path=/api/chatkit` | ✓ | ✓ | Cookie is NOT sent on `/api/admin/*` requests — admin JWT is unaffected. The `/api/chatkit` prefix is shared by all 5 chat endpoints (session, refresh-or-no-refresh per §6, `''`, `/attachments/{id}/upload`, `/attachments/{id}/content`). |

**Cross-origin caveat:** In production demo, the user-FE and backend will be on the same eTLD+1 (e.g. `chat.example.com` + `api.example.com`). `SameSite=Lax` works there. If a commercial fork hosts the FE on a completely different domain (e.g. `chat.acme-corp.com` + `api.agentkit-platform.com`), they need `SameSite=None; Secure` — that's a fork-time concern, not a Phase 4 concern. Document in FORK_CHECKLIST §2.

### 8.3 Sliding TTL via FastAPI dep

The sliding-cookie pattern is implemented in `get_user_session` itself: every successful invocation reissues the cookie via `response.set_cookie(...)`. FastAPI's dep system supports this naturally because `Response` can be injected. Phase 3's `get_current_admin` does NOT do this (admin JWT is not sliding) — Phase 4's `get_user_session` is a deliberate divergence.

The `chatkit_protected_router` applies `Depends(get_user_session)` at router-level, so all 4 protected endpoints get sliding-cookie behavior automatically. The session-creation endpoint (`/api/chatkit/session`) sets the cookie initially (since the cookie didn't exist before that request).

---

## 9. Settings + `_DEV_DEFAULTS` Extension

### 9.1 Exact additions to `services/backend/app/settings.py`

```python
# Phase 4 additions (D-12, D-15)
_DEV_DEFAULTS: dict[str, str] = {
    "jwt_secret": "dev-secret-change-me",
    "admin_password": "admin-change-me",
    "openai_api_key": "sk-REPLACE-ME",
    "chatkit_domain_key": "domain_pk_local_dev",      # Phase 4 — CHAT-06
    "user_session_secret": "user-session-secret-change-me",  # Phase 4 — D-03
}

class Settings(BaseSettings):
    # ... existing fields ...

    # ---- ChatKit (Phase 4) ----
    chatkit_domain_key: SecretStr  # Required; gated in prod via _DEV_DEFAULTS
    user_session_secret: SecretStr  # Required; gated in prod via _DEV_DEFAULTS
    user_session_ttl_seconds: int = 3600  # 1h sliding (D-04)
    frontend_origins: list[str] = ["http://localhost:5173"]  # CSV-parsed (D-10)
    echo_stub_model: str = "gpt-5.4-mini"  # D-09 — env-driven for test fixtures
    max_attachment_bytes: int = 26_214_400  # D-08 — 25MB; env-driven for fork flexibility

    @field_validator("frontend_origins", mode="before")
    @classmethod
    def _parse_csv(cls, v: str | list[str]) -> list[str]:
        if isinstance(v, str):
            return [origin.strip() for origin in v.split(",") if origin.strip()]
        return v
```

**Module docstring update:** The Phase 3 docstring's "Phase 4 will add the ChatKit domain key entry" line should change to reflect both keys now landing:

```python
"""...
D-04..D-07 PROD-SECRET GATE...

Phase 4 added two entries to _DEV_DEFAULTS: `chatkit_domain_key` (CHAT-06) and
`user_session_secret` (D-03 per CONTEXT.md 04). Phase 8 keeps GRAFANA_ADMIN_PASSWORD
out of this dict — Grafana provisioning owns that gate.
..."""
```

The `@model_validator(mode='after')` gate code is **unchanged** — it iterates over `_DEV_DEFAULTS.items()`, so adding entries to the dict is sufficient.

### 9.2 Recommendations on env-drive vs hardcode

| Setting | Recommendation | Rationale |
|---------|---------------|-----------|
| `MAX_ATTACHMENT_BYTES` | **Env-driven** (`env_var = MAX_ATTACHMENT_BYTES=26214400`) | Phase 3 D-04..D-07 pattern is "every Settings field is env-readable." Forks can lower the cap without code edits. |
| `ECHO_STUB_MODEL` | **Env-driven** (`env_var = ECHO_STUB_MODEL=gpt-5.4-mini`) | Test fixtures override via env without monkeypatching; Phase 5 deletes the entire field once `agent_configs.model` takes over. |
| `USER_SESSION_TTL_SECONDS` | **Env-driven** (`env_var = USER_SESSION_TTL_SECONDS=3600`) | Test fixtures can use 1-second TTL for expiry tests. |
| `agentkit_user_session` cookie name | **Hardcoded constant** (`COOKIE_NAME = "agentkit_user_session"` in `app/auth/user_session.py`) | Trivial to flip if a fork wants different name; not worth an env var in v1. |
| `FRONTEND_ORIGINS` | **Env-driven** (CSV-parsed via `field_validator`) | Phase 8 demo profile collapses origins to one (the demo URL); commercial forks add their FE origins. |

### 9.3 `.env.example` additions (Phase 4)

```bash
# ----------------------------------------------------------------------------
# [Phase 4] ChatKit Integration — user-session cookie + CORS + attachments
# ----------------------------------------------------------------------------
USER_SESSION_SECRET=user-session-secret-change-me  # min 32 random bytes in prod (FORK_CHECKLIST §2)
USER_SESSION_TTL_SECONDS=3600                       # 1h sliding TTL (D-04)
FRONTEND_ORIGINS=http://localhost:5173              # CSV; Phase 7 user-FE; demo profile updates
MAX_ATTACHMENT_BYTES=26214400                       # 25MB cap (D-08); per-fork tunable
ECHO_STUB_MODEL=gpt-5.4-mini                        # Phase 4 stub agent; Phase 5 replaces with DB-backed
```

`CHATKIT_DOMAIN_KEY` and `OPENAI_API_KEY` already exist in `.env.example` — no edit needed.

---

## 10. CORS Posture

### 10.1 Reference shape from customer-support sample

[VERIFIED: customer-support/backend/app/main.py lines 16-22] — uses `allow_origins=["*"], allow_methods=["*"], allow_headers=["*"]`. **This wildcard posture is INCOMPATIBLE with `allow_credentials=True`** — browsers reject `Access-Control-Allow-Origin: *` when credentials are involved. The sample doesn't use cookies, so the wildcard is fine for it. AgentKit's cookie posture (D-01..D-04) requires `allow_credentials=True`, which forces explicit origin allowlist.

### 10.2 AgentKit configuration

```python
# services/backend/app/main.py — Phase 4 addition (D-10)
from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.frontend_origins,  # CSV-parsed list, NOT ["*"]
    allow_credentials=True,                    # MANDATORY for cookie cross-origin
    allow_methods=["GET", "POST", "PUT", "OPTIONS"],
    allow_headers=["*"],                       # ChatKit's SSE doesn't need anything special
    expose_headers=[],                          # No custom response headers leaked to JS
)
```

### 10.3 Does ChatKit's SSE response need extra header allowlists?

[VERIFIED: chatkit-js README + customer-support frontend `useChatKit({ api: { url, domainKey } })` config] — ChatKit's SSE consumer uses fetch streams (not EventSource), and the bytes are processed by the FE library, not user JS. **No extra `expose_headers` are needed** — the FE library doesn't read response headers other than `Content-Type` and `Access-Control-*` (which CORSMiddleware handles). The `Cache-Control: private, max-age=300` on the attachment-content endpoint is sent to the browser cache, not read by JS, so it doesn't need exposing.

### 10.4 `allow_methods` granularity

`["GET", "POST", "PUT", "OPTIONS"]`:
- `GET`: attachment content endpoint
- `POST`: chat endpoint, session, refresh, attachment upload
- `PUT`: attachment upload (the customer-support sample uses POST/PUT for upload, mirroring [chatkit-js docs](https://openai.github.io/chatkit-js/guides/custom-backends/))
- `OPTIONS`: preflight (browser auto-injects)

`["*"]` works too but explicit is cleaner. No `DELETE` needed in Phase 4 (D-18 — write-only).

---

## 11. Test Mocking Strategy

### 11.1 Fixture-level mocks for `openai.chatkit.sessions.create/refresh`

**ONLY relevant if Option B in §6 is chosen** (i.e. we call `openai.beta.chatkit.sessions.create()`). With Option A (recommended), there's no OpenAI SDK call to mock at session-creation time — the session endpoint is pure DB + cookie + 200 OK.

If Option B is selected, the cleanest fixture:

```python
# tests/conftest.py — Phase 4 additions
import pytest
from unittest.mock import patch, AsyncMock

@pytest.fixture
def mock_openai_chatkit_sessions(monkeypatch):
    """Fixture that mocks openai.beta.chatkit.sessions.create + refresh.
    Returns a dict so tests can assert call counts and modify return values."""
    fake = {
        "client_secret": "cs_test_fake_token_12345",
        "expires_at": 9999999999,  # far future
    }
    create_mock = AsyncMock(return_value=type("S", (), fake)())
    monkeypatch.setattr("openai.AsyncOpenAI.beta.chatkit.sessions.create", create_mock)
    return {"create": create_mock, "session_payload": fake}
```

### 11.2 Mocking `Runner.run_streamed` for SC5 verification

```python
# tests/test_chatkit_endpoint_smoke.py
import pytest
from unittest.mock import patch
from collections.abc import AsyncIterator
from chatkit.types import (
    AssistantMessageItem, AssistantMessageContent, ThreadItemDoneEvent,
)

class _FakeRunResult:
    """Stand-in for Runner.run_streamed's RunStreamingResult — chatkit's stream_agent_response
    iterates `result.stream_events()` and converts to ThreadStreamEvent."""
    last_response_id = None
    async def stream_events(self) -> AsyncIterator:
        # Yield a single completed event (Agents SDK shape — see openai-agents/Runner)
        yield  # planner: align with actual SDK event types in test impl
        return


@pytest.fixture
def mock_runner_streamed(monkeypatch):
    def _fake_run_streamed(*args, **kwargs):
        return _FakeRunResult()
    monkeypatch.setattr("agents.Runner.run_streamed", _fake_run_streamed)
```

The planner needs to research the exact `RunStreamingResult` event shape from `openai-agents==0.15.1` to build a faithful fake. **Alternative simpler approach:** monkeypatch `chatkit.agents.stream_agent_response` to yield pre-baked `ThreadStreamEvent` directly. This bypasses the Agents-SDK fidelity question and tests "respond() correctly invokes stream_agent_response on whatever is yielded." Less ideal for SC5 verification (we want to see Store.add_thread_item called by the helper), but defensible for unit-level testing.

### 11.3 Cookie-bearing httpx.AsyncClient pattern

```python
# tests/test_user_session_cookie.py
@pytest.mark.asyncio
async def test_session_cookie_carries_through_chat_post(client):
    # 1. Get cookie
    res = await client.post("/api/chatkit/session", json={"user_name": "Alice"})
    assert res.status_code == 200
    assert "agentkit_user_session" in res.cookies

    # 2. httpx.AsyncClient automatically forwards cookies on subsequent requests
    res2 = await client.post("/api/chatkit", content=b"<chatkit_payload>")
    # res2 should NOT be 401 — cookie is auto-sent

@pytest.mark.asyncio
async def test_chat_without_cookie_returns_401(client):
    # Fresh client (no prior session call) → no cookie
    # The conftest `client` fixture's TRUNCATE happens before this test;
    # AsyncClient cookies are also empty after TRUNCATE.
    res = await client.post("/api/chatkit", content=b"<chatkit_payload>")
    assert res.status_code == 401
```

`httpx.AsyncClient` with `transport=ASGITransport(app=app)` (the existing conftest pattern) **does** forward cookies between requests within the same client session — this is verified behavior. Phase 4 tests MAY need to manually clear cookies between tests if isolation matters; the per-test TRUNCATE in conftest handles DB state but not cookie jars. The simplest fix: each test creates a fresh client via the existing fixture (function-scoped, so new each time).

### 11.4 5 Phase 4 test files

Per CONTEXT.md D-13:

| File | Coverage | Mocking |
|------|----------|---------|
| `test_chatkit_session.py` | name validation (1..255 stripped non-empty), Conversation row insert, Set-Cookie header check | None at SDK level (Option A); `mock_openai_chatkit_sessions` (Option B) |
| `test_user_session_cookie.py` | get_user_session dep: valid → success + reissue; expired → 401; missing → 401; tampered → 401; sliding refresh emits new Set-Cookie | None |
| `test_attachment_validation.py` | 25MB+1 → 413; PNG bytes claimed JPEG → 415 mismatch; .exe claimed PNG → 415 allowlist; valid PNG → 200 + chatkit_attachments row | None (filetype.py is pure-Python; tests use real PNG/JPEG byte fixtures) |
| `test_settings_chatkit.py` | Extends Phase 3 test_settings.py with 2 new prod-gate cases for the 2 new keys | None |
| `test_chatkit_endpoint_smoke.py` | SC5: POST /api/chatkit persists thread + item exactly once | `mock_runner_streamed` (or `chatkit.agents.stream_agent_response` overlay) |

---

## 12. Migration Generation

### 12.1 Exact command

```bash
make migrate-backend-revision MSG="add chatkit_attachments table"
```

This invokes (per Phase 3 D-15) `docker compose exec -T backend uv run alembic revision --autogenerate -m "..."`. The generated migration file lives in `services/backend/alembic/versions/<timestamp>_add_chatkit_attachments_table.py`.

After generation:

```bash
make migrate-backend  # docker compose exec -T backend uv run alembic upgrade head
```

### 12.2 Reviewer checklist (Pitfall #9 4-mitigation)

The 4 mitigations from Phase 3's `alembic/env.py` are **already in place** — Phase 4 doesn't touch env.py. The reviewer checklist for the auto-generated migration:

| Check | Verify |
|-------|--------|
| (1) Non-empty migration | `upgrade()` contains `op.create_table('chatkit_attachments', ...)`, `op.create_index(...)` calls. NOT empty. |
| (2) Column types match the model | `id` = String(255), `org_id` = UUID with default, `conversation_id` = UUID + FK, `filename` = String(512), `sniffed_mime`/`claimed_mime` = String(64), `size_bytes` = BigInteger, `created_at` = DateTime(timezone=True) |
| (3) Indexes generated | `ix_chatkit_attachments_org_id` + `ix_chatkit_attachments_conversation_id` (auto-from `index=True`) + composite `ix_chatkit_attachments_org_id_id` from `__table_args__` |
| (4) FK clause | `sa.ForeignKeyConstraint(['conversation_id'], ['conversations.id'], ...)` — NOT a different target |

If autogenerate produces extra spurious changes (e.g. it "sees" Phase 3 tables it doesn't recognize as already-migrated), the migration is wrong — re-check that `app/persistence/models/__init__.py` re-exports `chatkit_attachment` and that the test DB is at the correct revision.

### 12.3 Re-export update

```python
# services/backend/app/persistence/models/__init__.py — Phase 4 addition
from app.persistence.models import (  # noqa: F401
    admin_user,
    agent_config,
    chatkit_attachment,  # NEW (Phase 4 D-06)
    chatkit_item,
    chatkit_thread,
    conversation,
    tool_call,
    turn,
)

__all__ = [
    "Base",
    "SINGLE_TENANT_ORG_ID",
    "admin_user",
    "agent_config",
    "chatkit_attachment",  # NEW
    "chatkit_item",
    "chatkit_thread",
    "conversation",
    "tool_call",
    "turn",
]
```

---

## 13. ARCHITECTURE.md §3.8 Contradiction Resolution

CONTEXT.md flags that ARCHITECTURE.md §3.8 currently says "ChatKit endpoints are public — protected only by ChatKit's own session token mechanism." With D-01 / Pitfall #11 picking the cookie-protected posture, §3.8 must be aligned.

**Recommended edit (one-paragraph diff, in plan-write):**

> **§3.8 Authentication Strategy (Phase 4 amendment)** — Earlier drafts framed `/api/chatkit*` as "public; ChatKit's own session token authenticates." Phase 4 resolved this in favor of Pitfall #11's stricter posture: a server-issued, HttpOnly, sliding-TTL signed JWT cookie (`agentkit_user_session`, scoped to `Path=/api/chatkit`) authenticates every chat request. The pre-chat name screen submits `{user_name}` to `POST /api/chatkit/session`, which (a) inserts a `Conversation` row, (b) issues `Set-Cookie`, and (c) returns `{conversation_id}` (self-hosted ChatKit; no `client_secret`). All subsequent `/api/chatkit*` requests are gated by router-level `Depends(get_user_session)`. Idle ≥1h → cookie expired → 401 → FE re-prompts the name screen. Commercial forks swap the cookie issuance + verification module without touching the chat path.

This edit is a small, additive paragraph — no other §3.8 prose needs deletion. The "self-hosted ChatKit; no client_secret" phrasing depends on Option A from §5.2; if Option B is selected, keep "issues a `client_secret` from `client.beta.chatkit.sessions.create(...)` and the cookie."

---

## 14. Validation Architecture

> Per Nyquist requirement. The 5 ROADMAP success criteria + 6 CHAT-* requirements map to 5 validation dimensions.

### 14.1 Test Framework

| Property | Value |
|----------|-------|
| Framework | pytest + pytest-asyncio (asyncio_mode="auto") + httpx.AsyncClient |
| Config file | `services/backend/pyproject.toml` `[tool.pytest.ini_options]` |
| Quick run command | `docker compose exec -T backend uv run pytest tests/test_chatkit_*.py -x` |
| Full suite command | `make test-backend` |

### 14.2 Phase Requirements → Test Map

| Req ID | Behavior | Test Type | Automated Command | File Status |
|--------|----------|-----------|-------------------|-------------|
| CHAT-01 | `POST /api/chatkit` mounted natively; ChatKitServer subclass delegates to `process()` | integration | `pytest tests/test_chatkit_endpoint_smoke.py::test_post_chatkit_returns_streaming_response -x` | ❌ Wave 0 |
| CHAT-02 | PgChatKitStore = only write path for chatkit_threads + chatkit_items | integration | `pytest tests/test_chatkit_endpoint_smoke.py::test_post_chatkit_persists_thread_and_item_exactly_once -x` | ❌ Wave 0 |
| CHAT-03 | `POST /api/chatkit/session` issues cookie + returns conversation_id | unit + integration | `pytest tests/test_chatkit_session.py -x` | ❌ Wave 0 |
| CHAT-04 | Sliding TTL cookie reissue on every protected request (no separate refresh endpoint per Option A) | unit | `pytest tests/test_user_session_cookie.py::test_sliding_refresh_emits_new_set_cookie -x` | ❌ Wave 0 |
| CHAT-05 | Attachment validation: 4 reject paths (oversize 413, allowlist miss 415, MIME mismatch 415, accepted 200) | unit | `pytest tests/test_attachment_validation.py -x` | ❌ Wave 0 |
| CHAT-06 | Startup fails loudly if `chatkit_domain_key` placeholder in production | unit | `pytest tests/test_settings_chatkit.py -x` | ❌ Wave 0 (extends test_settings.py) |

### 14.3 ROADMAP Success Criteria → Validation Dimension

| SC | Validation dimension | Already covered? |
|----|---------------------|------------------|
| SC1 | Single endpoint serves ChatKit protocol | CHAT-01 |
| SC2 | session mints client_secret + refresh | CHAT-03 + CHAT-04 (with Option A reconciliation; planner addresses) |
| SC3 | Attachments rejected 413/415 on size/MIME/allowlist violations | CHAT-05 |
| SC4 | Startup fails loud on prod-with-dev-domain-key | CHAT-06 |
| SC5 | Thread + item rows persist exactly once via Store | CHAT-02 (integration test counts pre/post) |

### 14.4 Sampling Rate

- **Per task commit:** `docker compose exec -T backend uv run pytest tests/test_chatkit_*.py tests/test_user_session_*.py tests/test_attachment_*.py -x`
- **Per wave merge:** `make test-backend` (full suite, ~30s on dev laptop)
- **Phase gate:** Full suite green before `/gsd-verify-work`

### 14.5 Wave 0 Gaps

All 5 test files are NEW for Phase 4:

- [ ] `tests/test_chatkit_session.py` — covers CHAT-03 (5+ assertions: name validation, Conversation row, Set-Cookie, mocked OpenAI session if Option B, response shape)
- [ ] `tests/test_user_session_cookie.py` — covers CHAT-04 (5 assertions: valid → success+reissue, expired → 401, missing → 401, tampered → 401, sliding refresh)
- [ ] `tests/test_attachment_validation.py` — covers CHAT-05 (4 reject paths + 1 success path)
- [ ] `tests/test_settings_chatkit.py` — extends test_settings.py with 2 cases (chatkit_domain_key, user_session_secret prod-gates)
- [ ] `tests/test_chatkit_endpoint_smoke.py` — covers CHAT-01 + CHAT-02 (SC1 + SC5 integration with mocked Runner.run_streamed)

Existing fixtures (`engine`, `session`, `client` in conftest.py) cover this — no new fixtures needed at Wave 0 level. May need `mock_runner_streamed` and `mock_openai_chatkit_sessions` (latter only if Option B) — these are test-file-local, not conftest-level.

---

## 15. Security Domain

### 15.1 Applicable ASVS Categories

| ASVS Category | Applies | Standard Control |
|---------------|---------|-----------------|
| V2 Authentication | yes | PyJWT HS256 list-form algorithms + required-claims (Phase 3 D-09 + 03-11 reused) |
| V3 Session Management | yes | HttpOnly + SameSite=Lax + sliding TTL + path-scoped cookie |
| V4 Access Control | yes | Per-conversation auth on attachment content endpoint (D-17) — `conversation_id` in cookie must match attachment row's |
| V5 Input Validation | yes | Pydantic v2 body validation (`user_name` 1..255 stripped); filetype.py MIME sniff on attachment bytes; size cap |
| V6 Cryptography | yes | PyJWT (NOT hand-rolled HMAC); argon2-cffi inherited from Phase 3 (not used in Phase 4 directly) |
| V7 Error Handling | yes | 401/403/413/415 with no body leakage of internal state (no stack traces in prod responses — FastAPI default behavior) |
| V8 Data Protection | partial | Attachments stored on Docker volume — no encryption at rest in v1; documented as fork-time concern in FORK_CHECKLIST |
| V12 Files / Resources | yes | Filename sanitization (UUID-based attachment IDs; no client-provided path traversal); MIME allowlist; size cap |
| V14 Configuration | yes | `_DEV_DEFAULTS` prod-secret gate (Phase 3 D-04..D-07 reused); CORS `allow_credentials=True` requires explicit origin allowlist (no wildcard) |

### 15.2 Known Threat Patterns for ChatKit-on-FastAPI Stack

| Pattern | STRIDE | Standard Mitigation | Phase 4 Status |
|---------|--------|---------------------|---------------|
| **JWT alg=none confusion** | Tampering | `algorithms=["HS256"]` list-form (rejects alg=none) | ✓ Reused from Phase 3 D-09 |
| **JWT missing-claim acceptance** | Tampering | `options={"require": [...]}` enforces all 4 claims | ✓ Reused from Phase 3 03-11 |
| **CSRF via cookie auth** | Tampering | `SameSite=Lax` + `Path=/api/chatkit` (admin path is independent) | ✓ Cookie attributes per §8.1 |
| **XSS reading session token** | Information Disclosure | `HttpOnly` flag prevents JS read | ✓ Cookie attributes per §8.1 |
| **Cross-conversation attachment leak** | Information Disclosure | Verify `conversation_id` from cookie matches attachment row | ✓ D-17; AttachmentStoreImpl.read_file (§7.2) |
| **Indirect prompt injection via document** | Spoofing | Phase 5 input_guardrail (Pitfall #10 second half — DEFERRED to Phase 5) | ⏳ Phase 5 (D-16) |
| **Polyglot file masquerade (PNG-actually-PDF)** | Tampering | filetype.py sniff vs claimed MIME — REJECT 415 | ✓ §7.2 logic |
| **Storage exhaustion via oversize upload** | DoS | 25MB cap server-side (advisory client; clients lie) | ✓ D-08 |
| **Open chat endpoint (anyone embeds)** | Spoofing | `chatkit_domain_key` = OpenAI-issued hostname allowlist (CHAT-06 prod gate) | ✓ §9 + Phase 3 _DEV_DEFAULTS |
| **CORS wildcard with credentials** | Tampering | `allow_origins` = explicit CSV list, NOT `["*"]` (browser would reject anyway) | ✓ §10.2 |

---

## 16. Architectural Responsibility Map

| Capability | Primary Tier | Secondary Tier | Rationale |
|------------|-------------|----------------|-----------|
| ChatKit protocol handling | API / Backend | — | Mounted via FastAPI APIRouter; `ChatKitServer.process()` does the protocol parse |
| ChatKit thread/item state | Database / Storage | API / Backend (PgChatKitStore as adapter) | Postgres is source of truth (Pitfall #1); Store is the one-way write path |
| User session identity | API / Backend | Browser / Client (cookie storage only) | Server mints + verifies JWT; browser stores HttpOnly cookie passively |
| Session expiry / sliding refresh | API / Backend | — | Backend dep `get_user_session` reissues cookie on every successful chat hit |
| Attachment bytes | Database / Storage (Docker volume) | API / Backend (AttachmentStoreImpl) | `/app/runtime_attachments/` is the storage; AttachmentStoreImpl is the controller |
| Attachment metadata | Database / Storage (Postgres) | API / Backend | `chatkit_attachments` table is source of truth; AttachmentStore writes both bytes + row in same logical operation |
| MIME validation | API / Backend | — | filetype.py sniff happens server-side before persistence (clients lie) |
| CORS / cross-origin policy | Frontend Server (SSR) — N/A here, so API / Backend takes it | — | CORSMiddleware on the FastAPI app — Phase 4 owns the CORS config because the FE doesn't ship until Phase 7 |
| Production-secret gating | API / Backend (settings.py model_validator) | — | _DEV_DEFAULTS dict + post-init validator (Phase 3 D-04..D-07 reused) |
| Domain key verification | OpenAI hosted (api.openai.com) | API / Backend (passes the key through) | The browser+iframe call api.openai.com to verify domain key on chat load — not our backend's responsibility, but our `.env`'s value gates the prod environment |

---

## 17. Standard Stack

### Core (Phase 4 additions)

| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| `openai-chatkit` | 1.6.3 | ChatKit server SDK — `ChatKitServer`, `Store`, `AttachmentStore`, `chatkit.agents.stream_agent_response` | Official OpenAI SDK; the customer-support sample is built on it; only sane way to mount native ChatKit in Python |
| `openai-agents` | 0.15.1 | Agents SDK — `Agent`, `Runner`, `function_tool`, `RunConfig` | Official OpenAI SDK; Phase 4 uses just `Agent` + `Runner.run_streamed`; Phase 5 needs the rest |
| `openai` | 2.33+ | Transitive dep of openai-chatkit + openai-agents | GPT-5 model literals require 2.33+; floor pinned in STACK.md |
| `filetype` | 1.2.0 | Pure-Python MIME sniff (no libmagic system dep) | Locked by D-07; recommended buffer 262 bytes; returns `Type` with `.mime` and `.extension` |
| `python-multipart` | 0.0.20+ | Multipart form parsing for attachment upload | Required by FastAPI for `multipart/form-data`; verify in pyproject |

### Supporting (already in Phase 3)

| Library | Phase 4 use |
|---------|-------------|
| `fastapi` 0.136 | Request/Response/StreamingResponse + APIRouter + Depends |
| `pyjwt` 2.10 | User-session cookie encode/decode (HS256 + algorithms list + required claims) |
| `pydantic-settings` | Settings + 5 new env-driven fields per D-12 |
| `sqlalchemy[asyncio]` | PgChatKitStore CRUD; chatkit_attachments model |
| `alembic` | One new migration for chatkit_attachments table |
| `pytest-asyncio` | All 5 new test files |
| `httpx` | AsyncClient for endpoint tests; cookie auto-forwarding |

### Alternatives Considered

| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| `openai-chatkit` self-hosted | OpenAI-hosted Agent Builder workflow | Locked OUT by architecture (custom Store impl, native subclass) |
| `filetype.py` | `python-magic` | Locked OUT by D-07 (libmagic system dep) |
| Local Docker volume | MinIO / S3 / Postgres bytea | Locked OUT by D-05 (volume mirrors Phase 2 D-13 CRM pattern) |
| `getClientSecret` + `client_secret` | Cookie-only (Option A in §5.2) | RECOMMENDED — drop client_secret minting; align spec with self-hosted architecture |

### Installation

```bash
# Phase 4 additions to services/backend/pyproject.toml [project] dependencies:
openai-chatkit>=1.6,<2
openai-agents>=0.15,<1
openai>=2.33
filetype>=1.2,<2
python-multipart>=0.0.20  # explicit pin if not transitive
```

---

## 18. Architecture Patterns

### Pattern 1: ChatKitServer subclass + PgChatKitStore + AttachmentStoreImpl

The three "allowed wrappers" per CLAUDE.md Convention "Don't wrap ChatKit / Agents SDK primitives. No `BaseAgent`, no `IChatService`. Allowed wrappers are exactly: the `Store` impl, `function_tool` definitions for the dummy CRM, the `RequestContext` dataclass, and `AdminAuthService`."

Phase 4 adds:
- `AgentKitServer(ChatKitServer[AgentKitContext])` — subclass with `__init__` (constructs PgChatKitStore + AttachmentStoreImpl) and `respond()` (echo stub).
- `PgChatKitStore(Store[AgentKitContext])` — 13 abstract methods.
- `AttachmentStoreImpl(AttachmentStore[AgentKitContext])` — 3 abstract methods + write_file/read_file convenience.
- `AgentKitContext` — request-scoped dataclass (request, db_session, user_session).

**Anti-patterns to avoid (Pitfall #2):**
- ❌ `ConversationService` that wraps `ChatKitServer.process()` to "add logging."
- ❌ `IChatKitGateway` interface "for testability."
- ❌ `MyAgent(Agent)` to add custom behavior.
- ❌ `ChatHistoryRepo` that loads thread items "for service-layer cleanliness."

### Pattern 2: Cookie auth dep mirroring Phase 3 admin pattern

Phase 3's `get_current_admin` reads `Authorization: Bearer <jwt>`; Phase 4's `get_user_session` reads `Cookie: agentkit_user_session=<jwt>`. Both share the same defense-in-depth: `algorithms=["HS256"]` list-form + `options={"require": [...]}` + `(jwt.InvalidTokenError, ValueError)` catch.

**Phase 4-specific addition: sliding cookie reissue inside the dep.** Phase 3's admin dep doesn't reissue (admin JWT is fixed-TTL). Phase 4's user-session dep DOES reissue every successful invocation.

### Pattern 3: Two-router split for cookie-issuing vs cookie-required endpoints

Mirrors Phase 3's `public_router(/login)` + `protected_router(/logout, /me)` shape:

```python
chatkit_session_router  # /api/chatkit/session — ISSUES the cookie
chatkit_protected_router  # /api/chatkit, /api/chatkit/refresh-or-not, /api/chatkit/attachments/*
                          # router-level Depends(get_user_session) covers all 4
```

`app.include_router(chatkit_session_router, prefix="/api")` and `app.include_router(chatkit_protected_router, prefix="/api")` both end up at `/api/chatkit/...` paths but only the protected router has the cookie dep.

### Anti-Patterns to Avoid

- **Don't write to chatkit_threads or chatkit_items outside PgChatKitStore methods** (Pitfall #1).
- **Don't reimplement `chatkit.agents.stream_agent_response`** (Pitfall #2).
- **Don't pass session ownership to AttachmentStoreImpl** (request handler owns session via SessionDep; AttachmentStoreImpl reads it from `context.db_session`).
- **Don't call `Runner.run_sync` anywhere** (Pitfall #6 + Phase 1 lint rule).
- **Don't use `python-magic`** (Pitfall #10 + D-07 — pure-Python `filetype` only).
- **Don't add a `ConversationService` "for clean separation"** (Pitfall #2).
- **Don't forget `expose_headers=[]` on CORSMiddleware** — wildcards leak server-set headers to FE JS unnecessarily.

---

## 19. Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Streaming SSE chat protocol | Custom event-stream parser | `chatkit.server.StreamingResult` + `StreamingResponse` | ChatKit's wire protocol is non-trivial; the SDK gives you `process()` and a streaming wrapper |
| ChatKit thread state schema | Bespoke `messages` table with custom columns per item type | `chatkit_threads.data: JSONB` blob owned by `Store.save_thread` (Phase 3 schema, calcified) | ChatKit's docs explicitly recommend "serialize thread items as JSON so schema changes don't break storage" |
| Bridge from Agents SDK to ChatKit events | Custom `RunHooks` that yields ThreadStreamEvents | `chatkit.agents.stream_agent_response` | Official bridge; Phase 5 PersistRunHooks is layered ON TOP of it, not in place of it |
| MIME sniffing | Custom byte-prefix matchers | `filetype.guess(buf)` | Maintains 30+ format signatures including the obscure ones (HEIC, AVIF, etc. for forks) |
| Cookie signing | HMAC by hand | PyJWT | Phase 3 already pulled in PyJWT; no marginal cost; PyJWT handles algorithm-confusion defense |
| Session state | Server-side session store with Redis | Stateless signed JWT cookie | Single-worker uvicorn (BEND-07) means no distributed-revocation problem; cookie-only is the simplest correct posture |
| Multipart form parsing | Custom multipart parser | `python-multipart` (FastAPI's transitive dep) | The customer-support sample shows the `await request.form()` + `form.get("file")` pattern works |
| ChatKit-to-Agents-SDK item conversion | Custom `to_agent_input` | `chatkit.agents.simple_to_agent_input` | Phase 4 echo stub doesn't need attachment handling; Phase 5 subclasses `ThreadItemConverter` for that |

**Key insight:** ChatKit is a **transport protocol**, not a database schema. The SDK gives us hooks to plug in our own persistence (`Store`) and our own attachments (`AttachmentStore`) and our own model adapter (`Agent` + `chatkit.agents.stream_agent_response`). Custom abstractions ABOVE these hooks (a "ConversationService" or "IChatKitGateway") are the trap — they kill the fork story (Pitfall #2).

---

## 20. Common Pitfalls

### Pitfall: Self-hosted/hosted pattern conflation
**What goes wrong:** Spec says "mint client_secret" + "implement /chatkit/refresh," team implements `client.beta.chatkit.sessions.create()`, then realizes the architecture is self-hosted (custom Store, custom respond) and the FE doesn't actually need a client_secret. End up with two auth systems (cookie + token) that confuse forks.
**Why it happens:** ChatKit docs cover both patterns; the customer-support sample uses self-hosted-without-client_secret; OpenAI's hosted-mode docs use client_secret. Easy to mix references.
**How to avoid:** §6 — pick Option A; treat the spec wording as intent ("authenticated chat session that survives token rotation"), satisfy via cookie posture.
**Warning signs:** A `getClientSecret` callback in the FE plus a cookie dep on the backend → you've shipped both auth systems.

### Pitfall: Trying to lifespan-bind PgChatKitStore to a sessionmaker
**What goes wrong:** Engineer decides PgChatKitStore should "own its DB access" and binds it to a sessionmaker at startup. Now Store methods don't know which session to use vs the request-scoped one. Sessions leak, transactions don't commit at request-end, tests can't isolate state.
**Why it happens:** "It's a database adapter, it should own the connection" reflex.
**How to avoid:** §4.2 — Store methods receive `context: AgentKitContext`, which carries the request-scoped session. PgChatKitStore is stateless.
**Warning signs:** A `PgChatKitStore.__init__(self, sessionmaker)` constructor.

### Pitfall: filetype.guess(None) raises TypeError
**What goes wrong:** Empty body → `data = b""` → `head = b""` → `filetype.guess(b"")` returns None (correctly), but `filetype.guess(None)` would raise TypeError. If the upload endpoint has a path where `data` could be None, the test passes (200 OK on small test files) but production crashes on edge cases.
**Why it happens:** `request.body()` can return `b""` (empty) but never None; `request.form().get("file")` returns None on missing field. Code that handles both branches needs to check None explicitly.
**How to avoid:** §7.2 — `if not data: raise HTTPException(400)` BEFORE the filetype.guess() call.

### Pitfall: Cookie path bleed
**What goes wrong:** `Set-Cookie` issued without `Path=/api/chatkit`. The cookie defaults to `Path=/`, so it gets sent on `/api/admin/*` requests too. Phase 3's admin dep ignores the unknown cookie — but a future endpoint that READS cookies could get confused.
**Why it happens:** `response.set_cookie(...)` without `path=` defaults to "/".
**How to avoid:** §8.1 — always pass `path="/api/chatkit"` to `response.set_cookie`.

### Pitfall: SameSite=Strict breaks pre-chat → chat redirect
**What goes wrong:** User submits name on `localhost:5173/`, FE redirects to `localhost:5173/chat`. The Set-Cookie from the session-create POST has `SameSite=Strict`. The redirect triggers a fresh navigation; Strict cookies don't follow top-level navigations from external origins. The FE's first chat POST has no cookie. 401. Confusing.
**Why it happens:** Strict feels safer; it's actually too restrictive for OAuth-style redirects.
**How to avoid:** §8.2 — `SameSite=Lax`. Lax DOES follow top-level navigations.

### Pitfall: filetype.py with PDF buffer detection at <262 bytes
**What goes wrong:** A tiny PDF (e.g. a bare 200-byte PDF with no content) sniffs as `None` because the header detection needs the trailer or stream offset that's beyond byte 262 in some edge cases.
**Why it happens:** `filetype` uses magic-number signatures; for PDFs the `%PDF-1.x` header is at byte 0, so 262 bytes is plenty for valid PDFs. But malformed/truncated PDFs can fail detection.
**How to avoid:** Treat `guess is None` AS rejection (415) rather than fallback. This is the locked behavior per §7.2.

---

## 21. Code Examples

### POST /api/chatkit endpoint (CHAT-01)
```python
# Source: services/backend/app/api/chatkit.py — synthesized from
# github.com/openai/openai-chatkit-advanced-samples/main/examples/customer-support/backend/app/main.py L33-42
from chatkit.server import StreamingResult
from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import StreamingResponse, JSONResponse

@chatkit_protected_router.post("")
async def chatkit_endpoint(
    request: Request,
    user_session: UserSessionDep,
    session: SessionDep,
) -> Response:
    server: AgentKitServer = request.app.state.chatkit_server
    payload = await request.body()
    context = AgentKitContext(request=request, db_session=session, user_session=user_session)
    result = await server.process(payload, context)
    if isinstance(result, StreamingResult):
        return StreamingResponse(result, media_type="text/event-stream")
    if hasattr(result, "json"):
        return Response(content=result.json, media_type="application/json")
    return JSONResponse(result)
```

### POST /api/chatkit/session (CHAT-03 — Option A, no client_secret)
```python
# Source: services/backend/app/api/chatkit.py — synthesized
from pydantic import BaseModel, Field
from typing import Annotated
from app.persistence.models.conversation import Conversation
from app.auth.user_session import encode_user_session, set_user_session_cookie

class SessionCreateRequest(BaseModel):
    user_name: Annotated[str, Field(min_length=1, max_length=255)]

class SessionCreateResponse(BaseModel):
    conversation_id: str

@chatkit_session_router.post("/session", response_model=SessionCreateResponse)
async def create_session(
    body: SessionCreateRequest,
    response: Response,
    session: SessionDep,
) -> SessionCreateResponse:
    user_name = body.user_name.strip()
    if not user_name:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="user_name must be non-empty after strip")
    conversation = Conversation(user_name=user_name)  # id auto-generated UUID v4
    session.add(conversation)
    await session.flush()  # populate conversation.id; commit by SessionDep
    token, _exp = encode_user_session(conversation.id, user_name)
    set_user_session_cookie(response, token)
    return SessionCreateResponse(conversation_id=str(conversation.id))
```

### Echo-stub respond() (CHAT-01 + CHAT-02 + SC5)
```python
# Source: services/backend/app/chatkit/server.py — derived from
# github.com/openai/openai-chatkit-advanced-samples/main/examples/customer-support/backend/app/server.py respond()
class AgentKitServer(ChatKitServer[AgentKitContext]):
    async def respond(
        self, thread, user_message, context,
    ) -> AsyncIterator[ThreadStreamEvent]:
        items_page = await self.store.load_thread_items(thread.id, None, 20, "desc", context)
        items = list(reversed(items_page.data))
        input_items = await simple_to_agent_input(items)
        agent_context = AgentContext(thread=thread, store=self.store, request_context=context)
        result = Runner.run_streamed(self._echo_agent, input_items, context=agent_context)
        async for ev in stream_agent_response(agent_context, result):
            yield ev  # Store.add_thread_item called by helper, exactly once per item — SC5
```

### Attachment validation (CHAT-05)
```python
# Source: services/backend/app/chatkit/attachments.py — synthesized
import filetype
SNIFF = 262
ALLOWED = {"image/png", "image/jpeg", "image/webp", "application/pdf"}

async def write_file(self, attachment_id, data, context):
    if not data:
        raise HTTPException(400, detail="Empty payload")
    if len(data) > settings.max_attachment_bytes:
        raise HTTPException(413, detail="Oversize")
    head = data[:SNIFF] if len(data) >= SNIFF else data
    guess = filetype.guess(head)
    if guess is None or guess.mime not in ALLOWED:
        raise HTTPException(415, detail="Unrecognized or disallowed type")
    attachment = await self._load_pending_attachment(attachment_id, context)
    if attachment.mime_type != guess.mime:
        raise HTTPException(415, detail="MIME mismatch")
    # Persist bytes + row...
```

---

## 22. State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| `openai.beta.chatkit.sessions.create` (hosted) | `openai-chatkit` self-hosted SDK + custom Store | 2025-08 (chatkit-python 0.0.1 release) | Phase 4 chooses self-hosted; sample-driven idiomatic shape |
| `python-magic` (libmagic system dep) | `filetype.py` (pure-Python) | locked by D-07 | No `apt-get install libmagic1` in Dockerfile; image stays slim |
| In-memory Store (sample default) | DB-backed Store | locked by Pitfall #1 + CHAT-02 | Postgres = source of truth; admin observability via SQL |
| Single-router cookie+chat | Two-router split (issuing vs requiring) | Phase 3 D-10 calcified pattern | Mirrors admin auth shape; less special-casing in deps |
| Hardcoded model strings | env-driven `ECHO_STUB_MODEL` (Phase 4) → `agent_configs.model` (Phase 5) | Phase 5 swap | Admin can change model without restart (Phase 7 AGNT-05) |

**Deprecated/outdated:**
- **`InMemoryStore`** — what the chatkit-python quickstart uses. Acceptable for tutorials; never for production.
- **`LocalAttachmentStore` 5MB image-only** — what the customer-support sample uses. We extend it with 25MB cap + 4-type allowlist + filetype sniff overlay.
- **Wildcard CORS (`allow_origins=["*"]`)** — what the customer-support sample uses. Incompatible with `allow_credentials=True`; we use explicit allowlist.

---

## 23. Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | The customer-support sample's `respond()` shape (load_thread_items + simple_to_agent_input + Runner.run_streamed + stream_agent_response loop) is the exact idiomatic pattern that satisfies SC5 "exactly once" persistence. | §6.3 | LOW — verified against [chatkit-python docs/guides/respond-to-user-message.md] and the Context7-indexed source; multiple reference impls match. If wrong, integration test (test_chatkit_endpoint_smoke.py) would surface it — caught by SC5 verification gate. |
| A2 | Sliding-TTL cookie reissue inside `get_user_session` dep is correct for this pattern (vs reissuing in handler bodies). | §8.3 | LOW — FastAPI's `Response` dep injection is a documented capability; reissue inside a dep is the standard sliding-session pattern. If wrong (e.g. Response not yet flushed when dep returns), tests will catch it. |
| A3 | filetype.py 1.2.0 (Nov 2022) is still the current line — no 1.3 or 2.x exists as of 2026-05-03. | §2 | LOW — verified PyPI today; filetype is a stable, narrow-purpose lib that doesn't churn. |
| A4 | `httpx.AsyncClient` with `transport=ASGITransport(app=app)` auto-forwards cookies between requests in the same client lifetime, matching browser cookie-jar behavior. | §11.3 | LOW — documented httpx behavior; conftest.py already uses this pattern. Test will fail loud if not. |
| A5 | The `SameSite=Lax` choice works for `localhost:5173 → localhost:8000` cross-port-localhost scenario in all major browsers (Chrome 130+, Firefox 134+, Safari 18). | §8.2 | LOW — cross-port localhost is "same site" per RFC 6265bis; major browser implementations agree. If wrong, a dev-mode smoke test catches it before phase-gate. |
| A6 | The `_DEV_DEFAULTS` post-init validator (Phase 3 D-04..D-07) runs over `_DEV_DEFAULTS.items()` at class load and adding entries to the dict is sufficient. | §9.1 | NONE — verified by reading services/backend/app/settings.py L70-94 (current file). |
| A7 | `chatkit_attachments.id` is a String(255) PK because ChatKit-issued attachment IDs are strings; the Phase 4 schema in CONTEXT.md D-06 specifies String(255) explicitly. | §12.2 | NONE — copy-from-CONTEXT, no inference. |
| A8 | `openai-agents 0.15.1` is API-compatible with 0.15.0 — released yesterday (May 2, 2026), one-day-old patch release. | §2 | LOW — semver minor-patch convention; if a 0.15.0 → 0.15.1 introduced breaking changes, that would be a release-engineering bug. Phase 4 should re-verify by reading the changelog at plan-write time. |
| A9 | Option A (drop client_secret minting) is the right answer for this project's self-hosted-ChatKit architecture. | §5 / §6 | MEDIUM — this is an architectural recommendation that touches REQUIREMENTS.md wording. If the user prefers Option B, the planner needs to add openai SDK call + Agent Builder workflow ID gate. **Surface this to the user at plan-write time.** |
| A10 | The `chatkit.agents.stream_agent_response` helper's behavior is to call `Store.add_thread_item` exactly once per finalized `ThreadItem` — i.e. the SC5 "exactly once" guarantee comes from the helper, not from our code. | §6.3 | LOW — documented behavior in chatkit-python docs and the customer-support sample relies on it; if the helper changed semantics in a future version, our SC5 integration test would catch the regression. |

**A9 is the only ASSUMED claim that needs the user's confirmation.** All others are VERIFIED or have low risk-if-wrong.

---

## 24. Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| Python 3.13 | Backend runtime | ✓ | 3.13.x via Phase 1 Dockerfile | — |
| PostgreSQL 17 | Backend DB + tests | ✓ | 17 via Phase 1 docker-compose | — |
| Docker volume support | Attachment bytes (D-05) | ✓ | Phase 2 D-13 already proven the pattern via crm `runtime_images` | — |
| OpenAI API access | Echo Agent run (Phase 4 stub) | ✓ in dev (real key) / ✓ in tests (mocked) | OPENAI_API_KEY set per Phase 1; OAuth not needed | Mock at `Runner.run_streamed` level for tests |
| `uv` package manager | Container build + Alembic exec | ✓ | Phase 1 Dockerfile | — |
| Internet for OpenAI API | Live dev runs only (NOT tests) | ✓ for dev | — | Tests run offline via Phase 1 D-14 unit-mocks layer |

**Missing dependencies with no fallback:** None.
**Missing dependencies with fallback:** None.

---

## 25. Project Constraints (from CLAUDE.md)

These directives MUST be honored by the planner:

- **No CI in v1** — Phase 4 verification runs via `make test-backend` (existing Phase 3 target), no `.github/workflows/` additions.
- **`.env` is the only config source** — every Phase 4 settings field reads from `.env` via pydantic-settings; `.env.example` documents.
- **`org_id` on every persistence model from day one** — `chatkit_attachments` carries `org_id` per ADR 0001 (D-06 schema).
- **Don't wrap ChatKit / Agents SDK primitives** — only allowed wrappers in Phase 4: `PgChatKitStore`, `AttachmentStoreImpl`, `AgentKitServer`, `AgentKitContext` (the dataclass acting as `RequestContext` per CLAUDE.md). NO `ConversationService`, NO `IChatKitGateway`, NO `BaseAgent`.
- **Backend Postgres is source of truth for conversations** — PgChatKitStore is THE write path; SC5 verifies "exactly once via the Store."
- **Tool input models use concrete typed fields** — Phase 4 adds NO function_tool definitions (those are Phase 5); the rule applies to Phase 5 not Phase 4.
- **Models are loaded dynamically** — Phase 4 hardcodes `gpt-5.4-mini` for the echo stub; Phase 5 deletes that field and uses `agent_configs.model`. Phase 4 is forward-compatible.
- **Single-worker uvicorn in v1** — Phase 4 adds NO multi-worker concerns; cookie posture stateless via signed JWT (no Redis denylist).
- **REST default; WebSocket only for admin live conversation-detail stream** — Phase 4 adds NO WebSocket endpoints. ChatKit's SSE is REST-with-streaming-response, NOT WebSocket.
- **Dummy CRM lives in its own Postgres schema** — Phase 4 doesn't touch CRM. No CRM client added (that's Phase 5 AI-03).

---

## 26. Open Questions for the Planner

1. **Which auth pattern: Option A (cookie-only, no client_secret) or Option B (cookie + synthetic client_secret)?**
   - A1 default: Option A. RECOMMENDED because (a) matches self-hosted architecture, (b) avoids Agent Builder workflow-id ops dependency, (c) drops complexity from the FE (Phase 7) which then uses the simpler `useChatKit({ api: { url, domainKey } })` config.
   - The planner should put this question to the user at `/gsd-plan-phase` time. If the user picks Option B, Phase 4 also needs:
     - `OPENAI_CHATKIT_WORKFLOW_ID=wf_REPLACE-ME` in `.env.example` + `_DEV_DEFAULTS` gate.
     - `client.beta.chatkit.sessions.create(...)` call inside the `/api/chatkit/session` endpoint.
     - `client.beta.chatkit.sessions.create(...)` AGAIN inside the `/api/chatkit/refresh` endpoint (no dedicated refresh API exists in openai-python 2.x; recreate is the canonical pattern).
     - Test fixture for `mock_openai_chatkit_sessions`.

2. **Does the planner edit REQUIREMENTS.md (CHAT-03/CHAT-04 wording) in plan-write or defer?**
   - If Option A is taken, the spec wording technically becomes inaccurate (CHAT-03 says "mints a ChatKit `client_secret` server-side"). The cleanest answer is: edit REQUIREMENTS.md in plan-write commit alongside the architecture clarification. Document rationale.

3. **Two-phase upload row strategy: pending-flag column or in-memory-pending dict?**
   - §7.4 recommends in-memory-pending dict (no schema column needed). Planner picks at plan-write time. The customer-support sample uses an even simpler in-memory store (no DB row at all); we can't use that because Phase 6 admin needs to query attachments by SQL.

All other research questions from CONTEXT.md `<specifics>` are resolved in this document — see assumption log A1-A10 for confidence levels on the resolutions.

---

## 27. Sources

### Primary (HIGH confidence)
- [openai-chatkit on PyPI 1.6.3](https://pypi.org/project/openai-chatkit/) — version + release date verification
- [openai-agents on PyPI 0.15.1](https://pypi.org/project/openai-agents/) — version + release date verification (Released May 2, 2026)
- [filetype on PyPI 1.2.0](https://pypi.org/project/filetype/) — buffer size + API + return shape
- [openai-chatkit-advanced-samples customer-support backend/app/main.py](https://github.com/openai/openai-chatkit-advanced-samples/blob/main/examples/customer-support/backend/app/main.py) — exact FastAPI mount shape, attachment endpoints, CORS posture
- [openai-chatkit-advanced-samples customer-support backend/app/server.py](https://github.com/openai/openai-chatkit-advanced-samples/blob/main/examples/customer-support/backend/app/server.py) — exact respond() body, AgentContext usage, stream_agent_response invocation
- [openai-chatkit-advanced-samples customer-support backend/app/attachment_store.py](https://github.com/openai/openai-chatkit-advanced-samples/blob/main/examples/customer-support/backend/app/attachment_store.py) — LocalAttachmentStore reference shape (validators, write_file, read_file, two-phase upload pattern)
- [chatkit-python docs/quickstart.md](https://github.com/openai/chatkit-python/blob/main/docs/quickstart.md) — Store quickstart template (in-memory reference)
- [chatkit-python docs/guides/respond-to-user-message.md](https://github.com/openai/chatkit-python/blob/main/docs/guides/respond-to-user-message.md) — respond() signature + ChatKitServer subclass pattern
- [chatkit-python docs/guides/accept-rich-user-input.md](https://github.com/openai/chatkit-python/blob/main/docs/guides/accept-rich-user-input.md) — AttachmentStore two-phase upload contract + ThreadItemConverter pattern
- [chatkit-python docs/guides/prepare-your-app-for-production.md](https://github.com/openai/chatkit-python/blob/main/docs/guides/prepare-your-app-for-production.md) — domain key role + authentication guidance
- [chatkit-js docs/guides/authentication.mdx](https://github.com/openai/chatkit-js/blob/main/packages/docs/src/content/docs/guides/authentication.mdx) — getClientSecret pattern (hosted-mode reference)
- [chatkit-js docs/guides/custom-backends.mdx](https://github.com/openai/chatkit-js/blob/main/packages/docs/src/content/docs/guides/custom-backends.mdx) — self-hosted custom-fetch pattern
- [openai.github.io/chatkit-js — Managed vs. self-hosted backend](https://openai.github.io/chatkit-js) — definitive architectural distinction
- [Context7 /openai/chatkit-python](https://context7.com/openai/chatkit-python/llms.txt) — InMemoryStore reference + Agent integration imports + ThreadItemConverter examples
- [Context7 /openai/openai-chatkit-advanced-samples](https://context7.com/openai/openai-chatkit-advanced-samples/llms.txt) — useChatKit configuration patterns + two-phase upload backend + ChatKitPanel reference
- [Context7 /openai/chatkit-js](https://context7.com/openai/chatkit-js/llms.txt) — getClientSecret + custom backend + token authentication patterns
- [DeepWiki openai/chatkit-python Storage Interfaces](https://deepwiki.com/openai/chatkit-python/3.2-storage-interfaces) — full Store ABC method enumeration + AttachmentStore distinction

### Secondary (MEDIUM confidence)
- [OpenAI Developer Community thread #1361276](https://community.openai.com/t/chatkit-session-create-where-is-openai-chatkit-sessions-create/1361276) — `client.beta.chatkit.sessions.create` namespace verification (cross-confirmed by Issue #2689)
- [openai/openai-python Issue #2689](https://github.com/openai/openai-python/issues/2689) — ChatKit availability in openai-python beta resource
- [eesel.ai blog — ChatKit Sessions API guide](https://www.eesel.ai/blog/openai-chatkit-sessions-api) — high-level pattern overview (used as cross-check, not authoritative)

### Tertiary (LOW confidence — explicitly flagged)
- [OpenAI Developer Community #1369731 — keep ChatKit session active](https://community.openai.com/t/i-want-to-learn-how-to-use-chatkit-to-keep-a-session-active-for-over-10-minutes-in-the-same-thread/1369731) — refresh-via-recreate pattern for hosted mode (only relevant if Option B selected)

---

## 28. Metadata

**Confidence breakdown:**
- Standard stack: HIGH — every library version verified against PyPI today (2026-05-03)
- Architecture: HIGH — customer-support sample source verified line-by-line; chatkit-python Store + AttachmentStore ABCs confirmed against multiple sources (DeepWiki + Context7 + raw GitHub)
- Pitfalls: HIGH — Pitfall #1, #2, #10, #11 from the project's own PITFALLS.md cross-referenced; new pitfalls in §20 derived from this research
- Self-hosted/hosted distinction: HIGH — explicitly documented in chatkit-js "Managed vs. self-hosted backend" architecture page; multi-source confirmed
- Option A vs Option B recommendation: MEDIUM — architectural call requiring user confirmation; the recommendation rationale is HIGH confidence

**Research date:** 2026-05-03
**Valid until:** 2026-06-03 — 30 days for stable libs (openai-chatkit hasn't shipped a new version since Mar 4; filetype hasn't moved since Nov 2022). openai-agents shipped 0.15.1 yesterday — re-verify before plan-write if plan-write slips past 2026-05-15.
