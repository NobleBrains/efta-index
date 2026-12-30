#!/usr/bin/env python3
"""Audit a DOJ EFTA DataSet ZIP archive against its embedded .DAT and .OPT manifests (stdlib only)."""

from __future__ import annotations

import argparse
import json
import sys
import zipfile
from pathlib import Path
from typing import Any


def parse_dat_bates_ids(raw_text: str) -> list[str]:
    lines = [line for line in raw_text.splitlines() if line.strip()]
    if len(lines) <= 1:
        return []
    ids: list[str] = []
    for line in lines[1:]:
        if "\xfe" in line:
            parts = line.split("\xfe")
            if len(parts) >= 2 and parts[1].strip():
                ids.append(parts[1].strip())
        else:
            first = line.split(",", 1)[0].strip().strip('"')
            if first:
                ids.append(first)
    return ids


def parse_opt_bates_ids(raw_text: str) -> list[str]:
    ids: list[str] = []
    for line in raw_text.splitlines():
        if not line.strip():
            continue
        first = line.split(",", 1)[0].strip().strip('"')
        if first:
            ids.append(first)
    return ids


def audit_zip(zip_path: Path) -> dict[str, Any]:
    if not zip_path.is_file():
        raise FileNotFoundError(f"ZIP file not found: {zip_path}")

    with zipfile.ZipFile(zip_path) as zf:
        names = zf.namelist()
        dat_files = sorted(n for n in names if n.lower().endswith(".dat"))
        opt_files = sorted(n for n in names if n.lower().endswith(".opt"))
        pdf_files = sorted(n for n in names if n.lower().endswith(".pdf"))

        if not dat_files or not opt_files:
            raise ValueError("ZIP archive must contain at least one .DAT and one .OPT manifest file")

        dat_text = zf.read(dat_files[0]).decode("utf-8", errors="replace")
        opt_text = zf.read(opt_files[0]).decode("utf-8", errors="replace")

    dat_ids = parse_dat_bates_ids(dat_text)
    opt_ids = parse_opt_bates_ids(opt_text)
    pdf_ids = sorted(Path(p).stem for p in pdf_files)

    dat_set = set(dat_ids)
    opt_set = set(opt_ids)
    pdf_set = set(pdf_ids)

    missing_from_dat = sorted(dat_set - pdf_set)
    missing_from_opt = sorted(opt_set - pdf_set)
    extra_pdfs = sorted(pdf_set - opt_set)
    volume = Path(dat_files[0]).parts[0] if Path(dat_files[0]).parts else "UNKNOWN"

    return {
        "volume": volume,
        "dat_file": dat_files[0],
        "opt_file": opt_files[0],
        "dat_rows": len(dat_ids),
        "opt_rows": len(opt_ids),
        "pdf_files": len(pdf_ids),
        "bates_first": min(opt_ids) if opt_ids else None,
        "bates_last": max(opt_ids) if opt_ids else None,
        "missing_in_zip_from_dat": missing_from_dat,
        "missing_in_zip_from_opt": missing_from_opt,
        "extra_pdfs_not_in_opt": extra_pdfs,
        "missing_count": len(missing_from_opt),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Compare a DOJ EFTA DataSet ZIP's embedded .DAT/.OPT manifests against its PDF entries."
    )
    parser.add_argument("--zip", dest="zip_path", type=Path, required=True, help="Path to local DataSet ZIP (outside Git)")
    args = parser.parse_args(argv)

    try:
        report = audit_zip(args.zip_path.expanduser())
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
