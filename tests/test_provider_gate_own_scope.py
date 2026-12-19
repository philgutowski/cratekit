"""R-2813: a ceiling scope of its own inside an open command, for a step the command plans last.

The account mirror a sync pass plans after its own work is dispatched under
:func:`cratekit.core.provider_gate.own_scope`, so its plan has a whole
command's ceiling, never what the pass left. Driven on a fake clock and a
recording transport, as the gate's own tests are.
"""

from __future__ import annotations

import pytest

from cratekit.core import config, jobs, provider_gate
from cratekit.core.provider_gate import BUDGET, CEILING, NIGHT, Night
from tests.test_config import valid_data
from tests.test_provider_gate import Clock, Transport
from tests.test_provider_gate_night import _gate, _send


@pytest.fixture
def clock() -> Clock:
    return Clock()


def _stop(gate, transport) -> jobs.Parked:
    with pytest.raises(jobs.Parked) as caught:
        _send(gate, transport)
    return caught.value


def test_a_step_under_its_own_scope_has_a_whole_ceiling_after_the_outer_spent_most(tmp_path, clock):
    gate = _gate(tmp_path, clock, calls_per_command=5)
    transport = Transport()
    with provider_gate.command() as outer:
        for _ in range(4):
            _send(gate, transport)
        with provider_gate.own_scope() as own:
            assert own is not outer
            for _ in range(5):
                _send(gate, transport)
            stopped = _stop(gate, transport)
        # THE OUTER IS PUT BACK, its count holding every call the step made.
        assert provider_gate.command_spent() == 9
        assert outer.spent() == 9
    assert len(transport.calls) == 9
    assert stopped.cause.reason == CEILING
    assert (stopped.cause.detail["calls"], stopped.cause.detail["ceiling"]) == (5, 5)
    # THE STOP IS THE STEP'S: the outer command never reads it as its own.
    assert own.stopped is stopped.cause
    assert outer.stopped is None


def test_a_command_dispatched_inside_the_scope_spends_it_never_the_outer(tmp_path, clock):
    gate = _gate(tmp_path, clock, calls_per_command=3)
    transport = Transport()
    with provider_gate.command() as outer:
        for _ in range(3):
            _send(gate, transport)
        with provider_gate.own_scope() as own, provider_gate.command(calls=50) as nested:
            assert nested is own
            for _ in range(3):
                _send(gate, transport)
            assert _stop(gate, transport).cause.reason == CEILING
    assert outer.stopped is None
    assert len(transport.calls) == 6


def test_the_outers_raised_ceiling_is_carried_and_never_widened(tmp_path, clock, monkeypatch):
    monkeypatch.delenv(provider_gate.CALLS_ENV, raising=False)
    gate = _gate(tmp_path, clock, calls_per_command=2)
    transport = Transport()
    with provider_gate.command(calls=4):
        _send(gate, transport)
        with provider_gate.own_scope() as own:
            assert own.raised == 4
            assert provider_gate.ceiling(gate.settings) == 4
            for _ in range(4):
                _send(gate, transport)
            stopped = _stop(gate, transport)
    assert stopped.cause.detail["raised"] is True
    assert len(transport.calls) == 5


def test_the_hours_line_still_stops_a_step_under_its_own_scope(tmp_path, clock):
    gate = _gate(tmp_path, clock, calls_per_command=50, calls_per_hour=10, reserve_share=0.0)
    transport = Transport()
    with provider_gate.command():
        for _ in range(8):
            _send(gate, transport)
        with provider_gate.own_scope():
            _send(gate, transport)
            _send(gate, transport)
            stopped = _stop(gate, transport)
    assert stopped.cause.reason == BUDGET
    assert stopped.cause.detail["frees_at"]
    assert len(transport.calls) == 10


def test_the_outers_class_and_raised_hour_are_carried_and_the_outer_put_back(tmp_path, clock):
    gate = _gate(tmp_path, clock, calls_per_command=50)
    transport = Transport()
    with provider_gate.command(calls_per_hour=40, reserve=True) as outer:
        with provider_gate.own_scope() as own:
            assert (own.hourly, own.reserve, own.declared) == (40, True, True)
            assert provider_gate.hourly() == 40
            _send(gate, transport)
            assert provider_gate.command_spent() == 1
        _send(gate, transport)
        # THE OUTER IS PUT BACK, counting both calls.
        assert provider_gate.command_spent() == 2
        assert outer.spent() == 2


def test_the_nights_line_still_bounds_a_step_under_its_own_scope(tmp_path, clock):
    gate = _gate(tmp_path, clock, calls_per_command=50)
    transport = Transport()
    with provider_gate.command():
        with provider_gate.night(0, 6, "n", calls_per_hour=600, settings=gate.settings):
            for _ in range(4):
                _send(gate, transport)
            with provider_gate.own_scope() as own:
                assert own.night is not None and own.night.budget == 6
                _send(gate, transport)
                _send(gate, transport)
                stopped = _stop(gate, transport)
    assert stopped.cause.reason == NIGHT
    assert len(transport.calls) == 6


def test_outside_a_command_it_is_a_commands_own_scope(tmp_path, clock):
    gate = _gate(tmp_path, clock, calls_per_command=2)
    transport = Transport()
    with provider_gate.own_scope() as own:
        _send(gate, transport)
        _send(gate, transport)
        assert _stop(gate, transport).cause.reason == CEILING
    assert own.stopped is not None
    assert provider_gate.command_spent() == 0


# R-2817: a ceiling of its own, named by its configuration key.

MIRROR_KEY = "[provider] mirror_calls"


def test_a_ceiling_of_its_own_holds_the_step_past_one_commands_ceiling(tmp_path, clock):
    gate = _gate(tmp_path, clock, calls_per_command=3)
    transport = Transport()
    with provider_gate.command() as outer:
        for _ in range(2):
            _send(gate, transport)
        with provider_gate.own_scope(5, key=MIRROR_KEY) as own:
            assert provider_gate.ceiling(gate.settings) == 5
            for _ in range(5):
                _send(gate, transport)
            stopped = _stop(gate, transport)
        # THE OUTER KEEPS ITS OWN CEILING once the step is done.
        assert provider_gate.ceiling(gate.settings) == 3
    assert len(transport.calls) == 7
    cause = stopped.cause
    assert (cause.reason, cause.detail["ceiling"], cause.detail["own"]) == (CEILING, 5, True)
    assert f"the ceiling of its own, {MIRROR_KEY}" in cause.message
    # The gate cannot tell whether the hour held it, so it never says so.
    assert "held to the hour" not in cause.message
    assert f"or raise {MIRROR_KEY} in the configuration for every run" in cause.remediation.steps
    assert own.stopped is cause and outer.stopped is None


def test_a_raised_ceiling_wins_over_a_ceiling_of_its_own(tmp_path, clock, monkeypatch):
    monkeypatch.delenv(provider_gate.CALLS_ENV, raising=False)
    gate = _gate(tmp_path, clock, calls_per_command=3)
    transport = Transport()
    with provider_gate.command(calls=2), provider_gate.own_scope(9, key=MIRROR_KEY):
        assert provider_gate.ceiling(gate.settings) == 2
        _send(gate, transport)
        _send(gate, transport)
        stopped = _stop(gate, transport)
    assert stopped.cause.detail["own"] is False
    assert "raised for this run with --calls" in stopped.cause.message
    assert "or raise [provider] calls_per_command in the configuration for every run" in (
        stopped.cause.remediation.steps)


def test_the_hours_line_stops_a_ceiling_of_its_own_before_it_is_reached(tmp_path, clock):
    gate = _gate(tmp_path, clock, calls_per_command=3, calls_per_hour=6, reserve_share=0.0)
    transport = Transport()
    with provider_gate.command():
        _send(gate, transport)
        with provider_gate.own_scope(50, key=MIRROR_KEY):
            for _ in range(5):
                _send(gate, transport)
            stopped = _stop(gate, transport)
    assert stopped.cause.reason == BUDGET
    assert len(transport.calls) == 6


def test_a_ceiling_of_its_own_reaches_past_the_nights_one_ceiling_cap_to_its_own(tmp_path, clock):
    """R-2826: the night's line holds the outer's own work to one ceiling; a step
    under a ceiling of its own reaches that ceiling, the night's remainder above it."""
    gate = _gate(tmp_path, clock, calls_per_command=3)
    transport = Transport()
    with provider_gate.command() as outer:
        with provider_gate.night(0, 1200, "n", calls_per_hour=600, settings=gate.settings) as held:
            assert (held.budget, held.capped) == (3, True)
            _send(gate, transport)
            with provider_gate.own_scope(5, key=MIRROR_KEY) as own:
                assert own.night == Night(0, 1200, "n")
                for _ in range(5):
                    _send(gate, transport)
                stopped = _stop(gate, transport)
            # THE OUTER KEEPS ITS CAP once the step is done.
            assert outer.night is held
            assert _stop(gate, transport).cause.reason == NIGHT
    assert stopped.cause.reason == CEILING and stopped.cause.detail["own"] is True
    assert len(transport.calls) == 6


def test_the_nights_remainder_stops_a_ceiling_of_its_own_before_it_is_reached(tmp_path, clock):
    gate = _gate(tmp_path, clock, calls_per_command=3)
    transport = Transport()
    with provider_gate.command():
        with provider_gate.night(0, 6, "n", calls_per_hour=600, settings=gate.settings) as held:
            assert (held.budget, held.capped, held.remainder) == (3, True, 6)
            _send(gate, transport)
            _send(gate, transport)
            with provider_gate.own_scope(50, key=MIRROR_KEY):
                for _ in range(4):
                    _send(gate, transport)
                stopped = _stop(gate, transport)
    # COUNTED FROM THE FIRING'S START, the outer's calls included.
    assert len(transport.calls) == 6
    cause = stopped.cause
    assert (cause.reason, cause.detail["capped"], cause.detail["budget"]) == (NIGHT, False, 6)
    assert "its line was 6, what was left of the night's budget, [provider] night_calls, as it began" in (
        cause.message)
    assert "calls_per_command, so it" not in cause.message


def test_the_hours_line_stops_a_ceiling_of_its_own_under_a_night_first(tmp_path, clock):
    gate = _gate(tmp_path, clock, calls_per_command=3, reserve_share=0.0)
    transport = Transport()
    with provider_gate.command():
        with provider_gate.night(0, 1200, "n", calls_per_hour=5, settings=gate.settings):
            _send(gate, transport)
            with provider_gate.own_scope(50, key=MIRROR_KEY):
                for _ in range(4):
                    _send(gate, transport)
                stopped = _stop(gate, transport)
    assert stopped.cause.reason == BUDGET
    assert len(transport.calls) == 5


def test_a_scope_with_no_ceiling_of_its_own_keeps_the_nights_one_ceiling_cap(tmp_path, clock):
    gate = _gate(tmp_path, clock, calls_per_command=3)
    transport = Transport()
    with provider_gate.command():
        with provider_gate.night(0, 1200, "n", calls_per_hour=600, settings=gate.settings) as held:
            _send(gate, transport)
            with provider_gate.own_scope() as own:
                assert own.night is held
                _send(gate, transport)
                _send(gate, transport)
                stopped = _stop(gate, transport)
    assert (stopped.cause.reason, stopped.cause.detail["capped"]) == (NIGHT, True)
    assert "and of one command's ceiling, [provider] calls_per_command, so it" in stopped.cause.message
    assert len(transport.calls) == 3


def test_a_night_read_off_the_environment_is_never_widened(tmp_path, clock, monkeypatch):
    monkeypatch.setenv(provider_gate.NIGHT_ENV, "0:2:1:n")
    gate = _gate(tmp_path, clock, calls_per_command=50)
    transport = Transport()
    with provider_gate.command(), provider_gate.own_scope(50, key=MIRROR_KEY) as own:
        assert own.night == Night(0, 2, "n", capped=True).uncapped()
        _send(gate, transport)
        _send(gate, transport)
        assert _stop(gate, transport).cause.reason == NIGHT
    assert len(transport.calls) == 2


def test_a_ceiling_of_its_own_outside_a_command_is_that_commands(tmp_path, clock):
    gate = _gate(tmp_path, clock, calls_per_command=1)
    transport = Transport()
    with provider_gate.own_scope(2, key=MIRROR_KEY) as own:
        _send(gate, transport)
        _send(gate, transport)
        assert _stop(gate, transport).cause.detail["own"] is True
    assert own.own == 2


def test_the_mirrors_default_holds_a_whole_plan_under_the_hours_budget():
    """R-2817: whole plans measured 677 to 805 calls; the default holds them and
    sits under the hour's budget, and one command's ceiling keeps its value."""
    provider = config.ProviderConfig()
    assert 805 < provider.mirror_calls < provider.calls_per_hour
    assert provider.calls_per_command == 500
    assert provider_gate.GateSettings().mirror_calls == provider.mirror_calls


@pytest.mark.parametrize("value", [0, -1, True, 1.5, "10"])
def test_a_mirror_ceiling_that_is_not_a_positive_whole_number_refuses_at_load(tmp_path, value):
    data = valid_data(tmp_path / "library")
    data["provider"] = {"mirror_calls": value}
    with pytest.raises(config.ConfigError) as caught:
        config.from_dict(data)
    assert "provider.mirror_calls" in str(caught.value)


def test_a_mirror_ceiling_is_read_off_the_configuration(tmp_path):
    data = valid_data(tmp_path / "library")
    data["provider"] = {"mirror_calls": 1200}
    built = config.from_dict(data)
    assert provider_gate.GateSettings.from_config(built).mirror_calls == 1200
