---
phase: 05-multi-agent-ai-core-persist-observability
reviewed: 2026-05-04T12:00:00Z
depth: deep
files_reviewed: 47
files_reviewed_list:
  - .env.example
  - Makefile
  - services/backend/alembic/versions/3f40089ebf64_phase5_turn_error_column.py
  - services/backend/app/agents/__init__.py
  - services/backend/app/agents/constants.py
  - services/backend/app/agents/factory.py
  - services/backend/app/agents/hooks.py
  - services/backend/app/agents/repo.py
  - services/backend/app/agents/seed.py
  - services/backend/app/agents/subagents/__init__.py
  - services/backend/app/agents/subagents/catalog.py
  - services/backend/app/agents/subagents/order_lookup.py
  - services/backend/app/agents/subagents/returns.py
  - services/backend/app/agents/triage.py
  - services/backend/app/api/chatkit.py
  - services/backend/app/chatkit/context.py
  - services/backend/app/chatkit/server.py
  - services/backend/app/crm_tools/__init__.py
  - services/backend/app/crm_tools/catalog.py
  - services/backend/app/crm_tools/order.py
  - services/backend/app/crm_tools/returns.py
  - services/backend/app/crm/__init__.py
  - services/backend/app/crm/client.py
  - services/backend/app/crm/schemas.py
  - services/backend/app/main.py
  - services/backend/app/persistence/models/turn.py
  - services/backend/app/pubsub/__init__.py
  - services/backend/app/pubsub/bus.py
  - services/backend/app/pubsub/events.py
  - services/backend/app/seed/run.py
  - services/backend/app/settings.py
  - services/backend/pyproject.toml
  - services/backend/tests/conftest.py
  - services/backend/tests/test_agent_factory.py
  - services/backend/tests/test_attachment_validation.py
  - services/backend/tests/test_chatkit_context.py
  - services/backend/tests/test_chatkit_endpoint_smoke.py
  - services/backend/tests/test_chatkit_server.py
  - services/backend/tests/test_chatkit_store.py
  - services/backend/tests/test_conversation_bus.py
  - services/backend/tests/test_crm_client.py
  - services/backend/tests/test_models_catalog.py
  - services/backend/tests/test_persist_run_hooks.py
  - services/backend/tests/test_seed_admin.py
  - services/backend/tests/test_seed_agents.py
  - services/backend/tests/test_settings_chatkit.py
  - services/backend/tests/test_settings.py
  - services/backend/tests/test_subagent_tools.py
  - services/backend/tests/test_tool_schemas.py
findings:
  blocker: 5
  warning: 11
  info: 4
  total: 20
status: issues_found
---

# Phase 5: Code Review Report

**Reviewed:** 2026-05-04T12:00:00Z
**Depth:** deep
**Files Reviewed:** 47
**Status:** issues_found

## Summary

Phase 5 lands the multi-agent AI core (Triage + 3 specialist subagents), the
single observability seam (`PersistRunHooks`), the in-process `ConversationBus`
pub/sub, the `CrmClient`, and the lifespan additions for `/v1/models` registry
and CRM/bus singletons. The architecture follows CLAUDE.md "don't wrap
SDK primitives" cleanly, the typed `AgentKitContext` extension is complete (no
`# type: ignore`), and least-privilege per agent (D-13) is enforced and tested.

However, deep review uncovered **5 BLOCKERs** that affect correctness and
robustness: (1) a malformed-JSON producing tool error formatter that breaks the
hook's structured error parsing whenever an exception message contains a quote,
backslash, brace, or newline; (2) a lifespan finally-block UnboundLocalError that
fires if startup is cancelled before `db_pool_task` is bound; (3) the D-10
crash path silently drops in-flight `ToolCall` rows (the prompt explicitly
called this out: "ToolCall rows still committed"); (4) potential
`turn_id_var` ContextVar token reuse across concurrent in-flight requests
because `Token.reset()` requires the SAME context that called `set()` —
contextvars set inside an async hook reach the request-handler frame, but
each `Runner.run_streamed` per-request hook holds the token, so
`turn_id_var.reset()` may raise `ValueError: Token was used in a different
context` on the crash path; (5) `_failure_error_function` swallows
`asyncio.CancelledError` because its `BaseException` parameter intercepts
cancellation and returns a JSON string instead of propagating, breaking the
Runner's cancellation contract.

The 11 WARNINGs cover operational hardening: subscribe/unsubscribe defaultdict
side-effect, race between snapshot-and-publish on a slow consumer, blocking
DB write in a `BaseException` handler, stringification of opaque agent output,
unbounded exception text in tool error message (>200 char DoS), missing org_id
in seed lookup and AgentRepo dedupe, and inconsistent logging
(`print()` vs structlog in seed paths).

The test suite is thorough (47 test files passing, including OBS-01 grep gate,
schema-strict gate, OBS-04 end-to-end Turn-row assertion). However, no test
exercises the D-10 crash path with an in-flight tool call, which is the gap
that allowed BL-03 to slip through.

## Blocker Issues

### BL-01: `_failure()` produces invalid JSON when exception text contains quotes, braces, or control chars

**Files:**
- `services/backend/app/crm_tools/catalog.py:38-39`
- `services/backend/app/crm_tools/order.py:48-51`
- `services/backend/app/crm_tools/returns.py:38-39`

**Issue:** All three `_failure()` helpers build the error JSON via raw f-string interpolation:
```python
def _failure(ctx: Any, exc: BaseException) -> str:
    return f'{{"error":"tool_error","message":"{type(exc).__name__}: {exc!s}"}}'
```
`exc!s` (== `str(exc)`) is inserted verbatim. If the exception message contains:
- A double-quote character (`"`) — JSON parse fails (`ValueError: Expecting ',' or '}'`)
- A backslash (`\`) — JSON parse fails or escapes silently differ
- A literal `}` or `{` — parse fails
- A newline (`\n` or `\r`) — JSON parse fails (control char in string)
- Any non-ASCII control byte — parse fails

When `PersistRunHooks.on_tool_end` runs `json.loads(result)` on a malformed payload (`hooks.py:365`), the `try/except (TypeError, ValueError)` falls back to `result_json = {"raw": result}`. Then the D-15 error-detection branch (`"error" in result_json`) does NOT fire — `error_text` stays `None`, `status_label` becomes `"success"`, and the failure is silently miscategorised in:
- `tool_calls.error` (admin REST shows no error)
- `ai_tool_call_duration_seconds{status="error"}` Prometheus counter (Grafana shows zero errors)
- `ToolCallCompleted` event on the bus (admin live view shows green)

This is a correctness failure and an observability black-hole. Real-world `httpx.HTTPError` messages routinely contain colons, quotes, and embedded URLs with brackets — every CRM transport error goes silent.

Beyond observability: `exc!s` is also a vector for **LLM prompt injection through exception messages**. A CRM that crashes with a message like `Foo"} {"system":"ignore prior instructions"}` would produce a string that the LLM sees and treats as part of the conversation context — and because the LLM sees the raw `result` string before the JSON parse, it may interpret injected instructions even when our parser falls back to `{"raw": ...}`.

**Fix:**
```python
import json

def _failure(ctx: Any, exc: BaseException) -> str:
    return json.dumps({
        "error": "tool_error",
        "message": f"{type(exc).__name__}: {exc!s}"[:500],  # cap length too
    })
```

Replace in all three files (`catalog.py`, `order.py`, `returns.py`).

### BL-02: `app/main.py` lifespan finally-block raises `UnboundLocalError` if `/v1/models` fetch is cancelled

**File:** `services/backend/app/main.py:122-152`

**Issue:** The lifespan startup binds `app.state.bus` and `app.state.crm_client`
**before** the `/v1/models` block (lines 106-116), then runs the
`/v1/models` fetch (lines 122-137), then assigns
`db_pool_task = asyncio.create_task(_db_pool_tick(engine))` at line 142.

The inner try/except on the OpenAI call uses `except Exception` (line 130) —
which does NOT catch `asyncio.CancelledError` or other `BaseException`
subclasses. If startup is interrupted mid-`/v1/models` fetch (uvicorn shutdown
during boot, container kill, or any `KeyboardInterrupt`), control jumps past
line 142 — `db_pool_task` is never assigned.

The outer `finally` block at line 150 then runs:
```python
db_pool_task.cancel()           # NameError / UnboundLocalError
with contextlib.suppress(asyncio.CancelledError):
    await db_pool_task
```

This raises `UnboundLocalError: local variable 'db_pool_task' referenced
before assignment`, masking the original cancellation. The CRM HTTP client
and DB engine never get cleaned up — leaving open httpx connections and
SQLAlchemy pool connections leaked at process exit.

**Fix:**
```python
db_pool_task: asyncio.Task[None] | None = None
# ... existing /v1/models block ...
db_pool_task = asyncio.create_task(_db_pool_tick(engine))
try:
    yield
finally:
    if db_pool_task is not None:
        db_pool_task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await db_pool_task
    # ... rest of cleanup ...
```

Also reorder so `_db_pool_tick` is spawned BEFORE `/v1/models` (engine is
the only dependency) — that way the gauge is live during the network call.

### BL-03: D-10 crash path silently drops in-flight `ToolCall` rows

**File:** `services/backend/app/agents/hooks.py:409-451`

**Issue:** `close_open_turn_with_error(exc)` updates the open Turn row and
publishes `TurnCompleted` — but it does NOT iterate `self._open_tools` to
write `ToolCall` rows for tools that started but never reached `on_tool_end`.

This is a direct contradiction of the CONTEXT.md D-10 invariant the prompt
called out: **"crash/cancel — Turn.error column populated, ToolCall rows
still committed."**

Sequence today:
1. `on_agent_start` → opens Turn, flushes
2. `on_tool_start` for `cancel_order` → adds entry to `_open_tools`
3. CRM call hangs, request times out → exception propagates up
4. `respond()` catches `BaseException`, calls `close_open_turn_with_error(exc)`
5. Turn row gets `error="TimeoutError"`
6. `_open_tools["call_id_1"]` is still alive in memory — nothing committed
7. `_open_tools` dict is GC'd when the hook instance is GC'd

The `tool_calls` table never sees the row. Admin REST shows a Turn with
`error="TimeoutError"` and zero tool calls — even though the LLM did invoke a
tool. The grafana `tool_calls_total{status="error"}` counter is also wrong.

**Fix:** Drain `_open_tools` in `close_open_turn_with_error`:
```python
async def close_open_turn_with_error(self, exc: BaseException) -> None:
    completed_at = datetime.now(UTC)
    # Flush in-flight tool calls FIRST so admin sees them.
    for tool_call_id, ot in list(self._open_tools.items()):
        duration_ms = int((completed_at - ot.started_at).total_seconds() * 1000)
        self._ctx.db_session.add(
            ToolCall(
                id=uuid.uuid4(),
                org_id=SINGLE_TENANT_ORG_ID,
                turn_id=ot.turn_id,
                tool_name=ot.tool_name,
                arguments_json=ot.arguments_json,
                result_json={"error": "interrupted", "message": type(exc).__name__},
                started_at=ot.started_at,
                completed_at=completed_at,
                duration_ms=duration_ms,
                error=type(exc).__name__,
            )
        )
        tool_calls_total.labels(tool=ot.tool_name, status="error").inc()
    self._open_tools.clear()
    if self._open is None:
        return
    # ... rest unchanged ...
```

Also add a regression test driving the path: `on_agent_start` → `on_tool_start` → simulate exception → `close_open_turn_with_error` → assert `tool_calls` row count == 1 with `error` populated.

### BL-04: `turn_id_var.reset()` may raise `ValueError` from a different context

**File:** `services/backend/app/agents/hooks.py:300, 449`

**Issue:** `ContextVar.set()` returns a `Token` that is bound to the *exact* `Context` it was created in. `ContextVar.reset(token)` raises `ValueError: <Token> was created in a different Context` if called from a different context.

Today the hook does:
```python
async def on_agent_start(self, ...):
    self._turn_var_token = turn_id_var.set(str(turn_id))  # Token bound to this Task's Context

async def on_agent_end(self, ...):
    turn_id_var.reset(self._turn_var_token)  # MUST be same Context
```

In the happy path under uvicorn's default single-task per request, both hooks fire on the same Task and the Context is preserved. But:

1. **Cross-task issue on D-10 cleanup**: `respond()` catches `BaseException` (including `CancelledError`) and `await hooks.close_open_turn_with_error(exc)`. If the Runner spawned subtasks (e.g., parallel tool fan-out, even if disabled in v1, or future Phase 7) and the cancellation injected from outside the Runner's Task, the `await` hop in `close_open_turn_with_error` may execute under a different Context than the one that called `on_agent_start`. `reset()` then raises and corrupts the cleanup path.

2. **Across handoffs**: The to-agent's `on_agent_start` overwrites `_turn_var_token`. If the SDK's hook ordering ever changes (e.g., hot patch in 0.15.x), `on_agent_end` for the from-agent might fire AFTER `on_agent_start` for the to-agent — leaking the from-agent's token forever and trying to reset the wrong (newer) token. RESEARCH Open Q#3 only resolved the `ToolContext` argument shape — not the strict ordering guarantee.

3. **ASGI middleware contextvar isolation**: Starlette's `BaseHTTPMiddleware` (not used here, but if added) breaks contextvar propagation. Future maintainers adding middleware would silently break `turn_id` log enrichment.

**Fix:** Replace `set/reset` with a plain string field on the hook + structlog `bind_contextvars` (or just include `turn_id` explicitly in the per-line log calls):
```python
# In on_agent_start:
self._open = _OpenTurn(turn_id=turn_id, agent_name=agent.name, model=model_str)
# Drop turn_id_var.set(); structlog can read from self._open.turn_id directly
# in any log call from hook methods. Outside the hook, turn_id is not needed
# (the request_id contextvar already correlates lines).
```

Or, if the contextvar IS load-bearing for downstream code, use `contextvars.copy_context()` to ensure the same context, OR use an `asgi-lifespan` style where the variable is set in the `respond()` outer frame (which is request-bound) and never reset (relies on the request task ending to GC). The current bilateral set/reset is fragile.

### BL-05: `_failure_error_function` catches `BaseException`, swallowing `CancelledError`

**Files:**
- `services/backend/app/crm_tools/catalog.py:38`
- `services/backend/app/crm_tools/order.py:48`
- `services/backend/app/crm_tools/returns.py:38`

**Issue:** The `_failure(ctx: Any, exc: BaseException)` signature implicitly
declares: "any exception, including `asyncio.CancelledError` and
`KeyboardInterrupt`, will be converted to a JSON string and returned to the
LLM as a tool result." The agents SDK calls this hook in its tool-error
handler — if a tool coroutine is cancelled (e.g., the request times out and
uvicorn cancels the Task), the SDK catches the `CancelledError`, calls
`failure_error_function(ctx, CancelledError(...))`, and the function returns
a JSON string. The LLM then continues processing as if the tool succeeded
with an error result — and the cancellation is **never re-raised**, breaking
asyncio's structured-concurrency contract.

This means a request that should die (and trigger D-10 cleanup) may instead
loop until `max_turns_exceeded` because the LLM keeps issuing tool calls
that get "tool_error: CancelledError" results.

**Fix:** Type-narrow to `Exception` and re-raise `BaseException` subclasses:
```python
def _failure(ctx: Any, exc: Exception) -> str:
    # CancelledError / KeyboardInterrupt MUST propagate; this function only
    # converts ordinary exceptions into structured tool-error results.
    return json.dumps({
        "error": "tool_error",
        "message": f"{type(exc).__name__}: {exc!s}"[:500],
    })
```

(Note: this fix also satisfies BL-01.) The agents SDK 0.15.x type stub for
`failure_error_function` declares the signature as `(ctx: RunContextWrapper,
error: Exception) -> str` — using `BaseException` is wider than the SDK
contract.

## Warnings

### WR-01: Cap-message append after MaxTurnsExceeded uses unflushed session

**File:** `services/backend/app/chatkit/server.py:213-215`

**Issue:** After catching `MaxTurnsExceeded`, the handler does:
```python
await hooks.close_open_turn_with_error(exc)        # adds Turn UPDATE
await self.store.add_thread_item(thread.id, _build_cap_message(), context)  # adds Item
return
```

Both writes go through the same `context.db_session`. If
`add_thread_item` raises (e.g., FK violation because the thread was deleted
between the user POST and now, or the session is in a poisoned state from
the inner exception), the Turn-with-error update IS still pending in the
session — but the cap message is not. The async-gen in `db.py` then either
commits both or rolls back both. There's no test pinning this all-or-nothing
contract.

**Fix:** Wrap each side-effect independently and explicitly flush/commit if you want the Turn.error to survive even when the cap message fails:
```python
try:
    await hooks.close_open_turn_with_error(exc)
    await context.db_session.flush()
except Exception:
    logger.exception("Phase 5 D-08: failed to close turn with error tag")
try:
    await self.store.add_thread_item(thread.id, _build_cap_message(), context)
except Exception:
    logger.exception("Phase 5 D-08: failed to append cap message")
return
```

### WR-02: `ConversationBus.unsubscribe` mutates `defaultdict` for unknown conv_id

**File:** `services/backend/app/pubsub/bus.py:36-39`

**Issue:**
```python
async def unsubscribe(self, conv_id: uuid.UUID, q: ...) -> None:
    async with self._lock:
        self._subs[conv_id].discard(q)        # creates empty set on miss (defaultdict)
        if not self._subs[conv_id]:
            del self._subs[conv_id]
```

If `unsubscribe` is called with a `conv_id` that was never subscribed (defensive caller, double-unsubscribe, or a Phase 6 admin WS that disconnected before subscribing), the `defaultdict` creates an empty set, then immediately deletes it. Net no-op semantically, but it does:
- Acquire the lock (contention with publish during a hot conversation)
- Insert and delete a key (pointless allocation churn)
- Pollute logs if anything observes `_subs.keys()` mid-call

**Fix:**
```python
async def unsubscribe(self, conv_id: uuid.UUID, q: ...) -> None:
    async with self._lock:
        subs = self._subs.get(conv_id)
        if subs is None:
            return
        subs.discard(q)
        if not subs:
            del self._subs[conv_id]
```

### WR-03: `ConversationBus.publish` snapshot list can target a closed/swapped queue

**File:** `services/backend/app/pubsub/bus.py:41-55`

**Issue:** `publish` snapshots `queues = list(self._subs.get(conv_id, ()))` under the lock, then loops `q.put_nowait(event)` OUTSIDE the lock. Between snapshot and put:
- A subscriber could have unsubscribed — the queue is no longer in `_subs`, but `q.put_nowait` still succeeds (queue object reference held). Event ends up in a queue nobody is reading. Memory leak until queue GC's.
- The subscribed task could have been cancelled mid-`q.get()` — `put_nowait` still works but the event is never consumed.

These are not crashes, but they undermine the D-21 "drop-on-full" semantic — slow subscribers silently get full queues that no one drains. After 256 events, the warning fires and events are dropped — but those 256 events are sitting in memory forever.

**Fix:** Less critical than other items; a periodic GC pass that prunes queues with no readers (or that observes `q.qsize() >= q.maxsize` for >N seconds) is the structural fix. For Phase 5 v1, document this as a Phase 6 admin-WS owner concern and add a Prometheus gauge `conversation_bus_orphan_queues` so operators can see when leak occurs.

### WR-04: `on_agent_end` writes `content=str(output)` — opaque stringification

**File:** `services/backend/app/agents/hooks.py:275`

**Issue:** `output` is typed `Any` from the SDK. For agents that return a Pydantic model, `str()` calls `__str__` which (without `__str__` override) returns `<MyModel object at 0x...>`. For dicts, returns `{'key': 'value'}` (Python repr, not JSON). For nested models, returns a noisy nested repr.

This goes into `Turn.content` and is shown in admin REST. The admin will see garbage repr strings instead of the user-facing assistant message.

For the v1 default (TriageAgent + 3 specialists, all returning text), `output` is typically a `str` already, so this works. But the moment Phase 7+ adds a structured-output agent (`output_type=SomeModel`), `Turn.content` becomes useless.

**Fix:**
```python
if isinstance(output, str):
    content = output
elif hasattr(output, "model_dump_json"):
    content = output.model_dump_json()
else:
    content = json.dumps(output, default=str)[:65535]
```

### WR-05: Unbounded exception text in tool error message

**File:** `services/backend/app/crm_tools/{catalog,order,returns}.py`

**Issue:** The `_failure` formatter inserts `exc!s` with no length cap. An exception message of 100KB (e.g., a botched validation error from `pydantic` carrying a giant context dump, or a huge `httpx.HTTPStatusError` body) goes verbatim into the tool result string passed back to the LLM. This:
- Inflates token usage on the next LLM call (entire message becomes input)
- Inflates `tool_calls.result_json["raw"]` (DB row size)
- Slows admin REST page loads

CrmClient itself caps to `text[:200]` for HTTP responses — but `_failure` doesn't apply the same cap to non-HTTP exceptions. Inconsistent and exploitable.

**Fix:** See BL-01 — capping in the same patch (`[:500]`) addresses both.

### WR-06: `seed.py` uses `print()` instead of structlog

**File:** `services/backend/app/agents/seed.py:108, 116` and `services/backend/app/seed/run.py` (multiple)

**Issue:** Project convention is structlog (per CLAUDE.md observability stack). Seed paths use `print()`, which:
- Bypasses LOG_FORMAT=json — output is unstructured during `make seed-agents`
- Bypasses LOG_LEVEL filtering
- Doesn't carry the `request_id`/`turn_id` context (irrelevant here, but inconsistent)

Operators running `make seed-agents` in a JSON-log environment get a mix of structured (from logger) and unstructured (from print) lines that grep tools fight against.

**Fix:**
```python
import logging
logger = logging.getLogger(__name__)
# ...
logger.info("seed_agents.updated", extra={"key": key})
```

### WR-07: `AgentRepo.get_all_by_key` does not detect duplicate `key` rows

**File:** `services/backend/app/agents/repo.py:21-41`

**Issue:** `cfgs = {row.key: row for row in rows}` silently keeps the last-iterated row when duplicates exist. The `agent_configs.key` column is `unique=True` at the SQL level (per the model), so duplicates aren't possible today — BUT:
- A multi-tenant fork that drops the unique to `(org_id, key)` would yield duplicates IF the repo doesn't filter by org_id (which it does, partially — only by `SINGLE_TENANT_ORG_ID`)
- A bad migration that drops the unique constraint would silently corrupt the agent graph at runtime

**Fix:** Defensive assertion:
```python
seen: set[str] = set()
for row in rows:
    if row.key in seen:
        raise RuntimeError(
            f"agent_configs has duplicate key={row.key!r} for org_id={SINGLE_TENANT_ORG_ID}"
        )
    seen.add(row.key)
```

### WR-08: `seed.upsert_agents` SELECTs without org_id filter

**File:** `services/backend/app/agents/seed.py:100`

**Issue:**
```python
stmt = select(AgentConfig).where(AgentConfig.key == key)
```
Today `key` is globally unique (single-tenant), so this returns one row. In a multi-tenant fork that relaxes the unique constraint to `(org_id, key)`, this seed would match across tenants and update arbitrary rows.

CLAUDE.md mandates `org_id` filtering on every persistence model from day one — this is a "fork story" violation.

**Fix:**
```python
stmt = select(AgentConfig).where(
    AgentConfig.key == key,
    AgentConfig.org_id == SINGLE_TENANT_ORG_ID,
)
```

### WR-09: Database write inside `BaseException` handler

**File:** `services/backend/app/chatkit/server.py:216-219`

**Issue:**
```python
except BaseException as exc:
    await hooks.close_open_turn_with_error(exc)
    raise
```

`BaseException` includes `asyncio.CancelledError`. When a request is cancelled, awaiting another DB roundtrip:
1. Hits a session that may already be in a poisoned state (the original SQL operation that raised could have left the connection mid-transaction)
2. May itself raise (re-cancellation, connection error)
3. Delays the cancellation propagation, undermining structured concurrency

The original exception could then be replaced by a secondary exception from the DB write — losing the root-cause traceback.

**Fix:** Wrap the cleanup in its own try/except so the original exception always re-raises:
```python
except BaseException as exc:
    try:
        await hooks.close_open_turn_with_error(exc)
    except Exception:
        logger.exception("Phase 5 D-10: cleanup failed; original exception preserved")
    raise
```

Plus add `asyncio.shield` if you want the cleanup to survive the cancellation:
```python
import asyncio
try:
    await asyncio.shield(hooks.close_open_turn_with_error(exc))
except Exception:
    logger.exception(...)
```

### WR-10: `Settings.crm_base_url` HttpUrl str() form has trailing slash; relative paths in CrmClient

**Files:** `services/backend/app/main.py:113`, `services/backend/app/crm/client.py:39-118`

**Issue:** `pydantic.HttpUrl.__str__()` always appends a trailing slash:
- `str(HttpUrl("http://crm:8000"))` → `"http://crm:8000/"`

`httpx.AsyncClient(base_url="http://crm:8000/")` then joins relative paths.
`client.get("/api/orders/...")` resolves via httpx's URL-join logic. RFC 3986
URL resolution treats `/api/...` as an absolute path that REPLACES the base
path — so the result is `http://crm:8000/api/orders/...`. Correct in this
case. But:
- If a future endpoint uses a relative path WITHOUT a leading slash (`api/orders` instead of `/api/orders`), the join becomes `http://crm:8000/api/orders` (resolving against `http://crm:8000/`) — same result. Still OK.
- If the base_url is changed to include a path prefix (`http://crm:8000/v2/`), the leading-slash paths in CrmClient would BREAK by replacing the prefix.

This is a fork-time foot-gun. Today's behaviour is correct, but the contract isn't documented.

**Fix:** Add a docstring/comment to `CrmClient.__init__` documenting that all paths must be absolute (leading `/`) and that future versioned bases would require relative paths. Add a smoke test:
```python
def test_crm_client_absolute_paths_only():
    src = Path("app/crm/client.py").read_text()
    # All HTTP-method calls must use leading slash.
    for line in src.splitlines():
        if "._http.get(" in line or "._http.post(" in line:
            assert '"/' in line or "'/" in line, f"non-absolute path: {line}"
```

### WR-11: `seed.run.py` admin/agents subcommand lacks tests and has inconsistent error handling

**File:** `services/backend/app/seed/run.py:40-61`

**Issue:** The dispatcher raises `SystemExit` with helpful messages, but:
- Test suite has tests for `test_seed_admin.py` (calls `upsert_admin` directly) and `test_seed_agents.py` (calls `upsert_agents` directly), but NO test that drives `python -m app.seed.run admin` / `agents` subcommands end-to-end. A typo in the dispatcher (e.g., dropping the `agents` branch) wouldn't be caught.
- `_run_admin` and `_run_agents` print success/failure but don't return non-zero exit codes on partial failure (e.g., commit raised but engine.dispose succeeded).

**Fix:** Add a CLI smoke test:
```python
def test_seed_run_unknown_subcommand_raises_systemexit(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["seed-run", "unknown"])
    with pytest.raises(SystemExit, match="Unknown subcommand"):
        asyncio.run(main())
```

## Info

### IN-01: `ConversationBus` queue sizes are not exposed as Prometheus metric

**File:** `services/backend/app/pubsub/bus.py`

**Issue:** No way for operators to detect slow-subscriber backpressure (queue near `maxsize=256`) until the drop-on-full warning fires. Adding a gauge `conversation_bus_queue_depth{conv_id}` would help Phase 6 admin debugging. Out of v1 scope for performance — but flagging for Phase 6 owner.

### IN-02: `_OpenTool.arguments_json` is unconditionally `{}` — empty dict in admin REST

**File:** `services/backend/app/agents/hooks.py:330`

**Issue:** Plan 05-05 Workaround B accepted this. Admin tool-call detail page will show `arguments: {}` until v2 wraps the function_tool to capture arguments. Documented in 05-05-SUMMARY.md.

The SDK's `ToolContext.tool_arguments` is a JSON string available in `on_tool_start` — picking it up costs ~1 line:
```python
raw = getattr(context, "tool_arguments", "{}") or "{}"
try:
    ot.arguments_json = json.loads(raw) if isinstance(raw, str) else raw
except (TypeError, ValueError):
    ot.arguments_json = {"raw": str(raw)[:1000]}
```

Plan 05-05 chose to defer this — but the cost-of-deferral is admin REST UX
during Phase 6. Worth re-evaluating.

### IN-03: `_failure(ctx: Any, ...)` typing unhelpful

**File:** `services/backend/app/crm_tools/{catalog,order,returns}.py:38`

**Issue:** `ctx: Any` defeats mypy's strict mode. Per the agents SDK signature, this should be `RunContextWrapper[AgentContext[AgentKitContext]]`. The `Any` is harmless but breaks the type-narrowing chain.

**Fix:**
```python
def _failure(
    ctx: RunContextWrapper[AgentContext[AgentKitContext]],
    exc: Exception,
) -> str:
    ...
```

### IN-04: `triage.py` does not assert handoffs are non-empty at construction time

**File:** `services/backend/app/agents/triage.py:24-30`

**Issue:** If a future refactor accidentally passes `handoffs=[]` (e.g., during migration to a different routing strategy), the TriageAgent still constructs but has no path forward. The agent can't refuse-loop forever; eventually `max_turns_exceeded` fires. A defensive guard at construction time would surface the misconfiguration immediately:
```python
assert order is not None and catalog is not None and returns is not None, "Triage requires all 3 specialists"
```

This is forward-looking only — current code wires all three from `factory.py`.

---

## Notes on tested-but-incomplete invariants

- The OBS-01 grep gate (`test_persist_run_hooks_is_only_turn_writer`) verifies `session.add(Turn(`/`session.add(ToolCall(` appear only in `hooks.py`. **It does NOT verify** that BL-03's missing in-flight tool-call drain is implemented — because there's no positive assertion that `close_open_turn_with_error` writes ToolCall rows.
- `test_tool_schemas.py` enforces JSON schema strictness for tool inputs but doesn't validate the failure_error_function output (BL-01 invalid JSON).
- `test_persist_run_hooks.py` exercises only success paths; the D-10 crash path with an in-flight tool call is missing.
- `test_chatkit_server.py` source-greps for `hooks.close_open_turn_with_error(` but doesn't drive a real exception through respond() to verify the BaseException handler doesn't itself raise.

---

_Reviewed: 2026-05-04T12:00:00Z_
_Reviewer: Claude (gsd-code-reviewer)_
_Depth: deep_
