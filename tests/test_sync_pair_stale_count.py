"""U1201: a pair whose account count goes stale mid write is finished, over the real adapter. D1 applies."""

from __future__ import annotations

import pytest

from cratekit.core.exit_codes import ExitCode
from cratekit.modules.outbound import account as account_module
from cratekit.modules.outbound import pairs, tidal_account
from cratekit.sync import pair_stopped, pair_write
from tests import outbound_fakes
from tests._sync_builders import exited, failed
from tests.cli_drive import drive
from tests.test_outbound_stale_count import READINGS, Behind, BehindClient
from tests.test_rebuild import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_rebuild import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_rebuild import cfg as cfg  # noqa: PLC0414
from tests.test_rebuild import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_rebuild import library as library  # noqa: PLC0414
from tests.test_sync_pair_discover import VERB, LivePlaylist, sync
from tests.test_sync_pair_discover import db as db  # noqa: PLC0414
from tests.test_sync_pair_discover import world as world  # noqa: PLC0414
from tests.test_sync_pair_order import _reordered

#: What the real adapter answers here; the fake account answers the rest.
WRITES = ("remove_tracks", "add_tracks", "order_tracks", "settled_order", "read_backs",
          "writes_left", "playlist_tracks")


class Real:
    """The fake account with the shipped adapter behind its playlist writes."""

    def __init__(self, fake, adapter) -> None:
        self._fake, self._adapter = fake, adapter

    def __getattr__(self, name: str):
        return getattr(self._adapter if name in WRITES else self._fake, name)


class OddOpensPastTheCount:
    """Every other open serves another order, once the count is stale, so no order is proven."""

    def __init__(self, provider: Behind) -> None:
        self.provider = provider

    def __contains__(self, opened: int) -> bool:
        return self.provider.count < len(self.provider.members) and opened % 2 == 1


class Sitting:
    """One pair of five tracks owing three removals, three additions and an order."""

    def __init__(self, world, monkeypatch) -> None:
        gig = world.folder("GIG READY")
        self.world, self.monkeypatch = world, monkeypatch
        self.rekordbox = world.playlist("Opener", "1", "2", "3", "4", "5", under=gig)
        exited(sync())
        self.account_id = world.titled("GIG READY Opener")
        for one in ("1", "2", "3"):
            world.rekordbox_remove(self.rekordbox, one)
        for one in ("6", "7"):
            world.rekordbox_add(self.rekordbox, one)
        _reordered(world, self.rekordbox, "7", "5", "6", "4")
        self.provider = Behind([])
        # ONE LIST, so the catalogue the check reads and the adapter agree.
        self.provider.members = world.account.playlists[self.account_id]
        self.provider.count = len(self.provider.members)
        provider = self.provider
        monkeypatch.setattr(LivePlaylist, "num_tracks", property(lambda self: provider.count))
        monkeypatch.setattr(pair_write, "SETTLE_SECONDS", 0.0)
        self.fresh()

    def fresh(self) -> None:
        """The adapter of a new process, which remembers nothing of the last one."""
        adapter = tidal_account.TidalAccount(
            BehindClient(self.provider), sleep=lambda seconds: None, cfg=self.world.cfg
        )
        self.monkeypatch.setattr(
            account_module, "resolve", outbound_fakes.account_factory(Real(self.world.account, adapter))
        )

    def continued(self, run_id: str, code: ExitCode | None = None):
        self.fresh()
        answer = drive(["--run", run_id, *VERB])
        return exited(answer) if code is None else exited(answer, code)


@pytest.fixture
def sitting(world, monkeypatch) -> Sitting:
    return Sitting(world, monkeypatch)


def _unproven(monkeypatch) -> None:
    """The stop as it was before U1201: a stale count proves nothing to the order."""
    monkeypatch.setattr(tidal_account.TidalAccount, "writes_left", lambda self, playlist_id: None)


ORDERED = ["t7", "t5", "t6", "t4"]


def test_a_pair_whose_count_stays_low_after_its_own_writes_is_finished_in_one_run(sitting, cfg):
    exited(sync())
    assert sitting.provider.count == 2, "the count followed the additions"
    assert sitting.provider.members == ORDERED
    held = pairs.PairStore(cfg).get(sitting.account_id)
    assert held is not None and held.account == tuple(ORDERED)


def _stopped(sitting, monkeypatch) -> tuple[str, dict]:
    """The run stopped at its order on readings that disagreed, its writes recorded."""
    sitting.provider.shuffled = OddOpensPastTheCount(sitting.provider)
    stopped = failed(sync())
    sitting.provider.shuffled = set()
    return stopped["run_id"], stopped["cause"]


def test_the_stop_names_the_stale_count_and_the_command_that_retries_it(sitting, monkeypatch):
    run_id, cause = _stopped(sitting, monkeypatch)
    assert cause["reason"] == "outbound-remove-refused"
    assert cause["detail"]["problem"] == "count-stale"
    assert "track count is stale" in cause["message"]
    steps = cause["remediation"]["steps"]
    assert steps[-1] == f"continue the run: crate --run {run_id} sync pair"
    assert "cannot play" not in " ".join((cause["message"], *steps))


def test_a_continue_over_the_count_still_low_orders_it_and_sends_no_removal_or_addition(
    sitting, cfg, monkeypatch
):
    run_id, _cause = _stopped(sitting, monkeypatch)
    removals, opened = list(sitting.provider.removals), sitting.provider.opened
    assert sitting.provider.moves == [] and sorted(sitting.provider.members) == sorted(ORDERED)
    sitting.continued(run_id)
    assert sitting.provider.members == ORDERED
    assert sitting.provider.removals == removals
    # The order's readings and its one settle reading, and nothing for what landed before.
    assert sitting.provider.opened - opened == READINGS + 1
    held = pairs.PairStore(cfg).get(sitting.account_id)
    assert held is not None and held.account == tuple(ORDERED)


def test_a_continue_over_a_right_count_reads_once_and_orders_it(sitting, monkeypatch):
    run_id, _cause = _stopped(sitting, monkeypatch)
    opened = sitting.provider.opened
    sitting.provider.count = len(sitting.provider.members)
    sitting.continued(run_id)
    assert sitting.provider.members == ORDERED
    assert sitting.provider.opened - opened == 2


def test_a_continue_after_a_track_changed_by_hand_sends_nothing(sitting, monkeypatch):
    run_id, _cause = _stopped(sitting, monkeypatch)
    removals = list(sitting.provider.removals)
    sitting.provider.members.append("t8")
    refused = sitting.continued(run_id, ExitCode.DECISION_STALE)
    assert "neither read nor added" in refused["cause"]["message"]
    assert sitting.provider.removals == removals and sitting.provider.moves == []


def test_a_continue_of_a_run_that_recorded_no_proof_still_refuses_with_nothing_sent(
    sitting, monkeypatch
):
    """A run stopped by a build before U1201 recorded nothing its writes left."""
    with monkeypatch.context() as before:
        _unproven(before)
        run_id = failed(sync())["run_id"]
    removals = list(sitting.provider.removals)
    sitting.fresh()
    refused = failed(drive(["--run", run_id, *VERB]))
    assert refused["cause"]["detail"]["problem"] == "count-stale"
    assert sitting.provider.removals == removals and sitting.provider.moves == []


@pytest.mark.parametrize("step", [None, {}, {"left": "t1"}, {"left": ["t1", 2]}, {"left": [""]}, "x"])
def test_a_step_with_no_readable_record_of_what_was_left_says_nothing(step):
    assert pair_stopped.left_by(step) is None


def test_a_step_reads_back_what_was_left():
    assert pair_stopped.left_by({"left": ["t1", "t2"]}) == ("t1", "t2")
