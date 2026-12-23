"""U1204: ``crate sync land --pairs`` leaves ``sync twins --moves`` waiting at its gate, answering nothing.

Only while ``outbound.twin_homes`` maps a folder, and never beside a landing
waiting at its gate. The verb stands in by its answers here, since its own
suite drives it on a disposable database.
"""

from __future__ import annotations

from dataclasses import replace
from types import MappingProxyType, SimpleNamespace
from typing import Any

import pytest

from cratekit.cli import sync_land, sync_night, sync_owned_step
from cratekit.core import config
from cratekit.core.exit_codes import ExitCode
from cratekit.intake import land_native
from cratekit.sync import twins_cli
from tests._sync_builders import exited
from tests.acquire_fakes import Landing
from tests.cli_drive import drive
from tests.test_sync_land import _gate, _ok, _refused, _summary
from tests.test_sync_land import machine as machine  # noqa: PLC0414 - the fixture
from tests.test_sync_land import tail as tail  # noqa: PLC0414 - the fixture
from tests.test_sync_land_owned_gates import Stand, _owned_whole, _twin_waiting
from tests.test_sync_land_owned_left import INSTRUMENTAL, WARMUP, _landing_pass
from tests.test_sync_mark import fresh_cache as fresh_cache  # noqa: PLC0414 - autouse
from tests.test_sync_night import _standing, _status
from tests.test_sync_night import plain as plain  # noqa: PLC0414 - the fixture

RUN = "run-moves"
GATE = twins_cli.APPROVE_GATE
ARGV = ["sync", "twins", "--moves"]
KEY = "twin_moves"


def _waiting(run_id: str = RUN) -> tuple[int, dict[str, Any]]:
    return _refused(_gate(run_id, GATE), outcome="blocked")


def _nothing(*warnings: dict[str, str]) -> tuple[int, dict[str, Any]]:
    code, envelope = _ok({"digest": "d", "items": [], "totals": {}}, "no_op")
    envelope["warnings"] = [*warnings, {"code": twins_cli.NOTHING, "message": "nothing"}]
    return code, envelope


@pytest.fixture
def moves(machine, monkeypatch, tail):
    """``sync twins --moves`` standing in, with one folder mapped: the calls it was given."""
    cfg, _script = machine
    # NO OWNED TWIN WAITS, which would put the move off.
    stand = Stand(monkeypatch, tail, twin=_nothing())
    calls: list[list[str]] = []
    answers = {"first": _waiting(), "owned": stand}
    inner = type(tail).__call__

    def routed(self, argv: list[str]) -> tuple[int, dict[str, Any]]:
        words = list(argv[2:] if argv[:1] == ["--run"] else argv)
        if words[:3] != ARGV:
            return inner(self, argv)
        calls.append(list(argv))
        if "--rehearse" in words:
            said = {"verdict": "rehearsed", "plan_digest": "d", "made": 0, "moved": 1}
            return _ok({"digest": "d", "items": [], "totals": {"rehearsal": said}})
        return _waiting(argv[1]) if argv[:1] == ["--run"] else answers["first"]

    monkeypatch.setattr(type(tail), "__call__", routed)
    moved = replace(cfg, outbound=replace(
        cfg.outbound, twin_homes=MappingProxyType({"Guest Inbox": "GUEST"})))
    monkeypatch.setattr(config, "load", lambda *args, **kwargs: moved)
    return cfg, calls, answers


def _note(envelope: dict) -> dict:
    (row,) = [one for one in envelope["data"]["checks"] if one["key"] == f"sync.land.{KEY}"]
    return row


def test_a_pass_leaves_the_move_waiting_at_its_gate_rehearsed_and_answers_nothing(
    moves, monkeypatch, tail
):
    cfg, calls, _answers = moves
    _owned_whole(cfg, monkeypatch)
    envelope = exited(drive(["sync", "land", "--pairs"]))
    said = _summary(envelope)[KEY]
    assert (said["state"], said["gate"], said["run"]) == ("waiting", GATE, RUN)
    assert calls == [
        ARGV, ["--run", RUN, *ARGV, "--rehearse", "--if-required"], ["--run", RUN, *ARGV]]
    assert said["rehearsal"]["verdict"] == "rehearsed"
    assert not [argv for argv in tail.calls if "decide" in argv], "the pass answered a gate"
    row = _note(envelope)
    assert row["status"] == "info" and f"crate sync twins --moves waits at {GATE}" in row["detail"]


def test_with_no_folder_mapped_nothing_is_dispatched_and_nothing_is_said(
    moves, machine, monkeypatch
):
    cfg, calls, _answers = moves
    monkeypatch.setattr(config, "load", lambda *args, **kwargs: cfg)
    _owned_whole(cfg, monkeypatch)
    envelope = exited(drive(["sync", "land", "--pairs"]))
    assert calls == [] and KEY not in _summary(envelope)


def test_with_no_move_owed_no_gate_waits_and_a_twin_left_is_a_warn_row(moves, monkeypatch):
    cfg, calls, answers = moves
    _owned_whole(cfg, monkeypatch)
    answers["first"] = _nothing()
    envelope = exited(drive(["sync", "land", "--pairs"]))
    assert _summary(envelope)[KEY]["state"] == "same" and _note(envelope)["status"] == "info"
    assert calls == [ARGV]
    answers["first"] = _nothing({"code": twins_cli.ABSENT, "message": "no folder 'Guest Inbox'"})
    envelope = exited(drive(["sync", "land", "--pairs"]))
    row = _note(envelope)
    assert row["status"] == "warn" and "moved no twin" in row["detail"]
    assert "no folder 'Guest Inbox'" in row["detail"]


def test_no_move_is_planned_while_an_owned_playlists_twin_waits_at_its_gate(moves, monkeypatch):
    """The two may make the same folders, so the second answered would be stale."""
    cfg, calls, answers = moves
    answers["owned"].twin = _twin_waiting()
    _owned_whole(cfg, monkeypatch)
    envelope = exited(drive(["sync", "land", "--pairs"]))
    (twin,) = [one for one in _summary(envelope)["owned_gates"] if one["verb"] == sync_owned_step.TWIN]
    said = _summary(envelope)[KEY]
    assert calls == [] and said["state"] == "held" and twin["run"] in said["message"]
    assert _note(envelope)["detail"] == said["message"] and _note(envelope)["status"] == "info"
    assert sync_night._move_words(SimpleNamespace(fields={"twin_moves_state": "held"})) == ""


def test_a_mapped_twin_the_landing_plans_is_read_as_twinned_through_the_pass(
    moves, machine, monkeypatch, tail
):
    cfg, _calls, _answers = moves
    fact = f"2026 / {WARMUP}; GUEST / Guest Inbox / {INSTRUMENTAL}"
    envelope = _landing_pass(cfg, monkeypatch, tail, machine[1], fact)
    (row,) = _summary(envelope)[sync_land.LANDING_KEY]
    assert row["playlist"] == "pl-z"


def test_a_mapped_twins_line_names_that_twin_and_no_name_holding_its_folder():
    homes = {"Guest Inbox": "GUEST"}
    line = "GUEST / Guest Inbox / Mix 1; 2026 / Mix 2"
    assert land_native.twin_planned(line, "Mix 1", homes)
    assert land_native.twin_planned(line, "Mix 2", homes)
    assert not land_native.twin_planned(line, "Guest Inbox / Mix 1", homes)
    assert not land_native.twin_planned(line, "Mix 3", homes)


def test_a_night_with_a_move_waiting_records_it_and_names_the_run_to_answer(plain, monkeypatch):
    waiting = {"state": "waiting", "run": RUN, "gate": GATE}
    _standing(monkeypatch, _ok({"checks": [], "summary": {"stopped_at": "sync", KEY: waiting}}, "no_op"))
    exited(drive(["sync", "night"]))
    record = _status()
    assert (record["twin_moves_state"], record["twin_moves_run"], record["twin_moves_gate"]) == (
        "waiting", RUN, GATE)
    assert f"wait to move at {GATE} under run {RUN}, nothing answered" in record["line"]
    assert RUN in record["next"]


def test_a_pass_at_its_landing_gate_plans_no_move(moves, machine, monkeypatch):
    cfg, calls, _answers = moves
    machine[1].landings["101"] = Landing(kind="lossless")
    _owned_whole(cfg, monkeypatch, landing=True)
    envelope = exited(drive(["sync", "land", "--pairs"]), ExitCode.PENDING_HUMAN)
    assert calls == [] and KEY not in _summary(envelope)


def test_the_nights_record_and_line_name_a_waiting_move_and_no_field_without_one():
    assert sync_night._move_fields({}) == {}
    fields = sync_night._move_fields({KEY: {"state": "waiting", "run": RUN, "gate": GATE}})
    assert fields == {
        "twin_moves_state": "waiting", "twin_moves_run": RUN, "twin_moves_gate": GATE}

    class Firing:
        def __init__(self, fields: dict[str, Any]) -> None:
            self.fields = fields

    assert sync_night._move_words(Firing({})) == ""
    said = sync_night._move_words(Firing(fields))
    assert RUN in said and GATE in said and "nothing answered" in said
    assert "not planned" in sync_night._move_words(Firing({"twin_moves_state": "not-planned"}))
    assert sync_night._move_words(Firing({"twin_moves_state": "same"})) == ""
