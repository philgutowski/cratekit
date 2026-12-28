"""R-3079, R-3118: a sync that passes a stopped one says whose place an unread track stands in, and gives it. D1 applies."""

from __future__ import annotations

import pytest

from cratekit.modules.outbound import pairs, tidal_account
from cratekit.sync import pair_merge
from tests._sync_builders import exited, failed
from tests.cli_drive import drive
from tests.test_rebuild import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_rebuild import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_rebuild import cfg as cfg  # noqa: PLC0414
from tests.test_rebuild import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_rebuild import library as library  # noqa: PLC0414
from tests.test_sync_pair import sync as gated
from tests.test_sync_pair_discover import db as db  # noqa: PLC0414
from tests.test_sync_pair_discover import sync
from tests.test_sync_pair_discover import world as world  # noqa: PLC0414
from tests.test_sync_pair_failed_add_request import VERB, _settled_as
from tests.test_sync_pair_hidden_stop import _drops
from tests.test_sync_pair_order_since import _on_tidal, _skipping, _stops_before_a_move
from tests.test_sync_pair_order_since import four as four  # noqa: PLC0414
from tests.test_sync_pair_two_stops import pair as pair  # noqa: PLC0414
from tests.test_sync_pair_two_unread import UNPLACED
from tests.test_sync_pair_unread_place import (
    BEHIND,
    _forgets_what_is_owed,
    _gate,
    _owed,
    _reads,
    _said,
    _short_of,
    _stands,
)
from tests.test_sync_pair_unread_returned import _back, _withdrawn


def _stops_over(pair, order: str, *, unread: str = "1", rekordbox: str = "skip") -> None:
    """These tracks do not read, rekordbox is put in ``order``, and the sync that owes it to Tidal stops before a move."""
    _reads(pair, *unread)
    pair.puts(*order)
    _stops_before_a_move(pair, rekordbox=rekordbox)
    assert pair.provider.members == ["t1", "t2", "t3", "t4"]


WROTE = pytest.mark.parametrize("rekordbox", ("skip", "apply"))


@WROTE
@pytest.mark.parametrize("again", ((), ("rekordbox",), ("account",), ("rekordbox", "account")))
@pytest.mark.parametrize("skipped", ("rekordbox", "account"))
def test_tidals_place_stands_after_a_skipped_sync_that_passed_a_stop(four, rekordbox, skipped, again):
    """The first is the card's: both sides ended 4, 3, 1, 2."""
    _stops_over(four, "1243", rekordbox=rekordbox)
    four.puts("2", "4", "3", "1")
    _on_tidal(four, "1432")
    _skipping(skipped)
    assert _owed(four) == ""
    for side in again:
        _skipping(side)
    exited(sync())
    _stands(four, "1432", "1432")
    _reads(four)
    exited(sync())
    _settled_as(four, *"1432")


@WROTE
@pytest.mark.parametrize("again", ((), ("rekordbox",), ("account",)))
def test_a_place_rekordbox_gave_it_before_the_stop_is_still_owed(four, rekordbox, again):
    _stops_over(four, "2431", rekordbox=rekordbox)
    _on_tidal(four, "1342")
    _skipping("rekordbox")
    assert _owed(four) == "1"
    for side in again:
        _skipping(side)
    exited(sync())
    _stands(four, "3421", "1342")
    _reads(four)
    exited(sync())
    _settled_as(four, *"3421")


def test_a_place_owed_before_the_sync_that_stopped_is_still_owed(four):
    """The last whole sync left it owed, and what stopped was an order of the others."""
    _reads(four, "1")
    four.puts("2", "3", "4", "1")
    exited(sync())
    _stops_over(four, "3241")
    _on_tidal(four, "1243")
    _skipping("rekordbox")
    assert _owed(four) == "1"
    exited(sync())
    _stands(four, "2431", "1243")


@pytest.mark.parametrize("order, owed", (("1243", ""), ("2431", "2431")))
def test_a_skipped_sync_that_finishes_the_stopped_order_says_again_what_is_owed(four, order, owed):
    """R-3117. Tidal has every other track as rekordbox does, and 1 where it stood."""
    _stops_over(four, order)
    four.right()
    _skipping("rekordbox")
    assert four.pair().order_left.finishing and _owed(four) == owed


@pytest.mark.parametrize("forgets", ("stop", "skip"))
def test_a_record_from_before_what_is_owed_was_kept_is_judged_as_it_was(four, forgets):
    """Written by the stop, or by the sync that passed it, and never made known by a later one."""
    _stops_over(four, "1243")
    if forgets == "stop":
        _forgets_what_is_owed(four)
    four.puts("2", "4", "3", "1")
    _on_tidal(four, "1432")
    _skipping("rekordbox")
    if forgets == "skip":
        _forgets_what_is_owed(four)
    _skipping("rekordbox")
    assert four.pair().order_left.owed is None
    exited(sync())
    _stands(four, "4321", "1432")


def test_a_stop_whose_moves_cannot_be_why_it_stands_there_says_whose_place_it_is(four):
    """R-3116's card: the move put 4 before 1, and a person has put 1 first again. It kept 4, 3, 2, 1."""
    _reads(four, "1")
    four.puts("1", "2", "4", "3")
    four.stopped_by(lands=True, rekordbox="skip", move=1)
    four.right()
    for order, readings in (("1324", 3), ("1432", 2)):
        # The first is one the moves cannot have left, read until it settles, so the later is a person's.
        _on_tidal(four, order)
        for _ in range(readings):
            gated(rekordbox="skip", account="skip")
    four.puts("2", "4", "3", "1")
    _skipping("rekordbox")
    kept = four.pair().order_left
    assert not kept.finishing and kept.owed == ()
    exited(sync())
    _stands(four, "1432", "1432")


def test_the_sync_that_passes_the_stop_places_such_a_row_itself(four):
    """R-3118. With Tidal skipped it writes rekordbox, which it left at 4, 3, 1, 2."""
    _stops_over(four, "1243")
    four.puts("2", "4", "3", "1")
    _on_tidal(four, "1432")
    _skipping("account")
    assert "".join(four.held) == "1432" and _owed(four) == ""
    exited(sync())
    _stands(four, "1432", "1432")


@WROTE
@pytest.mark.parametrize(
    "unread, stop, tidal",
    (("1", "1243", "1432"), ("1", "1243", "4132"), ("3", "2134", "4312")),
)
def test_tidals_place_stands_after_a_whole_sync_straight_after_the_stop(four, rekordbox, unread, stop, tidal):
    """R-3118. The first is the card's: both sides ended 4, 3, 1, 2 once it read."""
    _stops_over(four, stop, unread=unread, rekordbox=rekordbox)
    four.puts("2", "4", "3", "1")
    _on_tidal(four, tidal)
    assert "where the account lists it" in _gate(four)
    exited(sync())
    _stands(four, tidal, tidal)
    exited(sync())
    _stands(four, tidal, tidal)
    _reads(four)
    exited(sync())
    _settled_as(four, *tidal)


@WROTE
def test_a_place_rekordbox_gave_it_before_the_stop_is_kept_by_the_whole_sync_straight_after(four, rekordbox):
    _stops_over(four, "2431", rekordbox=rekordbox)
    _on_tidal(four, "1342")
    for _ in range(2):
        exited(sync())
        _stands(four, "3421", "1342")
    _reads(four)
    exited(sync())
    _settled_as(four, *"3421")


def test_a_place_owed_before_the_sync_that_stopped_is_kept_by_the_whole_sync_straight_after(four):
    _reads(four, "1")
    four.puts("2", "3", "4", "1")
    exited(sync())
    _stops_over(four, "3241")
    _on_tidal(four, "1243")
    exited(sync())
    _stands(four, "2431", "1243")


def test_a_record_from_before_what_is_owed_was_kept_places_no_row_straight_after_the_stop(four):
    _stops_over(four, "1243")
    _forgets_what_is_owed(four)
    four.puts("2", "4", "3", "1")
    _on_tidal(four, "1432")
    exited(sync())
    _stands(four, "4321", "1432")


def test_a_list_served_short_straight_after_the_stop_places_no_row_and_the_next_does(four):
    _stops_over(four, "1243")
    four.puts("2", "4", "3", "1")
    _on_tidal(four, "1432")
    _short_of(four, "2", skips_rekordbox=False)
    assert "".join(four.held) == "2431" and _owed(four) == ""
    exited(sync())
    _stands(four, "1432", "1432")


def test_a_stop_that_sent_moves_places_no_row_at_the_whole_sync_straight_after(four):
    """Tidal's place for it may be one those half done moves alone gave it."""
    _reads(four, "1")
    four.puts("1", "2", "4", "3")
    four.stopped_by(lands=True, rekordbox="skip", move=1)
    four.right()
    for order, readings in (("1324", 3), ("1432", 2)):
        _on_tidal(four, order)
        for _ in range(readings):
            gated(rekordbox="skip", account="skip")
    four.puts("2", "4", "3", "1")
    exited(sync())
    _stands(four, "4321", "1432")


@pytest.mark.parametrize("last", ("1", ""))
def test_an_order_made_in_rekordbox_after_the_sync_that_passed_the_stop_leads(four, last):
    _stops_over(four, "1243")
    four.puts("2", "4", "3", "1")
    _on_tidal(four, "1432")
    _skipping("rekordbox")
    four.puts("3", "4", "2", "1")
    _reads(four, *last)
    exited(sync())
    assert "".join(four.held) == "3421"
    _reads(four)
    exited(sync())
    _settled_as(four, *"3421")


@pytest.mark.parametrize("first, owed, ends", (("2431", "1", "2431"), ("1432", "", "1243")))
def test_what_is_owed_is_said_past_a_second_stop(four, first, owed, ends):
    """Each stop is passed by a sync that skipped rekordbox, and the second kept what the first left owed."""
    _stops_over(four, first)
    _on_tidal(four, "1342")
    _skipping("rekordbox")
    assert _owed(four) == owed
    four.puts(*("3241" if owed else "1324"))
    _stops_before_a_move(four)
    _on_tidal(four, "1243")
    _skipping("rekordbox")
    assert _owed(four) == owed
    exited(sync())
    _stands(four, ends, "1243")


def test_a_list_served_short_after_the_stop_was_passed_keeps_whose_place_it_is(four):
    _stops_over(four, "1243")
    four.puts("2", "4", "3", "1")
    _on_tidal(four, "1432")
    _skipping("rekordbox")
    _short_of(four, "2", skips_rekordbox=True)
    assert _owed(four) == ""
    exited(sync())
    _stands(four, "1432", "1432")


def test_a_track_not_listed_as_the_stop_is_passed_is_owed_no_place_the_stop_knew_it_was_not(four):
    _stops_over(four, "1243")
    _on_tidal(four, "1432")
    _short_of(four, "1", skips_rekordbox=True)
    assert "1" not in _owed(four)
    exited(sync())
    _stands(four, "1432", "1432")


@pytest.mark.parametrize("later, owed, ends", (("2143", None, "2431"), ("1432", ("1",), "4321")))
def test_the_moves_a_second_stop_sent_are_asked_of_though_the_first_sent_none(four, later, owed, ends):
    """The first wrote rekordbox, so it is the one still read, and the last is the one that put 2 before 1."""
    _stops_over(four, "1243", rekordbox="apply")
    _on_tidal(four, "1342")
    _skipping("rekordbox")
    assert _owed(four) == ""
    four.puts("4", "2", "3", "1")
    four.stopped_by(lands=True, rekordbox="skip", move=1)
    four.right()
    assert four.provider.members == ["t2", "t1", "t3", "t4"]
    for order, readings in (("1324", 3), (later, 2)):
        _on_tidal(four, order)
        for _ in range(readings):
            gated(rekordbox="skip", account="skip")
    _skipping("rekordbox")
    kept = four.pair().order_left
    assert not kept.finishing and kept.owed == owed
    exited(sync())
    # Rekordbox had 1 last before that stop, so its place is kept either way.
    _stands(four, ends, later)


def test_a_pair_released_after_a_stop_and_paired_again_takes_tidals_later_order(four):
    """Its first sync passes the stop with nothing kept of the pair that stopped."""
    _stops_over(four, "1243")
    store = pairs.PairStore(four.world.cfg)
    rekordbox_id = four.pair().rekordbox_id
    assert store.release(four.account_id, rekordbox_id, side=pairs.REKORDBOX_SIDE)
    assert store.get(four.account_id) is None
    _on_tidal(four, "1432")
    exited(sync(["sync", "pair", four.account_id, "--rekordbox", rekordbox_id]))
    assert four.provider.members == ["t1", "t4", "t3", "t2"]
    assert [one for one in four.held if one != "1"] == ["4", "3", "2"]


def test_a_row_that_keeps_its_place_beside_one_that_follows_goes_where_it_does_with_no_stop(four):
    """R-3080: rekordbox has 3 between 1 and 2, and Tidal has 2 before 1 since, so 3 has no place and is named."""
    _stops_over(four, "2134", unread="3")
    _on_tidal(four, "4123")
    _skipping("rekordbox")
    four.puts("1", "3", "2", "4")
    _skipping("rekordbox")
    _reads(four, "3", "4")
    _on_tidal(four, "2143")
    gate = _gate(four)
    assert UNPLACED in gate and "Title t3" in gate and "Title t4" not in gate
    exited(sync())
    _stands(four, "2134", "2143")


def test_one_the_service_brought_back_last_moves_no_row_past_a_passed_stop(four):
    """R-3072: nobody moved 2, which Tidal withdrew and lists again last."""
    _withdrawn(four, "2")
    _back(four, "1342", "2")
    four.puts("4", "2", "3", "1")
    _skipping("rekordbox")
    four.puts("1", "2", "3", "4")
    _stops_before_a_move(four)
    _on_tidal(four, "1342")
    _skipping("rekordbox")
    exited(sync())
    _stands(four, "1234", "1342")


@pytest.mark.parametrize(
    "back, skipped, over, tidal",
    (("1342", "4231", "1234", "1342"), ("2413", "1234", "2143", "1342")),
)
def test_one_the_service_brought_back_goes_where_tidals_later_order_has_it(four, back, skipped, over, tidal):
    """Tidal was reordered since the stop, so where it stands is no longer where the service put it."""
    _withdrawn(four, "2")
    _back(four, back, "2")
    four.puts(*skipped)
    _skipping("rekordbox")
    four.puts(*over)
    _stops_before_a_move(four)
    _on_tidal(four, tidal)
    exited(sync())
    _stands(four, tidal, tidal)
    _reads(four)
    exited(sync())
    _settled_as(four, *tidal)


@pytest.mark.parametrize("tidal, ends", (("51342", "51234"), ("15342", "12534")))
def test_one_the_service_brought_back_last_stays_where_only_the_stops_own_add_was_moved(four, tidal, ends):
    """As with no stop (R-3072): nobody is known to have put 2 last, and 5 goes where Tidal has it.

    Were every track read, both sides would end in Tidal's order.
    """
    _withdrawn(four, "2")
    _back(four, "1342", "2")
    four.puts("1", "2", "4", "3", "5", add=("5",))
    _stops_before_a_move(four)
    assert "".join(one[1:] for one in four.provider.members) == "13425"
    _on_tidal(four, tidal)
    exited(sync())
    _stands(four, ends, tidal)


def test_a_row_moved_since_the_stop_of_one_the_service_brought_back_last_keeps_that_place(four):
    """R-3072: 1 was moved in rekordbox alone, so Tidal's end of the list is no place anybody gave it."""
    _withdrawn(four, "1")
    _back(four, "2341", "1")
    four.puts("3", "2", "5", "4", "1", add=("5",))
    _stops_before_a_move(four)
    four.puts("2", "3", "1", "4", "5")
    _on_tidal(four, "52341")
    exited(sync())
    _stands(four, "52314", "52341")


def _five_stop_over(pair, order: str, *, unread: str) -> None:
    """A fifth track on both sides, then as :func:`_stops_over`: of two that do not read, three others do."""
    pair.puts(*"12345", add=("5",))
    exited(sync())
    _stands(pair, "12345", "12345")
    _reads(pair, *unread)
    pair.puts(*order)
    _stops_before_a_move(pair)


def test_two_that_do_not_read_each_go_where_tidal_lists_them_straight_after_the_stop(four):
    _five_stop_over(four, "13245", unread="14")
    _on_tidal(four, "45213")
    exited(sync())
    _stands(four, "45213", "45213")
    _reads(four)
    exited(sync())
    _settled_as(four, *"45213")


def test_a_row_that_keeps_its_place_beside_one_that_follows_is_named_straight_after_the_stop(four):
    """R-3080: 3 is owed rekordbox's place between 4 and 2, which changed sides since, while 1 follows Tidal."""
    _five_stop_over(four, "14325", unread="13")
    _on_tidal(four, "52413")
    gate = _gate(four)
    assert UNPLACED in gate and "Title t3" in gate and "Title t1" not in gate


def _stops(pair, *argv: str, **said) -> str:
    """The run that stopped before its first move, a gated sync or this command."""
    with pair.monkeypatch.context() as dropped:
        dropped.setattr(tidal_account.TidalAccount, "order_tracks", _drops)
        return failed(drive([*argv]) if argv else gated(**said))["run_id"]


@pytest.mark.parametrize("skipped", ("rekordbox", "account"))
def test_a_continue_that_stops_again_is_judged_by_its_own_leader_not_by_a_sync_between(four, skipped):
    """Tidal's order led the stop, and rekordbox's the last of two syncs before it was continued."""
    four.puts(*"12345", add=("5",))
    exited(sync())
    _reads(four, "1")
    _on_tidal(four, "12435")
    four.puts(*"612345", add=("6",))
    run = _stops(four, rekordbox="skip")
    began, rows = [one[1:] for one in four.provider.members], list(four.held)
    _on_tidal(four, "134256")
    _skipping("rekordbox")
    four.puts(*"234156")
    _skipping(skipped)
    four.puts(*rows)
    _on_tidal(four, "".join(began))
    _stops(four, "--run", run, *VERB)
    assert four.pair().order_left.leader == pair_merge.REKORDBOX
    _on_tidal(four, "421356")
    exited(sync())
    _stands(four, "421356", "421356")
    _reads(four)
    exited(sync())
    _settled_as(four, *"421356")


def test_a_continue_that_stops_again_places_the_row_where_rekordbox_led_it(four):
    """As above the other way: Tidal's order led the sync before the continue."""
    _reads(four, "1")
    four.puts("1", "2", "4", "3")
    run = _stops(four, rekordbox="skip")
    _on_tidal(four, "3124")
    _skipping("rekordbox")
    _on_tidal(four, "1234")
    _stops(four, "--run", run, *VERB)
    assert four.pair().order_left.leader == pair_merge.ACCOUNT
    _on_tidal(four, "4213")
    exited(sync())
    _stands(four, "4213", "4213")
    _reads(four)
    exited(sync())
    _settled_as(four, *"4213")


@WROTE
@pytest.mark.parametrize("between", (False, True))
def test_a_row_a_skipped_sync_added_last_past_a_passed_stop_stays_before_it(four, rekordbox, between):
    """R-3081, with the stopped write still on record: both sides ended 4, 3, 2, 1, 6."""
    _stops_over(four, "1243", rekordbox=rekordbox)
    _on_tidal(four, "4321")
    if between:
        four.puts("4", "3", "2", "1")
        _skipping("account")
    four.puts("4", "3", "2", "6", "1", add=("6",))
    _skipping("rekordbox")
    assert _owed(four) == "6"
    exited(sync())
    _stands(four, "43261", "43261")
    _reads(four)
    exited(sync())
    _settled_as(four, *"43261")


def test_a_row_a_skipped_sync_added_before_one_the_service_brought_back_last_moves_nothing_on_tidal(four):
    """R-3081 with R-3072: rekordbox's place stands for that one until it reads, so the row is behind nothing."""
    _withdrawn(four, "4")
    exited(sync())
    _back(four, "1234", "4")
    four.puts("1", "2", "3", "6", "4", add=("6",))
    _skipping("rekordbox")
    assert BEHIND not in _said(exited(sync()))
    _stands(four, "12364", "12346")
    _reads(four)
    exited(sync())
    _settled_as(four, *"12364")


def _tries_again(pair, *ways: str) -> None:
    """Syncs that finish the stopped order, each stopped again before a move or a side of it skipped."""
    for way in ways:
        pair.right()
        _stops_before_a_move(pair) if way == "stops" else _skipping(way)


AGAIN = pytest.mark.parametrize(
    "tried", (("stops",), ("rekordbox",), ("account",), ("stops", "stops"), ("stops", "rekordbox"), ("account", "stops"))
)


@WROTE
@AGAIN
@pytest.mark.parametrize("skipped", ("rekordbox", "account"))
def test_tidals_place_stands_though_the_stopped_order_was_tried_again(four, rekordbox, tried, skipped):
    """R-3117. The first two are the card's: both sides ended 4, 3, 1, 2."""
    _stops_over(four, "1243", rekordbox=rekordbox)
    _tries_again(four, *tried)
    four.puts("2", "4", "3", "1")
    _on_tidal(four, "1432")
    _skipping(skipped)
    assert _owed(four) == ""
    exited(sync())
    _stands(four, "1432", "1432")
    _reads(four)
    exited(sync())
    _settled_as(four, *"1432")


@WROTE
@AGAIN
def test_a_place_rekordbox_gave_it_before_the_first_stop_is_still_owed_after_another_try(four, rekordbox, tried):
    """R-3117. Tidal never took it, whatever became of the order of the others."""
    _stops_over(four, "2431", rekordbox=rekordbox)
    _tries_again(four, *tried)
    _on_tidal(four, "1342")
    _skipping("rekordbox")
    assert _owed(four) == "1"
    exited(sync())
    _stands(four, "3421", "1342")
    _reads(four)
    exited(sync())
    _settled_as(four, *"3421")


def _between(pair, *orders: tuple[str, int]) -> None:
    """Tidal stands in each of these for this many commands that wrote nothing."""
    for order, readings in orders:
        _on_tidal(pair, order)
        for _ in range(readings):
            gated(rekordbox="skip", account="skip")


def test_a_try_beside_moves_already_sent_leaves_it_not_known(four):
    """The place they left 1 in is nobody's, and what the second stop kept does not say."""
    _reads(four, "1")
    four.puts("1", "4", "3", "2")
    four.stopped_by(lands=True, rekordbox="skip", move=1)
    assert four.provider.members == ["t3", "t1", "t2", "t4"]
    _between(four, ("3124", 3))
    _stops_before_a_move(four)
    assert four.pair().order_left.owed is None
    _between(four, ("1324", 3), ("1423", 2))
    four.puts("2", "4", "3", "1")
    _skipping("rekordbox")
    kept = four.pair().order_left
    assert not kept.finishing and kept.owed is None
    exited(sync())
    _stands(four, "4231", "1423")


def test_a_try_that_sent_the_moves_itself_says_whose_place_it_is(four):
    """R-3116 past R-3117's second stop: the one move sent put 3 before 1, and a person has put 1 back before 3."""
    _stops_over(four, "1432")
    four.right()
    four.stopped_by(lands=True, rekordbox="skip", move=1)
    assert four.provider.members == ["t3", "t1", "t2", "t4"]
    _between(four, ("1324", 3), ("1423", 2))
    four.puts("2", "4", "3", "1")
    _skipping("rekordbox")
    kept = four.pair().order_left
    assert not kept.finishing and kept.owed == ()
    exited(sync())
    _stands(four, "1423", "1423")
    _reads(four)
    exited(sync())
    _settled_as(four, *"1423")


@pytest.mark.parametrize("tries", (1, 2))
def test_a_stop_continued_by_its_run_says_what_is_owed(four, tries):
    """The first as before; the second finishes the first's order."""
    _reads(four, "1")
    four.puts("1", "4", "3", "2")
    with four.monkeypatch.context() as dropped:
        dropped.setattr(tidal_account.TidalAccount, "order_tracks", _drops)
        runs = [failed(gated(rekordbox="skip"))["run_id"] for _ in range(tries)]
    four.right()
    exited(drive(["--run", runs[-1], "sync", "pair"]))
    assert "".join(four.held) == "1432" and four.provider.members == ["t1", "t4", "t3", "t2"]
    assert _owed(four) == ""
    four.puts("2", "4", "3", "1")
    _on_tidal(four, "1234")
    _skipping("rekordbox")
    exited(sync())
    _stands(four, "1234", "1234")


def test_a_try_over_a_record_from_before_what_is_owed_was_kept_leaves_it_not_known(four):
    _stops_over(four, "1243")
    _forgets_what_is_owed(four)
    _tries_again(four, "stops", "rekordbox")
    assert four.pair().order_left.owed is None
    four.puts("2", "4", "3", "1")
    _on_tidal(four, "1432")
    _skipping("rekordbox")
    exited(sync())
    _stands(four, "4321", "1432")


@AGAIN
def test_a_place_tidal_gave_it_before_a_stop_its_order_led_is_owed_nothing(four, tried):
    _reads(four, "1")
    four.puts("2", "1", "4", "3", "5", add=("5",))
    _on_tidal(four, "1432")
    _stops_before_a_move(four)
    _tries_again(four, *tried)
    assert "1" not in _owed(four)
    _on_tidal(four, "13425")
    _skipping("rekordbox")
    exited(sync())
    _stands(four, "13425", "13425")


@pytest.mark.parametrize("order, tidal, ends", (("1243", "1432", "1432"), ("2431", "1342", "3421")))
def test_a_try_served_short_of_it_owes_every_row_as_one_with_no_stop_does(four, order, tidal, ends):
    """The list left 1 out, so the order is still owed, and where 1 stands is a guess."""
    _stops_over(four, order)
    _short_of(four, "1", skips_rekordbox=True)
    assert _owed(four) == order
    _on_tidal(four, tidal)
    _skipping("rekordbox")
    exited(sync())
    _stands(four, ends, tidal)


@pytest.mark.parametrize("unread", "124")
def test_finishing_the_stopped_order_moves_no_row_by_what_it_says_is_owed(four, unread):
    """Tidal had 3421 before the stop, and rekordbox's own later order, with a new track first, is the one owed."""
    _reads(four, unread)
    _on_tidal(four, "3421")
    four.puts(*"53214", add=("5",))
    _stops_before_a_move(four, rekordbox="apply")
    four.right()
    _skipping("account")
    four.right()
    exited(sync())
    _stands(four, "53421", "53421")


def test_finishing_the_stopped_order_leaves_a_row_no_sync_linked_where_that_order_has_it(four):
    """5 is new on both sides and does not read, and 6 new in rekordbox, which the stopped order puts behind 5."""
    _reads(four, "5")
    four.puts(*"123564", add=("5", "6"))
    four.provider.members[:] = ["t5", "t4", "t3", "t2", "t1"]
    _stops_before_a_move(four, rekordbox="apply")
    assert "".join(four.held) == "564321" and four.provider.members == [f"t{one}" for one in "543216"]
    four.right()
    exited(sync())
    _stands(four, "564321", "564321")
