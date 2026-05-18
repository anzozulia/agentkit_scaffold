"""Phase 8 BL-02 gap closure — PROMETHEUS_RETENTION env var must be interpolated.

.env.example declares PROMETHEUS_RETENTION=7d and FORK_CHECKLIST §6 instructs
fork operators to set it in .env to adjust Prometheus retention. This test
pins the compose-side contract: docker-compose.yml's prometheus.command MUST
interpolate ${PROMETHEUS_RETENTION:-7d}, not hardcode the value. A future
refactor that replaces the interpolation with a literal '7d' is caught here.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml


class _ComposeLoader(yaml.SafeLoader):
    """Tolerates Compose v2.24+ custom tags like !override; mirrors
    test_compose_override_alembic_mount.py's loader."""


def _strip_unknown_tag(loader: yaml.SafeLoader, tag_suffix: str, node: yaml.Node) -> Any:
    if isinstance(node, yaml.ScalarNode):
        return loader.construct_scalar(node)
    if isinstance(node, yaml.SequenceNode):
        return loader.construct_sequence(node, deep=True)
    if isinstance(node, yaml.MappingNode):
        return loader.construct_mapping(node, deep=True)
    return None


_ComposeLoader.add_multi_constructor("!", _strip_unknown_tag)


def _find_repo_root() -> Path:
    """Locate the repo root by walking up until docker-compose.yml is found.

    Works both inside the backend container (file bind-mounted at
    /app/docker-compose.yml via docker-compose.override.yml plan 08-09 entry)
    and on the host (repo root). Mirrors the upward-walk pattern in
    test_compose_override_alembic_mount.py._find_repo_root.
    """
    here = Path(__file__).resolve()
    for ancestor in (here, *here.parents):
        candidate = ancestor / "docker-compose.yml"
        if candidate.is_file():
            return ancestor
    for candidate in (Path("/workspace"), Path("/repo"), Path.cwd()):
        if (candidate / "docker-compose.yml").is_file():
            return candidate
    raise FileNotFoundError("docker-compose.yml not found in any ancestor")


def _load_compose() -> dict[str, Any]:
    compose_path = _find_repo_root() / "docker-compose.yml"
    with compose_path.open("r", encoding="utf-8") as fh:
        return yaml.load(fh, Loader=_ComposeLoader)  # noqa: S506 — _ComposeLoader is safe-derived


def test_prometheus_command_uses_env_interpolation() -> None:
    """BL-02 — prometheus.command MUST interpolate ${PROMETHEUS_RETENTION."""
    compose = _load_compose()
    cmd = compose["services"]["prometheus"]["command"]
    assert isinstance(cmd, list), f"prometheus.command must be a list; got {type(cmd)}"
    matching = [c for c in cmd if "${PROMETHEUS_RETENTION" in str(c)]
    assert len(matching) == 1, (
        "BL-02 regression: docker-compose.yml prometheus.command must contain exactly "
        "one entry interpolating ${PROMETHEUS_RETENTION...}. FORK_CHECKLIST §6 documents "
        f"this; current command list = {cmd}"
    )


def test_default_fallback_is_7d() -> None:
    """BL-02 — the env interpolation MUST carry a 7d default fallback."""
    compose = _load_compose()
    cmd = compose["services"]["prometheus"]["command"]
    matching = [c for c in cmd if ":-7d" in str(c)]
    assert len(matching) == 1, (
        "BL-02 regression: prometheus.command env interpolation must use "
        "${PROMETHEUS_RETENTION:-7d} so the demo profile boots without an .env entry. "
        f"Current command list = {cmd}"
    )


def test_env_example_still_declares_retention() -> None:
    """FORK_CHECKLIST §6 instruction relies on .env.example declaring the variable."""
    env_example = _find_repo_root() / ".env.example"
    contents = env_example.read_text(encoding="utf-8")
    assert "PROMETHEUS_RETENTION=7d" in contents, (
        ".env.example must declare PROMETHEUS_RETENTION=7d for FORK_CHECKLIST §6 to be accurate."
    )
