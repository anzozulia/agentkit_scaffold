# Phase 6: Admin REST + WebSocket Live Stream - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-05-04
**Phase:** 06-admin-rest-websocket-live-stream
**Areas discussed:** Conversation status & filters, Stats: one /overview vs split endpoints, WS resync strategy (Pitfall #15), Conversation detail shape + agent URL

---

## Conversation status & filters

### Q1 — What does 'status' mean for a conversation in REST-01?

| Option | Description | Selected |
|--------|-------------|----------|
| Active vs Ended only | Derived: ended_at IS NULL → 'active'; ended_at IS NOT NULL → 'ended'. Single binary, computed at query time, no schema change. The 'failed' notion is surfaced separately via has_errors / by counting Turn.error rows in the detail view, not via the list status filter. | ✓ |
| Active / Ended / Failed | Three values: 'failed' = at least one Turn.error in the conversation. Useful for admin triage. Adds an EXISTS subquery against turns; slightly more complex SQL but no schema change. | |
| Add Conversation.status enum column | Migrate Conversation table to add status: Mapped[ConversationStatus] (active|ended|failed). PersistRunHooks updates it on completion/error. More work + Phase 5 amendment. | |

**User's choice:** Active vs Ended only.
**Notes:** Failed conversations surface in detail view via Turn.error rows; v2 can add 'failed' to the status filter via an EXISTS subquery if real demand emerges.

### Q2 — Which filter set is canonical for GET /api/admin/conversations?

| Option | Description | Selected |
|--------|-------------|----------|
| REST-01 verbatim | ?from&to&status&has_tool_calls&agent&user_name&page&page_size. Matches REQUIREMENTS exactly. | ✓ |
| ARCHITECTURE §4.1 verbatim | ?from&to&user_name&agent&min_turns&max_turns&page&page_size. Drops 'status' and 'has_tool_calls'; adds turn-count range. | |
| Union of both | All of the above. More to test + more SQL paths. | |

**User's choice:** REST-01 verbatim.
**Notes:** ARCHITECTURE §4.1's min_turns/max_turns row is explicitly superseded by this CONTEXT.md.

### Q3 — Pagination shape for the conversations list?

| Option | Description | Selected |
|--------|-------------|----------|
| Offset/limit with total count | ?page=1&page_size=50; response: {items, page, page_size, total, has_next}. Matches ARCHITECTURE Page<T> + FE TanStack table widget. SQL = COUNT(*) + LIMIT/OFFSET. | ✓ |
| Cursor-based (keyset) | ?cursor=<opaque>&page_size=50; response: {items, next_cursor, has_next}. Stable under concurrent inserts, scales to millions. Loses 'X of Y' UX. | |
| Offset/limit without total count | Cheaper than option 1 (skips COUNT), keeps simple shape, but FE can't render 'X of Y'. | |

**User's choice:** Offset/limit with total count.
**Notes:** Acceptable at demo scale; documented swap path = keyset pagination if a fork hits >100k conversations.

### Q4 — Default + max page_size?

| Option | Description | Selected |
|--------|-------------|----------|
| Default 25, max 100 | Matches typical admin-table UX. TanStack table picker offers 25/50/100. | |
| Default 50, max 200 | More rows per page; fewer pagination clicks during a demo. Doubles worst-case payload size. Still cheap at demo scale. | ✓ |
| Default 20, max 50 | Conservative; mirrors many TailAdmin defaults. | |

**User's choice:** Default 50, max 200.

---

## Stats: one /overview vs split endpoints

### Q1 — How should the dashboard stats endpoints be structured?

| Option | Description | Selected |
|--------|-------------|----------|
| Single GET /stats/overview returns everything | One round-trip, one TanStack query, one set of empty/loading/error states (DASH-06). Matches REST-05 verbatim. | ✓ |
| Four split endpoints (ARCHITECTURE §4.1) | /stats/overview (KPIs), /stats/volume, /stats/latency, /stats/tool-usage. Per-widget cacheability + smaller payloads, but FE has to coordinate 4 queries to one time-range picker. | |
| Hybrid: /stats/overview (KPIs only) + per-chart endpoints | KPIs render fast on dashboard load, charts hydrate independently. More endpoints to test (5 total). | |

**User's choice:** Single GET /stats/overview returns everything.
**Notes:** ARCHITECTURE §4.1's four-endpoint split is explicitly superseded for v1.

### Q2 — How should p50/p95 latency be computed?

| Option | Description | Selected |
|--------|-------------|----------|
| Postgres percentile_cont in SQL | Native to Postgres 17. Single query per percentile group. Correct percentiles, not approximations. | ✓ |
| Application-side (numpy/statistics) | Pull all duration_ms rows into Python, compute percentile in-process. Bigger payloads + memory. | |
| Approximate (HdrHistogram / t-digest) | Cheap at large scale; overkill for v1; new dependency. | |

**User's choice:** Postgres percentile_cont.
**Notes:** Researcher confirms exact SQL shape against turns + tool_calls at plan-write. Index decisions deferred to plan-write.

### Q3 — How should the 'comparison period' (REST-05) work in the response?

| Option | Description | Selected |
|--------|-------------|----------|
| Same-window-immediately-prior | If range=7d, compare against the 7d immediately before. Response carries {volume.current, volume.previous, volume.delta_pct}. Standard dashboard idiom. | ✓ |
| Year-over-year / week-over-week toggle | Offer ?compare=prior_period|prior_week|prior_year. More flexible; mostly empty at v1 demo scale. | |
| No comparison period in v1 | Drop the 'with comparison period' wording from REST-05. Would need a REQUIREMENTS edit. | |

**User's choice:** Same-window-immediately-prior.

### Q4 — Caching strategy for /stats/overview at v1 demo scale?

| Option | Description | Selected |
|--------|-------------|----------|
| No cache; compute fresh on every request | Demo dataset is small. Postgres aggregates in <50ms. Zero infrastructure. | ✓ |
| In-process LRU with 30-second TTL | Cheap; survives nothing across restarts. Premature optimisation at this scale. | |
| Redis TTL cache (60s) | Adds Redis dep. Phase 1 lists Redis as 'as needed'. | |

**User's choice:** No cache.
**Notes:** Documented Redis-TTL swap path for Phase 8 if Grafana shows pressure.

---

## WS resync strategy (Pitfall #15)

### Q1 — What's the WS reconnection / resync contract?

| Option | Description | Selected |
|--------|-------------|----------|
| Snapshot-on-every-connect; no replay | Every WS connect (initial + reconnect) sends a full snapshot, then streams live events. FE merges via TanStack queryClient.setQueryData. Idempotent; survives bus loss. | ✓ |
| Snapshot + ?since=<seq> replay-from-DB | WS accepts ?since=<seq>; server queries DB for events emitted since that seq and replays before subscribing. Survives blips without re-downloading. Adds replay query path; handoff events live only on the bus, can't be replayed. | |
| Bus-side ring buffer (last N events per conversation) | Bus retains last 256 events per conversation. Phase 5 amendment. Heaviest option. | |

**User's choice:** Snapshot-on-every-connect; no replay.

### Q2 — What goes on every WS frame so the FE can de-dupe + order?

| Option | Description | Selected |
|--------|-------------|----------|
| seq (monotonic int per WS connection) + server_ts | {seq, server_ts, type, data}. seq starts at 0 on snapshot, increments per event in same connection. Resets on reconnect. | ✓ |
| Only server_ts (no seq) | FE de-dupes by (turn_id, type) tuple. Pitfall #15 explicitly mentions seq numbers. | |
| No envelope — raw event JSON only | FE de-dupes purely by IDs. Fails Pitfall #15 guardrail. | |

**User's choice:** seq + server_ts envelope.

### Q3 — WS keep-alive / heartbeat strategy?

| Option | Description | Selected |
|--------|-------------|----------|
| Server-sent ping frame every 30s | {type:'ping', seq, server_ts} every 30s of WS idleness. Defeats nginx default 60s idle close. Counted in seq stream. | ✓ |
| Rely on TCP keep-alive only | No application-level heartbeat. Fails behind reverse proxies that close idle WS connections. | |
| WebSocket protocol-level pings (RFC 6455) | Library-default; some proxies still drop them. More opaque. | |

**User's choice:** Server-sent ping frame every 30s.

### Q4 — How should the multi-worker SC #5 be satisfied?

| Option | Description | Selected |
|--------|-------------|----------|
| Pin --workers 1 with comment + test the bus interface | Dockerfile CMD already pins --workers 1. Phase 6 adds: code comment in bus + WS handler explaining single-worker dependency + swap path; unit test asserting ConversationBus interface. SC #5 OR clause satisfied. No Redis dep. | ✓ |
| Verify the swap path by writing the Redis impl behind a test | Implement RedisConversationBus + parametric test. Adds Redis dep + ~1d work. | |
| Both: pin --workers 1 AND ship the Redis bus | Maximum confidence; maximum scope. | |

**User's choice:** Pin --workers 1 + bus interface test.

---

## Conversation detail shape + agent URL

### Q1 — GET /api/admin/conversations/{id} response shape?

| Option | Description | Selected |
|--------|-------------|----------|
| tool_calls embedded under each turn | {conversation, turns: [{...turn fields, tool_calls: [...]}], chatkit_items: [...]}. Mirrors how Phase 7 CONV-07 renders. WS snapshot uses same shape. | ✓ |
| Flat + grouping map (ARCHITECTURE §4.2) | {conversation, turns, tool_calls_by_turn: {turn_id: [...]}}. Slightly smaller payload. Harder for FE per-turn rendering. | |
| Flat arrays (no grouping) | {conversation, turns, tool_calls (flat)}. FE re-groups by turn_id. Worst FE ergonomics. | |

**User's choice:** tool_calls embedded under each turn.
**Notes:** WS snapshot frame uses the same Pydantic schema (single source of truth between REST and WS).

### Q2 — Agent endpoint URL identifier?

| Option | Description | Selected |
|--------|-------------|----------|
| /agents/{key} — natural string key | Keys are 'triage' | 'order' | 'catalog' | 'returns'. Stable across DB rebuilds; readable in admin URLs; aligns with ARCHITECTURE §4.1 + Phase 5 D-22 seed pattern. | ✓ |
| /agents/{id} — UUID literal | Verbatim REST-04. UUID id less readable. | |
| Both: /agents/{id} where id accepts UUID OR key | Accept either form; route disambiguates. More test paths. | |

**User's choice:** /agents/{key}.
**Notes:** CONTEXT.md locks REST-04's literal '{id}' to mean '{key}'.

### Q3 — PATCH /agents/{key} request shape — what fields are editable?

| Option | Description | Selected |
|--------|-------------|----------|
| model + instructions only | {model?, instructions?}. Both optional. extra='forbid'. Server validates model against app.state.available_models. Sets updated_at + updated_by_admin_id. | ✓ |
| model + instructions + display_name | Adds display_name as editable so admins can re-label. Goes beyond REST-04. | |
| model + instructions + display_name + key | Allow renaming the natural key too. Breaks /agents/{key} stability. | |

**User's choice:** model + instructions only.

### Q4 — GET /api/admin/agents response shape?

| Option | Description | Selected |
|--------|-------------|----------|
| GET /agents returns just the agent list; expose models separately at GET /agents/models | Sibling endpoint dumps app.state.available_models. Phase 7 fetches both once on entering Agents page; both cache cleanly with TanStack. | ✓ |
| Embed available_models in GET /agents response | {agents: [...], available_models: [...]}. One round-trip. Repeats the models list on every fetch. | |
| Per-agent response carries available_models | Each agent row carries the models list. Worst payload size. | |

**User's choice:** Sibling /agents/models endpoint.

---

## Claude's Discretion

User did not select these gray areas — researcher and planner pick concrete details aligned with the locked decisions above and the Phase 1–5 precedents:

- **D-46:** WS auth helper shape — read Sec-WebSocket-Protocol, parse Bearer.<jwt>, resolve via decode_token + AdminUser lookup, accept with the same subprotocol echoed back. Close codes documented (1008/1011/1000).
- **D-47:** WS handler lifecycle — try/except/finally with bus unsubscribe + per-message session pattern (Pitfall #8 mitigation).
- **D-48:** WS endpoint mounting — dedicated APIRouter under /api/admin/ws because subprotocol auth doesn't compose with Depends(get_current_admin).
- **D-49:** Repository layout — handler-thin, repo-fat. Pydantic schemas in app/api/admin/schemas.py.
- **D-50:** Test posture — httpx-ws (or Starlette TestClient.websocket_connect) for WS endpoint; httpx.AsyncClient for REST.
- **D-51:** No new Alembic migration in Phase 6 unless researcher decides indexes pay for themselves at plan-write.
- **D-52:** No new env vars in Phase 6.
- **D-53:** WS handler is server-only after accept — no client→server messages handled.
- **D-54:** /stats/overview time-bucket boundaries via Postgres date_trunc, right-open intervals.
- **D-55:** Tool-usage breakdown shape — [{tool, count, error_count}].
- **D-56:** Conversation.last_activity_at is the source of truth for "last activity" sort + display.
- **D-57:** WS rate limiting — none in v1.
- **D-58:** bus_events_dropped_total NOT surfaced in admin dashboard for v1; Phase 8 Grafana scrapes /metrics directly.

---

## Deferred Ideas

Captured in CONTEXT.md `<deferred>` section — not duplicated here.

Highlights:
- ?status=failed filter (v2 if demand)
- Cursor-based pagination (v2 only at >100k scale)
- Per-widget split stats endpoints (v2)
- Token-delta WS frames (Phase 5 D-11 + D-36 explicit exclusion)
- Bus-side ring buffer / replay-from-DB (v2)
- Redis-backed ConversationBus (commercial fork concern)
- Editable display_name on agents (v2)
- Audit log of admin agent edits (FUT-03; v2)
- Multi-conversation WS subscribe (v2)
- Per-admin WS rate limiting (v2)

