#!/usr/bin/env python3
"""The macOS battery run's one line verdict, from its junit report (U1005).

    .venv/bin/python scripts/macos_battery_summary.py <junit.xml> --sha SHA \\
        --ruff success --suite failure --scan success

Prints the line METHOD-local's standing battery records, which the nightly
macOS run writes into its job log, run summary and artifact: `macOS battery green at <sha>: N passed, N skipped, ruff and scan clean`,
or `red`, its counts, each check's outcome and every failing test id. A check
that did not succeed, or a report that is missing or unreadable, reads as red,
never green. It always exits 0: the workflow's last step is the verdict.

After the verdict it says what is new (U1175): given ``--previous``, the ids
record the run before wrote, it names the failing ids new since that run and
those gone since it, in order; a record that is missing, unreadable or written
over no report reads as no comparison, never as nothing new. ``--ids-out``
writes this run's record for the next run, read first when both name one file.

The nightly runs in two parts (U1222) and `battery_parts.py gather` joins them
into the one report read here. ``--suite missing`` says a part left none, so the
ids read are not all of them and nothing is compared; ``--notes`` is a file of
lines on the parts, printed last.

The counts and ids are junit's, not pytest's own summary: an error counts as a
failure, an xfail as a skip and an xpass as a pass, and an id is the report's
`classname::name`, which names the test but is not a path pytest accepts.
"""

from __future__ import annotations

import argparse
import sys
import xml.etree.ElementTree as ET
from pathlib import Path


def read_report(path: Path) -> tuple[dict[str, int], list[str]] | None:
    """Counts and failing ids from a junit report, or None when it cannot be read."""
    try:
        root = ET.parse(path).getroot()
    except (OSError, ET.ParseError):
        return None
    counts = {"tests": 0, "failed": 0, "skipped": 0}
    failing: list[str] = []
    for case in root.iter("testcase"):
        counts["tests"] += 1
        if case.find("failure") is not None or case.find("error") is not None:
            counts["failed"] += 1
            name = case.get("name", "")
            classname = case.get("classname", "")
            failing.append(f"{classname}::{name}" if classname else name)
        elif case.find("skipped") is not None:
            counts["skipped"] += 1
    counts["passed"] = counts["tests"] - counts["failed"] - counts["skipped"]
    return counts, failing


#: The first line of a run's ids record, then one failing id a line.
RECORD_HEADER = "# macOS battery failing ids at "
#: The first line of a record written over a report that could not be read.
UNREAD_HEADER = "# macOS battery report unread at "

#: The suite's outcome when a part of the run left no report (`battery_parts.py`).
MISSING = "missing"


def write_record(path: Path, sha: str, failing: list[str] | None) -> None:
    """This run's failing ids for the next run, or a record that it has none to give."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if failing is None:
        path.write_text(f"{UNREAD_HEADER}{sha}\n")
        return
    path.write_text("".join(f"{line}\n" for line in [f"{RECORD_HEADER}{sha}", *failing]))


def read_record(path: Path | None) -> tuple[str, list[str]] | None:
    """The earlier run's commit and failing ids, or None when there is no usable record."""
    if path is None:
        return None
    try:
        lines = path.read_text().splitlines()
    except (OSError, UnicodeDecodeError):
        return None
    if not lines or not lines[0].startswith(RECORD_HEADER):
        return None
    earlier = lines[0].removeprefix(RECORD_HEADER).strip()
    if not earlier:
        return None
    return earlier, [line for line in lines[1:] if line.strip()]


def comparison(failing: list[str], previous: tuple[str, list[str]] | None) -> list[str]:
    """The lines saying which failing ids are new since the earlier run and which are gone."""
    if previous is None:
        return ["  no earlier run's failing ids were found, so nothing is compared"]
    earlier, before = previous
    new = [test_id for test_id in failing if test_id not in set(before)]
    gone = [test_id for test_id in before if test_id not in set(failing)]
    lines = [f"  new since {earlier}: {len(new)}"]
    lines += [f"    {test_id}" for test_id in new]
    lines += [f"  gone since {earlier}: {len(gone)}"]
    lines += [f"    {test_id}" for test_id in gone]
    return lines


def summary(
    report: Path, sha: str, ruff: str, suite: str, scan: str, *,
    previous: Path | None = None, ids_out: Path | None = None,
) -> str:
    read = read_report(report)
    earlier = read_record(previous)
    # A run with a part missing knows some failing ids and not all: no record, no comparison.
    whole = read is not None and suite != MISSING
    if ids_out is not None:
        write_record(ids_out, sha, read[1] if whole else None)
    if read is None:
        return "\n".join([
            f"macOS battery red at {sha}: no junit report, ruff {ruff}, suite {suite}, scan {scan}",
            "  this run read no failing ids, so nothing is compared",
        ])
    counts, failing = read
    green = (ruff, suite, scan) == ("success",) * 3 and not failing and counts["tests"] > 0
    if green:
        return "\n".join([
            f"macOS battery green at {sha}: {counts['passed']} passed, "
            f"{counts['skipped']} skipped, ruff and scan clean",
            *comparison(failing, earlier),
        ])
    lines = [
        f"macOS battery red at {sha}: {counts['passed']} passed, {counts['failed']} failed, "
        f"{counts['skipped']} skipped, ruff {ruff}, suite {suite}, scan {scan}"
    ]
    lines += [f"  {test_id}" for test_id in failing]
    lines += comparison(failing, earlier) if whole else [
        "  a part of this run left no report, so nothing is compared"
    ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("report", type=Path)
    parser.add_argument("--sha", required=True)
    parser.add_argument("--ruff", required=True)
    parser.add_argument("--suite", required=True)
    parser.add_argument("--scan", required=True)
    parser.add_argument("--previous", type=Path, help="the ids record the run before wrote")
    parser.add_argument("--ids-out", type=Path, help="where this run's ids record goes")
    parser.add_argument("--notes", type=Path, help="lines on the run's parts, printed last")
    args = parser.parse_args(argv)
    print(summary(
        args.report, args.sha, args.ruff, args.suite, args.scan,
        previous=args.previous, ids_out=args.ids_out,
    ))
    if args.notes is not None and args.notes.is_file():
        print(args.notes.read_text(), end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
