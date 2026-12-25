"""R-3045: the adapter keeps the dates of the list it read back after its own add, and asks nothing for them. D1 applies."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest

from cratekit.modules.outbound import mirror
from tests.test_outbound_order import Movable, _adapter, _refused
from tests.test_outbound_unconfirmed_adds import Answering, AnsweringClient, Playlist
from tests.test_outbound_workers import _less_work as _less_work  # noqa: PLC0414 - fixture
from tests.test_outbound_workers import installed as installed  # noqa: PLC0414 - fixture

NOON = datetime(2026, 12, 1, 12, tzinfo=UTC)
DATES = {one: NOON + timedelta(minutes=n) for n, one in enumerate(("a", "b", "c", "d"))}


def _said(*tracks: str) -> dict[str, str]:
    return {one: DATES[one].isoformat() for one in tracks}


def _dated(rows, dates=DATES) -> list[SimpleNamespace]:
    return [SimpleNamespace(id=one.id, date_added=dates.get(one.id)) for one in rows]


class DatedPlaylist(Playlist):
    def tracks(self, limit: int | None = None, offset: int = 0):
        return _dated(super().tracks(limit, offset))


class DatedClient(AnsweringClient):
    def playlist(self, playlist_id: str) -> DatedPlaylist:
        return DatedPlaylist(self.provider, playlist_id)


def _account(installed, provider, client=DatedClient):
    return _adapter(installed, provider, client=client)


def test_the_dates_are_the_order_readings_said_before_its_first_move_and_ask_nothing(installed):
    provider = Answering(["a", "b"], stale=False)
    account = _account(installed, provider)
    assert account.add_tracks("mine", ("c",)) == ("c",)
    assert account.added_dates("mine") == {}, "every track was answered, so nothing was read back"
    told = []
    account.order_tracks("mine", ("c", "a", "b"), begun=lambda *_: told.append(account.added_dates("mine")))
    assert told == [_said("a", "b", "c")]
    asked = (provider.opened, provider.reads)
    assert account.added_dates("mine") and asked == (provider.opened, provider.reads)


@pytest.mark.parametrize("stale", (False, True))
def test_a_read_back_of_an_add_says_dates_only_when_it_is_right(installed, stale):
    provider = Answering(["a", "b"], unsaid={"c"}, stale=stale)
    account = _account(installed, provider)
    account.add_tracks("mine", ("c",))
    assert account.added_dates("mine") == ({} if stale else _said("a", "b", "c"))


def test_the_next_add_ends_what_the_one_before_it_read(installed):
    provider = Answering(["a", "b"], unsaid={"c"}, stale=False)
    account = _account(installed, provider)
    account.add_tracks("mine", ("c",))
    account.add_tracks("mine", ("d",))
    assert account.added_dates("mine") == {} and account.added_dates("another") == {}


def test_an_order_reading_that_never_agreed_says_no_dates(installed):
    account = _account(installed, Answering(["a", "b", "c"], stale=False))
    assert _refused(lambda: account.order_tracks("mine", ("b", "a"), expect=("a", "b"))).detail["problem"] == "read-differs"
    assert account.added_dates("mine") == {}


class TwoDates(Movable):
    """A window serving an older order and its dates beside an unpaged read that is the whole playlist now."""

    def tracks(self, limit: int | None = None, offset: int = 0):
        rows = super().tracks(limit, offset)
        if limit is None or offset:
            return _dated(rows)
        return _dated(reversed(rows), dict.fromkeys(DATES, NOON - timedelta(days=1)))


def test_the_dates_are_those_of_the_list_the_order_is_planned_from(installed):
    provider = Answering(["a", "b", "c"], stale=False)
    account = _account(installed, provider, lambda one: SimpleNamespace(playlist=lambda name: TwoDates(one, name)))
    account.order_tracks("mine", ("c", "a", "b"))
    assert account.added_dates("mine") == _said("a", "b", "c")


def test_a_track_listed_twice_has_its_latest_date_and_one_with_none_is_left_out():
    from cratekit.modules.outbound import tidal_account

    rows = [SimpleNamespace(id=one, date_added=at) for one, at in (
        ("a", DATES["b"]), ("a", DATES["a"]), ("b", None), ("c", NOON.replace(tzinfo=None)), ("d", DATES["d"]),
    )]
    assert tidal_account._dates_of(rows) == {"a": DATES["b"].isoformat(), "d": DATES["d"].isoformat()}


def test_asking_for_the_dates_is_counted_as_no_request():
    counted = mirror.Counted(SimpleNamespace(added_dates=lambda playlist_id: {playlist_id: "x"}))
    assert counted.added_dates("mine") == {"mine": "x"} and counted.requests == 0
