"""The nightly macOS battery in two parts: the split, and the one answer from both (U1222)."""

from __future__ import annotations

import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
WORKFLOW = ROOT / ".github" / "workflows" / "macos-battery.yml"


def _load(name: str):
    spec = importlib.util.spec_from_file_location(f"{name}_under_test", ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


parts = _load("battery_parts")
SMALL = {"tests/test_a.py": 100, "tests/test_b.py": 100, "tests/test_c.py": 100, "tests/test_d.py": 300}


# The split.


def test_no_test_file_of_this_repository_is_left_out_or_run_twice(request):
    """Both parts together are the whole collection, read three ways: pytest's own
    items here, the files on disk, and the division the workflow asks for."""
    sizes = {name: (ROOT / name).stat().st_size for name in parts.collected_files()}
    shares = parts.split(sizes, {})
    assert len(shares) == 2 and all(shares)
    placed = [name for share in shares for name in share]
    assert len(placed) == len(set(placed))
    on_disk = {
        path.relative_to(ROOT).as_posix() for path in (ROOT / "tests").rglob("*.py")
        if re.fullmatch(r"test_.*\.py|.*_test\.py", path.name)
    }
    assert set(placed) == on_disk
    collected = {item.path.relative_to(ROOT).as_posix() for item in request.session.items}
    assert collected <= set(placed)


def test_pytest_collects_from_nowhere_the_split_does_not_read(request):
    """The two settings that would move the collection past the split's own patterns."""
    assert request.config.getini("testpaths") == ["tests"]
    assert request.config.getini("python_files") == ["test_*.py", "*_test.py"]


def test_the_split_balances_by_the_seconds_of_the_last_run():
    times = {"tests/test_a.py": 50, "tests/test_b.py": 30, "tests/test_c.py": 15, "tests/test_d.py": 5}
    assert parts.split(SMALL, times) == [
        ["tests/test_a.py"], ["tests/test_b.py", "tests/test_c.py", "tests/test_d.py"],
    ]


def test_with_no_report_the_split_balances_by_size():
    assert parts.split(SMALL, {}) == [
        ["tests/test_d.py"], ["tests/test_a.py", "tests/test_b.py", "tests/test_c.py"],
    ]


def test_a_new_file_is_placed_by_its_size_at_the_pace_of_the_others():
    """300 bytes at a tenth of a second a byte is 30 seconds, the longest here."""
    times = {"tests/test_a.py": 10, "tests/test_b.py": 10, "tests/test_c.py": 10}
    assert parts.split(SMALL, times)[0] == ["tests/test_d.py"]
    assert parts.split(SMALL, dict.fromkeys(times, 0.0))[0] == ["tests/test_d.py"]


def test_a_file_the_report_names_and_the_tree_no_longer_has_is_not_run():
    placed = sum(parts.split(SMALL, {"tests/test_gone.py": 900.0}), [])
    assert sorted(placed) == sorted(SMALL)


@pytest.mark.parametrize(
    "written", [None, "", "[1]", '{"tests/test_a.py": "x"}', '{"tests/test_a.py": NaN}'],
    ids=["missing", "empty", "a-list", "not-seconds", "not-a-number"],
)
def test_an_unreadable_record_of_times_reads_as_none(tmp_path, written):
    path = tmp_path / "times.json"
    if written is not None:
        path.write_text(written)
    assert parts.read_times(path) == {}


def test_both_of_pytest_s_name_patterns_are_read(tmp_path):
    (tmp_path / "tests" / "deep").mkdir(parents=True)
    for name in ("test_a.py", "deep/b_test.py", "deep/test_c.py", "_helper.py", "conftest.py"):
        (tmp_path / "tests" / name).write_text("")
    assert parts.collected_files(tmp_path) == [
        "tests/deep/b_test.py", "tests/deep/test_c.py", "tests/test_a.py",
    ]


def test_a_part_with_no_file_is_refused_rather_than_run_as_the_whole_suite(tmp_path):
    """An empty list of files would have pytest run everything."""
    plan, out = tmp_path / "plan.json", tmp_path / "files.txt"
    plan.write_text(json.dumps([["tests/test_a.py"], []]))
    with pytest.raises(SystemExit, match="part 2 holds no file"):
        parts.main(["files", "--plan", str(plan), "--part", "2", "--out", str(out)])
    assert not out.exists()


# What both parts say together.

PLAN = [["tests/test_a.py", "tests/deep/test_c.py"], ["tests/test_b.py"]]
CASES = {
    1: [("tests.test_a", 2.0), ("tests.test_a.TestInside", 3.0), ("tests.deep.test_c", 1.0)],
    2: [("tests.test_b", 4.0)],
}


def _part(folder: Path, number: int, *, minutes: float = 30, cases=None, **outcomes: str) -> None:
    home = folder / f"part-{number}"
    home.mkdir(parents=True)
    record = {"ruff": "success", "suite": "success", "scan": "success", **outcomes}
    record |= {"part": number, "seconds": minutes * 60, "limit": 90}
    (home / "part.json").write_text(json.dumps(record))
    inside = "".join(
        f'<testcase classname="{name}" name="test_one" time="{seconds}"/>'
        for name, seconds in (CASES[number] if cases is None else cases)
    )
    (home / "junit.xml").write_text(f"<testsuites><testsuite>{inside}</testsuite></testsuites>")


CLEAN = {"ruff": "success", "suite": "success", "scan": "success"}


def test_two_clean_parts_are_clean_and_say_how_long_each_took(tmp_path):
    _part(tmp_path, 1, minutes=34)
    _part(tmp_path, 2, minutes=71.9)
    found = parts.gather(PLAN, tmp_path, "success")
    assert found.outcomes == CLEAN
    assert found.notes == ["part 1 of 2 took 34 of its 90 minutes", "part 2 of 2 took 72 of its 90 minutes"]
    assert found.seconds == {
        "tests/test_a.py": 5.0, "tests/deep/test_c.py": 1.0, "tests/test_b.py": 4.0,
    }


def test_a_part_at_eighty_percent_of_its_limit_is_warned_of_and_still_green(tmp_path):
    _part(tmp_path, 1)
    _part(tmp_path, 2, minutes=72)
    found = parts.gather(PLAN, tmp_path, "success")
    assert found.outcomes == CLEAN
    (warning,) = [note for note in found.notes if note.startswith("warning: ")]
    assert "part 2 of 2 is at 80% of its limit" in warning


@pytest.mark.parametrize("check", ["ruff", "suite", "scan"])
@pytest.mark.parametrize("number", [1, 2])
def test_one_part_s_red_check_is_the_whole_s(tmp_path, check, number):
    _part(tmp_path, number, **{check: "failure"})
    _part(tmp_path, 3 - number)
    assert parts.gather(PLAN, tmp_path, "failure").outcomes[check] == "failure"


@pytest.mark.parametrize("left", ["nothing", "no-report", "half-a-report", "no-record"])
@pytest.mark.parametrize("number", [1, 2])
def test_a_part_cut_off_or_never_run_is_missing_and_never_green(tmp_path, number, left):
    _part(tmp_path, 1)
    _part(tmp_path, 2)
    home = tmp_path / f"part-{number}"
    if left in ("nothing", "no-record"):
        (home / "part.json").unlink()
    if left in ("nothing", "no-report"):
        (home / "junit.xml").unlink()
    if left == "half-a-report":
        (home / "junit.xml").write_text("<testsuites><testsuite>")
    # Even were the runner to call the parts a success.
    found = parts.gather(PLAN, tmp_path, "success")
    if left in ("nothing", "no-record"):
        assert found.outcomes == dict.fromkeys(CLEAN, "missing")
        assert f"part {number} of 2 left no record: it was cut off or never ran" in found.notes
    else:
        assert found.outcomes == {**CLEAN, "suite": "missing"}
        assert (
            f"part {number} of 2 left no report: its suite was cut off or never ran" in found.notes
        )


def test_a_part_cut_off_at_its_limit_still_says_its_minutes(tmp_path):
    """The night this split exists for: a timeout is told from a part that never started."""
    _part(tmp_path, 1)
    _part(tmp_path, 2, minutes=90, suite="cancelled")
    (tmp_path / "part-2" / "junit.xml").unlink()
    found = parts.gather(PLAN, tmp_path, "failure")
    assert found.outcomes == {**CLEAN, "suite": "missing"}
    assert "part 2 of 2 took 90 of its 90 minutes" in found.notes
    assert any(note.startswith("warning: part 2 of 2") for note in found.notes)


def test_a_file_that_skips_whole_at_its_import_ran_in_its_part(tmp_path):
    """Pytest reports it with an empty classname and the module as the name."""
    _part(tmp_path, 1)
    _part(tmp_path, 2)
    report = tmp_path / "part-2" / "junit.xml"
    report.write_text(
        '<testsuites><testsuite><testcase classname="" name="tests.test_b" time="0.0">'
        "<skipped/></testcase></testsuite></testsuites>"
    )
    assert parts.gather(PLAN, tmp_path, "success").outcomes == CLEAN


@pytest.mark.parametrize("result", ["failure", "cancelled", "skipped", ""])
def test_the_runner_s_own_word_against_a_part_is_red(tmp_path, result):
    _part(tmp_path, 1)
    _part(tmp_path, 2)
    assert parts.gather(PLAN, tmp_path, result).outcomes["suite"] == "failure"


def test_no_plan_is_red(tmp_path):
    assert parts.gather([], tmp_path, "success").outcomes == dict.fromkeys(CLEAN, "missing")


@pytest.mark.parametrize(
    ("second", "said"),
    [
        ([], "tests/test_b.py is in part 2 and ran in none"),
        (CASES[1], "tests/test_a.py is in part 1 and ran in [1, 2]"),
    ],
    ids=["a-file-that-never-ran", "a-file-that-ran-twice"],
)
def test_a_file_that_did_not_run_once_in_its_own_part_is_red(tmp_path, second, said):
    _part(tmp_path, 1)
    _part(tmp_path, 2, cases=second)
    found = parts.gather(PLAN, tmp_path, "success")
    assert found.outcomes == {**CLEAN, "suite": "incomplete"}
    assert said in found.notes


# The workflow, and its own scripts run as the runner runs them.


@pytest.fixture(scope="module")
def jobs() -> dict:
    return yaml.safe_load(WORKFLOW.read_text())["jobs"]


def _run(job: dict, name: str, home: Path, **env: str) -> str:
    """One step's script with this interpreter as `python`; what it left in GITHUB_OUTPUT."""
    (step,) = [one for one in job["steps"] if one.get("name") == name]
    tools = home / "bin"
    tools.mkdir(exist_ok=True)
    (tools / "python").write_text(f'#!/bin/sh\nexec "{sys.executable}" "$@"\n')
    (tools / "python").chmod(0o755)
    output = home / "output"
    output.write_text("")
    subprocess.run(
        ["bash", "-e", "-c", step["run"]], cwd=ROOT, check=True, capture_output=True, text=True,
        env={"PATH": f"{tools}:/usr/bin:/bin", "RUNNER_TEMP": str(home), "GITHUB_ENV": str(output),
             "GITHUB_OUTPUT": str(output), "GITHUB_STEP_SUMMARY": str(home / "page.md"), **env},
    )
    return output.read_text()


def test_the_battery_waits_on_both_parts_and_runs_whatever_they_did(jobs):
    assert jobs["part"]["needs"] == "split"
    assert jobs["part"]["strategy"] == {"fail-fast": False, "matrix": {"part": [1, 2]}}
    assert len(jobs["part"]["strategy"]["matrix"]["part"]) == parts.PARTS
    assert jobs["battery"]["needs"] == ["split", "part"]
    assert jobs["battery"]["if"] == "always()"
    gather = next(step for step in jobs["battery"]["steps"] if step.get("id") == "gather")
    assert gather["if"] == "always()"
    assert gather["env"]["RESULT"] == "${{ needs.part.result }}"


def test_a_red_part_still_leaves_its_record_and_the_battery_still_reads_it(jobs):
    """`outcome` and never `conclusion`, which `continue-on-error` makes a success."""
    record = next(step for step in jobs["part"]["steps"] if step.get("name") == "Record")
    assert record["if"] == "always()"
    assert record["env"] == {
        check.upper(): f"${{{{ steps.{check}.outcome }}}}" for check in parts.CHECKS
    }
    moved = [
        step for job in ("part", "battery") for step in jobs[job]["steps"]
        if step.get("uses", "").startswith(("actions/upload-artifact@", "actions/download-artifact@"))
    ]
    before_the_suite, *after = moved
    assert "if" not in before_the_suite, "a part with no plan has nothing to run"
    assert len(after) == 4 and all(step["if"] == "always()" for step in after)


def test_the_limit_a_part_is_warned_by_is_the_job_s_own(jobs):
    assert jobs["part"]["env"]["LIMIT"] == jobs["part"]["timeout-minutes"] == 90
    assert jobs["part"]["env"]["PART"] == "${{ matrix.part }}"


def test_what_the_parts_upload_is_what_the_battery_downloads(jobs):
    def using(job: str, action: str) -> list[dict]:
        return [s["with"] for s in jobs[job]["steps"] if s.get("uses", "").startswith(f"actions/{action}@")]

    (plan,) = using("split", "upload-artifact")
    (taken,) = using("part", "download-artifact")
    (left,) = using("part", "upload-artifact")
    plan_again, reports = using("battery", "download-artifact")
    assert plan["name"] == taken["name"] == plan_again["name"] == "macos-battery-plan"
    assert left["name"] == "macos-battery-part-${{ matrix.part }}"
    assert reports["pattern"] == "macos-battery-part-*" and reports["merge-multiple"] is True
    assert left["path"].rstrip("/") == reports["path"] == "${{ runner.temp }}/macos-battery-parts"
    # The seconds are kept beside the failing ids, on the one path an entry is keyed on.
    (times,) = using("split", "cache/restore")
    kept = next(s["with"] for s in jobs["battery"]["steps"] if s.get("id") == "save-ids")
    assert times["path"] == kept["path"]


@pytest.mark.parametrize("cut_off", [False, True], ids=["both-parts", "one-cut-off"])
def test_the_workflow_s_own_scripts_go_from_the_split_to_one_verdict(jobs, tmp_path, cut_off):
    _run(jobs["split"], "Split", tmp_path)
    plan = json.loads((tmp_path / "macos-battery-plan" / "plan.json").read_text())
    suite = next(step["run"] for step in jobs["part"]["steps"] if step.get("id") == "suite")
    assert '"@$RUNNER_TEMP/files.txt"' in suite
    for number in (1, 2):
        started = _run(jobs["part"], "Started", tmp_path).strip().removeprefix("STARTED=")
        _run(jobs["part"], "Files", tmp_path, PART=str(number))
        files = (tmp_path / "files.txt").read_text().split()
        assert files == plan[number - 1]
        home = tmp_path / "macos-battery-parts" / f"part-{number}"
        cases = "".join(
            f'<testcase classname="{name[:-3].replace("/", ".")}" name="test_one" time="1.5"/>'
            for name in files
        )
        (home / "junit.xml").write_text(f"<testsuites><testsuite>{cases}</testsuite></testsuites>")
        _run(jobs["part"], "Record", tmp_path, PART=str(number), STARTED=started, LIMIT="90",
             RUFF="success", SUITE="success", SCAN="success")
    if cut_off:
        (tmp_path / "macos-battery-parts" / "part-2" / "junit.xml").unlink()
    ids = {"IDS": str(tmp_path / "ids")}
    earlier = tmp_path / "ids" / "times.json"
    earlier.parent.mkdir()
    earlier.write_text(json.dumps(dict.fromkeys(sum(plan, []), 9.0)))
    said = _run(jobs["battery"], "Gather", tmp_path, RESULT="success", **ids).split()
    outcome = "missing" if cut_off else "success"
    assert said == ["ruff=success", f"suite={outcome}", "scan=success"]
    _run(jobs["battery"], "Summary", tmp_path, SHA="a" * 40, RUFF="success", SUITE=outcome,
         SCAN="success", **ids)
    line = (tmp_path / "macos-battery" / "summary.txt").read_text()
    ran = sum(len(share) for share in (plan[:1] if cut_off else plan))
    word = "red" if cut_off else "green"
    assert line.startswith(f"macOS battery {word} at {'a' * 40}: {ran} passed, ")
    assert "  part 1 of 2 took 0 of its 90 minutes\n" in line
    # The next run's split reads this one's seconds, kept beside the failing ids.
    # A file whose part was cut off keeps the seconds it had.
    times = parts.read_times(earlier)
    assert {times[name] for name in plan[0]} == {1.5}
    assert {times[name] for name in plan[1]} == {9.0 if cut_off else 1.5}
