"""R-3195: a row put in for one left in the collection stays off once taken out, or its track off Tidal. D1 applies."""

from __future__ import annotations

from pathlib import Path

import pytest

from cratekit.sync import held_plan
from tests._sync_builders import exited, silent_flac
from tests.test_rebuild import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_rebuild import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_rebuild import cfg as cfg  # noqa: PLC0414
from tests.test_rebuild import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_rebuild import library as library  # noqa: PLC0414
from tests.test_sync_pair import _untagged_row
from tests.test_sync_pair_back import LONG_AGO, _rekordbox_removed, soon
from tests.test_sync_pair_discover import db as db  # noqa: PLC0414
from tests.test_sync_pair_discover import isrc, sync
from tests.test_sync_pair_discover import world as world  # noqa: PLC0414
from tests.test_sync_pair_order_since import SIDES, _skipping
from tests.test_sync_pair_order_since import four as four  # noqa: PLC0414
from tests.test_sync_pair_replaced_moved import _counts_as_listed, _counts_one_more
from tests.test_sync_pair_replaced_moved import replaced as replaced  # noqa: PLC0414
from tests.test_sync_pair_replaced_moved import unordered as unordered  # noqa: PLC0414
from tests.test_sync_pair_two_stops import Twice
from tests.test_sync_pair_two_stops import pair as pair  # noqa: PLC0414
from tests.test_sync_pair_unread_first import _same_isrc
from tests.test_sync_pair_unread_place import _reads
from tests.test_sync_pair_unread_replaced import _held, _replaced

#: The side a person takes it off, and what it is called there.
OFF = pytest.mark.parametrize("side, one", (("rekordbox", "9"), ("account", "4")))


def _ends(pair: Twice, rekordbox: str, tidal: str) -> None:
    """Two syncs leave each side so."""
    for _ in range(2):
        exited(sync())
        _held(pair, rekordbox, tidal)


def _collection(pair: Twice) -> list[tuple]:
    return pair.world.sql("SELECT ID, FolderPath, rb_local_deleted FROM djmdContent ORDER BY ID")


@OFF
@pytest.mark.parametrize("skipped", (None, *SIDES))
def test_it_stays_off_both_sides(replaced, side, one, skipped):
    """The card's first two, where the row it had been put in for came back, or it did itself."""
    before = _collection(replaced)
    replaced.takes_off(side, one)
    if skipped:
        _skipping(skipped)
    _ends(replaced, "123", "123")
    assert _collection(replaced) == before


@pytest.mark.parametrize("side", SIDES)
@pytest.mark.parametrize("skipped", (None, *SIDES))
def test_so_it_does_where_the_tidal_order_is_never_written(unordered, side, skipped):
    if side == "rekordbox":
        unordered.world.rekordbox_remove(unordered.rekordbox, "9")
    else:
        unordered.lists("12")
    if skipped:
        _skipping(skipped)
    unordered.syncs("12", "12")


@OFF
def test_the_first_of_the_list_goes_beside_an_order_made_on_the_other_side(replaced, side, one):
    """As for a row never replaced, the others keep the order a person gave them."""
    replaced.puts(*"9321")
    exited(sync())
    replaced.takes_off(side, one)
    if side == "rekordbox":
        replaced.provider.members[:] = ["t4", "t2", "t3", "t1"]
        _ends(replaced, "231", "231")
    else:
        replaced.puts(*"9213")
        _ends(replaced, "213", "213")


def test_taken_out_and_put_back_as_its_track_goes_off_tidal_it_is_kept(replaced):
    """An addition over a removal at no known moment, as for a row never replaced."""
    replaced.takes_off("rekordbox", "9")
    replaced.puts(*"1239", add=("9",))
    replaced.takes_off("account", "4")
    _ends(replaced, "1239", "1234")


@pytest.mark.parametrize(
    ("added", "removed", "rekordbox", "tidal"), ((2, 1, "1234", "1234"), (1, 2, "123", "123"), (2, None, "1234", "1234"))
)
def test_its_track_put_back_on_tidal_since_goes_by_the_later(four, added, removed, rekordbox, tidal):
    """The two are weighed as for a row never replaced, and at no known moment of the removal it is kept."""
    four.world.dates["t4"] = LONG_AGO
    _replaced(four, "1239", stays=True)
    exited(sync())
    _rekordbox_removed(four.world, four.rekordbox, "9", None if removed is None else soon(removed))
    four.world.dates["t4"] = soon(added)
    exited(sync())
    _held(four, rekordbox, tidal)


def test_added_on_tidal_after_it_went_it_comes_back(replaced):
    replaced.takes_off("rekordbox", "9")
    _ends(replaced, "123", "123")
    replaced.provider.members.append("t4")
    _ends(replaced, "1234", "1234")


# Where it cannot be told nothing comes off, each as it was


def _of_two_releases(four) -> None:
    """9 put in for 4 where Tidal lists ``t4`` and ``t4d``, both 4's recording, and synced."""
    four.world.codes["t4d"] = isrc("4")
    four.provider.members.append("t4d")
    exited(sync())
    _replaced(four, "1239", stays=True)
    exited(sync())


def test_its_track_of_two_releases_stays(four):
    _of_two_releases(four)
    four.takes_off("rekordbox", "9")
    exited(sync())
    assert "".join(four.held) == "1234"
    assert "t4" in four.provider.members


def test_both_of_its_releases_taken_off_tidal_stay_off_and_the_row_stays(four):
    """Which of the two it was put in for is not known, so it is not taken out (R-3398)."""
    _of_two_releases(four)
    four.provider.members[:] = ["t1", "t2", "t3"]
    _ends(four, "1239", "123")


def test_another_release_tidal_lists_beside_it_keeps_it(replaced):
    """The row may have been put in for either."""
    replaced.world.codes["t4d"] = isrc("4")
    replaced.takes_off("rekordbox", "9")
    replaced.provider.members.append("t4d")
    exited(sync())
    assert "4" in replaced.held and {"t4", "t4d"} <= set(replaced.provider.members)


def test_a_release_the_catalogue_chose_of_several_keeps_it(replaced):
    replaced.world.account.ties.add("9")
    replaced.takes_off("account", "4")
    _ends(replaced, "1239", "1234")


@OFF
def test_the_linked_row_back_in_the_playlist_keeps_it(replaced, side, one):
    replaced.takes_off("rekordbox", "9")
    replaced.puts(*"1234", add=("4",))
    if side == "account":
        replaced.takes_off(side, one)
    _ends(replaced, "1234", "1234")


def test_the_linked_row_put_beside_it_keeps_it_with_its_track_off_tidal(replaced):
    replaced.puts(*"12394", add=("4",))
    replaced.takes_off("account", "4")
    exited(sync())
    assert "4" in replaced.held and "t4" in replaced.provider.members


@pytest.mark.parametrize("seven", ("here", "gone", "deleted"))
@OFF
def test_a_second_row_of_the_recording_keeps_it(replaced, side, one, seven):
    """Either may be the track's, one that has left the playlist or the collection since among them. With
    both here and the track off Tidal, both stay and it stays off (R-3384)."""
    _same_isrc(replaced.world, isrc("4"), "7")
    replaced.world.account.catalog["7"] = "t4"
    replaced.puts(*"12397", add=("7",))
    exited(sync())
    if seven != "here":
        replaced.takes_off("rekordbox", "7")
    if seven == "deleted":
        replaced.world.sql("UPDATE djmdContent SET rb_local_deleted = 1 WHERE ID = '7'")
    replaced.takes_off(side, one)
    exited(sync())
    assert ("t4" in replaced.provider.members) is not (side == "account" and seven == "here")
    assert set("4").union("79") & set(replaced.held)
    if side == "account" and seven == "here":
        assert set("79") <= set(replaced.held)


def test_a_row_deleted_from_the_collection_too_says_nothing(replaced):
    """Its ISRC is not read, so the row it was put in for comes back."""
    replaced.takes_off("rekordbox", "9")
    replaced.world.sql("UPDATE djmdContent SET rb_local_deleted = 1 WHERE ID = '9'")
    _ends(replaced, "1234", "1234")


def test_another_row_deleted_with_a_track_of_its_own_says_nothing_of_it(four):
    four.puts(*"12348", add=("8",))
    exited(sync())
    _replaced(four, "12389", stays=True)
    exited(sync())
    four.takes_off("rekordbox", "9")
    four.world.sql("UPDATE djmdContent SET rb_local_deleted = 1 WHERE ID = '8'")
    four.takes_off("rekordbox", "8")
    exited(sync())
    assert not {"4", "9"} & set(four.held) and "t4" not in four.provider.members


@OFF
@pytest.mark.parametrize("file", ("there", "gone", "damaged"))
def test_a_row_whose_isrc_is_in_its_file_may_be_the_tracks(four, cfg, tmp_path, side, one, file):
    """7 is, and 9 is a second row of the recording: with 7's file not read nothing tells the two apart."""
    _replaced(four, "1237", new="7", stays=True)
    _untagged_row(cfg, "7", tmp_path, file_isrc=isrc("4"))
    exited(sync())
    _held(four, "1237", "1234")
    _same_isrc(four.world, isrc("4"), "9")
    four.world.account.catalog["9"] = "t4"
    four.right()
    four.puts(*"12379", add=("9",))
    exited(sync())
    audio = Path(cfg.library.root) / "Music" / "7.flac"
    if file == "gone":
        audio.unlink()
    elif file == "damaged":
        audio.write_bytes(b"not audio")
    four.takes_off(side, one)
    exited(sync())
    if side == "rekordbox":
        assert "7" in four.held and "t4" in four.provider.members
    else:
        assert {"7", "9"} <= set(four.held)


@OFF
@pytest.mark.parametrize("file", ("there", "gone"))
def test_a_row_linked_since_the_last_whole_sync_may_have_been_the_tracks(four, cfg, tmp_path, side, one, file):
    """7 was then, and a sync that skipped rekordbox linked it to another release, taken off since."""
    _replaced(four, "1237", new="7", stays=True)
    _untagged_row(cfg, "7", tmp_path, file_isrc=isrc("4"))
    exited(sync())
    _same_isrc(four.world, isrc("4"), "9")
    four.world.account.catalog["9"] = "t4"
    four.right()
    four.puts(*"12379", add=("9",))
    exited(sync())
    _held(four, "12379", "1234")
    four.right()
    four.world.codes["t4d"] = isrc("4")
    four.provider.members.append("t4d")
    _skipping("rekordbox")
    assert four.pair().links["t4d"] == "7"
    if file == "gone":
        (Path(cfg.library.root) / "Music" / "7.flac").unlink()
    four.right()
    four.provider.members.remove("t4d")
    four.takes_off(side, one)
    exited(sync())
    if side == "rekordbox":
        assert "7" in four.held and "t4" in four.provider.members
    else:
        assert {"7", "9"} <= set(four.held)


@OFF
@pytest.mark.parametrize("stands", ("here", "gone"))
def test_a_row_whose_file_says_it_has_no_isrc_is_not_the_tracks(replaced, cfg, tmp_path, side, one, stands):
    _untagged_row(cfg, "7", tmp_path, file_isrc=isrc("7"))
    audio = Path(cfg.library.root) / "Music" / "7.flac"
    audio.write_bytes(silent_flac())
    replaced.puts(*"12397", add=("7",))
    exited(sync())
    if stands == "gone":
        replaced.takes_off("rekordbox", "7")
    replaced.takes_off(side, one)
    _ends(replaced, "1237" if stands == "here" else "123", "123")


@OFF
def test_nor_is_a_row_with_a_track_of_its_own_whose_file_is_missing(replaced, side, one):
    replaced.world.sql("UPDATE djmdContent SET ISRC = '' WHERE ID = '2'")
    replaced.takes_off(side, one)
    _ends(replaced, "123", "123")


def test_a_track_tidal_lists_with_no_isrc_stays(replaced):
    replaced.world.codes["t4"] = ""
    replaced.takes_off("rekordbox", "9")
    _ends(replaced, "1234", "1234")


def test_a_row_of_another_isrc_than_the_one_it_was_put_in_for_stays(replaced):
    """Its track off Tidal, only the row left in the collection says what recording it was."""
    _same_isrc(replaced.world, isrc("5"), "4")
    replaced.takes_off("account", "4")
    _ends(replaced, "1239", "1234")


def test_a_track_the_service_withdrew_keeps_its_row(replaced):
    replaced.world.account.withdrawn.add("t4")
    replaced.takes_off("account", "4")
    _ends(replaced, "1239", "123")


@OFF
def test_a_short_listing_takes_nothing_off(replaced, side, one):
    _counts_one_more(replaced)
    replaced.takes_off(side, one)
    exited(sync())
    assert "".join(replaced.held) == ("1234" if side == "rekordbox" else "1239")
    assert ("t4" in replaced.provider.members) == (side == "rekordbox")
    _counts_as_listed(replaced)
    if side == "account":
        _ends(replaced, "123", "123")
    else:
        # A residual: the row put back then stays, until it is taken out itself.
        _ends(replaced, "1234", "1234")
        replaced.takes_off(side, "4")
        _ends(replaced, "123", "123")


@pytest.mark.parametrize("record", ("read", "unreadable"))
@OFF
def test_beside_a_stopped_sync_it_is_as_it_was(replaced, side, one, record):
    """What that sync left on each side is not all known, or not at all where its record does not read."""
    replaced.puts(*"51239", add=("5",))
    replaced.stopped_by(lands=True, rekordbox="skip", add=1)
    replaced.right()
    if record == "unreadable":
        for folder in (held_plan.carried_dir(), held_plan.carried_dir().parent):
            for kept in folder.glob("*"):
                if kept.is_file():
                    kept.write_text("{")
    replaced.takes_off(side, one)
    exited(sync())
    assert "t4" in replaced.provider.members
    assert set("49") & set(replaced.held)


def test_a_row_linked_to_another_track_of_the_recording_was_that_tracks(four):
    """4 taken out while its track did not read, and 9 is the other track's own row."""
    _same_isrc(four.world, isrc("4"), "9")
    four.world.codes["t9"] = isrc("4")
    four.provider.members.append("t9")
    four.puts(*"12349", add=("9",))
    exited(sync())
    assert four.pair().links["t9"] == "9"
    _reads(four, "4")
    four.takes_off("rekordbox", "4")
    exited(sync())
    assert "".join(four.held) == "1239"
    _reads(four)
    four.takes_off("rekordbox", "9")
    four.takes_off("account", "9")
    _ends(four, "1234", "1234")


def test_a_track_the_last_sync_did_not_have_on_tidal_is_new_there(four):
    """Added on Tidal before the row of its recording is taken out, which was no track's then."""
    _same_isrc(four.world, isrc("4"), "9")
    exited(sync())
    four.takes_off("rekordbox", "4")
    _ends(four, "123", "123")
    four.world.account.catalog.pop("9", None)
    four.puts(*"1239", add=("9",))
    exited(sync())
    _held(four, "1239", "123")
    four.provider.members.append("t4")
    four.world.dates["t4"] = soon(1)
    _rekordbox_removed(four.world, four.rekordbox, "9", soon(2))
    _ends(four, "1234", "1234")


def test_a_row_still_there_that_the_catalogue_names_no_more_was_not_taken_out(replaced):
    """Its track has no row here, and the one row of its ISRC never left."""
    replaced.world.account.catalog.pop("9")
    exited(sync())
    assert "t4" in replaced.provider.members and "9" in replaced.held


def test_a_second_row_there_the_catalogue_does_not_name_keeps_it(replaced):
    _same_isrc(replaced.world, isrc("4"), "7")
    replaced.world.account.catalog.pop("7")
    replaced.puts(*"12397", add=("7",))
    exited(sync())
    replaced.takes_off("rekordbox", "9")
    exited(sync())
    assert "t4" in replaced.provider.members and {"4", "7"} <= set(replaced.held)


def test_where_the_snapshot_does_not_say_whose_order_it_holds_tidals_leads_still(unordered):
    """R-3113's rule for the order is as it was: only which tracks each side held is read anew."""
    unordered.puts("912")
    exited(sync())
    unordered.not_told()
    unordered.world.rekordbox_add(unordered.rekordbox, "5")
    unordered.lists("512")
    unordered.syncs("512", "512")
