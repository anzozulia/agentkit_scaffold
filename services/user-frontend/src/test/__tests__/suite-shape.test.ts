import { existsSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";

/**
 * Regression guard — every UFE-XX requirement gets at least one test file, and
 * future plans renaming or deleting these files MUST update this list in
 * lockstep so coverage gaps fail loudly. The first 6 entries map 1:1 to the
 * row set in `.planning/phases/07-frontends-user-chat-admin-panel/07-VALIDATION.md`
 * §"Per-Task Verification Map" for plans 07-01..07-04. The 7th entry is the
 * Phase 7.1 Gap 4 regression guard for the ChatKit web-component CDN script
 * tag in `index.html` — deleting that test would silently remove CDN-script
 * protection if it were not enumerated here.
 */
const EXPECTED_TEST_FILES = [
  "src/components/__tests__/BrandMark.test.tsx",
  "src/components/__tests__/PreChatNameScreen.test.tsx",
  "src/components/__tests__/ChatKitPanel.test.tsx",
  "src/components/__tests__/ChatKitErrorFallback.test.tsx",
  "src/components/__tests__/App.test.tsx",
  "src/hooks/__tests__/useChatSession.test.ts",
  "src/test/__tests__/index-html.test.ts",
];

describe("user-frontend test suite shape", () => {
  it.each(EXPECTED_TEST_FILES)("test file exists: %s", (relPath) => {
    const absPath = resolve(process.cwd(), relPath);
    expect(existsSync(absPath)).toBe(true);
  });
});
