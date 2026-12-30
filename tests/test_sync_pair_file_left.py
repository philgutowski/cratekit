"""R-3384: a track taken off Tidal stays off, though a second file of its recording was left in rekordbox. D1 applies."""

from __future__ import annotations

import json

import pytest

from cratekit.modules.outbound import pairs
from cratekit.sync import pair_model, pair_write
from tests._sync_builders import exited
from tests.test_rebuild import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_rebuild import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_rebuild import cfg as cfg  # noqa: PLC0414
from tests.test_rebuild import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_rebuild import library as library  # noqa: PLC0414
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

#: Tidal without the track, whichever of its files is left in rekordbox.
OFF = ("1", "2", "4")


def _beside(pair: Twice, *more: str) -> None:
    """9, of 3's recording, stands beside it, synced whole, behind any ``more`` put in already."""
    _another_of_its_recording(pair)
    exited(sync())
    exited(sync())
    assert pair.held == ["1", "2", "3", "4", *more, "9"] and pair.provider.members == ["t1", "t2", "t3", "t4"]


@pytest.fixture
def left(four) -> Twice:
    """``t3`` taken off Tidal, and the sync that took 3 out and left 9."""
    _beside(four)
    _off_tidal(four)
    four.right()
    exited(sync())
    assert four.held == ["1", "2", "4", "9"] and list(four.pair().files_left) == ["t3"]
    return four


def _said(done: dict) -> list[tuple[str, str]]:
    return [(one["content_id"], one["reason"]) for one in done["data"]["items"] if one["action"] == "unmatched"]


def test_the_track_stays_off_and_the_file_left_stays(left):
    """The card. The gate says why the file has no track, each time."""
    assert _said(_ends(left, "1", "2", "4", "9", tidal=OFF)) == [("9", pair_model.FILE_LEFT)]


def test_so_they_do_past_a_sync_that_writes_another_track(left):
    """Which takes a new snapshot, and the file left is carried into it."""
    left.add("5")
    assert _said(_ends(left, "1", "2", "4", "9", "5", tidal=(*OFF, "5"))) == [("9", pair_model.FILE_LEFT)]
    assert list(left.pair().files_left) == ["t3"]


@pytest.mark.parametrize("when", (None, 1), ids=("no-date", "dated"))
def test_the_track_put_on_tidal_again_is_on_both(left, when):
    """The file left is its row, and the two go together from then on, as ever."""
    _ends(left, "1", "2", "4", "9", tidal=OFF)
    _back_on_tidal(left, None if when is None else _soon(when))
    _ends(left, "1", "2", "4", "9", tidal=("1", "2", "4", "3"))
    assert not left.pair().files_left
    _off_tidal(left)
    _ends(left, "1", "2", "4")


@pytest.mark.parametrize("untitled", (False, True), ids=("read", "unread"))
@pytest.mark.parametrize("track", ("t3-no-isrc", "t3-again", "t7-linked"))
def test_whatever_says_the_recording_is_on_tidal_gives_the_file_its_track(left, cfg, track, untitled):
    """The track by its id with no ISRC to say so, another release by its ISRC, or one the file's link names."""
    track_id = track.removesuffix("-no-isrc").removesuffix("-linked")
    if track == "t3-no-isrc":
        left.world.codes[track_id] = ""
    elif track == "t3-again":
        left.world.codes[track_id] = isrc("3")
    else:
        _edited(cfg, left.account_id, lambda one: one["links"].update(t7="9"))
    left.provider.members.append(track_id)
    if untitled:
        left.world.unreadable.add(track_id)
    left.right()
    exited(sync())
    assert left.held == ["1", "2", "4", "9"] and left.provider.members == ["t1", "t2", "t4", track_id]
    # With nothing to write that sync records none, so the gate is what is read.
    assert _said(exited(sync())) == [] and (untitled or not left.pair().files_left)


@pytest.mark.parametrize("synced", (True, False), ids=("a-sync-between", "none-between"))
def test_the_file_put_in_again_is_an_addition(left, synced):
    if synced:
        _ends(left, "1", "2", "4", "9", tidal=OFF)
    _out_of_rekordbox(left, None, "9")
    left.add("9")
    _ends(left, "1", "2", "4", "9", tidal=("1", "2", "4", "3"))


def test_so_is_a_second_copy_of_it(left):
    left.add("9")
    _ends(left, "1", "2", "4", "9", "9", tidal=("1", "2", "4", "3"))


def test_so_is_the_other_file_put_in_again_and_the_one_left_stays(left):
    left.add("3")
    _ends(left, "1", "2", "4", "9", "3", tidal=("1", "2", "4", "3"))
    assert not left.pair().files_left


def test_the_one_its_link_names_may_be_the_one_left(four):
    """3, whose link is the track's, put in again behind 9, which stood for it."""
    _out_of_rekordbox(four, None)
    _another_of_its_recording(four)
    four.puts("1", "2", "9", "4")
    exited(sync())
    four.add("3")
    exited(sync())
    assert four.held == ["1", "2", "9", "4", "3"] and four.pair().links["t3"] == "3"
    _off_tidal(four)
    _ends(four, "1", "2", "4", "3", tidal=OFF)
    _back_on_tidal(four, None)
    _ends(four, "1", "2", "4", "3", tidal=("1", "2", "4", "3"))


@pytest.mark.parametrize("skipped", SIDES)
def test_it_stays_off_past_a_sync_that_skips_a_side(left, skipped):
    _skipping(skipped)
    _ends(left, "1", "2", "4", "9", tidal=OFF)


@pytest.mark.parametrize("ahead", (False, True), ids=("last", "ahead-of-the-first"))
def test_a_file_put_in_beside_the_first_since_the_last_sync_brings_the_track_back_as_it_did(four, ahead):
    """It may be from after the track went, so it is a person's to have on both sides, though put
    ahead it is read as the track itself and the first is the one left."""
    _another_of_its_recording(four)
    _off_tidal(four)
    if ahead:
        four.puts("1", "2", "4", "9", "3")
    _ends(four, "1", "2", "4", "3" if ahead else "9", tidal=("1", "2", "4", "3"))


def test_so_does_one_put_in_beside_two(four):
    """The second stood at the last sync, and the third is the person's."""
    _beside(four)
    _off_tidal(four)
    _another_of_its_recording(four, "8")
    _ends(four, "1", "2", "4", "9", "8", tidal=("1", "2", "4", "3"))


def _two_beside_no_linked(pair: Twice) -> None:
    """9 and 8, of 3's recording, stand synced whole with 3 taken out, which the track's link still names."""
    _another_of_its_recording(pair, "8")
    _beside(pair, "8")
    _out_of_rekordbox(pair, None)
    exited(sync())
    exited(sync())
    assert sorted(pair.held) == ["1", "2", "4", "8", "9"] and pair.pair().links["t3"] == "3"


def test_two_files_beside_no_linked_one_both_stay_and_the_track_stays_off(four):
    """Neither was read as the track by the last sync's record, so none is taken out."""
    _two_beside_no_linked(four)
    _off_tidal(four)
    _ends(four, "1", "2", "4", "8", "9", tidal=OFF)
    _back_on_tidal(four, None)
    _ends(four, "1", "2", "4", "8", "9", tidal=("1", "2", "4", "3"))
    _off_tidal(four)
    _ends(four, "1", "2", "4", "8", "9", tidal=OFF)


def test_with_a_third_put_in_since_the_track_comes_back_as_it_did(four):
    _two_beside_no_linked(four)
    _off_tidal(four)
    _another_of_its_recording(four, "7")
    four.puts("1", "2", "4", "8", "9", "7")
    _ends(four, "1", "2", "4", "8", "9", "7", tidal=("1", "2", "4", "3"))


def test_one_of_the_two_put_in_again_brings_it_back_as_it_did(four):
    _two_beside_no_linked(four)
    _off_tidal(four)
    four.puts("1", "2", "4", "8", "9")
    _out_of_rekordbox(four, None, "9")
    four.add("9")
    _ends(four, "1", "2", "4", "8", "9", tidal=("1", "2", "4", "3"))


def test_with_one_of_the_two_another_recordings_now_it_comes_back_as_it_did(four):
    _two_beside_no_linked(four)
    four.puts("1", "2", "4", "8", "9")
    _off_tidal(four)
    four.world.sql("UPDATE djmdContent SET ISRC = ? WHERE ID = '9'", isrc("6"))
    four.world.account.catalog["9"] = "t6"
    _ends(four, "1", "2", "4", "8", "9", tidal=("1", "2", "4", "3", "6"))


def test_with_another_release_linked_to_the_file_that_is_out_it_stays_out(four, cfg):
    """That release stays on Tidal, listed with no ISRC, so nothing but the link says whose it is."""
    _two_beside_no_linked(four)
    four.puts("1", "2", "4", "8", "9")
    _edited(cfg, four.account_id, lambda one: one["links"].update(t3b="3"))
    four.world.codes["t3b"] = ""
    four.provider.members.append("t3b")
    _off_tidal(four)
    four.right()
    exited(sync())
    exited(sync())
    assert "3" not in four.held and {"8", "9"} <= set(four.held)


def test_a_list_tidal_cut_short_says_nothing_of_the_two(four):
    _two_beside_no_linked(four)
    _off_tidal(four)
    _counts_one_more(four)
    assert pair_model.FILE_LEFT not in [reason for _row, reason in _said(exited(sync()))]
    _counts_as_listed(four)
    _ends(four, "1", "2", "4", "8", "9", tidal=OFF)


def test_two_whose_track_tidal_withdrew_are_kept_as_withdrawn_as_they_were(four):
    _two_beside_no_linked(four)
    _off_tidal(four)
    four.world.account.withdrawn.add("t3")
    done = _ends(four, "1", "2", "4", "8", "9", tidal=OFF)
    assert [one["content_id"] for one in done["data"]["items"] if one["action"] == "withdrawn"] == ["8"]
    assert four.pair().kept_off == ("t3",) and not four.pair().files_left
    four.world.account.withdrawn.clear()
    four.puts("1", "2", "4", "8", "9", "5", add=("5",))
    _ends(four, "1", "2", "4", "8", "9", "5", tidal=(*OFF, "5"))
    assert four.pair().kept_off == ("t3",) and not four.pair().files_left


def test_none_is_left_so_where_tidal_withdrew_the_track(four, monkeypatch):
    """Both rows stay, the first kept as the track's own, and no plan says a file was left."""
    _beside(four)
    said, record = [], pair_write._record
    monkeypatch.setattr(pair_write, "_record", lambda cfg, one, **more: said.append(one.files_left) or record(cfg, one, **more))
    _off_tidal(four)
    four.world.account.withdrawn.add("t3")
    _ends(four, "1", "2", "3", "4", "9", tidal=OFF)
    assert said and not any(said) and not four.pair().files_left


def test_one_file_alone_goes_with_its_track_as_it_did(four):
    _off_tidal(four)
    _ends(four, "1", "2", "4")
    assert not four.pair().files_left


def test_a_file_whose_isrc_was_changed_since_is_asked_for_anew(left):
    """It is another recording's now, so it is put on Tidal as any other row is."""
    left.world.sql("UPDATE djmdContent SET ISRC = ? WHERE ID = '9'", isrc("6"))
    left.world.account.catalog["9"] = "t6"
    _ends(left, "1", "2", "4", "9", tidal=("1", "2", "4", "6"))


def test_one_that_says_no_isrc_now_stays_left(left):
    """And once it says another's, it is asked for as that."""
    left.world.sql("UPDATE djmdContent SET ISRC = '' WHERE ID = '9'")
    left.add("5")
    _ends(left, "1", "2", "4", "9", "5", tidal=(*OFF, "5"))
    left.world.sql("UPDATE djmdContent SET ISRC = ? WHERE ID = '9'", isrc("6"))
    left.world.account.catalog["9"] = "t6"
    _ends(left, "1", "2", "4", "9", "5", tidal=(*OFF, "6", "5"))


def test_a_record_that_names_no_file_left_reads_as_before(left, cfg):
    _edited(cfg, left.account_id, lambda one: one.pop("files_left"))
    _ends(left, "1", "2", "4", "9", tidal=("1", "2", "4", "3"))


def test_the_record_keeps_it_until_the_snapshot_moves_or_an_older_database_is_back(left, cfg):
    store, where = pairs.PairStore(cfg), left.account_id
    held = left.pair().files_left
    ((track, rows),) = held.items()
    assert track == "t3" and list(rows.values()) == [isrc("3")]
    assert json.loads(json.dumps(left.pair().to_json()))["files_left"] == held
    assert left.pair().without_rekordbox("2026-12-30T00:00:00Z").files_left == {}
    store.record(where, links={"t1": "1"})
    assert store.get(where).files_left == held
    store.record(where, account=("t1",))
    assert store.get(where).files_left == {}


def test_one_that_does_not_read_names_none(left, cfg):
    _edited(cfg, left.account_id, lambda one: one.update(files_left={"t3": ["9"]}))
    assert left.pair().files_left == {}
