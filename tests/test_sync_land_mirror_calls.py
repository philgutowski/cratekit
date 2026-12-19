"""R-2817: the account mirror a sync pass plans runs under ``[provider] mirror_calls``.

A whole mirror plan has cost about 677 to 805 calls, over one command's
default ceiling of 500, so the mirror's own ceiling is a key of its own,
1000 by default, held to the hour's budget. A plan its own ceiling stopped
is recorded, and the next pass at a ceiling no higher plans nothing. Driven
on R-2813's stand: a real provider gate on a fake clock, the pass spending
450 calls before the mirror, ``organize`` standing in by its answers. No
account is reached.
"""

from __future__ import annotations

import dataclasses
import json

from cratekit.cli import sync_mirror_stop, sync_owned_step
from cratekit.core import config, provider_gate
from tests._sync_builders import exited
from tests.cli_drive import drive
from tests.test_sync_land import _summary
from tests.test_sync_land import machine as machine  # noqa: PLC0414 - the fixture
from tests.test_sync_land import tail as tail  # noqa: PLC0414 - the fixture
from tests.test_sync_land_mirror import _note, _waiting
from tests.test_sync_land_mirror import _pass as _mirror_pass
from tests.test_sync_land_mirror_ceiling import PASS_SPENT, Account, _pass
from tests.test_sync_land_owned_gates import Stand, _owned_whole
from tests.test_sync_land_rotate import Rotation
from tests.test_sync_mark import fresh_cache as fresh_cache  # noqa: PLC0414 - autouse

#: A whole plan, inside the measured 677 to 805.
WHOLE_PLAN = 700
#: A plan past the mirror's own default ceiling.
TOO_BIG = 1040


def _again(stand: Account, plan: int, *argv: str) -> dict:
    """One more pass on the same stand, its mirror's counts started afresh."""
    stand.plan, stand.mirror_calls, stand.opened_at, stand.stopped = plan, 0, None, None
    return exited(drive([*argv, "sync", "land", "--pairs"]))


def test_a_whole_plan_after_a_pass_that_spent_450_reaches_its_gate_at_the_default(
    machine, monkeypatch, tail, tmp_path
):
    stand, envelope = _pass(machine, monkeypatch, tail, tmp_path, plan=WHOLE_PLAN)
    assert stand.stopped is None, stand.stopped
    assert (stand.opened_at, stand.mirror_calls) == (0, WHOLE_PLAN)
    assert len(stand.transport.calls) == PASS_SPENT + WHOLE_PLAN
    said = _summary(envelope)[sync_owned_step.MIRROR_KEY]
    assert said["state"] == sync_owned_step.WAITING
    assert (said["ceiling"], said["ceiling_raised"], said["ceiling_held_to_hour"]) == (1000, False, False)
    row = _note(envelope)
    assert row["status"] == "info"
    assert "1000 call(s), [provider] mirror_calls" in row["detail"]
    # ONE COMMAND'S CEILING KEEPS ITS VALUE.
    assert config.load().provider.calls_per_command == 500
    assert sync_mirror_stop.read() == (None, None)


def test_a_plan_its_ceiling_stopped_is_not_planned_again_at_that_ceiling_until_raised(
    machine, monkeypatch, tail, tmp_path
):
    stand, envelope = _pass(machine, monkeypatch, tail, tmp_path, plan=TOO_BIG, calls_per_hour=100_000)
    assert stand.stopped is not None and stand.stopped.cause.reason == provider_gate.CEILING
    stop, why = sync_mirror_stop.read()
    assert why is None and stop is not None
    assert (stop.ceiling, stop.calls) == (1000, 1000)
    assert "no pass plans it again until its ceiling is above this one: raise [provider] mirror_calls" in (
        _note(envelope)["detail"])

    # THE SAME CEILING: nothing is dispatched and nothing is spent on the mirror.
    sent = len(stand.transport.calls)
    envelope = _again(stand, TOO_BIG)
    assert stand.opened_at is None and stand.mirror_calls == 0
    assert len(stand.transport.calls) == sent + PASS_SPENT
    said = _summary(envelope)[sync_owned_step.MIRROR_KEY]
    assert (said["state"], said["reason"]) == (sync_owned_step.UNPLANNED, sync_owned_step.MIRROR_STOPPED)
    assert said["last_stop"] == {"ceiling": 1000, "calls": 1000, "at": stop.at}
    row = _note(envelope)
    assert row["status"] == "warn"
    assert "stopped at its own call ceiling of 1000 call(s) after 1000" in row["detail"]
    assert stop.at in row["detail"]
    assert "once its ceiling is above 1000: raise [provider] mirror_calls above 1000" in row["detail"]
    assert sync_mirror_stop.read()[0] == stop

    # A HIGHER CEILING plans it, and a plan that reaches its gate clears the stop.
    envelope = _again(stand, TOO_BIG, "--calls", "1200")
    assert stand.stopped is None and stand.mirror_calls == TOO_BIG
    said = _summary(envelope)[sync_owned_step.MIRROR_KEY]
    assert (said["state"], said["ceiling"], said["ceiling_raised"]) == (sync_owned_step.WAITING, 1200, True)
    assert said["ceiling_key"] is None
    assert sync_mirror_stop.read() == (None, None)


def test_a_lower_ceiling_than_the_stop_is_not_planned_and_a_stop_by_the_hour_keeps_it(
    machine, monkeypatch, tail, tmp_path
):
    cfg, _script = machine
    sync_mirror_stop.record(sync_mirror_stop.Stop(ceiling=1000, calls=1000, at="earlier"))
    stand, envelope = _pass(machine, monkeypatch, tail, tmp_path, plan=WHOLE_PLAN)
    assert stand.opened_at is None
    assert _summary(envelope)[sync_owned_step.MIRROR_KEY]["reason"] == sync_owned_step.MIRROR_STOPPED
    # A higher configured ceiling plans it; the hour's line stops it, which says
    # nothing of the ceiling, so the stop is kept as it was.
    raised = dataclasses.replace(cfg, provider=dataclasses.replace(cfg.provider, mirror_calls=1100))
    config.save(raised)
    config.reset_cache()
    stand.gate = provider_gate.Gate(
        dataclasses.replace(stand.gate.settings, calls_per_hour=1000, reserve_share=0.0),
        path=stand.gate.path, lock_path=stand.gate.lock_path,
        clock=stand.gate._clock, sleep=stand.gate._sleep,
    )
    envelope = _again(stand, WHOLE_PLAN)
    assert stand.stopped is not None and stand.stopped.cause.reason == provider_gate.BUDGET
    said = _summary(envelope)[sync_owned_step.MIRROR_KEY]
    assert (said["reason"], said["ceiling"]) == (provider_gate.BUDGET, 1100)
    assert sync_mirror_stop.read()[0] == sync_mirror_stop.Stop(ceiling=1000, calls=1000, at="earlier")


def test_a_stop_that_cannot_be_read_is_named_and_the_mirror_planned(machine, monkeypatch, tail, tmp_path):
    target = sync_mirror_stop.path()
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("not json")
    stand, envelope = _pass(machine, monkeypatch, tail, tmp_path, plan=WHOLE_PLAN)
    assert stand.mirror_calls == WHOLE_PLAN
    said = _summary(envelope)[sync_owned_step.MIRROR_KEY]
    assert said["state"] == sync_owned_step.WAITING
    row = _note(envelope)
    # ABSENCE IS NOT READ AS ABSENCE: a warn row names it.
    assert row["status"] == "warn"
    assert "its last stop could not be read, so it was planned: mirror_stop.json is not JSON" in row["detail"]
    # The plan reached its gate, so what could not be read is cleared.
    assert not target.exists()


def test_the_mirrors_ceiling_is_held_to_the_hours_budget_and_named_so(machine, monkeypatch, tail, tmp_path):
    cfg, _script = machine
    held = dataclasses.replace(cfg, provider=dataclasses.replace(cfg.provider, calls_per_hour=900))
    config.save(held)
    config.reset_cache()
    _owned_whole(held, monkeypatch)
    Stand(monkeypatch, tail)
    Rotation(monkeypatch, tail)
    stand = Account(tmp_path, monkeypatch, tail, plan=300, calls_per_hour=900)
    envelope = exited(drive(["sync", "land", "--pairs"]))
    assert stand.stopped is None, stand.stopped
    said = _summary(envelope)[sync_owned_step.MIRROR_KEY]
    assert (said["ceiling"], said["ceiling_held_to_hour"]) == (900, True)
    assert "900 call(s), [provider] mirror_calls held to the hour's budget" in _note(envelope)["detail"]


def test_the_stop_record_reads_only_what_this_build_wrote(tmp_path):
    target = tmp_path / "mirror_stop.json"
    assert sync_mirror_stop.read(target) == (None, None)
    assert sync_mirror_stop.record(sync_mirror_stop.Stop(1000, 990, "t"), target) is None
    assert sync_mirror_stop.read(target) == (sync_mirror_stop.Stop(1000, 990, "t"), None)
    for bad in ({"schema": 2, "ceiling": 1, "calls": 1, "at": "t"}, {"schema": 1, "ceiling": True, "calls": 1, "at": "t"},
                {"schema": 1, "ceiling": 1, "calls": -1, "at": "t"}, {"schema": 1, "ceiling": 1, "calls": 1}, [1]):
        target.write_text(json.dumps(bad))
        assert sync_mirror_stop.read(target) == (None, "mirror_stop.json holds no stop this build reads")
    assert sync_mirror_stop.clear(target) is None and not target.exists()
    assert sync_mirror_stop.clear(target) is None
    stop = sync_mirror_stop.Stop(1000, 1000, "t")
    assert stop.blocks(1000) and stop.blocks(800) and not stop.blocks(1001)


def test_a_raised_calls_per_command_still_holds_the_mirror_and_names_that_key(
    machine, monkeypatch, tail, tmp_path
):
    """Review round one: a machine that raised one command's ceiling past the
    mirror's own keeps it for the mirror, as before R-2817."""
    cfg, _script = machine
    raised = dataclasses.replace(
        cfg, provider=dataclasses.replace(cfg.provider, calls_per_command=1500, calls_per_hour=4500))
    config.save(raised)
    config.reset_cache()
    _owned_whole(raised, monkeypatch)
    Stand(monkeypatch, tail)
    Rotation(monkeypatch, tail)
    stand = Account(tmp_path, monkeypatch, tail, plan=TOO_BIG, calls_per_hour=4500)
    envelope = exited(drive(["sync", "land", "--pairs"]))
    assert stand.stopped is None, stand.stopped
    assert stand.mirror_calls == TOO_BIG
    said = _summary(envelope)[sync_owned_step.MIRROR_KEY]
    assert (said["state"], said["ceiling"], said["ceiling_key"]) == (
        sync_owned_step.WAITING, 1500, "[provider] calls_per_command")
    assert "1500 call(s), [provider] calls_per_command" in _note(envelope)["detail"]
    assert sync_mirror_stop.read() == (None, None)


def test_a_gate_with_a_folder_its_ceiling_refused_is_recorded_as_stopped(machine, monkeypatch, tail):
    """A plan that waits with a folder its own ceiling refused did not finish."""
    _stand, envelope = _mirror_pass(machine, monkeypatch, tail, first=_waiting(refused=provider_gate.CEILING))
    said = _summary(envelope)[sync_owned_step.MIRROR_KEY]
    assert said["state"] == sync_owned_step.WAITING
    stop, why = sync_mirror_stop.read()
    assert why is None and stop is not None and stop.ceiling == 1000


def test_a_stop_under_a_raised_calls_per_command_names_the_ceiling_to_pass(
    machine, monkeypatch, tail, tmp_path
):
    """Review round two: stopped at 1500 under calls_per_command, a mirror_calls
    raised only to 1200 still holds it back, and the row says to pass 1500."""
    cfg, _script = machine

    def configure(**provider) -> None:
        current = config.load()
        config.save(dataclasses.replace(current, provider=dataclasses.replace(current.provider, **provider)))
        config.reset_cache()

    configure(calls_per_command=1500, calls_per_hour=100_000)
    _owned_whole(config.load(), monkeypatch)
    Stand(monkeypatch, tail)
    Rotation(monkeypatch, tail)
    stand = Account(tmp_path, monkeypatch, tail, plan=1600, calls_per_hour=100_000)
    exited(drive(["sync", "land", "--pairs"]))
    assert stand.stopped is not None and stand.mirror_calls == 1500
    assert sync_mirror_stop.read()[0].ceiling == 1500

    configure(mirror_calls=1200)
    envelope = _again(stand, 1600)
    assert stand.opened_at is None
    said = _summary(envelope)[sync_owned_step.MIRROR_KEY]
    assert (said["reason"], said["ceiling"]) == (sync_owned_step.MIRROR_STOPPED, 1500)
    assert "raise [provider] mirror_calls above 1500" in _note(envelope)["detail"]

    configure(mirror_calls=1700)
    envelope = _again(stand, 1600)
    said = _summary(envelope)[sync_owned_step.MIRROR_KEY]
    assert (said["state"], said["ceiling"], said["ceiling_key"]) == (
        sync_owned_step.WAITING, 1700, "[provider] mirror_calls")
    assert sync_mirror_stop.read() == (None, None)
