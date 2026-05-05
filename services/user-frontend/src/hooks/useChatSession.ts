import { useCallback, useState } from "react";
import { AGENTKIT_SESSION_API_URL } from "../lib/config";

export type SessionError = { status: number; message: string };

export type UseChatSessionOptions = {
  onError?: (err: SessionError) => void;
};

/**
 * useChatSession — owns the POST /api/chatkit/session contract for the user FE.
 *
 * D-21 lock: ALWAYS show the pre-chat screen on every page load. The hook
 * deliberately does NOT read or write any sessionStorage / localStorage
 * name-cache key; the only state lives in `useState` so a reload yields a
 * fresh form (and a fresh Conversation row server-side per Phase 4 D-19).
 *
 * D-13 lock: pure messaging — no agent metadata is surfaced from the response.
 *
 * The hook accepts an optional onError callback so the consuming screen (07-02)
 * can render an inline error AND so 07-03's <App> can wire the 401 → expireSession
 * path from any /api/chatkit* request.
 */
export function useChatSession(opts: UseChatSessionOptions = {}) {
  const [name, setName] = useState<string | null>(null);

  const beginSession = useCallback(
    async (submittedName: string) => {
      try {
        const res = await fetch(AGENTKIT_SESSION_API_URL, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          credentials: "include",
          body: JSON.stringify({ user_name: submittedName }),
        });
        if (!res.ok) {
          opts.onError?.({
            status: res.status,
            message: `Session POST failed (${res.status})`,
          });
          return;
        }
        // conversation_id available for telemetry; not surfaced to user (D-13)
        await res.json();
        setName(submittedName);
      } catch (err) {
        opts.onError?.({
          status: 0,
          message: err instanceof Error ? err.message : "Network error",
        });
      }
    },
    [opts],
  );

  const expireSession = useCallback(() => {
    // 401 path → re-prompt name; consumed by 07-03's App-level handler.
    setName(null);
  }, []);

  return { name, beginSession, expireSession };
}
