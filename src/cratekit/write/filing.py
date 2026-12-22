"""What filing tracks into a tree would write, read before it is written (U1194).

A plan names where each file goes. Whether that writes anything depends on the
library: a file with no collection row is skipped, one its playlist already
holds adds nothing, and a playlist with a gap in its numbering has the rows it
already holds moved as the commit closes it up (U958). A rehearsal covers a
live write only when all of that is the same, so a rehearsal of a folder
nobody had imported is no rehearsal of it once somebody has.

Reads only, on the handle it is given. The playlists a filing could go into are
every one the writer's own find could answer for the pair, removed or not
(:func:`found`), which :mod:`cratekit.adopt.filing_rule` reads by too.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

from cratekit.core import rb_writer
from cratekit.write import numbers

#: A placement the write makes a membership for.
ADDS = "a new membership"

#: A placement every playlist it could go into already holds.
HELD = "already there"


@dataclass(frozen=True, slots=True)
class Wanted:
    """One placement as its write asks for it, its row resolved or the reason it has none."""

    folder: str
    sub: str
    path: str
    content_id: str | None
    why_not: str = ""


@dataclass(frozen=True, slots=True)
class Filing:
    """What the write would do: each placement's own line, and each held membership moved."""

    #: ``(tree, playlist, path, what the write does)``, in the plan's order.
    lines: tuple[tuple[str, str, str, str], ...] = ()
    #: ``(playlist id, membership id, place now, place after)`` for each gap closed.
    gaps: tuple[tuple[str, str, int, int], ...] = ()

    def __add__(self, other: Filing) -> Filing:
        return Filing((*self.lines, *other.lines), (*self.gaps, *other.gaps))

    @property
    def plain(self) -> bool:
        """Whether every placement is a new membership and nothing held moves."""
        return not self.gaps and all(line[3] == ADDS for line in self.lines)


def found(db: Any, root_id: str, folder: str, sub: str) -> list[str]:
    """Every playlist the writer's find could answer for one pair, under the root, removed or not."""
    parents = {
        str(row.ID) for row in db.get_playlist(Name=folder)
        if rb_writer.is_folder(row) and str(getattr(row, "ParentID", "")) == str(root_id)
    }
    return [
        str(row.ID) for row in db.get_playlist(Name=sub)
        if not rb_writer.is_folder(row) and str(getattr(row, "ParentID", "")) in parents
    ]


def _members(db: Any, playlist_id: str) -> frozenset[str]:
    """Every row a playlist holds live."""
    return frozenset(
        str(song.ContentID) for song in db.get_playlist_songs(PlaylistID=playlist_id)
        if not rb_writer.membership_removed(song)
    )


def read(db: Any, *, tree_id: str, root_id: str, wanted: Iterable[Wanted]) -> Filing:
    """What filing ``wanted`` under ``root_id`` writes, read on ``db`` and written nowhere."""
    lines, into = [], set()
    # EACH PLAYLIST READ ONCE, however many placements go into it.
    places: dict[tuple[str, str], list[str]] = {}
    members: dict[str, frozenset[str]] = {}
    for one in wanted:
        does = one.why_not
        if one.content_id is not None:
            pair = (one.folder, one.sub)
            if pair not in places:
                places[pair] = found(db, root_id, *pair)
                members.update((pl, _members(db, pl)) for pl in places[pair])
            held = bool(places[pair]) and all(
                str(one.content_id) in members[pl] for pl in places[pair]
            )
            does = HELD if held else ADDS
            if not held:
                into.update(places[pair])
        lines.append((tree_id, f"{one.folder}/{one.sub}", one.path, does))
    return Filing(tuple(lines), numbers.held_moves(db, into))


__all__ = ["ADDS", "HELD", "Filing", "Wanted", "found", "read"]
