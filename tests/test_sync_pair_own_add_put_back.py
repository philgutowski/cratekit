"""R-3355: a track the last whole sync put on Tidal itself, taken off both sides and put back there by a person, stays. D1 applies."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta

import pytest

from cratekit.modules.outbound import pairs
from cratekit.sync import pair_merge
from tests._sync_builders import exited
from tests.test_rebuild import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_rebuild import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_rebuild import cfg as cfg  # noqa: PLC0414
from tests.test_rebuild import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_rebuild import library as library  # noqa: PLC0414
from tests.test_sync_pair import sync as gated
from tests.test_sync_pair_discover import db as db  # noqa: PLC0414
from tests.test_sync_pair_discover import isrc, sync
from tests.test_sync_pair_discover import world as world  # noqa: PLC0414
from tests.test_sync_pair_failed_add_request import _settled_as
from tests.test_sync_pair_own_add_dated import OVER, Dated, DatingPlaylist
from tests.test_sync_pair_own_add_dated import pair as pair  # noqa: PLC0414
from tests.test_sync_pair_own_add_skipped import LONG_AGO
from tests.test_sync_pair_put_back_after_skip import _edited, _out_of_rekordbox, _soon

#: Tidal's clock beside this machine's, in minutes.
CLOCKS = pytest.mark.parametrize("ahead", (0, 60, -60), ids=("clocks-level", "tidal-ahead", "tidal-behind"))
OUTRIGHT = pytest.mark.parametrize("outright", (False, True), ids=("flagged", "row-gone"))


def _put_there(pair: Dated, *order: str, ahead: int = 0) -> dict:
    """1 and 2 there long since, and 3 and 4 put in rekordbox by hand, which this whole sync puts on Tidal: what it holds of them."""
    provider = pair.provider
    pair.world.dates.update(dict.fromkeys(("t1", "t2"), datetime.now(UTC) + LONG_AGO))
    provider.last, provider.ahead = datetime.now(UTC) + LONG_AGO, timedelta(minutes=ahead)
    pair.puts(*(order or "1234"), add=("3", "4"))
    exited(sync())
    pair.right()
    assert sorted(provider.members) == ["t1", "t2", "t3", "t4"] and "t3" not in pair.pair().account_added
    return dict(pair.pair().own_dated)


def _off_tidal(pair: Dated, row: str = "3") -> None:
    pair.takes_off("account", row)
    pair.world.dates.pop(f"t{row}")


def _on_tidal(pair: Dated, minutes: float, row: str = "3") -> None:
    """Put back there by a person so many minutes from now, dated by Tidal's own clock."""
    pair.provider.members.append(f"t{row}")
    pair.provider.stamps(f"t{row}", timedelta(minutes=minutes))


def _off_both(pair: Dated, minutes: float | None) -> None:
    _off_tidal(pair)
    _out_of_rekordbox(pair, None if minutes is None else _soon(minutes))


def _ends(pair: Dated, *order: str) -> list[dict]:
    """Two whole syncs end so, each reading Tidal as a new process would: what the first said of a track changed on both."""
    pair.right()
    done = exited(sync())
    pair.right()
    exited(sync())
    _settled_as(pair, *order)
    return [one for one in done["data"]["items"] if one["side"] == "merge"]


@CLOCKS
@OUTRIGHT
@pytest.mark.parametrize("order", ("1234", "1324"), ids=("added-last", "put-in-order-after-the-add"))
def test_one_taken_off_both_sides_and_put_back_on_tidal_stays(pair, ahead, outright, order):
    """The card, where neither side had it."""
    held = _put_there(pair, *order, ahead=ahead)
    assert set(held) == {"t3", "t4"}
    assert datetime.fromisoformat(held["t3"][pairs.OWN_AT]) == pair.provider.last + OVER
    _off_both(pair, None if outright else 3)
    _on_tidal(pair, 6)
    (call,) = _ends(pair, "1", "2", "4", "3")
    assert call["added_on"] == "account"


@CLOCKS
def test_the_same_past_one_more_whole_sync_stays_as_before(pair, ahead):
    _put_there(pair, ahead=ahead)
    exited(sync())
    assert "t3" in pair.pair().account_added and not pair.pair().own_dated
    _off_both(pair, 3)
    _on_tidal(pair, 66)
    _ends(pair, "1", "2", "4", "3")


@CLOCKS
@OUTRIGHT
def test_one_still_listed_by_an_old_list_goes_as_before(pair, ahead, outright):
    """Its date is that sync's own add's, half a minute past the playlist's at most."""
    pair.provider.later = timedelta(seconds=30)
    _put_there(pair, ahead=ahead)
    _out_of_rekordbox(pair, None if outright else _soon(3))
    assert not _ends(pair, "1", "2", "4")


@CLOCKS
def test_its_row_gone_outright_after_the_put_back_stays_once_and_is_named(pair, ahead):
    """Rekordbox keeps no time of it, so which came last is not known and the track stays (U202). Taken out again, it goes."""
    _put_there(pair, ahead=ahead)
    _off_tidal(pair)
    _on_tidal(pair, 6)
    _out_of_rekordbox(pair, None)
    (call,) = _ends(pair, "1", "2", "4", "3")
    assert (call["action"], call["added_on"]) == (pair_merge.TIME_UNKNOWN, "account")
    _out_of_rekordbox(pair, None)
    assert not _ends(pair, "1", "2", "4")


@CLOCKS
@pytest.mark.parametrize("first", ("off-both", "off-tidal"))
def test_its_row_marked_taken_out_after_the_put_back_goes_as_before(pair, ahead, first):
    """The later of the two stands, whatever Tidal's clock says beside this one."""
    _put_there(pair, ahead=ahead)
    _off_tidal(pair)
    if first == "off-both":
        _out_of_rekordbox(pair, None)
        pair.add("3")
    _on_tidal(pair, 6)
    _out_of_rekordbox(pair, _soon(8))
    _ends(pair, "1", "2", "4")


@pytest.mark.parametrize("back, order", ((8, "124"), (12, "1243")), ids=("removed-last", "put-back-last"))
def test_another_row_of_its_recording_a_person_put_in_and_took_out_is_weighed_too(pair, back, order):
    """9 is put in for 3, with 3 gone outright, so 9's removal is the only one that says when."""
    pair.world.codes["t3"] = isrc("3")
    _put_there(pair)
    _off_both(pair, None)
    pair.world.sql("UPDATE djmdContent SET ISRC = ? WHERE ID = '9'", isrc("3"))
    pair.add("9")
    _out_of_rekordbox(pair, _soon(10), "9")
    _on_tidal(pair, back)
    _ends(pair, *order)


@CLOCKS
def test_one_put_back_too_soon_to_tell_from_that_syncs_add_goes_as_before(pair, ahead):
    _put_there(pair, ahead=ahead)
    _off_both(pair, 0)
    _on_tidal(pair, 0.8)
    assert not _ends(pair, "1", "2", "4")


@pytest.mark.parametrize("said", ("lags", "silent"))
def test_where_tidals_answer_gave_no_date_it_goes_as_before(pair, said):
    setattr(pair.provider, said, True)
    assert _put_there(pair) == {}
    _off_both(pair, 3)
    _on_tidal(pair, 6)
    assert not _ends(pair, "1", "2", "4")


def test_one_listed_with_no_date_goes_as_before(pair):
    _put_there(pair)
    _off_both(pair, 3)
    pair.provider.members.append("t3")
    assert not _ends(pair, "1", "2", "4")


@CLOCKS
@OUTRIGHT
def test_one_a_later_sync_put_there_again_itself_is_that_syncs_own(pair, ahead, outright):
    """That sync skips rekordbox, so records no snapshot, and its add is dated later than the first's."""
    _put_there(pair, ahead=ahead)
    _off_both(pair, None)
    pair.add("3")
    pair.right()
    pair.provider.ahead += timedelta(minutes=30)
    exited(gated(rekordbox="skip"))
    assert "t3" in pair.provider.members and set(pair.pair().own_dated) == {"t4"}
    _out_of_rekordbox(pair, None if outright else _soon(3))
    assert not _ends(pair, "1", "2", "4")


@OUTRIGHT
def test_a_row_a_sync_took_out_put_in_again_and_taken_out_by_a_person_goes_as_before(pair, outright):
    """R-3281 answers for that one."""
    _put_there(pair)
    _off_tidal(pair)
    exited(gated(account="skip"))
    assert list(pair.pair().rows_out) == ["3"]
    _on_tidal(pair, 6)
    pair.right()
    exited(gated(account="skip"))
    assert pair.held == ["1", "2", "4", "3"]
    _out_of_rekordbox(pair, None if outright else _soon(8))
    _ends(pair, "1", "2", "4")


def test_one_a_stopped_sync_had_back_on_both_sides_is_put_back_no_more(pair):
    """That stop is read for what each side held, and its row taken out since is all that changed."""
    _put_there(pair)
    _off_tidal(pair)
    _on_tidal(pair, 6)
    pair.right()
    pair.add("5")
    pair.stopped_by(lands=True, add=1)
    pair.right()
    _out_of_rekordbox(pair, None)
    _ends(pair, "1", "2", "4", "5")


# the first tracks on an empty playlist (R-3379)


def _emptied(pair: Dated, *, ahead: int = 0) -> None:
    """1 and 2 taken off both sides by a person and synced, so Tidal says no date of the playlist, only when it changed."""
    provider = pair.provider
    provider.ahead = timedelta(minutes=ahead)
    for row in "12":
        pair.takes_off("account", row)
        pair.takes_off("rekordbox", row)
    provider.last, provider.updated = None, provider.now - timedelta(minutes=5)
    pair.right()
    exited(sync())
    assert not provider.members and not pair.held


def _made(pair: Dated, *, ahead: int = 0) -> None:
    """The next sync makes the playlist on Tidal itself, for the one playlist rekordbox has."""
    world, provider = pair.world, pair.provider
    provider.ahead = timedelta(minutes=ahead)
    ((gig,),) = world.sql("SELECT ParentID FROM djmdPlaylist WHERE ID = ?", pair.rekordbox)
    world.delete_rekordbox(pair.rekordbox)
    del world.account.titles[pair.account_id]
    pairs.PairStore(world.cfg).set_aside()
    real = world.account.create_playlist

    def create(name: str) -> str:
        pair.account_id = real(name)
        provider.members = world.account.playlists[pair.account_id]
        provider.last, provider.updated = None, provider.now
        return pair.account_id

    pair.monkeypatch.setattr(world.account, "create_playlist", create)
    pair.rekordbox = world.playlist("Closer", under=gig)


def _filled(pair: Dated, first, *, ahead: int = 0) -> dict:
    """An empty playlist this whole sync puts 1 to 4 on: what it holds of them."""
    first(pair, ahead=ahead)
    pair.puts(*"1234", add=tuple("1234"))
    exited(sync())
    pair.right()
    assert pair.provider.members == ["t1", "t2", "t3", "t4"]
    return dict(pair.pair().own_dated)


FIRST = pytest.mark.parametrize("first", (_emptied, _made), ids=("emptied-by-hand", "made-by-that-sync"))


@FIRST
@CLOCKS
@OUTRIGHT
def test_one_of_the_first_on_an_empty_playlist_taken_off_both_and_put_back_on_tidal_stays(pair, first, ahead, outright):
    """The card, where neither side had it."""
    assert set(_filled(pair, first, ahead=ahead)) == {"t1", "t2", "t3", "t4"}
    _off_both(pair, None if outright else 3)
    _on_tidal(pair, 6)
    (call,) = _ends(pair, "1", "2", "4", "3")
    assert call["added_on"] == "account"


@FIRST
def test_one_of_the_first_past_one_more_whole_sync_stays_as_before(pair, first):
    _filled(pair, first)
    exited(sync())
    assert "t3" in pair.pair().account_added and not pair.pair().own_dated
    _off_both(pair, 3)
    _on_tidal(pair, 66)
    _ends(pair, "1", "2", "4", "3")


@FIRST
@CLOCKS
@OUTRIGHT
def test_one_of_the_first_still_listed_by_an_old_list_goes_as_before(pair, first, ahead, outright):
    pair.provider.later = timedelta(seconds=30)
    _filled(pair, first, ahead=ahead)
    _out_of_rekordbox(pair, None if outright else _soon(3))
    assert not _ends(pair, "1", "2", "4")


@FIRST
@CLOCKS
def test_one_of_the_first_marked_taken_out_after_the_put_back_goes(pair, first, ahead):
    _filled(pair, first, ahead=ahead)
    _off_tidal(pair)
    _on_tidal(pair, 6)
    _out_of_rekordbox(pair, _soon(8))
    _ends(pair, "1", "2", "4")


@CLOCKS
@OUTRIGHT
def test_one_put_on_a_playlist_served_from_before_a_person_emptied_it_is_that_syncs_own(pair, monkeypatch, ahead, outright):
    """That reading dates 1 and 2 of then and counts as many as were added, so 3 would be read as put back by a person."""
    provider = pair.provider
    _emptied(pair, ahead=ahead)
    pair.puts("3", "4", add=("3", "4"))
    added = DatingPlaylist.add

    def from_before(one, media_ids, allow_duplicates: bool = False) -> list[str]:
        said = added(one, media_ids)
        one.last_item_added_at = one.last_updated = provider.now - timedelta(minutes=30)
        return said

    with monkeypatch.context() as served:
        served.setattr(DatingPlaylist, "add", from_before)
        exited(sync())
    assert provider.members == ["t3", "t4"] and not pair.pair().own_dated
    _out_of_rekordbox(pair, None if outright else _soon(3))
    assert not _ends(pair, "4")


# the record


@pytest.mark.parametrize("said", (None, ["t3"], {"t3": "x"}, {"t3": {pairs.OWN_AT: "x", pairs.OWN_ASKED: "y"}}, {"t3": {}}))
def test_a_record_from_before_or_one_that_does_not_read_is_as_before(pair, cfg, said):
    _put_there(pair)
    _edited(cfg, pair.account_id, lambda one: one.pop("own_dated") if said is None else one.update(own_dated=said))
    _off_both(pair, 3)
    _on_tidal(pair, 6)
    assert not _ends(pair, "1", "2", "4")


def test_what_is_kept_of_an_add_goes_once_a_list_dates_it_a_sync_asks_again_or_a_snapshot_moves(pair, cfg):
    held = _put_there(pair)
    store, where = pairs.PairStore(cfg), pair.account_id
    # Asked before Tidal dated it, or a put back would be said later than it was.
    assert datetime.fromisoformat(held["t3"][pairs.OWN_ASKED]) < pair.provider.dates["t3"]
    assert json.loads(json.dumps(store.get(where).to_json()))["own_dated"] == held
    store.redate(where, {"t1": "2026-12-01T00:00:00+00:00", "t9": "2026-12-01T00:00:00+00:00"})
    assert store.get(where).own_dated == held
    store.redate(where, {"t3": "2026-12-01T00:00:00+00:00"})
    assert store.get(where).own_dated == {"t4": held["t4"]} and "t3" not in store.get(where).account_added
    store.date(where, {"t1": "2026-12-01T00:00:00+00:00"})
    assert store.get(where).own_dated == {}
    store.record(where, account=("t1",), own_dated=held)
    store.record(where, links={"t1": "1"})
    assert store.get(where).own_dated == held
    store.record(where, account=("t1",))
    assert store.get(where).own_dated == {} and "own_dated" not in store.get(where).to_json()
