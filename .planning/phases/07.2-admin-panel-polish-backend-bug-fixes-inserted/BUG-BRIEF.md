# Item 22 — BUG BRIEF: Turn-detail ValueError on conversation 3ce7d3c3-f359-483c-96fa-cd341d9fb402

## Investigation Date

2026-05-06

## Reported Symptom

"Turn failed: ValueError" badge in the admin Conversation Detail `TurnDetailCard` (`services/admin-frontend/src/components/conversations/TurnDetailCard.tsx:62-67`) when inspecting the (only) turn in conversation `3ce7d3c3-f359-483c-96fa-cd341d9fb402`. The badge surfaces the literal value of `Turn.error` for the affected turn row.

## Investigation Method

Direct read-only SQL against the live `agentkit` Postgres instance running in `docker compose` on the developer host (per `<autonomous_execution_note>`); no fixtures, no mocks. Phase 7.1 deployment timestamp cross-referenced from `git log` of `services/backend/app/agents/hooks.py` (the file the bug lived in) — the more honest reference than a calendar date because it pins the actual moment the buggy code stopped running.

### Phase 7.1 D-Gap5 deployment timestamps (UTC)

| Event                                                                            | Commit    | UTC timestamp           |
| -------------------------------------------------------------------------------- | --------- | ----------------------- |
| First hot-fix landed: `try/except` around `Token.reset()` to swallow ValueError  | `8c80dc0` | 2026-05-05 10:53:57 UTC |
| Source-level fix landed: `Token.reset()` replaced with `turn_id_var.set(None)`   | `d2cea72` | 2026-05-05 12:40:06 UTC |

Any turn started_at < `2026-05-05 10:53:57 UTC` ran on the buggy code path that raised `ValueError("Token was created in a different Context")` from `Token.reset()` inside `asyncio.gather` and recorded the error tag `"ValueError"` via `close_open_turn_with_error` (`services/backend/app/agents/hooks.py:491` per RESEARCH §"Item 22").

## Database Findings

Query used:

```sql
SELECT id, conversation_id, role, agent_name, error, started_at, completed_at
FROM turns
WHERE conversation_id = '3ce7d3c3-f359-483c-96fa-cd341d9fb402'
ORDER BY started_at;
```

| turn_id                                | started_at (UTC)                | error      | Pre-7.1 (< 2026-05-05 10:53:57 UTC)? |
| -------------------------------------- | ------------------------------- | ---------- | ------------------------------------ |
| `6b4f22f6-81e1-4c36-8595-08ca22e591b0` | 2026-05-05 10:52:02.242579+00   | ValueError | yes (~1m 55s before fix)             |

**Conversation context** (auxiliary query):

```sql
SELECT id, created_at, last_activity_at, ended_at FROM conversations
WHERE id = '3ce7d3c3-f359-483c-96fa-cd341d9fb402';
```

| created_at (UTC)              | last_activity_at (UTC)        | ended_at (UTC)                |
| ----------------------------- | ----------------------------- | ----------------------------- |
| 2026-05-05 10:51:49.207783+00 | 2026-05-05 10:51:49.207791+00 | 2026-05-05 10:51:49.207791+00 |

Conversation created 13 seconds before the turn's `started_at` and is already `ended_at` populated (consistent with Phase 7.2 D-01/D-02 `_derive_status` lazy-write semantics; orthogonal to this bug).

**Wider sanity check** (all `ValueError` rows in the table):

```sql
SELECT error, COUNT(*) AS n, MIN(started_at), MAX(started_at)
FROM turns WHERE error IS NOT NULL GROUP BY error;
```

| error      | n | first_seen (UTC)                | last_seen (UTC)                 |
| ---------- | - | ------------------------------- | ------------------------------- |
| ValueError | 2 | 2026-05-05 10:52:02.242579+00   | 2026-05-05 10:52:26.815119+00   |

Both of the `ValueError`-tagged rows in the entire DB landed within a 25-second window on 2026-05-05, both **before** the 10:53:57 hot-fix. No `ValueError` tag has been written to `turns.error` since 7.1 shipped. Identical to the Item 22 symptom, the second row is on a different conversation (`9aab3af4-8970-4ad6-a23f-65adcce3227d`) and is also pre-fix residue.

## Root Cause Determination

**A. Residual data — all rows pre-7.1.**

The single `Turn` row on conversation `3ce7d3c3-f359-483c-96fa-cd341d9fb402` started at 2026-05-05 10:52:02 UTC, **115 seconds before** the first D-Gap5 hot-fix (`8c80dc0` at 10:53:57 UTC) and **5944 seconds before** the source-level `set(None)` fix (`d2cea72` at 12:40:06 UTC). The mechanism predicted by RESEARCH §"Item 22" (HIGH-confidence on mechanism) is the unique cause: pre-7.1 `Token.reset()` raised `ValueError("Token was created in a different Context")` when fired inside `asyncio.gather`, and `close_open_turn_with_error` tagged the row `"ValueError"`. Phase 7.1 D-Gap5 (`turn_id_var.set(None)`) eliminates this on fresh runs — confirmed by the existing baseline test (see "Verification Test" below) and by the fact that no `ValueError` tags have appeared in `turns.error` since 7.1 shipped.

The row is the persisted residue of a pre-7.1 Phase-5 demo run. Item 22's "Turn failed: ValueError" badge is the FE faithfully rendering that residue.

## Decision

**A — no code change. Documented expected residue from pre-Phase-7.1 demo data; resolves on next reseed.**

Rationale:
- Mechanism (Token.reset() under asyncio.gather) is gone from the source tree on the current disk state (verified — see "Phase 7.1 D-Gap5 Non-Regression Verification" below).
- Both `ValueError` rows in the entire `turns` table are pre-7.1 by every available timestamp comparison.
- A backfill `UPDATE turns SET error = NULL WHERE error = 'ValueError' AND started_at < '2026-05-05 10:53:57+00'` would mask, not improve, observability — the badge is _by design_ (RESEARCH §"Item 22" line 1197: "the 'Turn failed: ValueError' badge is _by design_ (it's how admins triage broken runs); what's broken is the demo aesthetic"). On the next `make seed` / DB reset the demo screenshots will not include this conversation.
- No 7.2 plan needs to be amended; no 7.2-14-equivalent plan needs to be carved.

Item 22 acceptance for Phase 7.2 = this BUG-BRIEF.md committed + a one-line note in `07.2-VERIFICATION.md` when the phase ships ("Item 22: documented residual demo data per BUG-BRIEF.md; resolves on next reseed").

## Phase 7.1 D-Gap5 Non-Regression Verification

Honest grep counts on the current disk state (per `deferred-items.md` DEF-07.2-04-01 — the literal counts in plan 07.2-01 acceptance and the original Phase 7.1 verification table were authored against an older snapshot; semantic intent is what matters):

```
$ grep -nE 'turn_id_var\.set\(None\)' services/backend/app/agents/hooks.py
342:        turn_id_var.set(None)  # D-20 — clear (Phase 7.1 Gap 5: was Token.reset() try/except)
552:        turn_id_var.set(None)  # D-20 — clear (Phase 7.1 Gap 5: was Token.reset() try/except)
```
→ 2 occurrences (lines 342, 552). Both are at the post-`on_agent_end` clear site and the `close_open_turn_with_error` clear site — the two places D-Gap5 mandates the `set(None)` idiom.

```
$ grep -nE 'turn_id_var\.reset\(|Token\.reset\(' services/backend/app/agents/hooks.py
39:``Token.reset()`` because the Agents SDK's ``final_output_hooks`` runs
342:        turn_id_var.set(None)  # D-20 — clear (Phase 7.1 Gap 5: was Token.reset() try/except)
552:        turn_id_var.set(None)  # D-20 — clear (Phase 7.1 Gap 5: was Token.reset() try/except)
```
→ Zero live `Token.reset()` or `turn_id_var.reset(` invocations. The three matches above are: line 39 = module docstring explaining what was removed; lines 342/552 = comments inside the new `set(None)` calls explaining the historical context. All three are documentation, not executable code paths.

**Conclusion:** Phase 7.1 D-Gap5 is intact on the current disk state. The literal-count discrepancy with plan 07.2-01's `>= 3` acceptance criterion is the same baseline drift documented in `deferred-items.md` DEF-07.2-04-01 — semantic intent (zero `Token.reset()` invocations on the hot path) is satisfied.

## Verification Test

```
$ docker compose exec -T backend uv run pytest \
    tests/test_persist_run_hooks_lifecycle.py::test_runner_lifecycle_no_value_error_on_success -x
============================= test session starts ==============================
collected 1 item
tests/test_persist_run_hooks_lifecycle.py .                              [100%]
======================== 1 passed, 7 warnings in 0.25s =========================
```

Phase 7.1 SC-3's lifecycle integration test (drives a full `Runner.run_streamed` via real `_FakeModel` injection through `monkeypatch` of `AgentFactory.build_triage`, asserts `Turn.error IS NULL` on success) is green on the current disk state. A regression that re-introduced the ValueError mechanism would fail this test. The test is the mechanical defense against the bug coming back.

## Acceptance for Item 22

- [x] BUG-BRIEF.md committed
- [x] If decision = no-change: noted in `07.2-VERIFICATION.md` (deferred — Phase 7.2 verification report is authored at phase end; this BUG-BRIEF.md is the input artifact the verifier will reference)
- [ ] If decision = patch: amended plan filed (N/A — decision is no-change)
- [ ] If decision = new plan: 07.2-14-PLAN.md drafted in Wave 1 (N/A — decision is no-change; 07.2-14-PLAN.md exists for unrelated WS bus-event work, not for Item 22)

## Related Notes

- The `<autonomous_execution_note>` in the spawn prompt explicitly authorised completing this plan autonomously with DB access; the original `checkpoint:human-action` framing assumed `/gsd-debug` would be invoked interactively. With `docker compose exec` available, the entire verification path was executable without human-in-the-loop.
- `deferred-items.md` DEF-07.2-04-01 is the upstream baseline-drift note that explains why the literal grep-count on `turn_id_var.set(None)` is 2 (lines 342, 552) on the current disk state instead of the 3 cited in older docs. This BUG-BRIEF.md re-validates the same fact and reaches the same conclusion: semantic intent satisfied.
