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
    expect(decodeJwt("garbage")).toBeNull();
    expect(decodeJwt("")).toBeNull();
    expect(decodeJwt("only.one.dot")).not.toBeNull(); // 3 parts even if junk
    expect(decodeJwt("a.@@@.c")).toBeNull();
  });
});
