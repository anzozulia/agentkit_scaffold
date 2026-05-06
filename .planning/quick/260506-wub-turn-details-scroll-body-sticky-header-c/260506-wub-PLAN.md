---
phase: quick-260506-wub
plan: 01
type: execute
wave: 1
depends_on: []
files_modified:
  - services/admin-frontend/src/components/conversations/TurnDetailCard.tsx
  - services/admin-frontend/src/pages/Conversations/__tests__/ConversationDetailPage.test.tsx
autonomous: true
requirements:
  - QUICK-260506-WUB-01  # Sticky header + scrollable body in TurnDetailCard
  - QUICK-260506-WUB-02  # Replace ArrowLeft with X (close cross) + aria-label rename
  - QUICK-260506-WUB-03  # Format started_at / completed_at via formatDateTime
must_haves:
  truths:
    - "Right-card header (close button + 'Turn details' heading) stays visible at the top of the aside when the body content (e.g. a search_products tool result with ~132 products of JSON) is scrolled."
    - "Header background is opaque so scrolled content does not bleed through it."
    - "Close button renders the lucide X icon (not ArrowLeft) with aria-label 'Close turn details', and clicking it still triggers onBack (returning the right pane to ConversationInfoCard)."
    - "'Started at' row shows turn.started_at formatted as 'HH:mm dd.MM.yyyy' (matches ConversationInfoCard's last_activity_at format)."
    - "'Completed at' row shows turn.completed_at formatted as 'HH:mm dd.MM.yyyy' when completed_at is present."
    - "All 13 existing ConversationDetailPage.test.tsx tests + all ConversationInfoCard.test.tsx tests still pass; full suite remains at 187+ passed."
  artifacts:
    - path: services/admin-frontend/src/components/conversations/TurnDetailCard.tsx
      provides: "Restructured TurnDetailCard: flex-column aside with sticky/non-scrolling header and scrollable body; X close icon; formatted dates"
      contains: "X, formatDateTime, flex flex-col h-full, flex-shrink-0, flex-1 overflow-y-auto"
    - path: services/admin-frontend/src/pages/Conversations/__tests__/ConversationDetailPage.test.tsx
      provides: "Updated tests covering close-button aria-label + date-format assertion + sticky/flex-column structural assertion"
      contains: "Close turn details, formatDateTime"
  key_links:
    - from: services/admin-frontend/src/components/conversations/TurnDetailCard.tsx
      to: services/admin-frontend/src/lib/format.ts
      via: "formatDateTime import (extends existing formatDuration import on line 14)"
      pattern: "formatDateTime"
    - from: services/admin-frontend/src/components/conversations/TurnDetailCard.tsx
      to: lucide-react
      via: "X icon import (replaces ArrowLeft import on line 12)"
      pattern: "import \\{ X \\}"
    - from: services/admin-frontend/src/pages/Conversations/Detail.tsx
      to: services/admin-frontend/src/components/conversations/TurnDetailCard.tsx
      via: "motion.div wrapper passes className='h-full' (line 190/206 in Detail.tsx) — TurnDetailCard's outer aside MUST consume this h-full so the flex-column body scrolls within bounded height"
      pattern: "h-full"
---

<objective>
Three coupled UX fixes to the right-card "Turn details" view in the admin Conversation Detail page, shipped as ONE atomic commit:

1. Make the body scrollable while keeping the header (close button + "Turn details" heading) pinned at the top.
2. Replace the left-arrow back icon with an X close cross.
3. Format `turn.started_at` and `turn.completed_at` as human-readable dates ("HH:mm dd.MM.yyyy") via the existing `formatDateTime` helper.

Purpose: Fix a real UX bug — when a tool call result is large (e.g. `search_products` returns ~132 products of JSON), the user scrolls down inside the right card and loses access to the close button. The X icon also better matches the "close detail view" semantic than the back arrow.

Output: One commit modifying TurnDetailCard.tsx + ConversationDetailPage.test.tsx, with the existing 187-test baseline preserved.
</objective>

<execution_context>
@/Users/anzozulia/Desktop/agentkit_scaffold_tech_demo/.claude/get-shit-done/workflows/execute-plan.md
@/Users/anzozulia/Desktop/agentkit_scaffold_tech_demo/.claude/get-shit-done/templates/summary.md
</execution_context>

<context>
@.planning/STATE.md
@CLAUDE.md

# Source files (READ ONCE — extract everything needed in a single pass; do NOT re-read)
@services/admin-frontend/src/components/conversations/TurnDetailCard.tsx
@services/admin-frontend/src/lib/format.ts
@services/admin-frontend/src/pages/Conversations/Detail.tsx
@services/admin-frontend/src/pages/Conversations/__tests__/ConversationDetailPage.test.tsx

# Reference (sibling — same wrapper shape, demonstrates current formatDateTime usage; do NOT modify in this task)
@services/admin-frontend/src/components/conversations/ConversationInfoCard.tsx

<interfaces>
<!-- Key contracts the executor needs. Extracted from the codebase so no exploration is required. -->

From services/admin-frontend/src/lib/format.ts:
```typescript
export function formatDateTime(iso: string): string;  // returns "HH:mm dd.MM.yyyy"
export function formatDuration(ms: number): string;
```

From services/admin-frontend/src/components/conversations/TurnDetailCard.tsx (current):
```typescript
type Props = { turn: TurnDetail; onBack: () => void };
export default function TurnDetailCard({ turn, onBack }: Props): JSX.Element;
```

From services/admin-frontend/src/pages/Conversations/Detail.tsx — TurnDetailCard's parent wrapper:
```tsx
<motion.div
  key={`turn-${turn.id}`}
  initial={{ x: 24, opacity: 0 }}
  animate={{ x: 0, opacity: 1 }}
  exit={{ opacity: 0 }}
  transition={{ duration: 0.2, ease: "easeOut" }}
  className="h-full"  // <-- bounded height parent; aside MUST use h-full to inherit it
>
  <TurnDetailCard turn={turn} onBack={() => setRightPane({ type: "overview" })} />
</motion.div>
```

The grid cell containing this motion.div is `flex-1 min-h-0` inside a `h-[calc(100dvh-7rem)] overflow-hidden` page wrapper, so `h-full` on the aside resolves to a concrete pixel height. This is what makes `flex flex-col h-full` + `flex-1 overflow-y-auto` body work cleanly without a hacky `sticky` + negative-margin combo.

From services/admin-frontend/src/components/conversations/ConversationInfoCard.tsx (sibling — same wrapper shape, demonstrating current formatDateTime usage; we are NOT modifying this in this task):
```tsx
import { formatDateTime } from "../../lib/format";
// ...
<Row label="Started at" value={formatDateTime(conversation.created_at)} />
<Row label="Last activity" value={formatDateTime(totals.last_activity_at)} />
```
This is the format produced by `formatDateTime` (e.g. "10:00 04.05.2026") and is the EXACT format that the new "Started at" / "Completed at" rows in TurnDetailCard must produce — same regex pattern in tests.
</interfaces>
</context>

<tasks>

<task type="auto" tdd="true">
  <name>Task 1: Restructure TurnDetailCard (sticky header + flex-column body) + swap ArrowLeft to X + format dates + update tests</name>
  <files>
    services/admin-frontend/src/components/conversations/TurnDetailCard.tsx
    services/admin-frontend/src/pages/Conversations/__tests__/ConversationDetailPage.test.tsx
  </files>
  <behavior>
    Tests to update / add in ConversationDetailPage.test.tsx (the existing file — keep all current tests passing; only modify the two back-arrow assertions and add three new ones):

    EXISTING tests that must be UPDATED (the back-button aria-label changed):
    - Test "clicking AI bubble swaps right pane to TurnDetailCard" (current line ~148): change the assertion from
        `screen.getByRole("button", { name: "Back to conversation overview" })` to
        `screen.getByRole("button", { name: /close turn details/i })`.
    - Test "back arrow returns to ConversationInfoCard overview" (current line ~165): rename the test to "close cross returns to ConversationInfoCard overview" and update both `getByRole` lookups (used for both assertion and the click target) to `{ name: /close turn details/i }`.

    NEW tests to add at the end of the existing `describe("ConversationDetailPage", ...)` block (after the Phase 7.3 D-17/D-18 tests):

    - Test "TurnDetailCard 'Started at' row renders the formatted date" — click an AI bubble; assert the row labelled "Started at" displays a value matching the formatDateTime regex `/^\d{2}:\d{2} \d{2}\.\d{2}\.\d{4}$/`. (TZ-safe: same regex pattern that formatDateTime produces; do NOT hardcode a specific time string since CI TZ may differ.)
      Implementation hint: locate the row by `screen.getByText("Started at")`, then read the sibling `dd` (e.g. via `.parentElement?.querySelector("dd")` or `closest("div")?.querySelector("dd")`). Assert its textContent matches the regex.

    - Test "TurnDetailCard 'Completed at' row renders the formatted date when present" — click an AI bubble; assert the row labelled "Completed at" exists and its `dd` value matches the same `/^\d{2}:\d{2} \d{2}\.\d{2}\.\d{4}$/` regex. The default fixture sets `completed_at: "2026-05-04T10:00:02Z"` so the row must render.

    - Test "TurnDetailCard header is structurally sticky/pinned (flex-column layout)" — click an AI bubble; assert the close button's nearest ancestor matching either of these has the expected class signature:
        (a) the close button + "Turn details" heading share an ancestor with class `flex-shrink-0` (the header chrome), AND
        (b) that ancestor has a sibling element with class `overflow-y-auto` AND class `flex-1` (the scrollable body).
      Concrete approach: `const closeBtn = screen.getByRole("button", { name: /close turn details/i }); const header = closeBtn.closest("[class*='flex-shrink-0']"); expect(header).not.toBeNull(); const body = header?.nextElementSibling; expect(body?.className).toMatch(/overflow-y-auto/); expect(body?.className).toMatch(/flex-1/);`. This is a structural assertion (not a screenshot) — verifies the architectural fix without coupling to specific Tailwind class values beyond `flex-shrink-0` / `flex-1` / `overflow-y-auto`.

    All 5 Phase 7.3 D-17/D-18 tests (Customer-ID row, prefix, tooltip, Copy button, New customer pill present/absent) MUST remain untouched and passing. Per-test fixture changes outside these surgical edits are forbidden.
  </behavior>
  <action>
Implement TWO edits as ONE atomic unit (single commit):

═══════════════════════════════════════════════════════════════════════
EDIT A — services/admin-frontend/src/components/conversations/TurnDetailCard.tsx (full file rewrite)
═══════════════════════════════════════════════════════════════════════

Replace the entire current file contents with the following. The structural changes are:

1. **Imports (line 12 + 14):**
   - Change `import { ArrowLeft } from "lucide-react";` → `import { X } from "lucide-react";`
   - Change `import { formatDuration } from "../../lib/format";` → `import { formatDateTime, formatDuration } from "../../lib/format";`

2. **Module docstring (lines 1-10):** Update the comment to reflect:
   - Header is now sticky-pinned at the top of a flex-column aside with `flex-shrink-0`; body scrolls underneath via `flex-1 overflow-y-auto`.
   - Close button uses `lucide:X` (not `ArrowLeft`) with aria-label "Close turn details" — semantically matches the "X closes the detail view → returns to overview" UX. Touch target ≥ 44px preserved via `min-w-11 min-h-11`.
   - `started_at` / `completed_at` formatted via `formatDateTime` (matches ConversationInfoCard's date display format `HH:mm dd.MM.yyyy`).
   - Quick task `260506-wub` reference for traceability.

3. **Aside structure rewrite:** Convert the single-element aside into a flex-column with TWO children:
   - `<aside className="rounded-2xl bg-white dark:bg-gray-dark flex flex-col h-full overflow-hidden">` — `h-full` consumes the parent motion.div's bounded height (Detail.tsx wraps with `className="h-full"`); `overflow-hidden` ensures the rounded corners clip the inner scroll.
   - Child 1 (header chrome): `<div className="flex items-center gap-3 flex-shrink-0 px-6 pt-6 pb-3 border-b border-gray-100 dark:border-gray-800 bg-white dark:bg-gray-dark">` — contains the close button + heading. `flex-shrink-0` prevents it from collapsing under content pressure; `border-b` gives visual separation from the scrolling body; `bg-*` keeps it opaque (header bg matches card bg, no bleed-through).
   - Child 2 (scrollable body): `<div className="flex-1 overflow-y-auto px-6 pt-4 pb-6 space-y-4">` — contains the `<dl>` metadata rows + error block + tool calls list. `flex-1` makes it consume remaining height; `overflow-y-auto` is the scroll container; padding restored inside (since aside no longer has p-6).

4. **Close button (was lines 23-30):**
   - Replace `aria-label="Back to conversation overview"` → `aria-label="Close turn details"`
   - Replace `<ArrowLeft className="w-5 h-5 text-brand-500" aria-hidden />` → `<X className="w-5 h-5 text-brand-500" aria-hidden />`
   - Keep all other classes (`min-w-11 min-h-11`, `inline-flex items-center justify-center`, `rounded-lg hover:bg-gray-50 dark:hover:bg-gray-800 transition-colors`, `type="button"`, `onClick={onBack}`).

5. **Date row values (was lines 36-39):**
   - `<Row label="Started at" value={turn.started_at} />` → `<Row label="Started at" value={formatDateTime(turn.started_at)} />`
   - `<Row label="Completed at" value={turn.completed_at} />` → `<Row label="Completed at" value={formatDateTime(turn.completed_at)} />` (keep the existing `{turn.completed_at && (...)}` conditional wrapper — `formatDateTime` is only invoked when completed_at is non-null).

6. **Row helper (lines 86-93):** Unchanged — keep the `Row` function as-is.

Final file should look approximately like (write this verbatim, but feel free to refine the docstring wording):

```tsx
// services/admin-frontend/src/components/conversations/TurnDetailCard.tsx
//
// D-09 right-pane swap target. Renders after the user clicks an AI
// message bubble in ChatHistoryCard.
//
// Layout (quick task 260506-wub):
//   The aside is a flex-column with `h-full` (consumes the bounded
//   height set on the motion.div wrapper in Detail.tsx). The header
//   chrome — close button + "Turn details" heading — is a
//   `flex-shrink-0` row that stays pinned at the top. The body
//   (metadata rows, error block, tool calls list) lives in a
//   `flex-1 overflow-y-auto` sibling and scrolls underneath. The
//   header bg matches the card bg so scrolling content does not
//   bleed through. This solves the "lose the close button when a
//   large tool result (e.g. search_products ~132 products of JSON)
//   pushes the header off-screen" UX bug.
//
// Close action (quick task 260506-wub):
//   Header carries an icon-only `lucide:X` close button with
//   aria-label "Close turn details". onBack still hands control back
//   to ConversationInfoCard (the right-pane overview). Touch target
//   ≥ 44px via min-w-11 min-h-11 — UI-SPEC accessibility.
//
// Date formatting (quick task 260506-wub):
//   started_at / completed_at rendered via formatDateTime
//   ("HH:mm dd.MM.yyyy"), matching ConversationInfoCard.

import { X } from "lucide-react";
import ToolCallCard from "./ToolCallCard";
import { formatDateTime, formatDuration } from "../../lib/format";
import type { TurnDetail } from "../../types/api";

type Props = { turn: TurnDetail; onBack: () => void };

export default function TurnDetailCard({ turn, onBack }: Props) {
  return (
    <aside className="rounded-2xl bg-white dark:bg-gray-dark flex flex-col h-full overflow-hidden">
      <div className="flex items-center gap-3 flex-shrink-0 px-6 pt-6 pb-3 border-b border-gray-100 dark:border-gray-800 bg-white dark:bg-gray-dark">
        <button
          type="button"
          onClick={onBack}
          aria-label="Close turn details"
          className="inline-flex items-center justify-center min-w-11 min-h-11 rounded-lg hover:bg-gray-50 dark:hover:bg-gray-800 transition-colors"
        >
          <X className="w-5 h-5 text-brand-500" aria-hidden />
        </button>
        <h2 className="text-base font-semibold leading-tight">Turn details</h2>
      </div>
      <div className="flex-1 overflow-y-auto px-6 pt-4 pb-6 space-y-4">
        <dl className="space-y-2 text-sm">
          <Row label="Agent" value={turn.agent_name} />
          {turn.model && <Row label="Model" value={turn.model} />}
          <Row label="Started at" value={formatDateTime(turn.started_at)} />
          {turn.completed_at && (
            <Row label="Completed at" value={formatDateTime(turn.completed_at)} />
          )}
          {turn.duration_ms !== null && (
            <Row label="Duration" value={formatDuration(turn.duration_ms)} />
          )}
          {turn.input_tokens !== null && (
            <Row
              label="Prompt tokens"
              value={turn.input_tokens.toLocaleString()}
            />
          )}
          {turn.output_tokens !== null && (
            <Row
              label="Completion tokens"
              value={turn.output_tokens.toLocaleString()}
            />
          )}
          {turn.reasoning_tokens !== null && (
            <Row
              label="Reasoning tokens"
              value={turn.reasoning_tokens.toLocaleString()}
            />
          )}
        </dl>
        {turn.error && (
          <div className="rounded-lg border border-error-500 bg-error-500/10 p-3">
            <p className="text-xs font-semibold text-error-500">Turn failed</p>
            <pre className="text-xs font-mono text-error-500 mt-1 whitespace-pre-wrap break-words">
              {turn.error}
            </pre>
          </div>
        )}
        {turn.tool_calls.length > 0 && (
          <div>
            <p className="text-xs font-semibold text-gray-500 dark:text-gray-400 mb-2">
              Tool calls ({turn.tool_calls.length})
            </p>
            <div className="space-y-2">
              {turn.tool_calls.map((tc) => (
                <ToolCallCard key={tc.id} toolCall={tc} />
              ))}
            </div>
          </div>
        )}
      </div>
    </aside>
  );
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-baseline justify-between gap-3">
      <dt className="text-xs text-gray-500 dark:text-gray-400">{label}</dt>
      <dd className="text-sm tabular-nums">{value}</dd>
    </div>
  );
}
```

Notes on what NOT to change:
- Do NOT touch ToolCallCard.tsx — its existing `<pre className="... overflow-auto">` for args/result is fine. The wrapping body now scrolls vertically; horizontal overflow-auto on the inner pre handles long JSON lines. (Per task_intent: "we are NOT fixing ConversationInfoCard in this task.")
- Do NOT touch ConversationInfoCard.tsx — the user_intent explicitly says we are NOT applying this refactor there in this task. Visual consistency is fine; same wrapper shape will be applied later if needed.
- Do NOT touch Detail.tsx — its `motion.div className="h-full"` already provides the bounded height the new aside needs. Verified above in the interfaces block.
- Do NOT add new dependencies — `X` is already exported from lucide-react (same package as ArrowLeft).

═══════════════════════════════════════════════════════════════════════
EDIT B — services/admin-frontend/src/pages/Conversations/__tests__/ConversationDetailPage.test.tsx (surgical edits)
═══════════════════════════════════════════════════════════════════════

Make exactly these changes (touch ONLY the lines listed; preserve everything else byte-for-byte):

1. **Update test "clicking AI bubble swaps right pane to TurnDetailCard"** (currently around lines 148-163):
   Find the assertion:
   ```tsx
   expect(
     screen.getByRole("button", { name: "Back to conversation overview" }),
   ).toBeInTheDocument();
   ```
   Replace with:
   ```tsx
   expect(
     screen.getByRole("button", { name: /close turn details/i }),
   ).toBeInTheDocument();
   ```

2. **Update test "back arrow returns to ConversationInfoCard overview"** (currently around lines 165-185):
   - Rename the `it(...)` description from `"back arrow returns to ConversationInfoCard overview"` to `"close cross returns to ConversationInfoCard overview"`.
   - Replace the `await user.click(...)` selector and the surrounding assertion (the only `getByRole({ name: "Back to conversation overview" })` call inside this test) so it reads `screen.getByRole("button", { name: /close turn details/i })`.

3. **Append three NEW tests** at the END of the existing `describe("ConversationDetailPage", () => { ... })` block — i.e. just before the closing `});` of the describe. Insert AFTER the last existing test (`"'New customer' pill is present when is_new_customer is true (D-18)"`).

   Use this exact code (preserves existing fixture style; uses default `renderPage()` so `started_at: "2026-05-04T10:00:01Z"` and `completed_at: "2026-05-04T10:00:02Z"` are in scope):

   ```tsx
   // ========================================================================
   // Quick task 260506-wub — TurnDetailCard chrome redesign:
   //   (a) close cross + "Close turn details" aria-label (already covered above)
   //   (b) Started at / Completed at via formatDateTime
   //   (c) flex-column structure (sticky header + scrollable body)
   // ========================================================================

   it("TurnDetailCard 'Started at' row renders the formatted date", async () => {
     const user = userEvent.setup();
     renderPage();
     await waitFor(() => {
       expect(screen.getByText("How can I help?")).toBeInTheDocument();
     });
     await user.click(screen.getByText("How can I help?"));
     await waitFor(() => {
       expect(screen.getByText("Turn details")).toBeInTheDocument();
     });
     // Locate the "Started at" row's <dd> sibling and assert formatDateTime shape.
     const startedLabel = screen.getByText("Started at");
     const row = startedLabel.parentElement;
     const valueCell = row?.querySelector("dd");
     expect(valueCell).not.toBeNull();
     // formatDateTime → "HH:mm dd.MM.yyyy" (TZ-safe regex; no hardcoded TZ-specific string).
     expect(valueCell?.textContent ?? "").toMatch(
       /^\d{2}:\d{2} \d{2}\.\d{2}\.\d{4}$/,
     );
   });

   it("TurnDetailCard 'Completed at' row renders the formatted date when present", async () => {
     const user = userEvent.setup();
     renderPage();
     await waitFor(() => {
       expect(screen.getByText("How can I help?")).toBeInTheDocument();
     });
     await user.click(screen.getByText("How can I help?"));
     await waitFor(() => {
       expect(screen.getByText("Turn details")).toBeInTheDocument();
     });
     const completedLabel = screen.getByText("Completed at");
     const row = completedLabel.parentElement;
     const valueCell = row?.querySelector("dd");
     expect(valueCell).not.toBeNull();
     expect(valueCell?.textContent ?? "").toMatch(
       /^\d{2}:\d{2} \d{2}\.\d{2}\.\d{4}$/,
     );
   });

   it("TurnDetailCard header is structurally sticky/pinned (flex-column layout)", async () => {
     const user = userEvent.setup();
     renderPage();
     await waitFor(() => {
       expect(screen.getByText("How can I help?")).toBeInTheDocument();
     });
     await user.click(screen.getByText("How can I help?"));
     await waitFor(() => {
       expect(screen.getByText("Turn details")).toBeInTheDocument();
     });
     // The close button's nearest ancestor with `flex-shrink-0` is the
     // pinned header chrome; its NEXT sibling element must be the
     // `flex-1 overflow-y-auto` body. This is a structural assertion —
     // verifies the architectural fix without coupling to specific
     // Tailwind class values beyond the three load-bearing tokens.
     const closeBtn = screen.getByRole("button", {
       name: /close turn details/i,
     });
     const header = closeBtn.closest("[class*='flex-shrink-0']");
     expect(header).not.toBeNull();
     const body = header?.nextElementSibling as HTMLElement | null;
     expect(body).not.toBeNull();
     expect(body?.className ?? "").toMatch(/overflow-y-auto/);
     expect(body?.className ?? "").toMatch(/flex-1/);
   });
   ```

   Do NOT add new imports — `screen`, `waitFor`, `userEvent`, `renderPage`, `it`, `expect` are all already imported at the top of the file.

═══════════════════════════════════════════════════════════════════════
COMMIT
═══════════════════════════════════════════════════════════════════════

After both edits land and tests pass, commit ONCE with subject:

```
fix(admin-frontend): make Turn details scroll with sticky close header + format dates
```

Body should mention the three fixes (sticky header / X close cross / formatDateTime) and reference the quick task ID `260506-wub`. Include the standard `Co-Authored-By: Claude Opus 4.7 (1M context) <noreply@anthropic.com>` trailer.

This is the SINGLE atomic commit — do NOT split into three commits. The three changes are tightly coupled (same component's chrome redesign).
  </action>
  <verify>
    <automated>cd /Users/anzozulia/Desktop/agentkit_scaffold_tech_demo &amp;&amp; docker compose exec -T admin-frontend npx vitest run src/pages/Conversations/__tests__/ConversationDetailPage.test.tsx src/components/conversations/__tests__/ConversationInfoCard.test.tsx 2>&amp;1 | tail -40</automated>
    <automated>cd /Users/anzozulia/Desktop/agentkit_scaffold_tech_demo &amp;&amp; docker compose exec -T admin-frontend npx vitest run 2>&amp;1 | tail -10</automated>
    <automated>grep -c "ArrowLeft" /Users/anzozulia/Desktop/agentkit_scaffold_tech_demo/services/admin-frontend/src/components/conversations/TurnDetailCard.tsx | grep -q "^0$"</automated>
    <automated>grep -c "Back to conversation overview" /Users/anzozulia/Desktop/agentkit_scaffold_tech_demo/services/admin-frontend/src/components/conversations/TurnDetailCard.tsx | grep -q "^0$"</automated>
    <automated>grep -E "(formatDateTime\(turn\.started_at\)|formatDateTime\(turn\.completed_at\))" /Users/anzozulia/Desktop/agentkit_scaffold_tech_demo/services/admin-frontend/src/components/conversations/TurnDetailCard.tsx | wc -l | grep -q "^[[:space:]]*2$"</automated>
    <automated>grep -E "(flex-shrink-0|flex-1 overflow-y-auto|flex flex-col h-full)" /Users/anzozulia/Desktop/agentkit_scaffold_tech_demo/services/admin-frontend/src/components/conversations/TurnDetailCard.tsx | wc -l | grep -qE "^[[:space:]]*[3-9]"</automated>
    <automated>grep -c "Close turn details" /Users/anzozulia/Desktop/agentkit_scaffold_tech_demo/services/admin-frontend/src/components/conversations/TurnDetailCard.tsx | grep -q "^1$"</automated>
  </verify>
  <done>
    - TurnDetailCard.tsx: imports X (not ArrowLeft); imports formatDateTime; aside is flex-column h-full; header `flex-shrink-0`; body `flex-1 overflow-y-auto`; close button aria-label is "Close turn details"; both date rows wrap values via formatDateTime.
    - ConversationDetailPage.test.tsx: 2 existing back-arrow tests updated to match new aria-label; 3 new tests added (started_at format, completed_at format, sticky structure).
    - All 16 tests in ConversationDetailPage.test.tsx pass (13 existing + 3 new).
    - All 5 ConversationInfoCard.test.tsx tests still pass (no changes to that file).
    - Full admin-frontend vitest suite passes — baseline 187 tests grows by 3 (190 total) with 0 failures.
    - One git commit landed with subject `fix(admin-frontend): make Turn details scroll with sticky close header + format dates`.
  </done>
</task>

</tasks>

<verification>
End-to-end manual smoke (NOT required for the gate, but recommended for the user before merging):

1. `make dev` (or `docker compose up admin-frontend backend -d`).
2. Open the admin frontend at `http://localhost:5174` (or whatever port admin-frontend is mapped to), log in.
3. Navigate to a conversation that triggered `search_products` (any conversation with a large tool-call result).
4. Click an AI message bubble that triggered the `search_products` tool call.
5. Observe: right-card shows "Turn details" with an X close cross (top-left) + heading. Body below has the metadata rows ("Agent", "Model", "Started at" with formatted timestamp like "10:00 04.05.2026", "Completed at" formatted similarly, etc.) plus the tool-call card.
6. Expand the `search_products` tool call card. Scroll DOWN inside the right card — the close button + heading must remain pinned at the top. The scrolling content (long JSON result) must NOT bleed through the header (header bg is opaque).
7. Click the X close cross → right card returns to "Conversation overview" (ConversationInfoCard).

Automated gate (the MUST-PASS criterion): `docker compose exec -T admin-frontend npx vitest run` returns exit 0 with ≥190 tests passed.
</verification>

<success_criteria>
- TurnDetailCard.tsx is restructured to a flex-column aside with `flex-shrink-0` header + `flex-1 overflow-y-auto` body.
- ArrowLeft icon replaced with X icon; aria-label is "Close turn details".
- `started_at` and `completed_at` are formatted via `formatDateTime` (HH:mm dd.MM.yyyy), matching ConversationInfoCard's date display.
- ConversationDetailPage.test.tsx has 3 new tests + 2 updated tests; all pass.
- Full admin-frontend vitest run: ≥190 passed (baseline 187 + 3 new), 0 failed.
- ONE atomic commit lands with the subject `fix(admin-frontend): make Turn details scroll with sticky close header + format dates`.
- No new dependencies added.
- No backend changes.
- ConversationInfoCard.tsx and Detail.tsx unmodified.
</success_criteria>

<output>
After completion, create `.planning/quick/260506-wub-turn-details-scroll-body-sticky-header-c/260506-wub-SUMMARY.md` documenting:
- What was changed (TurnDetailCard.tsx restructure + test updates).
- Test results (final passed/failed counts; should be 190 passed, 0 failed).
- Any deviations from this plan (Rule 3 reporting).
- Commit hash.
</output>
