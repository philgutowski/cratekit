"""R-3398: a track taken off Tidal stays off though the playlist holds, or has held, two releases of its recording. D1 applies."""

from __future__ import annotations

import pytest

from cratekit.sync import pair_model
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
from tests.test_sync_pair_file_left import _said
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

#: Both sides' rows with 9 standing for ``t3``, and Tidal with ``t3`` and without.
NINE = ("1", "2", "4", "6", "9")
OFF = ("1", "2", "4", "6")
ON = (*OFF, "3")


@pytest.fixture(params=(True, False), ids=("dated", "undated"))
def two(world, request) -> Twice:
    """Synced as 1, 2, 3, 4, 6, where ``t3`` and ``t6`` are two releases of one recording, 9 another file of it read as ``t3``."""
    if request.param:
        world.dates.update({f"t{one}": _soon(-60 * 24 * 9) for one in "12346"})
    return request.getfixturevalue("released_twice")


@pytest.fixture
def nine(two) -> Twice:
    """The card: ``t3`` off Tidal, 9 added beside 3, and two whole syncs, which keep 9 and ``t3``."""
    _off_tidal(two)
    two.add("9")
    _ends(two, *NINE, tidal=ON)
    return two


def test_the_track_taken_off_once_more_stays_off(nine):
    _off_tidal(nine)
    assert _said(_ends(nine, *NINE, tidal=OFF)) == [("9", pair_model.FILE_LEFT)]


def test_so_it_does_past_syncs_that_write_another_track(nine):
    """Each takes a new snapshot, the file left carried into it."""
    _off_tidal(nine)
    for one in "57":
        nine.world.sql("UPDATE djmdContent SET ISRC = ? WHERE ID = ?", isrc(one), one)
        nine.world.account.catalog[one] = f"t{one}"
        nine.add(one)
        _ends(nine, *NINE, *"57"[: "57".index(one) + 1], tidal=(*OFF, *"57"[: "57".index(one) + 1]))
    assert list(nine.pair().files_left) == ["t3"]


@pytest.mark.parametrize("skipped", SIDES)
def test_so_it_does_where_a_sync_that_skipped_a_side_comes_first(nine, skipped):
    _off_tidal(nine)
    _skipping(skipped)
    assert nine.held == list(NINE) and nine.provider.members == [f"t{one}" for one in OFF]
    _ends(nine, *NINE, tidal=OFF)


def test_so_it_does_with_the_other_release_taken_off_after_it(nine):
    _off_tidal(nine)
    _ends(nine, *NINE, tidal=OFF)
    nine.takes_off("account", "6")
    _ends(nine, "1", "2", "4", "9", tidal=("1", "2", "4"))


def test_so_it_does_with_the_other_release_s_file_taken_out_after_it(nine):
    _off_tidal(nine)
    _ends(nine, *NINE, tidal=OFF)
    _out_of_rekordbox(nine, None, "6")
    _ends(nine, "1", "2", "4", "9", tidal=("1", "2", "4"))


def test_so_it_does_where_the_other_release_went_long_before(two):
    """The pair's record still names every file of the recording under it."""
    two.takes_off("account", "6")
    _ends(two, "1", "2", "3", "4")
    _out_of_rekordbox(two, None)
    two.add("9")
    _ends(two, "1", "2", "4", "9", tidal=("1", "2", "4", "3"))
    _off_tidal(two)
    _ends(two, "1", "2", "4", "9", tidal=("1", "2", "4"))


def test_so_it_does_where_the_file_stood_beside_the_first(two):
    """3 goes with it, as with one release (R-3384)."""
    two.add("9")
    _ends(two, "1", "2", "3", "4", "6", "9", tidal=("1", "2", "3", "4", "6"))
    _off_tidal(two)
    _ends(two, *NINE, tidal=OFF)


@pytest.mark.parametrize("read_as", ("t3", "t6"))
def test_so_it_does_with_the_other_release_s_file_replaced(two, read_as):
    """The card's second: 7 put in for 6. Read as ``t3``, 3 beside it, ``t6`` goes at the next sync."""
    two.world.account.catalog["7"] = read_as
    _out_of_rekordbox(two, None, "6")
    two.add("7")
    tidal = ("1", "2", "3", "4", *(("6",) if read_as == "t6" else ()))
    _ends(two, "1", "2", "3", "4", "7", tidal=tidal)
    _off_tidal(two)
    _ends(two, "1", "2", "4", "7", tidal=tuple(one for one in tidal if one != "3"))


def test_each_release_is_told_by_its_own_file_with_both_replaced(nine):
    """7 stands for ``t6`` and 9 for ``t3``, neither the one its link names."""
    _out_of_rekordbox(nine, None, "6")
    nine.add("7")
    _ends(nine, "1", "2", "4", "7", "9", tidal=ON)
    _off_tidal(nine)
    assert _said(_ends(nine, "1", "2", "4", "7", "9", tidal=OFF)) == [("9", pair_model.FILE_LEFT)]
    nine.takes_off("account", "6")
    _ends(nine, "1", "2", "4", "7", "9", tidal=("1", "2", "4"))


@pytest.mark.parametrize("beside", (True, False), ids=("beside-the-first", "for-the-first"))
def test_one_release_changed_for_the_other_on_tidal_relinks_the_file(two, beside):
    """Tidal's swap or a person's: the file is the other release's now, as it was, and none comes back (U1112)."""
    two.takes_off("account", "6")
    _ends(two, "1", "2", "3", "4")
    if beside:
        two.add("9")
        exited(sync())
    _out_of_rekordbox(two, None)
    if not beside:
        two.add("9")
    _ends(two, "1", "2", "4", "9", tidal=("1", "2", "4", "3"))
    _off_tidal(two)
    two.provider.members.append("t6")
    _ends(two, "1", "2", "4", "9", tidal=("1", "2", "4", "6"))


def test_the_other_release_put_on_tidal_a_sync_after_brings_no_first_release(two):
    """With its own file, which the collection holds still."""
    two.takes_off("account", "6")
    _ends(two, "1", "2", "3", "4")
    _out_of_rekordbox(two, None)
    two.add("9")
    _ends(two, "1", "2", "4", "9", tidal=("1", "2", "4", "3"))
    _off_tidal(two)
    _ends(two, "1", "2", "4", "9", tidal=("1", "2", "4"))
    two.provider.members.append("t6")
    _ends(two, "1", "2", "4", "9", "6", tidal=("1", "2", "4", "6"))


def test_a_third_release_put_on_tidal_after_it_has_the_file(nine):
    _off_tidal(nine)
    _ends(nine, *NINE, tidal=OFF)
    nine.world.codes["t8"] = isrc("3")
    nine.provider.members.append("t8")
    _ends(nine, *NINE, tidal=(*OFF, "8"))
    assert not nine.pair().files_left


def test_with_one_release_the_file_goes_at_the_first_removal_as_it_did(four):
    _off_tidal(four)
    _another_of_its_recording(four)
    _ends(four, "1", "2", "4", "9", tidal=("1", "2", "4", "3"))
    _off_tidal(four)
    _ends(four, "1", "2", "4")


@pytest.mark.parametrize("synced", (True, False), ids=("a-sync-between", "none-between"))
@pytest.mark.parametrize("act", ("on-tidal", "again", "a-copy", "the-first"))
def test_a_person_s_later_word_wins(nine, act, synced):
    """The track on Tidal again, or a file of it put in: both sides have it."""
    _off_tidal(nine)
    if synced:
        _ends(nine, *NINE, tidal=OFF)
    if act == "on-tidal":
        _back_on_tidal(nine, _soon(1))
    elif act == "again":
        _out_of_rekordbox(nine, None, "9")
    if act != "on-tidal":
        nine.add("3" if act == "the-first" else "9")
    held = {"a-copy": (*NINE, "9"), "the-first": (*NINE, "3")}.get(act, NINE)
    _ends(nine, *held, tidal=ON)
    assert not nine.pair().files_left


def test_the_first_file_put_back_leaves_none_without_its_track(nine):
    """Both stand for the track again, so the gate says of neither that it is left."""
    _off_tidal(nine)
    nine.add("3")
    assert pair_model.FILE_LEFT not in dict(_said(_ends(nine, *NINE, "3", tidal=ON))).values()


def test_the_file_with_its_isrc_gone_and_back_stays_left(nine):
    _off_tidal(nine)
    _ends(nine, *NINE, tidal=OFF)
    for code, new in (("", "5"), (isrc("3"), "8")):
        nine.world.sql("UPDATE djmdContent SET ISRC = ? WHERE ID = '9'", code)
        nine.add(new)
        exited(sync())
    _ends(nine, *NINE, "5", "8", tidal=(*OFF, "5", "8"))


def test_a_track_tidal_withdrew_and_offers_again_is_no_removal_as_it_was(nine):
    _off_tidal(nine)
    nine.world.account.withdrawn.add("t3")
    done = _ends(nine, *NINE, tidal=OFF)
    assert [one["content_id"] for one in done["data"]["items"] if one["action"] == "withdrawn"] == ["9"]
    nine.world.account.withdrawn.clear()
    nine.add("5")
    _ends(nine, *NINE, "5", tidal=(*OFF, "5"))
    assert nine.pair().kept_off == ("t3",) and not nine.pair().files_left


def test_a_track_tidal_gives_no_answer_on_is_kept_off_as_it_was(nine):
    _off_tidal(nine)
    nine.world.account.offer_unknown.add("t3")
    _ends(nine, *NINE, tidal=OFF)
    assert nine.pair().kept_off == ("t3",) and not nine.pair().files_left


def test_a_list_tidal_cut_short_says_nothing_of_it(nine):
    _off_tidal(nine)
    _counts_one_more(nine)
    assert _said(exited(sync())) == []
    _counts_as_listed(nine)
    nine.right()
    assert nine.held == list(NINE)


def test_a_record_that_names_it_for_others_alone_reads_as_it_did(nine, cfg):
    _edited(cfg, nine.account_id, lambda one: one["matched"].update(t4=one["matched"].pop("t3")))
    assert "t3" not in nine.pair().matched
    _off_tidal(nine)
    _ends(nine, *NINE, tidal=ON)


def test_with_the_first_deleted_from_the_collection_the_file_goes_as_it_did(nine):
    """No other file is the track's by a link then, so it is 9's."""
    nine.world.sql("UPDATE djmdContent SET rb_local_deleted = 1 WHERE ID = '3'")
    _off_tidal(nine)
    _ends(nine, *OFF)


def test_a_record_that_names_no_file_reads_as_it_did(nine, cfg):
    """As an older version leaves it, once: that sync names them."""
    _edited(cfg, nine.account_id, lambda one: one.pop("matched"))
    _off_tidal(nine)
    _ends(nine, *NINE, tidal=ON)


@pytest.mark.parametrize("out", (True, False), ids=("first-out", "first-behind"))
def test_with_the_first_there_at_the_last_sync_the_file_goes_as_it_did(two, out):
    """That one was read as the track, or 9 ahead of it was, and it is out: neither stays that did not."""
    two.add("9")
    if not out:
        two.puts("1", "2", "9", "3", "4", "6")
    _ends(two, *(("1", "2", "3", "4", "6", "9") if out else ("1", "2", "9", "3", "4", "6")), tidal=("1", "2", "3", "4", "6"))
    _off_tidal(two)
    if out:
        _out_of_rekordbox(two, None)
    two.right()
    exited(sync())
    assert two.held == (["1", "2", "4", "6"] if out else ["1", "2", "3", "4", "6"])
    assert "t3" not in two.provider.members
    two.right()
    exited(sync())
    # The file left is the one the link names, which brings the track back once more (R-3400).
    assert ("t3" in two.provider.members) is not out
