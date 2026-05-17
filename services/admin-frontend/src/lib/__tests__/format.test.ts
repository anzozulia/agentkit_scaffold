import { describe, it, expect } from "vitest";
import {
  formatBucketTick,
  formatBucketTooltip,
  formatDateTime,
  formatDuration,
} from "../format";

describe("formatDateTime", () => {
  it("formats ISO Z to HH:mm dd.MM.yyyy", () => {
    // date-fns format() uses local TZ; vitest config sets TZ=UTC for deterministic literal match.
    expect(formatDateTime("2026-05-05T11:00:00Z")).toBe("11:00 05.05.2026");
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

describe("formatBucketTick", () => {
  // Compact X-axis tick label for dashboard time-bucket charts
  // (quick-260517-wha). Like formatDateTime, depends on TZ=UTC for
  // deterministic literal match.
  it("hour granularity returns 'HH:mm'", () => {
    expect(formatBucketTick("2026-05-17T14:00:00Z", "hour")).toBe("14:00");
  });
  it("day granularity returns 'dd.MM'", () => {
    expect(formatBucketTick("2026-05-17T00:00:00Z", "day")).toBe("17.05");
  });
  it("hour granularity at midnight returns '00:00'", () => {
    expect(formatBucketTick("2026-05-17T00:00:00Z", "hour")).toBe("00:00");
  });
  it("day granularity for a different month returns 'dd.MM'", () => {
    expect(formatBucketTick("2026-12-01T00:00:00Z", "day")).toBe("01.12");
  });
});

describe("formatBucketTooltip", () => {
  // Thin re-export / alias of formatDateTime (quick-260517-wha) — kept as
  // its own name so chart consumers don't have to know which helper to call.
  it("matches existing formatDateTime output (re-export semantics)", () => {
    expect(formatBucketTooltip("2026-05-05T11:00:00Z")).toBe(
      "11:00 05.05.2026",
    );
  });
  it("formats a different instant with the same shape", () => {
    expect(formatBucketTooltip("2026-05-17T14:00:00Z")).toBe(
      "14:00 17.05.2026",
    );
  });
});
