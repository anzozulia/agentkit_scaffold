# Phase 6: Admin REST + WebSocket Live Stream - Context

**Gathered:** 2026-05-04
**Status:** Ready for planning

<domain>
## Phase Boundary

Phase 6 delivers the backend admin contract the Phase 7 admin frontend will consume — REST endpoints for conversations, agents, and dashboard stats, plus the single sanctioned WebSocket that snapshots-on-connect then streams live `ConversationBus` events Phase 5 publishes.

- **REST surface (admin) under `/api/admin/*` (mounted on the existing protected_router from Phase 3 D-10, inheriting `Depends(get_current_admin)`):**
  - `GET /api/admin/conversations` — paginated list with filters per REST-01.
  - `GET /api/admin/conversations/{id}` — full conversation detail per REST-02.
  - `GET /api/admin/agents` — agent list (4 rows seeded by Phase 5 D-22).
  - `GET /api/admin/agents/models` — sibling endpoint exposing `app.state.available_models` for the Phase 7 dropdown.
  - `PATCH /api/admin/agents/{key}` — accepts `{model?, instructions?}`, validates `model` against `app.state.available_models`, writes `updated_at` + `updated_by_admin_id`, returns the full updated row.
  - `GET /api/admin/stats/overview` — single aggregate endpoint returning KPIs + volume series + latency series + tool-call latency + tool-usage breakdown + duration distribution + comparison-period values per REST-05.
- **WebSocket surface — exactly one endpoint (WS-04 hard cap):**
  - `WS /api/admin/ws/conversations/{id}` — auth via `Sec-WebSocket-Protocol: Bearer.<jwt>` subprotocol (WS-02). On accept: server sends a snapshot frame (full conversation including turns, tool_calls, chatkit_items), then subscribes to `ConversationBus.subscribe(id)` and pumps live events into the same WS stream until disconnect/cancel.
  - Lives on a dedicated `APIRouter` because subprotocol auth doesn't compose with the bearer dep — WS auth helper reads `Sec-WebSocket-Protocol` and resolves `AdminUser` independently before `await websocket.accept(subprotocol="Bearer.<token>")`.
- **Wire frame envelope (D-32):** every server→client frame is `{seq: int, server_ts: ISO8601 UTC, type: str, data: object}`. `seq` is monotonic per WS connection, starts at 0 on the snapshot frame, resets on reconnect. `type` mirrors Phase 5 `ConversationEvent.type` (`turn_started` / `turn_completed` / `tool_call_started` / `tool_call_completed` / `handoff`) plus the snapshot type `snapshot` and the heartbeat type `ping`.
- **Pagination contract (D-30):** offset/limit with total — `{items, page, page_size, total, has_next}`. Default page_size=50, max page_size=200, page>=1. Phase 7 TanStack table widget consumes this directly.
- **Conversation status semantics (D-26):** `status ∈ {active, ended}`, derived from `Conversation.ended_at IS NULL`. No schema migration. "Failed" surfaces in conversation-detail only via existence of any `Turn.error` row, NOT in the list-status filter.
- **Stats engine (D-34..D-37):** `percentile_cont(0.5/0.95) WITHIN GROUP (ORDER BY duration_ms)` over `turns` and `tool_calls`. Comparison period = same-window-immediately-prior; each metric carries `{current, previous, delta_pct}`. No cache in v1; Redis-TTL swap path documented for Phase 8 if pressure shows.
- **Multi-worker SC #5 satisfaction (D-39):** Pin `--workers 1` (already set by Phase 5 D-25) + add a unit test that asserts the `ConversationBus` Protocol surface (`subscribe`, `unsubscribe`, `publish` against the discriminated union). Future Redis impl swaps behind the same Protocol. SC #5 explicitly accepts the OR clause; no Redis dep in Phase 6.
- **Server-side AUTH-05 / AUTH-06 scope (D-41):** Phase 3 already shipped `POST /api/admin/auth/login` (issues JWT) and `POST /api/admin/auth/logout` (204). Phase 6 adds NO new auth endpoints — AUTH-05 and AUTH-06 are FE-only (admin frontend Phase 7 stores the JWT, attaches `Authorization: Bearer ...`, redirects unauthenticated users to login). Phase 6's only AUTH contribution is the WS subprotocol auth helper (server-side AUTH-05).

**Out of scope for Phase 6** (covered elsewhere):
- Admin frontend pages (Login → Dashboard → Conversations List → Conversation Detail → Agents) — **Phase 7** (AFE-01..AFE-06, DASH-01..DASH-06, CONV-01..CONV-10, AGNT-01..AGNT-05).
- TanStack Query + WS double-source-of-truth handling (Pitfall #15) on the FE side — **Phase 7**. Phase 6's contribution is the `seq` + `server_ts` envelope that makes FE de-duplication possible.
- WS reconnection UX (auto-reconnect, "reconnecting…" indicator, "Live" toggle) — **Phase 7** (CONV-09/CONV-10).
- Per-token `TurnTokenDelta` events on the bus — explicitly deferred per Phase 5 D-11. Phase 6 does NOT add this event type.
- Redis-backed `ConversationBus` impl — documented swap path; not built in Phase 6.
- Redis TTL cache on `/stats/overview` — built only if Phase 8 pressure shows it.
- Grafana dashboard provisioning that mirrors `/stats/overview` — **Phase 8** (TOOL-02).
- 50+ realistic seeded conversations to make the dashboard non-empty in demos — **Phase 8** (POL-01..POL-02).
- Audit log of admin agent edits — v2 (FUT-03).
- Per-prompt version history / diff view — v2 (FUT-08).
- Specialist→triage back-handoff or specialist→specialist handoff — v1 boundary (AI-02 + Pitfall #12 one-way topology); does not affect bus event surface.

</domain>

<decisions>
## Implementation Decisions

### Conversation status & filters (user-selected)

- **D-26: Conversation `status` = `active` | `ended` (derived).** `active` ↔ `ended_at IS NULL`. No schema migration; no Phase 5 amendment. SQL filter form: `WHERE (:status = 'active' AND ended_at IS NULL) OR (:status = 'ended' AND ended_at IS NOT NULL)` with `:status` optional. Failed conversations are NOT a third status — they surface in detail view via existence of `Turn.error` rows. Trade-off accepted: admins can't filter "show me only the broken conversations" from the list view in v1; they triage by clicking into detail. Worth it to avoid Phase 5 amendment + an Alembic migration. v2 can add `status = 'failed'` via an EXISTS subquery if real demand emerges.

- **D-27: Canonical filter set = REST-01 verbatim.** `GET /api/admin/conversations` accepts `?from&to&status&has_tool_calls&agent&user_name&page&page_size` (all optional except pagination). ARCHITECTURE §4.1's `min_turns/max_turns` are explicitly superseded by this CONTEXT.md — researcher should treat that one row as outdated. Filter semantics:
  - `from` / `to`: ISO8601 date or datetime, `Conversation.created_at >= from AND created_at < to`. `to` is exclusive to align with TanStack day-picker UX (Phase 7 CONV-02).
  - `status`: `'active' | 'ended'` per D-26.
  - `has_tool_calls`: `bool`. `true` = `EXISTS (SELECT 1 FROM tool_calls JOIN turns ON tool_calls.turn_id = turns.id WHERE turns.conversation_id = conversations.id)`; `false` = `NOT EXISTS`.
  - `agent`: agent_name string ('TriageAgent' | 'OrderLookupAgent' | 'CatalogAgent' | 'ReturnsAgent' — match Phase 5 `agent_name` write convention). Filter: `EXISTS (SELECT 1 FROM turns WHERE turns.conversation_id = conversations.id AND turns.agent_name = :agent)`. Researcher confirms exact agent_name strings against Phase 5 build_*_agent functions at plan-write.
  - `user_name`: case-insensitive ILIKE substring match: `Conversation.user_name ILIKE '%' || :user_name || '%'`. Mirrors Phase 5 D-13 `list_orders_for_customer` ILIKE shape for cross-domain consistency.
  - `page` / `page_size`: see D-29 + D-30.

- **D-28: Default sort order — `last_activity_at DESC`** (Claude's discretion — see Discretion section). Most-recent-active conversations float to the top; matches admin triage UX.

- **D-29: Page bounds.** `page` defaults to 1, `page>=1` (422 on `page<1`). `page_size` defaults to 50, `1 <= page_size <= 200` (422 on out-of-range). Pydantic `Query(default=1, ge=1)` and `Query(default=50, ge=1, le=200)`.

- **D-30: Pagination response shape.** `{items: [ConversationListItem], page: int, page_size: int, total: int, has_next: bool}`. SQL = one `COUNT(*)` over the filtered set + one `LIMIT/OFFSET` SELECT (acceptable at demo scale per CRM Phase 2 precedent). `has_next = (page * page_size) < total`. `ConversationListItem` (researcher to confirm exact field set at plan-write) candidate fields: `id`, `user_name`, `created_at`, `last_activity_at`, `ended_at`, `total_turns`, `total_tool_calls`, `agents` (distinct agent_names involved). Phase 7 CONV-01 columns: started-at, user name, last activity, total messages, total tool calls, status — all of which can be computed from this row + the derived `status` field.

### Stats endpoint (user-selected)

- **D-31: Single endpoint — `GET /api/admin/stats/overview`.** Matches REST-05 verbatim ("aggregated dashboard data"). Query: `?range=24h|7d|30d|custom&granularity=hour|day&from&to`. `range` defaults to `24h`. `range=custom` requires both `from` and `to`. `granularity` defaults to `hour` for `24h`, `day` for `7d` and `30d`. ARCHITECTURE §4.1's four-endpoint split (`/overview`, `/volume`, `/latency`, `/tool-usage`) is explicitly superseded for v1. Trade-off: one large payload (~10–20 KB at demo scale) per dashboard page-load; one set of empty/loading/error states for DASH-06; FE doesn't have to coordinate four queries to one time-range picker. If a future fork wants per-widget cache keys, they split the endpoint without changing the response schema (just project sub-objects out into separate routes). Researcher names the canonical Pydantic response model at plan-write; suggested shape:
  ```
  StatsOverviewResponse {
    range: {from, to, granularity}
    kpis: {total_conversations, total_messages, avg_messages_per_conversation, avg_duration_ms, p50_turn_latency_ms, p95_turn_latency_ms} — each as {current, previous, delta_pct}
    volume: {buckets: [{t: ISO, count: int}]}  # series for the chart; current period only (FE renders comparison overlay later if Phase 7 wants)
    latency: {turn: {p50_ms, p95_ms, by_agent: [{agent, p50_ms, p95_ms}]}, tool_call: {p50_ms, p95_ms, by_tool: [{tool, p50_ms, p95_ms}]}}
    tool_usage: {by_tool: [{tool, count, error_count}]}
    durations: {avg_ms, p50_ms, p95_ms}
    comparison_period: {from, to}
  }
  ```

- **D-32: p50/p95 via Postgres `percentile_cont`.** Canonical SQL pattern:
  ```sql
  SELECT
    percentile_cont(0.5)  WITHIN GROUP (ORDER BY duration_ms) AS p50_ms,
    percentile_cont(0.95) WITHIN GROUP (ORDER BY duration_ms) AS p95_ms
  FROM turns
  WHERE org_id = :org_id AND completed_at IS NOT NULL AND completed_at >= :from AND completed_at < :to;
  ```
  Native to Postgres 17 (Phase 1 stack). Single query per percentile group. Index `ix_turns_org_id_id` is sufficient at demo scale; researcher decides at plan-write whether to add a `turns(completed_at)` index or rely on full-table sequential scan (likely fine at <10k rows).

- **D-33: Comparison period = same-window-immediately-prior.** If `range=7d`, prior window = 7 days immediately preceding the current 7-day window. Each KPI carries `{current: number, previous: number, delta_pct: number | null}`. `delta_pct = null` when `previous == 0` (avoid divide-by-zero); FE renders "—". Computed by running each aggregate twice (current, prior) in a single endpoint call — one SQL round-trip total per metric group.

- **D-34: No cache in v1.** Compute fresh on every request. Demo scale = Phase 8 seed (50+ conversations / 30 days) → Postgres aggregates resolve in <50ms. Documented Redis-TTL swap path for Phase 8 if Grafana shows pressure: `cachetools.TTLCache(maxsize=64, ttl=60)` keyed on `(range, granularity, from, to)`, OR a Redis-backed equivalent if multi-worker is ever lifted. Phase 6 ships zero cache code.

### WS resync strategy / Pitfall #15 server-side surface (user-selected)

- **D-35: Snapshot-on-every-connect; no replay.** Every WS connect (initial OR reconnect) sends a single `snapshot` frame with the full conversation state (turns + tool_calls embedded under each turn + chatkit_items + conversation row), THEN subscribes to `ConversationBus.subscribe(conversation_id)` and pumps live events. Lossy bus stays lossy — no replay endpoint, no ring buffer on the bus. FE merges snapshot + live events into TanStack `queryClient.setQueryData(['conversation', id], …)` — that's the Phase 7 Pitfall #15 mitigation. Trade-off accepted: a reconnect re-downloads the full conversation (cheap at v1: typical conversation < 100 turns, payload < 100 KB).

- **D-36: WS frame envelope = `{seq, server_ts, type, data}`.**
  - `seq: int` — monotonic, per-WS-connection. The `snapshot` frame ships with `seq=0`. Each subsequent live event increments by 1. Resets to 0 on every reconnect. FE de-dupes/orders within a connection by `seq`; cross-connection de-dupe is the FE's job via `(turn_id, type)` tuples on the live events themselves (Phase 5 events all carry `turn_id` or analogous unique IDs).
  - `server_ts: ISO8601 UTC` — for the snapshot frame: `datetime.now(UTC)`. For each live event: the event's own timestamp field (`started_at` / `completed_at` / `at`). The FE uses `server_ts` to render the timeline.
  - `type: str` — one of `snapshot` | `turn_started` | `turn_completed` | `tool_call_started` | `tool_call_completed` | `handoff` | `ping`. Matches Phase 5 `ConversationEvent.type` literal values verbatim plus the two Phase 6 additions (`snapshot`, `ping`).
  - `data: object` — for `snapshot`: the full ConversationDetail body (D-37). For Phase 5 event types: the event's own `model_dump()` payload. For `ping`: empty object `{}`. The FE switches on `type` first, then reads `data` per the discriminated-union shape.
  - **Token deltas excluded.** ARCHITECTURE §4.2 mentions an optional `token_delta` frame; Phase 5 D-11 explicitly excluded per-token streaming from the bus. Phase 6 does NOT add this frame type.

- **D-37: Snapshot frame payload = same shape as `GET /conversations/{id}`.** Defined in D-40. WS handler calls the same repository function the REST handler uses (`ConversationRepo.get_full_detail(id)`) — single source of truth, single Pydantic schema (`ConversationDetailResponse`), no schema drift between REST and WS.

- **D-38: Heartbeat = server-sent `ping` frame every 30s of WS idleness.** `{seq: <next>, server_ts: <now()>, type: 'ping', data: {}}`. Implemented via `await asyncio.wait_for(queue.get(), timeout=30.0)` in the WS pump loop — on `TimeoutError`, send a ping frame and resume waiting. Counted in the seq stream so the FE detects gaps if pings are dropped. Defeats the standard nginx 60s idle WS-close (and any reverse-proxy idle timeout in commercial forks). FE does NOT reply to pings (server-only frame; no client→server messages after connect — D-43).

- **D-39: SC #5 satisfied via the OR clause.** ROADMAP success criterion 5 reads: *"Running the backend with `--workers 2` and opening two admin clients still results in both clients seeing every event for a watched conversation (i.e. either single-worker is pinned with a documented comment or the bus has a swappable Redis pub/sub interface verified by test)"*. Phase 6 satisfies via the **OR clause**:
  - `--workers 1` is already pinned in Phase 5 D-25 (Dockerfile CMD + compose). Phase 6 adds: (a) a code comment in `app/api/admin/ws.py` and `app/pubsub/bus.py` explaining the single-worker dependency + the Redis-pub/sub swap path; (b) a unit test in `tests/test_pubsub_bus.py` asserting the `ConversationBus` Protocol surface — `subscribe(conv_id) -> Queue`, `unsubscribe(conv_id, q) -> None`, `publish(event) -> None` accepting the discriminated union — so a future Redis impl can swap behind the same surface without WS handler edits. Test asserts subscribe/publish/receive round-trip works for each of the 5 event types.
  - **No Redis dep added in Phase 6.** PROJECT.md lists Redis as "as needed"; Phase 6 does not need it. Documented swap path is enough per SC #5's literal text.

### Conversation detail shape + agent URL (user-selected)

- **D-40: `GET /api/admin/conversations/{id}` response shape — tool_calls embedded under each turn.** Pydantic `ConversationDetailResponse`:
  ```
  ConversationDetailResponse {
    conversation: { id, user_name, created_at, last_activity_at, ended_at, title, status, total_turns, total_tool_calls, total_input_tokens, total_output_tokens, total_tokens, agents_involved: [str] }
    turns: [ TurnDetail { id, agent_name, role, content, started_at, completed_at, duration_ms, input_tokens, output_tokens, total_tokens, reasoning_tokens, model, error, tool_calls: [ ToolCallDetail { id, tool_name, args: object, result: object, started_at, completed_at, duration_ms, error } ] } ]   # ordered by started_at asc
    chatkit_items: [ ChatKitItemSummary { id, role, content, created_at } ]   # user/assistant message log from chatkit_items table; ordered by created_at asc
  }
  ```
  Mirrors how Phase 7 CONV-07 renders ('expandable per-AI-turn metadata showing tool calls + timings + token usage') without FE-side O(n) lookup. SQL = one query per top-level array (1 conversation + 1 join turns LEFT JOIN tool_calls + 1 chatkit_items SELECT). The WS snapshot frame's `data` field uses this exact same Pydantic model (D-37), so FE merging is a straight-up object replace. ARCHITECTURE §4.2's `tool_calls_by_turn: {turn_id: [...]}` map is explicitly superseded for v1.

- **D-41: Agent endpoint URL = `/api/admin/agents/{key}` — natural string key.** `key` is the unique column shipped by Phase 3 D-08 + seeded by Phase 5 D-22 with values `triage` | `order` | `catalog` | `returns`. CONTEXT.md locks REST-04's literal `'{id}'` to mean `'{key}'` — the word "id" is read as "identifier" (any stable identifier), not "the database PK UUID". Stable across DB rebuilds + reseeds; readable in admin URLs (`/agents/returns/edit`); aligns with ARCHITECTURE §4.1; aligns with the seed pattern that upserts BY `key`. Phase 6 endpoints:
  - `GET /api/admin/agents` → list (D-43)
  - `GET /api/admin/agents/models` → `{available_models: [...]}` from `app.state.available_models` (D-44)
  - `PATCH /api/admin/agents/{key}` → edit (D-42)

- **D-42: `PATCH /api/admin/agents/{key}` body = `{model?: str, instructions?: str}`** with `model_config = ConfigDict(extra='forbid')` (CLAUDE.md convention; mirrors Phase 5 tool-input-model rule). Both fields optional (PATCH semantics — partial updates). Server validates:
  1. If `model` is present, it MUST appear in `app.state.available_models` (Phase 5 D-14 list, populated at startup with GPT-5 family allowlist + offline-first fallback `["gpt-5.4", "gpt-5.4-mini"]`). On miss → `422` with `detail=[{"loc": ["body", "model"], "msg": "model not in available_models", "type": "value_error.model_not_available"}]`. Validation lives in the Pydantic model via a `field_validator` reading `app.state.available_models` from a FastAPI `Request` dependency, OR in the route handler (researcher decides at plan-write — both work).
  2. If `instructions` is present, it must be a non-empty string. No length cap in v1.
  3. At least one of `{model, instructions}` MUST be present (`422` otherwise — empty PATCH is meaningless).
  Server-side actions on success:
  - Update `agent_configs` row matching `key=:key`, set `model = :new_model` and/or `instructions = :new_instructions` and `updated_at = now()` and `updated_by_admin_id = current_admin.id`.
  - Return the **full updated `AgentConfig` row** (Pydantic `AgentConfigResponse` — see D-43 for fields).
  - **NO restart, NO cache invalidation** — Phase 5 `AgentFactory` rebuilds the graph per request, so the next user message picks up the new model/instructions automatically (AGNT-05 / AI-05 SC3). This is the load-bearing test surface for AGNT-05 in Phase 7.

- **D-43: `GET /api/admin/agents` response = agent list, no models embedded.** Pydantic `AgentConfigResponse`:
  ```
  AgentConfigResponse { key, display_name, role, model, instructions, updated_at, updated_by_admin_id }
  ```
  `role` is derived (NOT a DB column): `role = key.title()` plus a humanized label (e.g., `key='triage'` → `role='Triage'`, `key='order'` → `role='Order Lookup'`). Researcher decides at plan-write whether to expose `role` as a derived field on the schema OR drop it and let the FE derive — Phase 7 AGNT-01 column says "role" so we lean toward server-derived for FE simplicity. Response is a JSON array of these objects (NOT paginated — only 4 rows ever exist in v1).

- **D-44: `GET /api/admin/agents/models` exposes `app.state.available_models`.** Sibling endpoint, NOT embedded in `/agents`. Response: `{available_models: [str]}` — direct passthrough of `app.state.available_models` (Phase 5 D-14 dynamic-load + GPT-5 allowlist + offline-first fallback). FE in Phase 7 fetches the agents list AND the models list ONCE on entering the Agents page; both cache cleanly with TanStack Query under separate keys. Reasoning: the models list isn't "about" any single agent, so it doesn't belong embedded in any agent row; and embedding the same array in every list-response wastes payload.

### Server-side AUTH-05 / AUTH-06 (decided)

- **D-45: Phase 6 adds NO new auth endpoints.** Phase 3 already shipped `POST /api/admin/auth/login` (issues JWT) and `POST /api/admin/auth/logout` (returns 204). AUTH-05 ("admin frontend stores the JWT in `localStorage` and attaches it as `Authorization: Bearer ...`") and AUTH-06 ("admin frontend redirects unauthenticated users to the Login screen and back to the originally requested route after login") are FE-only — Phase 7. Phase 6's only AUTH contribution is the WS subprotocol auth helper (server-side AUTH-05 satisfaction = WS-02 already covers the protocol; the helper that DECODES `Sec-WebSocket-Protocol: Bearer.<jwt>` and resolves an `AdminUser` row is the deliverable). `tests/test_ws_auth.py` covers the helper (rejects missing subprotocol, wrong scheme, invalid JWT, expired JWT, non-existent admin → all close with `1008` policy violation; valid JWT → `accept(subprotocol="Bearer.<token>")` and pumps).

### Claude's Discretion

These weren't user-selected — researcher and planner pick concrete details aligned with the locked decisions above and the Phase 1–5 precedents.

- **D-46 (delegated): WS auth helper shape — read `Sec-WebSocket-Protocol`, parse `Bearer.<jwt>`, resolve via `decode_token` + `AdminUser` lookup, accept with the same subprotocol echoed back.** New module `services/backend/app/auth/ws.py`:
  ```python
  async def authenticate_ws(websocket: WebSocket, session: AsyncSession) -> AdminUser:
      protocols = websocket.headers.get("sec-websocket-protocol", "").split(",")
      protocols = [p.strip() for p in protocols]
      bearer = next((p for p in protocols if p.startswith("Bearer.")), None)
      if not bearer:
          await websocket.close(code=1008, reason="missing bearer")
          raise WebSocketException(code=1008)
      try:
          payload = decode_token(bearer.removeprefix("Bearer."))
          admin_uuid = uuid.UUID(payload.sub)
      except (jwt.InvalidTokenError, ValueError):
          await websocket.close(code=1008, reason="invalid token")
          raise WebSocketException(code=1008)
      admin = (await session.execute(select(AdminUser).where(AdminUser.id == admin_uuid))).scalar_one_or_none()
      if admin is None:
          await websocket.close(code=1008, reason="unknown admin")
          raise WebSocketException(code=1008)
      return admin
  ```
  Then in the WS handler: `await websocket.accept(subprotocol=f"Bearer.{token}")` so the browser's `WebSocket` constructor sees the server agreeing to the subprotocol it offered. Researcher to verify Starlette/FastAPI WebSocket API at plan-write. Close codes documented:
  - `1008` policy violation — auth fail or unknown conversation_id.
  - `1011` internal error — unexpected server fault during pump.
  - `1000` normal closure — admin client closed cleanly.

- **D-47 (delegated): WS handler lifecycle — try/except/finally with bus unsubscribe + per-message session pattern.** `services/backend/app/api/admin/ws.py`:
  ```python
  @router.websocket("/conversations/{conv_id}")
  async def admin_conversation_ws(websocket: WebSocket, conv_id: uuid.UUID, session: SessionDep) -> None:
      admin = await authenticate_ws(websocket, session)   # closes 1008 on fail
      bus: ConversationBus = websocket.app.state.bus
      # 1) Auth check + conversation existence — 1 SQL hit; release immediately
      conv = (await session.execute(select(Conversation).where(Conversation.id == conv_id))).scalar_one_or_none()
      if conv is None:
          await websocket.close(code=1008, reason="unknown conversation")
          return
      # 2) Build snapshot — uses ConversationRepo (same one REST uses); release session
      snapshot = await ConversationRepo(session).get_full_detail(conv_id)
      # NOTE: per Pitfall #8 — do NOT hold this session past the snapshot read.
      # Subsequent in-loop work uses bus events + occasional session re-acquires.
      # 3) Subscribe + accept + pump
      queue = await bus.subscribe(conv_id)
      await websocket.accept(subprotocol=f"Bearer.{token}")
      seq = 0
      try:
          await websocket.send_json({"seq": seq, "server_ts": utcnow_iso(), "type": "snapshot", "data": snapshot.model_dump(mode="json")})
          while True:
              try:
                  event = await asyncio.wait_for(queue.get(), timeout=30.0)
              except asyncio.TimeoutError:
                  seq += 1
                  await websocket.send_json({"seq": seq, "server_ts": utcnow_iso(), "type": "ping", "data": {}})
                  continue
              seq += 1
              await websocket.send_json({"seq": seq, "server_ts": event_ts(event), "type": event.type, "data": event.model_dump(mode="json")})
      except WebSocketDisconnect:
          pass
      finally:
          await bus.unsubscribe(conv_id, queue)
  ```
  Pitfall #8 mitigation: `SessionDep` is acquired-and-released after the snapshot read; it does NOT live for the WS lifetime. Pitfall #15 mitigation (server side): `seq` envelope per frame so FE de-dupes/orders; FE handles the cache-merge. Researcher confirms `WebSocket.send_json` shape in Starlette at plan-write.

- **D-48 (delegated): WS endpoint mounting — mount on a dedicated `APIRouter` UNDER `/api/admin/ws` because subprotocol auth doesn't compose with `Depends(get_current_admin)`.** `services/backend/app/api/admin/__init__.py` mounts:
  - `admin_router = APIRouter(prefix="/admin")`
  - `admin_router.include_router(auth_public_router, prefix="/auth")` (Phase 3)
  - `admin_router.include_router(authenticated_router)` (Phase 3 + Phase 6 conversations/agents/stats sub-routers — these inherit `Depends(get_current_admin)`)
  - `admin_router.include_router(ws_router, prefix="/ws")` — WS router has NO `dependencies=[Depends(get_current_admin)]` because subprotocol auth is parsed inside the handler (D-46). The mount path means the full route is `/api/admin/ws/conversations/{id}` per WS-01.

- **D-49 (delegated): Repository layout for admin REST + WS — single `app/api/admin/conversations.py` + `app/api/admin/agents.py` + `app/api/admin/stats.py` + `app/api/admin/ws.py`; SQL lives in `app/persistence/repos/`.** New repository modules (mirror the Phase 3 `AdminRepo` / Phase 5 `AgentRepo` pattern):
  - `app/persistence/repos/conversation.py` — `ConversationRepo(db).list_with_filters(...)`, `ConversationRepo(db).get_full_detail(id)`. Holds the SQL for D-26..D-30 + D-40.
  - `app/persistence/repos/stats.py` — `StatsRepo(db).overview(range, granularity, from_, to)`. Holds the SQL for D-31..D-33.
  - `app/persistence/repos/agents.py` (extends Phase 5's `AgentRepo` if it lives there, else new) — `AgentRepo(db).list_all()`, `AgentRepo(db).get_by_key(key)`, `AgentRepo(db).update_by_key(key, *, model, instructions, admin_id)`. Phase 5 D-22 already exposes `get_all_by_key()` returning a dict — Phase 6 adds the list/get/update methods. Researcher verifies file location at plan-write.
  Pydantic schemas live in `app/api/admin/schemas.py` (Phase 3 D-10 location). Researcher names every model at plan-write (`ConversationListItem`, `ConversationListResponse`, `ConversationDetailResponse`, `TurnDetail`, `ToolCallDetail`, `ChatKitItemSummary`, `AgentConfigResponse`, `AgentConfigUpdateRequest`, `AvailableModelsResponse`, `StatsOverviewResponse`, etc.). All models use `model_config = ConfigDict(extra='forbid')`.

- **D-50 (delegated): Test posture for the WS endpoint — `httpx-ws` + `httpx.AsyncClient` against an in-process FastAPI app.** Phase 4 D-09 + Phase 5 already established `httpx.AsyncClient` + `pytest-asyncio` + monkey-patched `Runner.run_streamed` as the canonical backend test pattern. `httpx-ws` (or Starlette's `TestClient.websocket_connect` if `httpx-ws` is heavyweight) gives us real WS roundtrip without spinning a uvicorn process. Researcher picks the lib at plan-write; preference is `httpx-ws` because it composes with the existing `AsyncClient` fixtures.
  - `tests/test_admin_conversations_list.py` — filter/pagination matrix.
  - `tests/test_admin_conversation_detail.py` — turn/tool_call/chatkit_items shape.
  - `tests/test_admin_agents.py` — list/get/PATCH validation matrix; including `model not in available_models → 422`.
  - `tests/test_admin_stats_overview.py` — fixture set with known durations + tokens; assert percentile_cont buckets and comparison-period delta_pct.
  - `tests/test_admin_ws_conversation.py` — connect with valid + invalid subprotocol; assert snapshot frame; publish to bus; assert frame received with correct `seq` + `server_ts`; assert ping frame after 30s idleness (use `freezegun` or similar).
  - `tests/test_pubsub_bus_protocol.py` — D-39 protocol surface assertion.
  - `tests/test_admin_no_unauth.py` — assert every new REST endpoint returns 401 without bearer (Phase 3 inheritance check).

- **D-51 (delegated): No Alembic migration in Phase 6.** All tables (`conversations`, `turns`, `tool_calls`, `agent_configs`, `chatkit_items`, `chatkit_attachments`, `admin_users`) shipped by Phase 3 + Phase 4. Phase 6 only reads + the agents PATCH writes to existing columns (`updated_at`, `updated_by_admin_id`, `model`, `instructions`). NO schema changes. Phase 6 may add SQL indexes for query performance — researcher decides at plan-write whether `turns(conversation_id, started_at)` and `turns(completed_at)` pay for themselves at v1 demo scale; if yes, a single migration ships those indexes.

- **D-52 (delegated): No new env vars.** Phase 6 uses existing settings (`jwt_secret`, `jwt_ttl_hours`, etc.). The existing `.env.example` Phase-3-tagged group is sufficient. NO Phase 6 group tag added.

- **D-53 (delegated): WS handler is server-only after accept — no client→server messages handled.** Per ARCHITECTURE §4.2 ("server → client only — clients send no frames after connect"). The pump loop does NOT call `websocket.receive_*`. If the FE accidentally sends a frame, it's dropped silently (asyncio task on receive side doesn't exist). Trade-off: no explicit "subscribe/unsubscribe" client messages — every WS connection is bound to one `conversation_id` from the URL path. v2 may flip this if the admin wants to follow multiple conversations from one socket.

- **D-54 (delegated): `/stats/overview` response time-bucket boundaries.** Volume-series buckets are aligned to UTC `date_trunc('hour' | 'day', t)` boundaries (Postgres native function). Bucket boundary semantics: `[bucket_start, bucket_start + interval)`. Right-open intervals match the `[from, to)` filter shape. FE renders bucket labels in admin's local timezone (Phase 7 concern — server stays UTC).

- **D-55 (delegated): Tool-usage breakdown shape — `[{tool, count, error_count}]`.** Per-tool count of `tool_calls.tool_name` rows in the period, plus count of those with `error IS NOT NULL`. FE renders as a stacked bar (success vs error) or a table — researcher's Phase 7 concern. `count` excludes pings/internal calls; only `tool_calls` rows.

- **D-56 (delegated): `Conversation.last_activity_at` is the source of truth for "last activity"** in both the list response and the default sort (D-28). Phase 5 PersistRunHooks updates this column on every `on_agent_end` per the `conversation.py` model docstring. Phase 6 reads, doesn't write.

- **D-57 (delegated): WS rate limiting — none in v1.** Single admin user; in-process bus drops on full queue (Phase 5 D-21). Documented as v2 concern if commercial forks expose multi-admin live views.

- **D-58 (delegated): Lossy-bus diagnostic — surface `bus_events_dropped_total` in `/stats/overview` ?** Researcher's call. Phase 5 D-21 + the bus.py docstring already expose this counter via `/metrics`. Phase 6 does NOT need to surface it in the dashboard for v1; Phase 8 Grafana panel can scrape it directly. v2 if admin demand emerges.

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Project-level (must-read)
- `.planning/PROJECT.md` — §"Active" requirements; §"Constraints" (REST default + WS only for live chat-history); §"Key Decisions" (REST default + WS only for live-chat-history streaming; per-agent model selection editable from admin; backend DB is source of truth for conversations).
- `.planning/REQUIREMENTS.md` — Phase 6 maps to **REST-01..REST-06, WS-01..WS-04, AUTH-05 (server-side WS protocol), AUTH-06 (server-side logout endpoint stub — already shipped Phase 3)** = 12 requirements. Phase 7 admin frontend reqs (AFE-*, DASH-*, CONV-*, AGNT-*) are out of scope here.
- `.planning/ROADMAP.md` §"Phase 6: Admin REST + WebSocket Live Stream" — Goal, 5 success criteria, guardrails referencing PITFALLS #3, #8, #15. **Research flag (load-bearing for Phase 7 reading):** WS reconnection UX, snapshot-replay merge with live events, sequence-number protocol for resync. Phase 6 owns the SERVER side of these (D-35..D-38); Phase 7 owns the CLIENT side.
- `CLAUDE.md` — Convention summary; "Conventions" section is authoritative:
  - "REST default; WebSocket only for the admin live conversation-detail stream. No WS proliferation." → D-48 confirms a single WS endpoint at `/api/admin/ws/conversations/{id}` (WS-04 hard cap).
  - "Single-worker uvicorn in v1. In-process WS pubsub depends on it. Documented swap path: replace `ConversationBus` with Redis pub/sub through the same interface." → D-39 satisfies via the OR clause + Protocol-surface unit test.
  - "Tool input models use concrete typed fields with `model_config = ConfigDict(extra='forbid')`." → applied to all PATCH/POST request bodies + all response models in Phase 6 (D-42, D-49).
  - "Backend Postgres is the source of truth for conversations." → D-40's snapshot reads turns + tool_calls + chatkit_items from Postgres; bus is transport for live updates only.

### Stack & architecture (must-read for planner)
- `.planning/research/STACK.md`:
  - §"Core Technologies — Main Backend": FastAPI 0.136, Pydantic v2, SQLAlchemy 2.0 async, asyncpg, PyJWT (Phase 3 D-08 jwt-only choice). `httpx-ws` (or Starlette TestClient.websocket_connect) for WS testing — researcher picks at plan-write.
  - §"What NOT to Use": no `passlib` / `python-jose` (Phase 3); no custom `BaseAgent` / `IChatService` (Phase 5); no per-token streaming on the bus (Phase 5 D-11).
- `.planning/research/ARCHITECTURE.md`:
  - **§3.7** — `ConversationBus` canonical sketch. Phase 5 D-21 + D-25 implemented the bus; Phase 6 consumes via `bus.subscribe(conv_id)` per the sketch.
  - **§3.8** — Admin auth = JWT bearer; `Authorization: Bearer <token>`. Phase 3 D-10 implemented; Phase 6 inherits.
  - **§4.1** — Admin REST surface table. **Superseded by this CONTEXT.md in two specific rows:**
    - Conversations list filter set: REST-01 verbatim wins (D-27); ARCHITECTURE's `min_turns/max_turns` are dropped.
    - Stats endpoints: single `/stats/overview` wins (D-31); ARCHITECTURE's four-endpoint split (`/overview`, `/volume`, `/latency`, `/tool-usage`) is superseded.
  - **§4.2** — WebSocket protocol. **Largely honored by this CONTEXT.md, with one explicit override:**
    - Frame envelope: ARCHITECTURE shows `{type, data}` only; Phase 6 adds `seq` + `server_ts` per D-36 (Pitfall #15 guardrail).
    - `tool_calls_by_turn` map vs embedded shape: D-40 supersedes — tool_calls embedded under each turn.
    - `token_delta` frame: explicitly excluded (Phase 5 D-11 honored).
  - **§11 Pattern 4** — In-process bus, swap-ready interface. D-39 honors via Protocol-surface unit test.
  - **§12 Anti-Pattern 1** — Wrapping ChatKit / Agents SDK behind custom abstractions (Pitfall #2). Phase 6 adds NO new wrappers — only HTTP routes + repository methods.
- `.planning/research/PITFALLS.md`:
  - **#3** Multi-worker uvicorn breaks in-process WS pub/sub silently → D-39 (pin --workers 1, test bus Protocol).
  - **#8** SQLAlchemy 2 async session lifecycle mistakes leak connections under WebSocket load → D-47 (acquire-and-release per WS message; do NOT hold session for WS lifetime). Researcher to verify pool sizing in Phase 8.
  - **#15** TanStack Query cache + WebSocket double-source-of-truth in admin live-chat view → D-35 (snapshot-on-every-connect; FE merges via `queryClient.setQueryData`); D-36 (`seq` envelope for FE de-duplication). Phase 7 owns the FE-side mitigation; Phase 6 owns the server contract that makes it possible.
  - **#4** Hardcoded model IDs → D-42 (PATCH validates `model` against `app.state.available_models`).
- `.planning/research/SUMMARY.md` — Cross-cutting research synthesis.
- `.planning/research/FEATURES.md` — Feature matrix (admin observability rows).

### Phase 1–5 carry-forward (locked)
- `.planning/phases/01-foundation-build-harness/01-CONTEXT.md` — Phase 6 inherits:
  - **D-04** production-shape Dockerfile (NO Phase 6 changes).
  - **D-08** container-as-canonical-execution (everything via `docker compose exec -T backend uv run …`).
  - **D-12** `org_id` ADR (Phase 6 SELECT/UPDATE always filter by `org_id = SINGLE_TENANT_ORG_ID`).
  - **D-14** Layered LLM-mocking strategy — Phase 6 unit tests don't hit OpenAI; the bus is fed by directly calling `bus.publish(...)` in fixtures.
- `.planning/phases/02-dummy-crm-service-seed/02-CONTEXT.md` — NOT directly relevant. Phase 6 doesn't touch CRM; CRM tools are Phase 5 territory.
- `.planning/phases/03-backend-foundations-admin-auth/03-CONTEXT.md` — Phase 6 inherits:
  - **D-08** `Turn`, `ToolCall`, `AgentConfig` tables shipped Phase 3 (Phase 5 fills them, Phase 6 reads + writes agent_configs).
  - **D-10** `/api/admin` mounting strategy (`public_router` for `/auth/login`, `authenticated_router` with router-level `Depends(get_current_admin)` for everything else). Phase 6 mounts conversations/agents/stats sub-routers under `authenticated_router`. WS gets its own non-protected sub-router because subprotocol auth doesn't compose with HTTP bearer dep — auth is parsed inside the handler (D-46).
  - **D-11** structlog JSON logging with `conversation_id` + `turn_id` contextvars. Phase 6 admin handlers add `admin_id` to log records (researcher: extend the contextvar set or just `logger.bind` per-handler).
  - **D-13** module-level `app = FastAPI(lifespan=lifespan)`. Phase 6 doesn't extend lifespan (bus + crm_client + available_models all bound by Phase 5).
  - **D-14** `SessionDep` async-generator session pattern. Phase 6 REST endpoints use; Phase 6 WS handler uses for the snapshot read THEN releases (Pitfall #8).
  - **AUTH-04** `/api/admin/*` returns 401 on missing/invalid bearer — Phase 6's new endpoints inherit this guarantee for free via the `authenticated_router` mount.
  - **D-17** mypy override / Ruff lockstep — Phase 6 may need entries for `httpx_ws` if researcher picks it.
- `.planning/phases/04-chatkit-integration/04-CONTEXT.md` — Phase 6 inherits:
  - PgChatKitStore writes `chatkit_items` (user + assistant messages). The Phase 6 conversation-detail snapshot reads these alongside `turns` + `tool_calls`.
  - User-session cookie posture stays unchanged. Phase 6 does NOT touch chat auth; admin auth is independent.
- `.planning/phases/05-multi-agent-ai-core-persist-observability/05-CONTEXT.md` — Phase 6 inherits:
  - **D-09** one Turn row per agent invocation (handoff = multiple Turns sharing conversation_id). Phase 6's `agent` filter (D-27) and `agents_involved` array (D-40) honor this.
  - **D-10** `try/finally` crash cleanup → `Turn.error` is the source of truth for "this conversation had a failed turn". Phase 6 surfaces in conversation detail (D-40's TurnDetail.error field) but NOT in list status filter (D-26).
  - **D-11** five `ConversationBus` event types — Phase 6 WS pumps all five into the live stream verbatim (D-36).
  - **D-12** Pydantic discriminated-union event schema → Phase 6 WS handler does `event.model_dump(mode="json")` directly per D-47.
  - **D-14** dynamic `/v1/models` load → `app.state.available_models` is the source of truth for D-42 + D-44.
  - **D-21** `ConversationBus` lossy-by-design (drop-on-full + drop-on-no-subscriber with diagnostic counter) → D-35 (snapshot-on-every-connect avoids assuming at-least-once).
  - **D-22** `agent_configs` seeded with 4 rows by `make seed-agents` → Phase 6's GET /agents reads these 4 rows; PATCH /agents/{key} updates.
  - **D-23** Prometheus collectors fire real values from PersistRunHooks → Phase 6 does NOT touch metrics; Phase 8 Grafana scrapes from Phase 5's collectors directly.
  - **D-25** `app.state.bus = ConversationBus()` in lifespan → Phase 6 reads `request.app.state.bus` (REST does not need it; WS handler does).
  - **AGNT-05 / AI-05 SC3** — `AgentFactory` rebuilds graph per request → Phase 6 PATCH /agents takes effect on next user message without restart. Test surface lives in Phase 7 E2E; Phase 6 backend test asserts the row update + returns updated row.

### Conventions and operational context
- `docs/adr/0001-org-id-convention.md` — every Phase 6 SELECT/UPDATE filters by `org_id = SINGLE_TENANT_ORG_ID` (Phase 1 D-12 helper from `app.persistence.base`).
- `FORK_CHECKLIST.md` §1–§3 — Phase 6 adds NO new fork concerns. Admin REST + WS surface ports cleanly to commercial forks once they swap the `ConversationBus` for Redis (documented swap path).
- `docs/branching.md` — Phase 1 trunk policy; Phase 6 work follows.

### Reference material (read-only — do not modify)
- `PROJECT_KICKOFF.md` (repo root) — kickoff doc; not directly relevant to Phase 6.
- **External (not in this repo):**
  - `openai/openai-agents-python` — already consumed in Phase 5; Phase 6 doesn't touch agents code.
  - FastAPI docs — `WebSocket` + `websocket.accept(subprotocol=...)` API. Researcher confirms current API at plan-write.
  - `httpx-ws` (or Starlette `TestClient.websocket_connect`) — Phase 6 test posture; researcher picks lib at plan-write.

### Operational state files
- `.env.example` — NO Phase 6 additions (D-52). All needed env vars exist.
- `docker-compose.yml` — NO Phase 6 changes.
- `services/backend/Dockerfile` — NO Phase 6 changes (`--workers 1` already pinned by Phase 5 D-25).
- `services/backend/alembic/` — NO new migration in Phase 6 unless researcher decides indexes pay for themselves at plan-write (D-51).
- `services/backend/app/` — Phase 6 ADDS:
  - `app/api/admin/conversations.py` — list + detail handlers; reads `ConversationRepo`.
  - `app/api/admin/agents.py` — list + get + PATCH + sibling `/models` handlers; reads `AgentRepo`.
  - `app/api/admin/stats.py` — single `/overview` handler; reads `StatsRepo`.
  - `app/api/admin/ws.py` — single WS endpoint; calls `authenticate_ws` then `ConversationRepo.get_full_detail` then pumps from `bus.subscribe(conv_id)`.
  - `app/api/admin/__init__.py` — extend Phase 3's mount table to include the four new sub-routers per D-48.
  - `app/api/admin/schemas.py` — append: `ConversationListItem`, `ConversationListResponse`, `ConversationDetailResponse`, `TurnDetail`, `ToolCallDetail`, `ChatKitItemSummary`, `AgentConfigResponse`, `AgentConfigUpdateRequest`, `AvailableModelsResponse`, `StatsOverviewResponse` + nested.
  - `app/auth/ws.py` — `authenticate_ws(websocket, session) -> AdminUser` per D-46.
  - `app/persistence/repos/__init__.py` (NEW directory)
  - `app/persistence/repos/conversation.py` — `ConversationRepo`.
  - `app/persistence/repos/stats.py` — `StatsRepo`.
  - `app/persistence/repos/agents.py` — extend Phase 5's `AgentRepo` (or move and extend if it lives elsewhere).
  - `tests/test_admin_conversations_list.py`
  - `tests/test_admin_conversation_detail.py`
  - `tests/test_admin_agents.py`
  - `tests/test_admin_stats_overview.py`
  - `tests/test_admin_ws_conversation.py`
  - `tests/test_pubsub_bus_protocol.py`
  - `tests/test_admin_no_unauth.py`
- Edits:
  - `app/api/admin/__init__.py` — mount the four new sub-routers per D-48.
  - `services/backend/app/pubsub/bus.py` — append a comment explaining the single-worker dependency + Redis swap path (D-39).

### Locked decisions (carrying forward — do NOT re-litigate during planning)
- WS-04 hard cap: `/api/admin/ws/conversations/{id}` is the ONLY WS endpoint in v1.
- Single-worker uvicorn pinned (BEND-07 / Pitfall #3) — `ConversationBus` in-process; Redis swap path documented, not built.
- Bus event surface = 5 Phase 5 events (no token deltas, no new event types).
- Admin auth = JWT bearer (Phase 3 D-10) for REST; subprotocol JWT for WS (D-46).
- All admin REST endpoints inherit `Depends(get_current_admin)` via `authenticated_router` mount (Phase 3 D-10).
- All Pydantic models use `model_config = ConfigDict(extra='forbid')` (CLAUDE.md convention).
- Native FastAPI / Pydantic only — no custom router base classes, no service-layer wrappers (Pitfall #2 / CLAUDE.md).
- `org_id` on every persistence row Phase 6 reads/writes (ADR 0001).
- pydantic-settings is the ONLY config read mechanism; `.env` is the ONLY config file (FOUND-04).
- Container as canonical execution environment — `docker compose exec -T backend uv run …` (Phase 1 D-08).

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- **`services/backend/app/api/admin/__init__.py`** (Phase 3 D-10) — mount table with `public_router` (no auth) + `authenticated_router` (`Depends(get_current_admin)` applied router-level). Phase 6 adds 4 new sub-routers under this; the auth guard fires automatically for the 3 protected ones.
- **`services/backend/app/api/admin/auth.py`** (Phase 3) — Phase 6 does NOT modify; the `/auth/login`, `/auth/logout`, `/auth/me` surface stays as-is. AUTH-06's logout is already covered.
- **`services/backend/app/auth/dependencies.py`** (Phase 3) — `get_current_admin` is the bearer dep Phase 6 REST inherits via the authenticated_router. Defense-in-depth pattern (`algorithms=["HS256"]` list + `(jwt.InvalidTokenError, ValueError)` catch) is mirrored in D-46's WS auth helper.
- **`services/backend/app/auth/jwt.py`** (Phase 3) — `decode_token(token: str) -> AdminTokenPayload`. Phase 6 D-46 calls it directly from the WS auth helper.
- **`services/backend/app/persistence/models/conversation.py`** (Phase 4) — `Conversation { id, org_id, user_name, created_at, ended_at, last_activity_at, title }`. Phase 6 reads via `ConversationRepo`. `last_activity_at` updated by Phase 5 PersistRunHooks; Phase 6 reads in list (sort) + detail (display). `ended_at` drives D-26 status derivation.
- **`services/backend/app/persistence/models/turn.py`** (Phase 3 + Phase 5 D-09 fill) — `Turn { id, org_id, conversation_id, agent_name, role, content, started_at, completed_at, duration_ms, input_tokens, output_tokens, total_tokens, reasoning_tokens, model, error }`. Phase 6 detail surfaces all fields per D-40. `error` filter is NOT in the list query (D-26) but IS surfaced in detail for admin triage.
- **`services/backend/app/persistence/models/tool_call.py`** (Phase 3 + Phase 5 D-09 fill) — `ToolCall { id, org_id, turn_id, tool_name, args (JSONB), result (JSONB), started_at, completed_at, duration_ms, error }`. Phase 6 detail embeds under turns per D-40.
- **`services/backend/app/persistence/models/agent_config.py`** (Phase 3 + Phase 5 D-22 seed) — `AgentConfig { id, org_id, key (unique), display_name, model, instructions, updated_at, updated_by_admin_id }`. Phase 6 GET reads, PATCH updates `model`/`instructions`/`updated_at`/`updated_by_admin_id` per D-42.
- **`services/backend/app/persistence/models/chatkit_item.py`** (Phase 4) — Phase 6 detail reads (user + assistant messages). The detail snapshot joins this with `turns` for the full UI rendering picture (CONV-06).
- **`services/backend/app/persistence/models/admin_user.py`** (Phase 3) — `AdminUser { id, email, password_hash, created_at, last_login_at }`. Phase 6 D-42 writes `agent_configs.updated_by_admin_id = current_admin.id`.
- **`services/backend/app/pubsub/bus.py`** (Phase 5 D-21 + D-25) — `ConversationBus.subscribe(conv_id) -> Queue / unsubscribe / publish`. Phase 6 WS handler subscribes per connection.
- **`services/backend/app/pubsub/events.py`** (Phase 5 D-12) — Pydantic discriminated union of 5 events. Phase 6 WS handler does `event.model_dump(mode="json")` directly into the wire frame `data` field per D-47.
- **`services/backend/app/main.py`** (Phase 3 D-13 + Phase 5 D-14, D-25) — `app.state.bus`, `app.state.crm_client`, `app.state.available_models` already bound. Phase 6 reads `state.bus` (WS) and `state.available_models` (PATCH validate + GET /agents/models).
- **`services/backend/app/agents/repo.py`** (Phase 5 D-22) — `AgentRepo(db).get_all_by_key()` returns `dict[key, AgentConfig]`. Phase 6 extends with list/get/update methods per D-49 (or moves to `app/persistence/repos/agents.py` if researcher prefers — same code, new home).
- **`services/backend/app/db.py`** (Phase 3) — `SessionDep`. Phase 6 REST endpoints use; WS handler uses for the snapshot read THEN releases (Pitfall #8 / D-47).

### Established Patterns
- **`/api/admin/*` mount strategy** (Phase 3 D-10) — `public_router` + `authenticated_router` split with router-level `Depends(get_current_admin)`. Phase 6 mounts under `authenticated_router` for REST; WS gets a sibling router with subprotocol auth inside the handler (D-48).
- **Pydantic schemas in `app/api/admin/schemas.py`** (Phase 3) — Phase 6 appends; never extracts into a per-endpoint schema file (research shows the centralised file is fine for this surface area).
- **Repository pattern** (Phase 3 + Phase 5) — handler-thin, repo-fat. SQL lives in repo; handlers orchestrate auth + repo + Pydantic shape. D-49 mirrors.
- **`org_id` filtering on every query** (ADR 0001) — Phase 6 selects always include `WHERE org_id = SINGLE_TENANT_ORG_ID`.
- **Defense-in-depth JWT decode** (Phase 3 + 03-11 gap closure) — `algorithms=["HS256"]` list + `options={"require": [...]}` + `(jwt.InvalidTokenError, ValueError)` catch. D-46 mirrors for the WS auth helper.
- **`pytest + pytest-asyncio + httpx.AsyncClient`** (Phase 4 D-09) — Phase 6 extends with `httpx-ws` (or Starlette TestClient WS) for WS endpoint testing.
- **Container-as-canonical** (Phase 1 D-08) — `docker compose exec -T backend uv run pytest …` for Phase 6 test runs.

### Integration Points
- **`backend:8000` (internal) / `localhost:8000` (host)** — admin frontend (Phase 7) connects to these. WS uses `ws://backend:8000/api/admin/ws/conversations/{id}` from inside compose, `ws://localhost:8000/...` from host browser.
- **`infra/postgres/init.sql`** — NO Phase 6 changes. All tables shipped by Phase 3 + Phase 4.
- **`env_file: .env`** — NO Phase 6 reads beyond what's already in place (jwt_secret, etc.).
- **Pre-commit hooks** — Ruff custom rule (Pitfall #6) doesn't apply (no agents code in Phase 6); standard Ruff + Prettier + ESLint apply to new files.
- **Phase 5 hand-off (consumed):**
  - `Turn`, `ToolCall`, `AgentConfig` rows are populated → Phase 6 list + detail + agents endpoints have real data to read.
  - `app.state.available_models` populated by Phase 5 D-14 → Phase 6 PATCH validates against this; GET /agents/models exposes it.
  - `app.state.bus = ConversationBus()` lifespan binding → Phase 6 WS handler subscribes.
  - 5-event discriminated union → Phase 6 WS pumps verbatim with envelope.
  - Single-worker uvicorn pin → Phase 6 D-39 documents + tests the bus Protocol.
- **Phase 7 hand-off (produced):**
  - REST endpoints feed TanStack Query keys: `['conversations', filters]`, `['conversation', id]`, `['agents']`, `['agents', 'models']`, `['stats', range, granularity]`.
  - WS endpoint feeds the "Live" toggle on conversation detail (CONV-09); FE merges via `queryClient.setQueryData(['conversation', id], …)` per Pitfall #15. The `seq` envelope (D-36) is the FE's de-duplication primitive.
  - PATCH /agents/{key} returning the updated row lets Phase 7 AGNT-04 do an optimistic update + refetch; AGNT-05's "next message takes effect without restart" is verified end-to-end in Phase 7.
- **Phase 8 hand-off (downstream observability):**
  - `/stats/overview` SQL shape becomes the source of truth Grafana panels mirror (TOOL-02). Researcher in Phase 8 may decide to ship a parallel `prometheus.metrics` exposition; Phase 6 does NOT pre-empt that.
  - `bus_events_dropped_total` counter (Phase 5 D-21) is the diagnostic Phase 8 Grafana panel scrapes for "WS reliability"; Phase 6 does NOT surface in admin dashboard for v1.
- **No CRM coupling** — Phase 6 does NOT call CRM HTTP endpoints. Phase 5's `CrmClient` is irrelevant here.

</code_context>

<specifics>
## Specific Ideas

- **User explicitly chose `status = active|ended` (binary, derived from `ended_at`)** (D-26) — declined the three-value option (active|ended|failed) and the Conversation.status enum migration. Failed conversations surface only in detail view. **Researcher MUST NOT add a `status` enum column or a third value.**
- **User explicitly chose REST-01 verbatim filter set** (D-27) — declined ARCHITECTURE §4.1's `min_turns/max_turns`. **Researcher MUST treat ARCHITECTURE §4.1 conversations row as superseded.**
- **User explicitly chose offset/limit pagination with total count** (D-30) — declined cursor-based + count-less variants. **Researcher MUST NOT propose keyset pagination.**
- **User explicitly chose default page_size=50, max=200** (D-29) — declined the recommended `default 25, max 100` and the conservative `default 20, max 50`. **Researcher MUST NOT pick a different default.**
- **User explicitly chose single `/stats/overview` endpoint** (D-31) — declined ARCHITECTURE §4.1's four-endpoint split and the hybrid. **Researcher MUST NOT split into multiple stats endpoints.**
- **User explicitly chose Postgres `percentile_cont` for p50/p95** (D-32) — declined application-side and HdrHistogram. **Researcher MUST use percentile_cont.**
- **User explicitly chose same-window-immediately-prior comparison period** (D-33) — declined WoW/YoY toggle and "no comparison". Each metric carries `{current, previous, delta_pct}`. **Researcher MUST NOT skip the comparison period.**
- **User explicitly chose no cache in v1** (D-34) — declined LRU and Redis. Documented swap path for Phase 8 if pressure shows. **Researcher MUST NOT add a cache layer in Phase 6.**
- **User explicitly chose snapshot-on-every-connect; no replay** (D-35) — declined `?since=<seq>` replay-from-DB and bus-side ring buffer. **Researcher MUST NOT add a replay endpoint or ring buffer in Phase 6.**
- **User explicitly chose `{seq, server_ts, type, data}` envelope** (D-36) — declined "only server_ts" and "no envelope". `seq` monotonic per connection, resets on reconnect, starts at 0 on snapshot. **Researcher MUST NOT use a different envelope shape.**
- **User explicitly chose server-sent ping every 30s of WS idleness** (D-38) — declined TCP-only and WS-protocol-level pings. Counted in seq stream. **Researcher MUST NOT skip the heartbeat.**
- **User explicitly chose pin --workers 1 + bus Protocol unit test for SC #5** (D-39) — declined "ship Redis impl" and "both". **Researcher MUST NOT add a Redis dep in Phase 6.**
- **User explicitly chose tool_calls embedded under each turn** (D-40) — declined ARCHITECTURE §4.2's `tool_calls_by_turn` map and flat arrays. WS snapshot uses same shape. **Researcher MUST NOT use a different conversation-detail shape.**
- **User explicitly chose `/agents/{key}` URL identifier** (D-41) — declined `/agents/{id}` UUID and the dual-form variant. CONTEXT.md locks REST-04's literal `'{id}'` to mean `'{key}'`. **Researcher MUST use natural string keys in agent URLs.**
- **User explicitly chose `{model?, instructions?}` PATCH body** (D-42) — declined the variant that adds `display_name` to the editable set. **Researcher MUST NOT expose display_name in PATCH.**
- **User explicitly chose sibling `GET /api/admin/agents/models` endpoint** (D-44) — declined embedding available_models in the agents list response and per-row embedding. **Researcher MUST NOT embed available_models in the agents list response.**

</specifics>

<deferred>
## Deferred Ideas

### From this discussion
- **`?status=failed` filter in conversations list** — D-26 limits status to binary (active|ended). v2 if real demand emerges; would be a single EXISTS subquery added to the list filter.
- **Conversation.status enum column** (Phase 5 amendment) — D-26 explicitly avoids. v2 only if a fork has commercial reasons to denormalise.
- **Cursor-based (keyset) pagination** — D-30 chose offset/limit. v2 if a fork hits >100k conversations; documented swap path.
- **Per-widget split stats endpoints** (`/stats/volume`, `/stats/latency`, `/stats/tool-usage`, `/stats/durations`) — ARCHITECTURE §4.1's shape. D-31 chose the single `/overview`. v2 only if a fork wants per-widget cache keys; can be added without changing the response schema (just project sub-objects out).
- **WoW / YoY comparison period toggle** — D-33 locks same-window-immediately-prior. v2 once project has >30 days of history that makes WoW meaningful.
- **Redis-TTL cache on `/stats/overview`** — D-34 ships zero cache. v2 / Phase 8 if Grafana shows pressure.
- **`?since=<seq>` WS replay-from-DB** — D-35 avoids. v2 only if reconnect-without-resnapshot becomes a real demand; needs care because handoff events are bus-only and can't be replayed from DB.
- **Bus-side ring buffer (last N events per conversation)** — Phase 5 D-21 + D-35 avoid. v2 / Phase 8 only if persistent reconnect-resync becomes a real demand.
- **Token-delta WS frames** (`{type:'token_delta'}`) — Phase 5 D-11 + this CONTEXT.md D-36 explicitly exclude. v2.
- **Redis-backed `ConversationBus` impl** — D-39 documents swap path; Phase 6 doesn't build. v2 / commercial fork concern.
- **Editable `display_name` on agents** — D-42 limits to `{model, instructions}`. v2 if forks want admin re-labelling without code change.
- **Audit log of admin agent edits** — REQUIREMENTS Out of scope (FUT-03). v2.
- **Per-agent prompt version history / diff viewer** — REQUIREMENTS Out of scope (FUT-08). v2.
- **A/B testing framework for prompts/models** — REQUIREMENTS Out of scope (FUT-09). v2.
- **AI cost / token-spend dashboard widgets** — REQUIREMENTS Out of scope (Phase 5 D-26 deferral). v2 (COST-01..COST-03).
- **Admin filter on conversations: "show me only the broken ones"** — D-26 deferral. v2 if real demand emerges.
- **Multi-conversation WS subscribe (one socket follows N conversations)** — D-53 limits to one conversation per socket. v2.
- **Per-admin WS rate limiting** — D-57 deferral. v2 if multi-admin fork emerges.
- **Surfacing `bus_events_dropped_total` in the admin dashboard** — D-58 deferral. Phase 8 Grafana scrapes /metrics directly; admin dashboard can wait.
- **Indexes on `turns(conversation_id, started_at)` and `turns(completed_at)`** — D-51 leaves to researcher's call at plan-write. If skipped in Phase 6, Phase 8 may need to add as part of seed-load polish.

### Implicit deferrals (already mapped in ROADMAP.md)
- All admin frontend pages (Login, Dashboard, Conversations List, Conversation Detail, Agents) — **Phase 7** (AFE-*, DASH-*, CONV-*, AGNT-*).
- TanStack Query + WS double-source-of-truth handling on the FE side — **Phase 7** (Pitfall #15 client side).
- WS reconnection UX (auto-reconnect, "Live" toggle, "Connecting…" / "Reconnecting…" indicators) — **Phase 7** (CONV-09/CONV-10).
- Grafana dashboard provisioning that mirrors `/stats/overview` — **Phase 8** (TOOL-02..TOOL-04).
- Cassette-based LLM mocks for fully-offline `make test` — **Phase 8** (TEST-05). Phase 6 backend tests don't hit OpenAI; the bus is fed via direct `bus.publish(...)` in fixtures.
- 50+ realistic seeded conversations (faker names, varied lengths, durations, tool-call counts) so the dashboard isn't empty in demos — **Phase 8** (POL-01..POL-02). Phase 6 tests use minimal fixture data.
- Multi-stage Dockerfile production polish — **Phase 8** (DEPL-01..DEPL-04).

### Reviewed Todos (not folded)
None — `gsd-sdk query todo.match-phase 6` not run during this discussion (no pending todos detected). Researcher confirms at plan-write.

</deferred>

---

*Phase: 06-admin-rest-websocket-live-stream*
*Context gathered: 2026-05-04*
