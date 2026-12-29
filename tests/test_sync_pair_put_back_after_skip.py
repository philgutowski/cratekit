"""R-3281: a track put back on Tidal after a sync that skipped Tidal took its row out of rekordbox stays on both sides. D1 applies."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta

import pytest

from cratekit.core.cause import CratekitError
from cratekit.modules.outbound import pairs
from cratekit.sync import pair_merge, pair_write
from tests._sync_builders import exited
from tests.test_rebuild import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_rebuild import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_rebuild import cfg as cfg  # noqa: PLC0414
from tests.test_rebuild import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_rebuild import library as library  # noqa: PLC0414
from tests.test_sync_pair import sync as gated
from tests.test_sync_pair_back import stored
from tests.test_sync_pair_discover import db as db  # noqa: PLC0414
from tests.test_sync_pair_discover import sync
from tests.test_sync_pair_discover import world as world  # noqa: PLC0414
from tests.test_sync_pair_failed_add_request import _settled_as
from tests.test_sync_pair_two_stops import Twice
from tests.test_sync_pair_two_stops import pair as pair  # noqa: PLC0414


def _soon(minutes: float) -> datetime:
    return datetime.now(UTC) + timedelta(minutes=minutes)


@pytest.fixture(params=(True, False), ids=("dated", "undated"))
def four(pair, request) -> Twice:
    """Synced whole as 1, 2, 3, 4, Tidal's date of each held, or none, as where that sync added them itself."""
    if request.param:
        pair.world.dates.update({f"t{one}": _soon(-60 * 24 * 9) for one in "1234"})
    pair.puts("1", "2", "3", "4", add=("3", "4"))
    exited(sync())
    if request.param:
        exited(sync())
    assert ("t3" in pair.pair().account_added) is request.param
    return pair


def _off_tidal(pair: Twice) -> None:
    pair.takes_off("account", "3")
    pair.world.dates.pop("t3", None)


def _back_on_tidal(pair: Twice, when: datetime | None) -> None:
    """Listed again last, as Tidal puts one back, dated so or not at all."""
    pair.provider.members.append("t3")
    if when is not None:
        pair.world.dates["t3"] = when


def _out_of_rekordbox(pair: Twice, when: datetime | None) -> None:
    """A person takes row 3 out, marked so at ``when``, or gone outright."""
    if when is None:
        pair.world.sql(
            "DELETE FROM djmdSongPlaylist WHERE PlaylistID = ? AND ContentID = '3' AND rb_local_deleted = 0",
            pair.rekordbox,
        )
        return
    pair.world.sql(
        "UPDATE djmdSongPlaylist SET rb_local_deleted = 1, updated_at = ? "
        "WHERE PlaylistID = ? AND ContentID = '3' AND rb_local_deleted = 0",
        stored(when), pair.rekordbox,
    )


def _taken_out_by_a_sync(pair: Twice, times: int = 1) -> None:
    """The card: 3 taken off Tidal by a person, and out of rekordbox by a sync with Tidal skipped."""
    _off_tidal(pair)
    for _ in range(times):
        exited(gated(account="skip"))
    assert pair.held == ["1", "2", "4"] and pair.provider.members == ["t1", "t2", "t4"]
    assert list(pair.pair().rows_out) == ["3"]


def _ends(pair: Twice, *order: str) -> dict:
    first = exited(sync())
    exited(sync())
    _settled_as(pair, *order)
    return first


@pytest.mark.parametrize("times", (1, 2))
def test_a_track_put_back_after_the_sync_that_took_its_row_out_stays(four, times):
    _taken_out_by_a_sync(four, times)
    _back_on_tidal(four, _soon(1))
    done = _ends(four, "1", "2", "4", "3")
    (call,) = [one for one in done["data"]["items"] if one["side"] == "merge"]
    assert (call["action"], call["added_on"]) == (pair_merge.ADDITION_LATER, "account")


@pytest.mark.parametrize("skipped", ("rekordbox", None))
def test_with_rekordbox_skipped_or_no_side_it_stays_as_before(four, skipped):
    _off_tidal(four)
    exited(gated(**({skipped: "skip"} if skipped else {})))
    assert not four.pair().rows_out
    _back_on_tidal(four, _soon(1))
    _ends(four, "1", "2", "4", "3")


def test_a_later_sync_that_skips_a_side_keeps_it_too(four):
    _taken_out_by_a_sync(four)
    _back_on_tidal(four, _soon(1))
    exited(gated(rekordbox="skip"))
    assert four.provider.members == ["t1", "t2", "t4", "t3"]
    _ends(four, "1", "2", "4", "3")


@pytest.mark.parametrize("when", (None, -60 * 24 * 3), ids=("no-date", "dated-before"))
def test_with_no_later_date_it_goes_as_before(four, when):
    """The second is an old list from Tidal, from before it was taken off."""
    _taken_out_by_a_sync(four)
    _back_on_tidal(four, None if when is None else _soon(when))
    _ends(four, "1", "2", "4")


@pytest.mark.parametrize("after, order", ((0, "124"), (1, "1243")))
def test_later_is_told_from_when_that_sync_read_the_list_and_not_when_it_wrote(four, after, order):
    _taken_out_by_a_sync(four)
    read = datetime.fromisoformat(four.pair().rows_out["3"])
    _back_on_tidal(four, read + timedelta(microseconds=after))
    _ends(four, *order)


def test_one_put_back_and_synced_then_taken_out_of_rekordbox_goes_off_tidal(four):
    _taken_out_by_a_sync(four)
    _back_on_tidal(four, _soon(1))
    _ends(four, "1", "2", "4", "3")
    assert not four.pair().rows_out
    _out_of_rekordbox(four, _soon(2))
    _ends(four, "1", "2", "4")


@pytest.mark.parametrize("four", (False,), indirect=True, ids=("undated",))
def test_a_row_a_person_took_out_goes_off_tidal_whatever_its_date(four):
    """That sync's own add is dated later than it may have finished by Tidal's clock."""
    four.world.dates["t3"] = _soon(1)
    _out_of_rekordbox(four, _soon(2))
    _ends(four, "1", "2", "4")


@pytest.mark.parametrize("back, order", ((1, "124"), (3, "1243")), ids=("removed-last", "put-back-last"))
def test_a_row_a_person_put_in_again_and_took_out_since_is_theirs(four, back, order):
    """The later of that removal and the put back on Tidal stands, with no sync between them."""
    _taken_out_by_a_sync(four)
    four.add("3")
    _out_of_rekordbox(four, _soon(2))
    _back_on_tidal(four, _soon(back))
    _ends(four, *order)


@pytest.mark.parametrize("gone", ("outright", "no-moment"))
def test_a_removal_rekordbox_kept_no_moment_for_keeps_the_track(four, gone):
    """With either time unknown the track stays, as ever (U202)."""
    _taken_out_by_a_sync(four)
    four.add("3")
    _out_of_rekordbox(four, None if gone == "outright" else _soon(2))
    four.world.sql(
        "UPDATE djmdSongPlaylist SET updated_at = NULL WHERE PlaylistID = ? AND ContentID = '3'", four.rekordbox
    )
    _back_on_tidal(four, _soon(1))
    _ends(four, "1", "2", "4", "3")


def test_another_row_a_person_took_out_since_says_nothing_of_this_one(four):
    _taken_out_by_a_sync(four)
    _back_on_tidal(four, _soon(1))
    four.add("5")
    four.world.sql(
        "UPDATE djmdSongPlaylist SET rb_local_deleted = 1, updated_at = ? WHERE PlaylistID = ? AND ContentID = '5'",
        stored(_soon(2)), four.rekordbox,
    )
    _ends(four, "1", "2", "4", "3")


@pytest.mark.parametrize("four", (False,), indirect=True, ids=("undated",))
@pytest.mark.parametrize("outright", (True, False), ids=("row-gone", "flagged"))
@pytest.mark.parametrize("how", ("by-a-sync", "by-hand"))
def test_a_row_there_again_at_a_skipped_sync_and_taken_out_since_goes_off_tidal(four, how, outright):
    _taken_out_by_a_sync(four)
    _back_on_tidal(four, _soon(1))
    if how == "by-hand":
        four.add("3")
    exited(gated(**{"account" if how == "by-a-sync" else "rekordbox": "skip"}))
    assert four.held == ["1", "2", "4", "3"] and not four.pair().rows_out
    _out_of_rekordbox(four, None if outright else _soon(2))
    _ends(four, "1", "2", "4")


def test_after_a_sync_that_stopped_it_stays_too(four):
    """It took the row out and then stopped at its add of 5 to Tidal."""
    _off_tidal(four)
    four.add("5")
    four.stopped_by(lands=False, add=1)
    four.right()
    assert four.held == ["1", "2", "4", "5"] and list(four.pair().rows_out) == ["3"]
    _back_on_tidal(four, _soon(1))
    exited(sync())
    exited(sync())
    assert sorted(four.held) == ["1", "2", "3", "4", "5"]
    assert sorted(four.provider.members) == ["t1", "t2", "t3", "t4", "t5"]


def test_a_sync_that_failed_just_after_its_commit_took_the_row_out_all_the_same(four, monkeypatch):
    _off_tidal(four)
    with monkeypatch.context() as broken:
        broken.setattr(pair_write, "_landed", lambda *_args: 1 / 0)
        code, envelope = gated(account="skip")
    assert code and envelope["outcome"] == "failed" and four.held == ["1", "2", "4"]
    _back_on_tidal(four, _soon(1))
    _ends(four, "1", "2", "4", "3")


# the record


def _edited(cfg, account_id: str, change) -> None:
    path = pairs.PairStore(cfg).path
    said = json.loads(path.read_text())
    change(said["pairs"][account_id])
    path.write_text(json.dumps(said))


@pytest.mark.parametrize("four", (False,), indirect=True, ids=("undated",))
def test_a_record_from_before_reads_as_it_did(four, cfg):
    _taken_out_by_a_sync(four)
    _edited(cfg, four.account_id, lambda one: one.pop("rows_out"))
    _back_on_tidal(four, _soon(1))
    _ends(four, "1", "2", "4")


@pytest.mark.parametrize("said", (["3"], {"3": 7}, {"3": ""}))
def test_rows_that_are_not_rows_refuse_the_record(four, cfg, said):
    _edited(cfg, four.account_id, lambda one: one.update(rows_out=said))
    with pytest.raises(CratekitError, match="which rows a sync took out"):
        pairs.PairStore(cfg).all()


def test_what_is_kept_of_a_row_is_dropped_once_it_stands_and_with_the_database(four, cfg):
    store = pairs.PairStore(cfg)
    store.took_out(four.account_id, ("2", "3"), at="2026-12-01T00:00:00+00:00")
    store.took_out(four.account_id, ("4",), at="", standing={"2"})
    assert dict(store.get(four.account_id).rows_out) == {"3": "2026-12-01T00:00:00+00:00"}
    store.took_out("no-such-pair", ("3",), at="2026-12-01T00:00:00+00:00")
    assert set(store.all()) == {four.account_id}
    held = store.get(four.account_id)
    assert not held.without_rekordbox("2026-12-02T00:00:00+00:00").rows_out
