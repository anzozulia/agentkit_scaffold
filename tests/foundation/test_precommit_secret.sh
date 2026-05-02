#!/usr/bin/env bash
#
# Phase 1 acceptance fixture for FOUND-05c (D-10 — gitleaks secret-scan hook).
#
# Strategy: write a Python file containing a string that LOOKS LIKE a
# real OpenAI API key (matches gitleaks' default `OpenAI` regex via the
# `sk-proj-` prefix and ~48-char hex tail). The string is FAKE — no
# quota, no auth, no value — and exists ONLY to prove the gitleaks hook
# fires on the regex.
#
# DO NOT replace this fixture with a real secret. The hook itself is
# the test; the fake string is calibrated against the gitleaks default
# ruleset (RESEARCH §Standard Stack) and is documented as a deliberate
# fixture in tests/foundation/README.md.
#
# This script SHOULD fail today (no .pre-commit-config.yaml exists yet)
# — that's the Wave-0 contract. It will start passing once Plan 01-02
# lands the pre-commit config.
#
# Self-cleans via trap-on-EXIT so the fake-key file is never committed
# even on script interrupt.

set -euo pipefail

FIXTURE_PATH="services/backend/app/_test_leak.py"

cleanup() {
  git restore --staged "$FIXTURE_PATH" 2>/dev/null || true
  rm -f "$FIXTURE_PATH"
}
trap cleanup EXIT

# 1. Ensure the parent directory exists.
mkdir -p "$(dirname "$FIXTURE_PATH")"

# 2. Create the known-bad fixture: a fake OpenAI key with the
#    sk-proj- prefix that gitleaks' default ruleset matches.
cat > "$FIXTURE_PATH" <<'EOF'
OPENAI_API_KEY = "sk-proj-1234567890abcdef1234567890abcdef1234567890abcdef"
EOF

# 3. Stage it.
git add "$FIXTURE_PATH"

# 4. Run pre-commit on the staged file. Expect non-zero exit
#    (gitleaks must reject the fake-leaked-key fixture).
if pre-commit run --files "$FIXTURE_PATH"; then
  echo "FAIL: pre-commit accepted a fake-secret fixture ($FIXTURE_PATH)"
  exit 1
fi

echo "PASS: pre-commit (gitleaks) blocked fake OpenAI key in $FIXTURE_PATH"
