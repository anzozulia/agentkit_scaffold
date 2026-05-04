# Phase 5: Multi-Agent AI Core + Persist Observability - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-05-04
**Phase:** 05-multi-agent-ai-core-persist-observability
**Areas discussed:** Agent prompts/policy & defaults, Memory + handoff context strategy, Observability semantics & bus events
**Areas declined (Claude's discretion):** Per-subagent tool surface

---

## Agent prompts, policy & defaults

### Triage routing style

| Option | Description | Selected |
|--------|-------------|----------|
| Declarative `handoff_description` per subagent | Each subagent ships a tight handoff_description; triage's prompt stays minimal ("route to most appropriate specialist; clarify if unclear"). SDK reads descriptions for routing. Single edit point per subagent. | ✓ |
| Prescriptive routing in triage prompt | Triage prompt enumerates the routing rules; two places to edit when adding/renaming a subagent. | |
| Both — prescriptive in triage AND descriptions on subagents | Belt-and-suspenders; risks drift. | |

**User's choice:** Declarative `handoff_description` per subagent.
**Notes:** Aligns with admin Phase 7 AGNT-03 — admin edits one subagent at a time.

### Returns policy text

| Option | Description | Selected |
|--------|-------------|----------|
| Generic 30-day window | "Returns within 30 days for unopened items; refunds 5–10 business days; damaged-in-transit any time; sale items final." Bland, real-feeling, industry-agnostic. | ✓ |
| Permissive food-product policy | 14-day, no perishables — tied to maslotom catalog flavour. | |
| Strict 7-day, sealed-only | Conservative; gives the agent clear deny scenarios. | |

**User's choice:** Generic 30-day window.
**Notes:** Admin-editable via Phase 7 AGNT-03; commercial forks can swap per-industry text without code changes.

### Anti-hallucination guardrail (AI-08)

| Option | Description | Selected |
|--------|-------------|----------|
| One-line tool-grounding directive | Single line: "If you don't know or tools don't return data, say so plainly — don't invent IDs/prices/policies." Tight, robust to admin edits. | ✓ |
| Multi-line refusal recipe | 3–4 line procedure; more thorough but bigger prompt and brittle. | |
| Triage version + specialist version | Different prose by role (triage's failure mode = misroute; specialist's = invent data). | |

**User's choice:** One-line tool-grounding directive.
**Notes:** CONTEXT.md D-03 also gives triage a slightly tweaked variant ("ask one short clarifying question rather than guess") since its failure mode differs — captured as a refinement, not a separate option.

### Default seed models (AI-10)

| Option | Description | Selected |
|--------|-------------|----------|
| Triage=`gpt-5.4`, all subagents=`gpt-5.4-mini` | Flagship for routing; mini for structured tool-calling. Lowest demo cost. Matches AI-10 verbatim. | ✓ |
| Triage=`gpt-5.4-mini`, all subagents=`gpt-5.4-mini` | Mini across the board; cheaper still; risks worse triage on ambiguous messages. | |
| Triage=`gpt-5.4`, Order/Catalog=`gpt-5.4-mini`, Returns/Cancel=`gpt-5.4` (mutator gets flagship) | Returns mutates — give it the flagship. | |

**User's choice:** Triage=`gpt-5.4` flagship, all subagents=`gpt-5.4-mini`.
**Notes:** Default seed; admin can override per-agent from Phase 7. Seed validated against the cached `app.state.available_models` list; D-14 covers fallback if `/v1/models` is unreachable at startup.

### Continue?

| Option | Description | Selected |
|--------|-------------|----------|
| Next area | Move on to Memory + handoff context strategy. | ✓ |
| More questions | Stay on prompts; dig into tone, language, instructions length cap. | |

---

## Memory + handoff context strategy

### Conversation memory (AI-06)

| Option | Description | Selected |
|--------|-------------|----------|
| ChatKit history only — no separate Session | `respond()` already loads `chatkit_items` via `simple_to_agent_input`. Single source of truth (Pitfall #1). Phase 4 already does this; Phase 5 inherits. | ✓ |
| Add Agents SDK SQLAlchemyAsyncSession backend | Second store for memory — risks two sources of truth. | |
| OpenAIConversationsSession (server-stored) | Memory at OpenAI; contradicts "Postgres is source of truth". | |

**User's choice:** ChatKit history only.
**Notes:** Locks the reuse of the existing `simple_to_agent_input` line in `app/chatkit/server.py:116`. Researcher MUST NOT add a separate Session backend.

### `max_turns` cap (AI-07 / Pitfall #7)

| Option | Description | Selected |
|--------|-------------|----------|
| max_turns=8 (Recommended) | Pitfall #7 sample default; covers triage→specialist + 4–6 tool calls. | |
| max_turns=10 | Slightly more headroom for chained tool calls. | |
| max_turns=6 | Tighter; forces clean per-message flows. | |

**User's choice:** Free-text — `20`.
**Notes:** User declined the recommendation. Permissive headroom for multi-step chained tool calls (e.g., search→get→check→place). Still capped to prevent runaway loops; admin observability surfaces issues if 20 ever proves wrong.

### Handoff context (Pitfall #7 / #12)

| Option | Description | Selected |
|--------|-------------|----------|
| `RunConfig.nest_handoff_history` | Collapses prior transcript into a single summary at handoff. Per Pitfall #12 — drastically reduces context bloat AND loss-of-thread. | ✓ |
| Pass-through (no filter) | Full transcript verbatim; risks bloat over multi-message conversations. | |
| `handoff() input_filter` — strip tool calls | Less aggressive; less effective at the bloat problem. | |

**User's choice:** `RunConfig.nest_handoff_history`.
**Notes:** Verify exact API name against `openai-agents==0.15.x` at plan-write per the ROADMAP research flag.

### Cap-exceeded UX (Pitfall #7 RunErrorHandlerInput)

| Option | Description | Selected |
|--------|-------------|----------|
| Polite cap message + admin signal | "Sorry — couldn't complete in one go. Could you rephrase?" + Turn.error="max_turns_exceeded" + bus event with error tag. | ✓ |
| Generic "Something went wrong" | ChatKit-style fallback; no special tagging. | |
| Surface the actual cap to user | Honest but exposes implementation detail. | |

**User's choice:** Polite cap message + admin signal.
**Notes:** Phase 6 dashboard can count occurrences via the error-tagged Turn rows / TurnCompleted events.

### Continue?

| Option | Description | Selected |
|--------|-------------|----------|
| Next area | Move on to Observability semantics & bus events. | ✓ |
| More questions | Stay here; dig into back-pressure, per-agent max_turns override, summary generation. | |

---

## Observability semantics & bus events

### `Turn` row shape for multi-agent message (OBS-02)

| Option | Description | Selected |
|--------|-------------|----------|
| One Turn per agent invocation | Handoff = multiple Turns. Each Turn has its own model + tokens + duration_ms + agent_name. Per-agent latency histogram is honest. Matches ARCHITECTURE §3.6 RunHooks sketch. | ✓ |
| One Turn per user message | All agents collapse into one row. Loses per-agent attribution; histogram becomes meaningless for multi-agent flows. | |
| One assistant Turn + child handoff_log | Splits the schema for marginal flexibility. | |

**User's choice:** One Turn per agent invocation.
**Notes:** `Turn.role` enum (`'user'` | `'assistant'`) shipped Phase 3 stays as-is for forward compat; v1 only writes `'assistant'` (D-16 — user messages live in chatkit_items).

### Crash cleanup

| Option | Description | Selected |
|--------|-------------|----------|
| `completed_at` + `error` in finally block | respond() wraps in try/except/finally. On exception/cancellation, write completed_at/error/duration for the open Turn. | ✓ |
| Leave pending; sweeper marks abandoned | Cleaner separation but adds infrastructure. | |
| Delete the partial Turn on crash | Loses the failure signal entirely. | |

**User's choice:** `completed_at` + `error` in finally block.
**Notes:** No "pending" rows ever sit in the DB; admin sees failed turns immediately.

### Bus event surface

| Option | Description | Selected |
|--------|-------------|----------|
| Turn + tool + handoff lifecycle | TurnStarted, TurnCompleted, ToolCallStarted, ToolCallCompleted, Handoff. NO token-by-token streaming. Matches ARCHITECTURE §3.6. | ✓ |
| Turn-level only | Only TurnStarted, TurnCompleted. Less rich live view. | |
| Lifecycle + token streaming (verbose) | Per-token TurnTokenDelta — high event rate, requires backpressure tuning. | |

**User's choice:** Turn + tool + handoff lifecycle (no token streaming).
**Notes:** Token streaming explicitly deferred — admin's live view animates message-by-message; per-token cadence (~10–20ms) would force Phase 6 WS backpressure tuning we don't need.

### Event wire shape

| Option | Description | Selected |
|--------|-------------|----------|
| Pydantic discriminated union | `Annotated[Union[...], Field(discriminator="type")]`. Type-safe end-to-end; FE-ready JSON via `model_dump_json()`. | ✓ |
| Plain dataclasses + custom serialiser | Cheaper at runtime; loses Pydantic round-trip + creates a serialisation seam. | |
| TypedDict / dict[str, Any] | Easiest; loses all type safety. | |

**User's choice:** Pydantic discriminated union.
**Notes:** Mirrors how chatkit-python types its own ThreadStreamEvent surface; mypy enforces the union end-to-end.

### Continue?

| Option | Description | Selected |
|--------|-------------|----------|
| I'm ready for context | All 12 captured decisions go into 05-CONTEXT.md. | ✓ |
| More questions | Stay on observability; dig into user-message Turn rows, queue backpressure, log line shape. | |

---

## Claude's Discretion

The user did not select these gray areas during `present_gray_areas` — researcher and planner pick concrete details aligned with the locked decisions, with the constraints captured in CONTEXT.md `<decisions>` D-13..D-25:

- **Per-subagent tool surface** (D-13) — one `function_tool` per CRM endpoint per Pitfall #10 least-privilege. Order Lookup ∈ {get_order_status, list_orders_for_customer, get_order_tracking}; Catalog ∈ {search_products, get_product, check_availability}; Returns ∈ {create_return, cancel_order, get_return_status}. All Pydantic input models concrete-typed with `extra='forbid'`.
- **Dynamic `/v1/models` load** (D-14) — startup-only fetch with `gpt-5*` family allowlist + baked-in fallback to D-04 seed set if the API call fails.
- **CRM HTTP client shape** (D-15) — singleton `httpx.AsyncClient`, error-as-tool-result (return `{"error": ..., "message": ...}` to the LLM AND PersistRunHooks tags `tool_calls.error`), no automatic retries.
- **User-message persistence** (D-16) — Phase 5 PersistRunHooks writes `'assistant'`-role Turns only; user messages stay in `chatkit_items` (single source of truth).
- **AgentFactory shape** (D-17) — per-request, single SELECT for all 4 configs, no caching across requests.
- **Phase 4 swap exact mechanics** (D-18) — TWO LINES inside `respond()` per the Phase 4 docstring contract; delete `_echo_agent` field + `settings.echo_stub_model` field; relax/remove the Phase 4 grep gates that ban these names.
- **AgentKitContext extension** (D-19) — add `bus: ConversationBus` + `crm: CrmClient` per the existing Phase 4 docstring announcement.
- **Logging contextvar** (D-20) — set `turn_id` in `on_agent_start`; clear in `on_agent_end` and the finally block.
- **Bus backpressure** (D-21) — `asyncio.Queue(maxsize=256)` per subscriber; drop-on-full with warn-log; don't block publishers.
- **`agent_configs` seed mechanics** (D-22) — new `make seed-agents` Make target mirroring Phase 3 `seed-admin`; `app/seed/agents.py`; idempotent upsert by `key`; root `make seed` chain extends to `seed: seed-crm seed-admin seed-agents`.
- **Prometheus collector firing** (D-23) — Phase 5 fires the real `.observe()` / `.inc()` calls inside PersistRunHooks; collectors already registered with zero values from Phase 3 D-12.
- **No REQUIREMENTS.md edits** (D-24) — current AI-* and OBS-* requirements are addressable as-written.
- **ConversationBus lifespan binding** (D-25) — constructed in `app/main.py` lifespan; bound to `app.state.bus`; injected into AgentKitContext via the chatkit handler.

## Deferred Ideas

See CONTEXT.md `<deferred>` for the full list. Highlights:

- Per-token `TurnTokenDelta` events (admin live token streaming) — explicitly deferred per D-11.
- Per-agent `max_turns` override — global at 20 in v1.
- Specialist→triage / specialist→specialist back-handoff — explicit v1 boundary (AI-02 + Pitfall #12 one-way topology).
- Sweeper job for "abandoned" Turn rows — not needed; D-10's try/finally closes them.
- CRM client circuit breaker / rate limit — D-15 keeps it simple in v1.
- `/v1/models` periodic refresh — D-14 is startup-only.
- Cross-request `AgentFactory` cache — would break AI-05 SC3.
- Per-conversation token-budget cap — Phase 8 polish concern.
- `input_guardrail` on document-derived context (Pitfall #10 second half) — researcher decides at plan-write whether to ship in Phase 5 ReturnsAgent or defer to Phase 8.
- AI cost / token-spend dashboard widgets — REQUIREMENTS Out of scope; v2 (COST-01..COST-03).
