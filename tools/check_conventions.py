#!/usr/bin/env python3
"""Convention, schema, cross-reference, command-safety, and per-commit PII checker (stdlib only)."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import shlex
import subprocess
import sys
from pathlib import Path
from typing import Any

MAX_FILE_BYTES = 256 * 1024

ALLOWED_ROOT_FILES = {
    "README.md",
    "AGENTS.md",
    "POLICY.md",
    "CONTRIBUTING.md",
    "SECURITY.md",
    "LICENSE",
    "LICENSE-DATA",
    ".gitignore",
    ".gitattributes",
}

ALLOWED_ROOT_DIRS = {
    ".github",
    "docs",
    "schemas",
    "sources",
    "analyses",
    "facts",
    "hypotheses",
    "tools",
    "tests",
}

FORBIDDEN_EXTENSIONS = {
    ".pdf",
    ".png",
    ".jpg",
    ".jpeg",
    ".webp",
    ".gif",
    ".bmp",
    ".tiff",
    ".tif",
    ".mp4",
    ".mov",
    ".avi",
    ".mkv",
    ".mp3",
    ".wav",
    ".zip",
    ".tar",
    ".tgz",
    ".gz",
    ".bz2",
    ".xz",
    ".7z",
    ".rar",
    ".db",
    ".sqlite",
    ".sqlite3",
    ".parquet",
}

SCHEMA_DIRS = {
    "sources": "source.schema.json",
    "analyses": "analysis.schema.json",
    "facts": "fact.schema.json",
    "hypotheses": "hypothesis.schema.json",
}

ALLOWED_EXACT_NAMES = {
    ".gitignore",
    ".gitattributes",
    ".gitkeep",
    "CODEOWNERS",
    "LICENSE",
    "LICENSE-DATA",
}

ALLOWED_FILE_EXTENSIONS = {
    ".md",
    ".json",
    ".py",
    ".yml",
    ".yaml",
    ".txt",
}

EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@([A-Za-z0-9.-]+\.[A-Za-z]{2,})\b")
SSN_RE = re.compile(r"\b(?!000|666|9\d\d)\d{3}-(?!00)\d{2}-(?!0000)\d{4}\b")
PHONE_RE = re.compile(
    r"(?<!\w)(?:\+1[-.\s]?)?(?:\(\d{3}\)|\d{3})[-.\s]\d{3}[-.\s]\d{4}(?!\w)"
)
ALLOWED_EMAIL_DOMAINS = {
    "example.com",
    "example.org",
    "example.net",
    "users.noreply.github.com",
}
ALLOWED_COMMIT_EMAIL_SUFFIXES = (
    "@users.noreply.github.com",
)
ALLOWED_COMMIT_EMAIL_EXACT = {
    "noreply" + "@" + "github.com",
}

PLACEHOLDER_RE = re.compile(r"<[A-Z][A-Z0-9_ -]{2,}>|\bTBD\b|\bTODO\b|\bFIXME\b")
ALLOWED_NAMES_PATH = "schemas/allowed_names.json"
NICKNAME_RE = re.compile(r"(?<![A-Za-z0-9-])NICK-[A-Z0-9]+(?:-[A-Z0-9]+)*")
SHELL_META_RE = re.compile(r"[;|&`><\r\n]|\$\(|\$\{")

CONVENTIONAL_COMMIT_RE = re.compile(
    r"^(feat|fix|data|tool|docs|test|chore|revert)(\([a-z0-9_-]+\))?!?: .+"
)

REQUIRED_PR_BODY_MARKERS = [
    "### What",
    "### Evidence / Rationale",
    "### Tested",
    "Depends on:",
    "Fixes:",
    "AI-assisted:",
]


def run_git(repo: Path, args: list[str], binary: bool = False) -> bytes | str:
    result = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        check=True,
    )
    return result.stdout if binary else result.stdout.decode("utf-8", errors="replace")


def validate_value(value: Any, schema: dict[str, Any], path: str = "$") -> list[str]:
    errors: list[str] = []
    expected_type = schema.get("type")
    if expected_type is not None:
        if expected_type == "object" and not isinstance(value, dict):
            return [f"{path}: expected object, got {type(value).__name__}"]
        if expected_type == "array" and not isinstance(value, list):
            return [f"{path}: expected array, got {type(value).__name__}"]
        if expected_type == "string" and not isinstance(value, str):
            return [f"{path}: expected string, got {type(value).__name__}"]
        if expected_type == "integer" and (
            not isinstance(value, int) or isinstance(value, bool)
        ):
            return [f"{path}: expected integer, got {type(value).__name__}"]
        if expected_type == "number" and (
            not isinstance(value, (int, float)) or isinstance(value, bool)
        ):
            return [f"{path}: expected number, got {type(value).__name__}"]
        if expected_type == "boolean" and not isinstance(value, bool):
            return [f"{path}: expected boolean, got {type(value).__name__}"]

    if "const" in schema and value != schema["const"]:
        errors.append(f"{path}: must equal {schema['const']!r}")
    if "enum" in schema and value not in schema["enum"]:
        errors.append(f"{path}: must be one of {schema['enum']!r}")

    if isinstance(value, str):
        if "minLength" in schema and len(value) < schema["minLength"]:
            errors.append(f"{path}: length {len(value)} < minLength {schema['minLength']}")
        if "maxLength" in schema and len(value) > schema["maxLength"]:
            errors.append(f"{path}: length {len(value)} > maxLength {schema['maxLength']}")
        if "pattern" in schema and re.search(schema["pattern"], value) is None:
            errors.append(f"{path}: does not match pattern {schema['pattern']!r}")

    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if "minimum" in schema and value < schema["minimum"]:
            errors.append(f"{path}: value {value} < minimum {schema['minimum']}")

    if isinstance(value, list):
        if "minItems" in schema and len(value) < schema["minItems"]:
            errors.append(f"{path}: item count {len(value)} < minItems {schema['minItems']}")
        if schema.get("uniqueItems"):
            seen: list[Any] = []
            for item in value:
                if item in seen:
                    errors.append(f"{path}: items must be unique")
                    break
                seen.append(item)
        item_schema = schema.get("items")
        if isinstance(item_schema, dict):
            for idx, item in enumerate(value):
                errors.extend(validate_value(item, item_schema, f"{path}[{idx}]"))

    if isinstance(value, dict):
        for req in schema.get("required", []):
            if req not in value:
                errors.append(f"{path}: missing required field '{req}'")
        properties = schema.get("properties", {})
        if schema.get("additionalProperties") is False:
            for key in value:
                if key not in properties:
                    errors.append(f"{path}: unexpected field '{key}'")
        for key, prop_schema in properties.items():
            if key in value:
                errors.extend(validate_value(value[key], prop_schema, f"{path}.{key}"))

    return errors


def is_calendar_date(value: str) -> bool:
    """Accept YYYY, YYYY-MM, or YYYY-MM-DD only if the date exists."""
    parts = [int(part) for part in value.split("-")]
    try:
        dt.date(*parts, *[1] * (3 - len(parts)))
    except ValueError:
        return False
    return True


def load_schemas(repo: Path) -> dict[str, dict[str, Any]]:
    schemas: dict[str, dict[str, Any]] = {}
    for folder, filename in SCHEMA_DIRS.items():
        schema_path = repo / "schemas" / filename
        schemas[folder] = json.loads(schema_path.read_text(encoding="utf-8"))
    allowed_names_schema = repo / "schemas" / "allowed_names.schema.json"
    if allowed_names_schema.is_file():
        schemas["allowed_names"] = json.loads(allowed_names_schema.read_text(encoding="utf-8"))
    return schemas


def _iter_json_strings(value: Any):
    if isinstance(value, str):
        yield value
    elif isinstance(value, list):
        for item in value:
            yield from _iter_json_strings(item)
    elif isinstance(value, dict):
        for key, item in value.items():
            if isinstance(key, str):
                yield key
            yield from _iter_json_strings(item)


def _iter_json_string_paths(value: Any, path: str = "$"):
    if isinstance(value, str):
        yield path, value
    elif isinstance(value, list):
        for idx, item in enumerate(value):
            yield from _iter_json_string_paths(item, f"{path}[{idx}]")
    elif isinstance(value, dict):
        for key, item in value.items():
            yield from _iter_json_string_paths(item, f"{path}.{key}")


def _scan_text_lines(rel_path: str, text: str, label_suffix: str = "") -> list[str]:
    errors: list[str] = []
    for line_no, line in enumerate(text.splitlines(), start=1):
        for match in EMAIL_RE.finditer(line):
            full_email = match.group(0).lower()
            domain = match.group(1).lower()
            if domain not in ALLOWED_EMAIL_DOMAINS and full_email not in ALLOWED_COMMIT_EMAIL_EXACT:
                errors.append(
                    f"{rel_path}:{line_no}: PII pattern detected (email{label_suffix}) — value redacted"
                )
                break
        if SSN_RE.search(line):
            errors.append(
                f"{rel_path}:{line_no}: PII pattern detected (us-ssn{label_suffix}) — value redacted"
            )
        if PHONE_RE.search(line):
            errors.append(
                f"{rel_path}:{line_no}: PII pattern detected (phone{label_suffix}) — value redacted"
            )
    return errors


def scan_pii(rel_path: str, text: str) -> list[str]:
    errors = _scan_text_lines(rel_path, text)
    if Path(rel_path).suffix.lower() == ".json":
        try:
            parsed = json.loads(text)
        except json.JSONDecodeError:
            return errors
        seen = set(errors)
        for s in _iter_json_strings(parsed):
            for err in _scan_text_lines(rel_path, s, label_suffix="/json-decoded"):
                base_err = err.replace("/json-decoded", "")
                if base_err not in seen and err not in seen:
                    errors.append(err)
                    seen.add(err)
    return errors


def check_file_content_safety(rel_path: str, raw: bytes) -> tuple[list[str], str | None]:
    errors: list[str] = []
    if raw.startswith(b"%PDF-"):
        errors.append(f"{rel_path}: PDF file content detected (disallowed even when renamed)")
        return errors, None
    if b"\x00" in raw:
        errors.append(f"{rel_path}: binary/NUL byte detected (only UTF-8 text files allowed)")
        return errors, None
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        errors.append(f"{rel_path}: invalid UTF-8 encoding (only UTF-8 text files allowed)")
        return errors, None
    return errors, text


def check_path_policy(rel_path: str, size_bytes: int) -> list[str]:
    errors: list[str] = []
    parts = Path(rel_path).parts
    if not parts:
        return errors
    top = parts[0]
    name = parts[-1]
    if len(parts) == 1:
        if top not in ALLOWED_ROOT_FILES:
            errors.append(f"{rel_path}: disallowed root file")
    else:
        if top not in ALLOWED_ROOT_DIRS:
            errors.append(f"{rel_path}: disallowed top-level directory '{top}'")
    lower = rel_path.lower()
    matched_forbidden = False
    for ext in FORBIDDEN_EXTENSIONS:
        if lower.endswith(ext):
            errors.append(f"{rel_path}: forbidden raw/media/binary file extension '{ext}'")
            matched_forbidden = True
            break
    if not matched_forbidden and name not in ALLOWED_EXACT_NAMES:
        suffix = Path(name).suffix.lower()
        if suffix not in ALLOWED_FILE_EXTENSIONS:
            errors.append(f"{rel_path}: disallowed file extension '{suffix or '(none)'}'")
    if size_bytes > MAX_FILE_BYTES:
        errors.append(f"{rel_path}: file size {size_bytes} bytes exceeds limit {MAX_FILE_BYTES}")
    return errors


def check_reproduction_command(rel_path: str, cmd: str, all_paths: set[str]) -> list[str]:
    errors: list[str] = []
    if SHELL_META_RE.search(cmd):
        return [f"{rel_path}: reproduction_command must not contain shell metacharacters or newlines"]
    try:
        argv = shlex.split(cmd)
    except ValueError as exc:
        return [f"{rel_path}: reproduction_command could not be parsed ({exc})"]
    if len(argv) < 3 or argv[0] != "python3" or argv[1] != "-I":
        return [f"{rel_path}: reproduction_command must invoke 'python3 -I tools/<script>.py ...'"]
    script = argv[2]
    if not re.fullmatch(r"tools/[A-Za-z0-9_/-]+\.py", script) or ".." in Path(script).parts:
        return [f"{rel_path}: reproduction_command script must be a tool inside tools/*.py"]
    if script not in all_paths:
        errors.append(f"{rel_path}: reproduction_command references missing tool '{script}'")
    return errors


def check_record_and_load(
    rel_path: str,
    raw: bytes,
    schemas: dict[str, dict[str, Any]],
) -> tuple[list[str], str | None, dict[str, Any] | None]:
    errors: list[str] = []
    if rel_path == ALLOWED_NAMES_PATH and "allowed_names" in schemas:
        try:
            data = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            return [f"{rel_path}: invalid JSON ({exc})"], None, None
        for err in validate_value(data, schemas["allowed_names"]):
            errors.append(f"{rel_path}: schema error: {err}")
        if isinstance(data, dict):
            seen_nicks: set[str] = set()
            for entry in data.get("recurring_nicknames", []):
                if isinstance(entry, dict) and isinstance(entry.get("nickname"), str):
                    nick = entry["nickname"]
                    if nick in seen_nicks:
                        errors.append(f"{rel_path}: duplicate recurring nickname '{nick}'")
                    seen_nicks.add(nick)
        return errors, None, None

    parts = Path(rel_path).parts
    if len(parts) < 2 or parts[0] not in SCHEMA_DIRS:
        return errors, None, None
    folder = parts[0]
    name = parts[-1]
    if name == ".gitkeep":
        return errors, None, None
    if len(parts) != 2 or not name.endswith(".json"):
        errors.append(f"{rel_path}: records in '{folder}/' must be flat '<id>.json' files")
        return errors, None, None
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        errors.append(f"{rel_path}: invalid JSON ({exc})")
        return errors, None, None
    schema_errors = validate_value(data, schemas[folder])
    for err in schema_errors:
        errors.append(f"{rel_path}: schema error: {err}")
    if isinstance(data, dict):
        for field in ("retrieved_at", "date_referenced"):
            value = data.get(field)
            # Malformed values are already reported as schema errors.
            if isinstance(value, str) and re.fullmatch(r"[0-9]{4}(-[0-9]{2}){0,2}", value) and not is_calendar_date(value):
                errors.append(f"{rel_path}: $.{field}: not a real calendar date")
        if isinstance(data.get("id"), str):
            expected_stem = Path(name).stem
            if data["id"] != expected_stem:
                errors.append(f"{rel_path}: id '{data['id']}' does not match filename stem '{expected_stem}'")
        for field_path, text_val in _iter_json_string_paths(data):
            if PLACEHOLDER_RE.search(text_val):
                errors.append(f"{rel_path}: unfilled placeholder detected at {field_path}")
        if folder == "sources" and data.get("status") == "replaced":
            archive_urls = data.get("archive_urls") or []
            reason = data.get("replacement_reason")
            if reason is None:
                errors.append(f"{rel_path}: replacement_reason is required when status is 'replaced'")
            if archive_urls and reason in (None, "victim-or-pii-redaction", "unknown"):
                errors.append(
                    f"{rel_path}: archive_urls must be empty on replaced sources unless replacement_reason "
                    "is explicitly verified as 'other-redaction' or 'technical-reupload'"
                )
    return errors, folder, data if isinstance(data, dict) else None


def registered_nicknames(raw: bytes) -> set[str]:
    """Read registered pseudonyms; malformed registries are reported by check_record_and_load."""
    try:
        entries = json.loads(raw.decode("utf-8"))["recurring_nicknames"]
        return {entry["nickname"] for entry in entries}
    except (UnicodeDecodeError, json.JSONDecodeError, KeyError, TypeError):
        return set()


def check_nicknames(rel_path: str, data: dict[str, Any], registered: set[str]) -> list[str]:
    """POLICY.md section 2: pseudonyms used in records must be registered."""
    used = {nick for text in _iter_json_strings(data) for nick in NICKNAME_RE.findall(text)}
    return [
        f"{rel_path}: pseudonym '{nick}' is not registered in {ALLOWED_NAMES_PATH}"
        for nick in sorted(used - registered)
    ]


def check_cross_refs(
    all_paths: set[str],
    records_to_check: list[tuple[str, str, dict[str, Any]]],
    all_sources: list[tuple[str, dict[str, Any]]] | None = None,
) -> list[str]:
    errors: list[str] = []
    source_ids = {
        Path(p).stem for p in all_paths if p.startswith("sources/") and p.endswith(".json") and len(Path(p).parts) == 2
    }
    analysis_ids = {
        Path(p).stem for p in all_paths if p.startswith("analyses/") and p.endswith(".json") and len(Path(p).parts) == 2
    }
    fact_ids = {
        Path(p).stem for p in all_paths if p.startswith("facts/") and p.endswith(".json") and len(Path(p).parts) == 2
    }
    hypothesis_ids = {
        Path(p).stem for p in all_paths if p.startswith("hypotheses/") and p.endswith(".json") and len(Path(p).parts) == 2
    }

    if all_sources is not None:
        nick_owners: dict[str, str] = {}
        for rel_path, src in all_sources:
            nick = src.get("nickname")
            if isinstance(nick, str):
                if nick in nick_owners:
                    errors.append(f"{rel_path}: duplicate source nickname '{nick}' (already used by {nick_owners[nick]})")
                else:
                    nick_owners[nick] = rel_path

    for rel_path, folder, data in records_to_check:
        if folder == "facts":
            src_id = data.get("source_id")
            if isinstance(src_id, str) and src_id not in source_ids:
                errors.append(f"{rel_path}: missing referenced source 'sources/{src_id}.json'")
            ana_id = data.get("analysis_id")
            if isinstance(ana_id, str) and ana_id not in analysis_ids:
                errors.append(f"{rel_path}: missing referenced analysis 'analyses/{ana_id}.json'")
        elif folder == "analyses":
            for src_id in data.get("source_ids", []):
                if isinstance(src_id, str) and src_id not in source_ids:
                    errors.append(f"{rel_path}: missing referenced source 'sources/{src_id}.json'")
            for fact_id in data.get("derived_fact_ids", []):
                if isinstance(fact_id, str) and fact_id not in fact_ids:
                    errors.append(f"{rel_path}: missing referenced fact 'facts/{fact_id}.json' (in derived_fact_ids)")
            for hyp_id in data.get("related_hypothesis_ids", []):
                if isinstance(hyp_id, str) and hyp_id not in hypothesis_ids:
                    errors.append(
                        f"{rel_path}: missing referenced hypothesis 'hypotheses/{hyp_id}.json' (in related_hypothesis_ids)"
                    )
            for tool_path in data.get("tool_paths", []):
                if isinstance(tool_path, str) and tool_path not in all_paths:
                    errors.append(f"{rel_path}: missing referenced tool '{tool_path}'")
            cmd = data.get("reproduction_command")
            if isinstance(cmd, str):
                errors.extend(check_reproduction_command(rel_path, cmd, all_paths))
        elif folder == "hypotheses":
            for key in ("supporting_fact_ids", "contradicting_fact_ids"):
                refs = data.get(key, [])
                if isinstance(refs, list):
                    for fact_id in refs:
                        if isinstance(fact_id, str) and fact_id not in fact_ids:
                            errors.append(f"{rel_path}: missing referenced fact 'facts/{fact_id}.json' (in {key})")
            for key in ("supporting_analysis_ids", "contradicting_analysis_ids"):
                refs = data.get(key, [])
                if isinstance(refs, list):
                    for ana_id in refs:
                        if isinstance(ana_id, str) and ana_id not in analysis_ids:
                            errors.append(f"{rel_path}: missing referenced analysis 'analyses/{ana_id}.json' (in {key})")
    return errors


def check_replaced_source_facts(
    sources: dict[str, dict[str, Any]],
    facts: list[tuple[str, dict[str, Any]]],
) -> list[str]:
    """POLICY.md section 3: facts citing a replaced source must be marked needs-recheck."""
    errors: list[str] = []
    for rel_path, fact in facts:
        src_id = fact.get("source_id")
        source = sources.get(src_id) if isinstance(src_id, str) else None
        if source and source.get("status") == "replaced" and fact.get("status") != "needs-recheck":
            errors.append(f"{rel_path}: status must be 'needs-recheck' because source '{src_id}' is replaced")
    return errors


def _load_json_object(repo: Path, ref: str, rel_path: str) -> dict[str, Any] | None:
    raw = run_git(repo, ["show", f"{ref}:{rel_path}"], binary=True)
    assert isinstance(raw, bytes)
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None
    return data if isinstance(data, dict) else None


def _check_replaced_sources_in_range(
    repo: Path,
    head: str,
    all_paths: set[str],
    records: list[tuple[str, str, dict[str, Any]]],
) -> list[str]:
    """Check changed records, plus the unchanged facts or sources they relate to at head."""
    sources = {Path(rel).stem: data for rel, folder, data in records if folder == "sources"}
    facts = [(rel, data) for rel, folder, data in records if folder == "facts"]
    if any(source.get("status") == "replaced" for source in sources.values()):
        changed = {rel for rel, _ in facts}
        for rel in sorted(all_paths - changed):
            if rel.startswith("facts/") and rel.endswith(".json"):
                fact = _load_json_object(repo, head, rel)
                if fact is not None:
                    facts.append((rel, fact))
    for _, fact in facts:
        src_id = fact.get("source_id")
        if isinstance(src_id, str) and src_id not in sources and f"sources/{src_id}.json" in all_paths:
            sources[src_id] = _load_json_object(repo, head, f"sources/{src_id}.json") or {}
    return check_replaced_source_facts(sources, facts)


def _is_allowed_commit_email(email: str) -> bool:
    lower = email.strip().lower()
    if lower in ALLOWED_COMMIT_EMAIL_EXACT:
        return True
    return any(lower.endswith(suffix) for suffix in ALLOWED_COMMIT_EMAIL_SUFFIXES)


def check_commits(repo: Path, base: str, head: str, *, check_subjects: bool = True) -> list[str]:
    errors: list[str] = []
    if check_subjects:
        output = run_git(repo, ["log", "--no-merges", "--format=%H %s", f"{base}..{head}"])
        assert isinstance(output, str)
        for line in output.splitlines():
            if not line.strip():
                continue
            sha, subject = line.split(" ", 1)
            if not CONVENTIONAL_COMMIT_RE.match(subject):
                errors.append(f"commit {sha[:8]}: subject does not follow Conventional Commits: '{subject}'")

    rev_out = run_git(repo, ["rev-list", f"{base}..{head}"])
    assert isinstance(rev_out, str)
    for sha in [line.strip() for line in rev_out.splitlines() if line.strip()]:
        meta = run_git(repo, ["show", "-s", "--format=%ae%x00%ce%x00%B", sha])
        assert isinstance(meta, str)
        parts = meta.split("\x00", 2)
        if len(parts) == 3:
            author_email, committer_email, msg = parts
            if not _is_allowed_commit_email(author_email):
                errors.append(
                    f"commit {sha[:8]}: author email is not a GitHub noreply address — value redacted"
                )
            if not _is_allowed_commit_email(committer_email):
                errors.append(
                    f"commit {sha[:8]}: committer email is not a GitHub noreply address — value redacted"
                )
            errors.extend(scan_pii(f"commit:{sha[:8]}:message", msg))

        diff_raw = run_git(
            repo,
            ["diff-tree", "--no-commit-id", "--name-status", "-r", "-m", "--first-parent", "-z", sha],
            binary=True,
        )
        assert isinstance(diff_raw, bytes)
        tokens = [t.decode("utf-8", errors="surrogateescape") for t in diff_raw.split(b"\x00") if t]
        idx = 0
        while idx < len(tokens):
            status = tokens[idx]
            idx += 1
            if status.startswith(("R", "C")):
                idx += 1
                rel = tokens[idx]
                idx += 1
            else:
                rel = tokens[idx]
                idx += 1
            if status == "D":
                continue
            blob_info = run_git(repo, ["ls-tree", sha, "--", rel], binary=True)
            assert isinstance(blob_info, bytes)
            if blob_info.startswith(b"120000 "):
                errors.append(f"commit {sha[:8]}:{rel}: symlinks are disallowed")
                continue
            raw = run_git(repo, ["show", f"{sha}:{rel}"], binary=True)
            assert isinstance(raw, bytes)
            safety_errs, text = check_file_content_safety(f"commit {sha[:8]}:{rel}", raw)
            errors.extend(safety_errs)
            if text is not None:
                errors.extend(scan_pii(f"commit {sha[:8]}:{rel}", text))

    return errors


def _strip_html_comments(text: str) -> str:
    return re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL).strip()


def _extract_section(body: str, heading: str) -> str | None:
    pattern = re.compile(rf"^{re.escape(heading)}\s*$(.*?)(?=^### |\Z)", re.MULTILINE | re.DOTALL)
    match = pattern.search(body)
    if not match:
        return None
    return _strip_html_comments(match.group(1))


def check_pr_body(pr_body_file: Path) -> list[str]:
    errors: list[str] = []
    body = pr_body_file.read_text(encoding="utf-8")
    for marker in REQUIRED_PR_BODY_MARKERS:
        if marker not in body:
            errors.append(f"PR body: missing required section/field '{marker}'")
    for heading in ("### What", "### Evidence / Rationale", "### Tested"):
        content = _extract_section(body, heading)
        if content is not None and not content:
            errors.append(f"PR body: section '{heading}' must not be empty")
    body_no_comments = _strip_html_comments(body)
    ai_match = re.search(r"AI-assisted:\s*(yes|no)\b", body_no_comments, re.IGNORECASE)
    if not ai_match:
        errors.append("PR body: 'AI-assisted:' must explicitly state 'yes' or 'no'")
    errors.extend(scan_pii("PR_BODY", body))
    return errors


def collect_working_tree_files(repo: Path) -> list[str]:
    tracked = run_git(repo, ["ls-files", "-z"], binary=True)
    untracked = run_git(repo, ["ls-files", "--others", "--exclude-standard", "-z"], binary=True)
    assert isinstance(tracked, bytes) and isinstance(untracked, bytes)
    paths: set[str] = set()
    for blob in (tracked, untracked):
        for entry in blob.split(b"\x00"):
            if entry:
                rel = entry.decode("utf-8", errors="surrogateescape")
                full = repo / rel
                if full.is_symlink() or full.is_file():
                    paths.add(rel)
    return sorted(paths)


def check_working_tree(repo: Path) -> list[str]:
    schemas = load_schemas(repo)
    files = collect_working_tree_files(repo)
    all_paths = set(files)
    errors: list[str] = []
    records: list[tuple[str, str, dict[str, Any]]] = []
    all_sources: list[tuple[str, dict[str, Any]]] = []
    names_path = repo / ALLOWED_NAMES_PATH
    nicknames = registered_nicknames(names_path.read_bytes()) if names_path.is_file() else set()
    for rel in files:
        full = repo / rel
        if full.is_symlink():
            errors.append(f"{rel}: symlinks are disallowed")
            continue
        raw = full.read_bytes()
        errors.extend(check_path_policy(rel, len(raw)))
        content_errors, text = check_file_content_safety(rel, raw)
        errors.extend(content_errors)
        if text is None:
            continue
        rec_errors, folder, data = check_record_and_load(rel, raw, schemas)
        errors.extend(rec_errors)
        if folder and data is not None:
            records.append((rel, folder, data))
            errors.extend(check_nicknames(rel, data, nicknames))
            if folder == "sources":
                all_sources.append((rel, data))
        errors.extend(scan_pii(rel, text))
    errors.extend(check_cross_refs(all_paths, records, all_sources=all_sources))
    errors.extend(
        check_replaced_source_facts(
            {Path(rel).stem: data for rel, data in all_sources},
            [(rel, data) for rel, folder, data in records if folder == "facts"],
        )
    )
    return errors


def check_git_range(repo: Path, base: str, head: str, check_commit_msgs: bool = False) -> list[str]:
    """Validate changes between base and head purely via git object reads (never checks out head)."""
    schemas = load_schemas(repo)
    merge_base_raw = run_git(repo, ["merge-base", base, head])
    assert isinstance(merge_base_raw, str)
    merge_base = merge_base_raw.strip()
    changed_raw = run_git(repo, ["diff", "--name-status", "-z", merge_base, head], binary=True)
    tree_raw = run_git(repo, ["ls-tree", "-r", "-z", head], binary=True)
    assert isinstance(changed_raw, bytes) and isinstance(tree_raw, bytes)
    all_paths: set[str] = set()
    symlink_paths: set[str] = set()
    for entry in tree_raw.split(b"\x00"):
        if not entry:
            continue
        meta, path_b = entry.split(b"\t", 1)
        rel = path_b.decode("utf-8", errors="surrogateescape")
        all_paths.add(rel)
        if meta.split(b" ", 1)[0] == b"120000":
            symlink_paths.add(rel)

    tokens = [t.decode("utf-8", errors="surrogateescape") for t in changed_raw.split(b"\x00") if t]
    changed_files: list[str] = []
    ref_target_deleted = False
    source_changed = False
    ref_target_prefixes = ("sources/", "analyses/", "facts/", "hypotheses/", "tools/")
    idx = 0
    while idx < len(tokens):
        status = tokens[idx]
        idx += 1
        if status.startswith(("R", "C")):
            old_path = tokens[idx]
            new_path = tokens[idx + 1]
            idx += 2
            changed_files.append(new_path)
            if new_path.startswith("sources/"):
                source_changed = True
            if status.startswith("R") and old_path.startswith(ref_target_prefixes):
                ref_target_deleted = True
        else:
            path = tokens[idx]
            idx += 1
            if path.startswith("sources/"):
                source_changed = True
            if status == "D":
                if path.startswith(ref_target_prefixes):
                    ref_target_deleted = True
            else:
                changed_files.append(path)

    errors: list[str] = []
    records_to_check: list[tuple[str, str, dict[str, Any]]] = []
    checked_set: set[str] = set()

    nicknames: set[str] = set()
    if ALLOWED_NAMES_PATH in all_paths:
        names_raw = run_git(repo, ["show", f"{head}:{ALLOWED_NAMES_PATH}"], binary=True)
        assert isinstance(names_raw, bytes)
        nicknames = registered_nicknames(names_raw)
    if ALLOWED_NAMES_PATH in tokens:
        # A registry change can orphan pseudonyms in records this range does not touch.
        for rel in sorted(all_paths - set(changed_files)):
            if rel.startswith(tuple(f"{folder}/" for folder in SCHEMA_DIRS)) and rel.endswith(".json"):
                raw = run_git(repo, ["show", f"{head}:{rel}"], binary=True)
                assert isinstance(raw, bytes)
                try:
                    data = json.loads(raw.decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError):
                    continue
                if isinstance(data, dict):
                    errors.extend(check_nicknames(rel, data, nicknames))

    for rel in sorted(set(changed_files)):
        if rel in symlink_paths:
            errors.append(f"{rel}: symlinks are disallowed")
            continue
        raw = run_git(repo, ["show", f"{head}:{rel}"], binary=True)
        assert isinstance(raw, bytes)
        errors.extend(check_path_policy(rel, len(raw)))
        content_errors, text = check_file_content_safety(rel, raw)
        errors.extend(content_errors)
        if text is None:
            continue
        rec_errors, folder, data = check_record_and_load(rel, raw, schemas)
        errors.extend(rec_errors)
        if folder and data is not None:
            records_to_check.append((rel, folder, data))
            checked_set.add(rel)
            errors.extend(check_nicknames(rel, data, nicknames))
        errors.extend(scan_pii(rel, text))

    errors.extend(_check_replaced_sources_in_range(repo, head, all_paths, records_to_check))

    all_sources: list[tuple[str, dict[str, Any]]] | None = None
    if source_changed:
        all_sources = []
        for rel in sorted(all_paths):
            if rel.startswith("sources/") and rel.endswith(".json") and len(Path(rel).parts) == 2:
                raw = run_git(repo, ["show", f"{head}:{rel}"], binary=True)
                assert isinstance(raw, bytes)
                try:
                    src_data = json.loads(raw.decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError):
                    continue
                if isinstance(src_data, dict):
                    all_sources.append((rel, src_data))

    if ref_target_deleted:
        for rel in sorted(all_paths):
            if rel in checked_set:
                continue
            if rel.startswith(("analyses/", "facts/", "hypotheses/")) and rel.endswith(".json"):
                raw = run_git(repo, ["show", f"{head}:{rel}"], binary=True)
                assert isinstance(raw, bytes)
                try:
                    data = json.loads(raw.decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError):
                    continue
                if isinstance(data, dict):
                    folder = rel.split("/", 1)[0]
                    records_to_check.append((rel, folder, data))

    errors.extend(check_cross_refs(all_paths, records_to_check, all_sources=all_sources))
    errors.extend(check_commits(repo, merge_base, head, check_subjects=check_commit_msgs))
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check repository conventions, schemas, cross-refs, and PII.")
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parent.parent)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--working-tree", action="store_true", help="Check all tracked and non-ignored files in the working tree.")
    mode.add_argument("--base", help="Base git ref (used with --head; reads git objects without checkout).")
    parser.add_argument("--head", help="Head git ref (used with --base).")
    parser.add_argument("--check-commits", action="store_true", help="Also verify Conventional Commit subjects in base..head.")
    parser.add_argument("--pr-body-file", type=Path, help="Optional file containing PR body markdown to check.")
    args = parser.parse_args(argv)

    errors: list[str] = []
    if args.working_tree:
        errors.extend(check_working_tree(args.repo.resolve()))
    else:
        if not args.head:
            parser.error("--head is required when --base is specified")
        errors.extend(check_git_range(args.repo.resolve(), args.base, args.head, check_commit_msgs=args.check_commits))

    if args.pr_body_file:
        errors.extend(check_pr_body(args.pr_body_file))

    if errors:
        for err in errors:
            print(f"ERROR: {err}", file=sys.stderr)
        print(f"FAILED: {len(errors)} convention error(s) found.", file=sys.stderr)
        return 1

    print("OK: all convention checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
