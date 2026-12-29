#!/usr/bin/env python3
"""The nightly macOS battery in parts that run at once, and one answer from them (U1222).

    battery_parts.py split --times times.json --out plan.json
    battery_parts.py files --plan plan.json --part 1 --out files.txt
    battery_parts.py record --part 1 --started EPOCH --limit 90 \\
        --ruff success --suite success --scan success --out part.json
    battery_parts.py gather --plan plan.json --parts DIR --result success \\
        --junit junit.xml --notes notes.txt --times times.json >> "$GITHUB_OUTPUT"

`split` divides every test file between the parts by the seconds each took in the
last run, and a file with no seconds by its size, so a first run and a new file
are placed too. The workflow splits ONCE and hands both parts the plan: two parts
each reading the last times could read two different ones, and lose a file.

`gather` joins the parts' reports into the one `junit.xml` that
`macos_battery_summary.py` reads, and prints each check's outcome over all of
them. A check is `success` only when every part says so, and the suite only when
every file of the plan ran, in its own part and no other, so a test file with no
test in it is red too. A part with no record, or a suite with no readable report,
was cut off or never ran, which is `missing`, never green.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import xml.etree.ElementTree as ET
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PARTS = 2
CHECKS = ("ruff", "suite", "scan")
SUCCESS = "success"
MISSING = "missing"

#: A part that took this share of its limit or more is warned of.
WARN_AT = 0.8


def collected_files(root: Path = ROOT) -> list[str]:
    """Every file pytest collects under `tests`, by its two default name patterns."""
    found = {*(root / "tests").rglob("test_*.py"), *(root / "tests").rglob("*_test.py")}
    return sorted(one.relative_to(root).as_posix() for one in found)


def read_times(path: Path | None) -> dict[str, float]:
    """The seconds each file took in the last run, empty when there is no usable record."""
    if path is None:
        return {}
    try:
        body = json.loads(path.read_text())
    except (OSError, ValueError):
        return {}
    if not isinstance(body, dict):
        return {}
    return {
        name: float(seconds) for name, seconds in body.items()
        if isinstance(seconds, (int, float)) and 0 <= seconds < float("inf")
    }


def split(
    sizes: Mapping[str, int], times: Mapping[str, float], parts: int = PARTS
) -> list[list[str]]:
    """Every file of `sizes` in exactly one part, the longest placed first on the lightest.

    A file with no seconds weighs its size at the pace of the files that have some.
    """
    timed = [name for name in sizes if name in times]
    size = sum(sizes[name] for name in timed)
    pace = sum(times[name] for name in timed) / size if size else 0
    pace = pace or 1.0
    weights = {name: times.get(name, sizes[name] * pace) for name in sizes}
    shares: list[list[str]] = [[] for _ in range(parts)]
    loads = [0.0] * parts
    for name in sorted(weights, key=lambda one: (-weights[one], one)):
        lightest = loads.index(min(loads))
        shares[lightest].append(name)
        loads[lightest] += weights[name]
    return [sorted(share) for share in shares]


@dataclass
class Gathered:
    """What the parts said together."""

    outcomes: dict[str, str]
    notes: list[str] = field(default_factory=list)
    suites: list[ET.Element] = field(default_factory=list)
    seconds: dict[str, float] = field(default_factory=dict)


def _file_of(case: ET.Element, modules: Mapping[str, str]) -> str | None:
    """The test file a report's case is of, in a class or not. A file that skips whole
    at its import has an empty `classname` and the file in `name`."""
    words = (case.get("classname") or case.get("name") or "").split(".")
    for end in range(len(words), 0, -1):
        if (found := modules.get(".".join(words[:end]))) is not None:
            return found
    return None


def _read_record(path: Path) -> dict | None:
    """A part's own record, or None when it cannot be read."""
    try:
        record = json.loads(path.read_text())
        float(record["seconds"]), float(record["limit"])
    except (OSError, ValueError, TypeError, KeyError):
        return None
    return record


def _read_report(path: Path) -> ET.Element | None:
    """A part's junit report, or None when it cannot be read."""
    try:
        return ET.parse(path).getroot()
    except (OSError, ET.ParseError):
        return None


def gather(plan: Sequence[Sequence[str]], folder: Path, result: str) -> Gathered:
    """One answer from the parts under `folder`, `part-1` and on, against their plan.

    `result` is what the runner says of the part jobs together: anything but
    success is red even when every record reads clean.
    """
    said: dict[str, list[str]] = {check: [] for check in CHECKS}
    out = Gathered(outcomes={})
    modules = {name.removesuffix(".py").replace("/", "."): name for share in plan for name in share}
    ran: dict[str, set[int]] = {}
    for number, _share in enumerate(plan, start=1):
        label = f"part {number} of {len(plan)}"
        record = _read_record(folder / f"part-{number}" / "part.json")
        report = _read_report(folder / f"part-{number}" / "junit.xml")
        if record is None:
            out.notes.append(f"{label} left no record: it was cut off or never ran")
            for check in CHECKS:
                said[check].append(MISSING)
            continue
        for check in CHECKS:
            said[check].append(str(record.get(check) or MISSING))
        if report is None:
            # Its minutes and its other checks still stand, and say how it was cut off.
            said["suite"][-1] = MISSING
            out.notes.append(f"{label} left no report: its suite was cut off or never ran")
        took, limit = float(record["seconds"]) / 60, float(record["limit"])
        out.notes.append(f"{label} took {took:.0f} of its {limit:.0f} minutes")
        if took >= WARN_AT * limit:
            out.notes.append(
                f"warning: {label} is at {WARN_AT:.0%} of its limit or over, and a part cut off is red"
            )
        if report is None:
            continue
        out.suites += report.iter("testsuite")
        for case in report.iter("testcase"):
            if (name := _file_of(case, modules)) is not None:
                ran.setdefault(name, set()).add(number)
                out.seconds[name] = out.seconds.get(name, 0.0) + float(case.get("time") or 0)
    for check, each in said.items():
        bad = [one for one in each if one != SUCCESS]
        if MISSING in bad or not each:
            out.outcomes[check] = MISSING
        else:
            out.outcomes[check] = bad[0] if bad else SUCCESS
    if MISSING not in said["suite"]:
        wrong = [
            f"{name} is in part {number} and ran in {sorted(ran.get(name, ())) or 'none'}"
            for number, share in enumerate(plan, start=1) for name in share
            if ran.get(name) != {number}
        ]
        out.notes += wrong
        if wrong and out.outcomes["suite"] == SUCCESS:
            out.outcomes["suite"] = "incomplete"
    if result != SUCCESS:
        out.notes.append(f"the runner reads the parts as {result or 'never run'}")
        if out.outcomes["suite"] == SUCCESS:
            out.outcomes["suite"] = "failure"
    return out


def _cmd_split(args: argparse.Namespace) -> None:
    sizes = {name: (ROOT / name).stat().st_size for name in collected_files()}
    times = read_times(args.times)
    shares = split(sizes, times)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(shares, indent=1))
    for number, share in enumerate(shares, start=1):
        known = sum(times.get(name, 0.0) for name in share)
        new = sum(name not in times for name in share)
        print(f"part {number}: {len(share)} files, {known:.0f} s in the last run, {new} by size")


def _read_plan(path: Path) -> list[list[str]]:
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return []


def _cmd_files(args: argparse.Namespace) -> None:
    share = _read_plan(args.plan)[args.part - 1]
    if not share:
        raise SystemExit(f"battery_parts: part {args.part} holds no file")
    args.out.write_text("".join(f"{name}\n" for name in share))


def _cmd_record(args: argparse.Namespace) -> None:
    record = {check: getattr(args, check) for check in CHECKS}
    record |= {"part": args.part, "seconds": time.time() - args.started, "limit": args.limit}
    args.out.write_text(json.dumps(record))


def _cmd_gather(args: argparse.Namespace) -> None:
    plan = _read_plan(args.plan)
    found = gather(plan, args.parts, args.result)
    root = ET.Element("testsuites")
    root.extend(found.suites)
    ET.ElementTree(root).write(args.junit)
    args.notes.write_text("".join(f"  {note}\n" for note in found.notes))
    # A file whose part was cut off keeps the seconds of the run before.
    args.times.parent.mkdir(parents=True, exist_ok=True)
    args.times.write_text(json.dumps(read_times(args.times) | found.seconds, indent=1))
    for check, outcome in found.outcomes.items():
        print(f"{check}={outcome}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    verbs = parser.add_subparsers(required=True)
    one = verbs.add_parser("split")
    one.add_argument("--times", type=Path)
    one.add_argument("--out", type=Path, required=True)
    one.set_defaults(run=_cmd_split)
    one = verbs.add_parser("files")
    one.add_argument("--plan", type=Path, required=True)
    one.add_argument("--part", type=int, required=True)
    one.add_argument("--out", type=Path, required=True)
    one.set_defaults(run=_cmd_files)
    one = verbs.add_parser("record")
    one.add_argument("--part", type=int, required=True)
    one.add_argument("--started", type=float, required=True)
    one.add_argument("--limit", type=float, required=True)
    for check in CHECKS:
        one.add_argument(f"--{check}", required=True)
    one.add_argument("--out", type=Path, required=True)
    one.set_defaults(run=_cmd_record)
    one = verbs.add_parser("gather")
    one.add_argument("--plan", type=Path, required=True)
    one.add_argument("--parts", type=Path, required=True)
    one.add_argument("--result", required=True)
    one.add_argument("--junit", type=Path, required=True)
    one.add_argument("--notes", type=Path, required=True)
    one.add_argument("--times", type=Path, required=True)
    one.set_defaults(run=_cmd_gather)
    args = parser.parse_args(argv)
    args.run(args)
    return 0


if __name__ == "__main__":
    sys.exit(main())
