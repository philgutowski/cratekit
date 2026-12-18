"""The playlist add engine: named tracks put on a playlist made by hand (U1142).

The plan is read on a handle opened to read. The playlist is found by its row
id or its path from the top of the tree, and refused by name when it is
anything but a live ordinary playlist a person made: a folder, a smart
playlist, a removed playlist, a row of no recorded kind, a name that reaches
several, and a playlist inside a tree or folder Cratekit writes, since its
next rebuild or pass would undo the add. Every row is found live, or the plan
refuses naming each one. An append skips, and says, each track already on
the playlist; a new playlist holds exactly the rows given, in their order,
made in the folder of the playlist it sits beside, which is never
changed. The digest covers the playlist's held memberships, so a playlist
changed between the gate and the write refuses as stale.

The write is one guarded commit inside a gated session with its capture, the
plan taken again on the write handle first, what the commit reaches confined
to the plan before it, and the exact order read back after it.

NOTHING HERE WRITES A TEMPO, A BPM OR A GRID: the gate shows each track's key
and tempo as the collection holds them, read and never written.

Layer: write.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any, Iterable, Sequence

from cratekit.cli.output import digest_of
from cratekit.core import (
    active_taxonomy,
    config,
    convergence,
    foreign_tree,
    rb_writer,
    session,
    tree_registry,
)
from cratekit.core.cause import refuse
from cratekit.core.exit_codes import Remedy
from cratekit.write import numbers, trees

#: The workflow the session log names, and the key its commit is recorded under.
WORKFLOW = "playlist-add"

#: How a playlist path is written: each node's name, top first, joined by this.
PATH_SEPARATOR = " / "

#: The refusals, each its own reason. A row list it cannot read.
INVALID = "playlist-add-invalid"
#: No live playlist is at the id or path given.
UNKNOWN = "playlist-add-unknown"
#: The id or path reaches more than one playlist.
AMBIGUOUS = "playlist-add-ambiguous"
#: A node that is not a live ordinary playlist a person made, a taken name among them.
REFUSED = "playlist-add-refused"
#: A row the library does not hold, or holds as removed.
ROW_UNKNOWN = "playlist-add-row-unknown"

_ORIGIN = ("write", "playlist_add")


def _refused(reason: str, message: str, detail: dict[str, Any], **kwargs: Any):
    return refuse(reason, message, origin=_ORIGIN, detail=detail, **kwargs)


def invalid(message: str):
    """The refusal of a command line that does not say what to put where."""
    return _refused(INVALID, f"{message}; nothing was written", {}, remedy=Remedy.FIX_COMMAND_LINE)


# The rows asked for


def row_ids(row: str | None, rows_file: str | None) -> tuple[str, ...]:
    """The content row ids asked for, in playing order, from one id or a file of one per line.

    A blank line and a line opening ``#`` are skipped. Exactly one of the two is
    given. A ROW NAMED TWICE REFUSES, since which of its places is meant is not
    known, and a list that names no row refuses.
    """
    row = (row or "").strip() or None
    if bool(row) == bool(rows_file):
        raise _refused(
            INVALID, "name one row id, or a file of row ids, and not both",
            {"row": row or "", "rows": rows_file or ""}, remedy=Remedy.FIX_COMMAND_LINE,
        )
    if row:
        said = [row]
    else:
        try:
            said = Path(str(rows_file)).read_text(encoding="utf-8-sig").splitlines()
        except (OSError, UnicodeDecodeError) as exc:
            raise _refused(
                INVALID, f"the file of row ids {rows_file!r} could not be read: {exc}",
                {"rows": str(rows_file)}, remedy=Remedy.FIX_COMMAND_LINE,
            ) from None
    ids = [one.strip() for one in said if one.strip() and not one.strip().startswith("#")]
    if not ids:
        raise _refused(
            INVALID, f"{rows_file or row!r} names no row, so there is nothing to put on a playlist",
            {"row": row or "", "rows": rows_file or ""}, remedy=Remedy.FIX_COMMAND_LINE,
        )
    twice = sorted({one for one in ids if ids.count(one) > 1})
    if twice:
        raise _refused(
            INVALID,
            f"the row(s) {', '.join(twice)} are named more than once, so which place each "
            f"takes is not known; name each row once, in playing order",
            {"rows": twice}, remedy=Remedy.FIX_COMMAND_LINE,
        )
    return tuple(ids)


# The tree, read from SQL


@dataclass(frozen=True, slots=True)
class Node:
    """One playlist or folder row as the tree holds it."""

    playlist_id: str
    name: str
    parent_id: str
    #: Its recorded kind: 0 a playlist, 1 a folder, another number smart, None not recorded.
    kind: int | None
    live: bool


class Nodes:
    """Every playlist row, by id, with each one's path from the top."""

    def __init__(self, rows: Iterable[Node]) -> None:
        self.by_id = {one.playlist_id: one for one in rows}

    def parent(self, node: Node) -> Node | None:
        if node.parent_id in rb_writer.ROOT_PARENT_SENTINELS:
            return None
        return self.by_id.get(node.parent_id)

    def chain(self, node: Node) -> list[Node]:
        """``node`` and each folder above it, top last; a loop or a missing parent ends it."""
        found = [node]
        seen = {node.playlist_id}
        above = self.parent(node)
        while above is not None and above.playlist_id not in seen:
            found.append(above)
            seen.add(above.playlist_id)
            above = self.parent(above)
        return found

    def path(self, node: Node) -> str:
        return PATH_SEPARATOR.join(one.name for one in reversed(self.chain(node)))

    def at(self, wanted: str) -> list[Node]:
        """Every live node whose path, through live folders, is ``wanted`` exactly."""
        return [
            one
            for one in self.by_id.values()
            if all(link.live for link in self.chain(one)) and self.path(one) == wanted
        ]

    def siblings(self, parent_id: str) -> list[Node]:
        """Every live node in the folder ``parent_id`` (the top when it is a root sentinel)."""
        top = parent_id in rb_writer.ROOT_PARENT_SENTINELS
        return [
            one
            for one in self.by_id.values()
            if one.live
            and (
                one.parent_id in rb_writer.ROOT_PARENT_SENTINELS
                if top
                else one.parent_id == parent_id
            )
        ]


def read_nodes(db: Any) -> Nodes:
    """Every playlist row from SQL, its kind as recorded, its removal marker read whole."""
    from sqlalchemy import text

    marker = rb_writer.SOFT_DELETE_COLUMN
    rows = db.session.execute(
        text(
            f'SELECT "ID", "Name", "ParentID", "Attribute", "{marker}" '
            f'FROM "{rb_writer.PLAYLIST_TABLE}"'
        )
    ).fetchall()
    nodes: list[Node] = []
    for key, name, parent, attribute, removed in rows:
        try:
            kind = None if attribute is None else int(attribute)
        except (TypeError, ValueError):
            kind = None
        nodes.append(
            Node(
                playlist_id=str(key),
                name="" if name is None else str(name),
                parent_id="" if parent is None else str(parent),
                kind=kind,
                # A MARKER THAT CANNOT SAY IS NOT LIVE (R-758): never written to.
                live=removed is not None and not bool(removed),
            )
        )
    return Nodes(nodes)


# The playlist named


def find(nodes: Nodes, named: str) -> Node:
    """The one node ``named`` reaches, by its row id or its path, or the refusal.

    A row id reaches the row, removed or not, so a removed one is refused by
    name below; a path reaches live nodes only. Both together, or several
    paths, list each with its path and id and refuse.
    """
    wanted = (named or "").strip()
    if not wanted:
        raise _refused(
            UNKNOWN, "no playlist was named", {"playlist": named},
            remedy=Remedy.FIX_COMMAND_LINE,
        )
    hits: dict[str, Node] = {}
    if wanted in nodes.by_id:
        hits[wanted] = nodes.by_id[wanted]
    for one in nodes.at(wanted):
        hits[one.playlist_id] = one
    if not hits:
        raise _refused(
            UNKNOWN,
            f"no playlist is at {wanted!r}, as a row id or as a path from the top of the "
            f"tree, each folder's name joined by {PATH_SEPARATOR.strip()!r} with a space on "
            f"each side; nothing was written",
            {"playlist": wanted}, remedy=Remedy.FIX_COMMAND_LINE,
        )
    if len(hits) > 1:
        listed = [f"{nodes.path(one)} (row {one.playlist_id})" for _key, one in sorted(hits.items())]
        raise _refused(
            AMBIGUOUS,
            f"{wanted!r} reaches {len(hits)} playlists: " + "; ".join(listed)
            + "; name the one meant by its row id, and nothing was written",
            {"playlist": wanted, "reached": sorted(hits)}, remedy=Remedy.FIX_COMMAND_LINE,
        )
    return next(iter(hits.values()))


@dataclass(frozen=True, slots=True)
class Elsewhere:
    """What the verbs above this layer write, named by the command that runs the engine.

    ``favourites`` is the playlist every favourite is in, by the favourites
    verbs' own chooser; ``playlists`` each playlist another verb keeps by id,
    with what keeps it, such as the swipe app's Liked and Disliked.
    """

    favourites: str | None = None
    playlists: tuple[tuple[str, str], ...] = ()


def _owned_tops(cfg: config.Config, nodes: Nodes, elsewhere: Elsewhere) -> dict[str, str]:
    """Each node whose subtree Cratekit writes, by id, to what writes it.

    The roots the taxonomy names at the top (the tree, INBOX, the inspiration
    and catalog folders, the long tracks), every root the tree registry
    recorded, each twin folder, another app's folder, the favourites home, and
    each playlist ``elsewhere`` names.
    """
    declared = active_taxonomy.load(cfg)
    tops = numbers.product_root_names(declared)
    owned: dict[str, str] = {}
    for one in nodes.by_id.values():
        if not one.live or one.parent_id not in rb_writer.ROOT_PARENT_SENTINELS:
            continue
        if one.name in tops:
            owned[one.playlist_id] = f"the {one.name!r} tree Cratekit builds"
        elif numbers.TWIN_FOLDER.fullmatch(one.name):
            owned[one.playlist_id] = "a twin folder sync twins keeps the same as the account"
        elif foreign_tree.is_foreign_root(one.name, one.parent_id, one.kind):
            owned[one.playlist_id] = "another app's folder, left exactly as it is"
    registry = tree_registry.read(cfg)
    for record in registry.trees:
        if record.root_id:
            owned.setdefault(str(record.root_id), f"the tree {record.tree_id!r} Cratekit governs")
    # EVERY ANCHOR, a tree with no record among them: a reader found that root for it (U1118).
    for anchor in registry.anchors:
        owned.setdefault(str(anchor.root_id), f"the tree {anchor.tree_id!r} Cratekit governs")
    owned.update((str(key), said) for key, said in elsewhere.playlists)
    source = elsewhere.favourites or numbers.favourites_source(declared)
    for one in nodes.by_id.values():
        if source is not None and one.live and one.kind == 0 and one.name == source:
            home = nodes.parent(one) or one
            owned.setdefault(home.playlist_id, "the favourites the favourites verbs keep")
    return owned


def assert_writable(
    cfg: config.Config, nodes: Nodes, node: Node, *, doing: str, elsewhere: Elsewhere = Elsewhere()
) -> None:
    """Refuse, by name, ``node`` as a playlist a person made that ``doing`` may write.

    A folder, a smart playlist, a removed playlist, a row of no recorded kind,
    and a playlist inside anything :func:`_owned_tops` names.
    """
    where = f"{nodes.path(node)!r} (row {node.playlist_id})"
    if not node.live or not all(link.live for link in nodes.chain(node)):
        what = "a removed playlist, or one in a removed folder"
    elif node.kind is None:
        what = "a playlist row of no recorded kind, so whether it is a playlist is not known"
    elif node.kind == 1:
        what = "a folder, which holds no tracks of its own"
    elif node.kind != 0:
        what = "a smart playlist, whose tracks rekordbox chooses"
    else:
        what = ""
    if what:
        raise _refused(
            REFUSED, f"{where} is {what}; {doing}, so nothing was written",
            {"playlist": node.playlist_id, "path": nodes.path(node)},
            remedy=Remedy.FIX_COMMAND_LINE,
        )
    owned = _owned_tops(cfg, nodes, elsewhere)
    for link in nodes.chain(node):
        if link.playlist_id in owned:
            raise _refused(
                REFUSED,
                f"{where} is inside {owned[link.playlist_id]}, whose next pass would undo "
                f"tracks put there by hand; {doing} only on a playlist a person made, so "
                f"nothing was written",
                {"playlist": node.playlist_id, "path": nodes.path(node), "owned_by": link.playlist_id},
                remedy=Remedy.FIX_COMMAND_LINE,
            )


# The tracks


@dataclass(frozen=True, slots=True)
class Track:
    """One track the plan puts on the playlist, as the collection holds it, read only."""

    content_id: str
    title: str
    artist: str
    #: The key and the tempo as read, never written.
    key: str
    tempo: str
    length: str
    #: The place it takes, 1 the first, once the commit closes the playlist up.
    position: int

    def shown(self) -> dict[str, Any]:
        return {
            "action": "add", "position": self.position, "row": self.content_id,
            "title": self.title, "artist": self.artist, "key": self.key,
            "tempo": self.tempo, "length": self.length,
        }


def _clock(seconds: Any) -> str:
    try:
        whole = int(seconds or 0)
    except (TypeError, ValueError):
        return ""
    return f"{whole // 60}:{whole % 60:02d}" if whole > 0 else ""


def _tempo(value: Any) -> str:
    """The collection's tempo, held in hundredths, as rekordbox shows it. READ ONLY."""
    try:
        hundredths = int(value or 0)
    except (TypeError, ValueError):
        return ""
    return f"{hundredths / 100:.2f}" if hundredths > 0 else ""


def _artist(row: Any) -> str:
    try:
        named = getattr(row, "ArtistName", None)
    except Exception:  # noqa: BLE001 - a relationship the copy cannot load reads as no name
        named = None
    return "" if named is None else str(named)


def tracks(db: Any, ids: Sequence[str], first: int) -> tuple[Track, ...]:
    """Each row as a track, placed from ``first`` on, or the refusal naming every row not live."""
    keys = {str(one.ID): str(one.ScaleName or "") for one in db.get_key()}
    unknown: list[str] = []
    removed: list[str] = []
    found: list[Track] = []
    for at, content_id in enumerate(ids):
        row = db.get_content(ID=str(content_id))
        if row is None:
            unknown.append(str(content_id))
            continue
        if trees.soft_delete_marker(row):
            removed.append(str(content_id))
            continue
        found.append(
            Track(
                content_id=str(row.ID),
                title=str(getattr(row, "Title", "") or ""),
                artist=_artist(row),
                key=keys.get(str(getattr(row, "KeyID", "") or ""), ""),
                tempo=_tempo(getattr(row, "BPM", None)),
                length=_clock(getattr(row, "Length", None)),
                position=first + at,
            )
        )
    if unknown or removed:
        said = []
        if unknown:
            said.append(f"{len(unknown)} the library does not hold: {', '.join(unknown)}")
        if removed:
            said.append(f"{len(removed)} the library holds as removed: {', '.join(removed)}")
        raise _refused(
            ROW_UNKNOWN,
            f"{len(unknown) + len(removed)} row id(s) name no live track; "
            + "; ".join(said) + "; nothing was written",
            {"unknown": unknown, "removed": removed}, remedy=Remedy.FIX_COMMAND_LINE,
        )
    return tuple(found)


# The plan


#: One membership as the plan holds it: ``(membership id, content id, place)``.
Held = tuple[str, str, int]


def held_rows(db: Any, playlist_id: str) -> tuple[Held, ...]:
    """The live memberships of one playlist, in its order."""
    songs = [
        song
        for song in db.get_playlist_songs(PlaylistID=str(playlist_id))
        if not rb_writer.membership_removed(song)
    ]
    rows = [(str(song.ID), str(song.ContentID), int(song.TrackNo or 0)) for song in songs]
    return tuple(sorted(rows, key=lambda one: (one[2], one[0])))


@dataclass(frozen=True, slots=True)
class AddPlan:
    """What one run puts where, and what it was read against."""

    #: The playlist added to, or, for a new one, the playlist it sits beside.
    playlist_id: str
    path: str
    #: The folder written into: the playlist's own, or the new playlist's.
    parent_id: str
    #: The new playlist's name, or None for an append.
    new_name: str | None
    asked: tuple[str, ...]
    adds: tuple[Track, ...]
    #: Rows asked for that the playlist holds already, skipped and said.
    already: tuple[str, ...]
    #: The live memberships of the playlist added to, or of the one beside.
    held: tuple[Held, ...]
    #: Each held membership the commit's closing up moves, as ``numbers.held_moves`` reads it.
    gaps: tuple[tuple[str, str, int, int], ...] = ()
    digest: str = ""

    @property
    def new(self) -> bool:
        return self.new_name is not None

    @property
    def writes(self) -> bool:
        return self.new or bool(self.adds)

    @property
    def written_path(self) -> str:
        """The path of the playlist the tracks end on."""
        if not self.new:
            return self.path
        above = self.path.rsplit(PATH_SEPARATOR, 1)[0] if PATH_SEPARATOR in self.path else ""
        return f"{above}{PATH_SEPARATOR}{self.new_name}" if above else str(self.new_name)

    @property
    def before(self) -> int:
        """The tracks the written playlist holds before the run."""
        return 0 if self.new else len(self.held)

    @property
    def after(self) -> int:
        return self.before + len(self.adds)

    def identity(self) -> dict[str, Any]:
        """What the gate approves: where, every add and its place, and what was held."""
        return {
            "kind": WORKFLOW,
            "playlist": self.playlist_id,
            "parent": self.parent_id,
            "new": self.new_name,
            "adds": [[one.content_id, one.position] for one in self.adds],
            "already": list(self.already),
            "held": [list(one) for one in self.held],
            "gaps": [list(one) for one in self.gaps],
        }


def plan(cfg: config.Config, db: Any, *, playlist: str, ids: Sequence[str],
         new: str | None = None, elsewhere: Elsewhere = Elsewhere()) -> AddPlan:
    """The plan over the library as it stands on ``db``: refused, or digested for its gate."""
    nodes = read_nodes(db)
    node = find(nodes, playlist)
    if new is None:
        assert_writable(
            cfg, nodes, node, doing="tracks are put only on a playlist a person made",
            elsewhere=elsewhere,
        )
        held = held_rows(db, node.playlist_id)
        present = {one[1] for one in held}
        already = tuple(one for one in ids if one in present)
        fresh = [one for one in ids if one not in present]
        tracked = tracks(db, fresh, len(held) + 1)
        gaps = numbers.held_moves(db, [node.playlist_id]) if tracked else ()
    else:
        name = new.strip()
        assert_writable(
            cfg, nodes, node, doing="a new playlist is made only beside a playlist a person made",
            elsewhere=elsewhere,
        )
        _assert_name_free(nodes, node, name)
        held = held_rows(db, node.playlist_id)
        already = ()
        tracked = tracks(db, ids, 1)
        gaps = ()
    planned = AddPlan(
        playlist_id=node.playlist_id,
        path=nodes.path(node),
        parent_id="" if node.parent_id in rb_writer.ROOT_PARENT_SENTINELS else node.parent_id,
        new_name=None if new is None else new.strip(),
        asked=tuple(ids),
        adds=tracked,
        already=already,
        held=held,
        gaps=tuple(gaps),
    )
    return replace(planned, digest=digest_of(planned.identity()))


def _assert_name_free(nodes: Nodes, beside: Node, name: str) -> None:
    """Refuse a new playlist's name that is empty, holds the separator, or is taken in its folder."""
    if not name or PATH_SEPARATOR.strip() in name:
        raise _refused(
            INVALID,
            f"{name!r} is not a name a new playlist can take; give it a name of its own, "
            f"with no {PATH_SEPARATOR.strip()!r} in it",
            {"new": name}, remedy=Remedy.FIX_COMMAND_LINE,
        )
    taken = [one for one in nodes.siblings(beside.parent_id) if one.name == name]
    if taken:
        listed = "; ".join(f"{nodes.path(one)} (row {one.playlist_id})" for one in taken)
        raise _refused(
            REFUSED,
            f"the name {name!r} is taken in that folder already: {listed}; give the new "
            f"playlist a name of its own, so nothing was written",
            {"new": name, "taken": [one.playlist_id for one in taken]},
            remedy=Remedy.FIX_COMMAND_LINE,
        )


def payload(planned: AddPlan) -> dict[str, Any]:
    """The plan as the gate shows it: one item per track, in playing order."""
    return {
        "digest": planned.digest,
        "items": [one.shown() for one in planned.adds],
        "totals": {
            "added": len(planned.adds),
            "already there": len(planned.already),
            "before": planned.before,
            "after": planned.after,
        },
        "chunk": None,
    }


def facts(planned: AddPlan) -> dict[str, Any]:
    """The lines beside the items on the gate screen."""
    shown: dict[str, Any] = {
        "playlist": planned.written_path,
        "made": (
            f"new, in the folder of {planned.path!r}, which is left as it is"
            if planned.new else "no, the tracks go after its last track"
        ),
        "length": f"{planned.before} track(s) before, {planned.after} after",
        "tracks in order": [
            f"{one.position}. {one.title or one.content_id}"
            + (f" by {one.artist}" if one.artist else "")
            + f", key {one.key or 'none read'}, tempo {one.tempo or 'none read'}, "
            f"length {one.length or 'none read'} (row {one.content_id})"
            for one in planned.adds
        ],
    }
    if planned.already:
        shown["already there, skipped"] = list(planned.already)
    return shown


# The write


@dataclass(frozen=True, slots=True)
class Added:
    """What a write did, read back."""

    playlist_id: str
    added: tuple[str, ...]
    session_id: str
    disagreements: tuple[str, ...] = ()


def apply(
    cfg: config.Config,
    db: Any,
    approved: AddPlan,
    *,
    analysis_roots: Iterable[Path | str],
    playlist: str,
    elsewhere: Elsewhere = Elsewhere(),
) -> Added:
    """Write the approved plan in one guarded commit, then read the order back.

    THE PLAN IS TAKEN AGAIN ON THIS HANDLE FIRST, by the same names, and a
    digest that moved refuses ``decision-stale``. THE OUT OF BAND RESTORE IS
    DETECTED BEFORE THE FINGERPRINT IS TOUCHED.
    """
    roots = [Path(one) for one in analysis_roots]
    if not roots:
        raise ValueError(
            "analysis_roots is empty, so the analysis-file watch would watch nothing; "
            "name the roots this write could touch"
        )
    again = plan(
        cfg, db, playlist=playlist, ids=approved.asked, new=approved.new_name, elsewhere=elsewhere
    )
    if again.digest != approved.digest:
        raise _refused(
            "decision-stale",
            f"{approved.written_path!r} is not as the approved plan read it, so nothing was "
            f"written; run it again and approve what it shows now",
            {"approved": approved.digest, "now": again.digest},
        )
    convergence.detect_out_of_band_restore(cfg, db, tree_registry.read(cfg))
    made: list[str] = []
    inserted: list[str] = []
    with (
        session.assert_gates(
            cfg, workflow=WORKFLOW, analysis_roots=roots, keep=session.Keep.RECORD
        ) as gates,
        rb_writer.commit_witness(db) as witness,
    ):
        record, _capture = trees.attached_capture(gates, cfg, db)
        before = rb_writer.node_tables(db)
        try:
            target = _target(db, again, made)
            inserted.extend(
                rb_writer.add_memberships(db, target, [one.content_id for one in again.adds])
            )
            _confined(db, before, again, target, inserted, made)
            rb_writer.commit_guarded(db)
        except BaseException:
            trees.rollback_quietly(db)
            # An exception is not proof nothing landed; the witness is.
            if witness.landed:
                _record_commit(record, cfg, len(inserted) + len(made))
            raise
        _record_commit(record, cfg, len(inserted) + len(made))
        convergence.record_fingerprint(cfg, db)
        written = str(target.ID)
    return Added(
        playlist_id=written,
        added=tuple(inserted),
        session_id=record.session_id,
        disagreements=read_back(db, again, written),
    )


def _record_commit(record: session.SessionRecord, cfg: config.Config, created: int) -> None:
    """Record the commit on the session, so a restore lists what it would take back."""
    if created:
        change = session.ChangeSummary((session.TreeChange(tree=WORKFLOW, created=created),))
        session.record_commit(record, WORKFLOW, change, cfg)


def _target(db: Any, planned: AddPlan, made: list[str]) -> Any:
    """The playlist row written: the one named, or the new one made in its folder."""
    if not planned.new:
        return db.get_playlist(ID=planned.playlist_id)
    parent = db.get_playlist(ID=planned.parent_id) if planned.parent_id else None
    # NO SEQUENCE GIVEN, so no sibling is renumbered: the binding numbers it
    # after the folder's count, last unless a sibling's number is past it.
    row = db.create_playlist(str(planned.new_name), parent=parent)
    made.append(str(row.ID))
    return row


def _confined(
    db: Any, before: rb_writer.NodeTables, planned: AddPlan, target: Any,
    inserted: Sequence[str], made: Sequence[str],
) -> None:
    """Refuse, read from SQL before the commit, a write that reached what the plan did not name.

    No track row changes; no playlist row disappears or changes, bar the
    bookkeeping of the one written; the only playlist row added is the one
    made; no membership that existed changes; and the memberships added are
    the plan's tracks, in the playlist written, and nothing else.
    """
    db.session.flush()
    after = rb_writer.node_tables(db)
    target_id = str(target.ID)
    wrong: list[str] = []
    if before.content != after.content:
        wrong.append(f"a {rb_writer.CONTENT_TABLE} row changed, and a playlist add changes no track")
    for key in sorted(set(before.playlists) - set(after.playlists)):
        wrong.append(f"the {rb_writer.PLAYLIST_TABLE} row {key!r} disappeared")
    for key in sorted(set(after.playlists) - set(before.playlists) - set(made)):
        wrong.append(f"an unplanned {rb_writer.PLAYLIST_TABLE} row {key!r} was added")
    for key in sorted(set(before.playlists) & set(after.playlists)):
        moved = {
            name for name, old, new in zip(before.playlist_columns, before.playlists[key],
                                           after.playlists[key])
            if old != new
        }
        if key == target_id:
            moved -= _BOOKKEEPING
        if moved:
            wrong.append(f"the {rb_writer.PLAYLIST_TABLE} row {key!r} changed {sorted(moved)}")
    for key in sorted(set(before.memberships) - set(after.memberships)):
        wrong.append(f"the {rb_writer.MEMBERSHIP_TABLE} row {key!r} disappeared")
    for key in sorted(set(before.memberships) & set(after.memberships)):
        if before.memberships[key] != after.memberships[key]:
            wrong.append(f"the {rb_writer.MEMBERSHIP_TABLE} row {key!r}, held before, changed")
    columns = after.membership_columns
    at_playlist, at_content = columns.index("PlaylistID"), columns.index("ContentID")
    added = [after.memberships[key] for key in sorted(set(after.memberships) - set(before.memberships))]
    reached = sorted((str(row[at_playlist]), str(row[at_content])) for row in added)
    expected = sorted((target_id, str(one)) for one in inserted)
    if reached != expected or sorted(inserted) != sorted(one.content_id for one in planned.adds):
        wrong.append(
            f"the memberships added {reached} are not the plan's tracks in the playlist "
            f"{target_id!r}"
        )
    if wrong:
        db.rollback()
        raise _refused(
            "whitelist-violation",
            "the playlist add reached what its plan does not name, read from SQL before "
            "the commit, so nothing was written:\n  - " + "\n  - ".join(wrong),
            {"violations": wrong},
        )


#: What a playlist row written may change beside its tracks: the binding's bookkeeping.
_BOOKKEEPING = frozenset({"updated_at", "usn", "rb_local_usn"})


def read_back(db: Any, planned: AddPlan, written: str) -> tuple[str, ...]:
    """Each way the playlist, read from the database, is not the plan's exact order."""
    live = [one[1] for one in held_rows(db, written)]
    wanted = [one[1] for one in planned.held] if not planned.new else []
    wanted += [one.content_id for one in planned.adds]
    problems: list[str] = []
    if live != wanted:
        problems.append(
            f"the playlist {written!r} reads back {live}, not the plan's order {wanted}"
        )
    places = [one[2] for one in held_rows(db, written)]
    if places != list(range(1, len(places) + 1)):
        problems.append(f"the playlist {written!r} reads back places {places}, not 1 to {len(places)}")
    if planned.new and held_rows(db, planned.playlist_id) != planned.held:
        problems.append(f"the playlist {planned.playlist_id!r} beside it changed")
    return tuple(problems)


def assert_read_back(done: Added) -> None:
    """Refuse an answer the database does not hold."""
    if done.disagreements:
        raise _refused(
            "session-committed-unverified",
            "the playlist read back from the database is not the plan's: "
            + "; ".join(done.disagreements)
            + "; the commit landed and this answer cannot be vouched for",
            {"disagreements": list(done.disagreements), "session": done.session_id},
        )


__all__ = [
    "AMBIGUOUS", "INVALID", "PATH_SEPARATOR", "REFUSED", "ROW_UNKNOWN", "UNKNOWN", "WORKFLOW",
    "AddPlan", "Added", "Elsewhere", "Node", "Nodes", "Track", "apply", "assert_read_back",
    "assert_writable", "facts", "find", "held_rows", "payload", "plan", "read_back",
    "read_nodes", "row_ids", "tracks",
]
