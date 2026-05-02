#!/usr/bin/env bash
# Pre-commit hook: forbid Runner.run_sync( in any services/*.py file.
# Anticipates Phase 5 (Pitfall #6) — Runner.run_sync deadlocks under FastAPI's async context.
# Use `await Runner.run(...)` instead.
#
# Why a grep hook and not Ruff: Ruff's TID251 (banned-api) is import-only as of 0.15.12;
# the proposed banned_functions rule (TID254 / PR #16204) is not yet merged.

set -euo pipefail

FAIL=0
for f in "$@"; do
  if grep -nE 'Runner\.run_sync\(' "$f" >/dev/null 2>&1; then
    echo "::error file=$f::forbidden Runner.run_sync( — use 'await Runner.run(...)' inside async handlers (Pitfall #6)"
    grep -nE 'Runner\.run_sync\(' "$f" | sed "s|^|  $f:|"
    FAIL=1
  fi
done
exit "$FAIL"
