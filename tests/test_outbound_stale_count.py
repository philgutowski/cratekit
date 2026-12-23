"""U1201: a playlist whose declared count stays low after a write is ordered on proof alone. D1 applies."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from cratekit.acquire import listing
from cratekit.core.cause import Scope
from cratekit.label import cli as label_cli
from cratekit.modules.outbound import tidal_account
from tests.test_outbound_order import Client, Movable, Provider, _adapter, _refused
from tests.test_outbound_workers import _less_work as _less_work  # noqa: PLC0414 - fixture
from tests.test_outbound_workers import installed as installed  # noqa: PLC0414 - fixture

READINGS = tidal_account.ORDER_REREADS + 1


class Behind(Provider):
    """A provider whose count follows a removal and not the additions after it, as the sitting saw.

    ``right_from``: the open, counted from one, the count is right again on.
    ``hidden``: tracks counted, holding a place in a page, and never listed.
    ``shuffled``: opens whose reads serve the playlist reversed. ``videos``: the count of videos.
    """

    def __init__(self, members: list[str], **kwargs) -> None:
        self.count = len(members)
        self.right_from: int | None = None
        self.hidden: set[str] = set()
        self.shuffled: set[int] = set()
        self.videos: object = 0
        self.served_first: int | None = None
        super().__init__(members, **kwargs)

    @property
    def declared(self) -> int:
        if self.right_from is not None and self.opened >= self.right_from:
            return len(self.members)
        return self.count

    @declared.setter
    def declared(self, value: int | None) -> None:
        if value is not None:
            self.count = value

    def wrote(self, before: list[str]) -> None:
        super().wrote(before)
        if len(self.members) < len(before):
            self.count = len(self.members)


class Opened(Movable):
    """One opened playlist of :class:`Behind`, its page places kept by a hidden track."""

    def __init__(self, provider: Behind, playlist_id: str) -> None:
        super().__init__(provider, playlist_id)
        self.number = provider.opened
        self.num_videos = provider.videos
        self.num_tracks = provider.declared

    def tracks(self, limit: int | None = None, offset: int = 0):
        provider = self.provider
        held = list(provider.members)
        if self.number in provider.shuffled:
            provider.members[:] = list(reversed(held))
        try:
            page = super().tracks(limit, offset)
        finally:
            provider.members[:] = held
        return [one for one in page if one.id not in provider.hidden]


class Swapped(Opened):
    """The other half gone stale, as the card's second reading measured it.

    A read from the start serves the tracks from before the additions, whatever its
    size, and a read from any later place serves the playlist as it is.
    """

    def tracks(self, limit: int | None = None, offset: int = 0):
        page = super().tracks(limit, offset)
        served = self.provider.served_first
        return page if offset or served is None else page[:served]


class SwappedClient(Client):
    def playlist(self, playlist_id: str) -> Swapped:
        return Swapped(self.provider, playlist_id)


def lagged(
    cfg, monkeypatch, account, remote_id: str, *, before: int = 0, served: int | None = 8,
    hidden: tuple[str, ...] = (),
) -> Behind:
    """``remote_id`` on the fake ``account``, read through the adapter from a provider behind a change.

    ``before`` tracks a person put first join it, so what the fake held is past the
    ``served`` a read from the start gives, none for a provider that has caught up.
    ``hidden`` are counted and never listed. Every write stays the fake's.
    """
    members = [*(f"other-{n}" for n in range(before)), *account.playlists[remote_id]]
    account.playlists[remote_id] = members
    provider = Behind(list(members))
    provider.served_first, provider.hidden = served, set(hidden)
    adapter = _adapter(cfg, provider, client=SwappedClient)
    for name in ("playlist_listing", "playlist_tracks", "track_names", "remembers"):
        fake, real = getattr(account, name), getattr(adapter, name)
        monkeypatch.setattr(
            account, name,
            lambda one, fake=fake, real=real, **asked: (
                real("mine", **asked) if one == remote_id else fake(one, **asked)
            ),
        )
    provider.reads = 0
    return provider


def said_stale(refused: dict, again: str, *, declared: int = 58, served: int = 8) -> None:
    """The one refusal a stale playlist earns: nothing taken off, nothing written, the retry named."""
    assert refused["reason"] == "label-playlist-unreadable", refused
    detail = refused["detail"]
    assert (detail["problem"], detail["declared"], detail["listed"]) == ("read-stale", declared, served)
    assert "no track is read as taken off it and nothing was written from that read" in refused["message"]
    steps = refused["remediation"]["steps"]
    assert any(again in step for step in steps), steps


class BehindClient(Client):
    def playlist(self, playlist_id: str) -> Opened:
        return Opened(self.provider, playlist_id)


def _names(start: int, count: int) -> list[str]:
    return [f"t{number}" for number in range(start, start + count)]


def _account(cfg, provider: Behind, slept: list | None = None) -> tidal_account.TidalAccount:
    return _adapter(cfg, provider, slept, client=BehindClient)


def _wrote(cfg, slept: list | None = None, *, adds: int = 50) -> tuple:
    """The sitting's write: 26 tracks, 18 taken off, ``adds`` put on, the count left at 8."""
    provider = Behind(_names(0, 26))
    account = _account(cfg, provider, slept)
    assert len(account.remove_tracks("mine", tuple(_names(8, 18)))) == 18
    assert len(account.add_tracks("mine", tuple(_names(100, adds)))) == adds
    assert provider.count == 8 and len(provider.members) == 8 + adds
    provider.opened = 0
    if slept is not None:
        slept.clear()
    return provider, account


def _wanted(provider: Behind) -> tuple[str, ...]:
    """The playlist's tracks with its last two put first."""
    return (*provider.members[-2:], *provider.members[:-2])


# ── ordered on proof ────────────────────────────────────────────────────────


def test_a_playlist_declaring_8_and_read_at_58_is_ordered_once_every_reading_agrees(installed):
    slept: list[float] = []
    provider, account = _wrote(installed, slept)
    wanted = _wanted(provider)
    assert account.order_tracks("mine", wanted) == wanted
    assert provider.members == list(wanted)
    assert provider.opened == READINGS, "the count was not asked for again on every reading"
    assert slept == list(tidal_account.ORDER_PAUSES)
    order = [one for one in account.read_backs() if one["after"] == "order"][-1]
    assert (order["outcome"], order["readings"], order["count_stale"]) == ("done", READINGS, 8)


@pytest.mark.parametrize("adds", [92, 150, 250])
def test_a_playlist_longer_than_a_page_declaring_8_is_read_to_its_end_and_ordered(installed, adds):
    provider, account = _wrote(installed, adds=adds)
    wanted = _wanted(provider)
    assert account.order_tracks("mine", wanted) == wanted
    assert provider.members == list(wanted)


def test_a_count_right_on_the_second_open_orders_with_no_special_case(installed):
    slept: list[float] = []
    provider, account = _wrote(installed, slept)
    provider.right_from = 2
    wanted = _wanted(provider)
    assert account.order_tracks("mine", wanted) == wanted
    assert provider.opened == 2
    assert slept == [tidal_account.ORDER_PAUSES[0]]


def test_a_fresh_adapter_orders_on_what_the_run_recorded_its_writes_left(installed):
    """A continue of the run: a new process, handed what the first command recorded."""
    provider, account = _wrote(installed)
    left = account.writes_left("mine")
    assert left is not None and sorted(left) == sorted(provider.members)
    wanted = _wanted(provider)
    again = _account(installed, provider)
    listed = tuple(provider.members)
    assert again.order_tracks("mine", wanted, expect=listed, left=left) == wanted
    assert provider.members == list(wanted)


def test_a_playlist_made_and_filled_whose_count_never_left_nothing_is_ordered(installed):
    """A made playlist began empty by this adapter's own create, so nothing hides in it."""
    provider = Behind([])
    account = _account(installed, provider)
    made = SimpleNamespace(id="mine", set_playlist_private=lambda: True)
    account._session.user = SimpleNamespace(create_playlist=lambda name, about: made)
    assert account.create_playlist("Made") == "mine"
    account.add_tracks("mine", ("a", "b", "c"))
    assert account.order_tracks("mine", ("c", "a", "b")) == ("c", "a", "b")


# ── refused ─────────────────────────────────────────────────────────────────


def _refuses_stale(call, provider: Behind, *, said: str, moves: int = 0):
    before = list(provider.members)
    cause = _refused(call)
    assert cause.reason == "outbound-remove-refused"
    assert cause.detail["problem"] == "count-stale"
    assert "track count is stale" in cause.message and said in cause.message
    told = " ".join((cause.message, *cause.remediation.steps))
    assert "run it again" in told
    assert "cannot play" not in told and "take the tracks off by hand" not in told
    assert len(provider.moves) == moves and provider.members == before
    return cause


@pytest.mark.parametrize("odd", [1, 2, READINGS])
def test_a_stale_count_whose_readings_disagree_is_refused(installed, odd):
    """Each reading holds the right tracks, one of them in another order."""
    provider, account = _wrote(installed)
    provider.shuffled = {odd}
    _refuses_stale(
        lambda: account.order_tracks("mine", _wanted(provider)), provider, said="did not all agree"
    )
    assert provider.opened == READINGS


def test_a_stale_count_whose_window_and_unpaged_reads_disagree_is_refused(installed):
    provider, account = _wrote(installed)
    provider.window_only = True
    provider.previous = (list(reversed(provider.members)), 0)
    provider.lagging = 99
    cause = _refused(lambda: account.order_tracks("mine", _wanted(provider)))
    assert cause.detail["problem"] == "window-lags"
    assert provider.moves == []


@pytest.mark.parametrize("change", ["gained", "lost", "swapped", "doubled"])
def test_a_stale_count_over_tracks_this_run_did_not_leave_is_refused(installed, change):
    provider, account = _wrote(installed)
    if change != "lost":
        provider.members.append("t101" if change == "doubled" else "stranger")
    if change not in ("gained", "doubled"):
        provider.members.remove("t100")
    _refuses_stale(
        lambda: account.order_tracks("mine", _wanted(provider)), provider,
        said="not what this run recorded its own writes left",
    )


def test_a_track_changed_since_is_refused_even_when_the_caller_expects_the_reading(installed):
    """A continue agrees with the check's listing, which is not what this run's writes left."""
    provider, account = _wrote(installed)
    left = account.writes_left("mine")
    provider.members.append("stranger")
    again = _account(installed, provider)
    listed = tuple(provider.members)
    _refuses_stale(
        lambda: again.order_tracks("mine", _wanted(provider), expect=listed, left=left), provider,
        said="not what this run recorded its own writes left",
    )


def test_a_stale_count_in_an_order_the_caller_did_not_expect_is_refused(installed):
    """The right tracks in another order than the check listed: a person's reorder since."""
    provider, account = _wrote(installed)
    left = account.writes_left("mine")
    listed = tuple(provider.members)
    provider.members.reverse()
    again = _account(installed, provider)
    _refuses_stale(
        lambda: again.order_tracks("mine", listed, expect=listed, left=left), provider,
        said="not what this run recorded its own writes left",
    )


def test_a_stale_count_on_a_playlist_this_run_did_not_write_is_refused(installed):
    provider = Behind(["a", "b", "c"])
    provider.count = 2
    account = _account(installed, provider)
    _refuses_stale(
        lambda: account.order_tracks("mine", ("c", "a", "b"), expect=("a", "b", "c")), provider,
        said="no write of this run",
    )
    assert provider.opened == READINGS, "a fresh count was not asked for"


def test_writes_begun_from_a_reading_that_missed_its_count_prove_nothing(installed):
    """A track hidden before the writes stays hidden after them, and shifts every position."""
    provider = Behind(["a", "ghost", "b"])
    provider.hidden = {"ghost"}
    account = _account(installed, provider)
    account.add_tracks("mine", ("c", "d"))
    assert account.writes_left("mine") is None
    _refuses_stale(
        lambda: account.order_tracks("mine", ("d", "a", "b", "c")), provider,
        said="no write of this run",
    )


def test_writes_begun_beside_a_video_prove_nothing(installed):
    provider = Behind(["a", "b"])
    provider.videos = 1
    account = _account(installed, provider)
    account.add_tracks("mine", ("c",))
    assert account.writes_left("mine") is None


@pytest.mark.parametrize("landed", [True, False], ids=["landed", "refused"])
def test_an_added_track_the_provider_did_not_name_is_left_only_when_the_playlist_shows_it(
    installed, monkeypatch, landed
):
    """An add whose answer was lost is retried and names nothing, though its tracks are on (U270)."""
    provider = Behind(["a", "b"])
    account = _account(installed, provider)
    real = Opened.add

    def quiet(self, media_ids, allow_duplicates=False):
        real(self, media_ids if landed else [one for one in media_ids if one != "d"])
        return [one for one in media_ids if one != "d"]

    monkeypatch.setattr(Opened, "add", quiet)
    account.add_tracks("mine", ("c", "d"))
    assert account.writes_left("mine") == (("a", "b", "c", "d") if landed else ("a", "b", "c"))


def test_writes_a_removal_found_nothing_to_take_before_are_still_proven(installed):
    provider = Behind(["a", "b"])
    account = _account(installed, provider)
    account.remove_tracks("mine", ("elsewhere",))
    assert account.writes_left("mine") is None, "nothing was written yet"
    account.add_tracks("mine", ("c",))
    assert account.writes_left("mine") == ("a", "b", "c")


def test_a_removal_that_took_another_track_leaves_nothing_proven(installed):
    provider = Behind(["a", "ghost", "b", "c"])
    account = _account(installed, provider)
    account.remove_tracks("mine", ("c",))
    provider.wrong = 0
    _refused(lambda: account.remove_tracks("mine", ("b",)))
    assert account.writes_left("mine") is None
    provider.hidden = {"ghost"}
    provider.count = len(provider.members)
    account.add_tracks("mine", ("d",))
    assert account.writes_left("mine") is None, "a base from before the hidden track was kept"


def test_an_order_takes_the_proof_so_a_later_run_of_one_process_is_not_proven_by_it(installed):
    provider, account = _wrote(installed)
    account.order_tracks("mine", _wanted(provider))
    assert account.writes_left("mine") is None
    sent = len(provider.moves)
    _refuses_stale(
        lambda: account.order_tracks("mine", _wanted(provider)), provider,
        said="no write of this run", moves=sent,
    )


def test_what_a_run_recorded_is_what_is_known_where_nothing_else_is(installed):
    """A right count and other tracks than the run left: read again, then refused."""
    provider = Behind(["a", "b", "stranger"])
    account = _account(installed, provider)
    cause = _refused(lambda: account.order_tracks("mine", ("b", "a"), left=("a", "b")))
    assert cause.detail["problem"] == "read-differs"
    assert provider.moves == []


@pytest.mark.parametrize("after", [0, 1])
def test_a_412_over_a_stale_count_stops_the_order_rather_than_sending_the_move_again(
    installed, monkeypatch, after
):
    """A track came off by hand while every reading still served it: the tag alone says so."""
    provider, account = _wrote(installed)
    wanted = _wanted(provider)
    real = Opened.move_by_indices

    def changed(self, indices, position):
        if len(provider.moves) == after:
            provider.version += 1
        return real(self, indices, position)

    monkeypatch.setattr(Opened, "move_by_indices", changed)
    cause = _refused(lambda: account.order_tracks("mine", wanted))
    assert cause.reason == "unavailable-transient"
    assert len(provider.moves) == after + 1 and provider.refused == 1


@pytest.mark.parametrize(
    ("count", "videos"),
    [(59, 0), (8, 1), (8, None), (58, 1), (None, 0)],
    ids=["one-short", "low-and-a-video", "low-and-no-video-count", "a-video", "no-count"],
)
def test_a_short_read_a_video_and_an_unknown_count_refuse_as_they_always_did(
    installed, count, videos
):
    provider, account = _wrote(installed)
    provider.count, provider.videos = count, videos
    cause = _refused(lambda: account.order_tracks("mine", _wanted(provider)))
    assert cause.detail["problem"] == "positions-unknown"
    assert cause.message == (
        f"the playlist mine declares {count!r} track(s) and {videos!r} video(s), and 58 "
        f"track(s) could be read, so which position holds which track is not known and "
        f"nothing was taken off it"
    )
    assert cause.remediation.steps == (
        "take the tracks off by hand in the provider's own player, or remove the tracks "
        "this account cannot play first",
    )
    assert provider.moves == []


# ── a removal ───────────────────────────────────────────────────────────────


def test_a_removal_over_a_stale_count_refuses_at_once_even_where_an_order_would_not(installed):
    slept: list[float] = []
    provider, account = _wrote(installed, slept)
    sent = list(provider.removals)
    cause = _refuses_stale(
        lambda: account.remove_tracks("mine", ("t100",)), provider, said="nothing was taken off it"
    )
    assert cause.detail["declared"] == "8" and cause.detail["read"] == "58"
    # What the account mirror keeps and names, rather than stopping on.
    assert cause.scope == Scope.SOURCE
    assert provider.removals == sent, "a removal was sent"
    assert provider.opened == 1 and slept == []


def test_a_write_after_a_removal_the_window_lags_carries_the_tag_its_positions_came_with(installed):
    """The longer window sends the walk a page further, served old: its tag must not stay."""
    provider = Behind([f"t{number}" for number in range(6)], lag=99)
    provider.window_only = provider.walk_lags = True
    account = _account(installed, provider)
    assert account.remove_tracks("mine", ("t1",)) == ("t1",)
    # Another removal asks from past the start, served old here: nothing more is sent (R-2990).
    refused = _refused(lambda: account.remove_tracks("mine", ("t2",)))
    assert refused.detail["problem"] == "read-stale" and len(provider.removals) == 1
    assert account.order_tracks("mine", ("t5", "t0", "t2", "t3", "t4"))
    assert provider.members == ["t5", "t0", "t2", "t3", "t4"] and provider.refused == 0


# ── the walks ───────────────────────────────────────────────────────────────


def test_a_page_short_by_a_hidden_track_past_a_low_total_does_not_end_the_walk():
    provider = Behind(_names(0, 158))
    provider.count, provider.hidden = 8, {"t5"}
    got = [one.id for one in listing.playlist_tracks(Opened(provider, "mine"))]
    assert got == [one for one in provider.members if one != "t5"]


def test_a_total_that_is_right_still_spends_no_ending_page():
    provider = Behind(_names(0, 58))
    listing.playlist_tracks(Opened(provider, "mine"))
    assert provider.reads == 1


@pytest.mark.parametrize("count", [8, 100, 150])
def test_the_unpaged_read_walks_past_a_low_count_to_the_playlists_end(count):
    """At exactly 100 its first page would hold the whole count and read as the playlist."""
    provider = Behind(_names(0, 258))
    provider.count = count
    opened = Opened(provider, "mine")
    paged = [one.id for one in listing.playlist_tracks(opened)]
    unpaged = [one.id for one in listing.playlist_tracks_unpaged(opened, beside=len(paged))]
    assert paged == unpaged == provider.members
    assert listing.judge_window(paged, unpaged, count) == listing.WINDOW_AGREES


def test_the_listing_a_pair_is_planned_and_checked_from_walks_past_a_low_count_too():
    """Otherwise the check would hold every long playlist as lagging and no continue could run."""
    provider = Behind(_names(0, 158))
    provider.count = 100
    found = SimpleNamespace(playlist_for=lambda reference: Opened(provider, reference))
    rows, short, window = label_cli.playlist_listing_judged(found, "mine")
    assert [one.id for one in rows] == provider.members
    assert (short, window) == (None, listing.WINDOW_AGREES)


def test_the_unpaged_read_of_a_right_count_asks_nothing_more():
    provider = Behind(_names(0, 58))
    listing.playlist_tracks_unpaged(Opened(provider, "mine"), beside=58)
    assert provider.reads == 1


# ── the reads stale instead of the count, and both at once ──────────────────


def _went_stale(cfg, *, count: int) -> tuple[Behind, tuple[str, ...]]:
    """The sitting's write, then a read from the start serving the 8 tracks from before the additions."""
    provider, account = _wrote(cfg)
    left = account.writes_left("mine")
    assert left is not None and len(left) == 58
    provider.count, provider.served_first = count, 8
    provider.removals.clear()
    return provider, left


@pytest.mark.parametrize("count", [58, 8], ids=["count-right", "count-low-too"])
def test_both_reads_agreeing_on_the_tracks_from_before_the_additions_order_nothing(
    installed, count
):
    """Two reads that agree prove nothing alone: what the run's writes left is what refuses."""
    provider, left = _went_stale(installed, count=count)
    held = list(provider.members)
    opened = SwappedClient(provider).playlist("mine")
    unpaged = [one.id for one in listing.playlist_tracks_unpaged(opened, beside=8)]
    assert unpaged == [one.id for one in listing.playlist_tracks(opened)] == held[:8]
    account = _adapter(installed, provider, client=SwappedClient)
    refused = _refused(lambda: account.order_tracks("mine", _wanted(provider), left=left))
    problem = "read-stale" if count == 58 else "read-differs"  # R-2926 names the first
    assert refused.detail["problem"] == problem
    assert provider.members == held and provider.moves == []


def test_a_removal_over_reads_short_of_a_right_count_takes_nothing(installed):
    provider, _left = _went_stale(installed, count=58)
    held = list(provider.members)
    account = _adapter(installed, provider, client=SwappedClient)
    refused = _refused(lambda: account.remove_tracks("mine", ("t3",)))
    assert refused.detail["problem"] == "read-stale"
    assert provider.members == held and provider.removals == []


def test_the_order_goes_on_once_the_reads_come_right(installed):
    provider, left = _went_stale(installed, count=58)
    provider.served_first = None
    wanted = _wanted(provider)
    account = _adapter(installed, provider, client=SwappedClient)
    assert account.order_tracks("mine", wanted, left=left) == wanted
    assert provider.members == list(wanted)


# R-2966: which playlists the adapter remembers from a listing told not stale


def test_the_adapter_remembers_only_what_a_whole_listing_or_its_own_writes_gave(installed):
    provider = Behind(_names(0, 58))
    provider.served_first = 8
    account = _adapter(installed, provider, client=SwappedClient)
    assert not account.remembers("mine")
    assert account.playlist_listing("mine").stale and not account.remembers("mine")
    assert len(account.playlist_tracks("mine")) == 8 and not account.remembers("mine")
    provider.served_first = None
    assert not account.playlist_listing("mine").stale and account.remembers("mine")
    account.add_tracks("mine", ("t900",))
    provider.reads = 0
    assert account.remembers("mine") and account.playlist_tracks("mine")[-1] == "t900"
    assert provider.reads == 0
    provider.served_first = 8
    account.track_names("mine")
    assert not account.remembers("mine"), "a read nobody judged is remembered as whole"
