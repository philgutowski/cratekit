"""R-3072, R-3099, R-3150, R-3151: a track Tidal withdrew that is back last with no title moves no row while nothing else moved. D1 applies."""

from __future__ import annotations

import json

import pytest

from cratekit.core.cause import CratekitError
from cratekit.modules.outbound import pairs
from cratekit.sync import pair_plan, pair_screen
from tests._sync_builders import exited
from tests.cli_drive import drive
from tests.test_rebuild import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_rebuild import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_rebuild import cfg as cfg  # noqa: PLC0414
from tests.test_rebuild import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_rebuild import library as library  # noqa: PLC0414
from tests.test_sync_pair_discover import db as db  # noqa: PLC0414
from tests.test_sync_pair_discover import isrc, sync
from tests.test_sync_pair_discover import world as world  # noqa: PLC0414
from tests.test_sync_pair_failed_add_request import _settled_as
from tests.test_sync_pair_order_since import (
    _on_tidal,
    _served_short,
    _served_whole,
    _skipping,
    _stops_before_a_move,
)
from tests.test_sync_pair_order_since import four as four  # noqa: PLC0414
from tests.test_sync_pair_two_stops import Twice
from tests.test_sync_pair_two_stops import pair as pair  # noqa: PLC0414
from tests.test_sync_pair_unread_first import _replaced, _swapped
from tests.test_sync_pair_unread_place import _approved_after, _gate, _reads


def _withdrawn(pair: Twice, *rows: str) -> None:
    """The service withdraws these, and a sync keeps their rows, the record holding them last."""
    pair.right()
    for row in rows:
        pair.world.account.withdrawn.add(f"t{row}")
        pair.provider.members.remove(f"t{row}")
    exited(sync())
    assert pair.held == ["1", "2", "3", "4"]
    assert list(pair.base())[-len(rows):] == [f"t{row}" for row in rows]


def _back(pair: Twice, tidal: str, *unread: str) -> None:
    """Tidal lists this now, the tracks of ``unread`` with no title or artist."""
    pair.right()
    pair.world.account.withdrawn.clear()
    pair.provider.members[:] = [f"t{one}" for one in tidal]
    _reads(pair, *unread)


def _ends(pair: Twice, rekordbox: str, tidal: str) -> None:
    """Rekordbox in this order and Tidal left as it was, then both in rekordbox's once every track reads."""
    for _ in range(2):
        exited(sync())
        assert "".join(pair.held) == rekordbox
        assert pair.provider.members == [f"t{one}" for one in tidal]
    _reads(pair)
    exited(sync())
    _settled_as(pair, *rekordbox)


def _said(pair: Twice) -> tuple[str, ...]:
    """The tracks the record says nobody placed since they came back."""
    return pair.pair().returned


def _stays(pair: Twice, rekordbox: str, tidal: str) -> None:
    exited(sync())
    assert "".join(pair.held) == rekordbox and pair.provider.members == [f"t{one}" for one in tidal]


@pytest.mark.parametrize("gone", ("3", "1", "2"))
def test_one_back_last_moves_no_row(four, gone):
    """The first is the card's: rekordbox was left at 1, 2, 4, 3."""
    _withdrawn(four, gone)
    tidal = "1234".replace(gone, "") + gone
    _back(four, tidal, gone)
    assert "where the account lists it" not in _gate(four)
    _ends(four, "1234", tidal)


@pytest.mark.parametrize(
    ("gone", "tidal", "ends"),
    (
        ("3", "51243", "51234"),
        ("1", "52341", "51234"),
        ("3", "12543", "12534"),
        ("3", "12453", "12345"),
        ("3", "12435", "12345"),
        ("4", "12354", "12354"),
        ("4", "12345", "12345"),
    ),
)
def test_a_track_new_on_tidal_beside_one_back_last_keeps_its_place(four, gone, tidal, ends):
    """The first two are the card's: 5, put first on Tidal, is first on both sides."""
    _withdrawn(four, gone)
    _back(four, tidal, gone)
    _ends(four, ends, tidal)


@pytest.mark.parametrize(
    ("gone", "tidal", "ends"),
    (("12", "3412", "1234"), ("12", "53412", "51234"), ("23", "1423", "1234"), ("1", "562341", "561234")),
)
def test_more_than_one_of_them_or_beside_them(four, gone, tidal, ends):
    _withdrawn(four, *gone)
    _back(four, tidal, *gone)
    _ends(four, ends, tidal)


def test_the_record_says_several_of_them_in_rekordboxs_order(four):
    """Never in the order a set gives them, which changes from run to run."""
    _withdrawn(four, "1", "2", "3")
    _back(four, "4123", "1", "2", "3")
    exited(sync())
    assert four.held == ["1", "2", "3", "4"]
    assert _said(four) == ("t1", "t2", "t3")


def test_two_back_last_the_other_way_about_go_where_tidal_lists_them(four):
    _withdrawn(four, "2", "3")
    _back(four, "1432", "2", "3")
    exited(sync())
    _settled_as(four, *"1432")


def test_one_back_last_while_another_is_still_withdrawn_moves_no_row(four):
    _withdrawn(four, "2", "3")
    _back(four, "143", "3")
    four.world.account.withdrawn.add("t2")
    exited(sync())
    assert four.held == ["1", "2", "3", "4"]


@pytest.mark.parametrize(
    "tidal", ("3124", "1324", "2143", "4123"), ids=("first", "second", "last-others-moved", "last-one-moved")
)
def test_one_back_elsewhere_or_beside_a_move_goes_where_tidal_lists_it(four, tidal):
    _withdrawn(four, "3")
    _back(four, tidal, "3")
    exited(sync())
    _settled_as(four, *tidal)
    _reads(four)
    exited(sync())
    _settled_as(four, *tidal)


def test_a_new_release_of_one_back_last_moves_no_row_as_before(four):
    _withdrawn(four, "3")
    four.world.codes["t3r"] = isrc("3")
    _back(four, "124", "3r")
    four.provider.members.append("t3r")
    exited(sync())
    assert four.held == ["1", "2", "3", "4"]


@pytest.mark.parametrize("skipped", ("rekordbox", "account"))
@pytest.mark.parametrize("gone, tidal, ends", (("3", "1243", "1234"), ("1", "52341", "51234")))
def test_a_side_skipped_first_moves_no_row_either(four, gone, tidal, ends, skipped):
    _withdrawn(four, gone)
    _back(four, tidal, gone)
    _skipping(skipped)
    _ends(four, ends, tidal)


def test_one_back_last_after_a_sync_that_gave_tidal_rekordboxs_order_moves_no_row(four):
    """That order, never in the snapshot, is the one the rest stands in."""
    _withdrawn(four, "3")
    four.puts("2", "1", "3", "4")
    _skipping("rekordbox")
    assert four.provider.members == ["t2", "t1", "t4"]
    _back(four, "2143", "3")
    _ends(four, "2134", "2143")


@pytest.mark.parametrize("skipped", ("rekordbox", "account"))
def test_one_back_last_after_a_skipped_sync_of_an_order_made_on_tidal_goes_last(four, skipped):
    """Tidal's order leads there still, as it does where the track reads."""
    _withdrawn(four, "3")
    four.provider.members[:] = ["t2", "t1", "t4"]
    _skipping(skipped)
    _back(four, "2143", "3")
    exited(sync())
    _settled_as(four, *"2143")


def test_one_back_last_beside_an_order_a_skipped_sync_saw_and_undone_since_goes_last(four):
    _withdrawn(four, "3")
    four.provider.members[:] = ["t2", "t1", "t4"]
    _skipping("rekordbox")
    _back(four, "1243", "3")
    exited(sync())
    _settled_as(four, *"1243")


def test_one_a_skipped_sync_saw_elsewhere_and_put_last_since_goes_last(four):
    _withdrawn(four, "3")
    _back(four, "1324", "3")
    _skipping("rekordbox")
    _back(four, "1243", "3")
    exited(sync())
    _settled_as(four, *"1243")


def test_one_a_skipped_sync_says_was_moved_goes_last(four):
    """It read while elsewhere, and a second skipped sync saw it last, unread."""
    _withdrawn(four, "3")
    _back(four, "1324")
    _skipping("rekordbox")
    _back(four, "1243", "3")
    _skipping("rekordbox")
    exited(sync())
    _settled_as(four, *"1243")


def test_one_unread_elsewhere_then_last_over_two_skipped_syncs_moves_no_row(four):
    """What those kept is what one only ever back last leaves, so the two cannot be told apart (docs/restart/r3072.md)."""
    _withdrawn(four, "3")
    for tidal in ("1324", "1243"):
        _back(four, tidal, "3")
        _skipping("rekordbox")
    exited(sync())
    assert four.held == ["1", "2", "3", "4"]


def test_one_moved_on_tidal_after_the_plan_held_its_row_is_a_list_that_moved(four):
    """As it was while the plan moved the row: written anyway, that move would be undone once it reads."""
    _withdrawn(four, "3")
    _back(four, "51243", "3")
    stale = _approved_after(four, "53124")
    assert stale["cause"]["reason"] == "decision-stale", stale
    assert "lists a track it cannot read in another place" in stale["cause"]["message"]
    assert four.held == ["1", "2", "3", "4"]


def test_one_whose_row_is_taken_off_in_rekordbox_is_not_brought_back(four):
    _withdrawn(four, "3")
    _back(four, "1243", "3")
    four.takes_off("rekordbox", "3")
    exited(sync())
    assert four.held == ["1", "2", "4"]


# While it goes on not reading


@pytest.mark.parametrize(
    ("gone", "tidal", "ends"), (("1", "52341", "51234"), ("3", "51243", "51234"), ("3", "12543", "12534"))
)
@pytest.mark.parametrize("syncs", (1, 3))
def test_a_track_put_on_tidal_a_sync_or_more_after_it_came_back_keeps_its_place(four, gone, tidal, ends, syncs):
    """The record goes on saying nobody placed it, or it read as a place rekordbox gave it."""
    _withdrawn(four, gone)
    was = tidal.replace("5", "")
    _back(four, was, gone)
    for _ in range(syncs):
        _stays(four, "1234", was)
    _back(four, tidal, gone)
    _ends(four, ends, tidal)


def test_a_track_put_first_on_tidal_that_lands_a_sync_later_ends_first(four):
    _withdrawn(four, "1")
    four.world.sql("UPDATE djmdContent SET rb_local_deleted = 1 WHERE ID = '5'")
    _back(four, "52341", "1")
    exited(sync())
    assert four.held == ["1", "2", "3", "4"]
    four.world.sql("UPDATE djmdContent SET rb_local_deleted = 0 WHERE ID = '5'")
    four.right()
    _ends(four, "51234", "52341")


@pytest.mark.parametrize("tidal", ("4231", "2143", "2314"))
def test_another_moved_on_tidal_a_sync_later_takes_it_where_tidal_lists_it(four, tidal):
    gone = tidal[-1]
    _withdrawn(four, gone)
    _back(four, "1234".replace(gone, "") + gone, gone)
    exited(sync())
    _back(four, tidal, gone)
    exited(sync())
    _settled_as(four, *tidal)


def test_a_row_a_person_moves_while_it_does_not_read_keeps_that_place(four):
    """That place is theirs, owed to Tidal over a move of another there (R-3043)."""
    _withdrawn(four, "3")
    _back(four, "1243", "3")
    exited(sync())
    four.puts("3", "1", "2", "4")
    _stays(four, "3124", "1243")
    _back(four, "2143", "3")
    _stays(four, "3214", "2143")


def test_one_taken_off_tidal_after_it_came_back_is_taken_off_rekordbox(four):
    """The catalogue offers it, so a person took it off, whatever was withdrawn before."""
    _withdrawn(four, "3")
    _back(four, "1243", "3")
    exited(sync())
    four.takes_off("account", "3")
    exited(sync())
    _settled_as(four, *"124")


def _held_once(pair: Twice, gone: str) -> str:
    """One withdrawn, back last and held by a whole sync, which the record says. What Tidal lists."""
    tidal = "1234".replace(gone, "") + gone
    _withdrawn(pair, gone)
    _back(pair, tidal, gone)
    exited(sync())
    assert pair.held == ["1", "2", "3", "4"] and _said(pair) == (f"t{gone}",)
    return tidal


def _reads_as(pair: Twice, rekordbox: str, tidal: str = "") -> None:
    """Rekordbox in this order once every track reads, and Tidal in it, or in ``tidal``."""
    _reads(pair)
    for _ in range(2):
        pair.right()
        exited(sync())
    assert "".join(pair.held) == rekordbox
    assert pair.provider.members == [f"t{one}" for one in tidal or rekordbox]


@pytest.mark.parametrize("gone, puts, first, ends", (("3", "2341", "1", "1234"), ("1", "1243", "3", "1324")))
def test_rekordbox_reordered_as_it_came_back_leaves_its_place_owed(four, gone, puts, first, ends):
    """Rekordbox's order led that sync, so its place for the row stands over a later move of another."""
    _withdrawn(four, gone)
    four.puts(*puts)
    _back(four, "1234".replace(gone, "") + gone, gone)
    exited(sync())
    assert _said(four) == ()
    others = "".join(one[1:] for one in four.provider.members).replace(first, "")
    _back(four, first + others, gone)
    exited(sync())
    _reads_as(four, ends)


def test_rekordbox_reordered_as_it_came_back_keeps_a_track_put_first_since_first(four):
    _withdrawn(four, "1")
    four.puts("1", "2", "4", "3")
    _back(four, "2341", "1")
    exited(sync())
    _back(four, "5" + "".join(one[1:] for one in four.provider.members), "1")
    exited(sync())
    _reads_as(four, "51243")


@pytest.mark.parametrize("skipped", ("account", "rekordbox"))
def test_a_row_moved_and_put_back_over_a_skipped_side_keeps_that_place(four, skipped):
    _held_once(four, "3")
    four.puts("1", "2", "4", "3")
    _skipping(skipped)
    four.puts("1", "2", "3", "4")
    exited(sync())
    assert _said(four) == ()
    _back(four, "2413", "3")
    exited(sync())
    _reads_as(four, "2341")


@pytest.mark.parametrize("between", ("account", "rekordbox", "a stop"))
def test_a_row_moved_after_rekordbox_was_reordered_keeps_that_place(four, between):
    _held_once(four, "1")
    four.puts("1", "4", "3", "2")
    if between == "a stop":
        four.stopped_by(lands=True, move=1)
    else:
        _skipping(between)
    four.puts("4", "3", "1", "2")
    for _ in range(2):
        four.right()
        exited(sync())
    assert _said(four) == ()
    _back(four, "2431", "1")
    exited(sync())
    _reads_as(four, "2431")


def test_a_row_moved_and_put_back_over_a_stopped_sync_is_not_said_unplaced(four):
    _held_once(four, "3")
    four.puts("2", "1", "4", "3")
    four.stopped_by(lands=True, move=1)
    four.puts("2", "1", "3", "4")
    for _ in range(2):
        four.right()
        exited(sync())
    assert four.held == ["2", "1", "3", "4"] and _said(four) == ()


def test_a_row_imported_again_and_placed_keeps_that_place(four):
    _held_once(four, "3")
    _replaced(four, "3", "9", "9", "1", "2", "4")
    exited(sync())
    assert _said(four) == ()
    _back(four, "2143", "3")
    exited(sync())
    _reads_as(four, "9214", "3214")


@pytest.mark.parametrize("tidal, ends", (("5234", "51234"), ("4231", "4231")))
@pytest.mark.parametrize("together", (True, False))
def test_one_swapped_for_a_new_release_since_is_the_same_track(four, tidal, ends, together):
    _held_once(four, "1")
    _swapped(four, "1", "1r")
    if not together:
        exited(sync())
        assert _said(four) == ("t1r",)
    four.right()
    four.provider.members[:] = [f"t{one}" for one in tidal.replace("1", "")] + ["t1r"]
    exited(sync())
    _reads(four)
    four.right()
    exited(sync())
    assert "".join(four.held) == ends and four.provider.members == [f"t{one}".replace("t1", "t1r") for one in ends]


@pytest.mark.parametrize("why", ("its row taken off", "moved on Tidal, rekordbox leading"))
def test_the_record_stops_saying_it_of_one_a_person_placed_or_took_off(four, why):
    _held_once(four, "3")
    if why == "its row taken off":
        four.takes_off("rekordbox", "3")
    else:
        four.puts("2", "3", "4", "1")
        _back(four, "1324", "3")
    exited(sync())
    assert _said(four) == ()


def test_a_place_a_person_gave_a_row_goes_behind_a_track_new_on_tidal(four):
    """As it does where every track reads: rekordbox was left at 3, 5, 1, 2, 4."""
    _reads(four, "3")
    four.puts("3", "1", "2", "4")
    exited(sync())
    _back(four, "51234", "3")
    exited(sync())
    _reads_as(four, "53124")


def test_a_track_new_on_tidal_goes_ahead_of_a_new_release_back_last(four):
    _withdrawn(four, "1")
    four.world.codes["t1r"] = isrc("1")
    _back(four, "5234", "1r")
    four.provider.members.append("t1r")
    exited(sync())
    assert four.held == ["5", "1", "2", "3", "4"]


def test_the_record_says_it_until_it_reads(four):
    _withdrawn(four, "3")
    _back(four, "1243", "3")
    exited(sync())
    assert _said(four) == ("t3",)
    exited(sync())
    assert _said(four) == ("t3",)
    _reads(four)
    exited(sync())
    assert _said(four) == ()


def test_a_stopped_order_finished_since_forgets_none_of_it(four):
    _withdrawn(four, "1")
    _back(four, "2341", "1")
    exited(sync())
    four.puts("1", "4", "3", "2")
    four.stopped_by(lands=True, move=1)
    four.right()
    exited(sync())
    exited(sync())
    assert _said(four) == ("t1",) and four.held == ["1", "4", "3", "2"]
    _back(four, "5" + "".join(one[1:] for one in four.provider.members), "1")
    exited(sync())
    assert four.held == ["5", "1", "4", "3", "2"]


@pytest.mark.parametrize("skipped", (None, "rekordbox", "account"))
def test_a_row_a_skipped_sync_added_after_one_back_last_goes_before_it_once_it_reads(four, skipped):
    """R-3133. 6 was put before 4 in rekordbox, and went last on both sides."""
    _withdrawn(four, "4")
    _back(four, "1234", "4")
    exited(sync())
    four.puts(*"12364", add=("6",))
    _skipping("rekordbox")
    assert four.provider.members == [f"t{one}" for one in "12346"]
    _reads(four)
    if skipped:
        _skipping(skipped)
    exited(sync())
    _settled_as(four, *"12364")


def test_a_pair_whose_record_alone_says_it_is_not_settled_once_it_reads(four, monkeypatch):
    """Its row was last in rekordbox too, so a sync has nothing else to write."""
    told: list[frozenset[str]] = []
    real = pair_screen.unsettled
    monkeypatch.setattr(pair_screen, "unsettled", lambda *said: told.append(real(*said)) or told[-1])
    _withdrawn(four, "4")
    _back(four, "1234", "4")
    for unread, moves in (("4", True), ("4", False), ("", True), ("", False)):
        _reads(four, *unread)
        four.right()
        told.clear()
        exited(sync())
        assert bool(told[0]) is moves
        assert _said(four) == tuple(f"t{one}" for one in unread)


@pytest.mark.parametrize("wrong", ("t3", [3], [""]))
def test_a_record_that_says_it_of_what_is_no_track_refuses(four, wrong):
    store = pairs.PairStore(four.world.cfg)
    document = json.loads(store.path.read_text())
    document["pairs"][four.account_id]["returned"] = wrong
    store.path.write_text(json.dumps(document))
    with pytest.raises(CratekitError) as refused:
        store.get(four.account_id)
    assert refused.value.cause.reason == "sync-pair-store-unusable"


# Beside others


@pytest.mark.parametrize("gone, tidal, ends", (("1", "52341", "51234"), ("3", "12543", "12534")))
def test_a_track_added_on_both_sides_beside_it_takes_tidals_place(four, gone, tidal, ends):
    _withdrawn(four, gone)
    four.puts("1", "2", "3", "4", "5", add=("5",))
    _back(four, tidal, gone)
    _ends(four, ends, tidal)


def test_another_unread_one_added_on_both_sides_goes_where_tidal_lists_it(four):
    """Tidal placed 5, and nobody 3."""
    _withdrawn(four, "3")
    four.puts("1", "2", "3", "4", "5", add=("5",))
    _back(four, "51243", "3", "5")
    _ends(four, "51234", "51243")


def test_the_gate_counts_none_held_as_put_where_tidal_lists_it(four):
    _withdrawn(four, "3")
    _back(four, "51243", "3")
    assert "where the account lists it" not in _gate(four)


def test_a_plan_rekordboxs_order_leads_is_not_refused_for_its_move(four):
    """As it was: that plan judged nothing by where the track stood."""
    _withdrawn(four, "3")
    four.puts("2", "1", "3", "4")
    _back(four, "1243", "3")
    assert not _approved_after(four, "3124").get("cause")


# R-3099: read after a sync that skipped a side


def _back_over_a_skip(pair: Twice, gone: str, tidal: str, *skipped: str) -> None:
    """Those withdrawn, back last with no title at a sync that skipped a side, or at one for each."""
    _withdrawn(pair, *gone)
    _back(pair, tidal, *gone)
    for side in skipped:
        pair.right()
        _skipping(side)


def _reads_and_settles(pair: Twice, ends: str) -> None:
    """Every track reads, and both sides end so at that sync and stay so."""
    _reads(pair)
    for _ in range(2):
        pair.right()
        exited(sync())
        _settled_as(pair, *ends)


SKIPS = (("rekordbox",), ("account",), ("rekordbox", "account"), ("account", "rekordbox"))


@pytest.mark.parametrize("skipped", SKIPS)
@pytest.mark.parametrize(
    "gone, tidal, ends", (("3", "1243", "1234"), ("3", "51243", "51234"), ("1", "52341", "51234"), ("23", "1423", "1234"))
)
def test_one_that_reads_after_a_skipped_side_keeps_its_place(four, gone, tidal, ends, skipped):
    """The first two are the card's: both sides ended as Tidal lists it, the row last."""
    _back_over_a_skip(four, gone, tidal, *skipped)
    _reads_and_settles(four, ends)


@pytest.mark.parametrize("skipped", ("rekordbox", "account"))
def test_a_track_put_first_on_tidal_after_the_skipped_sync_is_first(four, skipped):
    _back_over_a_skip(four, "1", "2341", skipped)
    _back(four, "52341")
    _reads_and_settles(four, "51234")


@pytest.mark.parametrize("skipped", ("rekordbox", "account"))
@pytest.mark.parametrize("unread", ((), ("4",)))
@pytest.mark.parametrize("before", (True, False))
def test_another_moved_on_tidal_beside_it_takes_it_where_tidal_lists_it(four, skipped, unread, before):
    """As it was, whether the skipped sync saw that move or it was made since, and read or not."""
    _back_over_a_skip(four, "3", "4123" if before else "1243", skipped)
    _back(four, "4123", *unread)
    exited(sync())
    _reads_and_settles(four, "4123")


@pytest.mark.parametrize("skipped", ("rekordbox", "account"))
def test_itself_moved_on_tidal_since_goes_where_tidal_lists_it(four, skipped):
    _back_over_a_skip(four, "3", "1243", skipped)
    _back(four, "3124")
    _reads_and_settles(four, "3124")


@pytest.mark.parametrize("skipped", ("rekordbox", "account"))
def test_rekordbox_reordered_since_the_skipped_sync_leads(four, skipped):
    _back_over_a_skip(four, "3", "1243", skipped)
    four.puts("4", "1", "2", "3")
    _reads_and_settles(four, "4123")


@pytest.mark.parametrize("skipped", ("rekordbox", "account"))
def test_a_track_added_on_both_sides_beside_it_still_takes_tidals_place(four, skipped):
    """Rekordbox is owed the place of the one that came back and no other: 5 would go last."""
    _withdrawn(four, "3")
    four.puts("1", "2", "3", "4", "5", add=("5",))
    _back(four, "51243", "3")
    _skipping(skipped)
    _reads_and_settles(four, "51234")


@pytest.mark.parametrize("skipped", ("rekordbox", "account"))
@pytest.mark.parametrize(
    ("gone", "tidal", "puts", "ends"),
    (
        ("4", "51234", "12354", "51234"),
        ("4", "12345", "12354", "12345"),
        ("34", "51234", "12534", "51234"),
        ("3", "51243", "12534", "51234"),
        ("12", "34125", "51234", "12345"),
    ),
)
def test_a_track_put_beside_its_row_and_elsewhere_on_tidal_takes_the_row_nowhere(
    four, gone, tidal, puts, ends, skipped
):
    """5, new on both sides since, goes where Tidal has it: the first ended 5, 4, 1, 2, 3."""
    _back_over_a_skip(four, gone, tidal.replace("5", ""), skipped)
    four.puts(*puts, add=("5",))
    _back(four, tidal)
    _reads_and_settles(four, ends)


@pytest.mark.parametrize("times", (1, 2))
@pytest.mark.parametrize("gone, puts", (("4", "12354"), ("34", "12354"), ("234", "15234")))
def test_a_track_put_before_it_and_first_on_tidal_carries_it_nowhere(four, gone, puts, times):
    """R-3106. 5 goes first, and with no title each stays by the others, so the record knows it was left there.

    It went behind 5, a place nobody gave it, and no record held it there.
    """
    _withdrawn(four, *gone)
    four.puts(*puts, add=("5",))
    _back(four, "51234", *gone)
    for _ in range(times):
        four.right()
        _skipping("account")
        assert "".join(four.held) == "51234"
        assert four.pair().order_left.returned == tuple(f"t{one}" for one in gone)
    _reads_and_settles(four, "51234")


def test_one_a_skipped_sync_moved_itself_is_not_held_there(four):
    """With no place it goes behind 5, which goes behind 3, so its place there is nobody's: Tidal's stands, as before.

    A sync that skipped rekordbox held 5 ahead of it there, so Tidal's side of 5 is not taken (R-3106).
    """
    _withdrawn(four, "2")
    four.puts("1", "5", "2", "3", "4", add=("5",))
    _back(four, "13542", "2")
    _skipping("rekordbox")
    assert four.pair().order_left.returned == ("t2",)
    four.right()
    _skipping("account")
    assert "".join(four.held) == "13524"
    assert four.pair().order_left.returned == ()
    _reads_and_settles(four, "13542")


def test_a_row_put_in_for_one_left_in_place_is_named_by_no_sync_that_skips_a_side(four):
    """The last whole sync held no row 9, so whether a skipped one carried it since cannot be told: as before."""
    _back_over_a_skip(four, "4", "1234", "rekordbox")
    assert four.pair().order_left.returned == ("t4",)
    _replaced(four, "4", "9", "1", "2", "3", "9")
    _skipping("rekordbox")
    assert four.pair().order_left.returned == ()
    four.puts("1", "2", "3", "5", "9", add=("5",))
    _back(four, "51234", "4")
    _skipping("account")
    assert four.held == ["5", "1", "2", "3", "9"] and four.pair().order_left.returned == ()
    _reads_as(four, "51239", "51234")


@pytest.mark.parametrize(
    ("tidal", "rows", "ends"),
    (
        ("xab", "abx", "abx"),
        ("bcax", "axbc", "xbca"),
        ("bax", "axb", "bax"),
    ),
    ids=("where Tidal lists it is not read", "the rows behind it count too", "behind the row before it where as good"),
)
def test_where_a_row_that_reads_is_left_among_the_others(tidal, rows, ends):
    placed = pair_plan._with_rows_left(tidal.replace("x", ""), rows, tidal, {"x"}, reads={"x"}, held_then=set(rows))
    assert "".join(placed) == ends


@pytest.mark.parametrize("says, ends", ((True, "2314"), (False, "1234")), ids=("owed-still", "from-an-older-version"))
def test_a_row_before_it_whose_place_tidal_was_owed_takes_it_nowhere(four, says, ends):
    """1 keeps the place a person gave it (R-3114), or goes back to Tidal's where the record does not
    say it is owed, and 4 behind it, which ended second, is last either way."""
    _reads(four, "1")
    four.puts("2", "3", "1", "4")
    exited(sync())
    four.world.account.withdrawn.add("t4")
    four.provider.members.remove("t4")
    exited(sync())
    _back(four, "1234", "1", "4")
    _skipping("rekordbox")
    if not says:
        store = pairs.PairStore(four.world.cfg)
        document = json.loads(store.path.read_text())
        assert document["pairs"][four.account_id]["order_left"].pop("owed") == ["1"]
        store.path.write_text(json.dumps(document))
    _reads_and_settles(four, ends)


@pytest.mark.parametrize("skipped", ("rekordbox", "account"))
@pytest.mark.parametrize("then", ("rekordbox", "account", ""))
def test_two_of_which_one_reads_first_both_keep_their_places(four, skipped, then):
    """The sync that gives Tidal the place of the one that reads is no move of the other."""
    _back_over_a_skip(four, "23", "1423", skipped)
    _reads(four, "2")
    if then:
        _skipping(then)
    for _ in range(2):
        four.right()
        exited(sync())
        assert four.held == ["1", "2", "3", "4"]
    assert _said(four) == ("t2",)
    _reads_and_settles(four, "1234")


@pytest.mark.parametrize("skipped", ("rekordbox", "account"))
def test_one_that_reads_at_a_second_skipped_sync_keeps_its_place(four, skipped):
    _back_over_a_skip(four, "3", "1243", "rekordbox")
    _reads(four)
    _skipping(skipped)
    _reads_and_settles(four, "1234")


@pytest.mark.parametrize("tidal, ends", (("1243", "1234"), ("3124", "3124")))
def test_one_withdrawn_again_over_a_second_skipped_sync_stands_last_in_what_that_kept(four, tidal, ends):
    """Back last again it has not moved, and back anywhere else it has."""
    _back_over_a_skip(four, "3", "1243", "rekordbox")
    four.world.account.withdrawn.add("t3")
    four.provider.members.remove("t3")
    _skipping("rekordbox")
    _back(four, tidal)
    _reads_and_settles(four, ends)


@pytest.mark.parametrize("hidden", ("3", "4"))
@pytest.mark.parametrize("unread", (("3",), ()))
def test_a_list_served_short_after_the_skipped_sync_loses_none_of_it(four, hidden, unread):
    """A sync of a short list keeps an order whatever it wrote."""
    _back_over_a_skip(four, "3", "1243", "rekordbox")
    _reads(four, *unread)
    _served_short(four, "withheld", hidden)
    exited(sync())
    assert four.held == ["1", "2", "3", "4"]
    _served_whole(four, "1243")
    _reads_and_settles(four, "1234")


@pytest.mark.parametrize("skipped", ("rekordbox", "account"))
def test_one_back_last_in_a_list_served_short_at_the_skipped_sync_keeps_its_place(four, skipped):
    _withdrawn(four, "3")
    _back(four, "1243", "3")
    _served_short(four, "withheld", "4")
    _skipping(skipped)
    _served_whole(four, "1243")
    _reads_and_settles(four, "1234")


def test_one_moved_on_tidal_after_the_plan_of_a_list_served_short_refuses_nothing(four):
    """As it was: that plan judged nothing by where the track stood."""
    _back_over_a_skip(four, "3", "1243", "rekordbox")
    _served_short(four, "withheld", "4")
    _reads(four, "3")
    assert not _approved_after(four, "132").get("cause")


def test_one_a_person_takes_off_tidal_and_puts_back_last_goes_last(four):
    """The skipped sync between saw it taken off, so its place is theirs once it is back."""
    _held_once(four, "3")
    _back(four, "51243", "3")
    _skipping("rekordbox")
    assert four.pair().order_left.returned == ("t3",)
    _back(four, "5124")
    _skipping("rekordbox")
    assert four.pair().order_left.returned == ()
    _back(four, "51243")
    _reads_and_settles(four, "51243")


def test_one_swapped_for_a_new_release_since_the_skipped_sync_keeps_its_place(four):
    _back_over_a_skip(four, "3", "1243", "rekordbox")
    _swapped(four, "3", "3r")
    _reads(four)
    exited(sync())
    assert four.held == ["1", "2", "3", "4"] and four.provider.members == ["t1", "t2", "t3r", "t4"]


@pytest.mark.parametrize("says", (True, False))
def test_the_gate_says_the_row_stays_and_tidals_order_changes_for_it(four, says):
    """And not where rekordbox's order leads, which every row there keeps its place by."""
    _back_over_a_skip(four, "3", "1243", "rekordbox")
    said = "keeps its place in rekordbox and the account's order is written to match"
    assert said not in _gate(four)
    _reads(four)
    if not says:
        four.puts("2", "1", "3", "4")
    _code, asked = drive(["sync", "pair"])
    (fact,) = [str(one) for key, one in asked["cause"]["detail"]["shown"].items() if key.startswith("pair ")]
    assert (said in fact, "withdrew 1 track(s)" in fact) == (says, says)


@pytest.mark.parametrize("skipped", ("rekordbox", "account"))
def test_a_skipped_sync_rekordboxs_order_led_names_no_row(four, skipped):
    _back_over_a_skip(four, "3", "1243", "rekordbox")
    four.puts("3", "1", "2", "4")
    _skipping(skipped)
    kept = four.pair().order_left
    assert (kept.leader, kept.returned) == ("rekordbox", ())


def test_only_a_sync_that_skipped_a_side_says_which_rows_it_left(four):
    _back_over_a_skip(four, "3", "1243")
    four.takes_off("rekordbox", "4")
    four.stopped_by(lands=False, remove=1)
    kept = four.pair().order_left
    assert kept is not None and kept.returned == ()


@pytest.mark.parametrize("wrong", ("t3", [3], [""]))
def test_a_kept_order_that_says_it_of_what_is_no_track_refuses(four, wrong):
    _back_over_a_skip(four, "3", "1243", "rekordbox")
    store = pairs.PairStore(four.world.cfg)
    assert store.get(four.account_id).order_left.returned == ("t3",)
    document = json.loads(store.path.read_text())
    document["pairs"][four.account_id]["order_left"]["returned"] = wrong
    store.path.write_text(json.dumps(document))
    with pytest.raises(CratekitError) as refused:
        store.get(four.account_id)
    assert refused.value.cause.reason == "sync-pair-store-unusable"


def test_a_kept_order_from_before_it_said_so_learns_it_at_the_next_sync_and_reads_as_it_did(four):
    _back_over_a_skip(four, "3", "1243", "rekordbox")
    store = pairs.PairStore(four.world.cfg)
    document = json.loads(store.path.read_text())
    del document["pairs"][four.account_id]["order_left"]["returned"]
    store.path.write_text(json.dumps(document))
    _skipping("rekordbox")
    assert four.pair().order_left.returned == ("t3",)
    _reads_and_settles(four, "1234")


@pytest.mark.parametrize("skipped", ("rekordbox", "account"))
def test_a_stop_still_on_record_names_no_row_so_it_reads_where_tidal_lists_it(four, skipped):
    """As it was: which track a person moved between the stop and the sync that passed it is not known."""
    _withdrawn(four, "2")
    _back(four, "1342", "2")
    four.puts("4", "2", "3", "1")
    _skipping("rekordbox")
    four.puts("1", "2", "3", "4")
    _stops_before_a_move(four)
    _on_tidal(four, "1342")
    for side in ("rekordbox", skipped, skipped):
        _skipping(side)
        assert four.pair().order_left.returned == ()
    _reads_and_settles(four, "1342")


def test_an_order_made_on_tidal_after_a_stop_leads_though_it_is_the_one_the_track_came_back_in(four):
    """A sync had put it elsewhere on Tidal, so a person put it last, and the service did not."""
    _withdrawn(four, "3")
    _back(four, "1243", "3")
    four.puts("4", "3", "2", "1")
    _skipping("rekordbox")
    assert four.provider.members == ["t4", "t3", "t2", "t1"]
    four.puts("1", "2", "3", "4")
    _stops_before_a_move(four, rekordbox="apply")
    _on_tidal(four, "1243")
    _skipping("account")
    _skipping("rekordbox")
    _reads_and_settles(four, "1243")


# R-3150: a sync that stops after the one that skipped a side


def _stopped_after_a_skip(pair: Twice, skipped: str, *, gone: str = "3", tidal: str = "1243", puts: str = "51234", **stop):
    """The card: 3 back last over a skipped sync, 5 put first in rekordbox, and that sync stopped at its add."""
    _back_over_a_skip(pair, gone, tidal, skipped)
    pair.puts(*puts, add=("5",))
    pair.stopped_by(**{"lands": True, **({} if "move" in stop else {"add": 1}), **stop})
    pair.right()


@pytest.mark.parametrize("skipped", ("rekordbox", "account"))
@pytest.mark.parametrize("rekordbox", ("apply", "skip"))
@pytest.mark.parametrize(
    "stop", ({"add": 1}, {"add": 1, "lands": False}, {"move": 1}), ids=str
)
def test_one_that_reads_after_a_stop_that_came_after_a_skipped_side_keeps_its_place(four, skipped, rekordbox, stop):
    """Both sides ended 5, 1, 2, 4, 3, as the stopped order had it on Tidal."""
    _stopped_after_a_skip(four, skipped, rekordbox=rekordbox, **stop)
    _reads_and_settles(four, "51234")


@pytest.mark.parametrize("rekordbox", ("apply", "skip"))
@pytest.mark.parametrize(
    ("gone", "tidal", "puts"), (("1", "2341", "51234"), ("23", "1423", "51234"), ("3", "1243", "12345"))
)
def test_the_same_for_others_withdrawn_and_other_places_owed(four, gone, tidal, puts, rekordbox):
    _stopped_after_a_skip(four, "rekordbox", gone=gone, tidal=tidal, puts=puts, rekordbox=rekordbox)
    _reads_and_settles(four, puts)


@pytest.mark.parametrize("skipped", ("rekordbox", "account"))
@pytest.mark.parametrize("then", (("rekordbox",), ("account",), ("rekordbox", "account"), ("account", "rekordbox")))
@pytest.mark.parametrize("read", (True, False))
def test_a_second_sync_that_skips_a_side_after_the_stop_says_the_row_again(four, skipped, then, read):
    _stopped_after_a_skip(four, skipped)
    if read:
        _reads(four)
    for side in then:
        _skipping(side)
        assert four.held == ["5", "1", "2", "3", "4"] and four.pair().order_left.returned == ("t3",)
    _reads_and_settles(four, "51234")


@pytest.mark.parametrize("rekordbox", ("apply", "skip"))
def test_one_still_with_no_title_as_the_stop_is_finished_keeps_its_place(four, rekordbox):
    _stopped_after_a_skip(four, "rekordbox", rekordbox=rekordbox)
    _stays(four, "51234", "51243")
    _reads_and_settles(four, "51234")


@pytest.mark.parametrize("skipped", ("rekordbox", "account"))
@pytest.mark.parametrize(
    ("last", "ends"),
    (("31245", "31245"), ("41235", "41235"), ("12453", "12453"), ("15243", "15234")),
    ids=("itself", "another it was synced with", "itself or the one added, not known which", "the one added alone"),
)
def test_a_track_moved_on_tidal_after_the_stop_is_followed(four, skipped, last, ends):
    """Its row stays only where nothing says a person moved it past another: Tidal's order leads each."""
    _back_over_a_skip(four, "3", "1243", skipped)
    four.puts("5", "1", "2", "3", "4", add=("5",))
    _stops_before_a_move(four, rekordbox="apply")
    _on_tidal(four, last)
    _reads_and_settles(four, ends)


@pytest.mark.parametrize(
    ("stop", "last"),
    (({"add": 1}, "12453"), ({"move": 1}, "45123")),
    ids=("itself past the one added, which no answer said landed", "another it was synced with, after a move"),
)
def test_a_move_on_tidal_the_finish_of_the_stop_takes_back_ends_as_before(four, stop, last):
    """The stopped order is finished over it, as with every track read, and Tidal's place for 3 with it."""
    _stopped_after_a_skip(four, "rekordbox", **stop)
    _back(four, last)
    if "move" in stop:
        _stays(four, "51234", last)
    _reads_and_settles(four, "51243")


def test_one_keeps_its_place_with_the_stopped_moves_half_done(four):
    """Tidal stands as no person and no whole write left it, others it was synced with among those moved."""
    _stopped_after_a_skip(four, "rekordbox", puts="12534", move=2)
    assert four.provider.members == ["t2", "t5", "t1", "t4", "t3"]
    _stays(four, "12534", "25143")
    _reads_and_settles(four, "12534")


@pytest.mark.parametrize("skipped", ("rekordbox", "account"))
def test_a_row_moved_in_rekordbox_after_the_stop_leads(four, skipped):
    _stopped_after_a_skip(four, skipped)
    four.puts("5", "3", "1", "2", "4")
    _reads_and_settles(four, "53124")


@pytest.mark.parametrize("rekordbox", ("apply", "skip"))
@pytest.mark.parametrize("gone, tidal, puts", (("2", "1342", "12534"), ("3", "1243", "12354"), ("3", "1243", "12534")))
def test_a_row_the_stop_added_beside_it_stands_where_rekordbox_has_the_two(four, gone, tidal, puts, rekordbox):
    """Nobody placed 5 on Tidal: the stop added it, and with no title there the first ended 1, 5, 2, 3, 4."""
    _back_over_a_skip(four, gone, tidal, "account")
    four.puts(*puts, add=("5",))
    _stops_before_a_move(four, rekordbox=rekordbox)
    four.right()
    _reads_and_settles(four, puts)


def test_a_second_stop_keeps_its_place_too(four):
    _stopped_after_a_skip(four, "rekordbox")
    four.puts("5", "1", "6", "2", "3", "4", add=("6",))
    four.stopped_by(lands=True, add=1)
    _reads_and_settles(four, "516234")


def test_a_stop_with_no_side_skipped_before_it_names_none(four):
    """As it was: only a sync that skipped a side says which rows it left."""
    _withdrawn(four, "3")
    _back(four, "1243", "3")
    four.puts("5", "1", "2", "3", "4", add=("5",))
    four.stopped_by(lands=True, add=1)
    four.right()
    _skipping("rekordbox")
    assert four.pair().order_left.returned == ()


def test_the_gate_of_the_sync_that_finishes_the_stop_says_the_row_stays(four):
    _stopped_after_a_skip(four, "rekordbox")
    _reads(four)
    _code, asked = drive(["sync", "pair"])
    (fact,) = [str(one) for key, one in asked["cause"]["detail"]["shown"].items() if key.startswith("pair ")]
    assert "keeps its place in rekordbox and the account's order is written to match" in fact


def test_one_withdrawn_again_after_the_stop_is_still_said_and_then_goes_where_tidal_has_it(four):
    """A sync read the list without it, so whether Tidal or a person put it back last is not known. As it was."""
    _stopped_after_a_skip(four, "rekordbox")
    four.world.account.withdrawn.add("t3")
    four.provider.members.remove("t3")
    _skipping("account")
    assert four.held == ["5", "1", "2", "3", "4"] and four.pair().order_left.returned == ("t3",)
    _back(four, "12453")
    _reads_and_settles(four, "51243")


@pytest.mark.parametrize(
    ("tidal", "rows", "held_then", "ends"),
    (
        ("1253x", "12x53", "12x3", "125x3"),
        ("5123x", "51x23", "1x23", "51x23"),
        ("123x5", "12x53", "12x3", "12x35"),
        ("12x5", "125x", "12x", "12x5"),
    ),
)
def test_with_no_stop_on_record_a_new_row_beside_one_left_goes_where_it_did(tidal, rows, held_then, ends):
    """The ends of R-3099, read off it: only a stopped sync's own adds go by rekordbox's order."""
    placed = pair_plan._with_rows_left(
        tidal.replace("x", ""), rows, tidal, {"x"}, reads={"x"}, held_then=set(held_then)
    )
    assert "".join(placed) == ends


@pytest.mark.parametrize("stopped", (True, False))
def test_only_beside_a_stop_does_a_syncs_own_add_go_by_rekordboxs_order(four, monkeypatch, stopped):
    _back_over_a_skip(four, "3", "1243", "rekordbox")
    four.puts("1", "2", "3", "5", "4", add=("5",))
    if stopped:
        _stops_before_a_move(four)
    else:
        _skipping("rekordbox")
    four.right()
    _reads(four)
    given, asked = pair_plan._with_rows_left, []
    monkeypatch.setattr(pair_plan, "_with_rows_left", lambda *a, **said: asked.append(said.get("own")) or given(*a, **said))
    _skipping("rekordbox")
    assert asked and any(asked) is stopped


def test_after_a_stop_and_a_skipped_sync_one_added_since_and_moved_leads_as_with_no_stop(four):
    """R-3099's rule there, stop or none: 5 was known to that sync, so moved since it takes the row along."""
    _stopped_after_a_skip(four, "account")
    _skipping("rekordbox")
    assert four.provider.members == ["t5", "t1", "t2", "t4", "t3"] and four.pair().order_left.returned == ("t3",)
    _back(four, "15243")
    _reads_and_settles(four, "15243")


@pytest.mark.parametrize("skipped", ("rekordbox", "account"))
@pytest.mark.parametrize("stop", ({"add": 1}, {"add": 1, "lands": False}, {"move": 1}), ids=str)
@pytest.mark.parametrize("then", ("", "rekordbox"))
def test_another_a_person_took_off_tidal_and_put_back_last_after_the_stop_leads(four, skipped, stop, then):
    """3 was off Tidal as the stop came, so no order kept says where it stood: last is where a person put it."""
    _back_over_a_skip(four, "4", "1234", skipped)
    four.provider.members.remove("t3")
    _skipping("rekordbox")
    four.puts("5", "1", "2", "3", "4", add=("5",))
    four.stopped_by(**{"lands": True, "rekordbox": "skip", **stop})
    if then:
        four.right()
        _skipping(then)
    four.provider.members.append("t3")
    _reads(four)
    four.right()
    exited(sync())
    assert four.held == ["5", "1", "2", "4", "3"]


@pytest.mark.parametrize("skipped", ("rekordbox", "account"))
@pytest.mark.parametrize("then", ("", "rekordbox"))
def test_another_a_person_took_off_tidal_and_put_back_last_before_the_stop_leads(four, skipped, then):
    _back_over_a_skip(four, "4", "1234", skipped)
    four.provider.members.remove("t3")
    _skipping("rekordbox")
    four.provider.members.append("t3")
    four.puts("5", "1", "2", "3", "4", add=("5",))
    four.stopped_by(lands=True, rekordbox="skip", add=1)
    four.right()
    if then:
        _skipping(then)
    _reads_and_settles(four, "51243")


def _lists(pair: Twice, order: str) -> None:
    pair.provider.members[:] = [f"t{one}" for one in order]


@pytest.mark.parametrize("between", ("", "rekordbox", "account"))
@pytest.mark.parametrize("moved", ("35124", "25143"))
def test_a_move_on_tidal_a_sync_after_the_stop_read_leads_though_put_back(four, between, moved):
    """That sync leaves the pair out, a reading of the list all it keeps: 3, or 2, is a person's then."""
    _stopped_after_a_skip(four, "rekordbox", move=1)
    order = "".join(one[1:] for one in four.provider.members)
    _lists(four, moved)
    if between:
        _skipping(between)
    else:
        exited(sync())
    assert four.pair().readings or between
    _lists(four, order)
    _reads_and_settles(four, "51243")


@pytest.mark.parametrize("skips", ((), ("account",), ("rekordbox",)))
def test_one_keeps_its_place_over_a_sync_after_the_stop_that_read_an_order_the_stop_left(four, skips):
    """The list from before its move served again, which that sync keeps: it says nothing of a person."""
    _stopped_after_a_skip(four, "rekordbox", move=1)
    left = "".join(one[1:] for one in four.provider.members)
    _lists(four, "12435")
    exited(sync())
    assert four.pair().readings == (("t1", "t2", "t4", "t3", "t5"),)
    _lists(four, left)
    for side in skips:
        _skipping(side)
        four.right()
    _reads_and_settles(four, "51234")


@pytest.mark.parametrize("between", ("rekordbox", "account"))
def test_one_keeps_its_place_over_two_stops_with_a_side_skipped_between(four, between):
    """The later stop's order is the one Tidal is read against."""
    _stopped_after_a_skip(four, "rekordbox")
    _skipping(between)
    four.puts("6", "5", "1", "2", "3", "4", add=("6",))
    four.stopped_by(lands=True, add=1)
    four.right()
    _reads_and_settles(four, "651234")


@pytest.mark.parametrize("before", (True, False))
@pytest.mark.parametrize("lands", (True, False))
@pytest.mark.parametrize(
    ("gone", "tidal", "off", "skipped", "ends"),
    (
        ("3", "1243", "3", "rekordbox", "51243"),
        ("3", "1243", "3", "account", "51243"),
        ("23", "1423", "4", "rekordbox", "51423"),
        ("3", "1243", "2", "rekordbox", "51243"),
    ),
)
def test_any_track_a_sync_read_the_list_without_leads_where_it_is_put_back(
    four, before, lands, gone, tidal, off, skipped, ends
):
    """The withdrawn one itself among them, before the stop or after it: that place is a person's, so as it was."""
    def taken_off_and_put_back() -> None:
        four.provider.members.remove(f"t{off}")
        _skipping(skipped)
        at = four.provider.members.index("t1") + 1 if off not in gone else len(four.provider.members)
        four.provider.members.insert(at, f"t{off}")

    _back_over_a_skip(four, gone, tidal, "rekordbox")
    if before:
        taken_off_and_put_back()
    four.puts("5", "1", "2", "3", "4", add=("5",))
    four.stopped_by(lands=lands, add=1)
    four.right()
    if not before:
        taken_off_and_put_back()
    _reads_and_settles(four, ends)


@pytest.mark.parametrize(("skipped", "ends"), (("rekordbox", "235417"), ("account", "234175")))
def test_a_move_after_the_stop_of_one_added_since_the_last_whole_sync_is_followed(four, skipped, ends):
    """7 was read by the skipped sync alone. Without it asked about, 1 stayed and the move of 7 was undone."""
    _withdrawn(four, "1")
    _back(four, "2341", "1")
    _lists(four, "27341")
    _skipping("account")
    four.puts(*four.held[:-1], "5", four.held[-1], add=("5",))
    _stops_before_a_move(four, rekordbox="apply")
    _lists(four, "234175")
    _reads(four, "7")
    four.right()
    _skipping(skipped)
    _reads_and_settles(four, ends)


# R-3115: rekordbox back in the last whole sync's order after a sync that skipped a side


@pytest.mark.parametrize(
    "gone, back, rows, tidal",
    (("2", "1342", ("4231", "1234"), "1432"), ("2", "1342", ("4231", "1234"), "3142"), ("3", "1243", ("", "2134", "1234"), "4213")),
)
def test_one_the_service_put_last_is_owed_no_place_over_a_later_tidal_order(four, gone, back, rows, tidal):
    _withdrawn(four, gone)
    _back(four, back, gone)
    for order in rows:
        four.puts(*(order or four.held))
        _skipping("rekordbox")
    _on_tidal(four, tidal)
    exited(sync())
    assert "".join(four.held) == tidal
    _reads_and_settles(four, tidal)


# R-3151: a sync that skipped a side was the first to miss it


def _missed_over_a_skip(pair: Twice, gone: str, *skipped: str) -> None:
    """The service withdraws those, and each sync that misses them skips a side, or none does."""
    pair.right()
    for row in gone:
        pair.world.account.withdrawn.add(f"t{row}")
        pair.provider.members.remove(f"t{row}")
    for side in skipped:
        pair.right()
        _skipping(side)
    if not skipped:
        exited(sync())
    assert pair.held == ["1", "2", "3", "4"]


def _named(pair: Twice) -> tuple[str, ...]:
    """The tracks the order a skipped sync kept says are to keep their rows' places."""
    return pair.pair().order_left.returned


@pytest.mark.parametrize("skipped", (*SKIPS, ()))
@pytest.mark.parametrize("reads", (True, False))
@pytest.mark.parametrize(
    "gone, tidal, ends",
    (("3", "1243", "1234"), ("3", "51243", "51234"), ("1", "2341", "1234"), ("23", "1423", "1234")),
)
def test_one_a_skipped_side_was_first_to_miss_keeps_its_place_back_last(four, gone, tidal, ends, reads, skipped):
    """The first is the card's: both sides ended 1, 2, 4, 3, but where no side was skipped."""
    _missed_over_a_skip(four, gone, *skipped)
    _back(four, tidal, *("" if reads else gone))
    if not reads:
        _stays(four, ends, tidal)
    _reads_and_settles(four, ends)


@pytest.mark.parametrize("skipped", ("rekordbox", "account"))
@pytest.mark.parametrize("reads", (True, False))
def test_one_missed_over_a_skipped_side_and_back_at_another_keeps_its_place(four, reads, skipped):
    _missed_over_a_skip(four, "3", "rekordbox")
    assert _named(four) == ("t3",)
    _back(four, "1243", *("" if reads else "3"))
    _skipping(skipped)
    assert four.held == ["1", "2", "3", "4"]
    _reads_and_settles(four, "1234")


def test_a_whole_sync_after_the_skipped_one_keeps_it_off_as_ever(four):
    _missed_over_a_skip(four, "3", "rekordbox")
    exited(sync())
    assert four.pair().order_left is None and four.pair().kept_off == ("t3",)
    _back(four, "1243")
    _reads_and_settles(four, "1234")


@pytest.mark.parametrize("reads", (True, False))
def test_one_a_person_takes_off_tidal_and_puts_back_last_over_a_skipped_side_goes_last(four, reads):
    """The catalogue offers it, so no service withdrew it."""
    four.takes_off("account", "3")
    _skipping("rekordbox")
    assert _named(four) == ()
    _back(four, "1243", *("" if reads else "3"))
    exited(sync())
    _reads_and_settles(four, "1243")


@pytest.mark.parametrize("skipped", ("rekordbox", "account"))
@pytest.mark.parametrize("gone, doubt", (("3", "3"), ("34", "4")))
def test_one_the_catalogue_cannot_answer_for_is_not_said_withdrawn_nor_is_one_beside_it(four, gone, doubt, skipped):
    """A person may have taken it off. The other named alone, the two would end as 3, 4, which Tidal does not list."""
    four.world.account.offer_unknown.add(f"t{doubt}")
    _missed_over_a_skip(four, gone, skipped)
    assert _named(four) == ()
    four.world.account.offer_unknown.clear()
    tidal = "1243"
    _back(four, tidal)
    _reads_and_settles(four, tidal)


@pytest.mark.parametrize("skipped", ("rekordbox", "account"))
@pytest.mark.parametrize("tidal", ("2143", "3124", "1324"))
def test_an_order_made_on_tidal_since_it_was_missed_leads(four, tidal, skipped):
    _missed_over_a_skip(four, "3", skipped)
    _back(four, tidal)
    _reads_and_settles(four, tidal)


@pytest.mark.parametrize("skipped", ("rekordbox", "account"))
@pytest.mark.parametrize("before", (True, False))
def test_an_order_made_in_rekordbox_beside_one_missed_leads(four, before, skipped):
    """Made before the sync that missed it or after."""
    if not before:
        _missed_over_a_skip(four, "3", skipped)
    four.puts("4", "3", "1", "2")
    if before:
        four.world.account.withdrawn.add("t3")
        four.provider.members.remove("t3")
        _skipping(skipped)
        assert _named(four) == ()
    _back(four, "".join(one[1:] for one in four.provider.members) + "3")
    _reads_and_settles(four, "4312")


@pytest.mark.parametrize("why", ("one in doubt", "a row put in for one"))
def test_one_missed_beside_one_already_named_takes_its_name_from_it_never(four, why):
    """As it was for the one back since: what is not known of 4 says nothing of 3."""
    _back_over_a_skip(four, "3", "1243", "rekordbox")
    assert _named(four) == ("t3",)
    if why == "one in doubt":
        four.world.account.offer_unknown.add("t4")
    else:
        _replaced(four, "4", "9", "1", "2", "3", "9")
    four.world.account.withdrawn.add("t4")
    four.provider.members.remove("t4")
    _skipping("rekordbox")
    assert _named(four) == ("t3",)


@pytest.mark.parametrize("times", (1, 2))
@pytest.mark.parametrize("gone, tidal", (("2", "1342"), ("3", "1243")))
def test_one_a_person_had_moved_on_tidal_before_it_was_missed_goes_where_they_put_it(four, gone, tidal, times):
    """Rekordbox was not given that move yet, nor does a second sync that misses it forget it.

    Of 3 and 4, which traded places, either may be the one moved.
    """
    _on_tidal(four, tidal)
    _skipping("rekordbox")
    four.world.account.withdrawn.add(f"t{gone}")
    four.provider.members.remove(f"t{gone}")
    for _ in range(times):
        four.right()
        _skipping("account")
        assert _named(four) == ()
    _back(four, tidal)
    _reads_and_settles(four, tidal)


@pytest.mark.parametrize("times", (1, 2))
def test_an_order_made_on_tidal_by_the_sync_that_missed_it_leads(four, times):
    """As it does where a whole sync was the first to miss it."""
    four.provider.members[:] = ["t2", "t4", "t1"]
    four.world.account.withdrawn.add("t3")
    for _ in range(times):
        four.right()
        _skipping("rekordbox")
        assert _named(four) == ()
    _back(four, "2413")
    _reads_and_settles(four, "2413")


@pytest.mark.parametrize("doubt", (True, False))
def test_one_a_whole_sync_kept_off_is_named_by_no_skipped_one_after(four, doubt):
    """As it was: that sync keeps one the catalogue could not answer for too, which a person may have taken off."""
    if doubt:
        four.world.account.offer_unknown.add("t3")
    _withdrawn(four, "3")
    four.puts("1", "2", "3", "4", "5", add=("5",))
    _skipping("rekordbox")
    assert _named(four) == ()
    _back(four, "12453")
    _reads_and_settles(four, "12453")


@pytest.mark.parametrize("before", ("whole", "skipped", "unread", "missed"))
@pytest.mark.parametrize("gone, tidal, off, ends", (("2", "13542", "3", "1254"), ("3", "12453", "4", "1235")))
def test_a_row_taken_off_behind_the_held_one_lets_no_new_track_past_it(four, gone, tidal, off, ends, before):
    """Rekordbox has them in this order, and nobody moved either."""
    if before == "missed":
        _missed_over_a_skip(four, gone, "rekordbox")
    else:
        _withdrawn(four, gone)
    _back(four, tidal, *(gone if before != "missed" else ""))
    if before == "whole":
        _reads(four)
        exited(sync())
    else:
        _skipping("account")
    four.takes_off("rekordbox", off)
    assert "".join(four.held) == ends
    if before == "unread":
        four.right()
        exited(sync())
        assert "".join(four.held) == ends
    _reads_and_settles(four, ends)


def _goes(pair: Twice, track: str, *, by: str) -> None:
    """Gone from Tidal, by the service's doing or a person's."""
    pair.right()
    if by == "service":
        pair.world.account.withdrawn.add(f"t{track}")
    pair.provider.members.remove(f"t{track}")


@pytest.mark.parametrize("skipped", ((), ("rekordbox",), ("rekordbox", "rekordbox"), ("account", "rekordbox")))
def test_one_a_person_took_off_tidal_and_put_back_last_beside_one_missed_goes_last(four, skipped):
    """At the sync that missed 4 or the next. Held, 4 went behind 3, whose place Tidal lost."""
    _goes(four, "4", by="service")
    if len(skipped) < 2:
        _goes(four, "3", by="person")
    for index, side in enumerate(skipped):
        if index:
            _goes(four, "3", by="person")
        _skipping(side)
    if not skipped:
        exited(sync())
    _back(four, "1243")
    _reads_and_settles(four, "1243")


@pytest.mark.parametrize("doubt", (True, False))
def test_the_same_where_the_one_missed_is_the_later_of_the_two(four, doubt):
    _missed_over_a_skip(four, "3", "rekordbox")
    if doubt:
        four.world.account.offer_unknown.add("t2")
    _goes(four, "2", by="person")
    _skipping("rekordbox")
    four.world.account.offer_unknown.clear()
    _back(four, "1432")
    _reads_and_settles(four, "1432")


@pytest.mark.parametrize("skipped", ("rekordbox", "account", ""))
def test_two_back_the_other_way_about_one_kept_off_by_a_whole_sync_go_where_tidal_lists_them(four, skipped):
    _withdrawn(four, "3")
    _goes(four, "2", by="service")
    _skipping(skipped) if skipped else exited(sync())
    _back(four, "1432")
    _reads_and_settles(four, "1432")


def test_one_still_off_beside_it_takes_nothing_from_one_missed(four):
    """A track withdrawn for good is off at every sync."""
    _withdrawn(four, "2")
    _goes(four, "3", by="service")
    _skipping("rekordbox")
    assert _named(four) == ("t3",)
    _back(four, "143")
    four.world.account.withdrawn.add("t2")
    exited(sync())
    assert four.held == ["1", "2", "3", "4"] and four.provider.members == ["t1", "t3", "t4"]


@pytest.mark.parametrize("skipped", ("rekordbox", "account"))
def test_one_kept_off_by_a_whole_sync_and_back_later_than_another_keeps_both_their_places(four, skipped):
    """R-3099's own rows: the last whole sync says the service withdrew 3, so back it is no person's."""
    _withdrawn(four, "3", "4")
    _back(four, "124", "4")
    _skipping(skipped)
    assert _named(four) == ("t4",)
    _back(four, "1243")
    _reads_and_settles(four, "1234")


def test_one_a_person_took_off_and_put_back_last_beside_one_back_with_no_title_goes_last(four):
    """R-3099's own rows: both sides ended 1, 2, 3, 4."""
    _back_over_a_skip(four, "4", "1234", "rekordbox")
    _reads(four)
    _goes(four, "3", by="person")
    _skipping("rekordbox")
    _back(four, "1243")
    _reads_and_settles(four, "1243")


def test_another_moved_on_tidal_between_two_syncs_that_missed_it_leads(four):
    _missed_over_a_skip(four, "3", "rekordbox")
    four.provider.members[:] = ["t2", "t4", "t1"]
    _skipping("rekordbox")
    assert _named(four) == ()
    _back(four, "2413")
    _reads_and_settles(four, "2413")


def test_one_missed_a_sync_after_another_is_named_beside_it(four):
    _missed_over_a_skip(four, "2", "rekordbox")
    _missed_over_a_skip(four, "3", "rekordbox")
    assert _named(four) == ("t2", "t3")
    _back(four, "1423")
    _reads_and_settles(four, "1234")


@pytest.mark.parametrize("off, ends", (("3", "1254"), ("", "12354")))
@pytest.mark.parametrize("missed", (True, False))
def test_a_row_taken_off_beside_one_held_leaves_a_new_track_before_it(four, missed, off, ends):
    """Both sides had 5 before 4, and nobody moved either: they ended 1, 2, 4, 5."""
    if missed:
        _missed_over_a_skip(four, "4", "rekordbox")
        four.puts("1", "2", "3", "5", "4", add=("5",))
        _back(four, "12354")
    else:
        _back_over_a_skip(four, "4", "1234", "rekordbox")
        four.puts("1", "2", "3", "5", "4", add=("5",))
        _back(four, "12354", "4")
    _skipping("rekordbox")
    if off:
        four.takes_off("rekordbox", off)
    _reads_and_settles(four, ends)


@pytest.mark.parametrize("tidal_skipped", (True, False))
def test_a_row_taken_off_beside_one_that_does_not_read_leaves_a_new_track_before_it(four, tidal_skipped):
    """5, put third on Tidal, goes before 3 as it does with 2 there: with Tidal skipped both ended 1, 3, 5, 4."""
    _withdrawn(four, "3")
    _back(four, "12543", "3")
    four.takes_off("rekordbox", "2")
    _skipping("account") if tidal_skipped else exited(sync())
    assert four.held == ["1", "5", "3", "4"]
    _reads_and_settles(four, "1534")


def test_one_missed_over_a_skipped_side_and_listed_as_a_new_release_keeps_its_place(four):
    _missed_over_a_skip(four, "3", "rekordbox")
    four.world.codes["t3r"] = isrc("3")
    four.right()
    four.provider.members.append("t3r")
    exited(sync())
    assert four.held == ["1", "2", "3", "4"] and four.provider.members == ["t1", "t2", "t3r", "t4"]


def test_the_gate_says_the_row_of_one_missed_over_a_skipped_side_stays(four):
    _missed_over_a_skip(four, "3", "rekordbox")
    _back(four, "1243")
    _code, asked = drive(["sync", "pair"])
    (fact,) = [str(one) for key, one in asked["cause"]["detail"]["shown"].items() if key.startswith("pair ")]
    assert "withdrew 1 track(s)" in fact

@pytest.mark.parametrize("skipped", ("rekordbox", "account"))
@pytest.mark.parametrize("off, ends", (("1", "56234"), ("2", "56134"), ("4", "56123"), ("", "561234")))
def test_a_row_taken_off_beside_one_kept_over_a_stop_leaves_a_new_track_before_it(four, skipped, off, ends):
    """R-3150 with R-3151: the sync that finishes the stop takes the row off, 6 put second on Tidal since."""
    _stopped_after_a_skip(four, skipped)
    _back(four, "561243")
    if off:
        four.takes_off("rekordbox", off)
    _reads_and_settles(four, ends)


@pytest.mark.parametrize("skipped", ("rekordbox", "account"))
@pytest.mark.parametrize("rekordbox", ("apply", "skip"))
@pytest.mark.parametrize("again", ((), ("rekordbox",)))
def test_one_a_person_took_off_tidal_and_put_back_last_beside_one_kept_over_a_stop_goes_last(
    four, again, rekordbox, skipped
):
    """No row is held beside it with a stop on record either, finished or passed by a sync that skipped a side."""
    _back_over_a_skip(four, "4", "1234", skipped)
    _goes(four, "3", by="person")
    _skipping("rekordbox")
    four.puts("5", *four.held, add=("5",))
    four.stopped_by(lands=True, add=1, rekordbox=rekordbox)
    for side in again:
        four.right()
        _skipping(side)
    _back(four, "51243")
    _reads_and_settles(four, "51243")


@pytest.mark.parametrize("read", (True, False))
def test_the_gate_says_the_service_withdrew_one_missed_at_a_skipped_side_and_back_at_another(four, read):
    """Not that a person placed it while it had no title, R-3114's words, whose rows such a sync names too."""
    _missed_over_a_skip(four, "3", "rekordbox")
    _back(four, "1243", *("" if read else "3"))
    _skipping("account")
    _reads(four)
    four.right()
    _code, asked = drive(["sync", "pair"])
    (fact,) = [str(one) for key, one in asked["cause"]["detail"]["shown"].items() if key.startswith("pair ")]
    assert "the account withdrew 1 track(s) and lists each again" in fact and "with no title or no artist read" not in fact
