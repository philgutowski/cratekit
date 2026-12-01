"""The nightly macOS battery workflow and its one line verdict (U1005)."""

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


def _steps(workflow: dict) -> list[dict]:
    (job,) = workflow["jobs"].values()
    return job["steps"]


def test_it_runs_on_macos(workflow):
    (job,) = workflow["jobs"].values()
    assert job["runs-on"].startswith("macos")


def test_it_runs_nightly_and_on_demand_and_never_on_a_pull_request(workflow):
    triggers = _triggers(workflow)
    assert set(triggers) == {"schedule", "workflow_dispatch"}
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


def test_it_installs_the_dev_extras_and_caches_the_venv_by_dependency_digest(workflow):
    steps = _steps(workflow)
    assert any(".venv/bin/pip install -e '.[dev]'" in step.get("run", "") for step in steps)
    restore = next(s for s in steps if s.get("uses", "").startswith("actions/cache/restore@"))
    assert restore["with"]["path"] == ".venv"
    assert "hashFiles('pyproject.toml')" in restore["with"]["key"]
    save = next(s for s in steps if s.get("uses", "").startswith("actions/cache/save@"))
    assert save["with"]["path"] == ".venv"
    assert save["with"]["key"] == "${{ steps.venv.outputs.cache-primary-key }}"
    # Saved straight after the install, so a red battery still saves it.
    assert steps.index(save) < next(i for i, s in enumerate(steps) if s.get("id") == "ruff")


def test_it_uploads_the_report_and_summary_named_for_the_commit(workflow):
    steps = _steps(workflow)
    upload = next(s for s in steps if s.get("uses", "").startswith("actions/upload-artifact@"))
    assert upload["if"] == "always()"
    assert "${{ github.sha }}" in upload["with"]["name"]
    assert upload["with"]["path"] == "${{ runner.temp }}/macos-battery/"
    runs = "\n".join(step.get("run", "") for step in steps)
    # Outside the checkout: the scan reads untracked files, and a junit report
    # carries the runner's hostname.
    assert '--junitxml="$RUNNER_TEMP/macos-battery/junit.xml"' in runs
    summary = next(s for s in steps if s.get("name") == "Summary")
    assert summary["if"] == "always()"
    assert "set -o pipefail" in summary["run"]
    assert '| tee "$OUT/summary.txt"' in summary["run"], "the line reaches the job log"
    assert '>> "$GITHUB_STEP_SUMMARY"' in summary["run"]
    assert '--sha "$SHA" --ruff "$RUFF" --suite "$SUITE" --scan "$SCAN"' in summary["run"]
    assert summary["env"] == {
        "SHA": "${{ github.sha }}",
        "RUFF": "${{ steps.ruff.outcome }}",
        "SUITE": "${{ steps.suite.outcome }}",
        "SCAN": "${{ steps.scan.outcome }}",
    }


def test_each_check_runs_whatever_the_one_before_it_said(workflow):
    checks = {
        step["id"]: step for step in _steps(workflow) if step.get("id") in {"ruff", "suite", "scan"}
    }
    assert set(checks) == {"ruff", "suite", "scan"}
    assert all(step["continue-on-error"] is True for step in checks.values())


def test_a_red_check_fails_the_run(workflow):
    verdict = _steps(workflow)[-1]
    assert verdict["if"] == "always()"
    expected = [
        f'test "${{{{ steps.{check}.outcome }}}}" = success' for check in ("ruff", "suite", "scan")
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
    assert line == f"macOS battery green at {SHA}: 2 passed, 1 skipped, ruff and scan clean"


def test_a_failing_test_reads_red_and_names_each_failing_id(summary_module, tmp_path):
    report = _report(tmp_path, PASS + SKIP + FAIL + ERROR)
    line = summary_module.summary(report, SHA, "success", "failure", "success")
    first, *ids = line.splitlines()
    assert first.startswith(f"macOS battery red at {SHA}: 1 passed, 2 failed, 1 skipped")
    assert ids == ["  tests.test_b::test_bad", "  tests.test_c::test_err"]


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
