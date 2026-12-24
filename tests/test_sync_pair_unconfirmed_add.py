"""R-2941: a pair whose add was answered in part and read back stale is pending, never synced without it. D1 applies."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest

from cratekit.core.cause import CratekitError
from cratekit.modules.outbound import account as account_module
from cratekit.modules.outbound import pairs
from cratekit.sync import pair_held, pair_model, pair_write, unavailable
from tests import outbound_fakes
from tests._sync_builders import exited, failed
from tests.test_outbound_unconfirmed_adds import ADAPTED, Answering, AnsweringClient
from tests.test_rebuild import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_rebuild import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_rebuild import cfg as cfg  # noqa: PLC0414
from tests.test_rebuild import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_rebuild import library as library  # noqa: PLC0414
from tests.test_sync_pair import sync as gated
from tests.test_sync_pair_discover import VERB, LivePlaylist, sync
from tests.test_sync_pair_discover import db as db  # noqa: PLC0414
from tests.test_sync_pair_discover import world as world  # noqa: PLC0414
from tests.test_sync_pair_order import _refusing, _reordered
from tests.test_sync_pair_stale_count import WRITES, Real, tidal_account


class Adapted(Real):
    def __getattr__(self, name: str):
        return getattr(self._adapter if name in (*WRITES, *ADAPTED) else self._fake, name)


class Sitting:
    """One synced pair of two tracks, a third since put on its rekordbox side."""

    #: The provider its account side is, for another fault's module to replace.
    make = Answering

    def __init__(self, world, monkeypatch) -> None:
        gig = world.folder("GIG READY")
        self.world, self.monkeypatch = world, monkeypatch
        self.rekordbox = world.playlist("Opener", "1", "2", under=gig)
        exited(sync())
        self.account_id = world.titled("GIG READY Opener")
        self.provider = provider = self.make()
        # ONE LIST, so the catalogue the check reads and the adapter agree.
        provider.members = world.account.playlists[self.account_id]
        monkeypatch.setattr(LivePlaylist, "num_tracks", property(lambda one: provider.declared))
        monkeypatch.setattr(pair_write, "SETTLE_SECONDS", 0.0)
        whole = LivePlaylist.tracks

        def tracks(one, limit=None, offset=0):
            if provider.old is None or offset or one.playlist_id != self.account_id:
                return whole(one, limit, offset)
            with monkeypatch.context() as served:
                served.setitem(world.account.playlists, self.account_id, provider.old)
                return whole(one, limit, offset)

        monkeypatch.setattr(LivePlaylist, "tracks", tracks)
        self.another_process()

    def another_process(self) -> None:
        """An adapter that remembers nothing, as a later command's is."""
        adapter = tidal_account.TidalAccount(
            AnsweringClient(self.provider), sleep=lambda seconds: None, cfg=self.world.cfg
        )
        self.monkeypatch.setattr(
            account_module,
            "resolve",
            outbound_fakes.account_factory(Adapted(self.world.account, adapter)),
        )

    def add(self, *rows: str) -> None:
        self.world.rekordbox_add(self.rekordbox, *rows)

    def right(self) -> None:
        """The provider has caught up."""
        self.provider.stale, self.provider.old = False, None
        self.provider.old_once_added = None
        self.another_process()

    def pair(self, account_id: str = "") -> pairs.Pair:
        return pairs.PairStore(self.world.cfg).get(account_id or self.account_id)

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
    assert pair_model.PENDING not in {one["code"] for one in done["warnings"]}, "no order was sent"
    (said,) = _said(done)
    assert "GIG READY Opener" in said and "crate sync pair" in said and "order" not in said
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


@pytest.mark.parametrize("asked", (("3", "2", "1"), ("1", "3", "2")), ids=("moves", "no-moves"))
def test_an_order_owed_beside_an_unconfirmed_add_waits_for_the_next_sync(sitting, asked):
    """The person's order is sent once the account is read whole, over the track that landed."""
    sitting.provider.unsaid = {"t3"}
    sitting.add("3")
    _reordered(sitting.world, sitting.rekordbox, *asked)
    # Every reading after the first has the old count as well, so it agrees with what is remembered.
    real, opens = AnsweringClient.playlist, []

    def older(client, playlist_id):
        if sitting.provider.before is not None:
            opens.append(playlist_id)
            sitting.provider.counted_before = len(opens) > 1
        return real(client, playlist_id)

    sitting.monkeypatch.setattr(AnsweringClient, "playlist", older)
    done = exited(sync())
    assert done["data"]["totals"]["pending"] == [sitting.account_id]
    assert "sends the order of 1 of them, not sent now" in _said(done)[0]
    assert sitting.provider.moves == [] and sitting.base() == ("t1", "t2")
    sitting.monkeypatch.setattr(AnsweringClient, "playlist", real)
    sitting.provider.counted_before = False
    sitting.right()
    exited(sync())
    wanted = [f"t{one}" for one in asked]
    assert sitting.provider.members == wanted and list(sitting.base()) == wanted
    assert sitting.world.held(sitting.rekordbox) == list(asked)


@pytest.mark.parametrize("fault", ("refused", "unsaid"))
def test_an_old_list_as_long_as_its_count_is_not_planned_from_after_a_pending_pair(sitting, fault):
    """R-2942's own state: the first swap planned again takes off whatever stands at its position."""
    sitting.world.rekordbox_remove(sitting.rekordbox, "1")
    if fault == "refused":
        sitting.add("3", "4")
        sitting.provider.wont = {"t4"}
    else:
        sitting.add("3")
        sitting.provider.unsaid = {"t3"}
    exited(sync())
    assert sitting.provider.members == ["t2", "t3"] and sitting.base() == ("t1", "t2")
    left = sitting.pair()
    assert left.left == (("t2", "t3") if fault == "refused" else ("t2",)) and left.left_at
    sitting.right()
    sitting.provider.old = ["t1", "t2"]
    code, answer = sync()
    assert "sync-pair-left-out" in str(answer), (code, answer)
    assert sitting.provider.members == ["t2", "t3"]
    sitting.right()
    exited(sync())
    exited(sync())
    assert sitting.provider.members == ["t2", "t3"] == list(sitting.base())
    assert sitting.world.held(sitting.rekordbox)[:2] == ["2", "3"]
    assert sitting.pair().left is None, "what the pending write left outlived the snapshot"


@pytest.mark.parametrize("asked", (("2", "4", "3"), ("4", "3", "2")), ids=("no-order", "an-order-sent"))
def test_an_old_list_is_not_planned_from_after_a_write_with_rekordbox_skipped(sitting, asked):
    """That write moves no snapshot either, however right its read back."""
    sitting.provider.stale = False
    sitting.add("4")
    exited(sync())
    sitting.world.rekordbox_remove(sitting.rekordbox, "1")
    sitting.add("3")
    _reordered(sitting.world, sitting.rekordbox, *asked)
    wanted = [f"t{one}" for one in asked]
    exited(gated(VERB, rekordbox="skip"))
    assert sitting.provider.members == wanted == list(sitting.pair().left)
    assert sitting.base() == ("t1", "t2", "t4")
    sitting.another_process()
    sitting.provider.old = ["t1", "t2", "t4"]
    assert "sync-pair-left-out" in str(sync())
    sitting.right()
    exited(sync())
    assert sitting.provider.members == wanted == list(sitting.base())
    assert sitting.world.held(sitting.rekordbox) == list(asked) and sitting.pair().left is None


def test_a_swap_read_back_from_before_all_of_it_leaves_the_pair_pending(sitting):
    sitting.world.rekordbox_remove(sitting.rekordbox, "1")
    sitting.add("3")
    sitting.provider.unsaid = {"t3"}
    sitting.provider.old_once_added = ["t1", "t2"]
    done = exited(sync())
    assert done["data"]["totals"]["pending"] == [sitting.account_id]
    assert sitting.base() == ("t1", "t2") and sitting.pair().left == ("t2",)


def test_a_pair_left_pending_is_named_beside_another_pairs_refused_order(world, monkeypatch):
    gig = world.folder("GIG READY")
    first = world.playlist("Opener", "1", "2", under=gig)
    second = world.playlist("Closer", "4", "5", under=gig)
    exited(sync())
    world.rekordbox_add(first, "3")
    _reordered(world, second, "5", "4")
    world.account.unsaid = {"t3"}
    _refusing(world, monkeypatch, {world.titled("GIG READY Closer")})
    said = failed(sync())["cause"]["message"]
    assert "the account order of 1 pair(s) did not finish" in said
    assert "whether an added track landed is not known for 1 more pair(s)" in said
    assert "GIG READY Opener" in said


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


def test_moves_an_earlier_command_sent_are_not_recorded_over_an_add_not_known(world, monkeypatch):
    """The reading ends as the moves leave it, and still says nothing of the track."""
    rekordbox = world.in_gig_ready("Opener", "1", "2")
    exited(sync())
    account_id = world.titled("GIG READY Opener")
    one = SimpleNamespace(
        name="Opener", target=SimpleNamespace(account_id=account_id, key=account_id), own_adds_awaited=()
    )
    account = SimpleNamespace(
        read_backs=lambda: (), settled_order=lambda playlist_id, wait: ("t2", "t1")
    )
    monkeypatch.setattr(account_module, "resolve", lambda cfg: account)
    recorded = []
    monkeypatch.setattr(pair_write, "_record", lambda *args, **kwargs: recorded.append(1) or True)
    for unknown in (("t3",), ("t2",)):
        done = pair_write.Done(account_id=account_id, unconfirmed=unknown)
        done.settle = pair_write.Settle(
            one=one, steps=pair_write.PairSteps(None, account_id), end=("t2", "t1"),
            moved_at=datetime.now(UTC), rekordbox_after=None,
        )
        monkeypatch.setattr(pair_write, "SETTLE_SECONDS", 0.0)
        pair_write._settle(world.cfg, [done])
        assert (done.pending, len(recorded)) == ((True, 0) if unknown == ("t3",) else (False, 1))
    assert world.held(rekordbox) == ["1", "2"]


@pytest.mark.parametrize("left", ({"tracks": "t1", "at": "2026-12-01"}, {"tracks": ["t1"]}, ["t1"]))
def test_a_record_of_what_a_write_left_that_does_not_read_is_refused(world, left):
    world.in_gig_ready("Opener", "1", "2")
    exited(sync())
    store = pairs.PairStore(world.cfg)
    document = json.loads(store.path.read_text())
    document["pairs"][world.titled("GIG READY Opener")]["left"] = left
    store.path.write_text(json.dumps(document))
    with pytest.raises(CratekitError) as refused:
        store.all()
    assert "what a write left" in refused.value.cause.message


def test_a_later_stopped_order_is_what_the_pair_left_and_an_old_one_is_not(monkeypatch):
    """The latest of the two writes says what the account holds, and neither past six hours."""
    now = datetime(2026, 12, 11, 20, tzinfo=UTC)
    monkeypatch.setattr(unavailable, "now", lambda: now)

    def left(pending: float, began: float | None):
        write = None if began is None else SimpleNamespace(
            at=now - timedelta(hours=began), moving_at=None, start=("a",), target=("a",)
        )
        held = SimpleNamespace(
            account=("a", "b"), kept_off=(), synced=(now - timedelta(days=2)).isoformat(),
            left=("b", "c"), left_at=(now - timedelta(hours=pending)).isoformat(),
        )
        reader = SimpleNamespace(
            stopped_write=lambda account_id, pair: write, asked_rows=lambda account_id, pair: ()
        )
        return pair_held.left_by(reader, SimpleNamespace(account_id="acct"), held)

    assert left(2, None).account == left(2, 3).account == left(2, 2).account == ("b", "c")
    assert left(2, None).write is None and left(2, 1).write is not None
    assert left(7, None) is None
