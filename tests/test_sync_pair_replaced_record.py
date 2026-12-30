"""R-3195: a removal is read of a row put in for another only where the pair's record names it alone. D1 applies."""

from __future__ import annotations

import json
import wave
from pathlib import Path

import pytest

from cratekit.core import tags
from cratekit.modules.outbound import pairs
from cratekit.modules.outbound.service import UNREADABLE_CANDIDATE
from cratekit.sync import pair_write
from tests._sync_builders import exited
from tests.test_rebuild import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_rebuild import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_rebuild import cfg as cfg  # noqa: PLC0414
from tests.test_rebuild import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_rebuild import library as library  # noqa: PLC0414
from tests.test_sync_pair_after_restore import HOW, _copy, _pair
from tests.test_sync_pair_after_restore import _counts_one_more as _rekordbox_changes
from tests.test_sync_pair_after_restore import _replaced as _put_back
from tests.test_sync_pair_discover import db as db  # noqa: PLC0414
from tests.test_sync_pair_discover import isrc, sync
from tests.test_sync_pair_discover import world as world  # noqa: PLC0414
from tests.test_sync_pair_order_since import SIDES, _skipping
from tests.test_sync_pair_order_since import four as four  # noqa: PLC0414
from tests.test_sync_pair_replaced_moved import _counts_as_listed, _counts_one_more
from tests.test_sync_pair_replaced_moved import replaced as replaced  # noqa: PLC0414
from tests.test_sync_pair_replaced_off import OFF, _ends
from tests.test_sync_pair_two_stops import Twice
from tests.test_sync_pair_two_stops import pair as pair  # noqa: PLC0414
from tests.test_sync_pair_unread_first import _same_isrc
from tests.test_sync_pair_unread_replaced import _held, _replaced


def _wav(path: Path) -> None:
    with wave.open(str(path), "wb") as out:
        out.setnchannels(2)
        out.setsampwidth(2)
        out.setframerate(44100)
        out.writeframes(bytes(44100))


def _in_a_wav(pair: Twice, row: str) -> Path:
    """The row's ISRC, 4's, in its file and nowhere else."""
    audio = Path(pair.world.cfg.library.root) / "Music" / f"{row}.wav"
    audio.parent.mkdir(parents=True, exist_ok=True)
    _wav(audio)
    assert tags.write_tags(audio, {"isrc": isrc("4")})
    pair.world.sql("UPDATE djmdContent SET ISRC = '', FolderPath = ? WHERE ID = ?", str(audio), row)
    return audio


def _loses_its_isrc(pair: Twice, row: str, how: str) -> None:
    audio = Path(pair.world.cfg.library.root) / "Music" / f"{row}.wav"
    if how == "cut-short":
        whole = audio.read_bytes()
        audio.write_bytes(whole[: len(whole) // 2])
    elif how == "saved-again-without-its-tags":
        _wav(audio)
    elif how == "gone":
        audio.unlink()
    elif how == "given-another":
        _same_isrc(pair.world, isrc("6"), row)


LOST = pytest.mark.parametrize("how", ("cut-short", "saved-again-without-its-tags", "gone", "given-another"))


def _beside(pair: Twice, row: str, order: str) -> None:
    """A second row of 4's recording is put in the playlist."""
    _same_isrc(pair.world, isrc("4"), row)
    pair.world.account.catalog[row] = "t4"
    pair.puts(*order, add=(row,))


def _nothing_came_off(pair: Twice, side: str, *, stands: str = "7") -> None:
    if side == "rekordbox":
        assert stands in pair.held and "t4" in pair.provider.members
    else:
        assert {stands, "9"} <= set(pair.held)


def _document(pair: Twice) -> tuple[Path, dict]:
    path = pairs.PairStore(pair.world.cfg).path
    return path, json.loads(path.read_text())


def _recorded(pair: Twice) -> dict[str, set[str]]:
    return {track: set(rows) for track, rows in pair.pair().matched.items()}


def _records(pair: Twice, matched) -> None:
    """The record as written says these rows, or none where None."""
    path, document = _document(pair)
    for held in document["pairs"].values():
        del held["matched"]
        if matched is not None:
            held["matched"] = matched
    path.write_text(json.dumps(document))


@pytest.fixture
def two(four) -> Twice:
    """7 put in for 4 and synced, its ISRC in its file alone, then 9 beside it, not synced."""
    _replaced(four, "1237", new="7", stays=True)
    _in_a_wav(four, "7")
    exited(sync())
    _held(four, "1237", "1234")
    assert _recorded(four)["t4"] == {"7"}
    _beside(four, "9", "12379")
    return four


@OFF
@LOST
@pytest.mark.parametrize("between", (False, True))
def test_a_row_whose_file_lost_its_isrc_since_may_be_the_tracks(two, side, one, how, between):
    """7 is the track's, whatever its file says now, and a sync after it lost it does not forget it."""
    exited(sync())
    _loses_its_isrc(two, "7", how)
    if between:
        two.puts(*"123795", add=("5",))
        exited(sync())
        assert _recorded(two)["t4"] == {"7", "9"}
        two.right()
    two.takes_off(side, one)
    exited(sync())
    _nothing_came_off(two, side)


@OFF
@LOST
@pytest.mark.parametrize("last", ("skips-rekordbox", "skips-tidal", "stops"))
def test_so_it_may_where_the_last_sync_to_read_it_was_not_whole(replaced, side, one, how, last):
    """It recorded no snapshot, and still says what it read of 7, put in beside 9."""
    _beside(replaced, "7", "123975")
    _in_a_wav(replaced, "7")
    replaced.puts(*"123975", add=("5",))
    if last == "stops":
        replaced.stopped_by(lands=False, add=1)
    else:
        _skipping("rekordbox" if last == "skips-rekordbox" else "account")
    assert _recorded(replaced)["t4"] == {"7", "9"}
    _loses_its_isrc(replaced, "7", how)
    replaced.right()
    if last == "stops":
        exited(sync())
        replaced.right()
    replaced.takes_off(side, one)
    exited(sync())
    _nothing_came_off(replaced, side)


@OFF
@pytest.mark.parametrize("how", ("cut-short", "saved-again-without-its-tags", "gone"))
def test_a_row_put_in_since_whose_isrc_is_not_read_may_be_the_tracks(replaced, side, one, how):
    """No sync read it, so it is not known to be none of the track's."""
    _beside(replaced, "7", "12397")
    _in_a_wav(replaced, "7")
    _loses_its_isrc(replaced, "7", how)
    replaced.takes_off(side, one)
    exited(sync())
    assert "t4" in replaced.provider.members and "7" in replaced.held


@OFF
@pytest.mark.parametrize("before", ("beside", "put-in-with-it"))
def test_a_row_no_sync_could_read_may_be_the_tracks(four, side, one, before):
    """Its file comes back since with no ISRC, which says nothing of what it carried."""
    if before == "beside":
        _replaced(four, "1239", stays=True)
        exited(sync())
        four.right()
        _beside(four, "7", "12397")
    else:
        _replaced(four, "1239", stays=True)
        _beside(four, "7", "12397")
    audio = _in_a_wav(four, "7")
    audio.unlink()
    exited(sync())
    assert _recorded(four)["t4"] == {"7", "9"}
    _wav(audio)
    four.takes_off(side, one)
    exited(sync())
    _nothing_came_off(four, side)


@OFF
@pytest.mark.parametrize("way", ("out-and-back", "an-older-pairs-file"))
@pytest.mark.parametrize("row", ("9", "4"))
def test_a_second_row_no_sync_can_know_again_ends_as_beside_one_never_replaced(four, side, one, way, row):
    """A residual: 7 stands with no track, the one put in for 4 taken as 4 itself, never replaced, is."""
    if row == "9":
        _replaced(four, "1239", stays=True)
        exited(sync())
        four.right()
    path, before = _document(four)
    _beside(four, "7", f"123{row}7")
    _in_a_wav(four, "7")
    exited(sync())
    if way == "out-and-back":
        four.takes_off("rekordbox", "7")
        exited(sync())
        _loses_its_isrc(four, "7", "saved-again-without-its-tags")
        four.puts(*f"123{row}7", add=("7",))
        exited(sync())
        _held(four, f"123{row}7", "1234")
        four.right()
    else:
        path.write_text(json.dumps(before))
        four.world.account.catalog.pop("7")
        _loses_its_isrc(four, "7", "given-another")
    four.takes_off(side, row if side == "rekordbox" else one)
    exited(sync())
    assert not {row, "4"} & set(four.held) and "7" in four.held
    assert "t4" not in four.provider.members


SKIPS = pytest.mark.parametrize("skips", (("rekordbox",), ("account",), ("rekordbox", "account")), ids="+".join)


def _withdrawn(pair: Twice) -> None:
    pair.world.account.withdrawn.add("t4")
    pair.takes_off("account", "4")


@SKIPS
def test_a_track_withdrawn_at_a_skipped_sync_and_offered_again_was_not_taken_off(replaced, skips):
    """No snapshot says it was kept. A row never replaced is taken out here, R-3095."""
    _withdrawn(replaced)
    for side in skips:
        _skipping(side)
        assert "".join(replaced.held) == "1239"
        assert _recorded(replaced)["t4"] == {"4", "9"}
        replaced.right()
    replaced.world.account.withdrawn.discard("t4")
    _ends(replaced, "1239", "1234")


@OFF
@SKIPS
def test_listed_again_and_synced_it_comes_off_as_before(replaced, side, one, skips):
    _withdrawn(replaced)
    for skipped in skips:
        _skipping(skipped)
        replaced.right()
    replaced.world.account.withdrawn.discard("t4")
    replaced.provider.members.append("t4")
    exited(sync())
    assert _recorded(replaced)["t4"] == {"9"}
    replaced.right()
    replaced.takes_off(side, one)
    _ends(replaced, "123", "123")


@pytest.mark.parametrize("unseen", ("file-gone", "no-answer", "isrc-cleared", "short-list"))
@pytest.mark.parametrize("skipped", SIDES)
@pytest.mark.parametrize("offered", (False, True))
def test_so_it_is_where_that_sync_could_not_tell(replaced, unseen, skipped, offered):
    """A whole list and a row read as the track are each asked for, whatever the service offers then."""
    if unseen == "file-gone":
        audio = _in_a_wav(replaced, "9")
        exited(sync())
        replaced.right()
        assert _recorded(replaced)["t4"] == {"9"}
        away = audio.rename(audio.with_suffix(".away"))
    elif unseen == "no-answer":
        del replaced.world.account.catalog["9"]
        replaced.world.account.reasons["9"] = f"a candidate {UNREADABLE_CANDIDATE}"
    elif unseen == "isrc-cleared":
        replaced.world.sql("UPDATE djmdContent SET ISRC = '' WHERE ID = '9'")
    else:
        # With something to write: one with nothing records nothing, a residual.
        _counts_one_more(replaced)
        replaced.puts(*"12395", add=("5",))
    _withdrawn(replaced)
    if offered:
        replaced.world.account.withdrawn.discard("t4")
    _skipping(skipped)
    assert _recorded(replaced)["t4"] == {"4", "9"}
    replaced.right()
    if unseen == "file-gone":
        away.rename(audio)
    elif unseen == "no-answer":
        replaced.world.account.catalog["9"] = "t4"
        del replaced.world.account.reasons["9"]
    elif unseen == "isrc-cleared":
        _same_isrc(replaced.world, isrc("4"), "9")
    else:
        _counts_as_listed(replaced)
    replaced.world.account.withdrawn.discard("t4")
    exited(sync())
    assert "9" in replaced.held and "t4" in replaced.provider.members


@pytest.mark.parametrize("skipped", SIDES)
def test_so_it_is_where_the_service_did_not_say_whether_it_offers_it(replaced, skipped):
    """The third, missing alone."""
    replaced.world.account.offer_unknown.add("t4")
    replaced.takes_off("account", "4")
    _skipping(skipped)
    assert _recorded(replaced)["t4"] == {"4", "9"}
    replaced.right()
    replaced.world.account.offer_unknown.discard("t4")
    _ends(replaced, "1239", "1234")


@OFF
@pytest.mark.parametrize("skipped", SIDES)
def test_a_track_tidal_lists_with_no_title_then_is_not_one_off_it(replaced, side, one, skipped):
    replaced.puts(*"12395", add=("5",))
    replaced.world.unreadable = {"t4"}
    _skipping(skipped)
    assert _recorded(replaced)["t4"] == {"9"}
    replaced.right()
    replaced.world.unreadable = set()
    replaced.takes_off(side, one)
    _ends(replaced, "1235", "1235")


@pytest.mark.parametrize("between", ("no-sync", "both-skipped", "short-list-nothing-to-write"))
@pytest.mark.parametrize("row", ("9", "4"))
def test_one_withdrawn_and_offered_again_that_no_sync_recorded_is_as_one_never_replaced(four, row, between):
    """A residual: it stands as one a person took off does, and nothing was written that says other."""
    if row == "9":
        _replaced(four, "1239", stays=True)
        exited(sync())
        four.right()
    _withdrawn(four)
    if between == "both-skipped":
        exited(sync(rekordbox="skip", account="skip"))
    elif between == "short-list-nothing-to-write":
        _counts_one_more(four)
        exited(sync())
        _counts_as_listed(four)
    four.right()
    four.world.account.withdrawn.discard("t4")
    _ends(four, "123", "123")


# What the record says, and where it is not to be trusted


@OFF
def test_one_put_beside_it_first_and_left_alone_later_is_its_tracks(four, side, one):
    _beside(four, "9", "12349")
    exited(sync())
    assert _recorded(four)["t4"] == {"4", "9"}
    four.takes_off("rekordbox", "4")
    exited(sync())
    _held(four, "1239", "1234")
    assert _recorded(four)["t4"] == {"9"}
    four.takes_off(side, one)
    _ends(four, "123", "123")


@OFF
def test_one_put_in_for_one_put_in_is_its_tracks(replaced, side, one):
    _replaced(replaced, "1238", old="9", new="8", stays=True)
    exited(sync())
    _held(replaced, "1238", "1234")
    replaced.takes_off(side, "8" if side == "rekordbox" else one)
    _ends(replaced, "123", "123")


@OFF
def test_a_track_added_with_its_row_since_is_as_the_others(four, side, one):
    """A sync that brings the row in records it too."""
    four.provider.members.append("t5")
    exited(sync())
    _held(four, "12345", "12345")
    assert _recorded(four)["t5"] == {"5"}
    _same_isrc(four.world, isrc("5"), "9")
    four.world.account.catalog["9"] = "t5"
    four.right()
    four.takes_off("rekordbox", "5")
    four.puts(*"12349", add=("9",))
    exited(sync())
    four.takes_off(side, "9" if side == "rekordbox" else "5")
    _ends(four, "1234", "1234")


@OFF
@pytest.mark.parametrize(
    "matched",
    (
        None,
        [],
        {"t4": ["9"]},
        {"t4": {}},
        {"t4": {"9": 1}},
        {"t4": {"9": "", "8": ""}},
        {"t4": {"8": ""}},
        {"t4": {"9": "another-row"}},
    ),
)
def test_with_no_record_that_names_it_alone_it_is_as_it_was(replaced, side, one, matched):
    """None, as an older Cratekit leaves it, one that does not read, or one of two rows."""
    _records(replaced, matched)
    replaced.takes_off(side, one)
    _ends(replaced, "1234" if side == "rekordbox" else "1239", "1234")


def test_one_the_record_names_for_two_tracks_taken_out_of_rekordbox_is_as_it_was(replaced):
    _records(replaced, {"t4": {"9": ""}, "t3": {"9": ""}})
    replaced.takes_off("rekordbox", "9")
    _ends(replaced, "1234", "1234")


def test_a_track_off_tidal_stays_off_with_its_row_named_for_two_tracks(replaced):
    """The row stays, since it may have been put in for the other (R-3398)."""
    _records(replaced, {"t4": {"9": ""}, "t3": {"9": ""}})
    replaced.takes_off("account", "4")
    _ends(replaced, "1239", "123")


@OFF
def test_a_sync_after_one_that_kept_no_record_does_not_make_it_up(two, side, one):
    """An older Cratekit drops it, and which of the two was put in first is then not known."""
    exited(sync())
    _records(two, None)
    _loses_its_isrc(two, "7", "saved-again-without-its-tags")
    two.puts(*"123795", add=("5",))
    exited(sync())
    assert "t4" not in _recorded(two) and _recorded(two)["t5"] == {"5"}
    two.right()
    two.takes_off(side, one)
    exited(sync())
    _nothing_came_off(two, side)


def test_a_pair_taken_apart_and_paired_again_keeps_none(replaced):
    store = pairs.PairStore(replaced.world.cfg)
    held = replaced.pair()
    assert held.matched
    store.unmark(held.account_id, held.rekordbox_id)
    assert not store.mark(held.account_id, held.rekordbox_id, name=held.name).matched


@OFF
def test_a_playlist_named_again_keeps_it(replaced, side, one):
    replaced.world.sql("UPDATE djmdPlaylist SET Name = 'Sample Second' WHERE ID = ?", replaced.rekordbox)
    exited(sync())
    replaced.takes_off(side, one)
    _ends(replaced, "123", "123")


@OFF
def test_a_pairs_file_put_back_from_before_a_second_row_does_not_say_it_was_alone(replaced, side, one):
    path, before = _document(replaced)
    _beside(replaced, "7", "12397")
    _in_a_wav(replaced, "7")
    exited(sync())
    path.write_text(json.dumps(before))
    _loses_its_isrc(replaced, "7", "saved-again-without-its-tags")
    replaced.takes_off(side, one)
    exited(sync())
    assert "t4" in replaced.provider.members and "7" in replaced.held


@OFF
def test_another_row_given_its_id_is_not_it(replaced, side, one):
    """The first left the collection, and one made since stands under the same number."""
    replaced.world.sql("UPDATE djmdContent SET UUID = 'made-since' WHERE ID = '9'")
    replaced.takes_off(side, one)
    _ends(replaced, "1234" if side == "rekordbox" else "1239", "1234")


@pytest.mark.parametrize("skipped", SIDES)
def test_nor_is_it_after_a_sync_that_skipped_a_side(replaced, skipped):
    replaced.world.sql("UPDATE djmdContent SET UUID = 'made-since' WHERE ID = '9'")
    replaced.puts(*"12395", add=("5",))
    _skipping(skipped)
    replaced.takes_off("rekordbox", "9")
    exited(sync())
    assert "4" in replaced.held and "t4" in replaced.provider.members


def test_a_sync_reads_another_row_given_its_id_anew(replaced):
    """Of another recording, it is named for none, whatever the record said of the first."""
    replaced.world.sql("UPDATE djmdContent SET UUID = 'made-since', ISRC = ? WHERE ID = '9'", isrc("8"))
    replaced.world.account.catalog.pop("9")
    replaced.provider.members.append("t8")
    exited(sync())
    assert "9" not in _recorded(replaced).get("t4", ())


def test_it_back_under_another_id_is_another_row(replaced):
    """Taken out of the collection and brought in again, no sync has read it as the track's."""
    replaced.takes_off("rekordbox", "9")
    replaced.world.sql("UPDATE djmdContent SET rb_local_deleted = 1 WHERE ID = '9'")
    _beside(replaced, "8", "1238")
    replaced.takes_off("account", "4")
    _ends(replaced, "1238", "1234")


@OFF
def test_once_a_sync_has_read_it_so_it_is_the_tracks_again(replaced, side, one):
    replaced.takes_off("rekordbox", "9")
    replaced.world.sql("UPDATE djmdContent SET rb_local_deleted = 1 WHERE ID = '9'")
    _beside(replaced, "8", "1238")
    exited(sync())
    assert _recorded(replaced)["t4"] == {"8"}
    replaced.takes_off(side, "8" if side == "rekordbox" else one)
    _ends(replaced, "123", "123")


# The rekordbox database replaced since by an older one (U1220)


@OFF
@HOW
@pytest.mark.parametrize("skipped", (None, *SIDES))
def test_an_older_database_put_back_lets_go_of_it_and_nothing_comes_off(replaced, side, one, how, skipped):
    """The row was put in, a copy kept, and a removal synced: it is back, no removal, and has no record since."""
    exited(sync())
    replaced.right()
    held = _copy(replaced.world)
    replaced.takes_off(side, one)
    _rekordbox_changes(replaced.world)
    _ends(replaced, "123", "123")
    _put_back(replaced, held, how)
    if skipped:
        _skipping(skipped)
        assert not _recorded(replaced).get("t4")
        replaced.right()
    exited(sync())
    _held(replaced, "1239", "1234")
    assert not _recorded(replaced).get("t4")
    replaced.right()
    replaced.takes_off(side, one)
    _ends(replaced, "1234" if side == "rekordbox" else "1239", "1234")


@OFF
@HOW
def test_one_put_back_from_before_it_was_put_in_is_read_of_the_row_there(four, side, one, how):
    held = _copy(four.world)
    _rekordbox_changes(four.world)
    _replaced(four, "1239", stays=True)
    exited(sync())
    assert _recorded(four)["t4"] == {"9"}
    _put_back(four, held, how)
    exited(sync())
    _held(four, "1234", "1234")
    assert _recorded(four)["t4"] == {"4"}
    four.right()
    four.takes_off(side, "4")
    _ends(four, "123", "123")


def test_what_a_sync_saw_of_a_row_is_kept_with_the_count_of_the_database_it_saw(replaced, monkeypatch):
    """Stopped before it keeps anything else, or an older database put back after would not be told from it."""
    held = _copy(replaced.world)
    _rekordbox_changes(replaced.world)
    _beside(replaced, "7", "12397")
    replaced.provider.members.append("t5")

    def stops(*_said, **_kwargs):
        raise OSError("stopped here")

    with monkeypatch.context() as here:
        here.setattr(pair_write, "_order_kept", stops)
        assert sync()[0] != 0
    assert _recorded(replaced)["t4"] == {"7", "9"}
    _put_back(replaced, held, "by-hand")
    exited(sync())
    _held(replaced, "12395", "12345")
    assert not _recorded(replaced).get("t4") and _pair(replaced.world.cfg, replaced.account_id).counted is not None
