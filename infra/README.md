# infra/

Phase 8 (TOOL-01, TOOL-02) lands Prometheus + Grafana provisioning material
here:

- `infra/prometheus/` — scrape config + rule files (JSON-as-code).
- `infra/grafana/provisioning/` — datasources + dashboards (JSON-as-code).
- `infra/grafana/dashboards/` — exported dashboard JSON.

Phase 1 leaves an empty `.gitkeep` in this directory so the path is tracked
after a fresh clone. The directory is intentionally empty until Phase 8.

Phase 2 additions:

- `infra/postgres/init.sql` — Phase 2 dual-DB bootstrap script (creates `agentkit_crm` + `agentkit_crm_test` on first volume init).
