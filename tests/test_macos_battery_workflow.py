"""The nightly macOS battery workflow, its two parts (U1222) and its one line verdict (U1005)."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
WORKFLOW = ROOT / ".github" / "workflows" / "macos-battery.yml"
SCRIPT = ROOT / "scripts" / "macos_battery_summary.py"
SHA = "a" * 40


@pytest.fixture(scope="module")
def workflow() -> dict:
    return yaml.safe_load(WORKFLOW.read_text())


def _triggers(workflow: dict) -> dict:
    # YAML 1.1 reads the bare key `on` as True.
    return workflow.get("on", workflow.get(True))


def _steps(workflow: dict, job: str = "part") -> list[dict]:
    """A job's steps: a `part` runs the battery's commands, `battery` says the verdict."""
    return workflow["jobs"][job]["steps"]


def test_it_runs_on_macos(workflow):
    assert set(workflow["jobs"]) == {"split", "part", "battery"}
    # Every job, since a cache entry is keyed on its path and a runner's differs by system.
    assert {job["runs-on"] for job in workflow["jobs"].values()} == {"macos-15"}


def test_it_runs_nightly_and_on_demand_and_never_on_a_pull_request(workflow):
    triggers = _triggers(workflow)
    # `workflow_call` is release.yml running this same battery (U1181).
    assert set(triggers) == {"schedule", "workflow_dispatch", "workflow_call"}
    (schedule,) = triggers["schedule"]
    minute, hour, day, month, weekday = schedule["cron"].split()
    assert (day, month, weekday) == ("*", "*", "*"), "once a day, every day"
    assert minute.isdigit() and hour.isdigit(), "one run a night, not several"


def test_it_runs_the_three_battery_commands(workflow):
    runs = "\n".join(step.get("run", "") for step in _steps(workflow))
    assert ".venv/bin/ruff check src tests scripts" in runs
    assert ".venv/bin/python -m pytest" in runs
    assert ".venv/bin/python scripts/scan_repo.py" in runs


def test_it_adds_no_skip_of_its_own(workflow):
    suite = next(step["run"] for step in _steps(workflow) if "-m pytest" in step.get("run", ""))
    for flag in ("--deselect", "--ignore", " -k ", " -m ", "-p no:"):
        assert flag not in suite.replace("-m pytest", ""), flag


def test_it_reads_no_secret():
    assert "secrets" not in WORKFLOW.read_text()


def test_it_installs_the_tools_the_suite_proves_against(workflow):
    runs = "\n".join(step.get("run", "") for step in _steps(workflow))
    assert "brew install ffmpeg rclone" in runs


def test_it_installs_the_dev_and_analysis_extras_and_caches_the_venv_by_dependency_digest(
    workflow,
):
    """U1175: the analysis extra too, so the run skips only what the Mac skips (R-2319)."""
    steps = _steps(workflow)
    assert any(".venv/bin/pip install -e '.[dev,analysis]'" in step.get("run", "") for step in steps)
    restore = next(s for s in steps if s.get("uses", "").startswith("actions/cache/restore@"))
    assert restore["with"]["path"] == ".venv"
    assert "hashFiles('pyproject.toml')" in restore["with"]["key"]
    # A venv saved without the extra is never restored as one holding it.
    assert "-dev-analysis-" in restore["with"]["key"]
    save = next(s for s in steps if s.get("uses", "").startswith("actions/cache/save@"))
    assert save["with"]["path"] == ".venv"
    assert save["with"]["key"] == "${{ steps.venv.outputs.cache-primary-key }}"
    # Saved straight after the install, so a red battery still saves it.
    assert steps.index(save) < next(i for i, s in enumerate(steps) if s.get("id") == "ruff")


def test_it_uploads_the_report_and_summary_named_for_the_commit(workflow):
    steps = _steps(workflow, "battery")
    upload = next(s for s in steps if s.get("uses", "").startswith("actions/upload-artifact@"))
    assert upload["if"] == "always()"
    assert "${{ github.sha }}" in upload["with"]["name"]
    assert upload["with"]["path"] == "${{ runner.temp }}/macos-battery/"
    runs = "\n".join(step.get("run", "") for step in steps)
    # Outside the checkout: the scan reads untracked files, and a junit report
    # carries the runner's hostname.
    assert '--junit "$RUNNER_TEMP/macos-battery/junit.xml"' in runs
    parts = "\n".join(step.get("run", "") for step in _steps(workflow))
    assert '--junitxml="$RUNNER_TEMP/macos-battery-parts/part-$PART/junit.xml"' in parts
    summary = next(s for s in steps if s.get("name") == "Summary")
    assert summary["if"] == "always()"
    assert "set -o pipefail" in summary["run"]
    assert '--notes "$OUT/parts.txt"' in summary["run"]
    assert '| tee "$OUT/summary.txt"' in summary["run"], "the line reaches the job log"
    assert '>> "$GITHUB_STEP_SUMMARY"' in summary["run"]
    assert '--sha "$SHA" --ruff "$RUFF" --suite "$SUITE" --scan "$SCAN"' in summary["run"]
    assert '--previous "$IDS/failing-ids.txt" --ids-out "$IDS/failing-ids.txt"' in summary["run"]
    assert summary["env"] == {
        "SHA": "${{ github.sha }}",
        "RUFF": "${{ steps.gather.outputs.ruff }}",
        "SUITE": "${{ steps.gather.outputs.suite }}",
        "SCAN": "${{ steps.gather.outputs.scan }}",
        "IDS": "${{ runner.temp }}/macos-battery-ids",
    }


def test_each_run_keeps_its_ids_where_the_next_reads_them_with_no_new_permission(workflow):
    """U1175: one cache entry per run, restored by prefix before the summary and
    saved after it, on the one path a cache entry's version is keyed on."""
    assert workflow["permissions"] == {"contents": "read"}
    steps = _steps(workflow, "battery")
    summary = next(i for i, s in enumerate(steps) if s.get("name") == "Summary")
    restore = next(s for s in steps if s.get("id") == "previous-ids")
    save = next(s for s in steps if s.get("id") == "save-ids")
    assert restore["uses"].startswith("actions/cache/restore@")
    assert save["uses"].startswith("actions/cache/save@")
    assert steps.index(restore) < summary < steps.index(save)
    assert restore["if"] == save["if"] == "always()"
    path = "${{ runner.temp }}/macos-battery-ids"
    assert restore["with"]["path"] == save["with"]["path"] == path
    assert restore["with"]["restore-keys"] == "macos-battery-ids-"
    assert save["with"]["key"] == "macos-battery-ids-${{ github.run_id }}-${{ github.run_attempt }}"
    assert restore["with"]["key"] == save["with"]["key"], "a run never restores its own entry"


def test_each_check_runs_whatever_the_one_before_it_said(workflow):
    checks = {
        step["id"]: step for step in _steps(workflow) if step.get("id") in {"ruff", "suite", "scan"}
    }
    assert set(checks) == {"ruff", "suite", "scan"}
    assert all(step["continue-on-error"] is True for step in checks.values())


@pytest.mark.parametrize(
    ("job", "said"), [("part", "steps.{}.outcome"), ("battery", "steps.gather.outputs.{}")]
)
def test_a_red_check_fails_the_run(workflow, job, said):
    verdict = _steps(workflow, job)[-1]
    assert verdict["if"] == "always()"
    expected = [
        f'test "${{{{ {said.format(check)} }}}}" = success' for check in ("ruff", "suite", "scan")
    ]
    assert verdict["run"].strip().splitlines() == expected


@pytest.fixture
def summary_module():
    spec = importlib.util.spec_from_file_location("macos_battery_summary_under_test", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _report(tmp_path: Path, cases: str) -> Path:
    path = tmp_path / "junit.xml"
    path.write_text(f"<testsuites><testsuite>{cases}</testsuite></testsuites>")
    return path


PASS = '<testcase classname="tests.test_a" name="test_ok"/>'
SKIP = '<testcase classname="tests.test_a" name="test_skip"><skipped/></testcase>'
FAIL = '<testcase classname="tests.test_b" name="test_bad"><failure/></testcase>'
ERROR = '<testcase classname="tests.test_c" name="test_err"><error/></testcase>'


def test_a_clean_run_reads_as_the_standing_battery_line(summary_module, tmp_path):
    report = _report(tmp_path, PASS * 2 + SKIP)
    line = summary_module.summary(report, SHA, "success", "success", "success")
    assert line.splitlines() == [
        f"macOS battery green at {SHA}: 2 passed, 1 skipped, ruff and scan clean",
        NO_COMPARISON,
    ]


def test_a_failing_test_reads_red_and_names_each_failing_id(summary_module, tmp_path):
    report = _report(tmp_path, PASS + SKIP + FAIL + ERROR)
    line = summary_module.summary(report, SHA, "success", "failure", "success")
    first, *ids = line.splitlines()
    assert first.startswith(f"macOS battery red at {SHA}: 1 passed, 2 failed, 1 skipped")
    assert ids == ["  tests.test_b::test_bad", "  tests.test_c::test_err", NO_COMPARISON]


@pytest.mark.parametrize("check", ["ruff", "suite", "scan"])
def test_any_check_that_did_not_succeed_reads_red(summary_module, tmp_path, check):
    outcomes = {"ruff": "success", "suite": "success", "scan": "success", check: "failure"}
    line = summary_module.summary(_report(tmp_path, PASS), SHA, **outcomes)
    assert line.startswith("macOS battery red")
    assert f"{check} failure" in line


def test_a_missing_or_empty_report_never_reads_green(summary_module, tmp_path):
    missing = summary_module.summary(tmp_path / "absent.xml", SHA, "success", "success", "success")
    assert missing.startswith("macOS battery red") and "no junit report" in missing
    empty = summary_module.summary(_report(tmp_path, ""), SHA, "success", "success", "success")
    assert empty.startswith("macOS battery red")


def test_the_script_prints_the_line_and_exits_zero(summary_module, tmp_path, capsys):
    argv = [str(_report(tmp_path, PASS)), "--sha", SHA, "--ruff", "success"]
    argv += ["--suite", "success", "--scan", "success"]
    assert summary_module.main(argv) == 0
    assert capsys.readouterr().out.startswith("macOS battery green")


def test_a_truncated_report_reads_as_no_report(summary_module, tmp_path):
    report = tmp_path / "junit.xml"
    report.write_text("<testsuites><testsuite><testcase name=")
    line = summary_module.summary(report, SHA, "success", "success", "success")
    assert line.startswith("macOS battery red") and "no junit report" in line


def test_a_failing_test_reads_red_even_when_every_step_says_success(summary_module, tmp_path):
    line = summary_module.summary(
        _report(tmp_path, PASS + FAIL), SHA, "success", "success", "success"
    )
    assert line.startswith(f"macOS battery red at {SHA}: 1 passed, 1 failed")


# What is new since the run before (U1175).

NO_COMPARISON = "  no earlier run's failing ids were found, so nothing is compared"
EARLIER = "b" * 40
OTHER = '<testcase classname="tests.test_d" name="test_other"><failure/></testcase>'


def _record(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "previous" / "failing-ids.txt"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return path


def _earlier(tmp_path: Path, *ids: str) -> Path:
    return _record(tmp_path, "".join(f"{line}\n" for line in [f"{HEADER}{EARLIER}", *ids]))


HEADER = "# macOS battery failing ids at "


def test_the_line_names_the_ids_new_and_gone_since_the_run_before_in_order(
    summary_module, tmp_path
):
    previous = _earlier(
        tmp_path, "tests.test_z::test_fixed", "tests.test_b::test_bad", "tests.test_y::test_gone"
    )
    report = _report(tmp_path, PASS + OTHER + FAIL + ERROR)
    line = summary_module.summary(report, SHA, "success", "failure", "success", previous=previous)
    tail = line.splitlines()[4:]
    assert tail == [
        f"  new since {EARLIER}: 2",
        "    tests.test_d::test_other",
        "    tests.test_c::test_err",
        f"  gone since {EARLIER}: 2",
        "    tests.test_z::test_fixed",
        "    tests.test_y::test_gone",
    ]


def test_the_same_ids_as_the_run_before_read_as_nothing_new(summary_module, tmp_path):
    previous = _earlier(tmp_path, "tests.test_b::test_bad")
    line = summary_module.summary(
        _report(tmp_path, PASS + FAIL), SHA, "success", "failure", "success", previous=previous
    )
    assert line.splitlines()[2:] == [f"  new since {EARLIER}: 0", f"  gone since {EARLIER}: 0"]


def test_a_green_run_after_a_red_one_names_what_is_gone(summary_module, tmp_path):
    previous = _earlier(tmp_path, "tests.test_b::test_bad", "tests.test_c::test_err")
    line = summary_module.summary(
        _report(tmp_path, PASS), SHA, "success", "success", "success", previous=previous
    )
    assert line.splitlines() == [
        f"macOS battery green at {SHA}: 1 passed, 0 skipped, ruff and scan clean",
        f"  new since {EARLIER}: 0",
        f"  gone since {EARLIER}: 2",
        "    tests.test_b::test_bad",
        "    tests.test_c::test_err",
    ]


@pytest.mark.parametrize(
    "written",
    [
        None,
        "",
        "tests.test_b::test_bad\n",
        f"{HEADER}\n",
        f"# macOS battery report unread at {EARLIER}\n",
        b"\xff\xfe\x00 not text",
        "directory",
    ],
    ids=["missing", "empty", "no-header", "no-commit", "unread-report", "not-text", "a-directory"],
)
def test_a_missing_or_unreadable_earlier_record_reads_as_no_comparison(
    summary_module, tmp_path, written
):
    """Never as nothing new: a record that cannot be read is no evidence of no change."""
    path = tmp_path / "previous" / "failing-ids.txt"
    path.parent.mkdir(parents=True)
    if isinstance(written, bytes):
        path.write_bytes(written)
    elif written == "directory":
        path.mkdir()
    elif written is not None:
        path.write_text(written)
    for outcome, cases in (("failure", PASS + FAIL), ("success", PASS)):
        line = summary_module.summary(
            _report(tmp_path, cases), SHA, "success", outcome, "success", previous=path
        )
        assert line.splitlines()[-1] == NO_COMPARISON, line
        assert "new since" not in line and "gone since" not in line


def test_each_run_writes_the_record_the_next_run_reads(summary_module, tmp_path):
    """One path for both, read before it is written, as the workflow passes it."""
    record = tmp_path / "ids" / "failing-ids.txt"
    summary_module.summary(
        _report(tmp_path, PASS + FAIL), EARLIER, "success", "failure", "success",
        previous=record, ids_out=record,
    )
    assert record.read_text() == f"{HEADER}{EARLIER}\ntests.test_b::test_bad\n"
    line = summary_module.summary(
        _report(tmp_path, PASS + OTHER), SHA, "success", "failure", "success",
        previous=record, ids_out=record,
    )
    assert line.splitlines()[2:] == [
        f"  new since {EARLIER}: 1",
        "    tests.test_d::test_other",
        f"  gone since {EARLIER}: 1",
        "    tests.test_b::test_bad",
    ]
    assert record.read_text() == f"{HEADER}{SHA}\ntests.test_d::test_other\n"


def test_a_run_with_no_report_leaves_a_record_the_next_reads_as_no_comparison(
    summary_module, tmp_path
):
    record = tmp_path / "ids" / "failing-ids.txt"
    first = summary_module.summary(
        tmp_path / "absent.xml", EARLIER, "success", "failure", "success",
        previous=record, ids_out=record,
    )
    assert first.splitlines()[-1] == "  this run read no failing ids, so nothing is compared"
    line = summary_module.summary(
        _report(tmp_path, PASS + FAIL), SHA, "success", "failure", "success", previous=record
    )
    assert line.splitlines()[-1] == NO_COMPARISON


def test_the_script_takes_the_record_paths(summary_module, tmp_path, capsys):
    previous = _earlier(tmp_path, "tests.test_b::test_bad")
    out = tmp_path / "next" / "failing-ids.txt"
    argv = [str(_report(tmp_path, PASS)), "--sha", SHA, "--ruff", "success"]
    argv += ["--suite", "success", "--scan", "success", "--previous", str(previous)]
    argv += ["--ids-out", str(out)]
    assert summary_module.main(argv) == 0
    assert f"  gone since {EARLIER}: 1" in capsys.readouterr().out
    assert out.read_text() == f"{HEADER}{SHA}\n"


# The two parts (U1222).


def test_a_run_with_a_part_missing_names_what_it_read_and_compares_nothing(
    summary_module, tmp_path
):
    """Its ids are some of the failing ones, so a gone id could be one that never ran."""
    record = _earlier(tmp_path, "tests.test_z::test_other_part")
    line = summary_module.summary(
        _report(tmp_path, PASS + FAIL), SHA, "missing", "missing", "missing",
        previous=record, ids_out=record,
    )
    assert line.splitlines() == [
        f"macOS battery red at {SHA}: 1 passed, 1 failed, 0 skipped, "
        "ruff missing, suite missing, scan missing",
        "  tests.test_b::test_bad",
        "  a part of this run left no report, so nothing is compared",
    ]
    assert record.read_text() == f"# macOS battery report unread at {SHA}\n"


def test_the_notes_on_the_parts_come_last_and_leave_the_verdict_first(
    summary_module, tmp_path, capsys
):
    notes = tmp_path / "parts.txt"
    notes.write_text("  part 1 of 2 took 30 of its 90 minutes\n")
    argv = [str(_report(tmp_path, PASS)), "--sha", SHA, "--ruff", "success"]
    argv += ["--suite", "success", "--scan", "success", "--notes"]
    assert summary_module.main([*argv, str(notes)]) == 0
    said = capsys.readouterr().out.splitlines()
    assert said[0].startswith("macOS battery green")
    assert said[-1] == "  part 1 of 2 took 30 of its 90 minutes"
    assert summary_module.main([*argv, str(tmp_path / "absent.txt")]) == 0
