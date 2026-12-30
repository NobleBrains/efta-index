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
        "\u2010": "-",
        "\u2011": "-",
        "\u2013": "-",
        "\u2014": "-",
        "\u00a0": " ",
    }
)

# Marks a hyphen at a line end between two letters: it may be a real hyphen ("well-/known")
# or only split a word ("infor-/mation"), so matching accepts it kept or dropped.
LINE_BREAK_HYPHEN = "\x00"
_LETTER = r"[^\W\d_]"
_LINE_BREAK_HYPHEN_RE = re.compile(rf"(?<={_LETTER})[-\u2010\u00ad][^\S\n]*\n\s*(?={_LETTER})")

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


def _normalize_keeping_breaks(text: str) -> str:
    cleaned = text.replace(LINE_BREAK_HYPHEN, "")
    cleaned = _LINE_BREAK_HYPHEN_RE.sub(LINE_BREAK_HYPHEN, cleaned)
    cleaned = cleaned.replace("\u00ad", "").translate(QUOTE_TRANSLATION)
    cleaned = re.sub(r"\s+", " ", cleaned)
    cleaned = re.sub(r" ?-+ ?", "-", cleaned)
    return cleaned.strip().lower()


def normalize_text(text: str) -> str:
    return _normalize_keeping_breaks(text).replace(LINE_BREAK_HYPHEN, "")


def _contains_whole_tokens(needle: str, haystack: str) -> bool:
    """Find needle in haystack without cutting a word or number at either end of the match."""
    parts: list[str] = []
    for idx, char in enumerate(needle):
        if char == LINE_BREAK_HYPHEN:
            parts.append(f"[-{LINE_BREAK_HYPHEN}]?")
            continue
        if char == "-":
            parts.append(f"[-{LINE_BREAK_HYPHEN}]")
            continue
        if idx and char.isalpha() and needle[idx - 1].isalpha():
            parts.append(f"{LINE_BREAK_HYPHEN}?")
        parts.append(re.escape(char))

    before = after = ""
    if re.match(r"\w", needle[0]):
        before = rf"(?<![\w{LINE_BREAK_HYPHEN}])"
    if needle[0].isdigit():
        before += r"(?<!\d[.,])"
    if re.match(r"\w", needle[-1]):
        after = rf"(?![\w{LINE_BREAK_HYPHEN}])(?!['\u2019]t\b)"
    if needle[-1].isdigit():
        after += r"(?![.,]\d)"
    return re.search(before + "".join(parts) + after, haystack) is not None


def _extract_numbers(text: str) -> collections.Counter[str]:
    return collections.Counter(re.findall(r"\d+", text))


def _extract_negations(text: str) -> collections.Counter[str]:
    tokens = re.findall(r"[a-z]+(?:'[a-z]+)?", text.lower())
    return collections.Counter(tok for tok in tokens if tok in NEGATION_WORDS)


def best_window(needle: str, haystack: str) -> tuple[float, str]:
    """Return the best score and its window, widened to whole tokens so guards see full numbers and words."""
    if not needle or not haystack:
        return 0.0, ""
    if len(haystack) <= len(needle):
        return difflib.SequenceMatcher(None, needle, haystack).ratio(), haystack

    base_len = len(needle)
    pad = max(8, base_len // 6)
    step = max(1, base_len // 6)
    best_score = 0.0
    best_start = best_end = 0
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
            best_start, best_end = start, end
    while best_start > 0 and not haystack[best_start - 1].isspace():
        best_start -= 1
    while best_end < len(haystack) and not haystack[best_end].isspace():
        best_end += 1
    return best_score, haystack[best_start:best_end]


def verify_quote_in_text(
    quote: str,
    source_text: str,
    *,
    exact: bool = False,
    fuzzy_threshold: float | None = None,
) -> tuple[bool, str]:
    if not normalize_text(quote):
        return False, "evidence is empty"

    if exact:
        norm_q = re.sub(r"\s+", " ", quote).strip()
        norm_s = re.sub(r"\s+", " ", source_text).strip()
        if _contains_whole_tokens(norm_q, norm_s):
            return True, "exact match"
        return False, "exact match not found"

    if _contains_whole_tokens(_normalize_keeping_breaks(quote), _normalize_keeping_breaks(source_text)):
        return True, "normalized match"

    if fuzzy_threshold is not None:
        norm_q = normalize_text(quote)
        norm_s = normalize_text(source_text)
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
