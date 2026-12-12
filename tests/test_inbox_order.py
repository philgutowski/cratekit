"""U1119: the order INBOX and INBOX / Old read in, as one pure function names it."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from cratekit.intake import inbox_order
from cratekit.intake.inbox_order import FIRST, HELD, LAST, SORTED, Child

DAY = datetime(2026, 12, 1, 9, 0)


def _row(playlist_id: str, name: str, seq: int, *, kind: int | None = 0, days: int | None = 0):
    created = DAY + timedelta(days=days) if days is not None else None
    return SimpleNamespace(ID=playlist_id, Name=name, Seq=seq, Attribute=kind, created_at=created)


def _child(playlist_id: str, seq: int, *, role: str = SORTED, days: int | None = 0) -> Child:
    created = DAY + timedelta(days=days) if days is not None else None
    return Child(playlist_id, role, created, seq)


def test_analyze_goes_first_old_last_and_the_batches_newest_first_between_them():
    rows = [
        _row("10", "Old", 1, kind=1),
        _row("11", "2026-12-01 a", 2, days=0),
        _row("12", "Analyze", 3),
        _row("13", "2026-12-03 c", 4, days=2),
        _row("14", "2026-12-02 b", 5, days=1),
    ]
    children = [inbox_order.child(row, first="Analyze", last="Old") for row in rows]
    assert [one.role for one in children] == [LAST, SORTED, FIRST, SORTED, SORTED]
    assert inbox_order.target(children) == ("12", "13", "14", "11", "10")


def test_old_has_no_pins_so_a_folder_named_old_and_a_playlist_named_analyze_sort_as_any_other():
    rows = [_row("1", "Analyze", 1, days=0), _row("2", "later", 2, days=3)]
    children = [inbox_order.child(row) for row in rows]
    assert [one.role for one in children] == [SORTED, SORTED]
    assert inbox_order.target(children) == ("2", "1")


def test_a_tie_on_created_goes_to_the_higher_identifier_never_to_the_position():
    children = [_child("5", 1), _child("3", 2), _child("4", 2), _child("9", 1)]
    assert inbox_order.target(children) == ("9", "5", "4", "3")


def test_an_order_with_ties_is_its_own_fixed_point_so_a_second_run_moves_nothing():
    children = [_child("5", 1), _child("3", 2), _child("4", 2), _child("9", 7)]
    order = inbox_order.target(children)
    renumbered = [_child(key, place) for place, key in enumerate(order, start=1)]
    assert inbox_order.target(renumbered) == order
    assert inbox_order.repositioned(renumbered, order) == ()


def test_identifiers_compare_as_numbers_not_as_text():
    assert inbox_order.target([_child("9", 1), _child("10", 1)]) == ("10", "9")


def test_a_row_with_no_creation_time_reads_oldest():
    children = [_child("1", 5, days=None), _child("2", 1, days=-300)]
    assert inbox_order.target(children) == ("2", "1")


def test_an_aware_creation_time_is_read_on_the_same_local_clock():
    aware = (DAY + timedelta(hours=1)).astimezone(timezone.utc)
    row = SimpleNamespace(ID="1", Name="x", Seq=1, Attribute=0, created_at=aware)
    assert inbox_order.child(row).created == DAY + timedelta(hours=1)


def test_a_held_child_keeps_its_slot_and_the_batches_fill_the_others():
    children = [
        _child("1", 1, days=0),
        _child("2", 2, role=HELD, days=9),
        _child("3", 3, days=5),
        _child("4", 4, days=3),
    ]
    assert inbox_order.target(children) == ("3", "2", "4", "1")


def test_a_folder_other_than_old_a_smart_playlist_and_a_row_of_no_kind_are_held():
    rows = [_row("1", "Mine", 1, kind=1), _row("2", "Smart", 2, kind=4), _row("3", "?", 3, kind=None)]
    assert [inbox_order.child(row, first="Analyze", last="Old").role for row in rows] == [HELD] * 3


def test_two_pinned_first_keep_their_order_and_live_rows_sharing_a_seq_read_by_identifier():
    children = [
        _child("7", 2, role=FIRST),
        _child("6", 2, role=FIRST),
        _child("8", 1, role=LAST),
        _child("9", 44, days=1),
    ]
    assert inbox_order.target(children) == ("6", "7", "9", "8")


def test_repositioned_names_each_row_whose_seq_is_not_its_place():
    children = [_child("1", 1), _child("2", 3), _child("3", 3)]
    assert inbox_order.repositioned(children, ("1", "2", "3")) == ("2",)
    assert inbox_order.repositioned(children, ("3", "1", "2")) == ("3", "1")


def test_an_empty_folder_has_an_empty_order():
    assert inbox_order.target([]) == ()
