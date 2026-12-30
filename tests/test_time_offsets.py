"""Tests for tools/time_offsets.py with made-up times."""
from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import time_offsets as to  # noqa: E402

LOCAL, OTHER = "America/St_Thomas", "America/New_York"


class TestTimeOffsets(unittest.TestCase):
    def test_zones_differ_in_winter_only(self) -> None:
        self.assertEqual(to.offsets("2004-01-15", "12:00", "11:30", LOCAL, OTHER), (-30, 30))
        self.assertEqual(to.offsets("2004-07-15", "12:00", "12:20", LOCAL, OTHER), (20, 20))

    def test_command_reads_pairs_and_reports_bad_input(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "a.json"
            path.write_text(json.dumps({"metrics": {"pairs": [
                {"date": "2004-01-15", "arrival": "12:00", "query": "11:30"},
                {"date": "2004-01-15", "departure": "09:00", "query": "07:45"}]}}), encoding="utf-8")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(to.main(["--analysis", str(path)]), 0)
            self.assertIn("2004-01-15 arrival 12:00 11:30 -30 +30", out.getvalue())
            self.assertIn("2004-01-15 departure 09:00 07:45 -75 -15", out.getvalue())
            path.write_text("{}", encoding="utf-8")
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(to.main(["--analysis", str(path)]), 2)


if __name__ == "__main__":
    unittest.main()
