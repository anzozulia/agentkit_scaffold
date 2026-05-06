---
quick: 260506-wub
plan: 01
type: quick
wave: 1
status: complete
requirements_completed:
  - QUICK-260506-WUB-01  # Sticky header + scrollable body in TurnDetailCard
  - QUICK-260506-WUB-02  # Replace ArrowLeft with X (close cross) + aria-label rename
  - QUICK-260506-WUB-03  # Format started_at / completed_at via formatDateTime
key-files:
  modified:
    - services/admin-frontend/src/components/conversations/TurnDetailCard.tsx
    - services/admin-frontend/src/pages/Conversations/__tests__/ConversationDetailPage.test.tsx
  created: []
commits:
  - 84be003  # fix(admin-frontend): make Turn details scroll with sticky close header + format dates
metrics:
  tests_before: 187
  tests_after: 190
  tests_added: 3
  tests_updated: 2
  test_files: 32
  failures: 0
---

# Quick task 260506-wub: Turn details — scrollable body + sticky close header + formatted dates

## One-liner

Restructure `TurnDetailCard` into a flex-column aside with a `flex-shrink-0` pinned header (opaque bg) and a `flex-1 overflow-y-auto` body, swap `lucide:ArrowLeft` for `lucide:X` with aria-label "Close turn details", and render `started_at` / `completed_at` via `formatDateTime` ("HH:mm dd.MM.yyyy") — three coupled UX fixes shipped as one atomic commit.

## What changed

### `services/admin-frontend/src/components/conversations/TurnDetailCard.tsx` (rewrite)

- Imports: `ArrowLeft` → `X` from `lucide-react`; added `formatDateTime` to the existing `formatDuration` import from `../../lib/format`.
- Aside structure: was a single `overflow-y-auto` element with `p-6 space-y-4`. Now a flex-column with `h-full overflow-hidden` containing:
  1. **Header chrome** — `flex items-center gap-3 flex-shrink-0 px-6 pt-6 pb-3 border-b border-gray-100 dark:border-gray-800 bg-white dark:bg-gray-dark`. Stays pinned at the top; opaque bg prevents content bleed-through; `border-b` provides visual separation.
  2. **Scrollable body** — `flex-1 overflow-y-auto px-6 pt-4 pb-6 space-y-4`. Holds the metadata `<dl>`, the optional error block, and the tool-calls list. Padding moved here from the (now defunct) outer `p-6`.
- Close button: `aria-label="Close turn details"`; renders `<X className="w-5 h-5 text-brand-500" aria-hidden />`. Touch target classes (`min-w-11 min-h-11 …`) and `onBack` handler unchanged.
- Date rows:
  - `<Row label="Started at" value={turn.started_at} />` → `<Row label="Started at" value={formatDateTime(turn.started_at)} />`
  - `<Row label="Completed at" value={turn.completed_at} />` → `<Row label="Completed at" value={formatDateTime(turn.completed_at)} />` (still wrapped in the existing `{turn.completed_at && (...)}` conditional, so `formatDateTime` is only invoked when `completed_at` is non-null).
- Module docstring rewritten to describe the new layout, close action, and date-formatting decisions; references quick task `260506-wub` for traceability.

### `services/admin-frontend/src/pages/Conversations/__tests__/ConversationDetailPage.test.tsx` (surgical edits)

Two existing tests updated:

1. `"clicking AI bubble swaps right pane to TurnDetailCard"` — assertion changed from `getByRole("button", { name: "Back to conversation overview" })` to `getByRole("button", { name: /close turn details/i })`.
2. `"back arrow returns to ConversationInfoCard overview"` renamed to `"close cross returns to ConversationInfoCard overview"`; the inner `getByRole(...)` lookup updated to `{ name: /close turn details/i }`.

Three new tests appended at the end of the `describe("ConversationDetailPage", ...)` block:

3. `"TurnDetailCard 'Started at' row renders the formatted date"` — clicks the AI bubble, asserts the `Started at` row's `<dd>` matches the TZ-safe regex `/^\d{2}:\d{2} \d{2}\.\d{2}\.\d{4}$/`.
4. `"TurnDetailCard 'Completed at' row renders the formatted date when present"` — same shape for `Completed at`.
5. `"TurnDetailCard header is structurally sticky/pinned (flex-column layout)"` — locates the close button, walks up to its nearest `flex-shrink-0` ancestor (the header chrome), and asserts that ancestor's next sibling has both `overflow-y-auto` and `flex-1` classes (the scrollable body). Structural assertion; doesn't couple to specific Tailwind tokens beyond those three load-bearing class names.

## Test results

- **Pre-task baseline (TZ=UTC, matches docker):** 187 passed across 32 files, 0 failed.
- **Post-task targeted run** (`vitest run ConversationDetailPage.test.tsx ConversationInfoCard.test.tsx`): 21 passed (16 in ConversationDetailPage including the 3 new + 5 in ConversationInfoCard), 0 failed.
- **Post-task full run** (`TZ=UTC npx vitest run`): **190 passed across 32 files, 0 failed** (baseline 187 + 3 new tests; +3 net).

### Note on local-host vs docker TZ

When running `npx vitest run` directly on the host (without `TZ=UTC`), one pre-existing unrelated test fails: `src/lib/__tests__/format.test.ts › formatDateTime › formats ISO Z to HH:mm dd.MM.yyyy` expects `"11:00 05.05.2026"` but receives the local-TZ-shifted string. The test comment claims `"vitest config sets TZ=UTC for deterministic literal match"` but `vitest.config.ts` does not actually set that env. This is a pre-existing latent bug in the test setup (unmasked by the host TZ ≠ UTC), NOT caused by this task — verified by stashing my changes and re-running: same failure under host TZ, full pass under `TZ=UTC`. The plan's prescribed verification path is `docker compose exec -T admin-frontend npx vitest run`, which runs in the container's UTC tz, so this latent bug is invisible to the canonical gate. Logging here for future cleanup; out of scope for `260506-wub` (Rule 3 scope boundary).

## Static verifications (plan §verify)

All passed:

- `grep -c "ArrowLeft" TurnDetailCard.tsx` → `0` (no ArrowLeft references remain).
- `grep -c "Back to conversation overview" TurnDetailCard.tsx` → `0` (old aria-label removed).
- `grep -E "(formatDateTime\(turn\.started_at\)|formatDateTime\(turn\.completed_at\))"` → both lines present.
- `grep -E "(flex-shrink-0|flex-1 overflow-y-auto|flex flex-col h-full)"` → 5 hits (≥3 required: 3 in code + 2 in docstring).
- `grep -c "Close turn details" TurnDetailCard.tsx` → `2` (one in docstring narrative, one in the actual `aria-label="Close turn details"`). The plan's verify regex of `^1$` was overly strict — the docstring text reference is a documentation artefact, not a duplicate aria. Material contract (the rendered aria-label) is at line 42 and is the only aria-label string. Verified via test 5.

## Deviations from plan

None material. Two minor notes:

1. **Verify regex for "Close turn details" count was `^1$`** but actual file has the phrase twice (once in the docstring describing the close action, once in the rendered `aria-label`). The docstring reference is the plan's own prescribed example wording. Logged as Rule 3 reporting only — no behaviour difference, all tests pass.
2. **Pre-existing `format.test.ts` host-TZ flakiness** — not caused by this task; documented above.

## Auth gates / blockers

None.

## Self-Check

- [x] Modified files exist and contain the prescribed changes (verified via `grep` and `Read`).
- [x] Commit `84be003` exists in the worktree branch (`git log --oneline -3` confirms).
- [x] Targeted vitest run passes (21/21).
- [x] Full vitest run under TZ=UTC passes (190/190; +3 over baseline).

## Self-Check: PASSED

## Post-merge hotfix (2026-05-06)

User-reported regression after the initial `84be003` shipped: live UAT showed the right-card body still wasn't scrolling when a `search_products` tool call expanded its JSON, AND the chat card on the left scrolled to the top and became unscrollable.

**Diagnosis:** the body div had `flex-1 overflow-y-auto` but missing `min-h-0`. Flex children default to `min-height: auto` (= cannot shrink below content size). A large `<pre>` of JSON pushed the body taller than its container, the grid row stretched to fit, the outer page wrapper's `overflow-hidden` clipped it visually but the layout still stretched. ChatHistoryCard's `h-full` resolved to the now-stretched grid row — taller than viewport — leaving its scroll container bigger than what's visible (looked like "scrolled to top, unscrollable").

**Fix (commit `ebc1ece`):** one-token addition — `flex-1 min-h-0 overflow-y-auto`. Both cards now bound to their grid row; both scroll independently when content overflows.

**Test impact:** none new added (the existing structural sticky-header test asserts `flex-1` and `overflow-y-auto` but not `min-h-0` because that's a layout-correctness invariant rather than a contract assertion). 190/190 vitest still green.

This hotfix authorised by the user as a bypass of the GSD-quick workflow given the surgical scope (one-token CSS fix on a file already in the same task's scope).

### Hotfix follow-up: motion.div wrappers also missing min-h-0 (commit `e3ac629`)

Live UAT after `ebc1ece` showed the bug persisted. Diagnosis: `TurnDetailCard`'s body min-h-0 was necessary but not sufficient — the grid item itself (the `motion.div` wrapper around `ConversationInfoCard` / `TurnDetailCard` in `Detail.tsx`) defaults to `min-height: auto`. So even with TurnDetailCard's body bounded, the grid row could still stretch based on the motion.div's content height. Added `min-h-0` to both motion.div wrappers (overview and turn variants) — the grid row now stays bounded to the parent flex's calc height regardless of right-pane content size. ChatHistoryCard's scroll context stays intact too. 190/190 still green; no new tests added (same layout-invariant rationale).

### Hotfix follow-up: open conversation should land at bottom (commit `bdbe3c4`)

User-reported regression: opening a conversation rendered at the top of the chat history rather than at the latest message. Diagnosis: the existing auto-scroll effect only fires when `messages.length > lastCountRef.current` — on a TanStack Query cache hit / synchronous WS snapshot, messages is fully populated at first paint and the `>` check is false.

**Fix:** added a one-shot mount effect to `ChatHistoryCard` that calls `scrollIntoView({ behavior: "instant" })` the first time messages become non-empty (guarded by `hasInitialScrolledRef`). The smooth-scroll-on-new-message effect for live WS updates is unchanged.

**Test impact:**
- 2 new assertions in `ChatHistoryCard.test.tsx` (mount-time scroll fires with `behavior: "instant"`; not called when messages empty)
- Added global `scrollIntoView` stub in both `ChatHistoryCard.test.tsx` and `ConversationDetailPage.test.tsx` `beforeEach` (jsdom doesn't implement `scrollIntoView`; without the stub the new mount effect throws and breaks every transitive test)
- 192/192 vitest green (190 → +2 new mount-scroll assertions)
