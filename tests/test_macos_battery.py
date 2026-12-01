"""U1005: the nightly macOS battery workflow and the one line it reports."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
WORKFLOW = ROOT / ".github" / "workflows" / "macos-battery.yml"
SCRIPT = ROOT / "scripts" / "macos_battery.py"


@pytest.fixture(scope="module")
def workflow():
    text = WORKFLOW.read_text()
    data = yaml.safe_load(text)
    # YAML 1.1 reads a bare `on` key as True.
    data["on"] = data.pop(True, data.get("on"))
    return text, data


@pytest.fixture(scope="module")
def battery():
    spec = importlib.util.spec_from_file_location("macos_battery_under_test", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _steps(data):
    return data["jobs"]["battery"]["steps"]


def test_it_runs_on_macos_nightly_and_on_demand_never_on_a_pull_request(workflow):
    _, data = workflow
    triggers = data["on"]
    assert set(triggers) == {"schedule", "workflow_dispatch"}, "never pull_request or push (cost)"
    (entry,) = triggers["schedule"]
    minute, hour, day, month, weekday = entry["cron"].split()
    assert (day, month, weekday) == ("*", "*", "*"), "nightly means every day"
    assert minute.isdigit() and hour.isdigit(), "once a night, at one time"
    assert data["jobs"]["battery"]["runs-on"].startswith("macos")


def test_it_runs_the_three_battery_commands(workflow):
    _, data = workflow
    runs = "\n".join(step.get("run", "") for step in _steps(data))
    assert ".venv/bin/ruff check src tests scripts" in runs
    assert ".venv/bin/python -m pytest" in runs
    assert ".venv/bin/python scripts/scan_repo.py" in runs
    assert "pip install -e '.[dev]'" in runs, "installed as DEVELOPING says, with the dev extras"
    suite = next(s for s in _steps(data) if s.get("id") == "suite")["run"]
    pytest_args = suite.split("-m pytest", 1)[1]
    for word in ("-k ", "--deselect", "--ignore", "-m "):
        assert word not in pytest_args, "the workflow adds no skip of its own"


def test_no_step_reads_a_secret(workflow):
    text, data = workflow
    assert "secrets." not in text
    assert data["permissions"] == {"contents": "read"}


def test_the_venv_is_cached_by_the_digest_of_the_pins(workflow):
    _, data = workflow
    cache = next(s for s in _steps(data) if s.get("uses", "").startswith("actions/cache"))
    assert cache["with"]["path"] == ".venv"
    assert "hashFiles('pyproject.toml')" in cache["with"]["key"]
    assert "python-version" in cache["with"]["key"], "a venv names its interpreter"


def test_the_report_is_uploaded_and_the_verdict_reaches_the_commit(workflow):
    _, data = workflow
    steps = _steps(data)
    for step_id in ("ruff", "suite", "scan"):
        step = next(s for s in steps if s.get("id") == step_id)
        assert step.get("continue-on-error") is True, f"{step_id} must not stop the others"
    summary = next(s for s in steps if s.get("id") == "summary")
    assert "scripts/macos_battery.py" in summary["run"]
    assert summary.get("shell") == "bash", "the tee needs pipefail, or a red line reads green"
    upload = next(s for s in steps if s.get("uses", "").startswith("actions/upload-artifact"))
    assert upload["if"] == "${{ !cancelled() }}", "a red night uploads its report too"
    assert upload["with"]["path"] == "macos-battery/"
    verdict = steps[-1]
    assert verdict["if"] == "steps.summary.outcome != 'success'"
    assert "exit 1" in verdict["run"]


JUNIT = """<?xml version="1.0" encoding="utf-8"?>
<testsuites><testsuite name="pytest" errors="{errors}" failures="{failures}"
skipped="2" tests="10" time="1.0">
<testcase classname="tests.test_a" name="test_one"/>
{cases}
</testsuite></testsuites>
"""


def _junit(tmp_path, failures=0, errors=0):
    cases = "".join(
        f'<testcase classname="tests.test_b" name="test_f{i}"><failure message="x"/></testcase>'
        for i in range(failures)
    ) + "".join(
        f'<testcase classname="tests.test_c" name="test_e{i}"><error message="x"/></testcase>'
        for i in range(errors)
    )
    path = tmp_path / "junit.xml"
    path.write_text(JUNIT.format(failures=failures, errors=errors, cases=cases))
    return path


def _run(battery, tmp_path, junit, **outcomes):
    args = {"ruff": "success", "suite": "success", "scan": "success"} | outcomes
    out = tmp_path / "out"
    argv = [str(junit), "--sha", "abc123", "--out", str(out)]
    for key, value in args.items():
        argv += [f"--{key}", value]
    code = battery.main(argv)
    return code, (out / "summary.txt").read_text(), (out / "failures.txt").read_text()


def test_a_clean_run_writes_the_standing_batterys_green_line(battery, tmp_path):
    code, summary, failures = _run(battery, tmp_path, _junit(tmp_path))
    assert code == 0
    assert summary == "macOS battery green at abc123: 8 passed, 2 skipped, ruff and scan clean\n"
    assert failures == ""


def test_a_failure_and_an_error_are_red_and_named(battery, tmp_path):
    junit = _junit(tmp_path, failures=1, errors=1)
    code, summary, failures = _run(battery, tmp_path, junit, suite="failure")
    assert code == 1
    assert summary.startswith("macOS battery red at abc123: 6 passed, 2 failed, 2 skipped")
    assert failures.splitlines() == ["tests.test_b::test_f0", "tests.test_c::test_e0"]


@pytest.mark.parametrize("step", ["ruff", "suite", "scan"])
def test_any_red_step_is_red_even_with_a_clean_report(battery, tmp_path, step):
    code, summary, _ = _run(battery, tmp_path, _junit(tmp_path), **{step: "failure"})
    assert code == 1
    assert summary.startswith("macOS battery red at abc123")
    if step != "suite":
        assert f"{step} red" in summary


@pytest.mark.parametrize("content", [None, "not xml", "<other/>"])
def test_a_missing_or_unreadable_report_is_red_never_green(battery, tmp_path, content):
    junit = tmp_path / "junit.xml"
    if content is not None:
        junit.write_text(content)
    code, summary, failures = _run(battery, tmp_path, junit)
    assert code == 1
    assert "no readable junit report" in summary
    assert failures == ""
