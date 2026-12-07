"""U1066: a favourite says whose it is, Pink for general, Blue for Phil, Purple for Lisa.

The rule first, pure; then the placement on a disposable library, the one
writer every favourite verb shares; then the readers that take a favourite
from its colour."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from cratekit.favorites import colour, placement
from tests.test_favorites_placement import SOURCE, _home, _month, _place
from tests.test_genre_favorites import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_genre_favorites import (
    _release_process_locks as _release_process_locks,  # noqa: PLC0414
)
from tests.test_genre_favorites import cfg as cfg  # noqa: PLC0414
from tests.test_genre_favorites import db as db  # noqa: PLC0414
from tests.test_genre_favorites import library as library  # noqa: PLC0414

PINK, BLUE, PURPLE, RED = "Pink", "Blue", "Purple", "Red"
PHIL, LISA, GENERAL = colour.PHIL, colour.LISA, colour.GENERAL
NOV = datetime(2026, 11, 3, 12, 0, tzinfo=timezone.utc)

# The rule, pure


@pytest.mark.parametrize(
    ("current", "people", "wanted"),
    [
        (None, {PHIL}, BLUE),  # an uncoloured row favourited by Phil's phone turns Blue
        (PINK, {LISA}, PURPLE),  # a Pink row favourited by Lisa's phone turns Purple
        (BLUE, {LISA}, PINK),  # a Blue row then favourited by Lisa turns Pink
        (PURPLE, {PHIL}, PINK),
        (None, set(), PINK),  # a general favourite fills an uncoloured row Pink
        (None, {GENERAL}, PINK),  # a phone with no person writes Pink
        (None, {PHIL, LISA}, PINK),  # both at once is Pink
        (PINK, {PHIL, LISA}, None),  # a row both favourited stays Pink on a repeat
        (PINK, {PHIL, LISA, GENERAL}, None),
        (PINK, set(), None),  # a general favourite never moves a favourite colour
        (BLUE, set(), None),
        (PURPLE, {GENERAL}, None),
        (BLUE, {PHIL}, None),
        (PURPLE, {LISA}, None),
        (RED, {PHIL}, None),  # any other colour a person chose is held
        (RED, set(), None),
        ("Green", {PHIL, LISA}, None),
    ],
)
def test_the_rule_gives_each_favourite_the_colour_of_whose_it_is(current, people, wanted):
    assert colour.colour_for(current, people) == wanted


def test_a_personal_favourite_never_turns_a_row_pink_on_its_own():
    """Only the other person's colour makes Pink: a second person, never the first."""
    for person, own in colour.PERSON_COLOURS.items():
        for current in (None, PINK, own):
            assert colour.colour_for(current, {person}) in (None, own)


def test_the_colours_are_pink_blue_and_purple_and_the_people_two():
    assert colour.FAVOURITE_COLOUR_NAMES == (PINK, BLUE, PURPLE)
    assert dict(colour.PERSON_COLOURS) == {PHIL: BLUE, LISA: PURPLE}
    assert colour.KINDS == (GENERAL, PHIL, LISA)
    assert colour.people_of(BLUE) == {PHIL} and colour.people_of(PURPLE) == {LISA}
    assert colour.people_of(PINK) == frozenset() and colour.people_of(None) == frozenset()


# The placement, on a disposable library

IDS = {PINK: "1", RED: "2", BLUE: "3", PURPLE: "4"}


def _table(db, *names: str) -> None:
    from pyrekordbox.db6 import tables

    from tests.test_rb_writer_db import _row
    for name in names or tuple(IDS):
        code = int(IDS[name])
        db.session.add(_row(tables.DjmdColor, ID=IDS[name], ColorCode=code, SortKey=code, Commnt=name))
    db.session.commit()


def _paint(db, row: str, name: str) -> None:
    db.get_content(ID=row).ColorID = IDS[name]
    db.session.commit()


def _named(db, row: str) -> str | None:
    value = getattr(db.get_content(ID=row), "ColorID", None)
    if colour.is_uncoloured(value):
        return None
    return {colour_id: name for name, colour_id in IDS.items()}[str(value)]


def _planned(db, rows, people, *, recolour=()):
    home = placement.resolve_home(db, SOURCE)
    hearts = [(row, NOV, f"track {row}") for row in rows]
    return home, placement.plan_placements(db, home, hearts, recolour=recolour, people=people)


def _written(db, rows, people, *, recolour=()):
    home, plan = _planned(db, rows, people, recolour=recolour)
    placed = _place(
        db, [(one.content_id, one.month) for one in plan.placements if one.adds], home,
        pink=plan.pink, to_colour=plan.to_colour, held=plan.held, moves=plan.moves,
    )
    return plan, placed


def test_each_person_colours_a_row_by_the_rule_and_only_those_rows(cfg, db):
    _table(db)
    _home(db)
    for row, name in (("2", PINK), ("3", BLUE), ("4", RED), ("5", PURPLE)):
        _paint(db, row, name)
    people = {"1": {PHIL}, "2": {LISA}, "3": {LISA}, "4": {PHIL}, "5": set(), "6": {GENERAL}}
    plan, placed = _written(db, ["1", "2", "3", "4", "5", "6"], people)
    assert [(row, name) for row, _id, name in plan.moves] == [
        ("1", BLUE), ("2", PURPLE), ("3", PINK)
    ]
    assert plan.to_colour == ("6",), "a phone with no person fills Pink"
    assert [one.content_id for one in plan.held] == ["4"], "Red is held"
    assert plan.colours == 4 and plan.identity()["moves"] == [list(one) for one in plan.moves]
    assert placed.recoloured == ("1", "2", "3") and placed.coloured == ("6",)
    assert placed.colour_writes == 4
    assert [_named(db, row) for row in "123456"] == [BLUE, PURPLE, PINK, RED, PURPLE, PINK]
    # Every row is placed whatever its colour, the held Red one included.
    assert placement.members(db, placement.resolve_home(db, SOURCE).source_id) == set("123456")
    assert "3 row(s) recoloured by whose favourite each is" in placed.said()
    assert placed.to_json()["recoloured"] == ["1", "2", "3"]


def test_a_general_favourite_reads_blue_and_purple_as_placed_and_holds_nothing(cfg, db):
    """A row painted Purple by hand is Lisa's favourite: placed as any other, its colour kept."""
    _table(db)
    _home(db)
    _paint(db, "3", BLUE)
    _paint(db, "4", PURPLE)
    plan, placed = _written(db, ["3", "4"], None)
    assert plan.moves == () and plan.to_colour == () and plan.held == ()
    assert placed.colour_writes == 0
    assert (_named(db, "3"), _named(db, "4")) == (BLUE, PURPLE)
    assert placement.members(db, placement.resolve_home(db, SOURCE).source_id) == {"3", "4"}


def test_a_row_placed_already_takes_only_its_colour_move(cfg, db):
    _table(db)
    folder, _source = _home(db, "5")
    _month(db, folder, "2026-11", "5")
    _paint(db, "5", PINK)
    plan, placed = _written(db, [], {"5": {PHIL}}, recolour=[("5", "five")])
    assert plan.adds == 0 and plan.writes and plan.recolour == ()
    assert [(row, name) for row, _id, name in plan.moves] == [("5", BLUE)]
    assert placed.added == 0 and placed.recoloured == ("5",) and _named(db, "5") == BLUE


def test_a_person_whose_colour_the_table_lacks_is_held_with_the_reason_and_still_placed(cfg, db):
    _table(db, PINK, RED)
    _home(db)
    plan, placed = _written(db, ["1"], {"1": {PHIL}})
    assert plan.moves == () and plan.to_colour == ()
    assert [one.colour for one in plan.held] == ["no colour, the table has no live Blue row"]
    assert _named(db, "1") is None and placed.added == 2


def test_the_write_moves_only_among_the_favourite_colours_whatever_it_is_handed(cfg, db):
    """The write path checks the rule again: a row painted Red after the plan, or a target
    outside the three, is left."""
    _table(db)
    _home(db)
    _paint(db, "1", RED)
    allowed = colour.favourite_colour_ids(db).values()
    written = colour.write_moves(
        db, [("1", IDS[BLUE], BLUE), ("2", IDS[RED], RED), ("3", IDS[PURPLE], PURPLE)], allowed
    )
    db.session.commit()
    assert written == ("3",)
    assert (_named(db, "1"), _named(db, "2"), _named(db, "3")) == (RED, None, PURPLE)


def test_a_move_that_does_not_read_back_is_a_disagreement(cfg, db):
    from cratekit.favorites import backfill

    _table(db)
    _home(db)
    _home_plan = _planned(db, ["1"], {"1": {LISA}})[1]
    plan = backfill.BackfillPlan(hearts=(), placements=_home_plan)
    placed = _place(db, [("1", "2026-11")], pink=_home_plan.pink)  # the move never written
    problems = backfill._read_back(db, placed, plan)
    assert any("do not read the colour of whose favourite they are: 1" in one for one in problems)


# The readers


def test_the_sweep_reads_pink_blue_and_purple_as_favourites_and_no_other_colour(cfg, db):
    _table(db)
    for row, name in (("1", PINK), ("2", BLUE), ("3", PURPLE), ("4", RED)):
        _paint(db, row, name)
    assert set(colour.favourite_content_ids(db)) == {"1", "2", "3"}
    assert colour.pink_content_ids(db) == ("1",)


def test_the_sweep_without_a_blue_row_reads_pink_and_purple(cfg, db):
    _table(db, PINK, PURPLE, RED)
    _paint(db, "1", PURPLE)
    _paint(db, "2", RED)
    assert colour.favourite_content_ids(db) == ("1",)
