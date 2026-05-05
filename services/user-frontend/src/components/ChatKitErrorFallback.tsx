import { AlertCircle } from "lucide-react";

type Props = {
  /** Optional retry handler. When provided, a "Try again" link button renders. */
  onRetry?: () => void;
};

/**
 * ChatKitErrorFallback — UFE-07 / POL-04 inline notice rendered by the
 * <ChatKitPanel> when ChatKit's onError fires with a non-401 status.
 *
 * Copy is byte-identical to UI-SPEC §"Error states" line 223:
 *   - Heading: "Something went wrong."
 *   - Body:    "Please try again or refresh the page."
 *
 * Render-only: no logic, no fetch, no retry semantics owned here. Phase 8
 * POL-04 may polish copy / add animation without touching the panel call site.
 *
 * Threat model T-07-04-01: this component renders ONLY project-controlled
 * static strings — never the actual ChatKit error payload — so an attacker
 * who can poison the error object cannot inject markup through it.
 */
export default function ChatKitErrorFallback({ onRetry }: Props) {
  return (
    <div
      role="alert"
      className="m-4 flex items-start gap-3 rounded-lg border border-red-600 bg-red-50 p-4 dark:bg-red-950/30"
    >
      <AlertCircle
        className="mt-0.5 h-5 w-5 flex-shrink-0 text-red-600"
        aria-hidden
      />
      <div className="flex-1">
        <p className="text-base font-semibold text-red-700 dark:text-red-400">
          Something went wrong.
        </p>
        <p className="mt-1 text-sm text-red-700 dark:text-red-400">
          Please try again or refresh the page.
        </p>
        {onRetry && (
          <button
            type="button"
            onClick={onRetry}
            className="mt-3 min-h-11 text-sm font-semibold text-red-700 underline transition-colors hover:text-red-800 dark:text-red-400"
          >
            Try again
          </button>
        )}
      </div>
    </div>
  );
}
