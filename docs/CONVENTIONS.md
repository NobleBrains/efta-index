# Conventions

## Directory Layout

Only the following top-level paths are allowed (enforced by `tools/check_conventions.py`):

- `README.md`, `AGENTS.md`, `POLICY.md`, `CONTRIBUTING.md`, `SECURITY.md`, `LICENSE`, `LICENSE-DATA`
- `.gitignore`, `.gitattributes`, `.github/`
- `docs/` — project documentation
- `schemas/` — JSON Schemas (`source`, `analysis`, `fact`, `hypothesis`)
- `sources/` — one JSON file per primary source (`<id>.json`; documents, videos, audio, images, datasets)
- `analyses/` — one JSON file per reproducible analysis log or negative result (`<id>.json`)
- `facts/` — one JSON file per factual entry (`<id>.json`)
- `hypotheses/` — one JSON file per testable hypothesis (`<id>.json`)
- `tools/` — reusable Python standard-library CLI tools
- `tests/` — `unittest` tests (synthetic fixtures live ONLY here)

No raw PDFs, images, videos, archives, databases, or scratch investigation notes may be committed. Maximum file size is 256 KiB.

## Identifiers & Filenames

Every record file is named `<id>.json` and its filename stem must exactly match its JSON `id` field:

| Folder | ID Pattern | Example |
| --- | --- | --- |
| `sources/` | `SRC-[A-Z0-9-]+` (prefer individual `SRC-EFTA...` files over full multi-GB DataSet ZIPs; optional unique `nickname`) | `SRC-EFTA00000001` |
| `analyses/` | `ANA-[A-Z0-9-]+` | `ANA-OSM-0001` |
| `facts/` | `FACT-[A-Z0-9-]+` | `FACT-EFTA00000001-P01` |
| `hypotheses/` | `HYP-[A-Z0-9-]+` | `HYP-LOC-0001` |

Prefer registering **individual files** (`SRC-EFTA...`) rather than multi-gigabyte DataSet ZIP archives: individual hashes remain stable when agencies re-redact a few files, reviewers without gigabytes of local storage can verify them, and `POLICY.md` section 3 replacement tracking stays surgical.

## Cross-References

- Every `fact.source_id` must exist as `sources/<source_id>.json` (already in `main` or added in the same PR), and optional `fact.analysis_id` must exist as `analyses/<analysis_id>.json`.
- Every `analysis.source_ids[]` must exist in `sources/`, optional `derived_fact_ids[]` in `facts/`, optional `related_hypothesis_ids[]` in `hypotheses/`, and optional `tool_paths[]` in `tools/`.
- Every ID in `hypothesis.supporting_fact_ids` / `contradicting_fact_ids` must exist in `facts/`, and optional `supporting_analysis_ids` / `contradicting_analysis_ids` must exist in `analyses/`.
- Every `NICK-...` pseudonym used in a record must be registered under `recurring_nicknames` in `schemas/allowed_names.json` (already in `main` or added in the same PR).

## Evidence & Uncertainty

- Keep `fact.evidence` brief (max 400 chars) and directly grounded in the cited source (`text-quote`, `transcript`, `visual-observation`, or `technical-metadata`).
- Record negative results and excluded candidates in `analyses/` (`outcome: "negative"` or `"inconclusive"`, `checked_candidates`) so future contributors do not repeat dead ends.
- Use `status: "unverified"` or `notes` to record illegible scans, OCR uncertainty, or redactions—never guess missing characters.

## Resolving Facts on a Replaced Source

`needs-recheck` is a holding state, not an end state. A fact keeps it for as long as the source it cites is `status: "replaced"`. Once the new version of the file has been checked against [POLICY.md](../POLICY.md) section 3, resolve the fact in one of these ways, in a single PR:

- **Same document, updated file:** Update the existing source record to the new version (`sha256`, `size_bytes`, `retrieved_at`), set it back to `status: "active"`, and remove `replacement_reason`.
- **Keep the old version on record:** Leave the old source `replaced`, register the new version as its own `SRC-...` record, and point the fact's `source_id` (and `location`, if it moved) to it.
- **No longer supported:** If the new version does not contain the excerpt, remove the fact and any references to it. If the excerpt was redacted to protect a victim or personal data, do not describe what was removed.

In the first two cases, set the fact to `unverified`, or to `disputed` if the new version conflicts with it. `excerpt-verified` again requires a second human reviewer who compared the excerpt with the new version. `disputed` does not replace `needs-recheck` while the cited source is still `replaced`, because it would hide that the recheck is outstanding.

## Automated Checks

`tools/check_conventions.py` runs both locally and in CI (`pull_request` and `push` to `main`) using `python3 -I` (isolated mode, stdlib only):

- The `conventions` job runs the checker from `main` and never checks out PR code; in git diff mode it reads changed blobs via `git show <ref>:<path>`.
- A PR that edits `.github/workflows/` runs its own version of the workflow, so a green check proves nothing there: review such changes by hand.
- Rejects forbidden binary/media extensions, disallowed extensions, oversized files, symlinks, NUL bytes, renamed PDFs, and disallowed top-level paths.
- Rejects dates in `retrieved_at` and `date_referenced` that do not exist in the calendar.
- Validates `sources/`, `analyses/`, `facts/`, `hypotheses/`, and `schemas/allowed_names.json` against their JSON Schemas, rejects unfilled placeholders (`<FILL...>`, `TBD`), enforces unique source `nickname`s, and blocks `archive_urls` on replaced sources with `victim-or-pii-redaction` or `unknown` reason.
- Requires `replacement_reason` on every `status: "replaced"` source, and `status: "needs-recheck"` on every fact that cites one (including existing facts a PR does not touch).
- Restricts `analyses/*.json` `reproduction_command` to `python3 -I tools/<existing_script>.py ...` with zero shell metacharacters.
- Scans **every individual commit** in `merge_base..head` (added/modified blobs, commit messages, author/committer noreply email) plus the PR body for PII patterns (including JSON-decoded strings). Logs **only file path, line number, and rule name**—never the matched value.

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
