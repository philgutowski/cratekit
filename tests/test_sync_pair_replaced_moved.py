"""R-3113: a row put in for one left in the collection stays where a person moves it in rekordbox. D1 applies."""

from __future__ import annotations

import pytest

from tests._sync_builders import exited
from tests.test_rebuild import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_rebuild import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_rebuild import cfg as cfg  # noqa: PLC0414
from tests.test_rebuild import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_rebuild import library as library  # noqa: PLC0414
from tests.test_sync_pair_discover import db as db  # noqa: PLC0414
from tests.test_sync_pair_discover import isrc, sync
from tests.test_sync_pair_discover import world as world  # noqa: PLC0414
from tests.test_sync_pair_order import _reordered
from tests.test_sync_pair_order_since import SIDES, _on_tidal, _paired_at_the_root, _skipping
from tests.test_sync_pair_order_since import four as four  # noqa: PLC0414
from tests.test_sync_pair_two_stops import Twice
from tests.test_sync_pair_two_stops import pair as pair  # noqa: PLC0414
from tests.test_sync_pair_unread_first import _same_isrc
from tests.test_sync_pair_unread_replaced import _held, _replaced, _with_a_duplicate


def _both(pair: Twice, order: str) -> None:
    """Rekordbox in this order and Tidal the same, and a further sync changes neither."""
    for _ in range(2):
        _held(pair, order, order.replace("9", "4"))
        exited(sync())


@pytest.fixture
def replaced(four) -> Twice:
    """Synced as 1, 2, 3, 4, then 9 put in for 4, which stays in the collection, and synced."""
    _replaced(four, "1239", stays=True)
    exited(sync())
    _held(four, "1239", "1234")
    return four


@pytest.mark.parametrize("order", ("9123", "1923", "1293", "9321", "3219"))
def test_the_row_put_in_stays_where_rekordbox_moves_it(replaced, order):
    """The first is the card's, which ended 1, 2, 3, 9 on both sides."""
    replaced.puts(*order)
    exited(sync())
    _both(replaced, order)


def test_it_stays_at_each_move_after_too(replaced):
    for order in ("9123", "2913", "1239"):
        replaced.puts(*order)
        exited(sync())
        _both(replaced, order)


@pytest.mark.parametrize("skipped", SIDES)
def test_it_stays_where_a_sync_that_skipped_a_side_saw_the_move(replaced, skipped):
    replaced.puts(*"9123")
    _skipping(skipped)
    exited(sync())
    _both(replaced, "9123")


@pytest.mark.parametrize("skipped", SIDES)
def test_it_stays_where_it_is_moved_after_a_sync_that_skipped_a_side(replaced, skipped):
    """Who changed the order is told from the order that sync left, which holds the row put in."""
    replaced.puts(*"2139")
    _skipping(skipped)
    replaced.puts(*"9213")
    exited(sync())
    _both(replaced, "9213")


@pytest.mark.parametrize("skipped", SIDES)
def test_it_stays_where_only_a_sync_that_skipped_a_side_saw_it_put_in(four, skipped):
    _replaced(four, "1239", stays=True)
    _skipping(skipped)
    four.puts(*"9123")
    exited(sync())
    _both(four, "9123")


class Unordered:
    """A pair outside GIG READY, whose Tidal order is never written: 1, 2, 3, then 9 put in for 3, which stays, and synced."""

    def __init__(self, world) -> None:
        self.world = world
        self.rekordbox, account_id = _paired_at_the_root(world)
        self.tidal = world.account.playlists[account_id]
        _same_isrc(world, isrc("3"), "9")
        world.account.catalog["9"] = "t3"
        world.rekordbox_remove(self.rekordbox, "3")
        world.rekordbox_add(self.rekordbox, "9")
        exited(sync())
        self.stands("129", "123")

    def lists(self, order: str) -> None:
        self.tidal[:] = [f"t{one}" for one in order]

    def puts(self, order: str) -> None:
        _reordered(self.world, self.rekordbox, *order)

    def stands(self, rekordbox: str, tidal: str) -> None:
        assert "".join(self.world.held(self.rekordbox)) == rekordbox
        assert self.tidal == [f"t{one}" for one in tidal]

    def syncs(self, rekordbox: str, tidal: str) -> None:
        """Two syncs leave each side so."""
        for _ in range(2):
            exited(sync())
            self.stands(rekordbox, tidal)


@pytest.fixture
def unordered(world) -> Unordered:
    return Unordered(world)


def test_in_a_pair_whose_tidal_order_is_never_written_rekordbox_keeps_it(unordered):
    unordered.puts("912")
    unordered.syncs("912", "123")
    unordered.puts("192")
    unordered.syncs("192", "123")
    unordered.lists("213")
    unordered.syncs("219", "213")


@pytest.mark.parametrize("unread, tidal, then", (("3", "321", "291"), ("2", "132", "129")))
def test_tidals_order_there_is_taken_once_every_track_reads(unordered, unread, tidal, then):
    """The sides stood apart on a track that did not read, which was moved on Tidal and never in rekordbox."""
    unordered.world.unreadable = {f"t{unread}"}
    unordered.lists(tidal)
    exited(sync())
    unordered.stands(then, tidal)
    unordered.world.unreadable = set()
    unordered.syncs(tidal.replace("3", "9"), tidal)


def test_tidals_order_there_put_back_after_a_sync_that_skipped_it_leads(unordered):
    unordered.lists("312")
    _skipping("account")
    unordered.stands("912", "312")
    unordered.lists("123")
    unordered.syncs("129", "123")


@pytest.mark.parametrize("skipped", SIDES)
def test_moved_there_beside_a_skipped_side_it_goes_back_as_it_did(unordered, skipped):
    """Whether the sides stand apart by its move or by Tidal's is not known."""
    unordered.puts("912")
    _skipping(skipped)
    unordered.syncs("129", "123")


@pytest.mark.parametrize("skipped", (None, *SIDES))
@pytest.mark.parametrize("tidal", ("4123", "2143"))
def test_tidals_order_made_since_leads_where_rekordbox_kept_its_own(replaced, tidal, skipped):
    if skipped:
        _skipping(skipped)
    _on_tidal(replaced, tidal)
    exited(sync())
    _both(replaced, tidal.replace("4", "9"))


def test_tidals_order_leads_where_both_were_reordered(replaced):
    """As for a row never replaced."""
    replaced.puts(*"9123")
    _on_tidal(replaced, "2134")
    exited(sync())
    _both(replaced, "2139")


def test_a_row_of_a_track_taken_off_tidal_puts_it_back_where_rekordbox_moved_it(replaced):
    """An addition over a removal, as before: who changed the order says nothing of which tracks a side held."""
    replaced.puts(*"9123")
    replaced.takes_off("account", "4")
    exited(sync())
    _both(replaced, "9123")


# As it was: which row or track it is cannot be told, or the linked row is there


def test_a_row_taken_out_of_rekordbox_brings_the_one_left_back_as_it_did(replaced):
    """The snapshot holds it as no track's still, so its track reads as one rekordbox never had."""
    replaced.puts(*"9123")
    replaced.takes_off("rekordbox", "9")
    exited(sync())
    _held(replaced, "1234", "1234")


def test_with_the_linked_row_back_beside_it_which_is_the_track_is_not_known(replaced):
    replaced.puts(*"94123", add=("4",))
    exited(sync())
    _held(replaced, "12394", "1234")
    replaced.puts(*"91234")
    exited(sync())
    _held(replaced, "91234", "4123")


def test_the_linked_row_beside_it_at_the_last_sync_is_the_track_there(four):
    """9 stood first beside 4, and is no track's in that order though 4 is gone since."""
    _same_isrc(four.world, isrc("4"), "9")
    four.world.account.catalog["9"] = "t4"
    four.puts(*"91234", add=("9",))
    exited(sync())
    assert "".join(four.held) == "91234"
    four.takes_off("rekordbox", "4")
    exited(sync())
    _held(four, "9123", "4123")


def test_nor_does_a_sync_that_skipped_a_side_since_change_it(four):
    """As it was, over an order made on Tidal since: 4 stood last in the order that sync left."""
    _with_a_duplicate(four, "71234")
    _on_tidal(four, "4213")
    _skipping("rekordbox")
    four.takes_off("rekordbox", "4")
    exited(sync())
    _held(four, "7123", "4123")


@pytest.mark.parametrize("deleted", (True, False))
def test_a_duplicate_kept_beside_a_row_taken_off_is_as_it_was(four, deleted):
    _with_a_duplicate(four, "71234")
    four.takes_off("rekordbox", "4")
    if deleted:
        four.world.sql("UPDATE djmdContent SET rb_local_deleted = 1 WHERE ID = '4'")
    exited(sync())
    _held(four, "7123", "4123")


def test_a_row_put_in_for_one_of_two_releases_is_as_it_was(four):
    """Which of the two it is put in for is not known."""
    four.world.codes["t4d"] = isrc("4")
    four.provider.members.append("t4d")
    exited(sync())
    _replaced(four, "1239", stays=True)
    exited(sync())
    four.puts(*"9123")
    exited(sync())
    assert "".join(four.held) == "1239"
    assert four.provider.members == ["t1", "t2", "t3", "t4", "t4d"]


def test_nor_where_one_of_the_two_was_withdrawn_since(four):
    """Both releases still link the row left in the collection."""
    four.world.codes["t4d"] = isrc("4")
    four.provider.members.append("t4d")
    exited(sync())
    four.provider.members.remove("t4d")
    four.world.account.withdrawn.add("t4d")
    exited(sync())
    _replaced(four, "1239", stays=True)
    exited(sync())
    four.puts(*"9123")
    exited(sync())
    _held(four, "1239", "1234")


def test_one_of_two_rows_of_the_recording_is_as_it_was(replaced):
    """Either may be the track."""
    _same_isrc(replaced.world, isrc("4"), "7")
    replaced.world.account.catalog["7"] = "t4"
    replaced.puts(*"12397", add=("7",))
    exited(sync())
    replaced.puts(*"91237")
    exited(sync())
    _held(replaced, "12379", "1234")


def test_a_row_only_the_catalogue_names_is_as_it_was(replaced):
    """Tidal lists the track with no ISRC, and its link names the row left in the collection."""
    replaced.world.codes["t4"] = ""
    replaced.puts(*"9123")
    exited(sync())
    _held(replaced, "1239", "1234")


@pytest.mark.parametrize("stops", ("apply", "skip"))
def test_moved_after_a_sync_stopped_among_its_moves_it_goes_back_as_it_did(replaced, stops):
    """Beside a stopped write nothing is read anew: Tidal's order, 2, 1, 3, 4, led the one that stopped."""
    _on_tidal(replaced, "2134")
    replaced.puts(*"15239", add=("5",))
    replaced.stopped_by(lands=True, rekordbox=stops, move=1)
    replaced.right()
    _reordered(replaced.world, replaced.rekordbox, "9", *[one for one in replaced.held if one != "9"])
    for _ in range(2):
        replaced.right()
        exited(sync())
    _held(replaced, "21539", "21534")
