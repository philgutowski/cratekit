"""The order INBOX and its Archive's years read in, newest batch on top (U1119, U1120).

PURE: rows in, the target order out. A folder's LIVE children are ordered,
removed rows never read. In INBOX, the playlist every landing fills with the
rows awaiting analysis comes first and the Archive folder last; between them
every ordinary playlist reads newest first by when it was created, or, for one a
later landing added tracks to, by that landing (U1217), a tie going to the
higher identifier. A year of the Archive has no pins. A node
that is not an ordinary playlist (a folder other than Archive, a smart playlist, a
row of no recorded kind) is never sorted among the batches: it keeps its slot.

A TIE IS NEVER BROKEN BY THE CURRENT POSITION (U1119), though the brief named the
higher ``Seq`` first: the renumbering puts the higher of two tied rows first, so
on the next read it holds the lower ``Seq`` and the pair would swap on every run,
each a gate left waiting. The identifier is the same before and after.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from cratekit.core import rb_writer

#: What each live child is to the order: pinned first, pinned last, sorted, or held in its slot.
FIRST = "first"
LAST = "last"
SORTED = "sorted"
HELD = "held"
#: The Old folder beside Archive, read just above it until a person removes it (U1120).
BEFORE_LAST = "before last"


@dataclass(frozen=True, slots=True)
class Child:
    """One live child of a folder, as the order reads it."""

    playlist_id: str
    role: str
    #: When it was created, or last gained a landing's tracks (U1217), naive and
    #: local, or None when the row records none.
    created: datetime | None
    #: Its position now, ``Seq``, 0 when the row records none.
    seq: int


#: The Archive folder's name before U1120: Phillip renamed INBOX / Old Archive on 2026-12-12.
LEGACY_OLD = "Old"

#: What a declared ``Old`` is read as, the shipped template's display since U1120.
ARCHIVE = "Archive"


def archive_display(declared: Any) -> str | None:
    """The name of INBOX's Archive folder, ``None`` when no ``[intake_old]`` is declared.

    THE ONE READING OF IT (U1120): an active taxonomy copied before U1120 still
    declares ``Old``, which reads as Archive, so every INBOX reader names the
    folder the rotation leaves there whatever the copy says.
    """
    node = getattr(declared, "intake_old", None)
    if node is None:
        return None
    return ARCHIVE if node.display == LEGACY_OLD else str(node.display)


def _number(value: Any) -> int:
    try:
        return int(value or 0)
    except (TypeError, ValueError):
        return 0


def _local(value: Any) -> datetime | None:
    """A creation time as one clock: an aware value is read in local time, naive as given."""
    if not isinstance(value, datetime):
        return None
    return value.astimezone().replace(tzinfo=None) if value.tzinfo is not None else value


def _identifier(playlist_id: str) -> tuple[int, int, str]:
    """An identifier's place among others: numbers by value, before any that is not one."""
    return (0, int(playlist_id), "") if playlist_id.isdigit() else (1, 0, playlist_id)


def child(
    row: Any, *, first: str | None = None, last: str | None = None,
    raised: Mapping[str, datetime] | None = None,
) -> Child:
    """A live row as a :class:`Child`. ``first`` names the ordinary playlist pinned first,
    ``last`` the folder pinned last, both by name; ``None`` pins nothing.

    A FOLDER NAMED :data:`LEGACY_OLD` beside a ``last`` of another name is the
    Archive's old name (U1120): it reads just above the folder pinned last, so a
    landing leaves INBOX in order whether the rotation has renamed it yet or not.
    ``raised`` is when a playlist last gained a landing's tracks, by identifier,
    :func:`inbox_join.raised`'s answer, which wins over an earlier creation.
    """
    name = str(getattr(row, "Name", "") or "")
    if rb_writer.is_folder(row):
        if last is not None and name == last:
            role = LAST
        elif last is not None and last != LEGACY_OLD and name == LEGACY_OLD:
            role = BEFORE_LAST
        else:
            role = HELD
    elif rb_writer.is_plain_playlist(row):
        role = FIRST if first is not None and name == first else SORTED
    else:
        role = HELD
    created, later = _local(getattr(row, "created_at", None)), (raised or {}).get(str(row.ID))
    if later is not None and (created is None or later > created):
        created = later
    return Child(str(row.ID), role, created, _number(row.Seq))


def current(children: Iterable[Child]) -> list[Child]:
    """The children in the order they read now: by position, then identifier."""
    return sorted(children, key=lambda one: (one.seq, _identifier(one.playlist_id)))


def _age(one: Child) -> tuple[bool, datetime, tuple[int, int, str]]:
    """The sort key read largest first. NO CREATION TIME READS OLDEST: a row that
    cannot say when it came is never put on top."""
    return (one.created is not None, one.created or datetime.min, _identifier(one.playlist_id))


def target(children: Sequence[Child]) -> tuple[str, ...]:
    """The identifiers in the order the folder should read, each once.

    The pinned first in their current order, then the middle, then the folder
    read before last, then the pinned last. In the middle a held child keeps its
    index and the sorted ones fill the other indices newest first.
    """
    now = current(children)
    first = [one for one in now if one.role == FIRST]
    before_last = [one for one in now if one.role == BEFORE_LAST]
    last = [one for one in now if one.role == LAST]
    middle = [one for one in now if one.role in (SORTED, HELD)]
    ordered = iter(sorted((one for one in middle if one.role == SORTED), key=_age, reverse=True))
    placed = [one if one.role == HELD else next(ordered) for one in middle]
    return tuple(one.playlist_id for one in (*first, *placed, *before_last, *last))


def repositioned(children: Sequence[Child], order: Sequence[str]) -> tuple[str, ...]:
    """Each child whose position the order changes, its ``Seq`` now not its place 1 to N."""
    seq = {one.playlist_id: one.seq for one in children}
    return tuple(key for place, key in enumerate(order, start=1) if seq.get(key) != place)


__all__ = [
    "ARCHIVE", "BEFORE_LAST", "FIRST", "HELD", "LAST", "LEGACY_OLD", "SORTED", "Child",
    "archive_display",
    "child", "current", "repositioned", "target",
]
