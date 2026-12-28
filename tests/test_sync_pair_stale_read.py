"""R-2926: a pair whose account playlist is served stale and short is left for later, not called withheld. D1 applies."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest

from cratekit.acquire import listing
from cratekit.core.exit_codes import ExitCode
from cratekit.modules.outbound import account as account_module
from cratekit.modules.outbound import pairs, tidal_account
from cratekit.sync import pair_check, pair_cli, pair_held, unavailable
from tests import outbound_fakes
from tests._sync_builders import exited, failed
from tests.cli_drive import drive
from tests.test_outbound_stale_count import SwappedClient
from tests.test_rebuild import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_rebuild import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_rebuild import cfg as cfg  # noqa: PLC0414
from tests.test_rebuild import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_rebuild import library as library  # noqa: PLC0414
from tests.test_sync_pair_discover import VERB, LivePlaylist, _codes, _said, sync
from tests.test_sync_pair_discover import db as db  # noqa: PLC0414
from tests.test_sync_pair_discover import world as world  # noqa: PLC0414
from tests.test_sync_pair_stale_count import ORDERED, OddOpensPastTheCount, Real, Sitting
from tests.test_sync_pair_stopped_order import _reordered, _stop_once, _stopping


def _served_from_before(world, monkeypatch, old: dict[str, list[str]]) -> list[tuple]:
    """The count right, a read from the start serving ``old``, a later one the playlist as it is.

    Answers every read of a playlist in ``old``, as ``(limit, offset)``; emptying
    ``old`` makes the provider's reads right again.
    """
    real, asked = LivePlaylist.tracks, []

    def tracks(self, limit=None, offset=0):
        if self.playlist_id not in old:
            return real(self, limit, offset)
        asked.append((limit, offset))
        if offset:
            return real(self, limit, offset)
        members = self.world.account.playlists[self.playlist_id]
        self.world.account.playlists[self.playlist_id] = old[self.playlist_id]
        try:
            return real(self, limit, offset)
        finally:
            self.world.account.playlists[self.playlist_id] = members

    monkeypatch.setattr(LivePlaylist, "tracks", tracks)
    monkeypatch.setattr(
        LivePlaylist, "num_tracks",
        property(lambda self: len(self.world.account.playlists.get(self.playlist_id, []))),
    )
    return asked


def _pair(world, name: str = "Opener", *tracks: str) -> tuple[str, str]:
    rekordbox = world.in_gig_ready(name, *(tracks or ("1", "2")))
    exited(sync())
    return rekordbox, world.titled(f"GIG READY {name}")


# ── the plan ────────────────────────────────────────────────────────────────


def test_an_order_owed_before_a_stale_read_is_still_owed_after_it(world, cfg, monkeypatch):
    """The card's sitting: three added, two still owed their order, and the start served as before."""
    sitting = Sitting(world, monkeypatch)
    provider = sitting.provider
    provider.shuffled = OddOpensPastTheCount(provider)
    failed(sync())
    provider.shuffled = set()
    assert provider.members == ["t4", "t5", "t7", "t6"] and provider.moves == []
    held = pairs.PairStore(cfg).get(sitting.account_id)
    provider.count, provider.served_first = 4, 2
    old = {sitting.account_id: ["t4", "t5"]}
    _served_from_before(world, monkeypatch, old)
    adapter = tidal_account.TidalAccount(SwappedClient(provider), sleep=lambda s: None, cfg=cfg)
    monkeypatch.setattr(
        account_module, "resolve", outbound_fakes.account_factory(Real(world.account, adapter))
    )
    envelope = exited(sync())
    said = _said(envelope, pair_cli.LEFT_OUT)
    assert "declares 4 track(s) and served 2" in said
    assert f"crate sync pair {sitting.account_id} tries it again" in said
    assert pair_cli.WITHHELD not in _codes(envelope) and "withh" not in str(envelope)
    assert pairs.PairStore(cfg).get(sitting.account_id) == held, "something was recorded"
    assert provider.moves == [] and provider.members == ["t4", "t5", "t7", "t6"]
    assert world.held(sitting.rekordbox) == ["7", "5", "6", "4"]
    old.clear()
    provider.served_first = None
    sitting.fresh()
    exited(sync())
    assert provider.members == ORDERED
    assert pairs.PairStore(cfg).get(sitting.account_id).account == tuple(ORDERED)


def test_a_track_taken_off_since_is_not_brought_into_rekordbox_by_a_stale_read(
    world, cfg, monkeypatch
):
    rekordbox, account_id = _pair(world)
    held = pairs.PairStore(cfg).get(account_id)
    world.account.playlists[account_id] = ["t1", "t2", "t4", "t5"]
    asked = _served_from_before(world, monkeypatch, {account_id: ["t1", "t2", "t3"]})
    envelope = exited(sync())
    assert pair_cli.LEFT_OUT in _codes(envelope)
    assert world.held(rekordbox) == ["1", "2"], "a track no longer on the account was added"
    assert pairs.PairStore(cfg).get(account_id) == held
    assert asked[-1] == (100, 3)


def test_a_run_whose_one_pair_is_left_out_does_not_say_no_playlist_is_paired(world, monkeypatch):
    _rekordbox, account_id = _pair(world)
    world.account.playlists[account_id] = ["t1", "t2", "t3", "t4"]
    _served_from_before(world, monkeypatch, {account_id: ["t1", "t2"]})
    envelope = exited(sync())
    assert _codes(envelope) == {pair_cli.LEFT_OUT}, envelope["warnings"]


def test_the_other_pairs_are_still_synced(world, monkeypatch):
    gig = world.folder("GIG READY")
    opener = world.playlist("Opener", "1", "2", under=gig)
    second = world.playlist("Second", "4", "5", under=gig)
    exited(sync())
    first_id, second_id = world.titled("GIG READY Opener"), world.titled("GIG READY Second")
    world.account.playlists[first_id] = ["t1", "t2", "t3"]
    _served_from_before(world, monkeypatch, {first_id: ["t1", "t2"]})
    nothing = exited(sync())
    assert "every other pair is already the same list" in _said(nothing, pair_cli.NOTHING)
    world.rekordbox_add(second, "6")
    envelope = exited(sync())
    assert first_id in _said(envelope, pair_cli.LEFT_OUT)
    assert world.account.playlists[second_id] == ["t4", "t5", "t6"]
    assert world.held(opener) == ["1", "2"]


@pytest.mark.parametrize("marked", [True, False], ids=["marked", "not-marked"])
def test_a_named_pair_read_stale_refuses_and_names_the_command_that_retries_it(
    world, cfg, monkeypatch, marked
):
    if marked:
        rekordbox, account_id = _pair(world)
        named = [account_id]
    else:
        rekordbox = world.playlist("Warmup", "1", "2", under=world.folder("WIP"))
        account_id = world.account.create_playlist("Warmup")
        named = [account_id, "--rekordbox", rekordbox]
    world.account.playlists[account_id] = ["t1", "t2", "t3", "t4"]
    _served_from_before(world, monkeypatch, {account_id: ["t1", "t2"]})
    envelope = exited(sync([*VERB, *named]), ExitCode.UPSTREAM_UNAVAILABLE)
    cause = envelope["cause"]
    assert cause["reason"] == "sync-pair-account-lagging"
    assert cause["detail"]["problem"] == "read-stale"
    assert cause["remediation"]["steps"][-1].endswith(f"run crate sync pair {' '.join(named)}")
    assert (pairs.PairStore(cfg).get(account_id) is not None) is marked


@pytest.mark.parametrize("gone", ["t2", "t4"], ids=["middle", "end"])
def test_tracks_truly_withheld_read_as_before(world, monkeypatch, gone):
    rekordbox, account_id = _pair(world, "Opener", "1", "2", "3", "4")
    real = LivePlaylist.tracks
    monkeypatch.setattr(LivePlaylist, "num_tracks", property(lambda self: 4))
    monkeypatch.setattr(
        LivePlaylist, "tracks",
        lambda self, limit=None, offset=0: [
            one for one in real(self, limit, offset) if one.id != gone
        ],
    )
    envelope = exited(sync())
    assert pair_cli.WITHHELD in _codes(envelope) and pair_cli.LEFT_OUT not in _codes(envelope)
    assert world.held(rekordbox) == ["1", "2", "3", "4"]
    assert world.account.playlists[account_id] == ["t1", "t2", "t3", "t4"]


def test_a_whole_pair_is_read_with_no_request_past_its_end(world, monkeypatch):
    _rekordbox, account_id = _pair(world)
    old = {account_id: world.account.playlists[account_id]}
    asked = _served_from_before(world, monkeypatch, old)
    exited(sync())
    assert asked == [(100, 0), (None, 0)]


# ── the check and the write ─────────────────────────────────────────────────


def test_a_read_that_turns_stale_after_the_plan_stops_the_write_saying_so(world, cfg, monkeypatch):
    rekordbox, account_id = _pair(world)
    world.rekordbox_add(rekordbox, "6")
    held = pairs.PairStore(cfg).get(account_id)
    world.account.playlists[account_id] = ["t1", "t2", "t4"]
    real = pair_cli.check

    def check(*args, **kwargs):
        _served_from_before(world, monkeypatch, {account_id: ["t1", "t2"]})
        return real(*args, **kwargs)

    monkeypatch.setattr(pair_cli, "check", check)
    envelope = failed(sync())
    assert envelope["cause"]["reason"] == "decision-stale"
    (moved,) = envelope["cause"]["detail"]["moved"]
    assert moved["playlist_id"] == account_id
    assert "was served stale: it declares 3 track(s) and served 2" in moved["why"]
    assert "were not served as they stand now" in envelope["cause"]["message"]
    assert envelope["cause"]["remediation"]["steps"] == [
        f"wait a few minutes for the provider to serve them as they stand, then continue "
        f"the run: crate --run {envelope['run_id']} sync pair"
    ]
    assert envelope["cause"]["detail"]["let_go"] == []
    assert world.account.playlists[account_id] == ["t1", "t2", "t4"]
    assert world.held(rekordbox) == ["1", "2", "6"]
    assert pairs.PairStore(cfg).get(account_id).account == held.account


def test_the_continue_a_stale_check_names_writes_the_plan_once_the_read_is_right(
    world, cfg, monkeypatch
):
    rekordbox, account_id = _pair(world)
    world.rekordbox_add(rekordbox, "6")
    world.account.playlists[account_id] = ["t1", "t2", "t4"]
    old: dict[str, list[str]] = {}
    _served_from_before(world, monkeypatch, old)
    real = pair_cli.check

    def check(*args, **kwargs):
        old[account_id] = ["t1", "t2"]
        return real(*args, **kwargs)

    monkeypatch.setattr(pair_cli, "check", check)
    stopped = failed(sync())
    monkeypatch.setattr(pair_cli, "check", real)
    old.clear()
    named = stopped["cause"]["remediation"]["steps"][0].rpartition(": crate ")[2]
    exited(drive(named.split()))
    # The order the same two changes sync to with no stale read between.
    assert world.account.playlists[account_id] == ["t1", "t2", "t6", "t4"]
    assert world.held(rekordbox) == ["1", "2", "6", "4"]


def test_the_continue_a_stale_check_names_leaves_out_the_runs_rehearsal_words():
    """A run begun with ``--rehearse`` keeps it, and continued with it writes nothing."""
    begun = ("sync", "pair", "pl-1", "--rehearse", "--if-required")
    assert pair_cli._writing(begun) == ("sync", "pair", "pl-1")
    assert pair_cli._writing(None) == ("sync", "pair")


def test_a_run_begun_as_a_rehearsal_names_the_continue_that_writes(world, monkeypatch):
    rekordbox, account_id = _pair(world)
    world.rekordbox_add(rekordbox, "6")
    world.account.playlists[account_id] = ["t1", "t2", "t4"]
    run_id = exited(drive([*VERB, "--rehearse"]))["run_id"]
    old: dict[str, list[str]] = {}
    _served_from_before(world, monkeypatch, old)
    real = pair_cli.check

    def check(*args, **kwargs):
        old[account_id] = ["t1", "t2"]
        return real(*args, **kwargs)

    monkeypatch.setattr(pair_cli, "check", check)
    go = ["--run", run_id, "sync", "pair"]
    for gate in (pair_cli.REKORDBOX_GATE, pair_cli.ACCOUNT_GATE):
        exited(drive(go), ExitCode.DECISION_REQUIRED)
        exited(drive(["run", "decide", run_id, gate, "apply", "--actor", "session"]))
    stopped = failed(drive(go))
    assert stopped["cause"]["remediation"]["steps"][0].endswith(f": crate --run {run_id} sync pair")


def test_a_list_that_moved_beside_one_served_stale_asks_for_a_new_run(cfg):
    moved = [
        pair_check.Moved("account", "one", "One", "was served stale", lags=True),
        pair_check.Moved("account", "two", "Two", "lists another track"),
    ]
    refused = pair_check._stale(cfg, moved, begun=False, unread="", continues="crate --run R")
    assert refused.cause.remediation.steps == (pair_check.AGAIN,)
    assert "2 list(s) moved since the plan" in refused.cause.message


def test_an_order_refused_over_a_stale_read_names_the_command_that_continues_it(
    world, cfg, monkeypatch
):
    """The run's own additions are what the start is served from before."""
    sitting = Sitting(world, monkeypatch)
    provider = sitting.provider
    provider.right_from = 1
    real = provider.wrote

    def wrote(before):
        real(before)
        if len(provider.members) > len(before):
            provider.served_first = len(before)

    monkeypatch.setattr(provider, "wrote", wrote)
    adapter = tidal_account.TidalAccount(SwappedClient(provider), sleep=lambda s: None, cfg=cfg)
    monkeypatch.setattr(
        account_module, "resolve", outbound_fakes.account_factory(Real(world.account, adapter))
    )
    stopped = failed(sync())
    cause = stopped["cause"]
    assert cause["detail"]["problem"] == "read-stale" and provider.moves == []
    assert cause["remediation"]["steps"][-1] == (
        f"continue the run: crate --run {stopped['run_id']} sync pair"
    )
    assert "cannot play" not in str(cause)
    provider.served_first = None
    monkeypatch.setattr(provider, "wrote", real)
    sitting.continued(stopped["run_id"])
    assert provider.members == ORDERED


# ── R-2942: a stale start as long as the count, or longer ───────────────────


def _swapped(world, *, off: tuple[str, ...] = ("2",), on: tuple[str, ...] = ("4",)):
    """A pair of three, ``off`` taken off and ``on`` added in rekordbox, synced: its ids and the old list."""
    rekordbox, account_id = _pair(world, "Opener", "1", "2", "3")
    old = list(world.account.playlists[account_id])
    world.rekordbox_remove(rekordbox, *off)
    world.rekordbox_add(rekordbox, *on)
    exited(sync())
    return rekordbox, account_id, old


def _hours_on(monkeypatch, hours: float) -> None:
    moment = datetime.now(UTC) + timedelta(hours=hours)
    monkeypatch.setattr(unavailable, "now", lambda: moment)


@pytest.mark.parametrize(
    ("off", "left"), [(("2",), ["1", "3", "4"]), (("2", "3"), ["1", "4"])], ids=["as-long", "longer"]
)
def test_the_list_from_before_a_swap_served_again_plans_nothing_and_names_the_retry(
    world, cfg, monkeypatch, off, left
):
    rekordbox, account_id, old = _swapped(world, off=off)
    now = [f"t{one}" for one in left]
    assert world.held(rekordbox) == left and world.account.playlists[account_id] == now
    held = pairs.PairStore(cfg).get(account_id)
    before = {account_id: old}
    _served_from_before(world, monkeypatch, before)
    envelope = exited(sync())
    said = _said(envelope, pair_cli.LEFT_OUT)
    assert "was synced lately and served 3 track(s) other than that sync left" in said
    assert f"crate sync pair {account_id} tries it again" in said
    assert _codes(envelope) == {pair_cli.LEFT_OUT} and envelope["data"]["items"] == []
    assert world.held(rekordbox) == left and world.account.playlists[account_id] == now
    assert pairs.PairStore(cfg).get(account_id) == held, "something was recorded"
    before.clear()
    again = exited(sync())
    assert pair_cli.LEFT_OUT not in _codes(again) and again["outcome"] == "no_op"
    assert world.held(rekordbox) == left and world.account.playlists[account_id] == now


def test_a_named_pair_served_its_old_list_as_long_as_the_count_refuses(world, monkeypatch):
    _rekordbox, account_id, old = _swapped(world)
    _served_from_before(world, monkeypatch, {account_id: old})
    cause = exited(sync([*VERB, account_id]), ExitCode.UPSTREAM_UNAVAILABLE)["cause"]
    assert cause["reason"] == "sync-pair-account-lagging"
    assert cause["detail"] == {"account_id": account_id, "problem": "read-stale", "listed": 3}


def test_an_old_list_short_by_its_withheld_last_track_plans_nothing(world, monkeypatch):
    """R-3007. Nothing is served past its end, as past a right list ending there."""
    rekordbox, account_id, old = _swapped(world)
    now = {account_id: old}
    _served_from_before(world, monkeypatch, now)
    monkeypatch.setattr(LivePlaylist, "num_tracks", property(lambda self: 4))
    said = _said(exited(sync()), pair_cli.LEFT_OUT)
    assert "declares 4 track(s) and served 3, and a" in said and f"crate sync pair {account_id}" in said
    assert world.held(rekordbox) == ["1", "3", "4"]
    now.clear()
    exited(sync())
    assert world.held(rekordbox) == ["1", "3", "4"]


@pytest.mark.parametrize(
    ("hours", "more"), [(1, [(100, 1)]), (5.9, [(100, 1)]), (6.1, [])], ids=["hour", "under", "old"]
)
def test_a_persons_own_swap_syncs_and_only_a_pair_written_lately_is_asked_about_again(
    world, monkeypatch, hours, more
):
    rekordbox, account_id, _old = _swapped(world)
    world.account.playlists[account_id] = ["t1", "t4", "t5"]
    asked = _served_from_before(world, monkeypatch, {account_id: ["t1", "t4", "t5"]})
    _hours_on(monkeypatch, hours)
    gate = drive(VERB)
    assert asked == [(100, 0), (None, 0), *more]
    exited(gate, ExitCode.DECISION_REQUIRED)
    exited(sync())
    assert world.held(rekordbox) == ["1", "4", "5"]
    assert world.account.playlists[account_id] == ["t1", "t4", "t5"]


def test_a_pair_reordered_by_hand_since_its_sync_still_syncs(world, monkeypatch):
    rekordbox, account_id = _pair(world, "Opener", "1", "2", "3")
    now = ["t3", "t1", "t2"]
    world.account.playlists[account_id] = now
    asked = _served_from_before(world, monkeypatch, {account_id: now})
    exited(sync())
    assert asked[2] == (100, 1)
    assert world.held(rekordbox) == ["3", "1", "2"]


def test_an_old_order_served_again_is_not_brought_into_rekordbox(world, monkeypatch):
    rekordbox, account_id = _pair(world, "Opener", "1", "2", "3")
    world.account.playlists[account_id] = ["t3", "t2", "t1"]
    exited(sync())
    assert world.held(rekordbox) == ["3", "2", "1"]
    _served_from_before(world, monkeypatch, {account_id: ["t1", "t2", "t3"]})
    envelope = exited(sync())
    assert _codes(envelope) == {pair_cli.LEFT_OUT}
    assert world.held(rekordbox) == ["3", "2", "1"]


def test_the_old_list_served_after_a_write_that_stopped_part_way_through_its_order(
    world, cfg, monkeypatch
):
    """The write added one, took one off and stopped at its order, so the snapshot is from before it."""
    rekordbox, account_id = _pair(world, "Opener", "1", "2", "3", "4")
    old = list(world.account.playlists[account_id])
    world.rekordbox_remove(rekordbox, "4")
    world.rekordbox_add(rekordbox, "5")
    _reordered(world, rekordbox, "5", "1", "2", "3")
    _stopping(world, monkeypatch, account_id, 1)
    failed(sync())
    assert sorted(world.account.playlists[account_id]) == ["t1", "t2", "t3", "t5"]
    now = list(world.account.playlists[account_id])
    before = {account_id: old}
    _served_from_before(world, monkeypatch, before)
    envelope = exited(sync())
    assert "was synced lately and served 4" in _said(envelope, pair_cli.LEFT_OUT)
    assert world.held(rekordbox) == ["5", "1", "2", "3"]
    assert world.account.playlists[account_id] == now
    before.clear()
    exited(sync())
    assert world.held(rekordbox) == ["5", "1", "2", "3"]
    assert world.account.playlists[account_id] == ["t5", "t1", "t2", "t3"]


def test_the_old_list_met_at_the_check_waits_and_the_continue_writes_the_plan(
    world, monkeypatch
):
    rekordbox, account_id, old = _swapped(world)
    world.rekordbox_add(rekordbox, "6")
    before: dict[str, list[str]] = {}
    _served_from_before(world, monkeypatch, before)
    real = pair_cli.check

    def check(*args, **kwargs):
        before[account_id] = old
        return real(*args, **kwargs)

    monkeypatch.setattr(pair_cli, "check", check)
    stopped = failed(sync())
    cause = stopped["cause"]
    assert cause["reason"] == "decision-stale" and cause["detail"]["let_go"] == []
    (moved,) = cause["detail"]["moved"]
    assert "it was synced lately and served 3 track(s) other than the plan's" in moved["why"]
    named = cause["remediation"]["steps"][0].rpartition(": crate ")[2]
    assert named == f"--run {stopped['run_id']} sync pair"
    assert world.account.playlists[account_id] == ["t1", "t3", "t4"]
    monkeypatch.setattr(pair_cli, "check", real)
    before.clear()
    exited(drive(named.split()))
    assert world.account.playlists[account_id] == ["t1", "t3", "t4", "t6"]
    assert world.held(rekordbox) == ["1", "3", "4", "6"]


def test_a_list_a_person_changed_before_the_check_still_asks_for_a_new_run(world, monkeypatch):
    rekordbox, account_id, _old = _swapped(world)
    world.rekordbox_add(rekordbox, "6")
    real = pair_cli.check

    def check(*args, **kwargs):
        world.account.playlists[account_id] = ["t1", "t4", "t5"]
        return real(*args, **kwargs)

    monkeypatch.setattr(pair_cli, "check", check)
    cause = failed(sync())["cause"]
    assert cause["remediation"]["steps"] == [pair_check.AGAIN]
    assert world.account.playlists[account_id] == ["t1", "t4", "t5"]


def test_a_continue_reads_its_own_writes_as_its_own_and_waits_on_an_older_list(world, monkeypatch):
    """The run added two and stopped before its order: its own doing asks nothing, an older list does."""
    rekordbox, account_id, old = _swapped(world)
    world.rekordbox_add(rekordbox, "5", "6")
    _reordered(world, rekordbox, "6", "1", "3", "4", "5")
    _stop_once(world, monkeypatch, account_id, lambda members, asked: 0, sent=False)
    run = ["--run", failed(sync())["run_id"], "sync", "pair"]
    assert world.account.playlists[account_id] == ["t1", "t3", "t4", "t6", "t5"]
    before = {account_id: [*old, "t7", "t8"]}
    asked = _served_from_before(world, monkeypatch, before)
    stopped = failed(drive(run))
    assert stopped["cause"]["detail"]["moved"][0]["why"].startswith("was served stale")
    assert f"crate {' '.join(run)}" in stopped["cause"]["remediation"]["steps"][0]
    before[account_id] = list(world.account.playlists[account_id])
    asked.clear()
    exited(drive(run))
    assert asked == [(100, 0), (None, 0)]
    assert world.account.playlists[account_id] == ["t6", "t1", "t3", "t4", "t5"]


def test_a_change_past_the_first_page_is_asked_about_where_the_list_differs(world, monkeypatch):
    """An addition goes to the end, so on a long playlist the page from offset 1 can miss it."""
    monkeypatch.setitem(listing.PAGE_SIZES, "playlist_tracks", 2)
    rekordbox, account_id = _pair(world, "Opener", "1", "2", "3", "4", "5")
    old = list(world.account.playlists[account_id])
    world.rekordbox_remove(rekordbox, "4")
    world.rekordbox_add(rekordbox, "6")
    exited(sync())
    asked = _served_from_before(world, monkeypatch, {account_id: old})
    envelope = exited(sync())
    assert _codes(envelope) == {pair_cli.LEFT_OUT} and asked[-1] == (2, 3)
    assert world.held(rekordbox) == ["1", "2", "3", "5", "6"]


def test_a_change_past_the_first_page_is_asked_about_though_the_first_track_differs_too(
    world, monkeypatch
):
    monkeypatch.setitem(listing.PAGE_SIZES, "playlist_tracks", 2)
    rekordbox, account_id = _pair(world, "Opener", "1", "2", "3", "4", "5")
    old = list(world.account.playlists[account_id])
    world.rekordbox_remove(rekordbox, "1", "5")
    world.rekordbox_add(rekordbox, "6", "7")
    _reordered(world, rekordbox, "6", "2", "3", "4", "7")
    exited(sync())
    asked = _served_from_before(world, monkeypatch, {account_id: old})
    assert _codes(exited(sync())) == {pair_cli.LEFT_OUT} and asked[-1] == (2, 4)
    assert world.held(rekordbox) == ["6", "2", "3", "4", "7"]


def test_a_far_change_after_a_stopped_order_is_asked_about_though_the_first_differs_too(
    world, monkeypatch
):
    monkeypatch.setitem(listing.PAGE_SIZES, "playlist_tracks", 2)
    rekordbox, account_id = _pair(world, "Opener", "1", "2", "3", "4", "5")
    old = list(world.account.playlists[account_id])
    world.rekordbox_remove(rekordbox, "1", "5")
    world.rekordbox_add(rekordbox, "6", "7")
    _reordered(world, rekordbox, "6", "2", "3", "4", "7")
    _stopping(world, monkeypatch, account_id, 1)
    failed(sync())
    assert world.account.playlists[account_id] == ["t6", "t2", "t3", "t4", "t7"]
    _served_from_before(world, monkeypatch, {account_id: old})
    assert _codes(exited(sync())) == {pair_cli.LEFT_OUT}
    assert world.held(rekordbox) == ["6", "2", "3", "4", "7"]


# ── what the record says the last write left ────────────────────────────────

NOW = datetime(2026, 1, 2, tzinfo=UTC)


def _left(monkeypatch, *, synced: str, write=None, kept_off=()):
    monkeypatch.setattr(unavailable, "now", lambda: NOW)
    held = pairs.Pair(
        "pl-1", "10", "One", "", synced=synced, account=("a", "b", "c"), kept_off=kept_off
    )
    reader = SimpleNamespace(stopped_write=lambda account_id, held: write)
    return pair_held.left_by(reader, SimpleNamespace(account_id="pl-1"), held)


def _ago(hours: float) -> datetime:
    return NOW - timedelta(hours=hours)


def test_a_sync_whose_moment_does_not_read_is_taken_as_lately(monkeypatch):
    assert _left(monkeypatch, synced="not a moment") is not None
    assert _left(monkeypatch, synced=_ago(7).isoformat()) is None


@pytest.mark.parametrize(
    ("began", "moving", "doubted"), [(1, None, True), (9, 1, True), (9, 8, False)]
)
def test_a_stopped_write_is_as_old_as_its_last_move_not_the_sync_before_it(
    monkeypatch, began, moving, doubted
):
    write = SimpleNamespace(
        at=_ago(began), moving_at=None if moving is None else _ago(moving),
        start=("a", "c", "d"), target=("d", "a", "c"), pending=False,
    )
    left = _left(monkeypatch, synced=_ago(48).isoformat(), write=write)
    assert (left is not None) is doubted
    if left is not None:
        assert left.doubt(["a", "c", "d"]) is None and left.doubt(["d", "a", "c"]) is None
        assert left.doubt(["a", "b", "c"]) == 1
        assert left.doubt(["d", "c", "a"]) == 0
        assert left.doubt(["x", "c", "y"]) == 2 and left.doubt(["x", "c", "d"]) == 0


def test_a_listing_is_doubted_from_where_it_first_differs(monkeypatch):
    left = _left(monkeypatch, synced=_ago(1).isoformat(), kept_off=("c",))
    assert left.doubt(["a", "b"]) is None, "a track kept off is on the record, never listed"
    assert left.doubt(["a", "b", "a"]) is None, "a track listed twice is recorded once"
    assert left.doubt(["a", "d"]) == 1
    assert left.doubt(["a", "b", "d"]) == 2 and left.doubt(["a"]) == 1


@pytest.mark.parametrize("wrote", [True, False, None], ids=["this-run", "the-sync-before", "left-pending"])
@pytest.mark.parametrize(("hours", "doubted"), [(1, True), (7, False)])
def test_the_check_doubts_by_the_latest_write_and_leaves_unread_tracks_out(
    monkeypatch, wrote, hours, doubted
):
    monkeypatch.setattr(unavailable, "now", lambda: NOW)
    one = SimpleNamespace(
        target=SimpleNamespace(new=False), account_now=("a", "b"), account_adds=("d",),
        account_removes=(), unread=(SimpleNamespace(remote_id="u"),), finishing_order=False,
        taken_off_there=(), unread_move=None,
    )
    when = _ago(hours).isoformat()
    marks = {"account": when} if wrote else {}
    steps = SimpleNamespace(has=lambda step: step in marks, get=marks.get)
    monkeypatch.setattr(pair_check, "STEP_ACCOUNT", "account")
    held = SimpleNamespace(
        synced=when if wrote is False else _ago(48).isoformat(), left_at=when if wrote is None else ""
    )
    doubt = pair_check._as_planned(one, steps, held)
    assert (doubt is not None) is doubted
    if doubt is not None:
        assert doubt(["a", "u", "b"]) is None
        assert doubt(["a", "b", "d"]) == (None if wrote else 2)
        assert doubt(["a", "c"]) is not None


# ── R-2964: an old list whose first track alone was swapped ──────────────────


def _opening_swapped(world, *tracks: str):
    """A pair whose opening track was swapped for track 4 in rekordbox, synced: its ids and the old list."""
    first, *rest = tracks or ("1", "2", "3")
    rekordbox, account_id = _pair(world, "Opener", first, *rest)
    old = list(world.account.playlists[account_id])
    world.rekordbox_remove(rekordbox, first)
    world.rekordbox_add(rekordbox, "4")
    _reordered(world, rekordbox, "4", *rest)
    exited(sync())
    assert world.account.playlists[account_id] == ["t4", *(f"t{one}" for one in rest)]
    return rekordbox, account_id, old


@pytest.mark.parametrize("tracks", [("1", "2", "3"), ("1",)], ids=["three", "one"])
def test_the_old_list_with_only_its_first_track_swapped_plans_nothing_and_names_the_retry(
    world, cfg, monkeypatch, tracks
):
    rekordbox, account_id, old = _opening_swapped(world, *tracks)
    left, now = world.held(rekordbox), list(world.account.playlists[account_id])
    held = pairs.PairStore(cfg).get(account_id)
    before = {account_id: old}
    asked = _served_from_before(world, monkeypatch, before)
    envelope = exited(sync())
    said = _said(envelope, pair_cli.LEFT_OUT)
    assert "either an old read or a change made on the account since" in said
    assert f"crate sync pair {account_id} tries it again" in said
    assert _codes(envelope) == {pair_cli.LEFT_OUT} and envelope["data"]["items"] == []
    assert asked == [(100, 0), (None, 0), (100, 1)]
    assert world.held(rekordbox) == left and world.account.playlists[account_id] == now
    assert pairs.PairStore(cfg).get(account_id) == held, "something was recorded"
    before.clear()
    again = exited(sync())
    assert pair_cli.LEFT_OUT not in _codes(again) and again["outcome"] == "no_op"
    assert world.held(rekordbox) == left and world.account.playlists[account_id] == now


def test_a_named_pair_with_only_its_first_track_swapped_refuses_and_says_when_a_change_syncs(
    world, monkeypatch
):
    _rekordbox, account_id, old = _opening_swapped(world)
    _served_from_before(world, monkeypatch, {account_id: old})
    cause = exited(sync([*VERB, account_id]), ExitCode.UPSTREAM_UNAVAILABLE)["cause"]
    assert cause["reason"] == "sync-pair-account-lagging"
    assert cause["detail"] == {"account_id": account_id, "problem": "opening-track-unsure"}
    (step,) = cause["remediation"]["steps"]
    assert f"run crate sync pair {account_id}" in step and "six hours" in step


def test_a_first_track_swapped_by_hand_waits_and_syncs_once_the_six_hours_are_over(
    world, monkeypatch
):
    rekordbox, account_id = _pair(world, "Opener", "1", "2", "3")
    world.account.playlists[account_id] = ["t5", "t2", "t3"]
    asked = _served_from_before(world, monkeypatch, {account_id: ["t5", "t2", "t3"]})
    _hours_on(monkeypatch, 5.9)
    assert _codes(exited(sync())) == {pair_cli.LEFT_OUT}
    assert world.held(rekordbox) == ["1", "2", "3"]
    _hours_on(monkeypatch, 6.1)
    asked.clear()
    gate = drive(VERB)
    assert asked == [(100, 0), (None, 0)], "a pair not synced lately was asked about again"
    exited(gate, ExitCode.DECISION_REQUIRED)
    exited(sync())
    assert world.held(rekordbox) == ["5", "2", "3"]
    assert world.account.playlists[account_id] == ["t5", "t2", "t3"]


@pytest.mark.parametrize(
    "now",
    [
        ["t1", "t5", "t3"], ["t1", "t2", "t5"], ["t5", "t1", "t2", "t3"], ["t5", "t6", "t3"],
        ["t2", "t3"], ["t5", "t2", "t1", "t3"], ["t5", "t2", "t3", "t1"],
    ],
    ids=[
        "second", "last", "new-at-the-front", "first-two", "first-taken-off",
        "first-moved-down", "first-moved-to-the-end",
    ],
)
def test_any_other_change_by_hand_still_syncs(world, monkeypatch, now):
    rekordbox, account_id = _pair(world, "Opener", "1", "2", "3")
    world.account.playlists[account_id] = list(now)
    envelope = exited(sync())
    assert pair_cli.LEFT_OUT not in _codes(envelope)
    assert world.held(rekordbox) == [one[1:] for one in now]
    assert world.account.playlists[account_id] == now


def test_a_first_track_swapped_beside_a_withheld_one_is_held_too(world, monkeypatch):
    """Short of its count, so nothing doubts its length, and still the old first track."""
    rekordbox, account_id, old = _opening_swapped(world)
    _served_from_before(world, monkeypatch, {account_id: old})
    monkeypatch.setattr(LivePlaylist, "num_tracks", property(lambda self: 4))
    envelope = exited(sync())
    assert "either an old read" in _said(envelope, pair_cli.LEFT_OUT)
    assert world.held(rekordbox) == ["4", "2", "3"]


def test_the_old_first_track_met_at_the_check_writes_nothing_and_a_new_run_waits_for_it(
    world, monkeypatch
):
    rekordbox, account_id, old = _opening_swapped(world)
    world.rekordbox_add(rekordbox, "6")
    before: dict[str, list[str]] = {}
    _served_from_before(world, monkeypatch, before)
    real = pair_cli.check

    def check(*args, **kwargs):
        before[account_id] = old
        return real(*args, **kwargs)

    monkeypatch.setattr(pair_cli, "check", check)
    cause = failed(sync())["cause"]
    assert cause["reason"] == "decision-stale" and cause["detail"]["let_go"] == [account_id]
    (moved,) = cause["detail"]["moved"]
    assert moved["why"].endswith(pair_check.OPENING_UNSURE)
    assert cause["remediation"]["steps"] == [pair_check.AGAIN]
    monkeypatch.setattr(pair_cli, "check", real)
    assert _codes(exited(sync())) == {pair_cli.LEFT_OUT}
    assert world.account.playlists[account_id] == ["t4", "t2", "t3"]
    before.clear()
    exited(sync())
    assert world.account.playlists[account_id] == ["t4", "t2", "t3", "t6"]
    assert world.held(rekordbox) == ["4", "2", "3", "6"]


def test_the_check_says_an_old_read_may_be_one_only_where_the_first_track_alone_differs(
    world, monkeypatch
):
    rekordbox, account_id, _old = _opening_swapped(world)
    world.rekordbox_add(rekordbox, "6")
    real = pair_cli.check

    def check(*args, **kwargs):
        world.account.playlists[account_id] = ["t4", "t5", "t3"]
        return real(*args, **kwargs)

    monkeypatch.setattr(pair_cli, "check", check)
    (moved,) = failed(sync())["cause"]["detail"]["moved"]
    assert pair_check.OPENING_UNSURE not in moved["why"]


def test_a_kept_read_with_only_its_first_track_swapped_is_read_again(cfg, monkeypatch):
    """Held after the write, by a build that planned from it."""
    monkeypatch.setattr(unavailable, "now", lambda: NOW)
    order = ["z", "b", "c"]
    kept = {
        "reader": pair_held.PAIR_READER, "order": order,
        "tracks": {one: {"ref": one} for one in order}, "dates": {},
        pair_held.READ_AT: _ago(1).isoformat(),
    }
    reads = pair_held.PairReads(cfg)
    monkeypatch.setattr(reads.store, "held", lambda *_args: kept)
    mark = SimpleNamespace(tracks=3, settled=lambda now: True)
    monkeypatch.setattr(pair_held.removed_kept, "mark_of", lambda shown: mark)
    assert reads.take("pl-1", None, left=pair_held.Left(_ago(2), ("a", "b", "c"))) is None
    assert reads.take("pl-1", None, left=pair_held.Left(_ago(2), ("z", "y", "c"))) is not None


def test_a_first_track_alone_is_told_from_every_other_difference(monkeypatch):
    left = _left(monkeypatch, synced=_ago(1).isoformat())
    assert left.opening_alone(["z", "b", "c"])
    assert left.opening_alone(["b", "b", "c"]), "the old first track is listed further on too"
    others = (
        ["a", "b", "c"], ["z", "a", "b", "c"], ["z", "b", "c", "a"], ["z", "c", "b"], ["z", "b"],
        ["b", "c"], [],
    )
    for other in others:
        assert not left.opening_alone(other), other


def test_a_first_track_alone_after_a_stopped_order_is_judged_by_what_its_moves_leave(monkeypatch):
    write = SimpleNamespace(
        at=_ago(1), moving_at=_ago(1), start=("b", "c", "d"), target=("d", "b", "c"), pending=False
    )
    left = _left(monkeypatch, synced=_ago(48).isoformat(), write=write)
    assert left.opening_alone(["a", "b", "c"]), "the moved track is the one missing"
    assert left.opening_alone(["a", "c", "d"]), "no move landed"
    assert not left.opening_alone(["a", "b", "d"]), "no order its moves leave"
    assert not left.opening_alone(["d", "b", "c"])
