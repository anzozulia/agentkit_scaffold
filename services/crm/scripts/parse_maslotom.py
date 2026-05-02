#!/usr/bin/env python3
"""Adapted maslotom.com parser writing CRM-shape JSON + downloading product images.

Adapted from `api_products_maslotom.py` at the repo root per Phase 2 D-05.
The repo-root original is RETAINED AS READ-ONLY REFERENCE per D-12 — this file
is the runnable copy that drops the Django fixture wrapper, writes plain
CRM-shape rows whose keys map 1:1 to `app/models/product.py` columns, and
downloads each product's primary image into `seed/images/{slug}.{ext}`.

Seven Deltas vs. the repo-root reference (RESEARCH §"Adapted Parser" lines
1131-1320):

- Δ1: Drop Django wrapper (`{model, pk, fields}`) — write plain CRM dicts.
- Δ2: `derive_slug(url)` returns the LAST path segment (the natural key).
- Δ3: `parse_price_cents("80 грн") == 8000` — regex extract digits, ×100.
       (CONTEXT.md crib was wrong — `price` is a string-with-suffix on the
       live API; verified live 2026-05-02.)
- Δ4: `derive_in_stock("2-3 Days") is True` — phrase-match for out-of-stock
       tokens; default to True. (CONTEXT.md crib was wrong — `stock_status`
       is a descriptive string, not a literal `"in_stock"`; verified live
       2026-05-02.)
- Δ5: `download_image()` writes to `seed/images/{slug}.{ext}` with extension
       allowlist (.png/.jpg/.jpeg/.webp/.gif). Even URLs with chained
       extensions like `.jpg.png` write `.png` (Path(...).suffix is the
       FINAL extension). On HTTP/network failure: log + return None
       (D-16 — partial fixtures are acceptable).
- Δ6: Output JSON to `seed/products.json` with `ensure_ascii=False`
       (Additive Pitfall F: Cyrillic must round-trip readably).
- Δ7: Discard prior `products.json` + `seed/images/*` BEFORE running the
       4-step pipeline (D-04: refresh-catalog is wipe-and-reseed).

D-16 rate-limiting preserved verbatim from the original: `sleep(1)` between
categories, `sleep(0.5)` between products. On HTTP 429/5xx, the original's
try/except blocks log a warning and skip the failing item — kept intact.

JSON keys map exactly to `Product` columns so Plan 09's seeder can
`Product(**row, org_id=SINGLE_TENANT_ORG_ID)` directly:
    slug, name, kbju, volume, composition,
    price_cents, discount_cents, in_stock, image_filename
"""

import json
import re
import sys
from datetime import datetime
from pathlib import Path
from time import sleep
from urllib.parse import urlparse

import requests

# Configure encoding for Windows (preserved from original)
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

# ---------------------------------------------------------------------------
# Configuration (preserved verbatim from api_products_maslotom.py)
# ---------------------------------------------------------------------------
CATEGORY_URL = [
    {
        "батомчики-плиточки": "batomchiki-plitochki",
        "паста-том": "pasty-tom",
        "томбуча-кава": "tombucha-kava",
        "карамель і решта": "caramel-and-co",
    }
]

STATIC_CATEGORY_URL = (
    "https://maslotom.com/api/index.php"
    "?route=api/category/getCategoryInfo&seo_path={}&lang=uk&limit=2000"
)
STATIC_PRODUCT_URL = (
    "https://maslotom.com/api/index.php"
    "?route=api/product&product_seo={}&lang=uk&limit=2000"
)

# ---------------------------------------------------------------------------
# Constants (D-05, Δ3, Δ6)
# ---------------------------------------------------------------------------

# Δ3 / WR-01: parse the WHOLE numeric portion (after stripping intra-number whitespace)
# so thousand-separator spaces parse correctly and European thousand+decimal shapes
# (e.g. "1.234,56 грн") are rejected as ambiguous instead of silently underparsing.
PRICE_RE = re.compile(r"(\d+(?:[.,]\d+)?)\s*(?:грн)?")

# Output paths (relative to services/crm/ — runs from /app inside the container,
# or from the host's services/crm/ when invoked outside docker).
OUTPUT_JSON = Path("seed/products.json")
IMAGES_DIR = Path("seed/images")

# Δ5: extension allowlist for image downloads.
ALLOWED_IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".webp", ".gif")


# ---------------------------------------------------------------------------
# Pure helpers (Δ2, Δ3, Δ4, Δ5) — covered by Plan 10's tests/test_parser.py.
# ---------------------------------------------------------------------------


# Δ2: slug derivation
def derive_slug(full_url: str) -> str:
    """Last path segment of the product URL — the natural key.

    >>> derive_slug("https://maslotom.com/product/plitochka-z-matcheju-ta-katayifi")
    'plitochka-z-matcheju-ta-katayifi'
    >>> derive_slug("https://maslotom.com/product/plitochka-z-matcheju-ta-katayifi/")
    'plitochka-z-matcheju-ta-katayifi'
    """
    return full_url.rstrip("/").split("/")[-1]


# Δ3: price parsing — CONTEXT.md crib was WRONG. Live API returns "80 грн" string.
def parse_price_cents(price_str: object) -> int | None:
    """Parse maslotom.com price string ("80 грн" or "1234,56 грн") into cents.

    Returns None when the input is empty / False / no digits found.
    `special` can be `False` (boolean) when no discount is set — handle that.

    >>> parse_price_cents("80 грн")
    8000
    >>> parse_price_cents("1234,56 грн")
    123456
    >>> parse_price_cents(False) is None
    True
    >>> parse_price_cents("") is None
    True
    >>> parse_price_cents(None) is None
    True
    """
    if not price_str or price_str is False or not isinstance(price_str, str):
        return None
    # WR-01: strip thin spaces / NBSP / regular spaces inside the number BEFORE matching
    # so "1 234,56 грн" parses as 123456 (not 100). re.fullmatch then rejects
    # ambiguous shapes like "1.234,56 грн" (the trailing ",56" can't be consumed
    # by the optional `[.,]\d+` group once the leading "1.234" is matched).
    cleaned = re.sub(r"[\s  ]", "", price_str)
    m = PRICE_RE.fullmatch(cleaned)
    if not m:
        return None
    val_str = m.group(1).replace(",", ".")
    return int(round(float(val_str) * 100))


# Δ4: in_stock derivation — CONTEXT.md crib was WRONG. Live API returns descriptive strings.
def derive_in_stock(stock_status: str | None) -> bool:
    """Map maslotom.com stock_status string to a CRM boolean.

    Empirically observed values: "In Stock", "2-3 Days", "Out of Stock", "Pre-order".
    Treat anything except explicit out-of-stock signals as in-stock for demo purposes.

    >>> derive_in_stock("In Stock")
    True
    >>> derive_in_stock("2-3 Days")
    True
    >>> derive_in_stock("Out of Stock")
    False
    >>> derive_in_stock("")
    True
    """
    if not stock_status:
        return True  # default optimistic; demo wants populated catalog
    s = stock_status.lower()
    if any(token in s for token in ("out of stock", "немає", "sold out", "discontinued")):
        return False
    return True


# Δ5: image download with extension allowlist
def download_image(
    image_url: str | None, slug: str, session: requests.Session
) -> str | None:
    """Download `image_url` to `seed/images/{slug}.{ext}`.

    Returns the filename (e.g. "foo.png") for storage on Product.image_filename,
    or None if the download fails (logged, skipped — D-16).

    Even URLs with oddly-chained extensions (e.g. ".jpg.png") use the FINAL
    extension as-is via `Path(parsed.path).suffix`.
    """
    if not image_url:
        return None
    parsed = urlparse(image_url)
    # Take the FINAL extension as-is, even if oddly chained (e.g. ".jpg.png" → ".png")
    ext = Path(parsed.path).suffix.lower() or ".png"
    # WR-03: use the module-level constant so the allowlist has a single source of truth.
    if ext not in ALLOWED_IMAGE_EXTS:
        return None
    filename = f"{slug}{ext}"
    # WR-04: defensive path-traversal guard. derive_slug strips leading/trailing
    # slashes but does NOT reject embedded `..`, control chars, or NUL bytes.
    # A malicious upstream payload like `href="../../../../etc/cron.daily/evil"`
    # could otherwise write outside IMAGES_DIR. Refuse anything whose resolved
    # path escapes IMAGES_DIR. Today's upstream is trusted; this seam has to be
    # safe under FORK_CHECKLIST swaps to arbitrary catalog APIs.
    images_root = IMAGES_DIR.resolve()
    out_path = (IMAGES_DIR / filename).resolve()
    if not out_path.is_relative_to(images_root):
        print(f"[parse_maslotom] WARN refusing path-escape for slug={slug!r}")
        return None
    try:
        with session.get(image_url, stream=True, timeout=30) as r:
            r.raise_for_status()
            with out_path.open("wb") as f:
                for chunk in r.iter_content(chunk_size=8192):
                    f.write(chunk)
        return filename
    except (requests.HTTPError, requests.RequestException) as e:
        # D-16: log + skip; don't fail the whole refresh on a single bad image
        print(f"[parse_maslotom] WARN image download failed for {slug}: {e}")
        return None


# ---------------------------------------------------------------------------
# MaslotomAPIParser — class skeleton + 4 step methods PRESERVED from original.
# Only `create_django_fixture` (renamed `write_crm_fixture`) and `run` differ.
# ---------------------------------------------------------------------------


class MaslotomAPIParser:
    """Adapted parser. Δ1+Δ6+Δ7 in `write_crm_fixture` and `run`; the
    4-step pipeline (`step1_get_categories`/`step2_extract_urls`/
    `step3_get_product_details`/`step4_extract_final_fields`) is verbatim
    from the repo-root reference.
    """

    def __init__(self) -> None:
        self.session = requests.Session()
        self.session.headers.update(
            {
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/91.0.4472.124 Safari/537.36"
                ),
                "Accept": "application/json, text/plain, */*",
                "Accept-Language": "uk-UA,uk;q=0.9,en;q=0.8",
                "Referer": "https://maslotom.com/",
            }
        )

        self.categories_data: list[dict] = []
        self.product_hrefs: list[str] = []
        self.product_details: list[dict] = []
        self.final_products: list[dict] = []

    def safe_print(self, message: str) -> None:
        """Safe print function that handles encoding issues."""
        try:
            print(message)
        except UnicodeEncodeError:
            safe_message = message.encode("ascii", "replace").decode("ascii")
            print(safe_message)

    # ---- Step 1: categories (PRESERVED — D-16 sleep(1) intact) -------------
    def step1_get_categories(self) -> None:
        """Step 1: Get category data from API."""
        self.safe_print("=" * 60)
        self.safe_print("STEP 1: GETTING CATEGORIES FROM API")
        self.safe_print("=" * 60)

        for category_dict in CATEGORY_URL:
            for category_name, category_seo in category_dict.items():
                self.safe_print(f"Processing: {category_name}")

                try:
                    url = STATIC_CATEGORY_URL.format(category_seo)
                    response = self.session.get(url, timeout=30)
                    response.raise_for_status()
                    data = response.json()

                    category_info = {
                        "category_name": category_name,
                        "category_seo": category_seo,
                        "api_url": url,
                        "timestamp": datetime.now().isoformat(),
                        "data": data,
                    }

                    self.categories_data.append(category_info)
                    self.safe_print("  ✓ Success")

                except (requests.HTTPError, requests.RequestException) as e:
                    # D-16: log + skip on 429/5xx/network failure; don't crash refresh.
                    self.safe_print(f"  ✗ Error: {e}")

                sleep(1)  # D-16: rate limit between categories

        self.safe_print(
            f"\nStep 1 completed: {len(self.categories_data)} categories processed"
        )

    def extract_hrefs_from_data(self, data: object) -> list[str]:
        """Extract all href values from category data (PRESERVED)."""
        hrefs: list[str] = []

        try:
            if isinstance(data, dict):
                if "categories" in data:
                    for subcategory in data["categories"]:
                        if "products" in subcategory:
                            for product in subcategory["products"]:
                                if "href" in product and product["href"]:
                                    hrefs.append(product["href"])
                        subcategory_hrefs = self.extract_hrefs_from_data(subcategory)
                        hrefs.extend(subcategory_hrefs)

                if "products" in data:
                    for product in data["products"]:
                        if "href" in product and product["href"]:
                            hrefs.append(product["href"])

                if "items" in data:
                    for item in data["items"]:
                        if "href" in item and item["href"]:
                            hrefs.append(item["href"])

            if isinstance(data, list):
                for item in data:
                    if isinstance(item, dict):
                        if "href" in item and item["href"]:
                            hrefs.append(item["href"])
                        nested_hrefs = self.extract_hrefs_from_data(item)
                        hrefs.extend(nested_hrefs)

        except (KeyError, TypeError, AttributeError) as e:
            self.safe_print(f"    Error extracting hrefs: {e}")

        return hrefs

    # ---- Step 2: extract product URLs (PRESERVED) --------------------------
    def step2_extract_urls(self) -> None:
        """Step 2: Extract product URLs from category data."""
        self.safe_print("\n" + "=" * 60)
        self.safe_print("STEP 2: EXTRACTING PRODUCT URLs")
        self.safe_print("=" * 60)

        for category_data in self.categories_data:
            category_name = category_data["category_name"]
            self.safe_print(f"Extracting from: {category_name}")

            if "data" in category_data:
                hrefs = self.extract_hrefs_from_data(category_data["data"])
                self.product_hrefs.extend(hrefs)
                self.safe_print(f"  Found {len(hrefs)} products")

        # Dedupe — same product can appear under multiple subcategories.
        self.product_hrefs = list(set(self.product_hrefs))
        self.safe_print(
            f"\nStep 2 completed: {len(self.product_hrefs)} unique product URLs extracted"
        )

    def extract_product_data(self, data: dict | None) -> dict | None:
        """Extract only needed product fields (PRESERVED)."""
        if not data:
            return None

        needed_fields = [
            "breadcrumbs", "gender", "is_early", "is_egg", "product_category",
            "product_category_id", "href", "product_id", "meta_keyword",
            "stock_status", "notify", "color", "heading_title", "name",
            "product_review_name", "description", "image", "thumb", "images",
            "bg_image", "bg_mob_image", "price", "quantity", "special",
            "discount", "special_val", "price_val", "show_box", "has_box",
            "options", "merch", "weight", "minimum", "review_status",
            "priceValidUntil", "review_guest", "customer_name", "review_total",
            "special", "attributes",
        ]

        extracted_data: dict = {}
        for field in needed_fields:
            if field in data:
                extracted_data[field] = data[field]

        return extracted_data

    # ---- Step 3: per-product details (PRESERVED — D-16 sleep(0.5) intact) --
    def step3_get_product_details(self) -> None:
        """Step 3: Get detailed product information."""
        self.safe_print("\n" + "=" * 60)
        self.safe_print("STEP 3: GETTING PRODUCT DETAILS")
        self.safe_print("=" * 60)

        success_count = 0
        error_count = 0

        for i, href in enumerate(self.product_hrefs, 1):
            self.safe_print(f"[{i}/{len(self.product_hrefs)}] Processing: {href}")

            try:
                api_url = STATIC_PRODUCT_URL.format(href)
                response = self.session.get(api_url, timeout=30)
                response.raise_for_status()
                data = response.json()

                extracted_data = self.extract_product_data(data)

                if extracted_data:
                    product_info = {
                        "href": href,
                        "url": f"https://maslotom.com/product/{href}",
                        "api_url": api_url,
                        "timestamp": datetime.now().isoformat(),
                        "data": extracted_data,
                    }

                    self.product_details.append(product_info)
                    success_count += 1
                    self.safe_print("  ✓ Success")
                else:
                    error_count += 1
                    self.safe_print("  ✗ No data extracted")

                sleep(0.5)  # D-16: rate limit between products

            except (requests.HTTPError, requests.RequestException) as e:
                # D-16: log + skip on 429/5xx; don't fail the whole run.
                error_count += 1
                self.safe_print(f"  ✗ Error: {e}")

        self.safe_print(
            f"\nStep 3 completed: {success_count} successful, {error_count} failed"
        )

    # ---- Text cleanup helpers (PRESERVED) ----------------------------------
    def clean_text(self, text: str | None) -> str:
        """Clean text from HTML, nbsp, and unwanted phrases."""
        if not text:
            return ""

        text = re.sub(r"<[^>]*>", "", text)
        text = text.replace("&nbsp;", " ").replace("nbsp", " ")
        text = re.sub(r"\s{2,}", " ", text)
        text = re.sub(r"[.,]{2,}", ".", text)
        text = text.strip(" ,.")

        return text.strip()

    def extract_kbju_from_description(self, description: str | None) -> str:
        """Extract KBJU from description."""
        if not description:
            return ""
        return self.clean_text(description)

    def extract_volume_from_options(
        self, options: list | None, weight: str, kbju: str
    ) -> str:
        """Extract volume from options."""
        if not options:
            return weight

        volume = weight

        for option in options:
            if "product_option_value" in option and option["product_option_value"]:
                for value in option["product_option_value"]:
                    if "name" in value:
                        option_name = value["name"]
                        number_match = re.search(r"(\d+)", option_name)
                        if number_match:
                            number = number_match.group(1)

                            if "pc" in option_name.lower():
                                volume = f"{number} шт"
                            elif option.get("name") == "Об'єм":
                                if option_name.isdigit():
                                    if kbju and "мл" in kbju.lower():
                                        volume = f"{number}мл"
                                    else:
                                        volume = f"{number}г"
                                else:
                                    volume = option_name
                            else:
                                if kbju and "мл" in kbju.lower():
                                    volume = f"{number}мл"
                                else:
                                    volume = f"{number}г"

        return volume

    # ---- Step 4: extract final fields (PRESERVED, with `image` + `stock_status` exposed) ----
    def step4_extract_final_fields(self) -> None:
        """Step 4: Extract final fields for the CRM-shape writer.

        We expose `image` and `stock_status` here (the original used them only
        within `extract_product_data`), since `write_crm_fixture` needs them
        for image download (Δ5) and in_stock derivation (Δ4).
        """
        self.safe_print("\n" + "=" * 60)
        self.safe_print("STEP 4: EXTRACTING FINAL FIELDS")
        self.safe_print("=" * 60)

        for product in self.product_details:
            if not product["data"]:
                continue

            product_data = product["data"]
            kbju = self.extract_kbju_from_description(product_data.get("description", ""))
            weight = product_data.get("weight", "") or ""
            options = product_data.get("options", [])
            attributes = product_data.get("attributes", [])

            raw_composition = attributes[0].get("text", "") if attributes else kbju
            cleaned_composition = self.clean_text(raw_composition)

            # Δ5 + Δ4: surface `image` + `stock_status` for the CRM writer.
            extracted_product = {
                "url": f"https://maslotom.com/product/{product_data.get('href', '')}",
                "name": product_data.get("name", ""),
                "kbju": kbju if attributes else "",
                "volume": self.extract_volume_from_options(options, weight, kbju),
                "composition": cleaned_composition,
                "price": product_data.get("price"),
                "discount": product_data.get("special") if product_data.get("special") else "",
                "image": product_data.get("image"),
                "stock_status": product_data.get("stock_status", ""),
            }

            self.final_products.append(extracted_product)

        self.safe_print(
            f"Step 4 completed: {len(self.final_products)} products processed"
        )

    # ---- Δ1 + Δ6: write CRM-shape fixture ----------------------------------
    def write_crm_fixture(self) -> Path:
        """Δ6 + Δ1: write plain CRM-shape rows (no Django {model, pk, fields} wrapper).

        JSON keys map directly to `app/models/product.py` Product columns so
        Plan 09's seeder can do `Product(**row, org_id=SINGLE_TENANT_ORG_ID)`.

        Cyrillic names round-trip via `ensure_ascii=False` (Additive Pitfall F).
        """
        self.safe_print("\n" + "=" * 60)
        self.safe_print("CREATING CRM-SHAPE FIXTURE")
        self.safe_print("=" * 60)

        rows: list[dict] = []
        for product in self.final_products:
            if not product.get("url"):
                continue
            slug = derive_slug(product["url"])
            image_filename = download_image(product.get("image"), slug, self.session)
            crm_row = {
                "slug": slug,
                "name": product["name"],
                "kbju": product.get("kbju"),
                "volume": product.get("volume"),
                "composition": product.get("composition"),
                "price_cents": parse_price_cents(product.get("price")),
                "discount_cents": (
                    parse_price_cents(product["discount"]) if product.get("discount") else None
                ),
                "in_stock": derive_in_stock(product.get("stock_status", "")),
                "image_filename": image_filename,
            }
            # Don't write rows with no price (parsed to None) — incomplete catalog entry
            if crm_row["price_cents"] is None:
                self.safe_print(
                    f"[parse_maslotom] WARN skipping {slug}: "
                    f"no parseable price ({product.get('price')!r})"
                )
                continue
            rows.append(crm_row)

        OUTPUT_JSON.parent.mkdir(parents=True, exist_ok=True)
        IMAGES_DIR.mkdir(parents=True, exist_ok=True)
        # Pitfall F: ensure_ascii=False so Cyrillic round-trips correctly
        with OUTPUT_JSON.open("w", encoding="utf-8") as f:
            json.dump(rows, f, ensure_ascii=False, indent=2)
        self.safe_print(f"Wrote {len(rows)} products to {OUTPUT_JSON}")
        return OUTPUT_JSON

    # ---- Δ7 + run() orchestration ------------------------------------------
    def run(self) -> None:
        """Top-level orchestration. Discards prior fixtures (Δ7), runs the
        4-step pipeline, writes CRM-shape JSON + downloads images.
        """
        self.safe_print("=" * 60)
        self.safe_print("MASLOTOM.COM API PARSER - CRM FIXTURE WRITER")
        self.safe_print("=" * 60)
        self.safe_print(
            f"Start time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
        )

        # Δ7: discard prior fixture + images BEFORE writing fresh data (D-04)
        if OUTPUT_JSON.exists():
            OUTPUT_JSON.unlink()
        if IMAGES_DIR.exists():
            for f in IMAGES_DIR.iterdir():
                if f.is_file() and f.name != ".gitkeep":
                    f.unlink()
        IMAGES_DIR.mkdir(parents=True, exist_ok=True)

        # Original 4-step pipeline (preserves D-16 rate limits + 429/5xx skip)
        self.step1_get_categories()
        self.step2_extract_urls()
        self.step3_get_product_details()
        self.step4_extract_final_fields()

        # Adapted writer (Δ1, Δ6 + image download per product)
        output_file = self.write_crm_fixture()

        # Final summary
        self.safe_print("\n" + "=" * 60)
        self.safe_print("PARSING COMPLETED")
        self.safe_print("=" * 60)
        self.safe_print(f"Categories processed: {len(self.categories_data)}")
        self.safe_print(f"Product URLs extracted: {len(self.product_hrefs)}")
        self.safe_print(f"Product details obtained: {len(self.product_details)}")
        self.safe_print(f"Final products processed: {len(self.final_products)}")
        self.safe_print(f"CRM fixture file: {output_file}")
        self.safe_print("=" * 60)


if __name__ == "__main__":
    parser = MaslotomAPIParser()
    parser.run()
