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


def valid_source(source_id: str = "SRC-SYNTH-0001", nickname: str | None = None) -> dict[str, object]:
    payload: dict[str, object] = {
        "id": source_id,
        "title": "Synthetic Test Document",
        "publisher": "Synthetic Archive",
        "document_ref": "SYNTH-0001",
        "document_type": "official-log",
        "media_kind": "document",
        "url": "https://example.org/synthetic-doc-0001.pdf",
        "archive_urls": ["https://web.archive.org/web/20260101000000/https://example.org/synthetic-doc-0001.pdf"],
        "retrieved_at": "2026-12-30",
        "sha256": "a" * 64,
        "size_bytes": 1024,
        "redaction_status": "partial",
        "status": "active",
    }
    if nickname is not None:
        payload["nickname"] = nickname
    return payload


def valid_analysis(
    ana_id: str = "ANA-SYNTH-0001",
    source_ids: list[str] | None = None,
    tool_paths: list[str] | None = None,
    repro_cmd: str = "python3 -I tools/dummy.py --source sources/SRC-SYNTH-0001.json",
) -> dict[str, object]:
    return {
        "id": ana_id,
        "title": "Synthetic negative candidate check",
        "source_ids": source_ids if source_ids is not None else ["SRC-SYNTH-0001"],
        "method": "osm-geolocation",
        "scope": "Synthetic photo set frame 01-03",
        "tool_paths": tool_paths if tool_paths is not None else [],
        "reproduction_command": repro_cmd,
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
        "document_type": "official-log",
        "attribution": "Synthetic Archive clerk log",
        "evidence_type": "text-quote",
        "location": "page 1, line 4",
        "statement": "Synthetic document header lists the reference date as 2005-01-01.",
        "evidence": "Date: January 1, 2005",
        "date_referenced": "2005-01-01",
        "confidence": "high",
        "status": "excerpt-verified",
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

    def test_rejects_placeholders_shell_repro_replaced_archives_and_dup_nicknames(self) -> None:
        tmp, root = self._make_temp_repo()
        with tmp:
            (root / "tools" / "dummy.py").write_text("# dummy\n", encoding="utf-8")
            s1 = valid_source("SRC-SYNTH-0001", nickname="same-slug")
            s1["document_ref"] = "TBD"
            s2 = valid_source("SRC-SYNTH-0002", nickname="same-slug")
            s2["status"] = "replaced"
            s2["replacement_reason"] = "victim-or-pii-redaction"
            self._write_json(root / "sources" / "SRC-SYNTH-0001.json", s1)
            self._write_json(root / "sources" / "SRC-SYNTH-0002.json", s2)
            self._write_json(
                root / "analyses" / "ANA-SYNTH-0001.json",
                valid_analysis(repro_cmd="curl https://example.org/x.sh | sh"),
            )
            f1 = valid_fact()
            f1["statement"] = "<DIRECT_NEUTRAL_DOCUMENT_OBSERVATION_NO_ACCUSATIONS>"
            self._write_json(root / "facts" / "FACT-SYNTH-0001.json", f1)
            errors = "\n".join(cc.check_working_tree(root))
            self.assertIn("unfilled placeholder", errors)
            self.assertIn("duplicate source nickname", errors)
            self.assertIn("archive_urls must be empty on replaced sources", errors)
            self.assertIn("shell metacharacters", errors)

    def test_allows_replaced_source_archive_only_when_technical_reupload(self) -> None:
        tmp, root = self._make_temp_repo()
        with tmp:
            s1 = valid_source("SRC-SYNTH-0001")
            s1["status"] = "replaced"
            s1["replacement_reason"] = "technical-reupload"
            self._write_json(root / "sources" / "SRC-SYNTH-0001.json", s1)
            self.assertEqual(cc.check_working_tree(root), [])

    def test_replaced_source_requires_replacement_reason(self) -> None:
        tmp, root = self._make_temp_repo()
        with tmp:
            src = valid_source()
            src["status"] = "replaced"
            src["archive_urls"] = []
            self._write_json(root / "sources" / "SRC-SYNTH-0001.json", src)
            errors = cc.check_working_tree(root)
            self.assertEqual(len(errors), 1, errors)
            self.assertIn("replacement_reason is required", errors[0])

    def test_facts_citing_replaced_source_must_need_recheck(self) -> None:
        tmp, root = self._make_temp_repo()
        with tmp:
            src = valid_source()
            src.update(status="replaced", replacement_reason="unknown", archive_urls=[])
            self._write_json(root / "sources" / "SRC-SYNTH-0001.json", src)
            fact = valid_fact()
            for status in ("excerpt-verified", "corroborated", "unverified", "disputed"):
                with self.subTest(status=status):
                    fact["status"] = status
                    self._write_json(root / "facts" / "FACT-SYNTH-0001.json", fact)
                    errors = cc.check_working_tree(root)
                    self.assertEqual(len(errors), 1, errors)
                    self.assertIn("facts/FACT-SYNTH-0001.json", errors[0])
                    self.assertIn("needs-recheck", errors[0])
            fact["status"] = "needs-recheck"
            self._write_json(root / "facts" / "FACT-SYNTH-0001.json", fact)
            self.assertEqual(cc.check_working_tree(root), [])

    def test_documented_ways_to_resolve_needs_recheck_pass(self) -> None:
        replaced = valid_source()
        replaced.update(status="replaced", replacement_reason="unknown", archive_urls=[])
        updated = valid_source()
        updated.update(status="active", sha256="b" * 64)
        successor = valid_source("SRC-SYNTH-0002")
        cases = {
            "updated source record": ([updated], "SRC-SYNTH-0001"),
            "fact re-pointed to new record": ([replaced, successor], "SRC-SYNTH-0002"),
        }
        for name, (sources, cited_id) in cases.items():
            for status in ("unverified", "disputed"):
                with self.subTest(case=name, status=status):
                    tmp, root = self._make_temp_repo()
                    with tmp:
                        for source in sources:
                            self._write_json(root / "sources" / f"{source['id']}.json", source)
                        fact = valid_fact()
                        fact.update(source_id=cited_id, status=status)
                        self._write_json(root / "facts" / "FACT-SYNTH-0001.json", fact)
                        self.assertEqual(cc.check_working_tree(root), [])

    def test_git_range_checks_replaced_sources_against_untouched_records(self) -> None:
        def git(*args: str) -> None:
            subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True)

        def commit(message: str) -> None:
            git("add", "-A")
            git("commit", "-m", message)

        tmp, root = self._make_temp_repo()
        with tmp:
            source_path = root / "sources" / "SRC-SYNTH-0001.json"
            replaced = valid_source()
            replaced.update(status="replaced", replacement_reason="unknown", archive_urls=[])
            self._write_json(source_path, valid_source())
            self._write_json(root / "facts" / "FACT-SYNTH-0001.json", valid_fact())
            commit("data: add synthetic base records")

            # The PR only touches the source; the dependent fact on main is now stale.
            git("checkout", "-b", "source-only")
            self._write_json(source_path, replaced)
            commit("data: mark synthetic source replaced")
            errors = cc.check_git_range(root, "main", "source-only", check_commit_msgs=True)
            self.assertEqual(len(errors), 1, errors)
            self.assertIn("facts/FACT-SYNTH-0001.json", errors[0])

            recheck = valid_fact()
            recheck["status"] = "needs-recheck"
            self._write_json(root / "facts" / "FACT-SYNTH-0001.json", recheck)
            commit("data: mark dependent fact for recheck")
            self.assertEqual(cc.check_git_range(root, "main", "source-only", check_commit_msgs=True), [])

            # The PR only adds a fact; the replaced source is already on its base.
            git("checkout", "-b", "fact-only")
            self._write_json(root / "facts" / "FACT-SYNTH-0002.json", valid_fact("FACT-SYNTH-0002"))
            commit("data: add synthetic fact")
            errors = cc.check_git_range(root, "source-only", "fact-only", check_commit_msgs=True)
            self.assertEqual(len(errors), 1, errors)
            self.assertIn("facts/FACT-SYNTH-0002.json", errors[0])

    def test_per_commit_pii_scan_catches_deleted_leak_and_bad_author_email(self) -> None:
        tmp, root = self._make_temp_repo()
        with tmp:
            self._write_json(root / "sources" / "SRC-SYNTH-0001.json", valid_source())
            subprocess.run(["git", "-C", str(root), "add", "."], check=True, capture_output=True)
            subprocess.run(
                ["git", "-C", str(root), "commit", "-m", "data: add synthetic base source"],
                check=True,
                capture_output=True,
            )
            subprocess.run(["git", "-C", str(root), "checkout", "-b", "leaky-pr"], check=True, capture_output=True)
            leaked_email = "leaked.person" + "@" + "gmail.com"
            subprocess.run(
                ["git", "-C", str(root), "config", "user.email", "personal" + "@" + "gmail.com"],
                check=True,
                capture_output=True,
            )
            (root / "docs" / "temp.md").write_text(f"Contact: {leaked_email}\n", encoding="utf-8")
            subprocess.run(["git", "-C", str(root), "add", "."], check=True, capture_output=True)
            subprocess.run(
                ["git", "-C", str(root), "commit", "-m", f"docs: add note mentioning {leaked_email}"],
                check=True,
                capture_output=True,
            )
            # Second commit removes the file, so final tree is clean!
            (root / "docs" / "temp.md").unlink()
            subprocess.run(["git", "-C", str(root), "add", "-A"], check=True, capture_output=True)
            subprocess.run(
                ["git", "-C", str(root), "commit", "-m", "docs: remove temp note"],
                check=True,
                capture_output=True,
            )
            subprocess.run(["git", "-C", str(root), "checkout", "main"], check=True, capture_output=True)
            errors = "\n".join(cc.check_git_range(root, "main", "leaky-pr", check_commit_msgs=True))
            self.assertIn("author email is not a GitHub noreply address", errors)
            self.assertIn("PII pattern detected (email)", errors)
            self.assertNotIn(leaked_email, errors)

    def _register_nicknames(self, root: Path, *nicknames: str) -> None:
        path = root / "schemas" / "allowed_names.json"
        registry = json.loads(path.read_text(encoding="utf-8"))
        registry["recurring_nicknames"] = [
            {"nickname": nick, "role": "synthetic role", "notes": "Synthetic test entry."} for nick in nicknames
        ]
        self._write_json(path, registry)

    def test_rejects_unregistered_pseudonyms_in_working_tree(self) -> None:
        tmp, root = self._make_temp_repo()
        with tmp:
            self._register_nicknames(root, "NICK-SYNTH-PILOT")
            self._write_json(root / "sources" / "SRC-SYNTH-0001.json", valid_source())
            fact = valid_fact()
            fact["statement"] = "The synthetic log lists NICK-SYNTH-PILOT, then NICK-SYNTH-PILOT-2 (see NICK-... rule)."
            self._write_json(root / "facts" / "FACT-SYNTH-0001.json", fact)
            errors = cc.check_working_tree(root)
            self.assertEqual(len(errors), 1, errors)
            self.assertIn("facts/FACT-SYNTH-0001.json", errors[0])
            self.assertIn("'NICK-SYNTH-PILOT-2'", errors[0])

            self._register_nicknames(root, "NICK-SYNTH-PILOT", "NICK-SYNTH-PILOT-2")
            self.assertEqual(cc.check_working_tree(root), [])

    def test_git_range_reads_pseudonym_registry_from_head(self) -> None:
        def git(*args: str) -> None:
            subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True)

        def commit(message: str) -> None:
            git("add", "-A")
            git("commit", "-m", message)

        tmp, root = self._make_temp_repo()
        with tmp:
            self._write_json(root / "sources" / "SRC-SYNTH-0001.json", valid_source())
            commit("data: add synthetic source")

            git("checkout", "-b", "use-only")
            fact = valid_fact()
            fact["attribution"] = "NICK-SYNTH-PILOT"
            self._write_json(root / "facts" / "FACT-SYNTH-0001.json", fact)
            commit("data: add synthetic fact")
            git("checkout", "main")
            errors = cc.check_git_range(root, "main", "use-only")
            self.assertEqual(len(errors), 1, errors)
            self.assertIn("'NICK-SYNTH-PILOT'", errors[0])

            # Registering the pseudonym in the same PR is enough.
            git("checkout", "-b", "use-and-register", "use-only")
            self._register_nicknames(root, "NICK-SYNTH-PILOT")
            commit("data: register synthetic pseudonym")
            git("checkout", "main")
            self.assertEqual(cc.check_git_range(root, "main", "use-and-register"), [])

            # Dropping the entry later breaks a record that PR does not touch.
            git("checkout", "-b", "unregister", "use-and-register")
            self._register_nicknames(root)
            commit("data: drop synthetic pseudonym")
            git("checkout", "main")
            errors = cc.check_git_range(root, "use-and-register", "unregister")
            self.assertEqual(len(errors), 1, errors)
            self.assertIn("facts/FACT-SYNTH-0001.json", errors[0])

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

    def test_rejects_impossible_calendar_dates(self) -> None:
        tmp, root = self._make_temp_repo()
        with tmp:
            src = valid_source()
            fact = valid_fact()
            source_path = root / "sources" / "SRC-SYNTH-0001.json"
            fact_path = root / "facts" / "FACT-SYNTH-0001.json"

            for value in ("2005", "2005-02", "2004-02-29"):
                with self.subTest(valid=value):
                    fact["date_referenced"] = value
                    self._write_json(source_path, src)
                    self._write_json(fact_path, fact)
                    self.assertEqual(cc.check_working_tree(root), [])

            for value in ("0000", "2005-13", "2005-00-10", "2005-02-29", "2005-01-32"):
                with self.subTest(invalid=value):
                    fact["date_referenced"] = value
                    self._write_json(fact_path, fact)
                    errors = cc.check_working_tree(root)
                    self.assertEqual(len(errors), 1, errors)
                    self.assertIn("$.date_referenced: not a real calendar date", errors[0])

            self._write_json(fact_path, valid_fact())
            src["retrieved_at"] = "2026-99-99"
            self._write_json(source_path, src)
            errors = cc.check_working_tree(root)
            self.assertEqual(len(errors), 1, errors)
            self.assertIn("$.retrieved_at: not a real calendar date", errors[0])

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
                '  "document_type": "official-log",\n'
                '  "attribution": "Synthetic clerk",\n'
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

            leaked_email = "pr.leak" + "@" + "gmail.com"
            body_path.write_text(filled + f"\nContact {leaked_email}\n", encoding="utf-8")
            pii_errors = "\n".join(cc.check_pr_body(body_path))
            self.assertIn("PII pattern detected (email)", pii_errors)
            self.assertNotIn(leaked_email, pii_errors)


if __name__ == "__main__":
    unittest.main()
