---
phase: 05-multi-agent-ai-core-persist-observability
verified: 2026-05-04T13:30:00Z
status: human_needed
score: 13/15 must-haves verified (15 requirements + 6 SCs; 2 partial implementations require human accept/override)
overrides_applied: 0
human_verification:
  - test: "Real OpenAI streaming end-to-end (Triage -> Order Lookup handoff)"
    expected: "User-facing chat: send 'Where is order #ORDER-001?'; observe a TriageAgent Turn followed by an OrderLookupAgent Turn (two rows in the turns table sharing the same conversation_id, ordered by started_at), and a ToolCall row for get_order. Final assistant reply matches the seeded CRM data."
    why_human: "Requires a real OPENAI_API_KEY (currently dev placeholder produces 401), end-to-end network, and visual confirmation. Not hermetic; explicitly out of scope for the automated suite per VALIDATION.md Manual-Only Verifications."
  - test: "Admin edit takes effect on next message without restart"
    expected: "After `make seed-agents`, run: `psql -c \"UPDATE agent_configs SET model='gpt-5.4-mini' WHERE key='triage'\"`. Send a chat message via the user-FE. Inspect the next inserted Turn row: `SELECT model FROM turns ORDER BY started_at DESC LIMIT 1`. Expected: 'gpt-5.4-mini' without restarting the backend container."
    why_human: "Phase 7 admin UI for editing model/instructions is not yet built; soft-validation requires a manual SQL UPDATE + a real chat message + introspection of the persisted Turn.model column. Automated `test_factory_reads_db_each_call` proves the factory reads live agent_configs each call, but cannot drive the live request path without a real LLM."
  - test: "OBS-03 args (JSON) carries real tool arguments (Workaround B accept)"
    expected: "Plan 05-05 chose Workaround B: `arguments_json` is unconditionally `{}`. Admin REST will display empty arg JSON. CONFIRM this is acceptable for Phase 5 sign-off OR add an override (the LLM calls a tool with args; admin should see the args). If unacceptable, OBS-03 is partial and a follow-up plan is needed."
    why_human: "Documented user-locked deviation per RESEARCH §'Workaround B' but the phase requirement OBS-03 explicitly enumerates 'args (JSON)'. Requires user accept-or-override decision; no later phase covers this gap."
  - test: "Code-review BLOCKER overlap with OBS-03 robustness (BL-01, BL-03)"
    expected: "BL-01: `_failure()` in crm_tools/{order,catalog,returns}.py builds error JSON via raw f-string; quotes/braces/newlines in exception messages produce invalid JSON, silently miscategorising tool failures (status='success' instead of 'error'). BL-03: `close_open_turn_with_error` does NOT drain in-flight ToolCall rows on the D-10 crash path, contradicting CONTEXT.md D-10 invariant 'ToolCall rows still committed'. CONFIRM these are accepted advisory findings to fix in Phase 6/8 OR block Phase 5 closure pending fixes."
    why_human: "REVIEW.md classifies these as advisory, but they directly weaken OBS-01 (emits Prometheus metrics) and OBS-03 (error if any). Test suite is green because no test exercises these edge paths. Requires user decision: accept-as-known-issue or close before Phase 6 starts."
overrides:
  - must_have: "AI-06 — Per-conversation memory is handled via Agents SDK Session (no cross-conversation memory)"
    reason: "User-locked D-05 chose ChatKit-history-only memory (no separate Agents SDK Session) to preserve Pitfall #1 single-source-of-truth invariant. Per-conversation memory IS achieved via simple_to_agent_input feeding chatkit_items into Runner.run_streamed; no cross-conversation memory. The intent of AI-06 (per-conversation memory; no cross-conversation) is satisfied; only the literal mechanism (Agents SDK Session vs ChatKit history) deviates."
    accepted_by: "anzozulia (D-05 user-selected; documented in 05-CONTEXT.md)"
    accepted_at: "2026-05-04"
---

# Phase 5: Multi-Agent AI Core + Persist Observability Verification Report

**Phase Goal:** A triage agent and three specialised subagents (Order Lookup, Catalog/Product Q&A, Returns/Cancel) run via the OpenAI Agents SDK natively, with handoffs, per-conversation Session memory, and a `max_turns` cap. A single `PersistRunHooks` class is the only seam writing observability data — it persists normalised `Turn` and `ToolCall` rows, emits Prometheus metrics, and publishes events to an in-process `ConversationBus` — and the agent graph is rebuilt per request from live `agent_configs` rows so admin edits take effect immediately.

**Verified:** 2026-05-04T13:30:00Z
**Status:** human_needed
**Re-verification:** No — initial verification

## Goal Achievement

### Observable Truths

Roadmap Success Criteria (SC1-SC6) and 15 phase requirements (AI-01..AI-10, OBS-01..OBS-05) make up the must-have set.

| #   | Truth (Source) | Status | Evidence |
| --- | -------------- | ------ | -------- |
| 1 | **AI-01** Triage + 3 subagents using OpenAI Agents SDK natively (no wrappers) | VERIFIED | `app/agents/triage.py` (`build_triage_agent`), `app/agents/subagents/{order_lookup,catalog,returns}.py` — direct `Agent[AgentContext[AgentKitContext]]` construction; `tests/test_agent_factory.py::test_build_triage_returns_agent_with_3_handoffs` GREEN; `tests/test_chatkit_server.py::test_no_myagent_or_baseagent_class` GREEN. |
| 2 | **AI-02** One-way handoffs Triage -> {Order, Catalog, Returns}; no cycles | VERIFIED | `triage.py:28` — `handoffs=[order, catalog, returns]`; subagent factories carry NO `handoffs` arg. `test_one_way_topology` GREEN. |
| 3 | **AI-03** Per-subagent CRM tools via httpx.AsyncClient; least-privilege | VERIFIED | `app/crm_tools/{order,catalog,returns}.py` — 9 `function_tool`s wrapping `CrmClient` (`app/crm/client.py` uses `httpx.AsyncClient`). Order Lookup READ-ONLY (no mutating tools); only Returns has `cancel_order` + `create_return`. `test_subagent_tools.py` (3 tests) GREEN. Returns policy text in `app/agents/seed.py::_returns_instructions()` (D-02 30-day window). |
| 4 | **AI-04** Pydantic input models with `extra='forbid'`; `make test-tool-schemas` rejects banned constructs | VERIFIED | All 9 tool input models declare `model_config = ConfigDict(extra="forbid")`. `Makefile:113` exposes `test-tool-schemas` target. `test_tool_schemas.py` (36 parametrised cases) GREEN — no `additionalProperties:true`, no anonymous dict, no bare arrays, no 3+ branch anyOf. |
| 5 | **AI-05** AgentFactory rebuilds graph per request from live agent_configs | VERIFIED | `app/agents/factory.py::AgentFactory.build_triage` — single `AgentRepo.get_all_by_key()` SELECT per call, no cache. `respond()` instantiates `await AgentFactory(context.db_session).build_triage()` inline (server.py:192). `test_factory_reads_db_each_call` GREEN — proves model edit becomes visible on next call. |
| 6 | **AI-06** Per-conversation memory (no cross-conversation) | VERIFIED (override) | User-locked D-05: ChatKit-history-only via `simple_to_agent_input` (server.py:177). NO Agents SDK Session. `test_runner_call_has_no_session` regex-checks the call site. Override recorded in frontmatter: literal mechanism deviates from REQUIREMENTS wording but per-conversation-memory intent is satisfied. |
| 7 | **AI-07** max_turns cap + handoff input filter | VERIFIED | `app/agents/constants.py::MAX_TURNS_PER_RUN = 20` (D-06); `server.py:201-205` — `Runner.run_streamed(..., max_turns=MAX_TURNS_PER_RUN, run_config=RunConfig(handoff_input_filter=handoff_filters.remove_all_tools, nest_handoff_history=True))`. `test_runner_call_has_max_turns_and_filter` + `test_runner_call_uses_nest_handoff_history` GREEN. D-08 polite cap message + `Turn.error="MaxTurnsExceeded"` on overflow. |
| 8 | **AI-08** Anti-hallucination directive in every agent's instructions | VERIFIED | `app/agents/constants.py` — `ANTI_HALLUC_SUBAGENT` + `ANTI_HALLUC_TRIAGE`; `app/agents/seed.py::_*_instructions()` appends them verbatim. `test_subagent_instructions_have_anti_halluc` GREEN. |
| 9 | **AI-09** Models loaded dynamically from `/v1/models` at startup with caching | VERIFIED | `app/main.py:122-138` — `AsyncOpenAI.models.list()` filtered to `gpt-5*`; bound to `app.state.available_models`; D-04 fallback list `["gpt-5.4","gpt-5.4-mini"]` on failure. `test_lifespan_filters_to_gpt_5_family` + `test_lifespan_falls_back_when_models_list_raises` GREEN. |
| 10 | **AI-10** Default seed: triage=`gpt-5.4` flagship; subagents=`gpt-5.4-mini` | VERIFIED | `app/agents/constants.py::DEFAULT_TRIAGE_MODEL = "gpt-5.4"`; `DEFAULT_SUBAGENT_MODEL = "gpt-5.4-mini"`. `test_default_models` GREEN. |
| 11 | **OBS-01** Single PersistRunHooks seam writes Turn + ToolCall rows + emits Prometheus metrics + publishes bus events | VERIFIED | `app/agents/hooks.py::PersistRunHooks(RunHooks[AgentContext[AgentKitContext]])` — sole `session.add(Turn(...))` + `session.add(ToolCall(...))` site (grep gate `test_persist_run_hooks_is_only_turn_writer` enforces); fires `ai_turn_duration_seconds.observe`, `ai_tool_call_duration_seconds.observe`, `turns_total.inc`, `tool_calls_total.inc`; publishes `TurnStarted/TurnCompleted/ToolCallStarted/ToolCallCompleted/Handoff` events to `self._ctx.bus`. |
| 12 | **OBS-02** Turn rows include conversation_id, agent_name, model, started_at, completed_at, latency, prompt/completion/reasoning tokens, output text | VERIFIED | `app/persistence/models/turn.py` — every column present; `hooks.py::on_agent_start` + `on_llm_end` (token accumulation per RESEARCH strategy B) + `on_agent_end` (UPDATE with content/duration_ms/totals). `test_on_agent_end_writes_turn_with_tokens` GREEN. |
| 13 | **OBS-03** ToolCall rows include parent turn_id, tool_name, args (JSON), result (JSON), started_at, completed_at, latency, error | PARTIAL | Schema column `arguments_json` exists and is set on every row, BUT `_OpenTool.arguments_json = {}` unconditionally (Workaround B in `hooks.py:330`). `result_json`, `error`, timings, FK all flow correctly. `test_on_tool_end_writes_tool_call` asserts `result_json` content but not args. **REVIEW BL-01** (invalid-JSON `_failure` formatter) silently miscategorises tool errors as success when exception messages contain quotes/braces/newlines. **REVIEW BL-03** drops in-flight ToolCall rows on the D-10 crash path despite CONTEXT.md D-10 invariant. → human_needed entry filed. |
| 14 | **OBS-04** ChatKit JSONB write + RunHooks normalised write happen in same per-turn unit | VERIFIED | `test_one_message_writes_thread_items_and_turns` (driven by `real_runner_with_fake_llm` fixture) asserts +1 chatkit_threads, +2 chatkit_items, +1 turns, +0 tool_calls in a single POST /api/chatkit. Both writes share `context.db_session` (request-scoped AsyncSession). |
| 15 | **OBS-05** In-process ConversationBus with swappable interface exposes turn/tool-call events | VERIFIED | `app/pubsub/bus.py::ConversationBus` — asyncio.Queue per subscriber, maxsize=256, drop-on-full, lifespan-bound singleton (`app/main.py:106` `app.state.bus = ConversationBus()`). 4 unit tests GREEN. Pydantic discriminated union in `app/pubsub/events.py`. |
| 16 | **SC1** Chat -> triage -> Order Lookup handoff -> CRM HTTP call -> real answer; no specialist→triage v1 | VERIFIED (structural) + needs_human (live LLM) | All structural pieces exist: triage handoffs to order/catalog/returns; subagent tools call `CrmClient.get_order(...)` over `httpx.AsyncClient`; one-way topology enforced by `test_one_way_topology`. End-to-end live LLM streaming verification routed to human (see Manual-Only entries). |
| 17 | **SC2** Every AI turn writes Turn row; every tool invocation writes ToolCall row; PersistRunHooks is the only path | VERIFIED (with OBS-03 partial caveat) | Same as OBS-01..OBS-04 (above). The `arguments_json={}` Workaround B is the only deviation — see truth #13. |
| 18 | **SC3** Editing agent_config row -> next message uses new config without restart | VERIFIED | `test_factory_reads_db_each_call` proves the structural contract; live verification deferred to human (no admin UI yet — Phase 7 owns AGNT-* — and current dev OPENAI_API_KEY is a placeholder). |
| 19 | **SC4** `/v1/models` dynamic load + cache; saving unknown model rejected server-side with clear error | PARTIAL | Dynamic load + cache present and tested (AI-09 truth #9). Server-side rejection on unknown model save is **explicitly Phase 6 scope** (REST-04: "PATCH /api/admin/agents/{id} … validates against allowed models"). Phase 5 only loads + caches; Phase 6 enforces validation. |
| 20 | **SC5** `make test-tool-schemas` passes; concrete typed fields + `extra='forbid'`; no banned constructs | VERIFIED | `Makefile:113` target; `test_tool_schemas.py` 36 cases GREEN. Same as truth #4. |
| 21 | **SC6** Subagent instructions include anti-hallucination guardrail; max_turns capped (e.g. 8); handoff_input_filter trims context | VERIFIED | Anti-halluc directive in every seeded subagent (truth #8); max_turns=20 (user-selected D-06; declined the recommended 8); `handoff_filters.remove_all_tools` + `nest_handoff_history=True` (truth #7). |

**Score:** 13 fully verified / 15 requirements; SC1-SC6 all structurally verified (3 require manual confirmation per phase plan); 2 partial implementations (OBS-03 args + SC4 server-side rejection) require human accept/override.

### Deferred Items

| # | Item | Addressed In | Evidence |
|---|------|-------------|----------|
| 1 | SC4 server-side rejection of unknown model on save | Phase 6 (REST-04) | ROADMAP Phase 6: `PATCH /api/admin/agents/{id}` "accepts model + prompt edits, validates the model against the dynamically-loaded list". Phase 5 explicitly defers the validation to Phase 6 per CONTEXT.md D-14 ("Phase 6 (REST-04) validates `agent_config.model` against `app.state.available_models`"). |
| 2 | Admin UI for editing agent_config (live SC3 verification through UI) | Phase 7 (AGNT-01..AGNT-05) | Phase 7 SC4: "Admin edit form accepts model … saving via PATCH validates the model and returns to the list, and the edit takes effect on the next user message without restart". |

### Required Artifacts

| Artifact | Expected | Status | Details |
| -------- | -------- | ------ | ------- |
| `services/backend/app/agents/factory.py` | AgentFactory.build_triage per-request | VERIFIED | Reads `agent_configs` via `AgentRepo`; constructs 4 agents per call; no cache. |
| `services/backend/app/agents/triage.py` | Triage agent factory with handoffs=[order, catalog, returns] | VERIFIED | Generic-typed `Agent[AgentContext[AgentKitContext]]`; no tools. |
| `services/backend/app/agents/subagents/order_lookup.py` | OrderLookupAgent — read-only orders/tracking tools | VERIFIED | 3 tools; NO mutating tools (Pitfall #10). |
| `services/backend/app/agents/subagents/catalog.py` | CatalogAgent — product/availability tools | VERIFIED | 3 tools; read-only. |
| `services/backend/app/agents/subagents/returns.py` | ReturnsAgent — only mutating-tool agent | VERIFIED | `cancel_order` + `create_return` + `get_return_status`; policy in instructions. |
| `services/backend/app/agents/hooks.py` | PersistRunHooks — single observability seam | VERIFIED (with WARN: BL findings) | Subclass of `RunHooks[AgentContext[AgentKitContext]]`; sole writer per grep gate. BL-03/BL-04 flag correctness gaps not visible to test suite. |
| `services/backend/app/agents/constants.py` | MAX_TURNS_PER_RUN, ANTI_HALLUC_*, DEFAULT_*_MODEL | VERIFIED | All 5 constants exported; user-locked values. |
| `services/backend/app/agents/repo.py` | Single-SELECT AgentRepo.get_all_by_key() | VERIFIED | Defensive `RuntimeError` on missing keys; org_id filtered. |
| `services/backend/app/agents/seed.py` | upsert_agents — idempotent 4-row seed | VERIFIED | Idempotent UPSERT keyed by `key`; instructions embed D-02 policy + D-03 anti-halluc. |
| `services/backend/app/crm_tools/{order,catalog,returns}.py` | 9 function_tool defs with extra='forbid' input models | VERIFIED (with WARN: BL-01) | All 9 tools registered; schema-strict gate green. `_failure()` formatter has invalid-JSON bug for exception messages with quotes/braces (REVIEW BL-01). |
| `services/backend/app/crm/client.py` | CrmClient over httpx.AsyncClient with error-as-result | VERIFIED | Singleton in lifespan; HTTPStatusError → `{"error", "message"}`; no auto-retry per D-15. |
| `services/backend/app/crm/schemas.py` | Hand-written Pydantic response models | VERIFIED | OrderResponse/ProductResponse/ProductsPage/ReturnResponse/TrackingResponse. |
| `services/backend/app/pubsub/bus.py` | ConversationBus with subscribe/unsubscribe/publish | VERIFIED | maxsize=256; drop-on-full; lifespan-bound. |
| `services/backend/app/pubsub/events.py` | Pydantic discriminated union (5 events) | VERIFIED | `extra='forbid'` + `frozen=True`; D-12 contract honoured. |
| `services/backend/app/chatkit/server.py` | Two-line Phase 5 swap inside respond() | VERIFIED | `triage_agent = await AgentFactory(context.db_session).build_triage()` + `hooks=hooks` + `max_turns=MAX_TURNS_PER_RUN`. `test_phase_5_swap_point_is_two_lines` GREEN. |
| `services/backend/app/chatkit/context.py` | AgentKitContext extended with bus + crm | VERIFIED | 5-field dataclass; D-19 honoured. |
| `services/backend/app/api/chatkit.py` | All 3 ctor sites wired with bus + crm | VERIFIED | `chatkit_endpoint`, `upload_attachment`, `download_attachment` all populate `bus=request.app.state.bus, crm=request.app.state.crm_client`. |
| `services/backend/app/main.py` | Lifespan adds bus + crm_client + /v1/models fetch | VERIFIED (with WARN: BL-02) | All three lifespan additions present. BL-02 flags an UnboundLocalError edge case if startup is cancelled mid-`/v1/models` fetch (cleanup path crashes). |
| `Makefile` `test-tool-schemas` + `seed-agents` | Make targets exist with proper bodies | VERIFIED | `Makefile:113` test-tool-schemas; `Makefile:198` seed-agents (idempotent upsert via `python -m app.seed.run agents`). |
| `services/backend/alembic/versions/3f40089ebf64_phase5_turn_error_column.py` | Turn.error migration (Plan 05-01) | VERIFIED | Column added; pre-existing schema migrations chain correctly. |

### Key Link Verification

| From | To | Via | Status | Details |
| ---- | -- | --- | ------ | ------- |
| `chatkit/server.py::respond()` | `agents/factory.py::AgentFactory.build_triage()` | per-request triage construction | WIRED | `triage_agent = await AgentFactory(context.db_session).build_triage()` (server.py:192). |
| `chatkit/server.py::respond()` | `agents/hooks.py::PersistRunHooks` | `hooks=PersistRunHooks(context)` kwarg | WIRED | Constructed inline (server.py:193) and passed to `Runner.run_streamed(..., hooks=hooks)`. |
| `agents/hooks.py` | `persistence/models/turn.py` | `session.add(Turn(...))` | WIRED | Sole call site (`hooks.py:182`). Grep gate enforces uniqueness. |
| `agents/hooks.py` | `persistence/models/tool_call.py` | `session.add(ToolCall(...))` | WIRED | Sole call site (`hooks.py:377`). |
| `agents/hooks.py` | `pubsub/bus.py::ConversationBus.publish` | `await self._ctx.bus.publish(<event>)` | WIRED | Fires from on_agent_start/end, on_handoff, on_tool_start/end, close_open_turn_with_error. |
| `agents/hooks.py` | `obs/metrics.py` | `ai_turn_duration_seconds.observe`, `turns_total.inc`, `ai_tool_call_duration_seconds.observe`, `tool_calls_total.inc` | WIRED | All 4 collectors observed in lifecycle hooks. |
| `crm_tools/*.py` | `crm/client.py::CrmClient` | `ctx.context.request_context.crm.<method>(...)` | WIRED | Every function_tool delegates to `CrmClient`; no SQLAlchemy import from CRM (Pitfall #14 seam respected). |
| `main.py::lifespan` | `app.state.bus` | `app.state.bus = ConversationBus()` | WIRED | Singleton bound at startup. |
| `main.py::lifespan` | `app.state.crm_client` | `app.state.crm_client = CrmClient(crm_http)` | WIRED | Singleton bound; closed in finally. |
| `main.py::lifespan` | `app.state.available_models` | OpenAI `/v1/models` fetch + filter + fallback | WIRED | `gpt-5*` filter; `["gpt-5.4","gpt-5.4-mini"]` fallback on exception. |
| `api/chatkit.py::chatkit_endpoint` | `AgentKitContext(bus=..., crm=...)` | constructor injection | WIRED | All 3 ctor sites in `api/chatkit.py` wired. |
| `chatkit/server.py::respond()` | `_build_cap_message()` + `store.add_thread_item` | D-08 max_turns_exceeded path | WIRED | `except MaxTurnsExceeded` → close turn with error tag → append cap message. |
| `chatkit/server.py::respond()` | `hooks.close_open_turn_with_error` | D-10 crash cleanup | PARTIAL (BL-03) | Closes Turn row; **does NOT drain in-flight ToolCall rows**. CONTEXT.md D-10 invariant says "ToolCall rows still committed" — REVIEW BL-03 marks this as a contradiction. |

### Data-Flow Trace (Level 4)

| Artifact | Data Variable | Source | Produces Real Data | Status |
| -------- | ------------- | ------ | ------------------ | ------ |
| `Turn.content` (admin REST surface) | `output: Any` from `on_agent_end` | Agents SDK final agent output | YES (str) for v1 text agents | FLOWING (with WARN WR-04: opaque stringification of non-str outputs in future) |
| `Turn.input/output/total/reasoning_tokens` | `response.usage` from `on_llm_end` | per-LLM-call (RESEARCH strategy B) | YES | FLOWING |
| `ToolCall.result_json` | `result: str` from SDK `on_tool_end` | parsed via `json.loads` with `{"raw": result}` fallback | YES | FLOWING |
| `ToolCall.arguments_json` | `_OpenTool.arguments_json` | Hardcoded `{}` (Workaround B) | NO — empty dict on every row | HOLLOW_PROP (admin REST will see empty arg JSON; documented user-locked Workaround B; routed to human) |
| `ToolCall.error` | derived from `result_json["error"]` | D-15 error convention | YES (when valid JSON) / NO (BL-01: malformed JSON silently miscategorises as success) | STATIC (BL-01 edge case) |
| `app.state.available_models` | OpenAI `/v1/models` filtered to `gpt-5*` | network call with fallback | YES (with documented offline-first fallback) | FLOWING |
| `agent_configs` rows | `make seed-agents` idempotent upsert | seeded from `app/agents/constants.py` D-04 defaults + D-01..D-03 prompt text | YES | FLOWING |
| `ConversationBus` events | `PersistRunHooks` lifecycle methods | `TurnStarted/Completed`, `ToolCallStarted/Completed`, `Handoff` | YES | FLOWING (consumer is Phase 6 admin WS — not yet built; upstream OBS-05 contract honoured) |

### Behavioral Spot-Checks

| Behavior | Command | Result | Status |
| -------- | ------- | ------ | ------ |
| Full backend test suite | `docker compose exec -T backend uv run pytest -q` | 192 passed, 1 skipped, 0 failed | PASS |
| Tool-schema strict gate (AI-04 / SC5) | `docker compose exec -T backend uv run pytest tests/test_tool_schemas.py -q` | 36 passed | PASS |
| Phase 5 swap-point invariant | `docker compose exec -T backend uv run pytest tests/test_chatkit_server.py::test_phase_5_swap_point_is_two_lines -v` | 1 passed | PASS |
| OBS-04 single-message row counts | `docker compose exec -T backend uv run pytest tests/test_chatkit_endpoint_smoke.py::test_one_message_writes_thread_items_and_turns -q` | included in full suite GREEN | PASS |
| AgentFactory live-DB-rebuild | `docker compose exec -T backend uv run pytest tests/test_agent_factory.py::test_factory_reads_db_each_call -q` | included in full suite GREEN | PASS |
| OBS-01 grep gate (no other Turn/ToolCall writers) | `docker compose exec -T backend uv run pytest tests/test_persist_run_hooks.py::test_persist_run_hooks_is_only_turn_writer -q` | included in full suite GREEN | PASS |

### Requirements Coverage

| Requirement | Source Plan | Description | Status | Evidence |
| ----------- | ---------- | ----------- | ------ | -------- |
| AI-01 | 05-04 | Triage + 3 subagents native Agents SDK | SATISFIED | `tests/test_agent_factory.py::test_build_triage_returns_agent_with_3_handoffs` |
| AI-02 | 05-04 | One-way handoffs | SATISFIED | `tests/test_agent_factory.py::test_one_way_topology` |
| AI-03 | 05-04 | Per-subagent CRM tools via httpx; least-privilege | SATISFIED | `tests/test_subagent_tools.py` (3 tests) + `tests/test_crm_client.py` |
| AI-04 | 05-07 | Concrete Pydantic + extra='forbid'; `make test-tool-schemas` | SATISFIED | 36 schema cases GREEN |
| AI-05 | 05-04 | AgentFactory rebuilds per request | SATISFIED | `test_factory_reads_db_each_call` |
| AI-06 | 05-08 | Per-conversation memory (no cross-conv) | SATISFIED (override) | `test_runner_call_has_no_session`; D-05 ChatKit-history-only override accepted |
| AI-07 | 05-08 | max_turns + handoff input filter | SATISFIED | `test_runner_call_has_max_turns_and_filter` + `test_runner_call_uses_nest_handoff_history` |
| AI-08 | 05-04 | Anti-hallucination directive | SATISFIED | `test_subagent_instructions_have_anti_halluc` |
| AI-09 | 05-06 | `/v1/models` startup fetch with caching | SATISFIED | `tests/test_models_catalog.py` (2 tests) |
| AI-10 | 05-04 | GPT-5 family seed (triage flagship; subagents mini) | SATISFIED | `test_default_models` |
| OBS-01 | 05-05 | Single PersistRunHooks seam | SATISFIED | grep gate `test_persist_run_hooks_is_only_turn_writer` + 47-file scan |
| OBS-02 | 05-05 | Turn rows with full token + timing schema | SATISFIED | `test_on_agent_end_writes_turn_with_tokens` |
| OBS-03 | 05-05 | ToolCall rows with args + result + timings + error | PARTIAL (NEEDS HUMAN) | `test_on_tool_end_writes_tool_call` GREEN for result_json; `arguments_json={}` Workaround B (column populated but always empty) — REVIEW BL-01 + BL-03 also weaken the error path |
| OBS-04 | 05-08 | ChatKit + RunHooks share per-turn unit | SATISFIED | `test_one_message_writes_thread_items_and_turns` |
| OBS-05 | 05-02 | In-process ConversationBus, swappable | SATISFIED | `tests/test_conversation_bus.py` (4 tests) |

**Coverage:** 14/15 SATISFIED (15/15 if AI-06 override is accepted); 1 PARTIAL (OBS-03 args/error edge case) requires human accept.

**Orphaned requirements:** None — all 15 phase requirements are claimed by at least one Phase 5 plan, and ROADMAP.md Phase 5 lists exactly these 15.

### Anti-Patterns Found

| File | Line | Pattern | Severity | Impact |
| ---- | ---- | ------- | -------- | ------ |
| `app/crm_tools/{order,catalog,returns}.py` | 38, 48, 38 | `_failure()` raw f-string interpolation of `exc!s` produces invalid JSON when message contains quotes/braces/newlines (REVIEW BL-01) | Warning | Silently miscategorises tool errors as success in `tool_calls.error`, Prometheus, and bus events |
| `app/agents/hooks.py` | 409-451 | `close_open_turn_with_error` does not drain `_open_tools` (REVIEW BL-03) | Warning | Contradicts CONTEXT.md D-10 invariant "ToolCall rows still committed" on the crash path |
| `app/agents/hooks.py` | 330 | `arguments_json = {}` Workaround B (Plan 05-05 explicit choice) | Warning | OBS-03 partial: column populated but always empty; admin REST will see no tool args |
| `app/agents/hooks.py` | 300, 449 | `turn_id_var.reset(token)` may raise `ValueError` from a different context (REVIEW BL-04) | Info | Edge-case in cancellation/handoff sequencing under SDK 0.15.x; not exercised by tests |
| `app/main.py` | 122-152 | `db_pool_task = asyncio.create_task(...)` after `/v1/models` fetch — if startup cancelled mid-fetch, finally raises UnboundLocalError (REVIEW BL-02) | Info | Startup-cancellation edge case; not exercised by tests |
| `app/crm_tools/{order,catalog,returns}.py` | 48, 38, 38 | `_failure(ctx, exc: BaseException)` swallows `CancelledError` (REVIEW BL-05) | Info | Cancellation contract violation; potential infinite tool-error loop until max_turns |
| `app/agents/seed.py` | 108, 116 | `print()` instead of structlog (REVIEW WR-06) | Info | Inconsistent logging in seed paths |
| `app/agents/seed.py` | 100 | seed `select` filters by `key` only, not by `(key, org_id)` (REVIEW WR-08) | Info | ADR 0001 fork-safety violation; harmless in single-tenant default |
| `app/chatkit/server.py` | 216-219 | `await hooks.close_open_turn_with_error(exc)` inside `except BaseException:` blocks original exception's re-raise on cancel (REVIEW WR-09) | Warning | Original exception traceback may be replaced by secondary DB-write exception |

These were previously documented in `05-REVIEW.md` as advisory. They do not flip any green test red, but BL-01, BL-03, and the `arguments_json` Workaround B materially affect OBS-03's "args (JSON) … error (if any)" sub-fields. Routed to human for accept-or-block decision.

### Human Verification Required

#### 1. Real OpenAI streaming end-to-end (SC1)

**Test:** Set a real `OPENAI_API_KEY` in `.env`, run `make seed && make demo`, open the user-frontend (Phase 7 not yet built — for now use `curl -X POST http://localhost:8000/api/chatkit/session` then a streamed chatkit POST). Send "Where is order #ORDER-001?".

**Expected:** Two `Turn` rows in `turns` table with same `conversation_id` ordered by `started_at` (TriageAgent then OrderLookupAgent); one `ToolCall` row with `tool_name='get_order_status'`; final assistant message in `chatkit_items` matches the seeded order's CRM data.

**Why human:** Live API key + network + visual confirmation; not hermetic; explicitly out of automated scope per VALIDATION.md Manual-Only Verifications.

#### 2. Admin edit takes effect on next message without restart (SC3)

**Test:**
```bash
make seed-agents
docker compose exec -T postgres psql -U postgres -d agentkit -c \
  "UPDATE agent_configs SET model='gpt-5.4-mini' WHERE key='triage'"
# Send a chat message via the user-FE or curl
docker compose exec -T postgres psql -U postgres -d agentkit -c \
  "SELECT model FROM turns WHERE agent_name='TriageAgent' ORDER BY started_at DESC LIMIT 1"
```

**Expected:** The query returns `gpt-5.4-mini` for the next turn after the UPDATE — no backend restart.

**Why human:** Phase 7 admin UI not yet built; soft-validation requires manual SQL + a real chat message + introspection of the persisted column. The structural test (`test_factory_reads_db_each_call`) proves the factory queries each call; the live path needs a real LLM round-trip.

#### 3. OBS-03 args (JSON) — Workaround B accept-or-override decision

**Test:** Inspect `tool_calls.arguments_json` in admin REST or via SQL after a tool call fires. Today every row will show `{}`.

**Expected:** Decide whether the documented user-locked Workaround B (Plan 05-05) is acceptable for Phase 5 sign-off. If yes, add an override entry to this VERIFICATION.md frontmatter. If no, schedule a follow-up plan to wrap each `function_tool` body to capture arguments (RESEARCH option A — adds 4 lines per tool, ~36 lines total).

**Why human:** OBS-03 explicitly enumerates "args (JSON)" but the chosen workaround is documented and locked. Acceptance is a product/risk decision, not a code defect.

#### 4. REVIEW BL-01 + BL-03 advisory findings — accept or block

**Test:** Read `05-REVIEW.md` BL-01 (malformed JSON in `_failure`) and BL-03 (D-10 path drops ToolCall rows). Decide whether to accept as known issues to fix in Phase 6/8 or block Phase 5 closure pending fixes.

**Expected:** A documented decision. If accepting, add an override entry citing the rationale. If blocking, file a follow-up plan to (1) `import json; json.dumps(...)` in all three `_failure` formatters with `[:500]` cap; (2) drain `_open_tools` in `close_open_turn_with_error` and write ToolCall rows with `error="interrupted"`.

**Why human:** REVIEW classifies these as advisory but they materially weaken OBS-03 (error if any) and OBS-01 (Prometheus error counter). The test suite is silent on these paths; a green run does not imply they are correct.

### Gaps Summary

Phase 5 is **structurally complete and tested**: 192 backend tests pass; the multi-agent triage runs end-to-end on a fake LLM; the single-observability-seam invariant (OBS-01) is enforced by a grep gate; the swap-point invariant (`test_phase_5_swap_point_is_two_lines`) holds; AgentFactory rebuilds per request; `/v1/models` cache works with offline fallback; bus + tools + Prometheus metrics all wire correctly.

Two material partial implementations require human decision:

1. **OBS-03 args (JSON)** is populated only as `{}` via the documented user-locked Workaround B. The schema column exists, the row is created on every tool call, but the args data never flows. Admin REST will display empty arg JSON.
2. **OBS-03 error robustness** weakened by REVIEW BL-01 (invalid-JSON formatter silently miscategorises errors as success when exception messages contain quotes/braces/newlines) and BL-03 (D-10 crash path skips in-flight ToolCall rows, contradicting CONTEXT.md D-10 invariant).

Three SC items require live-LLM human confirmation that cannot be automated without violating the hermetic-test posture: SC1 (real triage→handoff→CRM run), SC3 (admin edit takes effect without restart), and the deviation-style end-to-end smoke. SC4's server-side rejection on unknown model save is **explicitly Phase 6 scope** and is correctly deferred.

AI-06's literal wording ("Agents SDK Session") deviates from the user-locked D-05 implementation (ChatKit-history-only memory). The intent is satisfied; an override is recorded in this report's frontmatter.

No requirement is wholly missing; no artifact is a stub; no key link is broken. Phase 5 has shipped a coherent multi-agent + observability core. Status is `human_needed` because (a) two SCs require live-LLM verification, (b) OBS-03 has a documented partial implementation that needs explicit accept/override, and (c) BL findings overlap with OBS-01/OBS-03 robustness.

---

_Verified: 2026-05-04T13:30:00Z_
_Verifier: Claude (gsd-verifier)_
