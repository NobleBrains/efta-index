#!/usr/bin/env python3
"""Unit tests for tools/audit_dataset_zip.py using synthetic in-memory ZIP fixtures."""

from __future__ import annotations

import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
TOOLS_DIR = REPO_ROOT / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import audit_dataset_zip as adz  # noqa: E402


class TestAuditDatasetZip(unittest.TestCase):
    def test_detects_missing_and_extra_pdfs(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            zip_path = Path(tmpdir) / "SYNTH_VOL00001.zip"
            dat = "\n".join(
                [
                    "\xfeBegin Bates\xfe \xfeEnd Bates\xfe",
                    "\xfeEFTA00000001\xfe \xfeEFTA00000001\xfe",
                    "\xfeEFTA00000002\xfe \xfeEFTA00000002\xfe",
                    "\xfeEFTA00000003\xfe \xfeEFTA00000003\xfe",
                ]
            )
            opt = "\n".join(
                [
                    "EFTA00000001,VOL00001,IMAGES\\0001\\EFTA00000001.pdf,Y,,,1",
                    "EFTA00000002,VOL00001,IMAGES\\0001\\EFTA00000002.pdf,Y,,,1",
                    "EFTA00000003,VOL00001,IMAGES\\0001\\EFTA00000003.pdf,Y,,,1",
                ]
            )
            with zipfile.ZipFile(zip_path, "w") as zf:
                zf.writestr("VOL00001/DATA/VOL00001.DAT", dat)
                zf.writestr("VOL00001/DATA/VOL00001.OPT", opt)
                zf.writestr("VOL00001/IMAGES/0001/EFTA00000001.pdf", b"%PDF-1.5\n1")
                zf.writestr("VOL00001/IMAGES/0001/EFTA00000003.pdf", b"%PDF-1.5\n3")
                zf.writestr("VOL00001/IMAGES/0001/EFTA00000099.pdf", b"%PDF-1.5\n99")

            report = adz.audit_zip(zip_path)
            self.assertEqual(report["volume"], "VOL00001")
            self.assertEqual(report["dat_rows"], 3)
            self.assertEqual(report["opt_rows"], 3)
            self.assertEqual(report["pdf_files"], 3)
            self.assertEqual(report["missing_in_zip_from_dat"], ["EFTA00000002"])
            self.assertEqual(report["missing_in_zip_from_opt"], ["EFTA00000002"])
            self.assertEqual(report["extra_pdfs_not_in_opt"], ["EFTA00000099"])
            self.assertEqual(report["missing_count"], 1)

    def test_raises_when_manifests_missing(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            zip_path = Path(tmpdir) / "EMPTY.zip"
            with zipfile.ZipFile(zip_path, "w") as zf:
                zf.writestr("VOL00001/IMAGES/0001/EFTA00000001.pdf", b"%PDF-1.5\n")
            with self.assertRaises(ValueError):
                adz.audit_zip(zip_path)


if __name__ == "__main__":
    unittest.main()
