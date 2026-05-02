---
phase: 02-dummy-crm-service-seed
plan: 08
subsystem: data-pipeline
tags: [maslotom, parser, requests, json, fixture, cyrillic, image-download]

# Dependency graph
requires:
  - phase: 02-dummy-crm-service-seed
    provides: 02-02 (pyproject deps including requests), 02-03 (services/crm/seed/ + .gitkeep placeholders), 02-04 (Product model column names — slug, name, kbju, volume, composition, price_cents, discount_cents, in_stock, image_filename)
provides:
  - services/crm/scripts/parse_maslotom.py (adapted parser writing CRM-shape JSON)
  - services/crm/scripts/__init__.py + README.md (operator docs + Pitfall B/C/F + recovery)
  - services/crm/seed/products.json (132 product rows; offline-first fixture)
  - services/crm/seed/images/ (132 PNG images keyed by slug; offline-first fixture)
  - services/crm/tests/fixtures/sample_product_response.json (29 KB live API capture for Plan 10's offline parser tests)
affects: [Plan 09 seeder (`Product(**row, org_id=...)` uses these JSON keys), Plan 06 StaticFiles mount serving `/api/images/{slug}.{ext}`, Plan 10 test_parser.py loading sample_product_response.json offline]

# Tech tracking
tech-stack:
  added: [requests 2.33.1 (sync HTTP for one-shot parser)]
  patterns:
    - "Adapter pattern: repo-root parser is read-only reference (D-12); runnable copy lives at services/crm/scripts/parse_maslotom.py with 7 explicit Deltas."
    - "Offline-first fixture: parser-output JSON + downloaded images are committed to git; make demo works with no external network."
    - "Cyrillic UTF-8 round-trip via ensure_ascii=False (Additive Pitfall F)."
    - "Image extension allowlist (.png/.jpg/.jpeg/.webp/.gif) with FINAL-extension extraction via Path.suffix (handles chained .jpg.png URLs)."
    - "Live API capture into tests/fixtures/ for offline-safe unit tests in subsequent plans."

key-files:
  created:
    - services/crm/scripts/__init__.py
    - services/crm/scripts/parse_maslotom.py (599 lines: 4 helpers + class with 4 step methods + write_crm_fixture + run with Δ7 wipe)
    - services/crm/scripts/README.md (106 lines: usage, runtime, offline-first contract, Pitfall B/C/F, recovery, field mapping crib)
    - services/crm/tests/fixtures/__init__.py
    - services/crm/tests/fixtures/sample_product_response.json (29 KB, captured live 2026-05-02)
    - services/crm/seed/products.json (105 KB, 132 product rows)
    - services/crm/seed/images/*.png (132 files, ~34 MB total)
  modified: []

key-decisions:
  - "Adopted RESEARCH's 7 Deltas verbatim from the original repo-root parser; the four step methods (step1-step4) are preserved unchanged including D-16 sleep(1)/sleep(0.5) rate-limits."
  - "Parser writes the 'image' and 'stock_status' fields out of step4_extract_final_fields (the original used them only inside extract_product_data); needed so write_crm_fixture can call download_image() and derive_in_stock()."
  - "Δ7 'discard prior data' preserves .gitkeep so Plan 03's placeholder commits survive a refresh-catalog wipe."
  - "Skip-row-if-price-unparseable rule: the parser drops products whose price regex returns None (logged; no silent zero-price entries in the catalog)."
  - "Image allowlist uses Path(parsed.path).suffix.lower() — the FINAL extension as-is. URLs with chained .jpg.png write as .png (verified against plitochka-z-matcheju-ta-katayifi)."

patterns-established:
  - "Adapter copy + read-only original (D-05/D-12): the runnable parser at services/crm/scripts/parse_maslotom.py implements the 7 Deltas; api_products_maslotom.py at the repo root is unchanged. Future commercial forks delete both per FORK_CHECKLIST §1."
  - "Offline-first fixture commit (D-04): both parser-output JSON AND downloaded images live in git. make demo works with no external network."
  - "Live-API verification overrides documentation cribs: CONTEXT.md crib was wrong about price/stock_status shapes; RESEARCH and the captured sample fixture establish ground truth."
  - "JSON-key-to-model-column 1:1 contract: Plan 09 seeder consumes products.json directly via Product(**row, org_id=SINGLE_TENANT_ORG_ID) — no transformation layer."

requirements-completed:
  - CRM-02
  - CRM-07

# Metrics
duration: 11min
completed: 2026-05-02
---

# Phase 02 Plan 08: Adapted Maslotom Parser + Offline-First Catalog Fixture Summary

**Adapted parser at services/crm/scripts/parse_maslotom.py implementing 7 Deltas vs the read-only repo-root reference, plus a freshly-run offline-first fixture: 132 CRM-shape product rows (105 KB JSON) and 132 PNG images (34 MB) — committed to git so make demo works fully offline.**

## Performance

- **Duration:** ~11 min (parser-run dominated: ~5 min for 132 products at sleep(0.5) per request)
- **Started:** 2026-05-02T20:05:54Z
- **Completed:** 2026-05-02T20:15:06Z
- **Tasks:** 3 (Task 1 parser, Task 2 README + sample fixture, Task 3 checkpoint = live parser run + commit fixture)
- **Files committed:** 138 (3 in T1+T2 + 133 from parser run + 1 README + 1 fixture init + 1 sample fixture; minus 1 because some appear in both counts)

## Accomplishments

- **Parser adapted from repo-root reference per D-05** — implements all 7 Deltas (drop Django wrapper, derive slug, parse price string, derive in_stock boolean, download images with extension allowlist, write CRM-shape JSON, discard prior data) while preserving the original's 4-step pipeline and D-16 rate-limit (sleep(1)/sleep(0.5)).
- **Live API run produced 132 products + 132 PNG images** — substantially exceeding the planner's ≥30 target (RESEARCH estimated ~50; the live catalog is larger). 0 HTTP errors, 0 image download failures, 0 zero-byte files.
- **Sample API response captured for offline testing** — 29 KB fixture at services/crm/tests/fixtures/sample_product_response.json confirms the corrected CONTEXT.md crib (price as string with " грн" suffix, stock_status as descriptive string, image URL with chained `.jpg.png` extension, special as Python `False`, name as Cyrillic "Плиточка з матчею та катаїфі").
- **Operator docs at services/crm/scripts/README.md** — covers usage, expected runtime, offline-first commit policy, Pitfall B (FROZEN enums), Pitfall C (no offline-mode alembic), Additive Pitfall F (UTF-8 round-trip), recovery from accidental DROP DATABASE, and the JSON-key ↔ Product-column field mapping crib.
- **D-12 preserved verbatim:** `git status` shows no changes to repo-root `api_products_maslotom.py` (the file is untracked at the repo root and was not modified).

## Task Commits

Each task was committed atomically:

1. **Task 1: parse_maslotom.py + scripts/__init__.py** — `af975e7` (feat)
2. **Task 2: scripts/README.md + tests/fixtures/sample_product_response.json + tests/fixtures/__init__.py** — `575c2c9` (docs)
3. **Task 3 (CHECKPOINT — auto-executed): seed/products.json + seed/images/\*.png** — `86d7beb` (feat)

## Files Created/Modified

- `services/crm/scripts/__init__.py` — empty marker for the scripts package.
- `services/crm/scripts/parse_maslotom.py` — 599-line adapted parser. Module-level helpers: `derive_slug`, `parse_price_cents`, `derive_in_stock`, `download_image`. Class `MaslotomAPIParser` with preserved `step1_get_categories` / `step2_extract_urls` / `step3_get_product_details` / `step4_extract_final_fields` (D-16 sleeps intact); new `write_crm_fixture` and `run` orchestration with Δ7 prior-data wipe.
- `services/crm/scripts/README.md` — 106 lines of operator docs (usage, runtime, offline-first contract, Pitfalls B/C/F, recovery procedure, field-mapping crib).
- `services/crm/tests/fixtures/__init__.py` — empty marker.
- `services/crm/tests/fixtures/sample_product_response.json` — 29 KB live API capture (one product, full payload including `price`, `stock_status`, `image`, `special`, Cyrillic `name`, etc.).
- `services/crm/seed/products.json` — 105 KB, 132 CRM-shape product rows (slug/name/kbju/volume/composition/price_cents/discount_cents/in_stock/image_filename).
- `services/crm/seed/images/*.png` — 132 PNG files, 34 MB total. Filenames are deterministic `{slug}.{ext}` so `/api/images/{slug}.{ext}` (Plan 06 StaticFiles mount) resolves directly.

## Decisions Made

- Parser exposes `image` and `stock_status` from `step4_extract_final_fields` (the original kept them inside `extract_product_data` only); `write_crm_fixture` needs both for Δ4 + Δ5.
- Δ7 wipe preserves `.gitkeep` files (added by Plan 03 to anchor the empty seed/images/ directory in git): only files whose basename != ".gitkeep" are unlinked.
- Skip-row-if-price-unparseable rule: when `parse_price_cents` returns None (no digits in the price string), the product is logged and skipped — `Product.price_cents` is NOT NULL in the model, so silent zero-price rows would be wrong.
- Local execution via worktree's `services/crm/.venv/` (`uv sync --extra dev` populated it). The CRM container at `agentkit_scaffold_tech_demo-crm-1` is bind-mounted to the main repo's services/crm/, NOT the worktree's, so running the parser via `docker compose exec` would have written to the wrong tree. Running on the host with the worktree's venv produced files at the right location.

## Deviations from Plan

**None — plan executed exactly as written. The 7 Deltas + D-16 rate-limit + D-12 read-only-original were all implemented per RESEARCH §"Adapted Parser".**

The actual fixture count (132 products) is 2.6× larger than RESEARCH's ~50 estimate, and the total image size (34 MB) is ~13× the ~2.5 MB estimate. This is empirical: the live maslotom.com catalog has grown since the original research. It is well below the production Dockerfile's 250 MB image ceiling (Phase 1 D-04) and acceptable for an offline-first demo fixture. Recording it here for Phase 2 verification awareness.

## Issues Encountered

- **Container bind-mount mismatch (handled, not a deviation):** The plan's verification commands assumed `docker compose exec -T crm uv run python scripts/parse_maslotom.py` — but the running CRM container is bind-mounted to the main repo (`/Users/anzozulia/Desktop/agentkit_scaffold_tech_demo/services/crm`), not the worktree. Running the parser via docker would have written products.json + images to the main repo, where they'd be invisible to this worktree's git. Resolution: ran the parser directly from the worktree using the worktree's `services/crm/.venv/bin/python` (created via `uv sync --extra dev`). Output landed in the worktree's services/crm/seed/, where this worktree's git could commit it. The plan's docker-based verification workflow remains the canonical path for the post-merge main repo.

## Threat Model Compliance

| Threat ID | Component | Disposition | Status |
|-----------|-----------|-------------|--------|
| T-2-08-01 | Image extension allowlist | mitigate | Verified — `download_image` rejects extensions outside (.png/.jpg/.jpeg/.webp/.gif) tuple at line 178; allowlist tuple grep finds 2 occurrences (constant + inline check). |
| T-2-08-02 | Parser logs (no PII/secrets) | accept | Verified — `grep -E '(secret\|key\|password\|token)'` returns 0 matches. Logs go to stdout only; no log file written. |
| T-2-08-03 | maslotom rate-limit / unbounded retry | mitigate | Verified — sleep(1) + sleep(0.5) appear 6 times in parse_maslotom.py; HTTP errors caught in step1/step3 try/except blocks (D-16). |
| T-2-08-04 | Image content (downloads arbitrary bytes) | accept | Live run: 132 PNGs downloaded, all content-type-consistent (extension matches StaticFiles MIME inference). No image processing happens (no Pillow/imagemagick). |
| T-2-08-05 | Cyrillic UTF-8 round-trip (Pitfall F) | mitigate | Verified — `ensure_ascii=False` on json.dump (line 551); spot-check confirms readable Cyrillic in products.json (e.g. "Плиточка з матчею та катаїфі"). |
| T-2-08-06 | Repo-root api_products_maslotom.py modified | mitigate | Verified — `git status` shows zero changes to api_products_maslotom.py; the file is untracked at the repo root and the worktree never touched it. |
| T-2-08-07 | Fixture file injection | accept | Demo data only; gitleaks pre-commit will scan; FORK_CHECKLIST §1 covers commercial-fork swap. |

## User Setup Required

None — the parser hits the public maslotom.com API which requires no credentials. Future runs of `make refresh-catalog` need outbound HTTPS to maslotom.com.

## Next Plan Readiness

- **Plan 09 (Faker seeder)** can now consume `services/crm/seed/products.json` directly via `Product(**row, org_id=SINGLE_TENANT_ORG_ID)`. JSON keys are guaranteed to match Product column names (slug, name, kbju, volume, composition, price_cents, discount_cents, in_stock, image_filename). Plan 09 ALSO copies `services/crm/seed/images/` → `/app/runtime_images/` for the StaticFiles mount.
- **Plan 10 (parser tests)** can load `services/crm/tests/fixtures/sample_product_response.json` for offline unit tests against `derive_slug` / `parse_price_cents` / `derive_in_stock` / `download_image`. The sample confirms the corrected CONTEXT.md crib shapes.
- **Plan 06 (StaticFiles mount)** will serve images at `/api/images/{slug}.{ext}` — filename pattern is deterministic so URL routing works without a database lookup.
- **Plan 03 (Dockerfile + COPY seed)** already includes `COPY seed ./seed` in the builder stage and `COPY --from=builder /app/seed /app/seed` in runtime — these now have real content.

## Self-Check: PASSED

- [x] services/crm/scripts/parse_maslotom.py exists (FOUND, 599 lines, ruff-clean)
- [x] services/crm/scripts/__init__.py exists
- [x] services/crm/scripts/README.md exists (FOUND, 106 lines, all required sections)
- [x] services/crm/tests/fixtures/sample_product_response.json exists (FOUND, 29 KB, valid JSON)
- [x] services/crm/tests/fixtures/__init__.py exists
- [x] services/crm/seed/products.json exists (FOUND, 105 KB, 132 rows)
- [x] services/crm/seed/images/ has ≥30 PNG files (FOUND 132)
- [x] api_products_maslotom.py untouched (D-12) — `git status` shows no entry for it
- [x] Commit af975e7 (Task 1) exists in git log
- [x] Commit 575c2c9 (Task 2) exists in git log
- [x] Commit 86d7beb (Task 3) exists in git log

---
*Phase: 02-dummy-crm-service-seed*
*Completed: 2026-05-02*
