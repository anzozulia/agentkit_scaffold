#!/usr/bin/env bash
#
# Phase 1 acceptance fixture for FOUND-05a (Pre-commit Ruff hook).
#
# Strategy: write a Python file with a known-bad pattern (an unused
# `import sys`, which Ruff flags as F401), stage it, and ask pre-commit
# to run on that file. The hook is configured in .pre-commit-config.yaml
# with `args: [--fix, --exit-non-zero-on-fix]` (RESEARCH §Pitfall C),
# so pre-commit MUST exit non-zero whether it auto-fixes or rejects.
#
# This script SHOULD fail today (no .pre-commit-config.yaml exists yet)
# — that's the Wave-0 contract. It will start passing once Plan 01-02
# lands the pre-commit config.
#
# Self-cleans via trap-on-EXIT so partial runs leave no orphan
# `_test_*.py` files staged in the developer's git index.

set -euo pipefail

FIXTURE_PATH="services/backend/app/_test_lint.py"

cleanup() {
  git restore --staged "$FIXTURE_PATH" 2>/dev/null || true
  rm -f "$FIXTURE_PATH"
}
trap cleanup EXIT

# 1. Ensure the parent directory exists so writing the fixture cannot
#    fail with "no such file or directory" before the trap is armed.
mkdir -p "$(dirname "$FIXTURE_PATH")"

# 2. Create the known-bad fixture: unused `import sys` (Ruff F401).
cat > "$FIXTURE_PATH" <<'EOF'
import sys
EOF

# 3. Stage it so pre-commit sees it as a staged file.
git add "$FIXTURE_PATH"

# 4. Run pre-commit on the staged file. Expect non-zero exit
#    (either reject or `--exit-non-zero-on-fix` after auto-fix).
if pre-commit run --files "$FIXTURE_PATH"; then
  echo "FAIL: pre-commit accepted a known-bad Ruff fixture ($FIXTURE_PATH)"
  exit 1
fi

echo "PASS: pre-commit blocked Ruff violation in $FIXTURE_PATH"
