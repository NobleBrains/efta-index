#!/usr/bin/env python3
"""Unit tests for tools/verify_source.py and tools/verify_quote.py."""

from __future__ import annotations

import hashlib
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
TOOLS_DIR = REPO_ROOT / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import verify_quote as vq  # noqa: E402
import verify_source as vs  # noqa: E402


class TestVerifySource(unittest.TestCase):
    def test_valid_pdf_passes(self) -> None:
        payload = b"%PDF-1.7\nsynthetic document body"
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "SRC-SYNTH-0001.pdf"
            path.write_bytes(payload)
            rec = {
                "id": "SRC-SYNTH-0001",
                "url": "https://example.org/doc.pdf",
                "media_type": "application/pdf",
                "sha256": hashlib.sha256(payload).hexdigest(),
                "size_bytes": len(payload),
            }
            self.assertEqual(vs.verify_one(rec, path), [])

    def test_detects_hash_size_and_header_mismatch(self) -> None:
        payload = b"<html>not a pdf</html>"
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "SRC-SYNTH-0001.pdf"
            path.write_bytes(payload)
            rec = {
                "id": "SRC-SYNTH-0001",
                "url": "https://example.org/doc.pdf",
                "media_type": "application/pdf",
                "sha256": "0" * 64,
                "size_bytes": 999,
            }
            errors = "\n".join(vs.verify_one(rec, path))
            self.assertIn("size_bytes mismatch", errors)
            self.assertIn("sha256 mismatch", errors)
            self.assertIn("%PDF- header", errors)

    def test_find_cached_file_ignores_part_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            cache = Path(tmpdir)
            (cache / "SRC-SYNTH-0001.pdf.part").write_bytes(b"partial")
            self.assertIsNone(vs.find_cached_file(cache, "SRC-SYNTH-0001"))
            target = cache / "SRC-SYNTH-0001.pdf"
            target.write_bytes(b"%PDF-1.4")
            self.assertEqual(vs.find_cached_file(cache, "SRC-SYNTH-0001"), target)


class TestVerifyQuote(unittest.TestCase):
    def test_exact_and_normalized_matching(self) -> None:
        text = "Header\nRecord \u201cdocu-\nment\u201d dated January 1, 2005.\nFooter"
        ok, detail = vq.verify_quote_in_text('record "document" dated january 1, 2005.', text)
        self.assertTrue(ok, detail)

        ok_exact, _ = vq.verify_quote_in_text("record dated", text, exact=True)
        self.assertFalse(ok_exact)

    def test_fuzzy_matching_accepts_minor_ocr_typo_and_rejects_hallucination(self) -> None:
        text = "Excerpt: Filed on March 14, 2006 in Palm Beach County records."
        ok_ocr, detail_ocr = vq.verify_quote_in_text(
            "Filed on March 14, 2006 in PaIm Beach County records.",
            text,
            fuzzy_threshold=0.90,
        )
        self.assertTrue(ok_ocr, detail_ocr)

        ok_fake, detail_fake = vq.verify_quote_in_text(
            "Completely unrelated invented sentence about another city.",
            text,
            fuzzy_threshold=0.90,
        )
        self.assertFalse(ok_fake, detail_fake)

    def test_fuzzy_rejects_wrong_year_and_missing_negation(self) -> None:
        text = "The official log states the flight did not depart on March 14, 2006."
        ok_year, detail_year = vq.verify_quote_in_text(
            "The official log states the flight did not depart on March 14, 2005.",
            text,
            fuzzy_threshold=0.90,
        )
        self.assertFalse(ok_year, detail_year)
        self.assertIn("digit/number mismatch", detail_year)

        ok_neg, detail_neg = vq.verify_quote_in_text(
            "The official log states the flight did depart on March 14, 2006.",
            text,
            fuzzy_threshold=0.90,
        )
        self.assertFalse(ok_neg, detail_neg)
        self.assertIn("negation token mismatch", detail_neg)


if __name__ == "__main__":
    unittest.main()
