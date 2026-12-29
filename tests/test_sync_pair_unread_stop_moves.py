"""R-3116: a skipped sync past a stop that sent moves tells a person's place from one those moves gave. D1 applies."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from cratekit.sync import pair_stopped
from tests._sync_builders import exited
from tests.test_rebuild import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_rebuild import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_rebuild import cfg as cfg  # noqa: PLC0414
from tests.test_rebuild import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_rebuild import library as library  # noqa: PLC0414
from tests.test_sync_pair import sync as gated
from tests.test_sync_pair_discover import db as db  # noqa: PLC0414
from tests.test_sync_pair_discover import isrc, sync
from tests.test_sync_pair_discover import world as world  # noqa: PLC0414
from tests.test_sync_pair_failed_add_request import _settled_as
from tests.test_sync_pair_order_since import _on_tidal, _skipping, _stops_before_a_move
from tests.test_sync_pair_order_since import four as four  # noqa: PLC0414
from tests.test_sync_pair_two_stops import pair as pair  # noqa: PLC0414
from tests.test_sync_pair_unread_first import _same_isrc, _swapped
from tests.test_sync_pair_unread_place import _owed, _reads, _short_of, _stands, _stopped


def _stops_among(pair, order: str, *, unread: str = "1", move: int = 1, lands: bool = True, rekordbox: str = "skip") -> None:
    """These tracks do not read, rekordbox is put in ``order``, and the sync that owes it to Tidal stops at this move."""
    _reads(pair, *unread)
    pair.puts(*order)
    pair.stopped_by(lands=lands, rekordbox=rekordbox, move=move)
    pair.right()


def _reordered_since(pair, *orders: str) -> None:
    """A person puts Tidal in each, read until it settles: the first is one the moves cannot have left."""
    for order, readings in zip(orders, (3, 2), strict=True):
        _on_tidal(pair, order)
        for _ in range(readings):
            gated(rekordbox="skip", account="skip")


def _tidal(pair) -> str:
    return "".join(one[1:] for one in pair.provider.members)


WROTE = pytest.mark.parametrize("rekordbox", ("skip", "apply"))


@WROTE
@pytest.mark.parametrize("again", ((), ("rekordbox",), ("account",)))
@pytest.mark.parametrize("skipped", ("rekordbox", "account"))
def test_tidals_place_stands_after_a_skipped_sync_past_a_stop_that_sent_moves(four, rekordbox, skipped, again):
    """The first is the card's: without the rule rekordbox ends 4, 3, 2, 1, and Tidal too once 1 reads."""
    _stops_among(four, "1243", rekordbox=rekordbox)
    assert _tidal(four) == "4123"
    _reordered_since(four, "1324", "1432")
    four.puts("2", "4", "3", "1")
    _skipping(skipped)
    assert _owed(four) == ""
    for side in again:
        _skipping(side)
    exited(sync())
    _stands(four, "1432", "1432")
    _reads(four)
    exited(sync())
    _settled_as(four, *"1432")


@pytest.mark.parametrize("move, lands", ((1, False), (2, True), (3, False), (3, True)))
def test_it_stands_however_far_the_moves_went(four, move, lands):
    """At the third every move landed, and Tidal stood in the order asked."""
    _stops_among(four, "1243", move=move, lands=lands)
    _reordered_since(four, "1324", "1432")
    four.puts("2", "4", "3", "1")
    _skipping("rekordbox")
    exited(sync())
    _stands(four, "1432", "1432")


def test_a_track_a_person_moved_itself_stands_though_a_move_had_carried_it_past_one(four):
    """The move put 4 before 1, and a person then put 1 last: 4 is before it still, but no move of 4 did that."""
    _stops_among(four, "1243")
    _reordered_since(four, "1324", "4231")
    four.puts("1", "3", "2", "4")
    _skipping("rekordbox")
    assert _owed(four) == ""
    exited(sync())
    _stands(four, "4231", "4231")
    _reads(four)
    exited(sync())
    _settled_as(four, *"4231")


@pytest.mark.parametrize(
    "move, order, ends",
    (
        # 1 is behind 4, where the first move left it, and a person moved the others.
        (1, "4132", "4321"),
        (3, "4132", "4321"),
        # Behind 4 and 2: whether 1 was moved or 2 was, the orders do not say.
        (1, "4213", "4231"),
        # Behind 3 and 4, and either may be what a person moved.
        (1, "3412", "3421"),
    ),
)
def test_a_place_the_moves_may_have_given_it_is_judged_as_it_was(four, move, order, ends):
    _stops_among(four, "1243", move=move)
    _reordered_since(four, "1324", order)
    four.puts("2", "4", "3", "1")
    _skipping("rekordbox")
    kept = four.pair().order_left
    assert not kept.finishing and kept.owed is None
    exited(sync())
    _stands(four, ends, order)


@pytest.mark.parametrize("move, left", ((1, "4123"), (3, "1243")))
def test_tidal_left_where_the_moves_left_it_gives_no_row_a_place(four, move, left):
    """Half done or whole: nobody touched Tidal, and rekordbox's order made since is what both sides take."""
    _stops_among(four, "1243", move=move)
    assert _tidal(four) == left
    four.puts("2", "4", "3", "1")
    _skipping("rekordbox")
    assert "".join(four.held) == "2431"
    exited(sync())
    _reads(four)
    exited(sync())
    exited(sync())
    _settled_as(four, *"2431")


def test_a_sync_that_finishes_such_a_stops_order_still_says_nothing(four):
    """1 alone put back before 4, which no move explains, and the order of the rest is still owed: as before."""
    _stops_among(four, "1243")
    _on_tidal(four, "1423")
    for _ in range(3):
        gated(rekordbox="skip", account="skip")
    _skipping("rekordbox")
    kept = four.pair().order_left
    assert kept.finishing and kept.owed is None


def test_one_such_track_the_moves_may_have_placed_leaves_every_one_as_it_was(four):
    """2 is before 4, where no move left it, but whether 1 is behind 4 by a person or a move is not said."""
    _stops_among(four, "1243", unread="12")
    _reordered_since(four, "1324", "2431")
    four.puts("1", "3", "2", "4")
    _skipping("rekordbox")
    kept = four.pair().order_left
    assert not kept.finishing and kept.owed is None


def test_a_track_the_moves_knew_and_tidal_does_not_list_leaves_it_as_it_was(four):
    """Where it stands is not known, so neither is whether those moves put it there."""
    _stops_among(four, "1243")
    _reordered_since(four, "1324", "1432")
    four.puts("2", "4", "3", "1")
    # The first reading after the others in another order is waited on, and the second agrees.
    for _ in range(2):
        _short_of(four, "1", skips_rekordbox=True)
    kept = four.pair().order_left
    assert kept.account == ("t1", "t4", "t3", "t2") and kept.owed is None


@pytest.mark.parametrize("back", ("4132", "4321"))
def test_a_track_tidal_withdrew_as_the_stop_is_passed_takes_no_place_once_it_is_back(four, back):
    """The list is whole, and the row is still there: where Tidal had the track is not known."""
    _stops_among(four, "1243")
    _reordered_since(four, "1324", "1432")
    four.world.account.withdrawn.add("t1")
    four.provider.members.remove("t1")
    for _ in range(2):
        gated(rekordbox="skip", account="skip")
    _skipping("account")
    kept = four.pair().order_left
    assert not kept.finishing and kept.owed is None
    four.world.account.withdrawn.clear()
    four.provider.members[:] = [f"t{one}" for one in back]
    for _ in range(2):
        gated(rekordbox="skip", account="skip")
    exited(sync())
    _stands(four, "1432", back)
    _reads(four)
    exited(sync())
    _settled_as(four, *"1432")


def test_what_a_sync_since_the_stop_said_is_owed_is_not_asked_of_the_moves_again(four):
    """That sync knew 1 was a person's, so 4 put before it since is theirs too, though a move once did the same."""
    _stops_among(four, "1243")
    _reordered_since(four, "1324", "1432")
    _skipping("rekordbox")
    assert _owed(four) == ""
    _on_tidal(four, "4132")
    for _ in range(3):
        gated(rekordbox="skip", account="skip")
    exited(sync())
    _stands(four, "4132", "4132")
    _reads(four)
    exited(sync())
    _settled_as(four, *"4132")


def test_the_whole_sync_that_passes_such_a_stop_places_none_by_it(four):
    """R-3082 places 4, surely moved since, and 1 stays behind 2 in rekordbox though no move can have placed it."""
    _stopped(four, unread="14", add=99, move=1)
    _reordered_since(four, "25134", "41325")
    exited(sync())
    _stands(four, "43215", "41325")


def _only_another_moved(pair, *, rekordbox: str) -> None:
    """The move put 4 before 1, and a person has moved 3 alone on Tidal since, to stand after 1."""
    _stops_among(pair, "1243", rekordbox=rekordbox)
    _reordered_since(pair, "3412", "4132")


@WROTE
@pytest.mark.parametrize("skipped", ("rekordbox", "account"))
@pytest.mark.parametrize("order, ends", (("9234", "9432"), ("2934", "4329")))
def test_a_row_put_in_for_its_own_takes_no_place_the_moves_gave_it(four, rekordbox, skipped, order, ends):
    """The old row stays in the collection, so Tidal's track is still known by it, and it is on no playlist."""
    _only_another_moved(four, rekordbox=rekordbox)
    _same_isrc(four.world, isrc("1"), "9")
    four.world.account.catalog["9"] = "t1"
    four.takes_off("rekordbox", "1")
    four.puts(*order, add=("9",))
    _skipping(skipped)
    assert four.pair().order_left.owed is None
    exited(sync())
    _reads(four)
    exited(sync())
    exited(sync())
    assert "".join(four.held) == ends and _tidal(four) == ends.replace("9", "1")


@WROTE
def test_a_row_off_the_playlist_as_the_stop_is_passed_takes_no_place_the_moves_gave_it(four, rekordbox):
    _only_another_moved(four, rekordbox=rekordbox)
    four.takes_off("rekordbox", "1")
    _skipping("account")
    assert four.pair().order_left.owed is None
    four.puts("1", *four.held, add=("1",))
    exited(sync())
    _reads(four)
    exited(sync())
    _settled_as(four, *"1432")


@pytest.mark.parametrize("put", ("1", "9"))
def test_a_release_swapped_in_while_its_row_is_off_takes_no_place_the_moves_gave_it(four, put):
    """No row says the release Tidal lists now is the one the moves carried, and the old one is gone."""
    _only_another_moved(four, rekordbox="skip")
    _swapped(four, "1", "6")
    assert _tidal(four) == "4632"
    for _ in range(3):
        gated(rekordbox="skip", account="skip")
    four.takes_off("rekordbox", "1")
    if put == "9":
        _same_isrc(four.world, isrc("1"), "9")
        four.world.account.catalog["9"] = "t6"
        four.puts("9", *four.held, add=("9",))
    _skipping("account")
    assert four.pair().order_left.owed is None
    if put == "1":
        four.puts("1", *four.held, add=("1",))
    exited(sync())
    _reads(four)
    exited(sync())
    exited(sync())
    assert "".join(four.held) == f"{put}432" and _tidal(four) == "6432"


def test_a_list_served_short_of_a_track_with_no_row_says_nothing(four):
    """Neither side shows it then, and both may again."""
    _only_another_moved(four, rekordbox="skip")
    four.takes_off("rekordbox", "1")
    for _ in range(2):
        _short_of(four, "1", skips_rekordbox=True)
    kept = four.pair().order_left
    assert not kept.finishing and kept.owed is None


def test_a_row_never_on_tidal_is_no_reason_to_say_nothing(four):
    """No move carried it, so what is known of the others is said."""
    _stops_among(four, "1243")
    _reordered_since(four, "1324", "1432")
    four.puts("2", "4", "3", "1", "5", add=("5",))
    _skipping("account")
    assert "1" not in _owed(four)


@WROTE
@pytest.mark.parametrize("order, owed, ends", (("1423", (), "1423"), ("4132", None, "2431")))
def test_two_stops_the_first_having_sent_moves_and_the_second_none(four, rekordbox, order, owed, ends):
    """The first's moves are asked of too, though what is owed is read off the second."""
    _stops_among(four, "1243", rekordbox=rekordbox)
    _reordered_since(four, "1324", "1432")
    _skipping("rekordbox")
    four.puts("1", "2", "3", "4")
    _stops_before_a_move(four)
    _on_tidal(four, order)
    for _ in range(3):
        gated(rekordbox="skip", account="skip")
    four.puts("2", "4", "3", "1")
    _skipping("rekordbox")
    if owed is not None or rekordbox == "apply":
        assert four.pair().order_left.owed == owed
    exited(sync())
    assert "".join(four.held) == ends


def test_two_stops_that_both_sent_moves_are_each_asked_of(four):
    """The second put 3 before 1, which a person has undone, and the first put 4 there, where it stands again."""
    _stops_among(four, "1243")
    _reordered_since(four, "1324", "1432")
    _skipping("rekordbox")
    four.puts("1", "2", "3", "4")
    four.stopped_by(lands=True, rekordbox="skip", move=1)
    four.right()
    assert _tidal(four) == "3142"
    _reordered_since(four, "1324", "4132")
    four.puts("2", "4", "3", "1")
    _skipping("rekordbox")
    kept = four.pair().order_left
    assert not kept.finishing and kept.owed is None


def _stop(start: str, target: str, sent: int, **said) -> pair_stopped.StoppedWrite:
    at = datetime(2026, 12, 1, tzinfo=UTC)
    return pair_stopped.StoppedWrite(
        run_id="run", account_id="pl", at=at, start=tuple(start), target=tuple(target), leader="rekordbox",
        rekordbox=(), written=False, links={},
        **{"moving_at": at if sent else None, "sent": sent, "moves_recorded": True, **said},
    )


@pytest.mark.parametrize(
    "stops, now, tracks, may",
    (
        # The moves go 4123, 2413, 1243: only what may have been sent counts.
        ((_stop("1234", "1243", 1),), "2314", "1", False),
        ((_stop("1234", "1243", 2),), "2314", "1", True),
        # One put past another by a move still is, though a later move put it back.
        ((_stop("1234", "1243", 3),), "4132", "1", True),
        # A stop that sent none, before or after one that did, hides nothing.
        ((_stop("1234", "1243", 0),), "4132", "1", False),
        ((_stop("1234", "1243", 0), _stop("1234", "1243", 1)), "4132", "1", True),
        ((_stop("1234", "1243", 1), _stop("4132", "1432", 0)), "4132", "1", True),
        # One that does not say whether it sent a move may have.
        ((_stop("1234", "1243", 0, moves_recorded=False),), "1432", "1", True),
        # Not listed now, and never there as the moves began.
        ((_stop("1234", "1243", 1),), "432", "1", True),
        ((_stop("1234", "1243", 1),), "1432", "5", False),
        # What a move took it past is gone since.
        ((_stop("1234", "1243", 1),), "132", "1", False),
        # The track moved itself, however it is read, and one where another may have been.
        ((_stop("1234", "1243", 1),), "4231", "1", False),
        ((_stop("1234", "1243", 1),), "2341", "1", True),
    ),
)
def test_whether_a_stops_moves_may_have_placed_a_track(stops, now, tracks, may):
    assert pair_stopped.may_have_placed(stops, tuple(now), tuple(tracks), whole=True, alias=str) is may


def test_a_list_not_whole_may_hide_any_track_the_moves_knew():
    stops = (_stop("1234", "1243", 1),)
    assert pair_stopped.may_have_placed(stops, tuple("432"), (), whole=False, alias=str)
    assert not pair_stopped.may_have_placed(stops, tuple("432"), (), whole=True, alias=str)
    assert not pair_stopped.may_have_placed(stops, tuple("1432"), ("1",), whole=False, alias=str)


def test_an_unread_track_the_moves_never_knew_may_be_one_of_theirs_only_where_one_is_gone():
    stops = (_stop("1234", "1243", 1),)
    assert pair_stopped.may_have_placed(stops, tuple("4632"), ("6",), whole=True, alias=str)
    assert not pair_stopped.may_have_placed(stops, tuple("14326"), ("6",), whole=True, alias=str)


def test_a_release_tidal_swapped_since_is_the_track_the_moves_carried():
    stops = (_stop("1234", "1243", 1),)
    alias = {"9": "1"}
    assert pair_stopped.may_have_placed(stops, tuple("4932"), ("1",), whole=True, alias=lambda one: alias.get(one, one))
    assert not pair_stopped.may_have_placed(stops, tuple("9432"), ("1",), whole=True, alias=lambda one: alias.get(one, one))
