#!/usr/bin/env python3
"""Unit tests for tools/cbp_crossings.py. All records below are synthetic."""

from __future__ import annotations

import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
TOOLS_DIR = REPO_ROOT / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import cbp_crossings as cc  # noqa: E402

INLINE = """08:07 PQH API/HIT DATA 010203
SAMPLE, PERSON 010170 {date} 0000 API 01 R
API DATA ----
INDICATOR : R REPORTED
CARRIER CODE : *GA GENERAL AVIATION
FLT/VES NUMBER : N000XX
ARRIVAL LOCATION : {arr}
DEPARTURE LOCATION : {dep}
TRANSMITTED BY : TESTCODE GENERAL AVIATION
INBOUND/OUTBOUND : {direction}
Key:
"""
SPLIT = """PQH API/HIT DATA 010203
SAMPLE, PERSON 010170 031504 0000 API 01 R
API DATA ----
INDICATOR
CARRIER CODE
FLT/VES NUMBER
ARRIVAL LOCATION
DEPARTURE LOCATION
TRANSMITTED BY
INBOUND/OUTBOUND
: R
: *GA
: N000XX
: AAA FIRST AIRPORT
: BBB SECOND AIRPORT
: TESTCODE
: INBOUND
Key:
"""
QUERY = """PQH API/HIT DATA 010203
SAMPLE, PERSON 010170 031504 1330 CUS AIR JK05 N
A999-SAMPLE SITE
CARRIER CODE : *GA
FLT/VES NUMBER : N000X
Key:
"""


def inline(date: str = "031504", arr: str = "AAA FIRST", dep: str = "BBB SECOND", direction: str = "INBOUND") -> str:
    return INLINE.format(date=date, arr=arr, dep=dep, direction=direction)


class TestCbpCrossings(unittest.TestCase):
    def test_inline_and_split_layouts_give_the_same_record(self) -> None:
        one = cc.parse_record(1, inline())
        two = cc.parse_record(1, SPLIT)
        self.assertEqual(one, two)
        assert one is not None
        self.assertEqual((one["date"], one["departure"], one["arrival"]), ("2004-03-15", "BBB", "AAA"))

    def test_unequal_label_and_value_counts_are_skipped(self) -> None:
        record = cc.parse_record(4, SPLIT.replace(": *GA\n", ""))
        self.assertEqual(record, {"page": 4, "skipped": "labels and values do not pair up"})

    def test_other_pages_are_ignored_and_unclear_dates_skipped(self) -> None:
        self.assertIsNone(cc.parse_record(1, "PRIMARY QUERY HISTORY 031504 1330"))
        double = QUERY.replace("CUS AIR", "031604 1330 CUS AIR")
        self.assertEqual(cc.parse_record(2, double), {"page": 2, "skipped": "2 query dates"})

    def test_leading_one_is_read_as_letter_i(self) -> None:
        self.assertEqual(cc.airport_code("1ST SAMPLE"), "IST")
        self.assertEqual(cc.airport_code("TEB SAMPLE"), "TEB")

    def test_duplicates_are_merged_and_other_carriers_left_out(self) -> None:
        airline = inline().replace("*GA GENERAL AVIATION", "ZZ SAMPLE AIR")
        text = "".join(f"=== PAGE {n}\n{body}" for n, body in ((3, inline()), (9, SPLIT), (12, airline)))
        groups = cc.unique_general_aviation(cc.parse_text(text))
        self.assertEqual(list(groups.values()), [[3, 9]])

    def test_slots_depend_on_the_direction(self) -> None:
        outbound = inline(date="040104", arr="CCC THIRD", dep="AAA FIRST", direction="OUTBOUND")
        groups = cc.unique_general_aviation(cc.parse_text(f"{inline()}\f{outbound}"))
        reporting, other = cc.slot_counts(groups)
        self.assertEqual(dict(reporting), {"AAA": 2})
        self.assertEqual(dict(other), {"BBB": 1, "CCC": 1})

    def test_form_feed_pages(self) -> None:
        pages = [rec["page"] for rec in cc.parse_text(f"{inline()}\f{QUERY}")]
        self.assertEqual(pages, [1, 2])

    def test_command_lists_code_with_same_day_query_and_no_personal_data(self) -> None:
        text = f"=== PAGE 1\n{inline()}=== PAGE 2\n{QUERY}=== PAGE 3\n{inline(date='040104')}"
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "sample.txt"
            path.write_text(text, encoding="utf-8")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                status = cc.main(["--text", str(path), "--code", "AAA", "--site", "A999"])
        self.assertEqual(status, 0)
        self.assertIn("2004-03-15 N000XX BBB>AAA INBOUND p.1 | A999@1330 p.2", out.getvalue())
        self.assertIn("2004-04-01 N000XX BBB>AAA INBOUND p.3 | no same-day query", out.getvalue())
        self.assertIn("dates with a same-day query at A999: 1", out.getvalue())
        self.assertNotIn("SAMPLE, PERSON", out.getvalue())
        self.assertNotIn("010170", out.getvalue())

    def test_site_without_code_lists_query_dates_and_no_personal_data(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "sample.txt"
            path.write_text(f"=== PAGE 1\n{inline()}=== PAGE 2\n{QUERY}", encoding="utf-8")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                status = cc.main(["--text", str(path), "--site", "A999"])
        self.assertEqual(status, 0)
        self.assertIn("2004-03-15 A999@1330 p.2\n", out.getvalue())
        self.assertNotIn("SAMPLE, PERSON", out.getvalue())
        self.assertNotIn("010170", out.getvalue())

    def test_missing_file_and_file_without_records_fail(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir, contextlib.redirect_stderr(io.StringIO()):
            path = Path(tmpdir) / "empty.txt"
            self.assertEqual(cc.main(["--text", str(path)]), 2)
            path.write_text("nothing here", encoding="utf-8")
            self.assertEqual(cc.main(["--text", str(path)]), 1)


if __name__ == "__main__":
    unittest.main()
