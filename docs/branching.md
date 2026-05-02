# Branching & Worktree Conventions

This repo uses **trunk-based development on `master`** with **GSD worktrees** for parallel
phase work. The Makefile is intentionally worktree-agnostic — `make dev` and `make demo`
work correctly from any worktree without per-worktree configuration.

## Branch lifecycle

- `master` — always green. All work merges back to `master` via PR.
- `gsd/phase-<N>-<slug>` — created automatically by `/gsd-execute-phase` for the duration of
  one phase. Deleted when the phase merges back to `master`.
- `gsd/<milestone>-<slug>` — milestone branches.
- No long-lived feature branches. No `develop`. No `release/*`. (CI is out of v1 scope.)

## Worktrees

Per `.planning/config.json`:`workflow.use_worktrees: true`, plan execution uses
`git worktree add` so multiple phases or plans can run concurrently without disturbing
the primary checkout. The GSD CLI handles this — see `/gsd-help`.

The Makefile must remain worktree-agnostic: targets use only relative paths within the
worktree and never assume the primary checkout location. Verified by running
`make demo` from a fresh `git worktree` directory.

## What does NOT live in the Makefile

- `wt-*` / `worktree.*` targets that wrap `/gsd-*` commands — duplicating GSD's
  worktree CLI in Makefile creates two sources of truth for branch/worktree state.
- Branch creation / deletion helpers — `gh pr create`, `git checkout -b`, etc. stay
  on the developer's normal git workflow.

## Why trunk-based

This is a scaffold designed to be forked into commercial projects. Forks vary wildly
in branching policy — `develop`/`main` flow, GitFlow, multi-environment release branches,
etc. The scaffold ships with the simplest defensible policy and expects forks to layer
their own complexity. v1 has no CI; the trunk is a documentation contract, not a
mechanically enforced gate.
