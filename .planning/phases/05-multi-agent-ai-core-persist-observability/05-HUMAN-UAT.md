---
status: partial
phase: 05-multi-agent-ai-core-persist-observability
source: [05-VERIFICATION.md]
started: 2026-05-04T13:30:00Z
updated: 2026-05-04T13:30:00Z
---

## Current Test

[awaiting human testing]

## Tests

### 1. Real OpenAI streaming end-to-end (Triage → Order Lookup handoff)
expected: Set a real OPENAI_API_KEY in `.env`, restart the backend container (`docker compose restart backend`), then send "Where is order #ORDER-001?" through the user-facing chat. Observe a TriageAgent Turn followed by an OrderLookupAgent Turn (two rows in the `turns` table sharing the same `conversation_id`, ordered by `started_at`) and a `ToolCall` row for `get_order`. Final assistant reply matches the seeded CRM data.
result: [pending]

### 2. Admin edit takes effect on next message without restart
expected: After `make seed-agents`, run `psql -c "UPDATE agent_configs SET model='gpt-5.4-mini' WHERE key='triage'"`. Send a chat message via the user-FE. Inspect the next inserted Turn row: `SELECT model FROM turns ORDER BY started_at DESC LIMIT 1`. Expected: `'gpt-5.4-mini'` without restarting the backend container. Phase 7 will replace this manual SQL UPDATE with an admin UI form.
result: [pending]

### 3. OBS-03 args (JSON) carries empty payload — Workaround B accept
expected: Plan 05-05 chose Workaround B per RESEARCH §"Workaround B": `arguments_json` is unconditionally `{}` on every `tool_calls` row, because the Agents SDK 0.15.x `on_tool_start` hook does not surface the resolved arguments dict (only the raw input string is available, post-validation). Admin REST will display empty arg JSON. CONFIRM this is acceptable for Phase 5 sign-off OR record an override (you may want admins to see the args the LLM passed). If unacceptable, OBS-03 is partial and a follow-up plan is required.
result: [pending]

### 4. Code-review BLOCKER overlap with OBS-03 robustness (BL-01, BL-03, BL-04, BL-05, BL-02)
expected: `05-REVIEW.md` flagged 5 BLOCKERs. Three (BL-01, BL-03) directly overlap with OBS-01/OBS-03 robustness; two (BL-02, BL-04, BL-05) flag lifespan/cancellation correctness:
  - **BL-01:** `_failure()` in `crm_tools/{order,catalog,returns}.py` builds error JSON via raw f-string interpolation. Quotes/braces/newlines/control chars in exception messages produce invalid JSON, so `PersistRunHooks._is_error_json()` falls back to `{"raw": ...}` and silently classifies the failure as `status='success'` in Prometheus and the bus event. Also a prompt-injection vector through exception text.
  - **BL-02:** `app/main.py` lifespan binds `bus` + `crm_client` BEFORE the `/v1/models` fetch, but `db_pool_task` is assigned AFTER. If startup is cancelled mid-fetch, the `finally` block references an unbound `db_pool_task` → `UnboundLocalError` masks the original exception and leaks `crm_http`.
  - **BL-03:** `close_open_turn_with_error` does NOT drain `_open_tools` — the D-10 promise of "ToolCall rows still committed on crash" is silently violated. Admin REST will show a Turn with `error=TimeoutError` and zero tool calls.
  - **BL-04:** `turn_id_var.reset(self._turn_var_token)` requires the same `Context` that called `set()`. Cross-method coupling between `on_agent_start`/`on_agent_end` is brittle against subtask spawning, future ASGI middleware, and SDK hook-ordering hot-patches.
  - **BL-05:** `_failure(ctx, exc: BaseException)` swallows `asyncio.CancelledError` by converting it into a JSON tool result. The cancellation is never re-raised, breaking structured concurrency.

  CONFIRM these are accepted advisory findings to fix in Phase 6/8 (track via `/gsd-code-review-fix 5`) OR block Phase 5 closure pending fixes.
result: [pending]

## Summary

total: 4
passed: 0
issues: 0
pending: 4
skipped: 0
blocked: 0

## Gaps
