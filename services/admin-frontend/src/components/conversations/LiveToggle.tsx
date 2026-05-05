// services/admin-frontend/src/components/conversations/LiveToggle.tsx
//
// D-10: ON for active conversations / OFF & DISABLED for ended.
// 07-PATTERNS §"LiveToggle.tsx" lines 871-887 verbatim adapted.
// Tooltip text "Conversation ended — no live updates" verbatim from
// the same patterns block (test asserts on the literal string).
//
// Toggle starts ON for active conversations on mount; the parent
// page (Detail.tsx) initialises `value` from `conversation.status`.
// Click handler flips value; min-h-11 (~44px) keeps mobile tap
// targets compliant with the D-41 mobile pass.

import clsx from "clsx";

type Props = {
  status: "active" | "ended";
  value: boolean;
  onChange: (next: boolean) => void;
};

export default function LiveToggle({ status, value, onChange }: Props) {
  const disabled = status === "ended";
  return (
    <button
      type="button"
      role="switch"
      aria-checked={value}
      disabled={disabled}
      title={
        disabled ? "Conversation ended — no live updates" : undefined
      }
      onClick={() => onChange(!value)}
      className={clsx(
        "inline-flex items-center gap-2 rounded-full px-3 py-1.5 text-sm font-medium transition-colors min-h-11",
        disabled
          ? "bg-gray-100 dark:bg-gray-800 text-gray-400 cursor-not-allowed"
          : value
            ? "bg-success-500/10 text-success-500"
            : "bg-gray-100 dark:bg-gray-800 text-gray-600 dark:text-gray-300",
      )}
    >
      <span
        className={clsx(
          "inline-block w-2 h-2 rounded-full",
          value && !disabled ? "bg-success-500 animate-pulse" : "bg-gray-300",
        )}
        aria-hidden
      />
      Live
    </button>
  );
}
