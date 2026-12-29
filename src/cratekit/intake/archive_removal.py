"""Which playlists of INBOX's Archive the rotation removes, and why each other one stays (U1232).

Phillip decided on 2026-12-29 that Archive stops growing without end, which
reverses the decision of 2026-12-12 that an archived batch is kept for good.
An ordinary playlist in a year of Archive that a landing made goes for one of
two reasons:

- ONE PLAYLIST ELSEWHERE HOLDS EVERY TRACK OF IT, at any age. Tracks spread
  over two playlists are not held by one.
- ``reports.intake_expired_days`` HAVE PASSED since its newest landing.

ONLY THE PLAYLIST ROW AND ITS MEMBERSHIPS GO, never a track, a file or a
collection row, by the writer and the guard ``inbox split`` removes an emptied
batch with (:data:`REMOVALS`).

WHAT NEVER COUNTS AS THAT ONE PLAYLIST is what is not a person's to keep it in:
anything under INBOX, the genre tree, the label tree, the Favorites and any
playlist named as a month of them, the playlist of sets and long tracks, another
app's folder, a smart playlist, and one in a folder that is no longer there
(:func:`elsewhere`).

EVERY DOUBT KEEPS THE PLAYLIST, listed with the reason: a session record that
cannot be read may name a later landing, one paired with an account playlist is
the pair's, and one there before the first landing that names it is a person's.
One holding no track is no duplicate and waits its days.

THE HOLDING PLAYLIST IS READ AGAIN AT THE WRITE (:func:`assert_still_held`),
from SQL once the removal is pending on the handle, inside the session lock.

Layer: modules. It opens no database and imports nothing of the rotation,
which imports it.
"""

from __future__ import annotations

import unicodedata
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from typing import TYPE_CHECKING, Any

from cratekit.core import active_taxonomy, config, rb_writer, taxonomy, tree_registry
from cratekit.core.cause import CratekitError, refuse
from cratekit.intake import inbox_join

if TYPE_CHECKING:
    from cratekit.intake.rotate import Batch

#: The tables a commit that removes an INBOX playlist may soft delete in, one
#: value for the rotation and ``inbox split``.
REMOVALS: tuple[str, ...] = (rb_writer.PLAYLIST_TABLE, rb_writer.MEMBERSHIP_TABLE)

#: What happens to an archived playlist: removed by this run, or left in its year.
REMOVE = "remove"
STAY = "keep in archive"

_ORIGIN = ("intake.archive_removal",)


@dataclass(frozen=True, slots=True)
class Holder:
    """The one playlist elsewhere that holds every track of an archived one."""

    playlist_id: str
    name: str
    #: The folders it sits in from the top of the tree, empty at the top.
    folder: str

    def said(self) -> str:
        return f"{self.name!r}" + (f" in {self.folder}" if self.folder else "")


@dataclass(frozen=True, slots=True)
class Archived:
    """One playlist a landing made, in a year of Archive, and whether it goes."""

    #: As the rotation's classifier read it, its place ``<Archive's taxonomy id> / <year>``.
    batch: Batch
    #: Every live membership's content row, in the playlist's order.
    members: tuple[str, ...]
    action: str
    why: str
    holder: Holder | None = None

    @property
    def playlist_id(self) -> str:
        return self.batch.playlist_id

    @property
    def name(self) -> str:
        return self.batch.name

    def identity(self) -> dict[str, Any]:
        """What the digest takes: a removal's every track, and one that stays without its count."""
        shown = self.to_json()
        if self.action == REMOVE:
            return {**shown, "members": list(self.members)}
        del shown["tracks"]
        return shown

    def to_json(self) -> dict[str, Any]:
        shown = {
            **self.batch.to_json(), "action": self.action, "tracks": len(self.members), "why": self.why,
        }
        shown.pop("year", None)
        if self.holder is not None:
            shown["held by"] = {
                "id": self.holder.playlist_id,
                "playlist": self.holder.name,
                "in": self.holder.folder,
            }
        return shown

    def said(self) -> str:
        """The playlist as the gate names it, with the reason."""
        return f"{self.name} ({len(self.members)} track(s)): {self.why}"


# ---------------------------------------------------------------------------
# The playlists that may hold one
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Elsewhere:
    """Every live ordinary playlist that counts as elsewhere, and the rows each holds live."""

    holders: Mapping[str, Holder]
    held: Mapping[str, frozenset[str]]

    def holding(self, members: Sequence[str]) -> Holder | None:
        """The one playlist that holds every one of ``members``, or None when no single one does.

        NO TRACK IS HELD BY NOTHING: an empty playlist is no duplicate. Of
        several, the first by folder and name, so two readings name the same.
        """
        wanted = frozenset(members)
        if not wanted:
            return None
        found = [self.holders[key] for key, held in self.held.items() if wanted <= held]
        return min(found, key=lambda one: (one.folder, one.name, one.playlist_id), default=None)


@dataclass(frozen=True, slots=True)
class _Node:
    name: str
    parent: str
    folder: bool
    plain: bool
    #: False for a row marked removed, and for one that cannot say.
    live: bool
    #: Another app's folder at the top of the tree.
    foreign: bool

    @property
    def at_top(self) -> bool:
        return self.parent in rb_writer.ROOT_PARENT_SENTINELS


def _folded(name: str) -> str:
    return " ".join(unicodedata.normalize("NFC", name).split()).casefold()


def _nodes(db: Any) -> dict[str, _Node]:
    """Every playlist row from SQL, never the mapped rows, which keep what they first read."""
    from sqlalchemy import text

    rows = db.session.execute(
        text(
            f"SELECT ID, Name, ParentID, Attribute, {rb_writer.SOFT_DELETE_COLUMN} "
            f"FROM {rb_writer.PLAYLIST_TABLE}"
        )
    ).all()
    foreign = {str(row.ID) for row in active_taxonomy.foreign_roots_in(rows)}
    return {
        str(key): _Node(
            str(name or ""), str(parent if parent is not None else ""),
            str(attribute) == "1",
            str(attribute) == "0",
            marker is not None and not marker,
            str(key) in foreign,
        )
        for key, name, parent, attribute, marker in rows
    }


def _shut(
    nodes: Mapping[str, _Node], declared: taxonomy.Taxonomy, registry: tree_registry.Registry, root_id: str
) -> frozenset[str]:
    """Each node that, with everything under it, never counts as the playlist elsewhere.

    A tree by the root it adopted, and at the top of the tree by its name too,
    since one still on the xml bridge has no root recorded. THE FAVORITES by the
    playlist every favourite is in and the folder it sits in, and by a month's
    name wherever one sits, since that playlist may be gone or renamed.
    """
    from cratekit.modules.outbound import favorite_names  # noqa: PLC0415 - outbound is toggleable
    from cratekit.write import genre_favorites  # noqa: PLC0415 - as above

    trees = [one for one in (declared.intake, declared.tree, declared.catalog) if one is not None]
    found = {str(root_id)}
    for tree in trees:
        record = registry.record(tree.id)
        if record is not None and record.root_id:
            found.add(str(record.root_id))
        found |= registry.anchored(tree.id)
    named = {_folded(tree.display) for tree in trees}
    if declared.long_tracks is not None:
        named.add(_folded(declared.long_tracks.display))
    source = _folded(favorite_names.source_name(declared))
    genre = genre_favorites.favorites_class(declared)
    favourites = {source} | ({_folded(genre.display)} if genre is not None else set())
    for key, node in nodes.items():
        folded = _folded(node.name)
        if node.foreign or (node.at_top and folded in named):
            found.add(key)
        if not node.plain or not node.live:
            continue
        if folded in favourites or favorite_names.is_filing(node.name):
            found.add(key)
        if folded == source and not node.at_top:
            found.add(node.parent)
    return frozenset(found)


def elsewhere(
    db: Any, *, declared: taxonomy.Taxonomy, registry: tree_registry.Registry, root_id: str
) -> Elsewhere:
    """Every playlist that may hold an archived one's tracks, read from SQL on this handle.

    A playlist counts when it is live and ordinary, every folder above it is
    live up to the top of the tree, and none of them, nor it, is shut out.
    """
    from sqlalchemy import text

    nodes = _nodes(db)
    shut = _shut(nodes, declared, registry, root_id)
    folders: dict[str, str | None] = {}

    def folder_of(key: str) -> str | None:
        """The folders down to and with ``key``, None when one is gone, shut out or in a circle."""
        if key in rb_writer.ROOT_PARENT_SENTINELS:
            return ""
        if key not in folders:
            # A CIRCLE of folders finds this None and never reaches the top.
            folders[key] = None
            node = nodes.get(key)
            if node is not None and node.live and node.folder and key not in shut:
                above = folder_of(node.parent)
                if above is not None:
                    folders[key] = f"{above} / {node.name}" if above else node.name
        return folders[key]

    holders = {
        key: Holder(key, node.name, folder)
        for key, node in nodes.items()
        if node.live and node.plain and key not in shut
        and (folder := folder_of(node.parent)) is not None
    }
    held: dict[str, set[str]] = {key: set() for key in holders}
    rows = db.session.execute(
        text(
            f"SELECT PlaylistID, ContentID FROM {rb_writer.MEMBERSHIP_TABLE} "
            f"WHERE {rb_writer.SOFT_DELETE_COLUMN} = 0 AND ContentID IS NOT NULL"
        )
    ).all()
    for playlist_id, content_id in rows:
        if str(playlist_id) in held:
            held[str(playlist_id)].add(str(content_id))
    return Elsewhere(holders, {key: frozenset(rows) for key, rows in held.items()})


# ---------------------------------------------------------------------------
# The judgement
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Rule:
    """What one plan judges every archived playlist by."""

    today: date
    expired_days: int
    elsewhere: Elsewhere
    #: Why nothing may be removed on this run, empty when nothing stands in the way.
    doubt: str = ""
    #: Each playlist paired with an account playlist, by row.
    paired: frozenset[str] = frozenset()

    def of(
        self, playlist_id: str, landed: date, members: Sequence[str], *, doubt: str = ""
    ) -> tuple[str, str, Holder | None]:
        """Whether a playlist goes, why, and for a duplicate the playlist that holds its tracks.

        ``doubt`` is why this one alone is kept, empty when nothing stands in the way.
        """
        age = (self.today - landed).days
        if self.doubt or doubt:
            return STAY, self.doubt or doubt, None
        if age < 0:
            return STAY, f"its newest landing is dated {landed.isoformat()}, after today", None
        if playlist_id in self.paired:
            return STAY, "it is paired with an account playlist, so it is the pair's", None
        holder = self.elsewhere.holding(members)
        if holder is not None:
            return REMOVE, f"every track of it is on {holder.said()}", holder
        if age >= self.expired_days:
            return REMOVE, f"its newest landing was {age} days ago, {landed.isoformat()}", None
        return STAY, (
            f"no one playlist elsewhere holds every track of it; it goes {self.expired_days} days "
            f"after its newest landing, {landed.isoformat()}"
        ), None


def paired(cfg: config.Config) -> tuple[frozenset[str], str]:
    """Every playlist row paired with an account playlist, and why none could be read, if so."""
    from cratekit.modules.outbound import pairs  # noqa: PLC0415 - outbound is toggleable

    try:
        return frozenset(str(one.rekordbox_id) for one in pairs.PairStore(cfg).all().values()), ""
    except CratekitError as exc:
        return frozenset(), f"the paired playlists could not be read ({exc.cause.reason})"


# ---------------------------------------------------------------------------
# The write
# ---------------------------------------------------------------------------


def assert_still_held(removals: Iterable[Archived], now: Elsewhere) -> None:
    """Refuse when a holding playlist no longer holds every track of the one being removed.

    ``now`` is :func:`elsewhere` read again on the write handle once the
    removal is flushed, so no other writer can change it before the commit.
    """
    lost = [
        one for one in removals
        if one.holder is not None
        and not frozenset(one.members) <= now.held.get(one.holder.playlist_id, frozenset())
    ]
    if lost:
        raise refuse(
            "decision-stale",
            "a playlist that held every track of one to be removed no longer does, so nothing "
            "was written: " + "; ".join(
                f"{one.holder.said()} for {one.name!r}" for one in lost if one.holder is not None
            ),
            steps=("run `crate inbox rotate` again and approve the plan as it is now",),
            origin=_ORIGIN,
            detail={"playlists": [one.playlist_id for one in lost]},
        )


def recorded(removals: Iterable[Archived]) -> dict[str, Any]:
    """What the session record says was removed, in the shape a landing reads (U1217).

    ``inbox_join.removals`` reads it, so the landing that next brings a track to
    the account playlist makes it a new INBOX playlist and never takes the
    removal for a person's. One removed for its age names no playlist it was kept in.
    """
    return {
        "groups": [
            {
                "keep": one.holder.playlist_id if one.holder is not None else None,
                "pieces": [
                    {"id": one.playlist_id, "name": one.name, inbox_join.ROWS_KEY: list(one.members)}
                ],
                **({} if one.holder is not None else {inbox_join.EXPIRED_KEY: True}),
            }
            for one in removals
        ]
    }


__all__ = [
    "Archived", "Elsewhere", "Holder", "REMOVALS", "REMOVE", "Rule", "STAY",
    "assert_still_held", "elsewhere", "paired", "recorded",
]
