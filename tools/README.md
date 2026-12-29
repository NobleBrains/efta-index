# Tools Repertoire

Reusable, deterministic CLI tools for this repository. Every tool uses **only the Python standard library** (safe under `python3 -I`) and has `unittest` coverage in `tests/`.

| Tool | Purpose | Example |
| --- | --- | --- |
| `check_conventions.py` | Validate paths, file types, sizes, JSON schemas, cross-references, PII patterns, commits, and PR bodies | `python3 -I tools/check_conventions.py --working-tree` |
| `fetch_source.py` | Download a public HTTPS source **outside** this Git repo, compute SHA-256 and byte size, and print a draft `sources/` JSON record | `python3 -I tools/fetch_source.py --id SRC-DOJ-0001 --url <https-url> --title "..." --publisher "..."` |
| `new_entry.py` | Print or write a blank JSON skeleton for `source`, `fact`, or `hypothesis` | `python3 -I tools/new_entry.py fact --id FACT-DOJ-0001-P01 --source-id SRC-DOJ-0001` |

## Adding a New Tool

1. Keep it pure Python standard library (must run cleanly with `python3 -I`).
2. Never commit downloaded source data or write raw files inside the repository.
3. Add `unittest` tests in `tests/test_<tool>.py`.
4. Add a row to the table above in the same PR.
