#!/usr/bin/env python3
"""The macOS battery run's one line verdict, from its junit report (U1005).

    .venv/bin/python scripts/macos_battery_summary.py <junit.xml> --sha SHA \\
        --ruff success --suite failure --scan success

Prints the line METHOD-local's standing battery records, so a session reads
the last macOS verdict for a commit from the run's artifact instead of running
it: `macOS battery green at <sha>: N passed, N skipped, ruff and scan clean`,
or `red`, its counts, each check's outcome and every failing test id. A check
that did not succeed, or a report that is missing or unreadable, reads as red,
never green. It always exits 0: the workflow's last step is the verdict.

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


def summary(report: Path, sha: str, ruff: str, suite: str, scan: str) -> str:
    read = read_report(report)
    if read is None:
        return (
            f"macOS battery red at {sha}: no junit report, ruff {ruff}, suite {suite}, scan {scan}"
        )
    counts, failing = read
    green = (ruff, suite, scan) == ("success",) * 3 and not failing and counts["tests"] > 0
    if green:
        return (
            f"macOS battery green at {sha}: {counts['passed']} passed, "
            f"{counts['skipped']} skipped, ruff and scan clean"
        )
    lines = [
        f"macOS battery red at {sha}: {counts['passed']} passed, {counts['failed']} failed, "
        f"{counts['skipped']} skipped, ruff {ruff}, suite {suite}, scan {scan}"
    ]
    lines += [f"  {test_id}" for test_id in failing]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("report", type=Path)
    parser.add_argument("--sha", required=True)
    parser.add_argument("--ruff", required=True)
    parser.add_argument("--suite", required=True)
    parser.add_argument("--scan", required=True)
    args = parser.parse_args(argv)
    print(summary(args.report, args.sha, args.ruff, args.suite, args.scan))
    return 0


if __name__ == "__main__":
    sys.exit(main())
