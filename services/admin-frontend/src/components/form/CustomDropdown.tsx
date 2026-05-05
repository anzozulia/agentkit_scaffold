// services/admin-frontend/src/components/form/CustomDropdown.tsx
//
// Headless non-native dropdown (Phase 7 D-18 reconciliation, approach a).
// D-18 says "NOT native select"; this component is built on a button +
// role=listbox pattern matching WAI-ARIA Authoring Practices 1.2.
//
// No native select markup anywhere in this file — listbox + role=option
// is the contract. Visual tokens lifted from TailAdmin's design system
// for visual parity (h-11 touch target, brand-500 ring, slate-100 hover).
//
// Composed by ModelDropdown (services/admin-frontend/src/components/agents/
// ModelDropdown.tsx) for the Agent Edit page; reusable for any future
// non-native dropdown surface in the admin FE.

import { ChevronDown } from "lucide-react";
import clsx from "clsx";
import { useEffect, useId, useRef, useState, type KeyboardEvent } from "react";

export type CustomDropdownOption = {
  value: string;
  label: string;
};

type Props = {
  value: string;
  options: CustomDropdownOption[];
  onChange: (next: string) => void;
  disabled?: boolean;
  error?: string;
  placeholder?: string;
  id?: string;
  "aria-label"?: string;
};

export default function CustomDropdown({
  value,
  options,
  onChange,
  disabled = false,
  error,
  placeholder = "Select…",
  id,
  "aria-label": ariaLabel,
}: Props) {
  const generatedId = useId();
  const triggerId = id ?? `custom-dropdown-${generatedId}`;
  const listboxId = `${triggerId}-listbox`;
  const [open, setOpen] = useState(false);
  const [focusedIndex, setFocusedIndex] = useState<number>(() => {
    const idx = options.findIndex((o) => o.value === value);
    return idx === -1 ? 0 : idx;
  });
  const triggerRef = useRef<HTMLButtonElement>(null);
  const containerRef = useRef<HTMLDivElement>(null);

  const selectedOption = options.find((o) => o.value === value);

  // Click-outside close: mousedown on document outside the container.
  useEffect(() => {
    if (!open) return;
    const onMouseDown = (e: MouseEvent) => {
      if (
        containerRef.current &&
        !containerRef.current.contains(e.target as Node)
      ) {
        setOpen(false);
      }
    };
    document.addEventListener("mousedown", onMouseDown);
    return () => document.removeEventListener("mousedown", onMouseDown);
  }, [open]);

  const handleKeyDown = (e: KeyboardEvent) => {
    if (!open) {
      if (e.key === "Enter" || e.key === " " || e.key === "ArrowDown") {
        e.preventDefault();
        setOpen(true);
      }
      return;
    }
    switch (e.key) {
      case "Escape":
        e.preventDefault();
        setOpen(false);
        triggerRef.current?.focus();
        break;
      case "ArrowDown":
        e.preventDefault();
        setFocusedIndex((i) => Math.min(options.length - 1, i + 1));
        break;
      case "ArrowUp":
        e.preventDefault();
        setFocusedIndex((i) => Math.max(0, i - 1));
        break;
      case "Enter":
      case " ":
        e.preventDefault();
        if (options[focusedIndex]) {
          onChange(options[focusedIndex].value);
          setOpen(false);
          triggerRef.current?.focus();
        }
        break;
      case "Tab":
        // Allow normal tab behaviour; close panel (T-07-13-06 mitigation —
        // Tab cannot trap focus inside the listbox).
        setOpen(false);
        break;
    }
  };

  return (
    <div ref={containerRef} className="relative">
      <button
        ref={triggerRef}
        id={triggerId}
        type="button"
        aria-haspopup="listbox"
        aria-expanded={open}
        aria-label={ariaLabel}
        aria-controls={open ? listboxId : undefined}
        disabled={disabled}
        onClick={() => !disabled && setOpen((v) => !v)}
        onKeyDown={handleKeyDown}
        className={clsx(
          "h-11 w-full appearance-none rounded-lg border bg-white dark:bg-gray-dark px-4 text-sm text-left text-gray-700 dark:text-gray-300",
          "focus:outline-none focus:ring-2 focus:ring-brand-500",
          "disabled:cursor-not-allowed disabled:opacity-60",
          "flex items-center justify-between gap-2",
          error
            ? "border-error-500"
            : "border-gray-300 dark:border-gray-700",
        )}
      >
        <span className="truncate">
          {selectedOption ? selectedOption.label : placeholder}
        </span>
        <ChevronDown
          className={clsx(
            "w-4 h-4 transition-transform",
            open && "rotate-180",
          )}
          aria-hidden
        />
      </button>
      {open && (
        <ul
          id={listboxId}
          role="listbox"
          aria-activedescendant={
            options[focusedIndex]
              ? `${triggerId}-option-${focusedIndex}`
              : undefined
          }
          onKeyDown={handleKeyDown}
          tabIndex={-1}
          className="absolute z-50 mt-1 w-full max-h-60 overflow-auto rounded-lg border border-gray-200 dark:border-gray-700 bg-white dark:bg-gray-dark shadow-lg py-1 text-sm focus:outline-none"
        >
          {options.map((opt, i) => (
            <li
              key={opt.value}
              id={`${triggerId}-option-${i}`}
              role="option"
              aria-selected={opt.value === value}
              onMouseEnter={() => setFocusedIndex(i)}
              onClick={() => {
                onChange(opt.value);
                setOpen(false);
                triggerRef.current?.focus();
              }}
              className={clsx(
                "px-4 py-2 cursor-pointer",
                i === focusedIndex
                  ? "bg-brand-50 dark:bg-brand-500/10 text-brand-500"
                  : "text-gray-700 dark:text-gray-300",
                opt.value === value && "font-semibold",
              )}
            >
              {opt.label}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
