#!/usr/bin/env bash
# Phase 1 acceptance test: `make demo` from a clean state must boot 6 healthy containers.
# (postgres, redis, backend, crm, user-frontend, admin-frontend)
#
# WR-01 fix: poll until all containers are healthy (or budget exhausted)
# instead of sleeping a flat 60s. Cuts wall-clock on fast machines, gives
# slow laptops headroom, and surfaces per-container health on failure.
# Per RESEARCH §Pitfall E: Postgres initdb on first boot can take 15-25s
# on a slow laptop, so the budget defaults to 120s.
set -euo pipefail

EXPECTED_HEALTHY=6
TIMEOUT=${TIMEOUT:-120}    # seconds — overridable for CI/forks
INTERVAL=${INTERVAL:-3}    # seconds between polls

cleanup() {
  echo "[cleanup] running 'make down'"
  make down >/dev/null 2>&1 || true
}
trap cleanup EXIT

echo "[1/4] make demo"
make demo

echo "[2/4] polling for ${EXPECTED_HEALTHY} healthy containers (timeout=${TIMEOUT}s, interval=${INTERVAL}s)"

# `docker compose ps --filter` only supports the `status` filter (not `health`) on Compose v2.
# Inspect each container's State.Health.Status directly.
deadline=$((SECONDS + TIMEOUT))
ACTUAL_HEALTHY=0
while [[ $SECONDS -lt $deadline ]]; do
  ACTUAL_HEALTHY=$(docker compose -f docker-compose.yml ps -q \
    | xargs -r docker inspect --format '{{.State.Health.Status}}' \
    | grep -c '^healthy$' | tr -d ' ')
  if [[ "${ACTUAL_HEALTHY}" -ge "${EXPECTED_HEALTHY}" ]]; then
    echo "[3/4] container health gate passed: ${ACTUAL_HEALTHY}/${EXPECTED_HEALTHY} healthy after ${SECONDS}s"
    docker compose -f docker-compose.yml ps --format "table {{.Service}}\t{{.Status}}"
    break
  fi
  sleep "${INTERVAL}"
done

if [[ "${ACTUAL_HEALTHY}" -lt "${EXPECTED_HEALTHY}" ]]; then
  echo "FAIL: only ${ACTUAL_HEALTHY}/${EXPECTED_HEALTHY} healthy after ${TIMEOUT}s"
  echo "Per-container health:"
  docker compose -f docker-compose.yml ps -q \
    | xargs -r docker inspect --format '{{.Name}}: {{.State.Health.Status}}'
  echo "---"
  docker compose -f docker-compose.yml ps --format "table {{.Service}}\t{{.Status}}"
  echo "---"
  docker compose -f docker-compose.yml logs --tail=30
  exit 1
fi

# IN-05: validate the HTTP `/health` contract (FastAPI services). Docker
# healthcheck status confirms the container's HEALTHCHECK CMD passes; this
# step confirms that an external HTTP client also receives the expected
# `{"ok":true}` JSON body and 200 status from the host-facing port.
echo "[4/4] validating /health HTTP contract on host-facing ports"
for url in http://localhost:8000/health http://localhost:8001/health; do
  resp=$(curl -fsS --max-time 5 "$url" || echo "FAIL")
  if [[ "$resp" != '{"ok":true}' ]]; then
    echo "FAIL: $url returned: $resp"
    exit 1
  fi
  echo "  $url -> $resp"
done

echo "PASS: ${ACTUAL_HEALTHY} containers healthy + /health contract validated"
exit 0
