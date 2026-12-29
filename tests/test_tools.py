#!/usr/bin/env python3
"""Unit tests for tools/fetch_source.py and tools/new_entry.py."""

from __future__ import annotations

import hashlib
import http.server
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
TOOLS_DIR = REPO_ROOT / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import fetch_source as fs  # noqa: E402
import new_entry as ne  # noqa: E402


class _BytesHandler(http.server.BaseHTTPRequestHandler):
    payload = b"synthetic-primary-source-bytes"

    def do_GET(self) -> None:  # noqa: N802
        self.send_response(200)
        self.send_header("Content-Type", "application/pdf")
        self.send_header("Content-Length", str(len(self.payload)))
        self.end_headers()
        self.wfile.write(self.payload)

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        return


class TestFetchSourceAndNewEntry(unittest.TestCase):
    def test_refuses_destination_inside_git_repo(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            repo = Path(tmpdir) / "repo"
            repo.mkdir()
            subprocess.run(["git", "init", str(repo)], check=True, capture_output=True)
            with self.assertRaises(ValueError):
                fs.fetch_and_hash(
                    "http://127.0.0.1:9999/test.pdf",
                    repo / "raw.pdf",
                    allow_loopback_http=True,
                )

    def test_refuses_non_https_url_by_default(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            with self.assertRaises(ValueError):
                fs.fetch_and_hash("http://example.org/doc.pdf", Path(tmpdir) / "doc.pdf")

    def test_downloads_outside_git_and_hashes_correctly(self) -> None:
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _BytesHandler)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with tempfile.TemporaryDirectory() as tmpdir:
                dest = Path(tmpdir) / "SRC-SYNTH-0001.pdf"
                sha, size, media_type = fs.fetch_and_hash(
                    f"http://127.0.0.1:{port}/doc.pdf",
                    dest,
                    allow_loopback_http=True,
                )
                expected = hashlib.sha256(_BytesHandler.payload).hexdigest()
                self.assertEqual(sha, expected)
                self.assertEqual(size, len(_BytesHandler.payload))
                self.assertEqual(media_type, "application/pdf")
                self.assertTrue(dest.exists())
        finally:
            server.shutdown()
            server.server_close()

    def test_new_entry_skeletons_include_required_fields(self) -> None:
        src = ne.make_skeleton("source", "SRC-SYNTH-0001")
        fact = ne.make_skeleton("fact", "FACT-SYNTH-0001", "SRC-SYNTH-0001")
        hyp = ne.make_skeleton("hypothesis", "HYP-SYNTH-0001")
        self.assertEqual(src["id"], "SRC-SYNTH-0001")
        self.assertEqual(fact["source_id"], "SRC-SYNTH-0001")
        self.assertIn("falsification_criteria", hyp)
        self.assertIn("counter_evidence", hyp)


if __name__ == "__main__":
    unittest.main()
