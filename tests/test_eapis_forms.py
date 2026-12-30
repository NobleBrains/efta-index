"""Tests for tools/eapis_forms.py with synthetic form text."""
from __future__ import annotations

import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import eapis_forms as ef  # noqa: E402


def form(kind: str = "Departure", label: str = "ID", submitted: str = "01/01/2004", leaves: str = "08:00",
         tail: str = "N000XX", date: str = "01/02/2004", origin: str = "T1ST") -> str:
    return (f"eAPIS {kind} Manifest\nDate Submitted: {submitted} Time Submitted: 10:00:00\n"
            f"Aircraft Registration: {tail} - (TYPE)\nDeparture Airport Information:\nAirport ID: {origin}\n"
            f"Local Departure Date: {date} Local Departure Time: {leaves}\nArrival Airport Information:\n"
            f"Airport {label}: KAAA\nLocal Arrival Date: {date} Local Arrival Time: 11:00\n"
            "Name: SAMPLE, PERSON Date Of Birth: 01/01/1970\n")


class TestEapisForms(unittest.TestCase):
    def test_reads_route_times_and_garbled_labels(self) -> None:
        for label in ("ID", "ldent", "!dent", "Went", "Ident."):
            forms, dropped = ef.parse_forms(form(label=label))
            self.assertEqual(dropped, 0, label)
            self.assertEqual((forms[0]["tail"], forms[0]["from"], forms[0]["to"]), ("N000XX", "TIST", "KAAA"))

    def test_impossible_date_and_missing_airport_are_counted_as_unreadable(self) -> None:
        text = form(date="06/31/2004") + form().replace("Airport ID: KAAA", "").replace("Airport ID: T1ST", "")
        forms, dropped = ef.parse_forms(text)
        self.assertEqual((forms, dropped), ([], 2))

    def test_one_unreadable_code_keeps_the_form_on_the_right_side(self) -> None:
        forms, dropped = ef.parse_forms(form().replace("Airport ID: T1ST", ""))
        self.assertEqual((forms[0]["from"], forms[0]["to"], dropped), ("????", "KAAA", 0))

    def test_later_filing_replaces_earlier_one(self) -> None:
        forms, _ = ef.parse_forms(form(submitted="01/02/2004", leaves="09:00") + form(leaves="08:00"))
        kept = ef.latest(forms)
        self.assertEqual([f"{item['departure']:%H:%M}" for item in kept], ["09:00"])

    def test_compare_uses_departure_forms_for_outbound_records(self) -> None:
        def record(day: str) -> str:
            return (f"08:07 PQH API/HIT DATA 010203\nSAMPLE, PERSON 010170 {day} 0000 API 01 R\nAPI DATA ----\n"
                    "INDICATOR : R REPORTED\nCARRIER CODE : *GA GENERAL AVIATION\nFLT/VES NUMBER : N000XX\n"
                    "ARRIVAL LOCATION : XXX UNKNOWN\nDEPARTURE LOCATION : BBB TOWN\n"
                    "TRANSMITTED BY : TESTCODE GENERAL AVIATION\nINBOUND/OUTBOUND : OUTBOUND\nKey:\n")

        forms, _ = ef.parse_forms(form(origin="CCCC") + form(kind="Arrival", origin="KBBB"))
        text = f"=== PAGE 1\n{record('010204')}=== PAGE 2\n{record('010304')}"
        rows = ef.compare(forms, text, "BBB", "CCCC")
        self.assertEqual(rows, [("2004-01-02", "N000XX", "OUT", "match", "KAAA"),
                                ("2004-01-03", "N000XX", "OUT", "no form", "")])
        self.assertEqual(ef.compare(forms, text, "BBB", "DDDD")[0][3:], ("differs", "CCCC"))

    def test_command_prints_no_passenger_data(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "sample.txt"
            path.write_text(form() + form(kind="Arrival", origin="KBBB"), encoding="utf-8")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                status = ef.main(["--text", str(path), "--airport", "TIST"])
        self.assertEqual(status, 0)
        self.assertIn("Departure N000XX TIST 2004-01-02 08:00 > KAAA 2004-01-02 11:00 sample", out.getvalue())
        self.assertNotIn("Arrival N000XX KBBB", out.getvalue())
        self.assertNotIn("SAMPLE, PERSON", out.getvalue())
        self.assertNotIn("1970", out.getvalue())

    def test_missing_file_and_file_without_forms_fail(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir, contextlib.redirect_stderr(io.StringIO()):
            path = Path(tmpdir) / "empty.txt"
            self.assertEqual(ef.main(["--text", str(path)]), 2)
            path.write_text("nothing here", encoding="utf-8")
            self.assertEqual(ef.main(["--text", str(path)]), 1)


if __name__ == "__main__":
    unittest.main()
