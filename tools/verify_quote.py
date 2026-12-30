#!/usr/bin/env python3
"""Verify that a fact quote appears in a locally extracted source text file (stdlib only)."""

from __future__ import annotations

import argparse
import difflib
import json
import re
import sys
from pathlib import Path

QUOTE_TRANSLATION = str.maketrans(
    {
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2013": "-",
        "\u2014": "-",
        "\u00a0": " ",
    }
)


def normalize_text(text: str) -> str:
    cleaned = text.translate(QUOTE_TRANSLATION)
    cleaned = re.sub(r"-\s*\r?\n\s*", "", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned)
    return cleaned.strip().lower()


def best_window_ratio(needle: str, haystack: str) -> float:
    if not needle or not haystack:
        return 0.0
    if len(haystack) <= len(needle):
        return difflib.SequenceMatcher(None, needle, haystack).ratio()

    window = len(needle)
    step = max(1, window // 4)
    best = 0.0
    for start in range(0, len(haystack) - window + 1, step):
        score = difflib.SequenceMatcher(None, needle, haystack[start : start + window]).ratio()
        if score > best:
            best = score
    tail_score = difflib.SequenceMatcher(None, needle, haystack[-window:]).ratio()
    return max(best, tail_score)


def verify_quote_in_text(
    quote: str,
    source_text: str,
    *,
    exact: bool = False,
    fuzzy_threshold: float | None = None,
) -> tuple[bool, str]:
    if exact:
        norm_q = re.sub(r"\s+", " ", quote).strip()
        norm_s = re.sub(r"\s+", " ", source_text).strip()
        if norm_q in norm_s:
            return True, "exact match"
        return False, "exact match not found"

    norm_q = normalize_text(quote)
    norm_s = normalize_text(source_text)
    if norm_q and norm_q in norm_s:
        return True, "normalized match"

    if fuzzy_threshold is not None:
        ratio = best_window_ratio(norm_q, norm_s)
        if ratio >= fuzzy_threshold:
            return True, f"fuzzy match (ratio={ratio:.3f} >= {fuzzy_threshold:.3f})"
        return False, f"no match (best fuzzy ratio={ratio:.3f} < {fuzzy_threshold:.3f})"

    return False, "normalized match not found"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify that fact.quote appears in an extracted text file.")
    parser.add_argument("--fact", type=Path, required=True, help="Path to facts/<id>.json")
    parser.add_argument("--text", type=Path, required=True, help="Path to locally extracted UTF-8 text file")
    parser.add_argument("--exact", action="store_true", help="Require case-sensitive whitespace-collapsed match.")
    parser.add_argument(
        "--fuzzy-threshold",
        type=float,
        default=None,
        help="Optional similarity threshold (0.0-1.0) for OCR-tolerant matching.",
    )
    args = parser.parse_args(argv)

    if args.fuzzy_threshold is not None and not (0.0 <= args.fuzzy_threshold <= 1.0):
        print("ERROR: --fuzzy-threshold must be between 0.0 and 1.0", file=sys.stderr)
        return 1

    fact = json.loads(args.fact.read_text(encoding="utf-8"))
    quote = str(fact.get("evidence") or fact.get("quote") or "")
    source_text = args.text.read_text(encoding="utf-8")

    ok, detail = verify_quote_in_text(
        quote,
        source_text,
        exact=args.exact,
        fuzzy_threshold=args.fuzzy_threshold,
    )
    fact_id = fact.get("id", args.fact.stem)
    if ok:
        print(f"OK: {fact_id}: {detail}")
        return 0
    print(f"ERROR: {fact_id}: {detail}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
