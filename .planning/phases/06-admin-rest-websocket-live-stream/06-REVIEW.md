---
phase: 06-admin-rest-websocket-live-stream
reviewed: 2026-05-04T23:30:00Z
fixed: 2026-05-04T20:38:30Z
depth: deep
files_reviewed: 21
files_reviewed_list:
  - services/backend/alembic/versions/7702b94e6b6c_phase06_indexes_for_admin_rest_query_.py
  - services/backend/app/agents/repo.py
  - services/backend/app/api/admin/__init__.py
  - services/backend/app/api/admin/agents.py
  - services/backend/app/api/admin/conversations.py
  - services/backend/app/api/admin/schemas.py
  - services/backend/app/api/admin/stats.py
  - services/backend/app/api/admin/ws.py
  - services/backend/app/auth/ws.py
  - services/backend/app/persistence/repos/__init__.py
  - services/backend/app/persistence/repos/conversation.py
  - services/backend/app/persistence/repos/stats.py
  - services/backend/app/pubsub/bus.py
  - services/backend/pyproject.toml
  - services/backend/tests/conftest.py
  - services/backend/tests/test_admin_agents.py
  - services/backend/tests/test_admin_conversation_detail.py
  - services/backend/tests/test_admin_conversations_list.py
  - services/backend/tests/test_admin_no_unauth.py
  - services/backend/tests/test_admin_stats_overview.py
  - services/backend/tests/test_admin_ws_conversation.py
  - services/backend/tests/test_pubsub_bus_protocol.py
findings:
  blocker: 4
  warning: 8
  total: 12
status: fixed
---

# Phase 6: Code Review Report

**Reviewed:** 2026-05-04T23:30:00Z
**Depth:** deep
**Files Reviewed:** 22 (21 changed + cross-referenced auth/dependencies.py and event/model imports)
**Status:** issues_found

## Summary

The Phase 6 admin REST + WebSocket surface is largely well-structured: the handler-thin / repo-fat boundary holds, ConfigDict(extra="forbid") is applied uniformly across new schemas, the WS handler correctly releases its DB session before the pump loop (Pitfall #8), the bearer subprotocol is echoed verbatim per RFC 6455 §4.2.2 (Pitfall A), and the `ConversationBusProtocol` contract guards SC #5 properly. Pitfall F (Decimal → float) is handled at the repo boundary via `_to_float`. Test coverage is broad — 54 new tests across 7 files exercise the documented contract.

Adversarial review found four BLOCKER findings concentrated on **cross-org data leakage** (the principal Phase 6 security boundary, ADR 0001):

1. The conversation-list per-row aggregate subqueries (`turn_count_sq`, `tool_count_sq`, `agents_sq`) and the `agent` / `has_tool_calls` exists() filters omit `Turn.org_id == SINGLE_TENANT_ORG_ID` and `ToolCall.org_id == SINGLE_TENANT_ORG_ID`, so cross-org Turn/ToolCall rows leak into the counts and into the filter semantics.
2. The `get_full_detail` aggregate counters (`agg_stmt`, `tools_count_stmt`) and the chatkit_items step query also omit Turn/ToolCall org_id filters.
3. `authenticate_ws` (Phase 6 / D-46) and `get_current_admin` (Phase 3 / D-10 carry-forward) look up `AdminUser.id == admin_uuid` with NO `org_id` filter — a JWT minted for one org's admin would resolve to a row in another org if their UUIDs ever collide (they shouldn't, but ADR 0001 says "every SELECT").
4. The `user_name` ILIKE filter does not escape `%` and `_` LIKE meta-characters in user input, allowing pattern-injection that turns the search into a wildcard match (low severity in single-tenant v1, but ADR 0001's "filter on every SELECT" + admin-input-as-pattern is the security smell to fix before commercial fork).

Eight WARNING findings cover degraded robustness: a CancelledError race in the WS pump's defensive except chain, an unused `Any` import in `stats.py`, `_event_ts` falling through with no offset-aware datetime handling, the `agent` exact-match filter missing case-folding, the `unsubscribe` defaultdict side-effect, lack of `Decimal` cast in `_avg_msg_per_conv` rounding, missing `Turn.completed_at IS NOT NULL` filter on tool-call-latency queries (ToolCall.completed_at is non-nullable so no behavior bug — but the inconsistency with Turn queries is a maintenance trap), and the `tools_count_stmt` not joining via Turn.org_id leaking cross-org tool calls into the detail counter (subset of the BLOCKER above; called out separately because it sits in `get_full_detail`).

The implementation has clearly been hardened against the documented pitfalls. The remaining defects are the ones that don't show up in the test fixtures because the test seeds only one org_id (`SINGLE_TENANT_ORG_ID`) — exactly the failure mode FORK_CHECKLIST §"single-tenant defaults" was meant to flag.

## BLOCKER Issues

### BL-01: Conversation-list aggregate subqueries omit `Turn.org_id` and `ToolCall.org_id` filters (ADR 0001 violation)

**File:** `services/backend/app/persistence/repos/conversation.py:132-153`
**Issue:** The three correlated subqueries that populate `total_turns`, `total_tool_calls`, and `agents` for each list row only filter on `Turn.conversation_id == Conversation.id` — they do NOT filter on `Turn.org_id` or `ToolCall.org_id`. In a multi-tenant deployment (or even single-tenant if a fork relaxes the org_id default), a Turn row that belongs to a different org but happens to reference a Conversation row with the same UUID (or a fork that forgets to copy `org_id` to Turn rows) leaks into the counters. Same defect at lines 100-106 (`has_tool_calls=True` exists() clause), 110-116 (`has_tool_calls=False`), and 119-125 (`agent` filter). ADR 0001 / CLAUDE.md "`org_id` on every persistence model from day one" + the file's own line 16 comment "ADR 0001 filter on EVERY SELECT/UPDATE" are violated.

**Fix:**
```python
# Per-row aggregate subqueries — add Turn.org_id / ToolCall.org_id filters.
turn_count_sq = (
    select(func.count(Turn.id))
    .where(
        Turn.conversation_id == Conversation.id,
        Turn.org_id == SINGLE_TENANT_ORG_ID,
    )
    .correlate(Conversation)
    .scalar_subquery()
    .label("total_turns")
)
tool_count_sq = (
    select(func.count(ToolCall.id))
    .join(Turn, ToolCall.turn_id == Turn.id)
    .where(
        Turn.conversation_id == Conversation.id,
        Turn.org_id == SINGLE_TENANT_ORG_ID,
        ToolCall.org_id == SINGLE_TENANT_ORG_ID,
    )
    .correlate(Conversation)
    .scalar_subquery()
    .label("total_tool_calls")
)
agents_sq = (
    select(func.array_agg(func.distinct(Turn.agent_name)))
    .where(
        Turn.conversation_id == Conversation.id,
        Turn.org_id == SINGLE_TENANT_ORG_ID,
    )
    .correlate(Conversation)
    .scalar_subquery()
    .label("agents")
)
# Same pattern in the 3 exists() filter subqueries above.
if has_tool_calls is True:
    where.append(
        exists().where(
            and_(
                Turn.conversation_id == Conversation.id,
                Turn.org_id == SINGLE_TENANT_ORG_ID,
                ToolCall.turn_id == Turn.id,
                ToolCall.org_id == SINGLE_TENANT_ORG_ID,
            )
        )
    )
# ... matching change for has_tool_calls is False and agent filter.
```

---

### BL-02: `get_full_detail` aggregate counters and `tools_count_stmt` omit Turn/ToolCall `org_id` filters

**File:** `services/backend/app/persistence/repos/conversation.py:207-223`
**Issue:** Same ADR 0001 defect repeats inside `get_full_detail`:
- The aggregate `agg_stmt` (lines 207-214) computes `total_turns`, `total_input_tokens`, `total_output_tokens`, `total_tokens`, and `agents_involved` over `Turn` rows joined ONLY by `Turn.conversation_id == conv.id` — no `Turn.org_id == SINGLE_TENANT_ORG_ID` filter.
- The `tools_count_stmt` (lines 216-223) joins `Turn ↔ ToolCall` and filters only on `Turn.conversation_id` — neither `Turn.org_id` nor `ToolCall.org_id` are filtered.

The `Conversation` row is fetched org-filtered (lines 196-202) and the `turns_stmt` selecting full `Turn` records DOES filter on `Turn.org_id` (line 230) — so the per-row turn list is correctly scoped. Only the COUNT/SUM aggregates are mis-scoped. The result: `total_turns`, `total_tool_calls`, token totals, and `agents_involved` will silently include cross-org rows on a fork that adds a second org. The single-tenant test seed never exercises this path.

**Fix:**
```python
agg_stmt = select(
    func.count(Turn.id).label("total_turns"),
    func.coalesce(func.sum(Turn.input_tokens), 0).label("total_input_tokens"),
    func.coalesce(func.sum(Turn.output_tokens), 0).label("total_output_tokens"),
    func.coalesce(func.sum(Turn.total_tokens), 0).label("total_tokens"),
    func.array_agg(func.distinct(Turn.agent_name)).label("agents_involved"),
).where(
    Turn.conversation_id == conv.id,
    Turn.org_id == SINGLE_TENANT_ORG_ID,
)
agg = (await self._db.execute(agg_stmt)).one()

tools_count_stmt = (
    select(func.count(ToolCall.id))
    .join(Turn, ToolCall.turn_id == Turn.id)
    .where(
        Turn.conversation_id == conv.id,
        Turn.org_id == SINGLE_TENANT_ORG_ID,
        ToolCall.org_id == SINGLE_TENANT_ORG_ID,
    )
)
```

---

### BL-03: AdminUser lookup in WS auth and HTTP auth omits `org_id` filter (cross-org JWT acceptance risk)

**File:** `services/backend/app/auth/ws.py:85-89`, `services/backend/app/auth/dependencies.py:42-48`
**Issue:** Both `authenticate_ws` and `get_current_admin` resolve the admin row with `select(AdminUser).where(AdminUser.id == admin_uuid)` — no `org_id` filter. ADR 0001 requires every SELECT to filter on org_id from day one (CLAUDE.md "single-tenant defaults; commercial forks layering multi-tenancy never need a rip-and-replace migration"). The Phase 6 review prompt explicitly calls out "ADR 0001 org_id filter on EVERY SELECT/UPDATE" as the first item to scrutinize.

In single-tenant v1, `admin_uuid` collisions across orgs are statistically zero, so this is not exploitable today. But the security model is "assume someone forgets to forklift this filter when adding multi-tenancy"; the fork story depends on these filters being present at every SELECT. The Phase 3 implementation also did not filter — this is a carry-forward defect, but Phase 6 is the right time to fix it because Phase 6 is adding fresh `AdminUser` lookup code in `auth/ws.py` (a new file) AND the prompt explicitly calls out the ADR audit.

**Fix:**
```python
# app/auth/ws.py lines 85-89:
admin = (
    await session.execute(
        select(AdminUser).where(
            AdminUser.id == admin_uuid,
            AdminUser.org_id == SINGLE_TENANT_ORG_ID,
        ),
    )
).scalar_one_or_none()

# app/auth/dependencies.py lines 42-46 — same fix:
admin = (
    await session.execute(
        select(AdminUser).where(
            AdminUser.id == admin_uuid,
            AdminUser.org_id == SINGLE_TENANT_ORG_ID,
        ),
    )
).scalar_one_or_none()
```

Add the import in both files: `from app.persistence.base import SINGLE_TENANT_ORG_ID`.

---

### BL-04: `user_name` filter passes user-controlled string into ILIKE pattern unescaped (LIKE meta-char injection)

**File:** `services/backend/app/persistence/repos/conversation.py:97-98`
**Issue:** The handler accepts `?user_name=<arbitrary string>` and the repo runs `Conversation.user_name.ilike(f"%{user_name}%")`. SQLAlchemy correctly parameterizes the value (no SQL injection), but the `%` and `_` characters in the user input are NOT escaped — they retain their LIKE-pattern meaning. An admin querying `?user_name=%` matches every row; `?user_name=_oh` matches "Joh", "Boh", etc.; `?user_name=admin\` (backslash) is dialect-dependent but commonly the ESCAPE char.

This is technically authenticated-admin input, but: (1) the test `test_filter_user_name_ilike` documents this as "ILIKE-matches Ann, anna, BANNER" — implying *prefix/substring* search, not *pattern* search; (2) ADR 0001's audit posture is "filter on every SELECT" + treat admin input as untrusted at the data layer; (3) on a commercial fork that makes the conversations list searchable from a less-trusted role, this becomes an enumeration/regex-DoS vector (PostgreSQL ILIKE on user-controlled patterns can backtrack catastrophically on certain inputs).

**Fix:**
```python
if user_name is not None:
    # Escape LIKE metacharacters before wrapping in %...% — keep ILIKE semantic
    # to "this string appears as a substring" and not "this is a LIKE pattern".
    escaped = (
        user_name.replace("\\", "\\\\")
                 .replace("%", "\\%")
                 .replace("_", "\\_")
    )
    where.append(Conversation.user_name.ilike(f"%{escaped}%", escape="\\"))
```

Alternative (more SQLAlchemy-idiomatic):
```python
where.append(
    func.lower(Conversation.user_name).contains(
        user_name.lower(), autoescape=True,
    )
)
```

The `autoescape=True` argument to `.contains()` was added precisely for this case.

---

## WARNING Issues

### WR-01: Pump-loop defensive `except Exception` swallows non-cancel asyncio errors that should crash the connection

**File:** `services/backend/app/api/admin/ws.py:173-179`
**Issue:** The pump loop has `except asyncio.CancelledError: raise` (correct, handles task cancellation) followed by `except Exception:` which logs + closes 1011. This catches EVERY non-cancel exception — including programming errors like `AttributeError`, `KeyError`, `TypeError` — and turns them into a generic 1011. That's defensible at the WS boundary, but the log line `logger.exception("admin_conversation_ws pump error", extra={"conv_id": str(conv_id)})` does NOT include a stable error code or correlation id, so production triage of repeated 1011s is degraded. Worse: `await websocket.close(code=1011, reason="internal error")` will itself raise if the socket is already closed, and the `except RuntimeError: pass` swallows the failure but loses the original exception's context.

A subtler issue: when `bus.publish()` is called concurrently with the pump's `queue.get()`, the `asyncio.Queue` itself can raise `asyncio.CancelledError` from `get()` — that's already re-raised. But `asyncio.QueueShutDown` (if a future Python adds it / if we ever switch queue impl) would NOT be a subclass of `asyncio.CancelledError` and would land here. Defensive but unannotated.

**Fix:** Tighten the catch to known transport errors and log with structured context:
```python
except WebSocketDisconnect:
    pass
except asyncio.CancelledError:
    raise
except Exception:  # noqa: BLE001
    logger.exception(
        "admin_conversation_ws pump unexpected error",
        extra={
            "conv_id": str(conv_id),
            "seq": seq,
            "subscriber_count": len(bus._subs.get(conv_id, ())),
        },
    )
    with contextlib.suppress(RuntimeError):
        await websocket.close(code=1011, reason="internal error")
finally:
    await bus.unsubscribe(conv_id, queue)
```

---

### WR-02: `ConversationBus.unsubscribe` mutates `_subs` dict on a never-subscribed conv_id (defaultdict side-effect)

**File:** `services/backend/app/pubsub/bus.py:42-48`
**Issue:** `unsubscribe(conv_id, q)` does `self._subs[conv_id].discard(q)` — if `conv_id` was never subscribed, `defaultdict` creates an empty set, then `if not self._subs[conv_id]: del self._subs[conv_id]` deletes it again. The net effect is a no-op, but the code path acquires the lock, performs an unnecessary write under the lock, and the brief insertion is observable to a concurrent `publish(conv_id)` that runs `self._subs.get(conv_id, ())` (line 53) — that path correctly uses `.get()` so it doesn't trigger the defaultdict factory, but a future refactor that uses `self._subs[conv_id]` (subscript) inside `publish` would suddenly start creating entries on lookup miss.

**Fix:**
```python
async def unsubscribe(
    self, conv_id: uuid.UUID, q: asyncio.Queue[ConversationEvent],
) -> None:
    async with self._lock:
        queues = self._subs.get(conv_id)
        if queues is None:
            return
        queues.discard(q)
        if not queues:
            del self._subs[conv_id]
```

This also makes the function idempotent without the defaultdict fingerprint, which matters once the Protocol surface has more than one impl (e.g., the future `RedisConversationBus` may not use defaultdict).

---

### WR-03: `_event_ts` "+00:00" → "Z" replacement misses naive datetimes

**File:** `services/backend/app/api/admin/ws.py:57-71`
**Issue:** `_event_ts(event)` computes `iso = ts.isoformat()` and replaces "+00:00" with "Z" only when the substring is present. If `ts` is a naive datetime (no tzinfo — possible if a future ConversationEvent type stores `datetime.utcnow()` without tzinfo), `isoformat()` returns `"2026-05-04T14:30:00"` with no "+00:00" — and the function returns it without the trailing "Z". Down the wire, the FE then has to handle ambiguous timestamps inconsistently across event types (some have "Z", some don't).

The events.py module currently uses Pydantic `datetime` fields with no explicit tzinfo coercion — the discriminated-union events accept naive datetimes silently. This works in v1 because PersistRunHooks always passes `datetime.now(UTC)` (Phase 5 D-09), but the type system doesn't enforce it.

**Fix:**
```python
def _event_ts(event) -> str:  # type: ignore[no-untyped-def]
    for attr in ("started_at", "completed_at", "at"):
        ts = getattr(event, attr, None)
        if ts is not None:
            # Force UTC to make the format invariant — D-36 says ISO8601 UTC w/ Z.
            if ts.tzinfo is None:
                ts = ts.replace(tzinfo=UTC)
            else:
                ts = ts.astimezone(UTC)
            return ts.isoformat().replace("+00:00", "Z")
    return _utcnow_iso()
```

---

### WR-04: `agent` filter uses exact equality but `Turn.agent_name` is case-sensitive — `?agent=triageagent` returns nothing

**File:** `services/backend/app/persistence/repos/conversation.py:117-125`
**Issue:** The filter uses `Turn.agent_name == agent` (exact case-sensitive match). The seeded values are PascalCase (`TriageAgent`, `OrderLookupAgent`) — `?agent=triageagent` returns 0 results without indicating "no match because case mismatch". The other admin-side string filter (`user_name`) uses ILIKE for case-insensitive substring match; the `agent` filter is inconsistent. Tests only exercise exact PascalCase (`?agent=OrderLookupAgent`) so this passes the test suite.

**Fix:**
```python
if agent is not None:
    where.append(
        exists().where(
            and_(
                Turn.conversation_id == Conversation.id,
                Turn.org_id == SINGLE_TENANT_ORG_ID,  # cross-fix from BL-01
                func.lower(Turn.agent_name) == agent.lower(),
            )
        )
    )
```

If the contract is "exact match, case-sensitive" (intentional), at minimum document that in the docstring at line 81-86 and the Pydantic Query() docstring on line 39. The test name `test_filter_agent` doesn't pin the case-sensitivity intent.

---

### WR-05: `_avg_msg_per_conv` rounding can produce 0 when source data is integer with `previous_floats` already coerced

**File:** `services/backend/app/persistence/repos/stats.py:223-226`
**Issue:** `_avg_msg_per_conv(turns: float, convs: float) -> float | None` does `round(turns / convs, 2)`. The two arguments come from `conv_count` / `turn_count` which already wrap `float(int(...))` (lines 153, 162). So `_avg_msg_per_conv(3.0, 7.0) = round(0.4285…, 2) = 0.43` — correct. But the upstream `kpi_avg_msg.delta_pct = _delta_pct(cur_avg_msg, prev_avg_msg)` then computes `(0.43 - 0.40) / 0.40 * 100 = 7.5%` against the already-rounded values, double-rounding the final percentage. The rounding error is ≤2dp on the delta_pct, which is acceptable, but the schema documents `delta_pct` as "% change" — applying delta to pre-rounded operands is mathematically wrong (rounds operands, then rounds the percentage), introducing a measurable bias when current/previous are small.

**Fix:** Remove the inner round and let the final `_delta_pct` be the only rounding step:
```python
def _avg_msg_per_conv(turns: float, convs: float) -> float | None:
    if convs == 0:
        return None
    return turns / convs  # let _delta_pct round once at the boundary
```

The KPI display layer can round on the FE side; the wire-level value should be full precision.

---

### WR-06: Tool-call latency queries do NOT filter `Turn.org_id` (defense-in-depth gap)

**File:** `services/backend/app/persistence/repos/stats.py:308-353`
**Issue:** `tc_overall_stmt` and `tc_per_tool_stmt` filter on `ToolCall.org_id == SINGLE_TENANT_ORG_ID` correctly (lines 316, 335) but do NOT join through Turn or filter `Turn.org_id`. Today, ToolCall.org_id is set by PersistRunHooks at write time and matches Turn.org_id, so single-tenant queries are correct. But: (1) the JOIN-less form means a fork that introduces an org_id mismatch between Turn and ToolCall (e.g., a buggy migration or backfill) would leak into the latency stats, and (2) the inconsistency with `agent_stmt` (line 286 — `Turn.org_id` filtered, lines 287-288 also filter `Turn.completed_at IS NOT NULL` + range) is a maintenance trap.

Same gap in `usage_stmt` (lines 357-372) and `dur_stmt` is fine because dur_stmt is on Conversation directly.

**Fix:** Either join through Turn and add `Turn.org_id` to the filter, or add a comment block explaining "ToolCall.org_id is the canonical filter; Turn.org_id is asserted by an FK constraint at write time" — and put a test that exercises the cross-org case to enforce it.

```python
tc_overall_stmt = (
    select(
        func.percentile_cont(0.5)
        .within_group(ToolCall.duration_ms.asc())
        .label("p50"),
        func.percentile_cont(0.95)
        .within_group(ToolCall.duration_ms.asc())
        .label("p95"),
    )
    .join(Turn, ToolCall.turn_id == Turn.id)
    .where(
        ToolCall.org_id == SINGLE_TENANT_ORG_ID,
        Turn.org_id == SINGLE_TENANT_ORG_ID,
        ToolCall.completed_at >= cur_from,
        ToolCall.completed_at < cur_to,
    )
)
```

---

### WR-07: `unused-import` of `Any` in `stats.py`

**File:** `services/backend/app/persistence/repos/stats.py:22`
**Issue:** `from typing import Any, Literal` — `Any` is imported and only used in the inner helper `_to_float(value: Any) -> float | None`. The import is fine, but the static analyzer should not flag it. However, the Pydantic `model_validate({"from": cur_from, "to": cur_to, "granularity": gran})` calls at lines 432, 447 pass a `dict[str, datetime | str]` — the type annotation should be there for clarity. `Any` is not flagged by current ruff config (E, F, I, UP, B) so this isn't a CI failure, but consider passing typed `dict[str, Any]` to make the contract explicit.

This is borderline INFO; flagging WARNING because the file's own docstring (line 16) says "We use the dict-unpack idiom" but the impl uses `model_validate(dict)` — the comment is stale relative to the code.

**Fix:** Rewrite the docstring at lines 13-17 to match the impl, or add explicit type:
```python
range_payload: dict[str, Any] = {"from": cur_from, "to": cur_to, "granularity": gran}
StatsRangeMeta.model_validate(range_payload)
```

---

### WR-08: Test `test_unknown_conv_id_closes_1008` may flake on httpx-ws teardown

**File:** `services/backend/tests/test_admin_ws_conversation.py:177-193`
**Issue:** The test connects with valid auth + unknown conv_id, expects `WebSocketDisconnect` with `code=1008`. The server's `ws.py` lines 107-109 call `await websocket.close(code=1008, reason="unknown conversation")` BEFORE `accept()` — under Starlette's WS protocol, `close()` before `accept()` causes the server to send a 403 HTTP response (NOT a WS close frame). httpx-ws's behavior for `aconnect_ws` against a 403 handshake is implementation-specific; in 0.9.0 it raises `httpx_ws.WebSocketUpgradeError` (NOT `WebSocketDisconnect`) — see https://github.com/frankie567/httpx-ws/blob/v0.9.0/httpx_ws/_api.py.

The test passes today because Starlette's `WebSocket.close()` before `accept()` actually accepts-then-closes (Starlette internally sends accept + close in sequence under ASGI), so httpx-ws does see a WS frame with code=1008 and raises `WebSocketDisconnect`. This is Starlette implementation detail, not RFC behavior; if Starlette changes its WS close-before-accept semantics, all 5 auth-rejection tests + the unknown-conv-id test will break in the same way (close-before-accept becomes 403).

**Fix:** Make the assertion tolerant of either failure mode:
```python
import httpx_ws
async with _ws_test_client() as ac:
    with pytest.raises((WebSocketDisconnect, httpx_ws.WebSocketUpgradeError)) as exc_info:
        async with aconnect_ws(...) as ws:
            await ws.receive_json()
    if isinstance(exc_info.value, WebSocketDisconnect):
        assert exc_info.value.code == 1008
    # If WebSocketUpgradeError, the server sent a 403 instead — also a valid
    # auth-rejection signal under starlette's close-before-accept path.
```

This guards against a Starlette version bump silently turning 1008 into 403.

---

## Other Notes

**Positives observed:**
- BL-01 is the same defect present in three places — a refactoring opportunity exists to extract a `_turn_join_org_filter()` helper that returns the canonical `(Turn.conversation_id == Conversation.id, Turn.org_id == SINGLE_TENANT_ORG_ID)` tuple. Add to the fix.
- The Phase 5 `from_attributes=True` ORM-mode pattern was applied correctly to TurnDetail and ToolCallDetail.
- `validation_alias` use for `args`/`result` is correct — Pydantic v2's one-directional alias gives the documented wire shape (`args`/`result`) while keeping ORM-side reading (`arguments_json`/`result_json`) compatible.
- The Plan 06-06 deviation re: `except asyncio.CancelledError: raise` (Rule 1) is well-documented in code (line 167-172) and is critical for shutdown correctness — not flagged.
- `httpx-ws 0.9.0 EndOfStream` quirk handling in `_is_only_anyio_eos` (test_admin_ws_conversation.py lines 46-67) is well-explained and properly scoped to teardown only.
- D-39 `--workers 1` doc-comment chain (Dockerfile + ws.py docstring + Protocol declaration + protocol test) satisfies SC #5 OR clause cleanly.
- Pitfall #8 (session lifetime) is resolved correctly via `async with sessionmaker()` in ws.py; `snapshot.model_dump(mode="json")` is called AFTER the session closes but works correctly because `snapshot` is a Pydantic model (not an ORM row), so no detached-instance issue.

**Out of scope (informational):**
- The `ConversationBus._subs` defaultdict allows `len(bus._subs.get(...))` introspection from tests but exposes private state — fine for v1 tests.
- The `tools_count_stmt` in `get_full_detail` does NOT join `ToolCall.org_id` (BL-02). Even after BL-02 fix, the query plan benefits from `ix_tool_calls_org_id_id` only if the planner picks it; the migration adds `ix_turns_completed_at` which is good, but a composite `ix_tool_calls_org_id_completed_at` would also pay off in `tc_overall_stmt`. Out of v1 scope (performance, not correctness).
- The `freezegun==1.5.5` pin in pyproject.toml + the runtime test that mocks `asyncio.wait_for` directly (test_ping_after_30s_idle) are functionally equivalent for the heartbeat test; the freezegun dep is unused by the surfaced tests but the docstring claim ("Phase 6 D-38 — deterministic 30s heartbeat test") suggests it WAS intended to be used. This is a stale rationale, not a bug.

---

_Reviewed: 2026-05-04T23:30:00Z_
_Reviewer: Claude (gsd-code-reviewer)_
_Depth: deep_

---

## Resolution

All 12 findings (4 BLOCKER + 8 WARNING) addressed via atomic per-finding commits on master. Full backend test suite remains green (`253 passed, 1 skipped`); no regressions to the 5 phase verification success criteria. Mypy on modified files reports 2 pre-existing `[no-any-return]` errors unchanged by these fixes.

**Fixed:** 2026-05-04T20:38:30Z

| ID | Severity | Commit | Summary |
|----|----------|--------|---------|
| BL-01 | BLOCKER | `c8fbbec` | Add Turn / ToolCall org_id filters to conversation-list aggregate subqueries (turn_count_sq, tool_count_sq, agents_sq) and the 3 has_tool_calls / agent EXISTS filter clauses (ADR 0001). |
| BL-02 | BLOCKER | `2bae69f` | Add Turn / ToolCall org_id filters to `get_full_detail` agg_stmt and tools_count_stmt (ADR 0001). |
| BL-03 | BLOCKER | `0db262a` | Add `AdminUser.org_id == SINGLE_TENANT_ORG_ID` filter to `authenticate_ws` (auth/ws.py) and `get_current_admin` (auth/dependencies.py); AdminUser already has the org_id column shipped by Phase 3 D-08. |
| BL-04 | BLOCKER | `d659d9d` | Replace unescaped `Conversation.user_name.ilike(f"%{user_name}%")` with `icontains(user_name, autoescape=True)` so admin-supplied input is treated as a literal substring, escaping `%`, `_`, and `\\` per LIKE-ESCAPE. |
| WR-01 | WARNING | `94d7adf` | Add structured context (seq, subscriber_count) to WS pump-error log; replace bare `try/except RuntimeError` with `contextlib.suppress(RuntimeError)`. CancelledError handling unchanged (already correct per Plan 06-06 Rule 1). |
| WR-02 | WARNING | `db535b6` | Guard `ConversationBus.unsubscribe` with `self._subs.get(conv_id)` to avoid defaultdict factory firing on never-subscribed input; idempotent and Protocol-friendly. |
| WR-03 | WARNING | `0cac93f` | Coerce naive datetimes to UTC in `_event_ts` before isoformat so D-36's 'ISO8601 UTC w/ Z' wire contract holds regardless of producer tzinfo discipline. |
| WR-04 | WARNING | `0071b36` | Switch `Turn.agent_name == agent` to `func.lower(Turn.agent_name) == agent.lower()` so `?agent=triageagent` finds 'TriageAgent' rows; aligns with sibling user_name's case-insensitive semantics. Still exact-match per D-27. |
| WR-05 | WARNING | `8dd8fa3` | Drop the inner `round(turns/convs, 2)` in `_avg_msg_per_conv`; let `_delta_pct` round once at the schema boundary so the wire-level value stays full precision (avoid double-rounding bias on small operands). |
| WR-06 | WARNING | `f5ac334` | Join `Turn` in `tc_overall_stmt` and `tc_per_tool_stmt` and add `Turn.org_id == SINGLE_TENANT_ORG_ID` for defense-in-depth symmetry with `agent_stmt`. |
| WR-07 | WARNING | `548c045` | Update stats.py construction-note docstring from the "dict-unpack idiom" wording to match the actual `StatsRangeMeta.model_validate({...})` impl (`Any` import is genuinely used by `_to_float`, so left alone). |
| WR-08 | WARNING | `3b81e2b` | Widen `pytest.raises` to `(WebSocketDisconnect, WebSocketUpgradeError)` in `test_unknown_conv_id_closes_1008` so a future Starlette change to close-before-accept (1008 → 403) does not break the test; only assert `.code` on the WebSocketDisconnect branch. |

**Verification:**
- Per-finding: full backend test suite (`253 passed, 1 skipped`) re-run after every commit; zero regressions.
- Static analysis: ruff + mypy on modified files report only pre-existing issues (verified by reverting to pre-fix state at commit `1ca8edf` and reproducing the same errors).
- Phase verification (5 SCs from 06-VERIFICATION.md): unchanged — all assertions in the 22 verification tests still pass.
