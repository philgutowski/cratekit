"""R-3072: a track Tidal withdrew that is back last with no title moves no row while nothing else moved. D1 applies."""

from __future__ import annotations

import json

import pytest

from cratekit.core.cause import CratekitError
from cratekit.modules.outbound import pairs
from cratekit.sync import pair_screen
from tests._sync_builders import exited
from tests.test_rebuild import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_rebuild import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_rebuild import cfg as cfg  # noqa: PLC0414
from tests.test_rebuild import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_rebuild import library as library  # noqa: PLC0414
from tests.test_sync_pair_discover import db as db  # noqa: PLC0414
from tests.test_sync_pair_discover import isrc, sync
from tests.test_sync_pair_discover import world as world  # noqa: PLC0414
from tests.test_sync_pair_failed_add_request import _settled_as
from tests.test_sync_pair_order_since import _skipping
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
