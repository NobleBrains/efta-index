# Tools Repertoire

Reusable, deterministic CLI tools for `efta-index`. Every tool uses **only the Python standard library** (safe under `python3 -I`) and has `unittest` coverage in `tests/`.

| Tool | Purpose | Example |
| --- | --- | --- |
| `check_conventions.py` | Validate paths, extensions, sizes, symlinks, UTF-8, JSON schemas, placeholders, `reproduction_command` safety, replaced-source rules (`archive_urls`, `replacement_reason`, `needs-recheck` facts), cross-refs, unique nicknames, per-commit PII, noreply commit emails, commits, and PR bodies | `python3 -I tools/check_conventions.py --working-tree` |
| `fetch_source.py` | Download (or hash locally via `--file`) a public HTTPS source **outside** Git, reject HTML age-gates on PDF URLs, verify `Content-Length` & `%PDF-`, compute SHA-256, and print a `sources/` JSON skeleton | `python3 -I tools/fetch_source.py --id SRC-EFTA00000001 --url <https-url> --file ~/Downloads/EFTA00000001.pdf --title "..." --publisher "U.S. Department of Justice" --document-ref EFTA00000001` |
| `verify_source.py` | Verify locally cached source files against `sources/*.json` (`sha256`, `size_bytes`, `%PDF-` header) | `python3 -I tools/verify_source.py --cache-dir ~/.cache/efta-index/sources` |
| `verify_quote.py` | Check whether `fact.evidence` appears in a locally extracted text file (exact, normalized, or guarded fuzzy match that still enforces matching digits and negation words) | `python3 -I tools/verify_quote.py --fact facts/FACT-EFTA00000001-P01.json --text ~/.cache/efta-index/text/SRC-EFTA00000001.txt` |
| `cbp_crossings.py` | Summarize airport codes in locally extracted CBP `PQH API/HIT DATA` printouts and list same-day site queries; prints no names, birth dates, or document numbers, and skips pages whose labels and values do not pair up | `python3 -I tools/cbp_crossings.py --text ~/.cache/efta-index/text/SRC-EFTA02848586.txt --code IST --site A511 --site A512` |
| `new_entry.py` | Print or write a blank JSON skeleton for `source`, `analysis`, `fact`, or `hypothesis` | `python3 -I tools/new_entry.py analysis --id ANA-OSM-0001 --source-id SRC-DOJ-0001` |
| `eapis_forms.py` | List flights from locally extracted eAPIS arrival and departure forms, or compare them with CBP records that use an airport code; prints no passenger or crew data | `python3 -I tools/eapis_forms.py --text ~/.cache/efta-index/text/HOUSE_OVERSIGHT_004/HOUSE_OVERSIGHT_004522.txt --airport TIST` |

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
