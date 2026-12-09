"""The rekordbox side of a playlist pair: read one playlist in order, and write it.

U130. Reads one plain playlist with its live memberships in track order, and
makes the one write a pair needs: memberships added, taken out, and numbered
one through N over the live memberships. **MEMBERSHIPS ONLY. NO ROW OF THE
COLLECTION IS MADE, CHANGED OR REMOVED**: a removal is a soft delete. The
session spine is called, not rebuilt, and the playlist is read again on the
write handle first, so one whose memberships moved since the plan was
approved refuses with nothing written.

Layer: write.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from cratekit.core import config, convergence, rb_writer, session
from cratekit.core.cause import refuse
from cratekit.write import trees

#: The workflow a pair's write session is recorded under. Not the verb's name,
#: which this layer does not spell.
WORKFLOW = "playlist-pair"

_ORIGIN = ("playlist_pair",)

#: The ``Attribute`` of a plain playlist. A folder and a smart playlist carry
#: another, and neither holds memberships a pair could keep.
PLAIN_PLAYLIST = 0

#: The ``ParentID`` of a node at the top of the playlist tree.
ROOT_PARENT = "root"


@dataclass(frozen=True, slots=True)
class Row:
    """One live membership and the facts of the content row it holds."""

    row_id: str
    content_id: str
    title: str = ""
    artist: str = ""
    isrc: str = ""
    path: str = ""


@dataclass(frozen=True, slots=True)
class Playlist:
    """One playlist node and, for a plain playlist, its live memberships in order."""

    playlist_id: str
    name: str
    attribute: int
    removed: bool
    #: Every node above this one, nearest first, as ``(id, name)``.
    ancestors: tuple[tuple[str, str], ...]
    rows: tuple[Row, ...] = ()

    @property
    def plain(self) -> bool:
        return self.attribute == PLAIN_PLAYLIST

    @property
    def top(self) -> tuple[str, str]:
        """The node at the top of the tree this playlist sits under, or itself."""
        return self.ancestors[-1] if self.ancestors else (self.playlist_id, self.name)

    def memberships(self) -> tuple[tuple[str, str], ...]:
        """``(content_id, row_id)`` in track order, what a stale check compares."""
        return tuple((row.content_id, row.row_id) for row in self.rows)


def _text(value: Any) -> str:
    return "" if value is None else str(value)


def _node(db: Any, playlist_id: str) -> tuple[str, str, str, int, bool] | None:
    from sqlalchemy import text

    found = db.session.execute(
        text(
            f"SELECT ID, Name, ParentID, Attribute, COALESCE({rb_writer.SOFT_DELETE_COLUMN}, 0) "
            f"FROM {rb_writer.PLAYLIST_TABLE} WHERE ID = :id"
        ),
        {"id": str(playlist_id)},
    ).fetchone()
    if found is None:
        return None
    return _text(found[0]), _text(found[1]), _text(found[2]), int(found[3] or 0), bool(found[4])


def read_playlist(db: Any, playlist_id: str) -> Playlist | None:
    """The node and its live memberships in track order, or None when no row has the id.

    The ancestors are walked by ``ParentID`` to the top, and a walk that meets
    a node twice stops, so a damaged tree cannot hang the read.
    """
    node = _node(db, playlist_id)
    if node is None:
        return None
    node_id, name, parent, attribute, removed = node
    ancestors: list[tuple[str, str]] = []
    seen = {node_id}
    while parent and parent != ROOT_PARENT and parent not in seen:
        seen.add(parent)
        above = _node(db, parent)
        if above is None:
            break
        ancestors.append((above[0], above[1]))
        parent = above[2]
    rows = members(db, node_id) if attribute == PLAIN_PLAYLIST and not removed else ()
    return Playlist(
        playlist_id=node_id, name=name, attribute=attribute, removed=removed,
        ancestors=tuple(ancestors), rows=rows,
    )


def members(db: Any, playlist_id: str) -> tuple[Row, ...]:
    """The live memberships of one playlist in track order, with their rows' facts.

    A membership whose content row is itself removed is left out, as rekordbox
    shows it. Ties on ``TrackNo`` fall to the membership's own identifier.
    """
    from sqlalchemy import text

    found = db.session.execute(
        text(
            f"SELECT s.ID, s.ContentID, c.Title, a.Name, c.{rb_writer.ISRC_COLUMN}, "
            f"c.FolderPath FROM {rb_writer.MEMBERSHIP_TABLE} s "
            f"JOIN {rb_writer.CONTENT_TABLE} c ON c.ID = s.ContentID "
            f"LEFT JOIN djmdArtist a ON a.ID = c.ArtistID "
            f"WHERE s.PlaylistID = :id "
            f"AND COALESCE(s.{rb_writer.SOFT_DELETE_COLUMN}, 0) = 0 "
            f"AND COALESCE(c.{rb_writer.SOFT_DELETE_COLUMN}, 0) = 0 "
            f"ORDER BY s.TrackNo, s.ID"
        ),
        {"id": str(playlist_id)},
    ).fetchall()
    # The columns are the row's fields, in order.
    return tuple(Row(*map(_text, one)) for one in found)


@dataclass(frozen=True, slots=True)
class Stamp:
    """One membership row of a playlist, live or removed, and its two moments (U202).

    ``created``: when the track was put in the playlist. ``updated``: when the
    row last changed, for a removed row when it was taken out if nothing
    touched it since. Each is an aware moment, or None when the row has none.
    """

    row_id: str
    content_id: str
    removed: bool
    created: datetime | None = None
    updated: datetime | None = None


def _aware(value: Any) -> datetime | None:
    """A row's moment as an aware one: the binding reads them as local naive times."""
    if not isinstance(value, datetime):
        return None
    return value if value.tzinfo is not None else value.astimezone()


def stamps(db: Any, playlist_id: str) -> dict[str, Stamp]:
    """Every membership row of one playlist, removed ones included, by row id (U202).

    Read through the binding, which reads the stored text as local time, so
    every moment here is one clock and one zone.
    """
    if not str(playlist_id):
        return {}
    found: dict[str, Stamp] = {}
    for song in db.get_playlist_songs(PlaylistID=str(playlist_id)):
        row_id = str(song.ID)
        found[row_id] = Stamp(
            row_id=row_id,
            content_id=str(song.ContentID),
            removed=rb_writer.membership_removed(song),
            created=_aware(getattr(song, "created_at", None)),
            updated=_aware(getattr(song, "updated_at", None)),
        )
    return found


def content(db: Any, content_ids: Iterable[str]) -> dict[str, Row]:
    """The live content rows among ``content_ids``, by id, with their facts.

    A removed row is left out, so a link to a track that left the collection is
    a link to nothing, not a membership on a row nobody can see.
    """
    from sqlalchemy import bindparam, text

    wanted = sorted({str(one) for one in content_ids if str(one)})
    if not wanted:
        return {}
    statement = text(
        f"SELECT c.ID, c.Title, a.Name, c.{rb_writer.ISRC_COLUMN}, c.FolderPath "
        f"FROM {rb_writer.CONTENT_TABLE} c LEFT JOIN djmdArtist a ON a.ID = c.ArtistID "
        f"WHERE c.ID IN :ids AND COALESCE(c.{rb_writer.SOFT_DELETE_COLUMN}, 0) = 0"
    ).bindparams(bindparam("ids", expanding=True))
    # The columns are the row's fields after its membership id, in order.
    return {
        _text(one[0]): Row("", *map(_text, one))
        for one in db.session.execute(statement, {"ids": wanted}).fetchall()
    }


def rows_by_isrc(db: Any, fold) -> dict[str, tuple[str, ...]]:
    """Every live content row carrying an ISRC, by the folded code, ids in id order.

    ``fold`` is the caller's ISRC fold. A code two rows carry maps to both, and
    choosing between them is the caller's refusal to make.
    """
    from sqlalchemy import text

    found: dict[str, list[str]] = {}
    for one in db.session.execute(
        text(
            f"SELECT ID, {rb_writer.ISRC_COLUMN} FROM {rb_writer.CONTENT_TABLE} "
            f"WHERE COALESCE({rb_writer.ISRC_COLUMN}, '') != '' "
            f"AND COALESCE({rb_writer.SOFT_DELETE_COLUMN}, 0) = 0 ORDER BY ID"
        )
    ).fetchall():
        token = fold(_text(one[1]))
        if token:
            found.setdefault(token, []).append(_text(one[0]))
    return {token: tuple(ids) for token, ids in found.items()}


#: How many ids one read names, under SQLite's oldest bound on parameters.
_IDS_PER_READ = 500


def live_rows(db: Any, content_ids: Iterable[str]) -> dict[str, tuple[str, str]]:
    """Each named content row still live, with its ISRC column and its recorded path (U1090).

    A row removed, or never there, is left out, so nothing adds a row the
    library no longer holds.
    """
    from sqlalchemy import text

    wanted = sorted({str(one) for one in content_ids if one})
    found: dict[str, tuple[str, str]] = {}
    for start in range(0, len(wanted), _IDS_PER_READ):
        chunk = wanted[start : start + _IDS_PER_READ]
        names = ", ".join(f":id{index}" for index in range(len(chunk)))
        for one in db.session.execute(
            text(
                f"SELECT ID, {rb_writer.ISRC_COLUMN}, FolderPath FROM {rb_writer.CONTENT_TABLE} "
                f"WHERE ID IN ({names}) "
                f"AND COALESCE({rb_writer.SOFT_DELETE_COLUMN}, 0) = 0"
            ),
            {f"id{index}": value for index, value in enumerate(chunk)},
        ).fetchall():
            found[_text(one[0])] = (_text(one[1]), _text(one[2]))
    return found


# ---------------------------------------------------------------------------
# The write
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Change:
    """What one pair's sync writes to its rekordbox playlist.

    ``before`` is the playlist's live memberships as the approved plan read
    them. ``order`` is every content id the playlist should hold once written,
    in the merged order, and a write numbers the live memberships to it.
    """

    playlist_id: str
    before: tuple[tuple[str, str], ...]
    adds: tuple[str, ...] = ()
    removes: tuple[str, ...] = ()
    order: tuple[str, ...] = ()

    @property
    def empty(self) -> bool:
        return not self.adds and not self.removes and self.order == tuple(
            dict.fromkeys(content_id for content_id, _row in self.before)
        )


@dataclass(frozen=True, slots=True)
class Written:
    """What one write did, read back from the database after its commit."""

    playlist_id: str
    added: int
    removed: int
    renumbered: int
    session_id: str
    read_back: tuple[Row, ...] = ()


def renumber(db: Any, playlist_id: str, order: Sequence[str]) -> int:
    """Number the live memberships one through N in ``order``. Returns how many moved.

    A track ``order`` does not name keeps its place after the named ones, in
    the order it stood, and a second live membership of one track goes after
    the first. Only a membership whose number changes is touched.
    """
    rank = {content_id: index for index, content_id in enumerate(dict.fromkeys(order))}
    live = [
        song
        for song in db.get_playlist_songs(PlaylistID=str(playlist_id))
        if not rb_writer.membership_removed(song)
    ]
    live.sort(key=lambda song: (int(song.TrackNo or 0), str(song.ID)))
    first: dict[str, Any] = {}
    named: list[Any] = []
    rest: list[Any] = []
    for song in live:
        key = str(song.ContentID)
        if key in rank and key not in first:
            first[key] = song
            named.append(song)
        else:
            rest.append(song)
    named.sort(key=lambda song: rank[str(song.ContentID)])
    now = datetime.now()
    moved = 0
    for number, song in enumerate([*named, *rest], start=1):
        if int(song.TrackNo or 0) != number:
            song.TrackNo = number
            song.updated_at = now
            moved += 1
    return moved


def _record_pair_commit(
    record: session.SessionRecord, source: str, *, added: int, changed: int, cfg: config.Config
) -> None:
    """Record a commit on the session under the pair's own source, when one landed."""
    if added <= 0 and changed <= 0:
        return
    session.record_commit(
        record,
        source,
        session.ChangeSummary((session.TreeChange(tree=source, created=added, updated=changed),)),
        cfg,
    )


def apply(
    cfg: config.Config,
    db: Any,
    change: Change,
    *,
    source: str,
    analysis_roots: Iterable[Path | str],
) -> Written:
    """Write one pair's rekordbox side in one guarded commit, and read it back.

    ``source`` is the stable identifier the session records the commit under.
    """
    watched = [Path(root) for root in analysis_roots]
    if not watched:
        raise ValueError(
            "analysis_roots is empty, so the analysis-file watch would watch nothing "
            "and this session would report itself clean whatever happened to the "
            "library's grids; name the roots this write could touch"
        )
    now = read_playlist(db, change.playlist_id)
    if now is None or now.removed or not now.plain or now.memberships() != change.before:
        raise refuse(
            "decision-stale",
            f"the rekordbox playlist {change.playlist_id} is not as the approved plan "
            f"read it, so nothing was written to it; sync the pair again and approve "
            f"what it shows now",
            origin=_ORIGIN,
            detail={"playlist": change.playlist_id},
        )
    held = content(db, change.adds)
    gone = [content_id for content_id in change.adds if content_id not in held]
    if gone:
        raise refuse(
            "decision-stale",
            f"{len(gone)} track(s) the plan adds to the rekordbox playlist "
            f"{change.playlist_id} are no longer live rows of the collection, so "
            f"nothing was written to it",
            origin=_ORIGIN,
            detail={"playlist": change.playlist_id, "gone": gone},
        )

    added: list[str] = []
    removed: list[str] = []
    moved = 0
    with (
        session.assert_gates(
            cfg, workflow=WORKFLOW, analysis_roots=watched, keep=session.Keep.RECORD
        ) as gates,
        rb_writer.commit_witness(db) as witness,
    ):
        record, capture = trees.attached_capture(gates, cfg, db)
        try:
            playlist = db.get_playlist(ID=change.playlist_id)
            removed = rb_writer.remove_memberships(db, playlist, change.removes)
            added = rb_writer.add_memberships(db, playlist, change.adds)
            db.session.flush()
            moved = renumber(db, change.playlist_id, change.order)
            rb_writer.commit_guarded(db, removals=(rb_writer.MEMBERSHIP_TABLE,))
        except BaseException:
            trees.rollback_quietly(db)
            if witness.landed:
                _record_pair_commit(
                    record, source, added=len(added), changed=len(removed) + moved, cfg=cfg
                )
            raise
        _record_pair_commit(record, source, added=len(added), changed=len(removed) + moved, cfg=cfg)
        if added or removed or moved:
            convergence.record_fingerprint(cfg, db)
        session_id = record.session_id
    return Written(
        playlist_id=change.playlist_id, added=len(added), removed=len(removed),
        renumbered=moved, session_id=session_id, read_back=members(db, change.playlist_id),
    )


def assert_read_back(written: Written, change: Change) -> None:
    """Refuse an answer the database does not hold: the planned tracks, in order."""
    read = [row.content_id for row in written.read_back]
    wanted = list(dict.fromkeys(change.order))
    if list(dict.fromkeys(read)) != wanted:
        raise refuse(
            "session-committed-unverified",
            f"the rekordbox playlist {change.playlist_id} read back from the database "
            f"holds {len(read)} live track(s) and is not the {len(wanted)} the plan "
            f"named in the plan's order; the commit landed in session "
            f"{written.session_id} and this answer cannot be vouched for",
            origin=_ORIGIN,
            detail={"playlist_id": change.playlist_id, "planned": wanted, "read": read},
        )


def by_content(rows: Iterable[Row]) -> Mapping[str, Row]:
    """The first live membership of each track, by content id."""
    found: dict[str, Row] = {}
    for row in rows:
        found.setdefault(row.content_id, row)
    return found


__all__ = [
    "PLAIN_PLAYLIST", "ROOT_PARENT", "WORKFLOW", "Change", "Playlist", "Row", "Stamp", "Written",
    "apply", "assert_read_back", "by_content", "content", "members", "read_playlist", "renumber",
    "rows_by_isrc", "stamps",
]
