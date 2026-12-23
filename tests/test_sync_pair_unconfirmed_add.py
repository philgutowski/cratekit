"""R-2941: a pair whose add was answered in part and read back stale is pending, never synced without it. D1 applies."""

from __future__ import annotations

import pytest

from cratekit.modules.outbound import account as account_module
from cratekit.modules.outbound import pairs
from cratekit.sync import pair_cli, pair_merge, pair_model, pair_write
from cratekit.write import playlist_pair
from tests import outbound_fakes
from tests._sync_builders import exited, failed
from tests.test_outbound_unconfirmed_adds import ADAPTED, Answering, AnsweringClient
from tests.test_rebuild import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_rebuild import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_rebuild import cfg as cfg  # noqa: PLC0414
from tests.test_rebuild import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_rebuild import library as library  # noqa: PLC0414
from tests.test_sync_pair_discover import LivePlaylist, sync
from tests.test_sync_pair_discover import db as db  # noqa: PLC0414
from tests.test_sync_pair_discover import world as world  # noqa: PLC0414
from tests.test_sync_pair_order import _reordered
from tests.test_sync_pair_stale_count import WRITES, Real, _Asked, _Recorded, tidal_account


class Adapted(Real):
    def __getattr__(self, name: str):
        return getattr(self._adapter if name in (*WRITES, *ADAPTED) else self._fake, name)


class Sitting:
    """One synced pair of two tracks, a third since put on its rekordbox side."""

    def __init__(self, world, monkeypatch) -> None:
        gig = world.folder("GIG READY")
        self.world, self.monkeypatch = world, monkeypatch
        self.rekordbox = world.playlist("Opener", "1", "2", under=gig)
        exited(sync())
        self.account_id = world.titled("GIG READY Opener")
        self.provider = provider = Answering()
        # ONE LIST, so the catalogue the check reads and the adapter agree.
        provider.members = world.account.playlists[self.account_id]
        monkeypatch.setattr(LivePlaylist, "num_tracks", property(lambda one: provider.declared))
        monkeypatch.setattr(pair_write, "SETTLE_SECONDS", 0.0)
        adapter = tidal_account.TidalAccount(
            AnsweringClient(provider), sleep=lambda seconds: None, cfg=world.cfg
        )
        monkeypatch.setattr(
            account_module, "resolve", outbound_fakes.account_factory(Adapted(world.account, adapter))
        )

    def add(self, *rows: str) -> None:
        self.world.rekordbox_add(self.rekordbox, *rows)

    def right(self) -> None:
        """The provider has caught up."""
        self.provider.stale = False

    def pair(self) -> pairs.Pair:
        return pairs.PairStore(self.world.cfg).get(self.account_id)

    def base(self) -> tuple[str, ...]:
        return self.pair().account


@pytest.fixture
def sitting(world, monkeypatch) -> Sitting:
    return Sitting(world, monkeypatch)


def _said(done: dict) -> list[str]:
    return [one["message"] for one in done["warnings"] if one["code"] == pair_model.UNCONFIRMED]


def test_an_empty_answer_and_a_stale_read_back_leave_the_pair_pending(sitting):
    sitting.provider.unsaid = {"t3"}
    sitting.add("3")
    before = sitting.base()
    done = exited(sync())
    assert sitting.provider.members == ["t1", "t2", "t3"]
    assert done["outcome"] == "ok", "an add was sent, so this is no run that wrote nothing"
    assert done["data"]["totals"]["pending"] == [sitting.account_id]
    assert any("0 pair(s) synced" in one["message"] and "1 pending" in one["message"] for one in done["warnings"])
    assert sitting.base() == before == ("t1", "t2"), "a snapshot was recorded without the track"
    assert sitting.pair().links["t3"] == "3", "the row it added is no longer known as its track"
    (said,) = _said(done)
    assert "GIG READY Opener" in said and "crate sync pair" in said
    # The next sync, read right, finds it there, sends nothing and records it.
    sitting.right()
    exited(sync())
    assert sitting.base() == ("t1", "t2", "t3")
    assert sitting.world.held(sitting.rekordbox) == ["1", "2", "3"]


def test_a_part_answer_and_a_stale_read_back_count_what_landed_and_leave_the_pair_pending(sitting):
    sitting.provider.wont = {"t4"}
    sitting.add("3", "4")
    done = exited(sync())
    totals = done["data"]["totals"]
    assert (totals["account_added"], totals["pending"]) == (1, [sitting.account_id])
    assert sitting.base() == ("t1", "t2")


def test_a_pair_left_pending_keeps_what_is_taken_off_on_the_account_since(sitting):
    """The wrong the stale snapshot did: that track off on the account was put back by the next sync."""
    sitting.provider.unsaid = {"t3"}
    sitting.add("3")
    exited(sync())
    sitting.right()
    exited(sync())
    sitting.provider.members.remove("t3")
    exited(sync())
    assert sitting.provider.members == ["t1", "t2"]
    assert sitting.world.held(sitting.rekordbox) == ["1", "2"]


def test_a_right_read_back_records_the_pair_as_before(sitting):
    sitting.right()
    sitting.provider.wont = {"t4"}
    sitting.add("3", "4")
    done = exited(sync())
    totals = done["data"]["totals"]
    assert (totals["account_added"], totals["pending"], _said(done)) == (1, [], [])
    assert sitting.base() == ("t1", "t2", "t3")


def test_an_order_owed_beside_an_unconfirmed_add_moves_nothing_and_records_nothing(sitting):
    sitting.provider.unsaid = {"t3"}
    sitting.add("3")
    _reordered(sitting.world, sitting.rekordbox, "3", "2", "1")
    stopped = failed(sync())
    assert stopped["cause"]["detail"]["problem"] == "read-stale"
    assert "whether 1 of them were added on the account is not known" in stopped["cause"]["message"]
    assert sitting.provider.moves == [] and sitting.base() == ("t1", "t2")


def test_an_order_once_the_provider_catches_up_records_only_what_a_whole_reading_held(sitting):
    """The track truly refused: the order's own reading says so, and the pair is synced without it."""
    provider, real = sitting.provider, AnsweringClient.playlist
    provider.wont = {"t3"}
    sitting.add("3")
    _reordered(sitting.world, sitting.rekordbox, "3", "2", "1")
    opens: list[int] = []

    def caught_up(client, playlist_id):
        opens.append(1)
        if provider.before is not None and len(opens) > 4:
            provider.stale = False
        return real(client, playlist_id)

    sitting.monkeypatch.setattr(AnsweringClient, "playlist", caught_up)
    exited(sync())
    assert provider.members == ["t2", "t1"] and sitting.base() == ("t2", "t1")


def test_a_playlist_just_made_and_not_known_whole_is_finished_by_the_next_sync(world):
    """The pair is kept with no snapshot, and the next sync makes no second playlist."""
    world.account.unsaid = {"t5"}
    rekordbox = world.in_gig_ready("Closer", "4", "5")
    done = exited(sync())
    account_id = world.titled("GIG READY Closer")
    assert done["data"]["totals"]["pending"] == [account_id]
    held = pairs.PairStore(world.cfg).get(account_id)
    assert (held.rekordbox_id, held.account, held.rekordbox) == (rekordbox, None, None)
    world.account.unsaid = set()
    exited(sync())
    assert world.titled("GIG READY Closer") == account_id
    assert world.account.playlists[account_id] == ["t4", "t5"] and world.held(rekordbox) == ["4", "5"]
    assert pairs.PairStore(world.cfg).get(account_id).account == ("t4", "t5")


class _Unsure(_Asked):
    """An account whose add is not known whole, and which may know another run's writes."""

    def add_tracks(self, playlist_id, remote_ids):
        return ()

    def unconfirmed(self, playlist_id):
        return ("t3",)


def test_what_an_earlier_command_left_proves_no_order_beside_an_unconfirmed_add():
    one = pair_cli.PairPlan(
        target=pair_cli.Target(account_id="acct", rekordbox_id="7", marked=True),
        name="Opener", rekordbox_name="Opener", first=False,
        merged=pair_merge.Merged(order=(), leader="rekordbox", first=False),
        account_now=("t1", "t2"), rekordbox_before=(),
        change=playlist_pair.Change(playlist_id="7", before=()),
        account_adds=("t3",), account_order=("t3", "t2", "t1"),
    )
    account = _Unsure()
    pair_write._write_account(
        one, account, "acct", pair_cli.Done(account_id="acct"), _Recorded(["t1", "t2"]),
        account_listed=("t1", "t2"),
    )
    assert account.proof is None
