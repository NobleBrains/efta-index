#!/usr/bin/env python3
"""List flights from locally extracted eAPIS arrival and departure forms (stdlib only).

The forms also hold passenger data. This tool reads and prints only the form
type, tail number, airport codes, local dates and times, and the submission time.
"""
from __future__ import annotations

import argparse
import datetime as dt
import re
import sys
from pathlib import Path

HEADING = re.compile(r"(?i)[e°]APIS\s+(Arrival|Departure)\s+Manifest[ \t]*(N\d{1,5}[A-Z]{0,2})?")
TAIL = re.compile(r"(?i)Aircraft\s+Registration\W+(N\d{1,5}[A-Z]{0,2})\b")
# The label before the code is often garbled by OCR ("ldent", "!dent", "Went").
AIRPORT = re.compile(r"(?im)^\W*Airport\s+[^\s:]{2,6}[ \t:.\-]+([A-Z0-9]{4})\b")
STAMP = r"(?i){0}\W+Date\W+(\d\d/\d\d/\d{{4}})\W+{0}\W+Time\W+(\d\d:\d\d)"
ARRIVAL_SECTION = re.compile(r"(?i)Arrival\s+Airport\s+Info")
SUBMITTED = re.compile(r"(?i)Date\s+Submitted\W+(\d\d/\d\d/\d{4})\W+Time\s+Submitted\W+(\d\d:\d\d)")
DEPARTURE = re.compile(STAMP.format(r"Local\W+Departure"))
ARRIVAL = re.compile(STAMP.format(r"Local\W+Arrival"))


def stamp(match: re.Match[str] | None) -> dt.datetime | None:
    """Turn a matched date and time into a datetime, or None if it is impossible."""
    if not match:
        return None
    try:
        return dt.datetime.strptime(f"{match.group(1)} {match.group(2)}", "%m/%d/%Y %H:%M")
    except ValueError:
        return None


def route(body: str) -> tuple[str, str]:
    """Return the departure and arrival codes; '????' marks a code that could not be read."""
    cut = ARRIVAL_SECTION.search(body)
    if cut:
        halves = [AIRPORT.findall(body[:cut.start()]), AIRPORT.findall(body[cut.start():])]
    else:
        codes = AIRPORT.findall(body)
        halves = [codes[:1], codes[1:]] if len(codes) > 1 else [[], []]
    first, second = (half[0].upper().replace("1", "I") if half else "????" for half in halves)
    return first, second


def parse_forms(text: str) -> tuple[list[dict[str, object]], int]:
    """Return the readable forms and the number of headings that could not be read."""
    heads = list(HEADING.finditer(text))
    forms: list[dict[str, object]] = []
    dropped = 0
    for index, head in enumerate(heads):
        end = heads[index + 1].start() if index + 1 < len(heads) else head.start() + 3000
        body = text[head.start():end]
        tail = TAIL.search(body)
        origin, destination = route(body)
        departure, arrival = stamp(DEPARTURE.search(body)), stamp(ARRIVAL.search(body))
        number = head.group(2) or (tail.group(1) if tail else "")
        if not number or origin == destination == "????" or not departure or not arrival:
            dropped += 1
            continue
        forms.append({
            "kind": head.group(1).capitalize(), "tail": number.upper(),
            "from": origin, "departure": departure, "to": destination, "arrival": arrival,
            "submitted": stamp(SUBMITTED.search(body)) or dt.datetime.min,
        })
    return forms, dropped


def latest(forms: list[dict[str, object]]) -> list[dict[str, object]]:
    """Keep the last submitted form for each type, aircraft, route and departure day."""
    best: dict[tuple[object, ...], dict[str, object]] = {}
    for form in sorted(forms, key=lambda f: f["submitted"]):
        key = (form["kind"], form["tail"], form["from"], form["to"], form["departure"].date())
        best[key] = form
    return sorted(best.values(), key=lambda f: (f["departure"], f["kind"]))


def compare(forms: list[dict[str, object]], cbp_text: str, code: str, home: str) -> list[tuple[str, ...]]:
    """Match CBP general-aviation records that use `code` with forms of the same aircraft and day.

    An outbound record is matched with departure forms, an inbound one with arrival forms.
    The result per record is 'match' (a form has `home` in that place), 'differs' or 'no form'.
    """
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import cbp_crossings

    rows = []
    groups = cbp_crossings.unique_general_aviation(cbp_crossings.parse_text(cbp_text))
    for day, tail, departure, arrival, direction in sorted(groups):
        if code not in (departure, arrival):
            continue
        outbound = direction.upper().startswith("OUT")
        kind, here, there, when = (
            ("Departure", "from", "to", "departure") if outbound else ("Arrival", "to", "from", "arrival")
        )
        same = [f for f in forms if (f["kind"], f["tail"], f"{f[when]:%Y-%m-%d}") == (kind, tail, day)]
        hits = [f for f in same if f[here] == home]
        state = "match" if hits else "differs" if same else "no form"
        others = sorted({str(f[there]) for f in hits}) if hits else sorted({str(f[here]) for f in same})
        rows.append((day, tail, "OUT" if outbound else "IN", state, ",".join(others)))
    return rows


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="List flights from extracted eAPIS forms.")
    parser.add_argument("--text", required=True, type=Path, nargs="+", help="Extracted text files")
    parser.add_argument("--airport", help="Only flights from or to this airport code")
    parser.add_argument("--compare-cbp", type=Path, help="Extracted CBP printout text to compare with")
    parser.add_argument("--code", default="IST", help="Airport code in the CBP records (default: IST)")
    parser.add_argument("--home", default="TIST", help="Airport code expected on the forms (default: TIST)")
    args = parser.parse_args(argv)
    forms: list[dict[str, object]] = []
    dropped = 0
    for path in args.text:
        try:
            text = path.read_text(encoding="utf-8-sig", errors="replace")
        except OSError as exc:
            print(f"error: cannot read {path}: {exc.strerror}", file=sys.stderr)
            return 2
        found, lost = parse_forms(text)
        forms.extend({**form, "file": path.stem} for form in found)
        dropped += lost
    if not forms:
        print("error: no readable eAPIS forms found", file=sys.stderr)
        return 1
    unique = latest(forms)
    if args.compare_cbp:
        try:
            cbp_text = args.compare_cbp.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            print(f"error: cannot read {args.compare_cbp}: {exc.strerror}", file=sys.stderr)
            return 2
        rows = compare(unique, cbp_text, args.code, args.home)
        for row in rows:
            print(" ".join(row).strip())
        counts = {state: sum(row[3] == state for row in rows) for state in ("match", "differs", "no form")}
        print(f"records using {args.code}: {len(rows)}, {counts}")
        print(f"forms read: {len(forms)}, unreadable: {dropped}")
        return 0
    for form in unique:
        if args.airport and args.airport not in (form["from"], form["to"]):
            continue
        print(f"{form['kind']} {form['tail']} {form['from']} {form['departure']:%Y-%m-%d %H:%M} > "
              f"{form['to']} {form['arrival']:%Y-%m-%d %H:%M} {form['file']}")
    print(f"forms read: {len(forms)}, unreadable: {dropped}, after keeping the latest filing: {len(unique)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
