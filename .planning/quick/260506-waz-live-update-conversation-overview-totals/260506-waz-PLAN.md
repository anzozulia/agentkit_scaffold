---
phase: 260506-waz
plan: 01
type: execute
wave: 1
depends_on: []
quick_id: 260506-waz
quick_description: "Live-update Conversation overview totals + date picker hotfix"
files_modified:
  - services/admin-frontend/src/components/conversations/DateRangePicker.tsx
  - services/admin-frontend/src/components/conversations/ConversationInfoCard.tsx
  - services/admin-frontend/src/pages/Conversations/Detail.tsx
  - services/admin-frontend/src/lib/deriveConversationTotals.ts
  - services/admin-frontend/src/lib/__tests__/deriveConversationTotals.test.ts
  - services/admin-frontend/src/components/conversations/__tests__/ConversationInfoCard.test.tsx
autonomous: true
requirements: []
must_haves:
  truths:
    - "Date picker shows ONE visible input (the calendar-icon styled input from `render`), not two"
    - "When a turn_started WS frame arrives, ConversationInfoCard's 'Total messages' increments"
    - "When a turn_completed WS frame arrives, ConversationInfoCard's 'Total tokens' updates to the new sum"
    - "When a tool_call_started WS frame arrives, ConversationInfoCard's 'Total tool calls' increments"
    - "When a turn arrives with a new agent_name, ConversationInfoCard's 'Agents involved' chip list grows"
    - "When any new turn or chatkit_item arrives, ConversationInfoCard's 'Last activity' renders the latest of the live timestamps"
    - "All 5 existing Phase 7.3 tests in ConversationDetailPage.test.tsx still pass"
    - "All 3 existing tests in DateRangePicker.test.tsx still pass"
    - "Full admin Vitest suite remains green (baseline 171 passed)"
    - "Two atomic commits land: date-picker hotfix first, InfoCard live-derivation second"
  artifacts:
    - path: services/admin-frontend/src/lib/deriveConversationTotals.ts
      provides: "Pure helper deriveConversationTotals(turns, chatkitItems, fallbackSummary) returning the 5 derived fields"
      exports: ["deriveConversationTotals", "DerivedConversationTotals"]
    - path: services/admin-frontend/src/lib/__tests__/deriveConversationTotals.test.ts
      provides: "Unit tests for the pure helper covering empty arrays, fallback, additive merge, null-token handling, agent dedup+order"
    - path: services/admin-frontend/src/components/conversations/__tests__/ConversationInfoCard.test.tsx
      provides: "Integration test driving WS frames into the cache via installMockWebSocket and asserting InfoCard rows update"
  key_links:
    - from: "services/admin-frontend/src/components/conversations/ConversationInfoCard.tsx"
      to: "services/admin-frontend/src/lib/deriveConversationTotals.ts"
      via: "import deriveConversationTotals + useMemo wrap keyed on [turns, chatkit_items, conversation.last_activity_at]"
      pattern: "deriveConversationTotals\\("
    - from: "services/admin-frontend/src/pages/Conversations/Detail.tsx"
      to: "services/admin-frontend/src/components/conversations/ConversationInfoCard.tsx"
      via: "Pass turns + chatkit_items props (in addition to conversation summary) at the AnimatePresence overview branch"
      pattern: "ConversationInfoCard"
---

<objective>
Two related admin-frontend bugfixes packaged as ONE quick task with TWO atomic commits.

Purpose:
1. Drop flatpickr's altInput option that rendered a duplicate visible date input next to the custom-rendered input — `DateRangePicker.tsx` is already edited in the working tree; this plan just commits the hotfix as a standalone atomic commit.
2. Make ConversationInfoCard's right-card overview reflect live state. Today the card reads SCALAR snapshot fields (`total_turns`, `total_tool_calls`, `total_tokens`, `last_activity_at`, `agents_involved`) from `ConversationSummary`, which the WS hook never updates — only `turns[]` and `chatkit_items[]` are merged via `mergeFrame`. Result: messages stream live on the left while the right-card overview stays frozen on the snapshot taken at connect time. Fix: derive those 5 fields from the live `turns` + `chatkit_items` arrays at render time.

Output:
- Commit 1: `fix(admin-frontend): drop flatpickr altInput to remove duplicate date input`
- Commit 2: `fix(admin-frontend): derive Conversation overview totals from live arrays`
- New pure helper `deriveConversationTotals` (exported, unit-tested)
- New WS-driven integration test using the existing `installMockWebSocket` harness
- Full admin Vitest suite stays green (baseline 171 passed across 30 files)
</objective>

<execution_context>
@/Users/anzozulia/Desktop/agentkit_scaffold_tech_demo/.claude/get-shit-done/workflows/execute-plan.md
@/Users/anzozulia/Desktop/agentkit_scaffold_tech_demo/.claude/get-shit-done/templates/summary.md
</execution_context>

<context>
@CLAUDE.md
@.planning/STATE.md

@services/admin-frontend/src/hooks/useConversationStream.ts
@services/admin-frontend/src/components/conversations/ConversationInfoCard.tsx
@services/admin-frontend/src/pages/Conversations/Detail.tsx
@services/admin-frontend/src/types/api.ts
@services/admin-frontend/src/test/mockWebSocket.ts
@services/admin-frontend/src/test/renderWithQueryClient.tsx
@services/admin-frontend/src/components/conversations/DateRangePicker.tsx
@services/admin-frontend/src/components/conversations/__tests__/DateRangePicker.test.tsx
@services/admin-frontend/src/pages/Conversations/__tests__/ConversationDetailPage.test.tsx

<interfaces>
<!-- Authoritative types and contracts the executor needs. Do NOT explore the codebase to discover these. -->

From services/admin-frontend/src/types/api.ts:
```typescript
export type ConversationStatus = "active" | "ended";

export type ToolCallDetail = {
  id: string;
  tool_name: string;
  args: Record<string, unknown>;
  result: Record<string, unknown> | null;
  started_at: string;
  completed_at: string;       // non-nullable per types/api.ts (locked shape)
  duration_ms: number;        // non-nullable per types/api.ts
  error: string | null;
};

export type TurnDetail = {
  id: string;
  agent_name: string;
  role: string;                       // "assistant", "user", etc.
  content: string;
  started_at: string;
  completed_at: string | null;
  duration_ms: number | null;
  input_tokens: number | null;
  output_tokens: number | null;
  total_tokens: number | null;
  reasoning_tokens: number | null;
  model: string | null;
  error: string | null;
  tool_calls: ToolCallDetail[];
};

export type ChatKitItemSummary = {
  id: string;
  role: string;
  content: Record<string, unknown>;
  created_at: string;
};

export type ConversationSummary = {
  id: string;
  user_name: string;
  customer_id: string;
  is_new_customer: boolean;
  created_at: string;
  last_activity_at: string;
  ended_at: string | null;
  title: string | null;
  status: ConversationStatus;
  total_turns: number;
  total_tool_calls: number;
  total_input_tokens: number | null;
  total_output_tokens: number | null;
  total_tokens: number | null;
  agents_involved: string[];
};

export type ConversationDetailResponse = {
  conversation: ConversationSummary;
  turns: TurnDetail[];
  chatkit_items: ChatKitItemSummary[];
};
```

From services/admin-frontend/src/test/mockWebSocket.ts (already used by useConversationStream tests):
```typescript
export class MockWebSocket {
  static instances: MockWebSocket[];
  dispatchOpen(): void;
  dispatchMessage(frame: unknown): void;       // JSON.stringify happens internally
  dispatchClose(code?: number, reason?: string): void;
}
export function installMockWebSocket(): void;
export function uninstallMockWebSocket(): void;
export function getLastMockSocket(): MockWebSocket;
```

From services/admin-frontend/src/test/renderWithQueryClient.tsx:
```typescript
// Returns RenderResult & { client: QueryClient } — fresh QueryClient per test.
export function renderWithQueryClient(
  ui: ReactElement,
  opts?: { client?: QueryClient },
): RenderResult & { client: QueryClient };
```

From services/backend/app/persistence/repos/conversation.py — backend semantics for the 5 derived fields (FE derivation MUST mirror these):
```python
# total_turns: count of ALL Turn rows for the conversation (no role filter)
func.count(Turn.id).label("total_turns")

# total_tool_calls: count of ToolCall rows joined to those turns
select(func.count(ToolCall.id))
    .join(Turn, ToolCall.turn_id == Turn.id)
    .where(Turn.conversation_id == conv.id, ...)

# total_tokens: SUM(Turn.total_tokens) coerced to None on the wire when sum is 0/null
total_tokens=int(agg.total_tokens) if agg.total_tokens else None

# agents_involved: DISTINCT Turn.agent_name (SQL set — UNORDERED)
func.array_agg(func.distinct(Turn.agent_name))

# last_activity_at: scalar Conversation.last_activity_at (NOT derived from turns)
last_activity_at=conv.last_activity_at
```
</interfaces>
</context>

<tasks>

<task type="auto">
  <name>Task 1: Commit the date-picker altInput hotfix as an atomic commit</name>
  <files>services/admin-frontend/src/components/conversations/DateRangePicker.tsx</files>
  <action>
Commit the already-edited `services/admin-frontend/src/components/conversations/DateRangePicker.tsx` as a standalone atomic commit BEFORE making any further changes.

Why this is task 1, not bundled into task 2: the existing `DateRangePicker.test.tsx` (3 tests) already passes against the edited file (verified in-session); committing it now keeps the InfoCard work in a clean, focused diff and produces the two atomic commits the user requested.

Steps:
1. `git -C /Users/anzozulia/Desktop/agentkit_scaffold_tech_demo status --short services/admin-frontend/src/components/conversations/DateRangePicker.tsx` — confirm it shows ` M ` (modified-not-staged). If clean, the file was already committed in a prior session; SKIP this task entirely and proceed to Task 2.
2. `git -C /Users/anzozulia/Desktop/agentkit_scaffold_tech_demo diff services/admin-frontend/src/components/conversations/DateRangePicker.tsx` — sanity-check the diff matches the expected change: drop `altInput: true` and `altFormat: "d.m.Y"` from the flatpickr `options` object; preserve the `dateFormat: "Y-m-d"`, `mode: "range"`, `showMonths`, `allowInput: false`, `disableMobile: true` keys; preserve the custom `render` prop. The hotfix comment block in the current file (lines 40-46) should reference "do NOT enable altInput". If the diff also shows unrelated changes (e.g. the file was further edited), STOP and surface to the user.
3. Stage ONLY this one file: `git -C /Users/anzozulia/Desktop/agentkit_scaffold_tech_demo add services/admin-frontend/src/components/conversations/DateRangePicker.tsx`
4. Verify staging is single-file: `git -C /Users/anzozulia/Desktop/agentkit_scaffold_tech_demo diff --cached --name-only` should print exactly `services/admin-frontend/src/components/conversations/DateRangePicker.tsx`.
5. Commit with the exact message below via heredoc:
```
git -C /Users/anzozulia/Desktop/agentkit_scaffold_tech_demo commit -m "$(cat <<'EOF'
fix(admin-frontend): drop flatpickr altInput to remove duplicate date input

flatpickr's altInput option rendered a SECOND visible input alongside
the custom-rendered input from the `render` prop, producing the
duplicate date-field display reported in the conversations filter bar.
The custom calendar-icon input is the single source of display truth;
URL state stays ISO via the onChange handler.

Co-Authored-By: Claude Opus 4.7 (1M context) <noreply@anthropic.com>
EOF
)"
```

Do NOT amend, force-push, or modify any other files in this step. Do NOT push to remote.
  </action>
  <verify>
    <automated>
git -C /Users/anzozulia/Desktop/agentkit_scaffold_tech_demo log -1 --pretty=format:'%s' | grep -q "drop flatpickr altInput" && \
git -C /Users/anzozulia/Desktop/agentkit_scaffold_tech_demo diff HEAD~1 HEAD --name-only | tr -d '\n' | grep -q "^services/admin-frontend/src/components/conversations/DateRangePicker.tsx$" && \
docker compose exec -T admin-frontend npx vitest run src/components/conversations/__tests__/DateRangePicker.test.tsx
    </automated>
  </verify>
  <done>
- HEAD commit subject contains "drop flatpickr altInput"
- HEAD diff touches exactly one file: DateRangePicker.tsx
- Existing 3 DateRangePicker.test.tsx tests still pass
  </done>
</task>

<task type="auto" tdd="true">
  <name>Task 2: Add `deriveConversationTotals` pure helper + unit tests</name>
  <files>
services/admin-frontend/src/lib/deriveConversationTotals.ts
services/admin-frontend/src/lib/__tests__/deriveConversationTotals.test.ts
  </files>
  <behavior>
Pure helper `deriveConversationTotals(turns, chatkitItems, fallbackSummary)` returns the 5 fields ConversationInfoCard reads. Test cases (each is a `it(...)` block in the new test file):

1. **Empty arrays + fallback summary** — when `turns=[]` and `chatkitItems=[]`, the helper returns:
   - `total_turns = fallbackSummary.total_turns` (preserves snapshot when no live data)
   - `total_tool_calls = fallbackSummary.total_tool_calls`
   - `total_tokens = fallbackSummary.total_tokens` (may be null)
   - `last_activity_at = fallbackSummary.last_activity_at`
   - `agents_involved = fallbackSummary.agents_involved` (preserves order)
2. **Counts ALL turns regardless of role** — `turns.length === 3` (e.g. 1 user-role-turn + 2 assistant-role-turns) → `total_turns = 3`. This mirrors the backend `func.count(Turn.id)` (no role filter) confirmed in `services/backend/app/persistence/repos/conversation.py:305`.
3. **Sums tool_calls across turns** — `[{tool_calls:[{},{}]},{tool_calls:[{}]},{tool_calls:[]}]` → `total_tool_calls = 3`.
4. **Sums total_tokens skipping nulls** — `[{total_tokens: 10},{total_tokens: null},{total_tokens: 5}]` → `total_tokens = 15`.
5. **Returns null when no turns produced any tokens** — `turns=[]` AND `fallbackSummary.total_tokens === null` → `total_tokens === null` (preserves the InfoCard "row hides if null" rendering invariant).
6. **Returns null when all turn token fields are null AND no fallback** — `turns=[{total_tokens:null}]`, `fallbackSummary.total_tokens=null` → `total_tokens === null` (sum of zero non-null values is null, NOT 0). This mirrors the backend semantics where `int(agg.total_tokens) if agg.total_tokens else None` maps a 0/null sum to None on the wire.
7. **last_activity_at = max across turns + chatkit_items** — given turns with `started_at`/`completed_at` ISO strings and chatkit_items with `created_at` ISO strings, the helper returns the chronologically-latest ISO string. Use `Date.parse(...)` for comparison; return the original string (do not reformat).
8. **last_activity_at falls back to summary when both arrays empty** — empty turns + empty chatkit_items → returns `fallbackSummary.last_activity_at` verbatim.
9. **agents_involved preserves first-seen order with dedup** — `turns=[{agent_name:"TriageAgent"},{agent_name:"OrderAgent"},{agent_name:"TriageAgent"},{agent_name:"BillingAgent"}]` → `["TriageAgent","OrderAgent","BillingAgent"]`. Insertion-order preservation matters because the backend's `array_agg(distinct ...)` is unordered SQL, but the FE wants stable rendering as turns stream in.
10. **agents_involved with empty turns falls back to summary** — `turns=[]` → returns `fallbackSummary.agents_involved` verbatim (preserves the snapshot order).
11. **A turn's `completed_at: null` is ignored for last_activity_at; `started_at` is still considered** — turn started at T1 with completed_at=null, plus chatkit_item created_at=T0 → last_activity_at = T1.
  </behavior>
  <action>
Create `services/admin-frontend/src/lib/deriveConversationTotals.ts` exporting:

```typescript
import type {
  ChatKitItemSummary,
  ConversationSummary,
  TurnDetail,
} from "../types/api";

export type DerivedConversationTotals = {
  total_turns: number;
  total_tool_calls: number;
  total_tokens: number | null;
  last_activity_at: string;
  agents_involved: string[];
};

/**
 * Derive the 5 ConversationInfoCard scalar fields from the live arrays.
 * Mirrors backend semantics in services/backend/app/persistence/repos/conversation.py:
 *   - total_turns       → COUNT(Turn) — no role filter
 *   - total_tool_calls  → COUNT(ToolCall joined on Turn)
 *   - total_tokens      → SUM(Turn.total_tokens), null when sum is 0 or arrays empty
 *   - last_activity_at  → max(turn.started_at, turn.completed_at, item.created_at), fallback to summary
 *   - agents_involved   → DISTINCT Turn.agent_name (FE preserves first-seen order)
 *
 * When `turns` is empty AND `chatkit_items` is empty, every field falls back to the
 * passed `fallbackSummary` (the REST snapshot). This preserves correctness in
 * pathological replay-before-snapshot scenarios.
 */
export function deriveConversationTotals(
  turns: TurnDetail[],
  chatkitItems: ChatKitItemSummary[],
  fallbackSummary: ConversationSummary,
): DerivedConversationTotals {
  // total_turns — COUNT(*) over all turns (mirrors backend; NO role filter).
  const total_turns =
    turns.length === 0 ? fallbackSummary.total_turns : turns.length;

  // total_tool_calls — sum tool_calls.length across turns.
  const total_tool_calls =
    turns.length === 0
      ? fallbackSummary.total_tool_calls
      : turns.reduce((acc, t) => acc + t.tool_calls.length, 0);

  // total_tokens — sum non-null TurnDetail.total_tokens; null if no contributions.
  let tokensSum = 0;
  let sawAnyToken = false;
  for (const t of turns) {
    if (t.total_tokens !== null) {
      tokensSum += t.total_tokens;
      sawAnyToken = true;
    }
  }
  const total_tokens =
    turns.length === 0
      ? fallbackSummary.total_tokens
      : sawAnyToken
        ? tokensSum
        : null;

  // last_activity_at — max ISO across turns and chatkit_items; fallback to summary.
  let bestIso: string | null = null;
  let bestEpoch = -Infinity;
  const consider = (iso: string | null | undefined) => {
    if (!iso) return;
    const ms = Date.parse(iso);
    if (!Number.isFinite(ms)) return;
    if (ms > bestEpoch) {
      bestEpoch = ms;
      bestIso = iso;
    }
  };
  for (const t of turns) {
    consider(t.started_at);
    consider(t.completed_at);
  }
  for (const it of chatkitItems) {
    consider(it.created_at);
  }
  const last_activity_at = bestIso ?? fallbackSummary.last_activity_at;

  // agents_involved — first-seen order, dedup'd. Empty turns → fallback summary order.
  let agents_involved: string[];
  if (turns.length === 0) {
    agents_involved = fallbackSummary.agents_involved;
  } else {
    const seen = new Set<string>();
    const ordered: string[] = [];
    for (const t of turns) {
      if (!seen.has(t.agent_name)) {
        seen.add(t.agent_name);
        ordered.push(t.agent_name);
      }
    }
    agents_involved = ordered;
  }

  return {
    total_turns,
    total_tool_calls,
    total_tokens,
    last_activity_at,
    agents_involved,
  };
}
```

Then create `services/admin-frontend/src/lib/__tests__/deriveConversationTotals.test.ts` with the 11 cases enumerated in `<behavior>` above. Use `describe("deriveConversationTotals", ...)` + tabular `it(...)` blocks. Build minimal `TurnDetail` / `ChatKitItemSummary` / `ConversationSummary` fixtures inline (do NOT import from the existing test fixtures — keep this test file standalone for fast unit-test iteration). Each fixture only needs the fields the helper reads; spread `... as TurnDetail` casts where convenient to avoid filling every nullable field.

TDD ordering: write the test file FIRST with all 11 it-blocks, run it (RED — module not found / function undefined), then add the helper module above (GREEN), then re-run.
  </action>
  <verify>
    <automated>
docker compose exec -T admin-frontend npx vitest run src/lib/__tests__/deriveConversationTotals.test.ts
    </automated>
  </verify>
  <done>
- New helper file `src/lib/deriveConversationTotals.ts` exists and exports `deriveConversationTotals` + `DerivedConversationTotals`
- New test file `src/lib/__tests__/deriveConversationTotals.test.ts` exists with at minimum 11 `it(...)` blocks covering the cases above
- All new tests pass; nothing else is changed yet (do not stage/commit in this task — Task 4 commits both Task 2 + Task 3 files together)
  </done>
</task>

<task type="auto" tdd="true">
  <name>Task 3: Wire derived totals into ConversationInfoCard + integration test</name>
  <files>
services/admin-frontend/src/components/conversations/ConversationInfoCard.tsx
services/admin-frontend/src/pages/Conversations/Detail.tsx
services/admin-frontend/src/components/conversations/__tests__/ConversationInfoCard.test.tsx
  </files>
  <behavior>
Integration test (`ConversationInfoCard.test.tsx`) drives WS frames into the cache and asserts InfoCard rows update. Test cases:

1. **Initial render shows snapshot values** — fetch returns a `ConversationDetailResponse` with `total_turns=1`, `total_tool_calls=0`, `total_tokens=10`, single agent. After REST resolves, InfoCard shows "1" next to "Total messages", "0" next to "Total tool calls", "10" next to "Total tokens", and "TriageAgent" chip is present.
2. **turn_started increments Total messages** — install MockWebSocket, render the page, dispatch a `snapshot` frame matching the REST response, then dispatch a `turn_started` frame for a NEW turn id with `agent_name="OrderAgent"`. Assert `screen.getByText("Total messages")`'s sibling renders "2" and a new "OrderAgent" chip appears.
3. **turn_completed updates Total tokens** — continuing from #2, dispatch `turn_completed` for the same turn_id with `total_tokens=25, content:"hi"`. Assert "Total tokens" sibling renders "35" (10 + 25, formatted via `toLocaleString()` so allow either "35" or "35"; the helper just calls `(num).toLocaleString()`).
4. **tool_call_started increments Total tool calls** — dispatch a `tool_call_started` frame on the new turn. Assert "Total tool calls" sibling renders "1".
5. **user_message_added updates Last activity** — dispatch a `user_message_added` frame with `created_at` strictly later than every existing timestamp. Assert the rendered "Last activity" cell text changes (use `formatDateTime` from `lib/format` — match a substring derived from the new ISO instead of asserting on the formatted output exactly; or use `findByText` with a matcher that checks the row contains the formatted-date pattern).
6. **Existing 5 Phase 7.3 tests in `ConversationDetailPage.test.tsx` still pass** — verified by Task 4's full-suite run.

InfoCard contract changes:

- New prop shape (Option a from intent): `{ conversation: ConversationSummary, turns: TurnDetail[], chatkitItems: ChatKitItemSummary[] }`.
- Inside the component: `const totals = useMemo(() => deriveConversationTotals(turns, chatkitItems, conversation), [turns, chatkitItems, conversation.last_activity_at])` — keyed on the three inputs that affect the result. `conversation.last_activity_at` is the single representative scalar from `conversation` (the rest of `conversation`'s fields the helper reads — `total_turns`, `total_tool_calls`, `total_tokens`, `agents_involved` — are only consulted when the live arrays are empty, so a stable reference under that case is fine; using just `last_activity_at` keeps the dep array minimal).
- Replace the 5 reads:
  - `String(conversation.total_turns)` → `String(totals.total_turns)`
  - `String(conversation.total_tool_calls)` → `String(totals.total_tool_calls)`
  - `conversation.total_tokens.toLocaleString()` and the `!== null` guard → `totals.total_tokens` and the same `!== null` guard pattern (totals.total_tokens is `number | null`)
  - `formatDateTime(conversation.last_activity_at)` → `formatDateTime(totals.last_activity_at)`
  - `conversation.agents_involved.map(...)` → `totals.agents_involved.map(...)`
- KEEP the snapshot-only reads as-is: `user_name`, `customer_id`, `is_new_customer`, `created_at`, `ended_at`, `status`. These come from the snapshot only and are not affected by live events.

Detail.tsx call-site change: replace the single `conversation={query.data.conversation}` prop with three props from the same `query.data` object:
```tsx
<ConversationInfoCard
  conversation={query.data.conversation}
  turns={query.data.turns}
  chatkitItems={query.data.chatkit_items}
/>
```

The `query.data` reference is stable across renders that don't change the cache, and the `setQueryData` updates from the WS hook produce NEW `turns` / `chatkit_items` array references (mergeFrame returns new arrays), so the `useMemo` recomputes correctly.
  </behavior>
  <action>
TDD ordering for this task: write the integration test FIRST with all 5 it-blocks (RED — current InfoCard reads scalar summary, so the post-WS-frame assertions will fail), then update `ConversationInfoCard.tsx` and `Detail.tsx` to wire derived totals (GREEN), then re-run.

Step A — Create `services/admin-frontend/src/components/conversations/__tests__/ConversationInfoCard.test.tsx`:

Top-of-file imports/setup mirror `ConversationDetailPage.test.tsx`:
```tsx
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { screen, waitFor } from "@testing-library/react";
import { act } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router";
import { renderWithQueryClient } from "../../../test/renderWithQueryClient";
import {
  installMockWebSocket,
  uninstallMockWebSocket,
  getLastMockSocket,
} from "../../../test/mockWebSocket";
import ConversationDetailPage from "../../../pages/Conversations/Detail";
import type { ConversationDetailResponse } from "../../../types/api";
```

Render via `<MemoryRouter initialEntries={["/conversations/c-1"]}><Routes><Route path="/conversations/:id" element={<ConversationDetailPage />} /></Routes></MemoryRouter>` so `useConversationStream` mounts and the test exercises the real wiring (hook → setQueryData → InfoCard re-render).

beforeEach pattern (mirrors existing test file):
```tsx
beforeEach(() => {
  vi.stubGlobal("fetch", vi.fn());
  vi.stubEnv("VITE_BACKEND_URL", "http://localhost:8000");
  try { localStorage.setItem("jwt", "x"); } catch {}
  installMockWebSocket();
});
afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
  try { localStorage.clear(); } catch {}
  uninstallMockWebSocket();
});
```

Helper `makeDetail()` is a copy/paste of the same factory from `ConversationDetailPage.test.tsx` — keep it inline (do NOT extract a shared fixtures module in this quick task).

In each it-block that drives WS frames:
1. Stub `fetch` to resolve the snapshot.
2. Render the page.
3. `await waitFor(() => screen.getByText("Conversation overview"))` — confirms initial render done.
4. `act(() => getLastMockSocket().dispatchOpen())`.
5. `act(() => getLastMockSocket().dispatchMessage({ seq: 1, server_ts: "...", type: "snapshot", data: makeDetail() }))` — replaces cache (D-35).
6. Dispatch the live frame under test inside `act(...)`.
7. `await waitFor(() => expect(...).toBeInTheDocument())` for the asserted change.

For the "Total messages" / "Total tool calls" / "Total tokens" assertions, find the row by `screen.getByText("Total messages")` then `.nextElementSibling` to read the `<dd>`. Or — simpler and less brittle — just assert that the document NOW contains the new value as text and DOES NOT contain the old value: e.g. after a turn_started, `expect(screen.getByText("2")).toBeInTheDocument()` works if "2" is otherwise unique on screen. Inspect the rendered output if collisions happen (token counts could collide; choose distinct fixture values like 10/25/35 to avoid any "1" vs "2" ambiguity in the messages-count row).

For the "Total tokens" check, the InfoCard uses `.toLocaleString()` which under jsdom defaults to the en-US locale; "35" stays "35" but for >999 the comma-grouping varies. Use small fixture values (10/25/35) to keep the assertion stable.

For "Last activity" — `formatDateTime` lives in `services/admin-frontend/src/lib/format.ts`. Either (a) import and call it directly to compute the expected formatted string, or (b) assert that the InfoCard contains the rendered formatted output for the post-event ISO and does NOT contain the formatted snapshot ISO. (a) is cleanest.

Step B — Update `services/admin-frontend/src/components/conversations/ConversationInfoCard.tsx`:

```tsx
import { useMemo, useState } from "react";
import { Copy } from "lucide-react";

import { formatDateTime } from "../../lib/format";
import { deriveConversationTotals } from "../../lib/deriveConversationTotals";
import type {
  ChatKitItemSummary,
  ConversationSummary,
  TurnDetail,
} from "../../types/api";

type Props = {
  conversation: ConversationSummary;
  turns: TurnDetail[];
  chatkitItems: ChatKitItemSummary[];
};

export default function ConversationInfoCard({
  conversation,
  turns,
  chatkitItems,
}: Props) {
  // Live-derive the 5 scalar fields the snapshot's ConversationSummary
  // provides at REST-load time but that the WS hook never updates.
  // Quick task 260506-waz: ConversationSummary scalars (total_turns,
  // total_tool_calls, total_tokens, last_activity_at, agents_involved)
  // come from a one-shot REST snapshot; the WS hook merges into turns +
  // chatkit_items only. Derive at render time so the right-card overview
  // tracks live state. Mirrors backend semantics — see
  // services/backend/app/persistence/repos/conversation.py.get_full_detail.
  const totals = useMemo(
    () => deriveConversationTotals(turns, chatkitItems, conversation),
    [turns, chatkitItems, conversation.last_activity_at],
  );

  return (
    <aside className="rounded-2xl bg-white dark:bg-gray-dark p-6 space-y-4 overflow-y-auto">
      <h2 className="text-base font-semibold leading-tight">
        Conversation overview
      </h2>
      {conversation.is_new_customer && (
        <span className="text-xs rounded-full bg-brand-50 dark:bg-brand-500/10 text-brand-500 px-2 py-0.5 inline-block">
          New customer
        </span>
      )}
      <dl className="space-y-3 text-sm">
        <Row label="User name" value={conversation.user_name} />
        <CustomerIdRow id={conversation.customer_id} />
        <Row
          label="Status"
          value={conversation.status === "active" ? "Active" : "Ended"}
        />
        <Row label="Started at" value={formatDateTime(conversation.created_at)} />
        {conversation.ended_at && (
          <Row label="Ended at" value={formatDateTime(conversation.ended_at)} />
        )}
        <Row label="Last activity" value={formatDateTime(totals.last_activity_at)} />
        <Row label="Total messages" value={String(totals.total_turns)} />
        <Row
          label="Total tool calls"
          value={String(totals.total_tool_calls)}
        />
        {totals.total_tokens !== null && (
          <Row
            label="Total tokens"
            value={totals.total_tokens.toLocaleString()}
          />
        )}
        <div>
          <dt className="text-xs text-gray-500 dark:text-gray-400">Agents involved</dt>
          <dd className="flex flex-wrap gap-1 mt-1">
            {totals.agents_involved.map((a) => (
              <span
                key={a}
                className="text-xs rounded-full bg-brand-50 dark:bg-brand-500/10 text-brand-500 px-2 py-0.5"
              >
                {a}
              </span>
            ))}
          </dd>
        </div>
      </dl>
    </aside>
  );
}
```

(Keep the existing `Row` and `CustomerIdRow` helpers as-is — including the WR-07 clipboard-fallback logic and the aria-live region. Do not touch them.)

Step C — Update `services/admin-frontend/src/pages/Conversations/Detail.tsx`:

Find the `<ConversationInfoCard conversation={query.data.conversation} />` line inside the AnimatePresence overview branch (around line 192 in the current file) and replace with:
```tsx
<ConversationInfoCard
  conversation={query.data.conversation}
  turns={query.data.turns}
  chatkitItems={query.data.chatkit_items}
/>
```

No other changes to Detail.tsx. Do not touch `buildMessages`, `extractItemText`, the right-pane swap logic, or the WS hook invocation.
  </action>
  <verify>
    <automated>
docker compose exec -T admin-frontend npx vitest run src/components/conversations/__tests__/ConversationInfoCard.test.tsx src/pages/Conversations/__tests__/ConversationDetailPage.test.tsx src/lib/__tests__/deriveConversationTotals.test.ts
    </automated>
  </verify>
  <done>
- New `ConversationInfoCard.test.tsx` exists with 5 it-blocks covering snapshot render + 4 live-event-driven updates (turn_started, turn_completed, tool_call_started, user_message_added)
- All 5 new tests pass
- All 5 existing Phase 7.3 tests in `ConversationDetailPage.test.tsx` still pass
- All 11 unit tests in `deriveConversationTotals.test.ts` still pass
- TypeScript compiles cleanly: `docker compose exec -T admin-frontend npx tsc --noEmit` returns 0
  </done>
</task>

<task type="auto">
  <name>Task 4: Run full Vitest suite, verify ≥171 passed, commit Task 2 + Task 3 changes</name>
  <files>
services/admin-frontend/src/lib/deriveConversationTotals.ts
services/admin-frontend/src/lib/__tests__/deriveConversationTotals.test.ts
services/admin-frontend/src/components/conversations/ConversationInfoCard.tsx
services/admin-frontend/src/pages/Conversations/Detail.tsx
services/admin-frontend/src/components/conversations/__tests__/ConversationInfoCard.test.tsx
  </files>
  <action>
Final verification + atomic commit of the InfoCard live-derivation work.

Step 1 — Run the full admin Vitest suite via the canonical Make target:
```
make test-admin-frontend
```
(Equivalent to `docker compose exec -T admin-frontend npm run test`.)

Expected: total passed >= 171 + 5 (new InfoCard tests) + 11 (new helper tests) = at least 187 passed across at least 32 files. If passed < 187, do NOT commit; return failures to user.

Step 2 — Type-check:
```
docker compose exec -T admin-frontend npx tsc --noEmit
```
Must return exit 0. If TS errors surface (e.g. `chatkitItems` prop name typo, or `ChatKitItemSummary` import missing), fix and re-run before commit.

Step 3 — Lint (best-effort; non-blocking):
```
docker compose exec -T admin-frontend npm run lint 2>/dev/null || true
```

Step 4 — Stage exactly the 5 changed files:
```
git -C /Users/anzozulia/Desktop/agentkit_scaffold_tech_demo add \
  services/admin-frontend/src/lib/deriveConversationTotals.ts \
  services/admin-frontend/src/lib/__tests__/deriveConversationTotals.test.ts \
  services/admin-frontend/src/components/conversations/ConversationInfoCard.tsx \
  services/admin-frontend/src/pages/Conversations/Detail.tsx \
  services/admin-frontend/src/components/conversations/__tests__/ConversationInfoCard.test.tsx
```

Step 5 — Confirm staging matches exactly those 5 files (no stray files, no prior unintended edits):
```
git -C /Users/anzozulia/Desktop/agentkit_scaffold_tech_demo diff --cached --name-only
```
Output MUST be exactly the 5 paths above (in any order). If a 6th file appears, STOP and surface to the user.

Step 6 — Commit:
```
git -C /Users/anzozulia/Desktop/agentkit_scaffold_tech_demo commit -m "$(cat <<'EOF'
fix(admin-frontend): derive Conversation overview totals from live arrays

ConversationInfoCard read scalar summary fields (total_turns,
total_tool_calls, total_tokens, last_activity_at, agents_involved) from
the REST snapshot only — the WS hook merges live events into turns and
chatkit_items, so the right-card overview stayed frozen on the snapshot
taken at connect time even as messages streamed in on the left.

Add a pure helper deriveConversationTotals() that mirrors the backend's
get_full_detail aggregation semantics over the live arrays and falls
back to the snapshot summary when the arrays are empty. Wire it into
ConversationInfoCard via useMemo keyed on the live inputs and pass
turns + chatkit_items down from Detail.tsx.

Tests: 11 unit tests for the helper (empty-arrays fallback, all-roles
turn count, null-token handling, agent dedup+order, last_activity_at
max across turns + chatkit_items) and 5 integration tests using the
existing installMockWebSocket harness to drive snapshot, turn_started,
turn_completed, tool_call_started, and user_message_added frames into
the cache and assert InfoCard rows update.

Co-Authored-By: Claude Opus 4.7 (1M context) <noreply@anthropic.com>
EOF
)"
```

Step 7 — Verify commit landed and the working tree is clean:
```
git -C /Users/anzozulia/Desktop/agentkit_scaffold_tech_demo log --oneline -3
git -C /Users/anzozulia/Desktop/agentkit_scaffold_tech_demo status --short
```
Expected: top two log lines are the InfoCard commit (HEAD) and the date-picker commit (HEAD~1). `status --short` is empty for the 5 files in this task. (Other unrelated tracked/untracked files from `git status` at session start — `.claude/`, `PROJECT_KICKOFF.md`, `api_products_maslotom.py`, `.planning/phases/04-chatkit-integration/04-VERIFICATION.md`, `.planning/phases/06-admin-rest-websocket-live-stream/06-PATTERNS.md` — are NOT this task's concern; leave them.)

Do NOT push to remote. Do NOT amend.
  </action>
  <verify>
    <automated>
git -C /Users/anzozulia/Desktop/agentkit_scaffold_tech_demo log -1 --pretty=format:'%s' | grep -q "derive Conversation overview totals from live arrays" && \
git -C /Users/anzozulia/Desktop/agentkit_scaffold_tech_demo log --oneline -2 | head -1 | grep -q "derive Conversation overview totals" && \
git -C /Users/anzozulia/Desktop/agentkit_scaffold_tech_demo log --oneline -2 | tail -1 | grep -q "drop flatpickr altInput" && \
docker compose exec -T admin-frontend npm run test 2>&1 | tail -20 | grep -E "Test Files +[0-9]+ passed.*Tests +(18[7-9]|19[0-9]|2[0-9][0-9]) passed"
    </automated>
  </verify>
  <done>
- Two atomic commits visible at HEAD and HEAD~1 with the exact subjects above
- Full Vitest suite reports >=187 passed (was 171 baseline; +5 InfoCard + +11 helper tests)
- `tsc --noEmit` exits 0
- Working tree clean for the 5 files in this task's scope
- No `git push` performed
  </done>
</task>

</tasks>

<verification>
Phase-level acceptance:
1. `git log --oneline -2` shows two atomic commits in order: HEAD = "fix(admin-frontend): derive Conversation overview totals from live arrays", HEAD~1 = "fix(admin-frontend): drop flatpickr altInput to remove duplicate date input".
2. `docker compose exec -T admin-frontend npm run test` reports >=187 passed across >=32 test files (171 baseline + 5 new InfoCard + 11 new helper).
3. `docker compose exec -T admin-frontend npx tsc --noEmit` exits 0.
4. Manual sanity (optional, user-driven): open admin Conversation Detail in the browser, send a user message in the user FE, watch the right-card "Total messages" / "Total tool calls" / "Total tokens" / "Last activity" / "Agents involved" rows update without a refresh.

Reachability check (goal-backward derivation paths):
- "1 visible date input" → DateRangePicker.tsx no longer passes altInput → flatpickr renders only the custom `render`-prop input → ✓ reachable, already in working tree.
- "Total messages increments on turn_started" → mergeFrame appends to `turns` → setQueryData triggers re-render → InfoCard's useMemo recomputes with new turns.length → Row renders new `String(totals.total_turns)` → ✓ reachable.
- "Total tokens updates on turn_completed" → mergeFrame fills in turn.total_tokens → useMemo recomputes sum → Row renders new `.toLocaleString()` → ✓ reachable.
- "Total tool calls increments on tool_call_started" → mergeFrame appends to turn.tool_calls → useMemo recomputes sum → Row renders → ✓ reachable.
- "New agent chip appears on first turn from new agent" → mergeFrame appends turn with new agent_name → useMemo's first-seen-order Set → chip added → ✓ reachable.
- "Last activity updates on any new event" → mergeFrame produces new turns[] / chatkit_items[] reference → useMemo's last_activity_at recomputes max → Row renders new formatDateTime() → ✓ reachable.
- "5 existing Phase 7.3 tests still pass" → InfoCard's snapshot-only fields (user_name, customer_id, is_new_customer, status, created_at, ended_at) are unchanged → CustomerIdRow + 'New customer' pill logic is untouched → ✓ reachable.
- "3 existing DateRangePicker tests still pass" → already verified in-session before this task → ✓ reachable.
</verification>

<success_criteria>
1. Two atomic commits land in the order specified, on the current `master` branch, with the exact subjects.
2. Full admin Vitest suite is green with >=187 tests passing across >=32 files (was 171 / 30 files).
3. `tsc --noEmit` exits 0 — no type regressions from the new `ConversationInfoCard` prop shape change at the call site in `Detail.tsx`.
4. Manual UAT signal (out-of-band — user reports right-card rows tick live as messages stream): post-merge confirmation by the user.
</success_criteria>

<output>
After completion, create `.planning/quick/260506-waz-live-update-conversation-overview-totals/260506-waz-SUMMARY.md` with:
- Two commit SHAs and subjects
- Test counts before / after (baseline 171 → expected ≥187)
- Files changed (5 + 1 = 6 total: 5 in commit 2, 1 in commit 1)
- Notes on any deviations from this plan (especially if a 6th file ended up needing a touch — e.g. `lib/format.ts` if `formatDateTime` was missing a needed branch; flag in summary)
</output>
