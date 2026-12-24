"""R-3029: a pair whose add was answered and left a track not known is not synced without it. D1 applies."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest

from cratekit.core import provider_gate
from cratekit.core.cause import CratekitError
from cratekit.modules.outbound import account as account_module
from cratekit.modules.outbound import service, tidal_account
from cratekit.sync import pair_stopped
from cratekit.sync.pair_model import UNCONFIRMED
from tests import outbound_fakes
from tests._sync_builders import exited, failed
from tests.cli_drive import drive
from tests.test_outbound_failed_add_read_back import LOST, lost
from tests.test_rebuild import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_rebuild import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_rebuild import cfg as cfg  # noqa: PLC0414
from tests.test_rebuild import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_rebuild import library as library  # noqa: PLC0414
from tests.test_sync_pair_discover import VERB, sync
from tests.test_sync_pair_discover import db as db  # noqa: PLC0414
from tests.test_sync_pair_discover import world as world  # noqa: PLC0414
from tests.test_sync_pair_failed_add_request import (
    Dropped,
    Dropping,
    DroppingClient,
    _in,
    _pending,
    _settled_as,
)
from tests.test_sync_pair_order import _reordered
from tests.test_sync_pair_unconfirmed_add import Adapted


class Answered(Dropping):
    """A provider that answers its adds, each leaving a track not known in one of the card's ways.

    ``raising``: add requests that raise first, landed or not as ``lands`` says, each then
    sent again. ``unread``: once an add is answered, the read back after it raises.
    ``between``: the list served from the first add on, as long as the count beside it.
    """

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.raising, self.unread, self.answered = 0, False, False
        self.between: list[str] | None = None

    def send(self, kind: str, request):
        if kind == "add" and self.raising:
            self.raising -= 1
            if self.lands:
                request()
            # The gate let the request through, so nothing says it landed nothing.
            provider_gate._PROCESS_CALLS += 1
            raise lost()
        said = super().send(kind, request)
        self.answered = self.answered or kind == "add"
        if kind == "add" and self.between is not None:
            self.old, self.before, self.counted_before = self.between, len(self.between), True
        return said


class AnsweredClient(DroppingClient):
    def playlist(self, playlist_id: str):
        if self.provider.unread and self.provider.answered:
            raise lost()
        return super().playlist(playlist_id)


class Leaving(Dropped):
    """The synced pair of two tracks, over a provider whose answered add leaves some not known."""

    make = Answered

    def another_process(self) -> None:
        adapter = tidal_account.TidalAccount(
            AnsweredClient(self.provider), sleep=lambda seconds: None, cfg=self.world.cfg
        )
        self.monkeypatch.setattr(
            account_module,
            "resolve",
            outbound_fakes.account_factory(Adapted(self.world.account, adapter)),
        )

    def right(self) -> None:
        self.provider.raising, self.provider.unread, self.provider.answered = 0, False, False
        self.provider.between = None
        super().right()

    def leaves(self, how: str, *asked: str) -> str:
        """The sync whose add is answered and leaves ``asked`` not known in the way ``how``, its run."""
        provider, before = self.provider, self.base()
        if how in ("unnamed", "unread"):
            provider.unsaid = {f"t{one}" for one in asked}
        else:
            provider.raising = 1
        provider.unread = how in ("unread", "again-unread")
        provider.stale = how in ("unnamed", "again-short", "again-old")
        provider.counted_before = how == "again-old"
        if provider.unread:
            done = failed(sync())
            assert LOST in done["cause"]["message"]
            assert f"whether {len(asked)} track(s) were added is not known" in done["cause"]["message"]
        else:
            done = exited(sync())
            assert done["data"]["totals"]["pending"] == [self.account_id]
            (said,) = _said(done)
            assert f"whether {len(asked)} track(s)" in said
        assert provider.moves == [] and self.base() == before
        self.right()
        return done["run_id"]


def _said(done: dict) -> list[str]:
    return [one["message"] for one in done["warnings"] if one["code"] == UNCONFIRMED]


@pytest.fixture
def leaving(world, monkeypatch) -> Leaving:
    return Leaving(world, monkeypatch)


HOWS = pytest.mark.parametrize("how", ("unnamed", "unread", "again-short", "again-old", "again-unread"))


@HOWS
@pytest.mark.parametrize("olds", (1, 2), ids=("one-old", "two-old"))
@pytest.mark.parametrize("order", (("1", "3", "2"), ("3", "2", "1")), ids=("one-move", "all-move"))
def test_a_sync_served_the_old_list_records_nothing_and_the_order_is_sent(leaving, how, olds, order):
    """That sync said the pair synced without 3, and the next put rekordbox back to 1, 2, 3."""
    leaving.add("3")
    _reordered(leaving.world, leaving.rekordbox, *order)
    leaving.leaves(how, "3")
    assert leaving.provider.members == ["t1", "t2", "t3"]
    for _ in range(olds):
        leaving.serves("t1", "t2")
        _pending(leaving, exited(sync()), "3")
        assert leaving.held == list(order)
    leaving.right()
    exited(sync())
    _settled_as(leaving, *order)


@HOWS
def test_the_same_with_no_order_owed_puts_nothing_back(leaving, how):
    """3 taken off on the account since stays off, the base having held it."""
    leaving.add("3")
    leaving.leaves(how, "3")
    leaving.serves("t1", "t2")
    _pending(leaving, exited(sync()), "3")
    leaving.right()
    exited(sync())
    leaving.provider.members.remove("t3")
    exited(sync())
    _settled_as(leaving, "1", "2")


def test_a_continue_of_the_run_that_stopped_holds_it_too(leaving):
    leaving.add("3")
    _reordered(leaving.world, leaving.rekordbox, "1", "3", "2")
    run_id = leaving.leaves("unread", "3")
    leaving.serves("t1", "t2")
    _pending(leaving, exited(drive(["--run", run_id, *VERB])), "3")
    leaving.right()
    exited(sync())
    _settled_as(leaving, "1", "3", "2")


def _at(hours: float) -> str:
    return (datetime.now(UTC) + timedelta(hours=hours)).isoformat()


@pytest.mark.parametrize("how", ("unread", "again-unread"))
def test_a_track_really_refused_is_said_so_once_six_hours_are_past(leaving, how):
    """And a sync in between whose add leaves it not known again renews nothing."""
    leaving.provider.wont = {"t3"}
    leaving.add("3")
    _reordered(leaving.world, leaving.rekordbox, "1", "3", "2")
    leaving.leaves(how, "3")
    for hours in (0, 3):
        _in(leaving, hours)
        _pending(leaving, exited(sync()), "3")
        leaving.right()
    _in(leaving, 5.9)
    leaving.monkeypatch.setattr("cratekit.sync.pair_write.timestamp", lambda: _at(5.9))
    leaving.leaves("unread", "3")
    _pending(leaving, exited(sync()), "3")
    leaving.right()
    _in(leaving, 6.1)
    done = exited(sync())
    assert done["data"]["totals"]["pending"] == [] and not _said(done)
    assert leaving.base() == ("t1", "t2") == tuple(leaving.provider.members)
    assert leaving.held == ["1", "3", "2"]


def test_a_request_that_raises_in_every_sync_holds_a_refused_track_no_longer(leaving):
    """Answered each time it was sent again, so none of them starts the six hours anew."""
    leaving.provider.wont = {"t3"}
    leaving.add("3")
    for hours, held in ((0, True), (5, True), (6.1, False)):
        _in(leaving, hours)
        leaving.monkeypatch.setattr("cratekit.sync.pair_write.timestamp", lambda at=hours: _at(at))
        leaving.provider.raising = 1
        done = exited(sync())
        assert bool(done["data"]["totals"]["pending"]) is held
        leaving.right()


@pytest.mark.parametrize("hours", (3, 7))
def test_an_answered_add_has_its_own_six_hours_after_one_that_failed(leaving, hours):
    """The first request failed and landed nothing; the next was answered without 3, which landed."""
    leaving.add("3")
    _reordered(leaving.world, leaving.rekordbox, "1", "3", "2")
    leaving.provider.fails(lost, lands=False, add=1)
    leaving.stops(lost)
    leaving.right()
    _in(leaving, hours)
    leaving.monkeypatch.setattr("cratekit.sync.pair_write.timestamp", lambda: _at(hours))
    leaving.leaves("unread", "3")
    _in(leaving, hours + 4)
    leaving.serves("t1", "t2")
    _pending(leaving, exited(sync()), "3")


def test_a_failed_add_since_starts_the_six_hours_again(leaving):
    leaving.add("3")
    leaving.provider.wont = {"t3"}
    leaving.leaves("unread", "3")
    _in(leaving, 5)
    leaving.monkeypatch.setattr("cratekit.sync.pair_write.timestamp", lambda: _at(5))
    leaving.provider.fails(lost, lands=False, add=1)
    run_id = leaving.stops(lost)
    leaving.right()
    leaving.provider.unread = True
    failed(drive(["--run", run_id, *VERB]))
    leaving.right()
    _in(leaving, 8)
    _pending(leaving, exited(sync()), "3")


def test_a_failed_adds_time_outlives_its_own_run_continued_and_another_add(leaving):
    """The continue writes over the failure's time, which its record and the one after it carry on."""
    leaving.add("3")
    _reordered(leaving.world, leaving.rekordbox, "1", "3", "2")
    leaving.provider.wont = {"t3"}
    leaving.leaves("unread", "3")

    def later(hours: float) -> None:
        leaving.right()
        _in(leaving, hours)
        leaving.monkeypatch.setattr("cratekit.sync.pair_write.timestamp", lambda: _at(hours))

    later(5)
    leaving.provider.wont = set()
    leaving.provider.fails(lost, lands=True, add=1)
    run_id = leaving.stops(lost)
    assert leaving.provider.members == ["t1", "t2", "t3"]
    for hours, command in ((5.1, lambda: drive(["--run", run_id, *VERB])), (5.2, sync)):
        later(hours)
        leaving.serves("t1", "t2")
        leaving.provider.unread = True
        failed(command())
    later(6.5)
    leaving.serves("t1", "t2")
    _pending(leaving, exited(sync()), "3")
    leaving.right()
    exited(sync())
    # The snapshot is stamped by the clock as it is, so the records made hours on are not let go.
    assert leaving.held == ["1", "3", "2"] and leaving.provider.members == ["t1", "t3", "t2"]


@pytest.mark.parametrize("shown", (True, False), ids=("the-latest", "an-earlier"))
def test_the_latest_answered_add_alone_says_what_settles_the_track(leaving, shown):
    """What it asked for with 3 is from after every add; what an earlier one did is from after that one."""
    leaving.provider.wont = {"t3"}
    if shown:
        leaving.add("3")
        leaving.leaves("unread", "3")
        leaving.add("4")
        leaving.leaves("unread", "3", "4")
        assert leaving.provider.members == ["t1", "t2", "t4"]
        assert exited(sync())["data"]["totals"]["pending"] == []
        return
    leaving.add("3", "4")
    leaving.leaves("unread", "3", "4")
    leaving.provider.wont = set()
    leaving.leaves("unread", "3")
    assert leaving.provider.members == ["t1", "t2", "t4", "t3"]
    leaving.serves("t1", "t2", "t4")
    _pending(leaving, exited(sync()), "3")


def test_an_add_that_leaves_it_not_known_again_once_the_six_hours_are_past_holds_it_no_longer(leaving):
    """The first add's time stands past its six hours too, or a refused track would be held for good."""
    leaving.provider.wont = {"t3"}
    leaving.add("3")
    leaving.leaves("unread", "3")
    _in(leaving, 6.1)
    leaving.monkeypatch.setattr("cratekit.sync.pair_write.timestamp", lambda: _at(6.1))
    leaving.leaves("unread", "3")
    assert exited(sync())["data"]["totals"]["pending"] == []


@pytest.mark.parametrize("named", (True, False), ids=("named", "unnamed"))
def test_a_reading_that_shows_the_adds_other_track_settles_the_refused_one_at_once(leaving, named):
    """3 landed, 4 is refused: the list from before the add doubts both, the one after it neither."""
    leaving.add("3", "4")
    leaving.provider.wont = {"t4"}
    leaving.leaves("unread", *(("4",) if named else ("3", "4")))
    if not named:
        leaving.serves("t1", "t2")
        _pending(leaving, exited(sync()), "3", "4")
        leaving.right()
    done = exited(sync())
    assert done["data"]["totals"]["pending"] == [] and not _said(done)
    assert leaving.base() == ("t1", "t2", "t3") == tuple(leaving.provider.members)


@pytest.mark.parametrize("lands", (True, False), ids=("landed", "not-landed"))
def test_a_request_sent_again_that_names_or_shows_another_track_settles_at_once(leaving, lands):
    """4 is refused by both sendings, and the read back shows 3, so it is from after them."""
    leaving.add("3", "4")
    leaving.provider.wont, leaving.provider.lands, leaving.provider.raising = {"t4"}, lands, 1
    done = exited(sync())
    assert done["data"]["totals"]["pending"] == [] and not _said(done)
    assert leaving.base() == ("t1", "t2", "t3")


@pytest.mark.parametrize("again", ("3", "4"), ids=("then-named", "after-named"))
def test_only_a_request_from_its_own_on_settles_a_track_sent_again(leaving, monkeypatch, again):
    """Each its own request: 3 refused and 4 then named settles 3; 3 named and 4 landed since does not."""
    monkeypatch.setattr(tidal_account, "ADD_CHUNK", 1)
    leaving.add("3", "4")
    provider, send = leaving.provider, leaving.provider.send
    if again == "3":
        provider.wont, provider.raising = {"t3"}, 1
        done = exited(sync())
        assert done["data"]["totals"]["pending"] == [] and leaving.base() == ("t1", "t2", "t4")
        return
    provider.between = ["t1", "t2", "t3"]
    asked: list[str] = []

    def second(kind, request):
        asked.append(kind)
        provider.raising = 1 if len(asked) == 2 else 0
        return send(kind, request)

    monkeypatch.setattr(provider, "send", second)
    _pending(leaving, exited(sync()), "4")
    assert provider.members == ["t1", "t2", "t3", "t4"] and len(asked) == 3
    leaving.right()
    exited(sync())
    _settled_as(leaving, "1", "2", "3", "4")


@pytest.mark.parametrize("refused", (False, True), ids=("answered", "refused-too"))
def test_a_later_add_answered_with_a_track_settles_the_earlier_one(leaving, refused):
    """5 is that later add's own, so a reading that shows it is from after both."""
    leaving.provider.wont = {"t3"}
    leaving.add("3")
    leaving.leaves("unread", "3")
    leaving.add("5")
    if refused:
        leaving.provider.wont = {"t3", "t5"}
        _pending(leaving, exited(sync()), "3")
        return
    done = exited(sync())
    assert done["data"]["totals"]["pending"] == [] and leaving.base() == ("t1", "t2", "t5")


def test_a_track_an_earlier_add_asked_for_says_nothing_of_a_later_one(leaving):
    """3 landed at the first add, 4 at the second: a read back from between them shows 3 and not 4."""
    leaving.add("3")
    leaving.leaves("unread", "3")
    leaving.add("4")
    _reordered(leaving.world, leaving.rekordbox, "4", "1", "3", "2")
    leaving.serves("t1", "t2")
    leaving.provider.unread, leaving.provider.unsaid = True, {"t3", "t4"}
    failed(sync())
    assert leaving.provider.members == ["t1", "t2", "t3", "t4"]
    leaving.serves("t1", "t2")
    leaving.provider.between = ["t1", "t2", "t3"]
    _pending(leaving, exited(sync()), "4")
    leaving.right()
    exited(sync())
    _settled_as(leaving, "4", "1", "3", "2")


def test_a_track_an_earlier_add_asked_for_and_this_answer_named_settles_as_any_other(leaving):
    """Named, 3 landed now whatever the first add did, so a list showing it is from after 4 was refused."""
    leaving.provider.wont = {"t3"}
    leaving.add("3")
    leaving.leaves("unread", "3")
    leaving.add("4")
    leaving.provider.wont = {"t4"}
    leaving.leaves("unread", "4")
    assert leaving.provider.members == ["t1", "t2", "t3"]
    assert exited(sync())["data"]["totals"]["pending"] == []


def test_an_earlier_requests_track_says_nothing_of_a_later_ones(leaving, monkeypatch):
    """3 was named, then 4's own request landed it unnamed: the list from between them shows 3 alone."""
    monkeypatch.setattr(tidal_account, "ADD_CHUNK", 1)
    leaving.add("3", "4")
    _reordered(leaving.world, leaving.rekordbox, "4", "3", "2", "1")
    leaving.leaves("unread", "4")
    leaving.serves("t1", "t2", "t3")
    _pending(leaving, exited(sync()), "4")
    leaving.right()
    exited(sync())
    _settled_as(leaving, "4", "3", "2", "1")


def test_a_request_answered_before_one_that_failed_leaves_its_track_in_doubt_and_one_never_sent_none(
    leaving, monkeypatch
):
    """3's was answered without it, 4's landed and raised, 5's was never sent and is refused."""
    monkeypatch.setattr(tidal_account, "ADD_CHUNK", 1)
    leaving.add("3", "4", "5")
    leaving.provider.unsaid, leaving.provider.wont = {"t3"}, {"t5"}
    leaving.provider.fails(lost, lands=True, add=2)
    leaving.stops(lost)
    assert leaving.provider.members == ["t1", "t2", "t3", "t4"]
    leaving.serves("t1", "t2")
    _pending(leaving, exited(sync()), "3", "4")


@pytest.mark.parametrize("old", (False, True), ids=("right", "old"))
def test_with_no_earlier_stop_a_track_not_named_is_read_as_refused(leaving, old):
    """As ever: nothing tells an old list as long as its count from a refusal."""
    leaving.add("3")
    leaving.provider.wont = {"t3"}
    leaving.provider.stale = leaving.provider.counted_before = old
    done = exited(sync())
    assert done["data"]["totals"]["pending"] == [] and not _said(done)
    assert leaving.base() == ("t1", "t2")


def test_the_adapter_says_what_each_answer_named_and_left_in_doubt(cfg, monkeypatch):
    """Each request's own others beside a track, none of one refused outright, and nothing asked."""
    monkeypatch.setattr(tidal_account, "ADD_CHUNK", 2)
    provider = Answered(["t0"], wont={"t2"}, unsaid={"t3"})
    remote = tidal_account.TidalAccount(AnsweredClient(provider), sleep=lambda seconds: None, cfg=cfg)
    assert remote.answered("mine") == service.Answered()
    remote.add_tracks("mine", ("t1", "t2", "t3", "t4"))
    assert remote.answered("mine") == service.Answered(named=frozenset({"t1", "t4"}))
    # An add with nothing left to ask for had no answer, so says nothing.
    remote.add_tracks("mine", ("t1",))
    assert remote.answered("mine") == service.Answered()
    provider.unsaid, provider.unread, provider.answered = {"t5", "t6"}, True, False
    with pytest.raises(CratekitError):
        remote.add_tracks("mine", ("t5", "t2", "t6"))
    asked = provider.asked["add"], provider.reads
    assert remote.answered("mine") == service.Answered(
        left={"t5": ("t2",), "t2": ("t5",), "t6": ()}
    )
    assert (provider.asked["add"], provider.reads) == asked
    # And an adapter kept for another add says nothing of the one before it.
    provider.unread, provider.unsaid, provider.raising = False, set(), 1
    remote.add_tracks("mine", ("t2",))
    assert remote.answered("mine") == service.Answered(left={"t2": ()})
    remote.add_tracks("mine", ("t2",))
    assert remote.answered("mine") == service.Answered()


AT = "2026-12-01T10:30:00+00:00"


@pytest.mark.parametrize(
    ("kept", "after", "found"),
    (
        ({"at": AT, "since": AT, "with": ["t4"]}, lambda beside: "t4" in beside, set()),
        ({"at": AT, "since": AT, "with": ["t4"]}, lambda beside: "t5" in beside, {"t3"}),
        ({"at": AT, "since": AT, "with": ["t4"]}, None, {"t3"}),
        ({"at": AT, "since": AT, "with": "t4"}, lambda beside: "t4" in beside, {"t3"}),
        ({"at": "not a moment", "with": []}, None, set()),
        ({"at": AT, "with": []}, None, set()),
        ({}, None, set()),
        (AT, lambda beside: True, {"t3"}),
    ),
    ids=("settled", "not-shown", "not-asked", "unread-beside", "unread-moment", "unread-since", "empty", "failed-request"),
)
def test_a_track_kept_with_its_adds_others_is_settled_by_them_alone(kept, after, found):
    """One of a failed request carries no others and is settled by time and a snapshot alone."""
    record = SimpleNamespace(done={"pl-1": {"asked": {"t3": kept}}})
    asked = pair_stopped.asked_lately(
        [record], account_id="pl-1", since=lambda at: True, lately=lambda at: True,
        new="new:", made="made", asked="asked", after=after,
    )
    assert asked == found
