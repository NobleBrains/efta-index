#!/usr/bin/env python3
"""List airport codes and same-day site queries from CBP 'PQH API/HIT DATA' printouts (stdlib only).

Reads locally extracted text, never a PDF. Only allowlisted fields are printed: page, date, time,
carrier and flight or tail number, airport codes, direction, and site code. Names, dates of birth,
and document numbers on the page are never part of the output.
"""

from __future__ import annotations

import argparse
import collections
import re
import sys
from pathlib import Path

PAGE_MARKER_RE = re.compile(r"^=== PAGE (\d+)[^\S\n]*$", re.MULTILINE)
RECORD_PAGE_RE = re.compile(r"PQ[HM]\s+API/HIT\s+DATA")
# MMDDYY followed by HHMM. The date of birth is followed by the query date, never by four digits only.
QUERY_RE = re.compile(r"(?<![\d/])(0[1-9]|1[0-2])(0[1-9]|[12]\d|3[01])(\d{2})\s+([01]\d|2[0-3])([0-5]\d)(?!\d)")
SITE_RE = re.compile(r"\bA\d{3}(?=\s*-)")
FIELD_LABELS = {
    "INDICATOR": "indicator",
    "CARRIER CODE": "carrier",
    "FLT/VES NUMBER": "flight",
    "ARRIVAL LOCATION": "arrival",
    "DEPARTURE LOCATION": "departure",
    "TRANSMITTED BY": "transmitter",
    "INBOUND/OUTBOUND": "direction",
}
GENERAL_AVIATION = "GA"


def split_pages(text: str) -> list[tuple[int, str]]:
    """Split on '=== PAGE n' lines, or on form feeds (pdftotext) when there are none."""
    parts = PAGE_MARKER_RE.split(text)
    if len(parts) > 1:
        return [(int(num), body) for num, body in zip(parts[1::2], parts[2::2])]
    return [(num, body) for num, body in enumerate(text.split("\f"), start=1)]


def read_fields(body: str) -> dict[str, str] | None:
    """Pair labels with ': value' lines. Return None when their counts differ, instead of guessing."""
    fields: dict[str, str] = {}
    waiting: list[str] = []
    values: list[str] = []
    for raw_line in body.splitlines():
        line = raw_line.strip()
        label = next((lab for lab in FIELD_LABELS if line.startswith(lab)), None)
        if label:
            rest = line[len(label) :].strip()
            if rest.startswith(":") and rest[1:].strip():
                fields[FIELD_LABELS[label]] = rest[1:].strip()
            else:
                waiting.append(FIELD_LABELS[label])
        elif line.startswith(":"):
            values.append(line[1:].strip())
    if len(waiting) != len(values):
        return None
    fields.update(zip(waiting, values))
    return fields


def airport_code(value: str) -> str:
    """Return the three-character code; the text layer may read a leading 'I' as '1'."""
    code = value.split(" ", 1)[0].upper()
    return "I" + code[1:] if re.fullmatch(r"1[A-Z]{2}", code) else code


def parse_record(page: int, body: str) -> dict[str, object] | None:
    """Parse one printout page. Return None for other pages, or a record with 'skipped' set."""
    if not RECORD_PAGE_RE.search(body):
        return None
    dates = QUERY_RE.findall(body.split("Key:", 1)[0])
    if len(dates) != 1:
        return {"page": page, "skipped": f"{len(dates)} query dates"}
    month, day, year, hour, minute = dates[0]
    century = "19" if int(year) > 50 else "20"
    record: dict[str, object] = {
        "page": page,
        "date": f"{century}{year}-{month}-{day}",
        "time": hour + minute,
        "site": "",
    }
    site = SITE_RE.search(body)
    if site:
        record["site"] = site.group(0)
    if "API DATA -" not in body:
        record["kind"] = "query"
        return record
    fields = read_fields(body)
    if fields is None or not fields.get("arrival") or not fields.get("departure"):
        return {"page": page, "skipped": "labels and values do not pair up"}
    record.update(
        kind="api",
        carrier=re.sub(r"[^A-Z0-9]", "", fields.get("carrier", "").split(" ", 1)[0].upper()),
        flight=fields.get("flight", ""),
        arrival=airport_code(fields["arrival"]),
        departure=airport_code(fields["departure"]),
        direction=fields.get("direction", ""),
    )
    return record


def parse_text(text: str) -> list[dict[str, object]]:
    records = (parse_record(page, body) for page, body in split_pages(text))
    return [rec for rec in records if rec is not None]


def unique_general_aviation(records: list[dict[str, object]]) -> dict[tuple[str, ...], list[int]]:
    """Group general-aviation API records by date, tail, route, and direction; values are pages."""
    groups: dict[tuple[str, ...], list[int]] = collections.defaultdict(list)
    for rec in records:
        if rec.get("kind") == "api" and rec["carrier"] == GENERAL_AVIATION:
            key = tuple(str(rec[f]) for f in ("date", "flight", "departure", "arrival", "direction"))
            groups[key].append(int(str(rec["page"])))
    return dict(sorted(groups.items()))


def slot_counts(groups: dict[tuple[str, ...], list[int]]) -> tuple[collections.Counter[str], collections.Counter[str]]:
    """Count codes in the reporting slot (departure if OUTBOUND, arrival if INBOUND) and in the other slot."""
    reporting: collections.Counter[str] = collections.Counter()
    other: collections.Counter[str] = collections.Counter()
    for _, _, departure, arrival, direction in groups:
        if direction.startswith("OUTBOUND"):
            reporting[departure] += 1
            other[arrival] += 1
        elif direction.startswith("INBOUND"):
            reporting[arrival] += 1
            other[departure] += 1
    return reporting, other


def format_counts(counts: collections.Counter[str]) -> str:
    return ", ".join(f"{code}={count}" for code, count in counts.most_common())


def same_day_queries(records: list[dict[str, object]], sites: set[str]) -> dict[str, list[str]]:
    """Map each date to 'site@time p.N' for officer queries at one of the given sites."""
    result: dict[str, list[str]] = collections.defaultdict(list)
    for rec in records:
        if rec.get("kind") == "query" and rec["site"] in sites:
            result[str(rec["date"])].append(f"{rec['site']}@{rec['time']} p.{rec['page']}")
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Summarize airport codes in CBP PQH API/HIT DATA printouts.")
    parser.add_argument("--text", required=True, type=Path, help="Extracted text with '=== PAGE n' lines or form feeds")
    parser.add_argument("--code", help="List every general-aviation record that uses this airport code")
    parser.add_argument("--site", action="append", default=[], help="Site code, e.g. A511; same-day check with --code, else lists the query dates")
    args = parser.parse_args(argv)
    try:
        text = args.text.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        print(f"error: cannot read {args.text}: {exc.strerror}", file=sys.stderr)
        return 2
    records = parse_text(text)
    if not records:
        print("error: no PQH API/HIT DATA pages found", file=sys.stderr)
        return 1
    skipped = [rec for rec in records if "skipped" in rec]
    groups = unique_general_aviation(records)
    reporting, other = slot_counts(groups)
    print(f"record pages: {len(records)}, skipped: {len(skipped)}")
    print(f"unique general-aviation records: {len(groups)}")
    print(f"departure if OUTBOUND, arrival if INBOUND: {format_counts(reporting)}")
    print(f"other endpoint: {format_counts(other)}")
    if args.code:
        queries = same_day_queries(records, set(args.site))
        hits = {key: pages for key, pages in groups.items() if args.code in key[2:4]}
        for (day, flight, departure, arrival, direction), pages in hits.items():
            line = f"{day} {flight} {departure}>{arrival} {direction} p.{','.join(map(str, pages))}"
            if args.site:
                line += " | " + ("; ".join(queries.get(day, [])) or "no same-day query")
            print(line)
        days = {key[0] for key in hits}
        print(f"{args.code}: {len(hits)} unique records on {len(days)} dates")
        if args.site:
            print(f"dates with a same-day query at {', '.join(args.site)}: {sum(day in queries for day in days)}")
    elif args.site:
        for day, hits_at_site in sorted(same_day_queries(records, set(args.site)).items()):
            print(f"{day} {'; '.join(hits_at_site)}")
    if skipped:
        print("skipped pages: " + ", ".join(str(rec["page"]) for rec in skipped))
    return 0


if __name__ == "__main__":
    sys.exit(main())
