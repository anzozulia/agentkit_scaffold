// services/admin-frontend/src/pages/Conversations/__tests__/extractItemText.test.ts
//
// Phase 7.1 Gap 6 frontend regression — extractItemText unit tests.
//
// ChatKit stores message text as `content: [{type, text}, ...]` segments
// (NOT as a flat `{text: "..."}` field — the latter was a Phase 7
// plan-spec drift that produced "no user messages" in admin Detail).
// The function fans across both shapes plus a JSON.stringify fallback.
//
// This test file is the regression coverage that the segment-array
// branch keeps working. The existing ConversationDetailPage.test.tsx
// mocks the detail-response payload at a higher level and bypasses
// this helper.
import { describe, expect, it } from "vitest";
import { extractItemText } from "../Detail";

describe("extractItemText", () => {
  it("segment-array shape: returns the segment's text", () => {
    expect(
      extractItemText({
        content: [{ type: "input_text", text: "hello world" }],
      }),
    ).toBe("hello world");
  });

  it("multi-segment array: joins all segments in order", () => {
    expect(
      extractItemText({
        content: [{ text: "a " }, { text: "b " }, { text: "c" }],
      }),
    ).toBe("a b c");
  });

  it("legacy flat shape: returns content.text directly", () => {
    expect(extractItemText({ text: "hello" })).toBe("hello");
  });

  it("unrecognised shape: returns JSON.stringify(content)", () => {
    expect(extractItemText({ foo: "bar" })).toBe('{"foo":"bar"}');
  });

  it("empty segment array: falls through to JSON.stringify", () => {
    expect(extractItemText({ content: [] })).toBe('{"content":[]}');
  });

  it("segments without text field: filtered, falls through to JSON", () => {
    expect(
      extractItemText({ content: [{ type: "image" }] }),
    ).toBe('{"content":[{"type":"image"}]}');
  });
});
