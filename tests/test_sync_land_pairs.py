"""U1089: ``crate sync land --pairs`` plans every marked pair last and answers neither gate.

The machine, account and tail stand ins are ``tests/test_sync_land.py``'s;
``sync pair`` stands in here by its answer, since its own suites drive it
(``tests/test_sync_pair_waiting.py`` reads the real refusal into the same
summary). A fresh pass also takes the downloads ``sync pair`` queued (U227's
way), driven on the real queue.
"""

from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from typing import Any

import pytest

from cratekit.cli import doctor, gates, registry, sync_land, sync_pair_step
from cratekit.core import config, jobs
from cratekit.core.exit_codes import ExitCode
from cratekit.intake import cli as intake_cli
from cratekit.label import catalogue
from cratekit.sync import pair_cli
from tests._sync_builders import exited
from tests.acquire_fakes import Landing
from tests.cli_drive import drive
from tests.test_sync_all import _playlist, _tracks, bind_playlists
from tests.test_sync_land import (
    _account,
    _backup_missing,
    _gate,
    _nothing_new,
    _ok,
    _ready,
    _refused,
    _summary,
)
from tests.test_sync_land import machine as machine  # noqa: PLC0414
from tests.test_sync_land import tail as tail  # noqa: PLC0414

PAIR_RUN = "run-pairs"

#: What a plan of two pairs shows at its first gate, one holding two tracks.
SHOWN = {
    "pairs to sync": [
        {"pair": "acc-a", "account": "Warmup", "twin": "Warmup twin", "rekordbox_adds": 1,
         "rekordbox_removes": 0, "account_adds": 0, "account_removes": 0, "acquire": 1,
         "on_hold": 0, "writes": True},
        {"pair": "acc-b", "account": "Peak", "twin": "Peak twin", "rekordbox_adds": 0,
         "rekordbox_removes": 0, "account_adds": 1, "account_removes": 0, "acquire": 0,
         "on_hold": 2, "writes": True},
        {"pair": "acc-c", "account": "Same", "twin": "Same twin", "rekordbox_adds": 0,
         "rekordbox_removes": 0, "account_adds": 0, "account_removes": 0, "acquire": 0,
         "on_hold": 0, "writes": False},
    ],
    "pairs waiting": 2,
    "left out": ["acc-d: its account playlist's window read lags its unpaged read"],
    "calls to continue": {"calls": 600, "calls_per_hour": None},
}


def _rehearsal(verdict: str = "skipped") -> tuple[int, dict[str, Any]]:
    """What ``sync pair --rehearse --if-required`` answers under the pair run (U1095)."""
    said = {"verdict": verdict, "plan_digest": "d", "reason": "adds only, not rehearsed: 1 add(s)"}
    return _ok({"digest": "d", "items": [], "totals": {"rehearsal": said}}, "ok")


class Pairs:
    """``sync pair`` standing in by its answer, every command line it was given kept.

    Its rehearsal under the pair run (U1095) answers ``rehearsal``, skipped
    unless a test says otherwise.
    """

    def __init__(
        self,
        answer: tuple[int, dict[str, Any]],
        rehearsal: tuple[int, dict[str, Any]] | None = None,
        again: tuple[int, dict[str, Any]] | None = None,
    ) -> None:
        self.answer = answer
        self.rehearsal = rehearsal if rehearsal is not None else _rehearsal()
        #: What the gate shown again after a rehearsal answers, the first answer unless set.
        self.again = again
        self.calls: list[list[str]] = []

    def bind(self, monkeypatch, tail) -> None:
        inner = tail.__call__

        def routed(argv: list[str]) -> tuple[int, dict[str, Any]]:
            if list(argv[-2:]) == ["sync", "pair"]:
                shown_again = any("--rehearse" in one for one in self.calls)
                self.calls.append(list(argv))
                return self.again if shown_again and self.again is not None else self.answer
            if "--rehearse" in argv and list(argv[2:4]) == ["sync", "pair"]:
                self.calls.append(list(argv))
                return self.rehearsal
            return inner(argv)

        monkeypatch.setattr(type(tail), "__call__", lambda _self, argv: routed(argv))


def _waiting(run_id: str = PAIR_RUN) -> tuple[int, dict[str, Any]]:
    return _refused(_gate(run_id, pair_cli.REKORDBOX_GATE, shown=SHOWN), outcome="blocked")


def _same() -> tuple[int, dict[str, Any]]:
    code, envelope = _ok({"digest": "d", "items": [], "totals": {}}, "no_op")
    envelope["warnings"] = [
        {"code": pair_cli.NOTHING, "message": "every pair is already the same list on both sides"}
    ]
    return code, envelope


@pytest.fixture
def pairs(monkeypatch, tail) -> Pairs:
    stand_in = Pairs(_waiting())
    stand_in.bind(monkeypatch, tail)
    return stand_in


def _decided(tail) -> list[list[str]]:
    return [argv for argv in tail.calls if "decide" in argv]


def _pair_row(envelope: dict) -> dict:
    cause = envelope.get("cause") or {}
    data = (cause.get("detail") or {}).get("sync_land") or envelope["data"]
    (row,) = [row for row in data["checks"] if row["key"] == "sync.land.pair"]
    return row


def test_a_pass_at_its_landing_gate_plans_the_pairs_beside_it_and_answers_neither(
    machine, monkeypatch, tail, pairs
):
    _ready(machine, monkeypatch, "101")
    envelope = exited(drive(["sync", "land", "--pairs"]), ExitCode.PENDING_HUMAN)
    summary = _summary(envelope)
    # THE LANDING'S GATE IS UNCHANGED, the pairs wait beside it.
    assert summary["stopped_at"] == sync_land.LAND_GATE and summary["gate_run"] == "land-run"
    assert envelope["pending_human_action"]["verify_verb"] == "intake.land"
    found = summary["pairs"]
    assert found["state"] == sync_pair_step.PAIRS_WAITING
    assert (found["waiting"], found["run"], found["gate"]) == (2, PAIR_RUN, pair_cli.REKORDBOX_GATE)
    assert found["on_hold"] == [{"pair": "Peak twin", "count": 2}]
    assert found["left_out"] == SHOWN["left out"]
    assert found["calls"] == {"calls": 600, "calls_per_hour": None}
    # U1095. ITS REKORDBOX HALF REHEARSED UNDER ITS RUN, here skipped as adds only.
    assert pairs.calls == [
        ["sync", "pair"], ["--run", PAIR_RUN, "sync", "pair", "--rehearse", "--if-required"],
    ]
    assert found["rehearsal"]["verdict"] == sync_pair_step.REHEARSAL_SKIPPED
    assert not _decided(tail), "the pass answered a gate"
    row = _pair_row(envelope)
    assert row["status"] == "info" and "Peak twin (2)" in row["detail"] and "acc-d" in row["detail"]
    assert ["crate", "sync", "pair"] in summary["commands"]


def test_a_pass_with_nothing_new_plans_the_pairs_and_ends_as_it_did(tmp_path, monkeypatch, tail):
    _nothing_new(tmp_path, monkeypatch)
    stand_in = Pairs(_waiting())
    stand_in.bind(monkeypatch, tail)
    code, envelope = drive(["sync", "land", "--pairs"])
    assert code == int(ExitCode.OK) and envelope["outcome"] == "no_op", envelope
    found = _summary(envelope)["pairs"]
    assert found["state"] == sync_pair_step.PAIRS_WAITING and found["waiting"] == 2
    assert stand_in.calls == [
        ["sync", "pair"], ["--run", PAIR_RUN, "sync", "pair", "--rehearse", "--if-required"],
    ]
    assert not _decided(tail)


def test_pairs_already_the_same_list_are_said_and_ask_nothing(tmp_path, monkeypatch, tail):
    _nothing_new(tmp_path, monkeypatch)
    stand_in = Pairs(_same())
    stand_in.bind(monkeypatch, tail)
    code, envelope = drive(["sync", "land", "--pairs"])
    assert code == int(ExitCode.OK) and envelope["outcome"] == "no_op", envelope
    found = _summary(envelope)["pairs"]
    assert found["state"] == sync_pair_step.PAIRS_SAME and found["waiting"] == 0
    assert found["run"] is None and "already the same list" in found["message"]
    assert _pair_row(envelope)["status"] == "info"


def test_without_pairs_the_pass_plans_none(machine, monkeypatch, tail, pairs):
    _ready(machine, monkeypatch, "101")
    envelope = exited(drive(["sync", "land"]), ExitCode.PENDING_HUMAN)
    assert "pairs" not in _summary(envelope)
    assert pairs.calls == []


def test_a_pass_stopped_at_the_acknowledgment_plans_no_pairs(machine, monkeypatch, tail, pairs):
    _ready(machine, monkeypatch, "101")
    tail.landing = _backup_missing
    envelope = exited(drive(["sync", "land", "--pairs"]), ExitCode.PENDING_HUMAN)
    assert _summary(envelope)["stopped_at"] == "backup-acknowledgment-missing"
    assert "pairs" not in _summary(envelope)
    assert pairs.calls == []


def test_a_pair_step_refused_for_another_reason_is_a_warning_row_not_the_pass(
    tmp_path, monkeypatch, tail
):
    from cratekit.core.cause import refuse

    _nothing_new(tmp_path, monkeypatch)
    cause = refuse("unavailable-transient", "the provider did not answer", origin=("test",)).cause
    stand_in = Pairs(_refused(cause))
    stand_in.bind(monkeypatch, tail)
    code, envelope = drive(["sync", "land", "--pairs"])
    assert code == int(ExitCode.OK) and envelope["outcome"] == "no_op", envelope
    found = _summary(envelope)["pairs"]
    assert found["state"] == sync_pair_step.PAIRS_UNPLANNED
    assert found["reason"] == "unavailable-transient" and found["waiting"] is None
    assert _pair_row(envelope)["status"] == "warn"


def test_nothing_to_land_and_pairs_wanting_the_acknowledgment_stop_there_minting_none(
    tmp_path, monkeypatch, tail
):
    """The app's Confirm continues such a pass, as it does a landing's (U1089)."""
    cfg = _nothing_new(tmp_path, monkeypatch)
    stand_in = Pairs(_backup_missing([]))
    stand_in.bind(monkeypatch, tail)
    envelope = exited(drive(["sync", "land", "--pairs"]), ExitCode.PENDING_HUMAN)
    summary = _summary(envelope)
    assert summary["stopped_at"] == "backup-acknowledgment-missing"
    found = summary["pairs"]
    assert (found["state"], found["reason"]) == (
        sync_pair_step.PAIRS_UNPLANNED, "backup-acknowledgment-missing")
    pending = envelope["pending_human_action"]
    assert pending["kind"] == "backup_ack"
    assert pending["steps"][-1] == "then run the pass again: crate sync land --pairs"
    assert _pair_row(envelope)["status"] == "info"
    assert not (cfg.library.root / "ack").exists()
    assert not _decided(tail)


# A pair run already waiting


def _pair_run(*, answered: bool) -> str:
    """A ``sync pair`` run waiting at its rekordbox gate, answered on the account side or not."""
    entry = registry.entry("sync.pair")
    state = gates.new_run(entry)
    spec = {one.name: one for one in entry.gates}
    state.open_gate = pair_cli.REKORDBOX_GATE
    state.argv = ("sync", "pair")  # a run of every pair, as the pass plans one
    state.offers[pair_cli.REKORDBOX_GATE] = "digest-a"
    state.offers[pair_cli.ACCOUNT_GATE] = "digest-a"
    if answered:
        gates.record(state, spec[pair_cli.ACCOUNT_GATE], "apply", actor="a-person")
    gates.save(state)
    return state.run_id


def test_a_pair_run_waiting_unanswered_is_planned_again_in_place(tmp_path, monkeypatch, tail):
    _nothing_new(tmp_path, monkeypatch)
    waiting = _pair_run(answered=False)
    stand_in = Pairs(_waiting(waiting))
    stand_in.bind(monkeypatch, tail)
    code, envelope = drive(["sync", "land", "--pairs"])
    assert code == int(ExitCode.OK), envelope
    assert stand_in.calls == [
        ["--run", waiting, "sync", "pair"],
        ["--run", waiting, "sync", "pair", "--rehearse", "--if-required"],
    ]
    assert _summary(envelope)["pairs"]["run"] == waiting


def test_a_pair_run_answered_in_part_is_left_and_named(tmp_path, monkeypatch, tail):
    _nothing_new(tmp_path, monkeypatch)
    answered = _pair_run(answered=True)
    stand_in = Pairs(_waiting())
    stand_in.bind(monkeypatch, tail)
    code, envelope = drive(["sync", "land", "--pairs"])
    assert code == int(ExitCode.OK), envelope
    assert stand_in.calls == [], "a run answered in part was planned again"
    found = _summary(envelope)["pairs"]
    assert found["state"] == sync_pair_step.PAIRS_ANSWERED
    assert (found["run"], found["gate"]) == (answered, pair_cli.REKORDBOX_GATE)
    assert answered in _pair_row(envelope)["detail"]
    # ITS GATE IS OPEN, so the app's approval window lists it (U1107).
    assert found["openable"] is True
    assert "approval window" in found["message"]


# U1107: a pair run whose answers bind a moved offer, as sitting 125 found one


def _answered_run(
    *, moved: bool, account_open: bool = False, rekordbox_only: bool = False, age: timedelta | None = None
) -> str:
    """A ``sync pair`` run with its rekordbox gate answered and no gate open, as sitting 125 found run 0964.

    ``moved`` moves the rekordbox gate's offer after the answer; ``account_open``
    leaves the account gate open and unanswered instead of answered;
    ``rekordbox_only`` gives the account gate nothing at all, a run that never reached it.
    ``age`` makes it last touched that long ago.
    """
    entry = registry.entry("sync.pair")
    state = gates.new_run(entry)
    spec = {one.name: one for one in entry.gates}
    state.argv = ("sync", "pair")
    state.offers[pair_cli.REKORDBOX_GATE] = "digest-old"
    gates.record(state, spec[pair_cli.REKORDBOX_GATE], "apply", actor="a-person")
    if not rekordbox_only:
        state.offers[pair_cli.ACCOUNT_GATE] = "digest-a"
        if account_open:
            state.open_gate = pair_cli.ACCOUNT_GATE
        else:
            gates.record(state, spec[pair_cli.ACCOUNT_GATE], "apply", actor="a-person")
    if moved:
        state.offers[pair_cli.REKORDBOX_GATE] = "digest-moved"
    if age is not None:
        state.created = (datetime.now(timezone.utc) - age).isoformat()
    gates.save(state)
    if age is not None:
        stamp = (datetime.now(timezone.utc) - age).timestamp()
        os.utime(gates.run_path(state.run_id), (stamp, stamp))
    return state.run_id


#: ``sync pair`` planned under a new run, then rehearsed under it.
PLANNED_AFRESH = [
    ["sync", "pair"],
    ["--run", PAIR_RUN, "sync", "pair", "--rehearse", "--if-required"],
]


@pytest.mark.parametrize("rekordbox_only", [False, True])
def test_a_run_with_every_gate_answered_and_one_offer_moved_is_finished_and_the_pairs_planned_afresh(
    tmp_path, monkeypatch, tail, rekordbox_only
):
    _nothing_new(tmp_path, monkeypatch)
    old = _answered_run(moved=True, rekordbox_only=rekordbox_only)
    assert gates.waiting(gates.load(old)) is not None, "the fixture is not the run sitting 125 found"
    stand_in = Pairs(_waiting())
    stand_in.bind(monkeypatch, tail)
    code, envelope = drive(["sync", "land", "--pairs"])
    assert code == int(ExitCode.OK), envelope
    assert stand_in.calls == PLANNED_AFRESH, "the pairs were not planned under a new run"
    found = _summary(envelope)["pairs"]
    assert found["state"] == sync_pair_step.PAIRS_WAITING
    assert found["run"] == PAIR_RUN
    clears = f"crate run decide {old} {pair_cli.REKORDBOX_GATE} skip"
    assert found["settled_runs"] == [{"run": old, "gate": pair_cli.REKORDBOX_GATE, "clears": clears}]
    assert clears in found["message"] and clears in _pair_row(envelope)["detail"]
    # READ ONLY: the old run's answers stand as they were.
    assert set(gates.load(old).decisions) == (
        {pair_cli.REKORDBOX_GATE} if rekordbox_only else {pair_cli.REKORDBOX_GATE, pair_cli.ACCOUNT_GATE}
    )


def test_a_settled_run_newer_than_an_unanswered_one_leaves_the_unanswered_planned_in_place(
    tmp_path, monkeypatch, tail
):
    _nothing_new(tmp_path, monkeypatch)
    waiting = _pair_run(answered=False)
    old = _answered_run(moved=True)
    earlier = gates.run_path(waiting).stat().st_mtime - 3600
    os.utime(gates.run_path(waiting), (earlier, earlier))
    stand_in = Pairs(_waiting(waiting))
    stand_in.bind(monkeypatch, tail)
    code, envelope = drive(["sync", "land", "--pairs"])
    assert code == int(ExitCode.OK), envelope
    assert stand_in.calls[0] == ["--run", waiting, "sync", "pair"]
    found = _summary(envelope)["pairs"]
    assert found["run"] == waiting
    assert [one["run"] for one in found["settled_runs"]] == [old]


def test_both_gates_answered_over_the_offers_they_bind_is_not_settled(tmp_path, monkeypatch, tail):
    """Answers that still bind their offers wait for nothing, so no pair run is found at all."""
    _nothing_new(tmp_path, monkeypatch)
    _answered_run(moved=False)
    stand_in = Pairs(_waiting())
    stand_in.bind(monkeypatch, tail)
    code, envelope = drive(["sync", "land", "--pairs"])
    assert code == int(ExitCode.OK), envelope
    assert stand_in.calls[0] == ["sync", "pair"]
    assert _summary(envelope)["pairs"]["settled_runs"] == []


def test_a_moved_answer_beside_a_gate_still_open_is_answered_in_part_and_offered(
    tmp_path, monkeypatch, tail
):
    _nothing_new(tmp_path, monkeypatch)
    old = _answered_run(moved=True, account_open=True)
    stand_in = Pairs(_waiting())
    stand_in.bind(monkeypatch, tail)
    code, envelope = drive(["sync", "land", "--pairs"])
    assert code == int(ExitCode.OK), envelope
    assert stand_in.calls == [], "a run answered in part was planned again"
    found = _summary(envelope)["pairs"]
    assert (found["state"], found["run"]) == (sync_pair_step.PAIRS_ANSWERED, old)
    assert found["openable"] is True
    assert found["settled_runs"] == []


def test_a_run_answered_in_part_with_no_gate_open_names_the_command_that_clears_it(
    tmp_path, monkeypatch, tail
):
    _nothing_new(tmp_path, monkeypatch)
    entry = registry.entry("sync.pair")
    state = gates.new_run(entry)
    spec = {one.name: one for one in entry.gates}
    state.argv = ("sync", "pair")
    state.offers[pair_cli.ACCOUNT_GATE] = "digest-a"
    gates.record(state, spec[pair_cli.ACCOUNT_GATE], "apply", actor="a-person")
    state.offers[pair_cli.REKORDBOX_GATE] = "digest-a"
    gates.save(state)
    stand_in = Pairs(_waiting())
    stand_in.bind(monkeypatch, tail)
    code, envelope = drive(["sync", "land", "--pairs"])
    assert code == int(ExitCode.OK), envelope
    assert stand_in.calls == []
    found = _summary(envelope)["pairs"]
    assert found["state"] == sync_pair_step.PAIRS_ANSWERED
    assert found["openable"] is False
    clears = f"crate run decide {state.run_id} {pair_cli.REKORDBOX_GATE} skip"
    assert found["clears"] == clears
    assert clears in found["message"] and "no approval window" in found["message"]


def test_an_unreadable_run_record_is_named_not_read_as_no_pair_run(tmp_path, monkeypatch, tail):
    _nothing_new(tmp_path, monkeypatch)
    gates.run_dir().mkdir(parents=True, exist_ok=True)
    (gates.run_dir() / "run-torn.json").write_text("{not json", encoding="utf-8")
    stand_in = Pairs(_waiting())
    stand_in.bind(monkeypatch, tail)
    code, envelope = drive(["sync", "land", "--pairs"])
    assert code == int(ExitCode.OK), envelope
    found = _summary(envelope)["pairs"]
    assert found["unreadable_runs"] == ["run-torn"]
    assert "run-torn" in _pair_row(envelope)["detail"]


# The downloads sync pair queued


PAIRED = "pl-paired"


def _pair_job(monkeypatch, cfg: config.Config, *ids: str) -> jobs.Job:
    """The job ``sync pair`` queues for a paired playlist's missing tracks, under no run."""
    bind_playlists(monkeypatch, (_playlist(PAIRED, "Paired Set"), _tracks(*ids)))
    listing = intake_cli.list_playlist_readable(catalogue.resolve(cfg), PAIRED)
    with jobs.open_store() as store:
        return intake_cli.queue_playlist(
            store, cfg, handler_key=pair_cli.INTAKE_HANDLER, reference=PAIRED,
            tracks={one: dict(listing.tracks[one]) for one in ids},
            source_id=pair_cli.PAIR_SOURCE, name="Paired Set",
        )


def test_a_fresh_pass_takes_the_download_sync_pair_queued_and_lands_it(machine, monkeypatch, tail):
    cfg, script = machine
    script.landings["301"] = Landing()
    queued = _pair_job(monkeypatch, cfg, "301")
    _account(monkeypatch, script, "101")
    envelope = exited(drive(["sync", "land"]), ExitCode.PENDING_HUMAN)
    summary = _summary(envelope)
    with jobs.open_store() as store:
        taken = jobs.get(store, queued.job_id)
    assert taken.payload["run_id"] == summary["pass_run"]
    assert taken.state is jobs.JobState.SUCCEEDED, "the pass did not drive the pair's job"
    assert summary["pair_downloads_taken"] == [queued.job_id]
    assert "mirror_downloads_taken" not in summary
    assert queued.job_id not in (summary.get("left_open") or [])
    assert ("intake", "land") in tail.verbs()


def test_a_pass_whose_download_landed_nothing_stops_at_the_acknowledgment_keeping_its_end(
    machine, monkeypatch, tail
):
    """Round two: the night reads it as nothing new, never as a landing waiting (U1089)."""
    _ready(machine, monkeypatch, "101", "102", lossy=("101", "102"))
    Pairs(_backup_missing([])).bind(monkeypatch, tail)
    code, envelope = drive(["sync", "land", "--pairs"])
    summary = _summary(envelope)
    assert code == int(ExitCode.PENDING_HUMAN), envelope
    assert summary["stopped_at"] == "backup-acknowledgment-missing"
    assert summary[sync_pair_step.ENDED_AT] and summary["land_name"]
    assert ("intake", "land") not in tail.verbs()


def test_the_left_open_line_says_a_fresh_pass_takes_a_queued_pair_download():
    import types  # noqa: PLC0415 - this test's stand in hold

    def said(state: jobs.JobState) -> str:
        job = jobs.Job(
            job_id="job-pair",
            handler_key=sync_pair_step.INTAKE_HANDLER,
            payload={"source_id": sync_pair_step.PAIR_SOURCE},
            config_fingerprint="",
            config_toml="",
            library_id="vol",
            state=state,
            created="2026-12-01T00:00:00+00:00",
            updated="2026-12-01T00:00:00+00:00",
        )
        hold = types.SimpleNamespace(job=job, same_tracks=(), tracks=1, age=lambda: "1 day old")
        return sync_land._way_on(hold)

    queued = said(jobs.JobState.QUEUED)
    assert "the next new pass takes it while it is still queued (crate sync land)" in queued
    assert "with any crate landing and leave the job open" in queued
    assert "the next new pass" not in said(jobs.JobState.RUNNING)


def test_a_rehearsed_pair_gate_shown_again_that_no_longer_waits_is_a_warning(
    tmp_path, monkeypatch, tail
):
    """U1095. Rehearsed, then shown again, the pairs could not be planned: said, never quiet."""
    from cratekit.core.cause import Cause, Remediation
    from cratekit.core.exit_codes import Remedy

    _nothing_new(tmp_path, monkeypatch)
    gone = Cause(
        reason="decision-stale", message="the pair's playlist moved",
        remediation=Remediation(remedy=Remedy.ANSWER_DECISION), origin=("test",),
    )
    stand_in = Pairs(_waiting(), rehearsal=_rehearsal("rehearsed"), again=_refused(gone))
    stand_in.bind(monkeypatch, tail)
    code, envelope = drive(["sync", "land", "--pairs"])
    found = _summary(envelope)["pairs"]
    assert found["state"] == sync_pair_step.PAIRS_UNPLANNED, found
    assert found["rehearsal"]["verdict"] == sync_pair_step.REHEARSAL_REHEARSED
    assert stand_in.calls[-1] == ["--run", PAIR_RUN, "sync", "pair"]
    assert _pair_row(envelope)["status"] == "warn"


# crate doctor names a pair run waiting a week with no gate open (U1107)


def _open_gates_note() -> doctor.Finding:
    inputs = doctor._Inputs(None, None, doctor.Probes(now=datetime.now(timezone.utc)))
    return doctor.answer(next(c for c in doctor.CHECKS if c.key == doctor.OPEN_GATES_CHECK), inputs)


def test_doctor_names_a_pair_run_waiting_eight_days_with_no_gate_open_and_how_to_clear_it():
    old = _answered_run(moved=True, age=timedelta(days=8))
    recent = _answered_run(moved=True, age=timedelta(days=6))
    finding = _open_gates_note()
    assert finding.status is doctor.Status.INFO, "the note never fails"
    assert f"{old} (at {pair_cli.REKORDBOX_GATE}, answered over a plan that has since moved, 8 days;" in (
        finding.detail
    )
    assert f"crate run decide {old} {pair_cli.REKORDBOX_GATE} skip clears it" in finding.detail
    assert "1 pair run has waited at a pair gate for more than a week" in finding.detail
    assert recent not in finding.detail


def test_doctor_leaves_a_pair_run_with_its_gate_open_to_the_open_gates_list():
    """One with a gate open is in the approval window and the list above, so it is not named twice."""
    old = _answered_run(moved=True, account_open=True, age=timedelta(days=8))
    finding = _open_gates_note()
    assert finding.detail.count(old) == 1, finding.detail
    assert "pair gate for more than a week" not in finding.detail
