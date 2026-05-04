"""ConversationBus in-process pubsub — populated in plan 05-02 (Wave 1).

Covers: OBS-05 (``ConversationBus`` has subscribe/unsubscribe/publish; honours
``maxsize=256`` drop-on-full).

Stub created in plan 05-01 (Wave 0). Plan 05-02 replaces the
``pytest.skip(...)`` lines in-place with real assertions per 05-PATTERNS.md.
"""
from __future__ import annotations

import pytest


def test_subscribe_returns_queue() -> None:
    pytest.skip("Wave 0 stub - populated in plan 05-02")


def test_publish_delivers_to_subscribers() -> None:
    pytest.skip("Wave 0 stub - populated in plan 05-02")


def test_drop_on_full_does_not_block() -> None:
    pytest.skip("Wave 0 stub - populated in plan 05-02")


def test_unsubscribe_removes_queue() -> None:
    pytest.skip("Wave 0 stub - populated in plan 05-02")
