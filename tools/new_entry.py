#!/usr/bin/env python3
"""Generate a blank JSON skeleton for sources/, analyses/, facts/, or hypotheses/ (stdlib only)."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path

# Same patterns as the "id" property in schemas/<kind>.schema.json.
ID_PATTERNS = {
    "source": "SRC-[A-Z0-9-]+",
    "analysis": "ANA-[A-Z0-9-]+",
    "fact": "FACT-[A-Z0-9-]+",
    "hypothesis": "HYP-[A-Z0-9-]+",
}


def make_skeleton(kind: str, entry_id: str, source_id: str | None = None) -> dict[str, object]:
    if kind == "source":
        return {
            "id": entry_id,
            "title": "<FILL_TITLE>",
            "publisher": "<FILL_PUBLISHER>",
            "document_ref": "<FILL_REF>",
            "document_type": "other",
            "media_kind": "document",
            "url": "https://<FILL_URL>",
            "archive_urls": [],
            "retrieved_at": dt.date.today().isoformat(),
            "sha256": "<FILL_64_HEX_SHA256>",
            "size_bytes": 1,
            "redaction_status": "unknown",
            "status": "unverified",
        }
    if kind == "analysis":
        return {
            "id": entry_id,
            "title": "<SHORT_ANALYSIS_TITLE>",
            "source_ids": [source_id or "SRC-EFTA<FILL>"],
            "method": "cross-reference",
            "scope": "<PAGE_RANGE_OR_TIMESTAMP_RANGE_OR_AREA>",
            "tool_paths": [],
            "reproduction_command": "python3 -I tools/verify_source.py --source sources/<FILL>.json",
            "findings_summary": "<CONCISE_SUMMARY_INCLUDING_NEGATIVE_RESULTS>",
            "outcome": "inconclusive",
            "limitations": "<KNOWN_LIMITATIONS_AND_UNCERTAINTY>",
            "checked_candidates": [],
        }
    if kind == "fact":
        return {
            "id": entry_id,
            "source_id": source_id or "SRC-EFTA<FILL>",
            "document_type": "other",
            "attribution": "<AUTHOR_OR_AGENCY_RECORDING_THIS_STATEMENT>",
            "evidence_type": "text-quote",
            "location": "<PAGE_OR_TIMESTAMP_OR_STREAM>",
            "statement": "<DIRECT_NEUTRAL_DOCUMENT_OBSERVATION_NO_ACCUSATIONS>",
            "evidence": "<SHORT_VERBATIM_QUOTE_TRANSCRIPT_OR_TOOL_OUTPUT>",
            "confidence": "low",
            "status": "unverified",
            "tags": ["needs-review"],
        }
    if kind == "hypothesis":
        return {
            "id": entry_id,
            "title": "<SHORT_NON_ACCUSATORY_TITLE>",
            "category": "document-link",
            "hypothesis": "<TESTABLE_NON_ACCUSATORY_HYPOTHESIS>",
            "rationale": "<DETAILED_REASONING_LINKING_SUPPORTING_FACTS>",
            "supporting_fact_ids": ["FACT-<FILL>"],
            "contradicting_fact_ids": [],
            "supporting_analysis_ids": [],
            "contradicting_analysis_ids": [],
            "counter_evidence": "<KNOWN_GAPS_OR_COUNTER_INDICATIONS>",
            "falsification_criteria": "<WHAT_WOULD_DISPROVE_OR_CONFIRM_THIS>",
            "status": "open",
        }
    raise ValueError(f"Unknown entry kind: {kind}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Create a blank entry skeleton for sources/, analyses/, facts/, or hypotheses/."
    )
    parser.add_argument("kind", choices=["source", "analysis", "fact", "hypothesis"])
    parser.add_argument("--id", dest="entry_id", required=True)
    parser.add_argument("--source-id", help="Referenced SRC-... ID (for facts/analyses)")
    parser.add_argument("--write", action="store_true", help="Write directly to <kind_dir>/<id>.json")
    args = parser.parse_args(argv)

    for flag, value, pattern in (
        ("--id", args.entry_id, ID_PATTERNS[args.kind]),
        ("--source-id", args.source_id, ID_PATTERNS["source"]),
    ):
        if value is not None and not re.fullmatch(pattern, value):
            print(f"ERROR: invalid {flag} {value!r} (expected {pattern})", file=sys.stderr)
            return 1

    data = make_skeleton(args.kind, args.entry_id, args.source_id)
    rendered = json.dumps(data, indent=2) + "\n"
    if args.write:
        repo = Path(__file__).resolve().parent.parent
        folder = {
            "source": "sources",
            "analysis": "analyses",
            "fact": "facts",
            "hypothesis": "hypotheses",
        }[args.kind]
        out_path = repo / folder / f"{args.entry_id}.json"
        if out_path.exists():
            print(f"ERROR: refusing to overwrite existing file {out_path}", file=sys.stderr)
            return 1
        out_path.write_text(rendered, encoding="utf-8")
        print(f"Wrote skeleton to {out_path}")
    else:
        sys.stdout.write(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
