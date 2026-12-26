"""R-3065: a track a stopped sync pair took off Tidal and a person put back there stays when that run is continued. D1 applies."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from cratekit.core.exit_codes import ExitCode
from cratekit.modules.outbound import tidal_account
from cratekit.sync import pair_cli
from tests._sync_builders import exited, failed, pair_decide
from tests.cli_drive import drive
from tests.test_rebuild import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_rebuild import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_rebuild import cfg as cfg  # noqa: PLC0414
from tests.test_rebuild import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_rebuild import library as library  # noqa: PLC0414
from tests.test_sync_pair import sync as gated
from tests.test_sync_pair_discover import VERB, sync
from tests.test_sync_pair_discover import db as db  # noqa: PLC0414
from tests.test_sync_pair_discover import world as world  # noqa: PLC0414
from tests.test_sync_pair_two_stops import Twice
from tests.test_sync_pair_two_stops import pair as pair  # noqa: PLC0414

#: When Tidal says the pair's first tracks were added, long before any sync here.
WAS = datetime(2026, 1, 1, tzinfo=UTC)
SECOND = timedelta(seconds=1)

#: Where the sync that takes 3 off Tidal stops, and whether the request it stops at landed.
STOPS = {
    "at-the-removal": (True, {"remove": 1}),
    "at-the-add-after-it": (False, {"add": 1}),
    "among-its-moves": (True, {"move": 1}),
}
STOPPED = pytest.mark.parametrize("stop", STOPS)
SKIPPED = pytest.mark.parametrize("rekordbox", ("apply", "skip"))


def _dated(pair: Twice, *, plan: bool = True) -> None:
    """A whole sync that holds 1, 2 and 3 on both sides, each dated by Tidal, or 3 not at the next plan.

    3 IS LAST THERE, where Tidal puts one back, so its place says nothing and its date alone tells.
    """
    pair.right()
    pair.add("3")
    exited(sync())
    pair.world.dates.update(dict.fromkeys(("t1", "t2", "t3"), WAS))
    pair.right()
    exited(sync())
    if not plan:
        del pair.world.dates["t3"]
    assert pair.provider.members == ["t1", "t2", "t3"] == list(pair.base())


def _stopped(pair: Twice, stop: str, *, rekordbox: str = "apply", **dated: bool) -> str:
    """3 is taken off in rekordbox, and the sync that takes it off Tidal stops, its run."""
    lands, at = STOPS[stop]
    _dated(pair, **dated)
    pair.takes_off("rekordbox", "3")
    if stop == "at-the-add-after-it":
        pair.add("7")
    elif stop == "among-its-moves":
        pair.puts("2", "1")
    run_id = pair.stopped_by(lands=lands, rekordbox=rekordbox, **at)
    assert "t3" not in pair.provider.members, "the removal did not land before the stop"
    pair.right()
    return run_id


def _continued(run_id: str) -> tuple[int, dict]:
    return drive(["--run", run_id, *VERB])


def _put_back(pair: Twice, at: datetime | None, track: str = "t3") -> None:
    pair.provider.members.append(track)
    pair.world.dates.pop(track, None)
    if at is not None:
        pair.world.dates[track] = at


def _all(pair: Twice):
    held = pair.pair()
    return (
        list(pair.provider.members), pair.held, list(pair.provider.moves),
        held.account, held.rekordbox, held.synced, dict(held.account_added), dict(held.asked),
    )


def _refused(pair: Twice, run_id: str) -> None:
    """The run continued is refused for the one track put back, and neither side nor the pair moved."""
    before = _all(pair)
    cause = failed(_continued(run_id))["cause"]
    assert cause["reason"] == "decision-stale"
    (moved,) = cause["detail"]["moved"]
    assert (moved["side"], moved["playlist_id"]) == ("account", pair.account_id)
    assert moved["why"] == "holds 1 track(s) put there again since the plan, which takes them off"
    assert cause["detail"]["let_go"] == [pair.account_id], "a new plan would read the list from before"
    assert _all(pair) == before


def _next_syncs(pair: Twice, *members: str) -> None:
    for _ in range(2):
        pair.right()
        exited(sync())
    assert set(pair.held) == set(members) and set(pair.provider.members) == {f"t{one}" for one in members}


def _seven(stop: str) -> tuple[str, ...]:
    return ("7",) if stop == "at-the-add-after-it" else ()


@STOPPED
@SKIPPED
def test_one_put_back_on_tidal_is_refused_with_nothing_written_and_a_new_sync_keeps_it(pair, stop, rekordbox):
    """The card: the plan asks 3 off again, and Tidal dates it later than that plan read."""
    run_id = _stopped(pair, stop, rekordbox=rekordbox)
    _put_back(pair, datetime.now(UTC))
    _refused(pair, run_id)
    _next_syncs(pair, "1", "2", "3", *_seven(stop))


@STOPPED
@SKIPPED
def test_one_not_put_back_is_finished_by_the_continue(pair, stop, rekordbox):
    run_id = _stopped(pair, stop, rekordbox=rekordbox)
    exited(_continued(run_id))
    assert "t3" not in pair.provider.members and "3" not in pair.held
    _next_syncs(pair, "1", "2", *_seven(stop))


@SKIPPED
def test_a_removal_that_never_landed_is_made_by_the_continue(pair, rekordbox):
    """3 is there with the date the plan read, so no person put it back."""
    _dated(pair)
    pair.takes_off("rekordbox", "3")
    run_id = pair.stopped_by(lands=False, rekordbox=rekordbox, remove=1)
    assert pair.provider.members == ["t1", "t2", "t3"]
    pair.right()
    exited(_continued(run_id))
    assert pair.provider.members == ["t1", "t2"]
    _next_syncs(pair, "1", "2")


@STOPPED
@pytest.mark.parametrize(
    ("plan", "again"),
    ((False, None), (True, None), (False, WAS + SECOND), (True, WAS), (True, WAS - SECOND)),
    ids=("neither-dated", "the-list-undated", "the-plan-undated", "the-same-date", "an-earlier-date"),
)
def test_one_no_later_date_tells_is_taken_off_as_it_was(pair, stop, plan, again):
    """Nothing says a person put it there since the plan, so the run does what its gates showed."""
    run_id = _stopped(pair, stop, plan=plan)
    _put_back(pair, again)
    exited(_continued(run_id))
    assert "t3" not in pair.provider.members


def test_a_date_the_least_later_than_the_plans_is_a_persons(pair):
    run_id = _stopped(pair, "at-the-removal")
    _put_back(pair, WAS + timedelta(microseconds=1))
    _refused(pair, run_id)


def test_one_of_two_put_back_is_counted_alone_and_neither_is_taken_off(pair, monkeypatch):
    """The other's removal never landed, so it is there with its old date."""
    monkeypatch.setattr(tidal_account, "REMOVE_CHUNK", 1)
    _dated(pair)
    for row in ("2", "3"):
        pair.takes_off("rekordbox", row)
    run_id = pair.stopped_by(lands=False, remove=2)
    assert pair.provider.members == ["t1", "t3"]
    pair.right()
    _put_back(pair, datetime.now(UTC), "t2")
    _refused(pair, run_id)
    _next_syncs(pair, "1", "2")


def test_one_the_plan_keeps_put_back_since_refuses_nothing(pair):
    """3 is dated anew as well, and the run was never to take it off."""
    _dated(pair)
    pair.takes_off("rekordbox", "2")
    run_id = pair.stopped_by(lands=True, remove=1)
    assert pair.provider.members == ["t1", "t3"]
    pair.takes_off("account", "3")
    _put_back(pair, datetime.now(UTC))
    pair.right()
    exited(_continued(run_id))
    _next_syncs(pair, "1", "3")


def test_one_taken_off_and_put_back_between_the_gates_and_the_write_is_kept(pair):
    """No stop at all: the plan its gates showed is as old as a stopped run's."""
    _dated(pair)
    pair.takes_off("rekordbox", "3")
    pair.right()
    run_id = exited(drive(VERB), ExitCode.DECISION_REQUIRED)["run_id"]
    exited(pair_decide([run_id, pair_cli.REKORDBOX_GATE, "apply", "--actor", "a-person"]))
    exited(_continued(run_id), ExitCode.DECISION_REQUIRED)
    exited(pair_decide([run_id, pair_cli.ACCOUNT_GATE, "apply", "--actor", "a-person"]))
    pair.world.dates["t3"] = datetime.now(UTC)
    _refused(pair, run_id)
    _next_syncs(pair, "1", "2", "3")


def test_a_syncs_own_add_put_back_with_no_date_is_still_refused(pair):
    """R-3057 refuses any date but the one its plan read, none among them."""
    pair.right()
    pair.add("6")
    asked = datetime.now(UTC)
    exited(gated(rekordbox="skip"))
    pair.world.dates["t6"] = asked
    pair.takes_off("rekordbox", "6")
    pair.right()
    run_id = pair.stopped_by(lands=True, remove=1)
    assert pair.provider.members == ["t1", "t2"]
    pair.provider.members.append("t6")
    del pair.world.dates["t6"]
    pair.right()
    _refused(pair, run_id)
