"""R-2813: a sync pass plans the account mirror under a call ceiling of its own.

``organize --only mirror --if-writes`` used to run inside the pass's command
scope, so its plan had only what the pass's download and steps left of one
command's ceiling. Here a real provider gate on a fake clock counts every call:
the pass spends most of its ceiling before the mirror, and ``organize`` stands
in by its answers, opening the nested command scope the dispatcher opens and
calling through the gate as its plan would. No account is reached.
"""

from __future__ import annotations

import dataclasses
from typing import Any

import pytest

from cratekit.cli import sync_owned_step
from cratekit.core import config, jobs, provider_gate
from cratekit.core.provider_gate import Gate, GateSettings
from tests._sync_builders import exited
from tests.cli_drive import drive
from tests.test_provider_gate import Clock, Transport
from tests.test_sync_land import _summary
from tests.test_sync_land import machine as machine  # noqa: PLC0414 - the fixture
from tests.test_sync_land import tail as tail  # noqa: PLC0414 - the fixture
from tests.test_sync_land_mirror import _note, _nothing, _waiting
from tests.test_sync_land_owned_gates import Stand, _owned_whole
from tests.test_sync_land_rotate import Rotation
from tests.test_sync_mark import fresh_cache as fresh_cache  # noqa: PLC0414 - autouse

#: What the pass's download and steps spend before the mirror, most of the default ceiling.
PASS_SPENT = 450
#: What the mirror's plan spends, more than the pass leaves of its ceiling.
MIRROR_PLAN = 300


class Account:
    """A real provider gate on a fake clock, and the pass's and the mirror's calls through it."""

    def __init__(
        self, tmp_path, monkeypatch, tail, *, plan: int = MIRROR_PLAN, spent: int = PASS_SPENT, **settings
    ) -> None:
        clock = Clock()
        self.gate = Gate(
            GateSettings(min_interval_s=1.0, **settings),
            path=tmp_path / "gate" / "provider_gate.json",
            lock_path=tmp_path / "gate" / "provider_gate.lock",
            clock=clock, sleep=clock.sleep,
        )
        self.transport = Transport()
        self.plan = plan
        #: What the mirror's command found spent of its scope as it opened, and what it spent.
        self.opened_at: int | None = None
        self.mirror_calls = 0
        self.stopped: jobs.Parked | None = None
        rotate = sync_owned_step.plan_rotate

        def spent_then_rotate(chain) -> Any:
            # THE PASS'S OWN SPEND, in the pass's own scope, before the mirror.
            for _ in range(spent):
                self.send()
            return rotate(chain)

        monkeypatch.setattr(sync_owned_step, "plan_rotate", spent_then_rotate)
        inner = tail.__call__

        def routed(argv: list[str]) -> tuple[int, dict[str, Any]]:
            words = list(argv[2:] if argv[:1] == ["--run"] else argv)
            # THE SET ARCHIVE IS THE SAME VERB (U1202), and is not what is counted here.
            if words[:1] != ["organize"] or "mirror" not in words:
                return inner(argv)
            # The dispatcher opens a command scope around every verb it runs;
            # organize declares a write to the account, so it may spend the
            # hour's whole budget (``cli.spends_reserve``), as R-2817 measures.
            with provider_gate.command(reserve=True):
                self.opened_at = provider_gate.command_spent()
                try:
                    for _ in range(self.plan):
                        self.send()
                        self.mirror_calls += 1
                except jobs.Parked as parked:
                    self.stopped = parked
                    # As organize says a stop inside its plan: a refused step, nothing to write.
                    return _nothing(refused=(parked.cause.reason, parked.cause.message))
            return _waiting()

        monkeypatch.setattr(type(tail), "__call__", lambda _self, argv: routed(argv))

    def send(self) -> None:
        self.gate.call(lambda: self.transport.request("GET", "https://api.invalid/x"))


def _pass(machine, monkeypatch, tail, tmp_path, **account) -> tuple[Account, dict]:
    cfg, _script = machine
    _owned_whole(cfg, monkeypatch)
    Stand(monkeypatch, tail)
    Rotation(monkeypatch, tail)
    stand = Account(tmp_path, monkeypatch, tail, **account)
    return stand, exited(drive(["sync", "land", "--pairs"]))


def test_a_pass_whose_download_spent_most_of_the_ceiling_still_plans_the_mirror_to_its_gate(
    machine, monkeypatch, tail, tmp_path
):
    stand, envelope = _pass(machine, monkeypatch, tail, tmp_path)
    assert stand.stopped is None, stand.stopped
    # A SCOPE OF ITS OWN: the mirror's command opened with nothing of it spent.
    assert stand.opened_at == 0
    assert stand.mirror_calls == MIRROR_PLAN
    assert len(stand.transport.calls) == PASS_SPENT + MIRROR_PLAN
    said = _summary(envelope)[sync_owned_step.MIRROR_KEY]
    assert said["state"] == sync_owned_step.WAITING
    assert said["calls"] == MIRROR_PLAN
    assert (said["ceiling"], said["ceiling_raised"]) == (1000, False)
    row = _note(envelope)
    assert row["status"] == "info"
    assert (
        f"{MIRROR_PLAN} call(s) to the streaming provider, under a call ceiling of its own "
        "beside the pass's, 1000 call(s), [provider] mirror_calls"
    ) in row["detail"]
    # THE MIRROR'S STOP IS NEVER THE PASS'S: no ceiling line rides on the pass.
    assert not [one for one in envelope["warnings"] if one["code"] == provider_gate.CEILING]


def test_a_plan_past_its_own_ceiling_is_a_warn_row_naming_that_ceiling(
    machine, monkeypatch, tail, tmp_path
):
    # R-2817: past the mirror's own 1000, still inside the hour's whole budget.
    stand, envelope = _pass(machine, monkeypatch, tail, tmp_path, plan=1040)
    assert stand.stopped is not None and stand.stopped.cause.reason == provider_gate.CEILING
    assert stand.mirror_calls == 1000
    said = _summary(envelope)[sync_owned_step.MIRROR_KEY]
    assert (said["state"], said["reason"]) == (sync_owned_step.UNPLANNED, provider_gate.CEILING)
    row = _note(envelope)
    assert row["status"] == "warn"
    assert "the mirror's own call ceiling stopped it" in row["detail"]
    assert "1000 call(s), [provider] mirror_calls" in row["detail"]


def test_the_hours_line_still_stops_the_mirror_as_a_warn_row_naming_when(
    machine, monkeypatch, tail, tmp_path
):
    stand, envelope = _pass(
        machine, monkeypatch, tail, tmp_path, calls_per_hour=600, reserve_share=0.0)
    assert stand.stopped is not None and stand.stopped.cause.reason == provider_gate.BUDGET
    assert stand.mirror_calls == 600 - PASS_SPENT
    frees = stand.stopped.cause.detail["frees_at"]
    said = _summary(envelope)[sync_owned_step.MIRROR_KEY]
    assert (said["state"], said["reason"]) == (sync_owned_step.UNPLANNED, provider_gate.BUDGET)
    row = _note(envelope)
    assert row["status"] == "warn"
    assert "the hour's line stopped it" in row["detail"] and frees in row["detail"]
    # NEVER THE PASS'S FAILURE.
    assert envelope["outcome"] in ("ok", "no_op")


@pytest.mark.parametrize("night", [600, 480], ids=["held-to-the-ceiling", "the-nights-own-line"])
def test_the_nights_budget_still_bounds_the_mirror(machine, monkeypatch, tail, tmp_path, night):
    """As ``sync night`` opens it around the pass: the pass's own work under the lower of
    the night's and one ceiling, the mirror under what was left of the night (R-2826)."""
    cfg, _script = machine
    _owned_whole(cfg, monkeypatch)
    Stand(monkeypatch, tail)
    Rotation(monkeypatch, tail)
    stand = Account(tmp_path, monkeypatch, tail)
    with provider_gate.command(), provider_gate.night(
        0, night, "2026-12-19", calls_per_hour=1500, settings=stand.gate.settings
    ) as held:
        envelope = exited(drive(["sync", "land", "--pairs"]))
    assert stand.stopped is not None and stand.stopped.cause.reason == provider_gate.NIGHT
    assert stand.mirror_calls == night - PASS_SPENT
    said = _summary(envelope)[sync_owned_step.MIRROR_KEY]
    assert (said["state"], said["reason"]) == (sync_owned_step.UNPLANNED, provider_gate.NIGHT)
    row = _note(envelope)
    assert row["status"] == "warn"
    assert "the night's budget stopped it, so the next pass plans it" in row["detail"]
    # R-2826: THE ONE CEILING CAP NEVER REACHES THE MIRROR, so no row names it.
    assert held.capped is (night == 600)
    assert "one command's ceiling" not in row["detail"] and "night_capped" not in said


def test_a_pass_run_with_a_raised_ceiling_gives_its_mirror_that_ceiling_named_as_raised(
    machine, monkeypatch, tail, tmp_path
):
    cfg, _script = machine
    _owned_whole(cfg, monkeypatch)
    Stand(monkeypatch, tail)
    Rotation(monkeypatch, tail)
    stand = Account(tmp_path, monkeypatch, tail, plan=600)
    envelope = exited(drive(["--calls", "900", "sync", "land", "--pairs"]))
    assert stand.stopped is None, stand.stopped
    assert stand.opened_at == 0 and stand.mirror_calls == 600
    said = _summary(envelope)[sync_owned_step.MIRROR_KEY]
    assert said["state"] == sync_owned_step.WAITING
    assert (said["ceiling"], said["ceiling_raised"]) == (900, True)
    assert "900 call(s), raised with --calls" in _note(envelope)["detail"]


def test_a_configured_ceiling_is_the_mirrors_own_and_named_off_the_configuration(
    machine, monkeypatch, tail, tmp_path
):
    cfg, _script = machine
    configured = dataclasses.replace(cfg, provider=dataclasses.replace(cfg.provider, mirror_calls=800))
    config.save(configured)
    config.reset_cache()
    _owned_whole(configured, monkeypatch)
    Stand(monkeypatch, tail)
    Rotation(monkeypatch, tail)
    stand = Account(tmp_path, monkeypatch, tail, plan=650)
    envelope = exited(drive(["sync", "land", "--pairs"]))
    assert stand.stopped is None, stand.stopped
    assert stand.mirror_calls == 650
    said = _summary(envelope)[sync_owned_step.MIRROR_KEY]
    assert (said["state"], said["ceiling"], said["ceiling_raised"]) == (
        sync_owned_step.WAITING, 800, False)
    assert "800 call(s), [provider] mirror_calls" in _note(envelope)["detail"]
