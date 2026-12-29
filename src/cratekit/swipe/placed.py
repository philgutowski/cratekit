"""Where the library itself files the tracks a deal gives a phone (R-3329).

A deal used to say ``now`` on the answer the track's FILE would give: the band of
its energy level, the Yes or No of its vocal level. The answer a track is really
filed under is the band playlist of its genre folder that holds it and the ``vox``
My Tag on its row, and a person can move either in rekordbox with the file
unchanged. :func:`read` reads both, and :data:`Placed` answers per track.

NOT READ IS NOT "NOWHERE". A tree or a tag that cannot be read, a track in no band
playlist of its genre folder, and one in two, each name no place, and the deal says
what the file says. A deal is never refused over any of it, since it is already
recorded when this reads.

The bands are asked for in one statement naming the tracks dealt alone, whatever
the library's size.

Layer: modules. It reads one open handle and writes nothing.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import bindparam, text
from sqlalchemy.exc import SQLAlchemyError

from cratekit.core import config, rb_writer, routing, taxonomy, tree_registry
from cratekit.core.cause import CratekitError
from cratekit.organize import mirror_edits
from cratekit.swipe import answers
from cratekit.write import metadata_cli, row_baseline, vox_tag


@dataclass(frozen=True, slots=True)
class Placed:
    """What the library says of the tracks dealt; the empty one says nothing of any."""

    #: Each track's playlists in the routing tree, as (genre folder, playlist) names.
    playlists: Mapping[str, frozenset[tuple[str, str]]] = field(default_factory=dict)
    #: Every track carrying the vox My Tag, None when the library has none or it cannot be read.
    voxed: frozenset[str] | None = None
    #: Each track whose ``vox`` a person put on (yes) or took off (no) in rekordbox since
    #: Cratekit last left or saw it (U1026).
    by_hand: Mapping[str, str] = field(default_factory=dict)

    def band(self, declared: taxonomy.Taxonomy, content_id: str, genre: str) -> str | None:
        """The one band playlist of the genre's own folder that holds the track, as the phone
        names it, or None where it is in none of them or in two."""
        bucket_id = routing.resolve_bucket(declared, genre).bucket_id
        folder = declared.bucket(bucket_id).display
        named = mirror_edits.band_places(declared, bucket_id)
        ids = [band.id for band in declared.energy.bands]
        phone = {named[one]: value for one, value in zip(ids, answers.BAND_VALUES, strict=True) if one in named}
        peak = mirror_edits.peak_place(declared, bucket_id)
        if peak:
            phone[peak] = answers.PEAK
        found = {phone[name] for held, name in self.playlists.get(content_id, ())
                 if held == folder and name in phone}
        return found.pop() if len(found) == 1 else None

    def vocals(self, content_id: str, scored: str | None) -> str | None:
        """The vocals answer the track is filed under: by its My Tag where the library has one,
        else by the file's score. A track with neither a tag nor a score has none."""
        if self.voxed is None:
            return scored
        if content_id in self.voxed:
            return metadata_cli.HAND_YES
        return None if scored is None else metadata_cli.HAND_NO

    def hand_vocals(self, content_id: str, standing: answers.Recorded | None) -> str | None:
        """The vocals answer a person set. One still waiting is shown as sent; then a change of
        the tag by hand in rekordbox, over an older phone answer as ``metadata mytags-vocals``
        reads it; then the phone's settled answer, while the tag does not contradict it."""
        value = None if standing is None else standing.answer.value
        if standing is not None and standing.state is answers.State.WAITING:
            return value
        if self.voxed is None:
            return value
        if content_id in self.by_hand:
            return self.by_hand[content_id]
        carried = metadata_cli.HAND_YES if content_id in self.voxed else metadata_cli.HAND_NO
        return value if value == carried else None


def _playlists(
    cfg: config.Config, db: Any, declared: taxonomy.Taxonomy, dealt: Collection[str]
) -> dict[str, frozenset[tuple[str, str]]]:
    root = tree_registry.anchored_root(
        declared.tree.id, tree_registry.read(cfg),
        root_exists=lambda one: db.get_playlist(ID=str(one)) is not None,
    )
    gone = rb_writer.SOFT_DELETE_COLUMN
    statement = text(
        f"SELECT sp.ContentID, f.Name, p.Name FROM {rb_writer.MEMBERSHIP_TABLE} sp "
        f"JOIN {rb_writer.PLAYLIST_TABLE} p ON p.ID = sp.PlaylistID "
        f"JOIN {rb_writer.PLAYLIST_TABLE} f ON f.ID = p.ParentID "
        f"WHERE sp.ContentID IN :ids AND f.ParentID = :root AND COALESCE(sp.{gone}, 0) = 0 "
        f"AND COALESCE(p.{gone}, 0) = 0 AND COALESCE(f.{gone}, 0) = 0"
    ).bindparams(bindparam("ids", expanding=True))
    found: dict[str, set[tuple[str, str]]] = {}
    for content_id, folder, name in db.session.execute(statement, {"ids": sorted(dealt), "root": str(root)}):
        found.setdefault(str(content_id), set()).add((str(folder or ""), str(name or "")))
    return {content_id: frozenset(names) for content_id, names in found.items()}


def _by_hand(cfg: config.Config, db: Any, voxed: frozenset[str], dealt: Collection[str]) -> dict[str, str]:
    """``metadata mytags-vocals``' own test on ``vox`` alone: a gender changed answers nothing."""
    baseline = row_baseline.read(cfg, db)
    if baseline.went_backward:
        return {}
    was = baseline.values[row_baseline.VOCALS]
    return {
        one: metadata_cli.HAND_YES if one in voxed else metadata_cli.HAND_NO
        for one in dealt
        if one in was and (metadata_cli.VALUE_VOX in was[one]) != (one in voxed)
    }


def read(
    cfg: config.Config, db: Any, declared: taxonomy.Taxonomy | None, dealt: Collection[str]
) -> Placed:
    """Where the library files each track in ``dealt``; each part it cannot read says nothing."""
    playlists: dict[str, frozenset[tuple[str, str]]] = {}
    voxed: frozenset[str] | None = None
    by_hand: dict[str, str] = {}
    if not dealt:
        return Placed()
    try:
        if declared is not None:
            playlists = _playlists(cfg, db, declared, dealt)
    except (CratekitError, SQLAlchemyError):
        pass
    try:
        voxed = vox_tag.vox_tagged(db)
        if voxed is not None:
            by_hand = _by_hand(cfg, db, voxed, dealt)
    except (CratekitError, SQLAlchemyError):
        pass
    return Placed(playlists=playlists, voxed=voxed, by_hand=by_hand)


__all__ = ["Placed", "read"]
