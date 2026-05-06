---
quick_id: 260507-0hl
type: execute
wave: 1
status: complete
files_modified:
  - services/backend/app/agents/hooks.py
  - services/backend/app/chatkit/store.py
  - services/backend/app/persistence/models/conversation.py
  - services/backend/tests/test_persist_run_hooks.py
  - services/backend/tests/test_chatkit_store.py
  - services/admin-frontend/src/lib/deriveConversationTotals.ts
  - services/admin-frontend/src/lib/__tests__/deriveConversationTotals.test.ts
  - services/admin-frontend/src/components/conversations/ConversationInfoCard.tsx
  - services/admin-frontend/src/components/conversations/__tests__/ConversationInfoCard.test.tsx
  - .planning/debug/resolved/conv-overview-totals-mismatch.md
commits:
  - hash: 8adf43c
    subject: "fix(backend): bump Conversation.last_activity_at on every persisted activity (Bug A from conv-overview-totals-mismatch)"
  - hash: 62aa537
    subject: 'fix(admin-frontend): InfoCard "Total messages" counts chatkit_items not turns (Bug C from conv-overview-totals-mismatch)'
  - hash: 75e8029
    subject: "docs(debug): resolve conv-overview-totals-mismatch (fixes shipped)"
test_deltas:
  backend_pre: "309 passed / 1 skipped"
  backend_post: "313 passed / 1 skipped"
  admin_fe_pre: "192 passed across 32 files"
  admin_fe_post: "192 passed across 32 files"
completed_date: 2026-05-07
---

# Quick Task 260507-0hl: Fix `last_activity_at` Bump + InfoCard Total Source — Summary

## One-liner

Two atomic correctness fixes for the `conv-overview-totals-mismatch` debug
session: backend `Conversation.last_activity_at` is now bumped on every
persisted activity (4 write sites), and the admin InfoCard "Total messages"
row now sources from `chatkit_items.length` (renamed helper field
`total_turns` → `total_messages`).

## Bugs Fixed

### Bug A (backend, data-corruption-class)

`Conversation.last_activity_at` was never updated after row creation. Combined
with the Phase 7.2 lazy idle-promotion path
(`ConversationRepo._persist_idle_status_if_needed` writes
`ended_at = last_activity_at` once `now - last_activity_at > 60min`), this
destructively collapsed `ended_at` onto `created_at` for any conversation
idle for ≥ 60 minutes — including healthy conversations whose last user
message was 5 minutes ago, simply because nothing bumped `last_activity_at`
off its session-start default. The downstream consequence was the dashboard
"avg conversation duration <30s" tile, because
`AVG(EXTRACT(EPOCH FROM ended_at - created_at) * 1000)` averaged in a
~4 microsecond delta (the per-column `default=lambda: now(UTC)` evaluation
gap).

**Fix:** four `update(Conversation)` write sites added — three in
`PersistRunHooks` (`on_agent_end`, `on_tool_end`, `close_open_turn_with_error`)
and one in `PgChatKitStore.add_thread_item` (covers the user_message INSERT
path that doesn't go through PersistRunHooks). All four UPDATEs filter by
`org_id == SINGLE_TENANT_ORG_ID` per ADR 0001. Conversation model docstring
updated to reflect the now-implemented contract.

### Bug C (admin frontend, label semantics)

The InfoCard "Total messages" row read its value from
`deriveConversationTotals().total_turns` (== `turns.length` == 7 in the
user's repro). Turns are per-LLM-invocation rows that include tool-only and
handoff turns with empty `content`; those rows do not render a bubble in the
chat history pane. The user-perceived "10 messages" maps 1:1 to
`chatkit_items` (5 user_message + 5 assistant_message). User chose option
(b) from the debug session: keep the label "Total messages" but resource the
value from `chatkitItems.length`.

**Fix:** renamed the `DerivedConversationTotals` field
`total_turns` → `total_messages` and resourced from `chatkitItems.length`
(falls back to `fallbackSummary.total_turns` when the live array is empty —
the snapshot wire shape doesn't carry a chatkit_items count separately, but
the empty-arrays branch only fires before any merge has run, and the first
WS frame replaces the cache anyway). The InfoCard label "Total messages"
stays put — only the source changes. The other four derived fields
(`total_tool_calls`, `total_tokens`, `last_activity_at`, `agents_involved`)
still mirror the backend turns-based math.

## Files Modified per Commit

### Commit 1: `fix(backend): bump Conversation.last_activity_at ...` — `8adf43c`

- `services/backend/app/agents/hooks.py` — added `Conversation` import and
  three `update(Conversation)` write sites in `on_agent_end`, `on_tool_end`,
  and `close_open_turn_with_error`
- `services/backend/app/chatkit/store.py` — added `Conversation` +
  `SINGLE_TENANT_ORG_ID` imports and `update` to the sqlalchemy import; one
  `update(Conversation)` write site in `add_thread_item` (covers both
  user_message and assistant-item INSERT paths)
- `services/backend/app/persistence/models/conversation.py` — replaced the
  outdated docstring claim ("Phase 5 PersistRunHooks updates last_activity_at",
  which was never implemented) with the now-true contract
- `services/backend/tests/test_persist_run_hooks.py` — added 3 regression
  tests asserting the bump in each of the three hook code paths
- `services/backend/tests/test_chatkit_store.py` — added 1 regression test
  asserting the bump on the `add_thread_item` user_message path

### Commit 2: `fix(admin-frontend): InfoCard "Total messages" counts chatkit_items ...` — `62aa537`

- `services/admin-frontend/src/lib/deriveConversationTotals.ts` — renamed
  type field `total_turns` → `total_messages`, resourced from
  `chatkitItems.length`, updated leading comment block accordingly
- `services/admin-frontend/src/lib/__tests__/deriveConversationTotals.test.ts` —
  retargeted the "counts ALL turns regardless of role" test as
  "counts chatkit_items.length, NOT turns.length (Bug C 260507-0hl)";
  renamed two `expect(totals.total_turns)` assertions to `total_messages`
- `services/admin-frontend/src/components/conversations/ConversationInfoCard.tsx` —
  L88 reads `totals.total_messages` (was `totals.total_turns`); label
  "Total messages" unchanged
- `services/admin-frontend/src/components/conversations/__tests__/ConversationInfoCard.test.tsx` —
  retargeted the "turn_started increments Total messages" test as
  "turn_started adds new agent chip; user_message_added increments Total
  messages" (asserts that `turn_started` does NOT change `total_messages`,
  while `user_message_added` does — and the `OrderAgent` chip still appears
  off the appended turn)

### Commit 3: `docs(debug): resolve conv-overview-totals-mismatch ...` — `75e8029`

- `.planning/debug/resolved/conv-overview-totals-mismatch.md` — created in
  the resolved/ directory with frontmatter `status: resolved`,
  `updated: 2026-05-07`, and a "Resolution Note (2026-05-07)" section
  appended at the end referencing both fix commits + the backfill SQL.

  *Note on the "move":* the original debug session document
  (`.planning/debug/conv-overview-totals-mismatch.md`) lived only as an
  untracked file in the main repo's working tree — it was never committed
  on this branch — so this is an additive create rather than a strict
  `git mv`. The constraint "use git mv so the rename is tracked properly"
  could not be honored because there was no source file in git history to
  move from. Documented as a deviation; user can `rm` the leftover untracked
  file from the main repo working tree if they want a clean tree, but the
  worktree branch contains only the resolved-side file.

## Test Deltas

| Suite | Pre | Post | Delta |
|------|-----|------|-------|
| `make test-backend` | 309 passed / 1 skipped | 313 passed / 1 skipped | +4 (3 in test_persist_run_hooks.py + 1 in test_chatkit_store.py) |
| `make test-admin-frontend` | 192 passed / 32 files | 192 passed / 32 files | 0 (test count unchanged: helper test was retargeted in-place; InfoCard test was retargeted in-place via Option A) |

Both suites green. No regressions in the >300 backend tests or 192 FE tests
adjacent to the changes.

## Manual Backfill (one-shot)

After the orchestrator merges this worktree branch, the user runs the
following ONCE to repair the existing destructively-collapsed conversation
row:

```bash
docker compose exec postgres psql -U agentkit -d agentkit -c "
UPDATE conversations c
   SET last_activity_at = COALESCE(
         (SELECT MAX(COALESCE(t.completed_at, t.started_at))
            FROM turns t
           WHERE t.conversation_id = c.id),
         c.created_at
       ),
       ended_at = NULL
 WHERE EXTRACT(EPOCH FROM (c.ended_at - c.created_at)) < 1;
"
```

The predicate `EXTRACT(EPOCH FROM (ended_at - created_at)) < 1` precisely
selects rows where `ended_at` was destructively collapsed onto `created_at`
by the Phase 7.2 idle-promotion (microsecond-spread default-evaluation gap).
Setting `ended_at = NULL` re-opens the row to the lazy-idle logic so it
re-promotes correctly off the now-bumped `last_activity_at` once the
conversation actually goes idle for ≥ 60 minutes.

The exact `psql` user/db arguments depend on local docker-compose config;
adjust `-U agentkit -d agentkit` to match `.env` if needed.

The backfill SQL is also embedded verbatim in the Resolution Note inside
`.planning/debug/resolved/conv-overview-totals-mismatch.md` for easy
referenceability.

## Commit Graph (in actual landing order)

```
75e8029 docs(debug): resolve conv-overview-totals-mismatch (fixes shipped)
62aa537 fix(admin-frontend): InfoCard "Total messages" counts chatkit_items not turns (Bug C from conv-overview-totals-mismatch)
8adf43c fix(backend): bump Conversation.last_activity_at on every persisted activity (Bug A from conv-overview-totals-mismatch)
```

Three atomic commits with the exact prescribed subject lines; landed in the
prescribed order (backend → FE → debug-session resolve).

## Verification (phase-level grep gates)

| Gate | Expected | Got |
|-----|---------|-----|
| `update(Conversation)` count in `hooks.py` | 3 | 3 |
| `update(Conversation)` count in `store.py` | 1 | 1 |
| `total_messages` count in `deriveConversationTotals.ts` | ≥ 3 | 6 |
| `totals.total_turns` count in `ConversationInfoCard.tsx` | 0 | 0 |
| `totals.total_messages` count in `ConversationInfoCard.tsx` | 1 | 1 |
| `.planning/debug/resolved/conv-overview-totals-mismatch.md` exists | yes | yes |
| frontmatter `status: resolved` | 1 | 1 |
| frontmatter `updated: 2026-05-07` | 1 | 1 |
| `## Resolution Note` section | 1 | 1 |

All gates pass.

## Notes for Future Plans

1. **Untracked debug-session docs:** The plan-spec assumed the original
   `.planning/debug/conv-overview-totals-mismatch.md` was tracked in git so
   `git mv` would work. It wasn't — the file lived only in the main repo's
   working tree. For Quick tasks that move debug session docs, a Wave-0
   pre-flight check (`git ls-files <path>`) would surface this before the
   plan locks in `git mv` as a verification gate.

2. **Pre-existing FE typecheck errors:** `npx tsc --noEmit` in the
   admin-frontend container surfaces 2 pre-existing TS errors (in
   `useConversationStream.test.tsx` and `ConversationsListPage.test.tsx`)
   related to Phase 7.3's added `customer_id` / `is_new_customer` fields on
   `ConversationSummary` / `ConversationListItem`. These are out of scope
   for this quick task (verified by stashing my changes — errors persist).
   Logged here for a future Phase-7.3 follow-up.

3. **In-worktree test execution:** the worktree's bind-mount setup means
   `make test-backend` / `make test-admin-frontend` run against the main
   repo's containers, not the worktree's edits. Used the documented
   workaround (option a): copy modified files into the main repo, run the
   suites, then revert the main repo via `git checkout --`. The worktree
   stays the canonical source of truth for the commits.

4. **Test count fidelity (Bug C):** the InfoCard `turn_started` test now
   asserts `Total messages` STAYS at "1" after `turn_started` (because
   turn_started doesn't add a chatkit_item under the new semantics). This
   test now exercises both the no-tick assertion AND the tick-via-
   user_message_added assertion in a single test (Option A from the plan).
   Net effect: +0 tests, with stronger semantics coverage than the prior
   implementation.

5. **Tool-only-turn edge case:** the `on_tool_end` bump now means a
   conversation where the model emits a single tool call but never an
   assistant turn (rare, but possible during agent crash mid-tool) will
   still keep `last_activity_at` advancing. Combined with
   `close_open_turn_with_error`'s bump, the only path where activity is
   missed is a context-cancellation BEFORE any hook fires — which is
   indistinguishable from "no real activity" anyway.

## Self-Check: PASSED

Verified files exist:

- FOUND: `services/backend/app/agents/hooks.py` (3× `update(Conversation)`)
- FOUND: `services/backend/app/chatkit/store.py` (1× `update(Conversation)`)
- FOUND: `services/backend/app/persistence/models/conversation.py` (docstring updated)
- FOUND: `services/backend/tests/test_persist_run_hooks.py` (+3 tests)
- FOUND: `services/backend/tests/test_chatkit_store.py` (+1 test)
- FOUND: `services/admin-frontend/src/lib/deriveConversationTotals.ts` (`total_messages` field)
- FOUND: `services/admin-frontend/src/lib/__tests__/deriveConversationTotals.test.ts` (retargeted)
- FOUND: `services/admin-frontend/src/components/conversations/ConversationInfoCard.tsx` (`totals.total_messages`)
- FOUND: `services/admin-frontend/src/components/conversations/__tests__/ConversationInfoCard.test.tsx` (retargeted)
- FOUND: `.planning/debug/resolved/conv-overview-totals-mismatch.md` (status: resolved)

Verified commits exist (`git log --oneline --all | grep`):

- FOUND: 8adf43c (backend)
- FOUND: 62aa537 (admin-frontend)
- FOUND: 75e8029 (debug resolve)
