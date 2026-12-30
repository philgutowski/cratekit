"""R-3059: a sync's own add is held to the date Tidal gave it, so one a person puts back minutes later is kept. D1 applies."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest

from cratekit.core.cause import CratekitError
from cratekit.modules.outbound import pairs, tidal_account
from cratekit.sync import pair_plan
from tests import test_sync_pair_failed_add_request as one_stop
from tests._sync_builders import exited, failed
from tests.test_outbound_failed_add_read_back import ceiling, lost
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
from tests.test_sync_pair_hidden_stop import _every_kept_dates
from tests.test_sync_pair_own_add_skipped import (
    LONG_AGO,
    WITHIN,
    _held_to,
    _off_both,
    _off_in_rekordbox,
    _synced,
)
from tests.test_sync_pair_two_stops import Moving, MovingClient, MovingPlaylist, Twice

#: What the write holds over the playlist's own date of its last add.
OVER = timedelta(minutes=1)
SKIPPED = ("skip", "apply")


class Dating(Moving):
    """A provider that dates each track as it lands, and says on each playlist it gives when its last one was."""

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.dates: dict[str, datetime] = {}
        #: Its clock beside this one, and how long after the playlist's own date it dates the track.
        self.ahead, self.later = LONG_AGO, timedelta(0)
        self.last: datetime | None = None
        #: When the playlist last changed, which it says beside it.
        self.updated: datetime | None = None
        #: The answer inside an add serves the playlist's date from before it, or none.
        self.lags = self.silent = False
        #: Or the date of a person's add just before it, from between the two, with the count of then.
        self.between: datetime | None = None

    @property
    def now(self) -> datetime:
        return datetime.now(UTC) + self.ahead

    def stamps(self, track: str, after: timedelta = timedelta(0)) -> None:
        self.last = self.updated = self.now + after
        self.dates[track] = self.last + self.later

    def wrote(self, before: list[str]) -> None:
        super().wrote(before)
        for track in self.members:
            if track not in before:
                self.stamps(track)


class DatingPlaylist(MovingPlaylist):
    def __init__(self, *args) -> None:
        super().__init__(*args)
        self.last_item_added_at = None if self.provider.silent else self.provider.last
        self.last_updated = self.provider.updated

    def tracks(self, limit=None, offset=0):
        dates = self.provider.dates
        return [SimpleNamespace(id=one.id, date_added=dates.get(one.id)) for one in super().tracks(limit, offset)]

    def add(self, media_ids, allow_duplicates: bool = False) -> list[str]:
        said = super().add(media_ids)
        self.num_tracks = self.provider.declared
        if not (self.provider.lags or self.provider.silent):
            self.last_item_added_at, self.last_updated = self.provider.last, self.provider.updated
        if self.provider.between is not None:
            self.last_item_added_at, self.num_tracks = self.provider.between, self.num_tracks - len(said)
        return said


class DatingClient(MovingClient):
    def playlist(self, playlist_id: str) -> DatingPlaylist:
        return DatingPlaylist(self.provider, playlist_id)


class Dated(Twice):
    make = Dating


@pytest.fixture
def pair(world, monkeypatch) -> Dated:
    monkeypatch.setattr(one_stop, "DroppingClient", DatingClient)
    monkeypatch.setattr(pair_plan, "AGREE_AFTER", timedelta(0))
    made = Dated(world, monkeypatch)
    made.provider.dates = world.dates
    return made


def _off_and_asked_for(pair: Dated, *, ahead: timedelta = timedelta(0), rows: tuple[str, ...] = ("5",)) -> dict[str, str]:
    """1, 2 and 5 synced, these off both sides and back in rekordbox by a person, nothing asked of Tidal yet: the dates held."""
    before = _synced(pair)
    for row in rows:
        _off_both(pair, row)
    pair.provider.ahead = ahead
    pair.right()
    pair.add(*rows)
    return before


def _put_back_on_tidal(pair: Dated, *, after: timedelta) -> None:
    pair.provider.members.append("t5")
    pair.provider.stamps("t5", after)


def _kept_and_named(pair: Dated, *order: str) -> None:
    pair.right()
    done = exited(sync())
    (call,) = [one for one in done["data"]["items"] if one["side"] == "merge"]
    assert call["added_on"] == "account"
    for _ in range(2):
        exited(sync())
    _settled_as(pair, *order)


def _stays_off(pair: Dated, *order: str) -> None:
    pair.right()
    done = exited(sync())
    assert not [one for one in done["data"]["items"] if one["side"] == "merge"], "an add of its own named a person's"
    for _ in range(2):
        exited(sync())
    _settled_as(pair, *order)


def _held(pair: Dated, row: str = "5") -> datetime:
    return datetime.fromisoformat(pair.pair().account_added[f"t{row}"])


CLOCKS = pytest.mark.parametrize("ahead", (0, 5, 60), ids=("clocks-level", "tidal-5-ahead", "tidal-60-ahead"))


@CLOCKS
def test_one_put_back_on_tidal_two_minutes_after_the_syncs_own_add_is_kept_and_named(pair, ahead):
    """The card: that sync skipped rekordbox, so no snapshot says when its own add was."""
    _off_and_asked_for(pair, ahead=timedelta(minutes=ahead))
    exited(gated(rekordbox="skip"))
    assert _held(pair) == pair.provider.last + OVER
    _off_both(pair)
    _put_back_on_tidal(pair, after=timedelta(minutes=2))
    _kept_and_named(pair, "1", "2", "5")


@pytest.mark.parametrize("later", (0, 30), ids=("dated-alike", "track-dated-after-the-playlist"))
@pytest.mark.parametrize("outright", (False, True), ids=("flagged", "row-gone"))
@CLOCKS
def test_the_syncs_own_add_taken_off_in_rekordbox_alone_still_stays_off(pair, ahead, outright, later):
    """R-3046's own case, Tidal's clock an hour ahead of this one too."""
    pair.provider.later = timedelta(seconds=later)
    _off_and_asked_for(pair, ahead=timedelta(minutes=ahead))
    exited(gated(rekordbox="skip"))
    _off_in_rekordbox(pair, outright=outright)
    _stays_off(pair, "1", "2")


@pytest.mark.parametrize("said", ("lags", "silent"))
def test_where_the_answer_gives_no_later_date_the_ten_minutes_are_kept(pair, said):
    """The playlist served from before the add dates nothing, and its own add would read as a person's."""
    before = _off_and_asked_for(pair)
    setattr(pair.provider, said, True)
    exited(gated(rekordbox="skip"))
    _held_to(pair, before, "5")
    _off_in_rekordbox(pair, outright=False)
    _stays_off(pair, "1", "2")


@pytest.mark.parametrize("rekordbox", SKIPPED)
def test_an_add_known_to_have_put_nothing_there_leaves_the_date_as_it_was(pair, rekordbox):
    """The call ceiling let no request out: two acts are enough, the row dropped and the track added by hand."""
    before = _off_and_asked_for(pair)
    pair.provider.fails(ceiling, lands=False, add=1)
    failed(gated(rekordbox=rekordbox))
    assert "t5" not in pair.provider.members and dict(pair.pair().account_added) == before
    assert pair.pair().added_own == ()
    _off_in_rekordbox(pair, outright=False)
    _put_back_on_tidal(pair, after=timedelta(minutes=2))
    _kept_and_named(pair, "1", "2", "5")


def test_a_track_tidal_refused_leaves_its_date_as_it_was_and_the_one_beside_it_is_dated(pair):
    before = _off_and_asked_for(pair, rows=("2", "5"))
    pair.provider.wont = {"t5"}
    exited(gated(rekordbox="skip"))
    assert pair.provider.members == ["t1", "t2"]
    assert dict(pair.pair().account_added) == {**before, "t2": (pair.provider.last + OVER).isoformat()}
    pair.provider.wont = set()
    _off_in_rekordbox(pair, outright=False)
    _put_back_on_tidal(pair, after=timedelta(minutes=2))
    _kept_and_named(pair, "1", "2", "5")


@pytest.mark.parametrize("lands", (True, False), ids=("landed", "not-landed"))
def test_one_whose_answer_was_lost_keeps_the_ten_minutes(pair, lands):
    """Whether it is there is not known, so neither date may be said of it."""
    before = _off_and_asked_for(pair)
    pair.stopped_by(lands=lands, rekordbox="skip", add=1)
    _held_to(pair, before, "5")


def test_one_refused_that_an_add_just_before_may_have_landed_keeps_the_ten_minutes(pair):
    """R-3021. Tidal names nothing for a track it holds, in the words it refuses one in."""
    before = _off_and_asked_for(pair)
    pair.stopped_by(lands=False, rekordbox="skip", add=1)
    pair.right()
    pair.provider.wont = {"t5"}
    exited(gated(rekordbox="skip"))
    _held_to(pair, before, "5")


def test_a_playlist_served_from_between_a_persons_add_and_the_syncs_own_dates_nothing(pair, monkeypatch):
    """The playlist opened before that add too, the date read is later than its own and is of the person's 6."""
    _off_and_asked_for(pair)
    provider = pair.provider
    opened = provider.last
    provider.members.append("t6")
    provider.between = provider.dates["t6"] = provider.now - timedelta(minutes=12)
    real = DatingPlaylist.__init__

    def from_before(one, *args) -> None:
        real(one, *args)
        one.last_item_added_at = opened

    with monkeypatch.context() as served:
        served.setattr(DatingPlaylist, "__init__", from_before)
        exited(gated(rekordbox="skip"))
    assert timedelta(0) <= datetime.now(UTC) + WITHIN - _held(pair) < timedelta(minutes=2)
    provider.between = None
    _off_in_rekordbox(pair, outright=False)
    _stays_off(pair, "1", "2", "6")


def test_a_first_request_that_landed_undated_never_gets_its_old_date_back(pair, monkeypatch):
    """The second was never sent, and only the first says whether anything landed."""
    monkeypatch.setattr(tidal_account, "ADD_CHUNK", 1)
    before = _off_and_asked_for(pair, rows=("2", "5"))
    pair.provider.lags = True
    pair.provider.fails(ceiling, lands=False, add=2)
    failed(gated(rekordbox="skip"))
    assert pair.provider.members == ["t1", "t2"]
    _held_to(pair, before, "2", "5")
    _off_in_rekordbox(pair, outright=False, row="2")
    pair.right()
    for _ in range(3):
        exited(sync())
    assert "t2" not in pair.provider.members and "2" not in pair.held


def test_one_that_landed_and_was_sent_again_never_gets_its_old_date_back(pair):
    """R-3029. The answer names nothing and the read back is from before the add, so it reads as refused."""
    before = _off_and_asked_for(pair)
    provider = pair.provider
    provider.old_once_added, provider.counted_before, provider.before = ["t1", "t2"], True, None

    def once() -> Exception:
        provider.fault = None
        return lost()

    provider.fails(once, lands=True, add=1)
    exited(gated(rekordbox="skip"))
    assert "t5" in provider.members
    _held_to(pair, before, "5")
    provider.old_once_added = None
    _off_in_rekordbox(pair, outright=False)
    pair.right()
    for _ in range(3):
        exited(sync())
    assert "t5" not in provider.members and "5" not in pair.held


def test_a_pairs_document_that_cannot_be_read_beside_a_removal_that_landed_keeps_what_it_left(pair, monkeypatch):
    _off_and_asked_for(pair)
    pair.takes_off("rekordbox", "1")
    taken, load, fails = tidal_account.TidalAccount.remove_tracks, pairs.PairStore._load, []

    def removed(*args, **kept):
        off = taken(*args, **kept)
        fails.append(1)
        return off

    def loaded(store):
        if fails:
            fails.pop()
            raise OSError(5, "Input/output error")
        return load(store)

    with monkeypatch.context() as broken:
        broken.setattr(tidal_account.TidalAccount, "remove_tracks", removed)
        broken.setattr(pairs.PairStore, "_load", loaded)
        assert gated(rekordbox="skip")[0] != 0
    assert not fails and pair.pair().left == ("t2",) and pair.provider.members == ["t2"]


def test_an_add_whose_second_request_is_lost_dates_what_the_first_landed(pair, monkeypatch):
    monkeypatch.setattr(tidal_account, "ADD_CHUNK", 1)
    before = _off_and_asked_for(pair, rows=("2", "5"))
    pair.provider.fails(lost, lands=False, add=2)
    failed(gated(rekordbox="skip"))
    assert pair.provider.members == ["t1", "t2"] and _held(pair, "2") == pair.provider.last + OVER
    assert timedelta(0) <= datetime.now(UTC) + WITHIN - _held(pair) < timedelta(minutes=2)
    assert pair.pair().account_added["t1"] == before["t1"]


def test_a_date_that_cannot_be_written_after_the_add_leaves_the_ten_minutes_and_stops_nothing(pair, monkeypatch):
    before = _off_and_asked_for(pair)
    real, calls = pairs.PairStore.redate, []

    def full(store, *args, **kept):
        calls.append(args)
        if len(calls) > 1:
            raise OSError(28, "No space left on device")
        return real(store, *args, **kept)

    monkeypatch.setattr(pairs.PairStore, "redate", full)
    exited(gated(rekordbox="skip"))
    assert len(calls) == 2 and pair.provider.members == ["t1", "t2", "t5"]
    _held_to(pair, before, "5")


@pytest.mark.parametrize("back", (False, True), ids=("in-rekordbox-alone", "put-back"))
@pytest.mark.parametrize("gap", (0, 30, 90))
@pytest.mark.parametrize("ahead", (0, 5), ids=("clocks-level", "tidal-5-ahead"))
def test_a_date_held_of_one_add_does_not_hide_the_date_of_a_later_stops(pair, ahead, gap, back):
    """R-3045 keeps a stop's own add's date only where it is past each one known, and the one held is up to a minute past Tidal's."""
    clock = timedelta(minutes=ahead)
    _off_and_asked_for(pair, ahead=clock)
    exited(gated(rekordbox="skip"))
    assert pair.pair().added_own == ("t5",)
    pair.another_process()
    pair.provider.ahead = clock + timedelta(seconds=gap)
    pair.puts("1", "7", "2", "5", "8", add=("7", "8"))
    pair.stopped_by(lands=True, move=1)
    pair.right()
    assert any("t7" in one for one in _every_kept_dates())
    pair.provider.ahead = clock + timedelta(seconds=gap + 120)
    pair.takes_off("rekordbox", "7")
    if back:
        pair.takes_off("account", "7")
        pair.provider.members.append("t7")
        pair.provider.stamps("t7")
    pair.right()
    for _ in range(3):
        exited(sync())
    assert sorted(pair.held) == [*"125", *("7" if back else ""), "8"]
    assert pair.provider.members == [f"t{one}" for one in pair.held] and pair.pair().added_own == ()


def test_which_dates_are_a_syncs_own_is_kept_and_ends_with_those_dates(pair):
    _synced(pair)
    store = pairs.PairStore(pair.world.cfg)
    at, later = (pair.provider.now.isoformat(), (pair.provider.now + WITHIN).isoformat())

    def own() -> tuple[str, ...]:
        return store.get(pair.account_id).added_own

    before = store.get(pair.account_id)
    assert own() == () and "added_own" not in before.to_json()
    store.redate(pair.account_id, {"t1": at, "t9": at})
    store.redate(pair.account_id, {"t2": at})
    assert own() == ("t1", "t2")
    # THE ACCOUNT'S OWN GIVEN BACK is no longer this product's; a later one held in its place still is.
    store.redate(pair.account_id, {"t1": before.account_added["t1"], "t2": later}, given=("t1",))
    assert own() == ("t2",)
    store.record(pair.account_id, rekordbox=before.rekordbox)
    assert own() == ("t2",)
    store.date(pair.account_id, before.account_added)
    assert own() == ()
    store.redate(pair.account_id, {"t2": at})
    store.record(pair.account_id, account=before.account, account_added=before.account_added)
    assert own() == ()


@pytest.mark.parametrize("said", ("t5", [""], [5], {"t5": "t5"}))
def test_a_pairs_document_that_says_that_wrongly_is_refused(pair, said):
    _synced(pair)
    store = pairs.PairStore(pair.world.cfg)
    document = json.loads(store.path.read_text())
    document["pairs"][pair.account_id]["added_own"] = said
    store.path.write_text(json.dumps(document))
    with pytest.raises(CratekitError) as refused:
        store.get(pair.account_id)
    assert refused.value.cause.reason == "sync-pair-store-unusable"


def test_a_date_held_of_an_add_and_given_back_after_a_second_that_was_refused_is_still_a_syncs_own(pair):
    """5's add landed and was dated, and it was taken off and asked for again, with nothing put there: the date is no more Tidal's."""
    _off_and_asked_for(pair)
    exited(gated(rekordbox="skip"))
    held = pair.pair()
    _off_both(pair)
    pair.right()
    pair.add("5")
    pair.provider.fails(ceiling, lands=False, add=1)
    failed(gated(rekordbox="skip"))
    assert pair.pair().account_added == held.account_added and pair.pair().added_own == ("t5",)
