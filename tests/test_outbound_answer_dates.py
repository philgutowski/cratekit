"""R-3059: the adapter says when Tidal dated each track an add's answer named, asking nothing for it. D1 applies."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta, timezone

import pytest
import tidalapi
from tidalapi.playlist import UserPlaylist

from cratekit.core.cause import CratekitError
from cratekit.modules.outbound import tidal_account
from tests.test_outbound_failed_add_read_back import lost
from tests.test_sync_pair_failed_add_request import Dropping, DroppingClient, DroppingPlaylist

START = datetime(2026, 11, 3, 21, 15, tzinfo=UTC)


class Clocked(Dropping):
    """A provider whose playlists say when their last track was added, an hour on with each add that lands."""

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.last: object = START
        #: What the reading inside an add gives in place of the date.
        self.says = lambda last: last
        #: And in place of the count beside it.
        self.counts = lambda count: count
        #: And what an opened playlist says it counts, before any add.
        self.opens = lambda count: count

    def wrote(self, before: list[str]) -> None:
        super().wrote(before)
        if len(self.members) > len(before) and isinstance(self.last, datetime):
            self.last += timedelta(hours=1)


class ClockedPlaylist(DroppingPlaylist):
    def __init__(self, *args) -> None:
        super().__init__(*args)
        self.last_item_added_at = self.provider.last
        self.num_tracks = self.provider.opens(len(self.provider.members))

    def add(self, media_ids, allow_duplicates: bool = False) -> list[str]:
        said = super().add(media_ids)
        self.last_item_added_at = self.provider.says(self.provider.last)
        self.num_tracks = self.provider.counts(len(self.provider.members))
        return said


class ClockedClient(DroppingClient):
    def playlist(self, playlist_id: str) -> ClockedPlaylist:
        return ClockedPlaylist(self.provider, playlist_id)


def _remote(provider: Clocked) -> tidal_account.TidalAccount:
    return tidal_account.TidalAccount(ClockedClient(provider), sleep=lambda seconds: None)


def _hours(count: int) -> str:
    return (START + timedelta(hours=count)).isoformat()


def test_each_requests_tracks_have_its_own_date_and_none_it_left_out_has_one(monkeypatch):
    monkeypatch.setattr(tidal_account, "ADD_CHUNK", 2)
    provider = Clocked(["t0"], wont={"t2"}, unsaid={"t3"})
    remote = _remote(provider)
    assert remote.answered("mine").dated == {}
    remote.add_tracks("mine", ("t0", "t1", "t2", "t3", "t4"))
    assert remote.answered("mine").dated == {"t1": _hours(1), "t4": _hours(2)}
    asked = provider.asked["add"], provider.opened, provider.reads
    assert remote.answered("mine").dated and remote.answered("other").dated == {}
    assert (provider.asked["add"], provider.opened, provider.reads) == asked
    # And an add with nothing left to ask for says nothing of the one before it.
    remote.add_tracks("mine", ("t1",))
    assert remote.answered("mine").dated == {}


def test_what_an_earlier_request_landed_keeps_its_date_where_a_later_one_fails(monkeypatch):
    monkeypatch.setattr(tidal_account, "ADD_CHUNK", 1)
    provider = Clocked(["t0"])
    provider.fails(lost, lands=True, add=2)
    remote = _remote(provider)
    with pytest.raises(CratekitError):
        remote.add_tracks("mine", ("t1", "t2"))
    assert remote.answered("mine").dated == {"t1": _hours(1)}


def test_a_later_request_is_held_to_the_date_the_one_before_it_left(monkeypatch):
    """Served from between the two, the playlist's date is the first one's and says nothing of the second."""
    monkeypatch.setattr(tidal_account, "ADD_CHUNK", 1)
    provider = Clocked(["t0"])
    provider.says = lambda _last: START + timedelta(hours=1)
    remote = _remote(provider)
    remote.add_tracks("mine", ("t1", "t2"))
    assert remote.answered("mine").dated == {"t1": _hours(1)}


@pytest.mark.parametrize(
    "says",
    (
        lambda last: last - timedelta(hours=1),
        lambda last: last - timedelta(hours=2),
        lambda last: None,
        lambda last: last.replace(tzinfo=None),
        lambda last: last.isoformat(),
    ),
    ids=("from-before-the-add", "older-still", "none", "no-zone", "not-a-moment"),
)
def test_a_date_that_is_not_known_to_be_from_after_the_add_is_not_said(says):
    provider = Clocked(["t0"])
    provider.says = says
    remote = _remote(provider)
    assert remote.add_tracks("mine", ("t1",)) == ("t1",)
    assert remote.answered("mine").dated == {}


@pytest.mark.parametrize("before", (None, START.replace(tzinfo=None)), ids=("none", "no-zone"))
def test_a_playlist_that_gave_no_date_before_the_add_dates_nothing(before):
    """Nothing then says the date after it is not the one from before it."""
    provider = Clocked(["t0"])
    provider.last, provider.says = before, lambda _last: START
    remote = _remote(provider)
    remote.add_tracks("mine", ("t1",))
    assert remote.answered("mine").dated == {}


@pytest.mark.parametrize("counts", (lambda count: count - 1, lambda _count: None), ids=("one-short", "none"))
def test_a_date_beside_a_count_short_of_what_is_there_is_not_said(counts):
    """Served from between a person's add and this one, it is later than the one before and is the person's."""
    provider = Clocked(["t0"])
    provider.counts = counts
    remote = _remote(provider)
    remote.add_tracks("mine", ("t1",))
    assert remote.answered("mine").dated == {}


def test_a_count_over_what_is_listed_still_dates_the_add_and_one_from_between_does_not():
    """A track Tidal withholds is counted and never listed, so the count alone before the add says how many there were."""
    for short, dated in ((0, {"t1": _hours(1)}), (1, {})):
        provider = Clocked(["t0", "t9"])
        provider.hidden, provider.counts = {"t9"}, lambda count, short=short: count - short
        remote = _remote(provider)
        remote.add_tracks("mine", ("t1",))
        assert remote.answered("mine").dated == dated


def test_a_count_short_of_the_listing_is_not_said_where_the_playlist_was_opened_with_an_older_one():
    """The listing had a person's t9 where the playlist opened beside it did not, so one more than it counted is theirs."""
    provider = Clocked(["t0", "t9"])
    provider.opens = provider.counts = lambda count: count - 1
    remote = _remote(provider)
    remote.add_tracks("mine", ("t1",))
    assert remote.answered("mine").dated == {}


def test_the_date_is_said_in_utc():
    provider = Clocked(["t0"])
    provider.says = lambda last: last.astimezone(timezone(timedelta(hours=5)))
    remote = _remote(provider)
    remote.add_tracks("mine", ("t1",))
    assert remote.answered("mine").dated == {"t1": _hours(1)}


def test_the_client_itself_reads_that_date_inside_the_add_and_asks_nothing_more(monkeypatch):
    """The producer driven, its transport alone a fake: one POST and the read the client always makes after it."""
    said = {"numberOfTracks": 1, "lastItemAddedAt": "2026-11-03T21:15:00.000+0000"}
    sent: list[str] = []

    class Answer:
        headers = {"etag": "1"}

        def __init__(self, body: dict) -> None:
            self.body = body

        def json(self) -> dict:
            return self.body

    def request(method: str, path: str, **_kept) -> Answer:
        sent.append(method)
        if method == "POST":
            said.update(numberOfTracks=2, lastItemAddedAt="2026-11-03T22:15:00.250+0000")
            return Answer({"addedItemIds": ["t1"]})
        return Answer(
            {"uuid": "mine", "title": "Mine", "image": "", "squareImage": "", "duration": 1, "numberOfVideos": 0,
             "description": "", "type": "USER", "publicPlaylist": False, "popularity": 0, "promotedArtists": None, "creator": {"id": 1}, **said}
        )

    session = tidalapi.Session()
    monkeypatch.setattr(session.request, "request", request)
    opened = UserPlaylist(session, "mine")
    assert opened.last_item_added_at == START and sent == ["GET"]
    assert opened.add(["t1"]) == ["t1"]
    assert opened.last_item_added_at == START + timedelta(hours=1, milliseconds=250)
    assert sent == ["GET", "POST", "GET"]
