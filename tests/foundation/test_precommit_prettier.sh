#!/usr/bin/env bash
#
# Phase 1 acceptance fixture for FOUND-05b (Pre-commit Prettier hook).
#
# Strategy: write a TypeScript file with a known-bad formatting pattern
# (double spaces around `=` and around `;` — `const  x  =  "unformatted"  ;`)
# that Prettier ALWAYS normalises, regardless of single-vs-double-quote
# config. Stage it and ask pre-commit to run on it. The Prettier hook is
# configured to fail on any reformat (`--exit-non-zero-on-fix` semantics
# via the standard mirrors-prettier hook), so pre-commit MUST exit
# non-zero whether it auto-fixes or rejects.
#
# This script SHOULD fail today (no .pre-commit-config.yaml exists yet)
# — that's the Wave-0 contract. It will start passing once Plan 01-02
# lands the pre-commit config.
#
# Self-cleans via trap-on-EXIT.

set -euo pipefail

FIXTURE_PATH="services/user-frontend/src/_test_fmt.ts"

cleanup() {
  git restore --staged "$FIXTURE_PATH" 2>/dev/null || true
  rm -f "$FIXTURE_PATH"
}
trap cleanup EXIT

# 1. Ensure the parent directory exists.
mkdir -p "$(dirname "$FIXTURE_PATH")"

# 2. Create the known-bad fixture: double-spaces around `=` and `;` —
#    Prettier always normalises whitespace, so this is a robust trigger
#    that doesn't depend on quote-style config.
cat > "$FIXTURE_PATH" <<'EOF'
const  x  =  "unformatted"  ;
EOF

# 3. Stage it.
git add "$FIXTURE_PATH"

# 4. Run pre-commit on the staged file. Expect non-zero exit.
if pre-commit run --files "$FIXTURE_PATH"; then
  echo "FAIL: pre-commit accepted a known-bad Prettier fixture ($FIXTURE_PATH)"
  exit 1
fi

echo "PASS: pre-commit blocked Prettier violation (unformatted) in $FIXTURE_PATH"
