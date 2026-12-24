"""R-3046: a track a sync with rekordbox skipped put on Tidal itself is no person's, whatever date the snapshot held. D1 applies."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest

from cratekit.modules.outbound import pairs
from cratekit.sync import held_plan
from tests._sync_builders import exited
from tests.test_rebuild import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_rebuild import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_rebuild import cfg as cfg  # noqa: PLC0414
from tests.test_rebuild import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_rebuild import library as library  # noqa: PLC0414
from tests.test_sync_pair import sync as gated
from tests.test_sync_pair_discover import db as db  # noqa: PLC0414
from tests.test_sync_pair_discover import sync
from tests.test_sync_pair_discover import world as world  # noqa: PLC0414
from tests.test_sync_pair_failed_add_request import _settled_as
from tests.test_sync_pair_two_stops import Twice
from tests.test_sync_pair_two_stops import pair as pair  # noqa: PLC0414

LONG_AGO = timedelta(days=-9)
#: How long after a sync asks for a track Tidal may date that add, and a later date is a person's.
WITHIN = timedelta(minutes=10)


def _now(ahead: int = 0) -> datetime:
    return datetime.now(UTC) + timedelta(seconds=ahead)


def _synced(pair: Twice) -> dict[str, str]:
    """1, 2 and 5 on both sides, each dated by the snapshot: the dates."""
    pair.world.dates.update(dict.fromkeys(("t1", "t2", "t5"), _now() + LONG_AGO))
    pair.puts("1", "2", "5", add=("5",))
    exited(sync())
    exited(sync())
    _settled_as(pair, "1", "2", "5")
    dates = dict(pair.pair().account_added)
    assert set(dates) == {"t1", "t2", "t5"}
    return dates


def _off_both(pair: Twice, row: str = "5") -> None:
    pair.takes_off("rekordbox", row)
    pair.takes_off("account", row)
    pair.world.dates.pop(f"t{row}", None)


def _put_back_on_tidal(pair: Twice, row: str = "5", *, after: timedelta = timedelta(0)) -> None:
    pair.provider.members.append(f"t{row}")
    pair.world.dates[f"t{row}"] = _now() + after


def _off_in_rekordbox(pair: Twice, *, outright: bool, row: str = "5") -> None:
    if outright:
        pair.world.sql("DELETE FROM djmdSongPlaylist WHERE PlaylistID = ? AND ContentID = ?", pair.rekordbox, row)
    else:
        pair.takes_off("rekordbox", row)


def _asked_by_a_sync(pair: Twice, lands: bool | None, *, ahead: int = 0, rekordbox: str = "skip") -> None:
    """5 put back in rekordbox by a person, and asked of Tidal by the sync itself: answered, or raised with it there or not."""
    pair.right()
    pair.add("5")
    if lands is None:
        exited(gated(rekordbox=rekordbox))
    else:
        pair.stopped_by(lands=lands, rekordbox=rekordbox, add=1)
    assert ("t5" in pair.provider.members) is (lands is not False)
    if lands is not False:
        pair.world.dates["t5"] = _now(ahead)


def _held_to(pair: Twice, before: dict[str, str], *rows: str) -> None:
    """The snapshot holds these rows' tracks to ten minutes from now, and each other date as it was."""
    dates, until = dict(pair.pair().account_added), _now() + WITHIN
    for row in rows:
        assert timedelta(0) <= until - datetime.fromisoformat(dates.pop(f"t{row}")) < timedelta(minutes=2)
    assert dates == {one: said for one, said in before.items() if one[1:] not in rows}


#: The syncs whose own add leaves the snapshot where it was: one that skipped rekordbox, and one of both sides that raised.
ASKED = pytest.mark.parametrize(
    "lands, rekordbox",
    ((None, "skip"), (True, "skip"), (False, "skip"), (True, "apply"), (False, "apply")),
    ids=("answered", "landed-and-raised", "raised", "both-sides-landed-and-raised", "both-sides-raised"),
)


@pytest.mark.parametrize("ahead", (0, 60), ids=("clocks-level", "clock-ahead"))
@pytest.mark.parametrize("outright", (False, True), ids=("flagged", "row-gone"))
@ASKED
def test_a_track_such_a_sync_put_on_tidal_taken_off_in_rekordbox_since_stays_off(pair, ahead, outright, lands, rekordbox):
    """The card: its own add's date is later than the snapshot's, and read as a person putting it back."""
    before = _synced(pair)
    held = pair.pair()
    _off_both(pair)
    _asked_by_a_sync(pair, lands, ahead=ahead, rekordbox=rekordbox)
    kept = pair.pair()
    _held_to(pair, before, "5")
    assert (kept.account, kept.rekordbox, kept.synced) == (held.account, held.rekordbox, held.synced)
    _off_in_rekordbox(pair, outright=outright)
    pair.right()
    done = exited(sync())
    assert not [one for one in done["data"]["items"] if one["side"] == "merge"], "an add of its own named a person's"
    for _ in range(2):
        exited(sync())
    _settled_as(pair, "1", "2")


@ASKED
def test_one_a_person_puts_back_on_tidal_after_that_is_kept_and_named(pair, lands, rekordbox):
    """Dated later than that sync's own add can be, landed or not, so it is theirs."""
    _synced(pair)
    _off_both(pair)
    _asked_by_a_sync(pair, lands, rekordbox=rekordbox)
    pair.takes_off("rekordbox", "5")
    if lands is not False:
        pair.takes_off("account", "5")
    _put_back_on_tidal(pair, after=WITHIN + timedelta(minutes=1))
    pair.right()
    done = exited(sync())
    (call,) = [one for one in done["data"]["items"] if one["side"] == "merge"]
    assert call["added_on"] == "account"
    for _ in range(2):
        exited(sync())
    _settled_as(pair, "1", "2", "5")


@pytest.mark.parametrize("lands", (None, True), ids=("answered", "landed-and-raised"))
def test_the_same_beside_an_earlier_stopped_sync_stays_off(pair, lands):
    """That stop is read for what each side held, and its own date of 5 is forgotten (R-3037)."""
    _synced(pair)
    pair.puts("1", "3", "2", "5", add=("3",))
    pair.stopped_by(lands=True, add=1)
    _off_both(pair)
    _asked_by_a_sync(pair, lands)
    _off_in_rekordbox(pair, outright=False)
    pair.right()
    for _ in range(3):
        exited(sync())
    _settled_as(pair, "1", "3", "2")


def test_every_track_such_a_sync_asked_for_stays_off(pair):
    before = _synced(pair)
    for row in ("2", "5"):
        _off_both(pair, row)
    pair.right()
    pair.add("2", "5")
    exited(gated(rekordbox="skip"))
    _held_to(pair, before, "2", "5")
    for row in ("2", "5"):
        pair.world.dates[f"t{row}"] = _now()
        _off_in_rekordbox(pair, outright=False, row=row)
    pair.right()
    for _ in range(2):
        exited(sync())
    _settled_as(pair, "1")


@pytest.mark.parametrize("skipped", (False, True), ids=("no-sync-between", "another-track-asked-for"))
def test_a_track_a_person_put_back_on_tidal_is_kept_and_named(pair, skipped):
    """No sync asked Tidal for 5, so the date the snapshot holds of it still says who put it back."""
    before = _synced(pair)
    _off_both(pair)
    if skipped:
        pair.right()
        pair.add("6")
        exited(gated(rekordbox="skip"))
        assert "t6" in pair.provider.members and dict(pair.pair().account_added) == before
    _put_back_on_tidal(pair)
    pair.right()
    done = exited(sync())
    (call,) = [one for one in done["data"]["items"] if one["side"] == "merge"]
    assert call["added_on"] == "account"
    for _ in range(2):
        exited(sync())
    _settled_as(pair, "1", "2", *(("6",) if skipped else ()), "5")


def test_a_sync_with_no_side_skipped_records_the_dates_it_read(pair):
    """The next one dates what this one added, and a person's put back after that is kept."""
    before = _synced(pair)
    _off_both(pair)
    pair.right()
    pair.add("5")
    exited(sync())
    assert dict(pair.pair().account_added) == {one: said for one, said in before.items() if one != "t5"}
    pair.world.dates["t5"] = _now()
    exited(sync())
    assert pair.pair().account_added["t5"] == pair.world.dates["t5"].isoformat()
    _off_both(pair)
    _put_back_on_tidal(pair)
    for _ in range(2):
        exited(sync())
    _settled_as(pair, "1", "2", "5")


def test_a_sync_whose_removal_fails_before_it_asks_for_a_track_moves_no_date(pair):
    """Tidal was never asked for 5, so one there after is a person's."""
    before = _synced(pair)
    _off_both(pair)
    pair.takes_off("rekordbox", "1")
    pair.right()
    pair.add("5")
    pair.stopped_by(lands=False, rekordbox="skip", remove=1)
    assert pair.provider.members == ["t1", "t2"] and dict(pair.pair().account_added) == before
    pair.takes_off("rekordbox", "5")
    _put_back_on_tidal(pair)
    pair.right()
    for _ in range(3):
        exited(sync())
    _settled_as(pair, "2", "5")


def test_a_date_that_cannot_be_moved_stops_the_add(pair, monkeypatch):
    """Asked for with the older date still held, the add would read as a person's."""
    before = _synced(pair)
    _off_both(pair)
    pair.right()
    pair.add("5")

    def full(*_args, **_kept):
        raise OSError(28, "No space left on device")

    asked = pair.provider.asked["add"]
    with monkeypatch.context() as unwritten:
        unwritten.setattr(pairs.PairStore, "redate", full)
        assert gated(rekordbox="skip")[0] != 0
    assert pair.provider.asked["add"] == asked and "t5" not in pair.provider.members
    assert dict(pair.pair().account_added) == before


def test_the_store_moves_the_dates_named_and_nothing_else(pair, monkeypatch):
    _synced(pair)
    store = pairs.PairStore(pair.world.cfg)
    held = store.leave(pair.account_id, ("t1", "t2"), at=_now().isoformat())
    until = _now().isoformat()
    dates = {"t1": until, "t2": held.account_added["t2"], "t5": until}
    assert store.redate(pair.account_id, dict.fromkeys(("t1", "t5", "t9"), until)) == replace(held, account_added=dates)
    assert store.get(pair.account_id) == replace(held, account_added=dates)
    # NONE HELD WRITES NOTHING, nor does a pair that is not marked.
    monkeypatch.setattr(pairs.PairStore, "_write", lambda *_args: pytest.fail("written with no date held"))
    assert store.redate(pair.account_id, {"t8": "", "t9": ""}) == replace(held, account_added=dates)
    assert store.redate("unmarked", {"t2": ""}) is None
    assert held_plan.carried() == ([], [])
