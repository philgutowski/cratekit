"""R-3409: a track stays off once taken off, though its file went in after the track had left both sides. D1 applies."""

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
from tests.test_sync_pair_order_since import SIDES, _skipping
from tests.test_sync_pair_put_back_after_skip import (
    _another_of_its_recording,
    _back_on_tidal,
    _edited,
    _ends,
    _off_tidal,
    _out_of_rekordbox,
    _soon,
)
from tests.test_sync_pair_put_back_after_skip import four as four  # noqa: PLC0414
from tests.test_sync_pair_replaced_moved import _counts_as_listed, _counts_one_more
from tests.test_sync_pair_two_stops import Twice
from tests.test_sync_pair_two_stops import pair as pair  # noqa: PLC0414

#: Tidal with the track back for 9.
BACK = ("1", "2", "4", "3")


def _files(pair: Twice) -> dict[str, set[str]]:
    """The files the pair's record names, of the two releases of the recording."""
    return {track: set(rows) for track, rows in pair.pair().matched.items() if track in ("t3", "t6")}


def _taken_off(pair: Twice, side: str, row: str = "9") -> None:
    """A person takes the track off Tidal, or its file out of rekordbox."""
    if side == "tidal":
        _off_tidal(pair)
    else:
        _out_of_rekordbox(pair, None, row)


@pytest.fixture
def gone(four) -> Twice:
    """``t3`` taken off Tidal and synced, which takes 3 out: neither side has the track."""
    _off_tidal(four)
    _ends(four, "1", "2", "4")
    assert not _files(four)
    return four


@pytest.fixture
def nine(gone) -> Twice:
    """The card: 9, of 3's recording, put in then and synced twice, which puts ``t3`` on Tidal."""
    _another_of_its_recording(gone)
    _ends(gone, "1", "2", "4", "9", tidal=BACK)
    return gone


BOTH = pytest.mark.parametrize("side", ("tidal", "rekordbox"))


@BOTH
def test_the_track_taken_off_stays_off_both_sides_each_time(nine, side):
    """Off Tidal, or the file out of rekordbox alone, which brought 3 in its place. And so with the file put in again."""
    for _ in range(3):
        assert _files(nine) == {"t3": {"9"}}
        _taken_off(nine, side)
        _ends(nine, "1", "2", "4")
        nine.add("9")
        _ends(nine, "1", "2", "4", "9", tidal=BACK)


@BOTH
@pytest.mark.parametrize("skipped", SIDES)
def test_so_it_does_where_a_sync_that_skipped_a_side_comes_between(nine, side, skipped):
    _taken_off(nine, side)
    _skipping(skipped)
    _ends(nine, "1", "2", "4")


@BOTH
@pytest.mark.parametrize("skipped", SIDES)
def test_so_it_does_where_such_a_sync_saw_the_file_first(gone, side, skipped):
    """It moves no snapshot, so the next whole sync finds the track back as the first would have."""
    _another_of_its_recording(gone)
    _skipping(skipped)
    _ends(gone, "1", "2", "4", "9", tidal=BACK)
    _taken_off(gone, side)
    _ends(gone, "1", "2", "4")


@BOTH
def test_so_it_does_with_the_track_put_on_tidal_by_a_person_beside_the_file(gone, side):
    _another_of_its_recording(gone)
    _back_on_tidal(gone, _soon(1))
    _ends(gone, "1", "2", "4", "9", tidal=BACK)
    _taken_off(gone, side)
    _ends(gone, "1", "2", "4")


@BOTH
def test_so_it_does_where_the_file_stood_there_as_no_track(gone, side):
    """9 had no ISRC as the track left, and so was no file of it until it was given one."""
    gone.world.sql("UPDATE djmdContent SET ISRC = '' WHERE ID = '9'")
    gone.add("9")
    _ends(gone, "1", "2", "4", "9", tidal=("1", "2", "4"))
    gone.world.sql("UPDATE djmdContent SET ISRC = ? WHERE ID = '9'", isrc("3"))
    gone.world.account.catalog["9"] = "t3"
    _ends(gone, "1", "2", "4", "9", tidal=BACK)
    _taken_off(gone, side)
    _ends(gone, "1", "2", "4")


@pytest.fixture
def two(released_twice) -> Twice:
    """1, 2, 3, 4, 6, where ``t3`` and ``t6`` are two releases of one recording: both taken off, then 9 put in, read as ``t3``."""
    _off_tidal(released_twice)
    released_twice.takes_off("account", "6")
    _ends(released_twice, "1", "2", "4")
    released_twice.add("9")
    _ends(released_twice, "1", "2", "4", "9", tidal=BACK)
    return released_twice


@BOTH
def test_so_it_does_with_two_releases_both_taken_off_first(two, side):
    assert _files(two) == {"t3": {"9"}}
    _taken_off(two, side)
    _ends(two, "1", "2", "4")


def test_the_other_release_put_on_tidal_since_has_its_own_file(two):
    """And ``t3`` then taken off stays off, 9 a file of both (R-3398)."""
    two.provider.members.append("t6")
    _ends(two, "1", "2", "4", "9", "6", tidal=(*BACK, "6"))
    _off_tidal(two)
    _ends(two, "1", "2", "4", "9", "6", tidal=("1", "2", "4", "6"))


def test_a_release_tidal_listed_with_no_title_took_no_file_of_the_other(two):
    """``t6`` back on Tidal unread and taken off again: 9 is ``t3``'s alone still, and goes with it."""
    two.world.unreadable.add("t6")
    two.provider.members.append("t6")
    two.add("5")
    _ends(two, "1", "2", "4", "9", "5", tidal=(*BACK, "6", "5"))
    two.takes_off("account", "6")
    _ends(two, "1", "2", "4", "9", "5", tidal=(*BACK, "5"))
    assert _files(two) == {"t3": {"9"}}
    _off_tidal(two)
    _ends(two, "1", "2", "4", "5")


def test_two_files_put_in_both_stay_and_the_track_stays_off(gone):
    """As with two put in for the first while the track was there (R-3384)."""
    _another_of_its_recording(gone)
    _another_of_its_recording(gone, "8")
    _ends(gone, "1", "2", "4", "9", "8", tidal=BACK)
    _off_tidal(gone)
    _ends(gone, "1", "2", "4", "9", "8", tidal=("1", "2", "4"))


# What a person did last stands.


@pytest.mark.parametrize("synced", (True, False), ids=("a-sync-between", "none-between"))
@pytest.mark.parametrize("act", ("on-tidal", "again", "the-first"))
def test_the_track_or_a_file_of_it_put_in_again_is_on_both_sides(nine, act, synced):
    _off_tidal(nine)
    if synced:
        _ends(nine, "1", "2", "4")
    if act == "on-tidal":
        _back_on_tidal(nine, _soon(1))
    else:
        if not synced:
            _out_of_rekordbox(nine, None, "9")
        nine.add("9" if act == "again" else "3")
    row = "9" if act == "again" or act == "on-tidal" and not synced else "3"
    _ends(nine, "1", "2", "4", row, tidal=BACK)


def test_a_file_put_in_once_the_track_went_with_no_sync_between_stays_as_it_did(four):
    _off_tidal(four)
    _another_of_its_recording(four)
    _ends(four, "1", "2", "4", "9", tidal=BACK)


# What is no removal, or cannot be told, is as it was.


def test_a_track_tidal_withdrew_and_offers_again_is_no_removal(nine):
    _off_tidal(nine)
    nine.world.account.withdrawn.add("t3")
    _ends(nine, "1", "2", "4", "9", tidal=("1", "2", "4"))
    assert nine.pair().kept_off == ("t3",)
    nine.world.account.withdrawn.clear()
    nine.add("5")
    _ends(nine, "1", "2", "4", "9", "5", tidal=("1", "2", "4", "5"))


@pytest.mark.parametrize("saw", ("short-list", "account"))
def test_the_file_is_named_only_once_a_whole_sync_has_had_both(gone, saw):
    """Taken off with only such a sync since, the track is back once, 9 an addition still, and then stays off."""
    _another_of_its_recording(gone)
    _back_on_tidal(gone, _soon(1))
    if saw == "short-list":
        _counts_one_more(gone)
        exited(sync())
        _counts_as_listed(gone)
    else:
        _skipping(saw)
    assert gone.held == ["1", "2", "4", "9"] and "t3" in gone.provider.members and not _files(gone)
    _off_tidal(gone)
    _ends(gone, "1", "2", "4", "9", tidal=BACK)
    _off_tidal(gone)
    _ends(gone, "1", "2", "4")


def test_nor_is_it_for_a_track_tidal_has_withdrawn(nine, cfg):
    """Kept in what the account held (U1112), the track offered again and put back is not one come back."""
    _edited(cfg, nine.account_id, lambda one: one.pop("matched"))
    nine.world.account.withdrawn.add("t3")
    _off_tidal(nine)
    nine.add("5")
    _ends(nine, "1", "2", "4", "9", "5", tidal=("1", "2", "4", "5"))
    assert nine.pair().kept_off == ("t3",)
    nine.world.account.withdrawn.clear()
    _back_on_tidal(nine, _soon(1))
    _ends(nine, "1", "2", "4", "9", "5", tidal=(*BACK, "5"))
    assert not _files(nine)


def test_a_list_tidal_cut_short_takes_nothing_out(nine):
    _off_tidal(nine)
    _counts_one_more(nine)
    exited(sync())
    assert "9" in nine.held
    _counts_as_listed(nine)
    _ends(nine, "1", "2", "4")


@BOTH
def test_a_pair_an_older_version_left_so_reads_as_it_did(nine, cfg, side):
    """The last whole sync had the track and the record names no file, so nothing says when 9 went in (R-3316)."""
    _edited(cfg, nine.account_id, lambda one: one.pop("matched"))
    nine.add("5")
    _ends(nine, "1", "2", "4", "9", "5", tidal=(*BACK, "5"))
    assert not _files(nine)
    _taken_off(nine, side)
    _ends(nine, "1", "2", "4", "9" if side == "tidal" else "3", "5", tidal=(*BACK, "5"))
