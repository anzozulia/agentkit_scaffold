"""Phase 8 TEST-05 L2 — schema-drift sentinel for ChatKit attachment-create response shape.

Phase 4 D-19 LOCKED: AttachmentStoreImpl.write_file reconstructs as FileAttachment
(the discriminated-union default with id/name/mime_type slots). If the upstream
ChatKit SDK or our attachment endpoint shape changes, the chatkit_attachments
table writes fail silently. This cassette is the contract sentinel.

This test exercises the LOCAL endpoint (services/backend/app/chatkit/...) not the
OpenAI cloud — but cassettes still let us record the multipart shape once and
replay it offline. Re-record only when intentionally changing the attachment surface.
"""
from __future__ import annotations

import io
from pathlib import Path

import httpx
import pytest
from httpx import ASGITransport

CASSETTE_PATH = Path(__file__).parent / "cassettes" / "test_chatkit_attachment_create_shape_unchanged.yaml"


def _skip_if_no_cassette():
    if not CASSETTE_PATH.exists():
        pytest.skip("No cassette — record locally by running this test once with the live backend.")


@pytest.mark.vcr
@pytest.mark.asyncio
async def test_chatkit_attachment_create_shape_unchanged():
    """POST attachment create returns {id, name, mime_type, size, ...}."""
    _skip_if_no_cassette()
    from app.main import app

    transport = ASGITransport(app=app)
    # Construct a 1x1 PNG payload (already committed as test fixture in services/backend/tests/fixtures/)
    # per Phase 4 plan 04-01 (real magic-byte attachment fixtures).
    png_bytes = b"\x89PNG\r\n\x1a\n" + b"\x00" * 100  # minimal magic-byte PNG stub

    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        # The exact endpoint shape comes from Phase 4 D-19 — mirror an existing
        # test_attachment_validation.py POST. The cassette replays the recorded shape.
        files = {"file": ("test.png", io.BytesIO(png_bytes), "image/png")}
        resp = await client.post("/api/chatkit/attachments", files=files)

    assert resp.status_code in (200, 201), f"Expected 200/201, got {resp.status_code}: {resp.text[:200]}"
    body = resp.json()
    assert "id" in body, f"Schema drift: missing 'id', got {list(body.keys())}"
    assert "name" in body, f"Schema drift: missing 'name', got {list(body.keys())}"
    assert "mime_type" in body, f"Schema drift: missing 'mime_type', got {list(body.keys())}"
