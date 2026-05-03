-- infra/postgres/init.sql
-- Phase 2 (D-14): create the CRM DBs. Phase 3 (D-18): also creates agentkit_test
-- for the backend integration test suite.
--
-- POSTGRES_DB=agentkit (from .env) is created BY the postgres entrypoint BEFORE this script
-- runs, so we only create the second one here. We also create the test DB used by Phase 2
-- integration tests (D-15).
--
-- This script is mounted via docker-compose.yml volumes:
--   ./infra/postgres/init.sql:/docker-entrypoint-initdb.d/init.sql:ro
--
-- Lifecycle:
--   The postgres:17-alpine entrypoint runs every *.sql file under
--   /docker-entrypoint-initdb.d/ ONCE on first volume initialisation (when pg_data is empty).
--   On `docker compose down -v` + re-up, the volume is wiped and this script runs again.
--   Recovery from accidental DROP DATABASE: `make clean && make demo`.
--
-- Postgres does NOT support `CREATE DATABASE IF NOT EXISTS`. We use a
-- `SELECT 'CREATE DATABASE ...' WHERE NOT EXISTS ... gexec` shape, which is the
-- canonical idiom for idempotent database creation in Postgres init scripts.
-- (Strictly speaking idempotency is unnecessary here -- this script only runs on a fresh
-- volume -- but the gate makes intent explicit and survives ad-hoc re-runs.)
--
-- Threat model T-2-03-02 (Information Disclosure): this file MUST contain zero
-- secret literals. The role is created by the postgres image entrypoint
-- from POSTGRES_USER and the matching credential env var. We assign DB ownership only.

\set ON_ERROR_STOP on

-- CR-02: read the role name from the entrypoint-injected POSTGRES_USER env var
-- instead of hardcoding `agentkit`. `format('... %I', :'role')` quote-identifies
-- the role safely, so a fork that rotates POSTGRES_USER per FORK_CHECKLIST §2
-- still gets correct DB ownership without a fresh-volume init failure.
\set role `echo "$POSTGRES_USER"`

-- agentkit_crm -- owned by the role created by the postgres entrypoint.
SELECT format('CREATE DATABASE agentkit_crm OWNER %I', :'role')
WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname = 'agentkit_crm')\gexec

-- agentkit_crm_test -- for the Phase 2 integration test suite (D-15).
SELECT format('CREATE DATABASE agentkit_crm_test OWNER %I', :'role')
WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname = 'agentkit_crm_test')\gexec

-- agentkit_test -- for the Phase 3 backend integration test suite (D-15/D-16).
SELECT format('CREATE DATABASE agentkit_test OWNER %I', :'role')
WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname = 'agentkit_test')\gexec

-- (No CREATE DATABASE for `agentkit` -- the postgres image entrypoint already creates it
--  from the POSTGRES_DB env var.)
