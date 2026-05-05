---
phase: 07-frontends-user-chat-admin-panel
reviewed: 2026-05-05T12:00:00Z
depth: standard
files_reviewed: 73
files_reviewed_list:
  - .env.example
  - Makefile
  - docker-compose.override.yml
  - services/admin-frontend/package.json
  - services/admin-frontend/src/App.tsx
  - services/admin-frontend/src/components/agents/ModelDropdown.tsx
  - services/admin-frontend/src/components/agents/PromptEditor.tsx
  - services/admin-frontend/src/components/auth/ProtectedRoute.tsx
  - services/admin-frontend/src/components/auth/SignInForm.tsx
  - services/admin-frontend/src/components/auth/__tests__/ProtectedRoute.test.tsx
  - services/admin-frontend/src/components/auth/__tests__/SignInForm.test.tsx
  - services/admin-frontend/src/components/common/ScrollToTop.tsx
  - services/admin-frontend/src/components/conversations/AgentNamePill.tsx
  - services/admin-frontend/src/components/conversations/ChatHistoryCard.tsx
  - services/admin-frontend/src/components/conversations/ConversationInfoCard.tsx
  - services/admin-frontend/src/components/conversations/DateRangePicker.tsx
  - services/admin-frontend/src/components/conversations/FilterBar.tsx
  - services/admin-frontend/src/components/conversations/FilterChip.tsx
  - services/admin-frontend/src/components/conversations/JumpToLatestPill.tsx
  - services/admin-frontend/src/components/conversations/LiveToggle.tsx
  - services/admin-frontend/src/components/conversations/MessageBubble.tsx
  - services/admin-frontend/src/components/conversations/ToolCallCard.tsx
  - services/admin-frontend/src/components/conversations/TurnDetailCard.tsx
  - services/admin-frontend/src/components/conversations/__tests__/ChatHistoryCard.test.tsx
  - services/admin-frontend/src/components/conversations/__tests__/FilterChip.test.tsx
  - services/admin-frontend/src/components/conversations/__tests__/JumpToLatestPill.test.tsx
  - services/admin-frontend/src/components/conversations/__tests__/LiveToggle.test.tsx
  - services/admin-frontend/src/components/conversations/__tests__/ToolCallCard.test.tsx
  - services/admin-frontend/src/components/dashboard/DurationHistogram.tsx
  - services/admin-frontend/src/components/dashboard/KpiSparkline.tsx
  - services/admin-frontend/src/components/dashboard/KpiTile.tsx
  - services/admin-frontend/src/components/dashboard/LatencyChart.tsx
  - services/admin-frontend/src/components/dashboard/RangeGranularityDropdown.tsx
  - services/admin-frontend/src/components/dashboard/ToolUsageChart.tsx
  - services/admin-frontend/src/components/dashboard/VolumeChart.tsx
  - services/admin-frontend/src/components/dashboard/__tests__/KpiTile.test.tsx
  - services/admin-frontend/src/components/dashboard/__tests__/RangeGranularityDropdown.test.tsx
  - services/admin-frontend/src/components/form/CustomDropdown.tsx
  - services/admin-frontend/src/components/form/__tests__/CustomDropdown.test.tsx
  - services/admin-frontend/src/components/shared/ConfirmDialog.tsx
  - services/admin-frontend/src/components/shared/EmptyState.tsx
  - services/admin-frontend/src/components/shared/ErrorPanel.tsx
  - services/admin-frontend/src/components/shared/SkeletonChart.tsx
  - services/admin-frontend/src/components/shared/SkeletonKpi.tsx
  - services/admin-frontend/src/components/shared/SkeletonRow.tsx
  - services/admin-frontend/src/components/shared/Toast.tsx
  - services/admin-frontend/src/context/SidebarContext.tsx
  - services/admin-frontend/src/context/ThemeContext.tsx
  - services/admin-frontend/src/context/__tests__/ThemeContext.test.tsx
  - services/admin-frontend/src/hooks/__tests__/useConversationStream.test.tsx
  - services/admin-frontend/src/hooks/__tests__/useFiltersUrl.test.tsx
  - services/admin-frontend/src/hooks/useAvailableModels.ts
  - services/admin-frontend/src/hooks/useConversationStream.ts
  - services/admin-frontend/src/hooks/useDashboardRange.ts
  - services/admin-frontend/src/hooks/useFiltersUrl.ts
  - services/admin-frontend/src/index.css
  - services/admin-frontend/src/layout/AppHeader.tsx
  - services/admin-frontend/src/layout/AppLayout.tsx
  - services/admin-frontend/src/layout/AppSidebar.tsx
  - services/admin-frontend/src/layout/Backdrop.tsx
  - services/admin-frontend/src/layout/__tests__/AppLayout.test.tsx
  - services/admin-frontend/src/lib/__tests__/apiClient.test.ts
  - services/admin-frontend/src/lib/__tests__/jwt.test.ts
  - services/admin-frontend/src/lib/apiClient.ts
  - services/admin-frontend/src/lib/jwt.ts
  - services/admin-frontend/src/lib/queryClient.ts
  - services/admin-frontend/src/main.tsx
  - services/admin-frontend/src/pages/Agents/Edit.tsx
  - services/admin-frontend/src/pages/Agents/List.tsx
  - services/admin-frontend/src/pages/Agents/__tests__/AgentEditPage.test.tsx
  - services/admin-frontend/src/pages/Agents/__tests__/AgentsListPage.test.tsx
  - services/admin-frontend/src/pages/AuthPages/SignIn.tsx
  - services/admin-frontend/src/pages/Conversations/Detail.tsx
  - services/admin-frontend/src/pages/Conversations/List.tsx
  - services/admin-frontend/src/pages/Conversations/__tests__/ConversationDetailPage.test.tsx
  - services/admin-frontend/src/pages/Conversations/__tests__/ConversationsListPage.test.tsx
  - services/admin-frontend/src/pages/Dashboard/Home.tsx
  - services/admin-frontend/src/pages/Dashboard/__tests__/DashboardPage.test.tsx
  - services/admin-frontend/src/pages/OtherPage/NotFound.tsx
  - services/admin-frontend/src/test/__tests__/suite-shape.test.ts
  - services/admin-frontend/src/test/mockWebSocket.ts
  - services/admin-frontend/src/test/renderWithQueryClient.tsx
  - services/admin-frontend/src/test/setup.ts
  - services/admin-frontend/src/types/api.ts
  - services/admin-frontend/src/vite-env.d.ts
  - services/admin-frontend/vitest.config.ts
  - services/backend/app/api/admin/schemas.py
  - services/backend/app/persistence/repos/stats.py
  - services/backend/tests/test_admin_stats_overview.py
  - services/user-frontend/package.json
  - services/user-frontend/src/App.tsx
  - services/user-frontend/src/components/BrandMark.tsx
  - services/user-frontend/src/components/ChatKitErrorFallback.tsx
  - services/user-frontend/src/components/ChatKitPanel.tsx
  - services/user-frontend/src/components/Home.tsx
  - services/user-frontend/src/components/PreChatNameScreen.tsx
  - services/user-frontend/src/components/ThemeToggle.tsx
  - services/user-frontend/src/components/__tests__/App.test.tsx
  - services/user-frontend/src/components/__tests__/BrandMark.test.tsx
  - services/user-frontend/src/components/__tests__/ChatKitErrorFallback.test.tsx
  - services/user-frontend/src/components/__tests__/ChatKitPanel.test.tsx
  - services/user-frontend/src/components/__tests__/PreChatNameScreen.test.tsx
  - services/user-frontend/src/hooks/__tests__/useChatSession.test.ts
  - services/user-frontend/src/hooks/useChatSession.ts
  - services/user-frontend/src/hooks/useColorScheme.ts
  - services/user-frontend/src/index.css
  - services/user-frontend/src/lib/config.ts
  - services/user-frontend/src/lib/uploads.ts
  - services/user-frontend/src/test/__tests__/suite-shape.test.ts
  - services/user-frontend/src/test/setup.ts
  - services/user-frontend/src/vite-env.d.ts
  - services/user-frontend/tailwind.config.js
  - services/user-frontend/vitest.config.ts
findings:
  critical: 0
  warning: 9
  info: 11
  total: 20
status: issues_found
---

# Phase 7: Code Review Report

**Reviewed:** 2026-05-05T12:00:00Z
**Depth:** standard
**Files Reviewed:** 73
**Status:** issues_found

## Summary

Phase 7 ships the user-FE (ChatKit panel + pre-chat) and the admin-FE (auth, layout, dashboard, conversations list, conversation detail with live WS streaming, agents) plus a small backend extension to `/api/admin/stats/overview` adding `kpi_sparklines`.

The codebase shows strong engineering hygiene in the high-risk areas: every dynamic-text render path is text-content (no `dangerouslySetInnerHTML`, no `eval`); the WS hook is the single writer to the conversation cache through `setQueryData` (Pitfall #15); the SignIn form correctly sanitises `?redirect=` against `//evil.com` and `javascript:`; the backend `kpi_sparklines` SQL keeps `org_id` filtering on every query and applies `_to_float` at the percentile_cont boundary (Pitfall F).

That said, several real defects exist in the WS reconnect lifecycle, URL-state handling, date-range picker timezone semantics, an empty-state initial-render bug in `ChatHistoryCard`, and a few smaller correctness issues. None reach BLOCKER status (no auth bypass, no data-loss, no SQL injection), but **WR-01** (ChatHistoryCard observer never installs from empty-state initial render) and **WR-02** (WS reconnect attempts not reset on conversationId change) are user-visible and warrant fixing before the demo.

## Warnings

### WR-01: `ChatHistoryCard` IntersectionObserver never installs when the component mounts in empty-state, producing a permanently-stale `JumpToLatestPill`

**File:** `services/admin-frontend/src/components/conversations/ChatHistoryCard.tsx:34-43`
**Issue:** The observer-installer `useEffect` has `[]` deps and reads `bottomAnchorRef.current`. When the parent renders this component with `messages.length === 0`, the early return at line 61-70 emits the empty-state branch — the JSX with `bottomAnchorRef` is never mounted, so `anchor` is null on first effect run and the effect bails out. When messages then arrive, the component re-renders the scrollable JSX (which now contains `bottomAnchorRef`), but the empty-deps `useEffect` does not re-run, so the observer is never installed. `isAtBottom` is stuck at its default `true` for the lifetime of the component, meaning `JumpToLatestPill` never renders even when the user scrolls up.

This is a real UX defect for any conversation that begins with zero turns and accumulates turns via the WS handler — the initial mount via the snapshot is the *normal* live-mode path.

**Fix:** Move the observer install into a layout effect with a real dep (e.g., a state flag set from the messages.length>0 branch), or simply move the empty-state branch *inside* the relative wrapper and conditionally render the scrollable area, so the bottom anchor is always present in the DOM:

```tsx
// Option A: always mount the anchor; empty state lives inside the wrapper
return (
  <div className="relative rounded-2xl bg-white dark:bg-gray-dark flex-1 min-h-0 overflow-hidden">
    <div ref={scrollContainerRef} className="h-full overflow-y-auto p-6 space-y-4">
      {messages.length === 0 ? (
        <EmptyState heading="Conversation hasn't started." message="Waiting for the first message." />
      ) : (
        messages.map((m) => <MessageBubble key={m.id} message={m} />)
      )}
      <div ref={bottomAnchorRef} className="h-1" />
    </div>
    {!isAtBottom && messages.length > 0 && <JumpToLatestPill onClick={jumpToLatest} />}
  </div>
);
```

The existing test (`ChatHistoryCard.test.tsx`) mounts with non-empty messages so it does not catch this case; add a test that mounts with `[]`, then re-renders with messages, and asserts the observer is installed.

---

### WR-02: `useConversationStream` carries reconnect-attempt count across conversation IDs, producing inflated initial backoff after navigation

**File:** `services/admin-frontend/src/hooks/useConversationStream.ts:54, 134-141`
**Issue:** `reconnectAttemptRef` is declared with `useRef(0)` at hook-scope (lines 54-55), so its `.current` value persists across cleanups. When the user navigates from `/conversations/c-1` (where `attempt` may have climbed to 4 → 16s delay) to `/conversations/c-2`, the cleanup function runs (`cancelled=true`, `clearTimeout`, `ws.close()`), and the new effect run calls `connect()` immediately for c-2 — but if the new socket fails to open before `ws.onopen` fires (rare race), the `onclose` handler will call `scheduleReconnect()` with `attempt = 4` (the c-1 leftover), producing a 16-second initial delay for what should be a fresh c-2 connection. Same applies if the user toggles `live` off then back on.

**Fix:** Reset the ref inside the effect setup, before `connect()` runs:

```ts
useEffect(() => {
  if (!enabled) return;
  reconnectAttemptRef.current = 0;          // <-- add
  reconnectTimerRef.current = null;          // <-- add (defensive)
  let cancelled = false;
  // ... existing connect/scheduleReconnect logic ...
}, [conversationId, enabled, queryClient]);
```

Add a test that opens c-1, dispatches a close to bump attempt, unmounts, remounts with c-2, dispatches a close, and asserts the next reconnect timer is scheduled at 1000ms (not 16000ms).

---

### WR-03: `useFiltersUrl` produces `NaN` for `page`/`page_size` on tampered or malformed URLs, propagating into the API request and disabling pagination buttons incorrectly

**File:** `services/admin-frontend/src/hooks/useFiltersUrl.ts:48-49`
**Issue:** `Number(params.get("page") ?? 1)` returns `NaN` for any non-numeric input (e.g., `?page=foo`). Downstream:
- `buildConversationsQueryString` then writes `page=NaN` into the request URL → backend 422 → ErrorPanel.
- In `Conversations/List.tsx:275-276`, `disabled={filters.page <= 1}` evaluates to `false` (NaN comparisons are always false), so the Previous button stays clickable; clicking it computes `filters.page - 1 = NaN`, sends `page=NaN`, repeats the failure.

`page_size` has the same pathology and additionally feeds the `<select>` value, which surfaces as a React controlled-vs-uncontrolled mismatch in the dev console.

**Fix:** Guard with a finite-number coercion fallback:

```ts
const parseIntFallback = (raw: string | null, fallback: number): number => {
  const n = raw === null ? fallback : Number(raw);
  return Number.isFinite(n) && n > 0 ? Math.floor(n) : fallback;
};
// ...
page: parseIntFallback(params.get("page"), 1),
page_size: parseIntFallback(params.get("page_size"), 50),
```

Add a defense-in-depth allowlist for `page_size` (matching the dropdown's `[20, 50, 100, 200]`) so a tampered URL can't cause a backend resource-exhaustion request.

---

### WR-04: `DateRangePicker` round-trips ISO date strings through `Date.toISOString()`, producing the wrong day for users east of UTC

**File:** `services/admin-frontend/src/components/conversations/DateRangePicker.tsx:22-28`
**Issue:** `toIso(d)` calls `d.toISOString().slice(0, 10)`. The `DayPicker` widget yields a `Date` whose calendar fields reflect the user's local timezone — for a user in Tokyo (UTC+9) selecting "April 30, 2026", the resulting `Date` is `2026-04-30T00:00:00+09:00`. `toISOString()` converts to UTC, which lands on `2026-04-29T15:00:00Z`, and `.slice(0, 10)` returns `"2026-04-29"`. The filter chip and outgoing query both lie about the user's intent.

`fromIso` is the symmetric problem: `new Date("2026-04-30")` is parsed as UTC midnight, and the calendar widget renders it in local time → for users east of UTC the highlighted date appears as "April 29" or "April 30" depending on the hour.

**Fix:** Use the local-calendar formatting helpers (no `toISOString`):

```ts
function toIso(d: Date | undefined): string | null {
  if (!d) return null;
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${y}-${m}-${day}`;
}

function fromIso(s: string | null): Date | undefined {
  if (!s) return undefined;
  const [y, m, d] = s.split("-").map(Number);
  return new Date(y, m - 1, d); // local-time midnight, no timezone shift
}
```

Add a test that pins the system tz to a non-UTC zone (Vitest `vi.useFakeTimers` doesn't help here; use `process.env.TZ = 'Asia/Tokyo'` in setup) and asserts round-trip stability.

---

### WR-05: `from`/`to` filter chip is hidden when only one bound is set, but the URL keeps the bound and the backend filters by it — user has no UI to clear it

**File:** `services/admin-frontend/src/pages/Conversations/List.tsx:88-89`
**Issue:** The chip render is gated on `if (filters.from && filters.to)`. If the URL ends up with only `?from=2026-04-01` (e.g., user shares a half-completed picker selection, or the date picker writes asymmetrically during an interaction), the chip is suppressed but `buildConversationsQueryString` still emits `from=2026-04-01` to the backend (per `useFiltersUrl.ts:76` `if (f.from) p.set(...)`). The result list narrows to the from-bound but the user sees no chip and no way to clear it without manually editing the URL.

**Fix:** Render distinct chips for the half-set cases:

```ts
if (filters.from && filters.to)
  chips.push({ key: "from", label: `${filters.from} → ${filters.to}` });
else if (filters.from)
  chips.push({ key: "from", label: `From ${filters.from}` });
else if (filters.to)
  chips.push({ key: "to", label: `Until ${filters.to}` });
```

The dismiss handler already covers the `from` case (clears both). Extend it to clear `to` symmetrically when the user dismisses the to-only chip.

---

### WR-06: `FilterBar` user-name input does not sync from URL changes, leaving stale text after external clears (chip dismiss, browser back/forward)

**File:** `services/admin-frontend/src/components/conversations/FilterBar.tsx:31-42`
**Issue:** `localUserName` is initialised from `filters.user_name ?? ""` only on mount. When the user clicks the user-name chip's X (which calls `clearFilter("user_name")` and rewrites the URL), the URL no longer contains `user_name`, and `useFiltersUrl().filters.user_name` becomes `null`, but `localUserName` retains the old value. The input box still shows the old name even though the chip is gone — visual inconsistency. Same applies to browser Back/Forward navigation.

The `eslint-disable-next-line react-hooks/exhaustive-deps` masks the missing dep that would have caught this.

**Fix:** Sync `localUserName` from URL when it changes externally (and only when not actively typing):

```ts
useEffect(() => {
  setLocalUserName(filters.user_name ?? "");
}, [filters.user_name]);
```

Combine with the existing debounce by gating the debounced push on whether the value actually differs from the URL state — the existing equality check already handles that.

---

### WR-07: `apiClient.apiFetch` returns the 401 response after triggering a navigation, causing TanStack Query to retry twice and surface a transient error during the redirect

**File:** `services/admin-frontend/src/lib/apiClient.ts:27-38`
**Issue:** On 401, `apiFetch` clears the JWT, sets `window.location.href = "/login?..."`, then *returns the response object*. Callers (every `useQuery` queryFn) then run `if (!res.ok) throw new Error(...)` — TanStack Query interprets this as a transient error, retries 2 more times per `queryClient.ts:20`. Each retry repeats the cycle. On a slow network, `window.location.href` doesn't navigate immediately, and the user briefly sees `ErrorPanel` ("Failed to load…") flashing before the SPA tears down. The retries also generate two extra 401s server-side in the logs for every legitimate session expiry.

Lower-impact: redirecting from `/login` (e.g., a 401 on a stale token while the user is on `/login` itself) sends `?redirect=/login`, which the SignInForm sanitises to `/dashboard` — fine — but the cycle is wasteful.

**Fix:** Throw a sentinel error instead of returning the response, and add `retry: (count, error) => !(error instanceof UnauthorizedError) && count < 2` to the QueryClient defaults:

```ts
export class UnauthorizedError extends Error {
  constructor() { super("Unauthorized"); this.name = "UnauthorizedError"; }
}

if (res.status === 401) {
  localStorage.removeItem("jwt");
  const redirect = encodeURIComponent(window.location.pathname || "/");
  window.location.href = `/login?redirect=${redirect}`;
  throw new UnauthorizedError();
}
```

```ts
// queryClient.ts
queries: {
  retry: (count, error) =>
    !(error instanceof UnauthorizedError) && count < 2,
  // ...
}
```

---

### WR-08: `useChatSession`'s `beginSession` `useCallback` lists `[opts]` as a dep — the consumer (`App.tsx`) passes a fresh object literal every render, so `beginSession` identity changes every render and the memoization is dead

**File:** `services/user-frontend/src/hooks/useChatSession.ts:27-54`, `services/user-frontend/src/App.tsx:43-45`
**Issue:** `useChatSession({ onError: handleSessionError })` creates a fresh object each render. Inside `useChatSession`, `useCallback(..., [opts])` reads `opts.onError?.(...)`, so the callback identity changes every render. `App.handleNameSubmit` then has `[beginSession]` as a dep, so it too changes identity every render, and `<PreChatNameScreen onSubmit={handleNameSubmit}>` receives a new prop every render.

In v1 this is harmless because none of the consumers rely on referential equality (no `React.memo`, no `useEffect` deps on `beginSession`). But it defeats the apparent intent of `useCallback` and will surface as a real bug the first time someone wraps a downstream component in `memo`.

**Fix:** Either (a) destructure `onError` out of `opts` and dep on it directly, or (b) hoist the callback into a stable ref:

```ts
export function useChatSession({ onError }: UseChatSessionOptions = {}) {
  const onErrorRef = useRef(onError);
  useEffect(() => { onErrorRef.current = onError; }, [onError]);

  const beginSession = useCallback(async (submittedName: string) => {
    try {
      const res = await fetch(/* ... */);
      if (!res.ok) {
        onErrorRef.current?.({ status: res.status, message: `Session POST failed (${res.status})` });
        return;
      }
      // ...
    } catch (err) {
      onErrorRef.current?.({ status: 0, message: err instanceof Error ? err.message : "Network error" });
    }
  }, []);
  // ...
}
```

---

### WR-09: WebSocket URL injection: `conversationId` from React Router params is interpolated into the WS URL without `encodeURIComponent`

**File:** `services/admin-frontend/src/hooks/useConversationStream.ts:68`
**Issue:** `${import.meta.env.VITE_BACKEND_URL.replace(/^http/, "ws")}/api/admin/ws/conversations/${conversationId}` directly interpolates the route param. UUIDs from the backend are URL-safe, so the realistic user-facing risk is minimal — but a tampered URL like `/conversations/foo%2F..%2Fadmin%2Fws%2Fother-id` would, after the WebSocket constructor decodes percent-escapes, target a different endpoint. Backend should reject it but defense-in-depth is cheap here.

Additionally, if `VITE_BACKEND_URL` is set to `https://example.com:8000` (note `https`), the `.replace(/^http/, "ws")` produces `wss://example.com:8000` — correct. But if it's `httpx://...` (typo) the regex still matches the leading `http` and silently produces `wsx://...`, which the WebSocket constructor will throw on with an unhelpful error.

**Fix:**
```ts
const base = import.meta.env.VITE_BACKEND_URL;
const wsBase = base.startsWith("https") ? "wss" + base.slice(5)
             : base.startsWith("http") ? "ws" + base.slice(4)
             : base; // throw or assert in dev
const url = `${wsBase}/api/admin/ws/conversations/${encodeURIComponent(conversationId)}`;
```

## Info

### IN-01: `decodeJwt` uses raw `atob` without UTF-8 normalisation; tokens with non-ASCII payload claims (e.g., a Unicode email in `sub`) will mis-decode or throw

**File:** `services/admin-frontend/src/lib/jwt.ts:19`
**Issue:** `atob(...)` returns a binary string where each char is one byte. `JSON.parse` on that string treats it as UTF-16, so multi-byte UTF-8 sequences in the JSON payload are mis-interpreted. For the v1 single-admin seeded with `admin@example.com` this is fine, but the AppHeader displays `decodeJwt(jwt)?.sub` as the admin email — if a fork's admin email contains non-ASCII characters, the topbar will render mojibake.

**Fix:** Replace with the standard base64url-to-utf8 idiom:

```ts
const json = decodeURIComponent(
  atob(payloadB64.replace(/-/g, "+").replace(/_/g, "/"))
    .split("")
    .map((c) => "%" + c.charCodeAt(0).toString(16).padStart(2, "0"))
    .join("")
);
```

Or use `TextDecoder` if the runtime guarantees Uint8Array support.

---

### IN-02: `SidebarProvider` is mounted twice (top-level in `main.tsx` and again inside `AppLayout`) — the outer instance is dead context

**File:** `services/admin-frontend/src/main.tsx:15-17`, `services/admin-frontend/src/layout/AppLayout.tsx:33-39`
**Issue:** `main.tsx` wraps `<App />` in `<SidebarProvider>`, but `AppLayout` (which is the only consumer of `useSidebar`) wraps its own `<LayoutContent />` in a fresh `<SidebarProvider>`. The inner provider shadows the outer one, so the outer mount holds state nobody reads. Inherited from upstream TailAdmin verbatim copy; harmless but confusing.

**Fix:** Remove the `<SidebarProvider>` wrapper from `main.tsx`. Keep `<ThemeProvider>` since both `AppHeader` (inside `AppLayout`) AND `SignInForm` (NOT inside `AppLayout`) need it; the SignIn route renders OUTSIDE `<AppLayout>` per `App.tsx:56`. (Actually verify: the SignInForm doesn't currently use `useTheme()`, so even ThemeProvider could in theory be moved inside AppLayout — but keeping it at root is harmless and forward-compatible.)

---

### IN-03: `useConversationStream` logs every reconnect attempt via `console.log` — production console pollution

**File:** `services/admin-frontend/src/hooks/useConversationStream.ts:123-125`
**Issue:** `console.log("[ws] reconnect attempt ...")` runs unconditionally. For a long-running admin tab in a flaky-network demo, this adds noise to the production console. The WS error path (`console.error`) is fine to keep visible.

**Fix:** Guard with `if (import.meta.env.DEV) console.log(...)` or remove entirely (the reconnect is silent by design per D-11).

---

### IN-04: `ConversationInfoCard` and `TurnDetailCard` render raw ISO timestamps (`2026-05-04T10:00:01.150Z`) directly as user-facing values

**File:** `services/admin-frontend/src/components/conversations/ConversationInfoCard.tsx:30-34`, `services/admin-frontend/src/components/conversations/TurnDetailCard.tsx:35-37`
**Issue:** "Started at: 2026-05-04T10:00:01.150Z" / "Last activity: 2026-05-04T10:00:01Z" is unreadable for an admin user. `MessageBubble` already formats relative times — apply the same treatment to these cards.

**Fix:** Use a shared `formatTimestamp(iso, mode: "absolute" | "relative")` helper that produces `"May 4, 2026, 10:00 AM"` for absolute and `"5 minutes ago"` for relative. Toggle on hover (matching the bubble UX).

---

### IN-05: `formatRelative` is duplicated verbatim across `MessageBubble.tsx`, `Agents/List.tsx`, and `Conversations/List.tsx`

**File:** `services/admin-frontend/src/components/conversations/MessageBubble.tsx:80-89`, `services/admin-frontend/src/pages/Agents/List.tsx:18-27`, `services/admin-frontend/src/pages/Conversations/List.tsx:57-67`
**Issue:** Three byte-identical copies of the same `formatRelative(iso)` function. A future spec change ("show seconds when < 1 minute") would require touching all three.

**Fix:** Extract into `services/admin-frontend/src/lib/datetime.ts` and import.

---

### IN-06: `RangeGranularityDropdown` `<select>` value is the user-facing label string instead of the `range/granularity` tuple, making URL-driven re-render fragile

**File:** `services/admin-frontend/src/components/dashboard/RangeGranularityDropdown.tsx:32-49`
**Issue:** The select's `value` is a label string (`"Last 24h — hourly"`), and the parser does `PRESETS.find((p) => p.label === e.target.value)`. If the label copy ever changes (a UI-SPEC tweak), the matching breaks silently. Also: `currentLabel` falls back to `"Custom range…"` for any range that doesn't match a preset (e.g., URL-state `?range=24h&granularity=day` — a valid backend pairing but not in the preset set), so the dropdown silently rewrites the user's URL state via the next change.

**Fix:** Use a stable opaque `value` (e.g., `"24h-hour"`) and lookup table:

```ts
const PRESETS = {
  "24h-hour": { range: "24h", granularity: "hour", label: "Last 24h — hourly" },
  // ...
} as const;
```

---

### IN-07: `tailwind.config.js` (user-FE) declares `fontFamily.sans: ["Inter", ...]` but `index.html` does not preload the Inter font — `font-family: 'Inter'` falls through to system-ui

**File:** `services/user-frontend/index.html:1-13`, `services/user-frontend/src/index.css:7`
**Issue:** The CSS references Inter but no `<link rel="preconnect" href="https://fonts.googleapis.com">` / `<link href="...Inter...">` in `index.html`, and no local Inter font file in `public/`. Browsers silently fall back to the system stack — visually fine, but the design intent (per UI-SPEC) is unmet.

**Fix:** Add the Google Fonts link to `index.html` (matches the admin-FE's Outfit font import in `services/admin-frontend/src/index.css:5`), or vendor the font and reference it via `@font-face`.

---

### IN-08: `KpiSparkline` returns `null` for empty data, but the `KpiTile` layout reserves no fallback height — the tile collapses 60px when sparkline absent

**File:** `services/admin-frontend/src/components/dashboard/KpiSparkline.tsx:25-26`
**Issue:** The early-return `if (data.length === 0) return null;` is intentional per the comment, but the parent `KpiTile` doesn't compensate. Tiles with sparkline data are 60px taller than tiles without — the KPI strip becomes ragged. This is documented as intended ("test 8 verifies this") but worth flagging as a UX issue if the demo backend returns an empty sparkline for any KPI.

**Fix:** Either always render a placeholder (e.g., `<div className="h-[60px] flex items-center justify-center text-xs text-gray-400">No trend data</div>`), or have `KpiTile` lock total height with `min-h-[…]`.

---

### IN-09: Test `KpiTile.test.tsx` "null delta renders '—'" probes `dashCount >= 2` — a brittle assertion that doesn't anchor to specific render slots

**File:** `services/admin-frontend/src/components/dashboard/__tests__/KpiTile.test.tsx:32-45`
**Issue:** The test counts em-dashes in the entire container and asserts `>= 2`. If a future refactor introduces an em-dash anywhere else in the tile (e.g., in the metric label), the count goes up and the test silently passes for the wrong reason. The test would also miss a regression that drops one of the two em-dashes.

**Fix:** Anchor the assertion to specific elements: `expect(screen.getByText('— —')).toBeInTheDocument()` for the combined arrow+delta span, and `expect(screen.getByText(/vs prev: 0/)).toBeInTheDocument()` for the previous-value subtext.

---

### IN-10: `apiClient.apiFetch` always sends `Content-Type: application/json` even for GETs without a body

**File:** `services/admin-frontend/src/lib/apiClient.ts:21-24`
**Issue:** GET requests don't carry a body, so `Content-Type: application/json` is meaningless and may confuse some upstream proxies / WAFs. Most real-world libraries omit it for GET. Cosmetic, no functional impact in this stack.

**Fix:** Only set `Content-Type` when `init?.body` is present:

```ts
headers: {
  ...(init?.body ? { "Content-Type": "application/json" } : {}),
  ...(jwt ? { Authorization: `Bearer ${jwt}` } : {}),
  ...init?.headers,
},
```

---

### IN-11: Backend `_kpi_sparklines` casts `func.count(...)` rows via `float(int(r.n))` — the int round-trip is unnecessary

**File:** `services/backend/app/persistence/repos/stats.py:166-167, 183-184`
**Issue:** `float(int(r.n))` for `total_conversations` and `total_messages` series — `r.n` is already a Python int from `func.count(...)`, so `int(r.n)` is a no-op and `float(int(...))` is the same as `float(r.n)`. Cosmetic.

**Fix:** Use `float(r.n)` directly. Or, given `SparklineBucket.value` accepts `float | None` and counts are always-positive, consider keeping `int` if a wire-shape change to the schema is in scope (it likely isn't for v1, given populate_by_name considerations).

---

_Reviewed: 2026-05-05T12:00:00Z_
_Reviewer: Claude (gsd-code-reviewer)_
_Depth: standard_
