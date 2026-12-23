"""R-2996: a pair whose write fails at a later request keeps what the earlier ones landed. D1 applies."""

from __future__ import annotations

import pytest

from cratekit.core import provider_gate
from cratekit.modules.outbound import account as account_module
from cratekit.modules.outbound import tidal_account
from tests import outbound_fakes
from tests._sync_builders import exited, failed
from tests.cli_drive import drive
from tests.test_outbound_failed_add_read_back import LOST, ceiling, lost
from tests.test_outbound_unconfirmed_adds import Answering, AnsweringClient, Playlist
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


class Dropping(Answering):
    """A right provider whose ``at``th add or removal request raises ``fault()``, once it ``lands`` or not."""

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, stale=False, **kwargs)
        self.fault, self.at, self.lands = None, {}, True
        self.asked = {"add": 0, "remove": 0}

    def fails(self, fault, *, lands: bool, **at: int) -> None:
        self.fault, self.at, self.lands = fault, at, lands
        self.asked = {"add": 0, "remove": 0}

    def send(self, kind: str, request):
        self.asked[kind] += 1
        failing = self.fault is not None and self.asked[kind] >= self.at.get(kind, 99)
        if failing and not self.lands:
            raise self.fault()
        answer = request()
        if failing:
            raise self.fault()
        return answer


class DroppingPlaylist(Playlist):
    def add(self, media_ids, allow_duplicates: bool = False) -> list[str]:
        return self.provider.send("add", lambda: super(DroppingPlaylist, self).add(media_ids))

    def remove_by_indices(self, indices) -> bool:
        return self.provider.send(
            "remove", lambda: super(DroppingPlaylist, self).remove_by_indices(indices)
        )


class DroppingClient(AnsweringClient):
    def playlist(self, playlist_id: str) -> DroppingPlaylist:
        return DroppingPlaylist(self.provider, playlist_id)


class Dropped(Sitting):
    """The synced pair of two tracks, over a provider whose later request fails."""

    make = Dropping

    def another_process(self) -> None:
        adapter = tidal_account.TidalAccount(
            DroppingClient(self.provider), sleep=lambda seconds: None, cfg=self.world.cfg
        )
        self.monkeypatch.setattr(
            account_module,
            "resolve",
            outbound_fakes.account_factory(Adapted(self.world.account, adapter)),
        )

    def right(self) -> None:
        self.provider.fault, self.provider.counted_before = None, False
        super().right()

    def serves(self, *tracks: str) -> None:
        """A later command's reads from the start serve ``tracks``, as long as the count beside them."""
        self.right()
        self.provider.old = list(tracks)
        self.provider.before, self.provider.counted_before = len(tracks), True

    def stops(self, fault) -> str:
        """The sync that stops, on the request's own failure and with no snapshot, its run."""
        before = self.base()
        envelope = failed(sync())
        cause = envelope["cause"]
        if fault is ceiling:
            assert cause["reason"] == provider_gate.CEILING
            assert "continue it with --calls" in cause["message"]
        else:
            assert cause["reason"] == "unavailable-transient" and LOST in cause["message"]
        assert self.base() == before, "a snapshot was recorded over a write not known whole"
        return envelope["run_id"]

    def again(self, way: str, run_id: str) -> dict:
        return drive(["--run", run_id, *VERB]) if way == "continued" else sync()

    @property
    def held(self) -> list[str]:
        return self.world.held(self.rekordbox)


@pytest.fixture
def dropped(world, monkeypatch) -> Dropped:
    return Dropped(world, monkeypatch)


WAYS = pytest.mark.parametrize("way", ("afresh", "continued"))
LANDS = pytest.mark.parametrize("lands", (True, False), ids=("landed", "not-landed"))


@FAULTS
@LANDS
@WAYS
def test_a_removal_that_landed_before_the_add_failed_is_kept_and_nothing_right_is_taken_off(
    dropped, fault, lands, way
):
    """The card's own state: one off and one on, then the old list, as long as its count."""
    dropped.world.rekordbox_remove(dropped.rekordbox, "1")
    dropped.add("3")
    dropped.provider.fails(fault, lands=lands, add=1)
    run_id = dropped.stops(fault)
    there = ["t2", "t3"] if lands else ["t2"]
    assert dropped.provider.members == there
    dropped.serves("t1", "t2")
    dropped.again(way, run_id)
    assert "t2" in dropped.provider.members and dropped.held == ["2", "3"]
    dropped.right()
    for _ in range(2):
        exited(sync())
        assert dropped.provider.members == ["t2", "t3"] == list(dropped.base())
        assert dropped.held == ["2", "3"]
    assert dropped.pair().left is None


@FAULTS
@LANDS
def test_what_is_kept_is_what_the_playlist_is_known_to_hold(dropped, fault, lands):
    dropped.world.rekordbox_remove(dropped.rekordbox, "1")
    dropped.add("3")
    dropped.provider.fails(fault, lands=lands, add=1)
    dropped.stops(fault)
    assert dropped.pair().left == ("t2",) and dropped.pair().left_at
    assert dropped.pair().links["t3"] == "3", "the row it asked for is no longer known as its track"


@FAULTS
@LANDS
@WAYS
def test_an_add_whose_second_request_fails_keeps_the_first_and_adds_nothing_twice(
    dropped, monkeypatch, fault, lands, way
):
    monkeypatch.setattr(tidal_account, "ADD_CHUNK", 1)
    dropped.world.rekordbox_remove(dropped.rekordbox, "1")
    dropped.add("3", "4", "5")
    dropped.provider.fails(fault, lands=lands, add=2)
    run_id = dropped.stops(fault)
    assert dropped.provider.members == ["t2", "t3", *(["t4"] if lands else [])]
    assert dropped.pair().left == ("t2", "t3")
    dropped.serves("t1", "t2")
    dropped.again(way, run_id)
    assert {"t2", "t3"} <= set(dropped.provider.members)
    dropped.right()
    exited(sync())
    exited(sync())
    assert dropped.provider.members == ["t2", "t3", "t4", "t5"] == list(dropped.base())
    assert dropped.held == ["2", "3", "4", "5"]


@FAULTS
@pytest.mark.parametrize("kind", ("add", "remove"))
def test_a_first_request_that_fails_keeps_nothing_and_stops_as_it_was(dropped, fault, kind):
    if kind == "remove":
        dropped.world.rekordbox_remove(dropped.rekordbox, "1")
    dropped.add("3")
    dropped.provider.fails(fault, lands=False, **{kind: 1})
    dropped.stops(fault)
    assert dropped.provider.members == ["t1", "t2"]
    assert dropped.pair().left is None
    dropped.right()
    exited(sync())
    assert dropped.held == [one[1:] for one in dropped.provider.members]


@FAULTS
@LANDS
@pytest.mark.parametrize("served", (("t1", "t2", "t3", "t4"), ("t2", "t3", "t4")), ids=("first", "between"))
@WAYS
def test_a_removal_whose_second_request_fails_keeps_the_first(
    dropped, monkeypatch, fault, lands, served, way
):
    """Neither the list from before the write nor the one between its two requests is planned from."""
    dropped.add("3", "4")
    exited(sync())
    monkeypatch.setattr(tidal_account, "REMOVE_CHUNK", 1)
    dropped.world.rekordbox_remove(dropped.rekordbox, "1", "2")
    dropped.add("5")
    dropped.provider.fails(fault, lands=lands, remove=2)
    run_id = dropped.stops(fault)
    assert dropped.provider.members == [*([] if lands else ["t2"]), "t3", "t4"]
    assert dropped.pair().left == ("t3", "t4")
    dropped.serves(*served)
    dropped.again(way, run_id)
    assert {"t3", "t4"} <= set(dropped.provider.members) and dropped.held == ["3", "4", "5"]
    dropped.right()
    for _ in range(2):
        exited(sync())
        assert dropped.provider.members == ["t3", "t4", "t5"] == list(dropped.base())
        assert dropped.held == ["3", "4", "5"]


@FAULTS
@LANDS
@WAYS
def test_an_order_owed_beside_it_is_sent_once_the_rest_is_there(dropped, fault, lands, way):
    dropped.world.rekordbox_remove(dropped.rekordbox, "1")
    dropped.add("3", "4")
    _reordered(dropped.world, dropped.rekordbox, "4", "3", "2")
    dropped.provider.fails(fault, lands=lands, add=1)
    run_id = dropped.stops(fault)
    assert not dropped.provider.moves
    dropped.right()
    dropped.again(way, run_id)
    exited(sync())
    assert dropped.provider.members == ["t4", "t3", "t2"] == list(dropped.base())
    assert dropped.held == ["4", "3", "2"]


@FAULTS
@LANDS
@WAYS
def test_every_track_taken_off_and_one_left_at_the_stop_is_finished(dropped, monkeypatch, fault, lands, way):
    """That one track was never known to come off, so it is no list from before the write."""
    monkeypatch.setattr(tidal_account, "REMOVE_CHUNK", 1)
    dropped.world.rekordbox_remove(dropped.rekordbox, "1", "2")
    dropped.add("3")
    dropped.provider.fails(fault, lands=lands, remove=2)
    run_id = dropped.stops(fault)
    assert dropped.provider.members == ([] if lands else ["t2"]) and dropped.pair().left == ("t2",)
    dropped.right()
    exited(dropped.again(way, run_id))
    assert dropped.provider.members == ["t3"] == list(dropped.base()) and dropped.held == ["3"]


@pytest.mark.parametrize("lands", (True, False), ids=("landed", "not-landed"))
def test_an_order_owed_beside_a_removal_part_done_is_sent_by_the_next_sync(dropped, monkeypatch, lands):
    dropped.add("3", "4")
    exited(sync())
    monkeypatch.setattr(tidal_account, "REMOVE_CHUNK", 1)
    dropped.world.rekordbox_remove(dropped.rekordbox, "1", "2")
    dropped.add("5")
    _reordered(dropped.world, dropped.rekordbox, "5", "4", "3")
    dropped.provider.fails(lost, lands=lands, remove=2)
    dropped.stops(lost)
    dropped.right()
    exited(sync())
    exited(sync())
    assert dropped.provider.members == ["t5", "t4", "t3"] == list(dropped.base())
    assert dropped.held == ["5", "4", "3"]


@FAULTS
@WAYS
def test_a_first_removal_that_landed_and_raised_takes_nothing_right_off_from_the_old_list(dropped, fault, way):
    """Nothing is kept, and the removal asked again asks past the list's start first (R-2990)."""
    dropped.world.rekordbox_remove(dropped.rekordbox, "1")
    dropped.add("3")
    dropped.provider.fails(fault, lands=True, remove=1)
    run_id = dropped.stops(fault)
    assert dropped.provider.members == ["t2"] and dropped.pair().left is None
    dropped.serves("t1", "t2")
    dropped.again(way, run_id)
    assert dropped.provider.members == ["t2"] and dropped.held == ["2", "3"]
    dropped.right()
    exited(sync())
    assert dropped.provider.members == ["t2", "t3"] == list(dropped.base()) and dropped.held == ["2", "3"]
