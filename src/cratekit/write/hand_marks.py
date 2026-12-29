"""Which of a file's fields a person set by hand: the one rule every writer asks (U1025).

Phillip's rule of 2026-12-01: A VALUE A PERSON SET IS NEVER OVERWRITTEN BY AN
AUTOMATIC PASS. A value set by hand lives in the file with a hand mark beside
it, a tag named for the field with ``hand`` after it, whose value is the day it
was set. A writer that a person drives (``tag set``, the phone's answers
through ``swipe apply``, ``tag suggest --set``) writes the mark with the value;
every automatic writer of the field asks :func:`is_hand_set` and leaves a
marked file with the reason :data:`SET_BY_HAND`. The mark is in the file, so it
moves with the file when routing moves it and needs no store of its own.

AN UNREADABLE MARK IS READ AS A MARK. A file whose tags cannot be read is not a
file that holds none (``core.tags.TagReadFailed``), and a sweep that read the
failure as absence would write over a value a person set. A writer may ask
:func:`read_mark` instead, to tell the two apart: ``analyze restamp`` fails an
unreadable file rather than report it set by hand (U1024), and writes neither.

A later hand set field joins :data:`MARKS` and nothing else changes here. The
energy level joined it with U1024: a phone's band answer applied by ``swipe
apply`` or set with ``tag energy`` (U1244), which a landing's analysis and
``analyze restamp`` then leave.

``peak`` joined it with U1125, and it is a field that is nothing but its mark:
the Peak band is one no energy level files a track into, so a track is Peak
exactly when a person marked it (``tag peak``), and the mark's presence is
the value. No automatic pass writes or clears it, and routing files a marked
track Peak whatever its energy level, which the mark never changes.

Layer: write. It reads one file's tags and writes none.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date
from pathlib import Path
from types import MappingProxyType

from cratekit.core import tags

#: Each field a person can set by hand, and the tag that marks it so.
MARKS: Mapping[str, str] = MappingProxyType(
    {"genre": "genrehand", "energylevel": "energyhand", "peak": "peakhand"}
)

#: The reason an automatic writer gives for a marked file it leaves.
SET_BY_HAND = "set-by-hand"


def mark_of(field: str) -> str:
    """The tag that marks ``field`` as set by hand. Refuses a field with no mark,
    so a writer cannot ask about one nobody marks and read the silence as no."""
    try:
        return MARKS[field]
    except KeyError:
        raise ValueError(f"{field!r} has no hand mark; marked fields: {sorted(MARKS)}") from None


def stamp(day: date) -> str:
    """The mark's value for a field set by hand on ``day``."""
    return day.isoformat()


def read_mark(path: Path, field: str) -> str | None:
    """The file's mark for ``field``: its text, blank when the file carries none,
    or None when the file's tags could not be read."""
    name = mark_of(field)
    try:
        read = tags.read_tags_checked(path, (name,))
    except (tags.TagReadFailed, ValueError, OSError):
        return None
    return str(read[name] or "")


def is_hand_set(path: Path, field: str) -> bool:
    """Whether a person set the file's ``field``: it carries the mark, or its tags
    could not be read (the module docstring says why)."""
    return read_mark(path, field) != ""


__all__: Sequence[str] = ("MARKS", "SET_BY_HAND", "is_hand_set", "mark_of", "read_mark", "stamp")
