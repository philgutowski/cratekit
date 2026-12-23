"""U1202: ``crate sync land --pairs`` leaves the set archive waiting at the account gate, beside the mirror.

Only a pass with no landing waiting dispatches it, since a landing's tracks
are what a set waits for; nothing is answered. ``organize --only sets`` stands
in by its answers here, since ``tests/test_set_proof.py`` drives it whole.
"""

from __future__ import annotations

from typing import Any

import pytest

from cratekit.cli import sync_land, sync_owned_step
from cratekit.core.exit_codes import ExitCode
from cratekit.organize import cli as organize_cli
from tests._sync_builders import exited
from tests.acquire_fakes import Landing
from tests.cli_drive import drive
from tests.test_sync_land import _gate, _ok, _refused, _summary
from tests.test_sync_land import machine as machine  # noqa: PLC0414 - the fixture
from tests.test_sync_land import tail as tail  # noqa: PLC0414 - the fixture
from tests.test_sync_land_mirror import ARGV as MIRROR_ARGV
from tests.test_sync_land_mirror import GATE, Mirror, _left, _nothing
from tests.test_sync_land_owned_gates import Stand, _owned_whole
from tests.test_sync_land_rotate import Rotation
from tests.test_sync_mark import fresh_cache as fresh_cache  # noqa: PLC0414 - autouse

ARGV = list(sync_owned_step.SETS_ARGV)
RUN = "run-sets"
PLANNED = {"step": "archive:Harbour Mix", "state": "planned", "detail": "file it", "counts": {"writes": 1}}
SHORT = {
    "step": "archive:Lantern Mix", "state": "listed", "detail": "waiting: lacks 1: Nova Reef - Tide",
    "counts": {"held": 3, "listed": 4, "lacks": 1, "without": 0},
}
UNREAD = {
    "step": "archive:Quarry Mix", "state": "listed", "detail": "waiting: the library could not be read",
    "counts": {}, "reason": "library-volume-unmounted",
}


def _waiting(run_id: str = RUN, *steps: dict) -> tuple[int, dict[str, Any]]:
    cause = _gate(run_id, GATE)
    cause.detail["shown"] = {"items": list(steps or (PLANNED,))}
    return _refused(cause, outcome="blocked")


def _none(*steps: dict) -> tuple[int, dict[str, Any]]:
    code, envelope = _ok({"checks": [], "summary": {"areas": {"account": {
        "digest": "d", "counts": {}, "steps": list(steps)}}}}, "no_op")
    envelope["warnings"] = [{"code": organize_cli.NOTHING_TO_WRITE, "message": "nothing"}]
    return code, envelope


class Sets:
    """``organize --only sets --if-writes`` standing in by one answer, every call kept."""

    def __init__(self, monkeypatch, tail, answer) -> None:
        self.calls: list[list[str]] = []
        inner = tail.__call__

        def routed(argv: list[str]) -> tuple[int, dict[str, Any]]:
            if argv[-len(ARGV):] == ARGV:
                self.calls.append(list(argv))
                return answer
            return inner(argv)

        monkeypatch.setattr(type(tail), "__call__", lambda _self, argv: routed(argv))


def _stands(monkeypatch, tail, answer) -> tuple[Sets, Mirror]:
    Stand(monkeypatch, tail)
    Rotation(monkeypatch, tail)
    mirror = Mirror(monkeypatch, tail, first=_nothing())
    return Sets(monkeypatch, tail, answer), mirror


def _pass(machine, monkeypatch, tail, answer) -> tuple[Sets, dict, dict]:
    cfg, _script = machine
    _owned_whole(cfg, monkeypatch)
    stand, _mirror = _stands(monkeypatch, tail, answer)
    envelope = exited(drive(["sync", "land", "--pairs"]))
    data = ((envelope.get("cause") or {}).get("detail") or {}).get("sync_land") or envelope["data"]
    (row,) = [one for one in data["checks"] if one["key"] == "sync.land.sets"]
    return stand, _summary(envelope), row


def test_a_pass_leaves_the_set_archive_waiting_after_the_rotation_and_before_the_mirror(
    machine, monkeypatch, tail
):
    stand, summary, row = _pass(machine, monkeypatch, tail, _waiting(RUN, PLANNED, SHORT))
    said = summary[sync_owned_step.SETS_KEY]
    assert (said["state"], said["gate"], said["run"]) == (sync_owned_step.WAITING, GATE, RUN)
    assert stand.calls == [ARGV], "planned once, never answered"
    assert not [argv for argv in tail.calls if "decide" in argv], "the pass answered a gate"
    assert said["sets"] == ["Harbour Mix"]
    assert [one["step"] for one in said["left"]] == [SHORT["step"]]
    assert row["status"] == "info", row
    assert "to file: Harbour Mix" in row["detail"]
    assert "Lantern Mix (the library holds 3 of 4, lacks 1)" in row["detail"]
    commands = [" ".join(one) for one in summary["commands"]]
    at = [next(n for n, one in enumerate(commands) if words in one)
          for words in ("inbox rotate", "--only sets", "--only mirror")]
    assert at == sorted(at), commands


def test_a_pass_whose_every_set_is_filed_leaves_no_gate(machine, monkeypatch, tail):
    _stand, summary, row = _pass(machine, monkeypatch, tail, _none())
    assert summary[sync_owned_step.SETS_KEY]["state"] == sync_owned_step.SAME
    assert row["status"] == "info"


def test_a_set_that_could_not_be_read_is_a_warn_row_and_never_nothing_to_write(
    machine, monkeypatch, tail
):
    _stand, summary, row = _pass(machine, monkeypatch, tail, _none(UNREAD))
    said = summary[sync_owned_step.SETS_KEY]
    assert (said["state"], said["reason"]) == (sync_owned_step.UNPLANNED, UNREAD["reason"])
    assert row["status"] == "warn"
    assert f"not read whole: Quarry Mix: {UNREAD['detail']}" in row["detail"]


def test_a_set_not_read_beside_one_at_the_gate_is_a_warn_row(machine, monkeypatch, tail):
    _stand, summary, row = _pass(machine, monkeypatch, tail, _waiting(RUN, PLANNED, UNREAD))
    assert summary[sync_owned_step.SETS_KEY]["state"] == sync_owned_step.WAITING
    assert row["status"] == "warn", row
    assert "not read whole: Quarry Mix" in row["detail"]


def test_a_waiting_set_archive_of_the_passs_own_holds_no_mirror_back(machine, monkeypatch, tail):
    """Both wait at the account gate: only another mirror stands in a mirror's way."""
    state = _left(tuple(ARGV))
    cfg, _script = machine
    _owned_whole(cfg, monkeypatch)
    stand, mirror = _stands(monkeypatch, tail, _waiting(state.run_id))
    exited(drive(["sync", "land", "--pairs"]))
    assert stand.calls == [["--run", state.run_id, *ARGV]], "planned again in place"
    assert mirror.calls == [MIRROR_ARGV]


@pytest.mark.parametrize(("argv", "landing"), [(["sync", "land"], False), (["sync", "land", "--pairs"], True)])
def test_no_set_archive_is_planned_without_pairs_or_beside_a_waiting_landing(
    machine, monkeypatch, tail, argv, landing
):
    cfg, script = machine
    if landing:
        script.landings["101"] = Landing(kind="lossless")
    _owned_whole(cfg, monkeypatch, landing=landing)
    stand, _mirror = _stands(monkeypatch, tail, _waiting())
    envelope = exited(drive(argv), ExitCode.PENDING_HUMAN if landing else ExitCode.OK)
    if landing:
        assert _summary(envelope)["stopped_at"] == sync_land.LAND_GATE
    assert stand.calls == [] and sync_owned_step.SETS_KEY not in _summary(envelope)
