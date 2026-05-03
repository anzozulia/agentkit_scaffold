"""AttachmentStoreImpl — Phase 4 D-05/D-06/D-07/D-08/D-17.

The local-Docker-volume + filetype.py-sniff + 4-reject-path attachment pipeline.

Path layout:
- Bytes: /app/runtime_attachments/{attachment_id}.{ext}  (D-05 — named volume in compose)
- Metadata: chatkit_attachments table (D-06 — Phase 4 owns the migration)

Reject paths in write_file (D-07; Pitfall #10):

1. ``len(data) > settings.max_attachment_bytes`` -> 413 (oversize)
2. ``filetype.guess(head)`` is None -> 415 (unrecognized format)
3. ``guess.mime not in ALLOWED_MIME`` -> 415 (allowlist miss)
4. ``claimed_mime != guess.mime`` -> 415 (claim-vs-sniff mismatch — Pitfall #10)

Plus a pre-validation reject in ``create_attachment``: empty/oversize/non-allowlisted
claims fail loud BEFORE the upload URL is minted (advisory; client may still lie about
the bytes themselves — Reject 4 catches that on the byte path).

Per-conversation auth on read_file (D-17): cross-check ``instance.conversation_id``
against ``context.user_session.conversation_id``; raise 403 on mismatch. Defense-in-depth
— the cookie dep already ensures the user is authenticated; this row-level check ensures
user A can't view user B's attachment via a guessed attachment_id (T-04-05).

File I/O via ``asyncio.to_thread`` to keep sync writes off the event loop.

D-07 locks out python-magic (libmagic system dep) — pure-Python filetype.py only;
no ``import magic`` lines anywhere in this module.

Pending-state cross-check (Reject 4 implementation):

ChatKit's ``AttachmentStore`` ABC has only 3 methods (``generate_attachment_id`` /
``create_attachment`` / ``delete_attachment``). The two-phase upload's actual byte-write
hits a custom FastAPI route in plan 04-08 that calls ``write_file`` on this instance.
To carry the client-claimed MIME from create -> write, this class keeps a small
in-memory dict (``_pending_claims``) keyed by attachment_id. Entries are inserted in
``create_attachment``, consumed + cleared in ``write_file`` (whether validation
succeeds or fails), and also cleared in ``delete_attachment`` for the abandoned path.
The dict is in-process state under single-worker uvicorn (D-19) and grows by ≤1 entry
per active upload (TTL ≪ TTFB); commercial multi-worker forks would route this through
Redis (same swap pattern as ConversationBus).
"""
from __future__ import annotations

import asyncio
import logging
import mimetypes
import time
import uuid
from collections import OrderedDict
from dataclasses import dataclass
from pathlib import Path

import filetype
from chatkit.store import AttachmentStore
from chatkit.types import (
    Attachment,
    AttachmentCreateParams,
    AttachmentUploadDescriptor,
    FileAttachment,
)
from fastapi import HTTPException, status
from pydantic import AnyUrl
from sqlalchemy import select

from app.chatkit.context import AgentKitContext
from app.persistence.models.chatkit_attachment import ChatKitAttachment
from app.settings import settings

logger = logging.getLogger(__name__)

# Module-level constants — D-05/D-07/D-08
ATTACHMENT_DIR = Path("/app/runtime_attachments")
ALLOWED_MIME: frozenset[str] = frozenset({
    "image/png",
    "image/jpeg",
    "image/webp",
    "application/pdf",
})
SNIFF_BUFFER_BYTES = 262  # filetype.py recommended buffer (RESEARCH §7.1)


@dataclass(slots=True)
class _PendingClaim:
    """Client-claimed metadata captured at create_attachment, consumed at write_file."""
    name: str
    mime_type: str
    size: int


class AttachmentStoreImpl(AttachmentStore[AgentKitContext]):
    """Local-volume attachment store with filetype.py sniff + size cap + allowlist.

    Mirrors the customer-support sample's LocalAttachmentStore reference shape but
    adapted for D-05 (Docker volume, not in-memory bytes dict) + D-06 (DB-backed
    metadata, not Python dict) + D-08 (25MB cap + 4-type allowlist, not 5MB
    images-only).

    The 3 ABC methods (``generate_attachment_id`` / ``create_attachment`` /
    ``delete_attachment``) plus 2 custom methods (``write_file`` / ``read_file``)
    invoked by the FastAPI router in plan 04-08.

    Stateless w.r.t. the database (session arrives via ``context.db_session``);
    the in-memory ``_pending_claims`` dict is per-process state for the
    create -> write handshake (see module docstring).

    WR-04 — ``_pending_claims`` is TTL- + capacity-bounded:

    - ``_PENDING_TTL_S`` (300s): entries older than this are evicted on every
      ``create_attachment`` call. Closes the abandoned-upload leak (client
      mints a claim then never follows up with ``write_file`` — without the
      TTL the entry would live for the lifetime of the process).
    - ``_MAX_PENDING`` (1000): if the dict grows beyond this even after TTL
      sweep (e.g. an attacker faster than the TTL), the oldest entry is
      evicted in FIFO order. ``OrderedDict`` lets us pop the oldest in O(1).
    - Cleanup runs in ``_gc_pending`` once per insert. Cost is O(N) over the
      pending dict, which is bounded by ``_MAX_PENDING`` — i.e. O(1) amortised.
    """

    # WR-04 bounds — 5min TTL is comfortably longer than the typical
    # create→write window (TTFB on a 25MB upload over a 1Mbps link is ~3.5min;
    # add headroom for intermittent stalls). 1000 entries × ~150 bytes =
    # ~150KB worst case, well under any sensible per-process budget.
    _PENDING_TTL_S = 300
    _MAX_PENDING = 1000

    def __init__(self) -> None:
        # Pending claims keyed by attachment_id. Populated by create_attachment,
        # consumed (and cleared) by write_file or delete_attachment. Each
        # value is (timestamp, claim) so the GC can evict by age. OrderedDict
        # preserves insert order so popitem(last=False) drops the oldest.
        self._pending_claims: OrderedDict[str, tuple[float, _PendingClaim]] = OrderedDict()

    def _gc_pending(self) -> None:
        """Evict expired + over-capacity pending claims. Runs on every insert.

        Order matters: TTL eviction first (frees space for the new entry),
        then FIFO eviction if still above the cap. ``time.monotonic()``
        protects against wall-clock skew (NTP adjustments would otherwise
        confuse the TTL math).
        """
        now = time.monotonic()
        # TTL sweep — collect first, mutate second so we don't iterate-and-mutate.
        expired = [
            k for k, (ts, _) in self._pending_claims.items()
            if now - ts > self._PENDING_TTL_S
        ]
        for k in expired:
            self._pending_claims.pop(k, None)
        # Capacity sweep — popitem(last=False) drops oldest insert order.
        while len(self._pending_claims) >= self._MAX_PENDING:
            self._pending_claims.popitem(last=False)

    # ------------------------------------------------------------------
    # ABC method 1/3: generate_attachment_id
    # ------------------------------------------------------------------

    def generate_attachment_id(self, mime_type: str, context: AgentKitContext) -> str:
        """Generate a ChatKit-style attachment ID."""
        return f"att_{uuid.uuid4().hex}"

    # ------------------------------------------------------------------
    # ABC method 2/3: create_attachment (two-phase upload step 1)
    # ------------------------------------------------------------------

    async def create_attachment(
        self,
        input: AttachmentCreateParams,
        context: AgentKitContext,
    ) -> Attachment:
        """Two-phase upload step 1: register the pending attachment, return upload URL.

        Pre-validates the client-claimed MIME + size (advisory only — clients lie
        per Pitfall #10; the real check is on bytes in ``write_file``). The pending
        claim is stored on the instance for ``write_file`` to cross-check against
        the sniffed MIME (Reject 4).
        """
        # Pre-validate the client-claimed shape (advisory)
        if input.size > settings.max_attachment_bytes:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=(
                    f"Claimed size {input.size} exceeds "
                    f"{settings.max_attachment_bytes} bytes"
                ),
            )
        if input.mime_type not in ALLOWED_MIME:
            raise HTTPException(
                status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                detail=(
                    f"Claimed MIME {input.mime_type!r} not in allowlist "
                    f"{sorted(ALLOWED_MIME)}"
                ),
            )

        attachment_id = self.generate_attachment_id(input.mime_type, context)
        # Build the per-attachment upload URL via FastAPI's url_for (RESEARCH §7.2).
        # The route name is "upload_attachment" — registered by plan 04-08's
        # chatkit router.
        upload_url = str(
            context.request.url_for(
                "upload_attachment", attachment_id=attachment_id,
            ),
        )

        # WR-04: GC stale + overflow before insert so abandoned uploads can
        # never accumulate beyond _MAX_PENDING.
        self._gc_pending()

        # Stash the pending claim for write_file's cross-check (Reject 4).
        # WR-04: stored as (timestamp, claim) for the TTL sweep above.
        self._pending_claims[attachment_id] = (
            time.monotonic(),
            _PendingClaim(
                name=input.name,
                mime_type=input.mime_type,
                size=input.size,
            ),
        )

        attachment = FileAttachment(
            id=attachment_id,
            name=input.name,
            mime_type=input.mime_type,
            upload_descriptor=AttachmentUploadDescriptor(
                url=AnyUrl(upload_url), method="POST",
            ),
        )
        return attachment

    # ------------------------------------------------------------------
    # ABC method 3/3: delete_attachment
    # ------------------------------------------------------------------

    async def delete_attachment(
        self,
        attachment_id: str,
        context: AgentKitContext,
    ) -> None:
        """Phase 4 D-18: WRITE-only retention; ChatKit may still call this on item-cascade.

        Removes the on-disk file (if present) and clears any pending claim. The
        ``chatkit_attachments`` row is removed by ``PgChatKitStore.delete_attachment``
        (called by chatkit-python's framework in the same logical operation).
        """
        # Drop the pending claim (idempotent — may not exist if write_file ran).
        self._pending_claims.pop(attachment_id, None)

        for candidate in ATTACHMENT_DIR.glob(f"{attachment_id}.*"):
            await asyncio.to_thread(candidate.unlink, missing_ok=True)

    # ------------------------------------------------------------------
    # Custom method: write_file (two-phase upload step 2)
    # ------------------------------------------------------------------
    # Not on the AttachmentStore ABC — invoked directly by the FastAPI router
    # registered in plan 04-08's chatkit_protected_router (POST
    # /api/chatkit/attachments/{attachment_id}/upload).

    async def write_file(
        self,
        attachment_id: str,
        data: bytes,
        context: AgentKitContext,
    ) -> Attachment:
        """Two-phase upload step 2: validate + persist bytes + INSERT row.

        Reject paths (D-07 / Pitfall #10):

        - Empty payload -> 400 (defensive — ``filetype.guess(b'')`` returns None
          but we want a distinct status code for empty vs unrecognized).
        - Oversize -> 413 (server-side; client claim is advisory).
        - Unrecognized format -> 415 (filetype.guess returns None).
        - Allowlist miss -> 415 (sniffed MIME not in ALLOWED_MIME).
        - Claim-vs-sniff mismatch -> 415 (Pitfall #10).

        Validation runs BEFORE writing bytes to disk — no orphan files for
        invalid uploads. The chatkit_attachments row is INSERTed on the accept
        path with all 8 typed columns (D-06).
        """
        # Reject 0: empty payload
        if not data:
            # Clear pending claim — the upload is abandoned.
            self._pending_claims.pop(attachment_id, None)
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Empty payload",
            )

        # Reject 1: oversize (server-side; client advisory)
        if len(data) > settings.max_attachment_bytes:
            self._pending_claims.pop(attachment_id, None)
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=(
                    f"Attachment exceeds {settings.max_attachment_bytes} bytes "
                    f"(received {len(data)})"
                ),
            )

        # MIME sniff via filetype.py (D-07; pure-Python; NOT python-magic)
        head = (
            data[:SNIFF_BUFFER_BYTES] if len(data) >= SNIFF_BUFFER_BYTES else data
        )
        guess = filetype.guess(head)

        # Reject 2: unrecognized format
        if guess is None:
            self._pending_claims.pop(attachment_id, None)
            raise HTTPException(
                status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                detail="Unrecognized file format",
            )

        # Reject 3: allowlist miss
        if guess.mime not in ALLOWED_MIME:
            self._pending_claims.pop(attachment_id, None)
            raise HTTPException(
                status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                detail=(
                    f"File type {guess.mime!r} not in allowlist "
                    f"{sorted(ALLOWED_MIME)}"
                ),
            )

        # Reject 4: claim-vs-sniff mismatch (Pitfall #10)
        # Pop the pending claim — whether validation passes or fails below,
        # this entry is consumed exactly once. WR-04: tuple unpack drops the
        # stored timestamp; only the _PendingClaim is needed downstream.
        pending_entry = self._pending_claims.pop(attachment_id, None)
        pending = pending_entry[1] if pending_entry is not None else None
        if pending is not None and pending.mime_type != guess.mime:
            raise HTTPException(
                status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                detail=(
                    f"Claimed MIME {pending.mime_type!r} does not match sniffed "
                    f"{guess.mime!r}"
                ),
            )

        # All validations passed — persist bytes off-loop.
        ATTACHMENT_DIR.mkdir(parents=True, exist_ok=True)
        file_path = ATTACHMENT_DIR / f"{attachment_id}.{guess.extension}"
        await asyncio.to_thread(file_path.write_bytes, data)

        # INSERT chatkit_attachments row (8 typed columns per D-06).
        # Filename + claimed_mime fall back to sniffed values when the upload
        # bypassed create_attachment (e.g. unit tests calling write_file
        # directly). claimed_mime may equal sniffed_mime in that case — the
        # forensic-comparison value of the dual columns is still preserved
        # for any future production path that goes through create_attachment.
        filename = pending.name if pending is not None else f"{attachment_id}.{guess.extension}"
        claimed_mime = pending.mime_type if pending is not None else guess.mime
        row = ChatKitAttachment(
            id=attachment_id,
            conversation_id=context.user_session.conversation_id,
            filename=filename,
            sniffed_mime=guess.mime,
            claimed_mime=claimed_mime,
            size_bytes=len(data),
            # org_id and created_at use model defaults
            # (SINGLE_TENANT_ORG_ID + datetime.now(UTC))
        )
        context.db_session.add(row)
        await context.db_session.flush()

        return FileAttachment(
            id=attachment_id,
            name=filename,
            mime_type=guess.mime,
        )

    # ------------------------------------------------------------------
    # Custom method: read_file
    # ------------------------------------------------------------------
    # Not on the AttachmentStore ABC — invoked directly by the FastAPI route
    # GET /api/chatkit/attachments/{attachment_id}/content (plan 04-08).

    async def read_file(
        self,
        attachment_id: str,
        context: AgentKitContext,
    ) -> tuple[Attachment, bytes]:
        """D-17 per-conversation auth + read bytes from disk.

        Cross-check: row's ``conversation_id`` MUST match cookie's
        ``conversation_id``. Otherwise user A could load user B's attachment via a
        guessed ID (information disclosure — T-04-05).

        Returns ``(Attachment, bytes)``. The Attachment is reconstructed as
        :class:`FileAttachment` from typed columns (mirrors
        ``PgChatKitStore.load_attachment``).
        """
        row = await context.db_session.execute(
            select(ChatKitAttachment).where(
                ChatKitAttachment.id == attachment_id,
            ),
        )
        instance = row.scalar_one_or_none()
        if instance is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Attachment not found",
            )

        # D-17 per-conversation auth (T-04-05 mitigation)
        if instance.conversation_id != context.user_session.conversation_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cross-conversation attachment access denied",
            )

        # WR-06 hardening: derive the file path DETERMINISTICALLY from the
        # row's sniffed_mime via stdlib mimetypes.guess_extension(). This:
        #
        # - Eliminates the dirent-order non-determinism of the prior glob
        #   approach (which returned ``candidates[0]`` from filesystem order
        #   if two files ever shared the att_<hex> prefix).
        # - Avoids dotfile-glob edge cases (extension == "" never matches
        #   ``att_xyz.*``).
        # - Pairs with the route-level Path(pattern=...) constraint on
        #   attachment_id so traversal-style inputs never reach this glob.
        #
        # The route param is constrained to ``att_[a-f0-9]{32}`` and the
        # extension comes from a stdlib lookup, so the resulting path cannot
        # escape ATTACHMENT_DIR by design.
        #
        # Fallback: if mimetypes.guess_extension returns None for some future
        # MIME type the stdlib doesn't know yet (e.g. a fork relaxes
        # ALLOWED_MIME), fall back to the original glob — but log a warning
        # so it doesn't go unnoticed.
        ext = mimetypes.guess_extension(instance.sniffed_mime)
        if ext is not None:
            file_path = ATTACHMENT_DIR / f"{attachment_id}{ext}"
            if not file_path.exists():
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Attachment bytes not found on disk",
                )
        else:
            logger.warning(
                "mimetypes.guess_extension returned None — falling back to glob",
                extra={
                    "attachment_id": attachment_id,
                    "sniffed_mime": instance.sniffed_mime,
                },
            )
            candidates = list(ATTACHMENT_DIR.glob(f"{attachment_id}.*"))
            if not candidates:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Attachment bytes not found on disk",
                )
            file_path = candidates[0]
        data = await asyncio.to_thread(file_path.read_bytes)

        attachment = FileAttachment(
            id=attachment_id,
            name=instance.filename,
            mime_type=instance.sniffed_mime,
        )
        return attachment, data
