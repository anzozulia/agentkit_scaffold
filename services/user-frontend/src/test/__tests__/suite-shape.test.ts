import { existsSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";

/**
 * Regression guard — every UFE-XX requirement gets at least one test file, and
 * future plans renaming or deleting these files MUST update this list in
 * lockstep so coverage gaps fail loudly. The 6 entries below map 1:1 to the
 * row set in `.planning/phases/07-frontends-user-chat-admin-panel/07-VALIDATION.md`
 * §"Per-Task Verification Map" for plans 07-01..07-04.
 */
const EXPECTED_TEST_FILES = [
  "src/components/__tests__/BrandMark.test.tsx",
  "src/components/__tests__/PreChatNameScreen.test.tsx",
  "src/components/__tests__/ChatKitPanel.test.tsx",
  "src/components/__tests__/ChatKitErrorFallback.test.tsx",
  "src/components/__tests__/App.test.tsx",
  "src/hooks/__tests__/useChatSession.test.ts",
];

describe("user-frontend test suite shape", () => {
  it.each(EXPECTED_TEST_FILES)("test file exists: %s", (relPath) => {
    const absPath = resolve(process.cwd(), relPath);
    expect(existsSync(absPath)).toBe(true);
  });
});
