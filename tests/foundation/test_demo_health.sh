#!/usr/bin/env bash
# Phase 1 acceptance test: `make demo` from a clean state must boot 6 healthy containers.
# (postgres, redis, backend, crm, user-frontend, admin-frontend)
#
# Per RESEARCH §Pitfall E: Postgres initdb on first boot can take 15-25s on a slow laptop.
# We sleep 60s then probe — generous but not infinite.
set -euo pipefail

cleanup() {
  echo "[cleanup] running 'make down'"
  make down >/dev/null 2>&1 || true
}
trap cleanup EXIT

echo "[1/3] make demo"
make demo

echo "[2/3] waiting 60s for healthchecks to settle"
sleep 60

EXPECTED_HEALTHY=6
ACTUAL_HEALTHY=$(docker compose -f docker-compose.yml ps --filter "health=healthy" -q | wc -l | tr -d ' ')

echo "[3/3] container health probe: expected >= ${EXPECTED_HEALTHY}, got ${ACTUAL_HEALTHY}"

if [[ "${ACTUAL_HEALTHY}" -ge "${EXPECTED_HEALTHY}" ]]; then
  docker compose -f docker-compose.yml ps --format "table {{.Service}}\t{{.Status}}"
  echo "PASS: ${ACTUAL_HEALTHY} containers healthy"
  exit 0
fi

echo "FAIL: expected ${EXPECTED_HEALTHY} healthy containers, got ${ACTUAL_HEALTHY}"
docker compose -f docker-compose.yml ps --format "table {{.Service}}\t{{.Status}}"
docker compose -f docker-compose.yml logs --tail=30
exit 1
