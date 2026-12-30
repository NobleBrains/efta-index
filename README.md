# efta-index

A streamlined, source-grounded, pull-request-based knowledge base and CLI tool repertoire for analyzing publicly released Epstein documents (Epstein Files Transparency Act / related court and agency disclosures).

## Principles

- **Facts only, separated from hypotheses:** Direct, source-cited observations live in `facts/`. Plausible, testable leads live in `hypotheses/` with supporting evidence, counter-evidence, and explicit falsification criteria.
- **No accusations:** Mentioning a name or entity in a document is never evidence of wrongdoing.
- **No raw documents or victim data:** Only metadata, hashes, references, short factual quotes, and deterministic tools belong in Git. Raw PDFs, images, videos, and personal contact information are strictly prohibited.
- **Every PR is checked by CI, not yet by a second person:** CI checks conventions, schemas, cross-references, and PII patterns. It cannot tell whether a quote is really in the source, whether a name may be used, or whether a text accuses someone. That needs human review, but the project currently has one maintainer, who can merge without an approval. Records stay `unverified` until a second person has checked them.
- **Tiered open PR limits:**
  - `0` merged PRs to `main` → max **1** open PR
  - `1–19` merged PRs to `main` → max **20** open PRs
  - `20+` merged PRs to `main` → **unlimited**
- **Growing tool repertoire:** Reusable, unit-tested Python standard-library CLI tools live in `tools/`.

## Quick start

```bash
# Run the test suite
python3 -I -m unittest discover -s tests -v

# Check your local working tree before committing or pushing
python3 -I tools/check_conventions.py --working-tree

# Fetch a public source OUTSIDE this repository and print a metadata skeleton
python3 -I tools/fetch_source.py --id SRC-EXAMPLE-0001 --url <https-url> --title "Document title" --publisher "Publisher" --document-ref "Document reference"

# Generate an empty entry skeleton for sources/, facts/, or hypotheses/
python3 -I tools/new_entry.py fact --id FACT-EXAMPLE-0001 --source-id SRC-EXAMPLE-0001
```

## Layout

| Path | Purpose |
| --- | --- |
| `AGENTS.md` | Concise rules and workflow for AI agents |
| `POLICY.md` | Safety, privacy, defamation, and redaction policy |
| `SECURITY.md` | Private reporting path for accidental PII/redaction leaks |
| `CONTRIBUTING.md` | Human contributor workflow, PR limits, and review tiers |
| `docs/CONVENTIONS.md` | Schemas, IDs, commits, and tool-authoring conventions |
| `docs/RULESET.md` | GitHub Branch Ruleset settings to enforce approvals & change requests |
| `schemas/` | JSON Schemas for `sources/`, `analyses/`, `facts/`, and `hypotheses/` |
| `sources/` | Primary source registry (documents, videos, audio, images, datasets — URL, archive URLs, SHA-256) |
| `analyses/` | Reproducible analysis logs, derived measurements, and negative results / dead ends |
| `facts/` | Directly cited factual entries referencing `sources/` (text quotes, transcripts, visual/technical observations) |
| `hypotheses/` | Testable hypotheses/leads with counter-evidence & falsification criteria |
| `tools/` | Standard-library CLI tools (see [`tools/README.md`](tools/README.md)) |
| `tests/` | `unittest` test suite for all tools and validation rules |

## Open-Data Research Principle

When cross-referencing locations, architecture, timelines, or public records (inspired by open-source geolocation research), prefer **open, legally reusable sources and APIs** such as OpenStreetMap (Nominatim / Overpass with proper `User-Agent` and rate limits), Wikimedia Commons, and official government portals. Do **not** scrape restricted services (e.g., Google Maps) or use facial recognition / unredaction techniques.

## License

Dual-licensed:

- **Code, tools, tests, and workflows** (`tools/`, `tests/`, `.github/`): [Apache License 2.0](LICENSE)
- **Curated metadata, analyses, facts, hypotheses, schemas, and documentation** (`sources/`, `analyses/`, `facts/`, `hypotheses/`, `schemas/`, `docs/`): [CC BY 4.0](LICENSE-DATA)

Original government/court documents referenced in `sources/` remain governed by their own status (typically US public domain) and are **not** stored in this repository. Content is provided **without warranty**; see [POLICY.md](POLICY.md).
