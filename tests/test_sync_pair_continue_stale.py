"""R-2995: a run continued after its own stopped write never acts on the list from before it. D1 applies."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest

from cratekit.acquire import listing
from cratekit.core import provider_gate
from cratekit.modules.outbound import tidal_account
from cratekit.sync import (
    held_plan,
    pair_check,
    pair_cli,
    pair_held,
    pair_model,
    pair_stopped,
    unavailable,
)
from tests._sync_builders import exited, failed
from tests.cli_drive import drive
from tests.test_outbound_failed_add_read_back import FailingPlaylist, ceiling, lost
from tests.test_rebuild import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_rebuild import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_rebuild import cfg as cfg  # noqa: PLC0414
from tests.test_rebuild import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_rebuild import library as library  # noqa: PLC0414
from tests.test_sync_pair_discover import VERB, LivePlaylist, _codes, sync
from tests.test_sync_pair_discover import db as db  # noqa: PLC0414
from tests.test_sync_pair_discover import world as world  # noqa: PLC0414
from tests.test_sync_pair_failed_add_read_back import FAULTS, Stopping
from tests.test_sync_pair_failed_add_read_back import stopping as stopping  # noqa: PLC0414
from tests.test_sync_pair_order import _reordered


def _swap(stopping: Stopping, fault, *, order: tuple[str, ...] = ()) -> str:
    """One off and two on, the last not addable, the read back lost: the run it stopped."""
    stopping.provider.wont = {"t4"}
    stopping.world.rekordbox_remove(stopping.rekordbox, "1")
    stopping.add("3", "4")
    if order:
        _reordered(stopping.world, stopping.rekordbox, *order)
    stopping.provider.fault = fault
    run_id = failed(sync())["run_id"]
    assert stopping.provider.members == ["t2", "t3"] == list(stopping.pair().left)
    stopping.right()
    return run_id


def _again(run_id: str) -> dict:
    return failed(drive(["--run", run_id, *VERB]))["cause"]


@FAULTS
@pytest.mark.parametrize("order", ((), ("4", "3", "2")), ids=("no-order", "order-owed"))
def test_a_continue_served_the_list_from_before_its_write_takes_nothing_off(stopping, fault, order):
    run_id = _swap(stopping, fault, order=order)
    stopping.provider.old = ["t1", "t2"]
    cause = _again(run_id)
    assert cause["reason"] == "decision-stale" and cause["detail"]["let_go"] == []
    (moved,) = cause["detail"]["moved"]
    assert "was served stale: this pair was written lately and it served 2 track(s)" in moved["why"]
    assert cause["remediation"]["steps"] == [
        f"wait a few minutes for the provider to serve them as they stand, then continue "
        f"the run: crate --run {run_id} sync pair"
    ]
    assert stopping.provider.members == ["t2", "t3"]
    assert stopping.provider.moves == [] and stopping.base() == ("t1", "t2")
    # The continue it names finishes once the list is right, and no sync after loses a track.
    stopping.right()
    stopping.continued(run_id)
    wanted = [f"t{one}" for one in order if one != "4"] or ["t2", "t3"]
    for _ in range(2):
        assert stopping.provider.members == wanted == list(stopping.base())
        assert stopping.world.held(stopping.rekordbox) == list(order or ("2", "3", "4"))
        stopping.another_process()
        exited(sync())


def _asked(monkeypatch) -> list[tuple]:
    """Every read of a playlist through the catalogue, the check's and a plan's alike."""
    real, asked = LivePlaylist.tracks, []

    def tracks(one, limit=None, offset=0):
        asked.append((limit, offset))
        return real(one, limit, offset)

    monkeypatch.setattr(LivePlaylist, "tracks", tracks)
    return asked


@FAULTS
@pytest.mark.parametrize("landed", (False, True), ids=("refused", "landed"))
def test_the_right_list_is_read_once_and_the_continue_finishes(stopping, monkeypatch, fault, landed):
    """The add not known whole or not there alike: neither asks once more."""
    run_id = _swap(stopping, fault)
    if landed:
        stopping.provider.members.append("t4")
    there = list(stopping.provider.members)
    asked = _asked(monkeypatch)
    stopping.continued(run_id)
    assert asked == [(100, 0), (None, 0)]
    assert stopping.provider.members == there == list(stopping.base())
    assert stopping.world.held(stopping.rekordbox) == ["2", "3", "4"]


def test_a_run_the_ceiling_stopped_among_its_moves_is_held_to_what_its_order_began_from(
    stopping, monkeypatch
):
    """Nothing is left on the pair there: the order's own record says what its writes left."""
    provider = stopping.provider
    provider.fault = None
    stopping.add("5")
    exited(sync())
    for one in ("1", "2"):
        stopping.world.rekordbox_remove(stopping.rekordbox, one)
    stopping.add("3", "4")
    _reordered(stopping.world, stopping.rekordbox, "4", "3", "5")
    real = FailingPlaylist.move_by_indices

    def parked(self, indices, position):
        if provider.moves:
            raise ceiling()
        return real(self, indices, position)

    monkeypatch.setattr(FailingPlaylist, "move_by_indices", parked)
    stopped = failed(sync())
    assert stopped["cause"]["reason"] == provider_gate.CEILING and stopping.pair().left is None
    monkeypatch.setattr(FailingPlaylist, "move_by_indices", real)
    there = list(provider.members)
    assert set(there) == {"t3", "t4", "t5"} and there != ["t5", "t3", "t4"]
    stopping.right()
    provider.old = ["t1", "t2", "t5"]
    cause = _again(stopped["run_id"])
    assert provider.members == there, cause
    assert "was served stale" in cause["detail"]["moved"][0]["why"]
    stopping.right()
    asked = _asked(monkeypatch)
    stopping.continued(stopped["run_id"])
    assert asked == [(100, 0), (None, 0)] and provider.members == there


@pytest.mark.parametrize(
    ("now", "why"),
    (
        (["t2", "t3", "t5"], "holds 1 track(s) this run neither read nor added"),
        (["t3"], "lost 1 track(s) this run was not taking off"),
        (["t3", "t2"], "was reordered"),
    ),
    ids=("put-on", "taken-off", "reordered"),
)
def test_a_persons_own_change_between_is_refused_as_before(stopping, now, why):
    run_id = _swap(stopping, lost)
    stopping.provider.members[:] = now
    cause = _again(run_id)
    assert cause["detail"]["moved"][0]["why"].startswith(why)
    assert cause["remediation"]["steps"] == [pair_check.AGAIN]
    assert stopping.provider.members == now


@pytest.mark.parametrize("now", (["t2"], ["t1", "t2", "t3"]), ids=("added-off", "put-back"))
def test_a_persons_own_change_the_plan_covers_is_written_as_before(stopping, monkeypatch, now):
    """The track it added taken off, or the one it took off put back: asked about once, then its own plan's."""
    run_id = _swap(stopping, lost)
    stopping.provider.members[:] = now
    asked = _asked(monkeypatch)
    stopping.continued(run_id)
    assert asked == [(100, 0), (None, 0), (100, 1)]
    assert stopping.provider.members == ["t2", "t3"] == list(stopping.base())


def test_a_continue_that_failed_before_it_wrote_still_leaves_the_next_one_held(stopping):
    """It began its account half again later than the pair's record, which still stands."""
    run_id = _swap(stopping, lost)
    left_at = stopping.pair().left_at
    stopping.provider.fault = lost
    assert _again(run_id)["reason"] != "decision-stale" and stopping.pair().left_at == left_at
    stopping.right()
    stopping.provider.old = ["t1", "t2"]
    assert "was served stale" in _again(run_id)["detail"]["moved"][0]["why"]
    assert stopping.provider.members == ["t2", "t3"]


def test_a_continue_whose_steps_are_gone_is_held_to_what_the_pair_keeps(stopping):
    """The old list is then exactly the one the plan read."""
    run_id = _swap(stopping, lost)
    held_plan.steps_path(run_id).write_text("{not json")
    stopping.provider.old = ["t1", "t2"]
    assert "was served stale" in _again(run_id)["detail"]["moved"][0]["why"]
    assert stopping.provider.members == ["t2", "t3"]


@pytest.mark.parametrize("steps", (True, False), ids=("steps", "steps-gone"))
@pytest.mark.parametrize("unsaid", (False, True), ids=("named", "unsaid"))
def test_an_old_list_whose_first_track_alone_differs_refuses_and_names_a_new_run(stopping, steps, unsaid):
    """No later read tells it, whether or not the track there now is known to have landed."""
    provider = stopping.provider
    provider.fault, provider.wont = None, {"t4"}
    provider.unsaid = {"t3"} if unsaid else set()
    stopping.world.rekordbox_remove(stopping.rekordbox, "2")
    exited(sync())
    stopping.world.rekordbox_remove(stopping.rekordbox, "1")
    stopping.add("3", "4")
    provider.fault = lost
    run_id = failed(sync())["run_id"]
    assert provider.members == ["t3"] and stopping.pair().left == (() if unsaid else ("t3",))
    if not steps:
        held_plan.steps_path(run_id).write_text("{not json")
    stopping.right()
    provider.old = ["t1"]
    cause = _again(run_id)
    (moved,) = cause["detail"]["moved"]
    assert moved["why"] == "holds a track this pair's own write took off" + pair_check.OPENING_UNSURE
    assert cause["remediation"]["steps"] == [pair_check.AGAIN]
    assert pair_cli.LEFT_OUT in _codes(exited(sync())) and provider.members == ["t3"]
    stopping.right()
    exited(sync())
    exited(sync())
    assert provider.members == ["t3"] == list(stopping.base())
    assert stopping.world.held(stopping.rekordbox) == ["3", "4"]


def test_a_change_past_the_first_page_is_asked_about_where_the_list_differs(stopping, monkeypatch):
    monkeypatch.setitem(listing.PAGE_SIZES, "playlist_tracks", 2)
    provider = stopping.provider
    provider.fault, provider.wont = None, {"t7"}
    stopping.add("3", "4", "5")
    exited(sync())
    old = list(provider.members)
    stopping.world.rekordbox_remove(stopping.rekordbox, "4")
    stopping.add("6", "7")
    provider.fault, provider.sent = lost, False
    run_id = failed(sync())["run_id"]
    there = list(provider.members)
    assert (old, there) == (["t1", "t2", "t3", "t4", "t5"], ["t1", "t2", "t3", "t5", "t6"])
    stopping.right()
    provider.old = old
    asked = _asked(monkeypatch)
    assert "was served stale" in _again(run_id)["detail"]["moved"][0]["why"]
    assert asked[-1] == (2, 3) and provider.members == there


@FAULTS
def test_a_run_continued_after_a_later_sync_finished_its_pair_is_held_to_that_sync(stopping, fault):
    """The pair keeps no record of the stopped write then, only the snapshot."""
    run_id = _swap(stopping, fault)
    exited(sync())
    assert stopping.pair().left is None and stopping.base() == ("t2", "t3")
    stopping.another_process()
    stopping.provider.old = ["t1", "t2"]
    assert "was served stale" in _again(run_id)["detail"]["moved"][0]["why"]
    assert stopping.provider.members == ["t2", "t3"]
    stopping.right()
    stopping.continued(run_id)
    exited(sync())
    assert stopping.provider.members == ["t2", "t3"] == list(stopping.base())
    assert stopping.world.held(stopping.rekordbox) == ["2", "3", "4"]


@FAULTS
def test_a_run_continued_after_another_sent_its_moves_takes_nothing_off(stopping, monkeypatch, fault):
    """Those moves are in no step of its own, and the read from the second track agrees with the old list."""
    provider = stopping.provider
    run_id = _swap(stopping, fault, order=("4", "3", "2"))
    real, stopped = tidal_account.TidalAccount.settled_order, []

    def unread(self, playlist_id, **kwargs):
        stopped.append(playlist_id)
        raise ceiling()

    monkeypatch.setattr(tidal_account.TidalAccount, "settled_order", unread)
    failed(sync())
    monkeypatch.setattr(tidal_account.TidalAccount, "settled_order", real)
    assert stopped and provider.members == ["t3", "t2"]
    stopping.another_process()
    provider.old = ["t1", "t2"]
    (moved,) = _again(run_id)["detail"]["moved"]
    assert moved["why"].endswith(pair_check.OPENING_UNSURE) and provider.members == ["t3", "t2"]
    stopping.right()
    exited(sync())
    exited(sync())
    assert provider.members == ["t3", "t2"] == list(stopping.base())
    assert stopping.world.held(stopping.rekordbox) == ["4", "3", "2"]


def test_a_swap_undone_by_hand_is_synced_by_a_new_run(stopping):
    """A read from the second track says no write of the pair's left that order."""
    _swap(stopping, lost)
    stopping.provider.members[:] = ["t1", "t2"]
    exited(sync())
    assert stopping.provider.members == ["t2", "t3"] == list(stopping.base())


def test_one_track_put_back_where_nothing_is_known_left_leaves_that_pair_out_six_hours(
    stopping, monkeypatch
):
    """Left out, never a refusal, which would stop every other pair of the run."""
    provider, world = stopping.provider, stopping.world
    provider.wont, provider.fault = {"t4"}, lost
    world.rekordbox_remove(stopping.rekordbox, "1", "2")
    stopping.add("4")
    failed(sync())
    assert provider.members == [] and stopping.pair().left == ()
    stopping.right()
    provider.members[:] = ["t2"]
    assert pair_cli.LEFT_OUT in _codes(exited(sync()))
    assert provider.members == ["t2"]
    later = datetime.now(UTC) + timedelta(hours=7)
    monkeypatch.setattr(unavailable, "now", lambda: later)
    exited(sync())
    assert provider.members == []


def test_a_first_track_put_on_an_emptied_playlist_is_not_held():
    left = pair_held.Left(at=NOW, account=(), before=frozenset({"a"}))
    assert left.opening_alone(["a"]) and not left.opening_alone(["n"])
    assert not left.opening_alone(["a", "b"])
    assert not pair_held.Left(at=NOW, account=()).opening_alone(["a"])


def test_what_was_left_is_held_to_whatever_the_age_of_the_sync_before(monkeypatch):
    """Its steps gone and the pair last synced a day before, or never."""
    there = _held(monkeypatch, start=("b", "c"), carried=True)
    old = SimpleNamespace(synced=(NOW - timedelta(days=1)).isoformat(), left_at="")
    for pair in (old, None):
        steps = SimpleNamespace(has=lambda step: False)
        assert pair_check._as_planned(SimpleNamespace(unread=(), taken_off_there=()), steps, pair, there) == there.doubt
        assert pair_check._as_planned(SimpleNamespace(unread=(), taken_off_there=()), steps, pair) is None


# ── what a list is held to ──────────────────────────────────────────────────

NOW = datetime(2026, 1, 2, tzinfo=UTC)


def _held(monkeypatch, *, synced=None, moved=False, left=None, left_hours=1.0, start=None, start_hours=1.0, carried=False):
    """What the check holds the pair to, one off and two on, an unread track beside."""
    monkeypatch.setattr(unavailable, "now", lambda: NOW)

    def ago(hours):
        return (NOW - timedelta(hours=hours)).isoformat() if hours is not None else "never"

    one = SimpleNamespace(
        account_adds=("c", "d"), account_removes=("a", "z"), own_adds_off=(),
        unread=(SimpleNamespace(remote_id="u"),),
    )
    ordering = None if start is None else {pair_stopped.START: list(start), pair_stopped.AT: ago(start_hours)}
    steps = SimpleNamespace(
        get=lambda step: None if carried or step != pair_model.STEP_ORDERING else ordering,
        carried=lambda step: {} if moved and step == pair_model.STEP_ACCOUNT
        else ordering if carried and step == pair_model.STEP_ORDERING else None,
    )
    pair = SimpleNamespace(
        left=left, left_at=ago(left_hours) if left is not None else "",
        account=synced, synced=ago(1), kept_off=("k",),
    )
    return pair_check._left_there(one, steps, pair)


def test_the_later_of_the_pairs_record_and_the_orders_is_what_was_left(monkeypatch):
    assert _held(monkeypatch) is None, "a pair that keeps nothing is held to nothing"
    assert _held(monkeypatch, left=("b", "c")).tracks == ("b", "c")
    assert _held(monkeypatch, start=("b", "d")).tracks == ("b", "d")
    assert _held(monkeypatch, start=("b", "d"), carried=True).tracks == ("b", "d")
    both = {"left": ("b", "c"), "start": ("b", "d")}
    assert _held(monkeypatch, **both, left_hours=2).tracks == ("b", "d")
    assert _held(monkeypatch, **both, start_hours=2).tracks == ("b", "c")
    # A sync's snapshot counts where it lacks a track this plan takes off, so it is a later sync's.
    assert _held(monkeypatch, synced=("a", "z", "b")) is None
    assert _held(monkeypatch, synced=("b", "k", "c")).tracks == ("b", "c")
    assert _held(monkeypatch, synced=("b", "c"), start=("b", "d"), start_hours=2).tracks == ("b", "c")
    # Neither past six hours, and a moment that does not read is taken as now.
    assert _held(monkeypatch, left=("b", "c"), left_hours=7) is None
    assert _held(monkeypatch, **both, left_hours=5, start_hours=7).tracks == ("b", "c")
    assert _held(monkeypatch, **both, left_hours=None).tracks == ("b", "c")


def test_a_listing_is_held_to_the_tracks_that_were_left_and_not_their_order(monkeypatch):
    there = _held(monkeypatch, left=("b", "z", "c"))
    # As left, its own moves landed, an unconfirmed add there, and a removal not known to have landed.
    for right in ("bzc", "zcb", "bzcd", "bc", "bzcu"):
        assert there.doubt(list(right)) is None, right
    # A track it took off back again, and one it left not there, each where the lists differ.
    assert there.doubt(["b", "u", "a", "c"]) == 2
    assert there.doubt(["a", "b", "z"]) == 1
    assert there.doubt(["b", "z"]) == 2


def test_only_a_first_track_the_write_took_off_reads_as_an_old_opening(monkeypatch):
    there = _held(monkeypatch, left=("c", "b"))
    assert there.opening_alone(["a", "b"])
    # An addition not known to have landed goes to the end, so it stands first only alone.
    assert _held(monkeypatch, left=()).opening_alone(["a"])
    assert not _held(monkeypatch, left=("b",)).opening_alone(["a", "b"])
    # And only its own first track, unless its write began: any other order there is a person's.
    assert not _held(monkeypatch, left=("b", "c")).opening_alone(["a", "b"])
    assert _held(monkeypatch, left=("b", "c"), moved=True).opening_alone(["a", "b"])
    assert not _held(monkeypatch, left=("c", "b", "e")).opening_alone(["a", "e", "b"])
    for told in ([], ["c", "b"], ["d", "b"], ["a", "c", "b"], ["a", "x"]):
        assert not there.opening_alone(told), told
