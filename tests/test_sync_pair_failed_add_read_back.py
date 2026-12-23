"""R-2982: a pair whose add's read back fails stops, unsynced, keeping what its write left. D1 applies."""

from __future__ import annotations

import pytest

from cratekit.core import provider_gate
from cratekit.core.exit_codes import ExitCode
from cratekit.modules.outbound import account as account_module
from cratekit.modules.outbound import pairs, tidal_account
from tests import outbound_fakes
from tests._sync_builders import exited, failed
from tests.cli_drive import drive
from tests.test_outbound_failed_add_read_back import (
    LOST,
    Failing,
    FailingClient,
    FailingPlaylist,
    ceiling,
    lost,
)
from tests.test_rebuild import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_rebuild import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_rebuild import cfg as cfg  # noqa: PLC0414
from tests.test_rebuild import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_rebuild import library as library  # noqa: PLC0414
from tests.test_sync_pair_discover import VERB, sync
from tests.test_sync_pair_discover import db as db  # noqa: PLC0414
from tests.test_sync_pair_discover import world as world  # noqa: PLC0414
from tests.test_sync_pair_order import _reordered
from tests.test_sync_pair_unconfirmed_add import Adapted, Sitting

FAULTS = pytest.mark.parametrize("fault", (lost, ceiling), ids=("connection", "ceiling"))


class Stopping(Sitting):
    """The synced pair of two tracks, over a provider whose read back after an add fails."""

    make = Failing

    def another_process(self) -> None:
        adapter = tidal_account.TidalAccount(
            FailingClient(self.provider), sleep=lambda seconds: None, cfg=self.world.cfg
        )
        self.monkeypatch.setattr(
            account_module,
            "resolve",
            outbound_fakes.account_factory(Adapted(self.world.account, adapter)),
        )

    def right(self) -> None:
        self.provider.fault = None
        super().right()

    def continued(self, run_id: str) -> dict:
        return exited(drive(["--run", run_id, *VERB]))


@pytest.fixture
def stopping(world, monkeypatch) -> Stopping:
    return Stopping(world, monkeypatch)


def _stopped(stopping, fault) -> dict:
    """The sync that stops, its cause named for what failed and nothing recorded as synced."""
    stopping.provider.fault = fault
    before = stopping.base()
    envelope = failed(sync())
    cause = envelope["cause"]
    if fault is ceiling:
        assert cause["reason"] == provider_gate.CEILING and "continue it with --calls" in cause["message"]
        assert cause["code"] == int(ExitCode.REFUSED_BY_POLICY)
    else:
        assert cause["reason"] == "unavailable-transient" and LOST in cause["message"]
    assert "whether 1 more track(s) were added is not known" in cause["message"]
    assert stopping.base() == before, "a snapshot was recorded over an add not known whole"
    return envelope


@FAULTS
def test_a_pair_stopped_there_keeps_what_its_write_left_and_the_next_sync_finishes_it(stopping, fault):
    stopping.provider.wont = {"t4"}
    stopping.add("3", "4")
    _stopped(stopping, fault)
    assert stopping.provider.members == ["t1", "t2", "t3"]
    assert stopping.pair().left == ("t1", "t2", "t3") and stopping.pair().left_at
    assert stopping.pair().links["t3"] == "3", "the row it added is no longer known as its track"
    stopping.right()
    exited(sync())
    assert stopping.provider.members == ["t1", "t2", "t3"] == list(stopping.base())
    assert stopping.pair().left is None


@FAULTS
@pytest.mark.parametrize("unknown", ({"wont": {"t4"}}, {"unsaid": {"t4"}}), ids=("refused", "landed"))
def test_a_list_from_before_the_stopped_write_is_not_planned_from(stopping, fault, unknown):
    """As long as its count, so only what the write left tells it from the playlist."""
    vars(stopping.provider).update(unknown)
    stopping.world.rekordbox_remove(stopping.rekordbox, "1")
    stopping.add("3", "4")
    _stopped(stopping, fault)
    there = ["t2", "t3", *(["t4"] if "unsaid" in unknown else [])]
    assert stopping.provider.members == there and stopping.pair().left == ("t2", "t3")
    stopping.right()
    stopping.provider.old = ["t1", "t2"]
    assert "sync-pair-left-out" in str(sync())
    assert stopping.provider.members == there
    stopping.right()
    exited(sync())
    exited(sync())
    assert stopping.provider.members == there == list(stopping.base())
    assert stopping.world.held(stopping.rekordbox) == ["2", "3", "4"]


@FAULTS
@pytest.mark.parametrize("unknown", ("refused", "late", "landed", "all"))
@pytest.mark.parametrize("order", ((), ("4", "3", "2", "1"), ("1", "3", "2", "4")), ids=("no-order", "reversed", "one-up"))
@pytest.mark.parametrize("way", ("continued", "afresh"))
def test_the_rest_of_the_write_is_finished_once_and_adds_nothing_twice(stopping, fault, unknown, order, way):
    provider = stopping.provider
    provider.wont = {"t4"} if unknown in ("refused", "late") else set()
    provider.unsaid = {"landed": {"t4"}, "all": {"t3", "t4"}}.get(unknown, set())
    stopping.add("3", "4")
    if order:
        _reordered(stopping.world, stopping.rekordbox, *order)
    stopping.provider.fault = fault
    run_id = failed(sync())["run_id"]
    stopping.right()
    if unknown == "late":
        provider.wont = set()
    if way == "continued":
        if unknown == "late" and order:
            # U220. The check listed the playlist before this command's add was on it.
            again = failed(drive(["--run", run_id, *VERB]))
            assert again["cause"]["detail"]["problem"] == "read-differs" and not provider.moves
        stopping.continued(run_id)
    else:
        exited(sync())
    wanted = [f"t{one}" for one in (order or ("1", "2", "3", "4")) if f"t{one}" not in provider.wont]
    assert provider.members == wanted == list(stopping.base())
    assert stopping.world.held(stopping.rekordbox) == list(order or ("1", "2", "3", "4"))
    assert stopping.pair().left is None


@FAULTS
def test_a_playlist_just_made_is_kept_as_the_pairs_and_no_second_is_made(world, fault):
    world.account.unsaid = {"t5"}
    world.account.read_back_fails = account_module.provider_failure(fault(), "open the playlist")
    rekordbox = world.in_gig_ready("Closer", "4", "5")
    failed(sync())
    account_id = world.titled("GIG READY Closer")
    kept = pairs.PairStore(world.cfg).get(account_id)
    assert (kept.rekordbox_id, kept.account, kept.left) == (rekordbox, None, ("t4",))
    world.account.read_back_fails, world.account.unsaid = None, set()
    exited(sync())
    assert world.titled("GIG READY Closer") == account_id
    assert world.account.playlists[account_id] == ["t4", "t5"]
    assert pairs.PairStore(world.cfg).get(account_id).account == ("t4", "t5")


@FAULTS
def test_moves_an_earlier_command_began_still_say_what_the_playlist_holds(stopping, monkeypatch, fault):
    """The continue asks again for the refused track, and leaves no list in the order before the moves."""
    provider = stopping.provider
    provider.fault, provider.wont = None, {"t4"}
    stopping.add("3", "4")
    _reordered(stopping.world, stopping.rekordbox, "4", "3", "2", "1")
    real = FailingPlaylist.move_by_indices

    def parked(self, indices, position):
        if provider.moves:
            raise ceiling()
        return real(self, indices, position)

    monkeypatch.setattr(FailingPlaylist, "move_by_indices", parked)
    run_id = failed(sync())["run_id"]
    monkeypatch.setattr(FailingPlaylist, "move_by_indices", real)
    there, sent = list(provider.members), len(provider.moves)
    provider.fault, provider.sent = fault, False
    stopping.another_process()
    stopped = failed(drive(["--run", run_id, *VERB]))
    assert "whether 1 more track(s) were added is not known" in stopped["cause"]["message"]
    assert (provider.members, len(provider.moves)) == (there, sent)
    assert stopping.base() == ("t1", "t2") and stopping.pair().left is None
