"""R-3080, R-3107: of two tracks Tidal lists with no title, one follows its order and one keeps rekordbox's place. D1 applies."""

from __future__ import annotations

import pytest

from cratekit.sync import pair_merge
from tests._sync_builders import exited
from tests.test_rebuild import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_rebuild import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_rebuild import cfg as cfg  # noqa: PLC0414
from tests.test_rebuild import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_rebuild import library as library  # noqa: PLC0414
from tests.test_sync_pair import sync as gated
from tests.test_sync_pair_discover import db as db  # noqa: PLC0414
from tests.test_sync_pair_discover import sync
from tests.test_sync_pair_discover import world as world  # noqa: PLC0414
from tests.test_sync_pair_failed_add_request import LANDS, _settled_as
from tests.test_sync_pair_order import _reordered
from tests.test_sync_pair_order_since import _on_tidal, _skipping
from tests.test_sync_pair_order_since import four as four  # noqa: PLC0414
from tests.test_sync_pair_two_stops import pair as pair  # noqa: PLC0414
from tests.test_sync_pair_unread_place import _gate, _reads, _said, _stands, _stopped

UNPLACED = "could not be placed"


@pytest.mark.parametrize(
    "rekordbox, skipped, ends",
    # The first two are the card's: both sides ended 4, 3, 1, 2, which nobody had made. In the third
    # 1 is owed its place, last, and in the fourth 3 is, first.
    (("1243", False, "4123"), ("1243", True, "4123"), ("2341", False, "4231"), ("3124", False, "3412")),
)
def test_the_one_kept_goes_where_every_other_stands_as_rekordbox_has_it(four, rekordbox, skipped, ends):
    _reads(four, "1", "3")
    four.puts(*rekordbox)
    if skipped:
        _skipping("rekordbox")
    else:
        exited(sync())
    _on_tidal(four, "4123")
    assert UNPLACED not in _gate(four)
    for _ in range(2):
        exited(sync())
        _stands(four, ends, "4123")
    _reads(four)
    exited(sync())
    _settled_as(four, *ends)


@pytest.mark.parametrize("skipped", (False, True))
def test_one_with_no_such_place_stays_behind_the_track_before_it_and_is_named(four, skipped):
    """Rekordbox has 3 between 1 and 2, and Tidal has 2 before 1 since."""
    _reads(four, "3", "4")
    four.puts("1", "3", "2", "4")
    if skipped:
        _skipping("rekordbox")
    else:
        exited(sync())
    _on_tidal(four, "2143")
    gate = _gate(four)
    assert UNPLACED in gate and "Title t3" in gate and "Title t4" not in gate
    assert "behind the nearest track before it in rekordbox that stays" in gate
    said = _said(exited(sync()))
    assert UNPLACED in said and "Title t3" in said
    _stands(four, "2134", "2143")
    # Nothing left to write, so nothing is said of it again.
    assert UNPLACED not in _said(exited(sync()))
    _reads(four)
    exited(sync())
    _settled_as(four, *"2134")


@pytest.mark.parametrize("rekordbox, ends, named", (("2341", "4231", "3"), ("3124", "3142", "")))
def test_two_that_both_keep_their_place_go_where_rekordbox_has_them_or_are_named(four, rekordbox, ends, named):
    """R-3106. The sync that skipped rekordbox kept both as owed, so neither follows Tidal, whose 4 and 2 stand."""
    _reads(four, "1", "3")
    four.puts(*rekordbox)
    _skipping("rekordbox")
    _on_tidal(four, "4123")
    gate = _gate(four)
    assert [one for one in "1234" if UNPLACED in gate and f"Title t{one}" in gate] == list(named)
    for _ in range(2):
        exited(sync())
        _stands(four, ends, "4123")
    _reads(four)
    exited(sync())
    _settled_as(four, *ends)


def test_each_is_named_under_its_own_playlist(world):
    """The first pair places its row, and the second has no place for its own."""
    under = world.folder("GIG READY")
    made = []
    for name in ("First", "Second"):
        tidal = world.account.create_playlist(f"Theirs {name}")
        world.account.playlists[tidal] = ["t1", "t2", "t3", "t4"]
        made.append((tidal, world.playlist(name, *"1234", under=under)))
        exited(gated(["sync", "pair", tidal, "--rekordbox", made[-1][1]]))
    world.unreadable = {"t3", "t4"}
    for (_tidal, rekordbox), order in zip(made, ("1243", "1324"), strict=True):
        _reordered(world, rekordbox, *order)
    exited(sync())
    for tidal, _rekordbox in made:
        world.account.playlists[tidal] = ["t2", "t1", "t4", "t3"]
    said = _said(exited(sync()))
    assert said.count(UNPLACED) == 1
    assert "in 'Theirs Second' 1 could not be placed" in said, said


def test_one_left_where_tidal_lists_it_is_not_named(four):
    """Behind 1 is its place on Tidal too, so the order written is Tidal's own."""
    _reads(four, "3", "4")
    four.puts("1", "3", "2", "4")
    exited(sync())
    _on_tidal(four, "4213")
    assert UNPLACED not in _gate(four)
    exited(sync())
    _stands(four, "4213", "4213")


def test_none_is_named_where_rekordboxs_order_leads(four):
    _reads(four, "3", "4")
    four.puts("1", "3", "2", "4")
    exited(sync())
    four.puts("2", "3", "1", "4")
    assert UNPLACED not in _gate(four)
    exited(sync())
    assert "".join(four.held) == "2314"


def test_one_alone_with_no_such_place_is_named_too(four):
    """R-3106."""
    _reads(four, "3")
    four.puts("1", "3", "2", "4")
    exited(sync())
    _on_tidal(four, "2143")
    gate = _gate(four)
    assert UNPLACED in gate and "Title t3" in gate
    said = _said(exited(sync()))
    assert UNPLACED in said and "Title t3" in said
    _stands(four, "2134", "2143")
    assert UNPLACED not in _said(exited(sync()))


def test_one_beside_another_no_longer_in_the_rekordbox_playlist_is_placed_so_too(four):
    _reads(four, "1", "3")
    four.puts("1", "2", "4", "3")
    exited(sync())
    four.takes_off("rekordbox", "1")
    _on_tidal(four, "4123")
    exited(sync())
    assert four.held == ["4", "2", "3"]


@pytest.mark.parametrize("tidal, ends", (("41253", "41253"), ("41235", "41235"), ("54123", "54123")))
def test_a_track_added_on_tidal_goes_on_the_side_of_it_tidal_has(four, tidal, ends):
    _reads(four, "1", "3")
    four.puts("1", "2", "4", "3")
    exited(sync())
    four.provider.members[:] = [f"t{one}" for one in tidal]
    exited(sync())
    _stands(four, ends, tidal)


def test_a_row_only_rekordbox_holds_stays_behind_the_track_before_it(four):
    """Tidal has no match for 6, which stands between 4 and the row placed."""
    four.world.account.catalog.pop("6")
    four.puts("1", "2", "4", "6", "3", add=("6",))
    _reads(four, "1", "3")
    exited(sync())
    _on_tidal(four, "4123")
    exited(sync())
    _stands(four, "46123", "4123")


def test_the_order_a_stopped_sync_owes_tidal_places_it_so_too(four):
    """1 goes behind 2, 3 and 4 in that order, where Tidal lists 5 last, so a move of 3 since is nobody's finish."""
    _reads(four, "1", "3")
    four.puts("2", "3", "4", "1")
    exited(sync())
    _stopped(four, unread="13", rows="23415", tidal="1432")
    assert four.provider.members == ["t1", "t4", "t3", "t2", "t5"]
    _on_tidal(four, "14253")
    # 5 is ahead of 3 there since, and 1 stood between them, so it keeps behind 4 and is named.
    assert UNPLACED in _gate(four)
    for _ in range(2):
        exited(sync())
        _stands(four, "41253", "14253")
    _reads(four)
    exited(sync())
    _settled_as(four, *"41253")


@pytest.mark.parametrize(
    "leading, other, tracks, listed, late, order, homeless",
    (
        ("412", "1243", "3", "4123", "", "4123", ""),
        ("214", "1324", "3", "2143", "", "214", "3"),
        ("4", "4321", "321", "1234", "", "4321", ""),
        ("214", "13524", "35", "21435", "", "214", "35"),
        ("12", "123", "3", "3124", "", "123", ""),
        ("1245", "123", "3", "12435", "", "12435", ""),
        ("1245", "312", "3", "41235", "", "31245", ""),
        ("", "3", "3", "3", "", "3", ""),
        # Two kept behind an added one, the second listed before it, keep the order rekordbox has them in.
        ("125", "1234", "34", "12453", "", "12534", ""),
        # One of two releases stands where the first is listed, as each key of the account does.
        ("15", "13", "3", "1353", "", "135", ""),
        # R-3106. One rekordbox gained since the last sync, which it has behind and Tidal ahead.
        ("5412", "12435", "3", "54123", "5", "54123", ""),
        ("5412", "12435", "3", "54123", "", "5412", "3"),
        ("1254", "13245", "3", "12534", "5", "13254", ""),
        # It keeps rekordbox's side where Tidal has it behind, and where rekordbox has it ahead.
        ("1245", "12435", "3", "12435", "5", "12435", ""),
        ("1245", "12453", "3", "12435", "5", "12453", ""),
        ("1254", "15324", "3", "12534", "5", "1254", "3"),
    ),
)
def test_where_each_key_kept_stands(leading, other, tracks, listed, late, order, homeless):
    assert pair_merge.standing_as(leading, other, tracks, listed, late) == (tuple(order), frozenset(homeless))


# ── the finish of a stopped order that Tidal's order led (R-3107) ────────────


def _stops_owing_one(pair, *, first: str = "1243", rows: str = "12453", tidal: str = "4123", unread="13", **how) -> None:
    """Rekordbox gave one of ``unread`` its place at a whole sync, and the stop owes Tidal's to the other."""
    _reads(pair, *unread)
    pair.puts(*first)
    exited(sync())
    _stopped(pair, unread=unread, rows=rows, tidal=tidal, **how)


@LANDS
def test_a_finish_puts_the_one_kept_where_every_other_stands_as_rekordbox_has_it(four, lands):
    """The card's: rekordbox was written 4, 5, 3, 1, 2, and Tidal the same once 1 and 3 read."""
    _stops_owing_one(four, lands=lands)
    assert "".join(four.held) == "12453"
    assert UNPLACED not in _gate(four)
    for _ in range(2):
        exited(sync())
        _stands(four, "45123", "41523")
    _reads(four)
    exited(sync())
    _settled_as(four, *"45123")


@pytest.mark.parametrize("move", (1, 2))
def test_it_goes_there_too_where_the_stop_was_among_its_moves(four, move):
    _stops_owing_one(four, add=99, move=move)
    exited(sync())
    exited(sync())
    assert "".join(four.held) == "45123"
    _reads(four)
    exited(sync())
    exited(sync())
    _settled_as(four, *"45123")


def test_one_with_no_place_in_the_stopped_order_is_named(four):
    """Rekordbox has 3 between 1 and 2, and the stopped order has 2 before 1."""
    _stops_owing_one(four, first="1324", rows="51324", tidal="2143", unread="34")
    gate = _gate(four)
    assert "1 of them could not be placed in the finished order where rekordbox has them" in gate
    assert "in rekordbox that stays: ? - Title t3, and" in gate
    said = _said(exited(sync()))
    assert "1 could not be placed in that order" in said and "in rekordbox that stays: ? - Title t3" in said
    _stands(four, "52134", "52143")
    # Nothing left to write, so nothing is said of it again.
    assert UNPLACED not in _said(exited(sync()))
    _reads(four)
    exited(sync())
    _settled_as(four, *"52134")


def test_one_left_where_the_stopped_order_has_it_is_not_named(four):
    """Behind 1 is its place there too, though the moves had not brought Tidal that far."""
    _stops_owing_one(four, first="1324", rows="51324", tidal="4213", unread="34", add=99, move=1)
    exited(sync())
    assert UNPLACED not in _gate(four)
    exited(sync())
    assert "".join(four.held) == "54213"


@pytest.mark.parametrize(
    "unread, first, rows, tidal, ends",
    (
        # One alone keeps behind the row before it.
        ("3", "1324", "51324", "2143", ("52134", "52143")),
        # Both owed their place in rekordbox, each behind the row before it.
        ("13", "3124", "31245", "4123", ("34512", "41523")),
        # Rekordbox's order led the stop.
        ("13", "1243", "25143", "1234", ("25143", "12354")),
    ),
)
def test_a_finish_that_places_no_row_beside_the_one_kept_ends_as_it_did(four, unread, first, rows, tidal, ends):
    _stops_owing_one(four, first=first, rows=rows, tidal=tidal, unread=unread)
    assert UNPLACED not in _gate(four)
    exited(sync())
    _stands(four, *ends)


def test_a_row_put_in_rekordbox_since_the_stop_keeps_its_side_of_it(four):
    _stops_owing_one(four)
    four.puts(*"124536", add=("6",))
    exited(sync())
    _stands(four, "451236", "415236")


@pytest.mark.parametrize("at, ends", ((0, "465123"), (3, "451623"), (4, "451236")))
def test_a_track_added_on_tidal_since_the_stop_goes_on_the_side_of_it_the_finish_leaves(four, at, ends):
    """Put ahead of 3 there while the moves were half done, 6 stands behind it once they are finished."""
    _stops_owing_one(four, add=99, move=1)
    exited(sync())
    assert four.provider.members == ["t5", "t4", "t1", "t2", "t3"]
    four.provider.members.insert(at, "t6")
    exited(sync())
    exited(sync())
    assert "".join(four.held) == ends
