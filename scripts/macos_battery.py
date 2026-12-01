#!/usr/bin/env python3
"""Read the nightly macOS battery into one line, the standing battery's form (U1005).

Usage::

    python scripts/macos_battery.py junit.xml --sha SHA \\
        --ruff success --suite failure --scan success --out DIR

The three outcomes are the GitHub Actions step outcomes of the battery's three
commands. It writes ``summary.txt``, one line in METHOD-local's form so a grep
of a downloaded report finds it as it finds a sitting's line in
``docs/cutover.md``, and ``failures.txt``, one failing test id per line. It
prints the line and exits 0 when the battery is green and 1 when it is red,
so the workflow's last step carries the verdict onto the commit.

Green needs all three outcomes ``success`` AND a junit report with no failure
and no error: a suite whose report is missing or unreadable is red, never
green, because a run that wrote nothing proved nothing.
"""

from __future__ import annotations

import argparse
import sys
import xml.etree.ElementTree as ET
from pathlib import Path


def read_junit(path: Path) -> dict | None:
    """Count passed, failed and skipped, and list the failing ids, or None if unreadable."""
    try:
        root = ET.parse(path).getroot()
    except (OSError, ET.ParseError):
        return None
    suites = [root] if root.tag == "testsuite" else root.findall("testsuite")
    if not suites:
        return None
    counts = {"tests": 0, "failures": 0, "errors": 0, "skipped": 0}
    for suite in suites:
        for key in counts:
            counts[key] += int(suite.get(key, 0))
    failing = []
    for case in root.iter("testcase"):
        if case.find("failure") is not None or case.find("error") is not None:
            name = case.get("name", "")
            classname = case.get("classname", "")
            failing.append(f"{classname}::{name}" if classname else name)
    failed = counts["failures"] + counts["errors"]
    return {
        "passed": counts["tests"] - failed - counts["skipped"],
        "failed": failed,
        "skipped": counts["skipped"],
        "failing": failing,
    }


def summarise(report: dict | None, sha: str, ruff: str, suite: str, scan: str) -> tuple[bool, str]:
    """Return the verdict and its one line."""
    ruff_word = "clean" if ruff == "success" else "red"
    scan_word = "clean" if scan == "success" else "red"
    if report is None:
        return False, (
            f"macOS battery red at {sha}: no readable junit report (suite {suite}), "
            f"ruff {ruff_word}, scan {scan_word}"
        )
    green = ruff == "success" and scan == "success" and suite == "success" and report["failed"] == 0
    if green:
        return True, (
            f"macOS battery green at {sha}: {report['passed']} passed, "
            f"{report['skipped']} skipped, ruff and scan clean"
        )
    return False, (
        f"macOS battery red at {sha}: {report['passed']} passed, {report['failed']} failed, "
        f"{report['skipped']} skipped, ruff {ruff_word}, scan {scan_word}"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("junit", type=Path)
    parser.add_argument("--sha", required=True)
    parser.add_argument("--ruff", required=True)
    parser.add_argument("--suite", required=True)
    parser.add_argument("--scan", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)

    report = read_junit(args.junit)
    green, line = summarise(report, args.sha, args.ruff, args.suite, args.scan)
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "summary.txt").write_text(line + "\n")
    failing = report["failing"] if report else []
    (args.out / "failures.txt").write_text("".join(f"{test_id}\n" for test_id in failing))
    print(line)
    return 0 if green else 1


if __name__ == "__main__":
    sys.exit(main())
