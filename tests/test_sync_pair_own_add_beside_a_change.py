"""R-3040: a track whose own add landed and raised, taken off in rekordbox, stays off where the old list's sync had more to write. D1 applies."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest

from cratekit.core.cause import CratekitError
from cratekit.modules.outbound import pairs, tidal_account
from cratekit.sync import held_plan, pair_cli, pair_plan, pair_read, pair_stopped, pair_write
from tests._sync_builders import exited, failed
from tests.cli_drive import drive
from tests.test_outbound_failed_add_read_back import lost
from tests.test_rebuild import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_rebuild import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_rebuild import cfg as cfg  # noqa: PLC0414
from tests.test_rebuild import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_rebuild import library as library  # noqa: PLC0414
from tests.test_sync_pair import sync as gated
from tests.test_sync_pair_discover import VERB, LivePlaylist, sync
from tests.test_sync_pair_discover import db as db  # noqa: PLC0414
from tests.test_sync_pair_discover import world as world  # noqa: PLC0414
from tests.test_sync_pair_failed_add_request import _in, _settled_as
from tests.test_sync_pair_own_add_taken_off import (
    REKORDBOX,
    SECOND,
    _asked_at,
    _asked_for_3_in,
    _dated,
    _said,
)
from tests.test_sync_pair_two_stops import pair as pair  # noqa: PLC0414

NOON = datetime(2026, 12, 24, 12, tzinfo=UTC)
LANDS = pytest.mark.parametrize("lands", (True, False), ids=("landed", "not-landed"))
#: Each other change that sync has to write, and what both sides hold after it.
CHANGES = {"an-add": "124", "a-removal": "2", "an-order": "21", "an-add-on-tidal": "125"}
BESIDE = pytest.mark.parametrize("change", CHANGES)


def _kept(pair) -> dict:
    return {track: dict(said) for track, said in pair.pair().asked.items()}


def _serves_the_plan(pair, *tracks: str) -> None:
    """Every read the plan and its check make is of this older list, and what the write reads is right."""
    pair.right()
    pair.world.account.served[pair.account_id] = list(tracks)
    pair.monkeypatch.setattr(LivePlaylist, "num_tracks", property(lambda one: len(tracks)))


def _right(pair) -> None:
    pair.world.account.served.clear()
    pair.monkeypatch.setattr(LivePlaylist, "num_tracks", property(lambda one: pair.provider.declared))
    pair.right()


def _synced_beside(pair, change: str, order=("1", "2", "3"), *, lands: bool = True, rekordbox: str = "apply") -> str:
    """The stop, 3 taken off in rekordbox, then a sync served the list from before that add beside ``change``."""
    _asked_for_3_in(pair, order, lands=lands, rekordbox=rekordbox)
    at = _asked_at("3")
    _dated(pair, "3")
    pair.takes_off("rekordbox", "3")
    wanted, old = CHANGES[change], ["t1", "t2"]
    if change == "an-add-on-tidal":
        pair.provider.members.insert(2, "t5")
        old.append("t5")
    elif change == "a-removal":
        pair.takes_off("rekordbox", "1")
    else:
        pair.puts(*wanted, add=("4",) if change == "an-add" else ())
    _serves_the_plan(pair, *old)
    done = exited(sync())
    assert done["data"]["totals"]["pending"] == [] and not _said(done), "the wait was widened"
    assert pair.held == list(wanted)
    assert _kept(pair) == {"t3": pair_stopped.asked_row("3", at.isoformat())}
    return wanted


#: An order owed and another sent in one sync is refused, the test after this one.
@pytest.mark.parametrize(
    ("change", "order"),
    [(one, order) for one in CHANGES for order in ("123", "132") if (one, order) != ("an-order", "132")],
)
@REKORDBOX
def test_the_next_right_list_ends_both_sides_without_it(pair, change, order, rekordbox):
    """The card: that snapshot forgot what the stopped write asked for, and 3 came back in rekordbox."""
    wanted = _synced_beside(pair, change, tuple(order), rekordbox=rekordbox)
    _right(pair)
    exited(sync())
    _settled_as(pair, *wanted)
    assert _kept(pair) == {}


@REKORDBOX
def test_an_order_owed_and_another_sent_from_that_list_is_refused_and_it_still_stays_off(pair, rekordbox):
    """The order is not sent over a playlist holding what the plan did not see, and nothing is recorded."""
    _asked_for_3_in(pair, ("1", "3", "2"), rekordbox=rekordbox)
    _dated(pair, "3")
    pair.takes_off("rekordbox", "3")
    pair.puts("2", "1")
    _serves_the_plan(pair, "t1", "t2")
    failed(sync())
    assert pair.base() == ("t1", "t2") and pair.provider.moves == []
    _right(pair)
    exited(sync())
    _settled_as(pair, "2", "1")


@BESIDE
def test_a_further_old_list_is_waited_over_and_keeps_it(pair, change):
    wanted = _synced_beside(pair, change)
    _serves_the_plan(pair, *(f"t{one}" for one in wanted))
    exited(sync())
    assert pair.held == list(wanted) and list(_kept(pair)) == ["t3"]
    _right(pair)
    exited(sync())
    _settled_as(pair, *wanted)


@pytest.mark.parametrize("off", ("rekordbox", "account"))
@LANDS
def test_a_track_the_stopped_sync_brought_in_stays_off_as_well(pair, off, lands):
    pair.provider.members.insert(0, "t5")
    pair.world.dates["t5"] = datetime.now(UTC) - timedelta(minutes=5)
    _asked_for_3_in(pair, ("1", "2", "3"), lands=lands)
    assert pair.held == ["5", "1", "2", "3"]
    _dated(pair, "3")
    pair.takes_off("rekordbox", "3")
    _serves_the_plan(pair, "t5", "t1", "t2")
    exited(sync())
    assert pair.base() == ("t5", "t1", "t2") and list(_kept(pair)) == ["t3"]
    pair.takes_off(off, "5")
    _right(pair)
    exited(sync())
    _settled_as(pair, "1", "2")


@LANDS
@pytest.mark.parametrize("side", ("rekordbox", "account"))
@pytest.mark.parametrize("edit", ("add", "removal", "order"))
def test_what_a_person_changes_after_that_sync_stands(pair, lands, side, edit):
    _synced_beside(pair, "an-add", lands=lands)
    _right(pair)
    wanted = {"add": "1246", "removal": "24", "order": "421"}[edit]
    if edit == "removal":
        pair.takes_off(side, "1")
    elif side == "rekordbox":
        pair.puts(*wanted, add=("6",) if edit == "add" else ())
    else:
        pair.provider.members[:] = [f"t{one}" for one in (*wanted, *(["3"] if lands else []))]
    _right(pair)
    exited(sync())
    exited(sync())
    _settled_as(pair, *wanted)


@pytest.mark.parametrize("edit", ("removal", "removal-of-3-too", "order"))
@pytest.mark.parametrize("kept", (True, False), ids=("kept-beside", "no-sync-between"))
def test_a_persons_change_on_tidal_under_a_list_from_before_it_stands(pair, edit, kept):
    """That list's sync takes 3 off, and recorded what it read after it, the change no plan had read among it."""
    if kept:
        _synced_beside(pair, "an-add")
    else:
        pair.puts("1", "2", "4", add=("4",))
        exited(sync())
        _asked_for_3_in(pair, ("1", "2", "4", "3"))
        _dated(pair, "3")
        pair.takes_off("rekordbox", "3")
    _right(pair)
    before = list(pair.provider.members)
    if edit == "order":
        pair.provider.members.reverse()
    else:
        pair.takes_off("account", "1")
        if edit == "removal-of-3-too":
            pair.takes_off("account", "3")
    _serves_the_plan(pair, *before)
    exited(sync())
    for _ in range(2):
        _right(pair)
        exited(sync())
    _settled_as(pair, *(("4", "2", "1") if edit == "order" else ("2", "4")))


def test_a_first_track_swapped_under_that_list_with_rekordbox_skipped_is_taken_by_the_next_sync(pair):
    """No snapshot is taken then, and what that sync says it left is what it read last."""
    _synced_beside(pair, "an-add")
    _right(pair)
    before = list(pair.provider.members)
    pair.provider.members[0] = "t6"
    pair.world.dates["t6"] = datetime.now(UTC)
    _serves_the_plan(pair, *before)
    exited(gated(rekordbox="skip"))
    _right(pair)
    exited(sync())
    _settled_as(pair, "6", "2", "4")


def test_a_run_whose_plan_could_not_be_held_takes_it_off_as_well(pair, monkeypatch):
    wanted = _synced_beside(pair, "an-add")
    _right(pair)
    monkeypatch.setattr(pair_cli, "_hold", lambda *_said, **_named: "the disk is full")
    exited(sync())
    assert pair.provider.members == ["t1", "t2", "t4"]
    _settled_as(pair, *wanted)


@pytest.mark.parametrize("placed", ("3124", "1324", "1243"))
@pytest.mark.parametrize("dated", (True, False), ids=("later", "undated"))
@LANDS
def test_one_a_person_adds_on_tidal_since_is_kept_where_they_put_it(pair, placed, dated, lands):
    _synced_beside(pair, "an-add", lands=lands)
    pair.provider.members[:] = [f"t{one}" for one in placed]
    if dated:
        pair.world.dates["t3"] = pair_read.moment(_kept(pair)["t3"]["at"]) + SECOND
    else:
        del pair.world.dates["t3"]
    _right(pair)
    exited(sync())
    _settled_as(pair, *placed)
    assert _kept(pair) == {}


@LANDS
def test_a_row_put_back_in_rekordbox_is_kept_and_what_the_write_said_dropped(pair, lands):
    _synced_beside(pair, "an-add", lands=lands)
    pair.puts("1", "2", "4", "3", add=("3",))
    exited(sync())
    _right(pair)
    exited(sync())
    assert sorted(pair.held) == ["1", "2", "3", "4"] and sorted(pair.provider.members) == ["t1", "t2", "t3", "t4"]
    assert _kept(pair) == {}
    pair.takes_off("account", "3")
    _right(pair)
    exited(sync())
    assert "3" not in pair.held, "taken off on Tidal since, it is a person's removal"


def test_an_add_that_did_not_land_is_kept_for_six_hours_and_no_longer(pair):
    wanted = _synced_beside(pair, "an-add", lands=False)
    _right(pair)
    exited(sync())
    for hours in (3, 5.9):
        _in(pair, hours)
        assert exited(sync())["outcome"] == "no_op"
        assert list(_kept(pair)) == ["t3"]
    _in(pair, 6.1)
    done = exited(sync())
    assert done["outcome"] == "no_op" and not _said(done), "a gate was asked over nothing"
    assert _kept(pair) == {}
    # A PERSON'S FROM THERE ON, though Tidal gives an old date.
    pair.provider.members.append("t3")
    exited(sync())
    _settled_as(pair, *wanted, "3")


def test_one_first_listed_after_those_six_hours_goes_by_its_date(pair):
    """The next day's sync is the first served the right list."""
    wanted = _synced_beside(pair, "an-add")
    _in(pair, 20)
    _right(pair)
    exited(sync())
    _settled_as(pair, *wanted)


def test_one_first_listed_then_at_a_gate_left_unanswered_still_stays_off(pair):
    wanted = _synced_beside(pair, "an-add")
    _in(pair, 7)
    _right(pair)
    code, said = drive(VERB)
    assert code == 10 and said["cause"]["detail"]["gate"]
    exited(sync())
    _settled_as(pair, *wanted)


def test_what_a_later_stop_asked_for_is_read_beside_it(pair):
    _synced_beside(pair, "an-add")
    _right(pair)
    pair.puts("1", "2", "4", "6", add=("6",))
    _serves_the_plan(pair, "t1", "t2", "t4")
    pair.provider.fails(lost, lands=True, add=1)
    failed(sync())
    _right(pair)
    pair.world.dates["t6"] = _asked_at("6")
    pair.takes_off("rekordbox", "6")
    exited(sync())
    _settled_as(pair, "1", "2", "4")


def test_a_removal_goes_on_where_what_the_pair_keeps_cannot_be_written(pair, monkeypatch):
    _synced_beside(pair, "an-add")
    _right(pair)
    pair.puts("1", "2", "4", "6", add=("6",))

    def full(*_said):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(pairs.PairStore, "ask", full)
    exited(sync())
    assert pair.provider.members == ["t1", "t2", "t4", "t6"]


def test_a_removal_that_landed_and_raised_is_known_and_its_old_list_never_written_from(pair):
    wanted = _synced_beside(pair, "an-add")
    _right(pair)
    pair.provider.fails(lost, lands=True, remove=1)
    failed(sync())
    assert pair.provider.members == ["t1", "t2", "t4"]
    _right(pair)
    exited(sync())
    _settled_as(pair, *wanted)


def test_one_taken_off_by_a_request_before_the_one_that_failed_is_known_to_be_off(pair, monkeypatch):
    _synced_beside(pair, "an-add")
    _right(pair)
    pair.takes_off("rekordbox", "4")
    monkeypatch.setattr(tidal_account, "REMOVE_CHUNK", 1)
    pair.provider.fails(lost, lands=False, remove=2)
    failed(sync())
    assert pair.provider.members == ["t1", "t2", "t4"], "3 came off, and 4 did not"
    assert _kept(pair)["t3"][pair_stopped.OFF], "a list from before it came off would be written from"


def test_one_taken_off_beside_an_add_that_then_failed_is_known_to_be_off(pair):
    _synced_beside(pair, "an-add")
    _right(pair)
    pair.puts("1", "2", "4", "6", add=("6",))
    pair.provider.fails(lost, lands=False, add=1)
    failed(sync())
    assert pair.provider.members == ["t1", "t2", "t4"]
    assert _kept(pair)["t3"][pair_stopped.OFF], "a list from before it came off would be written from"


def test_a_row_put_back_and_taken_out_by_a_sync_itself_is_no_persons_removal(pair):
    """Served the list from before all three adds, a sync read 3 as taken off on Tidal. Nobody took it off."""
    _synced_beside(pair, "an-add")
    _right(pair)
    pair.puts("1", "3", "6", "2", "4", add=("3", "6"))
    pair.stopped_by(lands=True, add=1)
    pair.puts("5", "1", "3", "6", "2", "4", add=("5",))
    _serves_the_plan(pair, "t1", "t2", "t4")
    pair.stopped_by(lands=True, add=1)
    assert "3" not in pair.held and "t3" in pair.provider.members and _kept(pair) == {}
    _right(pair)
    exited(sync())
    exited(sync())
    assert "3" in pair.held and "t3" in pair.provider.members


def test_a_list_with_a_track_left_out_lets_go_of_nothing(pair):
    """The one it leaves out may be 3."""
    _synced_beside(pair, "an-add")
    _in(pair, 6.1)
    _serves_the_plan(pair, "t1", "t2", "t4")
    pair.monkeypatch.setattr(LivePlaylist, "num_tracks", property(lambda one: 4))
    done = exited(sync())
    assert "withheld" in json.dumps(done) and list(_kept(pair)) == ["t3"]
    _right(pair)
    exited(sync())
    _settled_as(pair, "1", "2", "4")


# ── what the pair keeps ──────────────────────────────────────────────────────

SAID = pair_stopped.asked_row("3", NOON.isoformat())


@pytest.fixture
def store(cfg) -> pairs.PairStore:
    store = pairs.PairStore(cfg)
    store.mark("mine", "900", name="GIG READY Opener")
    return store


def test_each_snapshot_replaces_it_and_nothing_else_does(store):
    member = [pairs.Membership("1", "r1")]
    store.record("mine", account=["t1"], rekordbox=member, asked={"t3": SAID})
    assert store.get("mine").asked == {"t3": SAID}
    store.record("mine", links={"t1": "1"})
    store.leave("mine", ["t1"], at=NOON.isoformat())
    assert store.get("mine").asked == {"t3": SAID}
    store.record("mine", account=["t1"], rekordbox=member)
    assert store.get("mine").asked == {} and "asked" not in store.get("mine").to_json()


@pytest.mark.parametrize("asked", (["t3"], {"t3": "3"}, {"": SAID}, {"t3": {"row": 3}}, {"t3": {"row": ""}}))
def test_one_that_does_not_read_is_refused(store, asked):
    store.record("mine", account=["t1"], rekordbox=[])
    document = json.loads(store.path.read_text())
    document["pairs"]["mine"]["asked"] = asked
    store.path.write_text(json.dumps(document))
    with pytest.raises(CratekitError, match="what a write asked for"):
        store.get("mine")


def test_it_is_read_with_its_row_and_moment_and_one_that_does_not_read_is_left(store):
    store.record("mine", account=["t1"], rekordbox=[], asked={"t3": SAID, "t8": {"row": "8", "at": "never"}})
    assert pair_read.asked_rows((), "mine", store.get("mine")) == (pair_stopped.Asked("t3", "3", NOON),)
    assert pair_read.asked_rows((), "", store.get("mine")) == ()


def test_only_the_one_six_hours_past_and_not_listed_is_let_go(store):
    now = datetime.now(UTC)
    old, late = (pair_stopped.asked_row(row, (now - timedelta(hours=hours)).isoformat()) for row, hours in (("3", 7), ("4", 1)))
    store.record("mine", account=["t1"], rekordbox=[], asked={"t3": old, "t4": late, "t6": old})
    reader = SimpleNamespace(ask=store.ask)
    pair_plan._let_go_asked(reader, "mine", store.get("mine"), frozenset({"t1", "t6"}))
    assert store.get("mine").asked == {"t4": late, "t6": old}


def test_the_latest_write_that_asked_for_one_is_what_is_kept():
    late = pair_stopped.Asked("t3", "31", NOON + SECOND)
    asked = (late, pair_stopped.Asked("t3", "3", NOON), pair_stopped.Asked("t4", "4", NOON))
    assert pair_stopped.kept_beside(asked, ("t3",)) == {
        "t3": pair_stopped.asked_row("31", (NOON + SECOND).isoformat())
    }


def test_what_a_sync_does_itself_is_said_of_it_too(store, cfg):
    kept = {"t3": SAID, "t4": pair_stopped.asked_row("4", NOON.isoformat())}
    store.record("mine", account=["t1"], rekordbox=[], asked=kept)
    pair_write._say_taken_off("mine", ("t3",), cfg)
    assert pair_stopped.known_off(pair_read.asked_rows((), "mine", store.get("mine"))) == {"t3"}
    pair_write._forget_asked("mine", ("4",), cfg)
    assert list(store.get("mine").asked) == ["t3"]
    assert held_plan.carried() == ([], [])
