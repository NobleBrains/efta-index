#!/usr/bin/env python3
"""Verify locally cached primary source files against sources/*.json metadata (stdlib only)."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import urllib.parse
from pathlib import Path

DEFAULT_CACHE = Path.home() / ".cache" / "efta-index" / "sources"


def sha256_and_size(path: Path) -> tuple[str, int, bytes]:
    hasher = hashlib.sha256()
    total = 0
    head = b""
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(65536)
            if not chunk:
                break
            if len(head) < 5:
                head += chunk[: 5 - len(head)]
            total += len(chunk)
            hasher.update(chunk)
    return hasher.hexdigest(), total, head


def verify_one(record: dict[str, object], local_file: Path) -> list[str]:
    errors: list[str] = []
    source_id = str(record.get("id", local_file.stem))
    if not local_file.is_file():
        return [f"{source_id}: local file not found: {local_file}"]

    actual_sha, actual_size, head = sha256_and_size(local_file)
    expected_sha = record.get("sha256")
    expected_size = record.get("size_bytes")

    if expected_size != actual_size:
        errors.append(
            f"{source_id}: size_bytes mismatch (expected {expected_size}, got {actual_size})"
        )
    if expected_sha != actual_sha:
        errors.append(
            f"{source_id}: sha256 mismatch (expected {expected_sha}, got {actual_sha})"
        )

    url = str(record.get("url", ""))
    media_type = str(record.get("media_type", "")).lower()
    expects_pdf = (
        urllib.parse.urlparse(url).path.lower().endswith(".pdf")
        or media_type == "application/pdf"
    )
    if expects_pdf and not head.startswith(b"%PDF-"):
        errors.append(f"{source_id}: expected %PDF- header but file starts with {head!r}")

    return errors


def find_cached_file(cache_dir: Path, source_id: str) -> Path | None:
    if not cache_dir.is_dir():
        return None
    matches = sorted(
        p for p in cache_dir.glob(f"{source_id}.*") if p.is_file() and p.suffix != ".part"
    )
    return matches[0] if matches else None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify cached source files against sources/*.json.")
    parser.add_argument("--source", type=Path, help="Single source JSON file to verify.")
    parser.add_argument("--file", type=Path, help="Explicit local file (used with --source).")
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parent.parent)
    parser.add_argument("--cache-dir", type=Path, default=DEFAULT_CACHE)
    parser.add_argument("--require-all", action="store_true", help="Fail if a registered source is not cached locally.")
    args = parser.parse_args(argv)

    errors: list[str] = []
    verified = 0
    missing = 0

    if args.source:
        record = json.loads(args.source.read_text(encoding="utf-8"))
        local_file = args.file or find_cached_file(args.cache_dir, str(record["id"]))
        if local_file is None:
            print(f"MISSING: {record['id']} (not found in {args.cache_dir})", file=sys.stderr)
            return 1
        errs = verify_one(record, local_file)
        if errs:
            errors.extend(errs)
        else:
            verified += 1
    else:
        sources_dir = args.repo / "sources"
        for src_path in sorted(sources_dir.glob("*.json")):
            record = json.loads(src_path.read_text(encoding="utf-8"))
            source_id = str(record["id"])
            local_file = find_cached_file(args.cache_dir, source_id)
            if local_file is None:
                missing += 1
                if args.require_all:
                    errors.append(f"{source_id}: missing from cache directory {args.cache_dir}")
                continue
            errs = verify_one(record, local_file)
            if errs:
                errors.extend(errs)
            else:
                verified += 1

    if errors:
        for err in errors:
            print(f"ERROR: {err}", file=sys.stderr)
        print(f"FAILED: {len(errors)} error(s), {verified} verified, {missing} missing.", file=sys.stderr)
        return 1

    print(f"OK: {verified} source(s) verified ({missing} not cached locally).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
