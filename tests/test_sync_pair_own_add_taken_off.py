"""R-3026: a track whose own add landed and raised, taken off in rekordbox since, stays off both sides. D1 applies."""

from __future__ import annotations

import sqlite3
from contextlib import closing
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest

from cratekit.modules.outbound import tidal_account
from cratekit.sync import (
    held_plan,
    pair_check,
    pair_merge,
    pair_plan,
    pair_read,
    pair_stopped,
    pair_write,
)
from cratekit.sync.pair_model import STEP_ASKED_ROWS
from tests._sync_builders import exited, failed
from tests.test_outbound_failed_add_read_back import lost
from tests.test_rebuild import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_rebuild import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_rebuild import cfg as cfg  # noqa: PLC0414
from tests.test_rebuild import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_rebuild import library as library  # noqa: PLC0414
from tests.test_sync_pair import sync as gated
from tests.test_sync_pair_discover import LivePlaylist, sync
from tests.test_sync_pair_discover import db as db  # noqa: PLC0414
from tests.test_sync_pair_discover import world as world  # noqa: PLC0414
from tests.test_sync_pair_failed_add_request import WAYS, _settled_as
from tests.test_sync_pair_two_stops import _first_wrote_rekordbox
from tests.test_sync_pair_two_stops import pair as pair  # noqa: PLC0414

SECOND = timedelta(seconds=1)
REKORDBOX = pytest.mark.parametrize("rekordbox", ("apply", "skip"))


def _asked_at(row: str) -> datetime:
    """When the latest write that asked for ``row``'s track, and never knew it landed, said so."""
    records, problems = held_plan.carried()
    assert not problems
    kept = [steps[STEP_ASKED_ROWS] for one in records for steps in one.done.values() if STEP_ASKED_ROWS in steps]
    said = [rows[f"t{row}"] for rows in kept if f"t{row}" in rows]
    assert said and {one[pair_stopped.ROW] for one in said} == {row}
    return max(datetime.fromisoformat(one[pair_stopped.AT]) for one in said)


def _dated(pair, row: str, after: timedelta = timedelta(0)) -> None:
    """Tidal dates ``row``'s track this long after the write that asked for it learned no more."""
    pair.world.dates[f"t{row}"] = _asked_at(row) + after


def _asked_for_3(pair, *, lands: bool = True, rekordbox: str = "apply") -> str:
    """The card's stop: 1, 3, 2 made in rekordbox with 3 newly added, its add raised."""
    pair.puts("1", "3", "2", add=("3",))
    run_id = pair.stopped_by(lands=lands, rekordbox=rekordbox, add=1)
    assert pair.provider.members == ["t1", "t2", *(["t3"] if lands else [])]
    return run_id


@REKORDBOX
@pytest.mark.parametrize("before", (timedelta(0), SECOND), ids=("same-moment", "earlier"))
def test_a_track_whose_own_add_landed_and_raised_taken_off_since_stays_off(pair, rekordbox, before):
    """The card: it read as added on Tidal by a person, and both sides ended 1, 3, 2."""
    _asked_for_3(pair, rekordbox=rekordbox)
    _dated(pair, "3", -before)
    pair.takes_off("rekordbox", "3")
    pair.right()
    exited(sync())
    _settled_as(pair, "1", "2")


@pytest.mark.parametrize("dated", ("later", "never"))
def test_a_track_tidal_dates_after_that_write_or_not_at_all_is_kept(pair, dated):
    """A person may have put it there."""
    _asked_for_3(pair)
    if dated == "later":
        _dated(pair, "3", SECOND)
    pair.takes_off("rekordbox", "3")
    pair.right()
    exited(sync())
    assert sorted(pair.held) == ["1", "2", "3"] and sorted(pair.provider.members) == ["t1", "t2", "t3"]


@REKORDBOX
def test_an_add_that_did_not_land_stays_off_at_once(pair, rekordbox):
    _asked_for_3(pair, lands=False, rekordbox=rekordbox)
    pair.takes_off("rekordbox", "3")
    pair.right()
    exited(sync())
    _settled_as(pair, "1", "2")


@REKORDBOX
def test_a_track_still_in_rekordbox_or_put_back_there_is_kept(pair, rekordbox):
    _asked_for_3(pair, rekordbox=rekordbox)
    _dated(pair, "3")
    pair.takes_off("rekordbox", "3")
    pair.puts("1", "3", "2", add=("3",))
    exited(sync())
    _settled_as(pair, "1", "3", "2")


@REKORDBOX
def test_a_track_a_second_stop_asked_for_over_an_earlier_one_stays_off(pair, rekordbox):
    """Its row and its time are the second stop's own, the first never having held it."""
    _first_wrote_rekordbox(pair)
    pair.puts("1", "4", "3", "2", "5", add=("4",))
    pair.stopped_by(lands=True, rekordbox=rekordbox, add=1)
    _dated(pair, "4")
    pair.takes_off("rekordbox", "4")
    pair.right()
    exited(sync())
    _settled_as(pair, "1", "3", "2", "5")


@REKORDBOX
def test_a_track_dated_after_the_second_stop_that_asked_for_it_is_kept(pair, rekordbox):
    _first_wrote_rekordbox(pair)
    pair.puts("1", "4", "3", "2", "5", add=("4",))
    pair.stopped_by(lands=True, rekordbox=rekordbox, add=1)
    _dated(pair, "4", SECOND)
    pair.takes_off("rekordbox", "4")
    pair.right()
    exited(sync())
    exited(sync())
    assert "4" in pair.held and "t4" in pair.provider.members


@pytest.mark.parametrize("row", ("3", "4", "6"))
def test_each_of_three_stops_answers_for_what_it_asked_for(pair, row):
    _first_wrote_rekordbox(pair)
    pair.puts("1", "4", "3", "2", "5", add=("4",))
    pair.stopped_by(lands=True, rekordbox="skip", add=1)
    pair.puts("1", "4", "6", "3", "2", "5", add=("6",))
    pair.stopped_by(lands=True, rekordbox="skip", add=1)
    _dated(pair, row)
    pair.takes_off("rekordbox", row)
    pair.right()
    exited(sync())
    _settled_as(pair, *(one for one in ("1", "4", "6", "3", "2", "5") if one != row))


def test_a_track_put_on_tidal_by_a_person_beside_the_stopped_write_is_kept(pair):
    """Dated before it, but never one that write asked for."""
    pair.puts("1", "3", "2", add=("3",))
    pair.stopped_by(lands=False, rekordbox="skip", add=1)
    pair.provider.members.append("t5")
    pair.world.dates["t5"] = _asked_at("3") - SECOND
    pair.right()
    exited(sync())
    assert "5" in pair.held and "t5" in pair.provider.members


def test_a_person_who_moved_the_rest_on_tidal_since_leads_and_it_still_stays_off(pair):
    _asked_for_3(pair)
    _dated(pair, "3")
    pair.takes_off("rekordbox", "3")
    pair.provider.members[:] = ["t2", "t1", "t3"]
    pair.right()
    exited(sync())
    exited(sync())
    _settled_as(pair, "2", "1")


def test_with_tidal_skipped_it_is_asked_off_again_by_the_next_sync(pair):
    _asked_for_3(pair)
    _dated(pair, "3")
    pair.takes_off("rekordbox", "3")
    pair.right()
    gated(account="skip")
    assert pair.held == ["1", "2"] and "t3" in pair.provider.members
    exited(sync())
    _settled_as(pair, "1", "2")


@REKORDBOX
@pytest.mark.parametrize("lands", (True, False), ids=("landed", "not-landed"))
def test_a_track_added_last_with_no_order_owed_stays_off_too(pair, rekordbox, lands):
    """That write keeps no order, only what it asked for."""
    pair.puts("1", "2", "3", add=("3",))
    pair.stopped_by(lands=lands, rekordbox=rekordbox, add=1)
    _dated(pair, "3")
    pair.takes_off("rekordbox", "3")
    pair.right()
    exited(sync())
    _settled_as(pair, "1", "2")


@pytest.mark.parametrize("order", (("1", "3", "2"), ("1", "2", "3")), ids=("order-owed", "no-order"))
def test_a_track_whose_add_was_answered_and_left_not_known_stays_off(pair, order):
    """No failure stopped that write, which leaves the pair pending (R-2941)."""
    pair.puts(*order, add=("3",))
    pair.provider.stale, pair.provider.unsaid = True, {"t3"}
    exited(sync())
    assert "t3" in pair.provider.members and pair.base() == ("t1", "t2")
    _dated(pair, "3")
    pair.takes_off("rekordbox", "3")
    pair.right()
    exited(sync())
    _settled_as(pair, "1", "2")


def test_a_second_request_that_failed_answers_for_its_own_track(pair, monkeypatch):
    """3 is known to have landed and 4 is not."""
    monkeypatch.setattr(tidal_account, "ADD_CHUNK", 1)
    pair.puts("1", "2", "3", "4", add=("3", "4"))
    pair.stopped_by(lands=True, add=2)
    assert pair.provider.members == ["t1", "t2", "t3", "t4"]
    _dated(pair, "4")
    pair.takes_off("rekordbox", "4")
    pair.right()
    exited(sync())
    _settled_as(pair, "1", "2", "3")


def test_a_continue_of_that_write_stops_as_moved_and_the_next_sync_takes_it_off(pair):
    run_id = _asked_for_3(pair)
    _dated(pair, "3")
    pair.takes_off("rekordbox", "3")
    pair.right()
    assert failed(pair.again("continued", run_id))["cause"]["reason"] == "decision-stale"
    assert pair.held == ["1", "2"] and pair.provider.members == ["t1", "t2", "t3"]
    exited(sync())
    _settled_as(pair, "1", "2")


def test_a_row_whose_code_reads_no_more_is_still_held_and_takes_nothing_off(pair):
    """It is no match of its track any more, and is still in the playlist."""
    _asked_for_3(pair)
    _dated(pair, "3")
    with closing(sqlite3.connect(pair.world.cfg.library.db_path)) as conn, conn:
        conn.execute("UPDATE djmdContent SET ISRC = '' WHERE ID = '3'")
    pair.right()
    exited(sync())
    assert "3" in pair.held and "t3" in pair.provider.members


def test_a_track_put_back_on_tidal_after_a_whole_sync_is_a_persons(pair):
    """That sync's snapshot ends what the stopped write said, whatever the date reads."""
    _asked_for_3(pair)
    _dated(pair, "3")
    pair.takes_off("rekordbox", "3")
    pair.right()
    exited(sync())
    _settled_as(pair, "1", "2")
    pair.provider.members.append("t3")
    exited(sync())
    _settled_as(pair, "1", "2", "3")


def test_what_an_earlier_command_of_the_run_asked_for_is_not_forgotten(pair, monkeypatch):
    """The continue finds 3 there and stops at 4, so each command knew only its own."""
    monkeypatch.setattr(tidal_account, "ADD_CHUNK", 1)
    pair.puts("1", "2", "3", "4", "5", add=("3", "4", "5"))
    run_id = pair.stopped_by(lands=True, add=1)
    _dated(pair, "3")
    pair.right()
    pair.provider.fails(lost, lands=True, add=1)
    failed(pair.again("continued", run_id))
    assert pair.provider.members == ["t1", "t2", "t3", "t4"]
    _dated(pair, "4")
    pair.takes_off("rekordbox", "3")
    pair.takes_off("rekordbox", "4")
    pair.right()
    exited(sync())
    _settled_as(pair, "1", "2", "5")


@REKORDBOX
@pytest.mark.parametrize("answered", (True, False), ids=("answered", "raised"))
def test_a_playlist_whose_one_track_it_was_is_not_read_as_an_old_list(pair, rekordbox, answered):
    """The check before the write read it as a track that write took off, and refused every pair for six hours."""
    pair.takes_off("rekordbox", "2")
    exited(sync())
    pair.takes_off("rekordbox", "1")
    pair.puts("3", add=("3",))
    if answered:
        pair.provider.stale, pair.provider.unsaid = True, {"t3"}
        exited(gated(rekordbox=rekordbox))
    else:
        pair.stopped_by(lands=True, rekordbox=rekordbox, add=1)
    assert pair.provider.members == ["t3"] and pair.pair().left == ()
    _dated(pair, "3")
    pair.takes_off("rekordbox", "3")
    pair.right()
    pair.provider.unsaid = set()
    pair.puts("4", add=("4",))
    exited(sync())
    _settled_as(pair, "4")


def _its_own_add_taken_off_again(pair) -> str:
    """Swapped for 3, whose add landed and raised, then for 4, whose add did not land: the second run."""
    pair.takes_off("rekordbox", "2")
    exited(sync())
    pair.takes_off("rekordbox", "1")
    pair.puts("3", add=("3",))
    pair.stopped_by(lands=True, add=1)
    _dated(pair, "3")
    pair.takes_off("rekordbox", "3")
    pair.puts("4", add=("4",))
    run_id = pair.stopped_by(lands=False, add=1)
    assert pair.provider.members == []
    return run_id


@WAYS
def test_a_list_from_before_it_came_off_is_never_written_from(pair, way):
    """3 is known to be off, so a list of it alone is old, and what a person put there since is kept."""
    run_id = _its_own_add_taken_off_again(pair)
    pair.provider.members.append("t9")
    pair.serves("t3")
    code, envelope = pair.again(way, run_id)
    assert pair.provider.members == ["t9"]
    # Afresh the plan leaves that pair out and goes on. A continue holds the old plan, so it stops.
    left_out = [one for one in envelope["warnings"] if one["code"] == "sync-pair-left-out"]
    assert (code, len(left_out)) == ((0, 1) if way == "afresh" else (11, 0))


def test_one_a_person_put_back_before_a_continue_is_not_taken_off_by_it(pair):
    run_id = _its_own_add_taken_off_again(pair)
    pair.provider.members.append("t3")
    pair.world.dates["t3"] = datetime.now(UTC)
    pair.right()
    failed(pair.again("continued", run_id))
    assert pair.provider.members == ["t3"]


def test_a_row_a_sync_took_out_itself_is_no_persons_removal(pair, monkeypatch):
    """Served the list from before both adds, it read 3 as taken off on Tidal. Nobody took it off."""
    _asked_for_3(pair)
    _dated(pair, "3")
    pair.puts("1", "4", "3", "2", add=("4",))
    pair.stopped_by(lands=True, add=1)
    pair.puts("5", "1", "4", "3", "2", add=("5",))
    old, served = ["t1", "t2"], pair.world.account.served
    served[pair.account_id] = old
    declared = property(lambda one: len(old) if served else pair.provider.declared)
    monkeypatch.setattr(LivePlaylist, "num_tracks", declared)
    pair.stopped_by(lands=True, add=1)
    assert "3" not in pair.held and "t3" in pair.provider.members
    served.clear()
    pair.right()
    exited(sync())
    exited(sync())
    assert "3" in pair.held and "t3" in pair.provider.members


# ── the rule, and the records it reads ──────────────────────────────────────

NOON = datetime(2026, 12, 1, 12, tzinfo=UTC)


def _gone(**over) -> frozenset[str]:
    said = {
        "asked": (pair_stopped.Asked("t3", "3", NOON),), "rows": frozenset({"1"}),
        "holding": frozenset({"k1"}), "listed": ("t1", "t3"), "dates": {"t3": NOON.isoformat()},
        "alias": lambda one: {"t1": "k1", "t3": "k3", "t33": "k3"}[one], **over,
    }
    return pair_plan._own_adds_taken_off(said.pop("asked"), **said)


def test_the_writes_own_track_is_read_as_taken_off():
    assert _gone() == {"k3"}
    earlier = pair_stopped.Asked("t3", "3", NOON - SECOND)
    assert _gone(asked=(earlier, pair_stopped.Asked("t3", "3", NOON))) == {"k3"}


@pytest.mark.parametrize(
    "over",
    (
        {"asked": ()},
        {"rows": frozenset({"1", "3"})},
        {"holding": frozenset({"k1", "k3"})},
        {"listed": ("t1",)},
        {"dates": {}},
        {"dates": {"t3": (NOON + SECOND).isoformat()}},
        {"listed": ("t1", "t3", "t33")},
        {
            "listed": ("t1", "t3", "t33"),
            "dates": {"t3": NOON.isoformat(), "t33": (NOON + SECOND).isoformat()},
        },
    ),
    ids=(
        "never-asked", "row-there", "track-there", "off-tidal", "no-date", "later",
        "release-undated", "release-later",
    ),
)
def test_anything_less_than_certain_takes_nothing_off(over):
    assert _gone(**over) == frozenset()


def _recorded(said, *, since=lambda at: True) -> tuple[pair_stopped.Asked, ...]:
    class Record:
        done = {"mine": {"rows": said}, "other": {"rows": {"t9": pair_stopped.asked_row("9", NOON.isoformat())}}}

    return pair_stopped.asked_rows(
        [Record()], account_id="mine", since=since, new="new:", made="made", asked="rows"
    )


def test_a_record_is_read_for_its_own_pair_and_since_its_snapshot():
    said = {"t3": pair_stopped.asked_row("3", NOON.isoformat())}
    assert _recorded(said) == (pair_stopped.Asked("t3", "3", NOON),)
    assert _recorded(said, since=lambda at: at > NOON) == ()


@pytest.mark.parametrize(
    "said",
    (None, ["t3"], {"t3": NOON.isoformat()}, {"t3": {"row": "3"}}, {"t3": {"row": "3", "at": "noon"}},
     {"t3": {"row": 3, "at": NOON.isoformat()}}, {"t3": {"row": "", "at": NOON.isoformat()}}),
)
def test_a_record_that_does_not_read_says_nothing(said):
    assert _recorded(said) == ()


def test_the_merge_takes_off_what_it_is_told_was_and_a_first_sync_nothing():
    account, rekordbox = pair_merge.Side(("a", "c", "b")), pair_merge.Side(("a", "b"))
    base = pair_merge.Base(("a", "b"), ("a", "b"))
    merged = pair_merge.merge(base, account, rekordbox, taken_off=frozenset({"c"}))
    assert (merged.order, merged.remove_account, merged.add_rekordbox) == (("a", "b"), ("c",), ())
    assert merged.calls == () and merged.leader == pair_merge.merge(base, account, rekordbox).leader
    first = pair_merge.merge(None, account, rekordbox, taken_off=frozenset({"c"}))
    assert first.remove_account == () and first.add_rekordbox == ("c",)


@pytest.mark.parametrize(
    ("held", "read"),
    (
        ({"marked": "", "synced": ""}, True),
        ({"marked": "", "synced": (NOON - SECOND).isoformat()}, True),
        ({"marked": "", "synced": NOON.isoformat()}, False),
        ({"marked": (NOON + SECOND).isoformat(), "synced": ""}, False),
    ),
    ids=("never-synced", "synced-before", "synced-since", "marked-since"),
)
def test_a_pair_synced_or_marked_again_since_is_told_nothing_of_it(held, read):
    class Record:
        done = {"mine": {STEP_ASKED_ROWS: {"t3": pair_stopped.asked_row("3", NOON.isoformat())}}}

    reader = SimpleNamespace(carried=(Record(),))
    found = pair_read._Reader.asked_rows(reader, "mine", SimpleNamespace(**held))
    assert found == ((pair_stopped.Asked("t3", "3", NOON),) if read else ())
    assert pair_read._Reader.asked_rows(reader, "mine", None) == ()


def test_only_the_rows_a_sync_takes_out_of_that_playlist_are_forgotten(cfg):
    at = NOON.isoformat()
    asked = {"t3": pair_stopped.asked_row("3", at), "t4": pair_stopped.asked_row("4", at)}
    steps = {"account": at, STEP_ASKED_ROWS: asked}
    for run_id, key in (("run-1", "mine"), ("run-2", "mine"), ("run-1", "other")):
        held_plan.carry(held_plan.Steps(run_id, "d1", {key: steps}), key)

    def kept() -> dict:
        return {
            (one.run_id, key): sorted(said[STEP_ASKED_ROWS])
            for one in held_plan.carried()[0]
            for key, said in one.done.items()
        }

    before = kept()
    pair_write._forget_asked("mine", ())
    pair_write._forget_asked("mine", ("9",))
    assert kept() == before
    pair_write._forget_asked("mine", ("3", "9"))
    assert kept() == {("run-1", "mine"): ["t4"], ("run-2", "mine"): ["t4"], ("run-1", "other"): ["t3", "t4"]}
    (one, *_rest) = [said for one in held_plan.carried()[0] for said in one.done.values()]
    assert one["account"] == at, "what else the write kept is lost"


def test_a_track_known_to_be_off_is_one_nothing_asked_for_since():
    on = pair_stopped.Asked("t3", "3", NOON)
    off = pair_stopped.Asked("t3", "3", NOON, NOON + SECOND)
    again = pair_stopped.Asked("t3", "3", NOON + 2 * SECOND)
    assert pair_stopped.known_off((on,)) == frozenset() == pair_stopped.known_off(())
    assert pair_stopped.known_off((off, pair_stopped.Asked("t4", "4", NOON))) == {"t3"}
    assert pair_stopped.known_off((off, again)) == pair_stopped.known_off((again, off)) == frozenset()


def test_a_list_is_read_again_from_the_track_no_right_one_holds_and_not_from_the_writes_own(cfg):
    """3 is the write's own add and may stand there, so what tells the list old is 2, which that write took off."""
    one = SimpleNamespace(
        account_adds=(), account_removes=("t2", "t3"), own_adds_off=("t3",), unread=(),
        target=SimpleNamespace(account_id="mine"),
    )
    held = SimpleNamespace(
        left=("t1", "t4"), left_at=datetime.now(UTC).isoformat(), account=None, synced="", marked="",
    )
    nothing = SimpleNamespace(get=lambda step: None, carried=lambda step: None)
    there = pair_check._left_there(one, nothing, held)
    assert there.off == {"t2"}
    assert there.doubt(["t1", "t3", "t4"]) is None is there.doubt(["t1", "t4"])
    assert there.doubt(["t1", "t3", "t2"]) == 2


def test_a_removal_is_said_of_its_own_track_and_kept_beside_what_the_write_kept(cfg):
    at = NOON.isoformat()
    asked = {"t3": pair_stopped.asked_row("3", at), "t4": pair_stopped.asked_row("4", at)}
    for key in ("mine", "other"):
        held_plan.carry(held_plan.Steps("run-1", "d1", {key: {"account": at, STEP_ASKED_ROWS: asked}}), key)
    pair_write._say_taken_off("mine", ("t3",))
    never = SimpleNamespace(marked="", synced="")
    records, _problems = held_plan.carried()
    mine = pair_read.asked_rows(records, "mine", never)
    assert {one.track: one.off is not None for one in mine} == {"t3": True, "t4": False}
    assert {(one.row, one.at) for one in mine} == {("3", NOON), ("4", NOON)}
    assert pair_stopped.known_off(pair_read.asked_rows(records, "other", never)) == frozenset()
