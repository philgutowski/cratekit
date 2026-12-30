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
from tests.test_sync_pair_discover import db as db  # noqa: PLC0414
from tests.test_sync_pair_discover import isrc, sync
from tests.test_sync_pair_discover import world as world  # noqa: PLC0414
from tests.test_sync_pair_file_left import left as left  # noqa: PLC0414
from tests.test_sync_pair_order import _reordered
from tests.test_sync_pair_put_back_after_skip import (
    _another_of_its_recording,
    _back_on_tidal,
    _ends,
    _off_tidal,
    _out_of_rekordbox,
)
from tests.test_sync_pair_put_back_after_skip import four as four  # noqa: PLC0414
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


@pytest.fixture
def back(left) -> Twice:
    """The card: 5 added behind the file left, 9, then 8, of its recording, behind 5, and the sync that puts ``t3`` on Tidal for it."""
    _adds_five(left)
    _another_of_its_recording(left, "8")
    left.right()
    exited(sync())
    assert left.held == list(ROWS) and left.provider.members == [f"t{one}" for one in TIDAL]
    return left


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


def test_an_order_made_on_tidal_is_carried_over(back):
    """8 goes where ``t3`` was put, and 9 stays behind the track it follows."""
    back.provider.members[:] = ["t3", "t2", "t1", "t4", "t5"]
    _ends(back, "8", "2", "1", "4", "9", "5", tidal=("3", "2", "1", "4", "5"))


def test_taken_off_tidal_again_both_files_stay_where_they_are(back):
    """As before, neither being the one its link names (R-3384)."""
    _ends(back, *ROWS, tidal=TIDAL)
    _off_tidal(back)
    _ends(back, *ROWS, tidal=TIDAL[:-1])


@pytest.mark.parametrize("out", ("8", "9"))
def test_one_of_the_two_taken_out_leaves_the_other_with_the_track_as_it_did(back, out):
    _out_of_rekordbox(back, None, out)
    back.right()
    exited(sync())
    assert sorted(back.held) == sorted({*ROWS} - {out}) and sorted(back.provider.members) == ["t1", "t2", "t3", "t4", "t5"]


def test_with_no_file_added_the_file_goes_where_the_track_is_put_as_it_did(left):
    _adds_five(left)
    _back_on_tidal(left, None)
    _ends(left, "1", "2", "4", "5", "9", tidal=TIDAL)
