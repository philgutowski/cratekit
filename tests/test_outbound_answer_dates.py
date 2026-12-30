"""R-3059: the adapter says when Tidal dated each track an add's answer named, asking nothing for it. D1 applies."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta, timezone

import pytest
import tidalapi
from tidalapi.playlist import UserPlaylist
from tidalapi.user import LoggedInUser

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
        #: And when they last changed, which moves with each write, and what the reading inside an add gives for it.
        self.updated: object = START
        self.moves = lambda updated: updated
        #: What the reading inside an add gives in place of the date.
        self.says = lambda last: last
        #: And in place of the count beside it.
        self.counts = lambda count: count
        #: And what an opened playlist says it counts, before any add.
        self.opens = lambda count: count

    def wrote(self, before: list[str]) -> None:
        super().wrote(before)
        if isinstance(self.updated, datetime):
            self.updated += timedelta(hours=1)
        if len(self.members) > len(before) and isinstance(self.last, datetime):
            self.last += timedelta(hours=1)
        elif not before and self.last is None:
            self.last = self.updated


class ClockedPlaylist(DroppingPlaylist):
    def __init__(self, *args) -> None:
        super().__init__(*args)
        self.last_item_added_at, self.last_updated = self.provider.last, self.provider.updated
        self.num_tracks = self.provider.opens(len(self.provider.members))

    def add(self, media_ids, allow_duplicates: bool = False) -> list[str]:
        said = super().add(media_ids)
        self.last_item_added_at = self.provider.says(self.provider.last)
        self.last_updated = self.provider.moves(self.provider.updated)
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


def _empty(*tracks: str) -> Clocked:
    """A playlist that says no date, with nothing in it but what is named."""
    provider = Clocked(list(tracks))
    provider.last = None
    return provider


def test_the_first_tracks_on_an_empty_playlist_have_the_date_it_gives_after_them(monkeypatch):
    """R-3379. It gave none before, and each request after the first is held to the one before it."""
    monkeypatch.setattr(tidal_account, "ADD_CHUNK", 2)
    remote = _remote(_empty())
    remote.add_tracks("mine", ("t1", "t2", "t3"))
    assert remote.answered("mine").dated == {"t1": _hours(1), "t2": _hours(1), "t3": _hours(2)}


def test_a_playlist_with_a_track_in_it_that_gave_no_date_before_the_add_dates_nothing():
    remote = _remote(_empty("t0"))
    assert remote.add_tracks("mine", ("t1",)) == ("t1",)
    assert remote.answered("mine").dated == {}


@pytest.mark.parametrize(
    "moves",
    (lambda _updated: START, lambda _updated: START - timedelta(hours=1), lambda _updated: None),
    ids=("as-it-was-opened", "from-before-it-was-emptied", "none"),
)
def test_an_empty_playlist_read_back_no_later_than_it_was_opened_dates_nothing(moves):
    """A playlist a person emptied, served as it was before, gives a date and a count that fit the add and are not its."""
    provider = _empty()
    provider.moves = moves
    remote = _remote(provider)
    assert remote.add_tracks("mine", ("t1",)) == ("t1",)
    assert remote.answered("mine").dated == {}


def test_an_empty_playlist_that_never_said_when_it_changed_dates_nothing():
    provider = _empty()
    provider.updated, provider.says, provider.moves = None, lambda _last: START, lambda _updated: START
    remote = _remote(provider)
    remote.add_tracks("mine", ("t1",))
    assert remote.answered("mine").dated == {}


@pytest.mark.parametrize("way", ("counts-one-withheld", "holds-a-video", "one-since-it-was-listed"))
def test_a_playlist_not_known_to_be_empty_dates_nothing(way):
    """Its listing holds nothing all the same."""
    provider = _empty(*(["t9"] if way == "counts-one-withheld" else []))
    provider.hidden, provider.videos = {"t9"}, int(way == "holds-a-video")
    if way == "one-since-it-was-listed":
        provider.opens = lambda count: count + (provider.opened > 1)
        provider.counts = lambda count: count + 1
    remote = _remote(provider)
    assert remote.add_tracks("mine", ("t1",)) == ("t1",)
    assert remote.answered("mine").dated == {}


@pytest.mark.parametrize("later, dated", ((0, {}), (1, {"t1": _hours(1)})), ids=("the-same", "a-later"))
def test_an_empty_playlist_that_kept_a_date_is_held_to_it(later, dated):
    provider = Clocked([])
    provider.says = lambda _last: START + timedelta(hours=later)
    remote = _remote(provider)
    remote.add_tracks("mine", ("t1",))
    assert remote.answered("mine").dated == dated


def test_an_empty_playlist_that_gives_no_date_after_the_add_either_dates_nothing():
    provider = _empty()
    provider.says = lambda _last: None
    remote = _remote(provider)
    assert remote.add_tracks("mine", ("t1",)) == ("t1",)
    assert remote.answered("mine").dated == {}


def test_an_empty_playlist_read_back_short_of_the_tracks_added_dates_nothing():
    provider = _empty()
    provider.counts = lambda count: count - 1
    remote = _remote(provider)
    remote.add_tracks("mine", ("t1", "t2"))
    assert remote.answered("mine").dated == {}


def test_a_later_request_after_a_first_that_gave_no_date_dates_nothing(monkeypatch):
    """The playlist holds the first one's track by then, so it is no more known to be empty."""
    monkeypatch.setattr(tidal_account, "ADD_CHUNK", 1)
    provider = _empty()

    def late(now: object, then: object) -> object:
        return then if provider.asked["add"] == 1 else now

    provider.says, provider.moves = lambda last: late(last, None), lambda updated: late(updated, START)
    provider.counts = lambda count: late(count, 0)
    remote = _remote(provider)
    assert remote.add_tracks("mine", ("t1", "t2")) == ("t1", "t2")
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


def _over_the_client(monkeypatch, said: dict, **after) -> tuple[tidalapi.Session, list[str]]:
    """The client itself, its transport alone a fake: a playlist answered as ``said``, and as ``after`` once added to."""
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
            said.update(after)
            return Answer({"addedItemIds": ["t1"]})
        if path.endswith(("/items", "/tracks")):
            return Answer({"items": [], "totalNumberOfItems": 0, "limit": 100, "offset": 0})
        return Answer(
            {"uuid": "mine", "title": "Mine", "image": "", "squareImage": "", "duration": 1, "numberOfVideos": 0,
             "description": "", "type": "USER", "publicPlaylist": False, "popularity": 0, "promotedArtists": None, "creator": {"id": 1}, **said}
        )

    session = tidalapi.Session()
    monkeypatch.setattr(session.request, "request", request)
    return session, sent


def test_the_client_itself_reads_that_date_inside_the_add_and_asks_nothing_more(monkeypatch):
    """The producer driven: one POST and the read the client always makes after it."""
    session, sent = _over_the_client(
        monkeypatch, {"numberOfTracks": 1, "lastItemAddedAt": "2026-11-03T21:15:00.000+0000"},
        numberOfTracks=2, lastItemAddedAt="2026-11-03T22:15:00.250+0000",
    )
    opened = UserPlaylist(session, "mine")
    assert opened.last_item_added_at == START and sent == ["GET"]
    assert opened.add(["t1"]) == ["t1"]
    assert opened.last_item_added_at == START + timedelta(hours=1, milliseconds=250)
    assert sent == ["GET", "POST", "GET"]


def test_the_client_itself_dates_the_first_track_on_an_empty_playlist(monkeypatch):
    """R-3379. It answers an empty playlist with no last added date, and with when it last changed."""
    session, sent = _over_the_client(
        monkeypatch, {"numberOfTracks": 0, "lastUpdated": "2026-11-03T21:15:00.000+0000"},
        numberOfTracks=1, lastItemAddedAt="2026-11-03T22:15:00.000+0000", lastUpdated="2026-11-03T22:15:00.000+0000",
    )
    session.user = LoggedInUser(session, 1)
    remote = tidal_account.TidalAccount(session, sleep=lambda seconds: None)
    assert remote.add_tracks("mine", ("t1",)) == ("t1",)
    assert remote.answered("mine").dated == {"t1": _hours(1)} and sent.count("POST") == 1
