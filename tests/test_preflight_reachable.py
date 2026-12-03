"""U1069: the connection check under the night pass, a lookup and a connect, never a call."""

from __future__ import annotations

import socket

import pytest

from cratekit.core import preflight

#: The shipped probe, kept before the suite wide stand in replaces it.
REAL_CONNECTS = preflight.__dict__["connects"]


class Clock:
    def __init__(self) -> None:
        self.now = 0.0
        self.pauses: list[float] = []

    def __call__(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.pauses.append(seconds)
        self.now += seconds


def _check(probe, clock: Clock, hosts=("a", "b"), wait: float = 20.0):
    return preflight.reachable(hosts, wait=wait, probe=probe, sleep=clock.sleep, clock=clock)


def test_every_host_answering_returns_nothing_with_no_pause():
    clock = Clock()
    assert _check(lambda host: True, clock) == ()
    assert clock.pauses == []


def test_hosts_down_throughout_are_named_after_the_whole_wait():
    clock = Clock()
    assert _check(lambda host: host != "b", clock) == ("b",)
    assert clock.now == 20.0
    assert all(pause <= preflight.REACH_EVERY_SECONDS for pause in clock.pauses)


def test_a_host_back_inside_the_wait_is_found():
    clock = Clock()
    assert _check(lambda host: clock.now >= 10.0, clock) == ()
    assert clock.now == 10.0


@pytest.mark.parametrize("error", [RuntimeError("x"), OSError("y"), ValueError("z")])
def test_a_probe_that_raises_reads_as_not_answering(error):
    def probe(host):
        raise error

    assert _check(probe, Clock()) == ("a", "b")


def test_a_probe_answering_anything_but_true_reads_as_not_answering():
    assert _check(lambda host: 1, Clock()) == ("a", "b")


def test_the_real_probe_connects_to_a_listener_and_not_to_a_closed_port():
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen(1)
        port = listener.getsockname()[1]
        assert REAL_CONNECTS("127.0.0.1", port, 2.0) is True
    assert REAL_CONNECTS("127.0.0.1", port, 2.0) is False


def test_the_real_probe_reads_a_name_that_does_not_resolve_as_down(monkeypatch):
    """No lookup leaves the machine: the resolver's refusal is stood in."""

    def unresolved(address, timeout):
        raise socket.gaierror(socket.EAI_NONAME, "Name or service not known")

    monkeypatch.setattr(socket, "create_connection", unresolved)
    assert REAL_CONNECTS("auth.example", 443, 2.0) is False


def test_the_wait_is_about_two_minutes():
    assert 60 <= preflight.REACH_WAIT_SECONDS <= 180


def test_the_last_pause_ends_at_the_wait_never_past_it():
    clock = Clock()
    assert _check(lambda host: False, clock, wait=12.0) == ("a", "b")
    assert clock.now == 12.0


def test_the_real_probe_bounds_its_connect_by_its_timeout(monkeypatch):
    seen: list[float] = []

    def refused(address, timeout):
        seen.append(timeout)
        raise ConnectionRefusedError

    monkeypatch.setattr(socket, "create_connection", refused)
    assert REAL_CONNECTS("auth.example") is False
    assert seen == [preflight.REACH_PROBE_SECONDS]
