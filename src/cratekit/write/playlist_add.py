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

A playing order file (U1152) places every track instead of appending, by
:func:`placement`: each track it names takes, in its order, the places the
named tracks hold, and every other keeps its place. Each held track it moves
is a :class:`Move`, shown on the gate and digested with its places.

The write is one guarded commit inside a gated session with its capture, the
plan taken again on the write handle first, what the commit reaches confined
to the plan before it, and the exact order read back after it.

NOTHING HERE WRITES A TEMPO, A BPM OR A GRID: the gate shows each track's key
and tempo as the collection holds them, read and never written.

Layer: write.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime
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
    ids = [row] if row else _file_ids(str(rows_file), "rows")
    if not ids:
        raise _refused(
            INVALID, f"{rows_file or row!r} names no row, so there is nothing to put on a playlist",
            {"row": row or "", "rows": rows_file or ""}, remedy=Remedy.FIX_COMMAND_LINE,
        )
    return _named_once(ids, "rows")


def order_ids(order_file: str) -> tuple[str, ...]:
    """The content row ids of a playing order file, one per line, as :func:`row_ids` reads a file (U1152).

    A ROW NAMED TWICE REFUSES, since which of its places is meant is not known,
    and a file that names no row refuses, since an order of nothing places nothing.
    """
    ids = _file_ids(order_file, "order")
    if not ids:
        raise _refused(
            INVALID,
            f"the order file {order_file!r} names no row, so it gives no order to place the "
            f"rows in; name the set's rows in playing order, one per line",
            {"order": order_file}, remedy=Remedy.FIX_COMMAND_LINE,
        )
    return _named_once(ids, "order")


def _file_ids(path: str, flag: str) -> list[str]:
    """Each row id a file names, one per line, a blank line and a line opening ``#`` skipped."""
    try:
        said = Path(path).read_text(encoding="utf-8-sig").splitlines()
    except (OSError, UnicodeDecodeError) as exc:
        raise _refused(
            INVALID, f"the file of row ids {path!r} could not be read: {exc}",
            {flag: path}, remedy=Remedy.FIX_COMMAND_LINE,
        ) from None
    return [one.strip() for one in said if one.strip() and not one.strip().startswith("#")]


def _named_once(ids: Sequence[str], flag: str) -> tuple[str, ...]:
    """``ids`` as given, or the refusal naming each row named more than once."""
    twice = sorted({one for one in ids if ids.count(one) > 1})
    if twice:
        raise _refused(
            INVALID,
            f"the row(s) {', '.join(twice)} are named more than once in the {flag} given, so "
            f"which place each takes is not known; name each row once, in playing order",
            {flag: twice}, remedy=Remedy.FIX_COMMAND_LINE,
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
                f"{where} is {'' if link is node else 'inside '}{owned[link.playlist_id]}, "
                f"whose next pass would undo tracks put there by hand; {doing}, so nothing "
                f"was written",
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
    #: The playing order file's rows, or None when no order file was given (U1152).
    order: tuple[str, ...] | None = None
    #: Each held track the order file moves to another place, in its new order.
    moves: tuple[Move, ...] = ()
    #: Rows the order file names that are on neither the playlist nor the rows, ignored.
    ignored: tuple[str, ...] = ()

    @property
    def new(self) -> bool:
        return self.new_name is not None

    @property
    def writes(self) -> bool:
        return self.new or bool(self.adds) or bool(self.moves)

    def places(self) -> dict[str, int]:
        """Each held membership's place after the write, 1 the first, by membership id."""
        moved = {one.membership_id: one.after for one in self.moves}
        return {key: moved.get(key, at) for at, (key, _content, _number) in enumerate(self.held, 1)}

    def final(self) -> list[str]:
        """The written playlist's tracks after the write, in order, by content row id."""
        if self.new:
            return [one.content_id for one in self.adds]
        placed = self.places()
        rows = [(placed[key], content) for key, content, _number in self.held]
        rows += [(one.position, one.content_id) for one in self.adds]
        return [content for _place, content in sorted(rows)]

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
            # ONLY WITH AN ORDER FILE, so a plan without one digests as it did (U1152).
            **(
                {}
                if self.order is None
                else {
                    "order": list(self.order),
                    "moves": [list(one.identity()) for one in self.moves],
                    "ignored": list(self.ignored),
                }
            ),
        }


@dataclass(frozen=True, slots=True)
class Move:
    """One held track the order file moves (U1152): a change to what the playlist holds."""

    membership_id: str
    content_id: str
    title: str
    #: Its shown place before the write and after it, 1 the first.
    before: int
    after: int

    def identity(self) -> tuple[str, str, int, int]:
        return (self.membership_id, self.content_id, self.before, self.after)

    def shown(self) -> dict[str, Any]:
        return {
            "action": "move", "position": self.after, "from": self.before,
            "row": self.content_id, "title": self.title,
        }


def placement(
    held: Sequence[str], fresh: Sequence[str], order: Sequence[str]
) -> tuple[list[str], tuple[str, ...]]:
    """The playlist's order after the run, and the order file's rows it ignores (U1152).

    THE ONE RULE: the held tracks in their order, then the new rows in their
    file's order; each track the order file names takes, in the order file's
    order, the places the named tracks hold there; every track it does not name
    keeps its place. A row the order file names that is in neither is ignored.
    The caller refuses a named track held twice, so each named track is one place.
    """
    combined = [*held, *fresh]
    on = set(combined)
    ignored = tuple(one for one in order if one not in on)
    ranked = [one for one in order if one in on]
    named = set(ranked)
    taking = iter(ranked)
    return [next(taking) if one in named else one for one in combined], ignored


def _placed(
    db: Any, held: Sequence[Held], tracked: Sequence[Track], order: Sequence[str]
) -> tuple[tuple[Track, ...], tuple[Move, ...], tuple[str, ...]]:
    """The adds at the order file's places, the held tracks it moves, and the rows it ignores."""
    contents = [one[1] for one in held]
    named = set(order)
    twice = sorted({one for one in contents if contents.count(one) > 1 and one in named})
    if twice:
        raise _refused(
            INVALID,
            f"the playlist holds the track(s) {', '.join(twice)} more than once, so which of "
            f"its places the order file gives each is not known; leave them out of the order "
            f"file, or take the second off by hand, and nothing was written",
            {"order": twice}, remedy=Remedy.FIX_COMMAND_LINE,
        )
    placed, ignored = placement(contents, [one.content_id for one in tracked], order)
    at = {content: index for index, content in enumerate(placed, 1)}
    adds = tuple(sorted((replace(one, position=at[one.content_id]) for one in tracked),
                        key=lambda one: one.position))
    moves: list[Move] = []
    for index, (key, content, _number) in enumerate(held, 1):
        # A track the order file does not name keeps its place, held twice or not.
        after = at[content] if content in named else index
        if after != index:
            moves.append(Move(key, content, _title(db, content), index, after))
    return adds, tuple(sorted(moves, key=lambda one: one.after)), ignored


def _title(db: Any, content_id: str) -> str:
    row = db.get_content(ID=str(content_id))
    return "" if row is None else str(getattr(row, "Title", "") or "")


def plan(cfg: config.Config, db: Any, *, playlist: str, ids: Sequence[str],
         new: str | None = None, elsewhere: Elsewhere = Elsewhere(),
         order: Sequence[str] | None = None) -> AddPlan:
    """The plan over the library as it stands on ``db``: refused, or digested for its gate.

    ``order``, a playing order file's rows (U1152), places every track by
    :func:`placement`; None appends, as before it.
    """
    if order is not None and new is not None:
        raise invalid(
            "--order is said only when adding to a playlist; a new playlist takes the rows in "
            "the order the rows give"
        )
    nodes = read_nodes(db)
    node = find(nodes, playlist)
    moves: tuple[Move, ...] = ()
    ignored: tuple[str, ...] = ()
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
        if order is not None:
            tracked, moves, ignored = _placed(db, held, tracked, order)
        gaps = numbers.held_moves(db, [node.playlist_id]) if tracked or moves else ()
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
        order=None if order is None else tuple(order),
        moves=moves,
        ignored=ignored,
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
    """The plan as the gate shows it: one item per track added or moved, in playing order."""
    items = sorted(
        [one.shown() for one in (*planned.adds, *planned.moves)],
        key=lambda one: one["position"],
    )
    totals: dict[str, Any] = {
        "added": len(planned.adds),
        "already there": len(planned.already),
        "before": planned.before,
        "after": planned.after,
    }
    if planned.order is not None:
        totals["moved"] = len(planned.moves)
    return {"digest": planned.digest, "items": items, "totals": totals, "chunk": None}


def facts(planned: AddPlan) -> dict[str, Any]:
    """The lines beside the items on the gate screen."""
    shown: dict[str, Any] = {
        "playlist": planned.written_path,
        "made": (
            f"new, in the folder of {planned.path!r}, which is left as it is"
            if planned.new
            else "no, the tracks go after its last track"
            if planned.order is None
            else "no, each track goes at the place the order file gives, and every track "
            "it does not name keeps its place"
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
    if planned.moves:
        shown["moved"] = [
            f"{one.after}. {one.title or one.content_id} (row {one.content_id}), "
            f"from place {one.before}"
            for one in planned.moves
        ]
    if planned.already:
        shown["already there, skipped"] = list(planned.already)
    if planned.ignored:
        shown["order file rows ignored"] = list(planned.ignored)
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
        cfg, db, playlist=playlist, ids=approved.asked, new=approved.new_name, elsewhere=elsewhere,
        order=approved.order,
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
            if again.order is not None:
                _place(db, again, target)
            _confined(db, before, again, target, inserted, made)
            rb_writer.commit_guarded(db)
        except BaseException:
            trees.rollback_quietly(db)
            # An exception is not proof nothing landed; the witness is.
            if witness.landed:
                _record_commit(record, cfg, len(inserted) + len(made), len(again.moves))
            raise
        _record_commit(record, cfg, len(inserted) + len(made), len(again.moves))
        convergence.record_fingerprint(cfg, db)
        written = str(target.ID)
    return Added(
        playlist_id=written,
        added=tuple(inserted),
        session_id=record.session_id,
        disagreements=read_back(db, again, written),
    )


def _record_commit(
    record: session.SessionRecord, cfg: config.Config, created: int, moved: int = 0
) -> None:
    """Record the commit on the session, so a restore lists what it would take back.

    ``moved``, the held tracks the order file moved (U1152), counts as updated.
    """
    if created or moved:
        change = session.ChangeSummary(
            (session.TreeChange(tree=WORKFLOW, created=created, updated=moved),)
        )
        session.record_commit(record, WORKFLOW, change, cfg)


def _place(db: Any, planned: AddPlan, target: Any) -> None:
    """Number every live membership of the playlist at its planned place, 1 to N (U1152).

    Through the binding, so the whitelist judges each ``TrackNo`` as it judges
    ``sync pair``'s renumbering, and only a membership whose number changes is
    touched. The playlist is recorded touched, so the commit's closing up parks
    a removed row at 0 (U958). A membership the plan does not place is left as
    it is, for :func:`_confined` to refuse. DOES NOT COMMIT.
    """
    db.session.flush()
    held = planned.places()
    added = {one.content_id: one.position for one in planned.adds}
    now = datetime.now()
    for song in db.get_playlist_songs(PlaylistID=str(target.ID)):
        if rb_writer.membership_removed(song):
            continue
        place = held.get(str(song.ID), added.get(str(song.ContentID)))
        if place is not None and int(song.TrackNo or 0) != place:
            song.TrackNo = place
            song.updated_at = now
    rb_writer.record_touched(db, target.ID)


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
    made; no membership that existed changes, bar, with an order file, a held
    membership's number set to the place the plan gives it (U1152); and the
    memberships added are the plan's tracks, in the playlist written, at their
    planned places with an order file, and nothing else.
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
    columns = after.membership_columns
    at_playlist, at_content = columns.index("PlaylistID"), columns.index("ContentID")
    at_number = columns.index(_NUMBER)
    # WITH AN ORDER FILE (U1152) a held membership of the playlist written may
    # change its number, to its planned place, and its bookkeeping, and nothing else.
    placed = planned.places() if planned.order is not None else {}
    for key in sorted(set(before.memberships) & set(after.memberships)):
        old, new = before.memberships[key], after.memberships[key]
        if old == new:
            continue
        moved = {name for name, was, now in zip(columns, old, new) if was != now}
        if key in placed and moved - _BOOKKEEPING <= {_NUMBER}:
            if int(new[at_number] or 0) == placed[key]:
                continue
            wrong.append(
                f"the {rb_writer.MEMBERSHIP_TABLE} row {key!r}, held before, is numbered "
                f"{new[at_number]}, not the place {placed[key]} the plan gives it"
            )
            continue
        wrong.append(f"the {rb_writer.MEMBERSHIP_TABLE} row {key!r}, held before, changed")
    added = [after.memberships[key] for key in sorted(set(after.memberships) - set(before.memberships))]
    reached = sorted((str(row[at_playlist]), str(row[at_content])) for row in added)
    expected = sorted((target_id, str(one)) for one in inserted)
    if reached != expected or sorted(inserted) != sorted(one.content_id for one in planned.adds):
        wrong.append(
            f"the memberships added {reached} are not the plan's tracks in the playlist "
            f"{target_id!r}"
        )
    if planned.order is not None:
        position = {one.content_id: one.position for one in planned.adds}
        for row in added:
            wanted = position.get(str(row[at_content]))
            if wanted is not None and int(row[at_number] or 0) != wanted:
                wrong.append(
                    f"the {rb_writer.MEMBERSHIP_TABLE} row added for {row[at_content]!r} is "
                    f"numbered {row[at_number]}, not the place {wanted} the plan gives it"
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

#: The membership column a track's place on its playlist is held in, as the binding names it.
_NUMBER = "TrackNo"


def read_back(db: Any, planned: AddPlan, written: str) -> tuple[str, ...]:
    """Each way the playlist, read from the database, is not the plan's exact order."""
    live = [one[1] for one in held_rows(db, written)]
    wanted = planned.final()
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
    "AddPlan", "Added", "Elsewhere", "Move", "Node", "Nodes", "Track", "apply",
    "assert_read_back", "assert_writable", "facts", "find", "held_rows", "order_ids", "payload",
    "placement", "plan", "read_back", "read_nodes", "row_ids", "tracks",
]
