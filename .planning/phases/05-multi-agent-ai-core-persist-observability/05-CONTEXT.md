# Phase 5: Multi-Agent AI Core + Persist Observability - Context

**Gathered:** 2026-05-04
**Status:** Ready for planning

<domain>
## Phase Boundary

Phase 5 delivers the AI core that the Phase 4 echo stub was holding the seat for, plus the single observability seam every later phase reads from:

- **Agents (4):** A `TriageAgent` plus three specialist subagents — `OrderLookupAgent`, `CatalogAgent`, `ReturnsAgent` — built natively on the OpenAI Agents SDK (`agents.Agent`, `agents.Runner`, `agents.function_tool`). One-way `Triage → {Order, Catalog, Returns}` topology only (AI-02 / Pitfall #12). No specialist→triage cycles in v1.
- **Tools:** Per-subagent CRM-backed `function_tool`s in `services/backend/app/crm_tools/` (the only allowed wrapper area for CRM coupling per CLAUDE.md "Conventions"). Concrete-typed Pydantic input models with `model_config = ConfigDict(extra='forbid')` enforced by a new `make test-tool-schemas` target (AI-04 / Pitfall #5). Per-subagent least-privilege — Order Lookup is read-only; only `ReturnsAgent` gets mutating tools (`cancel_order`, `create_return`) (Pitfall #10).
- **AgentFactory (per-request):** `AgentFactory(db).build_triage()` reads the 4 live `agent_configs` rows on every request and reconstructs the graph (model + instructions). Admin edits via Phase 7 take effect on the **next** user message — no restart (AI-05; ARCHITECTURE §3.4).
- **`PersistRunHooks` (the single observability seam):** subclass of `agents.RunHooks[AgentKitContext]`. The ONLY code path that writes `Turn` + `ToolCall` rows (OBS-01..OBS-03), observes the Phase-3-pre-staged Prometheus collectors (`ai_turn_duration_seconds`, `ai_tool_call_duration_seconds`, `conversations_total`, `turns_total`, `tool_calls_total` — Pitfall #18 cold-start mitigation continues to hold), and publishes typed lifecycle events to the new in-process `ConversationBus`.
- **`ConversationBus`:** in-process asyncio-queue pub/sub at `services/backend/app/pubsub/bus.py`, constructed in `app/main.py` lifespan, bound to `app.state.bus`, exposed to agents via `AgentKitContext.bus`. Single-worker uvicorn dependency (BEND-07 / Pitfall #3) — swappable to Redis pub/sub via the same interface for commercial forks (ARCHITECTURE §3.7 Pattern 4).
- **CRM HTTP client:** Singleton `httpx.AsyncClient` constructed in lifespan, bound to `app.state.crm_client`, exposed to tools via `AgentKitContext.crm: CrmClient`. Hand-written Pydantic response models in `services/backend/app/crm/schemas.py` (NO codegen — locked by REQUIREMENTS "Out of scope").
- **Dynamic model load (AI-09):** Backend lifespan hits OpenAI `/v1/models` once at startup, filters to `gpt-5*` family, caches the list on `app.state.available_models`. Phase 6 admin will validate `agent_config.model` saves against this list. Startup falls back to a baked-in seed if `/v1/models` fails (so demos boot offline-first after one warm fetch).
- **`agent_configs` seed:** Phase 5 fills the table Phase 3 shipped empty. Seeded via a new `make seed-agents` Make target (mirrors Phase 3 D-01/D-02 `make seed-admin` pattern); upsert by `key` (idempotent). Default `make seed` chain extended: `seed: seed-crm seed-admin seed-agents`.
- **Phase 4 swap:** Exactly TWO LINES inside `AgentKitServer.respond()` per the existing module docstring guarantee — replace `self._echo_agent` with `AgentFactory(context.db_session).build_triage()` and add `hooks=PersistRunHooks(...)` to `Runner.run_streamed(...)`. Delete `self._echo_agent` field + `settings.echo_stub_model` field. The pre-commit `Runner.run_sync` ban (Phase 1) activates for the FIRST TIME this phase (per Phase 1's "no Phase 1-4 code can trip it" learning).
- **`AgentKitContext` extension:** Phase 4 left the dataclass with 3 fields (`request`, `db_session`, `user_session`) and a docstring explicitly listing the Phase 5 additions: `bus: ConversationBus` and `crm: CrmClient`. Phase 5 adds those two and updates the docstring.

**Out of scope for Phase 5** (covered elsewhere):
- Admin REST endpoints (`/conversations`, `/agents`, `/stats`) and admin WebSocket (`/ws/conversations/{id}`) — **Phase 6** (REST-01..REST-06, WS-01..WS-04). Phase 5 publishes events to `ConversationBus`; Phase 6 owns subscription + WS fan-out.
- User-frontend handoff indicator UI ("Connecting you with Returns specialist…") — **Phase 7** (UFE-05). Phase 5 publishes the `Handoff` event to the bus; user FE consumes via ChatKit's own stream events (no special wiring needed in Phase 5).
- Admin Agents-management UI for editing model + instructions — **Phase 7** (AGNT-01..AGNT-05). Phase 5 only seeds + persists; admin REST surface is Phase 6, admin FE is Phase 7.
- Cassette-based LLM mocks for fully-offline `make test` and Playwright streaming — **Phase 8** (TEST-05). Phase 5 unit tests use the Phase-1 D-14 unit-mock layer (monkey-patch `Runner.run_streamed`).
- Realistic 50+ conversation demo seed — **Phase 8** (POL-01..POL-02).
- Audit log for admin agent edits — v2 (FUT-03).
- Cross-conversation memory — v2 (FUT-07).
- Per-agent prompt version history / diff viewer — v2 (FUT-08).
- A/B testing framework for prompts/models — v2 (FUT-09).
- Specialist→triage back-handoff — explicit v1 boundary (AI-02 + Pitfall #12 one-way topology).

</domain>

<decisions>
## Implementation Decisions

### Agent prompts, policy & defaults (user-selected)

- **D-01: Triage routing — declarative `handoff_description` per subagent.** Each subagent ships a tight `handoff_description` (e.g. Order Lookup: *"Use for order status, tracking, listing a customer's orders by name"*). Triage's own system prompt stays minimal: *"You are the front-line agent. Route the user to the most appropriate specialist; if unclear, ask one short clarifying question first."* The Agents SDK's `handoffs=[...]` reads each subagent's description for routing. Single edit point per subagent (admin Phase 7 AGNT-03 just edits the subagent's instructions; the triage prompt rarely needs to change). Avoids the drift between "triage's enumerated rules" and "subagent's self-description" in option 3.

- **D-02: Returns policy text — Generic 30-day window (admin-editable).** Seeded into `ReturnsAgent.instructions` (also editable from Phase 7 AGNT-03 — AI-03 explicitly grounds policy via instructions, not via a `/api/faqs` tool that was removed in Phase 2):

  > *"Customers may request a return within 30 days of order delivery for unopened items in original condition. Refunds are processed to the original payment method within 5–10 business days. Items damaged in transit can be returned at any time. Sale items are final."*

  Bland enough to read as a real e-commerce policy without tying the demo to one industry; covers the common scenarios; lets the agent give clean accept/deny answers. Admin can replace with industry-specific policy on a commercial fork without code changes.

- **D-03: Anti-hallucination guardrail (AI-08) — one-line tool-grounding directive.** Appended verbatim to every subagent's instructions:

  > *"If you don't know an answer or the tools don't return the data needed, say so plainly — do not invent order IDs, prices, customer names, or return policies."*

  Triage gets a slightly tweaked version since its failure mode differs:

  > *"If you're unsure which specialist should handle the request, ask one short clarifying question rather than guess."*

  Tight, doesn't bloat prompts, robust to admin edits (admin can rewrite the rest of the instructions and this line stays meaningful).

- **D-04: Default seed models (AI-10) — triage=`gpt-5.4` flagship; all subagents=`gpt-5.4-mini`.** Triage gets the flagship because it makes the routing decision for every user message; subagents get mini because their job is structured tool-calling against the CRM (mini is plenty). Lowest demo cost while keeping routing crisp. Matches AI-10 "flagship/mini" guidance verbatim. The seed must reference IDs that appear in the cached `app.state.available_models` list — D-14 covers the dynamic-load + fallback story so the seed stays valid even if `/v1/models` is unreachable at startup.

### Memory + handoff context strategy (user-selected)

- **D-05: Conversation memory — ChatKit history only; no separate Agents SDK Session.** `respond()` already loads recent thread items via `PgChatKitStore.load_thread_items(...)` and feeds them through `chatkit.agents.simple_to_agent_input` (see `services/backend/app/chatkit/server.py:108-116`). That IS the conversation memory. **No** Agents SDK `SQLAlchemyAsyncSession` or `OpenAIConversationsSession`. Single source of truth (`chatkit_items` in Postgres) — preserves Pitfall #1 mitigation; matches PROJECT.md "Backend Postgres is the source of truth" + ARCHITECTURE Pattern 1. Commercial forks already get conversation memory by writing to the Store; no extra integration.

- **D-06: `max_turns=20` on every `Runner.run_streamed(...)` call.** User-chosen (declined the recommended `max_turns=8`). Permissive headroom for chained multi-step flows (e.g., `search_products → get_product → check_availability → place_order`-style requests in a single user message). Pitfall #7 cap still in place — runaway loops can't burn forever. Admin observability (D-08, D-09) catches the case if 20 ever proves too low or too high. Implemented as a constant in the agents module (e.g., `MAX_TURNS_PER_RUN = 20`); applied via `Runner.run_streamed(..., max_turns=MAX_TURNS_PER_RUN)`.

- **D-07: Handoff context — `RunConfig.nest_handoff_history`.** Per Pitfall #12: *"collapses prior transcript into a single summary message per handoff, drastically reduces context bloat AND reduces 'agent loses thread' issues."* The specialist sees an SDK-generated summary plus the user's latest message instead of the entire triage prompt history. Cleanest fit for our one-way `Triage → Specialist` topology where the specialist's value is task focus, not transcript scanning. Verify exact RunConfig API name against `openai-agents==0.15.x` at plan-write (the ROADMAP research flag for Phase 5).

- **D-08: `max_turns` exceeded → polite cap message + admin signal.** Wrap the runner in a try/except for `agents.MaxTurnsExceeded` (verify exact exception class at plan-write). On catch:
  - Append a final assistant message via `Store.add_thread_item`: *"Sorry — I wasn't able to complete that in one go. Could you rephrase or try again?"*
  - PersistRunHooks tags the open `Turn` row with `error="max_turns_exceeded"` so admin's conversation detail flags it; Phase 6 dashboard can count occurrences.
  - Bus publishes a `TurnCompleted` event with the same error tag so admin live-view gets the signal.

  No internal cap number leaked to user; no generic "something went wrong"; admin gets the actual reason.

### Observability semantics & bus events (user-selected)

- **D-09: One `Turn` row per agent invocation.** A `Triage → Specialist` handoff produces TWO `Turn` rows (one per agent), both sharing `conversation_id`, ordered by `started_at`. Each row carries its own `model`, `agent_name`, `started_at`, `completed_at`, `duration_ms`, and per-agent token totals. Admin sees `TriageAgent (12ms) → OrderLookupAgent (3.4s, 2 tool calls)` cleanly. Matches ARCHITECTURE §3.6 RunHooks sketch (`on_agent_start` fires per agent run). Per-agent latency histogram (`ai_turn_duration_seconds{agent="..."}`) is honest — Grafana panels split cleanly by agent.

- **D-10: Crash cleanup — `try/finally` in `respond()` closes pending Turn with error.** `respond()` wraps the async-iter in `try/except/finally`. On any exception OR cancellation that fires before `on_agent_end`:
  - Write `completed_at = now`, `error = <exception class + message>`, `duration_ms = elapsed` for the still-open Turn.
  - Tool calls already finished (their `on_tool_end` already fired) keep their normal rows.
  - Bus publishes a `TurnCompleted` event with the error field set.
  - Admin sees the failed Turn in the conversation list with a clear error tag; Grafana picks up the signal via `turns_total{status="error"}` (researcher to add `status` label or a dedicated error counter — planner's call between the two shapes).

  No "pending" Turns sit in the DB; no separate sweeper job needed.

- **D-11: `ConversationBus` event surface — Turn + Tool + Handoff lifecycle (NO token streaming).** Five event types published from `PersistRunHooks` hooks:
  - `TurnStarted` (`turn_id`, `conversation_id`, `agent_name`, `model`, `started_at`)
  - `TurnCompleted` (`turn_id`, `agent_name`, `completed_at`, `duration_ms`, `input_tokens`, `output_tokens`, `total_tokens`, `error`)
  - `ToolCallStarted` (`turn_id`, `tool_call_id`, `tool_name`, `started_at`)
  - `ToolCallCompleted` (`turn_id`, `tool_call_id`, `tool_name`, `completed_at`, `duration_ms`, `error`)
  - `Handoff` (`conversation_id`, `from_agent`, `to_agent`, `at`)

  No per-token deltas. Per-token rate (~10–20ms cadence) would force Phase 6 WS backpressure tuning we don't need; admin's live view animates message-by-message and tool-call-by-tool-call. Aligns with REST-default + WS-only-for-conv-detail (PROJECT.md Key Decisions).

- **D-12: Event wire shape — Pydantic discriminated union.** `ConversationEvent = Annotated[Union[TurnStarted, TurnCompleted, ToolCallStarted, ToolCallCompleted, Handoff], Field(discriminator="type")]`. Each event is a `BaseModel` with a literal `type` field. `ConversationBus.publish(event)` accepts the union; Phase 6 WS handler does `event.model_dump_json()` inline. Type-safe end-to-end (mypy enforces the union); FE gets a clean discriminated union per ARCHITECTURE §4.2 contract; no separate DTO layer between bus and WS.

### Claude's Discretion

The user did not select these gray areas — researcher and planner pick concrete details aligned with the locked decisions above and the Phase 1–4 precedents.

- **D-13 (delegated): Per-subagent tool surface — one `function_tool` per CRM endpoint, least-privilege per agent.** Locks Pitfall #10 + AI-03. Per Phase 2's REST surface (CONTEXT.md `<canonical_refs>`) and ARCHITECTURE §6.2:
  - **OrderLookupAgent (read-only):** `get_order_status(order_id: UUID)`, `list_orders_for_customer(customer_name: str)` (case-insensitive ILIKE on `Order.customer_name` per Phase 2 D-02 denormalised snapshot), `get_order_tracking(order_id: UUID)`. NO `cancel_order` (Pitfall #10 mutator separation).
  - **CatalogAgent (read-only):** `search_products(q: str | None, in_stock: bool | None, min_price_cents: int | None, max_price_cents: int | None, limit: int = 20, offset: int = 0)` (mirrors Phase 2 D-03 filter set), `get_product(slug: str)`, `check_availability(slug: str)`.
  - **ReturnsAgent (mutating; the ONLY agent with mutating tools):** `cancel_order(order_id: UUID)` (Phase 2 D-08 action-style endpoint; returns 409 if already cancelled/shipped), `create_return(order_id: UUID, reason: str)` (Phase 2 D-09 — opens a `Return` row with `status='opened'`), `get_return_status(return_id: UUID)`. The Returns agent grounds policy via D-02 instructions.

  Each tool's input model is a concrete Pydantic `BaseModel` with `model_config = ConfigDict(extra='forbid')`; NO `Dict[str, Any]`, NO bare `list`, NO `Optional[Union[A,B,C]]`. Each tool wraps `ctx.context.crm.<method>(...)` (D-15) and returns a Pydantic response model from `app/crm/schemas.py`. Errors return `{"error": <status_code>, "message": <text>}` to the LLM (D-15) and PersistRunHooks captures the same in `tool_calls.error` (so admin sees both the tool-call-side trace and the agent's recovery message).

- **D-14 (delegated): Dynamic `/v1/models` load (AI-09) — startup-fetch + GPT-5 family allowlist + baked-in fallback.** In `app/main.py` lifespan after engine setup:
  1. Construct an `AsyncOpenAI(api_key=settings.openai_api_key.get_secret_value())` client.
  2. `models = await client.models.list()` — verify the exact API surface against `openai>=2.33` at plan-write.
  3. Filter to `gpt-5*` prefix match (catches `gpt-5.4`, `gpt-5.4-mini`, plus any future GPT-5 family); reject everything else (the API returns ~hundreds — most are not chat).
  4. On success: bind `app.state.available_models = [model.id for model in filtered]`.
  5. On failure (network error, auth fail, etc.): log a warning, bind `app.state.available_models = ["gpt-5.4", "gpt-5.4-mini"]` (the D-04 seed set). Demo still boots offline-first; admin save validates against the cached list either way.

  Phase 6 (REST-04) validates `agent_config.model` against `app.state.available_models` on PATCH and returns 422 on miss. Phase 7 admin FE dropdown reads the same list via a backend endpoint Phase 6 owns.

  No periodic refresh in v1 — restart picks up new models. Acceptable since OpenAI model rosters update slowly; the cost of an unbounded background fetch is not worth the marginal freshness. v2 if fork demand emerges.

- **D-15 (delegated): CRM HTTP client (`services/backend/app/crm/client.py`) — singleton `httpx.AsyncClient`, error-as-tool-result, no automatic retries.** In `app/main.py` lifespan:
  - Construct `httpx.AsyncClient(base_url=settings.crm_base_url, timeout=10.0)` (default 10s; tune in Phase 8 only if Grafana shows pressure).
  - Bind to `app.state.crm_client`.
  - Wrapped by a `CrmClient` thin class at `app/crm/client.py` exposing typed methods (`get_order(order_id) -> OrderResponse`, `search_products(...) -> ProductsPage`, etc.) returning Pydantic models from `app/crm/schemas.py`. Each tool function calls one `CrmClient` method; the wrapper handles `httpx.HTTPStatusError` once.
  - Error semantics: `try/except httpx.HTTPStatusError` returns `{"error": resp.status_code, "message": resp.text[:200]}` to the LLM (so the agent can apologise and recover). `tools/<name>.py` does NOT swallow errors silently — PersistRunHooks captures the tool error in `tool_calls.error` AND the LLM sees the `{"error": ...}` dict so it can hand off / clarify / apologise. NO automatic retries in v1 — surfacing errors to the agent is more useful than silent retry; commercial forks add httpx-retries-transport via the same single-file swap point.
  - New env var `CRM_BASE_URL=http://crm:8000` added to `.env.example` Phase 5 group. Settings field `crm_base_url: HttpUrl` (required).

- **D-16 (delegated): User-message persistence — `chatkit_items` only; do NOT write user-role `Turn` rows.** Pitfall #1 single-source-of-truth: user messages live in `chatkit_items` (written by `PgChatKitStore.add_thread_item` from Phase 4); writing them again in `Turn` would double-write the same data. Phase 5 `PersistRunHooks` writes `Turn` rows for **assistant** content only (one per agent invocation per D-09). The Phase 6 admin conversation-detail UI joins `chatkit_items` (user messages) + `turns` (assistant invocations) by `conversation_id`, ordered by their respective timestamps — the join is straightforward since both keys are UUID and times are timezone-aware UTC.

  The `Turn.role` enum (`'user'` | `'assistant'`) shipped Phase 3 D-08 stays as-is for forward compatibility; v1 only writes `'assistant'`.

- **D-17 (delegated): `AgentFactory` shape — per-request, single query, no caching.** `services/backend/app/agents/factory.py`:

  ```python
  class AgentFactory:
      def __init__(self, db: AsyncSession) -> None:
          self._db = db

      async def build_triage(self) -> Agent[AgentContext[AgentKitContext]]:
          cfgs = await AgentRepo(self._db).get_all_by_key()  # one SELECT, dict[key, AgentConfig]
          order   = build_order_agent(cfgs["order"].model,   cfgs["order"].instructions)
          catalog = build_catalog_agent(cfgs["catalog"].model, cfgs["catalog"].instructions)
          returns = build_returns_agent(cfgs["returns"].model, cfgs["returns"].instructions)
          return build_triage_agent(
              cfgs["triage"].model, cfgs["triage"].instructions,
              order=order, catalog=catalog, returns=returns,
          )
  ```

  Created per-request inside `respond()`. NO process-level cache — admin edits take effect on the very next user message (AI-05 SC3). Single SELECT for all 4 rows keeps the per-request cost trivial.

- **D-18 (delegated): The Phase 4 swap — exactly two lines inside `AgentKitServer.respond()`.** Per the existing `services/backend/app/chatkit/server.py:24-27` docstring promise. The change set:
  - Line 1: replace `self._echo_agent` with `await AgentFactory(context.db_session).build_triage()` (assigned to a local `triage_agent` for readability — counts as one swap line per the existing module docstring's contract; the assignment is a refactor for readability not a behavioral addition).
  - Line 2: add `hooks=PersistRunHooks(context, max_turns=MAX_TURNS_PER_RUN)` to the `Runner.run_streamed(...)` call kwargs.
  - Delete `self._echo_agent` field + `__init__` body that constructs it; delete `settings.echo_stub_model` field; delete the `ECHO_STUB_MODEL` `.env.example` line. The existing pre-commit grep gates on the echo agent name will need to be relaxed/removed — researcher to inventory the exact gates at plan-write.

  The Phase 4 invariant test `test_phase_5_swap_point_is_two_lines` (Phase 4 D-04 plan 04-07) must continue to pass: `Runner.run_streamed(` count == 1 AND `stream_agent_response(` count == 1.

- **D-19 (delegated): `AgentKitContext` extension — add 2 fields per the existing module docstring.** `services/backend/app/chatkit/context.py:18-26` already announces the Phase 5 additions. Phase 5 adds `bus: ConversationBus` and `crm: CrmClient` to the dataclass + updates the docstring to note the additions are in place. The dataclass stays `@dataclass(slots=True)`. The constructor in `app/api/chatkit.py` is updated in lockstep to read `request.app.state.bus` and `request.app.state.crm_client` from the FastAPI request scope.

- **D-20 (delegated): Logging — Phase 5 sets the Phase-3-pre-staged `turn_id` contextvar.** Phase 3 D-11 pre-staged the `turn_id: Optional[str]` contextvar. `PersistRunHooks.on_agent_start` sets it to the new turn UUID; `on_agent_end` (and the finally-block on crash) clears it. Every log line emitted from inside an agent run carries `conversation_id` (already set by the Phase 4 chatkit handler) AND `turn_id` automatically — no per-callsite `logger.bind()` needed.

- **D-21 (delegated): `ConversationBus` backpressure — `asyncio.Queue(maxsize=256)` per subscriber; drop-on-full with warn-log.** Per ARCHITECTURE §3.7 sketch. On `publish()`, iterate subscribers and `q.put_nowait(event)`; on `asyncio.QueueFull`, log a warning with the conversation_id + event type and skip that subscriber for that event. Slow subscribers catch up via Phase 6's snapshot-on-WS-connect pattern (REST-02 returns the full conversation; WS connect re-sends snapshot before live events). Don't block publishers — the hook path is on the agent's hot path.

- **D-22 (delegated): `agent_configs` seed — `make seed-agents` Make target; idempotent upsert by `key`.** Mirrors Phase 3 D-01/D-02 `make seed-admin` pattern:
  - New module `services/backend/app/seed/agents.py` exposing `upsert_agents(session)`.
  - Upserts 4 rows by `key` (the unique column from Phase 3 D-08): `triage`, `order`, `catalog`, `returns`. Each row carries `display_name`, `model` (D-04 defaults), `instructions` (D-01..D-03 wording), `org_id` (single-tenant default), `updated_at = now()`.
  - New Make target `seed-agents` invokes `docker compose exec -T backend uv run python -m app.seed.run agents` (mirrors `make seed-admin` pattern from Phase 3).
  - Existing root `make seed` chain extended: `seed: seed-crm seed-admin seed-agents` (one-line `Makefile` edit).
  - Idempotency = upsert by `key` (re-running picks up `.env`-driven model/instructions overrides if anything is env-driven; otherwise re-applies the seed defaults). FORK_CHECKLIST §2 calls out agent-config rotation as a fork concern (a fork can `vim app/seed/agents.py && make seed-agents` to override defaults).

- **D-23 (delegated): Prometheus collectors — Phase 5 fires the real observations.** Phase 3 D-12 registered all 6 collectors (HTTP via instrumentator + 5 custom) with zero values for cold-start health (Pitfall #18). Phase 5 fills:
  - `ai_turn_duration_seconds.labels(agent=<name>).observe(duration)` in `on_agent_end`.
  - `ai_tool_call_duration_seconds.labels(tool=<name>, status=<"success"|"error">).observe(duration)` in `on_tool_end`.
  - `turns_total.labels(agent=<name>).inc()` in `on_agent_end`.
  - `tool_calls_total.labels(tool=<name>, status=...).inc()` in `on_tool_end`.
  - `conversations_total.inc()` in `/api/chatkit/session` (NOT in hooks — fires once per Conversation row insert per CHAT-03; researcher to confirm whether this is already wired in Phase 4 or needs a Phase 5 addition).

  Verify the existing collector definitions in `services/backend/app/obs/metrics.py` accept these labels at plan-write — Phase 3 D-12 sketched the labels but the planner should grep for the actual code.

- **D-24 (delegated): No REQUIREMENTS.md edits in Phase 5.** AI-01..AI-10 + OBS-01..OBS-05 (15 requirements) are all addressable with the decisions above. CHAT-03's `conversations_total` increment may be a small Phase 4 spec edit if not already wired; the planner makes that call.

- **D-25 (delegated): `ConversationBus` lifespan binding.** Constructed as a singleton in `app/main.py` lifespan startup (no DB dep — pure asyncio); bound to `app.state.bus`; exposed to handlers via FastAPI dep `BusDep = Annotated[ConversationBus, Depends(get_bus)]`. The chatkit handler in `app/api/chatkit.py` injects it into `AgentKitContext` alongside `crm_client` per D-19.

### Folded Todos
None — `gsd-sdk query todo.match-phase 5` ran clean (no pending todos matched this phase).

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Project-level (must-read)
- `.planning/PROJECT.md` — §"Active" requirements (rows 9, 10, 11 of the active list — multi-agent setup, per-agent model configurable from admin, native ChatKit + Agents SDK media handling); §"Constraints" (Tech stack — AI: ChatKit + Agents SDK + GPT-5 family — locked); §"Key Decisions" (3 specialised subagents under triage; per-agent model selection editable from admin; backend DB is source of truth for conversations).
- `.planning/REQUIREMENTS.md` — Phase 5 maps to: **AI-01, AI-02, AI-03, AI-04, AI-05, AI-06, AI-07, AI-08, AI-09, AI-10, OBS-01, OBS-02, OBS-03, OBS-04, OBS-05** (15 requirements). Phase 6 + Phase 7 + Phase 8 reqs are out of scope here.
- `.planning/ROADMAP.md` §"Phase 5: Multi-Agent AI Core + Persist Observability" — Goal, 6 success criteria, guardrails referencing PITFALLS #2, #4, #5, #6, #7, #10, #12. **Research flag (load-bearing):** "Agents SDK 0.15 hook semantics for cancellation, errors mid-tool, and handoff token attribution — SDK 0.15 was released the day of research; cookbook-level investigation may be needed for hook edge cases." Required before plan write.
- `CLAUDE.md` — Convention summary; "Conventions" section is authoritative:
  - "Don't wrap ChatKit / Agents SDK primitives. No `BaseAgent`, no `IChatService`. Allowed wrappers are exactly: the `Store` impl, `function_tool` definitions for the dummy CRM, the `RequestContext` dataclass, and `AdminAuthService`. The fork story depends on this." → Phase 5 produces the `function_tool` defs in `app/crm_tools/` and extends the existing `AgentKitContext` (RequestContext) dataclass; nothing else.
  - "Tool input models use concrete typed fields with `model_config = ConfigDict(extra='forbid')`. No `Dict[str, Any]`, no bare `list`, no `Optional[Union[A,B,C]]`." → enforced by `make test-tool-schemas` (D-13 + AI-04).
  - "Models are loaded dynamically from OpenAI's `/v1/models` at startup. No hardcoded model IDs in admin selectors." → D-14.
  - "Single-worker uvicorn in v1. In-process WS pubsub depends on it." → D-25 + Pitfall #3 — `ConversationBus` is in-process asyncio queues; swappable to Redis on fork.
  - "Backend Postgres is the source of truth for conversations." → D-05 (no separate Session backend) + D-16 (chatkit_items is the user-message canonical store).

### Stack & architecture (must-read for planner)
- `.planning/research/STACK.md`:
  - §"Core Technologies — Main Backend": `openai-agents==0.15.0` (ROADMAP research flag — verify against current at plan-write), `openai-chatkit==1.6.3`, `openai>=2.33`. `httpx>=0.28` for the CRM client (already pulled by openai-chatkit transitively; verify pin).
  - §"What NOT to Use": `Runner.run_sync` (Pitfall #6 lint rule activates for the FIRST TIME in Phase 5 per Phase 1's "no Phase 1-4 code can trip it" learning); custom `AgentRunner` wrappers; `passlib`/`python-jose`.
  - §"Idiomatic ChatKit + Agents SDK Patterns" — handoffs via native `agents.handoff()`; `AgentFactory` pattern for per-request rebuild; per-conversation `RunContextWrapper` shape.
- `.planning/research/ARCHITECTURE.md`:
  - **§3.4** — Agents SDK layout (canonical sketch of `build_order_agent`, `build_triage_agent`, `AgentFactory`; per-conversation state via `RunContextWrapper[AgentKitContext]`; tool reads `ctx.context.crm`). D-13 + D-17 implement this directly.
  - **§3.5** — Persistence layer; `Turn`, `ToolCall`, `AgentConfig` schemas already shipped Phase 3 EMPTY. Phase 5 fills via PersistRunHooks (turns + tool_calls) + seed (agent_configs).
  - **§3.6** — Observability layer — RunHooks as the persistence trigger (canonical PersistRunHooks sketch with `on_agent_start` / `on_tool_start` / `on_tool_end` / `on_handoff` / `on_agent_end`). D-09..D-12 mirror the sketch.
  - **§3.7** — Live admin streaming — `ConversationBus` (canonical asyncio-queue pub/sub sketch with `subscribe` / `unsubscribe` / `publish`; `maxsize=256` per subscriber). D-21 + D-25 implement.
  - **§6** — CRM ↔ Backend Contract (Phase 5 builds the backend client; D-15). The CRM REST surface (Phase 2 D-01) is the locked contract.
  - **§7.1** — Structured logging contextvar shape (`turn_id` already pre-staged per Phase 3 D-11). D-20.
  - **§7.2** — Prometheus metrics canonical labels (TURN_DURATION{agent}, TOOL_CALL_DURATION{tool, status}). D-23.
  - **§9** — Data flow: User Message → Persisted Turn → Admin Event (the end-to-end path Phase 5 makes real for the first time).
  - **§11 Pattern 1** — ChatKit-as-transport, normalised-tables-as-truth (D-05 + D-16 reaffirm).
  - **§11 Pattern 2** — Fresh-built agent graph per request (D-17).
  - **§11 Pattern 3** — RunHooks as the single integration seam (D-09..D-12).
  - **§11 Pattern 4** — In-process bus, swap-ready interface (D-21 + D-25).
  - **§12 Anti-Pattern 1** — Wrapping ChatKit / Agents SDK behind custom abstractions (Pitfall #2; CLAUDE.md). Phase 5's only allowed wrappers are `function_tool` defs in `crm_tools/` + the `CrmClient` thin wrapper around `httpx.AsyncClient` (D-15).
- `.planning/research/PITFALLS.md`:
  - **#2** Wrapping ChatKit / Agents SDK behind custom abstractions → Phase 5 produces NO wrappers beyond the four allowed (Store, function_tool defs, RequestContext, AdminAuthService — already in place).
  - **#3** Multi-worker uvicorn breaks in-process WS pub/sub silently → D-21 + D-25 honor BEND-07's single-worker pin; swap path documented.
  - **#4** Hardcoded model IDs → D-14 dynamic load with allowlist + fallback.
  - **#5** Pydantic / OpenAI strict-schema mismatch → D-13 concrete typed fields + `extra='forbid'` enforced by `make test-tool-schemas` (AI-04).
  - **#6** `Runner.run_sync` deadlocks under FastAPI's async context → all CRM tools `async def` + `httpx.AsyncClient` (D-13 + D-15). Pre-commit lint rule (Phase 1) activates here for the first time.
  - **#7** Per-conversation context grows unbounded → D-06 (`max_turns=20`) + D-07 (`nest_handoff_history`) + per-turn token metrics surfaced (D-23).
  - **#10** ChatKit attachments accepted without validation — second-half (per-agent least-privilege + input_guardrail on doc-derived context) → D-13 least-privilege per agent (Order Lookup read-only; only Returns mutates). The full prompt-injection input_guardrail can be added inside ReturnsAgent's `input_guardrails=[...]` (Agents SDK feature) — researcher to verify SDK 0.15 surface and decide whether to ship in Phase 5 or defer to Phase 8 polish.
  - **#12** Multi-agent handoff loops or mis-routes → D-07 (nest_handoff_history) + D-06 (max_turns cap) + D-08 (cap-message + admin signal) + AI-02 one-way topology + handoff log on bus (D-11 `Handoff` event).
  - **#18** Grafana cold-start (forward-looking to Phase 8) → Phase 3 D-12 collectors are zero-registered; D-23 fires the real observations so Phase 8's Grafana dashboard works against fresh demo data.
- `.planning/research/SUMMARY.md` — Cross-cutting research synthesis.
- `.planning/research/FEATURES.md` — Feature matrix (multi-agent rows; per-agent admin config row).

### Phase 1–4 carry-forward (locked)
- `.planning/phases/01-foundation-build-harness/01-CONTEXT.md` — Phase 5 inherits:
  - **D-04** production-shape Dockerfile (Phase 5 adds runtime deps via `pyproject.toml`).
  - **D-07** hyphenated `<action>-<service>` Make-target naming (Phase 5 ADDS one new target: `seed-agents`).
  - **D-08** container-as-canonical-execution (Phase 5 runs everything via `docker compose exec -T backend uv run …`).
  - **D-12** `org_id` ADR (`function_tool` schemas don't carry `org_id`; the persistence rows they trigger writes for already do per Phase 3).
  - **D-14** Layered LLM-mocking strategy — Phase 5 unit tests use the unit-mock layer (monkey-patch `Runner.run_streamed` and `AsyncOpenAI.models.list`); cassettes + manual smoke land in Phase 8 (TEST-05). Phase 4 was the first phase to use this; Phase 5 deepens the use.
  - **Pitfall #6** Ruff `Runner.run_sync` ban — Phase 1 set the lint rule; Phase 5 is the first phase where it could trip. Don't trip it.

- `.planning/phases/02-dummy-crm-service-seed/02-CONTEXT.md` — Phase 5 inherits:
  - **D-01** REST surface (locked — drives D-13 tool naming + D-15 client method names).
  - **D-02** Customer entity + denormalised `Order.customer_name` (drives `list_orders_for_customer` ILIKE shape in D-13).
  - **D-03** Practical `/api/products` filter set (drives `search_products` Pydantic shape in D-13).
  - **D-08** Action-style `POST /api/orders/{id}/cancel` (drives `cancel_order` tool wiring in D-13).
  - **D-09** Per-order Returns lifecycle, status enum `{opened, approved, rejected, resolved}` (drives `create_return` + `get_return_status` shape in D-13).
  - **Pitfall #14 architectural seam** — Phase 5's CRM client (`app/crm/client.py`) is the FIRST coupling between backend and CRM. The coupling is HTTP-only via `httpx`; no SQLAlchemy import from `services/crm/`. Phase 2's `services/crm/tests/test_no_backend_import.py` mirror should also exist on the backend side to verify `services/backend/` does not import from `services/crm/`.

- `.planning/phases/03-backend-foundations-admin-auth/03-CONTEXT.md` — Phase 5 inherits:
  - **D-08** — Phase 3 shipped `Turn`, `ToolCall`, `AgentConfig` tables EMPTY. Phase 5 fills via PersistRunHooks (turns + tool_calls) and seed (agent_configs).
  - **D-11** structlog `turn_id` contextvar pre-staged (Phase 5 sets it in `on_agent_start` per D-20).
  - **D-12** Prometheus collectors registered with zero values (Phase 5 fires real observations per D-23).
  - **D-14** `SessionDep` and async-generator session pattern (Phase 5 uses for AgentRepo; PersistRunHooks builds its own from `app.state.sessionmaker` for hooks-scoped writes since hooks fire outside a request handler's session).
  - **D-13** module-level `app = FastAPI(lifespan=lifespan)`; Phase 5 extends lifespan to construct `ConversationBus`, `httpx.AsyncClient` (CrmClient), and run the dynamic `/v1/models` fetch.
  - **D-17** mypy override / Ruff lockstep — Phase 5 may need entries for `agents.*` (verify `openai-agents` ships `py.typed` at plan-write); `httpx` already has stubs.

- `.planning/phases/04-chatkit-integration/04-CONTEXT.md` — Phase 5 inherits:
  - **D-09** — The Phase 4 echo-stub `respond()` was explicitly built to make the Phase 5 swap a TWO-LINE change. D-18 honours the contract.
  - **D-19 LOCKED** (post-research reconciliation) — self-hosted ChatKit, cookie-only auth, no `client_secret` mint. Phase 5 changes nothing about session auth; the user-session cookie posture stays.
  - The existing `services/backend/app/chatkit/server.py:24-37` module docstring is a load-bearing contract — Phase 5 must respect "TWO LINES" inside `respond()` and the listed Pitfall #2 anti-patterns to AVOID.
  - `AgentKitContext` (`services/backend/app/chatkit/context.py`) is already a `@dataclass(slots=True)` with the docstring listing Phase 5's two extension fields — D-19 adds them.
  - The `test_phase_5_swap_point_is_two_lines` invariant test (Phase 4 plan 04-07) must continue to pass.
  - PgChatKitStore and AttachmentStoreImpl stay UNCHANGED in Phase 5 — chatkit_items + chatkit_attachments writes go through them.

### Conventions and operational context
- `docs/adr/0001-org-id-convention.md` — Phase 5 writes to `Turn`, `ToolCall`, `AgentConfig` (all carry `org_id` from Phase 3); CRM tools READ from CRM via HTTP (CRM tables carry their own `org_id` per Phase 2). PersistRunHooks must default `org_id=SINGLE_TENANT_ORG_ID` on every INSERT.
- `FORK_CHECKLIST.md` §2 "Rotate secrets" — Phase 5 adds nothing new to rotate (uses existing `OPENAI_API_KEY` from Phase 1). FORK_CHECKLIST §1 "Replace dummy CRM" — `services/backend/app/crm_tools/` directory is the single deletable boundary on a commercial fork (Pitfall #14 seam).
- `docs/testing/llm-mocking.md` — Phase 1 strategy doc; Phase 5 deepens the **unit layer** (monkey-patch `Runner.run_streamed`, `AsyncOpenAI.models.list`, and the CRM client to fixture-controlled values). Cassettes + manual smoke land in Phase 8.
- `docs/branching.md` — Phase 1 trunk policy; Phase 5 work follows.

### Reference material (read-only — do not modify)
- `PROJECT_KICKOFF.md` (repo root) — §"Backend → AI": "Don't wrap or hide ChatKit/Agents primitives behind unnecessary abstractions" → load-bearing for Phase 5's no-wrapper rule.
- `api_products_maslotom.py` (repo root) — Reference parser; not relevant to Phase 5 (the CRM tools talk HTTP, not parser internals).
- **External (not in this repo):** `openai/openai-agents-python` — official Agents SDK docs; researcher verifies `RunConfig.nest_handoff_history` exact name (D-07), `MaxTurnsExceeded` exception name (D-08), `RunHooks` lifecycle method signatures (D-09..D-11) at plan-write per the ROADMAP research flag. `openai/openai-chatkit-advanced-samples/examples/customer-support` — backend code's `respond()` shape Phase 4 already mirrored; Phase 5's `respond()` body keeps the same shape with the two-line swap.

### Operational state files
- `.env.example` — Phase 5 ADDS (with `[Phase 5]` group tags per Phase 1 D-04 calcified pattern):
  - `CRM_BASE_URL=http://crm:8000` (D-15; required Settings field).
  - DELETES (Phase 4 leftover): `ECHO_STUB_MODEL=...` line in the Phase 4 group (D-18 — the echo agent + its env var go away). Matches D-04 + Plan 4-10 lockstep precedent for `_DEV_DEFAULTS` edits.
  - Already present (no Phase 5 edit): `OPENAI_API_KEY=sk-REPLACE-ME` (Phase 1; Phase 3 gates it; Phase 5 is the first phase that actually consumes it via `AsyncOpenAI`).

- `docker-compose.yml` — Phase 5 adds NO networking changes; backend already on `app` + `data` networks per Phase 1 + Phase 2.

- `services/backend/Dockerfile` — Phase 5 adds NO system deps; only Python deps via `pyproject.toml` (`openai-agents` already pinned in Phase 4 pyproject; `httpx` already in place).

- `services/backend/alembic/` — Phase 5 generates NO new migrations (`Turn`, `ToolCall`, `AgentConfig` tables shipped by Phase 3; `chatkit_attachments` by Phase 4). Phase 5 ONLY writes rows.

- `services/backend/app/` — Phase 5 ADDS:
  - `app/agents/__init__.py`
  - `app/agents/factory.py` — `AgentFactory.build_triage` per D-17.
  - `app/agents/triage.py` — `build_triage_agent(model, instructions, *, order, catalog, returns)`.
  - `app/agents/subagents/order_lookup.py`, `catalog.py`, `returns.py` — per D-13.
  - `app/agents/hooks.py` — `PersistRunHooks(RunHooks[AgentKitContext])` per D-09..D-12.
  - `app/agents/repo.py` — `AgentRepo(db).get_all_by_key()` (single SELECT for D-17).
  - `app/agents/constants.py` — `MAX_TURNS_PER_RUN = 20` (D-06).
  - `app/crm_tools/__init__.py` (the deletable Pitfall #14 boundary)
  - `app/crm_tools/order.py`, `catalog.py`, `returns.py` — `function_tool`-decorated wrappers around `CrmClient`.
  - `app/crm/__init__.py`
  - `app/crm/client.py` — `CrmClient` thin class around `httpx.AsyncClient` (D-15).
  - `app/crm/schemas.py` — hand-written Pydantic response models mirroring CRM REST shapes.
  - `app/pubsub/__init__.py`
  - `app/pubsub/bus.py` — `ConversationBus` per D-21.
  - `app/pubsub/events.py` — Pydantic discriminated union per D-12.
  - `app/seed/agents.py` — `upsert_agents(session)` per D-22.
  - Edits:
    - `app/chatkit/server.py` — TWO LINES inside `respond()` (D-18); delete `_echo_agent` field + `__init__` body that constructs it.
    - `app/chatkit/context.py` — add 2 fields per D-19; update docstring.
    - `app/api/chatkit.py` — inject `bus` + `crm_client` from `request.app.state` into `AgentKitContext` constructor.
    - `app/main.py` — lifespan additions: construct `httpx.AsyncClient`, `ConversationBus`, fetch `/v1/models` with fallback (D-14); bind to `app.state`.
    - `app/settings.py` — add `crm_base_url: HttpUrl`; delete `echo_stub_model`.
    - `app/seed/run.py` — register `agents` subcommand (mirrors Phase 3 admin pattern).
    - `Makefile` — add `seed-agents` target; extend `seed:` chain.
    - `pyproject.toml` — verify `openai-agents` is at the latest stable 0.15.x; verify mypy override block for `agents.*` and `httpx.*`.
    - `.pre-commit-config.yaml` — relax/remove the Phase 4 grep gates that ban `_echo_agent` / `EchoAgent` references (since the swap deletes them); relax/remove `settings.echo_stub_model` references in tests.

### Locked decisions (carrying forward — do NOT re-litigate during planning)
- 4 agents (triage + Order Lookup + Catalog + Returns); one-way `Triage → {Order, Catalog, Returns}` topology only (AI-02 + Pitfall #12)
- Native Agents SDK only — no `BaseAgent`, no `MyAgent`, no `IChatService` (CLAUDE.md, Pitfall #2)
- Allowed wrappers: `function_tool` defs in `crm_tools/` + the `CrmClient` thin class (D-15) + extending `AgentKitContext` (per Phase 4 docstring)
- `AgentFactory` per request reads live `agent_configs` rows (AI-05; ARCHITECTURE §3.4) — no caching across requests
- `PersistRunHooks` is the ONLY observability write seam (OBS-01)
- `ConversationBus` = in-process asyncio queues (NOT Redis, NOT LISTEN/NOTIFY) — single-worker uvicorn dependency (Pitfall #3)
- ChatKit-as-transport, Postgres-as-source-of-truth (PROJECT.md, Pitfall #1) — D-05 + D-16 reaffirm
- Per-agent least-privilege tools — Order Lookup read-only; only Returns mutates (Pitfall #10) — D-13
- `org_id` on every persistence row Phase 5 writes (ADR 0001) — Turn, ToolCall, AgentConfig
- pydantic-settings is the ONLY config read mechanism; `.env` is the ONLY config file (FOUND-04)
- Container as canonical execution environment — `docker compose exec -T backend uv run …` (Phase 1 D-08)
- Identical-but-duplicated Ruff + mypy lockstep with `.pre-commit-config.yaml` (Phase 1 Pitfall F)
- REST default; WebSocket only for the admin live conversation-detail stream — Phase 5 does NOT add WebSocket endpoints (Phase 6 owns WS-01..WS-04)
- The Phase 4 `respond()` docstring contract: "TWO LINES" swap; honoured by D-18

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- **`services/backend/app/chatkit/server.py`** (Phase 4 plan 04-07) — `AgentKitServer.respond()` is the swap point. Module docstring lines 24-27 explicitly promise TWO LINES of change in Phase 5; D-18 honours that. The existing `simple_to_agent_input` line (server.py:116) STAYS AS-IS — that line IS the conversation-memory pull (D-05 honours that ChatKit history is the memory).
- **`services/backend/app/chatkit/context.py`** (Phase 4 plan 04-08) — `@dataclass(slots=True)` AgentKitContext with 3 fields. Lines 18-26 explicitly announce the Phase 5 additions (`bus`, `crm`). D-19 fulfills the announcement.
- **`services/backend/app/chatkit/store.py`** (Phase 4 plan 04-05) — PgChatKitStore writes chatkit_items including the user message (RESEARCH §11.2 — `chatkit/server.py` L744 inserts user message before `respond()` runs). D-16 leverages this single source of truth for user-message persistence.
- **`services/backend/app/persistence/models/turn.py`** (Phase 3) — empty Turn table. PersistRunHooks fills this. Schema docstring already names "Phase 5 PersistRunHooks (OBS-02) writes rows."
- **`services/backend/app/persistence/models/tool_call.py`** (Phase 3) — empty ToolCall table. Schema docstring already names "Phase 5 PersistRunHooks (OBS-03) writes rows."
- **`services/backend/app/persistence/models/agent_config.py`** (Phase 3) — empty AgentConfig table with `(unique key)` for the 4 default rows. Schema docstring already names "Phase 5 (AI-05) seeds the 4 default rows."
- **`services/backend/app/db.py`** (Phase 3) — `SessionDep` + `get_sessionmaker(request)`. PersistRunHooks builds its own session from `request.app.state.sessionmaker` for hooks-scoped writes (hooks fire outside the request handler's session lifecycle).
- **`services/backend/app/obs/metrics.py`** (Phase 3) — 5 custom collectors registered with zero values per Phase 3 D-12. Phase 5 fires real `observe()` / `inc()` per D-23.
- **`services/backend/app/obs/logging.py`** (Phase 3) — `turn_id` contextvar pre-staged. Phase 5 sets in `on_agent_start` per D-20.
- **`services/backend/app/main.py`** (Phase 3 + Phase 4) — module-level `app = FastAPI(lifespan=lifespan)`. Lifespan already builds engine + sessionmaker + ConversationBus-shaped placeholders. Phase 5 adds httpx.AsyncClient construction + dynamic /v1/models fetch + ConversationBus instantiation.
- **`services/backend/app/api/chatkit.py`** (Phase 4 plan 04-08) — `/api/chatkit` cookie-protected handler. The handler that constructs AgentKitContext lives here; D-19 updates that constructor call to pass `bus` + `crm_client` from request.app.state.
- **`services/backend/app/seed/run.py`** + `services/backend/app/seed/admin.py`** (Phase 3 D-01) — canonical Make-target-driven seed pattern. D-22's `seed-agents` mirrors structure exactly.
- **`services/backend/app/auth/`** (Phase 3 + 03-11 gap closure + Phase 4 D-03) — `jwt.py` defense-in-depth pattern (`algorithms=["HS256"]` list defense + `options={"require": [...]}` required claims + `(jwt.InvalidTokenError, ValueError)` catch). Phase 5 adds NO new auth — user-session cookie + admin JWT both stay as-is.
- **`services/backend/tests/conftest.py` + `test_chatkit_endpoint_smoke.py`** (Phase 4 plan 04-09) — pytest + httpx AsyncClient + monkey-patched `Runner.run_streamed` pattern. Phase 5 extends with monkey-patches for `AgentFactory.build_triage` (return a fixture agent), `CrmClient` methods (return fixture responses), and `AsyncOpenAI.models.list` (D-14 fallback path).
- **`services/crm/app/main.py` + `services/crm/app/api/`** (Phase 2) — the REST surface Phase 5's CrmClient wraps. Hand-written Pydantic in `app/crm/schemas.py` mirrors these (NO codegen per REQUIREMENTS Out of scope).

### Established Patterns
- **Module-level `app = FastAPI(lifespan=lifespan)`** (Phase 3 D-13) — Phase 5 extends lifespan but doesn't change the shape.
- **`docker compose exec -T backend uv run <cmd>`** canonical execution (Phase 1 D-08).
- **`org_id` on every model** (ADR 0001) — Phase 5 writes always default to `SINGLE_TENANT_ORG_ID`.
- **Hyphenated `<action>-<service>` Make targets** (Phase 1 D-07) — Phase 5 adds `seed-agents`.
- **`SessionDep` async-generator** (Phase 3 D-14) — Phase 5 routes use; PersistRunHooks owns its own session lifecycle.
- **Ruff `Runner.run_sync` ban** (Phase 1 Pitfall #6) — activates for the FIRST TIME in Phase 5; all CRM tools `async def` with `httpx.AsyncClient` (D-13 + D-15).
- **`make test-tool-schemas`** (NEW in Phase 5 per AI-04) — generates JSON schemas for every `function_tool`'s input model and asserts no banned constructs (`additionalProperties: true`, `dict`, bare `list`, `Optional[Union[A,B,C]]`).
- **Layered LLM-mocking** (Phase 1 D-14) — Phase 5 unit-mock layer (monkey-patch `Runner.run_streamed`, `AsyncOpenAI.models.list`, `CrmClient` methods); cassette layer in Phase 8.

### Integration Points
- **`backend:8000` (internal) ↔ `crm:8000` (internal)** over the `app` Compose network — Phase 5's `CrmClient` resolves `crm:8000` (NOT `localhost`). The `app` network already exists from Phase 1 + Phase 2; backend joins both `app` + `data` per Phase 1 docker-compose.yml. **`localhost:8001` (external dev convenience) is NOT used by backend tools** — only by host-machine smoke tests.
- **`infra/postgres/init.sql`** — NO Phase 5 changes. Backend reads/writes `agentkit` (Phase 3); CRM tools read CRM via HTTP only (Pitfall #14 seam).
- **`env_file: .env`** — Phase 5 reads `OPENAI_API_KEY` (existing) + `CRM_BASE_URL` (NEW per D-15) via pydantic-settings.
- **Pre-commit hooks** — Ruff `Runner.run_sync` ban activates here; new files in `app/agents/`, `app/crm_tools/`, `app/crm/`, `app/pubsub/` must pass `make lint-backend`.
- **Phase 4 hand-off (consumed):** Phase 4's `chatkit.agents.stream_agent_response` glue stays unchanged; `respond()` body changes only the two lines D-18 names. PgChatKitStore + AttachmentStoreImpl stay unchanged.
- **Phase 6 hand-off (produced):**
  - `Turn`, `ToolCall`, `AgentConfig` rows are populated for the first time — Phase 6's `GET /api/admin/conversations/{id}` reads from these tables (REST-02), `GET /api/admin/agents` reads from `agent_configs` (REST-03), `PATCH /api/admin/agents/{id}` writes to `agent_configs` (REST-04 — must validate `model` against `app.state.available_models` per D-14).
  - `ConversationBus` is the WS-04 fan-out source. Phase 6 subscribes per WS connection with `bus.subscribe(conversation_id)`.
  - `Pydantic discriminated-union event schema` (D-12) is the WS message contract Phase 6 sends to the FE.
- **Phase 7 hand-off (downstream of 6):** Admin agents-page edit form (AGNT-03) edits the per-agent model + instructions; backend rebuilds the graph on the next message (AI-05 SC3 — D-17 enforces). User FE handoff indicator (UFE-05) consumes the SDK's own stream events (no special Phase 5 wiring).
- **Phase 8 hand-off (downstream observability):** Grafana panels mirror the metrics Phase 5 fires (D-23). Cassette mocks for the agents path land in Phase 8 TEST-05.

</code_context>

<specifics>
## Specific Ideas

- **User explicitly chose declarative `handoff_description` per subagent over prescriptive routing in the triage prompt** (D-01) — single edit point per subagent; admin Phase 7 AGNT-03 just edits the subagent's instructions; the triage prompt rarely needs change. Drift between "triage's enumerated rules" and "subagent's self-description" is structurally avoided.
- **User explicitly chose the Generic 30-day return policy** (D-02) — bland enough to read as a real policy without tying the demo to one industry; covers accept + deny scenarios cleanly. Admin can replace with industry-specific text on a commercial fork.
- **User explicitly chose the one-line tool-grounding anti-hallucination directive** (D-03) — tight, doesn't bloat prompts, robust to admin edits; triage gets a routing-failure-mode tweak.
- **User explicitly chose triage=`gpt-5.4` flagship + all subagents=`gpt-5.4-mini`** (D-04) — flagship for routing quality, mini for structured tool-calling. Lowest demo cost.
- **User explicitly chose ChatKit-history-only memory (no separate Agents SDK Session)** (D-05) — single source of truth (`chatkit_items`); preserves Pitfall #1 mitigation. **Researcher MUST NOT add `SQLAlchemyAsyncSession` or `OpenAIConversationsSession`.**
- **User explicitly chose `max_turns=20`** (D-06) — declined the recommended `max_turns=8`. Permissive headroom for chained multi-step flows; loops still capped. **Researcher MUST NOT pick a different cap.**
- **User explicitly chose `RunConfig.nest_handoff_history`** (D-07) — collapses transcript at handoff. Verify exact API name against `openai-agents==0.15.x` at plan-write.
- **User explicitly chose polite cap-message + admin tagging on `max_turns_exceeded`** (D-08) — no internal cap leaked to user; admin gets the actual reason via `Turn.error` field + `TurnCompleted` bus event.
- **User explicitly chose one Turn row per agent invocation** (D-09) — handoff = multiple Turns sharing `conversation_id`; per-agent latency histogram is honest. **Researcher MUST NOT collapse to one Turn per user message.**
- **User explicitly chose `try/finally` crash cleanup** (D-10) — closes pending Turn with `error` + `completed_at` on exception/cancellation. **Researcher MUST NOT pick the sweeper-job pattern or the delete-partial pattern.**
- **User explicitly chose Turn + Tool + Handoff lifecycle events on the bus (NO token streaming)** (D-11) — five typed events; Phase 6 WS surface is the consumer.
- **User explicitly chose Pydantic discriminated-union event shape** (D-12) — type-safe end-to-end; FE-ready JSON via `model_dump_json()`.

</specifics>

<deferred>
## Deferred Ideas

### From this discussion
- **Per-token `TurnTokenDelta` events on `ConversationBus`** (admin live token streaming) — explicitly deferred per D-11. Higher event rate (~10–20ms cadence) requires backpressure tuning we don't need; admin's live view animates message-by-message and tool-by-tool. Revisit in Phase 6 only if real demand emerges.
- **Per-agent `max_turns` override** — D-06 is global at 20. v2 if per-agent tuning becomes a real demand.
- **Specialist→triage back-handoff** — explicit v1 boundary (AI-02 + Pitfall #12 one-way). v2.
- **Specialist→specialist handoff** (e.g., Order Lookup → Returns) — same v1 boundary; v2.
- **Sweeper job for "abandoned" Turn rows** — not needed; D-10's try/finally closes them on the same request. v2 if process-crash-mid-request semantics ever change.
- **CRM client circuit breaker / rate limit** — D-15 keeps it simple; no automatic retries. Commercial forks add httpx-retries-transport via the same single-file swap point.
- **`/v1/models` periodic refresh** — D-14 is startup-only; restart picks up new models. v2 if fork demand emerges.
- **Cross-request `AgentFactory` cache** — D-17 rebuilds per-request. AI-05 SC3 explicitly mandates this; even if a planner thinks "cheap optimisation," caching would break SC3 verification.
- **Per-conversation budget cap (token budget across many turns)** — Pitfall #7 mentions this as a Demo Hardening soft cap; Phase 8 polish concern.
- **`input_guardrail` on document-derived context** (Pitfall #10 second half) — researcher to verify SDK 0.15 surface and decide whether to ship in Phase 5 ReturnsAgent or defer to Phase 8 polish.
- **AI cost / token-spend dashboard widgets** — REQUIREMENTS Out of scope ("AI cost / token-spend dashboard widgets — not selected as part of the v1 metric set; per-turn token usage is still captured at the conversation-detail level for observability"). v2 (COST-01..COST-03).

### Implicit deferrals (already mapped in ROADMAP.md)
- Admin REST endpoints (`/conversations`, `/agents`, `/stats`) — **Phase 6** (REST-01..REST-06)
- Admin WebSocket (`/ws/conversations/{id}`) consuming the bus — **Phase 6** (WS-01..WS-04)
- AUTH-05 / AUTH-06 admin frontend JWT storage and redirect — **Phase 7**
- User frontend handoff indicator UI — **Phase 7** (UFE-05)
- Admin Agents-management UI (per-agent model + instructions edit) — **Phase 7** (AGNT-01..AGNT-05)
- Grafana dashboard provisioning + cassette-based LLM mocks for fully-offline `make test` — **Phase 8** (TOOL-* + TEST-05)
- Realistic 50+ conversation demo seed (50+ conversations across 30 days; faker names) — **Phase 8** (POL-01..POL-02)
- Audit log for admin agent edits (FUT-03) — **v2**
- Cross-conversation memory (FUT-07) — **v2**
- Agent prompt version history + diff viewer (FUT-08) — **v2**
- A/B testing framework (FUT-09) — **v2**

### Reviewed Todos (not folded)
None — `gsd-sdk query todo.match-phase 5` ran clean (no pending todos matched this phase).

</deferred>

---

*Phase: 05-multi-agent-ai-core-persist-observability*
*Context gathered: 2026-05-04*
