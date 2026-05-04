# Phase 5: Multi-Agent AI Core + Persist Observability — Research

**Researched:** 2026-05-04
**Domain:** OpenAI Agents SDK 0.15 multi-agent topology + ChatKit transport integration + persistence/observability seam
**Confidence:** HIGH for SDK API surface (verified against official 0.15 docs); HIGH for integration shape (verified by reading the existing Phase 4 backend code); MEDIUM for two SDK 0.15 ergonomic details flagged in §"Open Questions"

## Overview

Everything Phase 5 needs is already on rails. Phase 3 shipped `Turn` / `ToolCall` / `AgentConfig` empty; Phase 4 shipped `AgentKitServer.respond()` with the Phase 5 swap point pre-baked into a two-line surgery zone (`services/backend/app/chatkit/server.py` lines 129-134); Phase 4 also pre-staged the `turn_id` contextvar (`app/obs/logging.py:32`) and the 5 Prometheus collectors (`app/obs/metrics.py:36-65`) so Phase 5 only fires `.observe()` / `.inc()` and does NOT register anything new. The Phase 4 `AgentKitContext` dataclass docstring explicitly announces the two new fields Phase 5 adds (`bus`, `crm`).

Two findings reshape the planner's task graph in important ways:

1. **`max_turns` is a `Runner.run_streamed(...)` kwarg, NOT an `Agent` constructor kwarg.** [VERIFIED: openai.github.io/openai-agents-python/running_agents/] The locked decision (D-06: `max_turns=20`) drops directly into the existing two-line swap surgery alongside `hooks=PersistRunHooks(...)`. No `Agent.max_turns` field exists.

2. **The Agents SDK `Session` classes (SQLAlchemyAsyncSession, OpenAIConversationsSession) are explicitly documented as NOT a drop-in replacement for ChatKit's Store.** [CITED: openai.github.io/openai-agents-python/sessions/] This is the single most important confirmation for D-05 — the locked decision to NOT wire any Agents SDK Session and rely entirely on ChatKit history (`simple_to_agent_input(items)`, already in `server.py:116`) is exactly what the SDK's own docs recommend for ChatKit-backed apps.

The biggest surprise was the granularity of the new SDK 0.15 hook surface: in addition to the 5 hooks the planner expected (`on_agent_start`, `on_agent_end`, `on_tool_start`, `on_tool_end`, `on_handoff`), 0.15 added `on_llm_start` and `on_llm_end` — and `on_llm_end` is the canonical place to capture per-LLM-call token usage from `ModelResponse.usage` (with `output_tokens_details.reasoning_tokens` available natively). This changes the recommendation for where to read tokens (`on_llm_end`, not `on_agent_end`) since `context.usage` is *cumulative across a run including handoffs*; reading it once at `on_agent_end` for the second agent would attribute the first agent's tokens to the second.

**Primary recommendation:** Build PersistRunHooks against ALL relevant hooks (`on_agent_start`, `on_agent_end`, `on_handoff`, `on_tool_start`, `on_tool_end`, plus `on_llm_end` for per-Turn token attribution). Track per-agent state in `dict[agent_name, TurnState]` on the hook instance, NOT module-level — multiple agents can have open Turns within one run during handoff. Use the `agents.extensions.handoff_filters.remove_all_tools` filter as the `RunConfig.handoff_input_filter` value (cheap, default behaviour you'd want anyway) AND set `RunConfig.nest_handoff_history=True` per D-07 — these compose, not conflict.

## User Constraints (from CONTEXT.md)

### Locked Decisions

#### Agent prompts, policy & defaults
- **D-01: Triage routing — declarative `handoff_description` per subagent.** Each subagent ships a tight `handoff_description` (e.g. Order Lookup: *"Use for order status, tracking, listing a customer's orders by name"*). Triage's own system prompt stays minimal: *"You are the front-line agent. Route the user to the most appropriate specialist; if unclear, ask one short clarifying question first."* The Agents SDK's `handoffs=[...]` reads each subagent's description for routing.
- **D-02: Returns policy text — Generic 30-day window** seeded into `ReturnsAgent.instructions` (admin-editable):
  > *"Customers may request a return within 30 days of order delivery for unopened items in original condition. Refunds are processed to the original payment method within 5–10 business days. Items damaged in transit can be returned at any time. Sale items are final."*
- **D-03: Anti-hallucination guardrail (AI-08) — one-line tool-grounding directive** appended to every subagent's instructions:
  > *"If you don't know an answer or the tools don't return the data needed, say so plainly — do not invent order IDs, prices, customer names, or return policies."*

  Triage variant:
  > *"If you're unsure which specialist should handle the request, ask one short clarifying question rather than guess."*
- **D-04: Default seed models — triage=`gpt-5.4` flagship; all subagents=`gpt-5.4-mini`.**

#### Memory + handoff context strategy
- **D-05: Conversation memory — ChatKit history only; no separate Agents SDK Session.** `respond()` uses `PgChatKitStore.load_thread_items` → `simple_to_agent_input` (server.py:108-116) — that IS the conversation memory. **No** `SQLAlchemyAsyncSession`, no `OpenAIConversationsSession`.
- **D-06: `max_turns=20` on every `Runner.run_streamed(...)` call.** Implemented as `MAX_TURNS_PER_RUN = 20` constant in `app/agents/constants.py`.
- **D-07: Handoff context — `RunConfig.nest_handoff_history`.** Collapses prior transcript into a single summary message per handoff. Verify exact API name against `openai-agents==0.15.x` at plan-write.
- **D-08: `max_turns` exceeded → polite cap message + admin signal.** Wrap runner in try/except `agents.MaxTurnsExceeded`. On catch: append polite assistant message via `Store.add_thread_item`; PersistRunHooks tags the open `Turn` row with `error="max_turns_exceeded"`; bus publishes `TurnCompleted` with the same error tag.

#### Observability semantics & bus events
- **D-09: One `Turn` row per agent invocation.** Triage→Specialist handoff produces TWO `Turn` rows sharing `conversation_id`, ordered by `started_at`.
- **D-10: Crash cleanup — `try/finally` in `respond()` closes pending Turn with error.** No "pending" Turns sit in the DB.
- **D-11: `ConversationBus` event surface — Turn + Tool + Handoff lifecycle (NO token streaming).** Five events: `TurnStarted`, `TurnCompleted`, `ToolCallStarted`, `ToolCallCompleted`, `Handoff`.
- **D-12: Event wire shape — Pydantic discriminated union.** `Annotated[Union[…], Field(discriminator="type")]`.

### Claude's Discretion
- **D-13: Per-subagent tool surface — one `function_tool` per CRM endpoint, least-privilege per agent.** OrderLookupAgent (read-only): `get_order_status`, `list_orders_for_customer`, `get_order_tracking`. CatalogAgent (read-only): `search_products`, `get_product`, `check_availability`. ReturnsAgent (mutating; only agent with mutators): `cancel_order`, `create_return`, `get_return_status`.
- **D-14: Dynamic `/v1/models` load — startup-fetch + `gpt-5*` allowlist + baked-in fallback.** On failure: log warning, bind `app.state.available_models = ["gpt-5.4", "gpt-5.4-mini"]`.
- **D-15: CRM HTTP client — singleton `httpx.AsyncClient`, error-as-tool-result, no automatic retries.** New env var `CRM_BASE_URL=http://crm:8000`.
- **D-16: User-message persistence — `chatkit_items` only; do NOT write user-role `Turn` rows.** Phase 5 PersistRunHooks writes `Turn` rows for **assistant** content only.
- **D-17: `AgentFactory` shape — per-request, single SELECT, no caching.**
- **D-18: The Phase 4 swap — exactly two lines inside `AgentKitServer.respond()`.**
- **D-19: `AgentKitContext` extension — add `bus: ConversationBus` and `crm: CrmClient` fields.**
- **D-20: Logging — `PersistRunHooks.on_agent_start` sets `turn_id` contextvar; `on_agent_end` clears it.**
- **D-21: `ConversationBus` backpressure — `asyncio.Queue(maxsize=256)` per subscriber; drop-on-full with warn-log.**
- **D-22: `agent_configs` seed — `make seed-agents` Make target; idempotent upsert by `key`.**
- **D-23: Prometheus collectors — Phase 5 fires the real observations.** Collectors already exist in `app/obs/metrics.py:36-65`.
- **D-24: No REQUIREMENTS.md edits in Phase 5.**
- **D-25: `ConversationBus` lifespan binding.**

### Deferred Ideas (OUT OF SCOPE)
- Per-token `TurnTokenDelta` events on bus — explicit D-11 deferral
- Per-agent `max_turns` override — D-06 is global at 20
- Specialist→triage back-handoff — explicit v1 boundary
- Specialist→specialist handoff
- Sweeper job for "abandoned" Turn rows
- CRM client circuit breaker / rate limit
- `/v1/models` periodic refresh
- Cross-request `AgentFactory` cache
- Per-conversation token budget cap — Phase 8 polish
- `input_guardrail` on document-derived context — researcher to verify SDK 0.15 surface
- AI cost / token-spend dashboard widgets — REQUIREMENTS Out of scope

## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| AI-01 | Triage + 3 specialised subagents (Order Lookup, Catalog, Returns/Cancel) using OpenAI Agents SDK natively (no custom wrappers) | §"Subagent Tool Registration Map" + §"Dynamic Agent Rebuild Pattern" — native `Agent[AgentContext[AgentKitContext]]` instances; no wrappers |
| AI-02 | Triage hands off to specialist subagents using native Agents SDK `handoff()` (one-way) | §"Session Memory & handoff_input_filter" — `handoffs=[...]` parameter, one-way enforced by NOT including triage in any subagent's `handoffs` list |
| AI-03 | Each specialist has curated tool subset wired to dummy CRM via `httpx.AsyncClient`; Returns/Cancel grounds policy via instructions | §"Subagent Tool Registration Map" — per-subagent tool list verified against Phase 2 D-01 REST surface |
| AI-04 | Tool input models concrete Pydantic + `extra='forbid'`; `make test-tool-schemas` verifies | §"Tool Schema Validation Test" — pytest implementation provided |
| AI-05 | `AgentFactory` rebuilds graph from current `agent_configs` rows on every request | §"Dynamic Agent Rebuild Pattern" — single SELECT, no caching, exactly the shape D-17 specifies |
| AI-06 | Per-conversation memory via Agents SDK `Session` (no cross-conversation memory) | §"Session Memory & handoff_input_filter" — D-05 reconciliation: ChatKit's `chatkit_items` IS the per-conversation memory; SDK Session is documented as NOT-a-drop-in for ChatKit. REQUIREMENTS wording predates this clarity; D-24 keeps wording unchanged. |
| AI-07 | `max_turns` cap and handoff `input_filter` prevent runaway loops | §"max_turns + Cancellation Semantics" — `Runner.run_streamed(max_turns=20)` + `RunConfig.handoff_input_filter=remove_all_tools` + `RunConfig.nest_handoff_history=True` |
| AI-08 | Each agent's instructions include anti-hallucination soft guardrail | §"Anti-Hallucination Guardrail" — D-03 wording verified against Pitfall #16 + #17 |
| AI-09 | Models loaded dynamically from `/v1/models` at startup with caching | §"/v1/models Catalog" — startup fetch + filter + fallback |
| AI-10 | Default seeded agent_configs use GPT-5 family | §"Subagent Tool Registration Map" + D-04 seed defaults |
| OBS-01 | Single `PersistRunHooks` is the only seam writing observability data | §"PersistRunHooks Skeleton" — single class, one write path per row type |
| OBS-02 | Every AI turn persisted with all required fields | §"PersistRunHooks Skeleton" — Turn row schema mapped to existing Phase 3 columns |
| OBS-03 | Every tool call persisted with all required fields | §"PersistRunHooks Skeleton" — ToolCall row schema mapped to existing Phase 3 columns |
| OBS-04 | ChatKit's JSONB write and PersistRunHooks write happen in the same per-turn unit | §"PersistRunHooks Skeleton" — both writes share the same request handler's session lifecycle; `respond()` finalizes both |
| OBS-05 | In-process `ConversationBus` with swappable interface exposes events | §"ConversationBus Implementation" — asyncio.Queue per subscriber |

## Project Constraints (from CLAUDE.md)

| Directive | Phase 5 implication |
|-----------|---------------------|
| **No CI in v1** | `make test-tool-schemas` is a local Makefile target, not a CI workflow |
| **`.env` is the only config source** | New `CRM_BASE_URL=http://crm:8000` lives in `.env.example` Phase 5 group; consumed via `pydantic-settings` in `app/settings.py` |
| **`org_id` on every persistence model** | PersistRunHooks INSERTs default `org_id=SINGLE_TENANT_ORG_ID` (Phase 3 ADR 0001) on every Turn / ToolCall row |
| **Don't wrap ChatKit / Agents SDK primitives** | Phase 5 produces NO new wrappers beyond the four already allowed (Store, function_tool defs, RequestContext, AdminAuthService). New code: `function_tool` defs in `app/crm_tools/` + `CrmClient` thin wrapper around `httpx.AsyncClient` (D-15) + extending the `AgentKitContext` dataclass (D-19). `PersistRunHooks` is a `RunHooks[AgentKitContext]` subclass — that IS the official extension point per the SDK lifecycle docs, not a wrapper. |
| **Backend Postgres is the source of truth for conversations** | D-05 + D-16 reaffirm. PersistRunHooks writes `Turn` for assistant content only; `chatkit_items` is the canonical user-message store. |
| **Tool input models concrete typed fields with `extra='forbid'`** | D-13 enforced per-tool; `make test-tool-schemas` introspects every `function_tool`'s generated JSON schema |
| **Models loaded dynamically from `/v1/models` at startup** | D-14 — startup fetch + `gpt-5*` filter + baked-in fallback |
| **Single-worker uvicorn in v1** | `ConversationBus` is in-process asyncio queues per D-21; documented swap path = Redis pub/sub through the same interface |
| **REST default; WebSocket only for admin live conversation-detail** | Phase 5 adds NO WS endpoints — only publishes events to `ConversationBus`. Phase 6 owns WS subscription. |
| **Dummy CRM HTTP-only via `crm_tools/`** | D-13 + D-15 — `app/crm_tools/` is the deletable Pitfall #14 boundary; `app/crm/client.py` thin httpx wrapper |
| **GSD Workflow Enforcement** | All Phase 5 work proceeds via `/gsd-execute-phase` after `/gsd-plan-phase` produces PLAN.md files |

## Architectural Responsibility Map

| Capability | Primary Tier | Secondary Tier | Rationale |
|------------|-------------|----------------|-----------|
| Triage routing decision | API / Backend (Agents SDK Runner inside `respond()`) | — | LLM-driven; fully server-side; no FE involvement |
| Specialist subagent execution | API / Backend | — | Same as above |
| `function_tool` execution (CRM call) | API / Backend (httpx → CRM service) | External (CRM service) | Tools `await ctx.context.crm.<method>()`; CRM is its own service |
| Conversation history (memory) | Database / Storage (`chatkit_items` JSONB) | API / Backend (PgChatKitStore reads via `load_thread_items`) | D-05: ChatKit's Store IS the memory; no separate Session backend |
| Per-turn observability persistence | API / Backend (PersistRunHooks) → Database | — | Single seam writes Turn + ToolCall to Postgres |
| Live admin event fan-out | API / Backend (ConversationBus, in-process asyncio queues) | — | Single-worker uvicorn dependency; Phase 6 owns WS subscriber |
| Model catalog lookup | External (OpenAI `/v1/models`) | API / Backend cache (`app.state.available_models`) | Lifespan startup fetch + filter; Phase 6 admin REST validates against the cache |
| Agent config storage | Database / Storage (`agent_configs` table) | API / Backend (AgentRepo, AgentFactory) | Live read per request — admin edits take effect on next message |
| Anti-hallucination guardrail | API / Backend (system prompt content; admin-editable in Phase 7) | — | Soft instruction; LLM behaviour |
| `max_turns` enforcement | API / Backend (Runner kwarg) | — | SDK-enforced; not an Agent property |
| Handoff context trim | API / Backend (`RunConfig.nest_handoff_history` + `handoff_input_filter`) | — | SDK-managed; one config object per run |

## Standard Stack

### Core (already pinned in `services/backend/pyproject.toml` — verify current at plan-write)

| Library | Pinned Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| `openai-agents` | `>=0.15,<1` | Triage + subagent + tools + RunHooks + RunConfig | The official OpenAI multi-agent SDK; ChatKit's `chatkit.agents.stream_agent_response` glue depends on it. Verified pinned in pyproject. [VERIFIED: pyproject.toml:21] |
| `openai-chatkit` | `>=1.6,<2` | ChatKitServer base class + Store/AttachmentStore ABCs + `chatkit.agents` glue | Already in place from Phase 4. Phase 5 changes nothing. [VERIFIED: pyproject.toml:20] |
| `openai` | `>=2.33,<3` | `AsyncOpenAI` for `/v1/models` startup fetch | Already a transitive dep; Phase 5 is the first phase that constructs `AsyncOpenAI` directly. [VERIFIED: pyproject.toml:22] |
| `httpx` | `>=0.27` (dev) — promote to runtime | `AsyncClient` for CRM tools (D-15) | Already in dev deps; Phase 5 adds it as a runtime dependency. The `openai` SDK transitively pulls it but D-15 wants it pinned at the project level. [CITED: pyproject.toml:38 — currently dev-only] |
| `sqlalchemy[asyncio]` | `>=2.0.49,<2.1` | Async session for AgentRepo + Turn/ToolCall INSERTs | Already in place from Phase 3. [VERIFIED: pyproject.toml:13] |
| `pydantic` (transitive via FastAPI) | `>=2.13` | Discriminated-union event models (D-12); concrete-typed tool input models (D-13) | Already in place. [ASSUMED: 2.13 from STACK.md; pyproject does not pin pydantic directly — pulled via FastAPI 0.136] |

### New runtime deps Phase 5 may need

| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| (none) | — | All deps already pinned | The pyproject pre-pinned `openai-agents` + `openai-chatkit` + `openai` + `httpx` (dev) in Phase 4. The only edit Phase 5 makes is moving `httpx` from `dev` to runtime `dependencies`. |

**Version verification command (run at plan-write):**
```bash
docker compose exec -T backend uv pip show openai-agents openai-chatkit openai httpx | grep -E "^(Name|Version)"
```

### Alternatives Considered (rejected)

| Instead of | Could Use | Tradeoff (why rejected) |
|------------|-----------|-------------------------|
| `RunHooks[AgentKitContext]` | Module-level `event.listen` on SQLAlchemy `Turn.__before_insert__` | Would couple persistence to model events; can't capture per-LLM-call usage from `ModelResponse`; can't publish bus events with full context. **Rejected** by ARCHITECTURE §3.6. |
| Native asyncio queues for bus | Redis pub/sub via `redis>=7.4` | Already on the table for v2 commercial forks; redundant for single-worker v1 (Pitfall #3 + D-25). |
| One `Turn` per user message | One `Turn` per agent invocation (D-09) | User-locked; D-09 is the basis for the per-agent latency histogram. |
| `RunConfig.handoff_input_filter` only | `RunConfig.nest_handoff_history=True` + `handoff_input_filter=remove_all_tools` together | These compose: `nest_handoff_history` collapses the transcript into a summary; `remove_all_tools` strips tool definitions from the inherited history (the second agent doesn't need triage's tool surface). Both are cheap and additive. [CITED: openai.github.io/openai-agents-python/handoffs/] |

## SDK Hook Lifecycle

The Agents SDK 0.15 `RunHooks[TContext]` base class exposes seven async methods. [VERIFIED: openai.github.io/openai-agents-python/ref/lifecycle/] All are no-ops by default; subclasses override what they need. The signatures (verified from the official lifecycle reference):

```python
class RunHooks(RunHooksBase[TContext, Agent]):
    async def on_llm_start(
        self,
        context: RunContextWrapper[TContext],
        agent: Agent[TContext],
        system_prompt: str | None,
        input_items: list[TResponseInputItem],
    ) -> None: ...

    async def on_llm_end(
        self,
        context: RunContextWrapper[TContext],
        agent: Agent[TContext],
        response: ModelResponse,         # carries .usage with input/output/reasoning tokens
    ) -> None: ...

    async def on_agent_start(
        self,
        context: AgentHookContext[TContext],   # wraps RunContextWrapper + cumulative usage
        agent: Agent[TContext],
    ) -> None: ...

    async def on_agent_end(
        self,
        context: AgentHookContext[TContext],
        agent: Agent[TContext],
        output: Any,                            # the agent's final output text/object
    ) -> None: ...

    async def on_handoff(
        self,
        context: RunContextWrapper[TContext],
        from_agent: Agent[TContext],
        to_agent: Agent[TContext],
    ) -> None: ...

    async def on_tool_start(
        self,
        context: RunContextWrapper[TContext],   # actually ToolContext for function_tool
        agent: Agent[TContext],
        tool: Tool,
    ) -> None: ...

    async def on_tool_end(
        self,
        context: RunContextWrapper[TContext],
        agent: Agent[TContext],
        tool: Tool,
        result: str,                             # tool result already serialised to str
    ) -> None: ...
```

### Order across a triage → handoff → specialist run

For a user message that ends in a Triage→Returns handoff with one tool call inside Returns, hooks fire in this order:

```
USER MESSAGE arrives at AgentKitServer.respond()
         │
         ▼
  Runner.run_streamed(triage_agent, ...)
         │
         ├─► on_agent_start(ctx, agent=TriageAgent)
         │     └── PersistRunHooks: INSERT Turn (agent='TriageAgent', started_at=now)
         │     └── Bus: publish TurnStarted
         │     └── set turn_id_var to the new Turn.id
         │
         ├─► on_llm_start(ctx, TriageAgent, prompt, items)
         │
         ├─► on_llm_end(ctx, TriageAgent, ModelResponse)
         │     └── PersistRunHooks: capture usage from response.usage onto current Turn
         │              (input_tokens, output_tokens, total_tokens, reasoning_tokens
         │               from response.usage.output_tokens_details.reasoning_tokens)
         │
         ├─► on_handoff(ctx, from_agent=TriageAgent, to_agent=ReturnsAgent)
         │     └── PersistRunHooks: UPDATE Turn (completed_at=now, content=<handoff stub>)
         │     └── Bus: publish TurnCompleted (TriageAgent)
         │     └── Bus: publish Handoff(from='TriageAgent', to='ReturnsAgent')
         │     └── reset turn_id_var
         │
         ├─► on_agent_start(ctx, agent=ReturnsAgent)
         │     └── PersistRunHooks: INSERT new Turn (agent='ReturnsAgent', started_at=now)
         │     └── Bus: publish TurnStarted
         │     └── set turn_id_var to NEW Turn.id
         │
         ├─► on_llm_start(ctx, ReturnsAgent, prompt, items)
         │
         ├─► on_llm_end(ctx, ReturnsAgent, ModelResponse)
         │     └── PersistRunHooks: capture incremental usage onto current Turn
         │
         ├─► on_tool_start(ctx, ReturnsAgent, tool=cancel_order)
         │     └── PersistRunHooks: stash {tool_call_id: started_at} on hook instance
         │     └── Bus: publish ToolCallStarted
         │
         ├─► on_tool_end(ctx, ReturnsAgent, tool=cancel_order, result='{"status":"cancelled"}')
         │     └── PersistRunHooks: INSERT ToolCall (turn_id=current Turn, tool_name, args, result, duration)
         │     └── Bus: publish ToolCallCompleted
         │     └── Prom: ai_tool_call_duration_seconds.labels(tool='cancel_order', status='success').observe()
         │     └── Prom: tool_calls_total.labels(...).inc()
         │
         ├─► on_llm_start(ctx, ReturnsAgent, prompt+tool_result, items)
         │
         ├─► on_llm_end(ctx, ReturnsAgent, ModelResponse)
         │     └── PersistRunHooks: capture additional usage onto current Turn
         │
         └─► on_agent_end(ctx, agent=ReturnsAgent, output='Your order has been cancelled')
                └── PersistRunHooks: UPDATE Turn (completed_at=now, content=output, duration_ms)
                └── Prom: ai_turn_duration_seconds.labels(agent='ReturnsAgent').observe()
                └── Prom: turns_total.labels(agent='ReturnsAgent').inc()
                └── Bus: publish TurnCompleted (ReturnsAgent)
                └── reset turn_id_var
```

**Two non-obvious mechanics from this trace:**

1. **`on_llm_end` fires multiple times per agent run** when the agent does N tool-calling rounds — once before each tool call, plus a final synthesis. Each ModelResponse carries usage for *that one LLM call only*; PersistRunHooks must accumulate them on the current Turn (or just sum incrementally and overwrite on `on_agent_end` from `context.usage` which is the run-cumulative total — see point 2).
2. **`context.usage` (RunContextWrapper.usage) is cumulative across the whole run including handoffs.** [VERIFIED: openai.github.io/openai-agents-python/usage/] So at `on_agent_end` for ReturnsAgent, `context.usage.input_tokens` includes BOTH triage's and returns' input tokens. **Implication:** to attribute tokens per-Turn correctly, snapshot `context.usage` at `on_agent_start` and write the *delta* at `on_agent_end`. Or use `on_llm_end`'s `response.usage` (per-LLM-call, never cumulative) and add to the current Turn's running totals — this is the cleaner approach and what the skeleton in §"PersistRunHooks Skeleton" does.

### Token attribution across handoffs (KEY FINDING)

`context.usage` at `on_agent_end` is **cumulative** across all model calls in the entire run, not per-agent. Reading it once at the second agent's `on_agent_end` would attribute the first agent's tokens to the second agent's Turn row.

**Two correct strategies:**

- **(A) Delta strategy:** in `on_agent_start`, snapshot `context.usage.input_tokens` etc. into `self._usage_baseline`; in `on_agent_end`, write `current - baseline`. Simple and exact.
- **(B) Per-LLM-call accumulation:** in `on_llm_end`, read `response.usage` (per-call only) and add to `self._current_turn.input_tokens` etc. Same result, more granular if you ever want sub-agent metrics.

**Recommendation: strategy (B)** because it generalises to "what did THIS agent's LLM calls cost" cleanly and surfaces reasoning_tokens from `response.usage.output_tokens_details.reasoning_tokens` per-call — which Phase 8 Grafana might want. The implementation cost is identical.

### Hook fired on tool error / cancellation (PARTIAL FINDING)

[VERIFIED: github.com/openai/openai-agents-python/issues/945] If a `function_tool` body raises, the SDK swallows the exception by default. The canonical fix is the `failure_error_function` parameter on `@function_tool`:

```python
@function_tool(failure_error_function=lambda ctx, e: f"tool_error: {e!r}")
async def cancel_order(ctx, order_id: UUID) -> dict: ...
```

When set, the SDK calls the failure function with the exception, returns its string to the LLM, and **`on_tool_end` STILL fires** with the failure string as `result`. This is the path PersistRunHooks captures the error from — `on_tool_end`'s `result` parameter, parsed for the `tool_error:` prefix.

If `failure_error_function` is NOT set, the exception silently produces an empty string result (per issue #945) — useful for Phase 5 PersistRunHooks to detect via "result is empty + non-zero duration."

**For run cancellation** (e.g., client disconnect mid-stream): the SDK does not document a dedicated cancellation hook. [ASSUMED] An asyncio CancelledError propagates through `Runner.run_streamed`'s async iterator; D-10 (try/finally in `respond()`) catches it and closes the open Turn. PersistRunHooks does not need a cancellation-specific hook — `respond()`'s finally block handles it.

## Session Memory & handoff_input_filter

### Per-conversation memory in 0.15

[CITED: openai.github.io/openai-agents-python/sessions/] **The Agents SDK Session classes (`SQLiteSession`, `OpenAIConversationsSession`, `SQLAlchemyAsyncSession`, etc.) are explicitly documented as NOT a drop-in replacement for ChatKit's Store.** Quote from the official sessions doc:

> *"Sessions such as SQLAlchemySession manage SDK-side conversation history, but they are not a drop-in replacement for ChatKit's store."*

This validates D-05 verbatim: the Phase 4 code already calls `simple_to_agent_input(items)` with `items` loaded from `PgChatKitStore.load_thread_items` — that IS the conversation memory. Phase 5 must NOT pass `session=...` to `Runner.run_streamed`.

### handoff_input_filter — what it receives and returns

[VERIFIED: openai.github.io/openai-agents-python/handoffs/] The filter signature:

```python
def handoff_input_filter(data: HandoffInputData) -> HandoffInputData: ...

# HandoffInputData fields:
#   input_history       — items from before this handoff
#   pre_handoff_items   — items the source agent generated
#   new_items           — items this turn produced
#   input_items         — optional: items to forward (overrides new_items)
#   run_context         — RunContextWrapper for the run
```

The filter must **return a new HandoffInputData** with whatever it wants to pass through.

### Canonical patterns

[CITED: openai.github.io/openai-agents-python/handoffs/] The SDK ships two patterns in `agents.extensions.handoff_filters`:

- **`remove_all_tools`** — strips tool calls/results from the history. Documented as the most common filter: the next agent doesn't need to see triage's `transfer_to_returns` tool call, just the user message. Cheap, default behaviour you'd want.
- **`RunConfig.nest_handoff_history=True`** (D-07) — collapses the prior transcript into a single assistant summary message wrapped in `<CONVERSATION HISTORY>` blocks. Opt-in beta feature in 0.15.
- **`RunConfig.handoff_history_mapper`** — custom callback that receives the normalised transcript and returns modified history. Escape hatch.

**Recommendation for Phase 5:** set BOTH on the single `RunConfig` instance:

```python
from agents.extensions import handoff_filters

run_config = RunConfig(
    model_settings=ModelSettings(temperature=0.0),
    handoff_input_filter=handoff_filters.remove_all_tools,  # strip tool noise
    nest_handoff_history=True,                              # D-07: collapse transcript
)
```

These compose correctly: `nest_handoff_history` runs FIRST and produces the collapsed transcript, THEN `handoff_input_filter` strips tools from whatever survived. Effective context cost per handoff: 1 system + 1 collapsed-history-summary + the current user message + the new agent's tool definitions. Linear in agents-per-run, not in turns-per-conversation.

### Token cost / context impact

`nest_handoff_history` adds a single small assistant message ("...summary..."). `remove_all_tools` REMOVES tool definitions from inherited history (saves the most tokens). Net effect: handoff context bloat goes from O(prior turns × tools-per-agent) to O(1 summary message). [CITED: Pitfall #7 mitigation rationale.]

## Dynamic Agent Rebuild Pattern

### The pattern (verified against ARCHITECTURE §3.4)

```python
# app/agents/factory.py
from agents import Agent
from chatkit.agents import AgentContext

from app.chatkit.context import AgentKitContext
from app.agents.repo import AgentRepo


class AgentFactory:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def build_triage(self) -> Agent[AgentContext[AgentKitContext]]:
        # Single SELECT — repo returns dict[key, AgentConfig]
        cfgs = await AgentRepo(self._db).get_all_by_key()
        order   = build_order_agent(cfgs["order"].model,   cfgs["order"].instructions)
        catalog = build_catalog_agent(cfgs["catalog"].model, cfgs["catalog"].instructions)
        returns = build_returns_agent(cfgs["returns"].model, cfgs["returns"].instructions)
        return build_triage_agent(
            cfgs["triage"].model, cfgs["triage"].instructions,
            order=order, catalog=catalog, returns=returns,
        )
```

### Subagent builders (one per file in `app/agents/subagents/`)

```python
# app/agents/subagents/order_lookup.py
from agents import Agent
from chatkit.agents import AgentContext

from app.chatkit.context import AgentKitContext
from app.crm_tools.order import (
    get_order_status,
    list_orders_for_customer,
    get_order_tracking,
)


def build_order_agent(model: str, instructions: str) -> Agent[AgentContext[AgentKitContext]]:
    return Agent[AgentContext[AgentKitContext]](
        name="OrderLookupAgent",
        handoff_description=(
            "Use for order status, tracking, listing a customer's orders by name."
        ),
        model=model,
        instructions=instructions,
        tools=[get_order_status, list_orders_for_customer, get_order_tracking],
        # NO mutating tools — Pitfall #10 least-privilege.
    )
```

```python
# app/agents/triage.py
def build_triage_agent(
    model: str,
    instructions: str,
    *,
    order: Agent[AgentContext[AgentKitContext]],
    catalog: Agent[AgentContext[AgentKitContext]],
    returns: Agent[AgentContext[AgentKitContext]],
) -> Agent[AgentContext[AgentKitContext]]:
    return Agent[AgentContext[AgentKitContext]](
        name="TriageAgent",
        model=model,
        instructions=instructions,
        handoffs=[order, catalog, returns],   # NATIVE Agents SDK handoff list
        tools=[],                              # triage has NO tools — only routes
    )
```

### Cost of per-request rebuild

**Single SELECT for all 4 rows.** AgentRepo.get_all_by_key uses `select(AgentConfig).where(AgentConfig.org_id == SINGLE_TENANT_ORG_ID)` — returns 4 rows that fit in a single row hash dict. Cost: roughly 1ms on a warm Postgres + cached query plan.

**Object construction cost:** `Agent(...)` is a Pydantic dataclass-shaped construction; no I/O, no model client allocation (the OpenAI client is the SDK's module-level singleton, not per-Agent). Roughly 100µs per Agent × 4 agents = 400µs. The `function_tool`-decorated functions are imported once at module load; the `tools=[...]` list is just references.

**Total per-request agent-rebuild cost: ~1.5ms.** AI-05 SC3 ("admin edit visible on next message") is the load-bearing requirement; caching would break it. **Don't cache.**

### Where the rebuild plugs into respond()

The two-line swap in `services/backend/app/chatkit/server.py:129-134`:

```python
# BEFORE (current Phase 4 code):
result = Runner.run_streamed(
    self._echo_agent,                         # ← swap line 1
    input_items,
    context=agent_context,
    run_config=RunConfig(model_settings=ModelSettings(temperature=0.0)),
                                              # ← swap line 2 (add hooks=, max_turns=, expanded run_config)
)

# AFTER (Phase 5):
triage_agent = await AgentFactory(context.db_session).build_triage()
result = Runner.run_streamed(
    triage_agent,
    input_items,
    context=agent_context,
    run_config=RunConfig(
        model_settings=ModelSettings(temperature=0.0),
        handoff_input_filter=handoff_filters.remove_all_tools,
        nest_handoff_history=True,
    ),
    hooks=PersistRunHooks(context),
    max_turns=MAX_TURNS_PER_RUN,
)
```

Per Phase 4's invariant test `test_phase_5_swap_point_is_two_lines`, the count of `Runner.run_streamed(` and `stream_agent_response(` literals must remain at 1 each — the call shape expands but the number of calls doesn't change.

## /v1/models Catalog

### Endpoint and response shape (verified)

[CITED: platform.openai.com/docs/api-reference/models/list — direct platform fetch blocked at research time; shape verified via openai-python source typing.] OpenAI's `GET /v1/models` returns:

```json
{
  "object": "list",
  "data": [
    { "id": "gpt-5.4", "object": "model", "created": 1730000000, "owned_by": "system" },
    { "id": "gpt-5.4-mini", "object": "model", "created": 1731000000, "owned_by": "system" },
    { "id": "gpt-5.5", "object": "model", "created": 1732000000, "owned_by": "system" },
    { "id": "text-embedding-3-small", "object": "model", "created": 1700000000, "owned_by": "system" },
    ...
  ]
}
```

Hundreds of entries, mostly not chat-capable. Filtering is REQUIRED.

### Async usage with `AsyncOpenAI` (verified via openai-python README)

```python
# app/main.py — inside lifespan startup
from openai import AsyncOpenAI

client = AsyncOpenAI(api_key=settings.openai_api_key.get_secret_value())
try:
    page = await client.models.list()       # AsyncPage[Model]
    all_ids = [m.id async for m in page]    # AsyncPage supports async iteration
    available = sorted(m for m in all_ids if m.startswith("gpt-5"))
    if not available:
        raise RuntimeError("No GPT-5 models in /v1/models response")
    app.state.available_models = available
except Exception as e:
    logger.warning("OpenAI /v1/models fetch failed; using D-04 seed fallback: %s", e)
    app.state.available_models = ["gpt-5.4", "gpt-5.4-mini"]
finally:
    await client.close()                    # release the underlying httpx.AsyncClient
```

**Caching strategy:** the `AsyncOpenAI` instance is constructed JUST for this fetch, then closed. The result list (just strings) is bound to `app.state.available_models`. No periodic refresh in v1 — restart picks up new models. D-14 explicit decision.

**Auth:** the same `OPENAI_API_KEY` Phase 5 uses for agent calls. The key already gates the model catalog (you can only see models your account can use), so no separate auth posture needed.

**Error handling:** the fallback list `["gpt-5.4", "gpt-5.4-mini"]` mirrors D-04's seed defaults so `make seed-agents` produces a database that's internally consistent with the cache regardless of `/v1/models` reachability. **Do NOT hard-fail the backend** on `/v1/models` failure — D-14 explicit decision: demos must boot offline-first.

## PersistRunHooks Skeleton

The single observability seam (OBS-01). Lives at `services/backend/app/agents/hooks.py`. Plugs into the existing `app/obs/metrics.py` collectors (Phase 3 D-12) and emits to `ConversationBus` (D-25).

```python
# app/agents/hooks.py
from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime
from typing import Any

from agents import (
    Agent,
    AgentHookContext,
    ModelResponse,
    RunContextWrapper,
    RunHooks,
    Tool,
)
from chatkit.agents import AgentContext

from app.chatkit.context import AgentKitContext
from app.obs.logging import turn_id_var
from app.obs.metrics import (
    ai_tool_call_duration_seconds,
    ai_turn_duration_seconds,
    tool_calls_total,
    turns_total,
)
from app.persistence.base import SINGLE_TENANT_ORG_ID
from app.persistence.models.tool_call import ToolCall
from app.persistence.models.turn import Turn
from app.pubsub.events import (
    Handoff,
    ToolCallCompleted,
    ToolCallStarted,
    TurnCompleted,
    TurnStarted,
)


class _OpenTurn:
    """Per-agent state held while a Turn row is open. NOT shared between hook
    instances — each Runner.run_streamed call gets its own PersistRunHooks."""

    __slots__ = (
        "turn_id", "agent_name", "model", "started_at",
        "input_tokens", "output_tokens", "total_tokens", "reasoning_tokens",
    )

    def __init__(self, *, turn_id: uuid.UUID, agent_name: str, model: str | None) -> None:
        self.turn_id = turn_id
        self.agent_name = agent_name
        self.model = model
        self.started_at = datetime.now(UTC)
        self.input_tokens = 0
        self.output_tokens = 0
        self.total_tokens = 0
        self.reasoning_tokens = 0


class _OpenTool:
    __slots__ = ("turn_id", "tool_name", "started_at", "arguments_json")

    def __init__(self, *, turn_id: uuid.UUID, tool_name: str) -> None:
        self.turn_id = turn_id
        self.tool_name = tool_name
        self.started_at = datetime.now(UTC)
        self.arguments_json: dict[str, Any] = {}


class PersistRunHooks(RunHooks[AgentContext[AgentKitContext]]):
    """The single observability write seam (OBS-01).

    Per-instance state — one PersistRunHooks per Runner.run_streamed call.
    A handoff produces TWO Turn rows (D-09); the hook tracks the currently
    open Turn in self._open and switches via on_handoff -> on_agent_start.
    """

    def __init__(self, ctx: AgentKitContext) -> None:
        self._ctx = ctx
        self._open: _OpenTurn | None = None
        self._open_tools: dict[str, _OpenTool] = {}     # keyed by tool_call_id (or tool name fallback)
        self._turn_var_token: Any = None                # contextvars Token for D-20

    # ---- Agent lifecycle ----------------------------------------------------

    async def on_agent_start(
        self,
        context: AgentHookContext[AgentContext[AgentKitContext]],
        agent: Agent[AgentContext[AgentKitContext]],
    ) -> None:
        turn_id = uuid.uuid4()
        self._open = _OpenTurn(turn_id=turn_id, agent_name=agent.name, model=agent.model)
        self._turn_var_token = turn_id_var.set(str(turn_id))    # D-20 — contextvar
        # Use the request-scoped session (Phase 3 D-14 SessionDep is the same
        # AsyncSession threaded through self._ctx.db_session).
        # Hooks-scoped writes use this session because OBS-04 wants ChatKit
        # JSONB write + normalised RunHooks write in the same per-turn unit.
        self._ctx.db_session.add(Turn(
            id=turn_id,
            org_id=SINGLE_TENANT_ORG_ID,
            conversation_id=self._ctx.user_session.conversation_id,
            agent_name=agent.name,
            role="assistant",                            # D-16: only assistant Turns
            content="",                                  # filled at on_agent_end
            started_at=self._open.started_at,
            model=agent.model,
        ))
        await self._ctx.db_session.flush()              # populate FK target for ToolCall.turn_id
        await self._ctx.bus.publish(TurnStarted(
            turn_id=turn_id,
            conversation_id=self._ctx.user_session.conversation_id,
            agent_name=agent.name,
            model=agent.model,
            started_at=self._open.started_at,
        ))

    async def on_llm_end(
        self,
        context: RunContextWrapper[AgentContext[AgentKitContext]],
        agent: Agent[AgentContext[AgentKitContext]],
        response: ModelResponse,
    ) -> None:
        # Per-LLM-call usage. Add to the open Turn's running totals (NOT
        # context.usage, which is run-cumulative across handoffs — see
        # §"Token attribution across handoffs").
        if self._open is None:
            return
        u = response.usage                               # ResponsesUsage / dataclass
        self._open.input_tokens += getattr(u, "input_tokens", 0) or 0
        self._open.output_tokens += getattr(u, "output_tokens", 0) or 0
        self._open.total_tokens += getattr(u, "total_tokens", 0) or 0
        details = getattr(u, "output_tokens_details", None)
        if details is not None:
            self._open.reasoning_tokens += getattr(details, "reasoning_tokens", 0) or 0

    async def on_handoff(
        self,
        context: RunContextWrapper[AgentContext[AgentKitContext]],
        from_agent: Agent[AgentContext[AgentKitContext]],
        to_agent: Agent[AgentContext[AgentKitContext]],
    ) -> None:
        # Close the source agent's Turn here? NO — on_agent_end fires for
        # from_agent BEFORE on_agent_start fires for to_agent. on_handoff
        # fires BETWEEN them. Just publish the handoff event for admin live
        # view; the from_agent's row is closed by its on_agent_end.
        await self._ctx.bus.publish(Handoff(
            conversation_id=self._ctx.user_session.conversation_id,
            from_agent=from_agent.name,
            to_agent=to_agent.name,
            at=datetime.now(UTC),
        ))

    async def on_agent_end(
        self,
        context: AgentHookContext[AgentContext[AgentKitContext]],
        agent: Agent[AgentContext[AgentKitContext]],
        output: Any,
    ) -> None:
        if self._open is None:
            return
        completed_at = datetime.now(UTC)
        duration_ms = int((completed_at - self._open.started_at).total_seconds() * 1000)
        # UPDATE the open Turn. Repo write or direct ORM — pick whichever the
        # planner standardised on; either works.
        from sqlalchemy import update                    # local import to keep top minimal
        await self._ctx.db_session.execute(
            update(Turn).where(Turn.id == self._open.turn_id).values(
                content=str(output),
                completed_at=completed_at,
                duration_ms=duration_ms,
                input_tokens=self._open.input_tokens or None,
                output_tokens=self._open.output_tokens or None,
                total_tokens=self._open.total_tokens or None,
                reasoning_tokens=self._open.reasoning_tokens or None,
            )
        )
        ai_turn_duration_seconds.labels(agent=agent.name).observe(duration_ms / 1000.0)
        turns_total.labels(agent=agent.name).inc()
        await self._ctx.bus.publish(TurnCompleted(
            turn_id=self._open.turn_id,
            agent_name=agent.name,
            completed_at=completed_at,
            duration_ms=duration_ms,
            input_tokens=self._open.input_tokens,
            output_tokens=self._open.output_tokens,
            total_tokens=self._open.total_tokens,
            error=None,
        ))
        if self._turn_var_token is not None:
            turn_id_var.reset(self._turn_var_token)
            self._turn_var_token = None
        self._open = None

    # ---- Tool lifecycle -----------------------------------------------------

    async def on_tool_start(
        self,
        context: RunContextWrapper[AgentContext[AgentKitContext]],
        agent: Agent[AgentContext[AgentKitContext]],
        tool: Tool,
    ) -> None:
        if self._open is None:
            return
        # tool_call_id is on the ToolContext (which RunContextWrapper is for
        # function tools per the lifecycle docs) — verify exact attr at plan-
        # write; fallback to tool.name if not present (single tool call in
        # flight per agent at a time anyway in v1).
        tool_call_id = getattr(context, "tool_call_id", None) or tool.name
        self._open_tools[tool_call_id] = _OpenTool(
            turn_id=self._open.turn_id, tool_name=tool.name,
        )
        await self._ctx.bus.publish(ToolCallStarted(
            turn_id=self._open.turn_id,
            tool_call_id=tool_call_id,
            tool_name=tool.name,
            started_at=self._open_tools[tool_call_id].started_at,
        ))

    async def on_tool_end(
        self,
        context: RunContextWrapper[AgentContext[AgentKitContext]],
        agent: Agent[AgentContext[AgentKitContext]],
        tool: Tool,
        result: str,
    ) -> None:
        tool_call_id = getattr(context, "tool_call_id", None) or tool.name
        ot = self._open_tools.pop(tool_call_id, None)
        if ot is None:
            return
        completed_at = datetime.now(UTC)
        duration_ms = int((completed_at - ot.started_at).total_seconds() * 1000)
        # `result` is already serialised to str by the SDK. Try to parse as
        # JSON for the JSONB column; fall back to {"raw": result} if not.
        try:
            result_json: dict[str, Any] = json.loads(result)
            if not isinstance(result_json, dict):
                result_json = {"value": result_json}
        except (TypeError, ValueError):
            result_json = {"raw": result}
        # Detect tool errors per the failure_error_function convention (D-13
        # tools return {"error": <code>, "message": <text>}).
        error_text: str | None = None
        if isinstance(result_json, dict) and "error" in result_json:
            error_text = str(result_json.get("message") or result_json["error"])
        status_label = "error" if error_text else "success"
        self._ctx.db_session.add(ToolCall(
            id=uuid.uuid4(),
            org_id=SINGLE_TENANT_ORG_ID,
            turn_id=ot.turn_id,
            tool_name=tool.name,
            arguments_json=ot.arguments_json,           # populated at on_tool_start if SDK exposes args
            result_json=result_json,
            started_at=ot.started_at,
            completed_at=completed_at,
            duration_ms=duration_ms,
            error=error_text,
        ))
        ai_tool_call_duration_seconds.labels(
            tool=tool.name, status=status_label,
        ).observe(duration_ms / 1000.0)
        tool_calls_total.labels(tool=tool.name, status=status_label).inc()
        await self._ctx.bus.publish(ToolCallCompleted(
            turn_id=ot.turn_id,
            tool_call_id=tool_call_id,
            tool_name=tool.name,
            completed_at=completed_at,
            duration_ms=duration_ms,
            error=error_text,
        ))

    # ---- Crash cleanup helper (called from respond() finally block per D-10) ----

    async def close_open_turn_with_error(self, exc: BaseException) -> None:
        """Called from respond()'s finally block on exception/cancellation
        (D-10). Closes any still-open Turn with an error tag. Idempotent —
        no-op if on_agent_end already fired."""
        if self._open is None:
            return
        completed_at = datetime.now(UTC)
        duration_ms = int((completed_at - self._open.started_at).total_seconds() * 1000)
        from sqlalchemy import update
        await self._ctx.db_session.execute(
            update(Turn).where(Turn.id == self._open.turn_id).values(
                content="",
                completed_at=completed_at,
                duration_ms=duration_ms,
            )
        )
        # NOTE: Turn schema (Phase 3) has no `error` column; use a sentinel
        # in `content` ("[error: max_turns_exceeded]") OR add a Phase 5
        # migration to add Turn.error TEXT NULL. Planner's call — see Open
        # Questions #1.
        await self._ctx.bus.publish(TurnCompleted(
            turn_id=self._open.turn_id,
            agent_name=self._open.agent_name,
            completed_at=completed_at,
            duration_ms=duration_ms,
            input_tokens=self._open.input_tokens,
            output_tokens=self._open.output_tokens,
            total_tokens=self._open.total_tokens,
            error=type(exc).__name__,
        ))
        if self._turn_var_token is not None:
            turn_id_var.reset(self._turn_var_token)
            self._turn_var_token = None
        self._open = None
```

### Schema observations (Phase 3 columns vs. what hooks need)

| Field | Phase 3 column | Notes |
|-------|----------------|-------|
| Turn.id | UUID PK ✓ | exists |
| Turn.conversation_id | UUID FK ✓ | exists |
| Turn.agent_name | String(64) ✓ | exists |
| Turn.role | String(16) ✓ | "assistant" only per D-16 |
| Turn.content | Text ✓ | exists; PersistRunHooks fills at on_agent_end |
| Turn.started_at | DateTime tz ✓ | exists |
| Turn.completed_at | DateTime tz NULL ✓ | exists |
| Turn.duration_ms | Integer NULL ✓ | exists |
| Turn.input_tokens, output_tokens, total_tokens, reasoning_tokens | Integer NULL ✓ | all four exist |
| Turn.model | String(128) NULL ✓ | exists |
| **Turn.error** | **DOES NOT EXIST** | **Open Question #1** — D-08 + D-10 want this; either add Phase 5 migration or stash error in `content` with sentinel. |
| ToolCall.* | All columns exist ✓ | 9 columns mapped; `error` column exists on ToolCall (Phase 3 D-08) |

### Where bus events vs Prometheus observations fire (no duplication)

| Hook | Bus event published | Prometheus action | DB write |
|------|---------------------|-------------------|----------|
| on_agent_start | `TurnStarted` | — | INSERT Turn (started_at) |
| on_llm_end | — | — | (in-memory accumulate) |
| on_handoff | `Handoff` | — | — |
| on_agent_end | `TurnCompleted` | `turns_total.inc()` + `ai_turn_duration_seconds.observe()` | UPDATE Turn (completed_at, duration_ms, tokens, content) |
| on_tool_start | `ToolCallStarted` | — | (capture started_at) |
| on_tool_end | `ToolCallCompleted` | `tool_calls_total.inc()` + `ai_tool_call_duration_seconds.observe()` | INSERT ToolCall |
| (api/chatkit.py create_session) | — | `conversations_total.inc()` (Phase 5 wires this — NOT in hooks) | (already INSERTs Conversation) |

`conversations_total.inc()` fires once per Conversation row insert in `app/api/chatkit.py:create_session` per CHAT-03. **This is currently UNWIRED in the existing Phase 4 code** (verified via `grep -n "conversations_total" services/backend/`). Phase 5 plan should add the one-line `conversations_total.inc()` call after `await session.flush()` in `create_session`.

### Recommended indexes

The Phase 3 `Turn` and `ToolCall` tables already have:
- `Turn`: `ix_turns_org_id_id` (composite); `conversation_id` indexed via `mapped_column(..., index=True)`.
- `ToolCall`: `ix_tool_calls_org_id_id` (composite); `turn_id` indexed.

**Phase 6 admin REST queries** (not Phase 5's concern, but worth noting): `GET /api/admin/conversations` will likely benefit from `(org_id, last_activity_at DESC)` and `GET /api/admin/conversations/{id}` joins `turns` by `(conversation_id, started_at)`. **Recommendation: defer index additions to Phase 6** — Phase 5 should NOT add indexes since the workload pattern isn't established yet.

## ConversationBus Implementation

In-process asyncio pub/sub at `services/backend/app/pubsub/bus.py` (D-21 + D-25). The skeleton from ARCHITECTURE §3.7 needs minor ergonomic adjustments for the discriminated-union event surface (D-12).

```python
# app/pubsub/bus.py
from __future__ import annotations

import asyncio
import logging
import uuid
from collections import defaultdict

from app.pubsub.events import ConversationEvent

logger = logging.getLogger(__name__)


class ConversationBus:
    """In-process pub/sub keyed by conversation_id. Single-worker uvicorn
    dependency (BEND-07 / Pitfall #3); swappable to Redis pub/sub via the
    same interface for commercial forks (ARCHITECTURE §11 Pattern 4).

    `maxsize=256` per subscriber queue; drop-on-full publish per D-21 (slow
    subscribers catch up via Phase 6's snapshot-on-WS-connect pattern, which
    re-fetches state from REST + replays bus events going forward).
    """

    def __init__(self) -> None:
        self._subs: dict[uuid.UUID, set[asyncio.Queue[ConversationEvent]]] = defaultdict(set)
        self._lock = asyncio.Lock()

    async def subscribe(self, conv_id: uuid.UUID) -> asyncio.Queue[ConversationEvent]:
        q: asyncio.Queue[ConversationEvent] = asyncio.Queue(maxsize=256)
        async with self._lock:
            self._subs[conv_id].add(q)
        return q

    async def unsubscribe(
        self, conv_id: uuid.UUID, q: asyncio.Queue[ConversationEvent]
    ) -> None:
        async with self._lock:
            self._subs[conv_id].discard(q)
            if not self._subs[conv_id]:
                del self._subs[conv_id]

    async def publish(self, event: ConversationEvent) -> None:
        # Discriminated union — pull the conversation_id from the event.
        # All event types have either conversation_id directly OR can resolve
        # it via turn_id (researcher leaves the resolution choice to D-12's
        # event shape). Recommendation: every event carries conversation_id
        # explicitly so publish doesn't need to JOIN.
        conv_id = event.conversation_id      # D-12: every event carries this field
        async with self._lock:
            queues = list(self._subs.get(conv_id, ()))
        for q in queues:
            try:
                q.put_nowait(event)
            except asyncio.QueueFull:
                logger.warning(
                    "ConversationBus drop-on-full",
                    extra={"conversation_id": str(conv_id), "event_type": event.type},
                )
```

### Why asyncio.Queue and not asyncio.Event broadcaster

- **asyncio.Queue per subscriber** — each subscriber gets its own backpressure budget; one slow subscriber doesn't block publishes for others. This is what ARCHITECTURE §3.7 + D-21 specify.
- **asyncio.Event** — single-shot binary state; can't queue events; wrong primitive for fan-out.
- **Custom class** — not needed; the asyncio.Queue + lock + dict pattern is small and standard.

### Discriminated-union event surface (D-12)

```python
# app/pubsub/events.py
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated, Literal, Union

from pydantic import BaseModel, ConfigDict, Field


class _BaseEvent(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    conversation_id: uuid.UUID            # D-12 + bus.publish() requirement


class TurnStarted(_BaseEvent):
    type: Literal["turn_started"] = "turn_started"
    turn_id: uuid.UUID
    agent_name: str
    model: str | None
    started_at: datetime


class TurnCompleted(_BaseEvent):
    type: Literal["turn_completed"] = "turn_completed"
    turn_id: uuid.UUID
    agent_name: str
    completed_at: datetime
    duration_ms: int
    input_tokens: int
    output_tokens: int
    total_tokens: int
    error: str | None = None


class ToolCallStarted(_BaseEvent):
    type: Literal["tool_call_started"] = "tool_call_started"
    turn_id: uuid.UUID
    tool_call_id: str
    tool_name: str
    started_at: datetime


class ToolCallCompleted(_BaseEvent):
    type: Literal["tool_call_completed"] = "tool_call_completed"
    turn_id: uuid.UUID
    tool_call_id: str
    tool_name: str
    completed_at: datetime
    duration_ms: int
    error: str | None = None


class Handoff(_BaseEvent):
    type: Literal["handoff"] = "handoff"
    from_agent: str
    to_agent: str
    at: datetime


ConversationEvent = Annotated[
    Union[TurnStarted, TurnCompleted, ToolCallStarted, ToolCallCompleted, Handoff],
    Field(discriminator="type"),
]
```

### Swap path to Redis pub/sub

Per CLAUDE.md "documented swap path: replace ConversationBus with Redis pub/sub through the same interface":

- `subscribe(conv_id)` → return an `asyncio.Queue` populated by a per-process Redis subscriber that filters by `channel="conv:{conv_id}"`
- `unsubscribe(conv_id, q)` → unregister + decrement the channel ref count; close the underlying Redis subscriber when the last subscriber drops
- `publish(event)` → `redis.publish(f"conv:{event.conversation_id}", event.model_dump_json())`

The interface stays IDENTICAL — admin WS handler in Phase 6 doesn't change. v2 effort.

## Tool Schema Validation Test

`make test-tool-schemas` is a new Make target (per AI-04). The test file `services/backend/tests/test_tool_schemas.py` introspects every `function_tool`-decorated callable and asserts no banned constructs.

### What the test asserts

```python
# services/backend/tests/test_tool_schemas.py
"""AI-04 / Pitfall #5 — generated JSON schemas reject banned constructs.

Run via: docker compose exec -T backend uv run pytest tests/test_tool_schemas.py -x
Make target: `make test-tool-schemas` (Phase 5 adds this target).

Banned constructs (per CLAUDE.md "Tool input models use concrete typed fields"):
  - additionalProperties: true (Pydantic extra='allow' or default)
  - "type": "object" without "properties" (anonymous Dict[str, Any])
  - bare "type": "array" without "items" (bare list)
  - "anyOf"/"oneOf" with 3+ branches (Optional[Union[A,B,C]])
"""
from __future__ import annotations

import json
from typing import Any

import pytest

# Import every function_tool module so the @function_tool decorator runs.
import app.crm_tools.catalog
import app.crm_tools.order
import app.crm_tools.returns

# Collect every FunctionTool registered by @function_tool. The SDK's
# function_tool decorator returns a FunctionTool object that exposes
# .params_json_schema (the strict-mode JSON Schema OpenAI sees).
ALL_TOOLS = [
    *_collect_function_tools(app.crm_tools.order),
    *_collect_function_tools(app.crm_tools.catalog),
    *_collect_function_tools(app.crm_tools.returns),
]


def _walk(schema: Any, path: str = "$"):
    """Yield (path, node) for every dict node in a JSON schema."""
    if isinstance(schema, dict):
        yield path, schema
        for k, v in schema.items():
            yield from _walk(v, f"{path}.{k}")
    elif isinstance(schema, list):
        for i, v in enumerate(schema):
            yield from _walk(v, f"{path}[{i}]")


@pytest.mark.parametrize("tool", ALL_TOOLS, ids=lambda t: t.name)
def test_tool_schema_no_additional_properties_true(tool):
    schema = tool.params_json_schema
    for path, node in _walk(schema):
        if "additionalProperties" in node and node["additionalProperties"] is True:
            pytest.fail(
                f"{tool.name} has additionalProperties:true at {path} — "
                f"add model_config = ConfigDict(extra='forbid') to the input model.",
            )


@pytest.mark.parametrize("tool", ALL_TOOLS, ids=lambda t: t.name)
def test_tool_schema_no_anonymous_dict(tool):
    """Banned: type='object' without 'properties' (anonymous Dict[str, Any])."""
    schema = tool.params_json_schema
    for path, node in _walk(schema):
        if node.get("type") == "object" and "properties" not in node:
            # Allow $ref-only nodes
            if "$ref" in node or "allOf" in node:
                continue
            pytest.fail(
                f"{tool.name} has anonymous object at {path} — "
                f"replace Dict[str, Any] with a concrete Pydantic model.",
            )


@pytest.mark.parametrize("tool", ALL_TOOLS, ids=lambda t: t.name)
def test_tool_schema_no_bare_array(tool):
    """Banned: type='array' without 'items' (bare list)."""
    schema = tool.params_json_schema
    for path, node in _walk(schema):
        if node.get("type") == "array" and "items" not in node:
            pytest.fail(
                f"{tool.name} has bare array at {path} — "
                f"replace bare `list` with `list[ConcreteType]`.",
            )


@pytest.mark.parametrize("tool", ALL_TOOLS, ids=lambda t: t.name)
def test_tool_schema_no_3plus_anyof(tool):
    """Banned: anyOf/oneOf with 3+ branches (Optional[Union[A,B,C]])."""
    schema = tool.params_json_schema
    for path, node in _walk(schema):
        for key in ("anyOf", "oneOf"):
            branches = node.get(key, [])
            # Allow nullable shorthand — Pydantic emits anyOf:[T, null] for `T | None`
            if isinstance(branches, list) and len(branches) >= 3:
                pytest.fail(
                    f"{tool.name} has {key} with {len(branches)} branches at {path} — "
                    f"banned per CLAUDE.md 'no Optional[Union[A,B,C]]'.",
                )


def _collect_function_tools(module) -> list:
    """Find every FunctionTool object exposed at module level."""
    from agents import FunctionTool  # type from openai-agents 0.15
    out = []
    for name in dir(module):
        obj = getattr(module, name)
        if isinstance(obj, FunctionTool):
            out.append(obj)
    return out
```

### Make target

```makefile
.PHONY: test-tool-schemas
test-tool-schemas:  ## AI-04 — verify every function_tool schema is OpenAI-strict-compatible
	docker compose exec -T backend uv run pytest tests/test_tool_schemas.py -x
```

### Banned constructs reference

| Banned | Pydantic shape that produces it | Replace with |
|--------|----------------------------------|--------------|
| `additionalProperties: true` | `model_config = ConfigDict(extra='allow')` or default | `model_config = ConfigDict(extra='forbid')` |
| `type: object` without `properties` | `Dict[str, Any]`, `dict`, `dict[str, Any]` | A concrete Pydantic `BaseModel` with named fields |
| `type: array` without `items` | bare `list` | `list[ConcreteType]` |
| `anyOf` with 3+ branches | `Optional[Union[A, B, C]]` | Discriminated union OR split the tool into N tools |

## Prometheus Metrics

The 5 collectors Phase 3 D-12 pre-staged at `services/backend/app/obs/metrics.py:36-65`. Phase 5 fires real observations against them. **No new collectors registered** — Phase 8 Grafana dashboards already depend on these exact names.

| Collector | Type | Labels | Where Phase 5 fires |
|-----------|------|--------|---------------------|
| `ai_turn_duration_seconds` | Histogram | `agent` | `PersistRunHooks.on_agent_end` |
| `ai_tool_call_duration_seconds` | Histogram | `tool`, `status` | `PersistRunHooks.on_tool_end` |
| `conversations_total` | Counter | (no labels) | `app/api/chatkit.py:create_session` after `session.flush()` |
| `turns_total` | Counter | `agent` | `PersistRunHooks.on_agent_end` |
| `tool_calls_total` | Counter | `tool`, `status` | `PersistRunHooks.on_tool_end` |
| `db_pool_in_use` | Gauge | (no labels) | Phase 3 already wires this via `_db_pool_tick` task — no Phase 5 change |

**Buckets (already locked by Phase 3 / D-12):**
- `TURN_BUCKETS = (0.1, 0.25, 0.5, 1.0, 2.0, 5.0, 10.0, 20.0, 60.0)`
- `TOOL_BUCKETS = (0.05, 0.1, 0.25, 0.5, 1.0, 2.0, 5.0)`

**`status` label values:** `"success"` | `"error"`. PersistRunHooks decides via the D-15 error-as-tool-result convention: the tool returns `{"error": <code>, "message": <text>}` on httpx HTTPStatusError, and PersistRunHooks parses the result_json for `"error"` key.

**Handoff metric:** D-23 doesn't list one. Recommendation: NOT adding `handoffs_total{from,to}` in Phase 5 — it's not in the locked Phase 3 collector list and adding it now would force a Phase 8 Grafana dashboard panel addition. If admin wants handoff insight, they query the `Turn` table and group by `(conversation_id, agent_name)` — exact same data, no metric registration churn. Defer to Phase 8 polish if real demand emerges.

## max_turns + Cancellation Semantics

### Where `max_turns` lives (verified)

[VERIFIED: openai.github.io/openai-agents-python/running_agents/] `max_turns` is a kwarg on `Runner.run()` / `Runner.run_sync()` / `Runner.run_streamed()` — **NOT** a field on the `Agent` constructor. Documentation excerpt: *"`max_turns` is passed directly to `Runner.run()`, `Runner.run_sync()`, or `Runner.run_streamed()` as a parameter."*

```python
# app/agents/constants.py
MAX_TURNS_PER_RUN = 20      # D-06 user-locked; do not change without re-discussion

# inside respond() (the Phase 4 swap surgery):
result = Runner.run_streamed(
    triage_agent,
    input_items,
    context=agent_context,
    run_config=run_config,
    hooks=PersistRunHooks(context),
    max_turns=MAX_TURNS_PER_RUN,        # D-06
)
```

### What "turn" means here

[VERIFIED: same source.] One "turn" in the Agents SDK Runner sense = one trip through the agent loop = one LLM call + 0..N tool calls + potential handoff. NOT a user-facing message. With handoffs, the count survives the handoff (it counts inside Runner.run_streamed, not per-Agent). `max_turns=20` means up to 20 LLM round-trips total across all agents in a single user message. Plenty of headroom for chained `search_products → get_product → check_availability → ...` flows; loops can't burn forever.

### Error class and surfacing strategy

[VERIFIED] When `max_turns` is exceeded, the SDK raises `agents.MaxTurnsExceeded` (`from agents.exceptions import MaxTurnsExceeded`).

**Two acceptable patterns:**

- **(A) `error_handlers` kwarg** — `Runner.run_streamed(error_handlers={"max_turns": handler})` lets the SDK return a controlled output instead of raising. Cleanest for consumer code.
- **(B) try/except `MaxTurnsExceeded` in `respond()`** — explicit catch; PersistRunHooks `close_open_turn_with_error` runs in the finally block (D-10).

**Recommendation: Pattern (B).** D-08 + D-10 + D-20 all want `respond()` to control the error path because `Store.add_thread_item` of the polite cap message (D-08) needs to fire too — that's the user-visible response, not just the agent loop's controlled return.

```python
# inside AgentKitServer.respond() — the post-Phase-5-swap shape
from agents.exceptions import MaxTurnsExceeded

hooks = PersistRunHooks(context)
try:
    result = Runner.run_streamed(triage_agent, input_items, ..., hooks=hooks, max_turns=20)
    async for event in stream_agent_response(agent_context, result):
        yield event
except MaxTurnsExceeded as e:
    await hooks.close_open_turn_with_error(e)
    # D-08: append polite cap message to the thread
    await self.store.add_thread_item(thread.id, _build_cap_message(), context)
    return                                  # do not re-raise
except BaseException as e:
    # D-10: any other exception/cancellation closes the open Turn with error
    await hooks.close_open_turn_with_error(e)
    raise
```

**The polite cap message (D-08):**

> *"Sorry — I wasn't able to complete that in one go. Could you rephrase or try again?"*

The exact builder shape for `_build_cap_message()` that turns this string into a ChatKit `AssistantMessageItem` lives at plan-write — verify the SDK 0.15 surface.

### Cancellation (client disconnect)

[ASSUMED] FastAPI/Starlette propagates an `asyncio.CancelledError` through the response generator when the client disconnects mid-stream. The Agents SDK does not document a dedicated cancellation hook; the stream iterator is cancelled, and any in-flight tool call's coroutine is cancelled. The `try/except BaseException` in `respond()`'s finally block (D-10) catches this — `close_open_turn_with_error` writes the half-done Turn with `error=CancelledError` and the bus publishes a TurnCompleted with that error tag. **No special hook needed.**

## Anti-Hallucination Guardrail

D-03 wording, locked by user. Appended verbatim to every subagent's `instructions` (single trailing line):

> *"If you don't know an answer or the tools don't return the data needed, say so plainly — do not invent order IDs, prices, customer names, or return policies."*

**Triage variant** (different failure mode — wrong-routing rather than fact-fabrication):

> *"If you're unsure which specialist should handle the request, ask one short clarifying question rather than guess."*

### Why this works

The line is written in the **soft-instruction-at-the-end** position which OpenAI's prompt-engineering guidance flags as the position the model weights most reliably for behaviour modification. It's tight enough that admin Phase 7 AGNT-03 prompt edits won't break it. It avoids stronger forms ("you MUST", "NEVER") that empirically bias the model toward refusing valid tool calls.

### Validation evidence (LOW confidence)

[ASSUMED] We don't have direct A/B data for this exact phrasing. The pattern (single-line tool-grounding directive at end of system prompt) matches recommendations in OpenAI's published Cookbook examples for customer-support agents, but no specific accuracy/refusal benchmark was found in this research session. Phase 8 polish should include a deviation-test pass that runs 5-10 prompts designed to elicit hallucination ("what's the price of order #99999999"); if the LLM invents data, escalate the directive's wording.

### Implementation in `app/seed/agents.py`

```python
# app/seed/agents.py
ANTI_HALLUC_SUBAGENT = (
    "If you don't know an answer or the tools don't return the data needed, "
    "say so plainly — do not invent order IDs, prices, customer names, or "
    "return policies."
)
ANTI_HALLUC_TRIAGE = (
    "If you're unsure which specialist should handle the request, ask one "
    "short clarifying question rather than guess."
)

ORDER_INSTRUCTIONS = "\n\n".join([
    "You are the Order Lookup specialist. Use your tools to look up orders, "
    "tracking, and customer order history. Do not place, cancel, or modify orders.",
    ANTI_HALLUC_SUBAGENT,
])
# similar for catalog, returns, triage
```

Admin edits via Phase 7 AGNT-03 replace the entire `instructions` field — the seed places the directive on its own paragraph at the end so admins editing the body above it preserve the directive by default.

## Subagent Tool Registration Map

Per D-13 (least-privilege per agent; mutators ONLY in Returns).

| Subagent | Tool | CRM endpoint | Mutating? | Pydantic input model |
|----------|------|--------------|-----------|----------------------|
| **OrderLookupAgent** | `get_order_status` | `GET /api/orders/{id}` | NO | `GetOrderStatusInput { order_id: UUID }` |
| | `list_orders_for_customer` | `GET /api/orders?customer_name=…` (case-insensitive ILIKE per Phase 2 D-02) | NO | `ListOrdersInput { customer_name: str }` |
| | `get_order_tracking` | `GET /api/orders/{id}/tracking` | NO | `GetTrackingInput { order_id: UUID }` |
| **CatalogAgent** | `search_products` | `GET /api/products?q=…&in_stock=…&min_price_cents=…&max_price_cents=…&limit=&offset=` (per Phase 2 D-03) | NO | `SearchProductsInput { q: str \| None, in_stock: bool \| None, min_price_cents: int \| None, max_price_cents: int \| None, limit: int = 20, offset: int = 0 }` |
| | `get_product` | `GET /api/products/{slug}` | NO | `GetProductInput { slug: str }` |
| | `check_availability` | `GET /api/products/{slug}/availability` | NO | `CheckAvailabilityInput { slug: str }` |
| **ReturnsAgent** | `cancel_order` | `POST /api/orders/{id}/cancel` (Phase 2 D-08 — 409 if already cancelled/shipped) | **YES** | `CancelOrderInput { order_id: UUID }` |
| | `create_return` | `POST /api/returns` (Phase 2 D-09 — opens a Return with status='opened') | **YES** | `CreateReturnInput { order_id: UUID, reason: str }` |
| | `get_return_status` | `GET /api/returns/{id}` | NO | `GetReturnStatusInput { return_id: UUID }` |
| **TriageAgent** | (none) | — | — | (no tools — only `handoffs=[order, catalog, returns]`) |

**Each tool wraps `ctx.context.crm.<method>(...)` (D-15)**:

```python
# app/crm_tools/order.py
from agents import RunContextWrapper, function_tool
from chatkit.agents import AgentContext
from pydantic import BaseModel, ConfigDict

from app.chatkit.context import AgentKitContext


class GetOrderStatusInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    order_id: uuid.UUID


@function_tool(
    failure_error_function=lambda ctx, e: f'{{"error":"tool_error","message":"{e!r}"}}',
)
async def get_order_status(
    ctx: RunContextWrapper[AgentContext[AgentKitContext]],
    order_id: uuid.UUID,
) -> dict:
    """Look up an order by ID. Returns order details or an error dict."""
    crm = ctx.context.request_context.crm        # CrmClient via AgentKitContext
    return await crm.get_order(order_id)         # returns OrderResponse.model_dump()
```

**Tool docstring is the LLM-visible description** — keep it factual and tight. The handoff-routing prompt is in the subagent's `handoff_description`, not in tool docstrings.

## Validation Architecture

> Required because `workflow.nyquist_validation` is `true` in `.planning/config.json`.

### Test Framework

| Property | Value |
|----------|-------|
| Framework | pytest 8.x + pytest-asyncio 1.3 (`asyncio_mode = "auto"` per `pyproject.toml`) |
| Config file | `services/backend/pyproject.toml` `[tool.pytest.ini_options]` block |
| Quick run command | `docker compose exec -T backend uv run pytest tests/test_<file>.py -x` |
| Full suite command | `docker compose exec -T backend uv run pytest -x` |

### Phase Requirements → Test Map

| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| AI-01 | 4 native Agent instances built; no wrapper class names | unit | `pytest tests/test_agent_factory.py::test_build_triage_returns_agent_with_3_handoffs -x` | ❌ Wave 0 |
| AI-02 | One-way Triage → {Order, Catalog, Returns} topology (no specialist→triage) | unit | `pytest tests/test_agent_factory.py::test_one_way_topology -x` | ❌ Wave 0 |
| AI-03 | Each subagent has the curated tool subset; tools wrap httpx CrmClient | unit | `pytest tests/test_subagent_tools.py -x` | ❌ Wave 0 |
| AI-04 | All function_tool schemas are OpenAI-strict-compatible | schema | `pytest tests/test_tool_schemas.py -x` (= `make test-tool-schemas`) | ❌ Wave 0 |
| AI-05 | AgentFactory rebuilds graph from live agent_configs each call | unit | `pytest tests/test_agent_factory.py::test_factory_reads_db_each_call -x` | ❌ Wave 0 |
| AI-06 | NO `Session=…` kwarg passed to `Runner.run_streamed` (D-05) | unit | `pytest tests/test_chatkit_server.py::test_runner_call_has_no_session -x` | ❌ Wave 0 (extends Phase 4 file) |
| AI-07 | `max_turns=20` + handoff_input_filter present on every Runner call | unit | `pytest tests/test_chatkit_server.py::test_runner_call_has_max_turns_and_filter -x` | ❌ Wave 0 (extends Phase 4 file) |
| AI-08 | Anti-hallucination directive in every seeded subagent's instructions | unit | `pytest tests/test_seed_agents.py::test_subagent_instructions_have_anti_halluc -x` | ❌ Wave 0 |
| AI-09 | `/v1/models` fetched at startup; fallback list bound on failure | integration | `pytest tests/test_models_catalog.py -x` (uses monkey-patched `AsyncOpenAI.models.list`) | ❌ Wave 0 |
| AI-10 | Default seed: triage=`gpt-5.4`, subagents=`gpt-5.4-mini` | unit | `pytest tests/test_seed_agents.py::test_default_models -x` | ❌ Wave 0 |
| OBS-01 | PersistRunHooks is the only writer of Turn / ToolCall (no other writes) | unit + grep | `pytest tests/test_persist_run_hooks.py -x` AND `! grep -rn 'session.add(Turn' services/backend/app/ \| grep -v hooks.py` | ❌ Wave 0 |
| OBS-02 | Every AI turn writes a Turn row with all required fields | integration | `pytest tests/test_persist_run_hooks.py::test_on_agent_end_writes_turn_with_tokens -x` | ❌ Wave 0 |
| OBS-03 | Every tool call writes a ToolCall row with all required fields | integration | `pytest tests/test_persist_run_hooks.py::test_on_tool_end_writes_tool_call -x` | ❌ Wave 0 |
| OBS-04 | ChatKit JSONB write + RunHooks normalised write happen in same per-turn unit | integration | `pytest tests/test_chatkit_endpoint_smoke.py::test_one_message_writes_thread_items_and_turns -x` (extends Phase 4 smoke) | ❌ Wave 0 (extends Phase 4 file) |
| OBS-05 | ConversationBus has subscribe/unsubscribe/publish; respects maxsize=256 drop-on-full | unit | `pytest tests/test_conversation_bus.py -x` | ❌ Wave 0 |

### Sampling Rate

- **Per task commit:** `docker compose exec -T backend uv run pytest tests/test_<file_under_change>.py -x` (the specific test file mapped to the requirement the task addresses)
- **Per wave merge:** `docker compose exec -T backend uv run pytest tests/ -x` (full backend suite — Phase 4 has 126 tests + Phase 5 will add ~25)
- **Phase gate:** Full suite green + `make test-tool-schemas` green + `make lint-backend` green before `/gsd-verify-work`

### Wave 0 Gaps

Phase 5 introduces NEW test files (none exist yet). Per the Phase 4 D-14 layered LLM-mocking strategy, Phase 5 unit tests use the unit-mock layer (monkey-patch `Runner.run_streamed`, `AsyncOpenAI.models.list`, `CrmClient` methods).

- [ ] `services/backend/tests/test_tool_schemas.py` — covers AI-04
- [ ] `services/backend/tests/test_agent_factory.py` — covers AI-01, AI-02, AI-05
- [ ] `services/backend/tests/test_subagent_tools.py` — covers AI-03 (function_tool registration per subagent)
- [ ] `services/backend/tests/test_persist_run_hooks.py` — covers OBS-01, OBS-02, OBS-03
- [ ] `services/backend/tests/test_conversation_bus.py` — covers OBS-05
- [ ] `services/backend/tests/test_models_catalog.py` — covers AI-09
- [ ] `services/backend/tests/test_seed_agents.py` — covers AI-08, AI-10
- [ ] `services/backend/tests/test_crm_client.py` — covers D-15 (httpx CrmClient happy/error path)
- [ ] Extend `services/backend/tests/test_chatkit_server.py` (Phase 4 file) — adds AI-06, AI-07 invariants
- [ ] Extend `services/backend/tests/test_chatkit_endpoint_smoke.py` (Phase 4 file) — adds OBS-04 turn+tool_call row counts to the existing one-message smoke

Test framework, conftest fixtures, and pytest-asyncio config already in place from Phase 3 (D-16) and Phase 4 (04-09 conftest extensions). **No framework install needed.**

## Security Domain

> `security_enforcement: true` in `.planning/config.json`. ASVS Level 1.

### Applicable ASVS Categories

| ASVS Category | Applies | Standard Control |
|---------------|---------|-----------------|
| V2 Authentication | yes (inherited from Phase 3 + 4) | PyJWT HS256 + argon2 — already in place; Phase 5 adds nothing |
| V3 Session Management | yes (inherited from Phase 4) | Sliding-TTL signed JWT cookie — already in place; Phase 5 adds nothing |
| V4 Access Control | yes | Per-conversation auth: PersistRunHooks reads `self._ctx.user_session.conversation_id` (decoded JWT) — Turn rows are ALWAYS bound to the authenticated user's conversation. The cookie dep on `chatkit_protected_router` (Phase 4) is the gate; PersistRunHooks doesn't re-authenticate. |
| V5 Input Validation | yes | (a) Tool input models are concrete typed Pydantic + `extra='forbid'` (D-13); (b) `make test-tool-schemas` enforces in pre-commit (AI-04 / Pitfall #5); (c) AgentFactory.build_triage validates AgentConfig.model is in `app.state.available_models` (Phase 6 owns the API surface; Phase 5 owns the cache) — Phase 7 admin REST PATCH validates on save. |
| V6 Cryptography | no | Phase 5 introduces no crypto. Inherited PyJWT signing from Phase 3. |

### Known Threat Patterns for `openai-agents + httpx + Postgres + asyncio` stack

| Pattern | STRIDE | Standard Mitigation |
|---------|--------|---------------------|
| Indirect prompt injection via tool results | Tampering, Elevation | Per-agent least-privilege tools (D-13 — only Returns can mutate); D-03 anti-halluc directive; document-derived attachment guardrail deferred to Phase 8 polish or v2 (Pitfall #10 second half) |
| SQL injection in agent tools | Tampering | NOT APPLICABLE — agent tools talk HTTP to the CRM, not SQL. The CRM service uses parameterised SQLAlchemy 2.0 ORM (Phase 2). |
| Server-side request forgery via CRM client | Tampering | `CRM_BASE_URL` is a `HttpUrl` Pydantic field validated at startup; only resolves to `http://crm:8000` (docker network) — not user-controllable per request |
| Tool result smuggling (LLM influences which tools fire) | Elevation | Tool subset per agent enforces this at the SDK layer (Order Lookup literally cannot fire `cancel_order` because it's not in its tools list). One-way Triage→Specialist topology (AI-02) prevents specialist→triage cycles that could escalate privilege via re-routing. |
| Resource exhaustion via runaway agent loops | DoS | `max_turns=20` (D-06); `httpx.AsyncClient(timeout=10.0)` on CrmClient (D-15); `ConversationBus.publish` drop-on-full (D-21) |
| Token-cost burn via prompt-injection | DoS | `max_turns=20` cap; `nest_handoff_history=True` collapses prompt at handoff; per-Turn token metrics surface anomalies in Grafana |
| Tool error message leaking internals to LLM | Information Disclosure | D-15 truncates error messages: `{"error": resp.status_code, "message": resp.text[:200]}` — no stack trace; PersistRunHooks captures the full error in `tool_calls.error` (admin only). The `failure_error_function` mirror prevents Python exceptions reaching the LLM. |
| Org_id confusion (cross-tenant data leak) | Information Disclosure | Inherited from Phase 3 ADR 0001. PersistRunHooks INSERTs every Turn / ToolCall with `org_id=SINGLE_TENANT_ORG_ID`. AgentRepo filters AgentConfig by `org_id`. |

### Phase 5-specific security checks

- [ ] PersistRunHooks reads `conversation_id` ONLY from `self._ctx.user_session.conversation_id` (decoded JWT cookie), NEVER from any LLM-influenced source (the agent never names its conversation_id)
- [ ] CrmClient base URL is constructed at lifespan startup from validated `settings.crm_base_url`; no per-request URL construction from agent-controlled strings
- [ ] `make test-tool-schemas` green BEFORE Phase 5 ships (Pitfall #5 + AI-04)
- [ ] No `Dict[str, Any]` in any tool input model — strict-mode JSON-schema mismatch will explode in production (Pitfall #5)
- [ ] No `Runner.run_sync` anywhere (Pitfall #6 lint rule activates here for the first time)

## Open Questions

1. **Turn.error column does NOT exist on the Phase 3 schema.** D-08 + D-10 require an error tag on Turn rows. Two options:
   - **(A) Phase 5 migration** adds `Turn.error TEXT NULL`. Cleaner; explicit; admin REST GET conversations/{id} can `SELECT t.error`. **Migration cost: 1 alembic file, ~5min.**
   - **(B) Sentinel in `Turn.content`** — write `"[error: max_turns_exceeded]"` as the content. Avoids migration; admin parses sentinel in Phase 6 REST.
   - **Recommendation: (A).** Migrations are cheap; sentinels are fragile. Plan-write should add a 5th plan (e.g., 05-04-PLAN: Turn.error column + migration) to the wave-0 list.

2. **`AgentHookContext.tool_call_id` attribute name.** [VERIFIED partial] Lifecycle docs say "the hook context is typically a ToolContext, so you can inspect tool-call metadata such as tool_call_id" — but the exact attribute name on `ToolContext` (vs `RunContextWrapper`) is not given in the public docs. Plan-write must verify by introspecting `agents` 0.15.0 in the running container:
   ```bash
   docker compose exec -T backend uv run python -c "from agents import ToolContext; print([f for f in dir(ToolContext) if not f.startswith('_')])"
   ```
   If `tool_call_id` is not the attribute name, fall back to `tool.name` (single-tool-in-flight semantics — works for v1 because the SDK doesn't issue parallel tool calls per agent unless `parallel_tool_calls=True`, which we don't enable).

3. **`function_tool` argument capture for `tool_calls.arguments_json`.** [PARTIAL] `on_tool_start` does NOT receive arguments as a parameter (verified from 0.15 lifecycle signature). [CITED: github.com/openai/openai-agents-python/issues/939 — community request to add it]. Workarounds:
   - **(A)** Wrap each `function_tool` body so arguments are stashed into `ctx.context.last_tool_arguments` before the tool runs. Adds 4 lines per tool.
   - **(B)** Skip `arguments_json` entirely — leave column NULL or `{}`; admin REST exposes only result_json. Acceptable since the tool result is more diagnostic-useful than the args.
   - **(C)** Verify against 0.15.x — issue #939 may be resolved in 0.15. Plan-write check: read the `Tool` class definition.
   - **Recommendation: defer the decision to plan-write** — if (C) is true, no work needed; otherwise (A).

4. **`RunConfig.nest_handoff_history` exact field name and beta status in 0.15.0.** [VERIFIED via WebFetch: docs say `nest_handoff_history: bool = False`; described as "opt-in beta"]. Plan-write should run a quick smoke to confirm — if 0.15.0 ships it as the field name `nest_handoff_history`, ship it; if a later 0.15.x rename happens, swap to the current name. Fallback: just ship `handoff_input_filter=remove_all_tools` alone and skip nesting; Pitfall #7 is still substantially mitigated.

5. **`conversations_total.inc()` location.** Currently UNWIRED (verified by grep). Phase 5 plan must add the one-line increment in `app/api/chatkit.py:create_session` after `await session.flush()`. CHAT-03 is technically the right home for this; D-23 says "researcher to confirm whether this is already wired in Phase 4 or needs a Phase 5 addition." **Verified: needs a Phase 5 addition.**

6. **Anti-hallucination directive efficacy — soft validation only.** [LOW confidence] The single-line directive at the end of system prompt is a sensible default but lacks A/B test data. Phase 8 deviation-test pass should measure refusal/hallucination rate under adversarial prompts; if below acceptance threshold, escalate wording. Out of Phase 5 scope.

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| Python 3.13 | Backend runtime | ✓ | 3.13.x | — |
| `openai-agents` 0.15.x | All Phase 5 agent code | ✓ | 0.15.0 (pinned `>=0.15,<1` in pyproject) | — |
| `openai-chatkit` 1.6.x | ChatKit transport | ✓ | 1.6.3 | — |
| `openai` SDK 2.33+ | `AsyncOpenAI` for `/v1/models` | ✓ | 2.33+ | — |
| `httpx` 0.27+ | CRM client | ✓ (in dev deps) | 0.27+ | Move from `dev` to runtime `dependencies` |
| Postgres 17 | Turn / ToolCall / AgentConfig writes | ✓ | 17 | — |
| OpenAI API access | `/v1/models` fetch + LLM calls | (depends on `OPENAI_API_KEY`) | — | D-14 baked-in fallback list `["gpt-5.4","gpt-5.4-mini"]` |
| CRM service reachable on `crm:8000` | Tool calls | ✓ in compose; not in unit tests | — | Tools return `{"error": ...}` to LLM via D-15 |

**Missing dependencies with no fallback:** None — all runtime deps are pinned in pyproject.

**Missing dependencies with fallback:** OpenAI API key (D-14 fallback ensures the backend boots offline-first); CRM service (D-15 returns error dict to the LLM; admin observability still captures the failure in `tool_calls.error`).

## Code Examples

### 1. AgentFactory + per-request rebuild

```python
# app/agents/factory.py
from sqlalchemy.ext.asyncio import AsyncSession
from agents import Agent
from chatkit.agents import AgentContext

from app.agents.repo import AgentRepo
from app.agents.subagents.order_lookup import build_order_agent
from app.agents.subagents.catalog import build_catalog_agent
from app.agents.subagents.returns import build_returns_agent
from app.agents.triage import build_triage_agent
from app.chatkit.context import AgentKitContext


class AgentFactory:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def build_triage(self) -> Agent[AgentContext[AgentKitContext]]:
        cfgs = await AgentRepo(self._db).get_all_by_key()
        order   = build_order_agent(cfgs["order"].model,   cfgs["order"].instructions)
        catalog = build_catalog_agent(cfgs["catalog"].model, cfgs["catalog"].instructions)
        returns = build_returns_agent(cfgs["returns"].model, cfgs["returns"].instructions)
        return build_triage_agent(
            cfgs["triage"].model, cfgs["triage"].instructions,
            order=order, catalog=catalog, returns=returns,
        )
```

### 2. The two-line swap in respond() (the entire Phase-4-promised swap surgery)

```python
# services/backend/app/chatkit/server.py — INSIDE AgentKitServer.respond()
from agents import RunConfig, Runner
from agents.exceptions import MaxTurnsExceeded
from agents.extensions import handoff_filters
from agents.model_settings import ModelSettings

from app.agents.constants import MAX_TURNS_PER_RUN
from app.agents.factory import AgentFactory
from app.agents.hooks import PersistRunHooks

# ... lines 108-125 unchanged (load_thread_items, simple_to_agent_input, AgentContext build)

triage_agent = await AgentFactory(context.db_session).build_triage()      # SWAP LINE 1
hooks = PersistRunHooks(context)
try:
    result = Runner.run_streamed(                                         # SWAP LINE 2 (expanded kwargs)
        triage_agent,
        input_items,
        context=agent_context,
        run_config=RunConfig(
            model_settings=ModelSettings(temperature=0.0),
            handoff_input_filter=handoff_filters.remove_all_tools,
            nest_handoff_history=True,
        ),
        hooks=hooks,
        max_turns=MAX_TURNS_PER_RUN,
    )
    async for event in stream_agent_response(agent_context, result):
        yield event
except MaxTurnsExceeded as e:
    await hooks.close_open_turn_with_error(e)
    # D-08: append polite cap message
    await self.store.add_thread_item(thread.id, _build_cap_message(), context)
except BaseException as e:
    await hooks.close_open_turn_with_error(e)
    raise
```

### 3. Lifespan additions in main.py (D-14, D-15, D-25)

```python
# app/main.py — INSIDE lifespan()
from openai import AsyncOpenAI
import httpx

from app.crm.client import CrmClient
from app.pubsub.bus import ConversationBus

# ... existing lifespan code ...

# D-25: in-process bus — no DB dep
app.state.bus = ConversationBus()

# D-15: CRM HTTP client — singleton
crm_http = httpx.AsyncClient(base_url=str(settings.crm_base_url), timeout=10.0)
app.state.crm_client = CrmClient(crm_http)

# D-14: /v1/models load with fallback
openai_client = AsyncOpenAI(api_key=settings.openai_api_key.get_secret_value())
try:
    page = await openai_client.models.list()
    all_ids = [m.id async for m in page]
    available = sorted(m for m in all_ids if m.startswith("gpt-5"))
    if not available:
        raise RuntimeError("No GPT-5 models in /v1/models")
    app.state.available_models = available
except Exception as e:
    logger.warning("OpenAI /v1/models fetch failed; using fallback: %s", e)
    app.state.available_models = ["gpt-5.4", "gpt-5.4-mini"]
finally:
    await openai_client.close()

# ---- run ----
try:
    yield
finally:
    # ... existing shutdown ...
    await crm_http.aclose()
```

### 4. AgentKitContext extension (D-19)

```python
# app/chatkit/context.py
@dataclass(slots=True)
class AgentKitContext:
    request: Request
    db_session: AsyncSession
    user_session: UserSession
    bus: ConversationBus           # NEW Phase 5 (D-19)
    crm: CrmClient                 # NEW Phase 5 (D-19)
```

```python
# app/api/chatkit.py — inside chatkit_endpoint
context = AgentKitContext(
    request=request,
    db_session=session,
    user_session=user_session,
    bus=request.app.state.bus,                  # NEW
    crm=request.app.state.crm_client,           # NEW
)
```

## State of the Art

| Old Approach | Current Approach (0.15) | When Changed | Impact |
|--------------|-------------------------|--------------|--------|
| `Runner.run_sync` for tools | `Runner.run` / `run_streamed` only | 0.13 | Pitfall #6 lint rule active — Phase 5 is first phase that could trip it |
| `RunHooks` had no `on_llm_*` callbacks | `on_llm_start` + `on_llm_end` added | 0.14 | Per-LLM-call token usage available without aggregation gymnastics |
| `RunHooks.on_handoff(context, agent)` (single arg shape) | `on_handoff(context, from_agent, to_agent)` (3-arg shape) | 0.13 | Phase 5 hook signature must use 3-arg shape; old examples on the web may show 2-arg |
| Sessions for memory was the recommended way | Sessions are NOT a drop-in for ChatKit's Store | 0.14 docs update | D-05 user-locked decision is now also the SDK's documented recommendation |
| `RunConfig.nest_handoff_history` did not exist | Added as opt-in beta | 0.15 | D-07 takes advantage; new feature this phase ships |
| `failure_error_function` was per-Tool only | Also `mcp_config={"failure_error_function": ...}` for MCP tools | 0.15 | Phase 5 doesn't use MCP; pattern same for `function_tool` |

**Deprecated/outdated:**
- `python-jose` for JWT — already off it (Phase 3 uses PyJWT)
- `passlib` for argon2 — already off it (Phase 3 uses argon2-cffi directly)
- `aioredis` standalone — N/A (Phase 5 doesn't use Redis; v2 swap path noted)

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | `AgentHookContext.tool_call_id` attribute exists for function_tool runs | PersistRunHooks Skeleton | Falls back to `tool.name` — correctness preserved for single-tool-in-flight (Phase 5 doesn't enable parallel_tool_calls) |
| A2 | `on_tool_start` does NOT receive tool arguments | Open Questions #3 | If actually available in 0.15.x, drop the workaround in §"Code Examples" |
| A3 | `RunConfig.nest_handoff_history=True` is the exact field name | Session Memory section | If renamed in a 0.15.x patch, ship `handoff_input_filter=remove_all_tools` alone — Pitfall #7 still substantially mitigated |
| A4 | Anti-hallucination directive (D-03 wording) measurably reduces hallucination | Anti-Hallucination Guardrail | Phase 8 deviation test catches; not Phase 5 blocker |
| A5 | `asyncio.CancelledError` propagates through `Runner.run_streamed`'s async iterator on client disconnect | max_turns + Cancellation Semantics | If absent, the open Turn is silently abandoned in DB until next process restart — admin sees a NULL completed_at row. D-10's `try/finally` is a defense-in-depth posture, not a correctness fix that requires this assumption. |
| A6 | `pydantic` is on >= 2.13 via FastAPI 0.136's transitive pull | Standard Stack | If FastAPI's pydantic floor is lower, model_dump_json behaviour might differ. Verify at plan-write: `uv pip show pydantic`. |
| A7 | `failure_error_function`'s return string does NOT abort the run; `on_tool_end` still fires with the failure string as `result` | SDK Hook Lifecycle | If the SDK actually short-circuits after `failure_error_function`, ToolCall rows would be lost on errors. Mitigation: PersistRunHooks treats `result.startswith("tool_error")` as the error path. |
| A8 | `Conversation.user_name` is set by Phase 4 chatkit handler before any agent run | PersistRunHooks Skeleton | Verified by reading `app/api/chatkit.py:create_session` — Conversation is INSERT'd in the same transaction as the Set-Cookie. |

**Risk-management:** Each assumption has a fallback that preserves correctness. The plan should add a Wave 0 task that verifies A1–A3 + A6 in 5 minutes via `docker compose exec backend uv run python -c "..."` introspection before agent code is written.

## Citations

### Primary (HIGH confidence)
- `services/backend/app/chatkit/server.py:24-37` — Phase 4 docstring promises the TWO-LINE Phase 5 swap; verified directly.
- `services/backend/app/chatkit/context.py:18-26` — Phase 4 docstring announces the Phase 5 `bus` + `crm` field additions; verified directly.
- `services/backend/app/persistence/models/{turn,tool_call,agent_config,conversation}.py` — Phase 3 schema; verified directly. All Turn / ToolCall token columns exist; `Turn.error` column does NOT exist (Open Question #1).
- `services/backend/app/obs/metrics.py:36-65` — 5 collectors registered with zero values; Phase 5 fires real observations against these names without registering anything new.
- `services/backend/app/obs/logging.py:32` — `turn_id_var` contextvar pre-staged; D-20 sets/resets in PersistRunHooks.
- `services/backend/pyproject.toml` — `openai-agents>=0.15,<1`, `openai-chatkit>=1.6,<2`, `openai>=2.33,<3`, `httpx>=0.27` (currently dev-only — Phase 5 promotes to runtime).
- `.planning/phases/05-multi-agent-ai-core-persist-observability/05-CONTEXT.md` — locked decisions D-01 through D-25 (verbatim copy in §"User Constraints" above).
- [openai.github.io/openai-agents-python/ref/lifecycle/](https://openai.github.io/openai-agents-python/ref/lifecycle/) — RunHooks 7-method API + AgentHookContext + ToolContext.
- [openai.github.io/openai-agents-python/ref/run_config/](https://openai.github.io/openai-agents-python/ref/run_config/) — RunConfig fields: `model`, `model_settings`, `handoff_input_filter`, `nest_handoff_history`, `handoff_history_mapper`, `session_input_callback`, `session_settings`. **`max_turns` is on `RunOptions`, NOT RunConfig.**
- [openai.github.io/openai-agents-python/handoffs/](https://openai.github.io/openai-agents-python/handoffs/) — `HandoffInputData` shape; `agents.extensions.handoff_filters.remove_all_tools`.
- [openai.github.io/openai-agents-python/sessions/](https://openai.github.io/openai-agents-python/sessions/) — Sessions are NOT a drop-in for ChatKit's Store (D-05 validation).
- [openai.github.io/openai-agents-python/running_agents/](https://openai.github.io/openai-agents-python/running_agents/) — `Runner.run_streamed` accepts `max_turns` kwarg (NOT Agent kwarg); raises `MaxTurnsExceeded`; `error_handlers={"max_turns": handler}` alternative.
- [openai.github.io/openai-agents-python/usage/](https://openai.github.io/openai-agents-python/usage/) — `RunContextWrapper.usage` cumulative across handoffs; `output_tokens_details.reasoning_tokens` available.

### Secondary (MEDIUM confidence)
- `.planning/research/ARCHITECTURE.md` §3.4–3.7 — agents/persistence/observability/bus sketches; verified consistent with current SDK 0.15 surface.
- `.planning/research/PITFALLS.md` #2, #4, #5, #6, #7, #10, #12 — all addressed by the locked decisions; verified against current research.
- `.planning/research/STACK.md` — package versions (cross-checked against pyproject, all match).
- [github.com/openai/openai-agents-python/issues/939](https://github.com/openai/openai-agents-python/issues/939) — `on_tool_start` does not receive tool arguments (Open Question #3).
- [github.com/openai/openai-agents-python/issues/945](https://github.com/openai/openai-agents-python/issues/945) — tool exceptions silently swallowed unless `failure_error_function` set.

### Tertiary (LOW confidence — flagged for plan-write verification)
- Anti-hallucination directive efficacy data — no A/B test data found; pattern matches OpenAI Cookbook examples but not benchmarked.
- `RunConfig.nest_handoff_history` exact field name in 0.15.0.x patch versions — verified at the docs level for 0.15 main; patch versions may rename. Open Question #4.

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — verified against pyproject.toml + STACK.md + PyPI
- Architecture / hook lifecycle: HIGH — verified against official Agents SDK 0.15 docs + Phase 4 source
- PersistRunHooks shape: HIGH — verified against ARCHITECTURE §3.6 + 0.15 lifecycle reference
- ConversationBus: HIGH — verified against ARCHITECTURE §3.7 + D-21
- Tool schema validation: HIGH — pytest pattern verified, banned constructs match OpenAI strict-mode docs
- Anti-hallucination wording: MEDIUM — D-03 user-locked, but efficacy is LOW-confidence
- `nest_handoff_history` exact API name: MEDIUM — verified via WebFetch; flagged for plan-write quick-check

**Research date:** 2026-05-04
**Valid until:** 2026-05-18 (14 days — fast-moving SDK; verify version pins before plan-write)
