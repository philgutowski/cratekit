"""The release workflow: dispatched by hand, a dry run by default, a cut only over green (U1181)."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
WORKFLOW = ROOT / ".github" / "workflows" / "release.yml"
NIGHTLY = ROOT / ".github" / "workflows" / "macos-battery.yml"
SHA = "a" * 40


def _load(path: Path) -> dict:
    loaded = yaml.safe_load(path.read_text())
    # YAML 1.1 reads the bare key `on` as True.
    loaded["on"] = loaded.pop(True, loaded.get("on"))
    return loaded


@pytest.fixture(scope="module")
def workflow() -> dict:
    return _load(WORKFLOW)


def _step(job: dict, name: str) -> dict:
    (found,) = [s for s in job["steps"] if s.get("name") == name]
    return found


def _uses(job: dict, action: str) -> dict:
    (found,) = [s for s in job["steps"] if s.get("uses", "").startswith(f"{action}@")]
    return found


def test_a_dispatch_by_hand_is_the_only_trigger(workflow):
    assert set(workflow["on"]) == {"workflow_dispatch"}


def test_the_inputs_and_their_defaults(workflow):
    inputs = workflow["on"]["workflow_dispatch"]["inputs"]
    assert set(inputs) == {"bump", "sha", "cut"}
    assert inputs["bump"]["type"] == "choice"
    assert inputs["bump"]["options"] == ["patch", "minor", "major"]
    assert inputs["bump"]["required"] is True and "default" not in inputs["bump"]
    assert inputs["sha"]["type"] == "string"
    assert inputs["sha"]["required"] is True and "default" not in inputs["sha"]
    assert inputs["cut"]["type"] == "boolean" and inputs["cut"]["default"] is False


def test_only_the_cut_job_may_write_and_no_secret_is_read(workflow):
    assert workflow["permissions"] == {"contents": "read"}
    jobs = workflow["jobs"]
    assert set(jobs) == {"plan", "battery", "cut"}
    assert jobs["cut"]["permissions"] == {"contents": "write", "pull-requests": "read"}
    assert jobs["plan"]["permissions"] == {"contents": "read", "pull-requests": "read"}
    assert "permissions" not in jobs["battery"], "the workflow's read only default"
    assert "secrets" not in WORKFLOW.read_text()


def test_the_cut_runs_only_when_asked_and_only_over_a_green_battery(workflow):
    """`== true` on purpose: the string 'false' alone would read as true in an `if`."""
    cut = workflow["jobs"]["cut"]
    assert cut["needs"] == ["plan", "battery"]
    assert cut["if"] == (
        "${{ inputs.cut == true && needs.plan.result == 'success' "
        "&& needs.battery.result == 'success' }}"
    )
    assert not any("if" in step or "continue-on-error" in step for step in cut["steps"])


def test_a_dry_run_writes_no_version_and_pushes_nothing(workflow):
    jobs = workflow["jobs"]
    dry = {name: job for name, job in jobs.items() if "inputs.cut" not in job.get("if", "")}
    assert set(dry) == {"plan", "battery"}
    runs = "\n".join(step.get("run", "") for step in jobs["plan"]["steps"])
    assert "scripts/release.py plan" in runs
    for written in ("release.py cut", "git push", "git tag", "git commit", "gh api"):
        assert written not in runs, written
    everything = WORKFLOW.read_text()
    assert everything.count("python scripts/release.py cut") == 1


def test_the_battery_is_the_nightly_run_itself_and_not_a_copy(workflow):
    battery = workflow["jobs"]["battery"]
    assert battery == {"needs": "plan", "uses": "./.github/workflows/macos-battery.yml"}
    nightly = _load(NIGHTLY)
    assert "workflow_call" in nightly["on"] and not nightly["on"]["workflow_call"]
    assert "-m pytest" not in "\n".join(
        step.get("run", "") for job in workflow["jobs"].values() for step in job.get("steps", ())
    )


def test_the_cut_is_on_the_branch_main_with_full_history(workflow):
    checkout = _uses(workflow["jobs"]["cut"], "actions/checkout")
    assert checkout["with"] == {"ref": "main", "fetch-depth": 0}
    assert _uses(workflow["jobs"]["plan"], "actions/checkout")["with"] == {"fetch-depth": 0}


def test_the_cut_reads_the_line_this_runs_battery_uploaded_and_the_judged_commit(workflow):
    cut = workflow["jobs"]["cut"]
    download = _uses(cut, "actions/download-artifact")["with"]
    upload = next(
        step["with"]
        for step in _load(NIGHTLY)["jobs"]["battery"]["steps"]
        if step.get("uses", "").startswith("actions/upload-artifact@")
    )
    assert download["name"] == upload["name"]
    assert download["path"] == "${{ runner.temp }}/macos-battery", "outside the clean checkout"
    step = _step(cut, "Cut")
    command = " ".join(step["run"].replace("\\\n", " ").split())
    assert (
        'python scripts/release.py cut --bump "$BUMP" --expect "$SHA" '
        '--battery-line "$RUNNER_TEMP/macos-battery/summary.txt"'
    ) in command
    assert "--mac-battery" not in command and ".cloud-battery" not in WORKFLOW.read_text()
    assert step["env"] == {
        "BUMP": "${{ inputs.bump }}",
        "SHA": "${{ inputs.sha }}",
        "GH_TOKEN": "${{ github.token }}",
    }


def test_no_input_is_pasted_into_a_script(workflow):
    for job in workflow["jobs"].values():
        for step in job.get("steps", ()):
            assert "${{" not in step.get("run", ""), step.get("name")


def test_one_run_at_a_time_and_none_cancelled(workflow):
    assert workflow["concurrency"] == {"group": "release", "cancel-in-progress": False}


def _bash(step: dict, cwd: Path, path: str | None = None, **env: str) -> tuple[int, str, str]:
    """One step's script as the runner runs it, with its exit code, log and run summary."""
    summary = cwd / "step-summary.md"
    summary.touch()
    done = subprocess.run(
        ["bash", "-e", "-c", step["run"]], cwd=cwd, capture_output=True, text=True, check=False,
        env={"PATH": path or os.environ["PATH"], "GITHUB_STEP_SUMMARY": str(summary),
             "RUNNER_TEMP": str(cwd), "HOME": str(cwd), **env},
    )
    return done.returncode, done.stdout + done.stderr, summary.read_text()


@pytest.mark.parametrize(
    ("ref", "sha", "words"),
    [
        ("refs/heads/main", SHA, None),
        ("refs/heads/cloud/9-x", SHA, "not refs/heads/main"),
        ("refs/heads/main", "b" * 40, f"judged on '{'b' * 40}' and main is at {SHA}"),
        ("refs/heads/main", SHA[:12], "judged on"),
        ("refs/heads/main", "", "judged on"),
    ],
    ids=["judged", "a-branch", "another-commit", "short", "empty"],
)
def test_a_run_on_another_branch_or_commit_stops_before_the_battery(
    workflow, tmp_path, ref, sha, words
):
    step = workflow["jobs"]["plan"]["steps"][0]
    assert step["env"] == {"SHA": "${{ inputs.sha }}"}
    code, log, summary = _bash(step, tmp_path, SHA=sha, GITHUB_REF=ref, GITHUB_SHA=SHA)
    if words is None:
        assert (code, log, summary) == (0, "", "")
    else:
        assert code == 1 and words in log and words in summary


def _fake_python(tmp_path: Path, says: str, code: int) -> str:
    """A PATH whose `python` records its arguments, prints and exits; git only records."""
    folder = tmp_path / "bin"
    folder.mkdir()
    (tmp_path / "says.txt").write_text(says)
    (folder / "python").write_text(
        f'#!/bin/sh\nprintf "%s\\n" "$@" > "{tmp_path}/argv.txt"\n'
        f'cat "{tmp_path}/says.txt"\nexit {code}\n'
    )
    (folder / "git").write_text(f'#!/bin/sh\necho "$@" >> "{tmp_path}/git.txt"\n')
    for tool in folder.iterdir():
        tool.chmod(0o755)
    return f"{folder}{os.pathsep}{os.environ['PATH']}"


@pytest.mark.parametrize("code", [0, 1], ids=["planned", "refused"])
def test_the_summary_carries_the_plan_and_a_plan_that_failed_stops_the_run(
    workflow, tmp_path, code
):
    says = "current version 0.1.0, last tag v0.1.0\nproposed bump: minor, v0.1.0 to v0.2.0\n"
    says = says if code == 0 else "release: this clone is shallow\n"
    step = _step(workflow["jobs"]["plan"], "Plan")
    seen, log, summary = _bash(step, tmp_path, _fake_python(tmp_path, says, code))
    assert seen == code and says in log and says in summary


@pytest.mark.parametrize("code", [0, 1], ids=["released", "refused"])
def test_the_summary_carries_what_the_cut_said_and_a_refusal_fails_the_run(
    workflow, tmp_path, code
):
    released = "released v0.2.0: https://example.invalid/r\n"
    says = released if code == 0 else "release: refused\n  the working tree is not clean\n"
    path = _fake_python(tmp_path, says, code)
    step = _step(workflow["jobs"]["cut"], "Cut")
    seen, log, summary = _bash(step, tmp_path, path, BUMP="minor", SHA=SHA)
    assert seen == code and says in log
    assert summary.count(released) == (2 if code == 0 else 0)
    assert ("No release was published" in summary) is (code == 1)
    assert says in summary
    # A runner has no identity of its own, and a commit without one is refused.
    configured = (tmp_path / "git.txt").read_text()
    assert "config user.name github-actions[bot]\n" in configured
    assert "config user.email 41898282+github-actions[bot]@users.noreply.github.com\n" in configured
    assert (tmp_path / "argv.txt").read_text().split() == [
        "scripts/release.py", "cut", "--bump", "minor", "--expect", SHA,
        "--battery-line", f"{tmp_path}/macos-battery/summary.txt",
    ]


def test_the_skill_dispatches_the_commit_its_plan_read():
    """`plan` fetches, so `origin/main` may hold a landing the judged plan never listed."""
    skill = (ROOT / ".claude" / "skills" / "release" / "SKILL.md").read_text()
    assert "    SHA=$(git rev-parse HEAD)\n" in skill
    assert "SHA=$(git rev-parse origin/main)" not in skill
