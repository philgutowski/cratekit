"""R-2826: under a night pass the account mirror reaches its own ceiling.

``sync night`` holds a firing to the lower of what is left of ``[provider]
night_calls`` and one command's ceiling. The pass's own work keeps that cap,
but the mirror the pass plans last runs under its own ``[provider]
mirror_calls`` and what was left of the night as the firing began, so a whole
plan after a pass that spent most of one ceiling reaches its gate. A night line
with fewer calls left than the last whole plan spent plans nothing. Driven on
R-2813's stand, the night's line opened around ``sync land --pairs`` as ``sync
night`` opens it, the gate at its configured place so the pass reads the same
running total the gate counts. No account is reached.
"""

from __future__ import annotations

import pytest

from cratekit.cli import sync_mirror_stop, sync_owned_step
from cratekit.core import config, provider_gate
from tests._sync_builders import exited
from tests.cli_drive import drive
from tests.test_sync_land import _summary
from tests.test_sync_land import machine as machine  # noqa: PLC0414 - the fixture
from tests.test_sync_land import tail as tail  # noqa: PLC0414 - the fixture
from tests.test_sync_land_mirror import _note
from tests.test_sync_land_mirror_ceiling import PASS_SPENT, Account
from tests.test_sync_land_owned_gates import Stand, _owned_whole
from tests.test_sync_land_rotate import Rotation
from tests.test_sync_mark import fresh_cache as fresh_cache  # noqa: PLC0414 - autouse

#: A whole plan, inside the measured 677 to 805.
WHOLE_PLAN = 700
#: The night's label, a made up night.
NIGHT = "2026-12-19"
#: R-2828. What a night pass with little new spends before the mirror.
LITTLE = 50


def _stand(machine, monkeypatch, tail, tmp_path, **account) -> Account:
    """R-2813's stand, its gate moved to the configured place the pass reads."""
    cfg, _script = machine
    _owned_whole(cfg, monkeypatch)
    Stand(monkeypatch, tail)
    Rotation(monkeypatch, tail)
    stand = Account(tmp_path, monkeypatch, tail, **account)
    stand.gate = provider_gate.Gate(
        stand.gate.settings, clock=stand.gate._clock, sleep=stand.gate._sleep,
    )
    return stand


def _night_pass(stand: Account, night: int, *, hour: int = 1500, start: int = 0) -> tuple[dict, provider_gate.Night]:
    """One pass under a night line of ``night`` calls past ``start``, as ``sync night`` opens it."""
    stand.mirror_calls, stand.opened_at, stand.stopped = 0, None, None
    with provider_gate.command(), provider_gate.night(
        start, night, NIGHT, calls_per_hour=hour, settings=stand.gate.settings
    ) as held:
        envelope = exited(drive(["sync", "land", "--pairs"]))
    return envelope, held


def test_a_whole_plan_after_a_pass_that_spent_450_reaches_its_gate_under_a_night_with_room(
    machine, monkeypatch, tail, tmp_path
):
    """Room in the night's line AND its hour: an hour of 1500, as a raised
    ``night_calls_per_hour`` gives; at the shipped 1,000 see R-2828's tests below."""
    stand = _stand(machine, monkeypatch, tail, tmp_path, plan=WHOLE_PLAN)
    envelope, held = _night_pass(stand, 1200)
    # THE PASS'S OWN WORK KEEPS ITS ONE CEILING CAP.
    assert (held.budget, held.capped, held.remainder) == (500, True, 1200)
    assert stand.stopped is None, stand.stopped
    assert (stand.opened_at, stand.mirror_calls) == (0, WHOLE_PLAN)
    assert len(stand.transport.calls) == PASS_SPENT + WHOLE_PLAN
    said = _summary(envelope)[sync_owned_step.MIRROR_KEY]
    assert (said["state"], said["calls"]) == (sync_owned_step.WAITING, WHOLE_PLAN)
    assert "night_capped" not in said
    row = _note(envelope)
    assert row["status"] == "info"
    assert "1000 call(s), [provider] mirror_calls" in row["detail"]
    # The plan is the last whole one, kept for the next night's line.
    whole, why = sync_mirror_stop.read_whole()
    assert why is None and whole is not None and whole.calls == WHOLE_PLAN
    # NO NUMBER MOVED.
    provider = config.load().provider
    assert (provider.night_calls, provider.calls_per_command, provider.mirror_calls) == (1200, 500, 1000)


def test_the_nights_remainder_still_stops_the_mirror_as_a_warn_row(machine, monkeypatch, tail, tmp_path):
    stand = _stand(machine, monkeypatch, tail, tmp_path, plan=WHOLE_PLAN)
    envelope, _held = _night_pass(stand, 900)
    assert stand.stopped is not None and stand.stopped.cause.reason == provider_gate.NIGHT
    # COUNTED FROM THE FIRING'S START: never past what was left of the night.
    assert stand.mirror_calls == 900 - PASS_SPENT
    assert len(stand.transport.calls) == 900
    assert "what was left of the night's budget, [provider] night_calls, as it began" in (
        stand.stopped.cause.message)
    said = _summary(envelope)[sync_owned_step.MIRROR_KEY]
    assert (said["state"], said["reason"]) == (sync_owned_step.UNPLANNED, provider_gate.NIGHT)
    row = _note(envelope)
    assert row["status"] == "warn"
    assert "the night's budget stopped it, so the next pass plans it" in row["detail"]
    # A PLAN THE NIGHT STOPPED IS NO WHOLE PLAN.
    assert sync_mirror_stop.read_whole() == (None, None)


def test_the_hours_line_still_stops_the_mirror_under_a_night_naming_when_it_frees(
    machine, monkeypatch, tail, tmp_path
):
    stand = _stand(machine, monkeypatch, tail, tmp_path, plan=WHOLE_PLAN, reserve_share=0.0)
    envelope, _held = _night_pass(stand, 1200, hour=600)
    assert stand.stopped is not None and stand.stopped.cause.reason == provider_gate.BUDGET
    assert stand.mirror_calls == 600 - PASS_SPENT
    frees = stand.stopped.cause.detail["frees_at"]
    said = _summary(envelope)[sync_owned_step.MIRROR_KEY]
    assert (said["state"], said["reason"]) == (sync_owned_step.UNPLANNED, provider_gate.BUDGET)
    row = _note(envelope)
    assert row["status"] == "warn"
    assert "the hour's line stopped it" in row["detail"] and frees in row["detail"]


@pytest.mark.parametrize(("night", "planned"), [(1100, False), (1150, True)], ids=["short", "room"])
def test_a_night_line_too_small_for_the_last_whole_plan_spends_nothing_on_it(
    machine, monkeypatch, tail, tmp_path, night, planned
):
    sync_mirror_stop.record_whole(sync_mirror_stop.Whole(calls=WHOLE_PLAN, at="earlier"))
    stand = _stand(machine, monkeypatch, tail, tmp_path, plan=WHOLE_PLAN)
    envelope, _held = _night_pass(stand, night)
    said = _summary(envelope)[sync_owned_step.MIRROR_KEY]
    row = _note(envelope)
    if planned:
        # EXACTLY THE LAST PLAN'S CALLS LEFT is room.
        assert stand.mirror_calls == WHOLE_PLAN and said["state"] == sync_owned_step.WAITING
        return
    # NOTHING DISPATCHED, NOTHING SPENT on the mirror.
    assert stand.opened_at is None and stand.mirror_calls == 0
    assert len(stand.transport.calls) == PASS_SPENT
    assert said["calls"] == 0
    assert (said["state"], said["reason"]) == (sync_owned_step.UNPLANNED, sync_owned_step.MIRROR_NIGHT_SHORT)
    assert said["night_left"] == night - PASS_SPENT
    assert said["last_whole"] == {"calls": WHOLE_PLAN, "at": "earlier"}
    assert row["status"] == "warn"
    assert f"the night's line has {night - PASS_SPENT} call(s) left" in row["detail"]
    assert f"fewer than the {WHOLE_PLAN} its last whole plan spent at earlier" in row["detail"]
    assert "the next night firing with room plans it" in row["detail"]
    # The record stands for the next firing.
    assert sync_mirror_stop.read_whole()[0] == sync_mirror_stop.Whole(calls=WHOLE_PLAN, at="earlier")


def test_a_night_hour_of_600_still_spends_nothing_on_a_whole_plan(machine, monkeypatch, tail, tmp_path):
    """R-2826 round one, kept by R-2828: ``sync night`` lowers the hour to
    ``night_calls_per_hour``, and the mirror's ceiling is held to it. At an
    hour of 600, below the last whole plan, no firing can finish one, so a
    firing spends nothing on it. That a configured 600 reaches ``sync night``'s
    hour is ``tests/test_sync_night.py``'s."""
    sync_mirror_stop.record_whole(sync_mirror_stop.Whole(calls=WHOLE_PLAN, at="earlier"))
    stand = _stand(machine, monkeypatch, tail, tmp_path, plan=WHOLE_PLAN)
    provider = config.load().provider
    envelope, _held = _night_pass(stand, provider.night_calls, hour=600)
    assert stand.opened_at is None and stand.mirror_calls == 0
    assert len(stand.transport.calls) == PASS_SPENT
    said = _summary(envelope)[sync_owned_step.MIRROR_KEY]
    assert (said["state"], said["reason"], said["calls"]) == (
        sync_owned_step.UNPLANNED, sync_owned_step.MIRROR_NIGHT_SHORT, 0)
    assert (said["ceiling"], said["ceiling_held_to_hour"]) == (600, True)
    assert "night_left" not in said
    row = _note(envelope)
    assert row["status"] == "warn"
    assert "600 call(s), [provider] mirror_calls held to the hour's budget, fewer than the 700" in row["detail"]
    assert "no night firing can finish it; the attended pass or the menu bar app's Sync plans it" in (
        row["detail"])
    assert (
        "night_calls_per_hour, [provider] calls_per_hour and its own ceiling are all at least 700"
    ) in row["detail"]


def _shipped_night(stand: Account, *, left: int | None = None) -> tuple[dict, provider_gate.Night]:
    """One pass under the night's hour read off the configuration, as ``sync
    night`` opens it, with ``left`` of the night, its whole budget unless
    given (R-2828)."""
    provider = config.load().provider
    return _night_pass(stand, provider.night_calls if left is None else left, hour=provider.night_calls_per_hour)


def test_at_the_shipped_night_hour_a_whole_plan_after_a_pass_that_spent_little_reaches_its_gate(
    machine, monkeypatch, tail, tmp_path
):
    """R-2828: the night's hour is 1,000, so the mirror's ceiling held to it is
    no longer below a whole plan, and a firing plans one to its gate. The last
    whole plan is recorded, so the skip is asked and answers no."""
    sync_mirror_stop.record_whole(sync_mirror_stop.Whole(calls=WHOLE_PLAN, at="earlier"))
    stand = _stand(machine, monkeypatch, tail, tmp_path, plan=WHOLE_PLAN, spent=LITTLE)
    envelope, held = _shipped_night(stand)
    provider = config.load().provider
    assert provider.night_calls_per_hour == 1000
    # THE PASS'S OWN WORK KEEPS ITS ONE CEILING CAP.
    assert (held.budget, held.capped, held.remainder) == (500, True, 1200)
    assert stand.stopped is None, stand.stopped
    assert (stand.opened_at, stand.mirror_calls) == (0, WHOLE_PLAN)
    assert len(stand.transport.calls) == LITTLE + WHOLE_PLAN
    said = _summary(envelope)[sync_owned_step.MIRROR_KEY]
    assert (said["state"], said["calls"]) == (sync_owned_step.WAITING, WHOLE_PLAN)
    # Its own ceiling, no longer held below it by the night's hour.
    assert (said["ceiling"], said["ceiling_held_to_hour"]) == (1000, False)
    assert _note(envelope)["status"] == "info"
    # NO OTHER NUMBER MOVED.
    assert (
        provider.night_calls, provider.calls_per_command, provider.mirror_calls, provider.calls_per_hour
    ) == (1200, 500, 1000, 1500)


def test_at_the_shipped_night_hour_the_nights_remainder_still_stops_the_mirror_as_a_warn_row(
    machine, monkeypatch, tail, tmp_path
):
    """Before any whole plan is recorded, a firing with 700 of the night left
    plans it and the night's line stops it, counted from the firing's start."""
    stand = _stand(machine, monkeypatch, tail, tmp_path, plan=WHOLE_PLAN, spent=LITTLE)
    envelope, _held = _shipped_night(stand, left=700)
    assert stand.stopped is not None and stand.stopped.cause.reason == provider_gate.NIGHT
    assert stand.mirror_calls == 700 - LITTLE
    said = _summary(envelope)[sync_owned_step.MIRROR_KEY]
    assert (said["state"], said["reason"]) == (sync_owned_step.UNPLANNED, provider_gate.NIGHT)
    row = _note(envelope)
    assert row["status"] == "warn"
    assert "the night's budget stopped it, so the next pass plans it" in row["detail"]
    assert sync_mirror_stop.read_whole() == (None, None)


def test_at_the_shipped_night_hour_the_hours_line_still_stops_the_mirror_naming_when_it_frees(
    machine, monkeypatch, tail, tmp_path
):
    """A pass that spent 450 leaves 550 of the hour's 1,000: the hour stops a
    700 call plan, a warn row naming when the hour frees."""
    stand = _stand(machine, monkeypatch, tail, tmp_path, plan=WHOLE_PLAN)
    envelope, _held = _shipped_night(stand)
    assert stand.stopped is not None and stand.stopped.cause.reason == provider_gate.BUDGET
    assert stand.mirror_calls == 1000 - PASS_SPENT
    frees = stand.stopped.cause.detail["frees_at"]
    said = _summary(envelope)[sync_owned_step.MIRROR_KEY]
    assert (said["state"], said["reason"]) == (sync_owned_step.UNPLANNED, provider_gate.BUDGET)
    row = _note(envelope)
    assert row["status"] == "warn"
    assert "the hour's line stopped it" in row["detail"] and frees in row["detail"]


def test_at_the_nights_own_hour_a_plan_that_fits_is_planned(machine, monkeypatch, tail, tmp_path):
    sync_mirror_stop.record_whole(sync_mirror_stop.Whole(calls=600, at="earlier"))
    stand = _stand(machine, monkeypatch, tail, tmp_path, plan=100, reserve_share=0.0)
    envelope, _held = _night_pass(stand, 1200, hour=600)
    assert stand.mirror_calls == 100
    assert _summary(envelope)[sync_owned_step.MIRROR_KEY]["state"] == sync_owned_step.WAITING


def test_the_nights_line_is_read_off_the_gates_running_total_not_the_pass_alone(
    machine, monkeypatch, tail, tmp_path
):
    """Calls made since the firing began, by any process, are out of what it has
    left: 100 before the pass and its 450 leave 699 of 1249, one short. One
    command's ceiling is raised so the pass's own line holds both."""
    sync_mirror_stop.record_whole(sync_mirror_stop.Whole(calls=WHOLE_PLAN, at="earlier"))
    stand = _stand(machine, monkeypatch, tail, tmp_path, plan=WHOLE_PLAN, calls_per_command=1000)
    for _ in range(100):
        stand.send()
    envelope, _held = _night_pass(stand, 1249)
    said = _summary(envelope)[sync_owned_step.MIRROR_KEY]
    assert (said["reason"], said["night_left"]) == (sync_owned_step.MIRROR_NIGHT_SHORT, 699)
    assert stand.mirror_calls == 0


def test_outside_a_night_a_small_remainder_is_never_asked(machine, monkeypatch, tail, tmp_path):
    sync_mirror_stop.record_whole(sync_mirror_stop.Whole(calls=5000, at="earlier"))
    stand = _stand(machine, monkeypatch, tail, tmp_path, plan=WHOLE_PLAN)
    envelope = exited(drive(["sync", "land", "--pairs"]))
    assert stand.mirror_calls == WHOLE_PLAN
    assert _summary(envelope)[sync_owned_step.MIRROR_KEY]["state"] == sync_owned_step.WAITING
    # The attended pass's whole plan is the night's next measure.
    assert sync_mirror_stop.read_whole()[0].calls == WHOLE_PLAN


def test_a_whole_plan_or_a_gate_total_that_cannot_be_read_is_said_and_the_mirror_planned(
    machine, monkeypatch, tail, tmp_path
):
    sync_mirror_stop.whole_path().parent.mkdir(parents=True, exist_ok=True)
    sync_mirror_stop.whole_path().write_text("{not json", encoding="utf-8")
    # The hour wide enough for both passes.
    stand = _stand(machine, monkeypatch, tail, tmp_path, plan=WHOLE_PLAN, calls_per_hour=5000)
    envelope, _held = _night_pass(stand, 1200)
    assert stand.mirror_calls == WHOLE_PLAN
    row = _note(envelope)
    assert row["status"] == "warn"
    assert "its last whole plan could not be read, so it was planned: mirror_whole.json is not JSON" in (
        row["detail"])

    # Read, 650 left of 1100 would be short of 700; unread, it is planned, the
    # night's line still stopping it.
    sync_mirror_stop.record_whole(sync_mirror_stop.Whole(calls=WHOLE_PLAN, at="earlier"))
    monkeypatch.setattr(provider_gate, "read_spend", lambda path=None: None)
    envelope, _held = _night_pass(stand, 1100, hour=5000, start=PASS_SPENT + WHOLE_PLAN)
    assert stand.opened_at == 0 and stand.mirror_calls == 1100 - PASS_SPENT
    assert stand.stopped is not None and stand.stopped.cause.reason == provider_gate.NIGHT
    assert "the provider gate's running total could not be read" in _note(envelope)["detail"]


def test_a_plan_with_a_folder_refused_is_no_whole_plan(machine, monkeypatch, tail, tmp_path):
    _stand(machine, monkeypatch, tail, tmp_path, plan=WHOLE_PLAN)
    record = {"state": sync_owned_step.WAITING, "reason": None, "refused": [{"reason": "inbox-unread"}]}
    assert sync_owned_step._keep_stop(record, 1000, WHOLE_PLAN) == []
    assert sync_mirror_stop.read_whole() == (None, None)


def test_a_whole_plan_that_cannot_be_kept_is_said(machine, monkeypatch, tail, tmp_path):
    _stand(machine, monkeypatch, tail, tmp_path, plan=WHOLE_PLAN)
    monkeypatch.setattr(sync_mirror_stop, "record_whole", lambda whole: "mirror_whole.json could not be written")
    record = {"state": sync_owned_step.SAME, "reason": None}
    notes = sync_owned_step._keep_stop(record, 1000, WHOLE_PLAN)
    assert notes == [
        "its last whole plan was not kept, so a night line too small for it plans it: "
        "mirror_whole.json could not be written"
    ]


@pytest.mark.parametrize(
    "text", ['{"schema": 1, "calls": -1, "at": "x"}', '{"schema": 2, "calls": 1, "at": "x"}', "[]", "{}"],
    ids=["negative", "another-schema", "not-an-object", "empty"],
)
def test_a_whole_plan_record_this_build_cannot_read_is_named(tmp_path, text):
    target = tmp_path / "mirror_whole.json"
    target.write_text(text, encoding="utf-8")
    assert sync_mirror_stop.read_whole(target) == (None, "mirror_whole.json holds no plan this build reads")


def test_a_whole_plan_record_round_trips(tmp_path):
    target = tmp_path / "mirror_whole.json"
    assert sync_mirror_stop.read_whole(target) == (None, None)
    assert sync_mirror_stop.record_whole(sync_mirror_stop.Whole(calls=677, at="then"), target) is None
    assert sync_mirror_stop.read_whole(target) == (sync_mirror_stop.Whole(calls=677, at="then"), None)


def test_the_mirrors_settings_keep_their_values():
    provider = config.ProviderConfig()
    assert (provider.night_calls, provider.calls_per_command, provider.mirror_calls) == (1200, 500, 1000)
