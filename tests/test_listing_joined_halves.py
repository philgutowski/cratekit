"""R-2943: a playlist's start from before a change is never joined to its tracks from after it. D1 applies."""

from __future__ import annotations

import random
from types import SimpleNamespace

import pytest

from cratekit.acquire import listing
from cratekit.label import cli as label_cli
from cratekit.sync import pair_calls
from tests.test_outbound_order import _adapter, _refused
from tests.test_outbound_stale_count import Behind, Client, Opened, _names
from tests.test_outbound_workers import _less_work as _less_work  # noqa: PLC0414 - fixture
from tests.test_outbound_workers import installed as installed  # noqa: PLC0414 - fixture


class Halves:
    """A playlist whose reads from the start may serve ``old``, every later offset as it is.

    ``stale``: which reads do, ``paged``, ``unpaged`` or both. A hidden track keeps its place.
    """

    def __init__(self, now, *, old, stale=("paged", "unpaged"), hidden=()) -> None:
        self.now, self.old, self.stale, self.hidden = list(now), list(old), stale, set(hidden)
        self.num_tracks = len(self.now)
        self._etag = 7
        self.asked: list[tuple[int | None, int]] = []

    def tracks(self, limit: int | None = None, offset: int = 0):
        self.asked.append((limit, offset))
        kind = "unpaged" if limit is None else "paged"
        served = self.old if not offset and kind in self.stale else self.now
        page = served[offset : offset + (limit or 100)]
        return [SimpleNamespace(id=one) for one in page if one not in self.hidden]

    def listed(self) -> list[str]:
        return [one for one in self.now if one not in self.hidden]


def _judged(playlist: Halves) -> tuple[list[str], str]:
    """The rows and the window a pair is planned and checked from, through the shipped reader."""
    found = SimpleNamespace(playlist_for=lambda reference: playlist)
    rows, _short, window = label_cli.playlist_listing_judged(found, "mine")
    return [one.id for one in rows], window


def _swapped(count: int, one: int, other: int) -> list[str]:
    now = _names(0, count)
    now[one], now[other] = now[other], now[one]
    return now


# ── the unpaged read alone stale ────────────────────────────────────────────


@pytest.mark.parametrize(
    ("now", "old"),
    [
        (_swapped(150, 3, 7), _names(0, 150)),
        (["new", *_names(1, 149)], _names(0, 150)),
        ([*_names(0, 98), "new", *_names(99, 51)], _names(0, 150)),
        (_swapped(320, 0, 98), _names(0, 320)),
        (["new", *_names(1, 8)], _names(0, 8)),
        ([*_names(0, 4), "new", *_names(5, 5)], _names(0, 8)),
    ],
    ids=["two-swapped", "first-replaced", "near-the-edge", "long", "short-first", "short-middle"],
)
def test_an_unpaged_read_that_alone_starts_stale_is_joined_to_nothing(now, old):
    """Its last track stands where it did, so asking one track back alone joined the two."""
    playlist = Halves(now, old=old, stale=("unpaged",))
    rows, window = _judged(playlist)
    assert (rows, window) == (now, listing.WINDOW_LAGS)


def test_a_first_answer_that_is_not_joined_keeps_its_own_version_tag():
    playlist = Halves(_swapped(150, 3, 7), old=_names(0, 150), stale=("unpaged",))
    real = playlist.tracks

    def tracks(limit=None, offset=0):
        playlist._etag = 8 if offset else 7
        return real(limit, offset)

    playlist.tracks = tracks
    assert len(listing.playlist_tracks_unpaged(playlist)) == 100
    assert playlist._etag == 7


@pytest.mark.parametrize("wrong", ["another-tag", "another-track"])
def test_a_later_page_that_does_not_follow_ends_the_walk_with_the_first_tag(wrong):
    now = _names(0, 250)
    playlist = Halves(now, old=now)
    real = playlist.tracks

    def tracks(limit=None, offset=0):
        later = offset > 1
        playlist._etag = 8 if later and wrong == "another-tag" else 7
        return real(limit, offset + (later and wrong == "another-track"))

    playlist.tracks = tracks
    assert [one.id for one in listing.playlist_tracks_unpaged(playlist)] == now[:100]
    assert playlist._etag == 7


def test_a_start_from_before_tracks_were_put_on_the_end_is_the_playlists_own_and_joins():
    now = _names(0, 15)
    playlist = Halves(now, old=now[:9], stale=("unpaged",))
    assert [one.id for one in listing.playlist_tracks_unpaged(playlist)] == now


@pytest.mark.parametrize("stale", [("unpaged",), ("paged", "unpaged")], ids=["alone", "both"])
@pytest.mark.parametrize(
    ("count", "low", "one", "other"), [(10, 8, 3, 6), (130, 100, 3, 6), (130, 100, 0, 6)]
)
def test_a_stale_start_as_long_as_a_stale_count_is_not_the_whole_playlist(
    stale, count, low, one, other
):
    """The count and the start both from before one change: only the later tracks say so."""
    now = _swapped(count, one, other)
    playlist = Halves(now, old=_names(0, low), stale=stale)
    playlist.num_tracks = low
    rows, window = _judged(playlist)
    if stale == ("paged", "unpaged") and count == 10:
        # R-2942: both answers hold the count, and nothing longer was read beside them.
        assert rows == _names(0, low)
    else:
        assert window == listing.WINDOW_LAGS


@pytest.mark.parametrize("low", [100, 8])
def test_a_stale_start_the_new_end_follows_is_not_the_whole_playlist_either(low):
    now = [*_names(0, low), *_names(500, 120)]
    playlist = Halves(now, old=_names(0, low), stale=("unpaged",))
    playlist.num_tracks = low
    rows, window = _judged(playlist)
    assert rows == now
    assert window == (listing.WINDOW_AGREES if low == 100 else listing.WINDOW_LAGS)


def test_a_low_count_beside_a_first_track_replaced_is_not_the_whole_playlist():
    playlist = Halves(["new", *_names(1, 129)], old=_names(0, 130), stale=("unpaged",))
    playlist.num_tracks = 100
    assert _judged(playlist)[1] == listing.WINDOW_LAGS


def test_a_window_behind_at_more_than_its_first_track_still_takes_the_unpaged_read():
    now = _swapped(130, 0, 2)
    playlist = Halves(now, old=_names(0, 130), stale=("paged",))
    assert _judged(playlist) == (now, listing.WINDOW_UNPAGED)


# ── a full first page stale, a track withheld ───────────────────────────────


@pytest.mark.parametrize(
    "now",
    [
        _swapped(150, 3, 7),
        [*_names(0, 50), "new", *_names(50, 100)],
        ["t120", *(one for one in _names(0, 150) if one != "t120")],
        [one for one in _names(0, 150) if one != "t40"],
        [*_names(0, 99), "new", *_names(100, 50)],
    ],
    ids=["two-swapped", "one-put-in", "one-moved-first", "one-taken-off", "the-last-replaced"],
)
def test_a_full_first_page_from_before_a_change_reads_stale_and_never_withheld(now):
    playlist = Halves(now, old=_names(0, 150), hidden={"t130"})
    assert _judged(playlist)[1] == listing.WINDOW_STALE


def test_a_later_full_page_from_before_a_change_reads_stale_too():
    now = _swapped(350, 120, 140)
    playlist = Halves(now, old=now, hidden={"t330"})
    real = playlist.tracks

    def tracks(limit=None, offset=0):
        if offset == 100 and limit:
            return [SimpleNamespace(id=one) for one in _names(100, 100)]
        return real(limit, offset)

    playlist.tracks = tracks
    paged = [one.id for one in listing.playlist_tracks(playlist)]
    assert listing.read_is_stale(playlist, paged, [(0, 100), (100, 100), (200, 100), (300, 49)])


def test_a_full_page_nothing_is_served_past_the_start_of_reads_stale():
    playlist = Halves(_names(0, 150), old=_names(0, 150), hidden={"t130"})
    real = playlist.tracks
    playlist.tracks = lambda limit=None, offset=0: [] if offset == 1 else real(limit, offset)
    assert _judged(playlist)[1] == listing.WINDOW_STALE


@pytest.mark.parametrize("count", [101, 150, 200, 201, 320])
@pytest.mark.parametrize("at", [0, 1, 98, 99, 100, 101, 198, 199, 200])
def test_a_withheld_track_at_a_pages_edge_reads_as_withheld(count, at):
    if at >= count:
        at = count - 1
    now = _names(0, count)
    playlist = Halves(now, old=now, hidden={now[at]})
    assert _judged(playlist) == (playlist.listed(), listing.WINDOW_AGREES)


@pytest.mark.parametrize("count", [100, 101, 102, 199, 200, 201, 250, 320])
def test_a_playlist_truly_read_in_parts_joins_as_it_did(count):
    now = _names(0, count)
    assert _judged(Halves(now, old=now)) == (now, listing.WINDOW_AGREES)
    lagging = Halves(now, old=list(reversed(now)), stale=("paged",))
    assert _judged(lagging) == (now, listing.WINDOW_UNPAGED)


def test_a_low_count_beside_a_track_withheld_past_the_first_page_still_reads_whole():
    """U1201: the first request on is short there, and must not end the walk."""
    playlist = Halves(_names(0, 150), old=_names(0, 150), hidden={"t100"})
    playlist.num_tracks = 120
    assert _judged(playlist) == (playlist.listed(), listing.WINDOW_AGREES)


# ── what it costs ───────────────────────────────────────────────────────────


def test_the_check_never_expects_fewer_requests_than_a_withheld_playlist_takes():
    rng = random.Random(2943)
    for _ in range(400):
        count = rng.choice([rng.randint(1, 30), rng.randint(95, 205), rng.randint(30, 420)])
        now = _names(0, count)
        playlist = Halves(now, old=now, hidden=rng.sample(now, rng.randint(1, min(count, 9))))
        rows, window = _judged(playlist)
        assert window == listing.WINDOW_AGREES
        pair = SimpleNamespace(
            target=SimpleNamespace(new=False), account_now=tuple(rows),
            withheld={"withheld": len(playlist.hidden)},
        )
        opened = 1
        asked = opened + len(playlist.asked)
        assert asked <= pair_calls.check([pair], create="create") <= asked + 9


# ── the random histories, in small ──────────────────────────────────────────


def _changed(rng: random.Random, old: list[str]) -> list[str]:
    now = list(old)
    for made in range(rng.choice([1, 1, 2, 3, 5])):
        kind = rng.choice(["end", "in", "off", "first", "replaced", "moved"])
        at = rng.randrange(len(now))
        if kind == "end":
            now += [f"new{made}-{one}" for one in range(rng.choice([1, 2, 5, 30]))]
        elif kind == "in":
            now.insert(at, f"new{made}")
        elif kind == "replaced":
            now[at] = f"new{made}"
        elif kind == "off" and len(now) > 2:
            now.pop(at)
        else:
            now.insert(0 if kind == "first" else rng.randrange(len(now)), now.pop(at))
    return now


@pytest.mark.parametrize("withheld", [False, True], ids=["unpaged-alone", "a-full-page-withheld"])
def test_no_random_history_joins_two_halves(withheld):
    """Planned from, the rows are one moment's: as it is, or as one answer from before served it.

    A first track new since, one withheld, is R-2940's: no later offset differs.
    """
    rng = random.Random(1772)
    planned = 0
    for _ in range(1500):
        old = _names(0, rng.randint(101, 320) if withheld else rng.choice([9, 14, 120, 180, 260]))
        now = _changed(rng, old)
        hidden = [now[-1]] if withheld and len(now) > 110 else ()
        playlist = Halves(now, old=old, hidden=hidden, stale=("paged", "unpaged") if withheld else ("unpaged",))
        rows, window = _judged(playlist)
        if window not in (listing.WINDOW_AGREES, listing.WINDOW_UNPAGED):
            continue
        planned += 1
        whole = [one for one in old if one not in playlist.hidden]
        assert rows in (playlist.listed(), whole, old[:100]) or (
            withheld and rows[1:] == playlist.listed()[1:]
        )
    assert planned > 100


# ── the writer ──────────────────────────────────────────────────────────────


class UnpagedBehind(Opened):
    """The client's unpaged read alone starts as the playlist stood before its last change."""

    def tracks(self, limit: int | None = None, offset: int = 0):
        page = super().tracks(limit, offset)
        if limit is None and not offset:
            return [SimpleNamespace(id=one) for one in _names(0, 100)]
        return page


class UnpagedBehindClient(Client):
    def playlist(self, playlist_id: str) -> UnpagedBehind:
        return UnpagedBehind(self.provider, playlist_id)


@pytest.mark.parametrize(
    ("now", "track", "count"),
    [
        (_swapped(150, 3, 7), "t3", 150),
        (["new", *_names(1, 149)], "t0", 150),
        (_swapped(130, 3, 6), "t3", 100),
    ],
    ids=["two-swapped", "first-replaced", "count-low-too"],
)
def test_a_removal_by_position_never_uses_a_joined_reading(installed, now, track, count):
    """Joined, the track reads where another now stands, so the removal took that one off."""
    provider = Behind(now)
    provider.count = count
    account = _adapter(installed, provider, client=UnpagedBehindClient)
    cause = _refused(lambda: account.remove_tracks("mine", (track,)))
    assert cause.detail["problem"] != "positions-unknown"
    assert provider.removals == [] and provider.members == now
