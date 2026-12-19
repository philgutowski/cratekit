"""U1159: ``crate organize --if-writes`` asks no empty question, and the account gate counts each folder.

Driven through the real dispatcher on a disposable database and the strict
fake account, as ``tests/test_organize.py`` drives the verb. A plan that
writes nothing ends with no gate and withdraws one a run left waiting; a plan
that could not be read ends with no gate and withdraws nothing, its refusal
said. The gate's ``mirror counts`` fact names each folder's playlists made and
removed, tracks added and taken off, and rows unmatched. D1 applies.
"""

from __future__ import annotations

from cratekit.cli import gates
from cratekit.core import provider_gate
from cratekit.core.cause import Cause, CratekitError, Remediation
from cratekit.core.exit_codes import Remedy
from cratekit.organize import cli as organize_cli
from cratekit.organize import rekordbox
from tests.cli_drive import drive
from tests.test_organize import (
    ACCOUNT_GATE,
    ASKED,
    OK,
    ONLY_MIRROR,
    _again,
    _answered,
    _made_after,
    _not_planned,
    _refused,
)
from tests.test_organize import _platform_seams as _platform_seams  # noqa: PLC0414 - autouse
from tests.test_organize import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_organize import machine as machine  # noqa: PLC0414 - fixture
from tests.test_organize import seams as seams  # noqa: PLC0414 - fixture
from tests.test_organize import world as world  # noqa: PLC0414 - fixture
from tests.test_outbound_workers import _less_work as _less_work  # noqa: PLC0414 - fixture

IF_WRITES = [*ONLY_MIRROR, "--if-writes"]


def _settled(monkeypatch) -> None:
    """Every write the full verb plans made, so the mirror alone has nothing to write."""
    assert _answered()[0] == OK
    monkeypatch.setattr(rekordbox, "plan_area", _not_planned)
    code, done = _again(_refused(ONLY_MIRROR, ACCOUNT_GATE)["run_id"], ONLY_MIRROR)
    assert code == ASKED, done
    run_id = done["run_id"]
    assert drive(["run", "decide", run_id, ACCOUNT_GATE, "apply", "--actor", "a-person"])[0] == OK
    assert _again(run_id, ONLY_MIRROR)[0] == OK


def _codes(envelope: dict) -> list[str]:
    return [one["code"] for one in envelope["warnings"]]


def test_a_mirror_with_nothing_to_write_asks_no_question(world, monkeypatch):
    _settled(monkeypatch)
    code, done = drive(IF_WRITES)
    assert code == OK, done
    assert done["outcome"] == "no_op"
    assert organize_cli.NOTHING_TO_WRITE in _codes(done)
    state = gates.load(done["run_id"])
    assert gates.waiting(state) is None and state.decisions == {}


def test_without_if_writes_the_same_plan_still_asks(world, monkeypatch):
    _settled(monkeypatch)
    _refused(ONLY_MIRROR, ACCOUNT_GATE)


def test_a_mirror_with_a_write_asks_its_gate_as_ever(world, monkeypatch):
    _settled(monkeypatch)
    _made_after(world[0])
    refused = _refused(IF_WRITES, ACCOUNT_GATE)
    planned = [one for one in refused["cause"]["detail"]["shown"]["items"] if one["state"] == "planned"]
    assert planned and all(one["step"].startswith("mirror:") for one in planned), planned


def test_a_waiting_run_planned_again_with_nothing_to_write_is_withdrawn(world, monkeypatch):
    cfg = world[0]
    _settled(monkeypatch)
    _made_after(cfg, "Made And Then Gone")
    run_id = _refused(IF_WRITES, ACCOUNT_GATE)["run_id"]
    # WHAT THE GATE OFFERED LEFT THE LIBRARY, so the mirror plans nothing now.
    _removed_playlist(cfg, "Made And Then Gone")
    code, done = _again(run_id, IF_WRITES)
    assert code == OK, done
    said = [one["message"] for one in done["warnings"] if one["code"] == organize_cli.NOTHING_TO_WRITE]
    assert said and f"run {run_id} waits no more at {ACCOUNT_GATE}" in said[0], said
    assert gates.waiting(gates.load(run_id)) is None


def _removed_playlist(cfg, name: str) -> None:
    from tests.test_organize import _removed

    _removed(cfg, "Name", name)


def test_a_mirror_the_hours_line_stops_asks_nothing_and_withdraws_nothing(world, monkeypatch):
    cfg, _fake, held, _inbox, _ids = world
    _settled(monkeypatch)
    _made_after(cfg)
    run_id = _refused(IF_WRITES, ACCOUNT_GATE)["run_id"]
    stop = Cause(
        reason=provider_gate.BUDGET, message="the line frees at 2026-12-19T11:40:00Z",
        remediation=Remediation(remedy=Remedy.RETRY_LATER, steps=("wait",)), origin=("test",),
    )

    def stopped() -> dict:
        raise CratekitError(stop)

    monkeypatch.setattr(held, "folders", stopped)
    code, done = _again(run_id, IF_WRITES)
    assert code == OK, done
    assert "organize-step-refused" in _codes(done)
    assert any("2026-12-19T11:40:00Z" in one["message"] for one in done["warnings"]), done["warnings"]
    # ABSENCE IS NOT READ AS ABSENCE: what the gate offered still waits on its run.
    waits = gates.waiting(gates.load(run_id))
    assert waits is not None and waits.gate == ACCOUNT_GATE


def test_the_account_gate_counts_each_mirrored_folder(world, monkeypatch):
    cfg = world[0]
    _settled(monkeypatch)
    _made_after(cfg)
    shown = _refused(IF_WRITES, ACCOUNT_GATE)["cause"]["detail"]["shown"]
    lines = shown[organize_cli.MIRROR_COUNTS_FACT]
    # THE FOLDER THAT GAINED A PLAYLIST, and every folder with a row unmatched, each counted.
    (made,) = [line for line in lines if ": 1 playlist(s) made, 0 removed" in line]
    planned = [one for one in shown["items"] if one["state"] == "planned"]
    (step,) = planned
    folder = step["step"].partition(":")[2]
    assert made == (
        f"{folder}: 1 playlist(s) made, 0 removed, 0 renamed, {step['counts']['add']} track(s) added, "
        f"0 taken off, {step['counts']['unmatched']} row(s) unmatched"
    )
    assert all(line.endswith("row(s) unmatched") for line in lines), lines
    # A FOLDER WITH NOTHING TO WRITE BUT ROWS UNMATCHED is counted too.
    unmatched_only = [
        line for line in lines
        if ": 0 playlist(s) made, 0 removed, 0 renamed, 0 track(s) added, 0 taken off" in line
    ]
    assert unmatched_only and not unmatched_only[0].endswith(" 0 row(s) unmatched"), lines


def test_inbox_unread_asks_nothing_and_withdraws_nothing(world, monkeypatch):
    from cratekit.organize import account_mirror

    cfg = world[0]
    _settled(monkeypatch)
    _made_after(cfg, "Made And Then Gone")
    run_id = _refused(IF_WRITES, ACCOUNT_GATE)["run_id"]
    _removed_playlist(cfg, "Made And Then Gone")
    said = "INBOX is not mirrored: the database is older than the registry"
    monkeypatch.setattr(account_mirror, "_inbox", lambda *_args, **_kwargs: ("", said))
    code, done = _again(run_id, IF_WRITES)
    assert code == OK, done
    (nothing,) = [one["message"] for one in done["warnings"] if one["code"] == organize_cli.NOTHING_TO_WRITE]
    assert "so no offer is withdrawn" in nothing, nothing
    waits = gates.waiting(gates.load(run_id))
    assert waits is not None and waits.gate == ACCOUNT_GATE


def test_the_account_gate_names_the_calls_its_continue_needs(world, monkeypatch):
    cfg, _fake, held, _inbox, _ids = world
    _settled(monkeypatch)
    _made_after(cfg)
    # THE ACCOUNT'S LISTING SPENDS 677 CALLS, as a refresh of the whole mirror did live.
    spent = [provider_gate.Spend()]
    listed = held.folders

    def folders():
        spent.append(provider_gate.Spend(calls=spent[-1].calls + 677))
        return listed()

    monkeypatch.setattr(held, "folders", folders)
    monkeypatch.setattr(provider_gate, "process_spend", lambda: spent[-1])
    shown = _refused(IF_WRITES, ACCOUNT_GATE)["cause"]["detail"]["shown"]
    fact = shown[organize_cli.CALLS_FACT]
    # 677 the plan spent and the one playlist made, half again, in hundreds.
    assert fact["calls"] == 1100, fact
    assert fact["calls_per_hour"] is None or fact["calls_per_hour"] >= 1100


def test_the_calls_a_cheap_plan_names_never_fall_under_the_configured_ceiling(world, monkeypatch):
    from cratekit.core import config

    cfg = world[0]
    _settled(monkeypatch)
    _made_after(cfg)
    monkeypatch.setattr(provider_gate, "process_spend", lambda: provider_gate.Spend())
    fact = _refused(IF_WRITES, ACCOUNT_GATE)["cause"]["detail"]["shown"][organize_cli.CALLS_FACT]
    assert fact["calls"] == config.load().provider.calls_per_command == 500, fact


def test_the_calls_to_continue_count_the_writes_beside_the_plans_spend(machine, monkeypatch):
    """A node made, removed or renamed is a call, and so is each hundred tracks."""
    from cratekit.organize.steps import PLANNED, Area, Step

    counts = {"create folder": 1, "create playlist": 2, "remove playlist": 1, "rename": 1,
              "add": 1950, "remove": 101, "unmatched": 40, "left": 3}
    area = Area(name="account", steps=[Step(key="mirror:Techno", title="t", state=PLANNED,
                                            detail="", counts=counts)])
    # 5 nodes, 20 add calls, 2 remove calls: 27 writes beside the plan's 600 calls.
    monkeypatch.setattr(provider_gate, "process_spend", lambda: provider_gate.Spend(calls=600))
    fact = organize_cli._calls_to_continue(machine, area, provider_gate.Spend())
    assert fact["calls"] == 1000, fact  # 627 and half again, 940.5, in hundreds
