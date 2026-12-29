"""Each file a landing brought in whose row the rekordbox database no longer holds (R-3304).

A restore to before a landing takes its rows out of the collection and moves no
file, so the file stays in the library with no row, and nothing lands it again by
itself: ``crate intake land`` refuses a folder the library owns. ``crate intake
file`` adds the row of a file already there, so that is the command each is named with.

TOLD BY THE DELETION PASS'S OWN RULE (:func:`cratekit.deletion.library.landed_absences`),
so a row removed by hand from a landing that stands, or one a recorded removal took,
is none of these, nor is a file landed again whose later row was taken out. A landing with no playlist of its own whose every row is gone cannot
be told from one removed by hand, and is given here too, so a reader says what is
there and never why.

Layer: modules. Reads, writes nothing.
"""

from __future__ import annotations

import functools
import shlex
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from cratekit.core import config, locations, rb_writer


@dataclass(frozen=True, slots=True)
class Undone:
    """One such file: ``there`` where it still stands, ``row`` the live row that holds it again.

    ``path`` is as the landing recorded it where no rule maps that to this machine.
    """

    path: Path
    artist: str
    title: str
    there: bool
    row: str = ""

    @property
    def command(self) -> str:
        """What adds its row to the collection again."""
        return shlex.join(["crate", "intake", "file", str(self.path)])

    def said(self) -> str:
        return f"{' - '.join(one for one in (self.artist, self.title) if one)}: {self.command}"


def undone(
    cfg: config.Config,
    db: Any,
    details: Iterable[Mapping[str, Any]],
    *,
    rows_on: Callable[[Any, config.Config, list[Path]], Mapping[str, str]],
) -> tuple[Undone, ...]:
    """Every such file the session records' ``details`` name, by path, the later landing's words kept.

    ``rows_on`` is ``native.content_ids_for``, handed in so this module joins no import circle.
    """
    from cratekit.deletion import library  # noqa: PLC0415 - deletion is toggleable

    details = tuple(details)
    if not any(library.LANDED_ROWS_KEY in one for one in details):
        return ()
    identity = library.database_identity(db)
    held = _uuids(db)
    taken = {
        row.content_id
        for row in library.recorded_removals(details, database_identity=identity, present=held)
    }
    playlists = functools.cache(lambda: library.playlist_ids(db.get_playlist()))
    read = library.landed_absences(
        details,
        database_identity=identity,
        present=held.keys() | taken,
        uuids=held,
        playlist_held=lambda one: one in playlists(),
        recorded=taken,
    )
    rules = [locations.PrefixRule(*pair) for pair in cfg.resolved_prefix_map()]
    named: dict[Path, Mapping[str, Any]] = {}
    again: set[Path] = set()
    for content_id, columns in read.lost.items():
        recorded = str(columns.get("FolderPath") or "")
        at = locations.resolve_recorded_path(recorded, root=cfg.library.root, prefix_map=rules)
        path = Path(at.path or recorded)
        named[path] = columns
        if read.latest.get(recorded, content_id) not in read.lost:
            again.add(path)
    rows = rows_on(db, cfg, list(named))
    return tuple(
        Undone(
            path=path,
            artist=str(columns.get("ArtistName") or ""),
            title=str(columns.get("Title") or path.stem),
            there=path.is_file(),
            row=rows.get(str(path), ""),
        )
        for path, columns in named.items()
        if str(path) in rows or path not in again
    )


def _uuids(db: Any) -> dict[str, str]:
    """Every content row's UUID by its id, live or marked removed."""
    from sqlalchemy import text  # noqa: PLC0415

    found = db.session.execute(text(f"SELECT ID, UUID FROM {rb_writer.CONTENT_TABLE}")).fetchall()
    return {str(content_id): str(uuid or "") for content_id, uuid in found}
