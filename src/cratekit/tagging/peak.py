"""``crate tag peak``'s engine: mark chosen tracks Peak by hand, or take the mark off (U1125).

PEAK IS A BAND ONLY A PERSON FILLS. The energy model saturates at the top of its
scale, so no level tells a peak time track from a high one, and the taxonomy's
Peak band (``[energy.peak]``) is one no level files into. A track is Peak when
its file carries the peak hand mark (:mod:`cratekit.write.hand_marks`, the field
``peak``, the tag ``peakhand``), whose value is the day it was set. THE ENERGY
LEVEL IS NEVER WRITTEN HERE, so taking the mark off returns the track to the band
its level names; and no beat grid, tempo or BPM is: the mark is the only field.

One row is one outcome. A row to ``mark`` gets the mark on its file and moves, in
each genre folder that files it, from its level's band into the folder's Peak
playlist, which is made under the folder when the tree holds none yet;
``clear`` is the reverse. A file already as asked whose memberships are behind is
moved with no file write, so a run that stopped half way is finished by running
it again. The move is ``organize mirror-edits``' own change and writer (U1024's
seam, :func:`cratekit.organize.mirror_edits.plan_peak_moves`), so ONE GUARDED
SESSION writes the file and the tree, the file first and read back, and its
record names each file with the mark it carried before.

Left, each with its reason: a row held out, gone from the collection, with no
file, with a file whose tags cannot be read (an unreadable mark is never read as
no mark), with no genre, whose genre files into a bucket with no energy split,
which has no Peak band, or with a place the write cannot reach, its genre folder
not in the tree or two playlists there of the place's name. SUCH A ROW IS LEFT
WHOLE, its file unwritten, so no run leaves a file marked and filed nowhere, or
cleared and still in Peak.

Layer: modules.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import date
from pathlib import Path
from typing import Any, ClassVar

from cratekit.cli.output import digest_of
from cratekit.core import config, routing, tags, taxonomy, tree_registry
from cratekit.core.cause import refuse
from cratekit.core.exit_codes import Remedy
from cratekit.organize import account_mirror, mirror_edits
from cratekit.tagging import second
from cratekit.write import hand_marks, rebuild, trees

#: The workflow the write's session record names.
WORKFLOW = "tag-peak"

#: The hand marked field, as :data:`cratekit.write.hand_marks.MARKS` names it.
FIELD = "peak"

#: Where the session record keeps each file's mark as it stood before the write.
RECORD_KEY = mirror_edits.PEAK_RECORD_KEY

#: The two outcomes that write, then why a row is left as it is.
MARK = "mark"
CLEAR = "clear"
ALREADY = "already-peak"
NOT_MARKED = "not-marked"
NO_GENRE = "no-genre"
NO_SPLIT = "no-energy-split"
UNREACHABLE = "place-unreachable"
HELD_OUT = "held-out"
ROW_GONE = "row-not-in-collection"
FILE_MISSING = "file-missing"
FILE_UNREADABLE = "file-unreadable"

OUTCOMES: tuple[str, ...] = (
    MARK, CLEAR, ALREADY, NOT_MARKED, NO_GENRE, NO_SPLIT, UNREACHABLE, HELD_OUT, ROW_GONE,
    FILE_MISSING, FILE_UNREADABLE,
)
WRITES: tuple[str, ...] = (MARK, CLEAR)
LEFT: tuple[str, ...] = OUTCOMES[2:]

#: The refusal of a ``--from-playlist`` that names no one playlist.
PLAYLIST_UNKNOWN = "tag-peak-playlist-unknown"

_ORIGIN = ("tagging", "peak")

_SAID = {
    ALREADY: "its file carries the mark and it is in every Peak playlist its genre files it into",
    NOT_MARKED: "its file carries no mark and it is in no Peak playlist its genre files it out of",
    NO_GENRE: "its file carries no genre, so no genre folder's Peak band can take it",
    HELD_OUT: "held out with --leave",
    ROW_GONE: "no live row of the collection has that content identifier",
    FILE_MISSING: "its file could not be found, so nothing is written",
    FILE_UNREADABLE: (
        "its file's tags cannot be read, and an unreadable mark is never read as no mark, "
        "so nothing is written"
    ),
}


@dataclass(frozen=True, slots=True)
class RowItem:
    """One chosen row, its outcome, and the playlists it leaves and joins: what ``tag peak`` and
    ``tag energy`` (U1244) each say of a row, beside the tags its own verb writes."""

    content_id: str
    action: str
    title: str = ""
    path: str = ""
    genre: str = ""
    reason: str = ""
    file_writes: bool = False
    leaves: tuple[str, ...] = ()
    joins: tuple[str, ...] = ()
    #: Places routing files it into that the write cannot reach, each named.
    waits: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class Item(RowItem):
    """One row marked Peak or cleared, left whole where any place cannot be reached.

    ``marked`` is the mark the file carries now, empty for none: the undo of a
    write. ``energy`` is the file's level, shown and never written.
    """

    energy: int | None = None
    marked: str = ""
    makes: tuple[str, ...] = ()

    def to_json(self) -> dict[str, Any]:
        return {
            "content_id": self.content_id,
            "title": self.title,
            "path": self.path,
            "genre": self.genre,
            "energy": self.energy,
            "peak_mark_was": self.marked,
            "action": self.action,
            "reason": self.reason,
            "file": "written" if self.file_writes else "as it is",
            "leaves": list(self.leaves),
            "joins": list(self.joins),
            "makes": list(self.makes),
            "cannot be reached": list(self.waits),
        }


@dataclass(frozen=True, slots=True, kw_only=True)
class MovePlan:
    """Every chosen row in one outcome, and each writing row's move as ``mirror-edits`` takes it."""

    #: The outcomes that write.
    WRITING: ClassVar[tuple[str, ...]] = ()

    items: tuple[Any, ...]
    counts: Mapping[str, int]
    #: Each writing row's change, by content identifier.
    moves: Mapping[str, mirror_edits.Change] = field(default_factory=dict)
    #: The playlist the rows were read from, empty when none was named.
    playlist: str = ""

    @property
    def writes(self) -> tuple[Any, ...]:
        return tuple(item for item in self.items if item.action in self.WRITING)

    @property
    def changes(self) -> tuple[mirror_edits.Change, ...]:
        """The writing rows' changes, in the plan's order."""
        return tuple(self.moves[item.content_id] for item in self.writes)


@dataclass(frozen=True, slots=True, kw_only=True)
class PeakPlan(MovePlan):
    """The rows marked Peak, or ``clear``, the rows whose mark is taken off."""

    WRITING: ClassVar[tuple[str, ...]] = WRITES

    clear: bool

    @property
    def digest(self) -> str:
        """The fingerprint an approval is bound to: every row, every outcome, and
        each move by the playlist rows it leaves and joins."""
        return digest_of(
            {
                "kind": WORKFLOW,
                "clear": self.clear,
                "items": [item.to_json() for item in self.items],
                "counts": dict(self.counts),
                "moves": [one.identity() for one in self.changes],
            }
        )

    def identity(self) -> dict[str, Any]:
        """What the digest covers, as lines a rehearsal that differs is read by."""
        return {
            "clear": self.clear,
            "items": [item.to_json() for item in self.items],
            "moves": [one.identity() for one in self.changes],
        }


@dataclass(frozen=True, slots=True)
class Written:
    """What an apply did: the rows whose file and memberships took, the files that did not, and
    the session whose record names each file."""

    session_id: str = ""
    took: tuple[str, ...] = ()
    unwritten: tuple[str, ...] = ()
    left: int = 0
    joined: int = 0
    made: tuple[str, ...] = ()

    @property
    def written(self) -> int:
        return len(self.took)

    @property
    def read_back(self) -> int:
        return len(self.took)


def assert_band_declared(declared: taxonomy.Taxonomy) -> None:
    """Refuse a mark where the taxonomy declares no Peak band at all, before anything is read."""
    if declared.energy.enabled and declared.energy.peak is not None:
        return
    raise refuse(
        "tag-peak-no-band",
        "this library's taxonomy declares no Peak band, the [energy.peak] table, so a "
        "mark would file no track anywhere; nothing was read or written",
        remedy=Remedy.FIX_CONFIG_VALUES,
        steps=(
            "run crate taxonomy upgrade, which adds the Peak band the shipped template "
            "declares to this library's copy, then run this again",
        ),
        origin=_ORIGIN,
        detail={},
    )


def playlist_rows(db: Any, path: str, *, unknown: str = PLAYLIST_UNKNOWN) -> tuple[str, ...]:
    """The live rows of the one playlist at ``path``, as ``tag second`` reads a path.

    A path that names no playlist, a folder, or more than one REFUSES, by the
    reason ``unknown``, rather than choosing, since a choice would mark rows
    nobody named.
    """
    node, why = second.playlist_at(db, path)
    if node is None:
        raise refuse(
            unknown,
            f"--from-playlist {path!r} names no one playlist of the library's tree: {why}; "
            f"nothing was read or written",
            steps=(
                "name the playlist by every folder above it, top first, joined by ' / ', "
                "as rekordbox's tree shows it",
            ),
            origin=_ORIGIN,
            detail={"playlist": path},
        )
    return second.members_of(db, node)


def chosen_rows(
    db: Any, rows: Iterable[str], playlist: str = "", *, unknown: str = PLAYLIST_UNKNOWN
) -> tuple[str, ...]:
    """Every row named, each once: the identifiers in the order given, then the playlist's."""
    picked = [str(one).strip() for one in rows if str(one).strip()]
    if playlist:
        picked += playlist_rows(db, playlist, unknown=unknown)
    return tuple(dict.fromkeys(picked))


def no_band_reason(declared: taxonomy.Taxonomy, genre: str) -> str:
    """Why a file of ``genre`` has no Peak band, the genre and its folder named, or empty."""
    bucket_id = routing.resolve_bucket(declared, genre).bucket_id
    if mirror_edits.peak_place(declared, bucket_id):
        return ""
    return (
        f"its genre {genre!r} files into {declared.bucket(bucket_id).display}, which has "
        f"no energy split and so no Peak band"
    )


def _shown(row: Any) -> str:
    artist = str(getattr(row, "ArtistName", "") or "").strip()
    title = str(getattr(row, "Title", "") or "").strip()
    return f"{artist} - {title}" if artist and title else title or artist


@dataclass(frozen=True, slots=True)
class RowRead:
    """One chosen row as a verb that marks files by hand reads it (U1244): its file's readings
    and the texts of the tags asked, blank for absent, or why it is left with neither."""

    content_id: str
    left: str = ""
    shown: str = ""
    file: Path | None = None
    truth: rebuild.Truth | None = None
    values: tuple[str, ...] = ()

    @property
    def path(self) -> str:
        return "" if self.file is None else str(self.file)

    @property
    def reason(self) -> str:
        """Why the row is left, as the gate says it."""
        return _SAID.get(self.left, "")


def read_rows(
    cfg: config.Config, db: Any, content_ids: Iterable[str], leave: Iterable[str],
    fields: Sequence[str],
) -> Iterator[RowRead]:
    """Each chosen row in the order named, its file's ``fields`` read in one open. Writes nothing.

    A row held out, gone, with no file, or with a file whose tags cannot be read
    comes back left, with no reading: an unreadable mark is never read as no mark.
    """
    held_out = frozenset(str(one) for one in leave)
    for content_id in content_ids:
        row = db.get_content(ID=content_id)
        if content_id in held_out:
            yield RowRead(content_id, HELD_OUT)
            continue
        if row is None or trees.soft_delete_marker(row):
            yield RowRead(content_id, ROW_GONE)
            continue
        shown = _shown(row)
        path = account_mirror.resolve_path(cfg, str(getattr(row, "FolderPath", "") or ""))
        if path is None or not path.is_file():
            yield RowRead(content_id, FILE_MISSING, shown)
            continue
        try:
            read = tags.read_tags_checked(path, tuple(fields))
        except (tags.TagReadFailed, ValueError, OSError):
            yield RowRead(content_id, FILE_UNREADABLE, shown, path)
            continue
        yield RowRead(
            content_id, "", shown, path, rebuild.read_truth(path),
            tuple(str(read[name] or "") for name in fields),
        )


def plan(
    cfg: config.Config,
    db: Any,
    declared: taxonomy.Taxonomy,
    registry: tree_registry.Registry,
    content_ids: Sequence[str],
    *,
    clear: bool = False,
    leave: Iterable[str] = (),
    playlist: str = "",
    today: date | None = None,
) -> PeakPlan:
    """Read every chosen row and its file and give each one outcome. Reads, writes nothing.

    Items keep the order the rows were named in. Raises the refusal of the
    routing tree when a row is to move and the tree cannot be read.
    """
    stamp = hand_marks.stamp(today or date.today())
    found: list[Item] = []
    asked: list[mirror_edits.PeakMove] = []
    for one in read_rows(cfg, db, content_ids, leave, (hand_marks.mark_of(FIELD),)):
        content_id, shown, path, truth = one.content_id, one.shown, one.file, one.truth
        if truth is None or path is None:
            found.append(Item(content_id, one.left, title=shown, path=one.path))
            continue
        (mark,) = one.values
        read = Item(
            content_id, CLEAR if clear else MARK, title=shown, path=str(path),
            genre=truth.genre or "", energy=truth.energy, marked=mark,
        )
        why = ""
        if not clear and not truth.genre:
            read = _left(read, NO_GENRE)
        elif not clear and (why := no_band_reason(declared, truth.genre or "")):
            read = _left(read, NO_SPLIT, why)
        else:
            asked.append(
                mirror_edits.PeakMove(
                    content_id=content_id, shown=shown, path=path, truth=truth, mark=not clear,
                    hand=stamp if not clear and not mark else "", marked=mark,
                )
            )
        found.append(read)
    moves = mirror_edits.plan_peak_moves(db, declared, registry, asked) if asked else {}
    items = tuple(_moved(item, moves.get(item.content_id), clear) for item in found)
    counts = dict.fromkeys(OUTCOMES, 0)
    for item in items:
        counts[item.action] += 1
    return PeakPlan(
        clear=clear,
        items=items,
        counts=counts,
        moves={item.content_id: moves[item.content_id] for item in items if item.action in WRITES},
        playlist=playlist,
    )


def _left(item: Item, action: str, reason: str = "") -> Item:
    return replace(item, action=action, reason=reason or _SAID[action])


def _moved(item: Item, change: mirror_edits.Change | None, clear: bool) -> Item:
    """The item with its move read off ``change``; one that moves nothing and writes no file is
    left as already so, and one with a place the write cannot reach is left whole."""
    if item.action not in WRITES:
        return item if item.reason else replace(item, reason=_SAID[item.action])
    assert change is not None
    if change.missing:
        return _left(
            replace(item, waits=tuple(change.missing)),
            UNREACHABLE,
            f"routing files it into {', '.join(change.missing)}, which this write cannot "
            f"reach: the genre folder is not in the tree yet, or two playlists there "
            f"share the name; crate route resort makes a folder the tree lacks, and a "
            f"doubled playlist is settled in rekordbox, so nothing is written",
        )
    file_writes = bool(item.marked) if clear else not item.marked
    named = replace(
        item,
        file_writes=file_writes,
        leaves=tuple(f"{folder} / {name}" for _pid, folder, name in change.leave),
        joins=tuple(f"{folder} / {name}" for _pid, folder, name in change.join),
        makes=tuple(f"{folder} / {name}" for _pid, folder, name in change.make),
    )
    if file_writes or change.leave or change.join or change.make:
        return named
    return _left(named, NOT_MARKED if clear else ALREADY)


def assert_unchanged(approved: Any, again: Any, *, where: str, origin: tuple[str, ...]) -> None:
    """Refuse ``decision-stale`` when a plan taken again on ``where`` is not the approved one,
    each plan holding its ``digest`` and the ``identity()`` it is read by."""
    if again.digest == approved.digest:
        return
    from cratekit.intake import rehearsal  # noqa: PLC0415 - only to name the lines that differ

    differ = rehearsal.differing(
        rehearsal.lines(again.identity()), rehearsal.lines(approved.identity())
    )
    raise refuse(
        "decision-stale",
        f"the plan taken again on {where} is not the plan the gate showed in "
        f"{len(differ)} line(s), so nothing was written; a line only the new plan has is "
        f"marked -, one only the shown plan has +: " + "; ".join(differ[:5]),
        steps=("run the verb again, read its plan, and answer its gate",),
        origin=origin,
        detail={"shown": approved.digest, "now": again.digest, "differs": differ},
    )


def apply(
    cfg: config.Config,
    db: Any,
    planned: PeakPlan,
    *,
    declared: taxonomy.Taxonomy,
    registry: tree_registry.Registry,
    files: bool = True,
) -> Written:
    """Write the plan on the write handle ``db`` in one guarded session, and read it back.

    THE CALLER TOOK THE PLAN AGAIN ON THIS HANDLE and refused a moved digest. A
    file that did not take keeps its memberships, and is named. ``files`` is
    False only for a rehearsal on a copy of the database, which moves the
    memberships there and leaves every file as it is, since the copy's rows name
    the library's own files.
    """
    if not planned.writes:
        return Written()
    done = mirror_edits.write(
        cfg, db, mirror_edits.Planned(changes=planned.changes), tree_id=declared.tree.id,
        registry=registry, workflow=WORKFLOW, files=files,
    )
    return written_of(planned.writes, done)


def written_of(writes: Iterable[Any], done: Any) -> Written:
    """What the one writer did, by the items of the plan it was given."""
    took = frozenset(one for one, _tree in done.taken)
    return Written(
        session_id=done.session_id,
        took=tuple(item.content_id for item in writes if item.content_id in took),
        unwritten=tuple(done.untagged),
        left=done.left,
        joined=done.joined,
        made=tuple(done.made),
    )


__all__ = [
    "ALREADY", "CLEAR", "FIELD", "FILE_MISSING", "FILE_UNREADABLE", "HELD_OUT", "Item", "LEFT",
    "MARK", "MovePlan", "NOT_MARKED", "NO_GENRE", "NO_SPLIT", "OUTCOMES", "PeakPlan", "RECORD_KEY", "ROW_GONE",
    "PLAYLIST_UNKNOWN", "RowItem", "RowRead", "UNREACHABLE", "WORKFLOW", "WRITES", "Written", "apply",
    "assert_band_declared", "assert_unchanged", "chosen_rows", "no_band_reason", "plan",
    "playlist_rows", "read_rows", "written_of",
]
