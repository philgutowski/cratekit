"""R-2926: a listing short of a right count is told stale from withheld by one read past its end. D1 applies."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from cratekit.acquire import listing
from cratekit.label import cli as label_cli
from cratekit.sync import pair_calls
from tests.test_outbound_order import _adapter, _refused
from tests.test_outbound_stale_count import Behind, BehindClient, SwappedClient, _names
from tests.test_outbound_workers import _less_work as _less_work  # noqa: PLC0414 - fixture
from tests.test_outbound_workers import installed as installed  # noqa: PLC0414 - fixture


class Served:
    """A playlist served by position: a hidden track keeps its place and is never listed.

    ``stale``: what a read from an offset serves instead, by that offset.
    """

    def __init__(self, members, *, hidden=(), stale=None, declared=None) -> None:
        self.members = list(members)
        self.hidden = set(hidden)
        self.stale = dict(stale or {})
        self.num_tracks = len(self.members) if declared is None else declared
        self.asked: list[tuple[int, int]] = []

    def tracks(self, limit: int | None = None, offset: int = 0):
        self.asked.append((limit, offset))
        page = self.stale.get(offset, self.members[offset : offset + (limit or 100)])
        return [SimpleNamespace(id=one) for one in page if one not in self.hidden]


def _read(playlist: Served) -> tuple[bool, list[tuple[int, int]]]:
    """Whether the shipped walk of the playlist reads stale, and what was asked to tell."""
    pages: list[tuple[int, int]] = []
    paged = [one.id for one in listing.playlist_tracks(playlist, pages_read=pages)]
    playlist.asked.clear()
    return listing.read_is_stale(playlist, paged, pages), playlist.asked


@pytest.mark.parametrize(
    ("count", "stale", "asked"),
    [
        (58, {0: _names(0, 8)}, [(100, 8)]),
        (58, {0: _names(200, 8)}, [(100, 8)]),
        (58, {0: []}, [(100, 1)]),
        (250, {0: _names(0, 8)}, [(100, 8)]),
        (250, {200: _names(200, 5)}, [(100, 1), (100, 101), (100, 205)]),
        (150, {100: []}, [(100, 1)]),
    ],
    ids=["the-measured", "another-list", "nothing-served", "past-a-page", "last-page", "empty-page"],
)
def test_tracks_served_past_where_a_page_ended_make_the_read_stale(count, stale, asked):
    assert _read(Served(_names(0, count), stale=stale)) == (True, asked)


@pytest.mark.parametrize(
    ("count", "hidden", "asks"),
    [
        (10, {"t9"}, 1),
        (10, {"t4"}, 2),
        (10, {"t0"}, 2),
        (10, {"t2", "t5", "t9"}, 2),
        (3, {"t0", "t1", "t2"}, 1),
        (1, {"t0"}, 1),
        (250, {"t3"}, 3),
        (250, {"t3", "t120", "t249"}, 5),
        (250, {f"t{one}" for one in range(100, 200)}, 2),
    ],
    ids=["end", "middle", "start", "several", "all", "only", "first-page", "every-page", "a-page"],
)
def test_tracks_truly_withheld_are_not_a_stale_read(count, hidden, asks):
    stale, asked = _read(Served(_names(0, count), hidden=hidden))
    assert not stale
    assert len(asked) == asks


def test_a_page_with_a_withheld_track_does_not_hide_a_later_page_served_stale():
    playlist = Served(_names(0, 260), hidden={"t3"}, stale={200: _names(200, 5)})
    assert _read(playlist) == (True, [(100, 99), (100, 1), (100, 101), (100, 205)])


@pytest.mark.parametrize("at", [0, 1, 30, 56])
@pytest.mark.parametrize("new", [2, 5])
def test_a_few_tracks_put_before_the_old_ones_make_the_read_stale(at, new):
    old = _names(0, 57)
    now = [*old[:at], *_names(900, new), *old[at:]]
    assert _read(Served(now, stale={0: old}))[0] is True


def test_a_track_taken_off_and_others_put_first_make_the_read_stale():
    old = _names(0, 57)
    now = [*_names(900, 3), *(one for one in old if one != "t30")]
    assert _read(Served(now, stale={0: old}))[0] is True


def test_one_track_new_at_the_very_front_still_reads_as_withheld():
    """No later offset tells it from a withheld first track, so it is held as today."""
    old = _names(0, 57)
    assert _read(Served(["new", *old], stale={0: old}))[0] is False


def test_a_playlist_holding_a_track_twice_beside_a_withheld_one_is_not_stale():
    assert _read(Served(["a", "b", "ghost", "a", "b"], hidden={"ghost"}))[0] is False


def test_the_listings_own_tracks_served_in_another_order_are_a_stale_read():
    playlist = Served(["a", "b", "c", "d", "ghost", "ghost"], hidden={"ghost"}, stale={4: ["d", "b"]})
    assert _read(playlist)[0] is True


@pytest.mark.parametrize("count", [0, 1, 58, 100, 250])
def test_a_whole_listing_asks_no_extra_request(count):
    assert _read(Served(_names(0, count))) == (False, [])


@pytest.mark.parametrize("declared", [-1, True, "58", 7])
def test_a_count_that_is_none_or_lower_than_the_read_asks_no_extra_request(declared):
    assert _read(Served(_names(0, 8), declared=declared)) == (False, [])


def test_a_low_count_over_a_page_with_a_withheld_track_asks_no_extra_request():
    """U1201: the count is what is stale there, and nothing is short of it."""
    assert _read(Served(_names(0, 150), hidden={"t3"}, declared=120)) == (False, [])


@pytest.mark.parametrize(("count", "hidden"), [
        (10, {"t4"}), (300, {"t4", "t120", "t280"}), (107, {f"t{n}" for n in range(2, 60, 7)}),
        (140, {f"t{n}" for n in range(3, 123, 3)}),
    ])
def test_the_check_expects_the_requests_a_withheld_playlist_takes(count, hidden):
    playlist = Served(_names(0, count), hidden=hidden)
    pages: list[tuple[int, int]] = []
    paged = [one.id for one in listing.playlist_tracks(playlist, pages_read=pages)]
    listing.playlist_tracks_unpaged(playlist, beside=len(paged), pages_read=pages)
    listing.read_is_stale(playlist, paged, pages)
    pair = SimpleNamespace(
        target=SimpleNamespace(new=False), account_now=tuple(paged),
        withheld={"withheld": len(hidden)},
    )
    opened = 1
    expected, asked = pair_calls.check([pair], create="create"), opened + len(playlist.asked)
    # Never under what is asked, driven on 60,000 made up playlists; a few over.
    assert asked <= expected <= asked + 5


def test_the_read_past_the_end_waits_out_a_failure_as_a_page_does():
    playlist, slept = Served(_names(0, 58), stale={0: _names(0, 8)}), []
    pages: list[tuple[int, int]] = []
    paged = [one.id for one in listing.playlist_tracks(playlist, pages_read=pages)]
    real, failed = playlist.tracks, []

    def tracks(limit=None, offset=0):
        if not failed:
            failed.append(offset)
            raise OSError("dropped")
        return real(limit, offset)

    playlist.tracks = tracks
    assert listing.read_is_stale(playlist, paged, pages, sleep=slept.append) is True
    assert failed == [8] and len(slept) == 1


def _judged(playlist: Served) -> tuple[list[str], str]:
    """The unpaged read beside the window, and how the two are judged."""
    pages: list[tuple[int, int]] = []
    paged = [one.id for one in listing.playlist_tracks(playlist, pages_read=pages)]
    unpaged = [
        one.id
        for one in listing.playlist_tracks_unpaged(playlist, beside=len(paged), pages_read=pages)
    ]
    return unpaged, listing.judge_window(paged, unpaged, playlist.num_tracks)


@pytest.mark.parametrize("count", [9, 10, 15, 58])
def test_a_stale_start_is_never_joined_to_the_tracks_after_it(count):
    """The last track of the start stands where it did, its first replaced since."""
    playlist = Served(["new", *_names(1, count - 1)], stale={0: _names(0, 8)})
    assert _judged(playlist) == (_names(0, 8), listing.WINDOW_AGREES)


def test_an_unpaged_read_cut_at_its_first_page_is_still_walked_on():
    """R-1360: the window lags a long playlist's order, and the unpaged read is walked whole."""
    current = _names(0, 150)
    playlist = Served(current, stale={100: list(reversed(current[100:]))})
    assert _judged(playlist) == (current, listing.WINDOW_UNPAGED)


# ── writing by position keeps refusing ──────────────────────────────────────


def _short(cfg, *, stale: bool, count: int = 58):
    """58 tracks declared, 8 served from the start, or two withheld at the end."""
    provider = Behind(_names(0, count))
    if stale:
        provider.served_first = 8
    else:
        provider.hidden = {"t56", "t57"}
    return provider, _adapter(cfg, provider, client=SwappedClient if stale else BehindClient)


@pytest.mark.parametrize("count", [58, 10], ids=["many-after", "fewer-after-than-served"])
@pytest.mark.parametrize("known", [False, True], ids=["removal", "order"])
def test_a_write_by_position_over_a_stale_read_refuses_and_never_blames_the_tracks(
    installed, known, count
):
    provider, account = _short(installed, stale=True, count=count)
    before = list(provider.members)
    call = (
        (lambda: account.order_tracks("mine", tuple(reversed(before)), expect=tuple(before)))
        if known
        else (lambda: account.remove_tracks("mine", ("t3",)))
    )
    cause = _refused(call)
    assert cause.reason == "outbound-remove-refused"
    assert cause.detail["problem"] == "read-stale"
    told = " ".join((cause.message, *cause.remediation.steps))
    assert f"declares {count} track(s) and served 8" in told and "run it again" in told
    assert "cannot play" not in told and "by hand" not in told
    assert provider.moves == [] and provider.removals == [] and provider.members == before


def test_an_order_over_a_stale_read_that_comes_right_is_sent(installed, monkeypatch):
    provider, account = _short(installed, stale=True)
    before = tuple(provider.members)
    monkeypatch.setattr(
        account, "_sleep", lambda seconds: setattr(provider, "served_first", None)
    )
    wanted = (before[-1], *before[:-1])
    assert account.order_tracks("mine", wanted, expect=before) == wanted
    assert provider.members == list(wanted)


def test_a_removal_over_withheld_tracks_refuses_as_before(installed):
    provider, account = _short(installed, stale=False)
    cause = _refused(lambda: account.remove_tracks("mine", ("t3",)))
    assert cause.detail["problem"] == "positions-unknown"
    assert "cannot play" in " ".join(cause.remediation.steps)
    assert provider.removals == []


# ── R-2942: a listing as long as its count ──────────────────────────────────


@pytest.mark.parametrize("count", [0, 1, 3, 100, 101, 250])
def test_a_right_listing_is_answered_its_own_tracks_from_its_second_on(count):
    playlist = Served(_names(0, count))
    assert not listing.start_is_stale(playlist, _names(0, count))
    assert playlist.asked == [(100, 1)], "one request, whatever the length"


@pytest.mark.parametrize(
    ("now", "old"),
    [
        (["a", "c", "d"], ["a", "b", "c"]),
        (["a", "d"], ["a", "b", "c"]),
        (["c", "b", "a"], ["a", "b", "c"]),
        (["a", "c", "b"], ["a", "b", "c"]),
        ([*_names(0, 50), *_names(51, 200)], _names(0, 250)[:249]),
        (["a", "b"], []),
    ],
    ids=["as-long", "longer", "another-order", "the-first-kept", "past-a-page", "nothing-served"],
)
def test_an_old_listing_is_not_what_a_read_from_its_second_track_serves(now, old):
    assert listing.start_is_stale(Served(now), old)


@pytest.mark.parametrize(("differs", "start"), [(0, 1), (100, 1), (101, 101), (150, 150)])
def test_a_change_past_the_first_page_is_asked_about_where_it_is(differs, start):
    now = _names(0, 200)
    playlist = Served(now)
    old = [*now[:differs], "gone", *now[differs + 1 :]]
    if differs:
        assert listing.start_is_stale(playlist, old, differs)
    assert not listing.start_is_stale(playlist, now, differs)
    assert set(playlist.asked) == {(100, start)}


def test_a_swap_of_the_first_track_alone_is_not_seen():
    """The one shape no later offset shows, as R-2940 records of a short listing."""
    assert not listing.start_is_stale(Served(["d", "b", "c"]), ["a", "b", "c"])


@pytest.mark.parametrize(
    ("first", "whole", "window", "asked"),
    [
        (["a", "b", "c"], ["a", "b", "c"], listing.WINDOW_STALE, [(100, 0), (None, 0), (100, 1)]),
        (["a", "b", "c"], ["a", "c", "d"], listing.WINDOW_UNPAGED, [(100, 0), (None, 0), (100, 1)]),
        (["a", "c", "d"], ["a", "b", "c"], listing.WINDOW_STALE, [(100, 0), (None, 0), (100, 1)]),
        (["a", "b", "c"], ["b", "a"], listing.WINDOW_LAGS, [(100, 0), (None, 0), (None, 1)]),
    ],
    ids=["both-old", "paged-old", "unpaged-old", "lags"],
)
def test_the_listing_judged_is_the_one_asked_about(first, whole, window, asked):
    """``a, c, d`` now: the paged read serves ``first`` and the unpaged one ``whole``."""

    class Two(Served):
        def tracks(self, limit=None, offset=0):
            self.stale = {0: first if limit else whole}
            return super().tracks(limit, offset)

    playlist = Two(["a", "c", "d"])
    found = SimpleNamespace(playlist_for=lambda reference: playlist)
    judged = label_cli.playlist_listing_judged(found, "pl-1", doubt=lambda ids: 0)
    assert judged[2] == window and playlist.asked == asked
    playlist.asked.clear()
    label_cli.playlist_listing_judged(found, "pl-1", doubt=lambda ids: None)
    assert (100, 1) not in playlist.asked
    playlist.asked.clear()
    label_cli.playlist_listing_judged(found, "pl-1")
    assert (100, 1) not in playlist.asked
