"""``crate sync land`` rehearses its own landing and stops at the gate with the verdict (U964).

The tail and the landing stand in through :class:`tests.test_sync_land.Tail`;
the rehearsal is asked for by forcing the native medium, since the stand in
library is on the bridge. The real rehearsal and gate are
:mod:`tests.test_intake_land_verdict`'s.
"""

# ruff: noqa: F811, the fixtures below are imported from the sync land suite by name
from __future__ import annotations

from typing import Any

import pytest

from cratekit.cli import sync_land
from cratekit.cli import tail as tail_chain
from cratekit.core.cause import refuse
from cratekit.core.exit_codes import ExitCode, Remedy
from tests._sync_builders import exited
from tests.cli_drive import drive
from tests.test_sync_land import (  # noqa: F401 - fixtures by name
    _check,
    _gate,
    _ok,
    _ready,
    _refused,
    _staged,
    _summary,
    machine,
    tail,
)

VERDICT = {
    "verdict": "equal", "rehearsal_run": "rehearsal-run", "rehearsal_digest": "d1",
    "plan_digest": "d1", "at": "2026-12-01T00:00:00+00:00", "lines": [], "fields": [],
}


@pytest.fixture
def native(monkeypatch):
    """The landing is rehearsed, as on a native intake tree."""
    monkeypatch.setattr(sync_land, "_unrehearsed", lambda _cfg, _folder: None)


class Landing:
    """The rehearsal and the landing, standing in, each recording its arguments."""

    def __init__(self) -> None:
        self.rehearsed: list[list[str]] = []
        self.landed: list[list[str]] = []
        self.rehearsal: tuple[int, dict[str, Any]] = _ok({"digest": "d1", "items": []})
        self.rehearsal[1]["run_id"] = "rehearsal-run"
        self.live = _refused(_gate("land-run", shown={"rehearsal_verdict": VERDICT}), "blocked")

    def __call__(self, argv: list[str]) -> tuple[int, dict[str, Any]]:
        if tail_chain.REHEARSE_FLAG in argv:
            self.rehearsed.append(list(argv))
            return self.rehearsal
        self.landed.append(list(argv))
        return self.live


@pytest.fixture
def landing(tail) -> Landing:
    stand_in = Landing()
    tail.landing = stand_in
    return stand_in


def _rehearsal_refused(reason: str, remedy: Remedy) -> tuple[int, dict[str, Any]]:
    return _refused(refuse(reason, f"the rehearsal refused: {reason}", remedy=remedy).cause)


def test_a_pass_rehearses_then_stops_at_the_gate_reading_the_verdict(
    machine, monkeypatch, native, landing
):
    _ready(machine, monkeypatch, "101")
    envelope = exited(drive(["sync", "land"]), ExitCode.PENDING_HUMAN)
    (landed,) = landing.landed
    # THE REHEARSAL IS THE LANDING'S OWN ARGUMENTS, run first.
    assert landing.rehearsed == [[*landed, "--rehearse", "--if-required"]]
    summary = _summary(envelope)
    assert summary["stopped_at"] == sync_land.LAND_GATE and summary["gate_run"] == "land-run"
    assert summary["rehearsal"] == {
        key: VERDICT[key] for key in ("verdict", "rehearsal_run", "rehearsal_digest", "plan_digest")
    }
    assert _check(envelope, sync_land.REHEARSE)["status"] == "ok"
    assert sync_land.STEPS.index(sync_land.REHEARSE) == sync_land.STEPS.index(sync_land.LAND) - 1


def test_a_failed_rehearsal_ends_the_pass_with_failed_and_opens_no_gate(
    machine, monkeypatch, native, landing
):
    _ready(machine, monkeypatch, "101")
    landing.rehearsal = _rehearsal_refused("snapshot-integrity-failed", Remedy.REPORT_DEFECT)
    envelope = exited(drive(["sync", "land"]), ExitCode.INTERNAL)
    assert envelope["cause"]["reason"] == "snapshot-integrity-failed"
    assert landing.landed == [], "a landing was planned over a failed rehearsal"
    summary = _summary(envelope)
    assert summary["stopped_at"] == sync_land.REHEARSE
    assert summary["rehearsal"]["verdict"] == "failed"
    assert summary["rehearsal"]["reason"] == "snapshot-integrity-failed"
    assert "the rehearsal refused" in summary["rehearsal"]["cause"]
    assert summary.get("gate_run") is None


def test_a_stale_rehearsal_plans_no_live_landing_and_reads_failed(
    machine, monkeypatch, native, landing
):
    _ready(machine, monkeypatch, "101")
    landing.rehearsal = _rehearsal_refused("decision-stale", Remedy.REPLAN_THEN_DECIDE)
    envelope = exited(drive(["sync", "land"]), ExitCode.PENDING_HUMAN)
    assert landing.landed == []
    assert _summary(envelope)["rehearsal"]["verdict"] == "failed"
    steps = envelope["pending_human_action"]["steps"]
    (rehearsed,) = landing.rehearsed
    assert any("then plan the landing: crate intake land" in step for step in steps), steps
    assert any("Analyze Tracks" in step for step in steps)
    assert str(rehearsed[2]) in " ".join(steps)


def test_a_rehearsal_needing_the_acknowledgment_stops_there(
    machine, monkeypatch, native, landing
):
    _ready(machine, monkeypatch, "101")
    landing.rehearsal = _refused(
        refuse(
            tail_chain.ACK_STOP, "no backup acknowledgment is recorded",
            remedy=Remedy.ACKNOWLEDGE_BACKUP,
        ).cause,
        "blocked",
    )
    envelope = exited(drive(["sync", "land"]), ExitCode.PENDING_HUMAN)
    assert envelope["pending_human_action"]["kind"] == "backup_ack"
    assert envelope["pending_human_action"]["verify_verb"] == sync_land.LAND_VERB
    assert landing.landed == []
    assert _summary(envelope).get("rehearsal") is None
    steps = envelope["pending_human_action"]["steps"]
    assert any(step.startswith("then rehearse the landing again") for step in steps), steps


def test_on_the_bridge_the_pass_lands_unrehearsed_and_says_why(machine, monkeypatch, landing):
    _ready(machine, monkeypatch, "101")
    landing.live = _refused(_gate("land-run"), "blocked")
    envelope = exited(drive(["sync", "land"]), ExitCode.PENDING_HUMAN)
    assert landing.rehearsed == [] and len(landing.landed) == 1
    check = _check(envelope, sync_land.REHEARSE)
    assert check["status"] == "info" and "xml bridge" in check["detail"]
    # The bridge's gate carries no verdict, so the summary says none itself.
    assert _summary(envelope)["rehearsal"] == {
        "verdict": "none", "rehearsal_run": None, "rehearsal_digest": None, "plan_digest": None,
    }


def test_an_adds_only_landing_skips_its_rehearsal_and_goes_to_the_gate(
    machine, monkeypatch, native, landing
):
    """The rule required no rehearsal, so the pass records skipped and lands (U1092)."""
    reason = "adds only, not rehearsed: 1 add(s), 0 change(s)"
    landing.rehearsal = _ok(
        {"digest": "d1", "items": [], "totals": {"rehearsal": {"verdict": "skipped", "reason": reason}}}
    )
    skipped = {**VERDICT, "verdict": "skipped", "rehearsal_run": None, "rehearsal_digest": None,
               "reason": reason}
    landing.live = _refused(_gate("land-run", shown={"rehearsal_verdict": skipped}), "blocked")
    _ready(machine, monkeypatch, "101")
    envelope = exited(drive(["sync", "land"]), ExitCode.PENDING_HUMAN)
    assert len(landing.rehearsed) == 1 and len(landing.landed) == 1
    summary = _summary(envelope)
    assert summary["stopped_at"] == sync_land.LAND_GATE
    assert summary["rehearsal"]["verdict"] == "skipped"
    assert summary["rehearsal"]["reason"] == reason
    check = _check(envelope, sync_land.REHEARSE)
    assert check["status"] == "info" and reason in check["detail"]


def test_the_pass_s_record_keeps_the_day_its_names_carry_beside_its_name(
    machine, monkeypatch, native, landing
):
    """U1146: the day the pass began, which its landing names by, beside ``land_name``."""
    from cratekit.intake import batch_name

    _ready(machine, monkeypatch, "101")
    envelope = exited(drive(["sync", "land"]), ExitCode.PENDING_HUMAN)
    summary = _summary(envelope)
    day = batch_name.pass_day(summary["land_name"])
    assert day is not None and summary["land_day"] == day.isoformat()
    (landed,) = landing.landed
    assert landed[landed.index("--pass") + 1] == summary["land_name"]
