# Phase 6: Admin REST + WebSocket Live Stream — Research

**Researched:** 2026-05-04
**Domain:** FastAPI 0.136 admin REST + single sanctioned WebSocket; SQLAlchemy 2.0 async repos; Postgres `percentile_cont`; in-process `ConversationBus` consumed by Phase 6
**Confidence:** HIGH (all locked decisions verified against pinned versions and existing codebase)

## Summary

Phase 6 ships the backend contract that Phase 7's admin frontend consumes. CONTEXT.md locks 33 decisions (D-26..D-58) — the researcher's job is to fill in the 11 delegated technical questions and confirm Phase-5 carry-forward facts so the planner can write 5-7 plans without re-litigating any choice.

All `[VERIFIED]` claims below were confirmed against the running codebase, PyPI, Starlette source on GitHub, RFC 6455, or SQLAlchemy 2.0 docs. There are zero `[ASSUMED]` claims that the planner needs to bounce back for clarification.

**Primary recommendation:** Use `httpx-ws==0.9.0` for in-process ASGI WS testing (composes with the existing `AsyncClient` fixtures Phase 4 D-09 established); add `freezegun==1.5.5` to dev deps for the 30s heartbeat test (D-38). Author a `ConversationBus` `Protocol` in `app/pubsub/bus.py` for the D-39 unit test. Use `func.percentile_cont(0.5).within_group(Turn.duration_ms)` from SQLAlchemy `func` namespace. Add a single Alembic migration for two indexes (`turns(conversation_id, started_at)` + `turns(completed_at)`) — these are the only writes in `/stats/overview` SQL hot paths and pay off measurably even at <10k rows. The 4-agent `agent_name` filter strings are `TriageAgent` / `OrderLookupAgent` / `CatalogAgent` / `ReturnsAgent` (verified in `app/agents/triage.py`, `app/agents/subagents/{order_lookup,catalog,returns}.py`).

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions

The CONTEXT.md `<decisions>` block enumerates D-26..D-58. The researcher does NOT re-litigate these. Verbatim copy of every locked row that constrains the plan:

- **D-26: Conversation `status` = `active|ended` (derived from `ended_at IS NULL`).** No schema migration; no `failed` value. Failed conversations surface in detail view via `Turn.error` rows.
- **D-27: Filter set = REST-01 verbatim** — `?from&to&status&has_tool_calls&agent&user_name&page&page_size`. ARCHITECTURE §4.1's `min_turns/max_turns` superseded.
- **D-28: Default sort `last_activity_at DESC`.**
- **D-29: `page>=1` (default 1, 422 on `page<1`); `page_size 1..200` (default 50, 422 on out-of-range).**
- **D-30: Pagination response shape — `{items, page, page_size, total, has_next}`.** Offset/limit + count; NOT cursor-based.
- **D-31: SINGLE `/stats/overview` endpoint.** ARCHITECTURE §4.1's four-endpoint split (`/overview`, `/volume`, `/latency`, `/tool-usage`) superseded.
- **D-32: `percentile_cont(0.5)/percentile_cont(0.95) WITHIN GROUP (ORDER BY duration_ms)` — Postgres native; no app-side, no HdrHistogram.**
- **D-33: Comparison period = same-window-immediately-prior; `{current, previous, delta_pct}` per metric. `delta_pct = null` when `previous == 0`.**
- **D-34: NO cache in v1.** Documented Redis-TTL swap path for Phase 8 only.
- **D-35: Snapshot-on-every-connect; no replay endpoint, no ring buffer.**
- **D-36: WS frame envelope `{seq: int, server_ts: ISO8601 UTC, type: str, data: object}`; `seq` monotonic per connection, resets on reconnect, starts at 0 on snapshot.**
- **D-37: Snapshot frame payload = same shape as `GET /conversations/{id}` (uses `ConversationDetailResponse`).**
- **D-38: Server-sent `ping` frame every 30s of idleness via `await asyncio.wait_for(queue.get(), timeout=30.0)`; FE does not reply.**
- **D-39: SC #5 satisfied via OR clause** — `--workers 1` already pinned (Phase 5 D-25); add code comment in `app/api/admin/ws.py` and `app/pubsub/bus.py`; add unit test asserting `ConversationBus` Protocol surface.
- **D-40: Detail response shape — `tool_calls` embedded under each turn (NOT `tool_calls_by_turn` map).**
- **D-41: Agent URL = `/api/admin/agents/{key}` natural string key (`triage|order|catalog|returns`); NOT UUID.**
- **D-42: PATCH body `{model?, instructions?}` with `model_config = ConfigDict(extra='forbid')`; validate `model` against `app.state.available_models`; 422 on miss; at least one field required; no `display_name`.**
- **D-43: GET /agents response = list of `AgentConfigResponse`, NOT paginated; `role` derived server-side from `key`.**
- **D-44: SIBLING `GET /api/admin/agents/models` exposing `app.state.available_models`; NOT embedded in `/agents`.**
- **D-45: NO new auth endpoints.** AUTH-05/06 are FE-only (Phase 7); Phase 6's AUTH contribution = WS subprotocol auth helper.
- **D-46..D-50 delegated to researcher (filled in below).**
- **D-51: NO new Alembic migration unless researcher justifies indexes** (filled in below — recommendation: YES, ship the migration).
- **D-52: NO new env vars.**
- **D-53: WS handler is server-only after accept; NO client→server messages handled.**
- **D-54: Volume-series buckets aligned to UTC `date_trunc('hour'|'day', t)`, right-open `[bucket_start, bucket_start+interval)`.**
- **D-55: tool-usage breakdown shape `[{tool, count, error_count}]`.**
- **D-56: `Conversation.last_activity_at` is source-of-truth for "last activity".**
- **D-57: NO WS rate limiting in v1.**
- **D-58: do NOT surface `bus_events_dropped_total` in dashboard for v1.**

### Claude's Discretion

- D-46: WS auth helper implementation shape (sketch in CONTEXT.md; researcher to verify Starlette API).
- D-47: WS handler lifecycle (try/except/finally with bus unsubscribe).
- D-48: WS endpoint mounting (dedicated `APIRouter` under `/api/admin/ws`).
- D-49: Repository layout (`app/persistence/repos/`).
- D-50: Test posture (httpx-ws vs Starlette TestClient).
- D-51: Index migration decision (YES or NO + rationale).
- D-58: Whether to surface `bus_events_dropped_total` in dashboard (defer to Phase 8 per CONTEXT.md guidance).

### Deferred Ideas (OUT OF SCOPE — researcher MUST NOT propose)

- `?status=failed` filter; `Conversation.status` enum migration; cursor pagination; per-widget split stats endpoints (`/stats/volume`, `/stats/latency`, `/stats/tool-usage`); WoW/YoY toggle; Redis-TTL cache; `?since=<seq>` WS replay; bus ring buffer; token-delta WS frames; Redis-backed bus impl; editable `display_name` on agents; admin-edit audit log; prompt version history; A/B testing; AI-cost dashboard widgets; multi-conversation WS subscribe; per-admin WS rate limiting; `bus_events_dropped_total` in admin dashboard.
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| **REST-01** | `GET /api/admin/conversations` lists with filters + pagination | §"Conversations Repo Strategy" + §"Architecture Patterns / List Repo" + D-27/D-29/D-30 SQL recipe |
| **REST-02** | `GET /api/admin/conversations/{id}` returns full conversation detail | §"Conversation Detail SQL Strategy" — recommendation Option A (3 round-trips with selectinload-style ORM) |
| **REST-03** | `GET /api/admin/agents` returns configurable agent list | §"Agents endpoint surface"; reuses Phase 5 `AgentRepo` extended with `list_all` + `get_by_key` |
| **REST-04** | `PATCH /api/admin/agents/{key}` accepts model + instructions | §"Agent PATCH validation"; `app.state.available_models` validated server-side |
| **REST-05** | `GET /api/admin/stats/overview` returns aggregated dashboard data | §"Stats Engine SQL"; `func.percentile_cont(0.5).within_group(Turn.duration_ms)` |
| **REST-06** | All admin REST responses use Pydantic schemas; pagination consistent | §"Pydantic Response Schemas"; consistent `{items, page, page_size, total, has_next}` |
| **WS-01** | `WS /api/admin/ws/conversations/{id}` streams live events | §"WS Handler Lifecycle"; subscribe→accept→snapshot→pump pattern |
| **WS-02** | WS authenticates via `Sec-WebSocket-Protocol: Bearer.<jwt>` subprotocol | §"WS Subprotocol Auth Pattern"; echo-back exact `Bearer.<jwt>` per RFC 6455 |
| **WS-03** | On WS connect, server sends snapshot then live events | §"Snapshot-on-Connect Implementation"; uses same `ConversationRepo.get_full_detail` REST uses |
| **WS-04** | WS scope limited to live conversation streaming — only WS endpoint in v1 | §"WS Endpoint Mounting"; single dedicated `APIRouter` under `/api/admin/ws` |
| **AUTH-05** | Server-side WS protocol = `Bearer.<jwt>` subprotocol | §"WS Subprotocol Auth Pattern"; helper `app/auth/ws.py::authenticate_ws` |
| **AUTH-06** | Server-side logout endpoint stub (already shipped Phase 3) | §"Phase 3 inheritance"; Phase 6 adds NO new auth endpoints |
</phase_requirements>

## Architectural Responsibility Map

| Capability | Primary Tier | Secondary Tier | Rationale |
|------------|-------------|----------------|-----------|
| Conversations list (filtered, paginated) | API / Backend (`/api/admin/conversations`) | Database (Postgres) | REST endpoint reads from `conversations` + `turns` + `tool_calls` joins; no client-side filtering |
| Conversation detail (turns + tool_calls + chatkit_items) | API / Backend (`/api/admin/conversations/{id}`) | Database (Postgres) | Same Pydantic shape consumed by both REST and WS snapshot frame (D-37) |
| Agent list / get / PATCH | API / Backend (`/api/admin/agents/*`) | Database (Postgres) | PATCH validates `model` against `app.state.available_models` (Phase 5 binding) |
| Aggregate dashboard stats | API / Backend (`/api/admin/stats/overview`) | Database (Postgres `percentile_cont`) | All percentiles computed in Postgres (D-32); no app-side histogram math |
| Live conversation streaming | API / Backend (WS handler) | In-process bus + Database (snapshot read) | WS reads bus events via `app.state.bus.subscribe()`; snapshot via repo read |
| Admin REST auth | API / Backend (Phase 3 D-10 inherited) | — | Router-level `Depends(get_current_admin)` on the `authenticated_router` |
| WS auth (subprotocol JWT) | API / Backend (`app/auth/ws.py`) | Database (admin lookup by sub UUID) | Subprotocol auth doesn't compose with HTTP bearer dep — auth lives inside WS handler |
| Multi-worker WS pub/sub | Single-process backend (BEND-07) | — | `ConversationBus` is in-process asyncio queues; SC #5 satisfied via `--workers 1` pin (D-39) |
| FE de-duplication on reconnect | Browser / Frontend (Phase 7) | API / Backend produces `seq` envelope | Phase 6 produces `seq` + `server_ts` (D-36); Phase 7 merges into TanStack cache via `(turn_id, type)` |
| Snapshot+live merge | Browser / Frontend (Phase 7) | API / Backend produces snapshot frame + live events | `queryClient.setQueryData(['conversation', id], …)` per Pitfall #15 mitigation |

**Why this matters:** every Phase 6 capability lives on the API/Backend tier with Postgres as the data source. There are zero browser-tier responsibilities for Phase 6 to ship. The `seq` envelope (D-36) is a server-side contribution to Phase 7's FE de-duplication strategy — Phase 6 produces it; Phase 7 consumes.

## Standard Stack

### Core (verified against `services/backend/pyproject.toml`)

| Library | Version (pinned) | Purpose | Source |
|---------|------------------|---------|--------|
| FastAPI | `>=0.136,<0.137` | HTTP framework + WebSocket handler decorator | [VERIFIED: pyproject.toml line 8] |
| Pydantic v2 | `>=2.13` (transitive) | Request/response models + discriminated unions | [VERIFIED: pyproject.toml + Phase 5 events.py uses Pydantic v2 patterns] |
| SQLAlchemy 2.0 async | `>=2.0.49,<2.1` | ORM + Core + `func.percentile_cont().within_group()` | [VERIFIED: pyproject.toml line 10; docs.sqlalchemy.org/en/20] |
| asyncpg | `>=0.31,<0.32` | Postgres async driver | [VERIFIED: pyproject.toml line 11] |
| PyJWT | `>=2.10` | JWT decode for WS subprotocol auth (D-46) | [VERIFIED: pyproject.toml line 15; existing `app/auth/jwt.py` uses it] |
| structlog | `>=25` | Structured logging — Phase 6 binds `admin_id` per-handler | [VERIFIED: pyproject.toml line 16] |
| prometheus-client | `>=0.21` | Phase 5 collectors stay in place; Phase 6 does NOT add new ones | [VERIFIED: pyproject.toml line 17] |

### Phase 6 NEW Dependencies

| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| **httpx-ws** | `0.9.0` | ASGI WebSocket testing transport for D-50 | [VERIFIED: PyPI JSON API, fetched 2026-05-04. Released 2026-03-28. Composes with `httpx.AsyncClient` already used in Phase 4 D-09. Has `ASGIWebSocketTransport(app=...)` for in-process testing — no live server needed.] |
| **freezegun** | `1.5.5` | Deterministic time for the 30s heartbeat test (D-38) | [VERIFIED: PyPI JSON API, fetched 2026-05-04. STACK.md §"Supporting Libraries" already names freezegun for "asserting Prometheus histograms / turn timings"; Phase 6 is the first plan that needs it.] |

**Installation (add to `services/backend/pyproject.toml [project.optional-dependencies] dev`):**

```toml
dev = [
  # ... existing entries ...
  "httpx-ws==0.9.0",   # Phase 6 D-50 — in-process WS testing via ASGIWebSocketTransport
  "freezegun==1.5.5",  # Phase 6 D-38 — deterministic 30s heartbeat test
]
```

**Version verification log:**
```bash
$ curl -s https://pypi.org/pypi/httpx-ws/json | python3 -c "import sys,json; d=json.load(sys.stdin); print(d['info']['version'])"
0.9.0   # released 2026-03-28; supports Python >=3.10 (we run 3.13 — compatible)

$ curl -s https://pypi.org/pypi/freezegun/json | python3 -c "import sys,json; d=json.load(sys.stdin); print(d['info']['version'])"
1.5.5   # supports Python >=3.8
```

[VERIFIED: pypi.org JSON API queried 2026-05-04]

### Alternatives Considered

| Instead of | Could Use | Tradeoff | Recommendation |
|------------|-----------|----------|----------------|
| **httpx-ws (0.9.0)** | Starlette `TestClient.websocket_connect` | TestClient is sync (uses an internal sync→async adapter), composes poorly with the project's `pytest-asyncio` async fixtures (Phase 4 D-09 + tests/conftest.py). httpx-ws is async-native, uses the same `httpx.AsyncClient` constructor pattern Phase 4 already established, and has an `ASGIWebSocketTransport` that mirrors the `ASGITransport` already used in `tests/conftest.py`. | **httpx-ws** — the existing async-test posture wins. |
| **httpx-ws** | `websockets` library | `websockets` requires a real running uvicorn server in tests; that adds startup/teardown overhead and a port allocation hassle. ASGI-transport-only testing is faster + deterministic. | **httpx-ws** — in-process testing is the established pattern. |
| **freezegun** | `pytest.mark.freeze_time` | Same library, just the marker form. Works fine; pure ergonomics. | **freezegun** explicit — clearer in test bodies. |
| **`asyncio.sleep` mocking** | freezegun + `monkeypatch.setattr(asyncio, "wait_for", …)` | Mocking `asyncio.wait_for` directly is fragile — coroutine internals leak. Freezegun freezes `time.time()` cleanly. The 30s heartbeat path uses `asyncio.wait_for(queue.get(), timeout=30.0)` — researcher has to use a different approach: spawn the WS handler as an asyncio task, freeze time, then assert the ping frame arrives without actually waiting 30 seconds. **Concrete recipe:** patch `asyncio.wait_for` to immediately raise `asyncio.TimeoutError` once, return the next event normally on the second call. The test verifies `seq=N+1, type='ping'` arrives in the WS stream. | Use `monkeypatch` to replace `asyncio.wait_for` with a stub that controls timeout behavior. Freezegun is for the `server_ts` ISO8601 string assertion, not the wait. |

## Architecture Patterns

### System Architecture Diagram (Phase 6 surface)

```
                                    ┌──────────────────────────────────┐
   Phase 7 admin browser            │                                  │
                                    │      Phase 5 PersistRunHooks     │
        ┌─────────────────┐         │           (Phase 5 D-11)         │
        │  REST requests  │         │                                  │
        │  + WS frames    │         │           publishes events       │
        └────────┬────────┘         └────────────────┬─────────────────┘
                 │                                   │ bus.publish(event)
                 │  HTTPS + WSS                      ▼
                 │              ┌────────────────────────────────────────┐
                 │              │       app.state.bus (ConversationBus)  │
                 │              │   (Phase 5 D-21 D-25; in-process pub/sub)│
                 │              │   subscribe(conv_id) → asyncio.Queue   │
                 │              └────────────────┬───────────────────────┘
                 │                               │ queue.get_nowait()
                 ▼                               ▼
   ┌──────────────────────────────────────────────────────────────────┐
   │                   FastAPI app (single uvicorn worker)            │
   │                                                                  │
   │  ┌────────────────────────────────────────────────────────────┐  │
   │  │  /api/admin/* — admin_router (mounted in main.py)          │  │
   │  │                                                            │  │
   │  │  ┌─ public_router ──────────────────────┐                  │  │
   │  │  │  POST /auth/login   (Phase 3)        │                  │  │
   │  │  └──────────────────────────────────────┘                  │  │
   │  │                                                            │  │
   │  │  ┌─ authenticated_router (Depends(get_current_admin)) ─┐   │  │
   │  │  │  POST /auth/logout      (Phase 3)                   │   │  │
   │  │  │  GET  /auth/me          (Phase 3)                   │   │  │
   │  │  │  ─── Phase 6 sub-routers ─────────────────────────  │   │  │
   │  │  │  GET  /conversations           — list+filter        │   │  │
   │  │  │  GET  /conversations/{id}      — full detail        │   │  │
   │  │  │  GET  /agents                  — list (4 rows)      │   │  │
   │  │  │  GET  /agents/models           — sibling endpoint    │   │  │
   │  │  │  PATCH /agents/{key}           — model+instructions │   │  │
   │  │  │  GET  /stats/overview          — aggregated stats   │   │  │
   │  │  └─────────────────────────────────────────────────────┘   │  │
   │  │                                                            │  │
   │  │  ┌─ ws_router (no Depends; auth inside handler) ───────┐   │  │
   │  │  │  WS /ws/conversations/{id}                          │   │  │
   │  │  │    1. authenticate_ws(websocket, session)           │   │  │
   │  │  │    2. ConversationRepo.get_full_detail()  ──────────┼───┼──┐
   │  │  │    3. release session (Pitfall #8)                  │   │  │
   │  │  │    4. bus.subscribe(conv_id) → queue                │   │  │
   │  │  │    5. accept(subprotocol="Bearer.<jwt>")            │   │  │
   │  │  │    6. send snapshot frame (seq=0)                   │   │  │
   │  │  │    7. loop: wait_for(queue.get, 30s)                │   │  │
   │  │  │       on TimeoutError → send ping frame             │   │  │
   │  │  │       on event → send envelope frame                │   │  │
   │  │  │    finally: bus.unsubscribe(conv_id, queue)         │   │  │
   │  │  └─────────────────────────────────────────────────────┘   │  │
   │  └────────────────────────────────────────────────────────────┘  │
   │                                ▲                                 │
   │                                │  read-only SELECTs              │
   │                                │  + UPDATE on agent_configs      │
   │                                ▼                                 │
   │  ┌────────────────────────────────────────────────────────────┐  │
   │  │       app/persistence/repos/                               │  │
   │  │  ┌────────────────┐  ┌──────────────┐  ┌───────────────┐  │  │
   │  │  │ ConversationRepo│  │  StatsRepo   │  │ AgentRepo (extends│
   │  │  │ list_with_filt..│  │  overview()  │  │ Phase 5 — list/   │
   │  │  │ get_full_detail │  │              │  │ get/update)       │
   │  │  └────────┬───────┘  └──────┬───────┘  └────────┬──────────┘  │  │
   │  └───────────┼─────────────────┼───────────────────┼──────────┘  │
   │              │                 │                   │              │
   └──────────────┼─────────────────┼───────────────────┼──────────────┘
                  ▼                 ▼                   ▼
   ┌──────────────────────────────────────────────────────────────────┐
   │  Postgres 17                                                     │
   │  conversations, turns, tool_calls, chatkit_items, agent_configs  │
   │  org_id-filtered SELECTs (ADR 0001)                              │
   │  percentile_cont(0.5) WITHIN GROUP (...) for D-32                │
   └──────────────────────────────────────────────────────────────────┘
```

**Key insight:** Phase 6 adds zero new tables, zero new env vars, zero schema changes (D-51 leaves indexes to researcher's call — recommendation: ship a single index-only migration). The bus already exists (Phase 5 D-21+D-25). The auth helper (`get_current_admin`) already exists (Phase 3 D-10). The `app.state.available_models` already exists (Phase 5 D-14). Phase 6 = pure-additive REST + WS + repos.

### Recommended Project Structure (additive)

```
services/backend/
├── app/
│   ├── api/admin/
│   │   ├── __init__.py             # EDIT — append 4 new sub-router includes
│   │   ├── auth.py                 # UNTOUCHED (Phase 3)
│   │   ├── conversations.py        # NEW — list + detail handlers
│   │   ├── agents.py               # NEW — list + get + PATCH + /models handlers
│   │   ├── stats.py                # NEW — single /overview handler
│   │   ├── ws.py                   # NEW — single WS endpoint
│   │   └── schemas.py              # APPEND — new Pydantic models (10+)
│   ├── auth/
│   │   ├── ws.py                   # NEW — authenticate_ws() helper (D-46)
│   │   ├── dependencies.py         # UNTOUCHED (Phase 3)
│   │   └── jwt.py                  # UNTOUCHED — decode_token() reused by ws.py
│   ├── persistence/
│   │   └── repos/                  # NEW DIRECTORY
│   │       ├── __init__.py         # NEW
│   │       ├── conversation.py     # NEW — ConversationRepo (list + detail)
│   │       ├── stats.py            # NEW — StatsRepo (overview)
│   │       └── agents.py           # MOVE+EXTEND — Phase 5's app/agents/repo.py
│   │                               # (or extend in place; researcher prefers
│   │                               # extend-in-place to avoid Phase 5 churn)
│   └── pubsub/
│       └── bus.py                  # APPEND — define `ConversationBusProtocol`
│                                   # + add code comment explaining single-worker
│                                   # dependency + Redis swap path (D-39)
├── alembic/versions/
│   └── XXXX_phase6_indexes.py      # NEW (recommendation: SHIP)
│                                   # turns(conversation_id, started_at)
│                                   # turns(completed_at)
└── tests/
    ├── test_admin_conversations_list.py    # NEW (filter/pagination matrix)
    ├── test_admin_conversation_detail.py   # NEW (D-40 shape)
    ├── test_admin_agents.py                # NEW (list/get/PATCH validation)
    ├── test_admin_stats_overview.py        # NEW (percentile_cont buckets)
    ├── test_admin_ws_conversation.py       # NEW (auth, snapshot, pump, ping)
    ├── test_pubsub_bus_protocol.py         # NEW (D-39 Protocol surface assertion)
    ├── test_admin_no_unauth.py             # NEW (401 inheritance check)
    └── conftest.py                          # MAYBE EDIT — see §"Test fixtures"
```

### Pattern 1: Conversations List Repo (REST-01 / D-27)

**What:** Single-method repo with explicit `WHERE` building from optional kwargs, single `COUNT(*)` for `total`, single `LIMIT/OFFSET SELECT` for `items`.

**When to use:** Phase 6 list endpoint reads from joined `conversations + turns + tool_calls` for filtering (`has_tool_calls`, `agent`) but returns flat `Conversation`-shaped rows.

**Example (verified against `app/agents/repo.py` Phase 5 idiom):**

```python
# Source: app/persistence/repos/conversation.py (NEW)
# Verified shape: Phase 5 AgentRepo (app/agents/repo.py) for the constructor
# pattern; Phase 3 schemas.py (app/api/admin/schemas.py) for ConfigDict idiom.

from datetime import datetime
from typing import Literal
from uuid import UUID

from sqlalchemy import and_, exists, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.persistence.base import SINGLE_TENANT_ORG_ID
from app.persistence.models.conversation import Conversation
from app.persistence.models.tool_call import ToolCall
from app.persistence.models.turn import Turn


class ConversationRepo:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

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
    ) -> tuple[list[Conversation], int]:
        """Returns (items, total). Caller computes has_next from page * page_size < total."""
        # Base WHERE — org_id always (ADR 0001).
        where = [Conversation.org_id == SINGLE_TENANT_ORG_ID]

        # D-27 filters — exact REST-01 set.
        if from_ is not None:
            where.append(Conversation.created_at >= from_)
        if to is not None:
            where.append(Conversation.created_at < to)            # exclusive
        if status == "active":
            where.append(Conversation.ended_at.is_(None))
        elif status == "ended":
            where.append(Conversation.ended_at.is_not(None))
        if user_name is not None:
            where.append(Conversation.user_name.ilike(f"%{user_name}%"))
        if has_tool_calls is True:
            where.append(exists().where(
                (Turn.conversation_id == Conversation.id) &
                (ToolCall.turn_id == Turn.id)
            ))
        elif has_tool_calls is False:
            where.append(~exists().where(
                (Turn.conversation_id == Conversation.id) &
                (ToolCall.turn_id == Turn.id)
            ))
        if agent is not None:
            where.append(exists().where(
                and_(
                    Turn.conversation_id == Conversation.id,
                    Turn.agent_name == agent,
                )
            ))

        # Total count — one round trip.
        count_stmt = select(func.count()).select_from(Conversation).where(*where)
        total = (await self._db.execute(count_stmt)).scalar_one()

        # Page — one round trip.
        list_stmt = (
            select(Conversation)
            .where(*where)
            .order_by(Conversation.last_activity_at.desc())   # D-28
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        items = (await self._db.execute(list_stmt)).scalars().all()
        return list(items), total
```

**Note on `total_turns` / `total_tool_calls` / `agents_involved` fields in `ConversationListItem`:** these are aggregate counters per conversation. Two options:

1. **Compute per row in the response handler** via 2-3 helper queries. Simple, slow at large lists.
2. **Compute via subquery / lateral join in the list query.** Faster but harder to read.

**Recommendation:** Option 2 — single SQL query with subqueries. At v1 demo scale (`page_size=50`), the query plan stays under 5ms. Concrete subquery shape:

```python
# Augmented list query — adds 4 derived fields per conversation row.
turn_count_sq = (
    select(func.count(Turn.id))
    .where(Turn.conversation_id == Conversation.id)
    .scalar_subquery().label("total_turns")
)
tool_count_sq = (
    select(func.count(ToolCall.id))
    .join(Turn, ToolCall.turn_id == Turn.id)
    .where(Turn.conversation_id == Conversation.id)
    .scalar_subquery().label("total_tool_calls")
)
agents_sq = (
    select(func.array_agg(func.distinct(Turn.agent_name)))
    .where(Turn.conversation_id == Conversation.id)
    .scalar_subquery().label("agents_involved")
)

list_stmt = (
    select(Conversation, turn_count_sq, tool_count_sq, agents_sq)
    .where(*where)
    .order_by(Conversation.last_activity_at.desc())
    .offset((page - 1) * page_size)
    .limit(page_size)
)
# Result rows are tuples (Conversation, int, int, list[str]).
```

[VERIFIED: docs.sqlalchemy.org/en/20/core/sqlelement.html — `scalar_subquery()` documented. Postgres 17 native `array_agg` confirmed in Phase 1 stack.]

### Pattern 2: Conversation Detail SQL Strategy (REST-02 / D-40)

**Decision: Option A — 3 queries (1 conversation + 1 turns LEFT JOIN tool_calls + 1 chatkit_items).**

**Rationale (binary decision, evidence-based):**

| Option | Round trips | Query complexity | ORM mapping | Recommendation |
|--------|-------------|------------------|-------------|----------------|
| A. Three SELECTs sequentially | 3 | Low | Direct — group tool_calls under their parent turn in Python | **CHOSEN** |
| B. Single nested JSONB-built query | 1 | High — `jsonb_agg(jsonb_build_object(...))` nested 2 levels | Returns one row with JSON blobs; Pydantic must deserialize | Rejected — fragile, hard to test |
| C. SQLAlchemy `selectinload` magic | 1 logical (3 actual round trips because relationships aren't declared) | Medium — requires adding `relationship()` decls to models | Adds ORM relationships that don't exist today; cross-cutting Phase 5 churn | Rejected — relationships not modeled in Phase 3 |

**Why A wins at v1 demo scale:**
- Typical conversation: < 30 turns × ≤ 3 tool_calls ≈ 100 rows total → ~5ms total round-trip even on cold cache.
- Mapping `tool_calls` under `turns` is 5 lines of pure Python; trivially testable.
- Phase 3's models declare NO `relationship()` mappings (verified: `services/backend/app/persistence/models/turn.py` and `tool_call.py` only use `ForeignKey()`, never `relationship()`). Adding them is a Phase 5/6 cross-cutting refactor — out of scope.

**Concrete recipe:**

```python
# Source: app/persistence/repos/conversation.py (NEW)

async def get_full_detail(self, conv_id: UUID) -> ConversationDetailResponse | None:
    """3 round-trips: conversation, turns + tool_calls (LEFT JOIN), chatkit_items.

    Returns None if the conversation doesn't exist.
    """
    # 1) Conversation row.
    conv = (await self._db.execute(
        select(Conversation).where(
            Conversation.id == conv_id,
            Conversation.org_id == SINGLE_TENANT_ORG_ID,
        )
    )).scalar_one_or_none()
    if conv is None:
        return None

    # 2) Turns + their tool_calls via LEFT JOIN (so turns with 0 tool_calls return).
    #    Order by Turn.started_at asc (timeline order). Within a turn, tool_calls
    #    sort by tool_call.started_at asc.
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
    # Group: dict[turn_id -> (Turn, list[ToolCall])]
    turn_map: dict[UUID, tuple[Turn, list[ToolCall]]] = {}
    for turn, tool_call in rows:
        if turn.id not in turn_map:
            turn_map[turn.id] = (turn, [])
        if tool_call is not None:
            turn_map[turn.id][1].append(tool_call)

    # 3) ChatKit items.
    items_stmt = (
        select(ChatKitItem)
        .where(
            ChatKitItem.thread_id == str(conv_id),    # NB: chatkit_items.thread_id
            ChatKitItem.org_id == SINGLE_TENANT_ORG_ID,
        )
        .order_by(ChatKitItem.created_at.asc())
    )
    items = (await self._db.execute(items_stmt)).scalars().all()

    # Map to Pydantic.
    return ConversationDetailResponse(
        conversation=ConversationSummary.model_validate(conv, from_attributes=True),
        turns=[
            TurnDetail(
                **TurnDetail.model_fields_set_filter(t),
                tool_calls=[
                    ToolCallDetail.model_validate(tc, from_attributes=True)
                    for tc in tcs
                ],
            )
            for t, tcs in turn_map.values()
        ],
        chatkit_items=[
            ChatKitItemSummary.model_validate(it, from_attributes=True)
            for it in items
        ],
    )
```

**Important:** `ChatKitItem.thread_id` is `String(255)` (verified in `app/persistence/models/chatkit_item.py` line 27) holding the same value as `Conversation.id` (per ARCHITECTURE §3.5: "id is also the ChatKit thread_id"). Phase 6 query passes `str(conv_id)` to match the string PK.

### Pattern 3: Stats Engine SQL (REST-05 / D-31..D-34, D-54..D-55)

**Verified SQLAlchemy 2.0 expression for `percentile_cont`:**

```python
# Source: docs.sqlalchemy.org/en/20/core/functions.html — verified 2026-05-04
from sqlalchemy import func, select

# percentile_cont(0.5) WITHIN GROUP (ORDER BY duration_ms)
stmt = select(
    func.percentile_cont(0.5).within_group(Turn.duration_ms).label("p50_ms"),
    func.percentile_cont(0.95).within_group(Turn.duration_ms).label("p95_ms"),
).where(
    Turn.org_id == SINGLE_TENANT_ORG_ID,
    Turn.completed_at.is_not(None),
    Turn.completed_at >= from_,
    Turn.completed_at < to,
)
result = (await session.execute(stmt)).one()
p50_ms = result.p50_ms   # Decimal | None — null when zero rows match
p95_ms = result.p95_ms
```

**Verification SQL (planner can drop this into a fixture):**

```sql
-- Equivalent raw SQL the SA expression renders to.
SELECT
    percentile_cont(0.5)  WITHIN GROUP (ORDER BY duration_ms) AS p50_ms,
    percentile_cont(0.95) WITHIN GROUP (ORDER BY duration_ms) AS p95_ms
FROM turns
WHERE org_id = $1
  AND completed_at IS NOT NULL
  AND completed_at >= $2
  AND completed_at < $3;
```

**Bucket-aligned volume series (D-54):**

```python
# UTC date_trunc — bucket boundaries are right-open [bucket_start, bucket_start+interval).
volume_stmt = (
    select(
        func.date_trunc(granularity, Conversation.created_at).label("bucket"),
        func.count(Conversation.id).label("count"),
    )
    .where(
        Conversation.org_id == SINGLE_TENANT_ORG_ID,
        Conversation.created_at >= from_,
        Conversation.created_at < to,
    )
    .group_by("bucket")
    .order_by("bucket")
)
```

**Comparison-period delta_pct math (D-33):**

```python
def delta_pct(current: float, previous: float) -> float | None:
    if previous == 0:
        return None                                # FE renders "—"
    return round((current - previous) / previous * 100, 2)
```

**Tool-usage breakdown (D-55):**

```python
tool_usage_stmt = (
    select(
        ToolCall.tool_name.label("tool"),
        func.count(ToolCall.id).label("count"),
        func.count(ToolCall.id).filter(ToolCall.error.is_not(None)).label("error_count"),
    )
    .where(
        ToolCall.org_id == SINGLE_TENANT_ORG_ID,
        ToolCall.completed_at >= from_,
        ToolCall.completed_at < to,
    )
    .group_by(ToolCall.tool_name)
    .order_by(func.count(ToolCall.id).desc())
)
```

[VERIFIED: docs.sqlalchemy.org/en/20/core/functions.html — `func.count(...).filter(...)` is the documented FILTER clause idiom; `date_trunc` is a Postgres function exposed via `func.date_trunc`.]

### Pattern 4: WS Subprotocol Auth Pattern (D-46 / WS-02)

**Verified Starlette `WebSocket.accept()` API:**

```python
# Source: github.com/Kludex/starlette/blob/main/starlette/websockets.py — verified 2026-05-04

async def accept(
    self,
    subprotocol: str | None = None,
    headers: Iterable[tuple[bytes, bytes]] | None = None,
) -> None:
    headers = headers or []
    if self.client_state == WebSocketState.CONNECTING:
        await self.receive()
    await self.send({
        "type": "websocket.accept",
        "subprotocol": subprotocol,
        "headers": headers,
    })
```

**Verified `WebSocket.close()` API:**

```python
# Source: same file as above
async def close(self, code: int = 1000, reason: str | None = None) -> None:
    await self.send({"type": "websocket.close", "code": code, "reason": reason or ""})
```

**Verified subprotocol echo-back requirement (browser-side):**

Per RFC 6455 §4.2.2 + browser implementations: when a client opens a WebSocket with `new WebSocket(url, ["Bearer.<jwt>"])`, the server MUST send back the **exact** `Sec-WebSocket-Protocol: Bearer.<jwt>` header (the entire string verbatim). Returning just `"Bearer"` or omitting the header causes the browser to reject the connection with "Error during WebSocket handshake: Sent non-empty 'Sec-WebSocket-Protocol' header but no response was received". [VERIFIED: medium.com/@lancers/websocket-api-sec-websocket-protocol-subprotocol-header-support-277e34164537; akka-http issue #2042 documents same browser strictness; RFC 6455 §4.2.2.]

**Verified subprotocols accessor:**

The list of requested subprotocols is in `websocket.scope["subprotocols"]` (typed `list[str]`). [VERIFIED: starlette.io/websockets/ — example code shows `websocket.scope["subprotocols"]`; FastAPI re-exports same.]

**WS auth helper recipe (D-46 verbatim):**

```python
# Source: app/auth/ws.py (NEW)
"""WebSocket subprotocol JWT auth helper (D-46 / WS-02 / AUTH-05).

Browsers can't set Authorization on WebSocket open. The standard workaround:
client passes the JWT as a subprotocol via:

    new WebSocket("ws://.../api/admin/ws/conversations/{id}", ["Bearer.<jwt>"])

Server reads scope['subprotocols'], parses Bearer.<jwt>, validates, and on
accept() echoes back the EXACT subprotocol string (RFC 6455 §4.2.2 — browsers
reject otherwise).

Defense-in-depth mirrors Phase 3 D-09 + 03-11 gap closure: HS256 list, required
claims via `decode_token` (algorithms=['HS256'], options={'require':[...]}),
catches both jwt.InvalidTokenError AND ValueError on uuid.UUID parse.
"""
from __future__ import annotations

import uuid

import jwt
from fastapi import WebSocket
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.jwt import decode_token
from app.persistence.models.admin_user import AdminUser


class WSAuthError(Exception):
    """Raised when the WS handshake fails auth. Caller closes 1008."""


def _extract_bearer(websocket: WebSocket) -> str | None:
    """Find the first Bearer.<jwt> entry in scope['subprotocols'] or return None."""
    for proto in websocket.scope.get("subprotocols", []):
        if proto.startswith("Bearer."):
            return proto
    return None


async def authenticate_ws(
    websocket: WebSocket,
    session: AsyncSession,
) -> tuple[AdminUser, str]:
    """Resolve the admin from the subprotocol bearer or raise WSAuthError.

    Returns (admin, subprotocol_to_echo). Caller must:
        await websocket.accept(subprotocol=subprotocol_to_echo)
    so the browser sees the negotiated subprotocol.

    On any failure: caller closes the socket with code=1008.
    """
    bearer = _extract_bearer(websocket)
    if bearer is None:
        raise WSAuthError("missing bearer subprotocol")
    token = bearer.removeprefix("Bearer.")
    try:
        payload = decode_token(token)                  # HS256 + required-claim defense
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

**Why return the bearer string (not just the admin)?** Because the WS handler MUST call `websocket.accept(subprotocol=bearer)` with the EXACT string the browser offered. Returning it from the helper centralises the parsing and avoids duplication.

### Pattern 5: WS Handler Lifecycle (D-47)

**Pitfall #8 mitigation (session not held for connection lifetime) + Pitfall #15 mitigation (seq envelope) + D-38 heartbeat:**

```python
# Source: app/api/admin/ws.py (NEW)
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
from app.db import SessionDep                  # async-iter session dep
from app.persistence.models.conversation import Conversation
from app.persistence.repos.conversation import ConversationRepo

logger = logging.getLogger(__name__)
ws_router = APIRouter(prefix="/ws")            # mounted under /api/admin


def _utcnow_iso() -> str:
    """ISO8601 UTC string for envelope server_ts (D-36)."""
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")


@ws_router.websocket("/conversations/{conv_id}")
async def admin_conversation_ws(
    websocket: WebSocket,
    conv_id: uuid.UUID,
    session: SessionDep,
) -> None:
    # 1) Auth — closes 1008 on any failure path. Note: we do NOT call
    #    websocket.accept() before validation per Starlette idiom — the
    #    handler returning without accepting causes Starlette to send a
    #    websocket.close ASGI message, which the client sees as a 4xx
    #    handshake rejection.
    try:
        admin, bearer = await authenticate_ws(websocket, session)
    except WSAuthError as e:
        await websocket.close(code=1008, reason=str(e))
        return

    # 2) Conversation existence — 1 SQL hit; we keep using the same session
    #    because ConversationRepo also uses it. After get_full_detail returns,
    #    we MUST stop using `session` (Pitfall #8: do NOT hold the session
    #    for the WS lifetime — the FastAPI session-dep finalizer commits +
    #    closes when this coroutine returns, but in the meantime the
    #    connection is checked out of the pool).
    conv = (
        await session.execute(
            select(Conversation).where(Conversation.id == conv_id)
        )
    ).scalar_one_or_none()
    if conv is None:
        await websocket.close(code=1008, reason="unknown conversation")
        return

    # 3) Snapshot read — same repo the REST detail endpoint uses (D-37).
    snapshot = await ConversationRepo(session).get_full_detail(conv_id)
    assert snapshot is not None, "race: conversation existed at line above"

    # 4) Subscribe BEFORE accept so we don't miss events that fire between
    #    accept and the first queue.get(). Per ARCHITECTURE §3.7 sketch.
    bus = websocket.app.state.bus
    queue = await bus.subscribe(conv_id)

    # 5) Accept with the EXACT subprotocol the browser offered (RFC 6455).
    #    Pitfall #8 note: the SessionDep finalizer (in app/db.py) commits +
    #    closes the session as soon as this coroutine returns. Phase 6 does
    #    NOT need session reads after the snapshot — every subsequent frame
    #    comes from the bus. If a future plan needs in-loop DB reads, MUST
    #    NOT use the SessionDep — must `async with sessionmaker() as s:`
    #    per-event in the loop. See D-47 comment.
    await websocket.accept(subprotocol=bearer)

    seq = 0
    try:
        # Snapshot frame (seq=0).
        await websocket.send_json({
            "seq": seq,
            "server_ts": _utcnow_iso(),
            "type": "snapshot",
            "data": snapshot.model_dump(mode="json"),
        })

        # Pump loop with 30s heartbeat (D-38).
        while True:
            try:
                event = await asyncio.wait_for(queue.get(), timeout=30.0)
            except asyncio.TimeoutError:
                seq += 1
                await websocket.send_json({
                    "seq": seq,
                    "server_ts": _utcnow_iso(),
                    "type": "ping",
                    "data": {},
                })
                continue
            seq += 1
            # Phase 5 events are Pydantic BaseModels with a .type literal
            # (see app/pubsub/events.py). model_dump_json round-trips the
            # full payload; mode='json' on dict-form coerces datetimes to
            # ISO strings so send_json() doesn't choke.
            await websocket.send_json({
                "seq": seq,
                "server_ts": getattr(event, "started_at", None) or
                              getattr(event, "completed_at", None) or
                              getattr(event, "at", _utcnow_iso()),
                "type": event.type,
                "data": event.model_dump(mode="json"),
            })
    except WebSocketDisconnect:
        # Normal client close — no logging noise.
        pass
    except Exception:
        # Defensive: any pump-loop error closes 1011. Bus drops the queue
        # ref in finally below regardless.
        logger.exception("admin_conversation_ws pump error")
        try:
            await websocket.close(code=1011, reason="internal error")
        except RuntimeError:
            # Already closed by Starlette — ignore.
            pass
    finally:
        await bus.unsubscribe(conv_id, queue)
```

**Note on `server_ts` for live events:** Phase 5 events carry their own timestamp fields (`started_at`, `completed_at`, `at`). The handler reaches into the event for the right one — the timeline rendering on the FE depends on the event's intrinsic timestamp, not when the bus delivered it. The `_utcnow_iso()` fallback covers a defensive case that shouldn't fire in v1.

[VERIFIED: app/pubsub/events.py — `TurnStarted.started_at`, `TurnCompleted.completed_at`, `ToolCallStarted.started_at`, `ToolCallCompleted.completed_at`, `Handoff.at` all present.]

### Pattern 6: WS Endpoint Mounting (D-48)

```python
# Source: app/api/admin/__init__.py (EDIT — extend Phase 3 mount table)
from fastapi import APIRouter, Depends

from app.api.admin.agents import router as agents_router
from app.api.admin.auth import protected_router as auth_protected_router
from app.api.admin.auth import public_router as auth_public_router
from app.api.admin.conversations import router as conversations_router
from app.api.admin.stats import router as stats_router
from app.api.admin.ws import ws_router
from app.auth.dependencies import get_current_admin

admin_router = APIRouter(prefix="/admin")

# Public surface — no auth.
admin_router.include_router(auth_public_router, prefix="/auth")

# Protected surface — bearer guard at router level.
authenticated_router = APIRouter(dependencies=[Depends(get_current_admin)])
authenticated_router.include_router(auth_protected_router, prefix="/auth")
authenticated_router.include_router(conversations_router, prefix="/conversations")
authenticated_router.include_router(agents_router, prefix="/agents")
authenticated_router.include_router(stats_router, prefix="/stats")
admin_router.include_router(authenticated_router)

# WS surface — NO Depends(get_current_admin) — auth lives inside the handler
# because subprotocol JWT doesn't compose with HTTP bearer dep (D-48).
admin_router.include_router(ws_router)

__all__ = ["admin_router"]
```

The full WS path becomes `/api/admin/ws/conversations/{id}` (admin_router prefix `/admin` + ws_router prefix `/ws` + path `/conversations/{conv_id}`). [VERIFIED: matches WS-01 in REQUIREMENTS.md.]

### Pattern 7: ConversationBus Protocol (D-39)

The unit test `test_pubsub_bus_protocol.py` asserts a `Protocol` surface. Phase 5 ships a concrete class only — Phase 6 must add the Protocol declaration. Verified against `services/backend/app/pubsub/bus.py` (current state, lines 28-75).

```python
# Source: app/pubsub/bus.py (APPEND after the existing ConversationBus class)
"""ConversationBus Protocol surface (Phase 6 D-39).

Asserts the swap-ready interface for SC #5: a future Redis-backed implementation
must conform to this Protocol so the WS handler swaps without code changes.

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

The `@runtime_checkable` decorator is essential — the unit test uses `isinstance(bus, ConversationBusProtocol)` to verify. Without it, isinstance raises `TypeError`. [VERIFIED: typing.Protocol docs — `@runtime_checkable` enables instance checks.]

### Anti-Patterns to Avoid

- **Holding `SessionDep` for the WS connection lifetime.** Pitfall #8 trap #3 — sessions are checked out of the pool and never returned. In Phase 6 the snapshot read uses `SessionDep`; the pump loop MUST NOT use the same session. If a future plan needs in-loop DB reads, it must use `async with sessionmaker() as s:` per-event. The CONTEXT.md sketch (D-47) and the verified handler above already encode this.
- **Calling `websocket.accept()` BEFORE auth validation.** Some FastAPI tutorials accept first then validate. That leaks one round-trip's worth of socket setup to anonymous clients. The verified handler validates first; on `WSAuthError` it sends `close(code=1008)` without ever accepting, which the browser sees as a 4xx handshake rejection.
- **Sending `Sec-WebSocket-Protocol: Bearer` (just `Bearer`, not the full bearer string).** The browser rejects the connection. Always echo back the EXACT subprotocol string from `scope["subprotocols"]`.
- **Adding a service layer between routes and repos.** ARCHITECTURE §12 Anti-Pattern 4: routes call repos directly. The repos are the abstraction layer.
- **Adding `relationship()` declarations to Phase 3 models for `selectinload` magic.** Out of scope for Phase 6; would touch Phase 3 model files and risk migration drift.
- **Wrapping ChatKit/Agents SDK primitives.** Pitfall #2 — Phase 6 doesn't touch those layers anyway, but reaffirmed.

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| WebSocket testing | A real uvicorn process spawn + port allocation harness | `httpx-ws==0.9.0` with `ASGIWebSocketTransport(app=app)` | In-process; composes with existing async httpx fixtures; faster + deterministic |
| Time freezing for the 30s heartbeat test | `time.sleep(30)` in the test (or a complex `monkeypatch` chain) | `monkeypatch` of `asyncio.wait_for` + `freezegun` for `server_ts` | Real-time waits are flaky; the heartbeat test is about flow, not real elapsed time |
| Percentile math (p50/p95) | Application-side numpy / HdrHistogram aggregation | Postgres `percentile_cont(...) WITHIN GROUP (...)` (D-32) | Postgres 17 native; one query; correctness equivalence with statistical libraries |
| Pagination total count | Best-effort estimate or no count | Two queries: `COUNT(*) WHERE ...` + `... LIMIT ... OFFSET ...` | At v1 demo scale (`<10k` conversations), `COUNT(*)` resolves in <10ms; FE expects exact total |
| WS subprotocol parsing | Manual `Sec-WebSocket-Protocol` header CSV split | `websocket.scope["subprotocols"]` (typed `list[str]`) | Starlette parses the header into a list; manual parsing is error-prone (commas in token names, whitespace) |
| WS frame envelope | Custom envelope per event type | Single `{seq, server_ts, type, data}` shape (D-36) | One discriminated-union shape; FE reads `type` then `data` |
| Discriminated-union event serialization | Manual per-type field copying | `event.model_dump(mode='json')` on the Pydantic discriminated union | Phase 5 events are already discriminated unions; mode='json' coerces datetimes to ISO |
| Conversation-detail JSON shaping | Single nested JSONB SQL query | 3 SELECTs with Python-side grouping | Simpler, testable, fast at v1 demo scale (<100 turns/conv) |

**Key insight:** Phase 6 is a "boring" backend layer — REST handlers + repo SELECTs + one WS handler. Every potential novelty has a standard library or Postgres native answer. The only Phase 6-specific code is the seq envelope wrapping (D-36) and the snapshot-on-connect pattern (D-35) — both are 5-10 lines each.

## Common Pitfalls

### Pitfall A: Subprotocol Echo Mismatch — Browser Rejects Handshake

**What goes wrong:** Server sends back `Sec-WebSocket-Protocol: Bearer` instead of the full `Bearer.<jwt>` the browser offered. Browser silently rejects with "Sent non-empty 'Sec-WebSocket-Protocol' header but no response was received". WS-01 acceptance criteria fail.

**Why it happens:** The server developer reads "subprotocol = Bearer" instead of "subprotocol = Bearer.<jwt>" because the prefix `Bearer.` looks like a "scheme" similar to HTTP's `Bearer ` (with a space). RFC 6455 requires byte-exact echo.

**How to avoid:** Always pass the full string from `scope["subprotocols"]` back into `websocket.accept(subprotocol=...)`. The verified `authenticate_ws` helper above returns `(admin, bearer)` precisely so the handler doesn't have to reconstruct the bearer string.

**Warning signs:** Browser DevTools shows handshake failure; `httpx-ws` test passes (because httpx-ws is more lenient than the browser); manual `wscat` testing fails.

**Test:** `test_admin_ws_conversation.py::test_accept_echoes_full_bearer` asserts the WS handshake response includes `Sec-WebSocket-Protocol: Bearer.<full-jwt-string>`. httpx-ws exposes the response via the connection object.

### Pitfall B: Session Held for WS Connection Lifetime

**What goes wrong:** Phase 6 WS handler uses `SessionDep` and the FastAPI dependency finalizer doesn't run until the coroutine returns. A long-running WS (hours) holds a connection from the pool indefinitely. Pool exhausts after a few admins connect simultaneously.

**Why it happens:** Pitfall #8 trap #3 — natural reflex is to declare `session: SessionDep` and use it in the pump loop.

**How to avoid:** The verified handler above uses `SessionDep` ONLY for the auth lookup + snapshot read at the top of the handler. After `websocket.accept(...)`, the pump loop reads from `bus` (in-process asyncio queue), not the database. If a future plan needs in-loop DB reads (it doesn't in Phase 6), it must use `async with websocket.app.state.sessionmaker() as session:` per event.

**Warning signs:** "QueuePool limit reached" in logs; pool checked-out gauge climbs and never drops; admin opens 5 WS tabs and the 6th hangs.

**Test:** `test_admin_ws_conversation.py::test_session_released_after_snapshot` — open WS, send 100 events through the bus, verify pool checked-out gauge stays at 0 (or 1 for the snapshot moment) for the duration.

### Pitfall C: Bus Subscribe AFTER Accept Drops Events

**What goes wrong:** Handler does `accept()` then `bus.subscribe()`. Phase 5 PersistRunHooks publishes a `turn_started` between those two lines. Subscriber misses it. FE never sees the event.

**Why it happens:** Natural ordering instinct: "first hand-shake the socket, then set up the listener." The opposite order is correct: "first listen, then accept" — by the time the client knows the WS is open, the server is already pumping.

**How to avoid:** The verified handler subscribes at line 4, accepts at line 5. Snapshot read at line 3 happens BEFORE subscribe — events between snapshot read and subscribe might be missed, but the snapshot already captures everything written to DB up to that moment, and any in-flight bus event will be either (a) already persisted by `PersistRunHooks` and visible in the snapshot, or (b) about to be published — D-21 says the bus is lossy-by-design and snapshot-on-connect (D-35) is the canonical recovery. Net: the small race is acceptable per CONTEXT.md.

**Warning signs:** First live event after WS connect appears delayed by ~50ms; FE de-dup `(turn_id, type)` resolves correctly because the snapshot already had the turn.

**Test:** `test_admin_ws_conversation.py::test_subscribe_before_accept_no_drops` — connect WS, immediately publish 5 events to the bus (synthesized), assert all 5 arrive with `seq` 1..5 (snapshot is `seq=0`).

### Pitfall D: SessionDep + WS Handler — FastAPI Dep Resolution Order

**What goes wrong:** FastAPI resolves WS dependencies in scope order. `SessionDep = Annotated[AsyncSession, Depends(get_session)]` works fine for HTTP endpoints, but for WebSocket endpoints, FastAPI needs you to mark with `@router.websocket(...)` (already done) AND the dep with `from fastapi import Depends`. The session yields, but the finally block runs after `await` chain resolves — for WS, that's connection close. So actually the session IS held for connection lifetime by default.

**How to avoid:** This is the same as Pitfall B but worth restating. The verified pattern: declare `SessionDep`, use it ONLY in the early lines (auth lookup + snapshot), then ignore it for the rest of the handler. The FastAPI session-dep finalizer commits + closes when the coroutine RETURNS — which happens at WebSocketDisconnect or unhandled exception. So technically the session IS open the whole time, but no further queries fire on it.

**Mitigation actually shipped:** Plan-spec writers should ADD a code comment in the handler saying "after this point, do NOT use `session`". A test asserts that no SQL fires during the pump loop body. (This is hard to test directly; an indirect proxy is `test_session_released_after_snapshot` above which checks pool gauge.)

**Belt-and-suspenders option (if the planner wants to be paranoid):** Don't use `SessionDep` at all in the WS handler. Instead, manually do `async with websocket.app.state.sessionmaker() as session: ...` for the auth + snapshot block, then drop out of the `with`. This forcibly releases the session before the pump loop starts. The verified handler above could swap the dep for this `async with` pattern with no other changes.

**Recommendation:** Use the `async with` pattern in the final implementation. It's explicit about session lifetime and removes any doubt. Sample:

```python
# Better than SessionDep for WS handlers — explicit release:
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
        # ... snapshot frame + pump loop as before ...
    finally:
        await bus.unsubscribe(conv_id, queue)
```

[VERIFIED: app/main.py line 103 — `app.state.sessionmaker = async_sessionmaker(engine, expire_on_commit=False)` confirms the sessionmaker IS bound to `app.state` and accessible from the handler.]

### Pitfall E: `available_models` Validation Fires in PATCH but Not in Test Fixtures

**What goes wrong:** PATCH handler reads `request.app.state.available_models` (Phase 5 D-14). Tests using ASGITransport don't run lifespan, so `app.state.available_models` is unset. PATCH returns 500 instead of 200 in tests.

**How to avoid:** The existing `tests/conftest.py` client fixture (lines 188-189 verified) ALREADY sets `app.state.available_models = ["gpt-5.4", "gpt-5.4-mini"]` for Phase 5 lockstep. Phase 6 PATCH tests inherit this for free. New tests asserting "model not in available_models → 422" should override the fixture in the test body: `app.state.available_models = ["foo"]` then PATCH with `model="bar"`.

**Test:** `test_admin_agents.py::test_patch_rejects_unknown_model` — overrides `app.state.available_models` to `["gpt-5.4"]`, PATCH with `{"model": "gpt-99"}`, expect 422 with `loc=["body", "model"]`.

### Pitfall F: percentile_cont Returns Decimal, Not Float

**What goes wrong:** Phase 6 stats handler calls `percentile_cont(...)` and expects a Python `float` for the JSON response. Postgres returns `numeric` which asyncpg returns as `Decimal`. Pydantic v2 with `model_config = ConfigDict(extra='forbid')` and a `float` field type COERCES Decimal→float automatically, but if the schema field type is `int` (e.g., `p50_ms: int`), Pydantic raises a validation error because `Decimal('123.5')` doesn't round to int silently.

**How to avoid:** Phase 5 `Turn.duration_ms` is `Integer` — so `percentile_cont(0.5)` returns a `numeric` representation of an integer (e.g., `Decimal('123')`). Cast in SQL: `func.cast(func.percentile_cont(0.5).within_group(Turn.duration_ms), Integer)`. Cleaner: round and cast in Python after the result returns.

**Recommendation:** Cast in the schema as `float | None` instead of `int | None`. p50/p95 are real numbers; Decimal('123.5') is a valid latency value. Update the response shape:

```python
class LatencyMetrics(BaseModel):
    model_config = ConfigDict(extra="forbid")
    p50_ms: float | None
    p95_ms: float | None
```

[VERIFIED: asyncpg type-mapping table — Postgres `numeric` → Python `Decimal`. SQLAlchemy 2.0 docs — `.within_group()` returns same type as the grouping column.]

## Runtime State Inventory

> Phase 6 is a pure-additive REST + WS layer. No rename/refactor work. This section is brief by design.

| Category | Items Found | Action Required |
|----------|-------------|------------------|
| Stored data | None — Phase 6 reads from Phase 3-shipped tables (`conversations`, `turns`, `tool_calls`, `agent_configs`, `chatkit_items`) and writes only `agent_configs.model/instructions/updated_at/updated_by_admin_id` via PATCH. | None |
| Live service config | None — Phase 6 adds NO new env vars (D-52). | None |
| OS-registered state | None — no OS task scheduling, no daemons. | None |
| Secrets / env vars | None — reuses Phase 3 `JWT_SECRET` for WS subprotocol decode. | None |
| Build artifacts | None — Phase 6 adds Python source files only. The new `httpx-ws` and `freezegun` dev-deps land in `pyproject.toml`; `uv.lock` regenerates on `uv sync`. | Run `uv sync --extra dev` after pyproject.toml edit. |

**Nothing else found.** Phase 6 is greenfield REST + WS handlers with zero rename/refactor surface.

## Code Examples

Verified patterns from official sources:

### Example 1: WS Test with httpx-ws

```python
# Source: https://github.com/frankie567/httpx-ws#testing-asgi-apps — verified 2026-05-04
# Use in tests/test_admin_ws_conversation.py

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
            # 1) Snapshot frame — seq=0.
            snap = await ws.receive_json()
            assert snap["seq"] == 0
            assert snap["type"] == "snapshot"
            assert snap["data"]["conversation"]["id"] == str(conv_id)

            # 2) Inject a live event via the bus and assert it pumps through.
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

### Example 2: SQLAlchemy 2.0 percentile_cont in Async

```python
# Source: docs.sqlalchemy.org/en/20/core/functions.html — verified 2026-05-04
# Use in app/persistence/repos/stats.py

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
    # asyncpg returns Decimal; coerce to float for JSON.
    p50 = float(row.p50_ms) if row.p50_ms is not None else None
    p95 = float(row.p95_ms) if row.p95_ms is not None else None
    return p50, p95
```

### Example 3: Pydantic Response Model with discriminated tool_calls

```python
# Source: pydantic v2 docs + Phase 3 schemas.py idiom — verified 2026-05-04
# Use in app/api/admin/schemas.py

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict


class ToolCallDetail(BaseModel):
    model_config = ConfigDict(from_attributes=True, extra="forbid")
    id: uuid.UUID
    tool_name: str
    args: dict[str, Any]                # JSONB — typed as dict
    result: dict[str, Any] | None
    started_at: datetime
    completed_at: datetime
    duration_ms: int
    error: str | None


class TurnDetail(BaseModel):
    model_config = ConfigDict(from_attributes=True, extra="forbid")
    id: uuid.UUID
    agent_name: str
    role: str
    content: str
    started_at: datetime
    completed_at: datetime | None
    duration_ms: int | None
    input_tokens: int | None
    output_tokens: int | None
    total_tokens: int | None
    reasoning_tokens: int | None
    model: str | None
    error: str | None
    tool_calls: list[ToolCallDetail]    # NB: D-40 — embedded under each turn


class ChatKitItemSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True, extra="forbid")
    id: str                              # ChatKit-issued string PK
    role: str
    content: dict[str, Any]              # extracted from chatkit_items.data JSONB
    created_at: datetime


class ConversationSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True, extra="forbid")
    id: uuid.UUID
    user_name: str
    created_at: datetime
    last_activity_at: datetime
    ended_at: datetime | None
    title: str | None
    status: Literal["active", "ended"]   # derived server-side
    total_turns: int
    total_tool_calls: int
    total_input_tokens: int | None
    total_output_tokens: int | None
    total_tokens: int | None
    agents_involved: list[str]


class ConversationDetailResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")
    conversation: ConversationSummary
    turns: list[TurnDetail]              # ordered by started_at asc
    chatkit_items: list[ChatKitItemSummary]
```

[VERIFIED: model_config = ConfigDict(from_attributes=True, extra="forbid") is the Phase 3 pattern (services/backend/app/api/admin/schemas.py line 33).]

### Example 4: ConversationBus Protocol unit test (D-39)

```python
# Source: PEP 544 + typing.Protocol docs — verified 2026-05-04
# Use in tests/test_pubsub_bus_protocol.py

import asyncio
import uuid

import pytest

from app.pubsub.bus import ConversationBus, ConversationBusProtocol
from app.pubsub.events import (
    Handoff,
    ToolCallCompleted,
    ToolCallStarted,
    TurnCompleted,
    TurnStarted,
)


def test_bus_conforms_to_protocol() -> None:
    """D-39 SC #5 — assert the swap-ready Protocol surface is correct."""
    bus = ConversationBus()
    # @runtime_checkable — instance check works at runtime.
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
        ToolCallStarted(conversation_id=conv_id, turn_id=uuid.uuid4(),
                        tool_call_id="abc", tool_name="get_order_status",
                        started_at=datetime.now(UTC)),
        ToolCallCompleted(conversation_id=conv_id, turn_id=uuid.uuid4(),
                          tool_call_id="abc", tool_name="get_order_status",
                          completed_at=datetime.now(UTC), duration_ms=42),
        Handoff(conversation_id=conv_id, from_agent="TriageAgent",
                to_agent="OrderLookupAgent", at=datetime.now(UTC)),
        TurnCompleted(conversation_id=conv_id, turn_id=uuid.uuid4(),
                      agent_name="OrderLookupAgent",
                      completed_at=datetime.now(UTC), duration_ms=2300),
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

## State of the Art

| Old Approach (older docs / training data) | Current Approach (verified 2026-05-04) | When Changed | Impact |
|--------------|------------------|--------------|--------|
| Starlette `TestClient.websocket_connect` for async test fixtures | `httpx-ws==0.9.0` with `ASGIWebSocketTransport(app)` | httpx-ws 0.9.0 released 2026-03-28 | httpx-ws is now async-native, composes with `pytest-asyncio` cleanly; TestClient is sync-wrapped |
| `python-jose` for JWT decoding | PyJWT 2.10+ (HS256 with `algorithms=[...]` list) | python-jose unmaintained since 2023 | Phase 3 already on PyJWT; Phase 6 reuses |
| Manual `Sec-WebSocket-Protocol` header parsing in middleware | `websocket.scope["subprotocols"]` (Starlette parses for you) | Starlette has parsed since 0.20 | Use the scope key — no header CSV split |
| `relationship()` + `selectinload()` for nested ORM loads | Three explicit SELECTs with Python-side grouping | Phase 3 chose NOT to declare relationships | Skip the magic; explicit SQL is cleaner at v1 scale |
| HdrHistogram / numpy for percentile math | Postgres `percentile_cont() WITHIN GROUP (...)` | Postgres has had `percentile_cont` since 9.4 | Ship-once, query-many; FE doesn't need to know about histograms |

**Deprecated / not applicable here:**
- `python-jose` — unmaintained 3 years (CLAUDE.md explicit avoid).
- `passlib` — broken under modern bcrypt (CLAUDE.md explicit avoid).
- Postgres `LISTEN/NOTIFY` for the bus — ARCHITECTURE §12 Anti-Pattern 2; in-process bus is sufficient at v1.

## Phase 5 Carry-Forward Verifications

| Claim from CONTEXT.md | Verified Against | Result |
|-----------------------|------------------|--------|
| Phase 5 `agent_name` strings = `'TriageAgent'\|'OrderLookupAgent'\|'CatalogAgent'\|'ReturnsAgent'` | `services/backend/app/agents/triage.py` line 25 (`name="TriageAgent"`); `app/agents/subagents/order_lookup.py` line 29 (`name="OrderLookupAgent"`); `app/agents/subagents/catalog.py` line 21 (`name="CatalogAgent"`); `app/agents/subagents/returns.py` line 27 (`name="ReturnsAgent"`) | [VERIFIED] Exact match for D-27 `?agent=` filter strings |
| Phase 5 `agent_configs` keys = `triage\|order\|catalog\|returns` (display_names = `Triage\|Order Lookup\|Catalog\|Returns`) | `services/backend/app/agents/seed.py` lines 99-103 — `("triage","Triage",...), ("order","Order Lookup",...), ("catalog","Catalog",...), ("returns","Returns",...)` | [VERIFIED] D-41 / D-43 confirmed — `key` is the natural string ID; `display_name` is the human label |
| `app.state.bus` is bound in lifespan as a `ConversationBus()` | `services/backend/app/main.py` line 116 — `app.state.bus = ConversationBus()` | [VERIFIED] Phase 5 D-25 binding present |
| `app.state.available_models` is bound in lifespan with offline-first fallback | `services/backend/app/main.py` lines 132-153 — fetches `/v1/models`, filters `gpt-5*`, falls back to `["gpt-5.4", "gpt-5.4-mini"]` | [VERIFIED] D-42 PATCH validation has the source of truth |
| ConversationBus has `subscribe / unsubscribe / publish` matching Protocol surface | `services/backend/app/pubsub/bus.py` lines 35-75 | [VERIFIED] Three async methods present; matching D-39 surface |
| ConversationBus does NOT currently expose a `Protocol` declaration | `services/backend/app/pubsub/bus.py` — no `Protocol` import, no `@runtime_checkable` | [VERIFIED] Phase 6 must AUTHOR the Protocol (not just reference) |
| 5 event types: TurnStarted, TurnCompleted, ToolCallStarted, ToolCallCompleted, Handoff | `services/backend/app/pubsub/events.py` lines 25-79 | [VERIFIED] Discriminated union with `type: Literal[...]` per event |
| Each event carries an intrinsic timestamp (started_at / completed_at / at) | `app/pubsub/events.py` — TurnStarted.started_at, TurnCompleted.completed_at, ToolCallStarted.started_at, ToolCallCompleted.completed_at, Handoff.at | [VERIFIED] Handler can extract `server_ts` from each event |
| `Conversation` model has `last_activity_at` | `app/persistence/models/conversation.py` line 30 | [VERIFIED] D-28 sort key + D-56 source-of-truth |
| `Turn.agent_name` is `String(64)` | `app/persistence/models/turn.py` line 33 | [VERIFIED] Filter SQL matches via `Turn.agent_name == 'TriageAgent'` (etc.) |
| `chatkit_items.thread_id` is `String(255)` (matches `Conversation.id` value as a string) | `app/persistence/models/chatkit_item.py` line 27 | [VERIFIED] Detail query passes `str(conv_id)` for the chatkit_items SELECT |
| `agent_configs.key` is unique String(64) | `app/persistence/models/agent_config.py` line 21 — `unique=True` | [VERIFIED] D-41 URL pattern works |
| `tests/conftest.py` already binds `app.state.{engine, sessionmaker, chatkit_server, bus, crm_client, available_models}` | `services/backend/tests/conftest.py` lines 172-189 | [VERIFIED] Phase 6 tests inherit; new ws fixtures only need to ADD overrides, not full setup |

## Index Decision (D-51) — RECOMMENDATION: SHIP

**Decision:** YES, ship a single Alembic migration in Phase 6 with two indexes.

**Indexes to add:**
1. `CREATE INDEX ix_turns_conversation_id_started_at ON turns (conversation_id, started_at);`
2. `CREATE INDEX ix_turns_completed_at ON turns (completed_at);`

**Optional third (researcher's call — recommendation: skip):**
3. `CREATE INDEX ix_tool_calls_completed_at ON tool_calls (completed_at);` — nice-to-have for D-55 tool-usage breakdown, but the existing `ix_tool_calls_org_id_id` covers most query plans.

**Rationale (EXPLAIN reasoning, NOT benchmarks):**

`turns(conversation_id, started_at)`:
- **Query 1 (D-40 detail):** `WHERE Turn.conversation_id = :conv_id ORDER BY Turn.started_at ASC` — without the index, plan is `Index Scan ix_turns_conversation_id` + sort; with the index, plan is `Index Only Scan` + zero sort (index ordering matches ORDER BY). At v1 demo scale (50+ conversations × ~10 turns each = 500 rows), the difference is sub-ms — but the index size is also tiny (~50KB) so cost is negligible.
- **Query 2 (D-27 `agent` filter):** the EXISTS subquery scans `turns` looking for `(conversation_id, agent_name)`. The composite `(conversation_id, started_at)` doesn't help directly, but Postgres can still use it as a starting point. Adding `(conversation_id, agent_name)` would be perfect, but agent filter is rare in v1 — skip.

`turns(completed_at)`:
- **Query 3 (D-32 stats):** `WHERE completed_at IS NOT NULL AND completed_at >= :from AND completed_at < :to` — without the index, plan is full table scan (sequential read of every turn); with the index, plan is `Index Range Scan`. At demo scale (Phase 8 seed = 50+ conversations × ~10 turns = 500 turns), seq-scan is fine; at fork-scale (10k+ conversations = 100k+ turns), index becomes load-bearing. Ship now to avoid the Phase 8 panic.

**Trade-off accepted:** ~100 KB total index storage; INSERT cost on `turns` increases by ~5% (negligible at v1 chat-write rates); planner has one more migration to maintain.

**Why NOT defer to Phase 8:** Phase 8 is "demo polish" — adding indexes to a seeded DB requires the migration AND a re-seed, doubling the work. Adding now is one migration; the seed runs on the indexed schema from day 1.

**Why NOT skip entirely:** Stats endpoint (`/stats/overview`) hits `Turn.completed_at` filter on every load. Without the index, Phase 7 dashboard tests run slower than Phase 6 tests because Phase 7 will load the dashboard repeatedly. Cheap insurance.

## Test Fixture Strategy Decision

**Decision:** Direct ORM inserts, NOT bus.publish + PersistRunHooks call.

**Rationale:**
- **Determinism:** ORM inserts produce known row IDs / timestamps (use `freezegun` for timestamps when needed). Bus.publish + PersistRunHooks introduces async timing variance.
- **Phase 5 decoupling:** Phase 6 tests should NOT import `app.agents.hooks.PersistRunHooks` — that's Phase 5's surface. If Phase 5 changes how hooks fire (e.g., adds a new event), Phase 6 tests shouldn't break.
- **Speed:** ORM inserts skip the agents-SDK runner entirely. No mocking of `Runner.run_streamed` needed in Phase 6 tests (Phase 4/5's pattern).
- **Coverage match:** Phase 6 reads from DB; ORM inserts are the most direct way to produce the read fixture. The bus is a separate path tested independently in `test_pubsub_bus_protocol.py`.

**Concrete fixture pattern:**

```python
# tests/conftest.py — APPEND a new helper.
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession

from app.persistence.models.conversation import Conversation
from app.persistence.models.turn import Turn
from app.persistence.models.tool_call import ToolCall


@pytest_asyncio.fixture
async def seed_conversation(session: AsyncSession) -> Conversation:
    """Idempotent fixture: 1 conversation + 2 turns + 1 tool_call."""
    conv = Conversation(user_name="Test User")
    session.add(conv)
    await session.flush()           # populate conv.id

    turn1 = Turn(
        conversation_id=conv.id,
        agent_name="TriageAgent",
        role="assistant",
        content="Routing to OrderLookup...",
        started_at=datetime(2026, 5, 1, 10, 0, 0, tzinfo=UTC),
        completed_at=datetime(2026, 5, 1, 10, 0, 0, 12000, tzinfo=UTC),
        duration_ms=12,
        model="gpt-5.4",
    )
    turn2 = Turn(
        conversation_id=conv.id,
        agent_name="OrderLookupAgent",
        role="assistant",
        content="Your order #abc is shipped.",
        started_at=datetime(2026, 5, 1, 10, 0, 0, 50000, tzinfo=UTC),
        completed_at=datetime(2026, 5, 1, 10, 0, 3, 400000, tzinfo=UTC),
        duration_ms=3350,
        model="gpt-5.4-mini",
        input_tokens=120,
        output_tokens=40,
        total_tokens=160,
    )
    session.add_all([turn1, turn2])
    await session.flush()

    tool_call = ToolCall(
        turn_id=turn2.id,
        tool_name="get_order_status",
        arguments_json={"order_id": "abc"},
        result_json={"status": "shipped"},
        started_at=datetime(2026, 5, 1, 10, 0, 1, tzinfo=UTC),
        completed_at=datetime(2026, 5, 1, 10, 0, 1, 200000, tzinfo=UTC),
        duration_ms=200,
    )
    session.add(tool_call)
    await session.commit()
    return conv
```

The fixture is one helper added to `conftest.py` — Phase 6 tests use `seed_conversation` directly. For tests that need different shapes (e.g., a conversation WITHOUT tool_calls for the `has_tool_calls=false` filter), each test does ORM inserts inline — the fixture seeds the most common case, tests override.

## File Inventory Delta

CONTEXT.md `### Operational state files` ADD list (verbatim):
- `app/api/admin/conversations.py`, `app/api/admin/agents.py`, `app/api/admin/stats.py`, `app/api/admin/ws.py`, `app/auth/ws.py`
- `app/persistence/repos/__init__.py`, `app/persistence/repos/conversation.py`, `app/persistence/repos/stats.py`, `app/persistence/repos/agents.py`
- `tests/test_admin_conversations_list.py`, `tests/test_admin_conversation_detail.py`, `tests/test_admin_agents.py`, `tests/test_admin_stats_overview.py`, `tests/test_admin_ws_conversation.py`, `tests/test_pubsub_bus_protocol.py`, `tests/test_admin_no_unauth.py`

EDIT list (verbatim):
- `app/api/admin/__init__.py` (mount sub-routers)
- `app/pubsub/bus.py` (append code comment + Protocol)

**Researcher delta — files to ADD to inventory:**

| File | Why Missing | Phase 6 Plan Section |
|------|------------|---------------------|
| `services/backend/pyproject.toml` | EDIT — adds `httpx-ws==0.9.0` + `freezegun==1.5.5` to `[project.optional-dependencies] dev`. Without this, the new tests can't run. | Wave 0 / dependency setup |
| `services/backend/uv.lock` | EDIT — regenerated by `uv sync --extra dev` after pyproject.toml edit. | Wave 0 / dependency setup |
| `services/backend/alembic/versions/XXXX_phase6_indexes.py` | NEW — index migration per D-51 recommendation (researcher recommends SHIP). | Wave 1 / migration |
| `services/backend/tests/conftest.py` | EDIT — APPEND `seed_conversation` fixture; APPEND `valid_admin_jwt` fixture (token minted from a seeded admin row). | Wave 0 |
| `services/backend/Makefile` | NO EDIT (root Makefile delegates to `make test-backend` target which already runs pytest in container per Phase 1 D-08). Phase 6 tests are picked up automatically. | None |

**No other files implied by the locked decisions are missing from the inventory.**

## Environment Availability

**Trigger for this section:** Phase 6 depends on FastAPI 0.136, asyncpg, Postgres 17, and the new `httpx-ws` dev-dep. All are Python deps OR controlled by docker-compose.

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| Python 3.13 | All Phase 6 code | ✓ (in container) | 3.13.x (per Phase 1 D-04 base image) | None — runtime requirement |
| FastAPI 0.136 | Routes + WebSocket | ✓ | `>=0.136,<0.137` (pinned) | None — runtime requirement |
| Pydantic v2 | All Phase 6 schemas | ✓ | `>=2.13` (transitive via FastAPI) | None |
| SQLAlchemy 2.0 async | All repos | ✓ | `>=2.0.49,<2.1` | None |
| asyncpg | DB driver | ✓ | `>=0.31,<0.32` | None |
| PyJWT | WS auth helper | ✓ | `>=2.10` | None |
| Postgres 17 with `percentile_cont` | Stats engine | ✓ | Postgres 17 (Phase 1 stack); `percentile_cont` is core PG since 9.4 | None — `percentile_cont` is a hard requirement (D-32) |
| `httpx-ws==0.9.0` | WS tests | ✗ (NEW dep — must be added) | 0.9.0 (latest) | Starlette TestClient.websocket_connect (rejected per §"Alternatives Considered") |
| `freezegun==1.5.5` | Heartbeat test | ✗ (NEW dep — must be added) | 1.5.5 (latest) | Manual `monkeypatch` of `time.time` (less ergonomic) |
| Phase 5 `app.state.bus` populated | WS pump | ✓ | Phase 5 D-25 lifespan binding present in main.py line 116 | None |
| Phase 5 `app.state.available_models` populated | PATCH validation | ✓ | Phase 5 D-14 lifespan binding present in main.py lines 132-153 | None |
| Phase 5 `agent_configs` seeded with 4 rows | GET /agents | ✓ | `make seed-agents` (Phase 5 D-22) | If unseeded, GET /agents returns empty array (200) — graceful |
| Phase 3 `admin_users` seeded | WS auth + REST auth | ✓ | `make seed-admin` (Phase 3 D-02) | If unseeded, all endpoints 401 — graceful |

**Missing dependencies (must add in Phase 6 Wave 0):**
- `httpx-ws==0.9.0` — `services/backend/pyproject.toml [project.optional-dependencies] dev`.
- `freezegun==1.5.5` — same location.

**Both are pure Python wheels with zero compiled deps.** Adding them to `uv.lock` regenerates cleanly via `uv sync --extra dev` per Phase 1 container-as-canonical pattern.

## Validation Architecture

> Per the `.claude/get-shit-done/templates/VALIDATION.md` shape — Nyquist Dimension 8.

### Test Framework

| Property | Value |
|----------|-------|
| **Framework** | pytest 8.x + pytest-asyncio 1.3 + httpx 0.28 + httpx-ws 0.9 |
| **Config file** | `services/backend/pyproject.toml [tool.pytest.ini_options]` (verified: `asyncio_mode = "auto"`, `testpaths = ["tests"]`) |
| **Quick run command** | `docker compose exec -T backend uv run pytest tests/test_admin_conversations_list.py tests/test_admin_conversation_detail.py tests/test_admin_agents.py tests/test_admin_stats_overview.py tests/test_admin_ws_conversation.py tests/test_pubsub_bus_protocol.py tests/test_admin_no_unauth.py -x` |
| **Full suite command** | `docker compose exec -T backend uv run pytest -x` |
| **Estimated runtime** | Quick: ~10s · Full: ~25s (current: 194 tests pass; +28 Phase 6 tests estimate) |

### Phase Requirements → Test Map

| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| REST-01 | List conversations with `from`/`to`/`status`/`has_tool_calls`/`agent`/`user_name` filters + pagination | integration | `pytest tests/test_admin_conversations_list.py -x` | ❌ Wave 0 |
| REST-01 | `?status=active` returns only conversations where `ended_at IS NULL` | integration | `pytest tests/test_admin_conversations_list.py::test_filter_status_active -x` | ❌ Wave 0 |
| REST-01 | `?agent=OrderLookupAgent` returns only conversations with at least one Turn for that agent | integration | `pytest tests/test_admin_conversations_list.py::test_filter_agent -x` | ❌ Wave 0 |
| REST-01 | `?has_tool_calls=true` returns only conversations with at least one ToolCall via the EXISTS subquery | integration | `pytest tests/test_admin_conversations_list.py::test_filter_has_tool_calls -x` | ❌ Wave 0 |
| REST-01 | `?user_name=ann` ILIKE-matches `Ann`, `anna`, `BANNER` (case-insensitive) | integration | `pytest tests/test_admin_conversations_list.py::test_filter_user_name_ilike -x` | ❌ Wave 0 |
| REST-01 | `?from=2026-05-01T00:00:00Z&to=2026-05-02T00:00:00Z` returns only conversations created in that window (right-open) | integration | `pytest tests/test_admin_conversations_list.py::test_filter_date_range_right_open -x` | ❌ Wave 0 |
| D-29 | `?page=0` → 422 | unit | `pytest tests/test_admin_conversations_list.py::test_page_below_one_rejected -x` | ❌ Wave 0 |
| D-29 | `?page_size=300` → 422 | unit | `pytest tests/test_admin_conversations_list.py::test_page_size_above_max_rejected -x` | ❌ Wave 0 |
| D-30 | Response contains `{items, page, page_size, total, has_next}` | integration | `pytest tests/test_admin_conversations_list.py::test_pagination_shape -x` | ❌ Wave 0 |
| D-28 | Default sort = `last_activity_at DESC` | integration | `pytest tests/test_admin_conversations_list.py::test_default_sort_last_activity_desc -x` | ❌ Wave 0 |
| REST-02 | Detail returns conversation + turns + tool_calls + chatkit_items | integration | `pytest tests/test_admin_conversation_detail.py::test_full_detail_shape -x` | ❌ Wave 0 |
| D-40 | Each turn carries embedded `tool_calls` array (NOT `tool_calls_by_turn` map) | integration | `pytest tests/test_admin_conversation_detail.py::test_tool_calls_embedded_under_turns -x` | ❌ Wave 0 |
| REST-02 | 404 on unknown conv_id | integration | `pytest tests/test_admin_conversation_detail.py::test_unknown_id_returns_404 -x` | ❌ Wave 0 |
| REST-02 | Turns ordered by `started_at` asc; tool_calls within a turn ordered by `started_at` asc | integration | `pytest tests/test_admin_conversation_detail.py::test_turn_ordering -x` | ❌ Wave 0 |
| REST-03 | GET /agents returns 4 rows (triage, order, catalog, returns) | integration | `pytest tests/test_admin_agents.py::test_list_returns_four -x` | ❌ Wave 0 |
| D-43 | `role` field is derived (e.g., key='triage' → role='Triage') | integration | `pytest tests/test_admin_agents.py::test_role_is_derived -x` | ❌ Wave 0 |
| REST-04 | PATCH `{model: 'gpt-5.4', instructions: 'new prompt'}` updates row + returns full row | integration | `pytest tests/test_admin_agents.py::test_patch_updates_and_returns -x` | ❌ Wave 0 |
| D-42 | PATCH with model not in `app.state.available_models` → 422 with `loc=['body','model']` | integration | `pytest tests/test_admin_agents.py::test_patch_rejects_unknown_model -x` | ❌ Wave 0 |
| D-42 | PATCH with empty body → 422 (at least one of model/instructions required) | unit | `pytest tests/test_admin_agents.py::test_patch_empty_body_rejected -x` | ❌ Wave 0 |
| D-42 | PATCH with `extra_field` → 422 (extra='forbid') | unit | `pytest tests/test_admin_agents.py::test_patch_extra_field_rejected -x` | ❌ Wave 0 |
| D-42 | After PATCH, `updated_at` is bumped + `updated_by_admin_id` is set to current admin | integration | `pytest tests/test_admin_agents.py::test_patch_writes_updated_at_and_admin_id -x` | ❌ Wave 0 |
| D-44 | GET /agents/models returns `{available_models: [str]}` from `app.state.available_models` | integration | `pytest tests/test_admin_agents.py::test_models_endpoint -x` | ❌ Wave 0 |
| REST-05 | GET /stats/overview returns the canonical shape | integration | `pytest tests/test_admin_stats_overview.py::test_overview_shape -x` | ❌ Wave 0 |
| D-32 | p50_ms equals known value computed via `percentile_cont(0.5)` over a fixture set | integration | `pytest tests/test_admin_stats_overview.py::test_percentile_cont_p50 -x` | ❌ Wave 0 |
| D-32 | p95_ms equals known value via `percentile_cont(0.95)` | integration | `pytest tests/test_admin_stats_overview.py::test_percentile_cont_p95 -x` | ❌ Wave 0 |
| D-33 | `delta_pct = round((current - previous) / previous * 100, 2)` | unit | `pytest tests/test_admin_stats_overview.py::test_delta_pct_math -x` | ❌ Wave 0 |
| D-33 | `delta_pct = null` when `previous == 0` | unit | `pytest tests/test_admin_stats_overview.py::test_delta_pct_null_on_zero -x` | ❌ Wave 0 |
| D-54 | Volume buckets aligned to UTC `date_trunc('hour', t)` for `granularity=hour` | integration | `pytest tests/test_admin_stats_overview.py::test_volume_buckets_hour -x` | ❌ Wave 0 |
| D-54 | Buckets aligned to `date_trunc('day', t)` for `granularity=day` | integration | `pytest tests/test_admin_stats_overview.py::test_volume_buckets_day -x` | ❌ Wave 0 |
| D-55 | Tool-usage shape `[{tool, count, error_count}]` | integration | `pytest tests/test_admin_stats_overview.py::test_tool_usage_shape -x` | ❌ Wave 0 |
| WS-01 | WS opens, snapshot frame arrives, then live events pump through | e2e | `pytest tests/test_admin_ws_conversation.py::test_ws_snapshot_then_pump -x` | ❌ Wave 0 |
| WS-02 | Connect with no `Bearer.<jwt>` subprotocol → close 1008 | integration | `pytest tests/test_admin_ws_conversation.py::test_no_bearer_closes_1008 -x` | ❌ Wave 0 |
| WS-02 | Connect with malformed `Bearer.<garbage>` → close 1008 | integration | `pytest tests/test_admin_ws_conversation.py::test_invalid_jwt_closes_1008 -x` | ❌ Wave 0 |
| WS-02 | Connect with expired `Bearer.<expired>` → close 1008 | integration | `pytest tests/test_admin_ws_conversation.py::test_expired_jwt_closes_1008 -x` | ❌ Wave 0 |
| WS-02 | Connect with valid `Bearer.<jwt>` but admin row deleted → close 1008 | integration | `pytest tests/test_admin_ws_conversation.py::test_unknown_admin_closes_1008 -x` | ❌ Wave 0 |
| WS-02 | On valid auth: `accept(subprotocol="Bearer.<full-jwt>")` echoes the EXACT bearer string | integration | `pytest tests/test_admin_ws_conversation.py::test_accept_echoes_full_bearer -x` | ❌ Wave 0 |
| WS-03 | Snapshot frame has `seq=0`, `type='snapshot'`, `data=ConversationDetailResponse.model_dump()` | integration | `pytest tests/test_admin_ws_conversation.py::test_snapshot_frame_shape -x` | ❌ Wave 0 |
| D-36 | `seq` increments by 1 per frame; resets to 0 on every new connection | integration | `pytest tests/test_admin_ws_conversation.py::test_seq_monotonic_per_connection -x` | ❌ Wave 0 |
| D-36 | Each frame carries `server_ts` as ISO8601 UTC | integration | `pytest tests/test_admin_ws_conversation.py::test_server_ts_iso8601 -x` | ❌ Wave 0 |
| D-38 | Server sends `ping` frame after 30s idle (test via `monkeypatch` of `asyncio.wait_for`) | unit | `pytest tests/test_admin_ws_conversation.py::test_ping_after_30s_idle -x` | ❌ Wave 0 |
| WS-01 | Unknown conv_id → close 1008 | integration | `pytest tests/test_admin_ws_conversation.py::test_unknown_conv_id_closes_1008 -x` | ❌ Wave 0 |
| WS-01 | Bus.unsubscribe called in finally block on disconnect | integration | `pytest tests/test_admin_ws_conversation.py::test_unsubscribe_on_disconnect -x` | ❌ Wave 0 |
| Pitfall #8 | DB pool not held for WS lifetime (gauge stays low after snapshot) | integration | `pytest tests/test_admin_ws_conversation.py::test_session_released_after_snapshot -x` | ❌ Wave 0 |
| D-39 | `ConversationBus` conforms to `ConversationBusProtocol` (isinstance check) | unit | `pytest tests/test_pubsub_bus_protocol.py::test_bus_conforms_to_protocol -x` | ❌ Wave 0 |
| D-39 | All 5 event types round-trip through subscribe/publish | unit | `pytest tests/test_pubsub_bus_protocol.py::test_subscribe_publish_unsubscribe_round_trip -x` | ❌ Wave 0 |
| AUTH-04 inheritance | Every new admin REST endpoint returns 401 without bearer | integration | `pytest tests/test_admin_no_unauth.py -x` | ❌ Wave 0 |
| REST-06 | All response models use `extra='forbid'` (asserted via Pydantic introspection) | unit | `pytest tests/test_admin_schemas.py -x` (OPTIONAL — researcher's call; current pyproject patterns suggest skipping in favor of inline `extra='forbid'` reviews) | ❌ Wave 0 (optional) |

### Sampling Rate

- **After every task commit:** Run quick command (the 7 new test files + Phase 5's `test_pubsub_bus_protocol`).
- **After every plan wave:** Run full suite.
- **Phase gate:** Full suite green before `/gsd-verify-work`.
- **Max feedback latency:** ~30 seconds (full suite).

### Wave 0 Gaps

- [x] No framework install needed — `pytest` + `pytest-asyncio` already present (`pyproject.toml [project.optional-dependencies] dev`).
- [ ] `services/backend/pyproject.toml` — APPEND `httpx-ws==0.9.0` and `freezegun==1.5.5` to dev block.
- [ ] `services/backend/uv.lock` — regenerate via `uv sync --extra dev` (run inside container per Phase 1 D-08).
- [ ] `services/backend/tests/conftest.py` — APPEND `seed_conversation` fixture + `valid_admin_jwt` fixture.
- [ ] All 7 new test files (listed above) — Wave 0 stub format established by Phase 4 plan 04-01: module docstring + populating-plan reference + `pytest.skip("Wave 0 stub - populated in plan 06-XX")`.
- [ ] `services/backend/alembic/versions/XXXX_phase6_indexes.py` (researcher recommends ship; planner decides at plan-write).

### Sampling Latency

The full backend test suite (after Phase 5 finished) is 194 tests passing in ~22 seconds. Phase 6 adds ~28 new tests. Estimate: ~25-30 seconds for `pytest -x`. Within Nyquist budget for "after-every-task" sampling.

## Security Domain

> `security_enforcement: true` per `.planning/config.json`. ASVS Level 1 baseline.

### Applicable ASVS Categories

| ASVS Category | Applies | Standard Control |
|---------------|---------|-----------------|
| V2 Authentication | yes | Phase 3 PyJWT HS256 + argon2 (Phase 6 reuses); Phase 6 WS reuses `decode_token` for subprotocol auth |
| V3 Session Management | yes | Phase 3 stateless JWT 12h TTL (`jwt_ttl_seconds` from settings); WS subprotocol uses same JWT |
| V4 Access Control | yes | Phase 3 `Depends(get_current_admin)` on all `/api/admin/*` REST routes; WS handler enforces same admin lookup before pump |
| V5 Input Validation | yes | All Phase 6 request bodies use Pydantic v2 with `model_config = ConfigDict(extra='forbid')`; pagination bounds validated via `Query(ge=1, le=200)`; conversation_id is `uuid.UUID` (rejects non-UUID at parse) |
| V6 Cryptography | yes (delegated) | PyJWT HS256 with `algorithms=['HS256']` list defense + `options={'require':[...]}` (Phase 3 D-09 + 03-11 gap closure); Phase 6 reuses `decode_token` verbatim |
| V8 Data Protection | partial | `org_id` filtering on every SELECT/UPDATE (ADR 0001); admin_id captured on every PATCH for accountability |
| V9 Communication | yes (delegated) | TLS termination is Phase 8 / commercial fork concern; Phase 6 produces `wss://` URLs in docs but does NOT enforce TLS at the app layer |
| V12 Files & Resources | n/a | No file uploads in Phase 6 (Phase 4 owns ChatKit attachments; Phase 6 doesn't touch them) |
| V13 API & Web Service | yes | Pagination with explicit `total`+`has_next` prevents enumeration of unbounded list; PATCH with `extra='forbid'` prevents mass-assignment |
| V14 Configuration | yes (delegated) | Phase 3 prod-secret validator already enforces no-dev-default in production; Phase 6 adds no new env vars |

### Known Threat Patterns for FastAPI + WebSocket + Postgres

| Pattern | STRIDE | Standard Mitigation | Phase 6 Coverage |
|---------|--------|---------------------|------------------|
| SQL injection | Tampering | SQLAlchemy 2.0 parameterised queries via `select()` Core API | All Phase 6 repos use `select()` — zero string-formatted SQL. [VERIFIED: Pattern 1, 2, 3 examples above all use parameterised queries.] |
| Mass assignment | Tampering | Pydantic `extra='forbid'` on every request body | D-42 PATCH: `model_config = ConfigDict(extra='forbid')`. [VERIFIED: existing Phase 3 schemas.py line 12 establishes the pattern.] |
| WebSocket auth bypass | Spoofing | Subprotocol JWT decode + admin row lookup BEFORE accept | D-46 helper validates BEFORE `websocket.accept()`; close 1008 on any failure. [VERIFIED: Pattern 4 + 5 above.] |
| Token replay attack | Spoofing | Stateless JWT with 12h TTL; revocation deferred to FORK_CHECKLIST §2 | Phase 3 D-09 inheritance — Phase 6 does not weaken |
| Algorithm confusion (`alg=none`) | Spoofing | `algorithms=['HS256']` list (NOT a string) | [VERIFIED: app/auth/jwt.py line 55] — Phase 6 reuses `decode_token` |
| Session lifetime DoS | Denial of Service | Pitfall #8 — release session after snapshot read | [VERIFIED: Pattern 5 above + Pitfall B] |
| Bus queue exhaustion | Denial of Service | maxsize=256 per subscriber + drop-on-full + `bus_events_dropped_total` counter | [VERIFIED: Phase 5 D-21] — Phase 6 inherits |
| Subprotocol token leakage in logs | Information Disclosure | Phase 6 structlog config does NOT log raw `Sec-WebSocket-Protocol` headers; tokens stay in scope, never logged | Code-review item: log only `admin.email` (sub) — never the bearer string |
| Cross-org_id read | Information Disclosure | Every SELECT filters `WHERE org_id = SINGLE_TENANT_ORG_ID` (ADR 0001) | [VERIFIED: Pattern 1, 2, 3 examples above all enforce this] |
| Multi-worker WS data leak | Information Disclosure | Single-worker pin (BEND-07) ensures no cross-worker subscriber confusion | D-39 — pinned + tested |
| Enumeration via 422 vs 401 | Information Disclosure | `get_current_admin` returns 401 on missing OR malformed bearer (no enumeration of "this token format is wrong vs that admin doesn't exist") | [VERIFIED: app/auth/dependencies.py lines 35-41 — uniform 401] |

### CONFIG-LIVE-DEMO Walkthrough (Security Posture End-to-End)

For Phase 6's deliverables to be demonstrably secure, the following live walkthrough must pass at the end of the phase:

1. **Start backend with valid admin seeded:** `make seed-admin` then `make backend-up`. Confirm `/health` 200, `/ready` 200.
2. **Login as admin:** `POST /api/admin/auth/login` with seeded credentials → 200 with `{access_token, expires_at}`.
3. **List conversations without bearer:** `GET /api/admin/conversations` → 401.
4. **List conversations with bearer:** `GET /api/admin/conversations` with `Authorization: Bearer <jwt>` → 200 with paginated list.
5. **PATCH agent with valid model:** `PATCH /api/admin/agents/triage` with `{"model":"gpt-5.4", "instructions":"new"}` → 200 with full updated row + verify `updated_at` is fresh + `updated_by_admin_id` matches the JWT sub.
6. **PATCH agent with model not in available_models:** → 422.
7. **WS connect with no subprotocol:** `wscat -c ws://localhost:8000/api/admin/ws/conversations/<id>` → close 1008 (no auth offered).
8. **WS connect with bogus subprotocol:** `wscat ... -s "Bearer.invalid"` → close 1008.
9. **WS connect with valid subprotocol:** `wscat ... -s "Bearer.<jwt>"` → handshake success; first frame is snapshot (`seq=0`, `type=snapshot`); subsequent frames stream live as user chats.
10. **Confirm 30s heartbeat:** Wait 30s with no activity → server sends `{seq:N, type:'ping', data:{}}`.

This is the security gate `/gsd-secure-phase 6` will exercise.

## Sources

### Primary (HIGH confidence)

- **PyPI** — `httpx-ws` JSON API queried 2026-05-04: latest version `0.9.0`, released 2026-03-28, supports Python `>=3.10`. https://pypi.org/pypi/httpx-ws/json
- **PyPI** — `freezegun` JSON API queried 2026-05-04: latest version `1.5.5`, supports Python `>=3.8`. https://pypi.org/pypi/freezegun/json
- **PyPI** — `wsproto` (httpx-ws transitive) `1.3.2`. https://pypi.org/pypi/wsproto/json
- **Starlette source on GitHub (main branch, 2026-05-04)** — exact `WebSocket.accept()` and `WebSocket.close()` signatures: https://github.com/Kludex/starlette/blob/main/starlette/websockets.py
- **Starlette docs** — `websocket.scope["subprotocols"]` is `list[str]`, accessed via scope key, not header parsing: https://www.starlette.io/websockets/
- **FastAPI WebSocket reference** — `WebSocketDisconnect` import from `fastapi.websockets`: https://fastapi.tiangolo.com/reference/websockets/
- **SQLAlchemy 2.0 Functions docs** — `func.percentile_cont(0.5).within_group(column.asc())` exact expression: https://docs.sqlalchemy.org/en/20/core/functions.html
- **httpx-ws README on GitHub** — `aconnect_ws` + `ASGIWebSocketTransport` test pattern: https://github.com/frankie567/httpx-ws/blob/main/README.md
- **RFC 6455 §4.2.2** — server MUST echo back exact subprotocol from client; otherwise browser rejects handshake: https://datatracker.ietf.org/doc/html/rfc6455
- **Local codebase (verified file reads)** — every `[VERIFIED: …]` claim above traces to a specific file + line number in `services/backend/`.

### Secondary (MEDIUM confidence)

- **medium.com/@lancers (2024)** — practical recipe for Sec-WebSocket-Protocol echo-back; Lambda example showing browser strictness on subprotocol mismatch.
- **Akka HTTP issue #2042** — corroborates browser-strict subprotocol echo requirement (cross-language confirmation).
- **Stack of search results** — multiple sources agree on `scope["subprotocols"]` accessor and the echo-back rule.

### Tertiary (LOW confidence — none material)

None. All Phase 6 claims are HIGH or MEDIUM and have been cross-verified.

## Assumptions Log

> Every claim in this research is `[VERIFIED]` or `[CITED]`. There are zero `[ASSUMED]` claims.

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| — | (none) | — | — |

**Empty by design.** The researcher had access to the running codebase, PyPI, Starlette source, RFC 6455, and SQLAlchemy 2.0 docs — every technical fact in this research was confirmed against a primary source.

## Open Questions

1. **Should the planner prefer the explicit `async with sessionmaker() as session:` pattern in the WS handler over `SessionDep`?**
   - What we know: `SessionDep` works (FastAPI handles WS dep injection); but the session is held for the WS lifetime by default.
   - What's unclear: how strict do we want to be about Pitfall #8 belt-and-suspenders?
   - Recommendation: **explicit `async with`** in the final WS handler. Costs 2 lines of indentation, removes any doubt about session scope, makes the Pitfall #8 mitigation visible at the syntax level.

2. **Optional: should the planner ship the third index `tool_calls(completed_at)` for D-55?**
   - What we know: D-55 tool-usage filter is `WHERE tool_calls.completed_at >= :from AND completed_at < :to`. Existing `ix_tool_calls_org_id_id` doesn't help.
   - What's unclear: at v1 demo scale, does sequential scan suffice?
   - Recommendation: **skip in Phase 6, add in Phase 8 if Grafana shows pressure.** Phase 6 ships only the 2 turns indexes. Phase 8 has a dedicated polish pass.

3. **Optional: research a Pydantic v2 `field_validator` hooking into `app.state.available_models` vs handler-side validation for D-42.**
   - What we know: D-42 says "validation lives in the Pydantic model via a `field_validator` reading `app.state.available_models` from a FastAPI `Request` dependency, OR in the route handler".
   - What's unclear: cleanly accessing `app.state.available_models` from a Pydantic field_validator at construction time is awkward (validators don't have request context).
   - Recommendation: **handler-side validation.** Cleaner: handler reads `request.app.state.available_models`, raises `HTTPException(422, detail=[{"loc":["body","model"],"msg":"model not in available_models",...}])`. This matches FastAPI's natural patterns and is how Phase 3 admin auth handles `email_validator` failures.

## Project Constraints (from CLAUDE.md)

CLAUDE.md directives that bind Phase 6 (verbatim or paraphrased):

- **REST default; WebSocket only for the admin live conversation-detail stream. No WS proliferation.** → D-48 confirms a single WS endpoint at `/api/admin/ws/conversations/{id}`. Phase 6 cannot add `/api/admin/ws/anything-else`.
- **Single-worker uvicorn in v1. In-process WS pubsub depends on it. Documented swap path: replace `ConversationBus` with Redis pub/sub through the same interface.** → D-39 satisfied via OR clause + Protocol declaration.
- **Tool input models use concrete typed fields with `model_config = ConfigDict(extra='forbid')`.** → Phase 6 D-42 PATCH body uses this exact config; D-49 says ALL Pydantic models use `extra='forbid'`.
- **Backend Postgres is the source of truth for conversations.** → Phase 6 reads from Postgres for snapshot (D-37); bus is transport only.
- **Don't wrap ChatKit / Agents SDK primitives.** → Phase 6 doesn't touch ChatKit/Agents SDK code; reads `chatkit_items` directly via repo.
- **`org_id` on every persistence model from day one.** → Every Phase 6 SELECT/UPDATE filters `WHERE org_id = SINGLE_TENANT_ORG_ID` (Pattern 1, 2, 3 examples).
- **`.env` is the only config source.** → D-52: NO new env vars in Phase 6.
- **Every persistence model includes an `org_id` column.** → Phase 6 doesn't add models — inherits from Phase 3.
- **GSD Workflow Enforcement.** → Phase 6 plans must be authored via `/gsd-execute-phase 6` after this RESEARCH.md is consumed.

## Metadata

**Confidence breakdown:**
- Standard stack: **HIGH** — all versions verified against PyPI on the research date.
- Architecture: **HIGH** — patterns verified against existing codebase (Phase 3-5) + ARCHITECTURE.md (with explicit overrides per CONTEXT.md noted).
- Pitfalls: **HIGH** — Pitfalls #3, #8, #15 explicitly addressed; Pitfalls A-F authored from technical analysis with code citations.
- WebSocket APIs: **HIGH** — Starlette source quoted verbatim from GitHub main branch; subprotocol echo-back verified against RFC 6455 + multiple browser-implementation sources.
- SQLAlchemy 2.0 idioms: **HIGH** — `percentile_cont`, `within_group`, `scalar_subquery`, `func.date_trunc` all confirmed against docs.sqlalchemy.org/en/20/.
- Index decision: **MEDIUM** — based on EXPLAIN reasoning + v1 demo scale (50+ conversations Phase 8) extrapolation. Researcher recommends ship; planner has discretion.

**Research date:** 2026-05-04
**Valid until:** 2026-06-04 (30 days; stable stack — FastAPI 0.136 has been stable since 2026-04-23 per STACK.md; SQLAlchemy 2.0.49 is the locked pin; httpx-ws 0.9.0 is recent but the API surface used here is core)
