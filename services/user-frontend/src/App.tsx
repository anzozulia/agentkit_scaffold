import { useCallback, useState } from "react";
import Home from "./components/Home";
import PreChatNameScreen from "./components/PreChatNameScreen";
import { useChatSession } from "./hooks/useChatSession";
import { useColorScheme } from "./hooks/useColorScheme";

/**
 * App — top-level state machine for the user FE (07-PATTERNS lines 156-178).
 *
 * Branch: `useChatSession.name === null` → <PreChatNameScreen> (UFE-02 pre-chat gate).
 * Otherwise → <Home> with mounted <ChatKitPanel> (UFE-03).
 *
 * D-21: ALWAYS show pre-chat on every page load — `name` starts at `null` and
 * we never read sessionStorage / localStorage to bypass this.
 *
 * UFE-04 sliding-TTL behaviour: `<ChatKitPanel>`'s `onError` callback calls
 * `onSessionExpired()` on 401, which clears the App-level `name` and snaps back
 * to <PreChatNameScreen>. Backend reissues the cookie on every successful
 * /api/chatkit* request (Phase 4 D-04).
 *
 * D-06 theme: `useColorScheme` persists "light"/"dark" to localStorage and
 * toggles the `dark` class on `<html>`. The toggle lives in the Home header.
 *
 * Error copy follows UI-SPEC §"Error states":
 * - 422 (validation) → "Please enter a valid name (1–50 characters)."
 * - 4xx/5xx (other)  → "We couldn't start the chat. Please try again."
 */
export default function App() {
  const { scheme, toggle: toggleTheme } = useColorScheme();
  const [sessionError, setSessionError] = useState<string | null>(null);

  const handleSessionError = useCallback(
    (err: { status: number; message: string }) => {
      if (err.status === 422) {
        setSessionError("Please enter a valid name (1–50 characters).");
      } else {
        setSessionError("We couldn't start the chat. Please try again.");
      }
    },
    [],
  );

  const { name, beginSession, expireSession } = useChatSession({
    onError: handleSessionError,
  });

  const handleNameSubmit = useCallback(
    (submittedName: string) => {
      setSessionError(null);
      void beginSession(submittedName);
    },
    [beginSession],
  );

  const handleSessionExpired = useCallback(() => {
    expireSession();
    setSessionError(null);
  }, [expireSession]);

  if (name === null) {
    return <PreChatNameScreen onSubmit={handleNameSubmit} error={sessionError} />;
  }

  return (
    <Home
      scheme={scheme}
      onToggleTheme={toggleTheme}
      onSessionExpired={handleSessionExpired}
    />
  );
}
