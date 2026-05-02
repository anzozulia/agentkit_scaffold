# tests/foundation/

Phase 1 acceptance fixtures. These scripts verify the conventions calcified in Phase 1
do what they claim — pre-commit hooks block known-bad inputs, `make demo` boots a healthy
stack from a clean state.

## Prerequisites (host)

- Docker Engine 28.x + Docker Compose v2 (`docker compose version`)
- GNU Make 3.81+ (`make --version`)
- pre-commit 4.x (`pre-commit --version` — install with `pipx install pre-commit` or `brew install pre-commit`)
- A clean checkout of this repo (or a fresh `git worktree`)

## What each script proves

| Script | Requirement | What it asserts |
|--------|-------------|-----------------|
| `test_precommit_ruff.sh` | FOUND-05a | Pre-commit blocks (or auto-fixes) a Python file with an unused import. |
| `test_precommit_prettier.sh` | FOUND-05b | Pre-commit blocks (or auto-fixes) a TS file with non-Prettier formatting. |
| `test_precommit_secret.sh` | FOUND-05c (D-10) | gitleaks blocks a Python file containing a fake `sk-proj-...` OpenAI key. |
| `test_precommit_run_sync_ban.sh` | FOUND-05d (D-11) | The local `ban-runner-run-sync` hook blocks a Python file calling `Runner.run_sync(...)`. |
| `test_demo_health.sh` | FOUND-08a | `make demo` from a clean state boots ≥6 containers reporting `healthy`. |

## Running them

Run individually:

    bash tests/foundation/test_precommit_secret.sh

Or all of them in a phase-acceptance battery (after Wave 1+ land):

    for f in tests/foundation/test_*.sh; do
      echo "=== $f ==="
      bash "$f" || { echo "FAIL: $f"; exit 1; }
    done
    echo "All Phase 1 fixtures passed."

## Self-cleanup contract

Every script registers a `trap cleanup EXIT` so a partial run never leaves orphan
`_test_*.py` / `_test_*.ts` files staged or on disk. If a fixture leaves an orphan,
that's a bug in the script.

## Why fake-leaky fixtures?

`test_precommit_secret.sh` writes a string that *looks* like a real OpenAI API key.
It is fake — no quota, no auth, no value — and exists only to prove gitleaks fires.
Do not commit real secrets to test the hook; the hook itself is the test.
