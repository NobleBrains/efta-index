#!/usr/bin/env python3
"""Recompute how far recorded query times lie from local arrival times (stdlib only).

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


def offsets(day: str, arrival: str, query: str, local: str, other: str) -> tuple[int, int]:
    """Return query minus arrival in minutes, reading the query as local time and as `other` time."""
    landed = dt.datetime.fromisoformat(f"{day}T{arrival}").replace(tzinfo=ZoneInfo(local))
    asked = dt.datetime.fromisoformat(f"{day}T{query}")
    as_local, as_other = (asked.replace(tzinfo=ZoneInfo(zone)) - landed for zone in (local, other))
    return round(as_local.total_seconds() / 60), round(as_other.total_seconds() / 60)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Recompute query-to-arrival offsets from an analysis file.")
    parser.add_argument("--analysis", required=True, type=Path, help="Path to analyses/<id>.json")
    parser.add_argument("--local", default="America/St_Thomas", help="Zone of the arrival times")
    parser.add_argument("--other", default="America/New_York", help="Second zone for the query times")
    args = parser.parse_args(argv)
    try:
        pairs = json.loads(args.analysis.read_text(encoding="utf-8"))["metrics"]["pairs"]
        rows = [(p["date"], p["arrival"], p["query"],
                 *offsets(p["date"], p["arrival"], p["query"], args.local, args.other)) for p in pairs]
    except (OSError, ValueError, KeyError, TypeError, ZoneInfoNotFoundError) as exc:
        print(f"error: cannot use {args.analysis}: {exc}", file=sys.stderr)
        return 2
    print(f"date arrival query minutes_as_{args.local} minutes_as_{args.other}")
    for row in rows:
        print(f"{row[0]} {row[1]} {row[2]} {row[3]:+d} {row[4]:+d}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
