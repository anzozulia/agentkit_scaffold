"""OpenAI models catalog lifespan loader — covers AI-09.

Populated in plan 05-06 (Wave 2). Drives the lifespan startup directly with a
monkeypatched ``AsyncModels.list`` (full attribute path used in the
``setattr`` calls below) to validate both the happy path (gpt-5 family
filter) and the fallback path (D-04 seed list when /v1/models raises).

Notes on the test approach:

- ``ASGITransport(app=app)`` does NOT run the FastAPI lifespan; the
  conftest.py ``client`` fixture seeds ``app.state.available_models`` directly
  for endpoint tests. THIS file goes one level deeper — it actually drives the
  lifespan generator via ``app.router.lifespan_context`` (FastAPI 0.136
  exposes this; verified against the live container).
- ``importlib.reload(app.main)`` forces a fresh module so the lifespan
  captures the monkeypatched SDK at startup. Without the reload, ``app.main``
  is cached from session import and the patch is never observed.
- The monkeypatch target was verified at execution time via
  ``from openai.resources.models import AsyncModels; AsyncModels.list``
  (resolves to a coroutine attribute on the AsyncModels resource class on
  openai-python 2.x).
"""
from __future__ import annotations

import importlib
from typing import Any

import pytest


class _FakeModel:
    """Minimal Model shape — only ``.id`` is read by the lifespan filter."""

    def __init__(self, id: str) -> None:
        self.id = id


class _FakeAsyncPage:
    """Minimal AsyncPage shape — supports ``[m async for m in page]``."""

    def __init__(self, models: list[_FakeModel]) -> None:
        self._models = models

    def __aiter__(self) -> _FakeAsyncPage:
        self._iter = iter(self._models)
        return self

    async def __anext__(self) -> _FakeModel:
        try:
            return next(self._iter)
        except StopIteration:
            raise StopAsyncIteration


async def _drive_lifespan() -> Any:
    """Drive ``app.main.app``'s lifespan once; return the app for assertions.

    Reloads ``app.main`` so the lifespan body picks up monkeypatched SDK
    attributes (the module is otherwise cached for the test session).
    """
    import app.main as main_module

    importlib.reload(main_module)
    app = main_module.app
    async with app.router.lifespan_context(app):
        return app


@pytest.mark.asyncio
async def test_lifespan_filters_to_gpt_5_family(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """AI-09 happy path: lifespan filters /v1/models to gpt-5* only."""
    fake_models = _FakeAsyncPage(
        [
            _FakeModel(id="gpt-5.4"),
            _FakeModel(id="gpt-5.4-mini"),
            _FakeModel(id="gpt-4.1"),                 # excluded
            _FakeModel(id="text-embedding-3-small"),  # excluded
        ]
    )

    async def fake_list(self: Any, *args: Any, **kwargs: Any) -> Any:
        return fake_models

    monkeypatch.setattr(
        "openai.resources.models.AsyncModels.list", fake_list,
    )
    app = await _drive_lifespan()
    assert sorted(app.state.available_models) == ["gpt-5.4", "gpt-5.4-mini"]


@pytest.mark.asyncio
async def test_lifespan_falls_back_when_models_list_raises(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """AI-09 fallback: /v1/models error -> D-04 seed list bound on app.state."""

    async def fake_list(self: Any, *args: Any, **kwargs: Any) -> Any:
        raise RuntimeError("openai down")

    monkeypatch.setattr(
        "openai.resources.models.AsyncModels.list", fake_list,
    )
    app = await _drive_lifespan()
    assert app.state.available_models == ["gpt-5.4", "gpt-5.4-mini"]
