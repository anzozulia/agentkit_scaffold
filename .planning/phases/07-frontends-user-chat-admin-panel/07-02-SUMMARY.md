---
phase: 07-frontends-user-chat-admin-panel
plan: 02
subsystem: ui
tags: [react, react19, vitest, rtl, hooks, fetch, validation, accessibility]

# Dependency graph
requires:
  - phase: 01-foundation-build-harness
    provides: services/user-frontend/ scaffold (Vite + React 19 + Tailwind 3.4 + .env.example pre-stage)
  - phase: 04-chatkit-integration
    provides: POST /api/chatkit/session contract (D-19 LOCKED self-hosted; HttpOnly sliding-1h cookie)
  - phase: 07-frontends-user-chat-admin-panel
    plan: 01
    provides: <BrandMark> + AGENTKIT_SESSION_API_URL + Vitest+RTL harness
provides:
  - "useChatSession({onError?}) hook returning {name, beginSession, expireSession}"
  - "<PreChatNameScreen onSubmit, disabled?, error?> centered-card form (D-20/D-21/D-13)"
  - "T-07-02-01 (XSS via user_name) + T-07-02-02 (DOS via 200KB+ name) DOM-level mitigations"
  - "src/test/setup.ts vi.stubEnv() for VITE_BACKEND_URL + VITE_CHATKIT_DOMAIN_KEY (cross-cutting harness fix)"
affects:
  - 07-03-chatkit-panel (composes <App> from useChatSession + PreChatNameScreen + ChatKitPanel; uses expireSession on 401)
  - 07-04-attachment-theme-polish (consumes the established pattern surface)
  - 07-05-user-fe-smoke (extends Vitest suite)

# Tech tracking
tech-stack:
  added: []  # No new deps (07-01 installed @testing-library/user-event in dev deps)
  patterns:
    - "Optional onError({status, message}) callback shape — non-throwing API; consumer wires error state"
    - "vi.stubEnv() in src/test/setup.ts — required for any test that imports modules touching lib/config.ts (transitive or direct)"
    - "TDD RED-GREEN cycle for hook + component pairs; module-resolution failure proves RED before implementation lands"
    - "aria-invalid + aria-describedby wired to inline length error so screen readers report validation state"

key-files:
  created:
    - services/user-frontend/src/hooks/useChatSession.ts
    - services/user-frontend/src/hooks/__tests__/useChatSession.test.ts
    - services/user-frontend/src/components/PreChatNameScreen.tsx
    - services/user-frontend/src/components/__tests__/PreChatNameScreen.test.tsx
  modified:
    - services/user-frontend/src/test/setup.ts

key-decisions:
  - "Hook returns no Promise rejection on non-2xx — invokes onError({status, message}) instead. Keeps the consuming form simple (no try/catch); 4xx and network failures (status 0) are handled identically via the same callback path."
  - "Network failure (fetch reject — DNS, CORS, offline) reports status: 0 to distinguish from any real HTTP status. Tested explicitly (Test 3)."
  - "Rule 3 fix: extended src/test/setup.ts with vi.stubEnv() for VITE_BACKEND_URL + VITE_CHATKIT_DOMAIN_KEY before this plan's tests could import the hook. The 07-01 setup file omitted these stubs because BrandMark.test.tsx didn't import lib/config.ts; useChatSession.test.ts does (transitively), forcing the harness fix."
  - "PreChatNameScreen exposes optional `error` and `disabled` props even though 07-02 doesn't yet wire them — 07-03's <App> will pass `error` from the hook's onError callback and `disabled` during the in-flight POST. Defining the surface now keeps 07-03 from having to modify this file."

patterns-established:
  - "Hook test pattern: vi.stubGlobal('fetch') in beforeEach + vi.unstubAllGlobals + vi.restoreAllMocks in afterEach; renderHook + act for async paths"
  - "Storage spy pattern: vi.spyOn(Storage.prototype, 'setItem'/'getItem') filtered by name-cache regex /user_?name|chat.*name/i — enforces D-21 lock without banning all storage globally"
  - "Component validation copy locked byte-for-byte to UI-SPEC: greeting heading, subline, and inline error string are grep-verifiable in source (plan-spec verify gates)"

requirements-completed: [UFE-02]

# Metrics
duration: 14min
completed: 2026-05-05
---

# Phase 7 Plan 02: Pre-chat Name Screen + Session Hook Summary

**Pre-chat gate (UFE-02) shipped behind 14 new RTL tests: the centered-card `<PreChatNameScreen>` honours D-20 layout / D-21 trim+1-50+Unicode validation / D-13 zero agent metadata, and the `useChatSession` hook owns the `POST /api/chatkit/session` wire (credentials:'include', onError callback for 4xx/5xx + network failure, expireSession reset for 07-03's 401 path).**

## Performance

- **Duration:** ~14 min
- **Started:** 2026-05-05T06:42:00Z (approximate; first commit timestamp)
- **Completed:** 2026-05-05T06:46:24Z
- **Tasks:** 2 (both TDD)
- **Files created:** 4 (1 hook + 1 hook test + 1 component + 1 component test)
- **Files modified:** 1 (src/test/setup.ts — Rule 3 harness fix)

## Accomplishments

- **`useChatSession` hook lands the UFE-02 wire.** POSTs `AGENTKIT_SESSION_API_URL` with `credentials: "include"` and body `{user_name: submittedName}` per Phase 4 D-19 verbatim. Non-2xx and network failures invoke an optional `onError({status, message})` callback instead of throwing — keeps the consumer surface non-Promise-rejecting. `expireSession()` resets `name` to `null`, ready for 07-03 to wire to the App-level 401 handler. **Zero `sessionStorage`/`localStorage` writes** for any name-cache key (D-21 lock).
- **`<PreChatNameScreen>` lands the UFE-02 surface.** D-20 centered card on a soft slate background; D-21 client-side validation `trim().length in [1, 50]` with Unicode allowance; D-13 zero agent metadata anywhere. Inline error appears below the input when `name.length > 0 && !isValid` (UI-SPEC §"Error states" copy verbatim: "Name must be 1–50 characters."). Optional `error` prop renders a `role="alert"` red-600 notice for the 4xx/5xx surface 07-03 will pass down. `<BrandMark size="lg" />` reused from 07-01 (D-07).
- **14 new RTL tests pass** (5 hook + 9 component); full user-FE suite is **16 passed** (BrandMark 2 + useChatSession 5 + PreChatNameScreen 9). Build green (`npm run build` exits 0; 193.49 kB main bundle); lint clean (`eslint src --max-warnings 0`).
- **Cross-cutting harness fix.** `src/test/setup.ts` now stubs `VITE_BACKEND_URL` + `VITE_CHATKIT_DOMAIN_KEY` via `vi.stubEnv()` BEFORE the test runtime imports any module that touches `lib/config.ts`. This unblocks every future plan in the user-FE wave (07-03/04/05 will all import `lib/config.ts` transitively).
- **D-13 supersedence enforced.** `grep -rE "Triage|OrderLookup|Catalog|Returns|Connecting you with" services/user-frontend/src/` returns zero matches — no agent metadata or handoff text anywhere in the user FE.

## Task Commits

Each task ran the TDD RED → GREEN cycle. Each phase was committed atomically:

1. **Task 1 RED: useChatSession failing test** — `87702fe` (test)
2. **Task 1 GREEN: useChatSession implementation + harness fix** — `a8c2ac2` (feat)
3. **Task 2 RED: PreChatNameScreen failing tests** — `b1847bd` (test)
4. **Task 2 GREEN: PreChatNameScreen implementation** — `05cca0b` (feat)

(SUMMARY.md commit happens after this file lands; orchestrator owns STATE.md / ROADMAP.md updates after the wave completes.)

## Files Created/Modified

- `services/user-frontend/src/hooks/useChatSession.ts` — NEW; hook with `useState<string | null>(null)` for name + `useCallback` for `beginSession` (POST `/api/chatkit/session`) + `expireSession`. Optional `onError({status, message})` callback for 4xx/5xx and network failures. ~50 lines.
- `services/user-frontend/src/hooks/__tests__/useChatSession.test.ts` — NEW; 5 RTL tests covering POST shape (URL + body + credentials), 200 success path (name set), non-2xx error path (name not set + onError invoked with status), network failure path (status 0 + onError), expireSession reset, and D-21 sessionStorage lock (Storage.prototype spy filtered by name-cache regex).
- `services/user-frontend/src/components/PreChatNameScreen.tsx` — NEW; default export `PreChatNameScreen({onSubmit, disabled?, error?})`. Centered card (`max-w-md`) on `bg-slate-100 dark:bg-slate-950`. Mobile-first padding `p-4 sm:p-8` outer + `p-6 sm:p-8` card. `<BrandMark size="lg" />` at the top. Heading "Hi! What should I call you?" + subline "Pop in your name and we'll route you to the right helper." Form: input with `maxLength={50}` + sky-500 focus ring + sr-only label; inline length error below; optional 4xx/5xx error notice; Continue button `bg-sky-500 hover:bg-sky-600 disabled:bg-slate-300`. ~94 lines.
- `services/user-frontend/src/components/__tests__/PreChatNameScreen.test.tsx` — NEW; 9 RTL tests: empty disables Continue, "Alice" enables, whitespace stays disabled (D-21 trim), `maxLength=50` attribute, Unicode "Ümøräd" enables, submit calls `onSubmit("Alice")` after typing "  Alice  ", error prop renders `role="alert"` with `text-red-600`, greeting copy verbatim, BrandMark wordmark visible.
- `services/user-frontend/src/test/setup.ts` — MODIFIED; added `vi.stubEnv("VITE_BACKEND_URL", "http://test-backend:8000")` + `vi.stubEnv("VITE_CHATKIT_DOMAIN_KEY", "test-domain-key")` so any test transitively importing `lib/config.ts` does not trigger its hard-fail-on-missing guard. Comment documents the T-07-01-01 mitigation rationale.

## Decisions Made

- **Hook surface chose `onError(meta)` over `Promise.reject` / `throw`.** RESEARCH §1 lines 510-535 sketches `throw new Error(...)` on non-2xx; the plan-spec amends this to a callback so the consuming form can wire `setError` without `try/catch`. Both paths satisfy the test contract; the callback is friendlier to the form's existing render flow. The hook's catch block also goes to the same callback (with `status: 0`) so consumers handle network failures identically to HTTP errors.
- **Optional `disabled` prop on `<PreChatNameScreen>` defined now even though unused this plan.** 07-03's App will pass it during the in-flight `beginSession` POST. Defining the prop here means 07-03 doesn't need to modify this file (plan-success-criterion: "07-03 can compose <App> from useChatSession + PreChatNameScreen without modifying either file from this plan").
- **`<input disabled={disabled}>` is wired but not yet enforced by tests.** The tests focus on validation correctness (the load-bearing UFE-02 contract); `disabled`-during-POST is a 07-03 concern. The prop is in the surface to keep the file stable.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] Test harness missing VITE_* env stubs**
- **Found during:** Task 1 (Vitest GREEN run)
- **Issue:** `src/test/setup.ts` (shipped by 07-01) doesn't stub `VITE_BACKEND_URL` or `VITE_CHATKIT_DOMAIN_KEY`. The 07-01 BrandMark test passed because it doesn't transitively import `lib/config.ts`. The new `useChatSession.test.ts` does (via `import { useChatSession } from "../useChatSession"` → `import { AGENTKIT_SESSION_API_URL } from "../lib/config"` → `required(...)` throws on missing env at module load — T-07-01-01 mitigation working as designed). Result: test file fails to load with "Missing required env var: VITE_BACKEND_URL" before any test runs.
- **Fix:** Added two `vi.stubEnv(...)` calls at the top of `src/test/setup.ts`, BEFORE the `afterEach(cleanup)` block, so the stubs are active by the time any test file's imports execute. Comment documents the T-07-01-01 rationale and the call ordering requirement.
- **Files modified:** `services/user-frontend/src/test/setup.ts`
- **Verification:** `useChatSession.test.ts` runs all 5 tests green; full suite (BrandMark + useChatSession + PreChatNameScreen) runs 16 green; `npm run lint` clean; `npm run build` exits 0. Future plans (07-03/04/05) don't need to re-add these stubs.
- **Committed in:** `a8c2ac2` (Task 1 GREEN commit — bundled with the hook implementation since the harness fix is what unblocks the GREEN run).

---

**Total deviations:** 1 auto-fixed (Rule 3 — blocking).
**Impact on plan:** Single harness fix that unblocks every future user-FE plan; no scope creep.

## Issues Encountered

- **None substantive.** RTL 16.3.2 + `userEvent.setup()` 14.6.1 worked exactly per the plan-spec sketch — `await user.type(input, "  Alice  ")` then `await user.click(button)` flushed all React state correctly; no `act` warnings; no async-typing surprises.

## Threat-Model Compliance

- **T-07-02-01 (XSS via user_name on admin FE re-render):** Mitigated. Backend stores verbatim; admin FE will render via React text content. The user FE's role here is to clamp at the DOM level via `maxLength={50}` so a 200KB hostile payload never even leaves the browser. Verified by Test 4 (`maxLength=50` attribute assertion).
- **T-07-02-02 (DoS via 200KB+ name):** Mitigated. `maxLength={50}` enforces at the DOM level; D-21 trim discards leading/trailing whitespace before submit (Test 6). Backend caps at 1-100 (Phase 4 D-19) as defense-in-depth.
- **T-07-02-03 (Info disclosure via fetch error to wrong host):** Mitigated. URL comes from `AGENTKIT_SESSION_API_URL` which is built from `VITE_BACKEND_URL` and hard-fails at module load (T-07-01-01 / 07-01 carry-forward).
- **T-07-02-04 (Spoofing via session fixation):** Accepted. Phase 4 D-04 backend mints fresh cookie per session POST; FE has no role in cookie generation.

## TDD Gate Compliance

Plan frontmatter `type: execute`; both tasks have `type="auto" tdd="true"`. The TDD RED → GREEN cycle is verifiable in `git log`:

1. `87702fe` test(07-02): add failing test for useChatSession hook (RED — module-resolution failure)
2. `a8c2ac2` feat(07-02): implement useChatSession hook ... (GREEN — 5 tests pass)
3. `b1847bd` test(07-02): add failing tests for PreChatNameScreen (RED — module-resolution failure)
4. `05cca0b` feat(07-02): implement PreChatNameScreen ... (GREEN — 9 tests pass)

Each `test(...)` commit precedes its matching `feat(...)` commit; no REFACTOR commits this plan (RTL test runs proved both implementations clean on first GREEN; no cleanup pass needed).

## Next Plan Readiness

- **07-03 (ChatKit panel mount):** Can compose `<App>` from `useChatSession` + `<PreChatNameScreen>` + `<ChatKitPanel>` without modifying either file from this plan. Pass `error` from the hook's `onError` callback into `<PreChatNameScreen error={...} />`, and call `expireSession()` from the panel's `onError` handler when status 401. Pass `disabled` while a `beginSession` is in flight.
- **07-04 (attachment + theme polish):** No direct dependency; the polish work targets `<ChatKitPanel>` configuration, not the pre-chat surface.
- **07-05 (user-FE smoke):** Vitest harness unchanged; the env-stub fix in `setup.ts` is the only cross-cutting hand-off and it's already in place.
- **D-13 supersedence enforcement:** `grep -rE "Triage|OrderLookup|Catalog|Returns|Connecting you with" services/user-frontend/src/` returns zero matches. UFE-05 supersedence remains intact through this plan; future user-FE plans must not add agent-metadata strings.

## Operational Notes

- **Tests ran via transient `docker run --rm node:22-alpine`** with the worktree bind-mounted at `/app`. Same approach as 07-01 (the running compose stack belongs to the main worktree's nginx production image; the production container lacks node/npm). `npm install` placed deps in `services/user-frontend/node_modules/` inside this worktree (not committed; resolved by `package-lock.json` from 07-01). Functionally equivalent to `docker compose exec -T user-frontend npm run test` in the canonical dev workflow.
- **`userEvent.setup()` is required** in RTL 14+; the legacy `userEvent.type(...)` direct-call API is deprecated. Both Task 2 tests use `const user = userEvent.setup();` then `await user.type(...)` / `await user.click(...)`.

## Self-Check: PASSED

Verified the following before returning:
- `services/user-frontend/src/hooks/useChatSession.ts` exists (FOUND).
- `services/user-frontend/src/hooks/__tests__/useChatSession.test.ts` exists (FOUND).
- `services/user-frontend/src/components/PreChatNameScreen.tsx` exists (FOUND).
- `services/user-frontend/src/components/__tests__/PreChatNameScreen.test.tsx` exists (FOUND).
- `services/user-frontend/src/test/setup.ts` modified (vi.stubEnv lines present) (FOUND).
- Commit `87702fe` (Task 1 RED) exists in `git log` (FOUND).
- Commit `a8c2ac2` (Task 1 GREEN) exists in `git log` (FOUND).
- Commit `b1847bd` (Task 2 RED) exists in `git log` (FOUND).
- Commit `05cca0b` (Task 2 GREEN) exists in `git log` (FOUND).
- D-13 supersedence sweep `grep -rE "Triage|OrderLookup|Catalog|Returns|Connecting you with" services/user-frontend/src/` returns zero matches (FOUND).
- Full Vitest run: 16 tests pass across 3 files (FOUND).
- `npm run lint` exits 0 (FOUND).
- `npm run build` exits 0 (FOUND).

---
*Phase: 07-frontends-user-chat-admin-panel*
*Completed: 2026-05-05*
