"""R-3026, R-3035: a track whose own add landed and raised, taken off in rekordbox since, stays off both sides. D1 applies."""

from __future__ import annotations

import sqlite3
from contextlib import closing
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest

from cratekit.modules.outbound import pairs, tidal_account
from cratekit.sync import (
    held_plan,
    pair_check,
    pair_merge,
    pair_model,
    pair_plan,
    pair_read,
    pair_stopped,
    pair_write,
    unavailable,
)
from cratekit.sync.pair_model import STEP_ASKED_ROWS, UNCONFIRMED
from tests._sync_builders import exited, failed
from tests.test_outbound_failed_add_read_back import lost
from tests.test_rebuild import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_rebuild import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_rebuild import cfg as cfg  # noqa: PLC0414
from tests.test_rebuild import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_rebuild import library as library  # noqa: PLC0414
from tests.test_sync_pair import sync as gated
from tests.test_sync_pair_discover import LivePlaylist, sync
from tests.test_sync_pair_discover import db as db  # noqa: PLC0414
from tests.test_sync_pair_discover import world as world  # noqa: PLC0414
from tests.test_sync_pair_failed_add_request import WAYS, _in, _settled_as
from tests.test_sync_pair_order import _refusing, _reordered
from tests.test_sync_pair_two_stops import _first_wrote_rekordbox
from tests.test_sync_pair_two_stops import pair as pair  # noqa: PLC0414

SECOND = timedelta(seconds=1)
REKORDBOX = pytest.mark.parametrize("rekordbox", ("apply", "skip"))


def _asked_at(row: str) -> datetime:
    """When the latest write that asked for ``row``'s track, and never knew it landed, said so."""
    records, problems = held_plan.carried()
    assert not problems
    kept = [steps[STEP_ASKED_ROWS] for one in records for steps in one.done.values() if STEP_ASKED_ROWS in steps]
    said = [rows[f"t{row}"] for rows in kept if f"t{row}" in rows]
    assert said and {one[pair_stopped.ROW] for one in said} == {row}
    return max(datetime.fromisoformat(one[pair_stopped.AT]) for one in said)


def _dated(pair, row: str, after: timedelta = timedelta(0)) -> None:
    """Tidal dates ``row``'s track this long after the write that asked for it learned no more."""
    pair.world.dates[f"t{row}"] = _asked_at(row) + after


def _asked_for_3(pair, *, lands: bool = True, rekordbox: str = "apply") -> str:
    """The card's stop: 1, 3, 2 made in rekordbox with 3 newly added, its add raised."""
    pair.puts("1", "3", "2", add=("3",))
    run_id = pair.stopped_by(lands=lands, rekordbox=rekordbox, add=1)
    assert pair.provider.members == ["t1", "t2", *(["t3"] if lands else [])]
    return run_id


@REKORDBOX
@pytest.mark.parametrize("before", (timedelta(0), SECOND), ids=("same-moment", "earlier"))
def test_a_track_whose_own_add_landed_and_raised_taken_off_since_stays_off(pair, rekordbox, before):
    """The card: it read as added on Tidal by a person, and both sides ended 1, 3, 2."""
    _asked_for_3(pair, rekordbox=rekordbox)
    _dated(pair, "3", -before)
    pair.takes_off("rekordbox", "3")
    pair.right()
    exited(sync())
    _settled_as(pair, "1", "2")


@pytest.mark.parametrize("dated", ("later", "never"))
def test_a_track_tidal_dates_after_that_write_or_not_at_all_is_kept(pair, dated):
    """A person may have put it there."""
    _asked_for_3(pair)
    if dated == "later":
        _dated(pair, "3", SECOND)
    pair.takes_off("rekordbox", "3")
    pair.right()
    exited(sync())
    assert sorted(pair.held) == ["1", "2", "3"] and sorted(pair.provider.members) == ["t1", "t2", "t3"]


@REKORDBOX
def test_an_add_that_did_not_land_stays_off_at_once_and_is_synced_once_six_hours_are_past(pair, rekordbox):
    """Until then nothing tells its list from one from before that add (R-3035)."""
    _asked_for_3(pair, lands=False, rekordbox=rekordbox)
    pair.takes_off("rekordbox", "3")
    pair.right()
    for hours in (0, 3, 5.9):
        _in(pair, hours)
        _waiting(pair, exited(sync()), "3")
        assert pair.held == ["1", "2"] and pair.provider.members == ["t1", "t2"]
    _in(pair, 6.1)
    done = exited(sync())
    assert done["data"]["totals"]["pending"] == [] and not _said(done)
    _settled_as(pair, "1", "2")


# ── the next sync served the list from before that add (R-3035) ──────────────


def _said(done: dict) -> list[str]:
    return [one["message"] for one in done["warnings"] if one["code"] == UNCONFIRMED]


def _waiting(pair, done: dict, *rows: str) -> None:
    """That sync left the pair pending for ``rows``' own adds, said why and recorded nothing of them."""
    assert done["data"]["totals"]["pending"] == [pair.account_id]
    (said,) = _said(done)
    assert f"whether {len(rows)} track(s) taken off in rekordbox" in said and "GIG READY Opener" in said
    assert "under six hours ago" in said and "from before that add" in said and "crate sync pair" in said
    messages = {one["code"]: one["message"] for one in done["warnings"]}
    assert pair_model.PENDING not in messages, "no order is waiting to be served"
    assert messages[pair_model.NOTHING].startswith(
        ("1 pair(s) are pending", "0 pair(s) synced on rekordbox and the account and 1 pending")
    )
    assert pair.base() == ("t1", "t2"), "a list from before that add was recorded as synced"
    kept = {track for one in held_plan.carried()[0] for steps in one.done.values() for track in steps.get(STEP_ASKED_ROWS, ())}
    assert {f"t{row}" for row in rows} <= kept, "what the stopped write asked for is forgotten"


OLDS = pytest.mark.parametrize("olds", (1, 2), ids=("one-old", "two-old"))
ORDERS = pytest.mark.parametrize("order", (("1", "3", "2"), ("1", "2", "3")), ids=("order-owed", "no-order"))


def _asked_for_3_in(pair, order, *, lands: bool = True, rekordbox: str = "apply") -> None:
    pair.puts(*order, add=("3",))
    pair.stopped_by(lands=lands, rekordbox=rekordbox, add=1)


@OLDS
@ORDERS
@REKORDBOX
@pytest.mark.parametrize("approved", (False, True), ids=("no-gate", "approved"))
def test_a_sync_served_the_list_from_before_that_add_records_nothing_and_the_next_takes_it_off(
    pair, rekordbox, order, olds, approved
):
    """The card: that sync said the pair synced, and the next put 3 back in rekordbox."""
    if approved:
        # DATES THE SNAPSHOT DOES NOT HOLD take the first of these syncs through both gates.
        pair.world.dates.update(dict.fromkeys(("t1", "t2"), datetime.now(UTC) - timedelta(minutes=5)))
    _asked_for_3_in(pair, order, rekordbox=rekordbox)
    _dated(pair, "3")
    pair.takes_off("rekordbox", "3")
    for old in range(olds):
        pair.serves("t1", "t2")
        done = exited(sync())
        _waiting(pair, done, "3")
        both_gates = any("0 pair(s) synced on rekordbox" in one["message"] for one in done["warnings"])
        assert both_gates is (approved and not old)
        assert pair.held == ["1", "2"] and pair.provider.members == ["t1", "t2", "t3"]
    pair.right()
    done = exited(sync())
    assert done["data"]["totals"]["pending"] == [] and not _said(done)
    _settled_as(pair, "1", "2")


@pytest.mark.parametrize("lands", (True, False), ids=("landed", "not-landed"))
def test_one_a_person_adds_on_tidal_after_the_old_list_is_kept(pair, lands):
    _asked_for_3(pair, lands=lands)
    pair.takes_off("rekordbox", "3")
    pair.serves("t1", "t2")
    _waiting(pair, exited(sync()), "3")
    if not lands:
        pair.provider.members.append("t3")
    _dated(pair, "3", SECOND)
    pair.right()
    exited(sync())
    exited(sync())
    assert sorted(pair.held) == ["1", "2", "3"] and sorted(pair.provider.members) == ["t1", "t2", "t3"]
    assert sorted(pair.base()) == ["t1", "t2", "t3"]


@pytest.mark.parametrize("placed", ("312", "132", "123"))
@pytest.mark.parametrize("dated", (True, False), ids=("dated", "undated"))
@pytest.mark.parametrize("waited", (True, False), ids=("waited", "no-sync-between"))
def test_one_a_person_adds_on_tidal_since_stays_where_they_put_it(pair, placed, dated, waited):
    """The stopped write placed its own add, which this is not."""
    for owed in (("3", "1", "2"), ("1", "3", "2")):
        _asked_for_3_in(pair, owed, lands=False)
        pair.takes_off("rekordbox", "3")
        pair.right()
        if waited:
            _waiting(pair, exited(sync()), "3")
        pair.provider.members[:] = [f"t{one}" for one in placed]
        if dated:
            _dated(pair, "3", SECOND)
        pair.right()
        exited(sync())
        _settled_as(pair, *placed)
        # AND BACK TO WHERE IT BEGAN, for the other order.
        pair.takes_off("rekordbox", "3")
        pair.right()
        exited(sync())
        _settled_as(pair, "1", "2")
        pair.world.dates.pop("t3", None)


def _withdrawn(pair, row: str) -> None:
    pair.provider.members.remove(f"t{row}")
    pair.world.account.withdrawn.add(f"t{row}")


@ORDERS
def test_a_track_the_service_withdraws_beside_it_is_recorded_as_kept_and_stays(pair, order):
    _asked_for_3_in(pair, order, lands=False)
    pair.takes_off("rekordbox", "3")
    _withdrawn(pair, "2")
    pair.right()
    for _ in range(2):
        exited(sync())
        assert pairs.PairStore(pair.world.cfg).get(pair.account_id).kept_off == ("t2",)
    assert exited(sync())["outcome"] == "no_op"
    pair.world.account.withdrawn.clear()
    exited(sync())
    assert pair.held == ["1", "2"] and pair.provider.members == ["t1"]


@ORDERS
def test_a_withdrawn_track_tidal_lists_again_beside_it_is_a_persons_to_take_off(pair, order):
    _withdrawn(pair, "2")
    pair.right()
    exited(sync())
    _asked_for_3_in(pair, order, lands=False)
    pair.takes_off("rekordbox", "3")
    pair.world.account.withdrawn.clear()
    pair.provider.members.append("t2")
    pair.right()
    exited(sync())
    pair.takes_off("account", "2")
    pair.right()
    exited(sync())
    _settled_as(pair, "1")


def test_an_unread_track_its_snapshot_holds_does_not_keep_the_pair_from_waiting(pair):
    pair.provider.members.append("t5")
    pair.world.unreadable.add("t5")
    pair.puts("1", "2", "4", add=("4",))
    pair.right()
    exited(sync())
    listed = list(pair.provider.members)
    assert set(pair.base()) == {"t1", "t2", "t4", "t5"} and pair.held == ["1", "2", "4"]
    _asked_for_3_in(pair, ("1", "2", "4", "3"))
    _dated(pair, "3")
    pair.takes_off("rekordbox", "3")
    pair.serves(*listed)
    done = exited(sync())
    assert _said(done) and done["data"]["totals"]["pending"] == [pair.account_id]
    pair.right()
    exited(sync())
    assert pair.held == ["1", "2", "4"] and pair.provider.members == listed


def test_what_the_write_said_ends_with_the_snapshot_taken_without_it_whatever_the_date_reads(pair):
    """Six hours past, a track put on Tidal is a person's, though Tidal gives an old date."""
    _asked_for_3(pair, lands=False)
    dated = _asked_at("3")
    pair.takes_off("rekordbox", "3")
    pair.right()
    _waiting(pair, exited(sync()), "3")
    _in(pair, 6.1)
    exited(sync())
    pair.provider.members.append("t3")
    pair.world.dates["t3"] = dated - SECOND
    exited(sync())
    _settled_as(pair, "1", "2", "3")


# A PAIR WAITS ONLY WHERE ITS SNAPSHOT STILL SAYS WHAT BOTH SIDES HOLD: a base kept from before
# any other change would undo a person's next edit, so beside one the pair is recorded as ever.


def _recorded_at_once(pair, done: dict, *rows: str) -> None:
    assert done["data"]["totals"]["pending"] == [] and not _said(done)
    assert pair.base() == tuple(f"t{one}" for one in rows)


@pytest.mark.parametrize("change", ("an-order", "a-removal", "an-add", "an-add-on-tidal"))
def test_beside_any_other_change_the_pair_is_recorded_and_undoing_that_change_holds(pair, change):
    _asked_for_3(pair, lands=False)
    pair.takes_off("rekordbox", "3")
    wanted = {"an-order": "21", "a-removal": "2", "an-add": "124", "an-add-on-tidal": "125"}[change]
    if change == "an-add-on-tidal":
        pair.provider.members.append("t5")
    else:
        pair.puts(*wanted, add=("4",) if change == "an-add" else ())
    if change == "a-removal":
        pair.takes_off("rekordbox", "1")
    pair.right()
    _recorded_at_once(pair, exited(sync()), *wanted)
    pair.right()
    if len(wanted) == 3:
        pair.takes_off("rekordbox", wanted[2])
        wanted = wanted[:2]
    exited(sync())
    _settled_as(pair, *wanted)


@pytest.mark.parametrize("off", ("rekordbox", "account"))
def test_a_track_the_stopped_sync_brought_into_rekordbox_stays_off_once_taken_off(pair, off):
    pair.provider.members.insert(0, "t5")
    pair.world.dates["t5"] = datetime.now(UTC) - timedelta(minutes=5)
    _asked_for_3_in(pair, ("1", "2", "3"), lands=False)
    assert pair.held == ["5", "1", "2", "3"]
    pair.takes_off("rekordbox", "3")
    pair.right()
    _recorded_at_once(pair, exited(sync()), "5", "1", "2")
    pair.takes_off(off, "5")
    pair.right()
    exited(sync())
    _settled_as(pair, "1", "2")


@ORDERS
def test_a_track_the_stopped_sync_brought_in_and_both_sides_lost_since_may_be_added_again(pair, order):
    """With an order owed what that write left holds 5 on both sides, so waiting over it would take 5 off again."""
    pair.provider.members.insert(0, "t5")
    _asked_for_3_in(pair, order, lands=False)
    for side, row in (("rekordbox", "3"), ("rekordbox", "5"), ("account", "5")):
        pair.takes_off(side, row)
    pair.right()
    assert bool(_said(exited(sync()))) is (order == ("1", "2", "3"))
    pair.provider.members.append("t5")
    pair.right()
    exited(sync())
    _settled_as(pair, "1", "2", "5")


def test_an_order_sent_beside_it_leaves_a_persons_next_order_theirs(pair):
    pair.puts("1", "2", "4", "5", add=("4", "5"))
    exited(sync())
    pair.puts("1", "2", "4", "5", "3", add=("3",))
    pair.stopped_by(lands=False, add=1)
    pair.takes_off("rekordbox", "3")
    pair.puts("5", "4", "2", "1")
    _recorded_at_once(pair, exited(sync()), "5", "4", "2", "1")
    pair.provider.members[:] = ["t2", "t4", "t1", "t5"]
    for _ in range(2):
        pair.right()
        exited(sync())
        _settled_as(pair, "2", "4", "1", "5")


def test_a_track_taken_off_beside_it_and_put_back_on_tidal_is_kept(pair):
    exited(sync())
    pair.puts("1", "2", "4", add=("4",))
    exited(sync())
    pair.world.dates["t4"] = datetime.now(UTC)
    _asked_for_3_in(pair, ("1", "2", "4", "3"), lands=False)
    for row in ("3", "4"):
        pair.takes_off("rekordbox", row)
    pair.right()
    exited(sync())
    pair.provider.members.append("t4")
    pair.world.dates["t4"] = datetime.now(UTC) + 5 * SECOND
    pair.right()
    exited(sync())
    _settled_as(pair, "1", "2", "4")


@pytest.mark.parametrize("waits", (True, False), ids=("while-it-waits", "never-stopped"))
def test_a_track_taken_out_and_put_back_on_tidal_while_it_waits_is_kept(pair, waits):
    """The last whole sync put 2 there itself, so its snapshot had no date for it: the wait keeps one."""
    before = datetime.now(UTC) - timedelta(minutes=5)
    if waits:
        _asked_for_3(pair, lands=False)
        pair.takes_off("rekordbox", "3")
    pair.world.dates["t2"] = before
    pair.right()
    done = exited(sync())
    assert bool(_said(done)) is waits and pair.base() == ("t1", "t2")
    again = exited(sync())
    assert again["outcome"] == "no_op", "the same dates asked a gate twice"
    pair.takes_off("rekordbox", "2")
    pair.world.dates["t2"] = datetime.now(UTC) + 5 * SECOND
    pair.right()
    exited(sync())
    _settled_as(pair, "1", "2")


@pytest.mark.parametrize("on", ("rekordbox", "account"))
def test_an_order_a_person_makes_while_it_waits_is_kept(pair, on):
    _asked_for_3(pair, lands=False)
    pair.takes_off("rekordbox", "3")
    pair.right()
    _waiting(pair, exited(sync()), "3")
    if on == "account":
        pair.provider.members[:] = ["t2", "t1"]
    else:
        pair.puts("2", "1")
    for _ in range(2):
        exited(sync())
        pair.right()
        _settled_as(pair, "2", "1")


def test_an_order_put_back_to_the_last_snapshots_waits_for_nothing(pair):
    """The stopped write's own order is not that one, so a pair left over it would take a person's for that write's."""
    _asked_for_3_in(pair, ("3", "2", "1"), lands=False)
    pair.takes_off("rekordbox", "3")
    pair.puts("1", "2")
    pair.right()
    _recorded_at_once(pair, exited(sync()), "1", "2")
    pair.provider.members[:] = ["t2", "t1"]
    pair.right()
    exited(sync())
    _settled_as(pair, "2", "1")


@pytest.mark.parametrize("skipped", ("rekordbox", "account"))
def test_a_side_skipped_while_it_waits_changes_no_end(pair, skipped):
    _asked_for_3(pair)
    _dated(pair, "3")
    pair.takes_off("rekordbox", "3")
    pair.serves("t1", "t2")
    exited(gated(**{skipped: "skip"}))
    assert pair.base() == ("t1", "t2") and pair.held == ["1", "2"]
    pair.right()
    exited(sync())
    _settled_as(pair, "1", "2")


def test_one_listed_with_no_title_is_listed_and_waits_for_nothing(pair):
    _asked_for_3(pair)
    _dated(pair, "3")
    pair.takes_off("rekordbox", "3")
    pair.world.unreadable.add("t3")
    pair.right()
    done = exited(sync())
    assert done["data"]["totals"]["pending"] == [] and not _said(done)


def test_a_pair_that_never_synced_whole_waits_for_nothing(pair, monkeypatch):
    """A first sync only adds, so waiting would take nothing off (R-3034)."""
    _asked_for_3(pair, lands=False)
    pair.takes_off("rekordbox", "3")
    monkeypatch.setattr(pairs.Pair, "first", property(lambda one: True))
    pair.right()
    assert exited(sync())["data"]["totals"]["pending"] == []


@REKORDBOX
def test_a_track_still_in_rekordbox_or_put_back_there_is_kept(pair, rekordbox):
    _asked_for_3(pair, rekordbox=rekordbox)
    _dated(pair, "3")
    pair.takes_off("rekordbox", "3")
    pair.puts("1", "3", "2", add=("3",))
    exited(sync())
    _settled_as(pair, "1", "3", "2")


@REKORDBOX
def test_a_track_a_second_stop_asked_for_over_an_earlier_one_stays_off(pair, rekordbox):
    """Its row and its time are the second stop's own, the first never having held it."""
    _first_wrote_rekordbox(pair)
    pair.puts("1", "4", "3", "2", "5", add=("4",))
    pair.stopped_by(lands=True, rekordbox=rekordbox, add=1)
    _dated(pair, "4")
    pair.takes_off("rekordbox", "4")
    pair.right()
    exited(sync())
    _settled_as(pair, "1", "3", "2", "5")


@REKORDBOX
def test_a_track_dated_after_the_second_stop_that_asked_for_it_is_kept(pair, rekordbox):
    _first_wrote_rekordbox(pair)
    pair.puts("1", "4", "3", "2", "5", add=("4",))
    pair.stopped_by(lands=True, rekordbox=rekordbox, add=1)
    _dated(pair, "4", SECOND)
    pair.takes_off("rekordbox", "4")
    pair.right()
    exited(sync())
    exited(sync())
    assert "4" in pair.held and "t4" in pair.provider.members


@pytest.mark.parametrize("row", ("3", "4", "6"))
def test_each_of_three_stops_answers_for_what_it_asked_for(pair, row):
    _first_wrote_rekordbox(pair)
    pair.puts("1", "4", "3", "2", "5", add=("4",))
    pair.stopped_by(lands=True, rekordbox="skip", add=1)
    pair.puts("1", "4", "6", "3", "2", "5", add=("6",))
    pair.stopped_by(lands=True, rekordbox="skip", add=1)
    _dated(pair, row)
    pair.takes_off("rekordbox", row)
    pair.right()
    exited(sync())
    _settled_as(pair, *(one for one in ("1", "4", "6", "3", "2", "5") if one != row))


def test_a_track_put_on_tidal_by_a_person_beside_the_stopped_write_is_kept(pair):
    """Dated before it, but never one that write asked for."""
    pair.puts("1", "3", "2", add=("3",))
    pair.stopped_by(lands=False, rekordbox="skip", add=1)
    pair.provider.members.append("t5")
    pair.world.dates["t5"] = _asked_at("3") - SECOND
    pair.right()
    exited(sync())
    assert "5" in pair.held and "t5" in pair.provider.members


def test_a_person_who_moved_the_rest_on_tidal_since_leads_and_it_still_stays_off(pair):
    _asked_for_3(pair)
    _dated(pair, "3")
    pair.takes_off("rekordbox", "3")
    pair.provider.members[:] = ["t2", "t1", "t3"]
    pair.right()
    exited(sync())
    exited(sync())
    _settled_as(pair, "2", "1")


def test_with_tidal_skipped_it_is_asked_off_again_by_the_next_sync(pair):
    _asked_for_3(pair)
    _dated(pair, "3")
    pair.takes_off("rekordbox", "3")
    pair.right()
    gated(account="skip")
    assert pair.held == ["1", "2"] and "t3" in pair.provider.members
    exited(sync())
    _settled_as(pair, "1", "2")


@REKORDBOX
@pytest.mark.parametrize("lands", (True, False), ids=("landed", "not-landed"))
def test_a_track_added_last_with_no_order_owed_stays_off_too(pair, rekordbox, lands):
    """That write keeps no order, only what it asked for."""
    pair.puts("1", "2", "3", add=("3",))
    pair.stopped_by(lands=lands, rekordbox=rekordbox, add=1)
    _dated(pair, "3")
    pair.takes_off("rekordbox", "3")
    pair.right()
    exited(sync())
    _settled_as(pair, "1", "2")


@pytest.mark.parametrize("order", (("1", "3", "2"), ("1", "2", "3")), ids=("order-owed", "no-order"))
def test_a_track_whose_add_was_answered_and_left_not_known_stays_off(pair, order):
    """No failure stopped that write, which leaves the pair pending (R-2941)."""
    pair.puts(*order, add=("3",))
    pair.provider.stale, pair.provider.unsaid = True, {"t3"}
    exited(sync())
    assert "t3" in pair.provider.members and pair.base() == ("t1", "t2")
    _dated(pair, "3")
    pair.takes_off("rekordbox", "3")
    pair.right()
    exited(sync())
    _settled_as(pair, "1", "2")


def test_a_second_request_that_failed_answers_for_its_own_track(pair, monkeypatch):
    """3 is known to have landed and 4 is not."""
    monkeypatch.setattr(tidal_account, "ADD_CHUNK", 1)
    pair.puts("1", "2", "3", "4", add=("3", "4"))
    pair.stopped_by(lands=True, add=2)
    assert pair.provider.members == ["t1", "t2", "t3", "t4"]
    _dated(pair, "4")
    pair.takes_off("rekordbox", "4")
    pair.right()
    exited(sync())
    _settled_as(pair, "1", "2", "3")


def test_a_continue_of_that_write_stops_as_moved_and_the_next_sync_takes_it_off(pair):
    run_id = _asked_for_3(pair)
    _dated(pair, "3")
    pair.takes_off("rekordbox", "3")
    pair.right()
    assert failed(pair.again("continued", run_id))["cause"]["reason"] == "decision-stale"
    assert pair.held == ["1", "2"] and pair.provider.members == ["t1", "t2", "t3"]
    exited(sync())
    _settled_as(pair, "1", "2")


def test_a_row_whose_code_reads_no_more_is_still_held_and_takes_nothing_off(pair):
    """It is no match of its track any more, and is still in the playlist."""
    _asked_for_3(pair)
    _dated(pair, "3")
    with closing(sqlite3.connect(pair.world.cfg.library.db_path)) as conn, conn:
        conn.execute("UPDATE djmdContent SET ISRC = '' WHERE ID = '3'")
    pair.right()
    exited(sync())
    assert "3" in pair.held and "t3" in pair.provider.members


def test_a_track_put_back_on_tidal_after_a_whole_sync_is_a_persons(pair):
    """That sync's snapshot ends what the stopped write said, whatever the date reads."""
    _asked_for_3(pair)
    _dated(pair, "3")
    pair.takes_off("rekordbox", "3")
    pair.right()
    exited(sync())
    _settled_as(pair, "1", "2")
    pair.provider.members.append("t3")
    exited(sync())
    _settled_as(pair, "1", "2", "3")


def test_what_an_earlier_command_of_the_run_asked_for_is_not_forgotten(pair, monkeypatch):
    """The continue finds 3 there and stops at 4, so each command knew only its own."""
    monkeypatch.setattr(tidal_account, "ADD_CHUNK", 1)
    pair.puts("1", "2", "3", "4", "5", add=("3", "4", "5"))
    run_id = pair.stopped_by(lands=True, add=1)
    _dated(pair, "3")
    pair.right()
    pair.provider.fails(lost, lands=True, add=1)
    failed(pair.again("continued", run_id))
    assert pair.provider.members == ["t1", "t2", "t3", "t4"]
    _dated(pair, "4")
    pair.takes_off("rekordbox", "3")
    pair.takes_off("rekordbox", "4")
    pair.right()
    exited(sync())
    _settled_as(pair, "1", "2", "5")


@REKORDBOX
@pytest.mark.parametrize("answered", (True, False), ids=("answered", "raised"))
def test_a_playlist_whose_one_track_it_was_is_not_read_as_an_old_list(pair, rekordbox, answered):
    """The check before the write read it as a track that write took off, and refused every pair for six hours."""
    pair.takes_off("rekordbox", "2")
    exited(sync())
    pair.takes_off("rekordbox", "1")
    pair.puts("3", add=("3",))
    if answered:
        pair.provider.stale, pair.provider.unsaid = True, {"t3"}
        exited(gated(rekordbox=rekordbox))
    else:
        pair.stopped_by(lands=True, rekordbox=rekordbox, add=1)
    assert pair.provider.members == ["t3"] and pair.pair().left == ()
    _dated(pair, "3")
    pair.takes_off("rekordbox", "3")
    pair.right()
    pair.provider.unsaid = set()
    pair.puts("4", add=("4",))
    exited(sync())
    _settled_as(pair, "4")


def _its_own_add_taken_off_again(pair) -> str:
    """Swapped for 3, whose add landed and raised, then for 4, whose add did not land: the second run."""
    pair.takes_off("rekordbox", "2")
    exited(sync())
    pair.takes_off("rekordbox", "1")
    pair.puts("3", add=("3",))
    pair.stopped_by(lands=True, add=1)
    _dated(pair, "3")
    pair.takes_off("rekordbox", "3")
    pair.puts("4", add=("4",))
    run_id = pair.stopped_by(lands=False, add=1)
    assert pair.provider.members == []
    return run_id


@WAYS
def test_a_list_from_before_it_came_off_is_never_written_from(pair, way):
    """3 is known to be off, so a list of it alone is old, and what a person put there since is kept."""
    run_id = _its_own_add_taken_off_again(pair)
    pair.provider.members.append("t9")
    pair.serves("t3")
    code, envelope = pair.again(way, run_id)
    assert pair.provider.members == ["t9"]
    # Afresh the plan leaves that pair out and goes on. A continue holds the old plan, so it stops.
    left_out = [one for one in envelope["warnings"] if one["code"] == "sync-pair-left-out"]
    assert (code, len(left_out)) == ((0, 1) if way == "afresh" else (11, 0))


def test_one_a_person_put_back_before_a_continue_is_not_taken_off_by_it(pair):
    run_id = _its_own_add_taken_off_again(pair)
    pair.provider.members.append("t3")
    pair.world.dates["t3"] = datetime.now(UTC)
    pair.right()
    failed(pair.again("continued", run_id))
    assert pair.provider.members == ["t3"]


def test_a_row_a_sync_took_out_itself_is_no_persons_removal(pair, monkeypatch):
    """Served the list from before both adds, it read 3 as taken off on Tidal. Nobody took it off."""
    _asked_for_3(pair)
    _dated(pair, "3")
    pair.puts("1", "4", "3", "2", add=("4",))
    pair.stopped_by(lands=True, add=1)
    pair.puts("5", "1", "4", "3", "2", add=("5",))
    old, served = ["t1", "t2"], pair.world.account.served
    served[pair.account_id] = old
    declared = property(lambda one: len(old) if served else pair.provider.declared)
    monkeypatch.setattr(LivePlaylist, "num_tracks", declared)
    pair.stopped_by(lands=True, add=1)
    assert "3" not in pair.held and "t3" in pair.provider.members
    served.clear()
    pair.right()
    exited(sync())
    exited(sync())
    assert "3" in pair.held and "t3" in pair.provider.members


def _opener_waits_beside_closer(world) -> str:
    """Two synced pairs, Opener keeping an add of 3 asked for since, its row gone: Closer in rekordbox."""
    world.in_gig_ready("Opener", "1", "2")
    closer = world.in_gig_ready("Closer", "4", "5", "6")
    exited(sync())
    at = datetime.now(UTC).isoformat()
    steps = {"account": at, STEP_ASKED_ROWS: {"t3": pair_stopped.asked_row("3", at)}}
    opener = world.titled("GIG READY Opener")
    held_plan.carry(held_plan.Steps("run-1", "d1", {opener: steps}), opener)
    return closer


def test_a_waiting_pair_is_named_where_another_pairs_order_stops_the_run(world, monkeypatch):
    """A stop carries no warning, so its own message says it."""
    _reordered(world, _opener_waits_beside_closer(world), "6", "5", "4")
    _refusing(world, monkeypatch, {world.titled("GIG READY Closer")})
    said = failed(sync())["cause"]["message"]
    assert "not known for 1 more pair(s), left pending" in said and "GIG READY Opener" in said


def test_a_waiting_pair_is_never_said_to_be_the_same_list(world):
    _opener_waits_beside_closer(world)
    done = exited(sync())
    (said,) = [one["message"] for one in done["warnings"] if one["code"] == pair_model.NOTHING]
    assert said.startswith("every other pair is already the same list on both sides (1 pair(s) read) and 1 pair(s) are")
    assert "pending" in said and "GIG READY Opener" in said and "GIG READY Closer" not in said


# ── the rule, and the records it reads ──────────────────────────────────────

NOON = datetime(2026, 12, 1, 12, tzinfo=UTC)


def _gone(**over) -> frozenset[str]:
    said = {
        "asked": (pair_stopped.Asked("t3", "3", NOON),), "rows": frozenset({"1"}),
        "holding": frozenset({"k1"}), "listed": ("t1", "t3"), "dates": {"t3": NOON.isoformat()},
        "alias": lambda one: {"t1": "k1", "t3": "k3", "t33": "k3"}[one], **over,
    }
    return pair_plan._own_adds_taken_off(said.pop("asked"), **said)


def test_the_writes_own_track_is_read_as_taken_off():
    assert _gone() == {"k3"}
    earlier = pair_stopped.Asked("t3", "3", NOON - SECOND)
    assert _gone(asked=(earlier, pair_stopped.Asked("t3", "3", NOON))) == {"k3"}


@pytest.mark.parametrize(
    "over",
    (
        {"asked": ()},
        {"rows": frozenset({"1", "3"})},
        {"holding": frozenset({"k1", "k3"})},
        {"listed": ("t1",)},
        {"dates": {}},
        {"dates": {"t3": (NOON + SECOND).isoformat()}},
        {"listed": ("t1", "t3", "t33")},
        {
            "listed": ("t1", "t3", "t33"),
            "dates": {"t3": NOON.isoformat(), "t33": (NOON + SECOND).isoformat()},
        },
    ),
    ids=(
        "never-asked", "row-there", "track-there", "off-tidal", "no-date", "later",
        "release-undated", "release-later",
    ),
)
def test_anything_less_than_certain_takes_nothing_off(over):
    assert _gone(**over) == frozenset()


def _awaited(**over) -> tuple[str, ...]:
    """Read at noon."""
    said = {
        "asked": (pair_stopped.Asked("t3", "3", NOON),), "rows": frozenset({"1"}),
        "holding": frozenset({"k1"}), "listed": frozenset({"t1"}),
        "alias": lambda one: {"t1": "k1", "t3": "k3", "t33": "k3"}[one], **over,
    }
    with pytest.MonkeyPatch.context() as patched:
        patched.setattr(unavailable, "now", lambda: NOON)
        return pair_plan._own_adds_awaited(said.pop("asked"), **said)


def test_a_write_s_own_track_neither_side_shows_is_awaited():
    assert _awaited() == ("t3",)
    late = NOON - timedelta(hours=6, minutes=1)
    again = (pair_stopped.Asked("t3", "3", late), pair_stopped.Asked("t3", "3", NOON))
    assert _awaited(asked=again) == ("t3",) == _awaited(asked=(*again, again[1]))
    # ANOTHER RELEASE OF IT LISTED says nothing of the one that write asked for.
    assert _awaited(listed=frozenset({"t1", "t33"})) == ("t3",)


@pytest.mark.parametrize(
    "over",
    (
        {"asked": ()},
        {"asked": (pair_stopped.Asked("t3", "3", NOON - timedelta(hours=6, minutes=1)),)},
        {"asked": (pair_stopped.Asked("t3", "3", NOON, NOON),)},
        {"rows": frozenset({"1", "3"})},
        {"holding": frozenset({"k1", "k3"})},
        {"listed": frozenset({"t1", "t3"})},
    ),
    ids=("never-asked", "six-hours-past", "known-off", "row-there", "track-there", "listed"),
)
def test_nothing_else_is_awaited(over):
    assert _awaited(**over) == ()


def _stop(**over) -> pair_stopped.StoppedWrite:
    said = {
        "run_id": "run-1", "account_id": "pl-1", "at": NOON, "start": ("t1", "t2"), "target": ("t1", "t3", "t2"),
        "leader": "rekordbox", "rekordbox": (("1", "r1"), ("3", "r3"), ("2", "r2")), "written": True,
        "links": {}, "moves_recorded": True, **over,
    }
    return pair_stopped.StoppedWrite(**said)


def _left(account=("k1", "k2"), rekordbox=("k1", "k3", "k2")) -> pair_merge.Stopped:
    return pair_merge.Stopped(account=account, rekordbox=rekordbox, leader="rekordbox")


def _stands(**over) -> bool:
    plan = {
        "withheld": None, "account_writes": False, "rekordbox_writes": False, "kept_off": ("t8",),
        "rekordbox_before": (("1", "r1"), ("2", "r2")), "account_dates": {"t1": NOON.isoformat()},
    }
    kept = {
        "left": None, "account": ("t1", "t2", "t8"), "kept_off_then": ("t8",), "synced": NOON.isoformat(),
        "rekordbox": (pairs.Membership("1", "r1"), pairs.Membership("2", "r2")),
    }
    said = {
        "listed": ("t1", "t2"), "account_keys": ["k1", "k2"], "rekordbox_keys": ["k1", "k2"], "own": frozenset({"k3"}),
        "base": pair_merge.Base(account=("k1", "k2"), rekordbox=("k1", "k2")),
        "readded": False, "stopped": None, "stopped_write": None,
    }
    for given in (plan, kept, said):
        given.update({key: over.pop(key) for key in list(over) if key in given})
    assert not over
    kept["kept_off"] = kept.pop("kept_off_then")
    return pair_plan._stands_as_synced(SimpleNamespace(**plan), SimpleNamespace(**kept), **said)


def test_a_pair_its_snapshot_still_describes_may_wait():
    assert _stands()
    # WHAT THE STOPPED WRITE LEFT holds its own add, which is what the pair waits for.
    assert _stands(stopped=_left(), stopped_write=_stop(), base=pair_merge.Base(("k1", "k2"), ("k1", "k3", "k2")))
    assert _stands(account_dates={"t9": (NOON + SECOND).isoformat()}), "a track not listed says nothing"


@pytest.mark.parametrize(
    "over",
    (
        {"withheld": {"short": 1}},
        {"account_writes": True},
        {"rekordbox_writes": True},
        {"readded": True},
        {"left": ("t1",)},
        {"account": None},
        {"rekordbox": None},
        {"account": ("t1", "t2")},
        {"account": ("t2", "t1", "t8")},
        {"kept_off_then": ()},
        {"rekordbox": (pairs.Membership("1", "r1"), pairs.Membership("2", "r9"))},
        {"rekordbox": (pairs.Membership("2", "r2"), pairs.Membership("1", "r1"))},
        {"base": pair_merge.Base(("k1", "k2", "k5"), ("k1", "k2"))},
        {"base": pair_merge.Base(("k1", "k2"), ("k1", "k2", "k5"))},
        {"account_dates": {"t2": (NOON + SECOND).isoformat()}},
        {"synced": ""},
        {"stopped_write": _stop()},
        {"stopped": _left(), "stopped_write": _stop(moving_at=NOON)},
        {"stopped": _left(account=("k2", "k1")), "stopped_write": _stop()},
        {"stopped": _left(rekordbox=("k2", "k3", "k1")), "stopped_write": _stop()},
    ),
    ids=(
        "short-list", "account-write", "rekordbox-write", "put-back", "left-by-a-pending-write", "no-account-side",
        "no-rekordbox-side", "kept-off-since", "account-order", "another-kept-off", "another-row", "rekordbox-order", "left-on-tidal",
        "left-in-rekordbox", "dated-since", "undated-snapshot", "order-given-up", "moves-sent", "account-reordered",
        "rekordbox-reordered",
    ),
)
def test_a_pair_anything_else_is_true_of_does_not_wait(over):
    assert not _stands(**over)


def _recorded(said, *, since=lambda at: True) -> tuple[pair_stopped.Asked, ...]:
    class Record:
        done = {"mine": {"rows": said}, "other": {"rows": {"t9": pair_stopped.asked_row("9", NOON.isoformat())}}}

    return pair_stopped.asked_rows(
        [Record()], account_id="mine", since=since, new="new:", made="made", asked="rows"
    )


def test_a_record_is_read_for_its_own_pair_and_since_its_snapshot():
    said = {"t3": pair_stopped.asked_row("3", NOON.isoformat())}
    assert _recorded(said) == (pair_stopped.Asked("t3", "3", NOON),)
    assert _recorded(said, since=lambda at: at > NOON) == ()


@pytest.mark.parametrize(
    "said",
    (None, ["t3"], {"t3": NOON.isoformat()}, {"t3": {"row": "3"}}, {"t3": {"row": "3", "at": "noon"}},
     {"t3": {"row": 3, "at": NOON.isoformat()}}, {"t3": {"row": "", "at": NOON.isoformat()}}),
)
def test_a_record_that_does_not_read_says_nothing(said):
    assert _recorded(said) == ()


def test_the_merge_takes_off_what_it_is_told_was_and_a_first_sync_nothing():
    account, rekordbox = pair_merge.Side(("a", "c", "b")), pair_merge.Side(("a", "b"))
    base = pair_merge.Base(("a", "b"), ("a", "b"))
    merged = pair_merge.merge(base, account, rekordbox, taken_off=frozenset({"c"}))
    assert (merged.order, merged.remove_account, merged.add_rekordbox) == (("a", "b"), ("c",), ())
    assert merged.calls == () and merged.leader == pair_merge.merge(base, account, rekordbox).leader
    first = pair_merge.merge(None, account, rekordbox, taken_off=frozenset({"c"}))
    assert first.remove_account == () and first.add_rekordbox == ("c",)


@pytest.mark.parametrize(
    ("held", "read"),
    (
        ({"marked": "", "synced": ""}, True),
        ({"marked": "", "synced": (NOON - SECOND).isoformat()}, True),
        ({"marked": "", "synced": NOON.isoformat()}, False),
        ({"marked": (NOON + SECOND).isoformat(), "synced": ""}, False),
    ),
    ids=("never-synced", "synced-before", "synced-since", "marked-since"),
)
def test_a_pair_synced_or_marked_again_since_is_told_nothing_of_it(held, read):
    class Record:
        done = {"mine": {STEP_ASKED_ROWS: {"t3": pair_stopped.asked_row("3", NOON.isoformat())}}}

    reader = SimpleNamespace(carried=(Record(),))
    found = pair_read._Reader.asked_rows(reader, "mine", SimpleNamespace(**held))
    assert found == ((pair_stopped.Asked("t3", "3", NOON),) if read else ())
    assert pair_read._Reader.asked_rows(reader, "mine", None) == ()


def test_only_the_rows_a_sync_takes_out_of_that_playlist_are_forgotten(cfg):
    at = NOON.isoformat()
    asked = {"t3": pair_stopped.asked_row("3", at), "t4": pair_stopped.asked_row("4", at)}
    steps = {"account": at, STEP_ASKED_ROWS: asked}
    for run_id, key in (("run-1", "mine"), ("run-2", "mine"), ("run-1", "other")):
        held_plan.carry(held_plan.Steps(run_id, "d1", {key: steps}), key)

    def kept() -> dict:
        return {
            (one.run_id, key): sorted(said[STEP_ASKED_ROWS])
            for one in held_plan.carried()[0]
            for key, said in one.done.items()
        }

    before = kept()
    pair_write._forget_asked("mine", ())
    pair_write._forget_asked("mine", ("9",))
    assert kept() == before
    pair_write._forget_asked("mine", ("3", "9"))
    assert kept() == {("run-1", "mine"): ["t4"], ("run-2", "mine"): ["t4"], ("run-1", "other"): ["t3", "t4"]}
    (one, *_rest) = [said for one in held_plan.carried()[0] for said in one.done.values()]
    assert one["account"] == at, "what else the write kept is lost"


def test_a_track_known_to_be_off_is_one_nothing_asked_for_since():
    on = pair_stopped.Asked("t3", "3", NOON)
    off = pair_stopped.Asked("t3", "3", NOON, NOON + SECOND)
    again = pair_stopped.Asked("t3", "3", NOON + 2 * SECOND)
    assert pair_stopped.known_off((on,)) == frozenset() == pair_stopped.known_off(())
    assert pair_stopped.known_off((off, pair_stopped.Asked("t4", "4", NOON))) == {"t3"}
    assert pair_stopped.known_off((off, again)) == pair_stopped.known_off((again, off)) == frozenset()


def test_a_list_is_read_again_from_the_track_no_right_one_holds_and_not_from_the_writes_own(cfg):
    """3 is the write's own add and may stand there, so what tells the list old is 2, which that write took off."""
    one = SimpleNamespace(
        account_adds=(), account_removes=("t2", "t3"), own_adds_off=("t3",), unread=(),
        target=SimpleNamespace(account_id="mine"),
    )
    held = SimpleNamespace(
        left=("t1", "t4"), left_at=datetime.now(UTC).isoformat(), account=None, synced="", marked="",
    )
    nothing = SimpleNamespace(get=lambda step: None, carried=lambda step: None)
    there = pair_check._left_there(one, nothing, held)
    assert there.off == {"t2"}
    assert there.doubt(["t1", "t3", "t4"]) is None is there.doubt(["t1", "t4"])
    assert there.doubt(["t1", "t3", "t2"]) == 2


def test_a_removal_is_said_of_its_own_track_and_kept_beside_what_the_write_kept(cfg):
    at = NOON.isoformat()
    asked = {"t3": pair_stopped.asked_row("3", at), "t4": pair_stopped.asked_row("4", at)}
    for key in ("mine", "other"):
        held_plan.carry(held_plan.Steps("run-1", "d1", {key: {"account": at, STEP_ASKED_ROWS: asked}}), key)
    pair_write._say_taken_off("mine", ("t3",))
    never = SimpleNamespace(marked="", synced="")
    records, _problems = held_plan.carried()
    mine = pair_read.asked_rows(records, "mine", never)
    assert {one.track: one.off is not None for one in mine} == {"t3": True, "t4": False}
    assert {(one.row, one.at) for one in mine} == {("3", NOON), ("4", NOON)}
    assert pair_stopped.known_off(pair_read.asked_rows(records, "other", never)) == frozenset()
