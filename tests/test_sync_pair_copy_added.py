"""R-3383: a second copy of a row a person adds after its track was taken off Tidal stays, though the first still stands. D1 applies."""

from __future__ import annotations

import pytest

from tests._sync_builders import exited
from tests.test_rebuild import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_rebuild import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_rebuild import cfg as cfg  # noqa: PLC0414
from tests.test_rebuild import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_rebuild import library as library  # noqa: PLC0414
from tests.test_sync_pair_another_row_put_in import _nine_for_three
from tests.test_sync_pair_another_row_put_in import unordered as unordered  # noqa: PLC0414
from tests.test_sync_pair_discover import db as db  # noqa: PLC0414
from tests.test_sync_pair_discover import sync
from tests.test_sync_pair_discover import world as world  # noqa: PLC0414
from tests.test_sync_pair_order_since import SIDES, _skipping
from tests.test_sync_pair_put_back_after_skip import _edited, _ends, _off_tidal
from tests.test_sync_pair_put_back_after_skip import four as four  # noqa: PLC0414
from tests.test_sync_pair_two_stops import Twice
from tests.test_sync_pair_two_stops import pair as pair  # noqa: PLC0414

COPIED = ("1", "2", "3", "4", "3")
#: Both copies stay, and Tidal has the track again.
KEPT = {"tidal": ("1", "2", "3", "4")}


def _copies(pair: Twice) -> list[str]:
    """The memberships of row 3, the oldest first."""
    return [
        row_id
        for (row_id,) in pair.world.sql(
            "SELECT ID FROM djmdSongPlaylist WHERE PlaylistID = ? AND ContentID = '3' AND rb_local_deleted = 0 "
            "ORDER BY TrackNo",
            pair.rekordbox,
        )
    ]


def _loses(pair: Twice, membership: str) -> None:
    """A person takes that one copy out."""
    pair.world.sql("DELETE FROM djmdSongPlaylist WHERE ID = ?", membership)


def _stopping(pair: Twice, rekordbox: str = "apply") -> None:
    """A sync that stops at its add of a track new in rekordbox, which never landed."""
    pair.add("5")
    pair.stopped_by(lands=False, add=1, rekordbox=rekordbox)
    pair.right()


@pytest.mark.parametrize("off_first", (True, False), ids=("after-it-went", "before-with-no-sync-between"))
def test_a_copy_added_beside_the_first_stays_with_its_track(four, off_first):
    """The card, and the same state reached the other way about, since Tidal gives no moment of a removal."""
    for step in (_off_tidal, lambda one: one.add("3"))[:: 1 if off_first else -1]:
        step(four)
    assert tuple(four.held) == COPIED
    _ends(four, *COPIED, **KEPT)
    _off_tidal(four)
    _ends(four, "1", "2", "4")


def test_a_track_held_twice_that_lost_a_copy_has_added_nothing(four):
    four.add("3")
    exited(sync())
    _loses(four, _copies(four)[0])
    _off_tidal(four)
    assert four.held == ["1", "2", "4", "3"]
    _ends(four, "1", "2", "4")


def test_nor_does_one_lost_hide_another_added(four):
    """As many stand as that sync saw, and one of them it did not."""
    four.add("3")
    exited(sync())
    _loses(four, _copies(four)[1])
    four.add("3")
    _off_tidal(four)
    four.right()
    assert tuple(four.held) == COPIED
    _ends(four, *COPIED, **KEPT)


def test_a_copy_synced_beside_the_first_goes_with_its_track(four):
    """That sync had nothing to write, and records the copy all the same."""
    four.add("3")
    exited(sync())
    assert four.pair().stood == () and len(four.pair().rekordbox) == 5
    _off_tidal(four)
    _ends(four, "1", "2", "4")


@pytest.mark.parametrize("then", (None, *SIDES))
@pytest.mark.parametrize("skipped", SIDES)
def test_so_does_one_a_sync_that_skipped_a_side_saw(four, skipped, then):
    """That sync moved no snapshot, and one after the track went forgets nothing of what it saw."""
    four.add("3")
    _skipping(skipped)
    assert [one.row_id for one in four.pair().stood] == _copies(four)[1:]
    _off_tidal(four)
    if then:
        four.right()
        _skipping(then)
    _ends(four, "1", "2", "4")


@pytest.mark.parametrize("last", SIDES)
def test_a_later_sync_that_did_not_see_it_beside_its_track_forgets_nothing(four, last):
    """The middle one reads a third copy as a person's, which is out again by the end, and still knows the second."""
    four.add("3")
    _skipping("rekordbox")
    _off_tidal(four)
    four.add("3")
    four.right()
    _skipping("account")
    _loses(four, _copies(four)[2])
    if last == "account":
        four.right()
        _skipping(last)
    _ends(four, "1", "2", "4")


@pytest.mark.parametrize("rekordbox", ("apply", "skip"))
def test_so_does_one_a_sync_that_stopped_saw(four, rekordbox):
    four.add("3")
    _stopping(four, rekordbox)
    _off_tidal(four)
    _ends(four, "1", "2", "4", "5")


@pytest.mark.parametrize("how", (*SIDES, "stopped"))
def test_and_where_the_tidal_order_is_never_written(unordered, how):
    """Such a sync keeps no order there, and the record names the copy all the same."""
    unordered.add("3")
    if how == "stopped":
        _stopping(unordered)
        assert unordered.pair().order_left is None
    else:
        _skipping(how)
    unordered.right()
    _off_tidal(unordered)
    _ends(unordered, "1", "2", "4", *(("5",) if how == "stopped" else ()))


@pytest.mark.parametrize("how", (*SIDES, "stopped"))
def test_a_copy_more_than_such_a_sync_saw_stays(four, how):
    four.add("3")
    if how == "stopped":
        _stopping(four)
    else:
        _skipping(how)
    _off_tidal(four)
    four.add("3")
    five = ("5",) if how == "stopped" else ()
    _ends(four, *COPIED, *five, "3", tidal=(*KEPT["tidal"], *five))


@pytest.mark.parametrize("saw", (None, *SIDES), ids=("whole", *SIDES))
def test_so_does_one_of_a_row_put_in_for_another(four, saw):
    """9 was put in for 3, and seen since by a whole sync, or by one that skipped a side alone."""
    _nine_for_three(four)
    if saw:
        _skipping(saw)
    else:
        exited(sync())
    _off_tidal(four)
    four.add("9")
    four.right()
    _ends(four, "1", "2", "4", "9", "9", tidal=("1", "2", "4", "3"))


@pytest.mark.parametrize("then", (*SIDES, "stopped"))
def test_a_copy_added_after_its_track_went_stays_past_such_a_sync(four, then):
    """It is not named as seen beside its track, which was gone."""
    _off_tidal(four)
    four.add("3")
    four.right()
    if then == "stopped":
        _stopping(four)
    else:
        _skipping(then)
    five = ("5",) if then == "stopped" else ()
    assert tuple(four.held) == (*COPIED, *five)
    _ends(four, *COPIED, *five, tidal=(*KEPT["tidal"], *five))


def test_in_a_pair_an_older_version_recorded_it_goes_as_it_did(four, cfg):
    """Nothing there says what a sync since the snapshot saw, and a later one that skips a side does not begin it."""
    _edited(cfg, four.account_id, lambda one: one.pop("stood"))
    assert four.pair().stood is None
    _off_tidal(four)
    _skipping("rekordbox")
    assert four.pair().stood is None
    four.add("3")
    _ends(four, "1", "2", "4")
    assert four.pair().stood == ()


def test_until_a_whole_sync_with_nothing_to_write_has_read_it(four, cfg):
    """R-3382. Nothing else of the pair is said anew."""
    exited(sync())
    _edited(cfg, four.account_id, lambda one: one.pop("stood"))
    was = four.pair().to_json()
    assert exited(sync())["outcome"] == "no_op"
    assert four.pair().to_json() == {**was, "stood": []}
    _off_tidal(four)
    four.add("3")
    four.right()
    _ends(four, *COPIED, **KEPT)


def test_a_record_of_them_that_does_not_read_says_nothing(four, cfg):
    _edited(cfg, four.account_id, lambda one: one.update(stood=[["3"]]))
    assert four.pair().stood is None and four.pair().rekordbox


def test_what_an_older_database_put_back_makes_unknown_is_let_go_of_with_the_rest(four):
    assert four.pair().stood == () and four.pair().without_rekordbox("then").stood is None
