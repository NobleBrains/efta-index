# Tools Repertoire

Reusable, deterministic CLI tools for `efta-index`. Every tool uses **only the Python standard library** (safe under `python3 -I`) and has `unittest` coverage in `tests/`.

| Tool | Purpose | Example |
| --- | --- | --- |
| `check_conventions.py` | Validate paths, file types, sizes, symlinks, UTF-8, JSON schemas, cross-references, PII patterns, commits, and PR bodies | `python3 -I tools/check_conventions.py --working-tree` |
| `fetch_source.py` | Download a public HTTPS source **outside** this Git repo, verify `Content-Length` and `%PDF-` header, compute SHA-256, and print a draft `sources/` JSON record | `python3 -I tools/fetch_source.py --id SRC-DOJ-0001 --url <https-url> --title "..." --publisher "..."` |
| `verify_source.py` | Verify locally cached source files against `sources/*.json` (`sha256`, `size_bytes`, `%PDF-` header) | `python3 -I tools/verify_source.py --cache-dir ~/.cache/efta-index/sources` |
| `verify_quote.py` | Check whether `fact.evidence` appears in a locally extracted text file (exact or normalized whitespace/OCR-tolerant match) | `python3 -I tools/verify_quote.py --fact facts/FACT-DOJ-0001-P01.json --text ~/.cache/efta-index/text/SRC-DOJ-0001.txt` |
| `new_entry.py` | Print or write a blank JSON skeleton for `source`, `analysis`, `fact`, or `hypothesis` | `python3 -I tools/new_entry.py analysis --id ANA-OSM-0001 --source-id SRC-DOJ-0001` |

## Planned / Future Repertoire (Build as Needed)

Grow this directory strictly when repetitive work actually shows up:

- **Verification & auditing:** `check_urls.py` (rate-limited link-rot / removal audit), `pr_overlap.py` (detect PRs touching the same source/fact/hypothesis).
- **Document processing (local cache only):** `ocr_extract.py` (page-delimited text extraction wrapper), `search_cache.py` (search local extracted text with page refs), `dedup_check.py` (duplicate / near-duplicate detection across releases).
- **Open-data geolocation & cross-referencing:** `osm_lookup.py` (OpenStreetMap Nominatim/Overpass queries with rate limiting and descriptive `User-Agent`, **no** Google Maps scraping), `exif_summary.py` (safe metadata summary for public assets).
- **Outputs & overview:** `build_index.py` / `progress.py`, `build_timeline.py`, `build_graph.py`.

## Adding a New Tool

1. Keep it pure Python standard library (must run cleanly with `python3 -I`).
2. Never commit downloaded source data or write raw files inside the repository.
3. Respect rate limits and terms of service for any external open-data API (e.g. OpenStreetMap).
4. Add `unittest` tests in `tests/test_<tool>.py`.
5. Add a row to the table above in the same PR.
