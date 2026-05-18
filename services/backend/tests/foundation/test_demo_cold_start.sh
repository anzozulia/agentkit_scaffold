#!/usr/bin/env bash
# Phase 8 DEPL-03 / SC#1 — cold-start smoke test.
#
# From a clean state, asserts `make demo` produces all 6 published services
# reachable within 30 seconds (SC#1 LOCKED at ROADMAP SC#1 "under 30 seconds").
#
# WARNING 4 (revision): the SC#1 hard ceiling is 30s — matches ROADMAP exactly.
# There is no 60s 'amnesty'; relaxing the gate is forbidden without a user-approved
# ROADMAP edit. First-run image pulls happen BEFORE this script runs (the
# check assumes images cached); operators must `docker compose pull` before
# invoking the SC#1 smoke.
#
# Set SKIP_CLEAN=1 to skip the destructive `make clean` step (used by `make test`).
# Set PREWARM=1 to run `docker compose pull` before `make clean` (recommended on
# first invocation in a clean environment so image-download time does not pollute
# the cold-start measurement).
set -euo pipefail

cd "$(dirname "$0")/../../../.."   # repo root: services/backend/tests/foundation/ → repo root

SC1_HARD_S=30   # ROADMAP SC#1 LOCKED: "cold-start in under 30 seconds"

echo "[smoke] Phase 8 cold-start smoke test (SC#1 LOCKED ceiling: ${SC1_HARD_S}s — ROADMAP § Phase 8 SC#1)"
echo "[smoke] Repo root: $(pwd)"

if [ "${PREWARM:-0}" = "1" ]; then
  echo "[smoke] PREWARM=1 — pulling images before cold-start measurement"
  docker compose pull
fi

if [ "${SKIP_CLEAN:-0}" != "1" ]; then
  echo "[smoke] Running make clean (destructive — drops volumes)"
  make clean
else
  echo "[smoke] SKIP_CLEAN=1 — skipping make clean"
fi

START=$(date +%s)
echo "[smoke] Running make demo at T=0..."
make demo

check_service() {
  local name="$1"
  local url="$2"
  while : ; do
    if curl -sf -m 2 "$url" >/dev/null 2>&1; then
      local elapsed=$(( $(date +%s) - START ))
      echo "[smoke] [+${elapsed}s] $name ($url) — reachable"
      return 0
    fi
    local now elapsed_total
    now=$(date +%s)
    elapsed_total=$(( now - START ))
    if [ "$elapsed_total" -ge "$SC1_HARD_S" ]; then
      echo "[smoke] [+${elapsed_total}s] $name ($url) — UNREACHABLE within SC#1 ${SC1_HARD_S}s ceiling"
      return 1
    fi
    sleep 1
  done
}

check_service "backend"        "http://localhost:8000/health"
check_service "crm"            "http://localhost:8001/health"
check_service "user-frontend"  "http://localhost:5173"
check_service "admin-frontend" "http://localhost:5174"
check_service "prometheus"     "http://localhost:9090/-/healthy"
check_service "grafana"        "http://localhost:3000/api/health"

END=$(date +%s)
TOTAL=$(( END - START ))

echo "[smoke] All services reachable in ${TOTAL}s"
if [ "$TOTAL" -gt "$SC1_HARD_S" ]; then
  echo "[smoke] FAIL: cold-start ${TOTAL}s exceeded SC#1 hard ceiling ${SC1_HARD_S}s"
  exit 1
fi
echo "[smoke] PASS: cold-start ${TOTAL}s <= ${SC1_HARD_S}s (SC#1)"
exit 0
