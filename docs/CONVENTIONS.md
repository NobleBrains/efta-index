# Conventions

## Directory Layout

Only the following top-level paths are allowed (enforced by `tools/check_conventions.py`):

- `README.md`, `AGENTS.md`, `POLICY.md`, `CONTRIBUTING.md`, `SECURITY.md`, `LICENSE`, `LICENSE-DATA`
- `.gitignore`, `.gitattributes`, `.github/`
- `docs/` — project documentation
- `schemas/` — JSON Schemas (`source`, `fact`, `hypothesis`)
- `sources/` — one JSON file per primary source (`<id>.json`)
- `facts/` — one JSON file per factual entry (`<id>.json`)
- `hypotheses/` — one JSON file per testable hypothesis (`<id>.json`)
- `tools/` — reusable Python standard-library CLI tools
- `tests/` — `unittest` tests (synthetic fixtures live ONLY here)

No raw PDFs, images, videos, archives, databases, or scratch investigation notes may be committed. Maximum file size is 256 KiB.

## Identifiers & Filenames

Every record file is named `<id>.json` and its filename stem must exactly match its JSON `id` field:

| Folder | ID Pattern | Example |
| --- | --- | --- |
| `sources/` | `SRC-[A-Z0-9-]+` | `SRC-DOJ-DS09-0001` |
| `facts/` | `FACT-[A-Z0-9-]+` | `FACT-DOJ-DS09-0001-P01` |
| `hypotheses/` | `HYP-[A-Z0-9-]+` | `HYP-LOC-0001` |

## Cross-References

- Every `fact.source_id` must exist as `sources/<source_id>.json` (already in `main` or added in the same PR).
- Every ID in `hypothesis.supporting_fact_ids` and `hypothesis.contradicting_fact_ids` must exist as `facts/<fact_id>.json`.

## Quotes & Uncertainty

- Keep `fact.quote` brief (max ~400 chars in normal practice; hard schema limit enforced) and verbatim from the cited source.
- Use `status: "unverified"` or `notes` to record illegible scans, OCR uncertainty, or redactions—never guess missing characters.

## Automated Checks

`tools/check_conventions.py` runs both locally and in CI (`pull_request_target`) using `python3 -I` (isolated mode, stdlib only):

- Never checks out or executes untrusted PR code; in git diff mode it reads changed blobs via `git show <ref>:<path>`.
- Rejects forbidden binary/media extensions, oversized files, and disallowed top-level paths.
- Validates every changed JSON file in `sources/`, `facts/`, and `hypotheses/` against `schemas/*.schema.json`.
- Verifies filename/ID match and cross-reference integrity.
- Scans added/changed text files for PII patterns (email addresses, US SSNs, phone numbers). Logs **only file path, line number, and rule name**—never the matched value.

## Commit Messages

Use Conventional Commits:

- `feat:` — new capability
- `fix:` — bug fix or factual correction
- `data:` — new source, fact, or hypothesis entries
- `tool:` — new or updated CLI tool in `tools/`
- `docs:` — documentation changes
- `test:` — tests only
- `chore:` — maintenance / CI
- `revert:` — reverting a prior commit

## Open-Data & External Tools Policy

- Prefer open, legally permitted data sources and APIs (e.g., OpenStreetMap Nominatim/Overpass with descriptive `User-Agent` and polite rate limits, Wikimedia Commons, official court/agency indexes).
- Do not scrape restricted proprietary platforms (such as Google Maps) or circumvent anti-bot/CAPTCHA gates.
- Do not commit cached API responses or raw images/PDFs; store only structured, reproducible queries/references and verifiable results.

## Adding New Tools

1. Pure Python standard library only (compatible with `python3 -I`).
2. Add comprehensive `unittest` tests in `tests/`.
3. Document usage and purpose in [`tools/README.md`](../tools/README.md).
