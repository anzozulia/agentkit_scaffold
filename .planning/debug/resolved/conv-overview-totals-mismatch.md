---
slug: conv-overview-totals-mismatch
status: resolved
trigger: |
  DATA_START
  Next up- i see that conversation duration calculation is incorrect. The
  conversation i made (it is one and only in db now) lasted from 23:05
  06.05.2026 to 23:37 06.05.2026. But for some reason in Conversation
  overview it shows that it ended at 23:05 06.05.2026. And on dashboard
  it shows that is lasted <30 s. Also- there are clearly 10 messages i
  see in chat history. But system display that there are only 7. Wtf???
  Debug against objects in DB
  DATA_END
created: 2026-05-07
updated: 2026-05-07
---

# Debug Session: conv-overview-totals-mismatch

## Symptoms

### Expected behavior
- Conversation Overview right-card "Last activity" / "ended_at" shows the
  real last message timestamp (~23:37 06.05.2026)
- Dashboard duration tile shows the real elapsed time (~32 minutes)
- "Total messages" count matches the visible chat history (10 messages)

### Actual behavior
- Conversation Overview right-card shows ended_at == started_at == 23:05
  06.05.2026 (i.e. the conversation appears to have ended at the same
  moment it started)
- Dashboard reports the conversation duration as <30 seconds
- "Total messages" displays 7 even though 10 are visibly rendered in the
  chat history pane

### Error messages
None reported. UI renders cleanly; only the numbers are wrong.

### Timeline
Just observed. There is exactly ONE conversation in the database — the
one the user just walked through. So there are no aggregate /
multi-conversation confounds.

### Reproduction
1. Open the admin panel conversation list at `/conversations`
2. Click the only conversation row
3. Compare the right-card "Conversation overview" totals + Dashboard
   duration tile vs. the chat history pane on the left

## Current Focus

- **hypothesis (CONFIRMED, multi-bug):**
  1. **Bug A (root cause for "ended at == started at" + "duration <30s"):**
     `Conversation.last_activity_at` is NEVER updated after the row is
     created. The model docstring claims "Phase 5 PersistRunHooks updates
     last_activity_at" but no code in the repo does. The Phase 7.2 lazy
     `_persist_idle_status_if_needed` helper then promotes
     `ended_at = last_activity_at` once 60 minutes elapse from the
     creation timestamp — collapsing `ended_at` onto `created_at` for
     every conversation that was idle when admin next loaded it.
  2. **Bug C (root cause for "7 vs 10 messages"):** "Total messages" in
     the InfoCard is sourced from `total_turns = COUNT(turns)` (in both
     the backend snapshot AND the FE-derived helper). Turns are
     per-LLM-invocation rows including tool-only / handoff turns with
     empty `content`. The user-perceived "messages" count corresponds to
     `chatkit_items` (5 user + 5 assistant = 10), NOT turns. Bug C is
     independent of Bug A.
- **next_action:** apply fix per Resolution.fix below
- **test:** observed live state matches DB; backend repo logic verified by
  code-read against actual DB rows
- **expecting:** after fix, last_activity_at advances to the latest
  Turn.completed_at (or chatkit_item.created_at), ended_at no longer
  collapses to created_at on idle, and "Total messages" shows the
  user-perceived count

## Evidence

- timestamp: 2026-05-07 / DB inspect
  query: `SELECT id, created_at, ended_at, last_activity_at FROM conversations;`
  result:
    - id = 51e8842b-836a-41a6-9712-7d51ede3625d
    - created_at       = 2026-05-06 20:05:36.404004+00
    - ended_at         = 2026-05-06 20:05:36.404008+00  ← collapsed onto created_at
    - last_activity_at = 2026-05-06 20:05:36.404008+00  ← never bumped past creation
  conclusion: ended_at and last_activity_at are pinned to creation time
    (the 4µs spread is purely the per-column `default=lambda: now(UTC)`
    being evaluated on different lines). The user's last interaction at
    20:37 UTC produced no `UPDATE` to either column.

- timestamp: 2026-05-07 / DB inspect
  query: `SELECT COUNT(*), MIN(started_at), MAX(completed_at) FROM turns
          WHERE conversation_id = '51e8842b-...';`
  result: count=7, min=20:05:38.194, max=20:37:22.151
  conclusion: there ARE 7 assistant Turn rows; the latest completed_at
    (20:37:22) is the real "last activity" — but it never gets propagated
    to Conversation.last_activity_at. The Δ ≈ 32 min matches user's
    23:05–23:37 window (UTC+3).

- timestamp: 2026-05-07 / DB inspect
  query: `SELECT COUNT(*) FROM chatkit_items WHERE thread_id = '51e8842b-...';`
  result: 10  (5 `user_message` + 5 `assistant_message`)
  conclusion: the user-visible "10 messages" maps 1:1 to chatkit_items.
    The 7 turns include two empty-content TriageAgent rows (tool-call /
    handoff turns that produced no user-visible bubble) — that's why
    `len(turns) = 7` but rendered messages = 10.

- timestamp: 2026-05-07 / code review
  file: services/backend/app/agents/hooks.py (PersistRunHooks)
  finding: NO `UPDATE Conversation` anywhere. on_agent_start,
    on_agent_end, on_tool_start, on_tool_end, on_handoff, and
    close_open_turn_with_error all touch Turn / ToolCall only. The
    Conversation row is never re-written.

- timestamp: 2026-05-07 / code review
  file: services/backend/app/chatkit/store.py
  finding: PgChatKitStore.add_thread_item also does not update
    Conversation.last_activity_at (no `update(Conversation)` matches in
    the chatkit/ package).

- timestamp: 2026-05-07 / code review
  file: services/backend/app/persistence/repos/conversation.py
  finding (idle promotion):
    `_persist_idle_status_if_needed` (lines 64-88) — when admin REST/WS
    next reads the conversation AND `now - last_activity_at > 60min`,
    it executes
      `UPDATE conversations SET ended_at = last_activity_at`
    Because last_activity_at is stuck at created_at, this collapses
    `ended_at == created_at`. This is the LAST writer; it's not itself
    a bug — it correctly implements D-01/D-02 — but it amplifies Bug A
    into a visible "ended at the moment it started" symptom.

- timestamp: 2026-05-07 / code review
  file: services/backend/app/persistence/repos/conversation.py:304-314
  finding (Total messages source):
    `agg.total_turns = func.count(Turn.id)` is what the REST endpoint
    returns as `ConversationSummary.total_turns`. The FE-derived helper
    `deriveConversationTotals` mirrors this — `total_turns = turns.length`.
    Both produce 7. The InfoCard label is "Total messages" but the value
    is "Total assistant turns" — semantic mismatch with the chat history
    pane which renders chatkit_items.

- timestamp: 2026-05-07 / code review
  file: services/backend/app/persistence/repos/stats.py:355-373
  finding (Dashboard duration <30s):
    `avg_conv_duration_ms = AVG(EXTRACT(EPOCH FROM ended_at - created_at)*1000)`
    With the only conversation having `ended_at - created_at = 4µs`,
    the average is essentially 0 ms → "<30s" tile. Pure downstream
    consequence of Bug A.

## Eliminated

- Frontend cache-staleness was NOT the root cause. The 260506-waz
  FE-derivation is functioning correctly — `last_activity_at` shown in
  the right-card IS the FE-derived value (max over Turn timestamps), so
  that field probably DOES show 23:37 correctly today. The user's
  "ended at 23:05" complaint targets the **Ended at** row, which uses
  `conversation.ended_at` directly — and that was destructively written
  by the Phase 7.2 idle-promotion path on top of a never-updated
  `last_activity_at`.
- Dashboard "<30s" is NOT an issue with the SUM/AVG SQL — the SQL is
  correct given its inputs. The inputs are wrong because of Bug A.
- "7 vs 10" is NOT a turns query bug. The query correctly counts 7
  turns. The label "Total messages" is the wrong contract for the value
  shown.

## Resolution

### root_cause

Two independent bugs:

**Bug A (high impact, data corruption):** `Conversation.last_activity_at`
is never updated. The Conversation model docstring promises "Phase 5
PersistRunHooks updates last_activity_at" but no PersistRunHooks method
issues an `UPDATE conversations SET last_activity_at = ...`. Combined
with the Phase 7.2 lazy idle-promotion (`ended_at = last_activity_at`
after 60 minutes idle), this DESTRUCTIVELY collapses `ended_at` onto
`created_at` for every conversation idle for ≥ 60 minutes — including
fully-active conversations whose last message was 5 minutes ago, simply
because nothing bumped last_activity_at off its session-start default.
Since the wrong `ended_at` is now persisted, the Dashboard
`avg_conv_duration_ms = AVG(ended_at - created_at)` returns ~0 ms,
producing the "duration <30s" tile.

**Bug C (label vs. value):** The InfoCard "Total messages" row reads
`total_turns = COUNT(turns)`, but turns are per-LLM-invocation rows that
INCLUDE handoff/tool-only turns with empty `content`. The user-visible
chat-history count corresponds to `chatkit_items` (which is what the
left-pane renders). 7 turns vs 10 chatkit_items differ by exactly the
two empty-content TriageAgent handoff turns plus the 5 user-side
`user_message` items that never produce a Turn row.

### fix

**Fix Bug A** (correct surface = backend):

1. In `services/backend/app/agents/hooks.py`, add a Conversation
   `UPDATE` to `PersistRunHooks.on_agent_end` and to
   `close_open_turn_with_error`, setting
   `Conversation.last_activity_at = completed_at`. Also do this in
   `on_tool_end` (so a tool call with no subsequent assistant message
   still bumps activity). Filter by `Conversation.org_id ==
   SINGLE_TENANT_ORG_ID` per ADR 0001.

   Concretely: after the `update(Turn).where(Turn.id == ...)` block in
   `on_agent_end`, add:

     await self._ctx.db_session.execute(
         update(Conversation)
         .where(
             Conversation.id == self._ctx.user_session.conversation_id,
             Conversation.org_id == SINGLE_TENANT_ORG_ID,
         )
         .values(last_activity_at=completed_at)
     )

   And the equivalent at the end of `on_tool_end` using its
   `completed_at`, and inside `close_open_turn_with_error` using its
   `completed_at`.

2. In `services/backend/app/chatkit/store.py`, in
   `add_thread_item` (the only Store write path per ARCHITECTURE), also
   bump `Conversation.last_activity_at = item.created_at` for the same
   reason — user_message items don't go through PersistRunHooks but
   they DO represent activity. Without this, a conversation where the
   user typed but the model never replied (eg. a websocket failure
   mid-stream) would still appear idle.

3. **Backfill the existing one corrupt row** so the user can verify the
   fix without starting a new conversation:

       UPDATE conversations
          SET last_activity_at = (
                SELECT MAX(coalesce(t.completed_at, t.started_at))
                  FROM turns t
                 WHERE t.conversation_id = conversations.id
              ),
              ended_at = NULL
        WHERE id = '51e8842b-836a-41a6-9712-7d51ede3625d';

   (Setting ended_at = NULL re-opens the row to the lazy-idle logic so
   it'll re-promote correctly off the now-bumped last_activity_at when
   the conversation actually goes idle 60 minutes later.)

**Fix Bug C** (correct surface = label semantics):

Two reasonable choices; recommend (a) — it changes only the user-facing
label, no schema migration:

(a) Rename the InfoCard "Total messages" label to "Total assistant
    turns" (or "Total turns") in
    `services/admin-frontend/src/components/conversations/ConversationInfoCard.tsx`
    line 88, so the field name matches the value being shown. This
    keeps the existing wire field and is a one-line change.

(b) Change the value to `chatkit_items.length` (user + assistant
    bubbles) in `deriveConversationTotals.ts` and add the matching
    backend snapshot field — semantically what the user expected, but
    requires a wire-shape change, a backend SQL change, and a backfill.

Recommend (a) for v1; (b) is a follow-up if "messages" rather than
"turns" is the canonical product surface.

### verification

After fix:
- Trigger a new conversation that spans ≥ 2 minutes.
- DB: `SELECT created_at, last_activity_at, ended_at FROM conversations
       WHERE id = ...;` — last_activity_at MUST advance with each
  assistant turn (and each user_message); ended_at MUST stay NULL
  until 60+ minutes idle.
- Admin Conversation Overview: "Last activity" = real last turn time;
  "Ended at" only renders after idle.
- Dashboard duration KPI: rises to actual duration (e.g. ~32 min for
  the existing backfilled row once it's re-promoted).
- "Total messages" / "Total assistant turns" label matches its value.

### specialist_hint

python

## Resolution Note (2026-05-07)

Both bugs shipped via quick task `260507-0hl-fix-last-activity-at-bump-infocard-total`:

- **Bug A** — `fix(backend): bump Conversation.last_activity_at on every persisted activity (Bug A from conv-overview-totals-mismatch)`
  PersistRunHooks now UPDATEs `Conversation.last_activity_at` in `on_agent_end`,
  `on_tool_end`, and `close_open_turn_with_error`. PgChatKitStore.add_thread_item
  also issues the same UPDATE so user-message INSERTs (which don't go through
  PersistRunHooks) bump the column. The Phase 7.2 lazy idle-promotion
  (`_persist_idle_status_if_needed`) now sees a correctly-bumped
  `last_activity_at` for healthy conversations and no longer collapses
  `ended_at` onto `created_at`.

  Backfill (one-shot, run by user via
  `docker compose exec postgres psql ...`):
  ```sql
  UPDATE conversations c
     SET last_activity_at = COALESCE(
           (SELECT MAX(COALESCE(t.completed_at, t.started_at))
              FROM turns t
             WHERE t.conversation_id = c.id),
           c.created_at
         ),
         ended_at = NULL
   WHERE EXTRACT(EPOCH FROM (c.ended_at - c.created_at)) < 1;
  ```

- **Bug C** — `fix(admin-frontend): InfoCard "Total messages" counts chatkit_items not turns (Bug C from conv-overview-totals-mismatch)`
  `deriveConversationTotals` now returns `total_messages` (renamed from
  `total_turns`), sourced from `chatkitItems.length`. The InfoCard label stays
  "Total messages" and now reads `totals.total_messages`. The other 4 derived
  fields (total_tool_calls, total_tokens, last_activity_at, agents_involved)
  still mirror the backend turns-based math.

Verification:
- Backend full suite: 313 passed / 1 skipped (was 309 / 1 — +4 new regression tests).
- Admin FE full suite: 192 passed across 32 files (unchanged).
- User-side: starting a new conversation, walking through ≥ 2 messages, then
  inspecting the admin Conversation Detail page should now show
  Last activity = real last turn time, "Total messages" = chatkit-items count
  matching the chat history pane, and (after 60+ min idle) "Ended at" =
  last_activity_at NOT created_at.
