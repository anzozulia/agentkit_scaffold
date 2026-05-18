import { useState } from "react";
import BrandMark from "./BrandMark";

type Props = {
  /** Called with the trimmed, validated name when the user clicks Continue. */
  onSubmit: (name: string) => void | Promise<void>;
  /** True while a session POST is in flight; locks the form. */
  disabled?: boolean;
  /** Optional inline error to render above the input (4xx/5xx from session POST). */
  error?: string | null;
};

/**
 * PreChatNameScreen — UFE-02 pre-chat gate.
 *
 * D-20: centered card on a soft slate background.
 * D-21: ALWAYS show on every page load (no sessionStorage cache lives here);
 *        validates trim().length in [1, 50]; supports Unicode; client-side gate
 *        only — backend re-validates 1-100 chars (Phase 4 D-19).
 * D-13:  pure messaging — NO agent metadata anywhere on this screen.
 * UI-SPEC §"Empty states":  "Hi! What should I call you?" / "Pop in your name and
 *        we'll route you to the right helper."
 * UI-SPEC §"Error states":  "Name must be 1–50 characters." (em-style hyphen).
 * Pitfall #23 / UI-SPEC §"Responsive contract": single column at all breakpoints,
 *        padding scales p-6 sm:p-8.
 *
 * Phase 8 POL-03: data-testids for Playwright TEST-04 selectors + a submit-pending
 * loading state ("Continuing…" skeleton) while onSubmit resolves. The local
 * isSubmitting state is reset in finally so sync onSubmit handlers do not leave
 * the form locked.
 */
export default function PreChatNameScreen({ onSubmit, disabled, error }: Props) {
  const [name, setName] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const trimmed = name.trim();
  const isValid = trimmed.length >= 1 && trimmed.length <= 50;
  const showLengthError = !isValid && name.length > 0;
  const isLocked = !!disabled || isSubmitting;

  return (
    <main className="min-h-screen flex items-center justify-center bg-slate-100 dark:bg-slate-950 p-4 sm:p-8">
      <div className="w-full max-w-md rounded-2xl bg-white dark:bg-slate-900 p-6 sm:p-8 shadow-lg">
        <div className="mb-6">
          <BrandMark size="lg" />
        </div>
        <h2 className="text-xl font-semibold leading-tight text-slate-900 dark:text-slate-100 mb-2">
          Hi! What should I call you?
        </h2>
        <p className="text-sm font-normal leading-normal text-slate-600 dark:text-slate-400 mb-6">
          Pop in your name and we&apos;ll route you to the right helper.
        </p>
        <form
          onSubmit={async (e) => {
            e.preventDefault();
            if (!isValid || isLocked) return;
            setIsSubmitting(true);
            try {
              await Promise.resolve(onSubmit(trimmed));
            } finally {
              setIsSubmitting(false);
            }
          }}
          className="space-y-4"
        >
          <div>
            <label htmlFor="user-name" className="sr-only">
              Your name
            </label>
            <input
              id="user-name"
              type="text"
              data-testid="prechat-name-input"
              value={name}
              onChange={(e) => setName(e.target.value)}
              maxLength={50}
              autoFocus
              placeholder="Your name"
              className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 px-4 py-3 text-base font-normal leading-normal text-slate-900 dark:text-slate-100 focus:outline-none focus:ring-2 focus:ring-sky-500"
              aria-invalid={showLengthError}
              aria-describedby={showLengthError ? "user-name-error" : undefined}
              disabled={isLocked}
            />
            {showLengthError && (
              <p
                id="user-name-error"
                className="mt-2 text-sm text-red-600"
              >
                Name must be 1–50 characters.
              </p>
            )}
          </div>
          {error && (
            <p role="alert" className="text-sm text-red-600">
              {error}
            </p>
          )}
          <button
            type="submit"
            data-testid="prechat-submit"
            disabled={!isValid || isLocked}
            aria-busy={isSubmitting}
            className="w-full rounded-lg bg-sky-500 hover:bg-sky-600 disabled:bg-slate-300 dark:disabled:bg-slate-700 text-white font-semibold py-3 text-base transition-colors flex items-center justify-center gap-2"
          >
            {isSubmitting ? (
              <span
                data-testid="prechat-submit-loading"
                role="status"
                aria-live="polite"
                className="inline-flex items-center gap-2"
              >
                <span
                  aria-hidden
                  className="inline-block h-4 w-4 rounded-full border-2 border-white border-t-transparent animate-spin"
                />
                <span>Continuing…</span>
              </span>
            ) : (
              "Continue"
            )}
          </button>
        </form>
      </div>
    </main>
  );
}
