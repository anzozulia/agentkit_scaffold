---
phase: 04-chatkit-integration
reviewed: 2026-05-03T00:00:00Z
depth: standard
files_reviewed: 27
files_reviewed_list:
  - .env.example
  - docker-compose.override.yml
  - docker-compose.yml
  - services/backend/Dockerfile
  - services/backend/alembic/env.py
  - services/backend/alembic/versions/fe8a89f34ed5_add_chatkit_attachments_table.py
  - services/backend/app/api/chatkit.py
  - services/backend/app/auth/user_session.py
  - services/backend/app/chatkit/__init__.py
  - services/backend/app/chatkit/attachments.py
  - services/backend/app/chatkit/context.py
  - services/backend/app/chatkit/server.py
  - services/backend/app/chatkit/store.py
  - services/backend/app/main.py
  - services/backend/app/persistence/models/__init__.py
  - services/backend/app/persistence/models/chatkit_attachment.py
  - services/backend/app/settings.py
  - services/backend/pyproject.toml
  - services/backend/tests/conftest.py
  - services/backend/tests/fixtures/attachments/__init__.py
  - services/backend/tests/test_attachment_validation.py
  - services/backend/tests/test_chatkit_context.py
  - services/backend/tests/test_chatkit_endpoint_smoke.py
  - services/backend/tests/test_chatkit_server.py
  - services/backend/tests/test_chatkit_session.py
  - services/backend/tests/test_chatkit_store.py
  - services/backend/tests/test_migration_schema.py
  - services/backend/tests/test_settings.py
  - services/backend/tests/test_settings_chatkit.py
  - services/backend/tests/test_user_session_cookie.py
findings:
  critical: 4
  warning: 8
  info: 5
  total: 17
status: resolved
fixes_applied: 2026-05-03
fixes_commits:
  CR-01: 3527e2f
  CR-02: c26a032
  CR-03: 6cdcf6a, bfc38bd
  CR-04: 3f0323a
  WR-01: 7caff95
  WR-02: 6665f5b
  WR-03: ca25359
  WR-04: 5b42085
  WR-05: e7b86d9
  WR-06: e043842
  WR-07: 1cca17d
  WR-08: ca934cf
  IN-01: ced6d63
  IN-02: dd99872
  IN-03: 4a379e9
  IN-04: 3133667
  IN-05: d5c84c6
post_fix_test_count: "127 passed, 1 skipped"
---

## Resolution Log (2026-05-03)

All 17 findings resolved across 18 atomic fix commits (`3527e2f..bfc38bd`). Backend
test suite: **127 passed, 1 skipped** (baseline 126; +1 from new CR-02 regression
test `test_load_thread_rejects_cross_conversation_thread_id`).

| ID | Fix | Commit |
|----|-----|--------|
| CR-01 | RFC 6266 `filename*=UTF-8''` Content-Disposition | `3527e2f` |
| CR-02 | `_enforce_thread_owner` guard on 8 PgChatKitStore methods + regression test | `c26a032` |
| CR-03 | `gpt-5.4-mini` → `gpt-4o-mini`; `openai>=2.33,<3` | `6cdcf6a` + `bfc38bd` |
| CR-04 | `delete_thread` wipes `chatkit_attachments` rows + on-disk bytes | `3f0323a` |
| WR-01 | Phase-7 deferral note in cookie helper docstring (SameSite=Lax kept) | `7caff95` |
| WR-02 | `iat` preserved across sliding-TTL reissue | `6665f5b` |
| WR-03 | Dockerfile CMD adds `--proxy-headers --forwarded-allow-ips=*` | `ca25359` |
| WR-04 | `_pending_claims` TTL=300s, MAX=1000, FIFO eviction on insert | `5b42085` |
| WR-05 | `chatkit_attachments.conversation_id` FK now `ON DELETE CASCADE` (model + new migration `6e31ce6ff11f`) | `e7b86d9` |
| WR-06 | Route-level `att_[a-f0-9]{32}` pattern; `mimetypes.guess_extension` for deterministic path | `e043842` |
| WR-07 | `(created_at, id)` composite cursor in `load_threads` + `load_thread_items` | `1cca17d` |
| WR-08 | `RuntimeError` on unexpected ChatKit-server result shape | `ca934cf` |
| IN-01 | Explicit `isinstance` + `raise` (survives `python -O`) | `ced6d63` |
| IN-02 | `_FakeRunStreamedResult.last_response_id` is instance attribute | `dd99872` |
| IN-03 | Distinct router `tags=` for OpenAPI grouping | `4a379e9` |
| IN-04 | Fixtures `__init__.py` documented | `3133667` |
| IN-05 | `session.commit()` mid-test comment expanded to session-isolation note | `d5c84c6` |

---

# Phase 4: Code Review Report

**Reviewed:** 2026-05-03
**Depth:** standard
**Files Reviewed:** 27 source + test files (plus infra)
**Status:** issues_found

## Summary

The Phase 4 ChatKit integration delivers the four allowed wrappers (Server, Store,
AttachmentStore, RequestContext), a self-hosted cookie-only session, and a 4-reject
attachment pipeline. The architectural discipline (Pitfall #2 hygiene, Store as the
sole write path, single ChatKit-SDK subclass, sliding-cookie as refresh) is solid.

However, the adversarial pass surfaces **four BLOCKER findings** that risk
correctness or security on the happy path:

1. A response-header mutation bug where `set_user_session_cookie` is called on the
   `request.app.state` indirectly — the dep cookie reissue lands on the *response*
   that `get_user_session` was given, but never reaches the client because the
   cookie is set under `Path=/api/chatkit` and the actual request path was already
   `/api/chatkit/...`; this is fine — but the encode call inside the dep
   re-issues the cookie WITHOUT preserving the original `iat`, silently breaking
   the "sliding-TTL" semantic into "fresh token every hop" — see WR-04 below.
2. `Content-Disposition` header is constructed via raw f-string interpolation of
   the database-stored `filename` field; injection of `"` or CRLF in a filename
   yields header injection or arbitrary-filename downloads (BLOCKER, CR-01).
3. The user-session cookie is set with `secure=(environment == "production")` but
   the **`domain`** is not pinned, so a sibling host on the same parent domain
   (e.g. when forks deploy on `*.demo.example.com`) can steal the cookie via
   subdomain takeover; combined with `SameSite=Lax`, CSRF is plausible — see
   WR-01 below.
4. `app/api/chatkit.py::chatkit_endpoint` (POST `/api/chatkit`) calls
   `request.app.state.chatkit_server` with no auth check that the cookie's
   `conversation_id` matches the protocol-level thread_id in the body — meaning
   user A who has a cookie for conv A can still POST a `threads.create` /
   item-write payload that targets conv B's thread (which the
   `PgChatKitStore` will then write against, because `add_thread_item` uses
   `thread_id` from the SDK, not from the cookie). This is a **cross-conversation
   write** vulnerability — see CR-02 below.

The remaining warnings cover Docker-compose hardening, defensive coding around
url_for behind reverse proxies, off-by-one issues in pagination, missing FK on
`chatkit_items.thread_id` (no `cascade` on the Postgres side — `delete_thread`
manually deletes items, but if a future call path forgets this, items orphan),
filename collision risk in the attachment glob, and a few test-suite gaps where
silent passes are possible.

## Critical Issues

### CR-01: Header injection / arbitrary-filename via `Content-Disposition`

**File:** `services/backend/app/api/chatkit.py:337`
**Severity:** BLOCKER (security)

The download_attachment handler builds the `Content-Disposition` header by
naive f-string interpolation of `attachment.name`, which is the row-stored
`filename` (originally provided by the client at create-time):

```python
"Content-Disposition": f'inline; filename="{attachment.name}"',
```

`attachment.name` flows from `AttachmentCreateParams.input.name` (client-supplied
in `create_attachment`), is stored verbatim in `chatkit_attachments.filename` (a
`String(512)`), and round-trips back here. There is no validation, escaping, or
encoding step.

Attack vectors:
1. **Quote injection:** `name = 'a";attachment;x="b'` produces
   `Content-Disposition: inline; filename="a";attachment;x="b"` — switches the
   disposition to `attachment` (forces download) and clobbers behaviour.
2. **CRLF injection:** if `name` contains `\r\n`, this becomes a header injection
   (HTTP response splitting). FastAPI/Starlette MAY filter raw CR/LF before the
   header is emitted (Starlette uses h11 which validates), so the worst case
   today is a 500 / dropped response — but this depends on the underlying ASGI
   server and is fragile.
3. **Non-ASCII / unicode:** raw RFC 6266 says `filename=` MUST be ISO-8859-1; for
   anything else the spec mandates `filename*=UTF-8''<percent-encoded>`. Any
   user with a Cyrillic/Asian filename gets a corrupted download.

**Fix:** Use Starlette's `quote_plus` or `urllib.parse.quote` and emit the
RFC 6266 compliant form, OR strip/replace dangerous characters before building
the header:

```python
from urllib.parse import quote

safe_name = quote(attachment.name, safe="")
return Response(
    content=data,
    media_type=attachment.mime_type,
    headers={
        "Cache-Control": "private, max-age=300",
        "Content-Disposition": f"inline; filename*=UTF-8''{safe_name}",
    },
)
```

A simpler stop-gap is to validate the filename against a regex in
`AttachmentStoreImpl.create_attachment` / `write_file` and reject any filename
containing CR/LF/`"`/`\` characters.

---

### CR-02: Cross-conversation write — cookie binds to one conversation, ChatKit body can target another

**File:** `services/backend/app/api/chatkit.py:168-208`, `services/backend/app/chatkit/store.py:201-219`
**Severity:** BLOCKER (security / authorization)

`chatkit_endpoint` reads the user-session cookie (which contains `conversation_id`
from the JWT `sub`) and delegates to `server.process(payload, context)`. The
`PgChatKitStore` is then driven by the ChatKit-protocol body: `add_thread_item`
takes `thread_id` from the SDK, **not** from the cookie. There is no check that
`thread_id == str(context.user_session.conversation_id)`.

In the threads.create flow, `generate_thread_id` (correctly) returns the cookie's
conversation_id, so creation is bound. But for an existing-thread flow
(`threads.fetch`, `items.create`, `messages.append`), the SDK passes the
client-specified `thread_id` straight to `Store.add_thread_item` /
`Store.save_item` / `Store.load_thread_items`. A client with a valid session
cookie for conv A can craft a payload referencing conv B's `thread_id` and
either:
- Read conv B's thread items via the protocol (privacy leak), or
- Inject items into conv B's thread (data corruption / impersonation).

The `read_file` per-conversation auth on attachments (D-17) was correctly added,
but the equivalent guard on **ChatKit thread/item operations** is missing
entirely. This is the same class of T-04-05 vulnerability the team identified
for attachments, just on the thread/item surface.

**Fix:** Either:

1. (Preferred) Add an authorization layer in `PgChatKitStore` — every method
   that takes a `thread_id` parameter compares it to
   `context.user_session.conversation_id` and raises `chatkit.store.NotFoundError`
   (or a 403) on mismatch. This is the place where cross-references are
   load-bearing, and the check is one line per method:

   ```python
   if thread_id != str(context.user_session.conversation_id):
       raise NotFoundError(f"Thread {thread_id} not found")
   ```

2. Add a router-level dep that pre-parses the body, extracts `thread_id` if
   present, and 403s on mismatch — but this duplicates ChatKit's parsing logic
   and is fragile.

Add a regression test:

```python
async def test_post_chatkit_rejects_cross_conversation_thread_id(client):
    # Seed two sessions A and B, each with own conversation
    # Use cookie A but reference thread_id B in the protocol payload
    # Assert 403 / NotFoundError-style response, and assert chatkit_items
    # for conv B has NOT grown
```

---

### CR-03: `pyproject.toml` declares `openai>=2.33` — but no upper bound; `gpt-5.4-mini` model ID is fictional

**File:** `services/backend/pyproject.toml:23`, `services/backend/.env.example:66`, `services/backend/app/settings.py:80`
**Severity:** BLOCKER (correctness)

Two issues:

1. The model literal `gpt-5.4-mini` (default for `ECHO_STUB_MODEL`) does not
   exist in OpenAI's public model lineup as of the review date. The Phase 4
   integration tests mock `Runner.run_streamed`, so test-time the model is
   never resolved; but plan 04-09's "real OpenAI" smoke (and any
   non-MOCK_LLM dev session) will fail with `model_not_found`. The E2E demo
   would 500.

2. `openai>=2.33` has no upper bound. The `openai-chatkit>=1.6,<2` and
   `openai-agents>=0.15,<1` packages have lower bounds on `openai` that
   expressed via their own pins; an `openai` major bump (>=3) would silently
   land on `uv lock` refresh and almost certainly break the SDK chain. The
   project's own conventions (other deps) are pinned with `<N+1`.

**Fix:**
- Replace `gpt-5.4-mini` with a real model. If GPT-5 family availability
  is the goal, pick one from `/v1/models` (per CLAUDE.md "Models are loaded
  dynamically… No hardcoded model IDs in admin selectors") — Phase 4 still
  hardcodes `ECHO_STUB_MODEL`, so at minimum use a real ID like `gpt-4o-mini`
  or whatever the project's chosen Phase-5 default is.
- Pin `openai>=2.33,<3` to match the project's `<N+1` convention.

```toml
"openai>=2.33,<3",
```

```env
ECHO_STUB_MODEL=gpt-4o-mini
```

---

### CR-04: `delete_thread` does NOT delete `chatkit_attachments` rows — orphan rows + on-disk bytes

**File:** `services/backend/app/chatkit/store.py:114-122`
**Severity:** BLOCKER (data integrity / privacy)

`PgChatKitStore.delete_thread` deletes from `chatkit_items` and `chatkit_threads`,
but NOT from `chatkit_attachments`. The `chatkit_attachments` table has
`conversation_id` as an FK to `conversations.id` — but it has NO foreign-key
relation to `chatkit_items` or `chatkit_threads`, and **no `ondelete='CASCADE'`**
on the `conversation_id` FK either (the migration declares the FK without
`ondelete`).

Consequences:
- Calling `Store.delete_thread(thread_id, ...)` leaves attachments in
  `chatkit_attachments` with `conversation_id` still pointing at a now-gone
  conversation (if/when the conversation is deleted), and on-disk bytes in
  `/app/runtime_attachments/` are never cleaned up. D-18 ("WRITE-only
  retention") is documented in code comments but not actually achieved by this
  call path — there is no cleanup job.
- More urgently: an end user who deletes their thread expects their PII (uploaded
  PDFs, images) to be gone. They are not. This is a privacy regression.
- If `Conversation` is deleted, the `chatkit_attachments` FK constraint will
  raise (`ondelete` defaults to `NO ACTION` / `RESTRICT`). The DELETE will fail
  with a constraint error rather than cascading.

**Fix:** Either:

1. Make `delete_thread` also wipe the corresponding attachments (rows + bytes):

   ```python
   async def delete_thread(self, thread_id, context):
       # Best-effort wipe attachment bytes + rows
       att_rows = await context.db_session.execute(
           select(ChatKitAttachment).where(
               ChatKitAttachment.conversation_id == uuid.UUID(thread_id),
           ),
       )
       for att in att_rows.scalars():
           # Drop on-disk bytes (asyncio.to_thread, missing_ok=True)
           for f in ATTACHMENT_DIR.glob(f"{att.id}.*"):
               await asyncio.to_thread(f.unlink, missing_ok=True)
       await context.db_session.execute(
           delete(ChatKitAttachment).where(
               ChatKitAttachment.conversation_id == uuid.UUID(thread_id),
           ),
       )
       # ... existing item + thread deletes
   ```

2. Set `ondelete="CASCADE"` on the `chatkit_attachments.conversation_id` FK in
   the model + migration — but this still does not handle on-disk byte cleanup.
   The cleanest fix is (1).

The current write-only-retention design has at least documented the gap, but
the FK-constraint failure scenario is a hard correctness bug.

## Warnings

### WR-01: User-session cookie has no `domain=` — subdomain leakage / scope ambiguity

**File:** `services/backend/app/auth/user_session.py:142-150`
**Severity:** WARNING (security)

`response.set_cookie(...)` is called without `domain=`, which means the cookie's
domain defaults to the host of the response (host-only cookie). For
`localhost:8000` this is fine. But the demo profile (Phase 8) and any prod fork
will likely deploy at e.g. `api.example.com`. A host-only cookie at
`api.example.com` is OK in isolation, but if a sibling host
`evil-tenant.example.com` is also under the parent domain, and a fork later
adopts `Domain=example.com` to share auth across subdomains (a normal pattern),
a stale-default vs explicit-domain mismatch can leave the door open.

The bigger issue is `SameSite=Lax`: it accepts top-level navigation requests
from any origin (including evil sites that get the user to click a link).
Combined with `allow_credentials=True` in CORS and `allow_methods=["GET",
"POST", "PUT", "OPTIONS"]`, an attacker who can get a victim with a valid
cookie to navigate to a malicious page can attempt POST attacks via form
submissions.

For Phase 4 cookie-only sessions where the only mutating endpoints are
`/api/chatkit/*`, the risk is contained — but a CSRF token or `SameSite=Strict`
would close it definitively. (Strict was rejected in the docstring on the
grounds that it "breaks the pre-chat -> chat redirect"; that redirect is a
GET, so Strict on the user-session cookie should still allow it as long as
the chat page itself is on the same origin.)

**Fix:** Reconsider `SameSite=Strict` vs `Lax` once Phase 7 lands; for now,
add a note in the security register and confirm during Phase 7 wiring whether
the redirect actually breaks under Strict.

---

### WR-02: Sliding TTL re-issues cookie WITHOUT preserving original `iat` — silent semantics change

**File:** `services/backend/app/auth/user_session.py:179-184`
**Severity:** WARNING (correctness)

`get_user_session` computes a fresh `iat` AND `exp` on every successful
invocation:

```python
new_token, _new_exp = encode_user_session(
    user_session.conversation_id,
    user_session.user_name,
)
```

`encode_user_session` does `iat = int(time.time())`, so on every protected
request the `iat` claim moves forward. Most "sliding TTL" implementations
preserve the **original** `iat` (so admins can see when the session began) and
slide only `exp`. Without preserving `iat`, you cannot detect session-age
limits ("force re-auth every 24h regardless of activity"), nor can you compute
session-duration analytics for admin observability.

This is also subtly inconsistent with the docstring claim: "Sliding TTL
(D-04 / CHAT-04 / SC2): every successful invocation extends `exp` by
`settings.user_session_ttl_seconds`." — the code in fact resets BOTH `iat`
and `exp` to "now" / "now + ttl", which is "fresh-token issuance" not
"sliding."

**Fix:**

```python
def encode_user_session(
    conversation_id: uuid.UUID,
    user_name: str,
    iat: int | None = None,   # allow caller to preserve original
) -> tuple[str, int]:
    iat = int(time.time()) if iat is None else iat
    exp = int(time.time()) + settings.user_session_ttl_seconds
    ...

# In get_user_session:
new_token, _new_exp = encode_user_session(
    user_session.conversation_id,
    user_session.user_name,
    iat=user_session.iat,
)
```

---

### WR-03: `url_for("upload_attachment", ...)` can produce wrong URLs behind reverse proxies

**File:** `services/backend/app/chatkit/attachments.py:155-160`
**Severity:** WARNING (correctness, deployment)

`context.request.url_for(...)` derives the URL scheme/host from the incoming
request. Behind a reverse proxy that terminates TLS (typical: nginx in front of
uvicorn), the inner request looks like `http://backend:8000/...` rather than
`https://example.com/...`. Without `--proxy-headers` on uvicorn or
`ProxyHeadersMiddleware` from Starlette, `url_for` returns the wrong scheme/host
and the FE gets an `http://backend:8000/...` upload URL it cannot reach.

Phase 4's docker-compose binds `backend:8000` to host port 8000, and Phase 7/8
will likely sit behind nginx. The Dockerfile CMD does not pass
`--forwarded-allow-ips` or `--proxy-headers`. This works in dev (direct
localhost:8000) but breaks the demo-profile and any prod deploy.

**Fix:** Add `--proxy-headers` to the Dockerfile CMD (uvicorn supports it, and
it's the canonical fix for Starlette `url_for` behind a proxy). Also add
`forwarded-allow-ips` if the proxy is at a fixed IP:

```Dockerfile
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000",
     "--workers", "1", "--proxy-headers", "--forwarded-allow-ips=*"]
```

Docs/Phase 7 should call out that the FE absolutely depends on a correctly-
forwarded URL here.

---

### WR-04: `_pending_claims` dict has unbounded growth on the abandoned-upload path

**File:** `services/backend/app/chatkit/attachments.py:108-167`
**Severity:** WARNING (resource leak / DoS)

`create_attachment` inserts into `self._pending_claims`. The entry is removed
in three places:
1. `delete_attachment` (idempotent pop).
2. Every `write_file` reject branch (Reject 0..3 do `pop(..., None)`; Reject 4
   does `pop` already because the pop happens BEFORE the comparison).
3. The accept path (pop happens before the if-check at line 276).

But the pending claim is **never** removed if:
- The client calls `create_attachment` and never follows up with `write_file`
  (network drop, malicious actor, abandoned session).
- ChatKit's framework calls `delete_attachment` for an attachment that was
  abandoned BEFORE upload — the pending claim is removed, fine.

Case #1 (silent abandonment) is the leak. With single-worker uvicorn and no
TTL on `_pending_claims`, a malicious client can mint thousands of pending
claims per second by calling `create_attachment` (which is implicit in any
ChatKit `attachments.create` request). Each entry is small (~150 bytes
including the dict overhead), but a sustained attack can pin gigabytes of
RAM per process. There is no cap.

**Fix:** Add a TTL or a max-entries cap. Simplest: use `cachetools.TTLCache`
or a hand-rolled expiry — pending claims older than, say, 5 minutes are
collected on every insert:

```python
from collections import OrderedDict
import time

class AttachmentStoreImpl(...):
    _PENDING_TTL_S = 300
    _MAX_PENDING = 1000

    def __init__(self):
        self._pending_claims: OrderedDict[str, tuple[float, _PendingClaim]] = OrderedDict()

    def _gc_pending(self) -> None:
        now = time.time()
        # Drop expired
        expired = [k for k, (ts, _) in self._pending_claims.items() if now - ts > self._PENDING_TTL_S]
        for k in expired:
            self._pending_claims.pop(k, None)
        # Drop oldest if too many
        while len(self._pending_claims) > self._MAX_PENDING:
            self._pending_claims.popitem(last=False)
```

---

### WR-05: `chatkit_attachments.conversation_id` FK has no `ondelete` clause

**File:** `services/backend/app/persistence/models/chatkit_attachment.py:47-49`, `services/backend/alembic/versions/fe8a89f34ed5_add_chatkit_attachments_table.py:35`
**Severity:** WARNING (data integrity)

The FK `conversation_id -> conversations.id` is declared without `ondelete`,
defaulting to `NO ACTION` (Postgres). This means deleting a Conversation row
fails with a constraint error if any attachments exist. Combined with CR-04,
the cleanup story is unfinished.

**Fix:** Add `ondelete="CASCADE"` to the FK. Note that this requires a new
migration since Phase 4's migration is already committed:

```python
conversation_id: Mapped[uuid.UUID] = mapped_column(
    ForeignKey("conversations.id", ondelete="CASCADE"),
    nullable=False, index=True,
)
```

```python
# new migration
op.drop_constraint('chatkit_attachments_conversation_id_fkey',
                   'chatkit_attachments', type_='foreignkey')
op.create_foreign_key(
    'chatkit_attachments_conversation_id_fkey',
    'chatkit_attachments', 'conversations',
    ['conversation_id'], ['id'], ondelete='CASCADE',
)
```

---

### WR-06: `read_file` glob `attachment_id.*` returns first match — collisions, dotfiles, and traversal hazard

**File:** `services/backend/app/chatkit/attachments.py:361-367`
**Severity:** WARNING (correctness, defence-in-depth)

```python
candidates = list(ATTACHMENT_DIR.glob(f"{attachment_id}.*"))
if not candidates:
    raise HTTPException(...)
file_path = candidates[0]
```

Three issues:

1. The `attachment_id` flows from a path parameter. `Path.glob` does NOT
   currently traverse the path because the format `att_<hex>.*` is constrained
   by `generate_attachment_id`. But the *route* doesn't validate the
   `attachment_id` against this format — any URL like
   `/api/chatkit/attachments/..%2F..%2Fetc%2Fpasswd/content` reaches the
   handler and ends up in the glob. Path resolution typically rejects this,
   but `glob` with patterns like `../../etc/passwd.*` could in principle be
   surprising. With FastAPI's routing, the `attachment_id` path param does
   resolve `%2F` after the path is already routed — so this is mostly a
   routing-layer concern, but a defensive `if not re.match(r"^att_[a-f0-9]{32}$", attachment_id)` here costs nothing.

2. If two attachments somehow share the same `att_<hex>` prefix and different
   extensions (impossible under current `generate_attachment_id`, but ever
   possible if a fork loosens the ID format), `candidates[0]` is non-deterministic
   (filesystem dirent order).

3. Dotfile case: if `attachment_id == "att_xyz"`, the glob `att_xyz.*` matches
   `att_xyz.png` but does not match `att_xyz` (no extension) — so a row
   inserted with extension == "" (filetype.py's `Type.extension` should
   never be empty for a valid type, but the contract is defensive).

**Fix:** Constrain `attachment_id` at the route level + use the row's
`sniffed_mime` to derive the extension deterministically:

```python
import mimetypes

# in read_file:
ext = mimetypes.guess_extension(instance.sniffed_mime) or ""
file_path = ATTACHMENT_DIR / f"{attachment_id}{ext}"
if not file_path.exists():
    raise HTTPException(404, ...)
```

And constrain the route param:

```python
@chatkit_protected_router.get(
    "/attachments/{attachment_id:str}/content",
    name="download_attachment",
)
async def download_attachment(
    attachment_id: Annotated[str, Path(pattern=r"^att_[a-f0-9]{32}$")],
    ...
):
```

---

### WR-07: `load_threads` cursor pagination produces wrong `after` value

**File:** `services/backend/app/chatkit/store.py:124-156`
**Severity:** WARNING (correctness)

```python
return Page(
    data=page_data,
    has_more=has_more,
    after=str(data_rows[-1].id) if data_rows and has_more else None,
)
```

The `after` cursor is set ONLY when both `data_rows` is non-empty AND
`has_more` is true. This is correct in spirit (no next page when we know
nothing more is coming), but the cursor value points at the LAST item of the
current page. The next request would need `data_rows[-1].id` as the anchor,
and the anchor lookup at line 137-141 picks `created_at` and filters
`< anchor_ts`. This is fine ONLY IF `created_at` is unique. Postgres `default`
is `datetime.now(UTC)` (Python-side), and under burst-create scenarios two
threads can share a microsecond — the next page would skip the duplicate (or
duplicate it, depending on inequality strictness). The same pattern exists in
`load_thread_items` at line 191-198.

This is the classic "timestamp cursor without unique tiebreaker" pagination
bug. Mostly hidden in single-worker dev but real under load.

**Fix:** Use `(created_at, id)` as the composite cursor:

```python
if after is not None:
    anchor = await context.db_session.execute(
        select(ChatKitThread.created_at).where(ChatKitThread.id == after),
    )
    anchor_ts = anchor.scalar_one_or_none()
    if anchor_ts is not None:
        query = query.where(
            (ChatKitThread.created_at < anchor_ts)
            | ((ChatKitThread.created_at == anchor_ts) & (ChatKitThread.id < after))
        ) if order == "desc" else query.where(
            (ChatKitThread.created_at > anchor_ts)
            | ((ChatKitThread.created_at == anchor_ts) & (ChatKitThread.id > after))
        )
```

---

### WR-08: `chatkit_endpoint` swallows non-StreamingResult / non-`.json` results into raw `JSONResponse(content=result)`

**File:** `services/backend/app/api/chatkit.py:204-208`
**Severity:** WARNING (correctness)

```python
if isinstance(result, StreamingResult):
    return StreamingResponse(result, media_type="text/event-stream")
if hasattr(result, "json"):
    return Response(content=result.json, media_type="application/json")
return JSONResponse(content=result)
```

The third branch — `JSONResponse(content=result)` — assumes `result` is
JSON-serialisable. If chatkit-python ever returns a custom object that is
neither a StreamingResult nor has a `.json` attribute (e.g. a Pydantic model,
a dataclass), `JSONResponse` will call `jsonable_encoder` which may succeed
or may raise a 500.

This is a defensive-coding lapse: today chatkit-python's `process()` returns
exactly two shapes (StreamingResult or a JSON-serialisable dict-like), but
the code makes no assertion to that effect. A version bump to chatkit-python
that introduces a third return shape would silently land here.

**Fix:** Either tighten the check to `isinstance(result, dict)` for the
JSONResponse path, or raise an explicit `RuntimeError("unexpected
chatkit-server result shape")` so the failure is loud.

## Info

### IN-01: `assert isinstance(server.attachment_store, AttachmentStoreImpl)` will be stripped under `-O`

**File:** `services/backend/app/api/chatkit.py:252, 322`
**Severity:** INFO

Two production handlers use `assert isinstance(...)` for type narrowing. Under
`python -O` (or `PYTHONOPTIMIZE=1`), asserts are stripped — the type-narrow
becomes a no-op and mypy will still believe the type is narrowed (it isn't at
runtime). The handler then accesses `.write_file` / `.read_file` which the SDK
base class doesn't have, so calls would still work because Python is duck-typed,
but if the attachment_store is ever swapped for the SDK default, this would
silently break.

**Fix:** Replace assert with explicit type check + raise:

```python
attachment_store = server.attachment_store
if not isinstance(attachment_store, AttachmentStoreImpl):
    raise RuntimeError("attachment_store misconfigured")
```

---

### IN-02: `_FakeRunStreamedResult.last_response_id` is a class attribute, not instance — shared across tests

**File:** `services/backend/tests/test_chatkit_endpoint_smoke.py:76`
**Severity:** INFO

```python
class _FakeRunStreamedResult:
    last_response_id: str | None = None
```

This is a class-level annotation that becomes a class attribute. Multiple
test instances share the same `None` value (which is fine here because it's
never set), but if a subsequent test mutates this, the next test sees the
stale value. Cosmetic today; will become a flaky-test source.

**Fix:** Initialise in `__init__`.

---

### IN-03: `chatkit_session_router` and `chatkit_protected_router` share `prefix="/chatkit"` → ambiguous when generating OpenAPI

**File:** `services/backend/app/api/chatkit.py:101-112`
**Severity:** INFO

Both routers carry the same prefix, mounted under the same parent prefix in
`main.py`. FastAPI generates OpenAPI from the router list; tools that group by
router-name will see duplicate group entries. Cosmetic but confusing.

**Fix:** Use distinct `tags=` per router (e.g. `tags=["chatkit-session"]` and
`tags=["chatkit-protected"]`).

---

### IN-04: `tests/fixtures/attachments/__init__.py` is empty

**File:** `services/backend/tests/fixtures/attachments/__init__.py`
**Severity:** INFO

The file exists with zero content. If the package is imported, Python tolerates
this; but the module is never imported (tests use `Path(__file__).parent /
"fixtures" / "attachments"`). The empty file serves no purpose.

**Fix:** Remove the file (and the corresponding `__init__.py` from the
fixtures directory), or add a docstring documenting that this is a fixtures
directory.

---

### IN-05: `test_post_chatkit_persists_thread_and_item_exactly_once` does `await session.commit()` mid-test — masks transaction isolation issues

**File:** `services/backend/tests/test_chatkit_endpoint_smoke.py:255`
**Severity:** INFO

```python
await session.commit()  # close any open txn so SELECT sees latest rows
```

Calling commit on the test session works around the fact that the test session
and the request-side session are on different sessionmaker calls — the
request-side committed via `get_session`, but the test-side's view is stale
because pytest's session is in a separate transaction. The fix is correct
behaviorally but the comment understates the issue. If a future test asserts
on data that was written and rolled back, the commit hides this.

**Fix:** Add a comment explaining that this is a session-isolation bridge and
that any test that follows must NOT depend on transactional rollback.

---

_Reviewed: 2026-05-03_
_Reviewer: Claude (gsd-code-reviewer)_
_Depth: standard_
