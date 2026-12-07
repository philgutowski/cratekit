"""The favourite colours: what they are, which rows carry them, and how a favourite gets one (R-228, U153, U1066).

A favourite says whose it is by its rekordbox colour (U1066): **Pink** for a
general favourite (from Tidal, made before U1066, or favourited by both Phil
and Lisa), **Blue** for Phil's and **Purple** for Lisa's. The sweep reads all
three as a favourite, and every favourite writer colours through
:func:`colour_for`, THE ONE RULE: a favourite's people, from Cratekit's record
and the row's own colour, decide its colour, and **ONLY A ROW WITH NO COLOUR OR
ONE OF THE THREE IS EVER COLOURED**. Any other colour a person chose is held,
never overwritten, though the core writer's track colour policy is OWNED.

The colours are **LOOKED UP BY NAME** inside the open that uses them. Writes go
through ``rb_writer.write_metadata_field`` on the caller's handle, inside the
caller's commit.

Layer: modules.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from cratekit.core import rb_writer
from cratekit.core.cause import Scope, refuse
from cratekit.write import trees

#: The colour names rekordbox stores on ``djmdColor.Commnt``.
PINK_COLOUR_NAME = "Pink"
BLUE_COLOUR_NAME = "Blue"
PURPLE_COLOUR_NAME = "Purple"

#: Whose a favourite is (U1066). A general favourite is nobody's in particular.
GENERAL = "general"
PHIL = "phil"
LISA = "lisa"
#: The people a phone can be assigned to, each with the colour a favourite of theirs alone takes.
PERSON_COLOURS: Mapping[str, str] = {PHIL: BLUE_COLOUR_NAME, LISA: PURPLE_COLOUR_NAME}
PEOPLE: tuple[str, ...] = tuple(PERSON_COLOURS)
#: Every kind of favourite a record holds.
KINDS: tuple[str, ...] = (GENERAL, *PEOPLE)
#: The colours a favourite may carry, and the only ones Cratekit ever writes or replaces.
FAVOURITE_COLOUR_NAMES: tuple[str, ...] = (PINK_COLOUR_NAME, *PERSON_COLOURS.values())

#: No live Pink row: the sweep refuses, a placement warns and colours nothing.
PINK_COLOUR_MISSING = "favorites-pink-colour-missing"

#: The column, and the owner the core writer registers for it at baseline.
COLUMN = "ColorID"
OWNER = rb_writer.TRACK_COLOR_POLICY.owner

_ORIGIN = ("favorites", "colour")


def kind_colour(people: Iterable[str]) -> str:
    """The colour a favourite of these people takes: one person's own, else Pink.

    Nobody named (a general favourite) and both people are Pink alike, so a
    personal favourite never turns a row Pink on its own; only the second does.
    """
    named = frozenset(people) & frozenset(PEOPLE)
    if len(named) == 1:
        return PERSON_COLOURS[next(iter(named))]
    return PINK_COLOUR_NAME


def people_of(current: str | None) -> frozenset[str]:
    """Whose favourite a row's colour says it is: Blue is Phil's, Purple Lisa's, else nobody's."""
    return frozenset(person for person, name in PERSON_COLOURS.items() if name == current)


def colour_for(current: str | None, people: Iterable[str]) -> str | None:
    """THE ONE RULE (U1066): the colour a favourite writes over ``current``, or None.

    ``current`` is the row's colour by name, None when it has none. ``people``
    is who favourited it, from Cratekit's record and this pass; the colour
    itself counts too, so a row painted Blue by hand is Phil's. A colour other
    than the three is a person's choice and is held: None, whatever the people.
    """
    if current is not None and current not in FAVOURITE_COLOUR_NAMES:
        return None
    wanted = kind_colour(frozenset(people) | people_of(current))
    return None if wanted == current else wanted


def _live_colour_id(db: Any, name: str) -> str | None:
    for row in db.get_color(Commnt=name):
        if not trees.soft_delete_marker(row):
            return str(row.ID)
    return None


def pink_colour_id(db: Any) -> str:
    """The live ColourID named Pink inside an already open library, or a refusal."""
    found = _live_colour_id(db, PINK_COLOUR_NAME)
    if found is not None:
        return found
    raise refuse(
        PINK_COLOUR_MISSING,
        "the library's colour table has no live row named Pink, so this sweep "
        "cannot tell which rows are pink and would report complete over rows "
        "it never considered",
        steps=(
            "restore the Pink colour in rekordbox, or colour one row pink so "
            "the table carries it again",
        ),
        scope=Scope.RUN,
        origin=_ORIGIN,
    )


def favourite_colour_ids(db: Any, pink: str | None = None) -> dict[str, str]:
    """Each favourite colour's live ColourID by name; Pink from ``pink`` when given.

    Pink is required, as :func:`pink_colour_id` refuses; Blue or Purple with no
    live row is left out, so no row is read as that person's or coloured so.
    """
    found = {PINK_COLOUR_NAME: pink if pink else pink_colour_id(db)}
    for name in PERSON_COLOURS.values():
        live = _live_colour_id(db, name)
        if live is not None:
            found[name] = live
    return found


def pink_content_ids(db: Any) -> tuple[str, ...]:
    """Every live content id coloured pink in ``db``, ordered as the binding yields them."""
    return _coloured(db, frozenset({pink_colour_id(db)}))


def favourite_content_ids(db: Any) -> tuple[str, ...]:
    """Every live content id a favourite colour marks, Pink, Blue or Purple (U1066), in binding order.

    Refuses as :func:`pink_colour_id` does when the table has no live Pink row.
    """
    return _coloured(db, frozenset(favourite_colour_ids(db).values()))


def _coloured(db: Any, ids: frozenset[str]) -> tuple[str, ...]:
    return tuple(
        str(row.ID)
        for row in db.get_content()
        if not trees.soft_delete_marker(row) and str(getattr(row, COLUMN, "") or "") in ids
    )


def is_uncoloured(value: Any) -> bool:
    """Whether a row's colour reads as unset, by the core writer's own definition."""
    return value in rb_writer.FIELD_EMPTIES[COLUMN]


def find_row(db: Any, content_id: str) -> Any | None:
    """The content row, a pending-insert instance the session holds first, else loaded.

    THE SESSION'S PENDING INSERTS FIRST, since a landing colours rows it made in
    this commit, which no query reaches until the flush. Only ``session.new``:
    a get by primary key already hands back a loaded instance, and walking the
    identity map made a large backfill quadratic.
    """
    wanted = str(content_id)
    for row in getattr(getattr(db, "session", None), "new", ()):
        table = getattr(getattr(row, "__table__", None), "name", "")
        if table == rb_writer.CONTENT_TABLE and str(getattr(row, "ID", "")) == wanted:
            return row
    return db.get_content(ID=wanted)


def colour_name(db: Any, colour_id: str) -> str:
    """The display name of a colour row, or its identifier when the table lacks it."""
    row = db.get_color(ID=str(colour_id))
    return str(colour_id) if row is None else str(getattr(row, "Commnt", "") or colour_id)


@dataclass(frozen=True, slots=True)
class Held:
    """A row a placement would have coloured and did not, because a person already had."""

    content_id: str
    title: str
    colour: str

    def said(self) -> str:
        return f"{self.title or self.content_id} ({self.colour})"


@dataclass(frozen=True, slots=True)
class Sorted:
    """Rows to colour Pink, rows held with another colour, rows coloured already, and recolours.

    ``moves`` (U1066) are ``(content id, colour id, colour name)``: each row a person's
    favourite colours other than by the Pink fill, one with no colour taking
    Blue or Purple, or one of the three taking another of them.
    """

    to_colour: tuple[str, ...]
    held: tuple[Held, ...]
    already: tuple[str, ...]
    moves: tuple[tuple[str, str, str], ...] = ()


def sort_rows(
    db: Any,
    pink: str,
    content_ids: Iterable[str],
    *,
    people: Mapping[str, Iterable[str]] | None = None,
) -> Sorted:
    """Each row by what :func:`colour_for` makes of its colour and its people, a row not found left out.

    ``people`` names who favourited a row (U1066); a row it does not name is a
    general favourite. READ LIVE ON THE PLANNING HANDLE, so the digest carries
    which rows a plan colours and an approval given before a row was coloured by
    hand is stale. A colour the rule wants that the table has no live row for
    is held with a reason, the row placed and its colour left alone.
    """
    palette = favourite_colour_ids(db, pink)
    names = {colour_id: name for name, colour_id in palette.items()}
    people = people or {}
    to_colour: list[str] = []
    held: list[Held] = []
    already: list[str] = []
    moves: list[tuple[str, str, str]] = []
    seen: set[str] = set()
    for content_id in content_ids:
        key = str(content_id)
        if key in seen:
            continue
        seen.add(key)
        row = find_row(db, key)
        if row is None:
            continue
        current = getattr(row, COLUMN, None)
        title = str(getattr(row, "Title", "") or "")
        if is_uncoloured(current):
            now = None
        elif str(current) in names:
            now = names[str(current)]
        else:
            held.append(Held(key, title, colour_name(db, str(current))))
            continue
        wanted = colour_for(now, people.get(key, ()))
        if wanted is None:
            already.append(key)
        elif wanted not in palette:
            held.append(Held(key, title, f"{now or 'no colour'}, the table has no live {wanted} row"))
        elif now is None and wanted == PINK_COLOUR_NAME:
            to_colour.append(key)
        else:
            moves.append((key, palette[wanted], wanted))
    return Sorted(
        to_colour=tuple(to_colour), held=tuple(held), already=tuple(already), moves=tuple(moves)
    )


def write_pink(db: Any, pink: str, content_ids: Sequence[str]) -> tuple[str, ...]:
    """Colour each named row Pink, through the policy, and say which rows took it. DOES NOT COMMIT.

    A row not found, or whose colour is no longer unset, is left: the policy is
    OWNED, so the fill only rule is checked again here on the write path.
    """
    written: list[str] = []
    for content_id in content_ids:
        row = find_row(db, str(content_id))
        if row is None or not is_uncoloured(getattr(row, COLUMN, None)):
            continue
        if rb_writer.write_metadata_field(row, OWNER, COLUMN, pink) is rb_writer.Decision.WRITE:
            written.append(str(content_id))
    return tuple(written)


def write_moves(
    db: Any, moves: Sequence[tuple[str, ...]], favourite_ids: Iterable[str]
) -> tuple[str, ...]:
    """Recolour each ``(content id, colour id, ...)``, through the policy, and say which took it (U1066). DOES NOT COMMIT.

    ONLY AMONG THE FAVOURITE COLOURS, checked again here on the write path: a
    row whose colour is now neither unset nor one of ``favourite_ids``, or a
    target outside them, is left, whatever the plan said.
    """
    allowed = frozenset(str(one) for one in favourite_ids)
    written: list[str] = []
    for content_id, target, *_name in moves:
        row = find_row(db, str(content_id))
        if row is None or str(target) not in allowed:
            continue
        current = getattr(row, COLUMN, None)
        if not (is_uncoloured(current) or str(current) in allowed) or str(current) == str(target):
            continue
        if rb_writer.write_metadata_field(row, OWNER, COLUMN, str(target)) is rb_writer.Decision.WRITE:
            written.append(str(content_id))
    return tuple(written)


__all__ = [
    "BLUE_COLOUR_NAME",
    "COLUMN",
    "FAVOURITE_COLOUR_NAMES",
    "GENERAL",
    "Held",
    "KINDS",
    "LISA",
    "OWNER",
    "PEOPLE",
    "PERSON_COLOURS",
    "PHIL",
    "PINK_COLOUR_MISSING",
    "PINK_COLOUR_NAME",
    "PURPLE_COLOUR_NAME",
    "Sorted",
    "colour_for",
    "colour_name",
    "favourite_colour_ids",
    "favourite_content_ids",
    "find_row",
    "is_uncoloured",
    "kind_colour",
    "people_of",
    "pink_colour_id",
    "pink_content_ids",
    "sort_rows",
    "write_moves",
    "write_pink",
]
