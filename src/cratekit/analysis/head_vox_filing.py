"""``analyze adopt`` files each row it gives ``vox`` into its genre folder's ``with vox`` (U1158).

THE DERIVATION IS ``route resort``'S, reused and never restated: for each tree
the resort routes, :func:`cratekit.write.rebuild.vox_filing` runs the resort's
own membership and check on the adopt's handle, over the readings of the rows
gaining ``vox``, each read as carrying the tag it is about to gain. A place that
reaches an existing ``with vox`` playlist not holding the row is an add, written
in the adopt's own guarded commit beside the titles and the tag; one the
playlist already holds is kept in the plan as present and never added again.

ADDS ONLY: nothing is removed from any playlist, and no folder or playlist is
made. A place that cannot be made is left and named with why, and never fails
the titles: the taxonomy files no ``with vox`` (none declared, or a library
with no vocal calibration), no tree the taxonomy routes, a file outside the
music folder or not one active row, no genre folder, no ``with vox`` playlist
in it or one that is not an ordinary playlist, or a refusal inside the
derivation, named by its reason. A row filed in two genre folders may be
placed in one and left out of the other, each named by its folder.

Layer: modules. It opens no database of its own and names no verb.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Collection, Iterable, Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from cratekit.core import config, rb_writer, taxonomy, tree_registry
from cratekit.core.cause import CratekitError
from cratekit.write import metadata_cli, rebuild, routing_cli, routing_pass, trees

#: Why a place was left: the taxonomy files no ``with vox`` here, as ``route resort`` reads it.
NO_VOCAL_SUB = "no-vocal-sub"
#: No database tree the taxonomy derives, so there is no genre folder to file into.
NO_GENRE_TREE = "no-genre-tree"
#: The file is not under the music folder, which is all ``route resort`` reads.
OUTSIDE_MUSIC = "outside-music-folder"
#: The file is not this row's alone: it matches no single active row, or another one.
NOT_ONE_ROW = "not-one-row"
#: The row's genre folder is not in the tree.
NO_GENRE_FOLDER = "no-genre-folder"
#: The genre folder holds no ``with vox`` playlist, or rekordbox removed it.
NO_WITH_VOX = "no-with-vox-playlist"
#: The ``with vox`` row is not an ordinary playlist: no kind recorded, or another kind.
NOT_A_PLAYLIST = "with-vox-not-a-playlist"
#: The derivation refused for this tree; the cause's reason is named beside it.
REFUSED = "derivation-refused"
#: A place planned and not made by the write, its playlist gone from the handle.
NOT_PLACED = "not-placed"

#: Every reason, in the order the screen counts them.
LEFT = (
    NO_VOCAL_SUB, NO_GENRE_TREE, OUTSIDE_MUSIC, NOT_ONE_ROW, NO_GENRE_FOLDER, NO_WITH_VOX,
    NOT_A_PLAYLIST, REFUSED, NOT_PLACED,
)

#: What each reason says, for a person reading the warning.
SAID = {
    NO_VOCAL_SUB: "this library's taxonomy and vocal calibration file no with vox",
    NO_GENRE_TREE: "no database tree the taxonomy routes",
    OUTSIDE_MUSIC: "its file is outside the music folder",
    NOT_ONE_ROW: "its file is not this row's alone",
    NO_GENRE_FOLDER: "its genre folder is not in the tree",
    NO_WITH_VOX: "its genre folder holds no with vox playlist",
    NOT_A_PLAYLIST: "its with vox is not an ordinary playlist",
    REFUSED: "the filing could not be derived",
    NOT_PLACED: "its with vox could not be reached when written",
}

#: Where the session record keeps the places this write sets out to make.
RECORD_KEY = "head_adopt_with_vox"
#: What the memberships are filed under in a session record's change summary.
CHANGE_KEY = "membership.with_vox"


@dataclass(frozen=True, slots=True)
class Place:
    """One row gaining ``vox`` and the ``with vox`` it files into, or why it is left."""

    content_id: str
    title: str = ""
    tree: str = ""
    folder: str = ""
    playlist: str = ""
    playlist_id: str = ""
    #: The playlist already holds the row: never added again.
    present: bool = False
    reason: str = ""
    #: The refusal's own reason, for a place the derivation refused.
    why: str = ""

    @property
    def adds(self) -> bool:
        return not self.reason and not self.present

    def digested(self) -> dict[str, Any]:
        """Every value the write reads, so a copy that files otherwise digests otherwise."""
        return {
            "content_id": self.content_id,
            "title": self.title,
            "tree": self.tree,
            "folder": self.folder,
            "playlist": self.playlist,
            "playlist_id": self.playlist_id,
            "present": self.present,
            "reason": self.reason,
            "why": self.why,
        }

    def shown(self) -> str:
        """The place as a person finds it: the title and the playlist, or why it is left."""
        name = self.title or self.content_id
        if self.reason:
            said = SAID.get(self.reason, self.reason)
            # THE FOLDER IT WAS LEFT OUT OF, so a row placed in another of its
            # genre folders is never read as unfiled (review round one).
            where = f"{self.folder}: " if self.folder else ""
            return f"{name} ({where}{said}{': ' + self.why if self.why else ''})"
        return f"{name} ({self.folder} / {self.playlist})"


@dataclass(frozen=True, slots=True)
class Filing:
    """Every place the rows gaining ``vox`` file into, in the scope's order."""

    places: tuple[Place, ...] = ()

    @property
    def adds(self) -> tuple[Place, ...]:
        return tuple(place for place in self.places if place.adds)

    @property
    def present(self) -> tuple[Place, ...]:
        return tuple(place for place in self.places if place.present)

    @property
    def left(self) -> tuple[Place, ...]:
        return tuple(place for place in self.places if place.reason)

    def digested(self) -> list[dict[str, Any]]:
        return [place.digested() for place in self.places]

    def counts(self) -> dict[str, Any]:
        """What the screen counts before the gate: the adds, those present, those left by reason."""
        reasons = Counter(place.reason for place in self.left)
        return {
            "to_add": len(self.adds),
            "present": len(self.present),
            "left": {reason: reasons[reason] for reason in LEFT if reasons[reason]},
        }


def _left(items: Iterable[Any], reason: str, why: str = "") -> list[Place]:
    return [
        Place(item.content_id, title=item.title, reason=reason, why=why) for item in items
    ]


def gaining(items: Iterable[Any]) -> list[Any]:
    """The items the apply gives ``vox``: a vocal answer written that gains the tag."""
    return [item for item in items if item.vocal.writes and item.vocal.gains_vox]


def plan_filing(
    cfg: config.Config, db: Any, items: Sequence[Any], *, declared: taxonomy.Taxonomy
) -> Filing:
    """Every place the rows gaining ``vox`` file into, off ``db``, read only.

    A batch gaining no ``vox`` reads nothing more. The calibration and the
    registry are read as ``route resort`` reads them; a refusal of either, or
    of the derivation for one tree, leaves those places named, never the plan.
    """
    rows_gaining = gaining(items)
    if not rows_gaining:
        return Filing()
    try:
        threshold = metadata_cli.load_vocal_threshold(cfg)
        registry = tree_registry.read(cfg)
    except CratekitError as exc:
        return Filing(tuple(_left(rows_gaining, REFUSED, exc.cause.reason)))
    if not rebuild.reads_vox_tag(declared, threshold):
        return Filing(tuple(_left(rows_gaining, NO_VOCAL_SUB)))
    routed = routing_cli.routed_trees(registry, declared)
    if not routed:
        return Filing(tuple(_left(rows_gaining, NO_GENRE_TREE)))
    music = (Path(cfg.library.root) / cfg.library.music_dir).resolve()
    places: list[Place] = []
    readable: list[tuple[Any, rebuild.Truth]] = []
    for item in rows_gaining:
        path = Path(item.file)
        if not path.resolve().is_relative_to(music):
            places.extend(_left([item], OUTSIDE_MUSIC))
            continue
        readable.append((item, rebuild.read_truth(path)))
    if readable:
        rows = list(routing_pass.content_rows(db))
        known = {str(row.ID) for row in db.get_playlist()}
        for tree_id in routed:
            places.extend(
                _tree_places(
                    cfg, db, tree_id, readable, registry=registry, declared=declared,
                    rows=rows, root_exists=lambda root_id: root_id in known, threshold=threshold,
                )
            )
    order = {item.content_id: index for index, item in enumerate(rows_gaining)}
    return Filing(tuple(sorted(places, key=lambda place: (order[place.content_id], place.tree))))


def _tree_places(
    cfg: config.Config,
    db: Any,
    tree_id: str,
    readable: Sequence[tuple[Any, rebuild.Truth]],
    *,
    registry: tree_registry.Registry,
    declared: taxonomy.Taxonomy,
    rows: Sequence[Any],
    root_exists: Any,
    threshold: float | None,
) -> list[Place]:
    """One tree's places for the readable rows, through the resort's derivation."""
    try:
        found = rebuild.vox_filing(
            cfg, db, tree_id=tree_id, registry=registry, declared=declared, rows=rows,
            root_exists=root_exists, vocal_threshold=threshold,
            truth=[truth for _item, truth in readable],
            vox_after=[item.content_id for item, _truth in readable],
        )
    except CratekitError as exc:
        return [replace(one, tree=tree_id) for one in _left(
            [item for item, _truth in readable], REFUSED, exc.cause.reason
        )]
    unmatched = {str(match.requested) for match in found.report.unmatched}
    missing = {
        (entry.bucket, entry.sub, entry.location): entry.content_id
        for entry in found.report.missing
    }
    by_key = {(entry.bucket, entry.sub): entry for entry in found.destinations}
    folders = frozenset(found.folders)
    out: list[Place] = []
    for item, truth in readable:
        base = Place(item.content_id, title=item.title, tree=tree_id)
        wanted = [
            entry for entry in found.placements
            if entry.location == truth.location and entry.sub == trees.VOX_SUB_CLASS
        ]
        if truth.location in unmatched:
            out.append(replace(base, reason=NOT_ONE_ROW))
            continue
        if not wanted:
            out.append(replace(base, reason=NO_VOCAL_SUB))
            continue
        for entry in wanted:
            destination = by_key[(entry.bucket, entry.sub)]
            named = replace(base, folder=destination.folder, playlist=destination.playlist)
            node = destination.node
            if node is None or node.removed:
                reason = NO_WITH_VOX if destination.folder in folders else NO_GENRE_FOLDER
                out.append(replace(named, reason=reason))
            elif not rb_writer.is_plain_playlist(db.get_playlist(ID=node.playlist_id)):
                # NEVER GUESSED TO BE A PLAYLIST (U979), and left here, since the
                # writer's refusal at the commit would fail the titles with it.
                out.append(replace(named, reason=NOT_A_PLAYLIST))
            elif item.content_id in node.content_ids:
                out.append(replace(named, playlist_id=node.playlist_id, present=True))
            elif missing.get((entry.bucket, entry.sub, entry.location)) == item.content_id:
                out.append(replace(named, playlist_id=node.playlist_id))
            else:
                out.append(replace(named, reason=NOT_ONE_ROW))
    return out


def write_filing(db: Any, filing: Filing, voxed: Collection[str]) -> tuple[Place, ...]:
    """Add each place of a row this write gives ``vox``, pending on ``db``.

    Through :func:`cratekit.core.rb_writer.add_memberships`, the one home of
    "only when absent", so a row a playlist holds is never added twice. Answers
    the places it inserted. No folder or playlist is made and nothing removed.
    """
    wanted = frozenset(voxed)
    by_playlist: dict[str, list[Place]] = {}
    for place in filing.adds:
        if place.content_id in wanted:
            by_playlist.setdefault(place.playlist_id, []).append(place)
    inserted: list[Place] = []
    for playlist_id, places in sorted(by_playlist.items()):
        playlist = db.get_playlist(ID=playlist_id)
        if playlist is None:
            continue
        added = set(rb_writer.add_memberships(db, playlist, [place.content_id for place in places]))
        inserted.extend(place for place in places if place.content_id in added)
    return tuple(inserted)


def read_back(db: Any, places: Iterable[Place]) -> tuple[Place, ...]:
    """The places that do not read back holding their row after the commit."""
    held: dict[str, frozenset[str]] = {}
    out: list[Place] = []
    for place in places:
        if place.playlist_id not in held:
            held[place.playlist_id] = frozenset(
                str(song.ContentID)
                for song in db.get_playlist_songs(PlaylistID=place.playlist_id)
                if not rb_writer.membership_removed(song)
            )
        if place.content_id not in held[place.playlist_id]:
            out.append(place)
    return tuple(out)


__all__: Sequence[str] = (
    "CHANGE_KEY", "LEFT", "NOT_A_PLAYLIST", "NOT_ONE_ROW", "NOT_PLACED", "NO_GENRE_FOLDER", "NO_GENRE_TREE", "NO_VOCAL_SUB", "NO_WITH_VOX",
    "OUTSIDE_MUSIC", "RECORD_KEY", "REFUSED", "SAID", "Filing", "Place", "gaining", "plan_filing",
    "read_back", "write_filing",
)
