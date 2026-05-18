"""TOOL-03 + TOOL-04 + D-01/D-02/D-03 invariants on the committed Grafana dashboard JSON.

Foundation tests run in the standard backend test container; they parse the
committed JSON file from the repo root so a UI-edit drift is caught at test time
(independent of whether the Grafana container is running).
"""
from __future__ import annotations

import json
from pathlib import Path

import yaml


def _find_infra_root() -> Path:
    """Locate the repo root by walking up from this file until we find `infra/grafana`.

    Works both inside the backend container (where the file lives at
    /app/tests/foundation/...) and on the host (services/backend/tests/foundation/...).
    """
    here = Path(__file__).resolve()
    for ancestor in (here, *here.parents):
        candidate = ancestor / "infra" / "grafana"
        if candidate.is_dir():
            return ancestor
    # Container case: tests are bind-mounted under /app/tests, but infra/ is not.
    # Fall back to a sibling path under the workspace.
    candidates = [
        Path("/workspace"),
        Path("/repo"),
        Path.cwd(),
    ]
    for c in candidates:
        if (c / "infra" / "grafana").is_dir():
            return c
    raise RuntimeError(
        "Could not locate infra/grafana/ — bind-mount the repo root into the test container "
        "or run this test from the host."
    )


REPO_ROOT = _find_infra_root()
DASHBOARD_JSON = REPO_ROOT / "infra/grafana/dashboards/agentkit-overview.json"
PROVISIONING_DASHBOARDS_YML = REPO_ROOT / "infra/grafana/provisioning/dashboards/dashboard.yml"


def _load_dashboard() -> dict:
    with DASHBOARD_JSON.open() as f:
        return json.load(f)


def _non_row_panels(dash: dict) -> list[dict]:
    return [p for p in dash.get("panels", []) if p.get("type") != "row"]


def test_dashboard_has_at_least_9_panels():
    dash = _load_dashboard()
    panels = _non_row_panels(dash)
    assert len(panels) >= 9, f"TOOL-03 / D-01: expected >=9 non-row panels, got {len(panels)}"


def test_every_panel_has_no_value():
    dash = _load_dashboard()
    missing: list[str] = []
    for panel in _non_row_panels(dash):
        no_value = (
            panel.get("fieldConfig", {}).get("defaults", {}).get("noValue")
        )
        if not no_value or not isinstance(no_value, str):
            missing.append(panel.get("title", "<untitled>"))
    assert not missing, f"TOOL-04 / D-02: panels missing noValue config: {missing}"


def test_default_time_range_is_7d():
    dash = _load_dashboard()
    assert dash["time"]["from"] == "now-7d", "D-02: dashboard must open on Last 7d"
    assert dash["time"]["to"] == "now"


def test_per_agent_dimension_present():
    """D-03: Latency, Tool-usage, Volume panels must carry agent dimension."""
    dash = _load_dashboard()
    by_agent_panels = [
        p for p in _non_row_panels(dash) if "by agent" in p.get("title", "").lower()
    ]
    assert len(by_agent_panels) >= 3, (
        f"D-03: expected >=3 panels with 'by agent' in title (Latency, Tool-usage, Volume); "
        f"found {[p.get('title') for p in by_agent_panels]}"
    )
    for panel in by_agent_panels:
        targets = panel.get("targets", [])
        assert any(
            "by (" in t.get("expr", "") and "agent" in t.get("expr", "")
            for t in targets
        ), f"D-03: panel {panel.get('title')!r} missing 'by (...agent...)' in PromQL expr"


def test_provisioning_disallows_ui_updates():
    with PROVISIONING_DASHBOARDS_YML.open() as f:
        cfg = yaml.safe_load(f)
    provider = cfg["providers"][0]
    assert provider["allowUiUpdates"] is False, "D-02 + Pitfall #18: UI updates must not overwrite committed JSON"
    assert provider["editable"] is False, "D-02 + Pitfall #18: dashboard must be read-only in UI"
