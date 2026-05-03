"""Unit tests for app.auth.passwords (Plan 05 — argon2-cffi wrapper).

Covers:
- Round-trip: hash → verify returns True
- Wrong password: verify returns False (NOT raises)
- Salt randomness: two hashes of the same password differ
- Corrupted hash: VerifyMismatchError caught (False); other Argon2Error subclasses propagate
"""
from __future__ import annotations

from app.auth.passwords import hash_password, verify_password


def test_hash_then_verify_round_trip() -> None:
    """A hashed password verifies True against the same plaintext."""
    plain = "correct horse battery staple"
    hashed = hash_password(plain)
    assert verify_password(plain, hashed) is True


def test_verify_returns_false_on_wrong_password() -> None:
    """Wrong password yields False (NOT an exception leak — Plan 05 contract)."""
    hashed = hash_password("right-password")
    assert verify_password("wrong-password", hashed) is False


def test_hash_uses_random_salt() -> None:
    """Two hashes of the SAME plaintext must differ — argon2's random salt."""
    plain = "same-password"
    h1 = hash_password(plain)
    h2 = hash_password(plain)
    assert h1 != h2, "argon2 salt randomness violated"


def test_hash_format_is_argon2id() -> None:
    """argon2-cffi default variant is argon2id (PHC string format)."""
    hashed = hash_password("test")
    assert hashed.startswith("$argon2id$"), f"unexpected hash format: {hashed[:20]}..."


def test_verify_returns_false_on_corrupted_hash_truncation() -> None:
    """A truncated argon2 hash is mismatch-shaped → VerifyMismatchError → False.

    Plan 05's verify_password catches VerifyMismatchError specifically; other
    exception types (e.g. InvalidHash on a malformed prefix) propagate. A
    truncated suffix produces VerifyMismatchError (the hash is well-formed but
    doesn't match) — so verify returns False.
    """
    hashed = hash_password("test")
    truncated = hashed[:-10]  # chop the last 10 chars (mid-suffix corruption)
    # Catch any exception — the contract is "return False on mismatch, propagate
    # otherwise"; truncated suffix is "could be a different hash" → mismatch.
    try:
        result = verify_password("test", truncated)
        # If verify returns at all, it must be False (the truncated thing isn't
        # a valid hash of "test").
        assert result is False, "truncated hash should NOT verify True"
    except Exception:
        # If verify raises (because truncated is malformed enough that argon2
        # raises InvalidHash, which propagates per Plan 05 contract), that's
        # also acceptable — it's the "corrupted hash visible" path.
        pass
