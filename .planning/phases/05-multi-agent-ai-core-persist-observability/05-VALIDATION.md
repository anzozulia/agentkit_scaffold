---
phase: 5
slug: multi-agent-ai-core-persist-observability
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-05-04
---

# Phase 5 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.
> Source of truth: `05-RESEARCH.md` § "Validation Architecture".

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest 8.x + pytest-asyncio 1.3 (`asyncio_mode = "auto"`) |
| **Config file** | `services/backend/pyproject.toml` `[tool.pytest.ini_options]` block |
| **Quick run command** | `docker compose exec -T backend uv run pytest tests/test_<file>.py -x` |
| **Full suite command** | `docker compose exec -T backend uv run pytest -x` |
| **Estimated runtime** | ~12s quick, ~45s full (Phase 4 baseline 126 tests + ~25 new) |

---

## Sampling Rate

- **After every task commit:** Run `docker compose exec -T backend uv run pytest tests/test_<file_under_change>.py -x`
- **After every plan wave:** Run `docker compose exec -T backend uv run pytest -x`
- **Before `/gsd-verify-work`:** Full suite green + `make test-tool-schemas` green + `make lint-backend` green
- **Max feedback latency:** 15s (quick), 60s (full)

---

## Per-Task Verification Map

> Plan IDs are placeholders pending plan-write; the planner refines `Task ID` and `Plan` columns to match its task numbering. Requirement → test mapping is locked from RESEARCH.md.

| Task ID | Plan | Wave | Requirement | Threat Ref | Secure Behavior | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|------------|-----------------|-----------|-------------------|-------------|--------|
| 5-XX-NN | factory | 1 | AI-01 | — | 4 native `Agent` instances; no wrapper class names | unit | `pytest tests/test_agent_factory.py::test_build_triage_returns_agent_with_3_handoffs -x` | ❌ W0 | ⬜ pending |
| 5-XX-NN | factory | 1 | AI-02 | T-tool-smuggling | One-way Triage → {Order, Catalog, Returns}; no specialist→triage edge | unit | `pytest tests/test_agent_factory.py::test_one_way_topology -x` | ❌ W0 | ⬜ pending |
| 5-XX-NN | tools | 1 | AI-03 | T-least-priv | Subagent tool subset matches map; tools wrap `httpx` `CrmClient` | unit | `pytest tests/test_subagent_tools.py -x` | ❌ W0 | ⬜ pending |
| 5-XX-NN | tools | 1 | AI-04 | T-input-validation | All `function_tool` JSON schemas pass strict-mode (no `additionalProperties:true`, no `dict`, no bare arrays, no `Optional[Union[A,B,C]]`) | schema | `pytest tests/test_tool_schemas.py -x` (= `make test-tool-schemas`) | ❌ W0 | ⬜ pending |
| 5-XX-NN | factory | 1 | AI-05 | — | `AgentFactory` rebuilds graph from live `agent_configs` each call (no per-process cache) | unit | `pytest tests/test_agent_factory.py::test_factory_reads_db_each_call -x` | ❌ W0 | ⬜ pending |
| 5-XX-NN | server | 2 | AI-06 | — | `Runner.run_streamed` is called WITHOUT `session=` kwarg (D-05) | unit | `pytest tests/test_chatkit_server.py::test_runner_call_has_no_session -x` | ❌ W0 (extends 04 file) | ⬜ pending |
| 5-XX-NN | server | 2 | AI-07 | T-runaway-loop | `max_turns=20` + `handoff_input_filter=remove_all_tools` + `nest_handoff_history=True` on every Runner call | unit | `pytest tests/test_chatkit_server.py::test_runner_call_has_max_turns_and_filter -x` | ❌ W0 (extends 04 file) | ⬜ pending |
| 5-XX-NN | seed | 1 | AI-08 | T-prompt-injection | Anti-hallucination directive present at end of every seeded subagent's instructions | unit | `pytest tests/test_seed_agents.py::test_subagent_instructions_have_anti_halluc -x` | ❌ W0 | ⬜ pending |
| 5-XX-NN | catalog | 1 | AI-09 | — | `/v1/models` fetched at startup; fallback `["gpt-5.4","gpt-5.4-mini"]` bound on failure | integration | `pytest tests/test_models_catalog.py -x` (monkey-patch `AsyncOpenAI.models.list`) | ❌ W0 | ⬜ pending |
| 5-XX-NN | seed | 1 | AI-10 | — | Default seed: triage=`gpt-5.4`, subagents=`gpt-5.4-mini` | unit | `pytest tests/test_seed_agents.py::test_default_models -x` | ❌ W0 | ⬜ pending |
| 5-XX-NN | hooks | 2 | OBS-01 | T-write-path-discipline | `PersistRunHooks` is the only writer of `Turn` / `ToolCall` (grep guarantee) | unit + grep | `pytest tests/test_persist_run_hooks.py -x` AND `! grep -rn 'session.add(Turn' services/backend/app/ \| grep -v hooks.py` | ❌ W0 | ⬜ pending |
| 5-XX-NN | hooks | 2 | OBS-02 | — | Every AI turn writes a `Turn` row with conversation_id, agent name, model, started_at, completed_at, latency, prompt/completion/reasoning tokens, output text | integration | `pytest tests/test_persist_run_hooks.py::test_on_agent_end_writes_turn_with_tokens -x` | ❌ W0 | ⬜ pending |
| 5-XX-NN | hooks | 2 | OBS-03 | T-error-disclosure | Every tool call writes a `ToolCall` row (parent turn_id FK, name, args JSON, result JSON, started_at, completed_at, latency, error nullable) | integration | `pytest tests/test_persist_run_hooks.py::test_on_tool_end_writes_tool_call -x` | ❌ W0 | ⬜ pending |
| 5-XX-NN | server | 2 | OBS-04 | — | ChatKit JSONB write + RunHooks normalised write happen in same per-turn unit | integration | `pytest tests/test_chatkit_endpoint_smoke.py::test_one_message_writes_thread_items_and_turns -x` | ❌ W0 (extends 04 file) | ⬜ pending |
| 5-XX-NN | bus | 1 | OBS-05 | T-bus-overflow | `ConversationBus` has subscribe/unsubscribe/publish; honours `maxsize=256` drop-on-full | unit | `pytest tests/test_conversation_bus.py -x` | ❌ W0 | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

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

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| Real OpenAI streaming end-to-end with live API | AI-01 + OBS-04 | Cost + nondeterminism — automated suite must remain hermetic | Run `make seed-and-up`, open user-frontend, send "Where's my order #ORDER-001?", confirm Triage→Order Lookup handoff produces a real CRM-backed answer; query Postgres for the persisted `Turn` rows (one Triage, one Order Lookup) and the `ToolCall` row for `get_order` |
| Admin edit takes effect without restart | AI-05 | Requires admin frontend (Phase 7); soft-validate with raw SQL update for v1 | After Phase 5 ships: `UPDATE agent_configs SET model='gpt-5.4-mini' WHERE key='triage'`, send a chat message, confirm next `Turn.model = 'gpt-5.4-mini'` without bouncing the backend |
| Anti-hallucination directive efficacy | AI-08 | Requires deviation-test harness (Phase 8) | Out of Phase 5 scope — Phase 8 deviation runs adversarial prompts and measures refusal/hallucination rate |

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references (10 NEW + 2 EXTEND files)
- [ ] No watch-mode flags
- [ ] Feedback latency < 60s
- [ ] `nyquist_compliant: true` set in frontmatter (planner flips this after wiring all task IDs)

**Approval:** pending
