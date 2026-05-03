"""Pitfall #14 architectural seam: services/backend/ MUST NOT import services/crm/.

This is a static check (no need to start either app). Walks services/backend/ files
looking for any forbidden import shapes that would only resolve if both services
shared a sys.path. MIRROR of services/crm/tests/test_no_backend_import.py with
the crm/backend naming swap.

Behavior in Phase 1: passes vacuously (services/backend/ exists with Phase 1 stub
but contains no CRM imports).
Behavior in Phase 3+: fires LOUDLY if BEND-* tasks accidentally reach across the seam.

CRM Plan 10 deviation Rule 1 (carried verbatim): tests run inside the BACKEND docker
container at /app/tests/test_no_crm_import.py — only 2 parents exist (`/app/tests` →
`/app` → `/`), so a module-level `parents[3]` access raised IndexError during
collection. Path resolution moved INSIDE the test function with a fallback to
pytest.skip so the test is robust whether executed from the host (where the
repo root is reachable) or from within the container (where services/crm/
isn't mounted and the test correctly skips).
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest


def _find_crm_src() -> Path | None:
    """Locate services/crm/ by walking up from this test file.

    Returns the path to services/crm/ if found in any ancestor, or None
    when running inside the BACKEND container (where crm/ isn't mounted).
    """
    here = Path(__file__).resolve()
    # Walk up at most 6 levels — enough to reach repo root from any reasonable
    # checkout depth, but bounded so we don't traverse the whole filesystem.
    for parent in [here, *here.parents][:7]:
        candidate = parent / "services" / "crm"
        if candidate.is_dir():
            return candidate
    return None


def test_backend_does_not_import_crm_models() -> None:
    """Walk every .py under services/backend/ and assert NO file matches any of the
    three forbidden cross-service import shapes. Vacuous pass when crm isn't
    visible (running inside the BACKEND container).
    """
    crm_src = _find_crm_src()
    if crm_src is None:
        pytest.skip("services/crm/ not visible (running inside the BACKEND container)")

    forbidden_patterns = [
        # `from services.crm ...` — explicit cross-service import
        re.compile(r"^\s*from\s+services\.crm\b", re.M),
        # `import services.crm ...` — explicit cross-service import
        re.compile(r"^\s*import\s+services\.crm\b", re.M),
        # `from ..crm` — relative import that resolves only if both share a parent package
        re.compile(r"from\s+\.\.\s*crm", re.M),
    ]
    violations: list[tuple[str, str]] = []
    repo_root = crm_src.parent.parent  # services/crm → services → repo root
    backend_src = repo_root / "services" / "backend"
    for py in backend_src.rglob("*.py"):
        text = py.read_text(encoding="utf-8")
        # WR-09: strip whole-line `#` comments before pattern matching so a future
        # `# Maybe later: from services.crm import x` note in services/backend/
        # doesn't flag as a violation. Mid-line `#` is rarer in import context;
        # the simple full-line scrub is sufficient for the patterns we check.
        text_no_comments = re.sub(r"^\s*#.*$", "", text, flags=re.M)
        for pat in forbidden_patterns:
            if pat.search(text_no_comments):
                violations.append((str(py.relative_to(repo_root)), pat.pattern))
    assert not violations, (
        f"Pitfall #14 violation: backend imports CRM modules. Violations: {violations}"
    )
