"""Unit tests for services/crm/scripts/parse_maslotom.py.

Strategy: capture a sample maslotom.com response in tests/fixtures/sample_product_response.json
and run the parser's transform functions against it offline. The Live HTTP path is NOT tested
here (tested manually via `make refresh-catalog`).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

# The scripts dir is mounted at /app/scripts inside the container; tests run from /app.
sys.path.insert(0, "/app/scripts")
from parse_maslotom import (  # noqa: E402
    derive_in_stock,
    derive_slug,
    parse_price_cents,
)


def test_derive_slug():
    assert derive_slug("https://maslotom.com/product/foo-bar") == "foo-bar"
    assert derive_slug("https://maslotom.com/product/foo-bar/") == "foo-bar"
    assert (
        derive_slug("https://maslotom.com/product/plitochka-z-matcheju-ta-katayifi")
        == "plitochka-z-matcheju-ta-katayifi"
    )


@pytest.mark.parametrize("input_str,expected", [
    ("80 грн", 8000),
    ("1234 грн", 123400),
    ("1234,56 грн", 123456),
    ("1234.56 грн", 123456),
    ("", None),
    (None, None),
    (False, None),
    ("грн", None),
])
def test_parse_price_cents(input_str, expected):
    assert parse_price_cents(input_str) == expected


@pytest.mark.parametrize("status,expected", [
    ("In Stock", True),
    ("2-3 Days", True),
    ("Pre-order", True),
    ("Out of Stock", False),
    ("Sold Out", False),
    ("", True),       # default optimistic
    (None, True),
])
def test_derive_in_stock(status, expected):
    assert derive_in_stock(status) is expected


def test_full_transform_against_sample():
    """Load a captured live response and verify the parser transforms produce the right shape."""
    sample_path = Path(__file__).parent / "fixtures" / "sample_product_response.json"
    sample = json.loads(sample_path.read_text(encoding="utf-8"))

    # Pipe through the transforms (the actual write_crm_fixture combines these):
    slug = derive_slug(f"https://maslotom.com/product/{sample.get('href', 'unknown')}")
    price_cents = parse_price_cents(sample.get("price"))
    in_stock = derive_in_stock(sample.get("stock_status"))

    # Sanity assertions — the captured fixture should produce a valid CRM-shape row
    assert slug, f"slug empty: {sample.get('href')}"
    if sample.get("price"):
        assert price_cents is not None, f"price didn't parse: {sample.get('price')!r}"
        assert price_cents > 0
    assert isinstance(in_stock, bool)
