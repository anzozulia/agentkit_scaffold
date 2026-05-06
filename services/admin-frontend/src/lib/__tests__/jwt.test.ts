import { describe, expect, it } from "vitest";
import { decodeJwt } from "../jwt";

function makeToken(payload: Record<string, unknown>): string {
  const enc = (s: string) =>
    btoa(s).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
  return `${enc('{"alg":"HS256","typ":"JWT"}')}.${enc(JSON.stringify(payload))}.sig`;
}

describe("decodeJwt", () => {
  it("decodes a valid 3-part token's payload", () => {
    const token = makeToken({ sub: "admin-1", exp: 9999999999 });
    expect(decodeJwt(token)).toEqual({ sub: "admin-1", exp: 9999999999 });
  });

  it("returns null for malformed tokens", () => {
    // Plan §<behavior>: garbage + "" must return null. The decoder catches
    // all errors (split → atob → JSON.parse) and returns null on failure;
    // any non-JWT-shaped input therefore resolves to null. Plan §<action>
    // example test sketch had a contradictory `not.toBeNull()` assertion
    // for "only.one.dot" — Rule 1 fix during execution: aligned to the
    // <behavior> contract (the decoder is byte-for-byte the
    // RESEARCH §9 / 07-PATTERNS canonical impl).
    expect(decodeJwt("garbage")).toBeNull();
    expect(decodeJwt("")).toBeNull();
    expect(decodeJwt("only.one.dot")).toBeNull(); // payload "one" → bad b64/JSON
    expect(decodeJwt("a.@@@.c")).toBeNull();
  });

  it("decodes the email claim (Phase 7.2 item 3 — admin email moves from sub to email)", () => {
    const token = makeToken({
      sub: "550e8400-e29b-41d4-a716-446655440000",
      email: "admin@example.com",
      exp: 9999999999,
    });
    expect(decodeJwt(token)?.email).toBe("admin@example.com");
    expect(decodeJwt(token)?.sub).toBe("550e8400-e29b-41d4-a716-446655440000");
  });
});
