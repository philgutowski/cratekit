"""R-2996: a pair whose write fails at a later request keeps what the earlier ones landed. D1 applies."""

from __future__ import annotations

import os
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest
import requests
from tidalapi import request as tidal_requests
from tidalapi.exceptions import TooManyRequests
from tidalapi.playlist import UserPlaylist

from cratekit.cli.output import timestamp
from cratekit.core import provider_gate
from cratekit.core.cause import CratekitError
from cratekit.modules.outbound import account as account_module
from cratekit.modules.outbound import pairs, tidal_account
from cratekit.sync import held_plan, pair_read, pair_stopped, pair_write, unavailable
from cratekit.sync.pair_model import STEP_ORDERING, UNCONFIRMED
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
from tests.test_sync_pair import sync as gated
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
            # The gate let the request through: its park is the client's read after it.
            provider_gate._PROCESS_CALLS += 1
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

    def __init__(self, world, monkeypatch) -> None:
        monkeypatch.setattr(provider_gate, "_PROCESS_CALLS", provider_gate._PROCESS_CALLS)
        super().__init__(world, monkeypatch)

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
    assert dropped.pair().left is None and _kept_orders() == []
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


def _kept_orders() -> list[dict]:
    """The order each stopped pair's steps record as begun, as a later plan reads them."""
    records, problems = held_plan.carried()
    assert not problems
    return [steps[STEP_ORDERING] for one in records for steps in one.done.values() if STEP_ORDERING in steps]


def _owes(dropped, fault, lands: bool, *order: str, add: tuple[str, ...] = ("3",)) -> str:
    """The sync whose only add request fails with ``order`` owed beside it, its run."""
    dropped.add(*add)
    _reordered(dropped.world, dropped.rekordbox, *order)
    dropped.provider.fails(fault, lands=lands, add=1)
    run_id = dropped.stops(fault)
    assert dropped.provider.members == ["t1", "t2", *(f"t{one}" for one in add if lands)]
    assert dropped.provider.moves == [] and dropped.held == list(order)
    return run_id


def _settled_as(dropped, *order: str) -> None:
    """Both sides and the record hold ``order``, each track once, and a further sync keeps it."""
    wanted = [f"t{one}" for one in order]
    for _ in range(2):
        assert dropped.held == list(order)
        assert dropped.provider.members == wanted == list(dropped.base())
        exited(sync())
    assert _kept_orders() == []


@FAULTS
@LANDS
@WAYS
@pytest.mark.parametrize("order", (("1", "3", "2"), ("3", "2", "1")), ids=("one-move", "all-move"))
def test_an_order_owed_beside_the_only_add_is_sent_by_the_next_command(dropped, fault, lands, way, order):
    """R-3011: the add that landed read as a person's, placed last, and rekordbox was put back to 1, 2, 3."""
    run_id = _owes(dropped, fault, lands, *order)
    dropped.right()
    exited(dropped.again(way, run_id))
    _settled_as(dropped, *order)


@FAULTS
@LANDS
def test_only_the_order_is_kept_and_nothing_is_said_to_have_landed(dropped, fault, lands):
    _owes(dropped, fault, lands, "1", "3", "2")
    (step,) = _kept_orders()
    assert step[pair_stopped.START] == ["t1", "t2"] and step[pair_stopped.TARGET] == ["t1", "t3", "t2"]
    assert pair_stopped.LEFT not in step
    held = dropped.pair()
    assert held.left is None and not held.left_at and "t3" not in held.links


@LANDS
@WAYS
def test_the_only_add_failing_twice_keeps_the_order_still(dropped, lands, way):
    run_id = _owes(dropped, lost, False, "1", "3", "2")
    dropped.right()
    dropped.provider.fails(lost, lands=lands, add=1)
    failed(dropped.again(way, run_id))
    assert dropped.provider.moves == [] and dropped.held == ["1", "3", "2"]
    dropped.right()
    exited(sync())
    _settled_as(dropped, "1", "3", "2")


@LANDS
def test_a_later_order_made_in_rekordbox_is_the_one_sent(dropped, lands):
    _owes(dropped, lost, lands, "1", "3", "2")
    _reordered(dropped.world, dropped.rekordbox, "2", "3", "1")
    dropped.right()
    exited(sync())
    _settled_as(dropped, "2", "3", "1")


@LANDS
def test_a_track_taken_off_in_rekordbox_since_is_off_on_both(dropped, lands):
    _owes(dropped, lost, lands, "1", "3", "2")
    dropped.world.rekordbox_remove(dropped.rekordbox, "1")
    dropped.right()
    exited(sync())
    _settled_as(dropped, "3", "2")


@LANDS
def test_an_order_made_on_the_account_since_leads(dropped, lands):
    """No move was sent, so another order there is a person's, never the stopped write's."""
    _owes(dropped, lost, lands, "1", "3", "2")
    dropped.provider.members[:] = ["t2", "t1", *(["t3"] if lands else [])]
    dropped.right()
    exited(sync())
    exited(sync())
    assert dropped.provider.members.index("t2") < dropped.provider.members.index("t1")
    assert sorted(dropped.provider.members) == ["t1", "t2", "t3"]
    assert [f"t{one}" for one in dropped.held] == dropped.provider.members == list(dropped.base())


def test_an_account_reordered_before_a_continue_is_not_written_over(dropped):
    run_id = _owes(dropped, lost, False, "1", "3", "2")
    dropped.provider.members[:] = ["t2", "t1"]
    dropped.right()
    failed(dropped.again("continued", run_id))
    assert dropped.provider.members == ["t2", "t1"] and dropped.provider.moves == []


@LANDS
def test_what_an_earlier_command_knew_to_have_landed_is_not_forgotten(dropped, monkeypatch, lands):
    """4 landed and 3 is not known; the continue's first request fails, and 4 is then a person's to take off."""
    monkeypatch.setattr(tidal_account, "ADD_CHUNK", 1)
    dropped.add("3", "4")
    _reordered(dropped.world, dropped.rekordbox, "4", "3", "2", "1")
    dropped.provider.fails(lost, lands=False, add=2)
    run_id = dropped.stops(lost)
    dropped.right()
    dropped.provider.fails(lost, lands=lands, add=1)
    failed(dropped.again("continued", run_id))
    (step,) = _kept_orders()
    assert step[pair_stopped.START] == ["t1", "t2", "t4"]
    dropped.provider.members.remove("t4")
    dropped.right()
    exited(sync())
    exited(sync())
    _settled_as(dropped, "3", "2", "1")


@LANDS
@pytest.mark.parametrize("before", (True, False), ids=("first-landed", "first-not-landed"))
def test_a_row_put_in_between_two_stops_keeps_its_place(dropped, before, lands):
    """The first stop's record never held 4, so the second says the order it owed as well."""
    _owes(dropped, lost, before, "1", "3", "2")
    dropped.right()
    dropped.add("4")
    _reordered(dropped.world, dropped.rekordbox, "1", "4", "3", "2")
    dropped.provider.fails(lost, lands=lands, add=1)
    dropped.stops(lost)
    dropped.right()
    exited(sync())
    _settled_as(dropped, "1", "4", "3", "2")


@pytest.mark.parametrize("side", ("rekordbox", "account"))
def test_a_track_the_stopped_write_put_in_rekordbox_and_a_person_took_off_stays_off(dropped, side):
    """That write committed rekordbox, so what it put there is no person's addition."""
    dropped.provider.members.append("t4")
    _reordered(dropped.world, dropped.rekordbox, "1", "2")
    dropped.add("3")
    _reordered(dropped.world, dropped.rekordbox, "3", "1", "2")
    dropped.provider.fails(lost, lands=True, add=1)
    dropped.stops(lost)
    assert "4" in dropped.held
    if side == "rekordbox":
        dropped.world.rekordbox_remove(dropped.rekordbox, "4")
    else:
        dropped.provider.members.remove("t4")
    dropped.right()
    exited(sync())
    _settled_as(dropped, "3", "1", "2")


def test_a_stop_with_rekordbox_skipped_hides_no_earlier_one_that_wrote_it(dropped):
    """A track off the account since the first stop is not put back by the second's record."""
    dropped.provider.members.append("t5")
    dropped.add("3")
    _reordered(dropped.world, dropped.rekordbox, "1", "3", "2")
    dropped.provider.fails(lost, lands=True, add=1)
    dropped.stops(lost)
    assert "5" in dropped.held
    dropped.provider.members.remove("t5")
    dropped.right()
    dropped.add("4")
    _reordered(dropped.world, dropped.rekordbox, "4", "1", "3", "2", "5")
    dropped.provider.fails(lost, lands=False, add=1)
    failed(gated(rekordbox="skip"))
    dropped.right()
    exited(sync())
    exited(sync())
    assert "5" not in dropped.held and "t5" not in dropped.provider.members


def _in(dropped, hours: float) -> None:
    """The clock ``hours`` on, for what a stopped write is held to."""
    moment = datetime.now(UTC) + timedelta(hours=hours)
    dropped.monkeypatch.setattr(unavailable, "now", lambda: moment)


def _pending(dropped, done: dict, *asked: str) -> None:
    """That sync said the pair pending over ``asked``, sent no move and recorded no snapshot."""
    before = dropped.base()
    assert done["data"]["totals"]["pending"] == [dropped.account_id]
    (said,) = [one["message"] for one in done["warnings"] if one["code"] == UNCONFIRMED]
    assert f"whether {len(asked)} track(s)" in said and "under six hours ago" in said
    assert dropped.provider.moves == [] and not {f"t{one}" for one in asked} & set(before)


@FAULTS
@WAYS
@pytest.mark.parametrize("olds", (1, 2), ids=("one-old", "two-old"))
@pytest.mark.parametrize("order", (("1", "3", "2"), ("3", "2", "1")), ids=("one-move", "all-move"))
def test_a_sync_served_the_list_from_before_the_add_records_nothing_and_the_order_is_sent(
    dropped, fault, way, olds, order
):
    """R-3021: that sync said the pair synced without 3, and the next put rekordbox back to 1, 2, 3."""
    run_id = _owes(dropped, fault, True, *order)
    before = dropped.base()
    for at in range(olds):
        dropped.serves("t1", "t2")
        _pending(dropped, exited(dropped.again(way if not at else "afresh", run_id)), "3")
        assert dropped.base() == before and dropped.held == list(order)
    dropped.right()
    exited(sync())
    _settled_as(dropped, *order)


@FAULTS
@WAYS
def test_the_same_with_no_order_owed_records_nothing_without_the_track(dropped, fault, way):
    """3 taken off on the account since was put back by the next sync, no base holding it."""
    dropped.add("3")
    dropped.provider.fails(fault, lands=True, add=1)
    run_id = dropped.stops(fault)
    dropped.serves("t1", "t2")
    _pending(dropped, exited(dropped.again(way, run_id)), "3")
    dropped.right()
    exited(sync())
    dropped.provider.members.remove("t3")
    exited(sync())
    _settled_as(dropped, "1", "2")


@WAYS
def test_a_track_refused_after_its_add_failed_is_said_so_once_six_hours_are_past(dropped, way):
    """And no sync in between renews the six hours, so a refused track never holds the pair for good."""
    run_id = _owes(dropped, lost, False, "1", "3", "2")
    dropped.right()
    dropped.provider.wont = {"t3"}
    for hours in (0, 3, 5.9):
        _in(dropped, hours)
        _pending(dropped, exited(dropped.again(way if not hours else "afresh", run_id)), "3")
        assert dropped.held == ["1", "3", "2"]
    _in(dropped, 6.1)
    done = exited(sync())
    assert done["data"]["totals"]["pending"] == []
    assert not [one for one in done["warnings"] if one["code"] == UNCONFIRMED]
    assert dropped.base() == ("t1", "t2") == tuple(dropped.provider.members)
    assert dropped.held == ["1", "3", "2"]


def test_a_failure_later_on_starts_the_six_hours_again(dropped):
    """The add asked again may have landed that time."""
    _owes(dropped, lost, False, "1", "3", "2")
    dropped.right()
    dropped.provider.wont = {"t3"}
    dropped.monkeypatch.setattr(pair_write, "timestamp", lambda: (datetime.now(UTC) + timedelta(hours=5)).isoformat())
    dropped.provider.fails(lost, lands=True, add=1)
    failed(sync())
    dropped.monkeypatch.setattr(pair_write, "timestamp", timestamp)
    dropped.right()
    _in(dropped, 8)
    _pending(dropped, exited(sync()), "3")


def test_a_refused_track_no_earlier_add_asked_for_is_read_as_refused(dropped):
    """With no stop at all, and beside one: 3 and 4 were asked by the add that failed, 5 by none."""
    dropped.provider.wont = {"t3"}
    dropped.add("3")
    done = exited(sync())
    assert done["data"]["totals"]["pending"] == [] and dropped.base() == ("t1", "t2")
    dropped.provider.fails(lost, lands=False, add=1)
    dropped.add("4")
    dropped.stops(lost)
    dropped.right()
    dropped.provider.wont = {"t3", "t4", "t5"}
    dropped.add("5")
    _pending(dropped, exited(sync()), "3", "4")


@pytest.mark.parametrize("left", (False, True), ids=("let-go", "not-let-go"))
def test_a_sync_that_finished_since_the_failed_add_ends_the_doubt(dropped, monkeypatch, left):
    """3 landed and was recorded; taken off and asked for again within the hour, it is refused as ever.

    Also where what the failed add kept could not be let go of once the pair was done.
    """
    if left:
        monkeypatch.setattr(held_plan, "let_go", lambda run_id, key: False)
    _owes(dropped, lost, True, "1", "3", "2")
    dropped.right()
    exited(sync())
    dropped.world.rekordbox_remove(dropped.rekordbox, "3")
    exited(sync())
    assert dropped.provider.members == ["t1", "t2"]
    dropped.provider.wont = {"t3"}
    dropped.add("3")
    done = exited(sync())
    assert done["data"]["totals"]["pending"] == [] and dropped.base() == ("t1", "t2")


@LANDS
def test_a_later_requests_tracks_are_not_known_either(dropped, monkeypatch, lands):
    """4 landed and was named; 3's own request failed, and the next sync is served the list between them."""
    monkeypatch.setattr(tidal_account, "ADD_CHUNK", 1)
    dropped.add("3", "4")
    _reordered(dropped.world, dropped.rekordbox, "4", "1", "3", "2")
    dropped.provider.fails(lost, lands=lands, add=2)
    dropped.stops(lost)
    dropped.serves("t1", "t2", "t4")
    dropped.provider.wont = set() if lands else {"t3"}
    _pending(dropped, exited(sync()), "3")
    dropped.provider.wont = set()
    dropped.right()
    exited(sync())
    _settled_as(dropped, "4", "1", "3", "2")


def test_a_removal_that_landed_before_the_failed_add_leaves_it_not_known_too(dropped):
    dropped.world.rekordbox_remove(dropped.rekordbox, "1")
    dropped.add("3")
    dropped.provider.fails(lost, lands=True, add=1)
    dropped.stops(lost)
    dropped.serves("t2")
    _pending(dropped, exited(sync()), "3")
    dropped.right()
    exited(sync())
    _settled_as(dropped, "2", "3")


@pytest.mark.parametrize("before", ("open-lost", "open-ceiling", "request-ceiling"))
def test_an_add_that_was_never_sent_leaves_nothing_in_doubt(dropped, monkeypatch, before):
    """The playlist's open failed, or our own gate stopped the request: 3 is refused at once, 2 and 1 ordered."""
    dropped.add("3")
    _reordered(dropped.world, dropped.rekordbox, "2", "1", "3")
    fault = lost if before == "open-lost" else ceiling
    if before == "request-ceiling":
        dropped.provider.fails(fault, lands=False, add=1)
        dropped.stops(fault)
    else:
        with monkeypatch.context() as closed:
            def fails(client, playlist_id):
                raise fault()

            closed.setattr(DroppingClient, "playlist", fails)
            dropped.stops(fault)
        assert dropped.provider.asked["add"] == 0
    dropped.right()
    dropped.provider.wont = {"t3"}
    done = exited(sync())
    assert not [one for one in done["warnings"] if one["code"] == UNCONFIRMED]
    exited(sync())
    assert dropped.provider.members == ["t2", "t1"] == list(dropped.base())


def test_an_add_answered_when_it_was_sent_again_leaves_nothing_in_doubt(dropped, monkeypatch):
    """3's request failed, then was answered without it; 4's was stopped by our own gate."""
    monkeypatch.setattr(tidal_account, "ADD_CHUNK", 1)
    dropped.add("3", "4")
    dropped.provider.wont = {"t3"}
    send, faults = dropped.provider.send, [lost, None]

    def once(kind, request):
        fault = faults.pop(0) if faults else ceiling
        if fault is not None:
            raise fault()
        return send(kind, request)

    with monkeypatch.context() as failing:
        failing.setattr(dropped.provider, "send", once)
        failed(sync())
    assert faults == [] and dropped.provider.members == ["t1", "t2"]
    dropped.right()
    done = exited(sync())
    assert not [one for one in done["warnings"] if one["code"] == UNCONFIRMED]
    assert dropped.provider.members == ["t1", "t2", "t4"] == list(dropped.base())


def _client(gate, *answers: tuple[str, int]):
    """The shipped client's own add over a transport giving each ``(method, status)`` in turn, through our gate."""
    def send(method, url, **kwargs):
        (wanted, status), waiting[:] = waiting[0], waiting[1:]
        assert method == wanted
        response = requests.Response()
        response.status_code, response._content, response.url = status, b"{}", url
        response.headers["Retry-After"] = "7200"
        response.request = requests.Request(method, url).prepare()
        return response

    waiting = [*answers]
    session = SimpleNamespace(
        request_session=SimpleNamespace(request=send), session_id="", country_code="", token_type="",
        access_token="", refresh_token="", config=SimpleNamespace(item_limit=100, api_v1_location="https://x.invalid/"),
    )
    assert gate.attach(session)
    client = tidal_requests.Requests.__new__(tidal_requests.Requests)
    client.session, client.config, client.latest_err_response = session, session.config, None
    client.client_version = client.user_agent = "1"
    playlist = UserPlaylist.__new__(UserPlaylist)
    playlist.request, playlist.session, playlist.id = client, session, "pl-1"
    playlist._base_url, playlist.num_tracks, playlist._etag = "playlists/%s", 2, None
    return playlist, waiting


@pytest.mark.parametrize(
    ("answers", "doubted"),
    (
        ((("POST", 400),), False),
        ((("POST", 403),), False),
        ((("POST", 412),), False),
        ((("POST", 429),), False),
        ((("POST", 500),), True),
        ((("POST", 200), ("GET", 403)), True),
        ((("POST", 200), ("GET", 429)), True),
    ),
    ids=("bad", "forbidden", "stale-tag", "limited-and-closed", "server", "read-refused", "read-limited"),
)
def test_an_add_tidal_refused_leaves_nothing_in_doubt_and_a_read_refused_after_it_does(
    dropped, monkeypatch, tmp_path, answers, doubted
):
    """Over the client's own add, whose read again after the request fails in the same words."""
    dropped.add("3")
    _reordered(dropped.world, dropped.rekordbox, "2", "1", "3")
    gate = provider_gate.Gate(provider_gate.GateSettings(min_interval_s=0.0), path=tmp_path / "gate.json")

    read: list[bool] = []

    def add(playlist, media_ids, allow_duplicates=False):
        client, waiting = _client(gate, *answers)
        with pytest.raises((requests.HTTPError, TooManyRequests, CratekitError)) as raised:
            client.add(media_ids)
        read.append(not waiting)
        raise raised.value

    with monkeypatch.context() as answered:
        answered.setattr(DroppingPlaylist, "add", add)
        failed(sync())
    assert read and all(read), "the failure was not the answer this case is about"
    dropped.right()
    dropped.provider.wont = {"t3"}
    done = exited(sync())
    assert bool([one for one in done["warnings"] if one["code"] == UNCONFIRMED]) is doubted
    exited(sync())
    assert dropped.provider.members == (["t1", "t2"] if doubted else ["t2", "t1"])


def test_a_later_requests_failure_forgets_no_track_an_earlier_command_left_in_doubt(dropped, monkeypatch):
    """The continue is answered over 3, served the old list, and then loses 4's own request."""
    monkeypatch.setattr(tidal_account, "ADD_CHUNK", 1)
    dropped.add("3", "4")
    _reordered(dropped.world, dropped.rekordbox, "1", "3", "4", "2")
    dropped.provider.fails(lost, lands=True, add=1)
    run_id = dropped.stops(lost)
    dropped.serves("t1", "t2")
    dropped.provider.fails(lost, lands=False, add=2)
    failed(dropped.again("continued", run_id))
    dropped.world.rekordbox_remove(dropped.rekordbox, "4")
    dropped.serves("t1", "t2")
    _pending(dropped, exited(sync()), "3")
    dropped.right()
    exited(sync())
    assert dropped.held == ["1", "3", "2"] and dropped.provider.members == ["t1", "t3", "t2"]
    # R-3035. 4's own add may have landed too, so the pair waits its six hours without it.
    _in(dropped, 6.1)
    exited(sync())
    _settled_as(dropped, "1", "3", "2")


def _answered(run_id: str) -> tuple[int, dict]:
    """The run continued, each gate it asks at answered again: a plan made again is a new question."""
    for _ in range(8):
        code, envelope = drive(["--run", run_id, *VERB])
        cause = envelope.get("cause") or {}
        gate = (cause.get("detail") or {}).get("gate")
        if not gate:
            return code, envelope
        drive(["run", "decide", run_id, gate, "apply", "--actor", "a-person"])
    raise AssertionError("the run asked for ever")


@pytest.mark.parametrize("why", ("another-pair", "plan-aged"))
def test_a_run_planned_again_whose_add_fails_keeps_the_order_its_first_plan_owed(dropped, why):
    """What the first plan kept past the run is added to, never written over."""
    run_id = _owes(dropped, lost, False, "1", "3", "2")
    dropped.right()
    if why == "another-pair":
        other = dropped.world.playlist("Closer", "4", "5")
        dropped.world.account.playlists["pl-other"] = ["t4", "t5"]
        dropped.world.account.titles["pl-other"] = "Closer"
        exited(sync(["sync", "pair", "pl-other", "--rekordbox", other]))
    else:
        for one in (held_plan.path(run_id), held_plan.steps_path(run_id)):
            old = one.stat().st_mtime - 2 * held_plan.KEEP.total_seconds()
            os.utime(one, (old, old))
    dropped.provider.fails(lost, lands=True, add=1)
    failed(_answered(run_id))
    assert "t3" in dropped.provider.members and len(_kept_orders()) == 1
    dropped.serves("t1", "t2")
    _pending(dropped, exited(sync()), "3")
    dropped.right()
    exited(sync())
    _settled_as(dropped, "1", "3", "2")


def test_a_failed_add_that_cannot_be_kept_still_stops_as_itself(dropped):
    """The park says how to continue the run, which a refusal over the record would hide."""
    dropped.add("3")
    dropped.provider.fails(ceiling, lands=True, add=1)
    kept = held_plan.carried_dir()
    kept.parent.mkdir(parents=True, exist_ok=True)
    kept.write_text("not a directory")
    dropped.stops(ceiling)


def test_a_pair_made_on_the_account_whose_add_failed_is_not_recorded_empty(world, monkeypatch):
    """A first sync, whose playlist this verb made: its steps are kept under no account playlist's name."""
    rekordbox = world.in_gig_ready("Closer", "4", "5")
    whole = type(world.account).add_tracks

    def landing(account, playlist_id, remote_ids):
        whole(account, playlist_id, remote_ids)
        account._unanswered[playlist_id] = remote_ids
        raise lost()

    monkeypatch.setattr(type(world.account), "add_tracks", landing)
    failed(sync())
    monkeypatch.setattr(type(world.account), "add_tracks", lambda account, playlist_id, remote_ids: ())
    account_id = world.titled("GIG READY Closer")
    there = world.account.playlists[account_id]
    world.account.playlists[account_id] = []
    done = exited(sync())
    assert done["data"]["totals"]["pending"] == [account_id]
    assert pairs.PairStore(world.cfg).get(account_id).account is None
    monkeypatch.setattr(type(world.account), "add_tracks", whole)
    world.account.playlists[account_id] = there
    exited(sync())
    assert pairs.PairStore(world.cfg).get(account_id).account == ("t4", "t5")
    assert world.held(rekordbox) == ["4", "5"]


def _recorded(key: str = "pl-1", at: str = "2026-12-01T10:30:00+00:00", **steps) -> SimpleNamespace:
    return SimpleNamespace(done={key: {"asked": {"t3": at}, **steps}})


@pytest.mark.parametrize(
    ("record", "found"),
    (
        (_recorded(), {"t3"}),
        (_recorded("pl-2"), set()),
        (_recorded("new:Opener", made="pl-1"), {"t3"}),
        (_recorded("new:Opener"), set()),
        (_recorded(at="not a moment"), set()),
        (_recorded(asked=["t3"]), set()),
    ),
    ids=("own", "another-pair", "made-by-it", "never-made", "unread-moment", "unread-tracks"),
)
def test_what_a_failed_add_asked_for_is_read_off_this_pairs_records_alone(record, found):
    """A moment that does not read doubts nothing, or it would hold the pair for good."""
    asked = pair_stopped.asked_lately(
        [record], account_id="pl-1", since=lambda at: True, lately=lambda at: True,
        new="new:", made="made", asked="asked",
    )
    assert asked == found


@pytest.mark.parametrize(
    ("marked", "synced", "after"),
    (("09", "", True), ("11", "", False), ("08", "09", True), ("08", "10", False), ("08", "unread", False)),
)
def test_a_write_from_before_the_pairs_mark_or_snapshot_says_nothing_of_it(marked, synced, after):
    held = SimpleNamespace(
        marked=f"2026-12-01T{marked}:00:00+00:00",
        synced=f"2026-12-01T{synced}:00:00+00:00" if synced else "",
    )
    assert pair_read.since_snapshot(held, datetime(2026, 12, 1, 10, tzinfo=UTC)) is after
