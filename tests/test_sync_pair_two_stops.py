"""R-3020: two stopped syncs of one pair in a row are read together, the earlier one never hidden. D1 applies."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from cratekit.sync import pair_plan, pair_stopped
from tests import test_sync_pair_failed_add_request as one_stop
from tests._sync_builders import exited, failed
from tests.test_outbound_failed_add_read_back import lost
from tests.test_rebuild import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_rebuild import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_rebuild import cfg as cfg  # noqa: PLC0414
from tests.test_rebuild import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_rebuild import library as library  # noqa: PLC0414
from tests.test_sync_pair import sync as gated
from tests.test_sync_pair_discover import db as db  # noqa: PLC0414
from tests.test_sync_pair_discover import sync
from tests.test_sync_pair_discover import world as world  # noqa: PLC0414
from tests.test_sync_pair_failed_add_request import (
    LANDS,
    WAYS,
    Dropped,
    Dropping,
    DroppingClient,
    DroppingPlaylist,
    _kept_orders,
    _settled_as,
)
from tests.test_sync_pair_order import _reordered
from tests.test_sync_pair_settle import _listed_unread


class MovingPlaylist(DroppingPlaylist):
    def move_by_indices(self, indices, position) -> bool:
        return self.provider.send(
            "move", lambda: super(MovingPlaylist, self).move_by_indices(indices, position)
        )


class MovingClient(DroppingClient):
    def playlist(self, playlist_id: str) -> MovingPlaylist:
        return MovingPlaylist(self.provider, playlist_id)


class Moving(Dropping):
    """A provider whose ``at``th move can fail as an add can."""

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.asked["move"] = 0

    def fails(self, fault, *, lands: bool, **at: int) -> None:
        super().fails(fault, lands=lands, **at)
        self.asked["move"] = 0


class Twice(Dropped):
    make = Moving

    def puts(self, *order: str, add: tuple[str, ...] = ()) -> None:
        """A person adds rows in rekordbox and puts the playlist in this order, once Tidal is right."""
        self.right()
        self.add(*add)
        _reordered(self.world, self.rekordbox, *order)

    def takes_off(self, side: str, row: str) -> None:
        if side == "rekordbox":
            self.world.rekordbox_remove(self.rekordbox, row)
        else:
            self.provider.members.remove(f"t{row}")

    def stopped_by(self, *, lands: bool, rekordbox: str = "apply", **at: int) -> str:
        """The sync that stops at the request named, its run."""
        self.provider.fails(lost, lands=lands, **at)
        return failed(gated(rekordbox=rekordbox))["run_id"]


@pytest.fixture
def pair(world, monkeypatch) -> Twice:
    monkeypatch.setattr(one_stop, "DroppingClient", MovingClient)
    monkeypatch.setattr(pair_plan, "AGREE_AFTER", timedelta(0))
    return Twice(world, monkeypatch)


def _first_wrote_rekordbox(pair: Twice) -> None:
    """The first stop: 3 owed second, its add landed and raised, 5 brought into rekordbox."""
    pair.provider.members.append("t5")
    pair.puts("1", "3", "2", add=("3",))
    pair.stopped_by(lands=True, add=1)
    assert pair.held == ["1", "3", "2", "5"] and pair.provider.moves == []


def _first_sent_moves(pair: Twice, *, move: int = 2) -> str:
    """The first stop: its order, led by the account, sent up to move ``move`` with no answer to that one."""
    pair.puts("1", "3", "2", add=("3",))
    return pair.stopped_by(lands=True, move=move)


@LANDS
@WAYS
def test_a_row_put_between_keeps_its_place_where_the_second_stop_skipped_rekordbox(pair, lands, way):
    """The card: 4 was put second, and the next sync left both sides 1, 3, 2, 4."""
    _first_wrote_rekordbox(pair)
    pair.puts("1", "4", "3", "2", "5", add=("4",))
    run_id = pair.stopped_by(lands=lands, rekordbox="skip", add=1)
    assert pair.provider.moves == []
    pair.right()
    exited(pair.again(way, run_id))
    exited(sync())
    _settled_as(pair, "1", "4", "3", "2", "5")


@LANDS
@WAYS
@pytest.mark.parametrize("rekordbox", ("apply", "skip"))
def test_a_row_put_between_keeps_its_place_over_a_pending_order(pair, lands, way, rekordbox):
    _first_sent_moves(pair)
    pair.puts("1", "4", "3", "2", add=("4",))
    run_id = pair.stopped_by(lands=lands, rekordbox=rekordbox, add=1)
    pair.right()
    exited(pair.again(way, run_id))
    exited(sync())
    _settled_as(pair, "1", "4", "3", "2")


@LANDS
@pytest.mark.parametrize("side", ("rekordbox", "account"))
def test_a_track_the_first_stop_brought_in_taken_off_after_the_second_stays_off(pair, lands, side):
    _first_wrote_rekordbox(pair)
    pair.puts("1", "4", "3", "2", "5", add=("4",))
    pair.stopped_by(lands=lands, rekordbox="skip", add=1)
    pair.takes_off(side, "5")
    pair.right()
    exited(sync())
    _settled_as(pair, "1", "4", "3", "2")


def test_a_track_the_second_stop_took_off_tidal_and_a_person_put_back_is_kept(pair):
    """Its removal is known to have landed, so that stop's own record stands, as it did."""
    _first_wrote_rekordbox(pair)
    pair.takes_off("rekordbox", "5")
    pair.puts("1", "4", "3", "2", add=("4",))
    pair.stopped_by(lands=True, rekordbox="skip", add=1)
    pair.provider.members.append("t5")
    pair.right()
    exited(sync())
    _settled_as(pair, "1", "4", "3", "2", "5")


@pytest.mark.parametrize("between", ("a-whole-sync", "a-reorder-on-tidal"))
def test_a_second_stop_that_finished_no_stopped_order_stands_on_its_own(pair, between):
    """It read the account as moved on from the first stop, so only its own record says the order."""
    if between == "a-whole-sync":
        pair.puts("2", "3", "1", add=("3",))
        pair.stopped_by(lands=True, add=1)
        pair.puts("4", "2", "3", "1", add=("4",))
        exited(gated(rekordbox="skip"))
        pair.puts("4", "6", "2", "3", "1", add=("6",))
        wanted = ("4", "6", "2", "3", "1")
    else:
        _first_wrote_rekordbox(pair)
        pair.provider.members[:] = ["t2", "t1", "t5", "t3"]
        pair.puts("1", "4", "3", "2", "5", add=("4",))
        wanted = ("2", "1", "4", "5", "3")
    pair.stopped_by(lands=True, rekordbox="skip", add=1)
    pair.right()
    exited(sync())
    _settled_as(pair, *wanted)


@pytest.mark.parametrize("rekordbox", ("apply", "skip"))
@pytest.mark.parametrize("place", (0, 2))
def test_the_row_put_between_stays_where_a_person_moved_it_on_tidal_since(pair, rekordbox, place):
    """Tidal adds a track last, so 4 anywhere else is a person's move."""
    _first_sent_moves(pair)
    pair.puts("1", "4", "3", "2", add=("4",))
    pair.stopped_by(lands=True, rekordbox=rekordbox, add=1)
    pair.takes_off("account", "4")
    pair.provider.members.insert(place, "t4")
    wanted = [one[1:] for one in pair.provider.members]
    pair.right()
    exited(sync())
    _settled_as(pair, *wanted)


@pytest.mark.parametrize("second", ("apply", "skip"))
@pytest.mark.parametrize("third", ("apply", "skip"))
def test_the_latest_of_three_stops_says_the_order_owed(pair, second, third):
    _first_wrote_rekordbox(pair)
    pair.puts("1", "4", "3", "2", "5", add=("4",))
    pair.stopped_by(lands=True, rekordbox=second, add=1)
    pair.puts("1", "4", "6", "3", "2", "5", add=("6",))
    pair.stopped_by(lands=True, rekordbox=third, add=1)
    pair.right()
    exited(sync())
    _settled_as(pair, "1", "4", "6", "3", "2", "5")


@pytest.mark.parametrize("first", (_first_wrote_rekordbox, _first_sent_moves), ids=("wrote", "moved"))
def test_an_order_a_person_made_in_rekordbox_after_the_second_stop_leads(pair, first):
    """4 alone is moved, which only the second stop's own reading of rekordbox tells."""
    first(pair)
    brought = [one for one in pair.held if one == "5"]
    pair.puts("1", "4", "3", "2", *brought, add=("4",))
    pair.stopped_by(lands=True, rekordbox="skip", add=1)
    pair.puts("1", "3", "4", "2", *brought)
    exited(sync())
    _settled_as(pair, "1", "3", "4", "2", *brought)


def test_an_order_a_person_made_on_the_account_after_the_second_stop_leads(pair):
    """Neither write sent a move, so another order there is the person's."""
    _first_wrote_rekordbox(pair)
    pair.puts("1", "4", "3", "2", "5", add=("4",))
    pair.stopped_by(lands=True, rekordbox="skip", add=1)
    pair.provider.members[:] = ["t2", "t1", "t5", "t3", "t4"]
    pair.right()
    exited(sync())
    exited(sync())
    _settled_as(pair, "2", "1", "5", "3", "4")


def test_a_reading_from_before_the_first_stops_moves_is_never_moved_from(pair):
    """The pending order holds the pair still, whatever the later stop owed."""
    _first_sent_moves(pair)
    pair.puts("1", "4", "3", "2", add=("4",))
    pair.stopped_by(lands=True, add=1)
    pair.right()
    # Served as it was before either of the first stop's moves, 4 at its end.
    really, pair.provider.members[:] = list(pair.provider.members), ["t1", "t2", "t3", "t4"]
    sent = len(pair.provider.moves)
    for _ in range(3):
        exited(sync())
        assert len(pair.provider.moves) == sent and pair.held == ["1", "4", "3", "2"]
    pair.provider.members[:] = really
    exited(sync())
    exited(sync())
    _settled_as(pair, "1", "4", "3", "2")


def test_a_row_put_between_that_tidal_no_longer_names_goes_where_the_second_stop_was_taking_it(pair):
    """4 reads with no title since, so only the later stop's own order says its place."""
    _first_sent_moves(pair, move=1)
    pair.puts("1", "4", "3", "2", add=("4",))
    exited(sync())
    pair.stopped_by(lands=True, add=1)
    _listed_unread(pair.monkeypatch, "t4")
    pair.right()
    exited(sync())
    exited(sync())
    assert pair.provider.members == ["t1", "t4", "t3", "t2"] and pair.held == ["1", "4", "3", "2"]


def test_an_order_the_second_stop_read_as_the_persons_is_not_owed_once_tidal_is_back(pair):
    """It finished no stopped order, so the first stop's is the one finished."""
    pair.puts("1", "3", "2", "6", add=("3", "6"))
    pair.stopped_by(lands=True, move=1)
    pair.right()
    half_done = ["t2", "t6", "t3", "t1"]
    for order, readings in ((half_done, 3), (["t6", "t2", "t1", "t3"], 2)):
        pair.provider.members[:] = order
        for _ in range(readings):
            gated(rekordbox="skip", account="skip")
    pair.puts("1", "4", "3", "2", "6", add=("4",))
    pair.stopped_by(lands=True, rekordbox="skip", add=1)
    pair.provider.members[:] = [*half_done, "t4"]
    pair.right()
    exited(sync())
    exited(sync())
    assert pair.held == ["1", "3", "2", "6", "4"]


@pytest.mark.parametrize("side", ("rekordbox", "account"))
def test_a_track_the_second_stop_brought_in_taken_off_since_stays_off(pair, side):
    """It wrote rekordbox itself, so only its own record says it put 6 there."""
    _first_wrote_rekordbox(pair)
    pair.provider.members.append("t6")
    pair.puts("1", "4", "3", "2", "5", add=("4",))
    pair.stopped_by(lands=True, add=1)
    assert "6" in pair.held
    pair.takes_off(side, "6")
    pair.right()
    exited(sync())
    _settled_as(pair, "1", "4", "3", "2", "5")


def test_a_track_the_first_stop_added_stays_where_a_person_moved_it_with_rekordbox_skipped_twice(pair):
    """The second stop alone began with 3 on Tidal, so only its record shows 3 was moved."""
    pair.puts("1", "3", "2", add=("3",))
    pair.stopped_by(lands=True, rekordbox="skip", add=1)
    pair.puts("1", "4", "3", "2", add=("4",))
    pair.stopped_by(lands=True, rekordbox="skip", add=1)
    pair.provider.members[:] = ["t3", "t1", "t2", "t4"]
    pair.right()
    exited(sync())
    exited(sync())
    _settled_as(pair, "3", "1", "2", "4")


def test_the_side_that_led_the_second_stop_leads(pair):
    """The account led the first and rekordbox the second, so 6, put last on Tidal, goes before 7."""
    _first_sent_moves(pair)
    pair.puts("3", "4", "1", "2", "7", add=("4", "7"))
    pair.stopped_by(lands=False, add=1)
    pair.provider.members.append("t6")
    pair.right()
    exited(sync())
    exited(sync())
    _settled_as(pair, "3", "4", "1", "2", "6", "7")


def test_the_second_stop_says_which_it_finishes_and_never_stands_in_its_place(pair):
    _first_wrote_rekordbox(pair)
    pair.puts("1", "4", "3", "2", "5", add=("4",))
    pair.stopped_by(lands=True, rekordbox="skip", add=1)
    first, second = sorted(_kept_orders(), key=lambda step: step[pair_stopped.AT])
    assert pair_stopped.FINISHES not in first and pair_stopped.BESIDE not in first
    assert second[pair_stopped.FINISHES] and second[pair_stopped.BESIDE] is True
    assert second[pair_stopped.TARGET] == ["t1", "t4", "t3", "t2", "t5"]
    assert second[pair_stopped.WRITTEN] is False


# ── the records read together ───────────────────────────────────────────────

NOON = datetime(2026, 12, 1, 12, tzinfo=UTC)


class _Record:
    def __init__(self, run_id: str, minute: int, *, moved: bool = False, **step) -> None:
        at = (NOON + timedelta(minutes=minute)).isoformat()
        kept = {
            "at": at, "start": ["a", "b"], "target": ["b", "a"], "leader": "account",
            "rekordbox": [("1", "row-1")], "written": True, "links": {}, **step,
        }
        self.run_id = run_id
        self.done = {"pair": {"account": at, "ordering": pair_stopped.ordering_step(**kept)}}
        if moved:
            self.done["pair"]["moving"] = pair_stopped.moving_step(at=at, start=["a", "b"], end=["b", "a"])


def _read(*records: _Record):
    found = pair_stopped.stopped_writes(
        records, new="new:", account="account", ordering="ordering", made="made", done="done",
        moving="moving", moved="moved",
    )
    return found["pair"][1] if "pair" in found else None


def test_only_the_order_of_a_later_stop_that_finished_this_one_is_read_beside_it():
    first = _Record("one", 0)
    later = _Record(
        "two", 1, finishes="one", beside=True, written=False, target=["c", "b", "a"],
        leader="rekordbox", start=["b", "a"], rekordbox=[("3", "row-3")],
    )
    for records in ((first, later), (later, first)):
        write = _read(*records)
        assert (write.run_id, write.start, write.target, write.written) == ("one", ("a", "b"), ("b", "a"), True)
        assert write.rekordbox == (("1", "row-1"),) and write.leader == "account"
        owed = pair_stopped.Owed("two", ("b", "a"), ("c", "b", "a"), "rekordbox", (("3", "row-3"),))
        assert write.owed == owed
        for now in (("b", "a"), ("b", "a", "c"), ("a", "b", "c"), ("b", "a", "z", "c", "y")):
            assert write.ordered(now) is write.owed, now
        # c was added last, so before either of the others it was moved there since.
        for now in (("c", "b", "a"), ("b", "c", "a"), ("a", "c", "b")):
            assert write.ordered(now) is write, now


@pytest.mark.parametrize(
    "later",
    (
        {"finishes": "another"},
        {"finishes": "one", "minute": -1},
        {"finishes": "one", "moved": True, "beside": False},
    ),
    ids=("another's", "earlier", "moves-sent"),
)
def test_a_stop_that_owed_nothing_beside_this_one_says_no_order_of_it(later):
    kept = {"minute": 1, "beside": True, "written": False, **later}
    write = _read(_Record("one", 0, moved=not later.get("moved")), _Record("two", **kept))
    assert write.owed is None and write.ordered(("a", "b")) is write
    assert write.run_id == ("two" if later.get("moved") else "one")


def test_a_stop_only_read_beside_another_is_no_write_without_it():
    assert _read(_Record("two", 1, finishes="one", beside=True, written=False)) is None


def test_the_latest_stop_beside_it_says_the_order():
    later = [
        _Record(run, minute, finishes="one", beside=True, written=False, target=[run])
        for run, minute in (("three", 3), ("two", 2))
    ]
    assert _read(_Record("one", 0), *later).owed.target == ("three",)


def test_a_record_an_earlier_version_kept_reads_as_it_did():
    write = _read(_Record("one", 0, moved=True), _Record("two", 1, target=["c", "b", "a"]))
    assert write.run_id == "one" and write.owed is None
