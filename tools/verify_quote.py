#!/usr/bin/env python3
"""Verify that a fact evidence quote appears in a locally extracted source text file (stdlib only)."""

from __future__ import annotations

import argparse
import collections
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

NEGATION_WORDS = {
    "not",
    "no",
    "never",
    "neither",
    "nor",
    "none",
    "nothing",
    "nobody",
    "nowhere",
    "without",
    "cannot",
    "can't",
    "won't",
    "don't",
    "doesn't",
    "didn't",
    "isn't",
    "aren't",
    "wasn't",
    "weren't",
    "haven't",
    "hasn't",
    "hadn't",
}


def normalize_text(text: str) -> str:
    cleaned = text.translate(QUOTE_TRANSLATION)
    cleaned = re.sub(r"-\s*\r?\n\s*", "", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned)
    return cleaned.strip().lower()


def _extract_numbers(text: str) -> collections.Counter[str]:
    return collections.Counter(re.findall(r"\d+", text))


def _extract_negations(text: str) -> collections.Counter[str]:
    tokens = re.findall(r"[a-z]+(?:'[a-z]+)?", text.lower())
    return collections.Counter(tok for tok in tokens if tok in NEGATION_WORDS)


def best_window(needle: str, haystack: str) -> tuple[float, str]:
    if not needle or not haystack:
        return 0.0, ""
    if len(haystack) <= len(needle):
        return difflib.SequenceMatcher(None, needle, haystack).ratio(), haystack

    base_len = len(needle)
    pad = max(8, base_len // 6)
    step = max(1, base_len // 6)
    best_score = 0.0
    best_slice = ""
    candidates: list[tuple[int, int]] = []
    for win_len in sorted({base_len, min(len(haystack), base_len + pad)}):
        for start in range(0, len(haystack) - win_len + 1, step):
            candidates.append((start, start + win_len))
        candidates.append((len(haystack) - win_len, len(haystack)))
    for start, end in candidates:
        cand = haystack[start:end]
        score = difflib.SequenceMatcher(None, needle, cand).ratio()
        if score > best_score:
            best_score = score
            best_slice = cand
    return best_score, best_slice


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
        ratio, matched_window = best_window(norm_q, norm_s)
        if ratio < fuzzy_threshold:
            return False, f"no match (best fuzzy ratio={ratio:.3f} < {fuzzy_threshold:.3f})"
        reasons: list[str] = []
        if _extract_numbers(norm_q) != _extract_numbers(matched_window):
            reasons.append("digit/number mismatch")
        if _extract_negations(norm_q) != _extract_negations(matched_window):
            reasons.append("negation token mismatch")
        if reasons:
            return False, f"fuzzy match rejected (ratio={ratio:.3f}): {', '.join(reasons)}"
        return True, f"fuzzy match (ratio={ratio:.3f} >= {fuzzy_threshold:.3f}; WARNING: manual review required)"

    return False, "normalized match not found"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify that fact.evidence appears in an extracted text file.")
    parser.add_argument("--fact", type=Path, required=True, help="Path to facts/<id>.json")
    parser.add_argument("--text", type=Path, required=True, help="Path to locally extracted UTF-8 text file")
    parser.add_argument("--exact", action="store_true", help="Require case-sensitive whitespace-collapsed match.")
    parser.add_argument(
        "--fuzzy-threshold",
        type=float,
        default=None,
        help="Optional similarity threshold (0.0-1.0) for OCR-tolerant matching (digits & negations must still match).",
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
