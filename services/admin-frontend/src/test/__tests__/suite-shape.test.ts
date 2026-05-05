import { existsSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";

// Regression guard for the admin-frontend Phase 7 test inventory.
// Each plan that ships tests adds (or grows) entries here; if a future
// refactor moves or deletes one of these files, the suite-shape test
// fails fast and forces a deliberate decision rather than silent loss
// of coverage.
//
// Note: hook tests (useFiltersUrl, useConversationStream) use the .tsx
// extension because they render React components via @testing-library
// — the plan-spec listed them as .ts; this file mirrors disk reality.
const EXPECTED_TEST_FILES = [
  // 07-06 — lib + setup
  "src/lib/__tests__/apiClient.test.ts",
  "src/lib/__tests__/jwt.test.ts",
  // 07-07 — auth + layout
  "src/components/auth/__tests__/SignInForm.test.tsx",
  "src/components/auth/__tests__/ProtectedRoute.test.tsx",
  "src/layout/__tests__/AppLayout.test.tsx",
  // 07-09 — dashboard
  "src/components/dashboard/__tests__/KpiTile.test.tsx",
  "src/components/dashboard/__tests__/RangeGranularityDropdown.test.tsx",
  "src/pages/Dashboard/__tests__/DashboardPage.test.tsx",
  // 07-10 — conversations list
  "src/hooks/__tests__/useFiltersUrl.test.tsx",
  "src/components/conversations/__tests__/FilterChip.test.tsx",
  "src/pages/Conversations/__tests__/ConversationsListPage.test.tsx",
  // 07-11 — conversations detail
  "src/components/conversations/__tests__/ToolCallCard.test.tsx",
  "src/pages/Conversations/__tests__/ConversationDetailPage.test.tsx",
  // 07.1-03 — Gap 6 frontend regression (extractItemText helper)
  "src/pages/Conversations/__tests__/extractItemText.test.ts",
  // 07-12 — WS hook
  "src/hooks/__tests__/useConversationStream.test.tsx",
  // 07-13 — agents
  "src/pages/Agents/__tests__/AgentsListPage.test.tsx",
  "src/pages/Agents/__tests__/AgentEditPage.test.tsx",
];

describe("admin-frontend test suite shape", () => {
  it.each(EXPECTED_TEST_FILES)("test file exists: %s", (relPath) => {
    expect(existsSync(resolve(process.cwd(), relPath))).toBe(true);
  });
});
