# Phase 6: Admin REST + WebSocket Live Stream - Pattern Map

**Mapped:** 2026-05-04
**Files analyzed:** 16 NEW + 5 EDIT (+ 2 OPTIONAL: alembic migration, uv.lock regen)
**Analogs found:** 21 / 21 (every NEW file has a strong existing analog in this repo)

## File Classification

| New/Modified File | Role | Data Flow | Closest Analog | Match Quality |
|-------------------|------|-----------|----------------|---------------|
| `app/api/admin/conversations.py` | REST handler (router module) | request-response (CRUD-read) | `services/backend/app/api/admin/auth.py` | exact (Phase 3 admin handler) |
| `app/api/admin/agents.py` | REST handler (router module) | request-response (CRUD-read + PATCH) | `services/backend/app/api/admin/auth.py` | exact |
| `app/api/admin/stats.py` | REST handler (router module) | request-response (aggregation read) | `services/backend/app/api/admin/auth.py` | role-match (read-only aggregate) |
| `app/api/admin/ws.py` | WebSocket handler (router module) | streaming + event-driven | `services/backend/app/api/chatkit.py::chatkit_endpoint` (StreamingResponse) + `tests/test_conversation_bus.py` (bus pump) | partial (no existing WS endpoint in repo) |
| `app/auth/ws.py` | auth helper module | request-response (auth) | `services/backend/app/auth/dependencies.py::get_current_admin` | exact (defense-in-depth JWT decode pattern) |
| `app/persistence/repos/__init__.py` | package marker | n/a | `services/backend/app/persistence/models/__init__.py` | role-match (package marker pattern) |
| `app/persistence/repos/conversation.py` | repository | CRUD-read | `services/backend/app/agents/repo.py::AgentRepo` | exact (single-SELECT repo idiom + ADR 0001 filter) |
| `app/persistence/repos/stats.py` | repository | aggregation read (percentile_cont) | `services/backend/app/agents/repo.py::AgentRepo` | role-match (repo class shape) |
| `app/persistence/repos/agents.py` | repository (extends Phase 5) | CRUD-read + UPDATE | `services/backend/app/agents/repo.py::AgentRepo` (current location) | exact (extends in place per researcher's recommendation) |
| `tests/test_admin_conversations_list.py` | integration test | request-response | `services/backend/tests/test_auth_login.py` | exact (admin endpoint pattern) |
| `tests/test_admin_conversation_detail.py` | integration test | request-response | `services/backend/tests/test_auth_login.py` | exact |
| `tests/test_admin_agents.py` | integration test | request-response (PATCH) | `services/backend/tests/test_auth_login.py` | exact |
| `tests/test_admin_stats_overview.py` | integration test | request-response (aggregation) | `services/backend/tests/test_auth_login.py` | exact |
| `tests/test_admin_ws_conversation.py` | integration/e2e test | streaming + event-driven | `services/backend/tests/test_conversation_bus.py` + new `httpx_ws` patterns | partial (no existing WS test) |
| `tests/test_pubsub_bus_protocol.py` | unit test | event-driven | `services/backend/tests/test_conversation_bus.py` | exact (extends bus tests with Protocol assertion) |
| `tests/test_admin_no_unauth.py` | integration test | request-response (auth-gate) | `services/backend/tests/test_auth_me.py::test_me_returns_401_without_bearer` | exact |
| **EDIT** `app/api/admin/__init__.py` | router mount-table | n/a | self (current Phase 3 file) | exact (additive include_router calls) |
| **EDIT** `app/api/admin/schemas.py` | Pydantic schemas | n/a | self (current Phase 3 file) | exact (additive append) |
| **EDIT** `app/pubsub/bus.py` | pub/sub primitive | event-driven | self (current Phase 5 file) | exact (additive Protocol + comment) |
| **EDIT** `services/backend/pyproject.toml` | dependency manifest | config | self | exact |
| **EDIT** `services/backend/tests/conftest.py` | test fixtures | config | self | exact (additive fixture appends) |
| OPTIONAL `alembic/versions/<rev>_phase06_indexes.py` | DB migration | config | `alembic/versions/3f40089ebf64_phase5_turn_error_column.py` | role-match (Phase 5 schema migration) |

## Pattern Assignments

### `app/api/admin/conversations.py` (REST handler / router module)

**Analog:** `services/backend/app/api/admin/auth.py` (Phase 3)
**Justification:** Same admin REST surface; same router-pattern (sub-router → mounted under `authenticated_router` in `__init__.py`); same `SessionDep` + Pydantic schemas pattern.

**Module-level docstring + import pattern** (lines 1-22):
```python
"""Admin auth endpoints — D-10.

Two routers exposed:
- public_router: /login only (no auth)
- protected_router: /logout + /me (requires bearer; admin/__init__.py applies the dep)
...
"""
from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, HTTPException, Response, status
from sqlalchemy import select

from app.api.admin.schemas import AdminMeResponse, LoginRequest, LoginResponse
from app.auth.dependencies import AdminDep
from app.auth.jwt import encode_token
from app.auth.passwords import verify_password
from app.db import SessionDep
from app.persistence.models.admin_user import AdminUser
```

**Sub-router declaration** (lines 26-29):
```python
# /logout + /me get the get_current_admin dep applied by admin/__init__.py.
protected_router = APIRouter(tags=["admin-auth"])
```

**Handler signature (read pattern with SessionDep + AdminDep)** (lines 60-67 — `me` handler):
```python
@protected_router.get("/me", response_model=AdminMeResponse)
async def me(admin: AdminDep) -> AdminMeResponse:
    """Return the authenticated admin (id, email, created_at, last_login_at).
    ...
    """
    return AdminMeResponse.model_validate(admin)
```

**For Phase 6 conversations:**
- Declare `router = APIRouter(tags=["admin-conversations"])` (matches the Phase 3 sub-router shape; mounted with `prefix="/conversations"` in `__init__.py`).
- Each handler signature: `async def list_conversations(admin: AdminDep, session: SessionDep, ...filters: Annotated[..., Query(...)]) -> ConversationListResponse:`.
- Delegate SQL to `ConversationRepo(session).list_with_filters(...)` per D-49.

**Open question for planner:** confirm whether `admin` injection should be on each handler signature explicitly OR rely solely on the router-level `Depends(get_current_admin)` mounted in `__init__.py`. Phase 3 uses the explicit `AdminDep` in `me` (so `admin` is available for body-level use); for Phase 6 list/detail handlers that DON'T need the admin row, the router-level dep alone is enough — researcher / planner decides. PATCH /agents DOES need `admin.id` for `updated_by_admin_id` — must declare `AdminDep` on that handler.

---

### `app/api/admin/agents.py` (REST handler / router module)

**Analog:** `services/backend/app/api/admin/auth.py` + `services/backend/app/agents/repo.py::AgentRepo`

**Imports + handler shape:** same as `conversations.py` analog above. The PATCH handler additionally needs:
- `Request` injection to read `request.app.state.available_models` for D-42 validation.
- `AdminDep` to capture `admin.id` for `updated_by_admin_id`.

**Reference for `app.state.available_models` lookup (Phase 5 binding):** `services/backend/app/main.py` lines 132-153 — read `request.app.state.available_models` directly. No extra dep needed.

**For Phase 6:**
```python
@router.patch("/{key}", response_model=AgentConfigResponse)
async def patch_agent(
    key: str,
    body: AgentConfigUpdateRequest,
    admin: AdminDep,
    session: SessionDep,
    request: Request,
) -> AgentConfigResponse:
    available: list[str] = request.app.state.available_models
    if body.model is not None and body.model not in available:
        raise HTTPException(
            status_code=422,
            detail=[{"loc": ["body", "model"], "msg": "model not in available_models", "type": "value_error.model_not_available"}],
        )
    updated = await AgentRepo(session).update_by_key(
        key, model=body.model, instructions=body.instructions, admin_id=admin.id,
    )
    if updated is None:
        raise HTTPException(status_code=404, detail="agent not found")
    return AgentConfigResponse.model_validate(updated)
```

**Open question for planner:** D-42 leaves a choice — model validation in the Pydantic field_validator vs. in the handler. Recommendation: keep in handler (cleaner — Pydantic field_validator can't easily access `request.app.state` without a custom dependency).

---

### `app/api/admin/stats.py` (REST handler / router module)

**Analog:** `services/backend/app/api/admin/auth.py` (router shape) + research §"Pattern 3" for percentile_cont SQL.

**Handler signature:**
```python
@router.get("/overview", response_model=StatsOverviewResponse)
async def get_overview(
    session: SessionDep,
    range: Annotated[Literal["24h", "7d", "30d", "custom"], Query()] = "24h",
    granularity: Annotated[Literal["hour", "day"], Query()] | None = None,
    from_: Annotated[datetime | None, Query(alias="from")] = None,
    to: Annotated[datetime | None, Query()] = None,
) -> StatsOverviewResponse:
    return await StatsRepo(session).overview(range=range, granularity=granularity, from_=from_, to=to)
```

**Open question for planner:** confirm `from` is reserved keyword in Python — must use `from_` Python-side with `Query(alias="from")` to expose `?from=` on the wire. Same idiom appears in CRM but not yet in backend; planner verifies.

---

### `app/api/admin/ws.py` (WebSocket handler / router module)

**Analog primary:** `services/backend/app/api/chatkit.py::chatkit_endpoint` for the `StreamingResponse` + `request.app.state.*` pattern (line 198: `server: AgentKitServer = request.app.state.chatkit_server`).
**Analog secondary:** `services/backend/tests/test_conversation_bus.py` for the bus subscribe→publish→get round-trip pattern (verified Phase 5 surface).
**Note:** there is **no existing WebSocket endpoint** in the codebase — this is the first one. PATTERNS.md treats this as "no analog found for the WS protocol path; code closely follows RESEARCH.md §"Pattern 5" verbatim".

**Imports pattern (closely follows RESEARCH.md Pattern 5 verbatim, lines 715-728):**
```python
"""Admin live-conversation WebSocket (Phase 6 / WS-01..WS-04).

Single-worker uvicorn dependency (BEND-07 / Pitfall #3): the in-process
ConversationBus only fans out within ONE process. SC #5 satisfied via the
OR clause (D-39): --workers 1 pinned in the Dockerfile + this comment +
the test_pubsub_bus_protocol.py unit test asserting the Protocol surface.
A future Redis-backed swap follows the same Protocol contract.
"""
from __future__ import annotations

import asyncio
import logging
import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from sqlalchemy import select

from app.auth.ws import WSAuthError, authenticate_ws
from app.persistence.models.conversation import Conversation
from app.persistence.repos.conversation import ConversationRepo

logger = logging.getLogger(__name__)
ws_router = APIRouter(prefix="/ws")            # mounted under /api/admin
```

**Handler core pattern (RESEARCH.md Pitfall D recommendation — `async with` for explicit session release):**
```python
@ws_router.websocket("/conversations/{conv_id}")
async def admin_conversation_ws(
    websocket: WebSocket,
    conv_id: uuid.UUID,
) -> None:
    # Auth + snapshot block — session lifetime scoped to this `async with`.
    async with websocket.app.state.sessionmaker() as session:
        try:
            admin, bearer = await authenticate_ws(websocket, session)
        except WSAuthError as e:
            await websocket.close(code=1008, reason=str(e))
            return
        conv = (await session.execute(
            select(Conversation).where(Conversation.id == conv_id)
        )).scalar_one_or_none()
        if conv is None:
            await websocket.close(code=1008, reason="unknown conversation")
            return
        snapshot = await ConversationRepo(session).get_full_detail(conv_id)
    # session is closed at this point. Pump loop below uses no DB.
    bus = websocket.app.state.bus
    queue = await bus.subscribe(conv_id)
    await websocket.accept(subprotocol=bearer)
    seq = 0
    try:
        await websocket.send_json({
            "seq": seq,
            "server_ts": _utcnow_iso(),
            "type": "snapshot",
            "data": snapshot.model_dump(mode="json"),
        })
        while True:
            try:
                event = await asyncio.wait_for(queue.get(), timeout=30.0)
            except asyncio.TimeoutError:
                seq += 1
                await websocket.send_json({"seq": seq, "server_ts": _utcnow_iso(), "type": "ping", "data": {}})
                continue
            seq += 1
            await websocket.send_json({
                "seq": seq,
                "server_ts": _event_ts(event),
                "type": event.type,
                "data": event.model_dump(mode="json"),
            })
    except WebSocketDisconnect:
        pass
    except Exception:
        logger.exception("admin_conversation_ws pump error")
        try:
            await websocket.close(code=1011, reason="internal error")
        except RuntimeError:
            pass
    finally:
        await bus.unsubscribe(conv_id, queue)
```

**Reference for `app.state.bus` access pattern:** `services/backend/app/api/chatkit.py` line 205 — `bus=request.app.state.bus`. WS handler uses `websocket.app.state.bus` (same attribute).

**Reference for sessionmaker access:** `services/backend/app/main.py` line 103 — `app.state.sessionmaker = async_sessionmaker(engine, ...)`. WS handler uses `websocket.app.state.sessionmaker()` per RESEARCH §Pitfall D recommendation (NOT `SessionDep`, to make session release explicit).

**Open question for planner:** Pitfall D leaves a choice — `SessionDep` vs explicit `async with sessionmaker()`. Researcher RECOMMENDS the `async with` pattern. Planner should confirm at plan-write.

---

### `app/auth/ws.py` (auth helper module)

**Analog:** `services/backend/app/auth/dependencies.py::get_current_admin` (lines 30-49)
**Justification:** Both decode a bearer JWT, parse UUID from `sub`, look up `AdminUser` row by ID. Phase 6's WS variant differs only in (a) reading the bearer from `websocket.scope["subprotocols"]` instead of `Authorization` header, and (b) raising `WSAuthError` instead of `HTTPException` (caller closes 1008).

**Defense-in-depth JWT decode pattern** (analog lines 36-48):
```python
# Source: app/auth/dependencies.py — Phase 6 mirrors this exact try/except shape.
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
```

**Phase 6 helper shape (RESEARCH.md §"Pattern 4" verbatim — already verified against Starlette):**
```python
class WSAuthError(Exception):
    """Raised when the WS handshake fails auth. Caller closes 1008."""


def _extract_bearer(websocket: WebSocket) -> str | None:
    for proto in websocket.scope.get("subprotocols", []):
        if proto.startswith("Bearer."):
            return proto
    return None


async def authenticate_ws(
    websocket: WebSocket,
    session: AsyncSession,
) -> tuple[AdminUser, str]:
    bearer = _extract_bearer(websocket)
    if bearer is None:
        raise WSAuthError("missing bearer subprotocol")
    token = bearer.removeprefix("Bearer.")
    try:
        payload = decode_token(token)
        admin_uuid = uuid.UUID(payload.sub)
    except (jwt.InvalidTokenError, ValueError) as e:
        raise WSAuthError("invalid token") from e
    admin = (
        await session.execute(
            select(AdminUser).where(AdminUser.id == admin_uuid),
        )
    ).scalar_one_or_none()
    if admin is None:
        raise WSAuthError("unknown admin")
    return admin, bearer        # echo back the EXACT string the browser sent
```

**Critical invariant from PATTERN A/Pitfall A:** the helper RETURNS the full `bearer` string (e.g. `"Bearer.eyJhbGc..."`) so the caller can `await websocket.accept(subprotocol=bearer)` and pass back the EXACT string the browser offered. RFC 6455 + browser strictness.

**Open question for planner:** `decode_token` already enforces `options={"require": ["sub", "email", "iat", "exp"]}` (verified `app/auth/jwt.py` line 56). The WS helper inherits this — no additional claim checks needed.

---

### `app/persistence/repos/__init__.py` (package marker)

**Analog:** `services/backend/app/persistence/models/__init__.py`
**Justification:** Same package layout pattern — marker file for a sub-package.

**Existing pattern** (lines 1-31):
```python
"""Re-export every model module so alembic/env.py picks up Base.metadata.

DO NOT remove unused-import warnings here — these imports are load-bearing
for Alembic autogenerate (Plan 04). The `__all__` makes intent explicit.
"""
from __future__ import annotations
...
```

**For Phase 6:** simpler — just a docstring + `__all__` listing the three repo classes:
```python
"""Phase 6 admin repos — D-49.

ConversationRepo (list/detail), StatsRepo (aggregations), AgentRepo (extends Phase 5
in-place per researcher recommendation). Each repo is constructed per-request with
an AsyncSession and follows the single-SELECT-fat-repo idiom from app/agents/repo.py.
"""
from __future__ import annotations

from app.persistence.repos.conversation import ConversationRepo
from app.persistence.repos.stats import StatsRepo
# AgentRepo stays at app/agents/repo.py per researcher recommendation
# (extend-in-place; no Phase 5 churn). Re-exported here for symmetry only.
from app.agents.repo import AgentRepo

__all__ = ["ConversationRepo", "StatsRepo", "AgentRepo"]
```

**Open question for planner:** D-49 leaves a choice — `app/persistence/repos/agents.py` (move + extend) OR extend `app/agents/repo.py` in place. Researcher RECOMMENDS extend-in-place (no Phase 5 churn). If planner agrees, the import line above stays. If planner moves, swap the import.

---

### `app/persistence/repos/conversation.py` (repository)

**Analog:** `services/backend/app/agents/repo.py::AgentRepo` (current location of repo idiom)
**Justification:** Single-SELECT-per-method, constructor takes `AsyncSession`, all queries filter by `org_id == SINGLE_TENANT_ORG_ID` (ADR 0001).

**Current AgentRepo class shape** (Phase 5, file lines 6-41):
```python
"""AgentRepo — single-SELECT-for-all-4-rows repo (D-17).

Per-request, no caching. Mirrors the Phase 3 admin/auth single-SELECT idiom
(``app/api/admin/auth.py``). Filters by ``org_id`` (ADR 0001).
"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.persistence.base import SINGLE_TENANT_ORG_ID
from app.persistence.models.agent_config import AgentConfig


class AgentRepo:
    """Single-SELECT repo for the 4 ``agent_configs`` rows."""

    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def get_all_by_key(self) -> dict[str, AgentConfig]:
        ...
        stmt = select(AgentConfig).where(
            AgentConfig.org_id == SINGLE_TENANT_ORG_ID,
        )
        result = await self._db.execute(stmt)
        rows = result.scalars().all()
        cfgs = {row.key: row for row in rows}
        ...
```

**For Phase 6 ConversationRepo (RESEARCH.md §Pattern 1 + §Pattern 2):**
- Same constructor pattern (`def __init__(self, db: AsyncSession) -> None: self._db = db`).
- Same `select(...)` builder + `.scalars().all()` shape.
- Same ADR 0001 `org_id == SINGLE_TENANT_ORG_ID` filter on EVERY query.
- Multi-method: `list_with_filters(...)` + `get_full_detail(id)`.

**Concrete schema column references for the planner (verified against Phase 3+5 model files):**

| Model | Columns Phase 6 reads |
|-------|----------------------|
| `Conversation` (`app/persistence/models/conversation.py`) | `id`, `org_id`, `user_name`, `created_at`, `ended_at`, `last_activity_at`, `title` |
| `Turn` (`app/persistence/models/turn.py`) | `id`, `org_id`, `conversation_id`, `agent_name` (String 64), `role`, `content`, `started_at`, `completed_at`, `duration_ms`, `input_tokens`, `output_tokens`, `total_tokens`, `reasoning_tokens`, `model`, `error` (String 64) |
| `ToolCall` (`app/persistence/models/tool_call.py`) | `id`, `org_id`, `turn_id`, `tool_name`, `arguments_json` (JSONB), `result_json` (JSONB), `started_at`, `completed_at`, `duration_ms`, `error` (Text) |
| `ChatKitItem` (`app/persistence/models/chatkit_item.py`) | `id` (String 255), `org_id`, `thread_id` (String 255 = `str(conversation.id)`), `user_id`, `created_at`, `data` (JSONB) |

**Critical column naming verification:** ToolCall uses `arguments_json` and `result_json` (NOT `args` and `result` as RESEARCH §Pattern 3 example shows in JSON shape). The Pydantic `ToolCallDetail` schema's `args` / `result` fields must `model_validate` from these underlying column names — use `Field(alias="arguments_json")` / `Field(alias="result_json")` OR map manually in the repo. Planner verifies at plan-write.

**Open question for planner:** confirm `ChatKitItem.thread_id == str(conv_id)` is correct (string PK matching); verified in CONTEXT.md but planner should grep at plan-write to be sure no migration shifted this.

---

### `app/persistence/repos/stats.py` (repository — aggregation read)

**Analog:** `services/backend/app/agents/repo.py::AgentRepo` (class shape) + RESEARCH.md §"Pattern 3 / Example 2" for percentile_cont SQL.

**Same constructor + ADR 0001 pattern as ConversationRepo.**

**Core SQL pattern (RESEARCH §Example 2 verbatim, lines 1140-1160):**
```python
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.persistence.base import SINGLE_TENANT_ORG_ID
from app.persistence.models.turn import Turn


async def turn_latency_p50_p95(
    session: AsyncSession, *, from_: datetime, to: datetime,
) -> tuple[float | None, float | None]:
    stmt = select(
        func.percentile_cont(0.5)
            .within_group(Turn.duration_ms.asc())
            .label("p50_ms"),
        func.percentile_cont(0.95)
            .within_group(Turn.duration_ms.asc())
            .label("p95_ms"),
    ).where(
        Turn.org_id == SINGLE_TENANT_ORG_ID,
        Turn.completed_at.is_not(None),
        Turn.completed_at >= from_,
        Turn.completed_at < to,
    )
    row = (await session.execute(stmt)).one()
    p50 = float(row.p50_ms) if row.p50_ms is not None else None
    p95 = float(row.p95_ms) if row.p95_ms is not None else None
    return p50, p95
```

**Pitfall F (RESEARCH lines 1041-1054):** `percentile_cont(...)` over `Turn.duration_ms` (Integer) returns Postgres `numeric` → asyncpg `Decimal`. Cast `float(...)` Python-side; schema field type `float | None`.

**Open question for planner:** verify Postgres 17's `date_trunc(text, timestamptz)` accepts `granularity` as a Python `str` literal — it does, but planner should confirm the SQLAlchemy `func.date_trunc(granularity, Conversation.created_at)` shape renders correctly with bound parameters. (RESEARCH §Pattern 3 lines 539-554 documents the shape.)

---

### `app/persistence/repos/agents.py` OR extend `app/agents/repo.py` (extend Phase 5 in-place)

**Analog:** `services/backend/app/agents/repo.py` (existing Phase 5 file, lines 14-41)
**Justification:** Phase 5 already shipped the `AgentRepo` class with a constructor + `get_all_by_key()`. Phase 6 ADDS three methods: `list_all()`, `get_by_key(key)`, `update_by_key(key, *, model, instructions, admin_id)`. Researcher recommends extend-in-place (no Phase 5 churn).

**Extension recipe (planner appends to current `AgentRepo` class):**
```python
# APPEND to existing AgentRepo class in app/agents/repo.py:

async def list_all(self) -> list[AgentConfig]:
    """All 4 rows, sorted by key. D-43."""
    stmt = (
        select(AgentConfig)
        .where(AgentConfig.org_id == SINGLE_TENANT_ORG_ID)
        .order_by(AgentConfig.key.asc())
    )
    return list((await self._db.execute(stmt)).scalars().all())

async def get_by_key(self, key: str) -> AgentConfig | None:
    """Single row by natural string key. D-41."""
    stmt = select(AgentConfig).where(
        AgentConfig.key == key,
        AgentConfig.org_id == SINGLE_TENANT_ORG_ID,
    )
    return (await self._db.execute(stmt)).scalar_one_or_none()

async def update_by_key(
    self,
    key: str,
    *,
    model: str | None,
    instructions: str | None,
    admin_id: uuid.UUID,
) -> AgentConfig | None:
    """PATCH update — D-42. Returns updated row or None if key not found.

    Caller has already validated `model` against app.state.available_models.
    Caller commits via SessionDep async-gen finalizer.
    """
    row = await self.get_by_key(key)
    if row is None:
        return None
    if model is not None:
        row.model = model
    if instructions is not None:
        row.instructions = instructions
    row.updated_at = datetime.now(UTC)
    row.updated_by_admin_id = admin_id
    return row
```

**Open question for planner:** the existing `get_all_by_key()` raises `RuntimeError` if any of the 4 seeded keys are missing (lines 32-40). Phase 6's new methods do NOT need this defensive check — `list_all()` returning `[]` is the graceful "unseeded" surface (HTTP 200 empty array per CONTEXT.md `### Operational state files`).

---

### `tests/test_admin_conversations_list.py` (integration test)

**Analog:** `services/backend/tests/test_auth_login.py` + `services/backend/tests/test_auth_me.py`
**Justification:** Same pattern — async client + Pydantic body assertions + admin endpoint exercises.

**Imports + module docstring pattern** (lines 1-18):
```python
"""Integration tests for POST /api/admin/auth/login — Plan 06 contract.

Covers:
- 200 with valid creds returns LoginResponse (access_token + expires_at)
- 401 with wrong password (no enumeration vector — same response as unknown email)
...
"""
from __future__ import annotations

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.passwords import hash_password
from app.persistence.models.admin_user import AdminUser
```

**Test signature pattern** (lines 43-62):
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
    ...
```

**Auth-bearer pattern** (test_auth_me.py lines 120-127):
```python
admin = await _seed_admin(session, email="me-admin@example.com")
token, _ = encode_token(admin.id, admin.email)
resp = await client.get(
    "/api/admin/auth/me",
    headers={"Authorization": f"Bearer {token}"},
)
assert resp.status_code == 200
```

**For Phase 6:** all tests use `client.get("/api/admin/conversations", headers={"Authorization": f"Bearer {token}"}, params={...})`. The `client` and `session` fixtures from `tests/conftest.py` are shared across all tests; the new `valid_admin_jwt` and `seed_conversation` fixtures (Wave 0 conftest extension) add the missing helpers per RESEARCH §"Test Fixture Strategy Decision".

**Open question for planner:** the existing `tests/conftest.py` `client` fixture sets `app.state.available_models = ["gpt-5.4", "gpt-5.4-mini"]` (line 189) — Phase 6 test inheriting this is fine for normal cases. PATCH-rejects-unknown-model tests must override via direct assignment in the test body (per RESEARCH §Pitfall E lines 1031-1038).

---

### `tests/test_admin_agents.py` (integration test, PATCH validation)

**Analog:** same as conversations list test plus the 422-on-extra-field idiom from `test_auth_login.py` (lines 98-108):
```python
@pytest.mark.asyncio
async def test_login_returns_422_on_extra_field(client: AsyncClient) -> None:
    """Extra field beyond LoginRequest → 422 (extra='forbid' Plan 06 contract)."""
    resp = await client.post(
        "/api/admin/auth/login",
        json={"email": "x@y.z", "password": "p", "remember_me": True},
    )
    assert resp.status_code == 422
```

**For Phase 6 PATCH tests:** use `client.patch("/api/admin/agents/triage", json={...}, headers={"Authorization": f"Bearer {token}"})`; assert 422 on (a) extra fields, (b) empty body, (c) `model` not in `app.state.available_models`, (d) non-string `instructions`.

---

### `tests/test_admin_ws_conversation.py` (e2e test, WebSocket pump)

**Analog:** RESEARCH.md §"Example 1: WS Test with httpx-ws" (lines 1080-1125 verbatim). No existing WS test in this repo.

**Pattern (verbatim from research):**
```python
import asyncio
import uuid

import httpx
import pytest
from httpx_ws import aconnect_ws
from httpx_ws.transport import ASGIWebSocketTransport

from app.main import app
from app.pubsub.events import TurnStarted


@pytest.mark.asyncio
async def test_ws_snapshot_then_pump(seed_conversation, valid_admin_jwt) -> None:
    conv_id = seed_conversation.id
    bearer = f"Bearer.{valid_admin_jwt}"

    async with httpx.AsyncClient(transport=ASGIWebSocketTransport(app=app)) as ac:
        async with aconnect_ws(
            f"ws://test/api/admin/ws/conversations/{conv_id}",
            client=ac,
            subprotocols=[bearer],
        ) as ws:
            snap = await ws.receive_json()
            assert snap["seq"] == 0
            assert snap["type"] == "snapshot"
            assert snap["data"]["conversation"]["id"] == str(conv_id)

            event = TurnStarted(
                conversation_id=conv_id,
                turn_id=uuid.uuid4(),
                agent_name="TriageAgent",
                model="gpt-5.4",
                started_at=datetime.now(UTC),
            )
            await app.state.bus.publish(event)

            live = await ws.receive_json()
            assert live["seq"] == 1
            assert live["type"] == "turn_started"
            assert live["data"]["turn_id"] == str(event.turn_id)

            await ws.close(code=1000)
```

**Bus pump assertion pattern (analog from `tests/test_conversation_bus.py` lines 38-45):**
```python
@pytest.mark.asyncio
async def test_publish_delivers_to_subscribers() -> None:
    bus = ConversationBus()
    conv_id = uuid.uuid4()
    q1 = await bus.subscribe(conv_id)
    q2 = await bus.subscribe(conv_id)
    event = _make_event(conv_id)
    await bus.publish(event)
    assert (await asyncio.wait_for(q1.get(), timeout=0.1)).turn_id == event.turn_id
    assert (await asyncio.wait_for(q2.get(), timeout=0.1)).turn_id == event.turn_id
```

**For Phase 6 30s-heartbeat test (D-38):** RESEARCH §"Alternatives Considered" lines 152 — use `monkeypatch` to replace `asyncio.wait_for` with a stub that immediately raises `asyncio.TimeoutError` once, then returns the next event. NOT real `time.sleep(30)`.

**Open question for planner:** confirm `httpx_ws.aconnect_ws` accepts `subprotocols=[...]` kwarg (verified against pypi 0.9.0 docs, but planner re-confirms at plan-write).

---

### `tests/test_pubsub_bus_protocol.py` (unit test, Protocol assertion)

**Analog:** `services/backend/tests/test_conversation_bus.py` (lines 1-69 — extends with Protocol surface assertion).

**Bus event creation idiom** (analog lines 17-24):
```python
def _make_event(conv_id: uuid.UUID) -> TurnStarted:
    return TurnStarted(
        conversation_id=conv_id,
        turn_id=uuid.uuid4(),
        agent_name="TriageAgent",
        model="gpt-5.4",
        started_at=datetime.now(UTC),
    )
```

**For Phase 6 Protocol test (RESEARCH.md §"Example 4" lines 1241-1304 verbatim):**
```python
import asyncio
import uuid

import pytest

from app.pubsub.bus import ConversationBus, ConversationBusProtocol
from app.pubsub.events import (
    Handoff, ToolCallCompleted, ToolCallStarted, TurnCompleted, TurnStarted,
)


def test_bus_conforms_to_protocol() -> None:
    """D-39 SC #5 — assert the swap-ready Protocol surface is correct."""
    bus = ConversationBus()
    assert isinstance(bus, ConversationBusProtocol)


@pytest.mark.asyncio
async def test_subscribe_publish_unsubscribe_round_trip() -> None:
    """Each of the 5 event types must round-trip through subscribe/publish."""
    bus = ConversationBus()
    conv_id = uuid.uuid4()
    queue = await bus.subscribe(conv_id)
    events = [
        TurnStarted(conversation_id=conv_id, turn_id=uuid.uuid4(),
                    agent_name="TriageAgent", model="gpt-5.4",
                    started_at=datetime.now(UTC)),
        ...
    ]
    for ev in events:
        await bus.publish(ev)
    received = []
    while not queue.empty():
        received.append(await queue.get())
    assert len(received) == 5
    assert {e.type for e in received} == {
        "turn_started", "tool_call_started", "tool_call_completed",
        "handoff", "turn_completed",
    }
    await bus.unsubscribe(conv_id, queue)
```

---

### `tests/test_admin_no_unauth.py` (integration test, 401 inheritance)

**Analog:** `services/backend/tests/test_auth_me.py::test_me_returns_401_without_bearer` (line 39-42)
```python
@pytest.mark.asyncio
async def test_me_returns_401_without_bearer(client: AsyncClient) -> None:
    """No Authorization header → 401 (router-level dep fires; ROADMAP SC4)."""
    resp = await client.get("/api/admin/auth/me")
    assert resp.status_code == 401
```

**For Phase 6:** parameterize over every new admin REST endpoint; assert 401 without bearer. Includes WS endpoint (assert close-1008 OR connection refused without the subprotocol) — researcher's call whether to fold WS into this same file or keep separate. Recommend keeping WS auth tests in `test_admin_ws_conversation.py` for thematic coherence.

---

## EDIT files

### `app/api/admin/__init__.py` — extend mount-table

**Edit shape:** APPEND `include_router` calls + ws_router mount (no protection).
**Existing pattern:** `services/backend/app/api/admin/__init__.py` (current Phase 3 file, lines 22-31):
```python
admin_router = APIRouter(prefix="/admin")
admin_router.include_router(auth_public_router, prefix="/auth")
authenticated_router = APIRouter(dependencies=[Depends(get_current_admin)])
authenticated_router.include_router(auth_protected_router, prefix="/auth")
admin_router.include_router(authenticated_router)
```

**Minimal change (researcher §Pattern 6 verbatim):**
```python
# APPEND new imports:
from app.api.admin.agents import router as agents_router
from app.api.admin.conversations import router as conversations_router
from app.api.admin.stats import router as stats_router
from app.api.admin.ws import ws_router

# APPEND inside authenticated_router block (before final include_router(authenticated_router)):
authenticated_router.include_router(conversations_router, prefix="/conversations")
authenticated_router.include_router(agents_router, prefix="/agents")
authenticated_router.include_router(stats_router, prefix="/stats")

# APPEND after include_router(authenticated_router) — WS gets its OWN mount, NOT inside authenticated_router:
admin_router.include_router(ws_router)
```

**Critical D-48 invariant:** `ws_router` is mounted on `admin_router` directly (NOT inside `authenticated_router`) because subprotocol auth doesn't compose with `Depends(get_current_admin)`.

---

### `app/api/admin/schemas.py` — append new Pydantic models

**Edit shape:** APPEND ~10 new Pydantic models after the existing 3 Phase 3 models.
**Existing pattern:** `services/backend/app/api/admin/schemas.py` (current Phase 3 file, lines 26-39):
```python
class AdminMeResponse(BaseModel):
    """GET /api/admin/auth/me 200 response."""
    model_config = ConfigDict(from_attributes=True, extra="forbid")

    id: uuid.UUID
    email: EmailStr
    created_at: datetime
    last_login_at: datetime | None
```

**Phase 6 schemas to append (RESEARCH §Example 3 lines 1167-1236):** `ToolCallDetail`, `TurnDetail`, `ChatKitItemSummary`, `ConversationSummary`, `ConversationListItem`, `ConversationListResponse`, `ConversationDetailResponse`, `AgentConfigResponse`, `AgentConfigUpdateRequest`, `AvailableModelsResponse`, `StatsOverviewResponse` + nested (`KpiMetric`, `LatencyMetrics`, `VolumeBucket`, `ToolUsageRow`, `DurationStats`, `ComparisonPeriod`).

**Every schema MUST use `model_config = ConfigDict(extra="forbid")`** per CLAUDE.md (and Phase 3 lines 12, 20, 33 all set this). For schemas that load from ORM rows (response models), additionally set `from_attributes=True` per Phase 3 line 33.

**Critical:** `ToolCallDetail` reads from `ToolCall.arguments_json` and `ToolCall.result_json` columns (NOT `args` / `result`). Use `Field(alias="arguments_json")` if the response JSON should expose `args` per the D-40 schema sketch, OR rename in the schema to match the DB. Planner decides at plan-write — recommendation: alias to keep the response wire-shape clean.

**Open question for planner:** `LatencyMetrics.p50_ms` field type must be `float | None` (NOT `int | None`) per RESEARCH Pitfall F lines 1041-1054 — Postgres `numeric` → asyncpg `Decimal` → Python `float`.

---

### `app/pubsub/bus.py` — append Protocol class + comment

**Edit shape:** APPEND a `ConversationBusProtocol` class definition + a doc-comment block referencing D-39.
**Existing pattern:** `services/backend/app/pubsub/bus.py` (current Phase 5 file, lines 1-14 docstring + lines 28-75 class):
```python
"""ConversationBus — in-process pub/sub primitive (D-21 + D-25).

Single-worker uvicorn dependency (BEND-07 / Pitfall #3); swappable to Redis
pub/sub via the same interface for commercial forks (ARCHITECTURE §11 Pattern 4).
...
"""
...
class ConversationBus:
    """In-process pub/sub keyed by conversation_id."""
    def __init__(self) -> None: ...
    async def subscribe(self, conv_id: uuid.UUID) -> asyncio.Queue[ConversationEvent]: ...
    async def unsubscribe(self, conv_id: uuid.UUID, q: asyncio.Queue[ConversationEvent]) -> None: ...
    async def publish(self, event: ConversationEvent) -> None: ...
```

**Minimal change (RESEARCH §Pattern 7 verbatim):** APPEND after the existing `ConversationBus` class (after line 75):
```python
"""ConversationBusProtocol — swap-ready interface (Phase 6 D-39 + SC #5).

Single-worker dependency (BEND-07 / Pitfall #3): the in-process queue impl
above only fans out within one process. The SC #5 OR clause is satisfied by:
- Dockerfile pin (CMD --workers 1, set in Phase 5 D-25)
- This Protocol declaration (asserts the swap surface)
- tests/test_pubsub_bus_protocol.py (asserts ConversationBus conforms)
- Comment in app/api/admin/ws.py explaining the dependency

A commercial fork swapping to Redis pub/sub builds a class implementing
ConversationBusProtocol; the WS handler stays unchanged.
"""
from typing import Protocol, runtime_checkable


@runtime_checkable
class ConversationBusProtocol(Protocol):
    """Swap-ready ConversationBus surface (D-39 / Pitfall #3 mitigation)."""

    async def subscribe(self, conv_id: uuid.UUID) -> asyncio.Queue[ConversationEvent]:
        ...

    async def unsubscribe(
        self, conv_id: uuid.UUID, q: asyncio.Queue[ConversationEvent],
    ) -> None:
        ...

    async def publish(self, event: ConversationEvent) -> None:
        ...
```

**Critical:** `@runtime_checkable` decorator — without it, `isinstance(bus, ConversationBusProtocol)` raises TypeError. Verified in Python typing docs.

---

### `services/backend/pyproject.toml` — add new dev dependencies

**Edit shape:** APPEND two entries to `[project.optional-dependencies] dev` block.
**Existing pattern:** `services/backend/pyproject.toml` (current file, lines 32-44):
```toml
[project.optional-dependencies]
dev = [
  "pytest>=8",
  "pytest-asyncio>=1.3",
  "ruff==0.15.12",  # pinned EXACT to match .pre-commit-config.yaml (Pitfall F lockstep)
  "mypy>=1.13",
  "httpx>=0.27",
]
```

**Minimal change:** add 2 lines INSIDE the `dev = [...]` block:
```toml
dev = [
  # ... existing entries ...
  "httpx-ws==0.9.0",   # Phase 6 D-50 — in-process WS testing via ASGIWebSocketTransport
  "freezegun==1.5.5",  # Phase 6 D-38 — deterministic 30s heartbeat test
]
```

**Open question for planner:** verify both libraries don't need a `[[tool.mypy.overrides]]` entry. `httpx_ws` ships `py.typed` (verified researcher §STACK lines 121-123); `freezegun` does NOT have `py.typed` historically — planner may need to add `freezegun.*` to the mypy override block (lines 75-77 of current pyproject.toml).

---

### `services/backend/uv.lock` — regenerate

**Edit shape:** Run `uv sync --extra dev` inside container (per Phase 1 D-08 container-as-canonical pattern). The file regenerates automatically.

**Existing precedent:** Phase 5 D-15 `httpx` promotion from dev to runtime triggered the same regen flow. No manual edit; planner just lists the file as "regenerated".

---

### `services/backend/tests/conftest.py` — append new fixtures

**Edit shape:** APPEND `seed_conversation`, `valid_admin_jwt`, `expired_admin_jwt`, `unknown_admin_jwt` fixtures.
**Existing pattern:** Phase 5 lockstep (current conftest.py lines 137-201).

**Existing fixture style** (lines 81-96, 123-134):
```python
@pytest_asyncio.fixture
async def engine() -> AsyncIterator[AsyncEngine]:
    """Function-scoped engine against agentkit_test (D-16, Plan 10 Rule 1)."""
    ...

@pytest_asyncio.fixture
async def session(engine: AsyncEngine) -> AsyncIterator[AsyncSession]:
    """Per-test transactional session. TRUNCATE before yield for isolation."""
    await _truncate_all(engine)
    sessionmaker = async_sessionmaker(engine, expire_on_commit=False)
    async with sessionmaker() as s:
        yield s
```

**Phase 6 fixture additions (RESEARCH §"Test Fixture Strategy Decision" lines 1376-1432 verbatim):**
```python
# APPEND to conftest.py:

@pytest_asyncio.fixture
async def seed_conversation(session: AsyncSession) -> Conversation:
    """Idempotent fixture: 1 conversation + 2 turns + 1 tool_call. Direct ORM
    inserts (NOT via PersistRunHooks — avoids Phase 5 surface coupling per
    RESEARCH §"Test Fixture Strategy Decision")."""
    conv = Conversation(user_name="Test User")
    session.add(conv)
    await session.flush()
    turn1 = Turn(...)  # full body in research
    turn2 = Turn(...)
    session.add_all([turn1, turn2])
    await session.flush()
    tool_call = ToolCall(...)
    session.add(tool_call)
    await session.commit()
    return conv


@pytest_asyncio.fixture
async def valid_admin_jwt(session: AsyncSession) -> str:
    """Mint a JWT for a freshly-seeded admin row. Returns the raw JWT string
    (without "Bearer " prefix). Tests prepend "Bearer " for HTTP or "Bearer."
    for WS subprotocol."""
    admin = AdminUser(email="ws-admin@example.com", password_hash=hash_password("any"))
    session.add(admin)
    await session.commit()
    token, _ = encode_token(admin.id, admin.email)
    return token


@pytest_asyncio.fixture
async def expired_admin_jwt(session: AsyncSession) -> str:
    """JWT with exp in the past — for WS auth-rejection tests. Mirrors
    test_auth_me.py::test_me_returns_401_with_expired_token (lines 56-71)."""
    admin = AdminUser(email="expired@example.com", password_hash=hash_password("any"))
    session.add(admin)
    await session.commit()
    expired_payload = {
        "sub": str(admin.id), "email": admin.email,
        "iat": int(time.time()) - 7200, "exp": int(time.time()) - 3600,
    }
    secret = settings.jwt_secret.get_secret_value()
    return pyjwt.encode(expired_payload, secret, algorithm="HS256")


@pytest_asyncio.fixture
async def unknown_admin_jwt() -> str:
    """JWT for a UUID with no admin_users row — for the "unknown admin" path."""
    nonexistent_id = uuid.uuid4()
    token, _ = encode_token(nonexistent_id, "ghost@example.com")
    return token
```

**Critical lockstep note from current conftest.py lines 152-189:** the `client` fixture already binds `app.state.{engine, sessionmaker, chatkit_server, bus, crm_client, available_models}` — Phase 6 inherits this for free. NO `client` fixture changes needed.

**Open question for planner:** confirm the fixture name `valid_admin_jwt` returns the raw JWT (no "Bearer " prefix) so callers can format their own header. RESEARCH §"Example 1" line 1095 uses `bearer = f"Bearer.{valid_admin_jwt}"` — confirms this convention.

---

### OPTIONAL: `services/backend/alembic/versions/<rev>_phase06_indexes.py`

**Edit shape:** NEW migration file — D-51 + RESEARCH §"Index Decision" recommends SHIP.
**Analog:** `services/backend/alembic/versions/3f40089ebf64_phase5_turn_error_column.py` (Phase 5 schema migration, lines 1-39).

**Existing migration shape:**
```python
"""phase5 turn error column

Revision ID: 3f40089ebf64
Revises: 6e31ce6ff11f
Create Date: 2026-05-04 10:50:37.000000

Phase 5 D-08 + D-10 require ...
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = "3f40089ebf64"
down_revision: str | Sequence[str] | None = "6e31ce6ff11f"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add nullable error TEXT column to turns."""
    op.add_column(
        "turns",
        sa.Column("error", sa.Text(), nullable=True),
    )


def downgrade() -> None:
    """Remove the error column."""
    op.drop_column("turns", "error")
```

**For Phase 6 (RESEARCH §"Index Decision" lines 1340-1363 verbatim):**
```python
"""phase06 indexes for admin REST query paths

Revision ID: <new>
Revises: 4a82c1e5d09a
Create Date: 2026-05-04 ??:??:??.??????

D-51 + RESEARCH recommendation. Two indexes accelerate Phase 6 hot paths:
- turns(conversation_id, started_at) — D-40 detail query (ORDER BY without sort)
- turns(completed_at)               — D-32 stats percentile_cont filter
"""
from __future__ import annotations

from collections.abc import Sequence

from alembic import op


revision: str = "<new>"
down_revision: str | Sequence[str] | None = "4a82c1e5d09a"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_index(
        "ix_turns_conversation_id_started_at",
        "turns",
        ["conversation_id", "started_at"],
    )
    op.create_index(
        "ix_turns_completed_at",
        "turns",
        ["completed_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_turns_completed_at", table_name="turns")
    op.drop_index("ix_turns_conversation_id_started_at", table_name="turns")
```

**Open question for planner:** D-51 explicitly delegates to researcher; researcher says SHIP. Planner has final call — recommendation is SHIP; if dropped, the WS snapshot + stats endpoint still work, just slower at fork-scale.

---

## Shared Patterns

### Defense-in-depth JWT decode

**Source:** `services/backend/app/auth/jwt.py` lines 48-58 + `services/backend/app/auth/dependencies.py` lines 36-48
**Apply to:** `app/auth/ws.py` (new WS auth helper)

```python
# decode_token (Phase 3) — algorithms=["HS256"] LIST + required claims:
raw = jwt.decode(
    token,
    settings.jwt_secret.get_secret_value(),
    algorithms=["HS256"],
    options={"require": ["sub", "email", "iat", "exp"]},
)

# get_current_admin (Phase 3) — catches both exceptions:
try:
    payload = decode_token(creds.credentials)
    admin_uuid = uuid.UUID(payload.sub)
except (jwt.InvalidTokenError, ValueError):
    raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED) from None
```

The Phase 6 `authenticate_ws` mirrors this exact try/except shape — only difference is raising `WSAuthError` instead of `HTTPException`.

---

### ADR 0001 `org_id` filter on EVERY persistence query

**Source:** `services/backend/app/agents/repo.py` line 27 + `services/backend/app/persistence/base.py` line 17
**Apply to:** ALL repo files (`conversation.py`, `stats.py`, agents extensions)

```python
# Pattern in every SELECT/UPDATE:
from app.persistence.base import SINGLE_TENANT_ORG_ID

stmt = select(Conversation).where(
    Conversation.org_id == SINGLE_TENANT_ORG_ID,
    # ... other filters ...
)
```

Verified existing usage in: `app/agents/repo.py` line 27, `app/agents/seed.py` lines 113, `app/api/chatkit.py` (Phase 4 — implicit via Conversation default).

---

### Repository constructor + `_db` private attr

**Source:** `services/backend/app/agents/repo.py` lines 15-19 + `services/backend/app/agents/factory.py` lines 23-29
**Apply to:** ALL three Phase 6 repos (`ConversationRepo`, `StatsRepo`, `AgentRepo` extensions)

```python
class XRepo:
    """One-line docstring."""

    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def some_method(self, ...) -> ...:
        stmt = select(...).where(...)
        return (await self._db.execute(stmt)).scalars().all()
```

---

### Pydantic schema convention

**Source:** `services/backend/app/api/admin/schemas.py` lines 10-39 + `services/backend/app/api/chatkit.py` lines 66-93
**Apply to:** ALL Phase 6 schemas in `app/api/admin/schemas.py`

```python
class XRequest(BaseModel):
    """Request body — extra='forbid' per CLAUDE.md."""
    model_config = ConfigDict(extra="forbid")
    field: type

class XResponse(BaseModel):
    """Response model — from_attributes=True for ORM construction."""
    model_config = ConfigDict(from_attributes=True, extra="forbid")
    field: type
```

Both flags MANDATORY: `extra="forbid"` (CLAUDE.md / Pitfall mass-assignment); `from_attributes=True` for response models that load from ORM rows.

---

### Test fixture style (`@pytest_asyncio.fixture` not `@pytest.fixture`)

**Source:** `services/backend/tests/conftest.py` lines 81-134 + comment at lines 14-18

```python
import pytest_asyncio

@pytest_asyncio.fixture       # NOT @pytest.fixture (silent skip otherwise)
async def my_fixture(session: AsyncSession) -> ...:
    ...
```

CRITICAL conftest.py invariant (line 14-18 comment): "under asyncio_mode='auto', async fixtures MUST use @pytest_asyncio.fixture, NOT @pytest.fixture (silent fixture skip otherwise)".

---

### Test admin seed pattern (no `session.refresh()`)

**Source:** `services/backend/tests/test_auth_login.py` lines 26-40
```python
async def _seed_admin(session: AsyncSession, email: str, plain: str) -> AdminUser:
    """NOTE: We do NOT call session.refresh() — id + created_at are CLIENT-side
    defaults (Python callables on the model column), so they're populated at
    flush time without round-tripping. session.refresh() opens a fresh SELECT
    on the same connection mid-test, which interacts badly with the asyncpg
    pool teardown when the same engine is also used by the FastAPI dep stack
    in client.post() (RuntimeError: Event loop is closed during gc.collect()).
    """
    admin = AdminUser(email=email, password_hash=hash_password(plain))
    session.add(admin)
    await session.commit()
    return admin
```

Phase 6 fixtures inherit this no-refresh discipline. Critical for asyncpg pool teardown stability.

---

### `client.get/post` with bearer token

**Source:** `services/backend/tests/test_auth_me.py` lines 120-130
```python
admin = await _seed_admin(session, email="me-admin@example.com")
token, _ = encode_token(admin.id, admin.email)
resp = await client.get(
    "/api/admin/auth/me",
    headers={"Authorization": f"Bearer {token}"},
)
assert resp.status_code == 200
```

Phase 6 REST tests apply identically — just swap path + body.

---

## No Analog Found

| File | Role | Data Flow | Reason |
|------|------|-----------|--------|
| `app/api/admin/ws.py` | WebSocket handler | streaming + event-driven | This is the FIRST WebSocket endpoint in the repo. The closest streaming analog is `app/api/chatkit.py::chatkit_endpoint` which uses `StreamingResponse` (HTTP server-sent events), not WebSocket. PATTERN follows RESEARCH.md §"Pattern 5" verbatim — verified against Starlette `WebSocket.accept()` API + RFC 6455. |
| `tests/test_admin_ws_conversation.py` | WebSocket integration test | streaming + event-driven | First WS test in the repo. PATTERN follows RESEARCH.md §"Example 1" verbatim — uses new `httpx-ws==0.9.0` dev dep + `ASGIWebSocketTransport`. |

**Recommendation:** the planner treats RESEARCH.md §"Pattern 4", §"Pattern 5", §"Example 1" as the authoritative source for WS code (the research already verified these against Starlette source + RFC 6455). PATTERNS.md provides supporting analogs (chatkit_endpoint for `request.app.state.*` access; test_conversation_bus for the bus pump idiom; test_auth_me for the JWT helpers and bearer header pattern).

## Metadata

**Analog search scope:**
- `services/backend/app/api/admin/` (Phase 3 admin handlers)
- `services/backend/app/api/` (Phase 4 chatkit handlers, for state.app pattern)
- `services/backend/app/auth/` (Phase 3 JWT helpers + dependencies)
- `services/backend/app/persistence/models/` (all 8 model files for column verification)
- `services/backend/app/agents/` (Phase 5 repo pattern + factory)
- `services/backend/app/pubsub/` (Phase 5 bus + events)
- `services/backend/app/main.py` (lifespan + state bindings)
- `services/backend/app/db.py` (SessionDep)
- `services/backend/tests/` (full directory — auth tests + bus tests + persist hooks tests + agent factory tests + conftest)
- `services/backend/alembic/versions/` (Phase 5 migration shape)
- `services/backend/pyproject.toml` (dev dep block)

**Files scanned:** 24
**Key model column verifications:** Conversation (7 cols), Turn (15 cols incl. `error` String(64) per Phase 5 D-08+WR-09), ToolCall (10 cols), AgentConfig (8 cols), ChatKitItem (6 cols), AdminUser (6 cols)
**Key Phase 5 binding verifications:** `app.state.bus` (line 116), `app.state.available_models` (lines 132-153), `app.state.sessionmaker` (line 103)
**Pattern extraction date:** 2026-05-04

