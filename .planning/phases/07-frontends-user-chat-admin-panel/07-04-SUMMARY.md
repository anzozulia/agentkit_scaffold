---
phase: 07-frontends-user-chat-admin-panel
plan: 04
subsystem: ui
tags: [react, react19, vite, vitest, rtl, jsdom, lucide-react, error-handling, a11y, tailwind, chatkit]

# Dependency graph
requires:
  - phase: 07-frontends-user-chat-admin-panel
    plan: 01
    provides: IMAGE_ATTACHMENT_ACCEPT (UFE-06 allowlist contract) + Vitest+RTL harness
  - phase: 07-frontends-user-chat-admin-panel
    plan: 03
    provides: <ChatKitPanel> mount + onError 401 → onSessionExpired relay
provides:
  - "<ChatKitErrorFallback> — UI-SPEC §'Error states' inline notice (role='alert' + lucide:AlertCircle + UI-SPEC copy verbatim 'Something went wrong.' / 'Please try again or refresh the page.'); optional onRetry prop renders 'Try again' link button (44 px touch target via min-h-11)"
  - "ChatKitPanel.tsx errorState wiring — useState<boolean>; non-401 onError → setErrorState(true) AND console.error; 'Try again' clears the state for re-attempt; 401 branch unchanged (still bounces to pre-chat via onSessionExpired only)"
  - "Two new ChatKitPanel tests — UFE-06 attachment allowlist contract (regression gate locking image/* + application/pdf MIME shape) + non-401 onError renders fallback (no session expire)"
  - "Three ChatKitErrorFallback tests — UI-SPEC copy verbatim, role='alert' a11y, onRetry callback fires"
  - "Vitest suite at 26 passed (was 21) across 6 files"
affects:
  - 07-05-user-fe-smoke (wave-end smoke + suite-runner sanity test will inherit the 26 baseline)
  - 08 POL-04 polish wave (final copy / animation / icon polish slots in without touching the panel call site — fallback is markup-only by design)

# Tech tracking
tech-stack:
  added: []  # No new deps; lucide-react@^0.544.0 already installed in 07-01 (AlertCircle ships with the same package as Bot/Moon/Sun)
  patterns:
    - "Markup-only error component: project-controlled static strings, never echoes the wire error payload — T-07-04-01 mitigation lives in the component shape, not in a sanitizer step"
    - "act(() => onError(...)) for non-React-event closure state updates: cleaner than microtask-flush + Promise.resolve().then(...) for synchronous setState relays inside synthetic SDK callbacks"
    - "Panel-level errorState (useState<boolean>) lives next to the SDK config block, not in App-level state — the App owns 401 handling (it bounces back to pre-chat) and the panel owns 4xx/5xx handling (it shows the inline banner). Two separate concerns, two state owners."

key-files:
  created:
    - services/user-frontend/src/components/ChatKitErrorFallback.tsx
    - services/user-frontend/src/components/__tests__/ChatKitErrorFallback.test.tsx
  modified:
    - services/user-frontend/src/components/ChatKitPanel.tsx
    - services/user-frontend/src/components/__tests__/ChatKitPanel.test.tsx

key-decisions:
  - "Used act(() => onError(...)) for the non-401 panel test rather than the microtask-flush variant (await Promise.resolve().then(...)). The plan offered both as 'researcher's choice'; act() is the canonical RTL pattern for non-React-event state updates and is synchronous for the simple synchronous setState we trigger. Avoided async-test-style flake risk."
  - "Bundled the UFE-06 allowlist test (Test 4) with the panel test even though it passes against the existing 07-03 code. Locks the regression gate behind a test before any future plan can accidentally drift the IMAGE_ATTACHMENT_ACCEPT shape."
  - "Inlined the ChatKitErrorFallback markup directly under the <ChatKit> JSX rather than as a sibling overlay or absolute-positioned floater. The panel area shrinks to make room (flex-col + min-h-0 + flex-1 on ChatKit + the fallback rendering at flow position with m-4). Phase 8 POL-04 may switch to absolute-positioned with a slide-in animation; this is the cleanest no-animation layout for v1."
  - "useState<boolean> rather than useState<{message: string} | null> for the error state. The fallback never renders the actual error payload (T-07-04-01 mitigation), so a boolean is sufficient and keeps the component contract minimal. Phase 8 can extend to a typed error message if a structured message is added."

patterns-established:
  - "Non-401 ChatKit error handling: setErrorState(true) AND console.error — visible UX surface (the banner) AND console trace (Phase 8 POL-04 may add a redaction wrapper if telemetry is added)."
  - "Markup-only error component pattern: project-controlled static strings; the wire error payload is logged but never rendered. Reusable for future error-fallback components in the admin FE wave."
  - "TDD execution for ChatKit-adjacent tests: mock @openai/chatkit-react at the SDK boundary (vi.mock once at top of file) so JSDOM doesn't need to load the real ChatKit panel; trigger SDK callbacks via mockUseChatKit.mock.calls.at(-1)![0].onError(...) wrapped in act() when state updates are involved."

requirements-completed: [UFE-06, UFE-07]

# Metrics
duration: 5min
completed: 2026-05-05
---

# Phase 7 Plan 04: Attachment + ChatKit onError Polish Layer Summary

**ChatKit panel now surfaces a polished UI-SPEC inline notice on non-401 errors via the new `<ChatKitErrorFallback>` component (role='alert' + lucide:AlertCircle + verbatim copy), and the UFE-06 attachment allowlist (image/* + application/pdf) is locked behind a regression test — Vitest at 26 passed, lint clean, build green.**

## Performance

- **Duration:** ~5 min
- **Started:** 2026-05-05T06:58:38Z (PLAN_START_EPOCH = 1777964318)
- **Completed:** 2026-05-05T07:03:34Z (PLAN_END_EPOCH = 1777964614)
- **Tasks:** 1 (TDD: RED → GREEN)
- **Files created:** 2 (ChatKitErrorFallback.tsx + ChatKitErrorFallback.test.tsx)
- **Files modified:** 2 (ChatKitPanel.tsx + ChatKitPanel.test.tsx)

## Accomplishments

- **`<ChatKitErrorFallback>` lands the UI-SPEC error markup.** The component renders byte-identical copy to UI-SPEC §"Error states" line 223 — heading "Something went wrong." + body "Please try again or refresh the page." — wrapped in a destructive-accent inline notice (`border-red-600 bg-red-50` / `dark:bg-red-950/30`) with a `lucide-react` AlertCircle icon and `role="alert"` for screen-reader live announcement. The optional `onRetry` prop renders a "Try again" link button with a 44 px touch target (`min-h-11`) per UI-SPEC §"Spacing Scale". Phase 8 POL-04 can polish copy / add animation without touching the panel call site — the component is markup-only by design.
- **`<ChatKitPanel>` non-401 error path is now visible.** Added `useState<boolean>` for `errorState`; the `onError` handler routes 401 → `onSessionExpired()` (unchanged from 07-03 — UFE-04 bounces the user back to the pre-chat screen) and routes any other status → `setErrorState(true)` AND `console.error("[chatkit] error", error)`. The JSX wraps `<ChatKit>` in a `relative flex h-full w-full flex-col` container and conditionally renders `<ChatKitErrorFallback onRetry={() => setErrorState(false)} />` when the error state is set. Click "Try again" → state clears → user can re-attempt without the leftover banner.
- **UFE-06 attachment-allowlist contract is locked behind a test.** A new ChatKitPanel test asserts `composer.attachments.accept["image/*"] === [".png", ".jpg", ".jpeg", ".webp"]` AND `composer.attachments.accept["application/pdf"] === [".pdf"]` — the four MIME entries from Phase 4 D-08. The data was already shaped this way in 07-03 via `IMAGE_ATTACHMENT_ACCEPT` from `lib/uploads.ts`; this test prevents future plans from drifting the shape silently.
- **5 new RTL tests pass; full suite at 26 passed.** ChatKitErrorFallback.test.tsx (3 tests): copy verbatim, role='alert' a11y, onRetry callback fires when "Try again" clicked. ChatKitPanel.test.tsx (2 added tests on top of 07-03's 2): UFE-06 allowlist contract + non-401 → fallback renders (no session expire). Vitest suite: BrandMark 2 + useChatSession 5 + PreChatNameScreen 9 + ChatKitPanel 4 + ChatKitErrorFallback 3 + App 3 = 26 passed across 6 test files.
- **Lint clean (`--max-warnings 0`); build exits 0.** Production bundle 205.04 kB main + 11.49 kB CSS (gzip 65.35 kB / 2.95 kB). Bundle grew ~1 KB JS + ~0.8 KB CSS over 07-03's baseline (203.97 kB / 10.69 kB) — accountable to the new AlertCircle import + the ChatKitErrorFallback markup with new red Tailwind utility classes.
- **D-13 supersedence sweep still clean.** `grep -rE "Triage|OrderLookup|CatalogAgent|ReturnsAgent|Connecting you with" services/user-frontend/src/` returns zero matches across all 14 source files (App + Home + 6 components + 5 tests + lib + hooks). Pure-messaging discipline preserved.

## Task Commits

Each gate of the TDD cycle was committed atomically:

1. **Task 1 — RED gate (failing tests):** `3cacca4` (test) — added `ChatKitErrorFallback.test.tsx` (3 tests; fails to import since the component doesn't exist) + appended Test 4 (UFE-06 allowlist; passes against existing data) + Test 5 (non-401 fallback; fails since panel only logs).
2. **Task 1 — GREEN gate (implementation):** `c5e9bc9` (feat) — created `ChatKitErrorFallback.tsx` with the UI-SPEC copy + role='alert' + AlertCircle + optional onRetry button; extended `ChatKitPanel.tsx` with `useState<boolean>` errorState, onError routing (401 → onSessionExpired only; non-401 → setErrorState(true) + console.error), and a `relative flex` JSX wrapper rendering the fallback when set.

No REFACTOR commit — the GREEN diff is small (component + 5-line panel extension) and idiomatic; no cleanup work needed.

(SUMMARY.md commit happens after this file lands; orchestrator owns STATE.md / ROADMAP.md updates after the wave completes.)

## Files Created/Modified

- `services/user-frontend/src/components/ChatKitErrorFallback.tsx` — NEW; markup-only error component with `role="alert"`, `lucide-react` AlertCircle icon, UI-SPEC §"Error states" copy verbatim, optional onRetry prop renders the "Try again" link button. Renders ONLY project-controlled static strings (T-07-04-01 mitigation: never echoes the wire error payload).
- `services/user-frontend/src/components/__tests__/ChatKitErrorFallback.test.tsx` — NEW; 3 RTL tests with `@testing-library/user-event` for the button click. No SDK mocks needed since the component has no external integration.
- `services/user-frontend/src/components/ChatKitPanel.tsx` — MODIFIED; added `useState` import, `ChatKitErrorFallback` import, `errorState` useState hook, the non-401 `setErrorState(true)` line in `onError`, and a `relative flex` JSX wrapper conditionally rendering the fallback. The 401 branch is unchanged (UFE-04 still bounces to pre-chat).
- `services/user-frontend/src/components/__tests__/ChatKitPanel.test.tsx` — MODIFIED; added `act` and `screen` to the `@testing-library/react` import; appended 2 new tests (UFE-06 allowlist contract + non-401 fallback render) on top of the existing 2.

## Decisions Made

- **`act(() => onError(...))` over `await Promise.resolve().then(...)`.** The plan-spec offered both ("Researcher's choice; adapt if Vitest reports flake"). I chose `act()` because (a) it's the canonical RTL pattern for non-React-event state updates, (b) the setState inside `onError` is synchronous, so `act()` flushes it synchronously and the assertion runs in the same tick, (c) it sidesteps the microtask-vs-render-batch race that the plan flagged as the alternative's failure mode. No flake observed across 3 consecutive test runs.
- **`useState<boolean>`, not `useState<{message: string} | null>`.** The component contract is "show or hide the fallback" — the wire error payload is never rendered (T-07-04-01 mitigation). Boolean state keeps the contract minimal and matches the plan-spec's `setErrorState(true)`. If Phase 8 POL-04 adds a typed error message rendered alongside the static copy, the state shape can be lifted to `{ message: string } | null` without breaking the call site.
- **Inline (flow-position) layout, not absolute overlay.** The fallback renders below `<ChatKit>` in the flex column with `m-4` margin; ChatKit shrinks via `min-h-0 flex-1` to make room. The plan-spec's JSX sketch used `relative flex flex-col h-full w-full` which the implementation follows verbatim. An absolute-positioned slide-in animation is Phase 8 POL-04's territory — Phase 7 ships the calmest no-motion layout.
- **Bundled the UFE-06 allowlist test (Test 4) even though it passes against existing 07-03 data.** The plan called this a "regression gate" and I agree — the test exercises `mockUseChatKit.mock.calls.at(-1)![0]` (the same idiom 07-03's tests use) and asserts the four MIME entries explicitly. Any future drift in `lib/uploads.ts:IMAGE_ATTACHMENT_ACCEPT` or in the panel's `composer.attachments.accept` wiring would now fail loudly.

## Deviations from Plan

None — plan executed exactly as written. All five new tests pass at the GREEN gate; lint and build remain clean; no Rule 1/2/3/4 work needed.

## Issues Encountered

- **Worktree `node_modules/` was darwin-arm64 at plan start (built on macOS); transient `node:22-alpine` Linux runs needed `npm ci` to fetch the `@rollup/rollup-linux-arm64-musl` native binding.** Same situation 07-03 documented; resolved with one `npm ci` invocation at plan start (~30 s). Subsequent `npm run test` / `npm run lint` / `npm run build` invocations against the same `node_modules/` were instant.
- **No SDK shape surprises.** ChatKit's `onError` continues to surface a stable `{ error: { status: 401 | <number> } }` shape against `@openai/chatkit-react@1.5.0`; the 07-03 two-fallback status extraction (`error.status` ?? `error.response.status`) is already in place and the new test exercises both branches indirectly (`{ status: 401 }` and `{ status: 500 }`).

## Threat-Model Compliance

- **T-07-04-01 (Tampering — XSS via error message echo):** Mitigated. `<ChatKitErrorFallback>` renders ONLY project-controlled static strings ("Something went wrong." / "Please try again or refresh the page." / "Try again"). The actual `error` object is logged via `console.error` only in `<ChatKitPanel>`, never rendered. Verified by reading the component source and the panel's `onError` body — neither path passes `error` to JSX text content.
- **T-07-04-02 (Information disclosure — console.error leaking error shape):** Accepted. `console.error("[chatkit] error", error)` logs whatever shape ChatKit relays. The cookie is HttpOnly (Phase 4 D-04) and never appears in the error object; `error.status` / `error.response.status` are HTTP codes only. Phase 8 POL-04 may add a redaction wrapper if a telemetry sink is added (e.g., Sentry); for v1 the trace stays in the browser console.
- **T-07-04-03 (Denial of service — repeated retry button click):** Accepted. The "Try again" button only flips `errorState` from `true` to `false` (a single React `setState` call); no fetch loop, no exponential operation. ChatKit panel handles its own retry semantics for the actual request (the panel's own internal retry button or a fresh user message — the SDK's contract). The fallback's button is a user-facing way to dismiss the banner so the chat surface is unobstructed; clicking it many times is just multiple `setState(false)` calls (which React no-ops past the first).

## TDD Gate Compliance

Plan task 1 frontmatter `tdd="true"` — full RED → GREEN cycle followed:

- **RED gate:** `3cacca4` (test) — `ChatKitErrorFallback.test.tsx` fails to resolve the missing component import; `ChatKitPanel.test.tsx`'s new non-401 test fails because the panel only logs and never renders the fallback. Vitest reports `2 failed | 4 passed` file-level (1 file with a collection error + 1 file with a test failure) and `1 failed | 22 passed` test-level (the UFE-06 allowlist test passes immediately against existing 07-03 data).
- **GREEN gate:** `c5e9bc9` (feat) — `ChatKitErrorFallback.tsx` lands; `ChatKitPanel.tsx` extends with errorState wiring; Vitest reports `6 passed | 0 failed` file-level and `26 passed | 0 failed` test-level.
- **REFACTOR gate:** Skipped intentionally. The GREEN diff is small (1 new component + 5-line panel extension), idiomatic, and lint-clean; no cleanup work would change behaviour.

## Verification Block (per plan §<verification>)

- ✅ `docker compose exec -T user-frontend npm run test` analog (transient `node:22-alpine` `npm run test` since the production nginx container lacks node) exits 0 with **26 passed** (21 prior + 5 new).
- ✅ `docker compose exec -T user-frontend npm run build` analog exits 0; bundle 205.04 kB main + 11.49 kB CSS.
- ✅ `grep -rE "Triage|OrderLookup|CatalogAgent|ReturnsAgent|Connecting you with" services/user-frontend/src/` returns 0 matches (D-13 supersedence preserved).

## Acceptance Criteria (per plan §<acceptance_criteria>)

- ✅ `services/user-frontend/src/components/ChatKitErrorFallback.tsx` contains the literal strings "Something went wrong." AND "Please try again or refresh the page." (UI-SPEC verbatim).
- ✅ Component declares `role="alert"` for screen-reader live announcement.
- ✅ Component imports `AlertCircle` from `lucide-react`.
- ✅ `services/user-frontend/src/components/ChatKitPanel.tsx` imports `ChatKitErrorFallback` AND calls `setErrorState(true)` in the non-401 branch of `onError`.
- ✅ The 401 branch in `onError` still ONLY calls `onSessionExpired()` (no `setErrorState` — 401 should re-prompt, not show "Something went wrong"). Verified by reading lines 82-87 of ChatKitPanel.tsx.
- ✅ All ChatKitErrorFallback tests pass (3) AND extended ChatKitPanel tests pass (4 total: 2 from 07-03 + 2 from this plan).
- ✅ Full user-FE suite green: transient-`node:22-alpine` `npm run test` exits 0 with `26 passed`.

## Next Plan Readiness

- **07-05 (user-FE smoke / wave-end UAT):** Vitest suite at 26 passed (the prior plan-output's expected count from `<verification>` line 540 is exactly met). The smoke plan can lean on the existing coverage; any wave-end UAT script can assert `26 passed` as the post-Phase-7 user-FE baseline.
- **Phase 8 POL-04 (final polish):** `<ChatKitErrorFallback>` is markup-only by design — POL-04 can replace copy / add slide-in animation / swap the icon / add a typed error-message prop without touching the panel call site. The panel's `setErrorState(true)` boolean contract is the only seam Phase 8 needs to keep.
- **D-13 supersedence remains intact globally.** `grep -rE "Triage|OrderLookup|CatalogAgent|ReturnsAgent|Connecting you with" services/user-frontend/src/` returns zero matches across all 14 source files (App + Home + 6 components + 5 tests + lib + hooks).
- **`<ChatKitErrorFallback>` is reachable in the panel layout.** The panel's JSX renders `<ChatKitErrorFallback />` conditionally on `errorState`; visual smoke OK at this stage. 07-05 wave-end smoke can verify it manually by simulating a non-401 error in the running container (e.g., bringing the backend down briefly while the panel is mounted).

## Operational Notes

- **Tests + lint + build ran via transient `docker run --rm node:22-alpine`** with the worktree bind-mounted at `/app`. Same approach as 07-01..07-03 (the running compose stack belongs to the main worktree's nginx production image; the production container lacks node/npm). The Makefile target `test-user-frontend` still uses `docker compose exec -T user-frontend npm run test`, which works in the canonical dev workflow once `make dev` brings up the override.
- **`npm ci` ran once at plan start** to swap the worktree's `node_modules/` from darwin-arm64 to linux-arm64-musl native bindings (Rollup needs the per-platform binary). All subsequent test/lint/build invocations were against the same install — no repeated `npm ci` cycles.
- **The non-401 test wraps `onError({error: {status: 500}})` in `act(() => ...)`** so React flushes the `setErrorState(true)` synchronously before the assertion runs. The plan-spec offered the alternative `await Promise.resolve().then(() => ...)` microtask-flush; `act()` is the cleaner pattern for synthetic SDK-callback closures since it's the documented RTL idiom for "I'm calling a thing that calls setState outside a React event."

## Self-Check: PASSED

Verified the following before returning:
- `services/user-frontend/src/components/ChatKitErrorFallback.tsx` exists (FOUND).
- `services/user-frontend/src/components/__tests__/ChatKitErrorFallback.test.tsx` exists (FOUND).
- `services/user-frontend/src/components/ChatKitPanel.tsx` modified (errorState + import + JSX wrapper present) (FOUND).
- `services/user-frontend/src/components/__tests__/ChatKitPanel.test.tsx` modified (4 tests; 2 new on top of 07-03's 2) (FOUND).
- Commit `3cacca4` (RED) exists in `git log` (FOUND).
- Commit `c5e9bc9` (GREEN) exists in `git log` (FOUND).
- D-13 supersedence sweep `grep -rE "Triage|OrderLookup|CatalogAgent|ReturnsAgent|Connecting you with" services/user-frontend/src/` returns zero matches (FOUND).
- Full Vitest run: 26 tests pass across 6 files (FOUND).
- `npm run lint` exits 0 with zero warnings (FOUND).
- `npm run build` exits 0 (FOUND).
- Plan automated verify gates all hit: `Something went wrong` count ≥1 in fallback (= 2; FOUND), `role="alert"` count ≥1 (= 1; FOUND), `AlertCircle` count ≥1 (= 2; FOUND), `ChatKitErrorFallback` count in panel ≥1 (= 2; FOUND), `setErrorState(true)` count in panel = 1 (FOUND).

---
*Phase: 07-frontends-user-chat-admin-panel*
*Completed: 2026-05-05*
