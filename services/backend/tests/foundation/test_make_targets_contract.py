"""Phase 8 gap-closure (Plan 08-10) — pin Makefile + DEMO-DEVIATIONS invariants.

Catches future regressions of BL-01 / BL-03 / BL-04:
  - make e2e MUST use -f docker-compose.yml (demo profile).
  - make e2e MUST gate on MOCK_LLM=1 in .env (not just shell prefix).
  - make verify-seam MUST carry a positive assertion (BL-03 false-green marker).
  - docs/DEMO-DEVIATIONS.md MUST NOT instruct `sudo route add`; MUST use /etc/hosts.

Pure-text greps; runs offline; no docker dependency.

NOTE (B1 fix from plan-checker): the repo-root Makefile and docs/DEMO-DEVIATIONS.md
are NOT bind-mounted into the backend container (only ./services/backend:/app is).
This test therefore runs FROM THE HOST, not via `docker compose exec`:

    cd services/backend && uv run pytest tests/foundation/test_make_targets_contract.py -v

``_find_repo_root`` walks ``Path(__file__).resolve().parents`` from the test file's
location and reliably finds the repo root on the host filesystem.
"""
from __future__ import annotations

from pathlib import Path

import pytest


def _try_find_repo_root() -> Path | None:
    """Walk up from this test file until we find a directory containing Makefile + docs/.

    Returns None when the repo root cannot be located. Callers (and the
    module-level skipif) treat that as "test not runnable in this context"
    — specifically, inside the backend container `make test-backend` runs in
    where only ./services/backend:/app is bind-mounted (Makefile + docs/ are
    not visible).
    """
    here = Path(__file__).resolve()
    for ancestor in (here, *here.parents):
        if (ancestor / "Makefile").is_file() and (ancestor / "docs").is_dir():
            return ancestor
    for candidate in (Path("/workspace"), Path("/repo"), Path.cwd()):
        if (candidate / "Makefile").is_file() and (candidate / "docs").is_dir():
            return candidate
    return None


pytestmark = pytest.mark.skipif(
    _try_find_repo_root() is None,
    reason=(
        "Repo-root Makefile + docs/ not bind-mounted into this container. "
        "Run host-side: cd services/backend && uv run pytest tests/foundation/test_make_targets_contract.py"
    ),
)


def _find_repo_root() -> Path:
    root = _try_find_repo_root()
    assert root is not None, "skipif should have prevented entry"
    return root


def _read(name: str) -> str:
    return (_find_repo_root() / name).read_text(encoding="utf-8")


def test_e2e_target_uses_demo_compose() -> None:
    """BL-01 — make e2e MUST explicitly target the demo profile (-f docker-compose.yml)."""
    makefile = _read("Makefile")
    assert "docker compose -f docker-compose.yml up -d --wait" in makefile, (
        "BL-01 regression: make e2e recipe must use 'docker compose -f docker-compose.yml "
        "up -d --wait' to run E2E against demo-shape nginx frontends, not the auto-merged "
        "dev profile."
    )


def test_e2e_target_checks_env_mock_llm() -> None:
    """BL-01 — make e2e MUST refuse to run without MOCK_LLM=1 in .env."""
    makefile = _read("Makefile")
    # Anchor-strict regex inside the Makefile recipe; the Makefile $$ escape
    # yields literal $ at recipe-runtime, so the source-text shape is '^MOCK_LLM=1$$'.
    assert "^MOCK_LLM=1$$" in makefile, (
        "BL-01 regression: make e2e must contain a grep -E '^MOCK_LLM=1$$' .env precheck "
        "to refuse to run with MOCK_LLM=0 (which would hit the real OpenAI API)."
    )


def test_verify_seam_has_positive_assertion() -> None:
    """BL-03 — verify-seam MUST positively assert the crm: block was removed."""
    makefile = _read("Makefile")
    # The failure-message string is a stable marker for the positive assertion.
    # Counting matches catches the case where only one of two compose files
    # gets the assertion added (the recipe must guard both base + override).
    assert makefile.count("BL-03 false-green") == 2, (
        "BL-03 regression: verify-seam must contain TWO 'BL-03 false-green' assertions "
        "— one for docker-compose.yml, one for docker-compose.override.yml — so a "
        "broken sed strip cannot silently pass docker compose config --quiet."
    )


def test_demo_deviations_no_route_add() -> None:
    """BL-04 — DEMO-DEVIATIONS.md MUST NOT instruct the broken `route add` command."""
    deviations = _read("docs/DEMO-DEVIATIONS.md")
    assert "sudo route add" not in deviations, (
        "BL-04 regression: docs/DEMO-DEVIATIONS.md must not use 'sudo route add' "
        "(broken on macOS/Linux — args reversed, DNS hostname rejected). Use the "
        "portable /etc/hosts approach."
    )
    assert "/etc/hosts" in deviations, (
        "BL-04 regression: docs/DEMO-DEVIATIONS.md OpenAI 5xx scenario must document "
        "the /etc/hosts approach as the portable replacement for the broken route add."
    )
