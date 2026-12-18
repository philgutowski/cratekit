"""U1140: a night pass refused for no internet retries later in its own window.

A firing of the schedule refused offline writes one retry agent, ``crate sync
night --retry`` at hourly slots inside its budget window, and its retry state;
each retry is a firing of its own, through the same checks, with its own line.
Three offline retries spend it; any other refusal takes no try; nothing runs
past the window's last hour. launchd and the pass stand in, as the night's and
the schedule's suites stand them in.
"""

from __future__ import annotations

import plistlib
from datetime import datetime, timedelta
from typing import Any

import pytest

from cratekit.cli import night_retry, schedule, sync_night
from cratekit.core import night_budget, rb_writer, staging_lock
from cratekit.core.exit_codes import ExitCode
from tests._sync_builders import exited
from tests.cli_drive import drive
from tests.test_schedule import RETRY_SERVICE, agents, crate, mac  # noqa: F401 - fixtures
from tests.test_sync_night import (  # noqa: F401 - fixtures
    NIGHT_AT,
    _standing,
    _status,
    at_night,
    foreign,
    net,
    one_pass,
    plain,
)


def _at(monkeypatch, moment: datetime) -> None:
    monkeypatch.setattr(sync_night, "_clock", lambda: moment)


def _retry_plist(agents_dir) -> dict[str, Any]:
    return plistlib.loads((agents_dir / schedule.RETRY_PLIST_NAME).read_bytes())


@pytest.fixture
def scheduled(mac, plain):  # noqa: F811 - the fixtures above
    """A Mac with the night's agent installed, as ``crate schedule install`` leaves it."""
    exited(drive(["schedule", "install"]))
    mac.calls.clear()
    return mac


def _refused_offline(net_bind) -> Any:  # noqa: F811
    offline = net_bind()
    exited(drive(["sync", "night"]), ExitCode.REFUSED_BY_POLICY)
    return offline


# The slots


def test_the_slots_are_hourly_after_the_refusal_and_end_an_hour_before_the_window():
    at = night_retry.slots(NIGHT_AT)
    last = night_budget.frees_at(NIGHT_AT) - night_retry.MARGIN
    assert 1 <= len(at) <= night_retry.MAX_SLOTS
    assert at[0] - NIGHT_AT.astimezone() == night_retry.EVERY
    assert all(later - earlier == night_retry.EVERY for earlier, later in zip(at, at[1:]))
    assert at[-1] <= last


def test_no_slot_is_written_past_the_windows_last_hour():
    late = night_budget.frees_at(NIGHT_AT) - timedelta(minutes=90)
    assert night_retry.slots(late) == []
    just = night_budget.frees_at(NIGHT_AT) - timedelta(hours=2)
    assert night_retry.slots(just) == [night_budget.frees_at(NIGHT_AT) - night_retry.MARGIN]


# A firing of the schedule refused offline


def test_an_offline_firing_writes_the_retry_agent_and_says_when(
    scheduled, agents, crate, one_pass, net  # noqa: F811
):
    _refused_offline(net)

    document = _retry_plist(agents)
    assert set(document) == schedule.PLIST_KEYS
    assert document["Label"] == schedule.RETRY_LABEL
    assert document["ProgramArguments"] == [str(crate), "sync", "night", "--retry"]
    assert document["RunAtLoad"] is False
    slots = night_retry.slots(NIGHT_AT)
    assert document["StartCalendarInterval"] == [
        {"Month": s.month, "Day": s.day, "Hour": s.hour, "Minute": s.minute} for s in slots
    ]
    night_plist = plistlib.loads((agents / schedule.PLIST_NAME).read_bytes())
    assert document["EnvironmentVariables"] == night_plist["EnvironmentVariables"]
    assert document["StandardOutPath"] == night_plist["StandardOutPath"]
    assert schedule.RETRY_LABEL in scheduled.loaded
    state = night_retry.read()
    assert state["status"] == night_retry.PENDING and state["left"] == night_retry.TRIES
    first = slots[0].strftime("%H:%M")
    assert _status()["line"].endswith(f"; retry 1 of 3 at {first}")
    assert one_pass.calls == []


def test_an_offline_firing_with_no_agent_of_the_night_schedules_no_retry(
    mac, plain, agents, one_pass, net  # noqa: F811
):
    _refused_offline(net)

    assert not (agents / schedule.RETRY_PLIST_NAME).exists()
    assert night_retry.read() is None
    assert "no retry, since the night's agent is not installed" in _status()["line"]
    assert "bootstrap" not in mac.verbs()


def test_off_macos_an_offline_firing_schedules_no_retry(plain, one_pass, net):  # noqa: F811
    _refused_offline(net)

    assert night_retry.read() is None
    assert "no retry, since launchd is macOS's" in _status()["line"]


def test_a_retry_past_the_windows_last_hour_is_not_scheduled(
    scheduled, agents, one_pass, net, monkeypatch  # noqa: F811
):
    _at(monkeypatch, night_budget.frees_at(NIGHT_AT) - timedelta(minutes=90))
    _refused_offline(net)

    assert not (agents / schedule.RETRY_PLIST_NAME).exists()
    assert night_retry.read() is None
    assert "no retry, since none could start before" in _status()["line"]


@pytest.mark.parametrize("why", ["rekordbox", "lock"])
def test_a_refusal_but_offline_schedules_no_retry(
    scheduled, agents, one_pass, net, foreign, monkeypatch, why  # noqa: F811
):
    net(set())
    if why == "rekordbox":
        monkeypatch.setattr(rb_writer, "rekordbox_processes_running", lambda: ("rekordbox",))
    else:
        foreign()
    code, envelope = drive(["sync", "night"])
    assert code != 0 and envelope["outcome"] == "failed"
    assert _status()["outcome"] == sync_night.REFUSED

    assert not (agents / schedule.RETRY_PLIST_NAME).exists()
    assert night_retry.read() is None
    assert "no retry" not in _status()["line"] and "retry 1" not in _status()["line"]


# The retries


def test_offline_then_online_at_the_first_retry_one_refused_line_and_one_pass(
    scheduled, one_pass, net, monkeypatch  # noqa: F811
):
    offline = _refused_offline(net)
    refused_line = _status()["line"]
    first = night_retry.slots(NIGHT_AT)[0]

    offline.down = set()
    _at(monkeypatch, first)
    exited(drive(["sync", "night", "--retry"]))

    assert one_pass.calls == [list(sync_night.LAND_ARGV)]
    record = _status()
    assert record["retry"] == 1 and record["outcome"] == sync_night.NOTHING
    assert ", retry 1 of 3:" in record["line"]
    state = night_retry.read()
    assert state["status"] == night_retry.RAN
    assert [a["outcome"] for a in state["attempts"]] == ["ran"]
    assert state["attempts"][0]["pass_outcome"] == sync_night.NOTHING

    last = exited(drive(["sync", "night", "--last"]))
    rows = {row["key"]: row["detail"] for row in last["data"]["checks"]}
    assert rows["sync.night.retry.refused"].startswith(refused_line.split("; retry 1")[0])
    assert rows["sync.night.retry.attempt"].startswith("found the internet and ran the pass")
    assert "sync.night.retry.pending" not in rows

    # Its later slots find nothing pending, run nothing and write nothing.
    _at(monkeypatch, night_retry.slots(NIGHT_AT)[1])
    before = sync_night.status_path().read_bytes()
    envelope = exited(drive(["sync", "night", "--retry"]))
    assert envelope["outcome"] == "no_op"
    assert "has run its pass" in envelope["data"]["checks"][0]["detail"]
    assert sync_night.status_path().read_bytes() == before
    assert len(one_pass.calls) == 1


def test_offline_at_every_retry_three_refused_lines_and_no_fourth(
    scheduled, one_pass, net, monkeypatch  # noqa: F811
):
    _refused_offline(net)
    slots = night_retry.slots(NIGHT_AT)

    for number, slot in enumerate(slots[:3], start=1):
        _at(monkeypatch, slot)
        exited(drive(["sync", "night", "--retry"]), ExitCode.REFUSED_BY_POLICY)
        line = _status()["line"]
        assert f", retry {number} of 3:" in line and "no internet at" in line
        left = 3 - number
        if left:
            assert f"{left} {'try' if left == 1 else 'tries'} left, the next at " in line
        else:
            assert "no try left" in line

    state = night_retry.read()
    assert state["status"] == night_retry.SPENT and state["left"] == 0
    assert [a["retry"] for a in state["attempts"]] == [1, 2, 3]
    assert all(a["offline"] for a in state["attempts"])

    _at(monkeypatch, slots[3])
    before = sync_night.status_path().read_bytes()
    envelope = exited(drive(["sync", "night", "--retry"]))
    assert envelope["outcome"] == "no_op"
    assert "no try left" in envelope["data"]["checks"][0]["detail"]
    assert sync_night.status_path().read_bytes() == before
    assert one_pass.calls == []
    rows = exited(drive(["sync", "night", "--last"]))["data"]["checks"]
    assert [r["title"] for r in rows if r["key"] == "sync.night.retry.attempt"] == [
        "retry 1", "retry 2", "retry 3",
    ]


def test_a_retry_meeting_a_held_lock_is_refused_as_the_firing_is_and_takes_no_try(
    scheduled, one_pass, net, foreign, monkeypatch  # noqa: F811
):
    offline = _refused_offline(net)
    slots = night_retry.slots(NIGHT_AT)
    offline.down = set()
    holder = foreign()
    _at(monkeypatch, slots[0])

    envelope = exited(drive(["sync", "night", "--retry"]), ExitCode.LIBRARY_BUSY)

    assert envelope["cause"]["reason"] == staging_lock.HELD
    state = night_retry.read()
    assert state["status"] == night_retry.PENDING and state["left"] == night_retry.TRIES
    assert state["attempts"][-1]["reason"] == staging_lock.HELD
    line = _status()["line"]
    assert "another pass is staging" in line and "took no try: 3 tries left" in line
    assert one_pass.calls == []

    # The next slot is still retry 1, and runs the pass.
    holder.release()
    _at(monkeypatch, slots[1])
    exited(drive(["sync", "night", "--retry"]))
    assert len(one_pass.calls) == 1 and _status()["retry"] == 1


def test_a_retry_after_the_windows_last_hour_runs_nothing(
    scheduled, one_pass, net, monkeypatch  # noqa: F811
):
    offline = _refused_offline(net)
    offline.down = set()
    state = night_retry.read()
    _at(monkeypatch, night_retry.latest_start(state) + timedelta(minutes=1))

    envelope = exited(drive(["sync", "night", "--retry"]))

    assert envelope["outcome"] == "no_op"
    assert "an hour before its budget window ends" in envelope["data"]["checks"][0]["detail"]
    assert one_pass.calls == []
    assert night_retry.read() == state


def test_a_retry_with_nothing_scheduled_runs_nothing_and_writes_nothing(
    plain, one_pass, net  # noqa: F811
):
    net(set())
    envelope = exited(drive(["sync", "night", "--retry"]))
    assert envelope["outcome"] == "no_op"
    assert one_pass.calls == []
    assert sync_night.read_status() is None and night_retry.read() is None


def test_a_firing_of_the_schedule_ends_a_retry_left_from_before(
    scheduled, agents, one_pass, net, monkeypatch  # noqa: F811
):
    offline = _refused_offline(net)
    offline.down = set()
    _at(monkeypatch, NIGHT_AT + timedelta(days=1))

    exited(drive(["sync", "night"]))

    assert ("bootout", RETRY_SERVICE) in scheduled.calls
    assert schedule.RETRY_LABEL not in scheduled.loaded
    assert not (agents / schedule.RETRY_PLIST_NAME).exists()
    assert night_retry.read()["status"] == night_retry.SUPERSEDED
    assert len(one_pass.calls) == 1


# The schedule's verbs


def test_show_says_a_retry_is_pending_and_remove_takes_it_away(
    scheduled, agents, one_pass, net, monkeypatch  # noqa: F811
):
    _refused_offline(net)
    monkeypatch.setattr(schedule, "now", lambda: NIGHT_AT.astimezone())

    shown = exited(drive(["schedule", "show"]))
    rows = {row["key"]: row["detail"] for row in shown["data"]["checks"]}
    first = night_retry.slots(NIGHT_AT)[0].strftime("%H:%M")
    assert rows["schedule.retry"].startswith("pending: retry 1 of 3")
    assert f"at {first}, 3 tries left" in rows["schedule.retry"]
    assert shown["data"]["summary"]["schedule"]["retry"] == rows["schedule.retry"]

    removed = exited(drive(["schedule", "remove"]))
    assert removed["data"]["summary"]["schedule"]["retry_removed"] is True
    assert ("bootout", RETRY_SERVICE) in scheduled.calls
    assert not (agents / schedule.RETRY_PLIST_NAME).exists()
    assert schedule.RETRY_LABEL not in scheduled.loaded


def test_show_with_no_retry_says_none_pending(scheduled, monkeypatch):
    monkeypatch.setattr(schedule, "now", lambda: NIGHT_AT.astimezone())
    shown = exited(drive(["schedule", "show"]))
    rows = {row["key"]: row["detail"] for row in shown["data"]["checks"]}
    assert rows["schedule.retry"] == "none pending"
    assert shown["data"]["summary"]["schedule"]["retry"] is None


def test_a_retry_agent_launchd_will_not_load_is_removed_and_no_retry_is_kept(
    scheduled, agents, one_pass, net  # noqa: F811
):
    scheduled.fail["bootstrap"] = schedule.Answer(5, "Bootstrap failed: 5: Input/output error")

    _refused_offline(net)

    assert not (agents / schedule.RETRY_PLIST_NAME).exists()
    assert night_retry.read() is None
    assert "no retry, since the retry agent could not be loaded" in _status()["line"]


# Review round one


def test_after_remove_no_verb_says_a_retry_is_still_to_come(
    scheduled, one_pass, net  # noqa: F811
):
    _refused_offline(net)
    exited(drive(["schedule", "remove"]))

    assert night_retry.read()["status"] == night_retry.SUPERSEDED
    rows = exited(drive(["sync", "night", "--last"]))["data"]["checks"]
    assert "sync.night.retry.pending" not in {row["key"] for row in rows}


def test_a_firing_by_hand_offline_never_adds_tries_to_the_nights_retry(
    scheduled, one_pass, net, monkeypatch  # noqa: F811
):
    _refused_offline(net)
    slots = night_retry.slots(NIGHT_AT)
    for slot in slots[:2]:
        _at(monkeypatch, slot)
        exited(drive(["sync", "night", "--retry"]), ExitCode.REFUSED_BY_POLICY)
    _at(monkeypatch, slots[1] + timedelta(minutes=10))
    scheduled.calls.clear()

    exited(drive(["sync", "night"]), ExitCode.REFUSED_BY_POLICY)

    state = night_retry.read()
    assert state["left"] == 1 and state["slots"] == [s.isoformat(timespec="minutes") for s in slots]
    assert "no retry, since the night's retry was scheduled already" in _status()["line"]
    assert "bootstrap" not in scheduled.verbs()


def test_a_retry_whose_run_cannot_be_recorded_runs_no_pass(
    scheduled, one_pass, net, monkeypatch  # noqa: F811
):
    offline = _refused_offline(net)
    offline.down = set()
    _at(monkeypatch, night_retry.slots(NIGHT_AT)[0])
    monkeypatch.setattr(night_retry, "write", lambda state: "no room")

    envelope = exited(drive(["sync", "night", "--retry"]))

    assert envelope["outcome"] == "no_op" and "no room" in envelope["data"]["checks"][0]["detail"]
    assert one_pass.calls == []


def test_a_retry_naming_a_time_with_no_zone_runs_nothing(plain, one_pass, net):  # noqa: F811
    net(set())
    state = night_retry.new("2026-11-21", NIGHT_AT, night_retry.slots(NIGHT_AT), "line")
    state["until"] = "2026-11-22T12:00"
    night_retry.write(state)

    envelope = exited(drive(["sync", "night", "--retry"]))

    assert envelope["outcome"] == "no_op"
    assert "no zone" in envelope["data"]["checks"][0]["detail"]
    assert one_pass.calls == []


def test_a_retry_is_written_under_the_staging_lock(
    scheduled, agents, one_pass, net, foreign  # noqa: F811
):
    foreign()

    _refused_offline(net)

    assert not (agents / schedule.RETRY_PLIST_NAME).exists()
    assert "bootstrap" not in scheduled.verbs() and "bootout" not in scheduled.verbs()
    assert night_retry.read() is None
    assert "no retry, since " in _status()["line"] and "crate sync land" in _status()["line"]


def test_a_retry_is_never_written_for_root(scheduled, agents, monkeypatch):  # noqa: F811
    monkeypatch.setattr(schedule, "uid", lambda: 0)
    with pytest.raises(Exception, match="never written for root"):
        schedule.install_retry(night_retry.slots(NIGHT_AT), run_id="r")
    assert not (agents / schedule.RETRY_PLIST_NAME).exists()


def test_no_retry_beside_a_night_agent_install_did_not_write(
    scheduled, agents, one_pass, net  # noqa: F811
):
    path = agents / schedule.PLIST_NAME
    document = plistlib.loads(path.read_bytes())
    document["ProgramArguments"] = [*document["ProgramArguments"], "--calls", "9"]
    path.write_bytes(plistlib.dumps(document))

    _refused_offline(net)

    assert not (agents / schedule.RETRY_PLIST_NAME).exists()
    assert "not the one crate schedule install writes" in _status()["line"]


@pytest.mark.parametrize("who", ["linux", "root"])
def test_clear_asks_launchd_nothing_off_the_mac_or_as_root(
    scheduled, agents, one_pass, net, monkeypatch, who  # noqa: F811
):
    _refused_offline(net)
    scheduled.calls.clear()
    if who == "linux":
        monkeypatch.setattr(schedule, "platform", lambda: "linux")
    else:
        monkeypatch.setattr(schedule, "uid", lambda: 0)

    assert schedule.clear_retry() is False
    assert scheduled.calls == []
    assert (agents / schedule.RETRY_PLIST_NAME).exists()


def test_a_retry_launchd_will_not_let_go_of_keeps_its_plist(
    scheduled, agents, one_pass, net, monkeypatch  # noqa: F811
):
    offline = _refused_offline(net)
    offline.down = set()
    scheduled.stuck = True
    _at(monkeypatch, NIGHT_AT + timedelta(days=1))

    exited(drive(["sync", "night"]))

    assert (agents / schedule.RETRY_PLIST_NAME).exists()
    assert schedule.RETRY_LABEL in scheduled.loaded
    assert len(one_pass.calls) == 1, "a retry agent left loaded stopped the night"


def test_show_warns_over_a_retry_kept_with_no_agent_to_run_it(
    scheduled, agents, one_pass, net, monkeypatch  # noqa: F811
):
    _refused_offline(net)
    (agents / schedule.RETRY_PLIST_NAME).unlink()
    monkeypatch.setattr(schedule, "now", lambda: NIGHT_AT.astimezone())

    shown = exited(drive(["schedule", "show"]))
    row = next(r for r in shown["data"]["checks"] if r["key"] == "schedule.retry")
    assert row["status"] == "warn" and "no retry agent is installed" in row["detail"]


# Review round two


def test_a_retry_changed_while_it_probed_is_left_as_it_is(
    scheduled, one_pass, net, monkeypatch  # noqa: F811
):
    _refused_offline(net)
    _at(monkeypatch, night_retry.slots(NIGHT_AT)[0])
    real_online = sync_night._online

    def removed_meanwhile():
        exited(drive(["schedule", "remove"]))
        real_online()

    monkeypatch.setattr(sync_night, "_online", removed_meanwhile)

    exited(drive(["sync", "night", "--retry"]), ExitCode.REFUSED_BY_POLICY)

    assert night_retry.read()["status"] == night_retry.SUPERSEDED
    assert "the retry changed while this firing ran" in _status()["line"]


def test_a_night_whose_retry_ran_may_retry_again(
    scheduled, agents, one_pass, net, monkeypatch  # noqa: F811
):
    offline = _refused_offline(net)
    offline.down = set()
    _at(monkeypatch, night_retry.slots(NIGHT_AT)[0])
    exited(drive(["sync", "night", "--retry"]))
    offline.down = set(sync_night.provider_hosts())
    _at(monkeypatch, night_retry.slots(NIGHT_AT)[1])

    exited(drive(["sync", "night"]), ExitCode.REFUSED_BY_POLICY)

    state = night_retry.read()
    assert state["status"] == night_retry.PENDING and state["left"] == night_retry.TRIES
    assert "; retry 1 of 3 at " in _status()["line"]


# The mutation table's zeros on a user facing guard


def test_a_retry_superseded_by_remove_runs_nothing(scheduled, one_pass, net, monkeypatch):  # noqa: F811
    offline = _refused_offline(net)
    exited(drive(["schedule", "remove"]))
    offline.down = set()
    _at(monkeypatch, night_retry.slots(NIGHT_AT)[0])

    envelope = exited(drive(["sync", "night", "--retry"]))

    assert envelope["outcome"] == "no_op" and "a later firing ran in place" in (
        envelope["data"]["checks"][0]["detail"]
    )
    assert one_pass.calls == []


def test_a_retry_another_firing_ran_while_it_probed_runs_no_second_pass(
    scheduled, one_pass, net, monkeypatch  # noqa: F811
):
    offline = _refused_offline(net)
    offline.down = set()
    _at(monkeypatch, night_retry.slots(NIGHT_AT)[0])
    real_online = sync_night._online

    def ran_meanwhile():
        real_online()
        night_retry.write(night_retry.ran(night_retry.read(), NIGHT_AT))

    monkeypatch.setattr(sync_night, "_online", ran_meanwhile)

    envelope = exited(drive(["sync", "night", "--retry"]))

    assert envelope["outcome"] == "no_op" and "has run its pass" in (
        envelope["data"]["checks"][0]["detail"]
    )
    assert one_pass.calls == []
