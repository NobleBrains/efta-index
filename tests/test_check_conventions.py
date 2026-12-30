#!/usr/bin/env python3
"""Unit tests for tools/check_conventions.py using synthetic fixtures only."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
TOOLS_DIR = REPO_ROOT / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import check_conventions as cc  # noqa: E402


def valid_source(source_id: str = "SRC-SYNTH-0001") -> dict[str, object]:
    return {
        "id": source_id,
        "title": "Synthetic Test Document",
        "publisher": "Synthetic Archive",
        "document_ref": "SYNTH-0001",
        "media_kind": "document",
        "url": "https://example.org/synthetic-doc-0001.pdf",
        "archive_urls": ["https://web.archive.org/web/20260101000000/https://example.org/synthetic-doc-0001.pdf"],
        "retrieved_at": "2026-12-30",
        "sha256": "a" * 64,
        "size_bytes": 1024,
        "redaction_status": "partial",
        "status": "active",
    }


def valid_analysis(
    ana_id: str = "ANA-SYNTH-0001",
    source_ids: list[str] | None = None,
    tool_paths: list[str] | None = None,
) -> dict[str, object]:
    return {
        "id": ana_id,
        "title": "Synthetic negative candidate check",
        "source_ids": source_ids if source_ids is not None else ["SRC-SYNTH-0001"],
        "method": "osm-geolocation",
        "scope": "Synthetic photo set frame 01-03",
        "tool_paths": tool_paths if tool_paths is not None else [],
        "reproduction_command": "python3 -I tools/verify_source.py --source sources/SRC-SYNTH-0001.json",
        "findings_summary": "Checked two synthetic architectural candidates; both excluded by roof geometry.",
        "outcome": "negative",
        "limitations": "Low resolution crop prevents smaller feature comparison.",
        "checked_candidates": [
            {
                "label": "Synthetic Building A",
                "status": "excluded",
                "reason": "Window count does not match reference frame.",
            }
        ],
        "metrics": {"candidates_checked": 1},
    }


def valid_fact(
    fact_id: str = "FACT-SYNTH-0001",
    source_id: str = "SRC-SYNTH-0001",
    analysis_id: str | None = None,
) -> dict[str, object]:
    payload: dict[str, object] = {
        "id": fact_id,
        "source_id": source_id,
        "evidence_type": "text-quote",
        "location": "page 1, line 4",
        "statement": "Synthetic document header lists the reference date as 2005-01-01.",
        "evidence": "Date: January 1, 2005",
        "date_referenced": "2005-01-01",
        "confidence": "high",
        "status": "verified",
        "tags": ["synthetic", "date"],
    }
    if analysis_id is not None:
        payload["analysis_id"] = analysis_id
    return payload


def valid_hypothesis(
    hyp_id: str = "HYP-SYNTH-0001",
    fact_ids: list[str] | None = None,
    analysis_ids: list[str] | None = None,
) -> dict[str, object]:
    payload: dict[str, object] = {
        "id": hyp_id,
        "title": "Synthetic cross-reference test hypothesis",
        "category": "document-link",
        "hypothesis": "Two synthetic records may refer to the same archival filing date.",
        "rationale": "Both synthetic entries list the same date string and matching batch prefix.",
        "supporting_fact_ids": fact_ids if fact_ids is not None else ["FACT-SYNTH-0001"],
        "contradicting_fact_ids": [],
        "counter_evidence": "No independent index confirms the filing date yet.",
        "falsification_criteria": "An official manifest assigning different dates would refute this link.",
        "status": "open",
    }
    if analysis_ids is not None:
        payload["supporting_analysis_ids"] = analysis_ids
    return payload


class TestCheckConventions(unittest.TestCase):
    def _make_temp_repo(self) -> tuple[tempfile.TemporaryDirectory[str], Path]:
        tmp = tempfile.TemporaryDirectory()
        root = Path(tmp.name)
        shutil.copytree(REPO_ROOT / "schemas", root / "schemas")
        for folder in ("sources", "analyses", "facts", "hypotheses", "docs", "tools", "tests", ".github"):
            (root / folder).mkdir(exist_ok=True)
        (root / "README.md").write_text("# Synthetic Repo\n", encoding="utf-8")
        subprocess.run(["git", "init", "-b", "main", str(root)], check=True, capture_output=True)
        subprocess.run(
            ["git", "-C", str(root), "config", "user.name", "Synthetic Test"],
            check=True,
            capture_output=True,
        )
        subprocess.run(
            ["git", "-C", str(root), "config", "user.email", "test@users.noreply.github.com"],
            check=True,
            capture_output=True,
        )
        return tmp, root

    def _write_json(self, path: Path, payload: dict[str, object]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    def test_valid_records_pass_working_tree(self) -> None:
        tmp, root = self._make_temp_repo()
        with tmp:
            (root / "tools" / "dummy.py").write_text("# dummy\n", encoding="utf-8")
            self._write_json(root / "sources" / "SRC-SYNTH-0001.json", valid_source())
            self._write_json(
                root / "analyses" / "ANA-SYNTH-0001.json",
                valid_analysis(tool_paths=["tools/dummy.py"]),
            )
            self._write_json(
                root / "facts" / "FACT-SYNTH-0001.json",
                valid_fact(analysis_id="ANA-SYNTH-0001"),
            )
            self._write_json(
                root / "hypotheses" / "HYP-SYNTH-0001.json",
                valid_hypothesis(analysis_ids=["ANA-SYNTH-0001"]),
            )
            self.assertEqual(cc.check_working_tree(root), [])

    def test_rejects_broken_analysis_and_tool_references(self) -> None:
        tmp, root = self._make_temp_repo()
        with tmp:
            self._write_json(root / "sources" / "SRC-SYNTH-0001.json", valid_source())
            self._write_json(
                root / "analyses" / "ANA-SYNTH-0001.json",
                valid_analysis(
                    source_ids=["SRC-MISSING-0002"],
                    tool_paths=["tools/does_not_exist.py"],
                ),
            )
            self._write_json(
                root / "facts" / "FACT-SYNTH-0001.json",
                valid_fact(analysis_id="ANA-MISSING-0009"),
            )
            self._write_json(
                root / "hypotheses" / "HYP-SYNTH-0001.json",
                valid_hypothesis(analysis_ids=["ANA-MISSING-0009"]),
            )
            errors = "\n".join(cc.check_working_tree(root))
            self.assertIn("SRC-MISSING-0002", errors)
            self.assertIn("tools/does_not_exist.py", errors)
            self.assertIn("ANA-MISSING-0009", errors)

    def test_rejects_forbidden_extension(self) -> None:
        tmp, root = self._make_temp_repo()
        with tmp:
            (root / "docs" / "sample.pdf").write_bytes(b"%PDF-1.4")
            errors = cc.check_working_tree(root)
            self.assertTrue(any("forbidden" in e and ".pdf" in e for e in errors), errors)

    def test_rejects_oversized_file(self) -> None:
        tmp, root = self._make_temp_repo()
        with tmp:
            (root / "docs" / "huge.md").write_bytes(b"a" * (cc.MAX_FILE_BYTES + 1))
            errors = cc.check_working_tree(root)
            self.assertTrue(any("exceeds limit" in e for e in errors), errors)

    def test_rejects_disallowed_root_file(self) -> None:
        tmp, root = self._make_temp_repo()
        with tmp:
            (root / "notes.md").write_text("scratch\n", encoding="utf-8")
            errors = cc.check_working_tree(root)
            self.assertTrue(any("disallowed root file" in e for e in errors), errors)

    def test_rejects_disallowed_top_level_dir(self) -> None:
        tmp, root = self._make_temp_repo()
        with tmp:
            (root / "scratch").mkdir()
            (root / "scratch" / "temp.md").write_text("temp\n", encoding="utf-8")
            errors = cc.check_working_tree(root)
            self.assertTrue(any("disallowed top-level directory" in e for e in errors), errors)

    def test_rejects_missing_required_and_extra_fields(self) -> None:
        tmp, root = self._make_temp_repo()
        with tmp:
            bad = valid_source()
            del bad["sha256"]
            bad["unexpected_field"] = "nope"
            self._write_json(root / "sources" / "SRC-SYNTH-0001.json", bad)
            errors = cc.check_working_tree(root)
            self.assertTrue(any("missing required field 'sha256'" in e for e in errors), errors)
            self.assertTrue(any("unexpected field 'unexpected_field'" in e for e in errors), errors)

    def test_rejects_invalid_enum_and_accusation_category(self) -> None:
        tmp, root = self._make_temp_repo()
        with tmp:
            self._write_json(root / "sources" / "SRC-SYNTH-0001.json", valid_source())
            self._write_json(root / "facts" / "FACT-SYNTH-0001.json", valid_fact())
            bad_hyp = valid_hypothesis()
            bad_hyp["category"] = "accusation"
            self._write_json(root / "hypotheses" / "HYP-SYNTH-0001.json", bad_hyp)
            errors = cc.check_working_tree(root)
            self.assertTrue(any("$.category" in e for e in errors), errors)

    def test_rejects_filename_id_mismatch(self) -> None:
        tmp, root = self._make_temp_repo()
        with tmp:
            self._write_json(root / "sources" / "SRC-SYNTH-9999.json", valid_source("SRC-SYNTH-0001"))
            errors = cc.check_working_tree(root)
            self.assertTrue(any("does not match filename stem" in e for e in errors), errors)

    def test_rejects_broken_source_and_fact_references(self) -> None:
        tmp, root = self._make_temp_repo()
        with tmp:
            self._write_json(root / "facts" / "FACT-SYNTH-0001.json", valid_fact(source_id="SRC-MISSING-0001"))
            self._write_json(root / "hypotheses" / "HYP-SYNTH-0001.json", valid_hypothesis(fact_ids=["FACT-MISSING-0001"]))
            errors = cc.check_working_tree(root)
            self.assertTrue(any("SRC-MISSING-0001" in e for e in errors), errors)
            self.assertTrue(any("FACT-MISSING-0001" in e for e in errors), errors)

    def test_rejects_pii_without_echoing_sensitive_values(self) -> None:
        tmp, root = self._make_temp_repo()
        with tmp:
            secret_email = "private.person" + "@" + "gmail.com"
            secret_ssn = "-".join(["123", "45", "6789"])
            secret_phone = "(212) " + "555" + "-0199"
            (root / "docs" / "leak.md").write_text(
                f"Email: {secret_email}\nSSN: {secret_ssn}\nPhone: {secret_phone}\n",
                encoding="utf-8",
            )
            errors = cc.check_working_tree(root)
            joined = "\n".join(errors)
            self.assertIn("email", joined)
            self.assertIn("us-ssn", joined)
            self.assertIn("phone", joined)
            self.assertNotIn(secret_email, joined)
            self.assertNotIn(secret_ssn, joined)
            self.assertNotIn(secret_phone, joined)

    def test_rejects_pii_in_decoded_json_strings_and_unicode_escape(self) -> None:
        tmp, root = self._make_temp_repo()
        with tmp:
            escaped_email = "hidden" + "\\u0040" + "gmail.com"
            plain_email = "hidden" + "@" + "gmail.com"
            phone = "-".join(["212", "555", "0100"])
            raw_json = (
                '{\n'
                '  "id": "FACT-SYNTH-0001",\n'
                '  "source_id": "SRC-SYNTH-0001",\n'
                '  "evidence_type": "text-quote",\n'
                '  "location": "page 1",\n'
                f'  "statement": "Contact:\\n{phone} and {escaped_email}",\n'
                f'  "evidence": "Tel:\\n{phone}",\n'
                '  "confidence": "low",\n'
                '  "status": "unverified",\n'
                '  "tags": ["synthetic"]\n'
                '}\n'
            )
            self._write_json(root / "sources" / "SRC-SYNTH-0001.json", valid_source())
            (root / "facts" / "FACT-SYNTH-0001.json").write_text(raw_json, encoding="utf-8")
            errors = cc.check_working_tree(root)
            joined = "\n".join(errors)
            self.assertIn("phone/json-decoded", joined)
            self.assertIn("email/json-decoded", joined)
            self.assertNotIn(phone, joined)
            self.assertNotIn(plain_email, joined)

    def test_rejects_disallowed_extensions_renamed_pdf_nul_and_symlinks(self) -> None:
        tmp, root = self._make_temp_repo()
        with tmp:
            (root / "docs" / "note.docx").write_text("pretend docx\n", encoding="utf-8")
            (root / "docs" / "mail.eml").write_text("From: nobody\n", encoding="utf-8")
            (root / "docs" / "page.html").write_text("<p>hi</p>\n", encoding="utf-8")
            (root / "docs" / "noext").write_text("no extension\n", encoding="utf-8")
            (root / "docs" / "renamed.txt").write_bytes(b"%PDF-1.7\nfake")
            (root / "docs" / "binary.txt").write_bytes(b"abc\x00def")
            (root / "docs" / "link.md").symlink_to(root / "README.md")
            errors = cc.check_working_tree(root)
            joined = "\n".join(errors)
            self.assertIn("note.docx", joined)
            self.assertIn("mail.eml", joined)
            self.assertIn("page.html", joined)
            self.assertIn("noext", joined)
            self.assertIn("PDF file content detected", joined)
            self.assertIn("binary/NUL byte", joined)
            self.assertIn("symlinks are disallowed", joined)

    def test_merge_commits_do_not_break_commit_check(self) -> None:
        tmp, root = self._make_temp_repo()
        with tmp:
            self._write_json(root / "sources" / "SRC-SYNTH-0001.json", valid_source())
            subprocess.run(["git", "-C", str(root), "add", "."], check=True, capture_output=True)
            subprocess.run(
                ["git", "-C", str(root), "commit", "-m", "data: add base source"],
                check=True,
                capture_output=True,
            )
            subprocess.run(["git", "-C", str(root), "checkout", "-b", "branch-pr"], check=True, capture_output=True)
            self._write_json(root / "facts" / "FACT-SYNTH-0001.json", valid_fact())
            subprocess.run(["git", "-C", str(root), "add", "."], check=True, capture_output=True)
            subprocess.run(
                ["git", "-C", str(root), "commit", "-m", "data: add fact"],
                check=True,
                capture_output=True,
            )
            subprocess.run(["git", "-C", str(root), "checkout", "main"], check=True, capture_output=True)
            (root / "docs" / "update.md").write_text("main update\n", encoding="utf-8")
            subprocess.run(["git", "-C", str(root), "add", "."], check=True, capture_output=True)
            subprocess.run(
                ["git", "-C", str(root), "commit", "-m", "docs: update main"],
                check=True,
                capture_output=True,
            )
            subprocess.run(["git", "-C", str(root), "checkout", "branch-pr"], check=True, capture_output=True)
            subprocess.run(
                ["git", "-C", str(root), "merge", "--no-ff", "main", "-m", "Merge branch 'main' into branch-pr"],
                check=True,
                capture_output=True,
            )
            self.assertEqual(cc.check_git_range(root, "main", "branch-pr", check_commit_msgs=True), [])

    def test_git_range_mode_without_checkout_and_deletion_check(self) -> None:
        tmp, root = self._make_temp_repo()
        with tmp:
            self._write_json(root / "sources" / "SRC-SYNTH-0001.json", valid_source())
            self._write_json(root / "facts" / "FACT-SYNTH-0001.json", valid_fact())
            subprocess.run(["git", "-C", str(root), "add", "."], check=True, capture_output=True)
            subprocess.run(
                ["git", "-C", str(root), "commit", "-m", "data: add synthetic base records"],
                check=True,
                capture_output=True,
            )
            subprocess.run(["git", "-C", str(root), "checkout", "-b", "bad-pr"], check=True, capture_output=True)
            (root / "sources" / "SRC-SYNTH-0001.json").unlink()
            subprocess.run(["git", "-C", str(root), "add", "-A"], check=True, capture_output=True)
            subprocess.run(
                ["git", "-C", str(root), "commit", "-m", "wip delete source"],
                check=True,
                capture_output=True,
            )
            subprocess.run(["git", "-C", str(root), "checkout", "main"], check=True, capture_output=True)
            errors = cc.check_git_range(root, "main", "bad-pr", check_commit_msgs=True)
            self.assertTrue(any("missing referenced source" in e for e in errors), errors)
            self.assertTrue(any("Conventional Commits" in e for e in errors), errors)

    def test_git_range_uses_merge_base_when_main_advances(self) -> None:
        tmp, root = self._make_temp_repo()
        with tmp:
            self._write_json(root / "sources" / "SRC-SYNTH-0001.json", valid_source())
            subprocess.run(["git", "-C", str(root), "add", "."], check=True, capture_output=True)
            subprocess.run(
                ["git", "-C", str(root), "commit", "-m", "data: add base source"],
                check=True,
                capture_output=True,
            )
            subprocess.run(["git", "-C", str(root), "checkout", "-b", "feature-pr"], check=True, capture_output=True)
            self._write_json(root / "facts" / "FACT-SYNTH-0001.json", valid_fact())
            subprocess.run(["git", "-C", str(root), "add", "."], check=True, capture_output=True)
            subprocess.run(
                ["git", "-C", str(root), "commit", "-m", "data: add synthetic fact"],
                check=True,
                capture_output=True,
            )
            subprocess.run(["git", "-C", str(root), "checkout", "main"], check=True, capture_output=True)
            (root / "docs" / "later.md").write_text("added later on main\n", encoding="utf-8")
            subprocess.run(["git", "-C", str(root), "add", "."], check=True, capture_output=True)
            subprocess.run(
                ["git", "-C", str(root), "commit", "-m", "docs: add note on main"],
                check=True,
                capture_output=True,
            )
            self.assertEqual(cc.check_git_range(root, "main", "feature-pr", check_commit_msgs=True), [])

    def test_pr_body_check(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            body_path = Path(tmpdir) / "body.md"
            template = (REPO_ROOT / ".github" / "pull_request_template.md").read_text(encoding="utf-8")
            body_path.write_text(template, encoding="utf-8")
            errors = cc.check_pr_body(body_path)
            self.assertTrue(any("AI-assisted:" in e for e in errors), errors)
            self.assertTrue(any("### What" in e for e in errors), errors)
            self.assertTrue(any("### Evidence / Rationale" in e for e in errors), errors)
            self.assertTrue(any("### Tested" in e for e in errors), errors)

            # Just ticking AI-assisted without filling sections must still fail.
            only_ai = template.replace("AI-assisted: <!-- yes / no -->", "AI-assisted: yes")
            body_path.write_text(only_ai, encoding="utf-8")
            errors_only_ai = cc.check_pr_body(body_path)
            self.assertTrue(any("### What" in e for e in errors_only_ai), errors_only_ai)
            self.assertTrue(any("### Evidence / Rationale" in e for e in errors_only_ai), errors_only_ai)
            self.assertTrue(any("### Tested" in e for e in errors_only_ai), errors_only_ai)

            filled = (
                only_ai.replace("### What\n<!-- Summarize the single topic of this PR. -->", "### What\nAdd synthetic test.")
                .replace(
                    "### Evidence / Rationale\n<!-- Cite source IDs (SRC-...), page/section, or technical reasoning. Do not make accusations. -->",
                    "### Evidence / Rationale\nSource SRC-SYNTH-0001 page 1.",
                )
                .replace(
                    "### Tested\n<!-- Commands run locally (e.g., check_conventions.py --working-tree, unittest). -->",
                    "### Tested\nRan unittest and check_conventions.py.",
                )
            )
            body_path.write_text(filled, encoding="utf-8")
            self.assertEqual(cc.check_pr_body(body_path), [])


if __name__ == "__main__":
    unittest.main()
