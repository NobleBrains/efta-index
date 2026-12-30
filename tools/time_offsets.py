#!/usr/bin/env python3
"""Recompute how far recorded query times lie from local arrival or departure times (stdlib only).

Reads the pairs in an analysis file's metrics and prints the offset in minutes
under two readings of the query time: as local time and as time in another zone.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


def offsets(day: str, event: str, query: str, local: str, other: str) -> tuple[int, int]:
    """Return query minus arrival or departure in minutes, reading the query as local time and as `other` time."""
    happened = dt.datetime.fromisoformat(f"{day}T{event}").replace(tzinfo=ZoneInfo(local))
    asked = dt.datetime.fromisoformat(f"{day}T{query}")
    as_local, as_other = (asked.replace(tzinfo=ZoneInfo(zone)) - happened for zone in (local, other))
    return round(as_local.total_seconds() / 60), round(as_other.total_seconds() / 60)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Recompute query-to-flight offsets from an analysis file.")
    parser.add_argument("--analysis", required=True, type=Path, help="Path to analyses/<id>.json")
    parser.add_argument("--local", default="America/St_Thomas", help="Zone of the arrival and departure times")
    parser.add_argument("--other", default="America/New_York", help="Second zone for the query times")
    args = parser.parse_args(argv)
    try:
        pairs = json.loads(args.analysis.read_text(encoding="utf-8"))["metrics"]["pairs"]
        rows = []
        for pair in pairs:
            kind = "arrival" if "arrival" in pair else "departure"
            rows.append((pair["date"], kind, pair[kind], pair["query"],
                         *offsets(pair["date"], pair[kind], pair["query"], args.local, args.other)))
    except (OSError, ValueError, KeyError, TypeError, ZoneInfoNotFoundError) as exc:
        print(f"error: cannot use {args.analysis}: {exc}", file=sys.stderr)
        return 2
    print(f"date kind time query minutes_as_{args.local} minutes_as_{args.other}")
    for row in rows:
        print(f"{row[0]} {row[1]} {row[2]} {row[3]} {row[4]:+d} {row[5]:+d}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
