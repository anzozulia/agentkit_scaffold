import { act, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { useChatSession } from "../useChatSession";

beforeEach(() => {
  vi.stubGlobal("fetch", vi.fn());
});

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("useChatSession", () => {
  it("posts user_name to AGENTKIT_SESSION_API_URL with credentials:'include'", async () => {
    (fetch as ReturnType<typeof vi.fn>).mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({ conversation_id: "c-1" }),
    });
    const { result } = renderHook(() => useChatSession());
    await act(async () => {
      await result.current.beginSession("Alice");
    });
    expect(fetch).toHaveBeenCalledWith(
      expect.stringContaining("/api/chatkit/session"),
      expect.objectContaining({
        method: "POST",
        credentials: "include",
        body: JSON.stringify({ user_name: "Alice" }),
      }),
    );
    expect(result.current.name).toBe("Alice");
  });

  it("does NOT set name on non-2xx and invokes onError callback", async () => {
    (fetch as ReturnType<typeof vi.fn>).mockResolvedValue({
      ok: false,
      status: 500,
      json: async () => ({}),
    });
    const onError = vi.fn();
    const { result } = renderHook(() => useChatSession({ onError }));
    await act(async () => {
      await result.current.beginSession("Alice");
    });
    expect(result.current.name).toBeNull();
    expect(onError).toHaveBeenCalledWith(
      expect.objectContaining({ status: 500 }),
    );
  });

  it("invokes onError with status 0 on network failure", async () => {
    (fetch as ReturnType<typeof vi.fn>).mockRejectedValue(
      new Error("Network down"),
    );
    const onError = vi.fn();
    const { result } = renderHook(() => useChatSession({ onError }));
    await act(async () => {
      await result.current.beginSession("Alice");
    });
    expect(result.current.name).toBeNull();
    expect(onError).toHaveBeenCalledWith(
      expect.objectContaining({ status: 0 }),
    );
  });

  it("expireSession resets name to null", async () => {
    (fetch as ReturnType<typeof vi.fn>).mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({ conversation_id: "c-1" }),
    });
    const { result } = renderHook(() => useChatSession());
    await act(async () => {
      await result.current.beginSession("Alice");
    });
    expect(result.current.name).toBe("Alice");
    act(() => {
      result.current.expireSession();
    });
    expect(result.current.name).toBeNull();
  });

  it("does NOT read or write a name-cache key on sessionStorage / localStorage (D-21)", async () => {
    (fetch as ReturnType<typeof vi.fn>).mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({ conversation_id: "c-1" }),
    });
    const setItemSpy = vi.spyOn(Storage.prototype, "setItem");
    const getItemSpy = vi.spyOn(Storage.prototype, "getItem");
    const { result } = renderHook(() => useChatSession());
    await act(async () => {
      await result.current.beginSession("Alice");
    });
    act(() => {
      result.current.expireSession();
    });
    const namePattern = /user_?name|chat.*name/i;
    const setNameCalls = setItemSpy.mock.calls.filter(([key]) =>
      typeof key === "string" && namePattern.test(key),
    );
    const getNameCalls = getItemSpy.mock.calls.filter(([key]) =>
      typeof key === "string" && namePattern.test(key),
    );
    expect(setNameCalls).toHaveLength(0);
    expect(getNameCalls).toHaveLength(0);
  });
});
