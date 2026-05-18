"""Phase 8 plan 03 — fixtures for backend integration tests.

Strategy: REUSE the parent ``tests/conftest.py`` fixtures (engine, session,
client, seed_conversation) via pytest's nested-conftest auto-discovery.
Tests in this folder simply request ``session`` / ``client`` and get the
TRUNCATE-per-test isolated database that the parent conftest provides.

The integration test added under this folder
(``test_mock_llm_streamer.py``) drives ``mock_run_streamed`` directly with a
real ``PersistRunHooks`` wired to the test session, then asserts that the
``turns`` and ``tool_calls`` tables grew. This is the "integration" layer
because it exercises the full hook → DB → ConversationBus pipeline; pure
unit tests for individual hook callbacks live in
``tests/test_persist_run_hooks.py``.

No fixture overrides are needed at this level today. The empty file (with
just the docstring) keeps pytest happy and gives a hook point for any
future integration-only fixtures the next plans add.
"""
from __future__ import annotations
