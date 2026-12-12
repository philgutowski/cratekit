"""R-2667: ``crate sync land --pairs`` plans an owned whole playlist's mark and twin last and answers neither.

A playlist a pass took whose every track was already owned lands nothing, so
no landing makes its twin or its mark (U1116). The pass the night and the
menu bar app's Sync run (``--pairs``) now dispatches ``sync mark --job`` and
``sync twins --job`` for it after its pair step, each stopped at its own gate
for the app's approval window or a session to answer. The mark runs for real
here; ``sync pair`` and ``sync twins`` stand in by their answers, since their
own suites drive them, and the twin's real gate is read on a disposable
database in ``tests/test_owned_whole_twins.py``'s world below.
"""

from __future__ import annotations

from typing import Any

from cratekit.cli import gates, registry, sync_land, sync_owned_step
from cratekit.core.cause import refuse
from cratekit.core.exit_codes import ExitCode
from cratekit.sync import mark_cli, mark_record, twins_cli
from tests._sync_builders import exited
from tests.acquire_fakes import Landing
from tests.cli_drive import drive
from tests.test_owned_whole import INSTRUMENTAL
from tests.test_sync_all import _playlist, _playlist_jobs, bind_playlists
from tests.test_sync_held_back import _owned, _tracks
from tests.test_sync_land import _backup_missing, _gate, _ok, _refused, _summary
from tests.test_sync_land import machine as machine  # noqa: PLC0414 - the fixture
from tests.test_sync_land import tail as tail  # noqa: PLC0414 - the fixture
from tests.test_sync_land_pairs import _same
from tests.test_sync_mark import fresh_cache as fresh_cache  # noqa: PLC0414 - autouse

TWIN_RUN = "run-twin"
MARK_GATE = sync_owned_step.GATES[sync_owned_step.MARK]
TWIN_GATE = twins_cli.APPROVE_GATE


def _rehearsal(verdict: str = "skipped") -> tuple[int, dict[str, Any]]:
    """What ``sync twins --job --rehearse --if-required`` answers under the twin's run."""
    said = {"verdict": verdict, "plan_digest": "d", "reason": "adds only, not rehearsed: 3 add(s)"}
    return _ok({"digest": "d", "items": [], "totals": {"rehearsal": said}}, "ok")


def _twin_waiting(run_id: str = TWIN_RUN) -> tuple[int, dict[str, Any]]:
    return _refused(_gate(run_id, TWIN_GATE), outcome="blocked")


class Stand:
    """``sync pair`` and ``sync twins`` standing in by their answers; the mark runs for real."""

    def __init__(self, monkeypatch, tail, *, pair=None, twin=None, rehearsal=None, again=None) -> None:
        self.pair = pair if pair is not None else _same()
        self.twin = twin if twin is not None else _twin_waiting()
        self.rehearsal = rehearsal if rehearsal is not None else _rehearsal()
        self.again = again
        self.twins: list[list[str]] = []
        self.pairs: list[list[str]] = []
        inner = tail.__call__

        def routed(argv: list[str]) -> tuple[int, dict[str, Any]]:
            words = list(argv[2:] if argv[:1] == ["--run"] else argv)
            if words[:2] == ["sync", "pair"]:
                self.pairs.append(list(argv))
                return self.pair
            if words[:2] == ["sync", "twins"]:
                self.twins.append(list(argv))
                if "--rehearse" in words:
                    return self.rehearsal
                if argv[:1] == ["--run"] and self.again is not None:
                    return self.again
                return self.twin
            return inner(argv)

        monkeypatch.setattr(type(tail), "__call__", lambda _self, argv: routed(argv))


def _owned_whole(cfg, monkeypatch, *, landing: bool = False) -> None:
    """Instrumental Tracks, every track owned; with ``landing``, Warmup beside it to land."""
    _owned(cfg, "701", "702")
    lists = [(_playlist("pl-z", INSTRUMENTAL), _tracks("701", "702"))]
    if landing:
        lists.append((_playlist("pl-a", "Warmup"), _tracks("101")))
    bind_playlists(monkeypatch, *lists)


def _job_id() -> str:
    (job,) = [one for one in _playlist_jobs() if one.payload.get("source") == "pl-z"] or _playlist_jobs()
    return job.job_id


def _gates(envelope: dict) -> list[dict]:
    return _summary(envelope)[sync_owned_step.SUMMARY_KEY]


def _row(envelope: dict) -> dict:
    cause = envelope.get("cause") or {}
    data = (cause.get("detail") or {}).get("sync_land") or envelope["data"]
    (row,) = [one for one in data["checks"] if one["key"] == "sync.land.owned_gates"]
    return row


def _app_answer(run_id: str, gate: str, option: str) -> list[str]:
    """``run decide`` as the menu bar app's Approve gives it: actor ``app``, the digest shown, continued."""
    digest = gates.load(run_id).offers[gate]
    return [
        "run", "decide", run_id, gate, option, "--actor", "app", "--expect-digest", digest, "--continue",
    ]


def _dispatched(tail, verb: str) -> list[list[str]]:
    return [argv for argv in tail.calls if verb in argv and "sync" in argv]


def _mark_run(job_id: str, *, answered: bool) -> str:
    """A ``sync mark --job`` run waiting at its gate, its answer bound to a moved offer or none."""
    entry = registry.entry("sync.mark")
    state = gates.new_run(entry)
    spec = {one.name: one for one in entry.gates}
    state.argv = ("sync", "mark", "--job", job_id)
    state.offers[MARK_GATE] = "digest-old" if answered else "digest-a"
    if answered:
        gates.record(state, spec[MARK_GATE], "apply", actor="a-person")
        state.offers[MARK_GATE] = "digest-moved"
    else:
        state.open_gate = MARK_GATE
    gates.save(state)
    return state.run_id


# ---------------------------------------------------------------------------


def test_a_pass_owned_whole_plans_its_mark_and_twin_at_their_gates_and_answers_neither(
    machine, monkeypatch, tail
):
    cfg, _script = machine
    _owned_whole(cfg, monkeypatch)
    stand = Stand(monkeypatch, tail)
    code, envelope = drive(["sync", "land", "--pairs"])
    assert code == int(ExitCode.OK) and envelope["outcome"] == "no_op", envelope
    job_id = _job_id()
    mark, twin = _gates(envelope)
    assert (mark["verb"], mark["state"], mark["gate"], mark["job"]) == (
        sync_owned_step.MARK, sync_owned_step.WAITING, MARK_GATE, job_id)
    assert (mark["playlist"], mark["name"]) == ("pl-z", INSTRUMENTAL)
    assert (twin["verb"], twin["state"], twin["gate"], twin["run"]) == (
        sync_owned_step.TWIN, sync_owned_step.WAITING, TWIN_GATE, TWIN_RUN)
    # THE TWIN'S REHEARSAL UNDER ITS RUN, here skipped as adds only (U1093).
    assert stand.twins == [
        ["sync", "twins", "--job", job_id],
        ["--run", TWIN_RUN, "sync", "twins", "--job", job_id, "--rehearse", "--if-required"],
    ]
    assert twin["rehearsal"]["verdict"] == sync_owned_step.SKIPPED
    # NOTHING ANSWERED: the mark's real run waits at its gate, nothing taken.
    assert not [argv for argv in tail.calls if "decide" in argv], "the pass answered a gate"
    waits = gates.waiting(gates.load(mark["run"]))
    assert waits is not None and waits.gate == MARK_GATE
    assert mark_record.MarkRecord(cfg).taken_ids() == frozenset()
    row = _row(envelope)
    assert row["status"] == "info" and f"{INSTRUMENTAL}: crate sync mark --job {job_id} waits" in row["detail"]
    assert ["crate", "sync", "mark", "--job", job_id] in _summary(envelope)["commands"]

    # THE APP'S ANSWER, as its approval window gives it, bound to the digest shown, marks it.
    exited(drive(_app_answer(mark["run"], MARK_GATE, "apply")))
    assert mark_record.MarkRecord(cfg).taken_ids() == frozenset({"pl-z"})

    # The next pass plans the twin alone, never the mark again.
    stand.twins.clear()
    again = exited(drive(["sync", "land", "--pairs"]))
    (left,) = _gates(again)
    assert left["verb"] == sync_owned_step.TWIN and left["state"] == sync_owned_step.WAITING


def test_a_pass_at_its_landing_gate_plans_the_owned_gates_beside_it(machine, monkeypatch, tail):
    cfg, script = machine
    script.landings["101"] = Landing(kind="lossless")
    _owned_whole(cfg, monkeypatch, landing=True)
    Stand(monkeypatch, tail)
    envelope = exited(drive(["sync", "land", "--pairs"]), ExitCode.PENDING_HUMAN)
    summary = _summary(envelope)
    # THE LANDING'S GATE IS UNCHANGED, the owned gates wait beside it.
    assert summary["stopped_at"] == sync_land.LAND_GATE
    assert envelope["pending_human_action"]["verify_verb"] == "intake.land"
    assert [one["state"] for one in summary[sync_owned_step.SUMMARY_KEY]] == [
        sync_owned_step.WAITING, sync_owned_step.WAITING]


def test_without_pairs_the_pass_names_the_commands_and_dispatches_neither(machine, monkeypatch, tail):
    cfg, _script = machine
    _owned_whole(cfg, monkeypatch)
    stand = Stand(monkeypatch, tail)
    envelope = exited(drive(["sync", "land"]))
    assert sync_owned_step.SUMMARY_KEY not in _summary(envelope)
    assert _summary(envelope)["owned_whole"][0]["commands"]
    assert stand.twins == [] and _dispatched(tail, "mark") == []


def test_a_pass_stopped_at_the_acknowledgment_for_its_pairs_plans_no_owned_gate(
    machine, monkeypatch, tail
):
    cfg, _script = machine
    _owned_whole(cfg, monkeypatch)
    stand = Stand(monkeypatch, tail, pair=_backup_missing([]))
    envelope = exited(drive(["sync", "land", "--pairs"]), ExitCode.PENDING_HUMAN)
    assert _summary(envelope)["stopped_at"] == "backup-acknowledgment-missing"
    assert sync_owned_step.SUMMARY_KEY not in _summary(envelope)
    assert stand.twins == [] and _dispatched(tail, "mark") == []


def test_a_twin_refused_is_a_warning_row_and_the_pass_ends_as_it_did(machine, monkeypatch, tail):
    cfg, _script = machine
    _owned_whole(cfg, monkeypatch)
    cause = refuse("unavailable-transient", "the account did not answer", origin=("test",)).cause
    stand = Stand(monkeypatch, tail, twin=_refused(cause))
    code, envelope = drive(["sync", "land", "--pairs"])
    assert code == int(ExitCode.OK) and envelope["outcome"] == "no_op", envelope
    mark, twin = _gates(envelope)
    assert mark["state"] == sync_owned_step.WAITING
    assert (twin["state"], twin["reason"], twin["run"]) == (
        sync_owned_step.UNPLANNED, "unavailable-transient", None)
    assert len(stand.twins) == 1, "a twin not planned was rehearsed"
    assert _row(envelope)["status"] == "warn"
    assert "the account did not answer" in _row(envelope)["detail"]


def test_a_twin_the_rule_rehearses_is_shown_again_and_a_failed_one_warns(machine, monkeypatch, tail):
    cfg, _script = machine
    _owned_whole(cfg, monkeypatch)
    stand = Stand(monkeypatch, tail, rehearsal=_rehearsal("equal"))
    envelope = exited(drive(["sync", "land", "--pairs"]))
    job_id = _job_id()
    assert stand.twins[-1] == ["--run", TWIN_RUN, "sync", "twins", "--job", job_id]
    (_mark, twin) = _gates(envelope)
    assert twin["rehearsal"] == {"verdict": sync_owned_step.REHEARSED, "rehearsal_run": TWIN_RUN, "plan_digest": "d"}
    assert twin["state"] == sync_owned_step.WAITING and _row(envelope)["status"] == "info"

    cause = refuse("rekordbox-running", "rekordbox is open", origin=("test",)).cause
    stand.rehearsal = _refused(cause)
    again = exited(drive(["sync", "land", "--pairs"]))
    (_mark, twin) = _gates(again)
    assert (twin["rehearsal"]["verdict"], twin["rehearsal"]["reason"]) == (
        sync_owned_step.FAILED, "rekordbox-running")
    assert f"crate run decide {TWIN_RUN} {TWIN_GATE} abort lets the run go" in twin["message"]
    assert _row(again)["status"] == "warn"


def test_a_mark_run_waiting_unanswered_is_planned_again_in_place(machine, monkeypatch, tail):
    cfg, _script = machine
    _owned_whole(cfg, monkeypatch)
    Stand(monkeypatch, tail)
    first = exited(drive(["sync", "land", "--pairs"]))
    run = _gates(first)[0]["run"]
    job_id = _job_id()
    again = exited(drive(["sync", "land", "--pairs"]))
    assert ["--run", run, "sync", "mark", "--job", job_id] in tail.calls
    assert _gates(again)[0]["run"] == run, "a second waiting run was stacked"


def test_a_mark_run_whose_answer_moved_is_named_and_a_fresh_one_planned(machine, monkeypatch, tail):
    cfg, _script = machine
    _owned_whole(cfg, monkeypatch)
    Stand(monkeypatch, tail)
    exited(drive(["sync", "land", "--pairs"]))  # the job, queued
    for path in gates.run_dir().glob("*.json"):
        state = gates.load(path.stem)
        if state.verb == "sync.mark":
            path.unlink()
    job_id = _job_id()
    old = _mark_run(job_id, answered=True)
    assert gates.waiting(gates.load(old)) is not None, "the fixture is not a settled run"
    envelope = exited(drive(["sync", "land", "--pairs"]))
    mark = _gates(envelope)[0]
    assert mark["run"] != old and mark["state"] == sync_owned_step.WAITING
    clears = f"crate run decide {old} {MARK_GATE} abort"
    assert mark["stale_runs"] == [{"run": old, "gate": MARK_GATE, "clears": clears}]
    assert clears in _row(envelope)["detail"]
    # READ ONLY: the old run's answer stands as it was.
    assert set(gates.load(old).decisions) == {MARK_GATE}


def test_an_unreadable_run_record_is_named_and_warns(machine, monkeypatch, tail):
    cfg, _script = machine
    _owned_whole(cfg, monkeypatch)
    Stand(monkeypatch, tail)
    gates.run_dir().mkdir(parents=True, exist_ok=True)
    gates.run_path("broken-run").write_text("{not json", encoding="utf-8")
    envelope = exited(drive(["sync", "land", "--pairs"]))
    assert _summary(envelope)["owned_gates_unread_runs"] == ["broken-run"]
    assert _row(envelope)["status"] == "warn" and "broken-run" in _row(envelope)["detail"]


def test_waiting_runs_takes_no_run_of_another_job_or_argument(machine):
    entry = registry.entry("sync.mark")
    for argv in (("sync", "mark", "--job", "other"), ("sync", "mark", "--job", "j1", "--playlist", "x")):
        state = gates.new_run(entry)
        state.argv = argv
        state.offers[MARK_GATE] = "digest-a"
        state.open_gate = MARK_GATE
        gates.save(state)
    assert sync_owned_step.waiting_runs(sync_owned_step.MARK, "j1") == ([], [])


def _planted(verb: str, argv: tuple[str, ...], *, gate: str, open_gate: bool = True) -> str:
    """A run recorded as ``verb`` with ``argv``, offered at ``gate``, open there or not."""
    state = gates.new_run(registry.entry(verb))
    state.argv = argv
    state.offers[gate] = "digest-a"
    if open_gate:
        state.open_gate = gate
    gates.save(state)
    return state.run_id


def test_waiting_runs_takes_only_the_verbs_run_waiting_at_its_own_gate(machine):
    words = ("sync", "mark", "--job", "j1")
    # Another verb's run carrying the same words, and a run of the mark waiting elsewhere.
    _planted("sync.twins", words, gate=TWIN_GATE)
    _planted("sync.mark", words, gate="sync.other.gate")
    assert sync_owned_step.waiting_runs(sync_owned_step.MARK, "j1") == ([], [])
    mine = _planted("sync.mark", words, gate=MARK_GATE)
    (found,), _ = sync_owned_step.waiting_runs(sync_owned_step.MARK, "j1")
    assert (found.run_id, found.gate, found.answered) == (mine, MARK_GATE, False)


def test_a_finished_run_of_the_same_job_is_not_taken_as_waiting(machine):
    entry = registry.entry("sync.mark")
    state = gates.new_run(entry)
    state.argv = ("sync", "mark", "--job", "j1")
    state.offers[MARK_GATE] = "digest-a"
    gates.record(state, {one.name: one for one in entry.gates}[MARK_GATE], "apply", actor="a-person")
    gates.save(state)
    assert gates.waiting(gates.load(state.run_id)) is None
    assert sync_owned_step.waiting_runs(sync_owned_step.MARK, "j1") == ([], [])


def test_read_tells_a_quiet_answer_and_another_gate_from_its_own_gate_waiting():
    quiet = sync_owned_step.read(sync_owned_step.TWIN, "j1", *_ok({"items": []}, "no_op"))
    assert (quiet["state"], quiet["run"], quiet["gate"]) == (sync_owned_step.SAME, None, None)
    elsewhere = sync_owned_step.read(
        sync_owned_step.TWIN, "j1", *_refused(_gate("run-x", "intake.land.native"), outcome="blocked")
    )
    assert (elsewhere["state"], elsewhere["reason"], elsewhere["run"]) == (
        sync_owned_step.UNPLANNED, "decision-required", None)
    own = sync_owned_step.read(sync_owned_step.TWIN, "j1", *_twin_waiting("run-y"))
    assert (own["state"], own["run"], own["gate"]) == (sync_owned_step.WAITING, "run-y", TWIN_GATE)


# ---------------------------------------------------------------------------
# R-2669: a mark gate the pass left waiting is withdrawn once the playlist is marked another way.


def _marked_by_a_pass(cfg, job_id: str) -> None:
    """The playlist marked as ``sync mark --pass`` of a later landing records it."""
    mark_record.MarkRecord(cfg).take([
        mark_record.Taken(
            playlist_id="pl-z", name=INSTRUMENTAL, by="2026-12-12-sync",
            how=mark_record.BY_PASS, at="2026-12-12T10:00:00Z",
        )
    ])


def test_a_playlist_marked_by_a_later_pass_withdraws_the_mark_gate_the_pass_left_waiting(
    machine, monkeypatch, tail
):
    cfg, _script = machine
    _owned_whole(cfg, monkeypatch)
    Stand(monkeypatch, tail)
    first = exited(drive(["sync", "land", "--pairs"]))
    run = _gates(first)[0]["run"]
    job_id = _job_id()
    _marked_by_a_pass(cfg, job_id)
    again = exited(drive(["sync", "land", "--pairs"]))
    mark, twin = sorted(_gates(again), key=lambda one: one["verb"])
    assert (mark["verb"], mark["state"], mark["run"], mark["gate"]) == (
        sync_owned_step.MARK, sync_owned_step.WITHDRAWN, run, MARK_GATE), mark
    assert twin["state"] == sync_owned_step.WAITING
    assert ["--run", run, "sync", "mark", "--job", job_id] in tail.calls
    state = gates.load(run)
    assert gates.waiting(state) is None, "the mark's gate is still offered"
    assert MARK_GATE not in state.offers and state.decisions == {}
    assert _row(again)["status"] == "info"
    assert f"run {run} waits no more at {MARK_GATE}, its offer withdrawn" in _row(again)["detail"]
    # The next pass plans the twin alone and leaves no run at the mark's gate.
    third = exited(drive(["sync", "land", "--pairs"]))
    assert [one["verb"] for one in _gates(third)] == [sync_owned_step.TWIN]


def test_the_mark_verb_in_place_with_nothing_to_mark_withdraws_and_a_fresh_one_still_asks(
    machine, monkeypatch, tail
):
    cfg, _script = machine
    _owned_whole(cfg, monkeypatch)
    Stand(monkeypatch, tail)
    run = _gates(exited(drive(["sync", "land", "--pairs"])))[0]["run"]
    job_id = _job_id()
    _marked_by_a_pass(cfg, job_id)
    code, envelope = drive(["--run", run, "sync", "mark", "--job", job_id])
    assert code == int(ExitCode.OK) and envelope["outcome"] == "no_op", envelope
    (said,) = [one["message"] for one in envelope["warnings"] if one["code"] == mark_cli.WITHDRAWN]
    assert f"run {run} waits no more at {MARK_GATE}" in said and "nothing was marked" in said
    assert gates.waiting(gates.load(run)) is None
    # A FRESH RUN WITH NOTHING PLANNED STILL SHOWS ITS GATE, as before.
    code, fresh = drive(["sync", "mark", "--job", job_id])
    assert code == int(ExitCode.DECISION_REQUIRED), fresh
    assert fresh["cause"]["detail"]["gate"] == MARK_GATE


def test_a_mark_run_a_person_answered_is_never_rewritten_once_the_playlist_is_marked(
    machine, monkeypatch, tail
):
    cfg, _script = machine
    _owned_whole(cfg, monkeypatch)
    Stand(monkeypatch, tail)
    exited(drive(["sync", "land", "--pairs"]))  # the job, queued
    for path in gates.run_dir().glob("*.json"):
        if gates.load(path.stem).verb == "sync.mark":
            path.unlink()
    job_id = _job_id()
    old = _mark_run(job_id, answered=True)
    _marked_by_a_pass(cfg, job_id)
    before = gates.load(old).to_json()
    envelope = exited(drive(["sync", "land", "--pairs"]))
    assert [one["verb"] for one in _gates(envelope)] == [sync_owned_step.TWIN]
    assert not [argv for argv in tail.calls if old in argv], "an answered run was dispatched"
    # The verb in place leaves the answer and its offer as they were.
    drive(["--run", old, "sync", "mark", "--job", job_id])
    after = gates.load(old)
    assert after.to_json()["decisions"] == before["decisions"]
    assert MARK_GATE in after.offers, "an answered run's offer was withdrawn"


def test_left_waiting_takes_no_answered_run_no_other_words_and_nothing_owed(machine):
    words = ("sync", "mark", "--job", "j1")
    _planted("sync.mark", ("sync", "mark", "--job", "j1", "--playlist", "x"), gate=MARK_GATE)
    _planted("sync.twins", ("sync", "twins"), gate=TWIN_GATE)
    _planted("sync.twins", words, gate=TWIN_GATE)
    _mark_run("j2", answered=True)
    assert sync_owned_step.left_waiting([]) == ([], [])
    _planted("sync.mark", words, gate=MARK_GATE)
    _planted("sync.twins", ("sync", "twins", "--job", "j3"), gate=TWIN_GATE)
    found, unread = sync_owned_step.left_waiting([])
    assert sorted(found) == [(sync_owned_step.MARK, "j1"), (sync_owned_step.TWIN, "j3")] and unread == []
    assert sync_owned_step.left_waiting([(sync_owned_step.MARK, "j1")])[0] == [(sync_owned_step.TWIN, "j3")]


def test_a_playlist_retitled_with_the_legacy_prefix_is_read_marked_and_owes_no_mark(
    machine, monkeypatch, tail
):
    """As the mark reads it, so a mark it would plan nothing for is never owed nor stacked."""
    from cratekit.sync import playlists

    cfg, _script = machine
    _owned_whole(cfg, monkeypatch)
    Stand(monkeypatch, tail)
    run = _gates(exited(drive(["sync", "land", "--pairs"])))[0]["run"]
    bind_playlists(
        monkeypatch, (_playlist("pl-z", playlists.SWEPT_PREFIX + INSTRUMENTAL), _tracks("701", "702"))
    )
    said = []
    for _ in range(3):
        envelope = exited(drive(["sync", "land", "--pairs"]))
        (row,) = _summary(envelope)["owned_whole"]
        assert row["marked"] is True and not [one for one in row["commands"] if "mark" in one]
        said.append([(one["verb"], one["state"]) for one in _gates(envelope)])
    # Withdrawn once under its run, then never planned again, and no run stacked.
    assert said[0] == [
        (sync_owned_step.TWIN, sync_owned_step.WAITING), (sync_owned_step.MARK, sync_owned_step.WITHDRAWN)]
    assert said[1] == said[2] == [(sync_owned_step.TWIN, sync_owned_step.WAITING)]
    marks = [p.stem for p in gates.run_dir().glob("*.json") if gates.load(p.stem).verb == "sync.mark"]
    assert marks == [run] and gates.waiting(gates.load(run)) is None


def test_the_sweep_names_an_answered_run_beside_it_as_left_and_never_as_planned_afresh(
    machine, monkeypatch, tail
):
    cfg, _script = machine
    _owned_whole(cfg, monkeypatch)
    Stand(monkeypatch, tail)
    run = _gates(exited(drive(["sync", "land", "--pairs"])))[0]["run"]
    job_id = _job_id()
    old = _mark_run(job_id, answered=True)
    _marked_by_a_pass(cfg, job_id)
    mark = next(one for one in _gates(exited(drive(["sync", "land", "--pairs"]))) if one["verb"] == "mark")
    assert (mark["state"], mark["run"]) == (sync_owned_step.WITHDRAWN, run)
    assert f"run {old} at {MARK_GATE} holds an answer over a plan that has since moved, and was left as it is" in mark["message"]
    assert "planned afresh" not in mark["message"]
    assert set(gates.load(old).decisions) == {MARK_GATE}


def test_a_pass_with_no_owned_playlist_names_an_unread_record_alone(machine, monkeypatch, tail):
    cfg, _script = machine
    bind_playlists(monkeypatch)
    Stand(monkeypatch, tail)
    gates.run_dir().mkdir(parents=True, exist_ok=True)
    gates.run_path("broken-run").write_text("{not json", encoding="utf-8")
    envelope = exited(drive(["sync", "land", "--pairs"]))
    assert _summary(envelope)[sync_owned_step.SUMMARY_KEY] == []
    assert _row(envelope)["status"] == "warn"
    assert _row(envelope)["detail"].startswith("1 run record(s) could not be read")


def test_a_run_folder_that_cannot_be_listed_is_named_unread_never_read_as_empty(machine, monkeypatch):
    import os

    gates.run_dir().mkdir(parents=True, exist_ok=True)
    _planted("sync.mark", ("sync", "mark", "--job", "j1"), gate=MARK_GATE)

    def refused(path):
        raise PermissionError(13, "denied", str(path))

    monkeypatch.setattr(os, "listdir", refused)
    assert sync_owned_step.left_waiting([]) == ([], ["the run folder (PermissionError)"])
    assert sync_owned_step.waiting_runs(sync_owned_step.MARK, "j1") == ([], ["the run folder (PermissionError)"])


def test_the_mark_verb_in_place_while_its_playlist_still_owes_a_mark_keeps_asking(
    machine, monkeypatch, tail
):
    cfg, _script = machine
    _owned_whole(cfg, monkeypatch)
    Stand(monkeypatch, tail)
    run = _gates(exited(drive(["sync", "land", "--pairs"])))[0]["run"]
    job_id = _job_id()
    # The playlist is not marked yet, so the run plans a mark and keeps its gate.
    code, envelope = drive(["--run", run, "sync", "mark", "--job", job_id])
    assert code == int(ExitCode.DECISION_REQUIRED), envelope
    assert envelope["cause"]["detail"]["gate"] == MARK_GATE
    assert mark_cli.WITHDRAWN not in [one["code"] for one in envelope.get("warnings") or []]
    assert gates.waiting(gates.load(run)).gate == MARK_GATE


def test_a_file_in_the_run_folder_that_is_no_record_is_neither_read_nor_named_unread(machine):
    gates.run_dir().mkdir(parents=True, exist_ok=True)
    (gates.run_dir() / "notes.txt").write_text("not a run", encoding="utf-8")
    (gates.run_dir() / "LOCK").write_text("", encoding="utf-8")
    assert sync_owned_step.left_waiting([]) == ([], [])
