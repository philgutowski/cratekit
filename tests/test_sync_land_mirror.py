"""U1159: ``crate sync land --pairs`` ends with the account mirror planned and waiting at its gate.

Only a pass with no landing waiting dispatches ``organize --only mirror
--if-writes``, after the rotation, so its plan reads the tree every write of
the pass left; a pass whose landing waits or failed dispatches none. A run of
it left waiting is planned again in place, withdrawn when it plans nothing,
and never stands beside a second. Nothing is answered, no account is reached:
``organize`` stands in by its answers here, and its own ``--if-writes`` is
driven over the strict fake account in ``tests/test_organize_if_writes.py``.
"""

from __future__ import annotations

from typing import Any

from cratekit.cli import gates, registry, sync_land, sync_owned_step
from cratekit.core import provider_gate
from cratekit.core.cause import Cause, Remediation
from cratekit.core.exit_codes import ExitCode, Remedy
from cratekit.organize import cli as organize_cli
from tests._sync_builders import exited
from tests.acquire_fakes import Landing
from tests.cli_drive import drive
from tests.test_sync_land import _gate, _ok, _refused, _summary
from tests.test_sync_land import machine as machine  # noqa: PLC0414 - the fixture
from tests.test_sync_land import tail as tail  # noqa: PLC0414 - the fixture
from tests.test_sync_land_owned_gates import Stand, _owned_whole
from tests.test_sync_land_rotate import Rotation
from tests.test_sync_mark import fresh_cache as fresh_cache  # noqa: PLC0414 - autouse

MIRROR_RUN = "run-mirror"
GATE = organize_cli.ACCOUNT_GATE
ARGV = list(sync_owned_step.MIRROR_ARGV)
#: The new batch the pass landed, as the mirror's INBOX step names its playlist.
BATCH = "INBOX 2026-12-19 Tidal playlists"


def _steps(*, refused: str | None = None) -> list[dict[str, Any]]:
    """The account area's steps as the gate shows them: INBOX gains the batch, Techno is equal."""
    made = {
        "step": "mirror:INBOX", "title": "mirror INBOX onto the account", "state": "planned",
        "detail": "create 1 playlist", "counts": {
            "create folder": 0, "create playlist": 1, "add": 3, "remove": 0,
            "unmatched": 2, "left": 0, "remove playlist": 1, "rename": 1,
        },
        "plan": [{"folder": "INBOX", "action": "reuse"},
                 {"playlist": BATCH, "action": "create", "tracks": 3, "add": 3, "remove": 0}],
    }
    equal = {
        "step": "mirror:Techno", "title": "mirror Techno onto the account", "state": "nothing",
        "detail": "nothing to write", "counts": {"unmatched": 0}, "plan": [],
    }
    steps = [made, equal]
    if refused is not None:
        steps.append({
            "step": "mirror:House", "title": "mirror House onto the account", "state": "refused",
            "detail": f"House was {refused}", "counts": {}, "plan": [], "reason": refused,
        })
    return steps


def _waiting(run_id: str = MIRROR_RUN, *, refused: str | None = None) -> tuple[int, dict[str, Any]]:
    shown = {"area": "account", "items": _steps(refused=refused)}
    return _refused(_gate(run_id, GATE, shown=shown), outcome="blocked")


def _nothing(*, refused: tuple[str, str] | None = None) -> tuple[int, dict[str, Any]]:
    steps = [{"step": "mirror:Techno", "title": "mirror Techno onto the account",
              "state": "nothing", "detail": "nothing to write", "counts": {}, "plan": []}]
    if refused is not None:
        reason, said = refused
        steps.append({"step": "mirror", "title": "mirror the routing tree onto the account",
                      "state": "refused", "detail": said, "counts": {}, "plan": [], "reason": reason})
    data = {"checks": [], "summary": {"report": False, "answers": {}, "areas": {
        "account": {"digest": "d", "counts": {}, "steps": steps}}}}
    code, envelope = _ok(data, "no_op")
    envelope["warnings"] = [{"code": organize_cli.NOTHING_TO_WRITE, "message": "nothing"}]
    return code, envelope


class Mirror:
    """``organize --only mirror --if-writes`` standing in by its answers, every call kept."""

    def __init__(self, monkeypatch, tail, *, first=None, spend: int = 0) -> None:
        self.first = first if first is not None else _waiting()
        #: What a run planned again in place answers, its gate shown again by default.
        self.again: tuple[int, dict[str, Any]] | None = None
        self.calls: list[list[str]] = []
        self.spent = provider_gate.Spend()
        inner = tail.__call__

        def routed(argv: list[str]) -> tuple[int, dict[str, Any]]:
            words = list(argv[2:] if argv[:1] == ["--run"] else argv)
            # THE SET ARCHIVE IS THE SAME VERB (U1202), and its own suite drives it.
            if words[:1] == ["organize"] and "mirror" in words:
                self.calls.append(list(argv))
                # THE CALLS THE PLAN SPENT, as the provider gate counts this process's.
                self.spent = provider_gate.Spend(self.spent.calls + spend, self.spent.rate_limited)
                if argv[:1] == ["--run"]:
                    return self.again if self.again is not None else _waiting(argv[1])
                return self.first
            return inner(argv)

        monkeypatch.setattr(type(tail), "__call__", lambda _self, argv: routed(argv))
        monkeypatch.setattr(provider_gate, "process_spend", lambda: self.spent)


def _note(envelope: dict) -> dict:
    cause = envelope.get("cause") or {}
    data = (cause.get("detail") or {}).get("sync_land") or envelope["data"]
    (row,) = [one for one in data["checks"] if one["key"] == "sync.land.mirror"]
    return row


def _left(argv: tuple[str, ...] = tuple(ARGV), *, answered: bool = False) -> gates.RunState:
    """A run of ``organize`` left waiting at the account gate, as a pass or a person left it."""
    state = gates.new_run(registry.entry("organize"))
    state.argv = argv
    state.offers[GATE] = "digest-a"
    state.open_gate = GATE
    if answered:
        state.decisions[GATE] = gates.Decision(
            option="apply", actor="app", recorded="2026-12-19T10:00:00Z", digest="digest-b")
    gates.save(state)
    return state


def _pass(machine, monkeypatch, tail, **mirror) -> tuple[Mirror, dict]:
    cfg, _script = machine
    _owned_whole(cfg, monkeypatch)
    Stand(monkeypatch, tail)
    Rotation(monkeypatch, tail)
    stand = Mirror(monkeypatch, tail, **mirror)
    return stand, exited(drive(["sync", "land", "--pairs"]))


def test_a_pass_with_nothing_waiting_leaves_the_mirror_waiting_at_its_gate_with_its_counts(
    machine, monkeypatch, tail
):
    stand, envelope = _pass(machine, monkeypatch, tail, spend=677)
    said = _summary(envelope)[sync_owned_step.MIRROR_KEY]
    assert (said["verb"], said["state"], said["gate"], said["run"]) == (
        sync_owned_step.MIRROR, sync_owned_step.WAITING, GATE, MIRROR_RUN)
    # PLANNED ONCE, NEVER ANSWERED, never rehearsed: an account only step.
    assert stand.calls == [ARGV]
    assert not [argv for argv in tail.calls if "decide" in argv], "the pass answered a gate"
    # THE PLAN NAMES THE NEW BATCH'S INBOX PLAYLIST, by its folder's counts.
    assert said["folders"] == [{
        "folder": "INBOX", "created": 1, "removed": 1, "renamed": 1, "added": 3, "taken_off": 0,
        "unmatched": 2,
    }]
    assert said["calls"] == 677
    row = _note(envelope)
    assert row["status"] == "info", row
    assert f"crate organize --only mirror --if-writes waits at {GATE}" in row["detail"]
    assert (
        "INBOX: 1 playlist(s) made, 1 removed, 1 renamed, 3 track(s) added, 0 taken off, "
        "2 row(s) unmatched"
    ) in row["detail"]
    assert "677 call(s) to the streaming provider" in row["detail"]


def test_the_mirror_is_planned_after_the_rotation_and_every_other_step_of_the_pass(
    machine, monkeypatch, tail
):
    _stand, envelope = _pass(machine, monkeypatch, tail)
    commands = [" ".join(one) for one in _summary(envelope)["commands"]]
    (mirror_at,) = [n for n, one in enumerate(commands) if " --only mirror " in f" {one} "]
    assert mirror_at == len(commands) - 1, commands
    assert any(" inbox rotate " in f" {one} " for one in commands[:mirror_at]), commands


def test_a_pass_at_its_landing_gate_dispatches_no_mirror(machine, monkeypatch, tail):
    cfg, script = machine
    script.landings["101"] = Landing(kind="lossless")
    _owned_whole(cfg, monkeypatch, landing=True)
    Stand(monkeypatch, tail)
    stand = Mirror(monkeypatch, tail)
    envelope = exited(drive(["sync", "land", "--pairs"]), ExitCode.PENDING_HUMAN)
    assert _summary(envelope)["stopped_at"] == sync_land.LAND_GATE
    assert sync_owned_step.MIRROR_KEY not in _summary(envelope)
    assert stand.calls == []


def test_a_pass_whose_landing_failed_dispatches_no_mirror(machine, monkeypatch, tail):
    from cratekit.core.cause import refuse

    cfg, script = machine
    script.landings["101"] = Landing(kind="lossless")
    _owned_whole(cfg, monkeypatch, landing=True)
    Stand(monkeypatch, tail)
    stand = Mirror(monkeypatch, tail)
    broken = refuse("internal-error", "the landing could not be written", origin=("test",))
    tail.landing = lambda _argv: _refused(broken.cause)
    code, envelope = drive(["sync", "land", "--pairs"])
    assert code != int(ExitCode.OK), envelope
    assert stand.calls == []


def test_without_pairs_no_mirror_is_dispatched(machine, monkeypatch, tail):
    cfg, _script = machine
    _owned_whole(cfg, monkeypatch)
    Stand(monkeypatch, tail)
    stand = Mirror(monkeypatch, tail)
    envelope = exited(drive(["sync", "land"]))
    assert sync_owned_step.MIRROR_KEY not in _summary(envelope)
    assert stand.calls == []


def test_a_mirror_left_waiting_is_planned_again_in_place_never_beside_a_second(
    machine, monkeypatch, tail
):
    state = _left()
    stand, envelope = _pass(machine, monkeypatch, tail)
    said = _summary(envelope)[sync_owned_step.MIRROR_KEY]
    assert stand.calls == [["--run", state.run_id, *ARGV]]
    assert (said["state"], said["run"]) == (sync_owned_step.WAITING, state.run_id)


def test_a_mirror_left_waiting_that_now_plans_nothing_is_withdrawn(machine, monkeypatch, tail):
    state = _left()
    cfg, _script = machine
    _owned_whole(cfg, monkeypatch)
    Stand(monkeypatch, tail)
    Rotation(monkeypatch, tail)
    stand = Mirror(monkeypatch, tail)
    stand.again = _nothing()
    envelope = exited(drive(["sync", "land", "--pairs"]))
    assert stand.calls == [["--run", state.run_id, *ARGV]]
    said = _summary(envelope)[sync_owned_step.MIRROR_KEY]
    assert (said["state"], said["run"]) == (sync_owned_step.WITHDRAWN, state.run_id)
    assert _note(envelope)["status"] == "info"


def test_a_mirror_that_plans_nothing_leaves_no_gate(machine, monkeypatch, tail):
    stand, envelope = _pass(machine, monkeypatch, tail, first=_nothing())
    said = _summary(envelope)[sync_owned_step.MIRROR_KEY]
    assert said["state"] == sync_owned_step.SAME
    assert stand.calls == [ARGV]
    assert _note(envelope)["status"] == "info"


def test_a_person_s_own_mirror_run_waiting_is_left_and_no_second_is_planned(
    machine, monkeypatch, tail
):
    state = _left(("organize", "--only", "mirror"))
    stand, envelope = _pass(machine, monkeypatch, tail)
    said = _summary(envelope)[sync_owned_step.MIRROR_KEY]
    assert stand.calls == []
    assert (said["state"], said["reason"]) == (sync_owned_step.UNPLANNED, sync_owned_step.MIRROR_HELD)
    assert state.run_id in said["message"]
    assert _note(envelope)["status"] == "warn"


def test_an_answered_mirror_run_is_left_to_its_continue_and_no_second_is_planned(
    machine, monkeypatch, tail
):
    state = _left(answered=True)
    stand, envelope = _pass(machine, monkeypatch, tail)
    said = _summary(envelope)[sync_owned_step.MIRROR_KEY]
    assert stand.calls == []
    assert said["reason"] == sync_owned_step.MIRROR_HELD
    assert f"crate run decide {state.run_id} {GATE} abort" in said["message"]


def _budget() -> Cause:
    return Cause(
        reason=provider_gate.BUDGET,
        message="the account has made 1500 calls in the last hour; the line frees at 2026-12-19T11:40:00Z",
        remediation=Remediation(remedy=Remedy.RETRY_LATER, steps=("wait until 2026-12-19T11:40:00Z",)),
        origin=("test",), detail={"frees_at": "2026-12-19T11:40:00Z"},
    )


def test_a_plan_the_hours_line_stops_inside_the_mirror_is_a_warn_row_naming_when(
    machine, monkeypatch, tail
):
    cause = _budget()
    _stand, envelope = _pass(
        machine, monkeypatch, tail, first=_nothing(refused=(cause.reason, cause.message)), spend=12)
    said = _summary(envelope)[sync_owned_step.MIRROR_KEY]
    assert (said["state"], said["reason"]) == (sync_owned_step.UNPLANNED, provider_gate.BUDGET)
    row = _note(envelope)
    assert row["status"] == "warn"
    assert "the hour's line" in row["detail"] and "2026-12-19T11:40:00Z" in row["detail"]
    assert "12 call(s) to the streaming provider" in row["detail"]
    # NEVER THE PASS'S FAILURE.
    assert envelope["outcome"] in ("ok", "no_op")


def test_a_plan_the_hours_line_stops_before_organize_answers_is_a_warn_row_naming_when(
    machine, monkeypatch, tail
):
    _stand, envelope = _pass(
        machine, monkeypatch, tail, first=_refused(_budget(), outcome="blocked"))
    said = _summary(envelope)[sync_owned_step.MIRROR_KEY]
    assert said["reason"] == provider_gate.BUDGET
    row = _note(envelope)
    assert row["status"] == "warn" and "2026-12-19T11:40:00Z" in row["detail"]


def test_a_gate_with_a_refused_folder_waits_and_says_so_as_a_warn_row(machine, monkeypatch, tail):
    _stand, envelope = _pass(machine, monkeypatch, tail, first=_waiting(refused="account-mirror-ambiguous"))
    said = _summary(envelope)[sync_owned_step.MIRROR_KEY]
    assert said["state"] == sync_owned_step.WAITING
    assert [one["step"] for one in said["refused"]] == ["mirror:House"]
    assert _note(envelope)["status"] == "warn"


def test_the_steps_names_are_the_organize_verbs_own():
    """Named in the CLI layer so it imports no module's verb; held here to ``organize``'s."""
    from cratekit.organize import account_mirror

    entry = registry.entry(sync_owned_step.VERBS[sync_owned_step.MIRROR])
    assert sync_owned_step.GATES[sync_owned_step.MIRROR] in {spec.name for spec in entry.gates}
    assert sync_owned_step.GATES[sync_owned_step.MIRROR] == organize_cli.ACCOUNT_GATE
    assert sync_owned_step.MIRROR_KIND == account_mirror.MIRROR
    assert ARGV[:3] == ["organize", "--only", account_mirror.MIRROR] and ARGV[3] == "--if-writes"


def test_two_of_the_passs_own_mirror_runs_waiting_are_both_held_and_none_planned(
    machine, monkeypatch, tail
):
    first, second = _left(), _left()
    stand, envelope = _pass(machine, monkeypatch, tail)
    said = _summary(envelope)[sync_owned_step.MIRROR_KEY]
    assert stand.calls == []
    assert said["reason"] == sync_owned_step.MIRROR_HELD
    assert first.run_id in said["message"] and second.run_id in said["message"]
    assert _note(envelope)["status"] == "warn"


def test_a_run_record_that_cannot_be_read_is_named_on_a_warn_row(machine, monkeypatch, tail):
    import os

    os.makedirs(gates.run_dir(), exist_ok=True)
    with open(os.path.join(gates.run_dir(), "broken-run.json"), "w", encoding="utf-8") as out:
        out.write("{ not json")
    _stand, envelope = _pass(machine, monkeypatch, tail)
    said = _summary(envelope)[sync_owned_step.MIRROR_KEY]
    assert said["state"] == sync_owned_step.WAITING
    assert said["unread_runs"] == ["broken-run"]
    row = _note(envelope)
    assert row["status"] == "warn" and "broken-run" in row["detail"]


def test_a_waiting_run_the_hours_line_stops_planning_again_is_named_still_waiting(
    machine, monkeypatch, tail
):
    state = _left()
    cfg, _script = machine
    _owned_whole(cfg, monkeypatch)
    Stand(monkeypatch, tail)
    Rotation(monkeypatch, tail)
    stand = Mirror(monkeypatch, tail)
    cause = _budget()
    stand.again = _nothing(refused=(cause.reason, cause.message))
    envelope = exited(drive(["sync", "land", "--pairs"]))
    said = _summary(envelope)[sync_owned_step.MIRROR_KEY]
    assert (said["state"], said["run"]) == (sync_owned_step.UNPLANNED, state.run_id)
    assert f"run {state.run_id} still waits at {GATE} with the plan it showed before" in said["message"]
    assert _note(envelope)["status"] == "warn"


def test_inbox_the_mirror_could_not_read_is_never_nothing_to_write(machine, monkeypatch, tail):
    code, envelope = _nothing()
    unread = {"step": sync_owned_step.INBOX_UNREAD_STEP, "title": "mirror INBOX onto the account",
              "state": "listed", "detail": "INBOX is not mirrored: the registry names no INBOX",
              "counts": {}, "plan": []}
    envelope["data"]["summary"]["areas"]["account"]["steps"].append(unread)
    _stand, done = _pass(machine, monkeypatch, tail, first=(code, envelope))
    said = _summary(done)[sync_owned_step.MIRROR_KEY]
    assert (said["state"], said["reason"]) == (sync_owned_step.UNPLANNED, sync_owned_step.INBOX_UNREAD)
    assert "the registry names no INBOX" in said["message"]
    assert _note(done)["status"] == "warn"


def test_the_inbox_step_names_are_the_organize_verbs_own():
    assert sync_owned_step.INBOX_UNREAD_STEP == organize_cli.INBOX_UNREAD_STEP


def test_a_person_s_organize_waiting_at_the_database_gate_holds_no_mirror(machine, monkeypatch, tail):
    """Only a run waiting at the account gate stands beside a second mirror there."""
    state = _left(("organize",))
    state.offers.pop(GATE)
    state.offers[organize_cli.REKORDBOX_GATE] = "digest-db"
    state.open_gate = organize_cli.REKORDBOX_GATE
    gates.save(state)
    stand, envelope = _pass(machine, monkeypatch, tail)
    assert stand.calls == [ARGV]
    assert _summary(envelope)[sync_owned_step.MIRROR_KEY]["state"] == sync_owned_step.WAITING


def test_a_stop_at_another_gate_is_never_read_as_the_mirror_waiting(machine, monkeypatch, tail):
    other = "cloud.sync.unreadable"
    _stand, envelope = _pass(
        machine, monkeypatch, tail, first=_refused(_gate(MIRROR_RUN, other), outcome="blocked"))
    said = _summary(envelope)[sync_owned_step.MIRROR_KEY]
    assert (said["state"], said["gate"]) == (sync_owned_step.UNPLANNED, None)
    assert _note(envelope)["status"] == "warn"
