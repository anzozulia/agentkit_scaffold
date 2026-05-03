"""Wave 0 stub — Attachment validation pipeline (CHAT-05).

Populated in plan 04-06 (Wave 2). Covers (post-04-06):
  - 25MB+1 bytes -> 413 (oversize); no chatkit_attachments row
  - PNG bytes claiming image/jpeg -> 415 (claimed-vs-sniffed mismatch); no row
  - .exe bytes claiming image/png -> 415 (allowlist miss); no row
  - garbage bytes (filetype.guess returns None) -> 415 (unrecognized format); no row
  - valid PNG bytes claiming image/png -> 200 + chatkit_attachments row inserted with
    sniffed_mime="image/png", claimed_mime="image/png", size_bytes=len(data), filename
  - GET /api/chatkit/attachments/{id}/content with cookie from a DIFFERENT conversation_id -> 403 (D-17)

Fixture files: services/backend/tests/fixtures/attachments/{valid.png,valid.jpg,valid.webp,valid.pdf}
committed in plan 04-01 Task 2.
"""
from __future__ import annotations

import pytest


@pytest.mark.asyncio
async def test_attachment_validation_wave_0_stub() -> None:
    """Wave 0 stub. Real assertions land in plan 04-06 Task 2."""
    pytest.skip("Wave 0 stub - populated in plan 04-06")
