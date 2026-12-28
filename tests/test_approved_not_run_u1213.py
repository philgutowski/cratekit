"""U1213: an approved job nobody ran says so, and ``crate status --owed`` names it.

A sitting answered an adoption and a move, ran neither job, and recorded the
tracks as filed. The envelope that queues now warns with the command that runs
the job, the owed list carries the job until it is run, and an adoption whose
plan has moved closes instead of staying queued for ever.
"""

from __future__ import annotations

import dataclasses
import os
import shlex
from pathlib import Path

import pytest

from cratekit.cli import gates
from cratekit.cli import jobs as cli_jobs
from cratekit.core import config, jobs
from cratekit.core.cause import refuse
from cratekit.core.exit_codes import ExitCode
from tests.cli_drive import approve_and_queue, approved_not_run, drive
from tests.test_adopt_move import GATE as MOVE_GATE
from tests.test_adopt_move import VERB as MOVE
from tests.test_adopt_move import _file_in, _rows, moved  # noqa: F401
from tests.test_adopt_workers import (  # noqa: F401
    APPLY,
    GATE,
    _memberships,
    _platform_seams,
    _sql,
    cut_over,
    library,
    machine,
    silence,
)
from tests.test_status_glance import _tree, backed_up
from tests.test_status_glance import cfg as cfg  # noqa: PLC0414 - the fixture
from tests.test_status_glance import platform as platform  # noqa: PLC0414
from tests.test_status_owed import _unread, kinds, owed_of

KIND = "approved-not-run"

#: The job identifiers here are made up.
RUN = "2026-12-01T00:00:00Z-aaaaaaaaaaaaaaaa"


def _queue_twice(verb: list[str], gate: str, *, rehearse: bool = False):
    """One plan approved in two runs, each with a job of its own."""
    first = approve_and_queue(verb, gate, rehearse=rehearse)
    return first, approve_and_queue(verb, gate)


def _state(job_id: str) -> jobs.JobState:
    with jobs.open_store() as store:
        return jobs.get(store, job_id).state


def _run(command: str) -> tuple[int, dict]:
    """Run the command a warning or an entry names, as a person types it."""
    program, *argv = shlex.split(command)
    assert program == "crate"
    return drive(argv)


def _queued(verb: list[str], gate: str, *, rehearse: bool = False) -> tuple[str, dict]:
    """Approve, queue and stop: the answered run and the queueing envelope."""
    if rehearse:
        assert drive([*verb, "--rehearse"])[0] == int(ExitCode.OK)
    run_id = drive(verb)[1]["run_id"]
    assert drive(["run", "decide", run_id, gate, "approve", "--actor", "a-person"])[0] == 0
    code, envelope = drive(["--run", run_id, *verb])
    assert code == int(ExitCode.OK), envelope
    assert envelope["data"]["state"] == "queued"
    return run_id, envelope


# ── Approve and stop, then run it ───────────────────────────────────────────


@pytest.mark.parametrize("seeded, verb, gate, rehearse", [
    ("cut_over", APPLY, GATE, False),
    ("moved", MOVE, MOVE_GATE, True),
], ids=["adopt.apply", "adopt.move"])
def test_an_approval_that_only_queued_says_so_until_its_command_is_run(
    request, seeded, verb, gate, rehearse
):
    cfg = request.getfixturevalue(seeded)
    before = _rows(cfg)
    run_id, envelope = _queued(verb, gate, rehearse=rehearse)
    job_id = envelope["data"]["job_id"]
    command = f"crate --run {run_id} {' '.join(verb)} --job {job_id}"

    (warning,) = [one for one in envelope["warnings"] if one["code"] == KIND]
    assert "nothing is written yet" in warning["message"]
    assert job_id in warning["message"] and warning["message"].endswith(command)
    assert _rows(cfg) == before, "an approval alone wrote something"

    (owed,) = approved_not_run()
    assert owed["count"] == 1 and owed["command"] == command
    for said in (".".join(verb), job_id, run_id, jobs.timestamp()[:7], "never run"):
        assert said in owed["detail"], owed
    assert _state(job_id) is jobs.JobState.QUEUED, "reading what is owed moved the job"

    code, done = _run(owed["command"])
    assert code == int(ExitCode.OK), done
    assert done["data"]["state"] == "succeeded"
    assert KIND not in {one["code"] for one in done["warnings"]}
    assert _rows(cfg) != before
    assert approved_not_run() == []


# ── The plan applied another way ────────────────────────────────────────────


@pytest.mark.parametrize("seeded, verb, gate, rehearse", [
    ("cut_over", APPLY, GATE, False),
    ("moved", MOVE, MOVE_GATE, True),
], ids=["adopt.apply", "adopt.move"])
def test_a_plan_another_run_applied_leaves_the_old_job_nothing_to_write(
    request, seeded, verb, gate, rehearse
):
    cfg = request.getfixturevalue(seeded)
    (_run_a, old), (_run_b, new) = _queue_twice(verb, gate, rehearse=rehearse)
    by_job = {shlex.split(one["command"])[-1]: one["command"] for one in approved_not_run()}
    assert set(by_job) == {old, new}, "one entry per job"
    assert _run(by_job[new])[0] == int(ExitCode.OK)
    after = _rows(cfg)

    code, settled = _run(by_job[old])

    assert _rows(cfg) == after, "the old job wrote its plan again"
    assert code == int(ExitCode.OK), settled
    assert _state(old) is jobs.JobState.SUCCEEDED
    assert approved_not_run() == []


def test_an_adoption_whose_plan_moved_closes_with_its_refusal_and_writes_nothing(cut_over):  # noqa: F811
    """Its worker could only refuse it, and left queued it was owed for ever."""
    _run_id, job_id = approve_and_queue(APPLY, GATE)
    (owed,) = approved_not_run()
    _sql(cut_over, "DELETE FROM djmdContent WHERE ID = ?", ("r-two",))

    code, refused = _run(owed["command"])

    assert code == int(ExitCode.DECISION_STALE), refused
    assert refused["cause"]["reason"] == "decision-stale"
    # Not the gate's own stale, which would ask for an answer that runs nothing.
    assert "options" not in refused["cause"]["detail"]
    assert any("crate adopt apply" in step for step in refused["cause"]["remediation"]["steps"])
    assert _memberships(cut_over) == {}
    assert _state(job_id) is jobs.JobState.FAILED
    with jobs.open_store() as store:
        assert [one.state for one in jobs.items(store, job_id)] == [jobs.ItemState.FAILED]
    assert approved_not_run() == []
    # Run again, it says the same and never asks the gate.
    again, said = _run(owed["command"])
    assert (again, said["cause"]["message"]) == (code, refused["cause"]["message"])


def test_a_move_whose_track_was_filed_elsewhere_refuses_and_leaves_the_list(moved):  # noqa: F811
    from tests.test_adopt_move import LOW

    _run_id, job_id = approve_and_queue(MOVE, MOVE_GATE, rehearse=True)
    (owed,) = approved_not_run()
    _file_in(moved, "m-med-reads-high", LOW)
    before = _rows(moved)

    code, refused = _run(owed["command"])

    assert code != int(ExitCode.OK)
    assert refused["cause"]["inner"]["reason"] == "decision-stale", refused
    assert _rows(moved) == before
    assert _state(job_id) is jobs.JobState.FAILED
    assert approved_not_run() == []


def _away(cfg: config.Config) -> tuple[Path, Path]:
    path = Path(cfg.library.root) / "Music" / "two.flac"
    return path, path.with_name("two.flac.away")


def test_a_file_away_for_one_run_leaves_the_approved_job_to_finish(cut_over):  # noqa: F811
    """Review round one: unreadable for a moment is not a plan that moved."""
    _run_id, job_id = approve_and_queue(APPLY, GATE)
    (owed,) = approved_not_run()
    here, away = _away(cut_over)
    here.rename(away)

    code, refused = _run(owed["command"])

    assert code == int(ExitCode.DECISION_STALE), refused
    assert refused["cause"]["detail"]["unread"] == ["r-two"]
    assert "stays queued" in refused["cause"]["message"]
    assert "options" not in refused["cause"]["detail"]
    assert _memberships(cut_over) == {}
    assert _state(job_id) is jobs.JobState.QUEUED and approved_not_run() == [owed]

    away.rename(here)
    code, done = _run(owed["command"])
    assert code == int(ExitCode.OK), done
    assert approved_not_run() == []


def test_a_file_already_away_at_the_approval_does_not_keep_a_moved_plan(cut_over):  # noqa: F811
    """Neither was ever in the plan, so neither holds the job open once one is back."""
    here, away = _away(cut_over)
    here.rename(away)
    _run_id, job_id = approve_and_queue(APPLY, GATE)
    with jobs.open_store() as store:
        assert jobs.get(store, job_id).payload["unread"] == {
            "files": ["r-missing", "r-two"], "tags": ["r-one"],
        }
    (owed,) = approved_not_run()
    away.rename(here)
    assert _run(owed["command"])[0] == int(ExitCode.DECISION_STALE)
    assert _state(job_id) is jobs.JobState.FAILED


def test_a_tag_that_stopped_reading_leaves_the_approved_job_queued(cut_over, monkeypatch):  # noqa: F811
    """The approved plan read both energy tags, and this run reads neither."""
    from cratekit.adopt import apply_cli

    real = apply_cli.current_plan

    def tagged(*args, **kwargs):
        plan = real(*args, **kwargs)
        return dataclasses.replace(plan, entries=tuple(
            dataclasses.replace(entry, energy=5, energy_unreadable=False)
            for entry in plan.entries
        ))

    with monkeypatch.context() as patched:
        patched.setattr(apply_cli, "current_plan", tagged)
        _run_id, job_id = approve_and_queue(APPLY, GATE)
    (owed,) = approved_not_run()
    _code, refused = _run(owed["command"])
    assert refused["cause"]["detail"]["unread"] == ["r-one", "r-two"], refused
    assert _state(job_id) is jobs.JobState.QUEUED


def test_an_unreadable_tree_is_no_evidence_that_the_plan_moved(cut_over, monkeypatch):  # noqa: F811
    from cratekit.adopt import apply_cli
    from cratekit.adopt import plan as adopt_plan

    _run_id, job_id = approve_and_queue(APPLY, GATE)
    (owed,) = approved_not_run()
    real = apply_cli.current_plan
    with monkeypatch.context() as patched:
        patched.setattr(
            apply_cli, "current_plan",
            lambda *args, **kwargs: dataclasses.replace(
                real(*args, **kwargs), placements=adopt_plan.UNREAD
            ),
        )
        _code, refused = _run(owed["command"])
    assert "the library tree cannot be read" in refused["cause"]["message"], refused
    assert _state(job_id) is jobs.JobState.QUEUED
    assert _run(owed["command"])[0] == int(ExitCode.OK)


def test_a_job_queued_before_its_unread_files_were_kept_still_leaves_the_list(cut_over):  # noqa: F811
    """The two jobs this was filed from carry no such list."""
    import json

    _run_id, job_id = approve_and_queue(APPLY, GATE)
    with jobs.open_store() as store:
        payload = dict(jobs.get(store, job_id).payload)
        del payload["unread"]
        with store.immediate() as conn:
            conn.execute(
                "UPDATE jobs SET payload = ? WHERE job_id = ?", (json.dumps(payload), job_id)
            )
    (owed,) = approved_not_run()
    here, away = _away(cut_over)
    here.rename(away)
    assert _run(owed["command"])[0] == int(ExitCode.DECISION_STALE)
    assert _state(job_id) is jobs.JobState.FAILED
    assert approved_not_run() == []


# ── What is never closed ────────────────────────────────────────────────────


def test_another_librarys_adoption_is_neither_named_nor_closed(cut_over):  # noqa: F811
    """The queue is the account's: this library's plan is no evidence about another's."""
    elsewhere = dataclasses.replace(
        cut_over, library=dataclasses.replace(cut_over.library, volume_id="a-made-up-volume")
    )
    with jobs.open_store() as store:
        job = jobs.enqueue(
            store, handler_key="adopt.apply", item_ids=("one",), cfg=elsewhere,
            payload={"tree": "t", "digest": "another-plan", jobs.GATE_RUN_KEY: RUN},
        )
    assert approved_not_run() == []
    code, envelope = drive([*APPLY, "--job", job.job_id])
    assert code == int(ExitCode.DECISION_REQUIRED), envelope
    assert _state(job.job_id) is jobs.JobState.QUEUED


def test_a_job_another_verb_queued_is_not_closed_through_adopt_apply(cut_over):  # noqa: F811
    with jobs.open_store() as store:
        job = jobs.enqueue(
            store, handler_key="adopt.move", item_ids=("one",), cfg=cut_over,
            payload={"tree": "t", "digest": "another-plan", jobs.GATE_RUN_KEY: RUN},
        )
    drive([*APPLY, "--job", job.job_id])
    assert _state(job.job_id) is jobs.JobState.QUEUED


def test_a_moved_plan_never_closes_a_job_a_live_driver_holds(cut_over):  # noqa: F811
    _run_id, job_id = approve_and_queue(APPLY, GATE)
    (owed,) = approved_not_run()
    _sql(cut_over, "DELETE FROM djmdContent WHERE ID = ?", ("r-two",))
    with jobs.driver_lock(job_id):
        _code, held = _run(owed["command"])
    assert held["cause"]["reason"] == "job-driver-held", held
    assert _state(job_id) is jobs.JobState.QUEUED


def test_closing_a_refused_job_leaves_a_closed_one_and_a_done_item_alone(cfg):
    cause = refuse("decision-stale", "a made up refusal", origin=("test",)).cause
    with jobs.open_store() as store:
        job = jobs.enqueue(
            store, handler_key="adopt.apply", payload={"tree": "t"}, item_ids=("a", "b"), cfg=cfg
        )
        jobs.claim(store, job.job_id, "a-dead-driver")
        jobs.complete_item(store, job.job_id, "a")
        closed = jobs.close_refused(store, job.job_id, cause)
        assert (closed.state, closed.cause) == (jobs.JobState.FAILED, cause)
        assert [one.state for one in jobs.items(store, job.job_id)] == [
            jobs.ItemState.DONE, jobs.ItemState.FAILED,
        ]
        other = jobs.enqueue(
            store, handler_key="adopt.apply", payload={"tree": "t"}, item_ids=("a",), cfg=cfg
        )
        jobs.claim(store, other.job_id, "a-dead-driver")
        jobs.transition(store, other.job_id, jobs.JobState.SUCCEEDED)
        assert jobs.close_refused(store, other.job_id, cause).state is jobs.JobState.SUCCEEDED
        assert jobs.items(store, other.job_id)[0].state is jobs.ItemState.CLAIMED
        orphaned = jobs.enqueue(
            store, handler_key="adopt.apply", payload={"tree": "t"}, item_ids=("a",), cfg=cfg
        )
        jobs.claim(store, orphaned.job_id, "a-dead-driver")
        jobs.close_refused(store, orphaned.job_id, cause)
        assert jobs.items(store, orphaned.job_id)[0].state is jobs.ItemState.FAILED


# ── The owed list ───────────────────────────────────────────────────────────


def _enqueued(cfg: config.Config, handler_key: str, **payload) -> str:
    with jobs.open_store() as store:
        return jobs.enqueue(
            store, handler_key=handler_key, payload=payload, item_ids=("one",), cfg=cfg
        ).job_id


def test_only_a_queued_job_that_carries_its_answer_is_listed(cfg):
    backed_up(cfg)
    answered = {jobs.GATE_RUN_KEY: RUN}
    # Waiting for the next pass by design, a set's account answer included.
    _enqueued(cfg, "intake.playlist", source="made-up", source_id="playlists")
    _enqueued(cfg, "intake.set", source="made-up", **answered)
    _enqueued(cfg, "label.import", label="made-up")
    # Queued before its verb kept the answer's run, so nothing says it was approved.
    _enqueued(cfg, "adopt.apply", tree="t")
    done, parked, running = (_enqueued(cfg, "adopt.apply", tree="t", **answered) for _ in range(3))
    with jobs.open_store() as store:
        jobs.transition(store, done, jobs.JobState.SUCCEEDED)
        jobs.block(store, parked, refuse("provider-blocked", "made up", origin=("test",)).cause)
        jobs.transition(store, running, jobs.JobState.RUNNING)
    listed = {
        key: _enqueued(cfg, key, **answered)
        for key in ("adopt.apply", "adopt.move", "route.resort", "tag.retag", "export.playlist",
                    "sync.favorites")
    }

    code, envelope, err = owed_of()

    assert code == 0, err
    entries = [one for one in kinds(envelope) if one["kind"] == KIND]
    assert len(entries) == len(listed)
    with jobs.open_store() as store:
        assert {one["command"] for one in entries} == {
            shlex.join(["crate", *cli_jobs.argv_for(jobs.get(store, job_id))])
            for job_id in listed.values()
        }
    assert all(f"--run {RUN} " in one["command"] for one in entries)


def test_a_job_a_dead_driver_started_is_not_called_never_run(cfg):
    backed_up(cfg)
    job_id = _enqueued(cfg, "adopt.apply", tree="t", **{jobs.GATE_RUN_KEY: RUN})
    with jobs.open_store() as store, store.immediate() as conn:
        conn.execute("UPDATE jobs SET attempts = 2 WHERE job_id = ?", (job_id,))
    (entry,) = approved_not_run()
    assert "started 2 time(s) and not finished" in entry["detail"]
    assert "never run" not in entry["detail"] and "nothing it approved" not in entry["detail"]


def test_a_job_whose_command_cannot_be_built_is_unreadable_never_left_out(cfg):
    backed_up(cfg)
    job_id = _enqueued(cfg, "a.verb.of.a.later.build", **{jobs.GATE_RUN_KEY: RUN})
    kept = _enqueued(cfg, "adopt.apply", tree="t", **{jobs.GATE_RUN_KEY: RUN})
    code, envelope, _err = owed_of()
    assert code == int(ExitCode.PRECONDITION)
    unread, listed = sorted(
        (one for one in kinds(envelope) if one["kind"] == KIND), key=lambda one: "count" in one
    )
    assert job_id in unread["unreadable"]
    assert kept in listed["command"], "one job nobody could name hid another"


def test_an_unreadable_queue_is_said_and_never_nothing_owed(cfg):
    backed_up(cfg)
    path = jobs.queue_path(cfg)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"not a database at all, sixteen bytes and more" * 4)
    code, envelope, _err = owed_of()
    assert code == int(ExitCode.PRECONDITION)
    _unread(envelope, KIND)


def test_the_kind_is_read_with_the_volume_away_and_writes_nothing(cfg):
    """The queue is this account's, so an ejected library hides no approval."""
    backed_up(cfg)
    job_id = _enqueued(cfg, "adopt.move", tree="t", **{jobs.GATE_RUN_KEY: RUN})
    home = Path(os.environ["HOME"])
    before = _tree(home, cfg.library.root)
    runs = gates.run_dir()
    (entry,) = approved_not_run()
    assert _tree(home, cfg.library.root) == before and not runs.exists()
    cfg.library.root.rename(cfg.library.root.with_name("ejected"))
    assert approved_not_run() == [entry]
    assert job_id in entry["command"]
