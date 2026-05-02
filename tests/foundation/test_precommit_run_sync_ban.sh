#!/usr/bin/env bash
#
# Phase 1 acceptance fixture for FOUND-05d (D-11 — Runner.run_sync grep ban).
#
# Strategy: write a Python file containing a banned `Runner.run_sync(...)`
# call (which would block the FastAPI event loop and is forbidden by
# CLAUDE.md / the agents-sdk integration guidelines). The local
# pre-commit `ban-runner-run-sync` hook (a tiny grep-based shell script
# at scripts/ban-runner-run-sync.sh) MUST reject staged Python files
# matching this pattern.
#
# This script SHOULD fail today (no .pre-commit-config.yaml exists yet)
# — that's the Wave-0 contract. It will start passing once Plan 01-02
# lands the pre-commit config + ban script.
#
# Self-cleans via trap-on-EXIT.

set -euo pipefail

FIXTURE_PATH="services/backend/app/_test_ban.py"

cleanup() {
  git restore --staged "$FIXTURE_PATH" 2>/dev/null || true
  rm -f "$FIXTURE_PATH"
}
trap cleanup EXIT

# 1. Ensure the parent directory exists.
mkdir -p "$(dirname "$FIXTURE_PATH")"

# 2. Create the known-bad fixture: a banned Runner.run_sync(...) call.
cat > "$FIXTURE_PATH" <<'EOF'
def bad():
    Runner.run_sync(some_agent, "hello")
EOF

# 3. Stage it.
git add "$FIXTURE_PATH"

# 4. Run pre-commit on the staged file. Expect non-zero exit
#    (the ban-runner-run-sync hook must reject the fixture).
if pre-commit run --files "$FIXTURE_PATH"; then
  echo "FAIL: pre-commit accepted a Runner.run_sync ban fixture ($FIXTURE_PATH)"
  exit 1
fi

echo "PASS: pre-commit blocked Runner.run_sync call in $FIXTURE_PATH"
