"""R-3143: an old list lacking a track added since, in the rest of the order a stop was moving Tidal to, is not its landing. D1 applies."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from cratekit.sync import pair_cli, pair_plan, pair_stopped
from tests._sync_builders import exited
from tests.test_rebuild import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_rebuild import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_rebuild import cfg as cfg  # noqa: PLC0414
from tests.test_rebuild import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_rebuild import library as library  # noqa: PLC0414
from tests.test_sync_pair_discover import db as db  # noqa: PLC0414
from tests.test_sync_pair_discover import sync
from tests.test_sync_pair_discover import world as world  # noqa: PLC0414
from tests.test_sync_pair_failed_add_request import _settled_as
from tests.test_sync_pair_order_after_stop import (
    _codes,
    _hours_on,
    _served,
    _synced_as,
    _tidal,
    _twice,
)
from tests.test_sync_pair_order_since import _on_tidal, _served_short
from tests.test_sync_pair_order_since import four as four  # noqa: PLC0414
from tests.test_sync_pair_two_stops import Twice
from tests.test_sync_pair_two_stops import pair as pair  # noqa: PLC0414


def _stopped_with_five(pair: Twice, *, before: bool = False, move: int = 1, rekordbox: str = "apply") -> str:
    """Synced as 4, 3, 2, 1, then as 1, 2, 3, 4, 5 put behind by a sync of its own where ``before``, and
    the sync stopped among its moves to 5, 4, 3, 2, 1. Its run."""
    _synced_as(pair, "4321", "1234")
    if before:
        pair.puts(*"12345", add=("5",))
        _twice(pair)
        assert _tidal(pair) == "12345" == "".join(pair.held)
        pair.puts(*"54321")
    else:
        pair.puts(*"54321", add=("5",))
    return pair.stopped_by(lands=True, move=move, rekordbox=rekordbox)


def _waits(pair: Twice, listed: str, *, whole: bool = True) -> None:
    """One sync served ``listed`` leaves the pair out, nothing recorded and nothing written to either side."""
    base, synced, held, there, moves = pair.base(), pair.pair().synced, list(pair.held), _tidal(pair), len(pair.provider.moves)
    assert pair_cli.LEFT_OUT in _codes(_served(pair, listed, whole=whole))
    assert (pair.base(), pair.pair().synced, pair.held, _tidal(pair)) == (base, synced, held, there)
    assert len(pair.provider.moves) == moves


@pytest.mark.parametrize("rekordbox", ("apply", "skip"))
@pytest.mark.parametrize("whole", (True, False), ids=("at-every-offset", "from-its-start"))
@pytest.mark.parametrize("move, half", ((1, "21345"), (3, "43215")))
@pytest.mark.parametrize("before", (False, True), ids=("added-by-the-stop", "added-by-a-sync"))
def test_an_old_list_without_the_track_added_since_is_not_recorded(four, before, move, half, whole, rekordbox):
    """The card: both sides ended in the half done order, 5 going out of rekordbox on the way."""
    _stopped_with_five(four, before=before, move=move, rekordbox=rekordbox)
    assert _tidal(four) == half and four.held == list("54321")
    _waits(four, "4321", whole=whole)
    _twice(four)
    _settled_as(four, *"54321")


@pytest.mark.parametrize("before", (False, True), ids=("added-by-the-stop", "added-by-a-sync"))
def test_an_order_that_landed_in_full_is_finished_as_soon_as_tidal_lists_the_track(four, before):
    """A list holding the track is from after the order Tidal stood in without it."""
    _stopped_with_five(four, before=before, move=4)
    assert _tidal(four) == "54321"
    _waits(four, "4321")
    if before:
        exited(sync())  # Tidal has stood in no order of all five that the moves leave.
    exited(sync())
    _settled_as(four, *"54321")


def test_an_order_tidal_is_not_known_to_have_stood_in_without_the_track_is_finished_at_once(four):
    """None can be served before every move landed, so the track is only not listed yet."""
    four.puts(*"54321", add=("5",))
    four.stopped_by(lands=True, move=4)
    assert _tidal(four) == "54321"
    assert pair_cli.LEFT_OUT not in _codes(_served(four, "4321", whole=True))
    assert list(four.base()) == ["t4", "t3", "t2", "t1"]
    _twice(four)
    _settled_as(four, *"54321")


@pytest.mark.parametrize("hours, waits", ((5.9, True), (6.1, False)))
def test_it_waits_for_six_hours_from_the_last_move_sent(four, hours, waits):
    """Past them it is taken for the landing, as before."""
    _stopped_with_five(four, move=4)
    _hours_on(four, hours)
    assert (pair_cli.LEFT_OUT in _codes(_served(four, "4321", whole=True))) is waits
    assert (list(four.base()) == ["t4", "t3", "t2", "t1"]) is not waits


def test_a_list_lacking_only_one_of_two_added_since_is_no_old_one(four):
    """Tidal never held 5 without 6: both came with that order, so a list showing 5 is from after it."""
    _synced_as(four, "4321", "1234")
    four.puts(*"654321", add=("5", "6"))
    four.stopped_by(lands=True, move=5)
    assert _tidal(four) == "654321"
    assert pair_cli.LEFT_OUT not in _codes(_served(four, "54321", whole=True))


def test_a_list_lacking_a_track_tidal_then_held_beside_it_is_no_old_one(four):
    """Without 5, and without 2, which it held in that order then: taken off there since."""
    _stopped_with_five(four, move=4)
    assert pair_cli.LEFT_OUT not in _codes(_served(four, "431", whole=True))


def test_with_a_track_the_stop_took_off_too_a_list_from_before_it_is_not_recorded(four):
    """That list holds 1 still and lacks 5."""
    _synced_as(four, "4321", "1234")
    four.takes_off("rekordbox", "1")
    four.puts(*"5432", add=("5",))
    four.stopped_by(lands=True, move=1)
    half = _tidal(four)
    assert sorted(half) == list("2345") and half != "5432"
    _waits(four, "4321")
    _twice(four)
    _settled_as(four, *"5432")


def test_a_list_from_before_each_of_two_syncs_added_a_track_is_not_recorded(four):
    """Tidal stood as 4, 3, 2, 1 without 5 and 6, then as 5, 4, 3, 2, 1 without 6."""
    _synced_as(four, "4321")
    four.puts(*"54321", add=("5",))
    _twice(four)
    _synced_as(four, "12345")
    four.puts(*"654321", add=("6",))
    four.stopped_by(lands=True, move=1)
    assert _tidal(four) not in ("654321", "123456")
    _waits(four, "4321")
    _waits(four, "54321")
    _twice(four)
    _settled_as(four, *"654321")


def test_a_track_put_between_two_others_is_not_dropped_over_a_list_from_before_it(four):
    """Tidal's half done order is in where 5 stands alone: both sides ended as 5, 1, 2, 3, 4."""
    _synced_as(four, "1234")
    four.puts(*"12534", add=("5",))
    four.stopped_by(lands=True, move=1)
    assert _tidal(four) == "51234"
    _waits(four, "1234")
    _twice(four)
    _settled_as(four, *"12534")


def test_an_order_only_the_stops_own_plan_read_is_one_tidal_stood_in(four):
    """4, 3, 2, 1 was made on Tidal since the snapshot, and both sides ended as 5, 4, 3, 2, 1."""
    four.puts(*"43521", add=("5",))
    _on_tidal(four, "4321")
    four.stopped_by(lands=True, move=1)
    assert _tidal(four) == "54321"
    _waits(four, "4321")
    _twice(four)
    _settled_as(four, *"43521")


def test_a_track_taken_off_tidal_after_the_stop_leaves_rekordbox_once_a_second_reading_agrees(four):
    """The list is the same as one from before the track was added, so the first is not taken."""
    _stopped_with_five(four, move=4)
    four.takes_off("account", "5")
    _waits(four, "4321")
    exited(sync())
    _settled_as(four, *"4321")


@pytest.mark.parametrize("before", (False, True), ids=("added-by-the-stop", "added-by-a-sync"))
@pytest.mark.parametrize("move", (1, 4))
@pytest.mark.parametrize("last", ("43521", "45321"))
def test_the_added_track_moved_on_tidal_after_a_list_without_it_was_read_leads(four, before, move, last):
    """The review: 5 is not in the list kept, so its move alone read as none and the stopped order was sent over it."""
    _stopped_with_five(four, before=before, move=move)
    _waits(four, "4321")
    _on_tidal(four, last)
    for _ in range(4):
        four.right()
        exited(sync())
    _settled_as(four, *last)


@pytest.mark.parametrize("place, last", ((3, "43251"), (1, "45321")))
def test_the_added_track_taken_off_tidal_and_put_back_elsewhere_leads(four, place, last):
    """With no old list at all: the wait is over the list its taking off left."""
    _stopped_with_five(four, move=4)
    four.takes_off("account", "5")
    four.right()
    exited(sync())
    four.provider.members.insert(place, "t5")
    assert _tidal(four) == last
    for _ in range(4):
        four.right()
        exited(sync())
    _settled_as(four, *last)


@pytest.mark.parametrize("short", (True, False))
def test_a_list_served_short_is_no_order_tidal_stood_in(four, monkeypatch, short):
    """It lacks a track Tidal holds, so one like it says nothing of when it is from."""
    four.right()
    if short:
        _served_short(four, "hidden", "2")
    read = []
    real = pair_plan._ways_gone
    monkeypatch.setattr(pair_plan, "_ways_gone", lambda held, write, reading: read.append(reading) or real(held, write, reading))
    sync()
    assert read and set(read) == {() if short else ("t1", "t2", "t3", "t4")}


def test_a_row_put_in_rekordbox_anew_does_not_let_a_half_done_order_through(four):
    """Those moves move the others too, so a list without 5 may still be hiding where they stand."""
    _stopped_with_five(four)
    four.takes_off("rekordbox", "5")
    four.puts(*"54321", add=("5",))
    _waits(four, "4321")
    _twice(four)
    _settled_as(four, *"54321")


def test_a_row_taken_off_and_put_back_where_the_others_did_not_move_is_as_before():
    """Taken off both sides since, a list without it is what that left; one not taken off is not known so."""
    write = _write(start="12345", end="12534", short=("1234",))
    assert pair_stopped.may_be_from_before(write, tuple("1234"))
    assert not pair_stopped.may_be_from_before(write, tuple("1234"), {"5"})
    assert pair_stopped.may_be_from_before(write, tuple("1234"), {"4"})
    two = _write(start="123456", end="126534", short=("1234",))
    assert pair_stopped.may_be_from_before(two, tuple("1234"), {"5"}), "6 was not"


def _write(*, start: str, end: str, short: tuple[str, ...], landed: int = 0) -> SimpleNamespace:
    return SimpleNamespace(
        start=tuple(start), target=tuple(end), end=tuple(end), landed=landed, stood=(), stood_short=tuple(map(tuple, short))
    )


def test_what_a_list_lacks_is_what_tidal_lacked_then_and_it_shows_nothing_more():
    write = _write(start="12345", end="54321", short=("43217",))
    says = {listed: pair_stopped.may_be_from_before(write, tuple(listed)) for listed in ("4321", "43217", "43218", "431", "1234")}
    assert says == {"4321": True, "43217": True, "43218": False, "431": False, "1234": False}
    landed = _write(start="12345", end="54321", short=("4321",), landed=4)
    assert not pair_stopped.may_be_from_before(landed, tuple("4321")), "every move was accepted"


def test_each_rest_of_the_order_tidal_stood_in_is_kept_apart():
    """The whole of it is R-3085's to say, and one it never stood in is not said."""
    ways = [(tuple(a), tuple(b)) for a, b in (("1234", "4321"), ("43217", "43217"), ("654321", "654321"), ("54321", "54321"), ("5123", "5123"), ("78", "78"), ("", ""))]
    assert pair_stopped.stood_short(ways, tuple("654321")) == (tuple("12347"), tuple("54321"))


def test_a_record_that_does_not_say_or_does_not_read_is_judged_as_before():
    for said in (None, "4321", 4, [4], [[]], [["t4", 3]], {}):
        assert pair_stopped._short_lists(said) == ()
    assert pair_stopped._short_lists([["t4", "t3"], 7]) == (("t4", "t3"),)
