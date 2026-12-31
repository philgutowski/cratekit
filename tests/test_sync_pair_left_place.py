"""R-3407: a file left in rekordbox without its track keeps its place once the track is back for another file. D1 applies."""

from __future__ import annotations

import pytest

from tests._sync_builders import exited
from tests.test_rebuild import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_rebuild import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_rebuild import cfg as cfg  # noqa: PLC0414
from tests.test_rebuild import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_rebuild import library as library  # noqa: PLC0414
from tests.test_sync_pair_another_row_put_in import released_twice as released_twice  # noqa: PLC0414
from tests.test_sync_pair_another_row_put_in import unordered as unordered  # noqa: PLC0414
from tests.test_sync_pair_discover import db as db  # noqa: PLC0414
from tests.test_sync_pair_discover import isrc, sync
from tests.test_sync_pair_discover import world as world  # noqa: PLC0414
from tests.test_sync_pair_file_left import _beside
from tests.test_sync_pair_file_left import left as left  # noqa: PLC0414
from tests.test_sync_pair_order import _reordered
from tests.test_sync_pair_order_since import gated
from tests.test_sync_pair_put_back_after_skip import (
    _another_of_its_recording,
    _back_on_tidal,
    _ends,
    _off_tidal,
    _out_of_rekordbox,
)
from tests.test_sync_pair_put_back_after_skip import four as four  # noqa: PLC0414
from tests.test_sync_pair_replaced_moved import _counts_as_listed, _counts_one_more
from tests.test_sync_pair_two_releases import nine as nine  # noqa: PLC0414
from tests.test_sync_pair_two_releases import two as two  # noqa: PLC0414
from tests.test_sync_pair_two_stops import Twice
from tests.test_sync_pair_two_stops import pair as pair  # noqa: PLC0414

#: Both sides once 8 is in: ``t3`` stands on Tidal where 8 does, and 9 where it was left.
ROWS, TIDAL = ("1", "2", "4", "9", "5", "8"), ("1", "2", "4", "5", "3")


def _adds_five(pair: Twice) -> None:
    pair.world.sql("UPDATE djmdContent SET ISRC = ? WHERE ID = '5'", isrc("5"))
    pair.world.account.catalog["5"] = "t5"
    pair.add("5")
    pair.right()
    exited(sync())


def _track_back_for_eight(pair: Twice) -> Twice:
    """5 added behind the file left, 9, then 8, of its recording, behind 5, and the sync that puts ``t3`` on Tidal for it."""
    _adds_five(pair)
    _another_of_its_recording(pair, "8")
    pair.right()
    exited(sync())
    assert pair.held == list(ROWS) and pair.provider.members == [f"t{one}" for one in TIDAL]
    return pair


@pytest.fixture
def back(left) -> Twice:
    """The card."""
    return _track_back_for_eight(left)


@pytest.fixture
def kept(back) -> Twice:
    """And one more whole sync, which moved 9 before."""
    _ends(back, *ROWS, tidal=TIDAL)
    return back


def _moves(pair: Twice, *order: str) -> None:
    _reordered(pair.world, pair.rekordbox, *order)


def test_the_file_left_keeps_its_place(back):
    for _ in range(2):
        _ends(back, *ROWS, tidal=TIDAL)


def test_so_it_does_past_a_sync_that_writes_another_track(back):
    """Which takes a new snapshot, read the same way."""
    back.world.sql("UPDATE djmdContent SET ISRC = ? WHERE ID = '6'", isrc("6"))
    back.world.account.catalog["6"] = "t6"
    back.add("6")
    _ends(back, *ROWS, "6", tidal=(*TIDAL, "6"))
    assert back.pair().order_told


def test_so_it_does_with_one_more_file_of_its_recording_behind_it(back):
    """Which has the same tracks before it, so the first of the two is the one at its place."""
    _another_of_its_recording(back, "7")
    _ends(back, *ROWS, "7", tidal=TIDAL)


@pytest.mark.parametrize("order", ("", "912458"), ids=("as-it-was", "9-moved-first"))
def test_so_it_does_once_the_file_its_track_was_first_matched_to_is_back(kept, order):
    """3 put in last. The first cure held until then, and that sync moved 9 behind 8."""
    if order:
        _moves(kept, *order)
        _ends(kept, *order, tidal=TIDAL)
    kept.add("3")
    _ends(kept, *(order or ROWS), "3", tidal=TIDAL)


def test_so_it_does_with_the_file_its_track_came_back_for_taken_out_and_put_in_again(kept):
    _out_of_rekordbox(kept, None, "8")
    _moves(kept, *ROWS[:-1])
    kept.add("8")
    _ends(kept, *ROWS, tidal=TIDAL)


def test_so_it_does_where_the_playlist_holds_two_releases(nine):
    _off_tidal(nine)
    _ends(nine, "1", "2", "4", "6", "9", tidal=("1", "2", "4", "6"))
    _adds_five(nine)
    _another_of_its_recording(nine, "8")
    _ends(nine, "1", "2", "4", "6", "9", "5", "8", tidal=("1", "2", "4", "6", "5", "3"))


@pytest.mark.parametrize("order, tidal", (("128495", "12345"), ("912458", "12453"), ("129485", "12435"), ("812495", "31245")))
def test_an_order_made_in_rekordbox_is_carried_over(back, order, tidal):
    """Either file moved, or another track: ``t3`` goes where 8 is."""
    _moves(back, *order)
    _ends(back, *order, tidal=tuple(tidal))


def test_so_is_one_more_made_after_it(back):
    """8 stands ahead of 9 by then, and 8 put anywhere else was put back."""
    _moves(back, *"812495")
    _ends(back, *"812495", tidal=tuple("31245"))
    _moves(back, *"128495")
    _ends(back, *"128495", tidal=tuple("12345"))


def test_an_order_made_on_tidal_is_carried_over(back):
    """8 goes where ``t3`` was put, and 9 stays behind the track it follows."""
    back.provider.members[:] = ["t3", "t2", "t1", "t4", "t5"]
    _ends(back, "8", "2", "1", "4", "9", "5", tidal=("3", "2", "1", "4", "5"))


def test_taken_off_tidal_again_both_files_stay_where_they_are(back):
    """As before, neither being the one its link names (R-3384)."""
    _ends(back, *ROWS, tidal=TIDAL)
    _off_tidal(back)
    _ends(back, *ROWS, tidal=TIDAL[:-1])


@pytest.mark.parametrize("out, order, tidal", (("8", "12495", "12435"), ("9", "12458", "12453")))
def test_with_one_of_the_two_taken_out_the_track_goes_where_the_other_is(kept, out, order, tidal):
    """As before where 8 is taken out ahead of the sync that moved 9."""
    _out_of_rekordbox(kept, None, out)
    _moves(kept, *order)
    _ends(kept, *order, tidal=tuple(tidal))


@pytest.mark.parametrize("first", ("gone", "back"))
def test_of_two_files_of_its_recording_the_one_that_stands_first_leaves_with_it(kept, first):
    """As in a playlist put in this order by hand. Behind 8, as 9 was moved before, it was 8 that went.

    ``first`` is 3, which its link names: deleted from the collection, or put in the playlist again.
    """
    if first == "gone":
        kept.world.sql("DELETE FROM djmdContent WHERE ID = ?", "3")
    else:
        kept.add("3")
        _ends(kept, *ROWS, "3", tidal=TIDAL)
    _off_tidal(kept)
    _ends(kept, "1", "2", "4", "5", "8", *(("3",) if first == "back" else ()), tidal=TIDAL[:-1])


def test_a_pair_whose_tidal_order_is_never_written_ends_as_it_did(unordered):
    """Whose snapshot is taken with the sides apart, so 8 put first held for one sync alone."""
    _beside(unordered)
    _off_tidal(unordered)
    _ends(unordered, "1", "2", "4", "9", tidal=("1", "2", "4"))
    _track_back_for_eight(unordered)
    _ends(unordered, "1", "2", "4", "5", "8", "9", tidal=TIDAL)
    _moves(unordered, *"812459")
    _ends(unordered, "1", "2", "4", "5", "9", "8", tidal=TIDAL)


def test_so_it_does_beside_a_track_tidal_lists_and_does_not_name(kept):
    kept.world.unreadable.add("t4")
    _ends(kept, *ROWS, tidal=TIDAL)


def test_a_track_put_on_tidal_again_by_hand_takes_the_first_of_the_two_as_it_did(kept):
    """It stood on neither side at the last whole sync, which so says nothing of its place."""
    _off_tidal(kept)
    _ends(kept, *ROWS, tidal=TIDAL[:-1])
    _back_on_tidal(kept, None)
    _ends(kept, "1", "2", "4", "5", "8", "9", tidal=TIDAL)


def test_the_track_follows_the_first_of_two_files_put_ahead_of_it_as_it_did(four):
    """No file is left without its track here, and the first is at its place."""
    _beside(four)
    _moves(four, *"19243")
    _ends(four, *"19243", tidal=tuple("1324"))


def test_a_short_list_orders_it_as_it_did(kept):
    _counts_one_more(kept)
    exited(sync())
    _counts_as_listed(kept)
    _ends(kept, "1", "2", "4", "5", "8", "9", tidal=TIDAL)


def test_so_does_the_sync_after_one_that_skipped_rekordbox(kept):
    kept.world.sql("UPDATE djmdContent SET ISRC = ? WHERE ID = '6'", isrc("6"))
    kept.world.account.catalog["6"] = "t6"
    kept.add("6")
    exited(gated(rekordbox="skip"))
    _ends(kept, "1", "2", "4", "5", "8", "9", "6", tidal=(*TIDAL, "6"))


def test_with_no_file_added_the_file_goes_where_the_track_is_put_as_it_did(left):
    _adds_five(left)
    _back_on_tidal(left, None)
    _ends(left, "1", "2", "4", "5", "9", tidal=TIDAL)
