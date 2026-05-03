# Phase 4: ChatKit Integration - Pattern Map

**Mapped:** 2026-05-03
**Files analyzed:** 12 new + 8 modified = 20
**Analogs found:** 17 / 20 (3 SDK-subclass files have no Phase 1-3 analog — RESEARCH §3-§7 is canonical instead)

---

## File Classification

### New files

| New File | Role | Data Flow | Closest Analog | Match Quality |
|----------|------|-----------|----------------|---------------|
| `services/backend/app/chatkit/__init__.py` | Package marker | n/a | `services/backend/app/api/admin/__init__.py` (router-assembly init) | role-match (init pattern only — NOT router assembly) |
| `services/backend/app/chatkit/server.py` | ChatKit SDK subclass | streaming SSE handler | **NO Phase 1-3 analog — SDK subclass; mirror customer-support sample per RESEARCH §3 + §6** | sdk-no-analog |
| `services/backend/app/chatkit/store.py` | Persistence Store impl (`Store[AgentKitContext]`) | CRUD on JSONB tables | `services/backend/app/persistence/models/chatkit_thread.py` + `chatkit_item.py` (target tables) **NO Store impl analog — RESEARCH §4 canonical** | sdk-no-analog |
| `services/backend/app/chatkit/context.py` | Per-request dataclass (allowed wrapper per Pitfall #2) | request-scoped state holder | `services/backend/app/auth/jwt.py::JwtPayload` `@dataclass(frozen=True)` shape | role-match (dataclass shape) |
| `services/backend/app/chatkit/attachments.py` | AttachmentStore impl + filetype.py validator | file-I/O + validation | `services/crm/app/main.py` (StaticFiles mount precedent for D-13 volume; **AttachmentStore subclass has no analog — RESEARCH §7 canonical**) | partial (volume pattern only) |
| `services/backend/app/api/chatkit.py` | API router (two routers: public + protected) | request-response (cookie issuance + ChatKit protocol delegation) | `services/backend/app/api/admin/__init__.py` + `services/backend/app/api/admin/auth.py` (two-router public + protected pattern) | exact |
| `services/backend/app/auth/user_session.py` | Auth helper (PyJWT encode/decode + FastAPI dep + cookie helper) | request-scoped JWT decode + sliding cookie reissue | `services/backend/app/auth/jwt.py` (encode/decode) + `services/backend/app/auth/dependencies.py` (FastAPI dep) | exact |
| `services/backend/app/persistence/models/chatkit_attachment.py` | ORM model | n/a (declarative schema) | `services/backend/app/persistence/models/chatkit_thread.py` (Phase 3 ChatKit JSONB-table sibling) | exact |
| `services/backend/alembic/versions/<rev>_add_chatkit_attachments_table.py` | Alembic migration | DDL | `services/backend/alembic/versions/b7630a67cf01_initial_backend_schema.py` (Phase 3 initial migration shape) | exact (autogen output) |
| `services/backend/tests/test_chatkit_session.py` | Test file (CHAT-03) | request-response assertions | `services/backend/tests/test_auth_login.py` (cookie-bearing AsyncClient + Pydantic 422 + 401 + 200 patterns) | exact |
| `services/backend/tests/test_user_session_cookie.py` | Test file (CHAT-04) | request-response + cookie expiry/tamper | `services/backend/tests/test_auth_login.py` + a yet-to-be-written analog for the dep itself | role-match |
| `services/backend/tests/test_attachment_validation.py` | Test file (CHAT-05) | fixture-driven byte upload | `services/backend/tests/test_auth_login.py` (request-response shape only — fixture-bytes pattern is new) | partial |
| `services/backend/tests/test_chatkit_endpoint_smoke.py` | Test file (CHAT-01 + CHAT-02 + SC5) | integration with row-count assertions | `services/backend/tests/test_health.py` (smoke + row count assertions via `text("SELECT COUNT(*) FROM ...")`) | role-match |
| `services/backend/tests/test_settings_chatkit.py` | Test file (CHAT-06; **EXTENDS** test_settings.py) | direct Settings construction with overrides | `services/backend/tests/test_settings.py` (7-case prod-gate validator pattern) | exact (literal extension) |
| `services/backend/tests/fixtures/attachments/*.{png,jpg,webp,pdf,bin}` | Byte fixtures | static binary data | **No analog — Phase 4 introduces first byte-fixture directory in tests/** | new |

### Modified files

| Modified File | Edit Role | Closest Analog (for the edit pattern) | Match Quality |
|---------------|-----------|---------------------------------------|---------------|
| `services/backend/app/main.py` | +CORSMiddleware, +chatkit router include, +lifespan augment | `services/backend/app/main.py` itself (existing `app.include_router(admin_router, prefix="/api")` line 167) + `services/crm/app/main.py` (CORS-free shape but module-level `app` + lifespan precedent) | exact (self-extension) |
| `services/backend/app/settings.py` | +5 fields, +2 `_DEV_DEFAULTS` entries, docstring update | `services/backend/app/settings.py` itself (lines 35-39 dict, lines 70-94 validator) | exact (self-extension) |
| `services/backend/app/persistence/models/__init__.py` | +1 re-export | `services/backend/app/persistence/models/__init__.py` itself (Phase 3 D-15 re-export pattern) | exact (self-extension) |
| `services/backend/pyproject.toml` | +4 runtime deps | `services/backend/pyproject.toml` itself (Phase 3 deps lines 6-20; Pitfall F lockstep) | exact (self-extension) |
| `docker-compose.yml` | +backend volume mount, +named volume | `docker-compose.yml` itself (postgres `pg_data:/var/lib/postgresql/data` + top-level `volumes:` block) | exact (self-pattern) |
| `docker-compose.override.yml` | +same volume on dev overlay | `docker-compose.override.yml` itself (existing volumes blocks pattern) | exact (self-pattern) |
| `.env.example` | +5 vars under new `[Phase 4]` group tag | `.env.example` itself (Phase 1 D-04 calcified `[Phase N]` group-tag pattern) | exact (self-extension) |
| `.planning/REQUIREMENTS.md` | CHAT-03 + CHAT-04 wording updates per `<post_research_reconciliation>` D-19 | n/a (doc edit) | n/a |
| `.planning/research/ARCHITECTURE.md` | §3.8 small additive paragraph per RESEARCH §13 | n/a (doc edit) | n/a |

---

## Pattern Assignments

### `services/backend/app/auth/user_session.py` (auth helper, request-scoped JWT + sliding cookie)

**Closest analog 1 (encode/decode):** `services/backend/app/auth/jwt.py` lines 1-58

**Imports + module docstring pattern** (jwt.py lines 1-25):
```python
"""JWT encode/decode via PyJWT (HS256).

The CLAUDE.md / STACK.md "What NOT to Use" avoid-list forbids the unmaintained
JOSE wrapper; PyJWT is the locked pin. PyJWT ships HS256 + RS256 + EdDSA support
out of the box.
...
Algorithm-confusion defense: decode_token passes the allowed algorithm set as a
list (NOT a string) — PyJWT rejects any token whose header `alg` is not in the
list, so an attacker forging a token with alg="none" or alg="RS256" is rejected
at the decode step.
"""
from __future__ import annotations

import time
import uuid
from dataclasses import dataclass

import jwt

from app.settings import settings
```

**Frozen-dataclass payload pattern** (jwt.py lines 28-33):
```python
@dataclass(frozen=True)
class JwtPayload:
    sub: str  # admin_user.id (str UUID)
    email: str
    iat: int
    exp: int
```

**Encode pattern with required claims** (jwt.py lines 36-45):
```python
def encode_token(admin_id: uuid.UUID, email: str) -> tuple[str, int]:
    """Returns (jwt_string, exp_unix_seconds)."""
    iat = int(time.time())
    exp = iat + settings.jwt_ttl_seconds
    payload = {"sub": str(admin_id), "email": email, "iat": iat, "exp": exp}
    token = jwt.encode(payload, settings.jwt_secret.get_secret_value(), algorithm="HS256")
    return token, exp
```

**Decode pattern with list-form algorithms + required-claim enforcement** (jwt.py lines 48-58):
```python
def decode_token(token: str) -> JwtPayload:
    """Raises jwt.InvalidTokenError ... on any failure. The dependency layer
    catches and returns 401."""
    raw = jwt.decode(
        token,
        settings.jwt_secret.get_secret_value(),
        algorithms=["HS256"],
        options={"require": ["sub", "email", "iat", "exp"]},
    )
    return JwtPayload(sub=raw["sub"], email=raw["email"], iat=raw["iat"], exp=raw["exp"])
```

**Closest analog 2 (FastAPI dep + defensive catch):** `services/backend/app/auth/dependencies.py` lines 1-54

**FastAPI dep with `(jwt.InvalidTokenError, ValueError)` defensive catch — gap closure 03-11** (dependencies.py lines 30-49):
```python
async def get_current_admin(
    creds: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
    session: SessionDep,
) -> AdminUser:
    """Resolve the authenticated AdminUser or raise 401."""
    if creds is None or creds.scheme.lower() != "bearer":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)
    try:
        payload = decode_token(creds.credentials)
        admin_uuid = uuid.UUID(payload.sub)
    except (jwt.InvalidTokenError, ValueError):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED) from None
    admin = (
        await session.execute(
            select(AdminUser).where(AdminUser.id == admin_uuid),
        )
    ).scalar_one_or_none()
    if admin is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)
    return admin


# Type alias for routers (mirrors SessionDep alias style from app/db.py)
AdminDep = Annotated[AdminUser, Depends(get_current_admin)]
```

**Phase 4 deviations (this file is the closest mirror in Phase 4):**
- Uses **`USER_SESSION_SECRET`**, NOT `JWT_SECRET` (D-03; commercial-fork rotation independence per FORK_CHECKLIST §2).
- Required claims become **`["sub", "user_name", "iat", "exp"]`** (4 claims, distinct from admin's `["sub", "email", "iat", "exp"]`).
- `JwtPayload` analog renamed to `UserSession` and carries `conversation_id: uuid.UUID` (parsed from `sub`) + `user_name: str` (NOT `email`).
- Reads cookie via **`request.cookies.get("agentkit_user_session")`** instead of `Authorization: Bearer` header — replaces the `HTTPBearer` security helper entirely. No `HTTPAuthorizationCredentials`, no `_bearer = HTTPBearer(auto_error=False)`.
- **Sliding cookie reissue** — every successful invocation calls `response.set_cookie(...)` with fresh `exp = now + USER_SESSION_TTL_SECONDS`. Phase 3's `get_current_admin` does NOT reissue (admin JWT is fixed-TTL); Phase 4's user-session dep is a deliberate divergence (D-04).
- **No DB lookup** — Phase 3 admin dep does `SELECT FROM admin_users WHERE id = ...` after JWT decode; Phase 4 user-session dep skips this (single-worker uvicorn + stateless cookie posture per BEND-07; the JWT IS the source of truth).
- **Both `(jwt.InvalidTokenError, ValueError)`** catch is mandatory — `uuid.UUID(raw["sub"])` raises `ValueError` on malformed sub (PyJWT 2.x defensive pattern from gap closure 03-11). Mirror this verbatim.
- New helper `set_user_session_cookie(response, token)` factored separately so `/api/chatkit/session` (which has NO dep) can call it directly and the dep can call it on every protected request.
- Cookie attrs: `httponly=True`, `samesite="lax"`, `secure=(settings.environment == "production")`, `path="/api/chatkit"`, `max_age=settings.user_session_ttl_seconds`. Cookie name **`agentkit_user_session`** (hardcoded module constant `COOKIE_NAME`).

**Acceptance hints** (grep-able):
- `algorithms=["HS256"]` (list defense — must be list, not string)
- `options={"require": ["sub", "user_name", "iat", "exp"]}` (4 required claims)
- `except (jwt.InvalidTokenError, ValueError):` (defensive catch — both types)
- `samesite="lax"` (NOT `strict`, NOT `none`)
- `path="/api/chatkit"` (scoped — NOT `/`)

---

### `services/backend/app/api/chatkit.py` (API router — two routers split: public-issuance + cookie-protected)

**Closest analog:** `services/backend/app/api/admin/__init__.py` (lines 1-33) + `services/backend/app/api/admin/auth.py` (lines 1-30)

**Two-router assembly pattern** (admin/__init__.py lines 12-32):
```python
from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.admin.auth import protected_router as auth_protected_router
from app.api.admin.auth import public_router as auth_public_router
from app.auth.dependencies import get_current_admin

# /api/admin parent. Public endpoints mount directly; protected endpoints mount
# under the authenticated_router so the bearer guard fires automatically.
admin_router = APIRouter(prefix="/admin")

# Public surface: /api/admin/auth/login only (the gate to get a token).
admin_router.include_router(auth_public_router, prefix="/auth")

# Protected surface: /api/admin/auth/{logout,me} + Phase 6 sub-routers (later).
authenticated_router = APIRouter(dependencies=[Depends(get_current_admin)])
authenticated_router.include_router(auth_protected_router, prefix="/auth")
admin_router.include_router(authenticated_router)

__all__ = ["admin_router"]
```

**Two-router definition pattern** (admin/auth.py lines 24-30):
```python
# /login is intentionally on its own router so admin/__init__.py can mount it
# WITHOUT the get_current_admin guard.
public_router = APIRouter(tags=["admin-auth"])

# /logout + /me get the get_current_admin dep applied by admin/__init__.py.
protected_router = APIRouter(tags=["admin-auth"])
```

**Public endpoint pattern (issues credential)** (admin/auth.py lines 32-51):
```python
@public_router.post("/login", response_model=LoginResponse)
async def login(body: LoginRequest, session: SessionDep) -> LoginResponse:
    """Authenticate admin via email + password; return JWT.

    D-10: returns 401 on bad creds without leaking which check failed.
    Updates admin.last_login_at on success (D-09).
    """
    email_normalized = body.email.lower()
    admin = (
        await session.execute(
            select(AdminUser).where(AdminUser.email == email_normalized),
        )
    ).scalar_one_or_none()
    if admin is None or not verify_password(body.password, admin.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)
    admin.last_login_at = datetime.now(UTC)
    token, exp = encode_token(admin.id, admin.email)
    return LoginResponse(access_token=token, expires_at=exp)
```

**Phase 4 deviations:**
- Two routers named `chatkit_session_router` (public — issues cookie) and `chatkit_protected_router` (cookie-required). **Both include `prefix="/chatkit"`** — Phase 3 admin used `prefix="/admin"` on the parent and `/auth` on sub-routers; Phase 4 has no parent assembly because all protected endpoints share the same `/api/chatkit` prefix and there's no nested sub-router structure.
- `chatkit_session_router` exposes **`POST /session`** only (the cookie-issuing endpoint per D-19/D-02). NO `/api/chatkit/refresh` endpoint per D-19 (LOCKED — supersedes D-11; refresh is the sliding-TTL cookie reissue inside `get_user_session`).
- `chatkit_protected_router` exposes 4 endpoints: **`POST ""`** (the ChatKit protocol endpoint that delegates to `ChatKitServer.process()`), **`POST/PUT /attachments/{attachment_id}/upload`**, **`GET /attachments/{attachment_id}/content`**.
- Mounted in `app/main.py` via **two** `app.include_router(..., prefix="/api")` calls (NOT one parent → two children like admin). This is intentional — the routers are siblings under `/api/chatkit`, distinguished only by the cookie-dep boundary.
- Session endpoint body is `SessionCreateRequest` (Pydantic v2, `extra="forbid"`, `user_name: str` with `StringConstraints(min_length=1, max_length=255, strip_whitespace=True)` — see CONTEXT.md `<decisions>` D-02). Returns `SessionCreateResponse` = `{conversation_id: str}` ONLY — **NO `client_secret`** per D-19 LOCKED.
- Session endpoint's flow: validate body → INSERT `Conversation` row → encode user-session JWT → call `set_user_session_cookie(response, token)` → return `{conversation_id}`. **NO `openai.beta.chatkit.sessions.create()` call** per D-19.
- ChatKit protocol endpoint reads `request.app.state.chatkit_server`, builds `AgentKitContext(request, db_session, user_session)`, calls `await server.process(payload, context)`, branches on `StreamingResult` → `StreamingResponse(media_type="text/event-stream")` vs JSON. Reference shape per RESEARCH §3.2 (mirrors customer-support sample lines 33-42).
- Attachment upload endpoint mirrors the customer-support sample's `multipart/form-data` parser pattern (RESEARCH §7.3) — handles both multipart and raw `request.body()` bytes, then delegates to `server.attachment_store.write_file(attachment_id, data, context)`.
- Attachment content endpoint sends `Cache-Control: private, max-age=300` and `Content-Disposition: inline; filename="..."` headers (D-17 — 5min FE-side cache, per-conversation auth).

**Acceptance hints**:
- `chatkit_session_router = APIRouter(prefix="/chatkit"`
- `chatkit_protected_router = APIRouter(prefix="/chatkit", ..., dependencies=[Depends(get_user_session)])`
- `app.include_router(chatkit_session_router, prefix="/api")` (sibling, not nested)
- `app.include_router(chatkit_protected_router, prefix="/api")`
- `if isinstance(result, StreamingResult): return StreamingResponse(result, media_type="text/event-stream")`
- No grep hit for `client_secret` (Option A locked)
- No grep hit for `sessions.create` or `sessions.refresh`

---

### `services/backend/app/chatkit/server.py` (`AgentKitServer(ChatKitServer)` subclass)

**Closest analog: NONE.** Phase 1-3 have no SDK-subclass file. Use the canonical reference per **RESEARCH §3 + §6** (customer-support sample's `backend/app/server.py` lines 1-50 reference shape, fetched 2026-05-03). Excerpts already in RESEARCH §6.1-6.2.

**Phase 4 imports** (RESEARCH §6.2):
```python
from collections.abc import AsyncIterator
from agents import Agent, RunConfig, Runner
from agents.model_settings import ModelSettings
from chatkit.agents import AgentContext, stream_agent_response, simple_to_agent_input
from chatkit.server import ChatKitServer
from chatkit.types import ThreadMetadata, UserMessageItem, ThreadStreamEvent

from app.chatkit.context import AgentKitContext
from app.chatkit.store import PgChatKitStore
from app.chatkit.attachments import AttachmentStoreImpl
from app.settings import settings
```

**Phase 4 subclass shape** (RESEARCH §6.2, condensed):
```python
class AgentKitServer(ChatKitServer[AgentKitContext]):
    """Phase 4: echo stub. Phase 5 swaps in real triage + PersistRunHooks."""

    def __init__(self) -> None:
        super().__init__(
            store=PgChatKitStore(),
            attachment_store=AttachmentStoreImpl(),
        )
        self._echo_agent: Agent[AgentContext] = Agent[AgentContext](
            name="EchoAgent",
            model=settings.echo_stub_model,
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
        items_page = await self.store.load_thread_items(thread.id, None, 20, "desc", context)
        items = list(reversed(items_page.data))
        input_items = await simple_to_agent_input(items)
        agent_context = AgentContext(thread=thread, store=self.store, request_context=context)
        result = Runner.run_streamed(
            self._echo_agent,
            input_items,
            context=agent_context,
            run_config=RunConfig(model_settings=ModelSettings(temperature=0.0)),
        )
        async for event in stream_agent_response(agent_context, result):
            yield event
```

**Phase 4 design notes (no Phase 1-3 deviations because no Phase 1-3 analog):**
- Subclass `ChatKitServer[AgentKitContext]` — generic-typed against the per-request context dataclass.
- The 3 allowed Pitfall #2 wrappers in this phase: `AgentKitServer` subclass, `PgChatKitStore` subclass, `AttachmentStoreImpl` subclass, `AgentKitContext` dataclass. NO `ConversationService`, NO `IChatKitGateway`, NO `MyAgent(Agent)`.
- No customer-profile prepend (Phase 5 concern); no `_maybe_update_thread_title` (Phase 5 concern). Strip these from the customer-support sample reference body.
- **SC5 satisfaction lives in `stream_agent_response`** — that helper calls `store.add_thread_item` exactly once per `ThreadItem`. Do NOT add parallel writes to `chatkit_items` from anywhere else (Pitfall #1).
- Phase 5 swap is two lines (RESEARCH §6.2): replace `Runner.run_streamed(self._echo_agent, ...)` with `Runner.run_streamed(triage, ..., hooks=PersistRunHooks(agent_context))`.

**Acceptance hints**:
- `class AgentKitServer(ChatKitServer[AgentKitContext]):`
- `super().__init__(store=PgChatKitStore(), attachment_store=AttachmentStoreImpl())`
- `from chatkit.agents import AgentContext, stream_agent_response`
- `async for event in stream_agent_response(agent_context, result):`
- No grep hit for `class.*Conversation.*Service` or `IChatKit` or `MyAgent`

---

### `services/backend/app/chatkit/store.py` (`PgChatKitStore(Store[AgentKitContext])`)

**Closest analog: NONE for the Store impl itself.** Use the canonical reference per **RESEARCH §4** (Store ABC contract, 13 abstract methods + 2 ID-gen). Two persistence-model siblings provide the **target table shape**.

**Target table — chatkit_threads** (`services/backend/app/persistence/models/chatkit_thread.py` lines 1-37):
```python
"""ChatKitThread — STRING PK (not UUID) per ARCHITECTURE 3.5."""
import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import DateTime, Index, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.persistence.base import SINGLE_TENANT_ORG_ID, Base


class ChatKitThread(Base):
    __tablename__ = "chatkit_threads"

    id: Mapped[str] = mapped_column(String(255), primary_key=True)
    org_id: Mapped[uuid.UUID] = mapped_column(
        nullable=False, default=SINGLE_TENANT_ORG_ID, index=True,
    )
    user_id: Mapped[str] = mapped_column(String(255), nullable=False)  # = user_name
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False,
    )
    data: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)

    __table_args__ = (
        Index("ix_chatkit_threads_org_id_id", "org_id", "id"),
    )
```

**Target table — chatkit_items** (`services/backend/app/persistence/models/chatkit_item.py` lines 19-37):
```python
class ChatKitItem(Base):
    __tablename__ = "chatkit_items"

    id: Mapped[str] = mapped_column(String(255), primary_key=True)
    org_id: Mapped[uuid.UUID] = mapped_column(
        nullable=False, default=SINGLE_TENANT_ORG_ID, index=True,
    )
    thread_id: Mapped[str] = mapped_column(
        ForeignKey("chatkit_threads.id"), nullable=False, index=True,
    )
    user_id: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False,
    )
    data: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
```

**Phase 4 design notes (RESEARCH §4):**
- 13 abstract async methods + 2 sync ID generators on `Store[AgentKitContext]`. RESEARCH §4.1 enumerates all 13.
- **`generate_thread_id` MUST return `str(context.user_session.conversation_id)`** — single ID, two views (Conversation.id == ChatKit thread_id per ARCHITECTURE §3.5). Default would mint a random `thread_*` string and break the join.
- **Stateless** — no `__init__` taking a sessionmaker. Session arrives per-call via `context.db_session` (RESEARCH §4.2). One instance lives on `app.state.chatkit_server.store`.
- All 13 methods use `await context.db_session.execute(...)`. NO commit inside Store methods — `get_session` async-generator in `app/db.py` commits on success.
- **UPSERT on `save_thread` and `save_item`** — `from sqlalchemy.dialects.postgresql import insert; insert(...).on_conflict_do_update(index_elements=["id"], set_={...})`.
- `load_thread` raises **`chatkit.store.NotFoundError`** (NOT FastAPI's HTTPException) when row missing — that's the SDK contract. The handler layer translates.
- `data: Mapped[dict[str, Any]]` is JSONB — write via `thread.model_dump(mode="json")`, read via `ThreadMetadata.model_validate(instance.data)`.
- 3 attachment methods (`save_attachment`, `load_attachment`, `delete_attachment`) operate on the new `chatkit_attachments` table (the new `ChatKitAttachment` model).

**Acceptance hints**:
- `class PgChatKitStore(Store[AgentKitContext]):`
- `def generate_thread_id(self, context: AgentKitContext) -> str:`
- `return str(context.user_session.conversation_id)` (the load-bearing line for Conversation.id == thread_id)
- `await context.db_session.execute(`
- `from chatkit.store import Store, NotFoundError`
- `raise NotFoundError(`
- `from sqlalchemy.dialects.postgresql import insert` + `.on_conflict_do_update(`
- 13 method signatures present (count via `grep -c "async def " app/chatkit/store.py` ≥ 13)

---

### `services/backend/app/chatkit/context.py` (`AgentKitContext` dataclass — Pitfall #2 allowed wrapper)

**Closest analog (dataclass shape only):** `services/backend/app/auth/jwt.py` lines 28-33 — `JwtPayload` `@dataclass(frozen=True)`.

**Excerpt** (jwt.py lines 28-33):
```python
@dataclass(frozen=True)
class JwtPayload:
    sub: str  # admin_user.id (str UUID)
    email: str
    iat: int
    exp: int
```

**Phase 4 deviations:**
- **Mutable** (`@dataclass(slots=True)`, NOT `frozen=True`) — Phase 5 needs to attach `bus: ConversationBus` and `crm: CrmClient` later by extending the same dataclass; freezing locks that down.
- Carries 3 fields in Phase 4 (RESEARCH §4.2): `request: Request`, `db_session: AsyncSession`, `user_session: UserSession`.
- **Two dataclasses likely** — `ChatKitUserContext` (the per-user identity slice — `conversation_id`, `user_name`) and `AgentKitContext` (the per-request slice — request, db_session, user_session). RESEARCH and CONTEXT.md flip-flop on names; the planner picks one consistent shape.  Both are dataclasses, both go in this file.
- **No subclassing of SDK types** — these are pure dataclasses, NOT subclasses of `chatkit.agents.AgentContext` (which is its own type and we instantiate it inside `respond()` per RESEARCH §6.2).

**Acceptance hints**:
- `@dataclass(slots=True)` (NOT `frozen=True`)
- `class AgentKitContext:` (or whatever the planner picks)
- `db_session: AsyncSession`
- `user_session: UserSession`
- No `class.*Context.*Service` (Pitfall #2 anti-pattern)

---

### `services/backend/app/chatkit/attachments.py` (`AttachmentStoreImpl(AttachmentStore)` + filetype.py validator + local volume)

**Closest analog (volume + StaticFiles mount only):** `services/crm/app/main.py` lines 62-68. **AttachmentStore subclass has no analog** — use RESEARCH §7 canonical.

**CRM volume mount precedent (Phase 2 D-13)** (services/crm/app/main.py lines 62-68):
```python
# Image serving — D-13 option (a): runtime dir populated by `make seed-crm`.
# StaticFiles built-in os.commonpath guard rejects directory-traversal (RESEARCH §Pattern 6).
app.mount(
    "/api/images",
    StaticFiles(directory=settings.runtime_images_dir),
    name="images",
)
```

**CRM Dockerfile runtime-dir creation precedent** (services/crm/Dockerfile lines 60-61):
```dockerfile
COPY --from=builder --chown=app:app /app/seed /app/seed
RUN mkdir -p /app/runtime_images && chown app:app /app/runtime_images
```

**Phase 4 design notes (RESEARCH §7):**
- **Path:** `/app/runtime_attachments/` (NOT `/app/runtime_images/` — separate, backend-owned).
- **NO StaticFiles mount.** Phase 4 attachments are served via the explicit `GET /api/chatkit/attachments/{id}/content` handler (router-level cookie dep + per-conversation auth check per D-17). StaticFiles would bypass auth; we MUST go through the dep chain. This is the **load-bearing deviation** from CRM's pattern: the file is served by FastAPI dispatch, not by Starlette StaticFiles.
- **Optional Dockerfile addition:** `RUN mkdir -p /app/runtime_attachments && chown app:app /app/runtime_attachments` mirroring CRM line 61. Or rely on the volume mount alone (named volume creates the dir). Planner's call.
- **AttachmentStore subclass:** `class AttachmentStoreImpl(AttachmentStore[AgentKitContext]):`. 3 abstract methods + `write_file` + `read_file` (RESEARCH §7.2 sketches all). The customer-support sample's `LocalAttachmentStore` is a reference shape, NOT a drop-in (5MB image-only, in-memory dict).
- **filetype.py pipeline (RESEARCH §7):**
  - `SNIFF_BUFFER_BYTES = 262`
  - `ALLOWED_MIME = {"image/png", "image/jpeg", "image/webp", "application/pdf"}`
  - 4 reject paths in `write_file`: oversize → 413, `guess is None` → 415, `guess.mime not in ALLOWED_MIME` → 415, `guess.mime != attachment.mime_type` (claimed-vs-sniffed) → 415.
  - `await asyncio.to_thread(path.write_bytes, data)` — sync I/O off the event loop.
- **Per-conversation auth** in `read_file` (D-17): SELECT `chatkit_attachments` row, assert `instance.conversation_id == context.user_session.conversation_id`, else 403. Independent from the cookie dep on the router (defense-in-depth).
- **`MAX_ATTACHMENT_BYTES`** — env-driven via Settings per RESEARCH §9.2 recommendation (`settings.max_attachment_bytes`, default `26_214_400`).
- **No client_secret-related logic** — pure local-volume + sniff + DB.

**Acceptance hints**:
- `from chatkit.store import AttachmentStore, NotFoundError`
- `import filetype`
- `ALLOWED_MIME = {"image/png", "image/jpeg", "image/webp", "application/pdf"}`
- `SNIFF_BUFFER_BYTES = 262`
- `filetype.guess(head)` (NOT `python-magic`)
- `if guess is None: ... 415` and `if guess.mime not in ALLOWED_MIME: ... 415` and `if attachment.mime_type != guess.mime: ... 415` and `if size > settings.max_attachment_bytes: ... 413`
- `await asyncio.to_thread(path.write_bytes, data)` (sync I/O off-loop)
- `instance.conversation_id != context.user_session.conversation_id ... 403` (D-17 cross-conversation guard)
- No `from magic` or `import magic` (python-magic locked OUT per D-07)

---

### `services/backend/app/persistence/models/chatkit_attachment.py` (ORM model)

**Closest analog:** `services/backend/app/persistence/models/chatkit_thread.py` (entire file, lines 1-37).

Excerpt already shown above under PgChatKitStore section.

**Phase 4 deviations:**
- **`__tablename__ = "chatkit_attachments"`** (not `chatkit_threads`).
- **PK shape:** `id: Mapped[str] = mapped_column(String(255), primary_key=True)` — same as `chatkit_threads` (ChatKit-issued external string IDs, NOT UUIDs).
- **Adds 5 fields beyond the chatkit_threads shape:** `conversation_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("conversations.id"), nullable=False, index=True)`, `filename: Mapped[str] = mapped_column(String(512), nullable=False)`, `sniffed_mime: Mapped[str] = mapped_column(String(64), nullable=False)`, `claimed_mime: Mapped[str] = mapped_column(String(64), nullable=False)`, `size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)`.
- **No `data: Mapped[dict[str, Any]] = mapped_column(JSONB, ...)` field** — `chatkit_attachments` carries normalised typed columns, NOT a JSONB blob. ChatKit's `Attachment` Pydantic type is recoverable from these columns + the on-disk bytes.
- **No `user_id` field** — derived from the `conversations.id` FK chain in queries.
- Carries `org_id` per ADR 0001 (same shape as chatkit_threads): `Mapped[uuid.UUID] = mapped_column(nullable=False, default=SINGLE_TENANT_ORG_ID, index=True)`.
- Composite index: `Index("ix_chatkit_attachments_org_id_id", "org_id", "id")` mirrors chatkit_threads.

**Schema reference (CONTEXT.md D-06 lines 92-115):**
```python
class ChatKitAttachment(Base):
    __tablename__ = "chatkit_attachments"

    id: Mapped[str] = mapped_column(String(255), primary_key=True)  # ChatKit-issued
    org_id: Mapped[uuid.UUID] = mapped_column(
        nullable=False, default=SINGLE_TENANT_ORG_ID, index=True,
    )
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("conversations.id"), nullable=False, index=True,
    )
    filename: Mapped[str] = mapped_column(String(512), nullable=False)
    sniffed_mime: Mapped[str] = mapped_column(String(64), nullable=False)
    claimed_mime: Mapped[str] = mapped_column(String(64), nullable=False)
    size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False,
    )

    __table_args__ = (
        Index("ix_chatkit_attachments_org_id_id", "org_id", "id"),
    )
```

**Acceptance hints**:
- `__tablename__ = "chatkit_attachments"`
- `ForeignKey("conversations.id")`
- `default=SINGLE_TENANT_ORG_ID` (ADR 0001)
- `BigInteger` (NOT `Integer` — 25MB+ files need >2³¹ headroom for future caps)
- `Index("ix_chatkit_attachments_org_id_id", "org_id", "id")`

---

### `services/backend/alembic/versions/<rev>_add_chatkit_attachments_table.py` (Alembic migration)

**Closest analog:** `services/backend/alembic/versions/b7630a67cf01_initial_backend_schema.py` (the Phase 3 initial migration — autogen output, lines 1-120 inspected).

**Header pattern** (b7630a67cf01 lines 1-21):
```python
"""initial backend schema

Revision ID: b7630a67cf01
Revises:
Create Date: 2026-05-03 08:04:20.655745

"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = 'b7630a67cf01'
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None
```

**create_table + indexes pattern (chatkit_threads — sibling shape)** (b7630a67cf01 lines 38-47):
```python
op.create_table('chatkit_threads',
sa.Column('id', sa.String(length=255), nullable=False),
sa.Column('org_id', sa.Uuid(), nullable=False),
sa.Column('user_id', sa.String(length=255), nullable=False),
sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
sa.Column('data', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
sa.PrimaryKeyConstraint('id')
)
op.create_index(op.f('ix_chatkit_threads_org_id'), 'chatkit_threads', ['org_id'], unique=False)
op.create_index('ix_chatkit_threads_org_id_id', 'chatkit_threads', ['org_id', 'id'], unique=False)
```

**Phase 4 design notes:**
- **Generated via `make migrate-backend-revision MSG="add chatkit_attachments table"`** (Phase 1 D-07 hyphenated Make target; runs `docker compose exec -T backend uv run alembic revision --autogenerate -m "..."`).
- **Run via `make migrate-backend`** (Phase 1 D-07; runs `docker compose exec -T backend uv run alembic upgrade head`).
- **`down_revision = 'b7630a67cf01'`** — the new migration's `down_revision` MUST be the existing initial-schema rev id. Autogenerate does this correctly when run against a DB that's already at b7630a67cf01.
- **The 4 Pitfall #9 mitigations in `alembic/env.py` are unchanged** — Phase 4 does not touch env.py.
- **Re-export the new model** in `app/persistence/models/__init__.py` BEFORE running autogen (otherwise it produces an empty migration silently — the env.py asserts `len(target_metadata.tables) > 0` but doesn't catch the case where tables exist but the new model isn't in metadata).
- **Reviewer checklist (RESEARCH §12.2):** non-empty migration, columns match model (id String(255), org_id UUID, conversation_id UUID + FK, filename String(512), sniffed_mime/claimed_mime String(64), size_bytes BigInteger, created_at DateTime(timezone=True)), 3 indexes (org_id, conversation_id, composite org_id_id), FK to conversations.id.

**Acceptance hints**:
- `op.create_table('chatkit_attachments',`
- `sa.ForeignKeyConstraint(['conversation_id'], ['conversations.id'], ),`
- `sa.Column('size_bytes', sa.BigInteger(), nullable=False),`
- `op.create_index('ix_chatkit_attachments_org_id_id', 'chatkit_attachments', ['org_id', 'id'], unique=False)`
- `down_revision: str | Sequence[str] | None = 'b7630a67cf01'` (NOT `None`)

---

### `services/backend/tests/test_chatkit_session.py` (CHAT-03 — session endpoint contract)

**Closest analog:** `services/backend/tests/test_auth_login.py` lines 1-127 (cookie-bearing AsyncClient + 200/401/422 patterns, Pydantic 422 on extra/missing fields).

**Test file imports + fixture pattern** (test_auth_login.py lines 1-19):
```python
"""Integration tests for POST /api/admin/auth/login — Plan 06 contract.

Covers:
- 200 with valid creds returns LoginResponse (access_token + expires_at)
- 401 with wrong password (no enumeration vector — same response as unknown email)
- 401 with unknown email
- 422 with malformed body (missing field, extra field due to extra='forbid')
- Email case-insensitivity: login with mixed case matches lowercase-seeded row
"""
from __future__ import annotations

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.passwords import hash_password
from app.persistence.models.admin_user import AdminUser
```

**Test pattern: 200 success with row insertion** (test_auth_login.py lines 43-62):
```python
@pytest.mark.asyncio
async def test_login_returns_200_with_valid_creds(
    client: AsyncClient, session: AsyncSession, admin_creds: tuple[str, str]
) -> None:
    """Valid email + password → 200 with access_token + expires_at."""
    email, password = admin_creds
    await _seed_admin(session, email, password)
    resp = await client.post(
        "/api/admin/auth/login", json={"email": email, "password": password}
    )
    assert resp.status_code == 200, f"unexpected: {resp.status_code} body={resp.text}"
    body = resp.json()
    assert "access_token" in body
    assert "expires_at" in body
    assert isinstance(body["access_token"], str)
    assert isinstance(body["expires_at"], int)
    assert body["access_token"]
    assert "password_hash" not in body
```

**Test pattern: 422 on extra field** (test_auth_login.py lines 96-108):
```python
@pytest.mark.asyncio
async def test_login_returns_422_on_extra_field(client: AsyncClient) -> None:
    """Extra field beyond LoginRequest → 422 (extra='forbid' Plan 06 contract)."""
    resp = await client.post(
        "/api/admin/auth/login",
        json={
            "email": "x@y.z",
            "password": "p",
            "remember_me": True,
        },
    )
    assert resp.status_code == 422
```

**Phase 4 deviations:**
- Posts to **`/api/chatkit/session`**, not `/api/admin/auth/login`.
- Body is **`{"user_name": "Alice"}`**, not `{"email": ..., "password": ...}`.
- Response shape: **`{conversation_id: str}`** ONLY — assert NO `client_secret` field per D-19. Assert no `password_hash` etc. (defense — unrelated fields shouldn't leak).
- **Set-Cookie assertion** via `resp.cookies` (httpx `AsyncClient` exposes the response cookie jar). Assert `agentkit_user_session` is set, value is non-empty, attributes via header parsing if needed (`HttpOnly`, `SameSite=Lax`, `Path=/api/chatkit`, optional `Secure` only when `ENVIRONMENT=production` — test only the default-dev case).
- **Conversation row insert assertion** via `await session.execute(select(Conversation).where(Conversation.user_name == "Alice"))` → assert `scalar_one_or_none() is not None`.
- **422 cases:** missing `user_name` field, extra field beyond `SessionCreateRequest`, empty/whitespace `user_name` (the strip-whitespace + min_length=1 rule per D-02), oversize `user_name` (>255 chars). Pydantic v2 `StringConstraints` returns 422 for all 4.
- **Per the `<post_research_reconciliation>` D-19 LOCKED:** NO call to `openai.beta.chatkit.sessions.create()` happens during a session POST — the planner can add an optional `test_chatkit_session_no_openai_call` test that asserts no openai HTTP call fires (using `respx` or fixture-injected client). Skip if expensive; the absence of a `client_secret` field in the response is itself sufficient evidence.
- **No mocking of `openai.chatkit.sessions`** — Option A locked, no such call exists. RESEARCH §11.1 explicitly says these mocks "disappear from the Phase 4 test surface."

**Acceptance hints**:
- `await client.post("/api/chatkit/session", json={"user_name": "Alice"})`
- `assert "agentkit_user_session" in resp.cookies`
- `assert "conversation_id" in resp.json()`
- `assert "client_secret" not in resp.json()` (Option A regression guard)
- `await session.execute(select(Conversation).where(Conversation.user_name == "Alice"))` (row insert verification)
- 422 cases: `{}`, `{"user_name": ""}`, `{"user_name": "  "}` (whitespace-only after strip), `{"user_name": "x" * 256}`, `{"user_name": "Alice", "extra": "field"}`

---

### `services/backend/tests/test_user_session_cookie.py` (CHAT-04 — sliding-TTL cookie reissue)

**Closest analog (HTTP-shape only):** `services/backend/tests/test_auth_login.py` lines 43-127 — but Phase 4 needs to test the dep itself (decode helper) AND the dep-via-router (cookie reissue), so the file structure has 2 distinct sections.

**Phase 4 design notes:**
- **5 test cases per CONTEXT.md D-13 (lines 217-220):**
  1. `test_get_user_session_returns_user_session_on_valid_cookie` — direct call to `decode_user_session(token)` with a valid token; assert returns `UserSession` with correct fields.
  2. `test_get_user_session_raises_401_on_expired_cookie` — encode token with `exp = now - 60`; assert `decode_user_session` raises `jwt.ExpiredSignatureError` (subclass of `jwt.InvalidTokenError` — caught by the dep's `except (jwt.InvalidTokenError, ValueError)`).
  3. `test_get_user_session_raises_401_on_missing_cookie` — POST `/api/chatkit` with no prior session call; assert 401 (the protected router fires the dep, which sees `request.cookies.get("agentkit_user_session") is None`).
  4. `test_get_user_session_raises_401_on_tampered_signature` — encode token with the right secret, then mutate one byte in the signature; assert 401.
  5. `test_sliding_refresh_emits_new_set_cookie` — POST `/api/chatkit/session` to seed cookie; record `Set-Cookie` value; POST `/api/chatkit` (with the cookie auto-forwarded by httpx); assert response contains a new `Set-Cookie` for `agentkit_user_session` with a *later* `exp` timestamp than the first one.
- **Helper to construct expired tokens** — `jwt.encode({"sub": str(uuid.uuid4()), "user_name": "X", "iat": <past>, "exp": <past>}, settings.user_session_secret.get_secret_value(), algorithm="HS256")`.
- **Helper to construct valid tokens for direct decode tests** — same but with `exp = now + 3600`.
- **No DB seeding** — Phase 4 user-session is stateless (no DB lookup in the dep). Just JWT crypto.

**Acceptance hints**:
- `decode_user_session(token)` call with valid token, expired token, tampered token
- `await client.post("/api/chatkit", ...)` with no prior session → 401
- `assert resp.status_code == 401`
- `assert "agentkit_user_session" in resp.cookies` AFTER a protected request (sliding reissue)
- `int(first_set_cookie_exp) < int(second_set_cookie_exp)` (sliding TTL evidence)
- `jwt.encode({...exp: past...}, settings.user_session_secret.get_secret_value(), algorithm="HS256")`

---

### `services/backend/tests/test_attachment_validation.py` (CHAT-05 — 4 reject paths + 1 accept path)

**Closest analog (HTTP shape only):** `services/backend/tests/test_auth_login.py` lines 43-127 (request-response basics). The fixture-byte loading pattern is **new** in this phase.

**Phase 4 design notes:**
- **Fixture file layout:** `services/backend/tests/fixtures/attachments/` containing:
  - `valid.png` — real PNG bytes (any tiny valid PNG; ~70 bytes)
  - `valid.jpg` — real JPEG bytes (~250 bytes)
  - `valid.webp` — real WEBP bytes
  - `valid.pdf` — real PDF bytes (~1KB)
  - `oversize.bin` — 26_214_401 bytes (25MB + 1) of zeros — generated at fixture-load time, NOT committed
  - `fake.exe` — bytes that filetype.guess() returns `Type(extension="exe", mime="application/x-msdownload")` for, OR returns `None` (allowlist miss either way)
- **Load fixture pattern:**
  ```python
  from pathlib import Path
  FIXTURES = Path(__file__).parent / "fixtures" / "attachments"
  png_bytes = (FIXTURES / "valid.png").read_bytes()
  ```
- **4 reject path tests + 1 accept path test:**
  1. `test_oversize_rejected_413` — POST 25MB+1 bytes; assert 413; assert no row in `chatkit_attachments`.
  2. `test_allowlist_miss_rejected_415` — POST `.exe` bytes claiming `image/png`; assert 415; assert error message references "allowlist" or "Unrecognized".
  3. `test_mime_mismatch_rejected_415` — POST PNG bytes claiming `image/jpeg`; assert 415; assert error message references "claimed" / "sniffed".
  4. `test_valid_png_accepted` — POST valid PNG bytes claiming `image/png`; assert 200; assert row inserted into `chatkit_attachments` with `sniffed_mime="image/png"`, `claimed_mime="image/png"`, `size_bytes=len(data)`, `filename` matches.
  5. `test_unknown_format_returns_none_rejected_415` — POST garbage bytes (e.g. `b"NOT_A_FILE"`); filetype.guess returns `None`; assert 415.
- **Cookie required** — every test seeds a session via `POST /api/chatkit/session` first to get the cookie, then posts the upload. Without the cookie, the upload endpoint returns 401 (router-level dep) before validation fires.
- **Two-phase upload may need a `create_attachment` call first** to register the pending Attachment so `write_file` can `_load_pending_attachment` it (RESEARCH §7.4). Planner picks (a) or (b) from RESEARCH §7.4 — recommendation is (b), in-memory pending dict.

**Acceptance hints**:
- `(FIXTURES / "valid.png").read_bytes()` (fixture load)
- `assert resp.status_code == 413` (oversize)
- `assert resp.status_code == 415` (3 separate cases)
- `await session.execute(select(ChatKitAttachment).where(...))` (row insert verification)
- `assert row.sniffed_mime == "image/png"`
- `assert row.claimed_mime != row.sniffed_mime` (mismatch case — but ONLY if your test stores the row before rejection — most planners reject WITHOUT writing the row, so this assertion changes to "no row written")
- No `import magic` (python-magic locked OUT)

---

### `services/backend/tests/test_chatkit_endpoint_smoke.py` (CHAT-01 + CHAT-02 + SC5)

**Closest analog:** `services/backend/tests/test_health.py` lines 26-35 (smoke test against backend HTTP API + `request.app.state.sessionmaker` + `text("SELECT ...")` row-count pattern).

**Smoke test pattern** (test_health.py lines 26-35):
```python
@pytest.mark.asyncio
async def test_ready_returns_ok_with_live_postgres(client: AsyncClient) -> None:
    """Phase 3 D-19: /ready performs SELECT 1 against the Postgres pool."""
    resp = await client.get("/ready")
    assert resp.status_code == 200, f"unexpected /ready status: {resp.status_code} body={resp.text}"
    assert resp.json() == {"ok": True}
```

**Row-count assertion pattern** (RESEARCH §6.4 sketch + Phase 3 conftest TRUNCATE pattern means DB is empty pre-test):
```python
# RESEARCH §6.4
pre_threads = (await session.execute(text("SELECT COUNT(*) FROM chatkit_threads"))).scalar()
pre_items = (await session.execute(text("SELECT COUNT(*) FROM chatkit_items"))).scalar()
assert pre_threads == 0  # truncated by fixture
assert pre_items == 0
# ... fire request ...
post_threads = (await session.execute(text("SELECT COUNT(*) FROM chatkit_threads"))).scalar()
post_items = (await session.execute(text("SELECT COUNT(*) FROM chatkit_items"))).scalar()
assert post_threads == 1  # save_thread was called once
assert post_items >= 2  # 1 user msg + 1 assistant msg
```

**Phase 4 design notes (RESEARCH §6.4 + §11.2):**
- **2 tests minimum:**
  1. `test_post_chatkit_returns_streaming_response` — CHAT-01. Seed session via POST `/api/chatkit/session`. POST `/api/chatkit` with a ChatKit user-message payload. Assert `resp.status_code == 200` and `resp.headers["content-type"].startswith("text/event-stream")`.
  2. `test_post_chatkit_persists_thread_and_item_exactly_once` — CHAT-02 + SC5. Seed session, pre-count rows, monkeypatch `agents.Runner.run_streamed` to a fake that yields one assistant message, fire POST `/api/chatkit`, post-count rows. Assert `post_threads == 1`, `post_items >= 2` (1 user message + 1 assistant message minimum).
- **Monkeypatch level:** `agents.Runner.run_streamed` per RESEARCH §11.2. Avoid patching `chatkit.agents.stream_agent_response` because that bypasses Store wiring (defeats SC5 verification).
- **Fake `RunStreamingResult`** — minimal shape with `last_response_id = None` and async-iterable `stream_events()`. Planner researches exact event types from `openai-agents==0.15.1`.
- **Cookie auto-forwarding** — httpx `AsyncClient` carries cookies between requests within the same client session (RESEARCH §11.3 verified). The cookie set by the session POST automatically goes with the chatkit POST.

**Acceptance hints**:
- `await client.post("/api/chatkit/session", json={"user_name": "Alice"})` (cookie seed)
- `await client.post("/api/chatkit", content=<chatkit_payload>)` (chat fire)
- `assert resp.headers["content-type"].startswith("text/event-stream")`
- `monkeypatch.setattr("agents.Runner.run_streamed", _fake_run_streamed)`
- `(await session.execute(text("SELECT COUNT(*) FROM chatkit_threads"))).scalar()` (row counts)
- `assert post_threads == 1` AND `assert post_items >= 2`

---

### `services/backend/tests/test_settings_chatkit.py` (CHAT-06 — extends test_settings.py)

**Closest analog:** `services/backend/tests/test_settings.py` lines 1-122 (the entire file; Phase 4 LITERALLY EXTENDS this file's pattern with 2 new prod-gate cases).

**`_BASE_KWARGS` fixture pattern** (test_settings.py lines 39-47):
```python
_BASE_KWARGS: dict[str, Any] = {
    "backend_database_url": "postgresql+asyncpg://u:p@host:5432/db",
    "jwt_secret": "dev-secret-change-me",
    "jwt_ttl_seconds": "43200",
    "admin_email": "admin@example.com",
    "admin_password": "admin-change-me",
    "openai_api_key": "sk-REPLACE-ME",
    # environment not set here — each test passes its own.
}
```

**`_build_settings` helper** (test_settings.py lines 50-63):
```python
def _build_settings(**overrides: Any) -> Settings:
    """Construct Settings() with .env disabled and the provided kwargs.

    The `_env_file=None` kwarg is pydantic-settings v2's canonical mechanism
    for disabling the env file at instantiation time.
    """
    return Settings(_env_file=None, **{**_BASE_KWARGS, **overrides})  # type: ignore[call-arg]
```

**Prod-gate test pattern (one per gated key)** (test_settings.py lines 66-69):
```python
def test_production_with_dev_jwt_secret_raises() -> None:
    with pytest.raises(ValidationError, match="JWT_SECRET"):
        _build_settings(environment="production")
```

**Phase 4 deviations / extensions:**
- **EXTENDS** existing `_BASE_KWARGS` with the 2 new required-and-gated fields:
  ```python
  _BASE_KWARGS: dict[str, Any] = {
      # ... existing 6 entries ...
      "chatkit_domain_key": "domain_pk_local_dev",        # Phase 4 D-12
      "user_session_secret": "user-session-secret-change-me",  # Phase 4 D-12
  }
  ```
- **Adds 2 new tests** mirroring the 3 existing prod-gate tests:
  1. `test_production_with_dev_chatkit_domain_key_raises` — set everything else to real values, leave `chatkit_domain_key` at `"domain_pk_local_dev"`. Assert `ValidationError` matches `"CHATKIT_DOMAIN_KEY"`.
  2. `test_production_with_dev_user_session_secret_raises` — set everything else to real values, leave `user_session_secret` at `"user-session-secret-change-me"`. Assert `ValidationError` matches `"USER_SESSION_SECRET"`.
- **Updates `test_production_with_all_rotated_succeeds`** to also rotate the 2 new keys.
- **Updates the dev/demo skip tests** — no change needed (defaults still OK; gate skipped when `environment != "production"`).
- **9 cases total after extension:** 5 prod-gate cases (was 3, +2 for ChatKit) + 1 prod-success case + 2 dev/demo skip + 1 substring-no-trip = 9.
- **The `@model_validator(mode='after')` code in `app/settings.py` is UNCHANGED.** It iterates over `_DEV_DEFAULTS.items()` so adding entries to the dict suffices. Phase 3 D-04..D-07 explicitly designed this for forward-compat; Phase 4 is the first phase to consume the design.

**Acceptance hints**:
- `with pytest.raises(ValidationError, match="CHATKIT_DOMAIN_KEY"):`
- `with pytest.raises(ValidationError, match="USER_SESSION_SECRET"):`
- `_BASE_KWARGS` contains the 2 new keys
- `_build_settings(environment="production", chatkit_domain_key="real-prod-domain-key", user_session_secret="real-prod-user-secret-32-bytes")` succeeds
- existing 7 tests still pass after the kwarg extension (the new keys must accept dev defaults under `environment="development"` — they're SecretStr, must satisfy required-field check)

---

### `services/backend/app/main.py` (EDIT — +CORSMiddleware, +chatkit router include, +lifespan augment)

**Closest analog:** `services/backend/app/main.py` itself — Phase 4 is a self-extension. Existing structure shown in full above.

**Existing router include pattern** (main.py lines 165-167):
```python
# /api/admin/* (Plan 06). The admin_router applies router-level
# Depends(get_current_admin) to everything except /auth/login.
app.include_router(admin_router, prefix="/api")
```

**Existing lifespan pattern** (main.py lines 71-110):
```python
@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # ---- Startup ----
    configure_structlog(settings)

    engine: AsyncEngine = create_async_engine(
        str(settings.backend_database_url),
        echo=False, pool_pre_ping=True, pool_size=10, max_overflow=5,
    )
    app.state.engine = engine
    app.state.sessionmaker = async_sessionmaker(engine, expire_on_commit=False)

    db_pool_task = asyncio.create_task(_db_pool_tick(engine))

    try:
        yield
    finally:
        db_pool_task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await db_pool_task

        try:
            await engine.dispose()
        except Exception:
            logger.warning("engine.dispose failed during shutdown", exc_info=True)
```

**Phase 4 deviations (3 additive edits):**
- **Add CORSMiddleware** AFTER the `register_metrics(app)` call and BEFORE the correlation-ID middleware (the order matters — CORS must be outermost so it sets headers on all responses including 401s):
  ```python
  from fastapi.middleware.cors import CORSMiddleware

  app.add_middleware(
      CORSMiddleware,
      allow_origins=settings.frontend_origins,
      allow_credentials=True,                    # MANDATORY for cookie cross-origin (D-01..D-04)
      allow_methods=["GET", "POST", "PUT", "OPTIONS"],
      allow_headers=["*"],
      expose_headers=[],
  )
  ```
- **Augment lifespan startup** AFTER `app.state.sessionmaker = ...` to construct the ChatKit server:
  ```python
  from app.chatkit.server import AgentKitServer
  app.state.chatkit_server = AgentKitServer()
  ```
  No shutdown action needed — the ChatKit server holds no resources of its own (Store + AttachmentStore are stateless per RESEARCH §4.2).
- **Add 2 router includes** AFTER `app.include_router(admin_router, prefix="/api")` (line 167):
  ```python
  from app.api.chatkit import chatkit_session_router, chatkit_protected_router
  app.include_router(chatkit_session_router, prefix="/api")     # POST /api/chatkit/session (no cookie dep)
  app.include_router(chatkit_protected_router, prefix="/api")   # POST /api/chatkit + attachments (cookie dep)
  ```
- **No change to `register_metrics(app)`** — Plan 07 collectors don't change.
- **No change to correlation-ID middleware** — Phase 3 D-11 contextvar slot for `conversation_id` was pre-staged; Phase 4 sets the contextvar inside the handler (or via the user-session dep), but the middleware factory itself is unchanged.

**Acceptance hints**:
- `from fastapi.middleware.cors import CORSMiddleware`
- `app.add_middleware(CORSMiddleware,` AND `allow_credentials=True,` (in same call)
- `app.state.chatkit_server = AgentKitServer()` inside the lifespan startup block
- `app.include_router(chatkit_session_router, prefix="/api")`
- `app.include_router(chatkit_protected_router, prefix="/api")`
- `register_metrics(app)` still present, unchanged

---

### `services/backend/app/settings.py` (EDIT — +5 fields, +2 `_DEV_DEFAULTS` entries, docstring update)

**Closest analog:** `services/backend/app/settings.py` itself — full file shown above. Phase 4 extends in 3 places:

**`_DEV_DEFAULTS` extension** (settings.py lines 35-39 → grow to 5 entries):
```python
_DEV_DEFAULTS: dict[str, str] = {
    "jwt_secret": "dev-secret-change-me",
    "admin_password": "admin-change-me",
    "openai_api_key": "sk-REPLACE-ME",
    "chatkit_domain_key": "domain_pk_local_dev",        # Phase 4 — CHAT-06
    "user_session_secret": "user-session-secret-change-me",  # Phase 4 — D-03
}
```

**Settings class fields extension** (after settings.py line 67 `log_format`):
```python
# ---- ChatKit (Phase 4 — D-12, D-15) ----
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

**Module docstring update** (settings.py lines 16-17 — replace "Phase 4 will add the ChatKit domain key entry" with the locked-in phrasing):
```python
"""...
Phase 4 added two entries to _DEV_DEFAULTS: `chatkit_domain_key` (CHAT-06) and
`user_session_secret` (D-03 per CONTEXT.md 04). Phase 8 keeps GRAFANA_ADMIN_PASSWORD
out of this dict — Grafana provisioning owns that gate.
..."""
```

**Phase 4 design notes:**
- **`@model_validator(mode='after')` is UNCHANGED.** Phase 3 D-04..D-07 designed it as a `for field_name, dev_default in _DEV_DEFAULTS.items():` loop — adding entries is sufficient.
- **`field_validator` import** — add `from pydantic import field_validator` to the existing `from pydantic import ...` line if not already imported (currently line 30 imports `EmailStr, PostgresDsn, RedisDsn, SecretStr, model_validator`; Phase 4 adds `field_validator`).
- **`frontend_origins` CSV parse:** `field_validator("frontend_origins", mode="before")` runs BEFORE pydantic's type coercion, so the env var arrives as a string and gets split on commas. Defaults to `["http://localhost:5173"]` if unset (the list-default skips the validator's string branch).
- **Pre-existing required field semantics** — pydantic-settings raises on missing required `SecretStr` fields at module import time; this is the same fail-loud pattern Phase 3 uses for `jwt_secret`, `openai_api_key`, etc.

**Acceptance hints**:
- `_DEV_DEFAULTS` has exactly 5 entries (was 3)
- `chatkit_domain_key: SecretStr` (no default — required field)
- `user_session_secret: SecretStr` (no default — required field)
- `user_session_ttl_seconds: int = 3600`
- `frontend_origins: list[str] = ["http://localhost:5173"]`
- `@field_validator("frontend_origins", mode="before")`
- The `@model_validator(mode="after")` body lines (currently lines 70-94) are byte-for-byte unchanged
- Module docstring no longer says "Phase 4 will add"

---

### `services/backend/app/persistence/models/__init__.py` (EDIT — +1 re-export)

**Closest analog:** the file itself. Phase 4 adds `chatkit_attachment` to both the import block and `__all__`:

**Existing pattern** (models/__init__.py lines 9-29):
```python
from app.persistence.models import (  # noqa: F401
    admin_user,
    agent_config,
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
    "chatkit_item",
    "chatkit_thread",
    "conversation",
    "tool_call",
    "turn",
]
```

**Phase 4 deviation:** insert `chatkit_attachment` alphabetically (between `agent_config` and `chatkit_item`) in BOTH the import tuple AND `__all__`. Also update **`services/backend/alembic/env.py`** the same way (Phase 3 D-15 pattern — env.py also imports the model modules; lines 29-37):

```python
# alembic/env.py current
from app.persistence.models import (  # noqa: E402,F401
    admin_user,
    agent_config,
    chatkit_item,
    chatkit_thread,
    conversation,
    tool_call,
    turn,
)
```

The Phase 4 edit adds `chatkit_attachment,` here too. **CRITICAL** — without this, Alembic autogenerate produces an empty migration. The env.py `assert len(target_metadata.tables) > 0` won't catch this case (tables exist; just not the new one).

**Acceptance hints**:
- `chatkit_attachment` appears in `services/backend/app/persistence/models/__init__.py` (both import + `__all__`)
- `chatkit_attachment` appears in `services/backend/alembic/env.py` import block (line ~29-37 region)
- Both files agree on the import order (alphabetical)

---

### `services/backend/pyproject.toml` (EDIT — +4 runtime deps)

**Closest analog:** the file itself (lines 6-20 existing dependencies block).

**Existing pattern** (pyproject.toml lines 6-20):
```toml
dependencies = [
  "fastapi>=0.136,<0.137",
  "uvicorn[standard]>=0.46,<0.47",
  "sqlalchemy[asyncio]>=2.0.49,<2.1",
  "asyncpg>=0.31,<0.32",
  "alembic>=1.18,<2",
  "pydantic-settings>=2.10",
  "argon2-cffi>=23",
  "pyjwt>=2.10",
  "structlog>=25",
  "prometheus-client>=0.21",
  "prometheus-fastapi-instrumentator>=7",
  "email-validator>=2.0,<3",
]
```

**Phase 4 deviation:** add 4-5 entries (RESEARCH §17 + CONTEXT.md D-14):
```toml
  # Phase 4 (CHAT-* / ChatKit Integration)
  "openai-chatkit>=1.6,<2",          # ChatKitServer + Store + AttachmentStore + chatkit.agents
  "openai-agents>=0.15,<1",          # Agent + Runner.run_streamed (echo stub Phase 4; full triage Phase 5)
  "openai>=2.33",                    # transitive dep; floor pinned for GPT-5 model literals
  "filetype>=1.2,<2",                # pure-Python MIME sniff (NO libmagic system dep)
  "python-multipart>=0.0.20",        # multipart/form-data for attachment upload (verify presence)
```

**Phase 4 design notes:**
- **No new system deps** — `filetype` is pure Python; libmagic NOT needed (D-07).
- **Pitfall F lockstep** — `.pre-commit-config.yaml` Ruff version stays in sync (Phase 4 doesn't bump Ruff).
- **`uv sync --frozen` regenerates `uv.lock`** — the planner runs `make` targets per Phase 1 D-08 to refresh the lock file inside the container.
- **No dev deps additions** — pytest + httpx + pytest-asyncio already in place from Phase 3.
- **`python-multipart>=0.0.20`** — verify whether it's already transitive via `fastapi[standard]`. If `pip show python-multipart` already lists it as resolved, the explicit pin is harmless but defensible (RESEARCH §2 recommends explicit). Planner verifies.

**Acceptance hints**:
- `openai-chatkit>=1.6,<2` (NOT `openai-chatkit>=1.6.0` — locked SemVer caret bound)
- `openai-agents>=0.15,<1` (NOT `>=0.15.1` — accept patch bumps within 0.x)
- `filetype>=1.2,<2`
- `openai>=2.33` (no upper bound — GPT-5 floor)
- No `python-magic` line (locked OUT)

---

### `docker-compose.yml` (EDIT — +backend named volume mount)

**Closest analog:** the file itself (lines 18-36 postgres pg_data block + lines 100-101 top-level volumes block).

**Existing pattern — postgres named volume** (docker-compose.yml lines 18-36 + 100-101):
```yaml
services:
  postgres:
    image: postgres:17-alpine
    ...
    volumes:
      - pg_data:/var/lib/postgresql/data
      - ./infra/postgres/init.sql:/docker-entrypoint-initdb.d/init.sql:ro
    ...

  backend:
    build:
      context: ./services/backend
      dockerfile: Dockerfile
    env_file: .env
    depends_on:
      postgres: { condition: service_healthy }
      redis: { condition: service_started }
    ports:
      - "8000:8000"
    networks:
      - app
      - data

# ... at file bottom:
volumes:
  pg_data:
```

**Phase 4 deviations:**
- Add a `volumes:` block to the `backend:` service spec:
  ```yaml
  backend:
    ...
    volumes:
      - backend_attachments:/app/runtime_attachments
  ```
- Append `backend_attachments:` to the top-level `volumes:` block:
  ```yaml
  volumes:
    pg_data:
    backend_attachments:
  ```
- **No bind-mount changes** — the dev override file (`docker-compose.override.yml`) handles bind mounts separately.
- **Note re: CRM precedent:** Phase 2 D-13 CRM `runtime_images` is currently NOT a top-level named volume in `docker-compose.yml` — the dir is created by `services/crm/Dockerfile` (line 61: `RUN mkdir -p /app/runtime_images && chown app:app /app/runtime_images`) and seeded from baked-in `seed/images/`. Phase 4's design DEPARTS from this — Phase 4 ADDS a true top-level named volume because attachments are user-uploaded (not baked-in fixtures), so Docker volume persistence is the correct model. The "mirrors Phase 2 D-13" framing in CONTEXT.md is about the *runtime-volume-served-by-FastAPI* pattern, NOT about the literal compose-file shape (which Phase 4 elaborates beyond Phase 2).

**Acceptance hints**:
- `backend_attachments:/app/runtime_attachments` appears under `services.backend.volumes`
- `backend_attachments:` appears under top-level `volumes:`
- Top-level `volumes:` block has both `pg_data:` and `backend_attachments:`

---

### `docker-compose.override.yml` (EDIT — +same volume on dev overlay)

**Closest analog:** the file itself (existing volumes blocks lines 7-12).

**Existing dev overlay volumes pattern** (override.yml lines 6-12):
```yaml
services:
  backend:
    volumes:
      - ./services/backend/app:/app/app
      - ./services/backend/tests:/app/tests
      - ./services/backend/pyproject.toml:/app/pyproject.toml
      - ./services/backend/uv.lock:/app/uv.lock
```

**Phase 4 deviation:** add the named-volume mount to the existing `backend.volumes:` list:
```yaml
services:
  backend:
    volumes:
      - ./services/backend/app:/app/app
      - ./services/backend/tests:/app/tests
      - ./services/backend/pyproject.toml:/app/pyproject.toml
      - ./services/backend/uv.lock:/app/uv.lock
      - backend_attachments:/app/runtime_attachments  # Phase 4 — named volume, persists between dev runs
```

- **Top-level `volumes:` block in override.yml** — currently has `user_frontend_node_modules` and `admin_frontend_node_modules`. The named volume `backend_attachments` is declared in the *base* `docker-compose.yml`'s top-level `volumes:` block; the override file does NOT need to redeclare it (Compose merges the declarations). Verify by running `docker compose config` and inspecting the merged output.
- **No bind-mount alternative** — Phase 4 explicitly chose Docker volume (D-05), NOT a bind mount to the host. Volumes survive `make clean` only via `docker compose down -v` (Phase 1 D-05).

**Acceptance hints**:
- `- backend_attachments:/app/runtime_attachments` in `services.backend.volumes` of override.yml
- The override.yml does NOT need to add `backend_attachments:` to its own top-level `volumes:` (it's declared in the base).

---

### `.env.example` (EDIT — +5 vars under `[Phase 4]` group tag)

**Closest analog:** the file itself — Phase 1 D-04 calcified `[Phase N]` group-tag pattern (e.g. existing lines 49-54 already have a `[Phase 4]` block):

**Existing partial Phase 4 block** (.env.example lines 48-54):
```bash
# ----------------------------------------------------------------------------
# [Phase 4] ChatKit — domain key + OpenAI auth (CHAT-06).
# Forward-declared in Phase 1. Backend startup MUST refuse to boot in production
# with these dev defaults.
# ----------------------------------------------------------------------------
OPENAI_API_KEY=sk-REPLACE-ME              # required by openai-chatkit + openai-agents
CHATKIT_DOMAIN_KEY=domain_pk_local_dev    # OpenAI ChatKit domain key (rotated per FORK_CHECKLIST §2)
```

**Phase 4 deviation:** EXTEND the existing `[Phase 4]` block (or add a sibling block — planner picks one structure) with 3 required + 2 optional new vars per RESEARCH §9.3:
```bash
# ----------------------------------------------------------------------------
# [Phase 4] ChatKit — user-session cookie + CORS + attachments
# ----------------------------------------------------------------------------
USER_SESSION_SECRET=user-session-secret-change-me  # min 32 random bytes in prod (FORK_CHECKLIST §2)
USER_SESSION_TTL_SECONDS=3600                       # 1h sliding TTL (D-04)
FRONTEND_ORIGINS=http://localhost:5173              # CSV; Phase 7 user-FE; demo profile updates
MAX_ATTACHMENT_BYTES=26214400                       # 25MB cap (D-08); per-fork tunable
ECHO_STUB_MODEL=gpt-5.4-mini                        # Phase 4 stub agent; Phase 5 replaces with DB-backed
```

- **`CHATKIT_DOMAIN_KEY` and `OPENAI_API_KEY` already exist in .env.example** — no edit needed.
- **Comments are inline `#`** matching Phase 3 (.env.example lines 41-44 pattern).
- **Group-tag is `[Phase 4]`** verbatim (Phase 1 D-04 calcified).

**Acceptance hints**:
- All 5 new env vars appear under a `[Phase 4]` group tag
- `USER_SESSION_SECRET=user-session-secret-change-me` (must EXACTLY match `_DEV_DEFAULTS["user_session_secret"]`)
- `CHATKIT_DOMAIN_KEY=domain_pk_local_dev` already present (must EXACTLY match `_DEV_DEFAULTS["chatkit_domain_key"]`)
- `FRONTEND_ORIGINS=http://localhost:5173` (single origin — CSV with one element)

---

### `.planning/REQUIREMENTS.md` (EDIT — CHAT-03 + CHAT-04 wording reconciliation per D-19)

**No code analog — doc edit only.** Pattern source: `<post_research_reconciliation>` D-19 LOCKED text in CONTEXT.md (lines 552-560).

**Phase 4 design notes:**
- 2 line edits to REQUIREMENTS.md, both in the same plan-write commit:
  - **CHAT-03** updated to: *"Backend exposes POST /api/chatkit/session that establishes an authenticated chat session bound to the user's name captured from the FE — issues an HttpOnly signed-JWT user-session cookie scoped to Path=/api/chatkit and returns {conversation_id}. Per Pitfall #11, the cookie is the credential; self-hosted ChatKit needs no client_secret."*
  - **CHAT-04** updated to: *"Backend implements sliding-TTL user-session cookie reissue on every successful /api/chatkit* request (FastAPI dep get_user_session mounted router-level). Idle ≥ 1h → cookie expired → 401 → FE re-prompts the name screen. Replaces the OpenAI-hosted getClientSecret refresh pattern (which doesn't apply to self-hosted ChatKit)."*
- ROADMAP.md SC2 stays as written (its phrasing is already abstract enough).

**Acceptance hints**:
- `grep -c "client_secret" .planning/REQUIREMENTS.md` returns 0 in the CHAT-03/CHAT-04 lines (the words might still appear elsewhere — limit grep to the CHAT-* section)
- `grep "self-hosted ChatKit needs no client_secret" .planning/REQUIREMENTS.md` returns 1 hit
- `grep "sliding-TTL user-session cookie" .planning/REQUIREMENTS.md` returns 1 hit

---

### `.planning/research/ARCHITECTURE.md` (EDIT — §3.8 amendment per RESEARCH §13)

**No code analog — doc edit only.** Pattern source: RESEARCH.md §13 phrasing (lines 1199-1207).

**Phase 4 design notes:**
- Append a one-paragraph diff to §3.8 in the same plan-write commit:
  > §3.8 Authentication Strategy (Phase 4 amendment) — Earlier drafts framed /api/chatkit* as "public; ChatKit's own session token authenticates." Phase 4 resolved this in favor of Pitfall #11's stricter posture: a server-issued, HttpOnly, sliding-TTL signed JWT cookie (`agentkit_user_session`, scoped to Path=/api/chatkit) authenticates every chat request. The pre-chat name screen submits {user_name} to POST /api/chatkit/session, which (a) inserts a Conversation row, (b) issues Set-Cookie, and (c) returns {conversation_id} (self-hosted ChatKit; no client_secret). All subsequent /api/chatkit* requests are gated by router-level Depends(get_user_session). Idle ≥1h → cookie expired → 401 → FE re-prompts the name screen. Commercial forks swap the cookie issuance + verification module without touching the chat path.
- **No deletions** — purely additive.

**Acceptance hints**:
- `grep "Phase 4 amendment" .planning/research/ARCHITECTURE.md` returns 1 hit in §3.8 region
- `grep "self-hosted ChatKit; no client_secret" .planning/research/ARCHITECTURE.md` returns 1 hit

---

## Shared Patterns

### Authentication / Session Cookie Defense-in-Depth

**Source:** `services/backend/app/auth/jwt.py` lines 48-58 + `services/backend/app/auth/dependencies.py` lines 30-49

**Apply to:** `app/auth/user_session.py::decode_user_session` + `app/auth/user_session.py::get_user_session`

```python
# In decode helper:
raw = jwt.decode(
    token,
    settings.<secret>.get_secret_value(),
    algorithms=["HS256"],                                   # list-form blocks alg=none / RS256 confusion
    options={"require": ["sub", "user_name", "iat", "exp"]}, # 4-claim required-claim enforcement
)

# In FastAPI dep:
try:
    payload = decode_user_session(token)
    conversation_id = uuid.UUID(payload.sub)  # raises ValueError on malformed sub
except (jwt.InvalidTokenError, ValueError):    # gap closure 03-11 defensive catch
    raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED) from None
```

**Why this matters:** Phase 3 03-11 gap closure documented that PyJWT 2.x raises `ValueError` on certain malformed tokens (NOT just `jwt.InvalidTokenError`). The defensive catch must include both. Phase 4 user-session dep MUST mirror this verbatim.

---

### `_DEV_DEFAULTS` Lockstep + Production Gate

**Source:** `services/backend/app/settings.py` lines 35-39 (dict) + lines 70-94 (validator)

**Apply to:** Phase 4 settings.py edit. The validator code is UNCHANGED — only the dict and Settings fields grow.

```python
# The dict grows by 2 entries; the validator is byte-for-byte unchanged:
_DEV_DEFAULTS: dict[str, str] = {
    "jwt_secret": "dev-secret-change-me",
    "admin_password": "admin-change-me",
    "openai_api_key": "sk-REPLACE-ME",
    "chatkit_domain_key": "domain_pk_local_dev",        # Phase 4
    "user_session_secret": "user-session-secret-change-me",  # Phase 4
}

# Validator (UNCHANGED — iterates over .items() — adding entries is sufficient):
@model_validator(mode="after")
def _refuse_dev_defaults_in_production(self) -> Settings:
    if self.environment != "production":
        return self
    violations: list[str] = []
    for field_name, dev_default in _DEV_DEFAULTS.items():
        attr = getattr(self, field_name)
        value = attr.get_secret_value()  # all gated fields are SecretStr
        if value == dev_default:
            violations.append(field_name.upper())
    if violations:
        raise ValueError(
            f"Refusing to start: ENVIRONMENT=production with dev defaults still set "
            f"for: {', '.join(sorted(violations))}. "
            f"Rotate per FORK_CHECKLIST §2 (vim .env && make seed-admin)."
        )
    return self
```

---

### Two-Router Public + Protected Pattern

**Source:** `services/backend/app/api/admin/__init__.py` lines 22-31 + `services/backend/app/api/admin/auth.py` lines 24-30

**Apply to:** `app/api/chatkit.py` (Phase 4 mirrors the same shape; the `chatkit_session_router` issues the cookie, the `chatkit_protected_router` requires it).

```python
# Public — no dep
public_router = APIRouter(tags=["..."])

# Protected — router-level dep
protected_router = APIRouter(tags=["..."], dependencies=[Depends(<auth_dep>)])

# Mount both under the same prefix in main.py
app.include_router(public_router, prefix="/api")
app.include_router(protected_router, prefix="/api")
```

**Phase 4 specific:** Both routers carry `prefix="/chatkit"` themselves (NOT mounted under a parent `/chatkit` parent). `app.include_router(..., prefix="/api")` adds the `/api` prefix on top, yielding `/api/chatkit/*` paths.

---

### `org_id` Convention (ADR 0001)

**Source:** Every Phase 1-3 model file. Example: `services/backend/app/persistence/models/chatkit_thread.py` lines 24-26 + 35-37.

**Apply to:** `app/persistence/models/chatkit_attachment.py`

```python
org_id: Mapped[uuid.UUID] = mapped_column(
    nullable=False, default=SINGLE_TENANT_ORG_ID, index=True,
)
# ... at bottom of class:
__table_args__ = (
    Index("ix_<table>_org_id_id", "org_id", "id"),
)
```

`SINGLE_TENANT_ORG_ID` imported from `app.persistence.base` (lines 8 in __init__.py).

---

### Re-export Pattern for Alembic Autogenerate

**Source:** `services/backend/app/persistence/models/__init__.py` lines 9-29 + `services/backend/alembic/env.py` lines 28-37 (Phase 3 D-15 + Pitfall #9 mitigation #1).

**Apply to:** Phase 4 MUST re-export `chatkit_attachment` in BOTH files BEFORE running autogen. Without this, autogen produces an empty migration and the env.py `len(target_metadata.tables) > 0` assertion does NOT catch the missing-table case.

---

## No Analog Found

Files where the Phase 1-3 codebase has no close match. The planner uses RESEARCH §3-§7 as the canonical reference for these.

| File | Role | Data Flow | Reason |
|------|------|-----------|--------|
| `services/backend/app/chatkit/server.py` | ChatKitServer SDK subclass | streaming SSE handler | First SDK subclass in the project; reference is openai-chatkit-advanced-samples customer-support sample's `server.py` — see RESEARCH §6 for the canonical respond() shape and §3.1 for imports |
| `services/backend/app/chatkit/store.py` | Store ABC subclass | CRUD on JSONB tables via 13 abstract methods | First Store impl; the abstract-method contract lives in RESEARCH §4.1 (13 methods + 2 ID-gen). Phase 3 ships the target tables EMPTY (`chatkit_threads` + `chatkit_items`) so there's no prior write-path code to mirror |
| `services/backend/app/chatkit/attachments.py` | AttachmentStore ABC subclass with filetype.py + 4 reject paths | file I/O + validation pipeline | First filetype.py-using file; first AttachmentStore subclass; CRM `services/crm/app/main.py` lines 62-68 provides the *runtime-volume + StaticFiles mount* pattern but NOT the validate-and-write pipeline. Use RESEARCH §7 for the pipeline shape |
| `services/backend/tests/fixtures/attachments/` (NEW dir) | Byte fixtures | static binary data | First byte-fixture directory in tests/. Convention: small valid PNG/JPEG/WEBP/PDF + one fake-format file + one oversize file (generated at test time, NOT committed) |

---

## Metadata

**Analog search scope:**
- `services/backend/app/` (full tree — auth, api, chatkit pre-existing modules, persistence, settings, db, main)
- `services/backend/tests/` (conftest, test_health, test_auth_login, test_settings)
- `services/backend/alembic/` (env.py + initial migration)
- `services/backend/Dockerfile` + `services/backend/pyproject.toml`
- `services/crm/app/main.py` (Phase 2 runtime-volume + StaticFiles mount precedent)
- `services/crm/Dockerfile` (runtime-dir creation pattern)
- `docker-compose.yml` + `docker-compose.override.yml` (volume + service spec patterns)
- `.env.example` (group-tag pattern)
- `.planning/phases/03-backend-foundations-admin-auth/03-CONTEXT.md` (closest prior phase)

**Files scanned:** 22 files read; ~3000 lines of existing code inspected.

**Pattern extraction date:** 2026-05-03

**Reference-only (not analogs but cited):**
- RESEARCH.md §3 (Idiomatic ChatKit Mount), §4 (Store ABC contract), §6 (Echo Stub respond), §7 (Attachment Validation Pipeline), §8 (User-Session Cookie Posture), §9 (Settings extension), §10 (CORS), §11 (Test Mocking Strategy), §13 (ARCHITECTURE.md amendment).
- Customer-support sample `backend/app/main.py` + `backend/app/server.py` lines (verified via raw GitHub fetch in RESEARCH §3.1 + §6.1).

**Critical pre-flight checks for the planner before authoring tasks:**
1. **`_DEV_DEFAULTS` extension precedes Settings field additions** in the same task — adding fields without dict entries leaks dev secrets through the prod gate; adding dict entries without fields raises `AttributeError` at validator runtime.
2. **`app/persistence/models/__init__.py` re-export precedes Alembic autogen** — empty migrations produced silently otherwise.
3. **`alembic/env.py` import block needs `chatkit_attachment` too** — the env.py and `__init__.py` import blocks are independently maintained (Phase 3 ships them as duplicates by design — Pitfall #9 mitigation #1 must be belt-AND-suspenders).
4. **CORSMiddleware MUST be added before the correlation-ID middleware in `main.py`** — otherwise CORS headers don't fire on rejected preflight requests.
5. **Both `chatkit_session_router` and `chatkit_protected_router` carry `prefix="/chatkit"`** internally; main.py mounts both with `prefix="/api"`. Doubling the `chatkit` prefix yields `/api/chatkit/chatkit` — Phase 4 explicitly avoids this.
6. **No `client_secret` anywhere** — D-19 LOCKED supersedes original CONTEXT.md D-02 / D-11 wording. Self-hosted-only.
