#!/usr/bin/env python3
"""Download a public source OUTSIDE any Git repository, hash it, and print a source JSON skeleton."""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

SRC_ID_RE = re.compile(r"^SRC-[A-Z0-9-]+$")
DEFAULT_CACHE = Path.home() / ".cache" / "efta-index" / "sources"
MAX_DOWNLOAD_BYTES = 200 * 1024 * 1024


def is_inside_git_repo(path: Path) -> bool:
    current = path.resolve()
    for candidate in (current, *current.parents):
        if (candidate / ".git").exists():
            return True
    return False


def validate_url(url: str, allow_loopback_http: bool = False) -> None:
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme == "https" and parsed.netloc:
        return
    if allow_loopback_http and parsed.scheme == "http" and parsed.hostname in {"127.0.0.1", "localhost"}:
        return
    raise ValueError("Only https:// URLs are allowed.")


def fetch_and_hash(
    url: str,
    dest_path: Path,
    *,
    allow_loopback_http: bool = False,
    timeout: int = 30,
    max_bytes: int = MAX_DOWNLOAD_BYTES,
) -> tuple[str, int, str]:
    if max_bytes <= 0:
        raise ValueError("max_bytes must be positive")
    validate_url(url, allow_loopback_http=allow_loopback_http)
    if is_inside_git_repo(dest_path):
        raise ValueError(f"Refusing to write raw source inside a Git repository: {dest_path}")

    dest_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = dest_path.with_suffix(dest_path.suffix + ".part")
    hasher = hashlib.sha256()
    total = 0
    content_type = "application/octet-stream"

    req = urllib.request.Request(url, headers={"User-Agent": "efta-index-fetch/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            final_url = resp.geturl()
            validate_url(final_url, allow_loopback_http=allow_loopback_http)
            content_type = resp.headers.get("Content-Type", content_type).split(";", 1)[0].strip().lower()
            content_length_hdr = resp.headers.get("Content-Length")
            expected_length: int | None = None
            if content_length_hdr is not None:
                try:
                    expected_length = int(content_length_hdr.strip())
                except ValueError:
                    expected_length = None
            first_bytes = b""
            with tmp_path.open("wb") as out:
                while True:
                    chunk = resp.read(65536)
                    if not chunk:
                        break
                    if len(first_bytes) < 5:
                        first_bytes += chunk[: 5 - len(first_bytes)]
                    total += len(chunk)
                    if total > max_bytes:
                        raise ValueError(f"Download exceeds safety cap ({max_bytes} bytes)")
                    hasher.update(chunk)
                    out.write(chunk)
        if total == 0:
            raise ValueError("Downloaded file is empty (0 bytes)")
        if expected_length is not None and total != expected_length:
            raise ValueError(
                f"Incomplete download: received {total} bytes, expected Content-Length {expected_length}"
            )
        expects_pdf = (
            urllib.parse.urlparse(final_url).path.lower().endswith(".pdf")
            or content_type == "application/pdf"
        )
        if expects_pdf and not first_bytes.startswith(b"%PDF-"):
            raise ValueError(
                "Expected a PDF (%PDF- header) but received different content (possible gate/HTML page)"
            )
        os.replace(tmp_path, dest_path)
    except Exception:
        if tmp_path.exists():
            tmp_path.unlink()
        raise

    return hasher.hexdigest(), total, content_type


def build_source_record(
    *,
    source_id: str,
    title: str,
    publisher: str,
    document_ref: str,
    media_kind: str,
    url: str,
    sha256: str,
    size_bytes: int,
    media_type: str,
) -> dict[str, object]:
    return {
        "id": source_id,
        "title": title,
        "publisher": publisher,
        "document_ref": document_ref,
        "media_kind": media_kind,
        "url": url,
        "archive_urls": [],
        "retrieved_at": dt.date.today().isoformat(),
        "sha256": sha256,
        "size_bytes": size_bytes,
        "media_type": media_type,
        "redaction_status": "unknown",
        "status": "unverified",
        "notes": "Update redaction_status, archive_urls, page_count/duration_seconds, and set status to 'active' after manual verification.",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Fetch a public source outside Git and print a source JSON record.")
    parser.add_argument("--id", dest="source_id", required=True, help="Source ID matching SRC-[A-Z0-9-]+")
    parser.add_argument("--url", required=True, help="Public HTTPS URL of the source")
    parser.add_argument("--title", required=True, help="Document title")
    parser.add_argument("--publisher", required=True, help="Publishing agency or court")
    parser.add_argument("--document-ref", default="TBD", help="Official Bates/EFTA/docket reference")
    parser.add_argument(
        "--media-kind",
        default="document",
        choices=["document", "video", "audio", "image", "dataset", "web-record"],
        help="Media category of the primary source",
    )
    parser.add_argument(
        "--max-bytes",
        type=int,
        default=MAX_DOWNLOAD_BYTES,
        help="Maximum download size in bytes (default: 200 MiB)",
    )
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_CACHE, help="Directory OUTSIDE any Git repository")
    args = parser.parse_args(argv)

    if not SRC_ID_RE.match(args.source_id):
        print(f"ERROR: invalid --id '{args.source_id}' (expected SRC-[A-Z0-9-]+)", file=sys.stderr)
        return 1

    suffix = Path(urllib.parse.urlparse(args.url).path).suffix or ".bin"
    dest = args.out_dir / f"{args.source_id}{suffix}"
    try:
        sha256, size_bytes, media_type = fetch_and_hash(args.url, dest, max_bytes=args.max_bytes)
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    record = build_source_record(
        source_id=args.source_id,
        title=args.title,
        publisher=args.publisher,
        document_ref=args.document_ref,
        media_kind=args.media_kind,
        url=args.url,
        sha256=sha256,
        size_bytes=size_bytes,
        media_type=media_type,
    )
    print(f"# Saved raw file outside Git: {dest}", file=sys.stderr)
    print(json.dumps(record, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
