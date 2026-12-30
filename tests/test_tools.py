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
    payload = b"%PDF-1.7\nsynthetic-primary-source-bytes"
    content_type = "application/pdf"
    advertised_length: int | None = None
    redirect_to: str | None = None

    def do_GET(self) -> None:  # noqa: N802
        if self.redirect_to and self.path.split("?", 1)[0].endswith(".pdf"):
            self.send_response(302)
            self.send_header("Location", self.redirect_to)
            self.end_headers()
            return
        self.send_response(200)
        self.send_header("Content-Type", self.content_type)
        length = self.advertised_length if self.advertised_length is not None else len(self.payload)
        self.send_header("Content-Length", str(length))
        self.end_headers()
        self.wfile.write(self.payload)

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        return


class TestFetchSourceAndNewEntry(unittest.TestCase):
    def _serve(
        self,
        payload: bytes,
        content_type: str = "application/pdf",
        advertised_length: int | None = None,
        redirect_to: str | None = None,
    ):
        class Handler(_BytesHandler):
            pass

        Handler.payload = payload
        Handler.content_type = content_type
        Handler.advertised_length = advertised_length
        Handler.redirect_to = redirect_to
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        return server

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
        payload = b"%PDF-1.7\nsynthetic-primary-source-bytes"
        server = self._serve(payload, content_type="application/pdf")
        port = server.server_address[1]
        try:
            with tempfile.TemporaryDirectory() as tmpdir:
                dest = Path(tmpdir) / "SRC-SYNTH-0001.pdf"
                sha, size, media_type = fs.fetch_and_hash(
                    f"http://127.0.0.1:{port}/doc.pdf",
                    dest,
                    allow_loopback_http=True,
                )
                expected = hashlib.sha256(payload).hexdigest()
                self.assertEqual(sha, expected)
                self.assertEqual(size, len(payload))
                self.assertEqual(media_type, "application/pdf")
                self.assertTrue(dest.exists())
        finally:
            server.shutdown()
            server.server_close()

    def test_rejects_html_gate_page_served_for_pdf_url(self) -> None:
        server = self._serve(b"<!doctype html><html>age gate</html>", content_type="text/html")
        port = server.server_address[1]
        try:
            with tempfile.TemporaryDirectory() as tmpdir:
                dest = Path(tmpdir) / "SRC-SYNTH-0002.pdf"
                with self.assertRaises(ValueError) as ctx:
                    fs.fetch_and_hash(
                        f"http://127.0.0.1:{port}/file.pdf",
                        dest,
                        allow_loopback_http=True,
                    )
                self.assertIn("text/html", str(ctx.exception))
                self.assertFalse(dest.exists())
        finally:
            server.shutdown()
            server.server_close()

    def test_rejects_redirect_from_pdf_url_to_html_age_gate(self) -> None:
        server = self._serve(
            b"<!doctype html><html>Are you 18 years of age or older?</html>",
            content_type="text/html",
            redirect_to="/age-verify?destination=/files/EFTA00000001.pdf",
        )
        port = server.server_address[1]
        try:
            with tempfile.TemporaryDirectory() as tmpdir:
                dest = Path(tmpdir) / "SRC-EFTA00000001.pdf"
                with self.assertRaises(ValueError) as ctx:
                    fs.fetch_and_hash(
                        f"http://127.0.0.1:{port}/files/EFTA00000001.pdf",
                        dest,
                        allow_loopback_http=True,
                    )
                self.assertIn("age-gate", str(ctx.exception))
                self.assertFalse(dest.exists())
        finally:
            server.shutdown()
            server.server_close()

    def test_hash_local_file_mode_and_neutral_user_agent(self) -> None:
        self.assertNotIn("efta-index", fs.NEUTRAL_USER_AGENT.lower())
        payload = b"%PDF-1.7\nlocal manually downloaded pdf"
        with tempfile.TemporaryDirectory() as tmpdir:
            local_pdf = Path(tmpdir) / "EFTA00000001.pdf"
            local_pdf.write_bytes(payload)
            sha, size, media_type = fs.hash_local_file(
                local_pdf, original_url="https://example.org/EFTA00000001.pdf"
            )
            self.assertEqual(sha, hashlib.sha256(payload).hexdigest())
            self.assertEqual(size, len(payload))
            self.assertEqual(media_type, "application/pdf")

            fake_pdf = Path(tmpdir) / "gate.pdf"
            fake_pdf.write_bytes(b"<html>age gate</html>")
            with self.assertRaises(ValueError):
                fs.hash_local_file(fake_pdf, original_url="https://example.org/gate.pdf")

    def test_rejects_truncated_download_mismatching_content_length(self) -> None:
        payload = b"%PDF-1.7\nshort"
        server = self._serve(payload, content_type="application/pdf", advertised_length=len(payload) + 50)
        port = server.server_address[1]
        try:
            with tempfile.TemporaryDirectory() as tmpdir:
                dest = Path(tmpdir) / "SRC-SYNTH-0003.pdf"
                with self.assertRaises(ValueError) as ctx:
                    fs.fetch_and_hash(
                        f"http://127.0.0.1:{port}/file.pdf",
                        dest,
                        allow_loopback_http=True,
                    )
                self.assertIn("Incomplete download", str(ctx.exception))
                self.assertFalse(dest.exists())
        finally:
            server.shutdown()
            server.server_close()

    def test_rejects_download_exceeding_max_bytes(self) -> None:
        payload = b"%PDF-1.7\n0123456789abcdef"
        server = self._serve(payload, content_type="application/pdf")
        port = server.server_address[1]
        try:
            with tempfile.TemporaryDirectory() as tmpdir:
                dest = Path(tmpdir) / "SRC-SYNTH-0004.pdf"
                with self.assertRaises(ValueError) as ctx:
                    fs.fetch_and_hash(
                        f"http://127.0.0.1:{port}/file.pdf",
                        dest,
                        allow_loopback_http=True,
                        max_bytes=10,
                    )
                self.assertIn("exceeds safety cap", str(ctx.exception))
                self.assertFalse(dest.exists())
        finally:
            server.shutdown()
            server.server_close()

    def test_new_entry_skeletons_include_required_fields(self) -> None:
        src = ne.make_skeleton("source", "SRC-SYNTH-0001")
        ana = ne.make_skeleton("analysis", "ANA-SYNTH-0001", "SRC-SYNTH-0001")
        fact = ne.make_skeleton("fact", "FACT-SYNTH-0001", "SRC-SYNTH-0001")
        hyp = ne.make_skeleton("hypothesis", "HYP-SYNTH-0001")
        self.assertEqual(src["id"], "SRC-SYNTH-0001")
        self.assertEqual(src["media_kind"], "document")
        self.assertEqual(ana["id"], "ANA-SYNTH-0001")
        self.assertIn("reproduction_command", ana)
        self.assertEqual(fact["source_id"], "SRC-SYNTH-0001")
        self.assertEqual(fact["evidence_type"], "text-quote")
        self.assertIn("evidence", fact)
        self.assertIn("falsification_criteria", hyp)
        self.assertIn("counter_evidence", hyp)


if __name__ == "__main__":
    unittest.main()
