import { describe, it, expect } from "vitest";
import { formatDateTime, formatDuration } from "../format";

describe("formatDateTime", () => {
  it("formats ISO Z to HH:mm dd/MM/yyyy", () => {
    // Note: date-fns format() uses local TZ; vitest config may need to set TZ=UTC for deterministic literal match.
    // If the test runner is UTC: "2026-05-05T11:00:00Z" → "11:00 05/05/2026".
    // If the test runner is in a non-UTC TZ, this assertion will need adjustment.
    expect(formatDateTime("2026-05-05T11:00:00Z")).toBe("11:00 05/05/2026");
  });
});

describe("formatDuration", () => {
  it("under 1000ms uses 'n ms' shape with single space", () => {
    expect(formatDuration(0)).toBe("0 ms");
    expect(formatDuration(1)).toBe("1 ms");
    expect(formatDuration(999)).toBe("999 ms");
  });
  it("at and above 1000ms uses 'n.nn s' shape", () => {
    expect(formatDuration(1000)).toBe("1.00 s");
    expect(formatDuration(1366)).toBe("1.37 s");
  });
  it("preserves single-space format invariant", () => {
    for (const ms of [0, 1, 999, 1000, 1366, 99999]) {
      expect(formatDuration(ms)).toMatch(/^\d+(\.\d{2})? (ms|s)$/);
    }
  });
});
