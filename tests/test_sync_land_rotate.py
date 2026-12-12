"""U1119: ``crate sync land --pairs`` ends with ``inbox rotate`` waiting at its own gate, rehearsed.

Only a pass with no landing waiting dispatches it, so a landing answered later
never moves INBOX under the rotation's plan; a pass whose landing failed
dispatches none. Nothing is answered. ``inbox rotate`` stands in by its
answers here, since its own suites drive it on a disposable database.
"""

from __future__ import annotations

from typing import Any

from cratekit.cli import sync_land, sync_owned_step
from cratekit.core.cause import refuse
from cratekit.core.exit_codes import ExitCode
from cratekit.intake import rotate_cli
from tests._sync_builders import exited
from tests.acquire_fakes import Landing
from tests.cli_drive import drive
from tests.test_sync_land import _gate, _ok, _refused, _summary
from tests.test_sync_land import machine as machine  # noqa: PLC0414 - the fixture
from tests.test_sync_land import tail as tail  # noqa: PLC0414 - the fixture
from tests.test_sync_land_owned_gates import Stand, _owned_whole
from tests.test_sync_mark import fresh_cache as fresh_cache  # noqa: PLC0414 - autouse

ROTATE_RUN = "run-rotate"
GATE = rotate_cli.APPROVE_GATE
ARGV = list(sync_owned_step.ROTATE_ARGV)


def _waiting(run_id: str = ROTATE_RUN) -> tuple[int, dict[str, Any]]:
    return _refused(_gate(run_id, GATE), outcome="blocked")


def _rehearsed() -> tuple[int, dict[str, Any]]:
    said = {"verdict": "rehearsed", "plan_digest": "d", "moved": 1, "removed": 0, "repositioned": 2}
    return _ok({"digest": "d", "items": [], "totals": {"rehearsal": said}})


def _nothing() -> tuple[int, dict[str, Any]]:
    code, envelope = _ok({"digest": "d", "items": [], "totals": {}}, "no_op")
    envelope["warnings"] = [{"code": rotate_cli.NOTHING_TO_ROTATE, "message": "nothing"}]
    return code, envelope


class Rotation:
    """``inbox rotate`` standing in by its answers, every call kept."""

    def __init__(self, monkeypatch, tail, *, first=None, rehearsal=None) -> None:
        self.first = first if first is not None else _waiting()
        #: What a run planned again in place answers, its gate shown again by default.
        self.again: tuple[int, dict[str, Any]] | None = None
        self.rehearsal = rehearsal if rehearsal is not None else _rehearsed()
        self.calls: list[list[str]] = []
        inner = tail.__call__

        def routed(argv: list[str]) -> tuple[int, dict[str, Any]]:
            words = list(argv[2:] if argv[:1] == ["--run"] else argv)
            if words[:2] == ["inbox", "rotate"]:
                self.calls.append(list(argv))
                if "--rehearse" in words:
                    return self.rehearsal
                if argv[:1] == ["--run"]:
                    return self.again if self.again is not None else _waiting(argv[1])
                return self.first
            return inner(argv)

        monkeypatch.setattr(type(tail), "__call__", lambda _self, argv: routed(argv))


def _note(envelope: dict) -> dict:
    cause = envelope.get("cause") or {}
    data = (cause.get("detail") or {}).get("sync_land") or envelope["data"]
    (row,) = [one for one in data["checks"] if one["key"] == "sync.land.rotate"]
    return row


def test_a_pass_with_nothing_waiting_leaves_the_rotation_waiting_at_its_gate_rehearsed(
    machine, monkeypatch, tail
):
    cfg, _script = machine
    _owned_whole(cfg, monkeypatch)
    Stand(monkeypatch, tail)
    rotation = Rotation(monkeypatch, tail)
    envelope = exited(drive(["sync", "land", "--pairs"]))
    said = _summary(envelope)[sync_owned_step.ROTATE_KEY]
    assert (said["verb"], said["state"], said["gate"], said["run"]) == (
        sync_owned_step.ROTATE, sync_owned_step.WAITING, GATE, ROTATE_RUN)
    # PLANNED, REHEARSED UNDER ITS RUN, SHOWN AGAIN; never answered.
    assert rotation.calls == [
        ARGV,
        ["--run", ROTATE_RUN, *ARGV, "--rehearse"],
        ["--run", ROTATE_RUN, *ARGV],
    ]
    assert said["rehearsal"]["verdict"] == sync_owned_step.REHEARSED
    assert not [argv for argv in tail.calls if "decide" in argv], "the pass answered a gate"
    # BESIDE THE OWNED GATES.
    assert [one["state"] for one in _summary(envelope)[sync_owned_step.SUMMARY_KEY]] == [
        sync_owned_step.WAITING, sync_owned_step.WAITING]
    row = _note(envelope)
    assert row["status"] == "info" and f"crate inbox rotate --if-writes waits at {GATE}" in row["detail"]


def test_a_rotation_that_plans_nothing_leaves_no_gate(machine, monkeypatch, tail):
    cfg, _script = machine
    _owned_whole(cfg, monkeypatch)
    Stand(monkeypatch, tail)
    rotation = Rotation(monkeypatch, tail, first=_nothing())
    envelope = exited(drive(["sync", "land", "--pairs"]))
    assert _summary(envelope)[sync_owned_step.ROTATE_KEY]["state"] == sync_owned_step.SAME
    assert rotation.calls == [ARGV]


def test_a_failed_rehearsal_is_a_warn_row_and_never_the_passs_failure(machine, monkeypatch, tail):
    cfg, _script = machine
    _owned_whole(cfg, monkeypatch)
    Stand(monkeypatch, tail)
    broken = refuse("internal-error", "the copy could not be written", origin=("test",))
    Rotation(monkeypatch, tail, rehearsal=_refused(broken.cause))
    envelope = exited(drive(["sync", "land", "--pairs"]))
    said = _summary(envelope)[sync_owned_step.ROTATE_KEY]
    assert said["rehearsal"]["verdict"] == sync_owned_step.FAILED
    assert f"an Approve of {GATE} is refused" in said["message"]
    assert _note(envelope)["status"] == "warn"


def test_a_pass_at_its_landing_gate_dispatches_no_rotation(machine, monkeypatch, tail):
    cfg, script = machine
    script.landings["101"] = Landing(kind="lossless")
    _owned_whole(cfg, monkeypatch, landing=True)
    Stand(monkeypatch, tail)
    rotation = Rotation(monkeypatch, tail)
    envelope = exited(drive(["sync", "land", "--pairs"]), ExitCode.PENDING_HUMAN)
    assert _summary(envelope)["stopped_at"] == sync_land.LAND_GATE
    assert sync_owned_step.ROTATE_KEY not in _summary(envelope)
    assert rotation.calls == []


def test_a_pass_whose_landing_failed_dispatches_no_rotation(machine, monkeypatch, tail):
    cfg, script = machine
    script.landings["101"] = Landing(kind="lossless")
    _owned_whole(cfg, monkeypatch, landing=True)
    Stand(monkeypatch, tail)
    rotation = Rotation(monkeypatch, tail)
    broken = refuse("internal-error", "the landing could not be written", origin=("test",))
    tail.landing = lambda _argv: _refused(broken.cause)
    code, envelope = drive(["sync", "land", "--pairs"])
    assert code != int(ExitCode.OK), envelope
    assert rotation.calls == []


def test_without_pairs_no_rotation_is_dispatched(machine, monkeypatch, tail):
    cfg, _script = machine
    _owned_whole(cfg, monkeypatch)
    Stand(monkeypatch, tail)
    rotation = Rotation(monkeypatch, tail)
    envelope = exited(drive(["sync", "land"]))
    assert sync_owned_step.ROTATE_KEY not in _summary(envelope)
    assert rotation.calls == []


def test_a_rotation_left_waiting_is_planned_again_in_place_and_withdrawn_when_it_plans_nothing(
    machine, monkeypatch, tail
):
    from cratekit.cli import gates, registry

    cfg, _script = machine
    _owned_whole(cfg, monkeypatch)
    Stand(monkeypatch, tail)
    state = gates.new_run(registry.entry("inbox.rotate"))
    state.argv = tuple(ARGV)
    state.offers[GATE] = "digest-a"
    state.open_gate = GATE
    gates.save(state)
    rotation = Rotation(monkeypatch, tail, first=_nothing())
    rotation.again = _nothing()
    envelope = exited(drive(["sync", "land", "--pairs"]))
    said = _summary(envelope)[sync_owned_step.ROTATE_KEY]
    assert rotation.calls == [["--run", state.run_id, *ARGV]]
    assert (said["state"], said["run"]) == (sync_owned_step.WITHDRAWN, state.run_id)
