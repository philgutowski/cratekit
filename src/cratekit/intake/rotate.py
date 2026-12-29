"""Rotate INBOX: a stale batch moves into Archive's year folder, and one that adds nothing or is old goes (U111, U1232).

Every landing adds one batch playlist to INBOX, so the rotation keeps it short:
a batch directly under INBOX older than ``reports.intake_stale_days`` moves into
``INBOX / Archive / <year>``, the folder ``[intake_old]`` declares and inside it
the year of the batch's ``created_at`` (its landing day when the row records
none), the year folder made when absent.

AN ARCHIVED PLAYLIST A LANDING MADE IS REMOVED (U1232, decided by Phillip on
2026-12-29, reversing U1120's "kept for good") once one playlist elsewhere
holds every track of it, at any age, or ``reports.intake_expired_days`` after
its newest landing. :mod:`cratekit.intake.archive_removal` says which goes and
which stays; one made by hand or with no date is listed and left. ONLY WHAT
SITS IN A YEAR WHEN THE PLAN IS READ is judged, so a batch moved or filed by
this run waits for the next, and a year folder left empty is listed, never
removed. Each removal is on the session record as Cratekit's own, so the next
landing of its account playlist makes a new INBOX playlist.

TRACKS ARE NEVER REMOVED. A move changes the node's parent and position only,
and a removal the playlist row and its own memberships, so every track stays in
the collection and every other playlist. Asserted from SQL before the commit
through :func:`cratekit.core.rb_writer.assert_node_changes_confined`.

THE MIGRATION IS THE ROTATION'S OWN (U1120), so the tree is accepted in either
state: a plain playlist directly inside Archive is filed into its year folder;
a live folder named ``Old`` under INBOX is renamed Archive, by identifier and
confined to that row's name and bookkeeping, when no Archive is there; with
both there, Old's playlists are filed into Archive's years and the emptied Old
is listed, never removed. A declared display still ``Old``, an active copy
made before U1120, is read as Archive (:func:`inbox_order.archive_display`).
A playlist with no creation date to file it by is listed and left where it is.

WHAT A BATCH IS, decided here and nowhere else, and the plan says which rule:
a native landing's ``run record`` names it by identifier; its name ends
``_inboxed`` (a run's name before U110); an intake file's record whose import
``intake imported`` PROVED names it and its batch folder is still there
(``recorded name``, the LATEST proven landing winning); or its name is U110's
``2026-10-03 Tidal playlists`` shape and a batch folder of that name is there
(``dated name``). An unproven import made no playlist, so one of that name
made later is a person's. ONLY INBOX'S DIRECT CHILDREN ARE EVER BATCHES:
Archive, its years and what they hold are never rotated or mirrored.

EVERYTHING ELSE IS LEFT ALONE AND LISTED with its kind and reason; the account
mirror reads this one classifier (U214). A BATCH'S AGE is its landing date from
the run record, else the row's ``created_at``; with neither, or dated after the
day asked, it is left alone rather than guessed at.

INBOX, ARCHIVE AND EACH YEAR READ NEWEST FIRST (U1119, U1120): INBOX with
Archive then Analyze last (U1248), Archive with its years newest year first and
anything else of a person's after them in its order, each year newest first by
:mod:`cratekit.intake.inbox_order`'s key. The plan names each folder's order
after its moves, and the rows it repositions, in its digest; the write
renumbers each, live rows 1 to N, in the same commit, so a batch lands at the
top of its year. A plan of no move over a folder out of order writes the
reorder alone.

Layer: modules. It opens no database of its own: the verb hands it a handle.
"""

from __future__ import annotations

import os
import stat
from dataclasses import dataclass, field, replace
from datetime import date, datetime
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

from cratekit.cli.output import digest_of
from cratekit.core import config, convergence, rb_writer, session, taxonomy, tree_registry
from cratekit.core.cause import Remedy, refuse
from cratekit.intake import (
    archive_removal,
    batch_name,
    inbox_join,
    inbox_order,
    ingest,
    landing,
    native,
)
from cratekit.write import trees
from cratekit.write.row_defaults import watched_roots

#: The session workflow a rotation is recorded under.
WORKFLOW = "inbox-rotate"

#: What a planned batch will do: move into Archive, or stay in INBOX.
MOVE = "move"
KEEP = "keep"
#: A playlist already in Archive, or in the Old it replaced, filed into its year (U1120).
FILE = "file"

#: How a playlist was recognised as a batch.
BY_RECORD = "run record"
BY_SUFFIX = "_inboxed suffix"
BY_NAME = "dated name"
BY_RECORDED_NAME = "recorded name"

#: What a batch's age was read from.
AGED_FROM_RECORD = "run record"
AGED_FROM_CREATED = "playlist created"

#: Each kind of node left alone, and what a person reads beside its name (U214).
LEFT_ARCHIVE = "archive"
LEFT_LEGACY = "old"
LEFT_YEAR = "year"
LEFT_FOLDER = "folder"
LEFT_SMART = "smart playlist"
LEFT_ANALYZE = "analyze"
LEFT_UNRECOGNISED = "playlist"
LEFT_UNDATED = "batch"
LEFT_UNFILED = "unfiled"
LEFT_NO_KIND = "no kind"
LEFT_SHOWN: Mapping[str, str] = {
    LEFT_ARCHIVE: "the Archive folder",
    LEFT_LEGACY: "the Old folder Archive replaced",
    LEFT_YEAR: "a year of the Archive",
    LEFT_FOLDER: "a folder",
    LEFT_SMART: "a smart playlist",
    LEFT_ANALYZE: "the Analyze playlist",
    LEFT_UNRECOGNISED: "not recognised as a batch",
    LEFT_UNDATED: "a batch with no age",
    LEFT_UNFILED: "a playlist with no year to file it by",
    LEFT_NO_KIND: "a playlist row of no recorded kind",
}

#: The suffix a batch named for its run carried before U110.
INBOXED_SUFFIX = "_inboxed"

#: Where a node inside the Old folder Archive replaced sits, as a ``place`` (U1120).
LEGACY_PLACE = "old"

_ORIGIN = ("intake.rotate",)


@dataclass(frozen=True, slots=True)
class Batch:
    """One batch playlist in INBOX, how old it is, and what happens to it."""

    playlist_id: str
    name: str
    #: The taxonomy id of the node it sits under, the intake's.
    place: str
    recognised_by: str
    landed: date
    aged_from: str
    age_days: int
    tracks: int
    action: str
    #: The Archive year it moves into: its ``created_at`` year, else its landing's (U1120).
    year: int

    def to_json(self) -> dict[str, Any]:
        shown = {
            "action": self.action,
            "id": self.playlist_id,
            "playlist": self.name,
            "in": self.place,
            "recognised by": self.recognised_by,
            "landed": self.landed.isoformat(),
            "aged from": self.aged_from,
            "age_days": self.age_days,
            "tracks": self.tracks,
        }
        if self.action == MOVE:
            shown["year"] = self.year
        return shown


@dataclass(frozen=True, slots=True)
class Filed:
    """One playlist already in Archive, or in the Old it replaced, filed into its year (U1120)."""

    playlist_id: str
    name: str
    #: Archive's taxonomy id, or :data:`LEGACY_PLACE` for the Old folder.
    place: str
    year: int
    tracks: int

    def to_json(self) -> dict[str, Any]:
        return {
            "action": FILE,
            "id": self.playlist_id,
            "playlist": self.name,
            "in": self.place,
            "year": self.year,
            "tracks": self.tracks,
        }


@dataclass(frozen=True, slots=True)
class Left:
    """One node under INBOX, Archive or Old the rotation does not touch, and why."""

    playlist_id: str
    name: str
    place: str
    kind: str
    reason: str
    #: The live rows a plain playlist holds, ``None`` for a folder or a smart playlist.
    tracks: int | None = None

    def identity(self) -> dict[str, Any]:
        """What the digest takes: all but the row count, which nothing here writes."""
        return {
            "id": self.playlist_id,
            "playlist": self.name,
            "in": self.place,
            "kind": self.kind,
            "reason": self.reason,
        }

    def to_json(self) -> dict[str, Any]:
        shown = self.identity()
        if self.tracks is not None:
            shown["tracks"] = self.tracks
        return shown

    def label(self) -> str:
        """The node as one line names it: ``2026-10-08 Labels (36 row(s)), not recognised as a batch``."""
        rows = f" ({self.tracks} row(s))" if self.tracks is not None else ""
        return f"{self.name}{rows}, {LEFT_SHOWN.get(self.kind, self.kind)}"


#: What :attr:`Order.folder` says: the intake folder, Archive, or ``archive / <year>``.
INTAKE_FOLDER = "intake"
ARCHIVE_FOLDER = "archive"

#: The Archive a run creates, named in an order before it has an identifier.
NEW_ARCHIVE = "<archive, created by this run>"


def new_year(year: int) -> str:
    """The year folder a run creates, named in an order before it has an identifier."""
    return f"<{year}, created by this run>"


def year_folder(year: int) -> str:
    """What :attr:`Order.folder` says of one year: ``archive / 2026``."""
    return f"{ARCHIVE_FOLDER} / {year}"


@dataclass(frozen=True, slots=True)
class Order:
    """One folder's live children as the write leaves them, newest first (U1119)."""

    #: :data:`INTAKE_FOLDER`, :data:`ARCHIVE_FOLDER` or :func:`year_folder`'s.
    folder: str
    #: The taxonomy id of the folder's tree node, the intake's or Archive's.
    place: str
    #: The folder's identifier, or :data:`NEW_ARCHIVE` or :func:`new_year`'s for one made.
    key: str
    #: Every live child after the write, in its place 1 to N, a placeholder for one made.
    order: tuple[str, ...]
    #: Each child already there whose position the write changes.
    repositioned: tuple[str, ...]

    def to_json(self) -> dict[str, Any]:
        return {
            "folder": self.folder,
            "in": self.place,
            "id": self.key,
            "order": list(self.order),
            "repositioned": list(self.repositioned),
        }


@dataclass(frozen=True, slots=True)
class RotationPlan:
    """Everything the rotation would write, what it keeps, and what it leaves alone."""

    tree_id: str
    root_id: str
    root_name: str
    archive_place: str
    archive_display: str
    #: The live Archive's identifier, the Old renamed included; None when the write would create it.
    archive_id: str | None
    as_of: date
    stale_days: int
    moves: tuple[Batch, ...]
    filed: tuple[Filed, ...]
    kept: tuple[Batch, ...]
    left: tuple[Left, ...]
    #: Session records that could not be read, an unlisted log counting as one.
    unreadable_records: int
    digest: str
    #: The session log could not be listed, so the warning names no count (R-1255).
    log_unlisted: bool = False
    #: INBOX's order, then Archive's and each year's when there or made (U1119, U1120).
    orders: tuple[Order, ...] = ()
    #: The Old folder renamed Archive by this run, None when none is (U1120).
    renamed_from: str | None = None
    #: Each year folder already in Archive, ``(year, identifier)``, newest year first.
    years: tuple[tuple[int, str], ...] = ()
    #: Each year folder this run makes, newest year first.
    years_made: tuple[int, ...] = ()
    #: Each archived playlist this run removes, and each a landing made that stays (U1232).
    removals: tuple[archive_removal.Archived, ...] = ()
    archived: tuple[archive_removal.Archived, ...] = ()
    #: How many days after its newest landing an archived playlist goes.
    expired_days: int = 0

    @property
    def repositioned(self) -> int:
        """The rows already in a folder whose place the write changes."""
        return sum(len(order.repositioned) for order in self.orders)

    @property
    def writes(self) -> bool:
        return bool(
            self.moves or self.filed or self.removals or self.renamed_from or self.repositioned
        )

    @property
    def creates_archive(self) -> bool:
        return self.archive_id is None and bool(self.moves)


@dataclass(frozen=True, slots=True)
class Rotated:
    """What the commit landed, read back from SQL after it."""

    moved: tuple[str, ...]
    filed: tuple[str, ...]
    archive_id: str
    archive_created: bool
    #: The year folders the commit made.
    years_created: int
    #: Whether the Old folder was renamed Archive.
    renamed: bool
    session_id: str
    #: Every way the read back disagrees with the plan, empty when it agrees.
    disagreements: tuple[str, ...]
    #: The rows already in a folder the commit left at a new place, as planned (U1119).
    repositioned: int = 0
    #: The archived playlists the commit removed (U1232).
    removed: tuple[str, ...] = ()


def identity(plan: RotationPlan) -> dict[str, Any]:
    """What the digest covers: every fact shown and acted on, but a left node's row count."""
    return {
        "kind": "inbox-rotate",
        "tree": plan.tree_id,
        "root": plan.root_id,
        "archive": {
            "id": plan.archive_id,
            "display": plan.archive_display,
            "renamed from": plan.renamed_from,
        },
        "as_of": plan.as_of.isoformat(),
        "stale_days": plan.stale_days,
        "expired_days": plan.expired_days,
        "removals": [one.identity() for one in plan.removals],
        "archived": [one.identity() for one in plan.archived],
        "moves": [batch.to_json() for batch in plan.moves],
        "filed": [one.to_json() for one in plan.filed],
        "kept": [batch.to_json() for batch in plan.kept],
        "left": [node.identity() for node in plan.left],
        "orders": [order.to_json() for order in plan.orders],
        "years": [list(one) for one in plan.years],
        "years made": list(plan.years_made),
    }


def old_node(declared: taxonomy.Taxonomy) -> taxonomy.Node:
    """The declared Archive folder, a display still ``Old`` read as Archive, or the refusal."""
    if declared.intake_old is None:
        raise refuse(
            "intake-old-undeclared",
            "this library's taxonomy declares no [intake_old] folder, so there is "
            "nowhere to archive a stale batch into; the folder is declared beside "
            "the intake flow and this verb will not invent one",
            remedy=Remedy.FIX_CONFIG_VALUES,
            steps=(
                "add an [intake_old] section with an id and a display to the "
                "library's active taxonomy, as the shipped template carries",
            ),
            origin=_ORIGIN,
            detail={"intake": declared.intake.id},
        )
    return replace(declared.intake_old, display=str(inbox_order.archive_display(declared)))


def anchored_root(
    db: Any,
    tree_id: str,
    registry: tree_registry.Registry,
    *,
    holds: str = "batches",
    act: str = "move",
    origin: tuple[str, ...] = _ORIGIN,
) -> str:
    """The intake tree's adopted root, or the refusal that names ``tree cutover``.

    One home for every INBOX writer: ``holds`` and ``act`` say what the
    caller would have done to the tree's nodes.
    """
    try:
        return tree_registry.anchored_root(
            tree_id, registry, root_exists=lambda root_id: db.get_playlist(ID=root_id) is not None
        )
    except tree_registry.TreeModeRefused as exc:
        if exc.cause.reason != "tree-unconverged" or exc.mode != tree_registry.Mode.XML:
            raise
        raise refuse(
            "tree-unconverged",
            f"the intake tree {tree_id!r} is still on the xml bridge, so its {holds} "
            f"are not this product's to {act} in the database; cut the intake tree "
            f"over first, nothing was read or written",
            remedy=Remedy.COMPLETE_PENDING_ACTION,
            steps=(
                f"run crate tree cutover {tree_id} --export with a Fresh Export to "
                f"move the intake tree to the database",
            ),
            origin=origin,
            detail={"tree_id": tree_id, "mode": str(exc.mode)},
            inner=exc.cause,
        ) from exc


def _local_date(stamp: str) -> date | None:
    try:
        moment = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None
    return (moment.astimezone() if moment.tzinfo is not None else moment).date()


def _named_ids(record: session.SessionRecord) -> list[str]:
    """Every playlist identifier a native landing record names, batch and account playlists."""
    ids: list[str] = []
    batch = record.detail.get(native.BATCH_PLAYLIST_KEY)
    if isinstance(batch, Mapping) and batch.get("id"):
        ids.append(str(batch["id"]))
    accounts = record.detail.get(native.INBOX_PLAYLISTS_KEY)
    if isinstance(accounts, list):
        ids.extend(
            str(entry["id"]) for entry in accounts if isinstance(entry, Mapping) and entry.get("id")
        )
    return ids


def _named_without_id(record: session.SessionRecord) -> list[tuple[str, str]]:
    """Each account playlist an intake file's record names, with the batch folder it landed in."""
    accounts = record.detail.get(ingest.INBOX_PLAYLISTS_KEY)
    if not isinstance(accounts, list):
        return []
    return [
        (str(entry["name"]), str(entry["batch"]))
        for entry in accounts
        if isinstance(entry, Mapping)
        and not entry.get("id")
        and entry.get("name")
        and entry.get("batch")
    ]


@dataclass(frozen=True, slots=True)
class Landings:
    """What the landing records say about the batches they made."""

    #: Each playlist a native landing named by identifier, and the day it first
    #: landed, or last gained a later landing's tracks (U1217).
    by_id: dict[str, date]
    #: Each account playlist an intake file named, its latest landing day and batch folder.
    by_name: dict[str, tuple[date, str]]
    #: How many records could not be read.
    unreadable: int
    #: The session log could not be listed, so no record was read at all (U214).
    unlisted: bool = False
    #: When each joined playlist last gained a landing's tracks (U1217), for the order.
    raised: Mapping[str, datetime] = field(default_factory=dict)
    #: The newest landing that names a playlist, by either key, whatever it added,
    #: the day a removal counts from (U1232); a move into Archive keeps ``by_id``'s.
    newest: Mapping[str, date] = field(default_factory=dict)
    #: When the first landing that names a playlist, or a name, began, naive and local.
    first: Mapping[str, datetime] = field(default_factory=dict)
    first_by_name: Mapping[str, datetime] = field(default_factory=dict)

    def unread(self) -> str:
        """Why a record may name a playlist none read names, ``""`` when every one was read."""
        if self.unlisted:
            return "the session log could not be listed, and a record in it may"
        if self.unreadable:
            return f"{self.unreadable} session record(s) could not be read, and one of them may"
        return ""


def _batch_folder(path: str) -> bool | None:
    """Whether a batch folder is there, ``None`` when the music folder cannot be read.

    ``os.path.isdir`` answers a refused folder as absent, which would call a
    batch whose folder is there no batch at all.
    """
    try:
        return stat.S_ISDIR(os.stat(path).st_mode)
    except (FileNotFoundError, NotADirectoryError):
        return False
    except OSError:
        return None


def batch_folder_there(cfg: config.Config, name: str) -> bool | None:
    """Whether a batch folder of ``name`` is under the music folder, ``None`` when it cannot be read.

    How a dated name is proved a batch (``dated name``), which ``playlist
    redate`` asks too before it renames one (U1162).
    """
    return _batch_folder(landing.target_dir(cfg, name))


def landings(cfg: config.Config) -> Landings:
    """Every batch the landing records name, by identifier and by recorded name.

    A native record that committed nothing landed nothing, and the EARLIEST
    landing of an identifier wins: a batch is as old as its first tracks, but
    an account playlist a later landing added tracks to is as old as that
    landing (U1217), the date its place in INBOX is read by. An
    intake file's record counts once its import was proved, and the LATEST
    naming a name wins, for the reason the module gives.
    """
    records, unreadable = session.scan_log(cfg)
    unlisted = session.log_unlisted(unreadable, cfg)
    by_id: dict[str, date] = {}
    by_name: dict[str, tuple[date, str]] = {}
    newest: dict[str, date] = {}
    first: dict[str, datetime] = {}
    first_by_name: dict[str, datetime] = {}
    for record in records:
        if record.workflow != native.WORKFLOW:
            continue
        landed, began = _local_date(record.started), inbox_join.local_moment(record.started)
        if landed is None or began is None:
            continue
        if session.IMPORT_VERIFIED_KEY in record.detail:
            for name, batch in _named_without_id(record):
                first_by_name[name] = min(began, first_by_name.get(name, began))
                if name not in by_name or landed >= by_name[name][0]:
                    by_name[name] = (landed, batch)
        ids = _named_ids(record)
        if not ids:
            continue
        if str(session.SourceState.COMMITTED) not in {str(v) for v in record.sources.values()}:
            continue
        for key in ids:
            if key not in by_id or landed < by_id[key]:
                by_id[key] = landed
            newest[key] = max(landed, newest.get(key, landed))
            first[key] = min(began, first.get(key, began))
    raised = inbox_join.raised(records)
    by_id.update({key: moment.date() for key, moment in raised.items() if key in by_id})
    return Landings(
        by_id=by_id, by_name=by_name, unreadable=len(unreadable), unlisted=unlisted, raised=raised,
        newest=newest, first=first, first_by_name=first_by_name,
    )


def _live_children(db: Any, parent_id: str) -> list[Any]:
    rows = db.get_playlist(ParentID=str(parent_id))
    return [row for row in list(rows) if not rb_writer.node_removed(row)]


def _track_count(db: Any, playlist: Any) -> int:
    songs = db.get_playlist_songs(PlaylistID=str(playlist.ID))
    return sum(1 for song in songs if not rb_writer.membership_removed(song))


def _recognised(cfg: config.Config, row: Any, found: Landings) -> tuple[str | None, bool]:
    """How the row is recognised as a batch, and whether a batch folder could not be read.

    The second half keeps an unrecognised playlist from being said to have no
    batch folder while the music folder refused the look (U214).
    """
    name = str(getattr(row, "Name", "") or "")
    if str(row.ID) in found.by_id:
        return BY_RECORD, False
    unread = False
    if name in found.by_name:
        present = _batch_folder(landing.target_dir(cfg, found.by_name[name][1]))
        if present:
            return BY_RECORDED_NAME, False
        unread = unread or present is None
    if name.endswith(INBOXED_SUFFIX):
        return BY_SUFFIX, False
    if batch_name.is_default_shape(name):
        present = batch_folder_there(cfg, name)
        if present:
            return BY_NAME, False
        unread = unread or present is None
    return None, unread


def _created_date(row: Any) -> date | None:
    """The LOCAL day the row was created, as a batch is named for the local day.

    pyrekordbox 0.4.4 hands the UTC column back naive and already local; an
    aware value is converted the same way rather than read on the UTC calendar.
    """
    created = getattr(row, "created_at", None)
    if isinstance(created, datetime):
        return (created.astimezone() if created.tzinfo is not None else created).date()
    return created if isinstance(created, date) else None


def _year(row: Any, landed: date) -> int:
    """The Archive year a batch moves into: its ``created_at`` year, else its landing's."""
    created = _created_date(row)
    return (created or landed).year


def year_of(name: str) -> int | None:
    """The year a folder of Archive is named for, ``None`` for a name that is not four digits."""
    bare = name.strip()
    return int(bare) if len(bare) == 4 and bare.isascii() and bare.isdigit() else None


def archive_kinds(children: Iterable[Any], display: str | None) -> dict[str, str]:
    """Each folder directly under INBOX that is Archive, or the Old it replaced, by identifier.

    A folder named as Archive is :data:`LEFT_ARCHIVE`; one named
    :data:`inbox_order.LEGACY_OLD` is Archive when no folder of Archive's name
    is there, the one the rotation renames, and :data:`LEFT_LEGACY` beside one.
    ``display`` None, when no ``[intake_old]`` is declared, names none.
    """
    if display is None:
        return {}
    folders = [row for row in children if rb_writer.is_folder(row)]
    named = [str(row.ID) for row in folders if str(getattr(row, "Name", "") or "") == display]
    legacy = [
        str(row.ID)
        for row in folders
        if display != inbox_order.LEGACY_OLD
        and str(getattr(row, "Name", "") or "") == inbox_order.LEGACY_OLD
    ]
    kinds = {key: LEFT_ARCHIVE for key in named}
    kinds.update({key: LEFT_LEGACY if named else LEFT_ARCHIVE for key in legacy})
    return kinds


def places(db: Any, root_id: str, display: str | None) -> dict[str, str]:
    """Each folder an INBOX playlist of the landings' may sit in, by identifier, and its place.

    INBOX itself, its Archive (or the Old it replaced) and that folder's
    years. A folder of a person's own is none. What ``inbox_join.find`` is handed (U1217).
    """
    def folders(parent: str) -> list[Any]:
        return [
            row for row in db.get_playlist(ParentID=parent)
            if rb_writer.is_folder(row) and not rb_writer.node_removed(row)
        ]

    found = {str(root_id): ""}
    children = folders(str(root_id))
    archives = archive_kinds(children, display)
    for row in children:
        if str(row.ID) not in archives:
            continue
        found[str(row.ID)] = str(row.Name)
        found.update(
            {
                str(year.ID): f"{row.Name} / {year.Name}"
                for year in folders(str(row.ID))
                if year_of(str(year.Name)) is not None
            }
        )
    return found


#: Why each kind of node Archive and the Old folder hold is left where it is (U1120).
_KEPT_FOLDER = (
    "a folder is never a batch, nothing inside it is filed or rotated, and it keeps "
    "its place after the years"
)


def _classify(
    cfg: config.Config,
    db: Any,
    row: Any,
    *,
    place: str,
    found: Landings,
    today: date,
    archives: Mapping[str, str],
) -> Batch | Left:
    """One node directly under INBOX as a batch, or as left alone with its kind and reason.

    ``archives`` is :func:`archive_kinds`'s answer. An unread record or music
    folder is said as such, never as no record or no batch folder (U214).
    """
    playlist_id, name = str(row.ID), str(getattr(row, "Name", "") or "")

    def left(kind: str, reason: str, *, counted: bool = True) -> Left:
        tracks = _track_count(db, row) if counted else None
        return Left(playlist_id, name, place, kind, reason, tracks)

    if rb_writer.is_folder(row):
        if archives.get(playlist_id) == LEFT_ARCHIVE:
            return left(
                LEFT_ARCHIVE,
                "the folder a stale batch moves into is never a batch, and what a landing "
                "made in it is judged on its own",
                counted=False,
            )
        if archives.get(playlist_id) == LEFT_LEGACY:
            return left(
                LEFT_LEGACY,
                "the folder Archive replaced: its playlists are filed into Archive's "
                "years, and it is listed and never removed, so remove it in rekordbox "
                "once it is empty",
                counted=False,
            )
        return left(
            LEFT_FOLDER,
            "a folder is never a batch, nothing inside it is rotated, and it keeps its "
            "place when the playlists beside it are put newest first",
            counted=False,
        )
    if rb_writer.playlist_kind(row) is None:
        return left(
            LEFT_NO_KIND,
            "a playlist row of no recorded kind is never a batch, since it may be a folder",
            counted=False,
        )
    if not rb_writer.is_plain_playlist(row):
        return left(LEFT_SMART, "a smart playlist is never a batch", counted=False)
    # INBOX / ANALYZE IS NEVER A BATCH (U166), whatever an old record says: it
    # holds the rows awaiting analysis, and Archive would take them out of the visit.
    if name == native.ANALYZE:
        return left(
            LEFT_ANALYZE,
            "the playlist every landing fills with the rows awaiting analysis is "
            "never a batch; crate inbox analyzed takes out what rekordbox analysed",
        )
    recognised_by, folder_unread = _recognised(cfg, row, found)
    if recognised_by is None:
        unread = found.unread()
        records = (
            f"no readable landing record names it ({unread})"
            if unread
            else "no landing record names it"
        )
        folders = (
            "and the music folder could not be read to look for a batch folder of "
            "its name, which may be there"
            if folder_unread
            else "and no batch folder under the music folder carries its name"
        )
        return left(LEFT_UNRECOGNISED, f"{records}, its name does not end _inboxed, {folders}")
    if playlist_id in found.by_id:
        landed, aged_from = found.by_id[playlist_id], AGED_FROM_RECORD
    elif recognised_by == BY_RECORDED_NAME:
        landed, aged_from = found.by_name[name][0], AGED_FROM_RECORD
    else:
        landed, aged_from = _created_date(row), AGED_FROM_CREATED
    if landed is None:
        return left(LEFT_UNDATED, "no landing record and no creation date to age it from")
    if landed > today:
        return left(
            LEFT_UNDATED, f"dated {landed.isoformat()}, after {today.isoformat()}, so its age is unknown"
        )
    age = (today - landed).days
    return Batch(
        playlist_id,
        name,
        place,
        recognised_by,
        landed,
        aged_from,
        age,
        _track_count(db, row),
        MOVE if age > cfg.reports.intake_stale_days else KEEP,
        _year(row, landed),
    )


def _held(db: Any, row: Any, place: str, *, in_old: bool) -> Filed | Left:
    """One node inside Archive or the Old it replaced: filed into its year, or left in place.

    A YEAR FOLDER, a folder of a person's, a smart playlist and a row of no
    recorded kind keep their place; a plain playlist is filed by its creation
    year, and one with no creation date is listed and left (U1120).
    """
    playlist_id, name = str(row.ID), str(getattr(row, "Name", "") or "")
    if rb_writer.is_folder(row):
        if not in_old and year_of(name) is not None:
            return Left(
                playlist_id, name, place, LEFT_YEAR,
                "a year of the Archive, never removed nor mirrored; each playlist in it "
                "is judged on its own",
            )
        return Left(playlist_id, name, place, LEFT_FOLDER, _KEPT_FOLDER)
    if rb_writer.playlist_kind(row) is None:
        return Left(
            playlist_id, name, place, LEFT_NO_KIND,
            "a playlist row of no recorded kind is never filed, since it may be a folder",
        )
    if not rb_writer.is_plain_playlist(row):
        return Left(playlist_id, name, place, LEFT_SMART, "a smart playlist is never filed")
    created = _created_date(row)
    if created is None:
        return Left(
            playlist_id, name, place, LEFT_UNFILED,
            "it records no creation date to file it into a year by, so it stays where it is",
            _track_count(db, row),
        )
    return Filed(playlist_id, name, place, created.year, _track_count(db, row))


def _one_each(rows: Sequence[Any], what: str, detail_key: str, *, where: str = "the intake folder") -> Any:
    """The one live folder of a name, ``None`` with none, or the refusal of two."""
    if len(rows) > 1:
        raise refuse(
            "intake-old-undeclared",
            f"{where} holds {len(rows)} live folders that are {what}, and "
            f"a rotation that targets the folder by name cannot tell them apart; "
            f"merge them in rekordbox, nothing was written",
            remedy=Remedy.COMPLETE_PENDING_ACTION,
            origin=_ORIGIN,
            detail={detail_key: [str(row.ID) for row in rows]},
        )
    return rows[0] if rows else None


def plan_rotation(
    cfg: config.Config,
    db: Any,
    *,
    declared: taxonomy.Taxonomy,
    registry: tree_registry.Registry,
    today: date,
) -> RotationPlan:
    """Plan the rotation against an open handle. Reads, writes nothing.

    The threshold is configuration's, ``today`` has no default, and ONLY THE
    DIRECT CHILDREN OF INBOX, OF ARCHIVE AND OF THE OLD IT REPLACED ARE ASKED: a
    playlist a person filed inside a folder of their own has been organised,
    not forgotten. What sits directly in a year is judged for removal alone (U1232).
    """
    archive = old_node(declared)
    tree_id = declared.intake.id
    root_id = anchored_root(db, tree_id, registry)
    found = landings(cfg)
    children = _live_children(db, root_id)
    kinds = archive_kinds(children, archive.display)
    archive_row = _one_each(
        [row for row in children if kinds.get(str(row.ID)) == LEFT_ARCHIVE],
        f"Archive ({archive.display!r} or {inbox_order.LEGACY_OLD!r})",
        "folders",
    )
    legacy_row = _one_each(
        [row for row in children if kinds.get(str(row.ID)) == LEFT_LEGACY],
        f"the Old folder Archive replaced ({inbox_order.LEGACY_OLD!r})",
        "old folders",
    )
    renamed_from = (
        str(archive_row.ID)
        if archive_row is not None and str(getattr(archive_row, "Name", "") or "") != archive.display
        else None
    )
    batches: list[Batch] = []
    left: list[Left] = []
    for row in children:
        classified = _classify(
            cfg, db, row, place=tree_id, found=found, today=today, archives=kinds
        )
        (batches if isinstance(classified, Batch) else left).append(classified)
    filed: list[Filed] = []
    held: list[Any] = []
    years: dict[int, str] = {}
    year_rows: dict[int, list[Any]] = {}
    for parent, place, in_old in (
        (archive_row, archive.id, False), (legacy_row, LEGACY_PLACE, True)
    ):
        if parent is None:
            continue
        for row in _live_children(db, str(parent.ID)):
            one = _held(db, row, place, in_old=in_old)
            if isinstance(one, Filed):
                filed.append(one)
            else:
                left.append(one)
            if not in_old and not isinstance(one, Filed):
                held.append(row)
            if isinstance(one, Left) and one.kind == LEFT_YEAR:
                year_rows.setdefault(int(year_of(one.name) or 0), []).append(row)
    for year, rows in year_rows.items():
        years[year] = str(
            _one_each(rows, f"the year {year}", "years", where=f"the {archive.display} folder").ID
        )

    archived, by_hand = _judged(
        cfg, db, years, archive=archive, declared=declared, registry=registry,
        root_id=str(root_id), found=found, today=today,
    )
    left.extend(by_hand)
    removals = tuple(one for one in archived if one.action == archive_removal.REMOVE)

    def oldest_first(action: str) -> tuple[Batch, ...]:
        chosen = (batch for batch in batches if batch.action == action)
        return tuple(sorted(chosen, key=lambda one: (-one.age_days, one.name, one.playlist_id)))

    moves = oldest_first(MOVE)
    filings = tuple(sorted(filed, key=lambda one: (-one.year, one.place, one.name, one.playlist_id)))
    needed = {batch.year for batch in moves} | {one.year for one in filings}
    years_made = tuple(sorted(needed - set(years), reverse=True))
    planned = RotationPlan(
        tree_id=tree_id,
        root_id=str(root_id),
        root_name=str(getattr(db.get_playlist(ID=root_id), "Name", "") or ""),
        archive_place=archive.id,
        archive_display=archive.display,
        archive_id=str(archive_row.ID) if archive_row is not None else None,
        as_of=today,
        stale_days=cfg.reports.intake_stale_days,
        moves=moves,
        filed=filings,
        kept=oldest_first(KEEP),
        left=tuple(sorted(left, key=lambda node: (node.place, node.name, node.playlist_id))),
        unreadable_records=found.unreadable,
        digest="",
        log_unlisted=found.unlisted,
        orders=(),
        renamed_from=renamed_from,
        years=tuple(sorted(years.items(), reverse=True)),
        years_made=years_made,
        removals=removals,
        archived=tuple(one for one in archived if one.action == archive_removal.STAY),
        expired_days=cfg.reports.intake_expired_days,
    )
    orders = _orders(db, children, held, planned, archive_row=archive_row, raised=found.raised)
    planned = replace(planned, orders=orders, left=_emptied(planned.left, orders))
    return replace(planned, digest=digest_of(identity(planned)))


def _judged(
    cfg: config.Config,
    db: Any,
    years: Mapping[int, str],
    *,
    archive: taxonomy.Node,
    declared: taxonomy.Taxonomy,
    registry: tree_registry.Registry,
    root_id: str,
    found: Landings,
    today: date,
) -> tuple[list[archive_removal.Archived], list[Left]]:
    """Every node in a year of Archive: one a landing made judged, any other left alone (U1232).

    BY THE ONE CLASSIFIER, so what INBOX calls a batch is what Archive removes.
    The rest of the library is read only when a year holds one.
    """
    batches: list[tuple[Batch, tuple[str, ...], str]] = []
    left: list[Left] = []
    for year, key in sorted(years.items(), reverse=True):
        for row in _live_children(db, key):
            one = _classify(
                cfg, db, row, place=f"{archive.id} / {year}", found=found, today=today, archives={}
            )
            if isinstance(one, Left):
                left.append(one)
            else:
                newest = found.newest.get(one.playlist_id, one.landed)
                if newest > one.landed:
                    one = replace(one, landed=newest, age_days=(today - newest).days)
                members = _members(db, row)
                batches.append((one, members or (), _by_hand(row, one, found, members)))
    if not batches:
        return [], left
    unread = found.unread()
    paired, pairs_unread = archive_removal.paired(cfg)
    rule = archive_removal.Rule(
        today=today,
        expired_days=cfg.reports.intake_expired_days,
        elsewhere=archive_removal.elsewhere(
            db, declared=declared, registry=registry, root_id=root_id
        ),
        doubt=f"{unread} name a later landing of it" if unread else pairs_unread,
        paired=paired,
    )
    archived = []
    for one, members, by_hand in batches:
        action, why, holder = rule.of(one.playlist_id, one.landed, members, doubt=by_hand)
        archived.append(archive_removal.Archived(one, members, action, why, holder))
    archived.sort(key=lambda one: (-one.batch.age_days, one.name, one.playlist_id))
    return archived, left


def _by_hand(row: Any, one: Batch, found: Landings, members: tuple[str, ...] | None) -> str:
    """Why an archived playlist the classifier knows is still kept in doubt, empty when nothing is (U1232).

    ONE THERE BEFORE THE FIRST LANDING THAT NAMES IT WAS MADE BY A PERSON: a
    landing that finds a playlist of its batch's name lands into it, and its
    record names that playlist as one it made.
    """
    if members is None:
        return "a track of it names no row of the collection"
    first = (
        found.first_by_name.get(one.name) if one.recognised_by == BY_RECORDED_NAME
        else found.first.get(one.playlist_id)
    )
    if first is None:
        return ""
    created = inbox_join.row_moment(getattr(row, "created_at", None))
    if created is None:
        return "it does not say when it was made, so it may be one made by hand"
    # A record's stamp may drop the part of a second its rows keep, never add one.
    if created < first:
        return "it was there before the first landing that names it, so it reads as made by hand"
    return ""


def _members(db: Any, playlist: Any) -> tuple[str, ...] | None:
    """Every live membership's content row, in the playlist's own order, None when one names none."""
    songs = [
        song for song in db.get_playlist_songs(PlaylistID=str(playlist.ID))
        if not rb_writer.membership_removed(song)
    ]
    songs.sort(key=lambda song: (int(getattr(song, "TrackNo", 0) or 0), str(song.ID)))
    rows = tuple(str(song.ContentID or "") for song in songs)
    return rows if all(rows) else None


#: What a year folder with nothing left in it is said to be (U1232).
EMPTY_YEAR = "a year of the Archive that holds nothing now; it is listed, never removed, so remove it in rekordbox"


def _emptied(left: Sequence[Left], orders: Sequence[Order]) -> tuple[Left, ...]:
    """The nodes left alone, each year folder the write leaves empty said to be so. PURE."""
    empty = {
        order.key for order in orders
        if order.folder not in (INTAKE_FOLDER, ARCHIVE_FOLDER) and not order.order
    }
    return tuple(replace(one, reason=EMPTY_YEAR) if one.playlist_id in empty else one for one in left)


def holding(plan: RotationPlan, rows: Mapping[str, int]) -> RotationPlan:
    """The plan over INBOX as it stands once each playlist in ``rows`` holds that many (R-2917).

    PURE. For a write planned to land just before this one, by playlist id, so the
    digest is the one :func:`apply_rotation` plans again on the handle after it.
    """

    def counted(batches: Iterable[Batch]) -> tuple[Batch, ...]:
        return tuple(replace(one, tracks=rows.get(one.playlist_id, one.tracks)) for one in batches)

    held = replace(plan, moves=counted(plan.moves), kept=counted(plan.kept))
    return replace(held, digest=digest_of(identity(held)))


def _orders(
    db: Any,
    children: Sequence[Any],
    held: Sequence[Any],
    plan: RotationPlan,
    *,
    archive_row: Any,
    raised: Mapping[str, datetime],
) -> tuple[Order, ...]:
    """INBOX, Archive and each year as the write leaves them: what moves out, in, then the order.

    The write takes these orders as they are, so the plan and the write never
    disagree on a tie. A child moved or filed is counted among the moves, not
    repositioned; a folder this run makes is placed, never counted, and a
    playlist it removes has no place.
    """
    gone = {one.playlist_id for one in plan.removals}
    moved = {batch.playlist_id for batch in plan.moves} | {one.playlist_id for one in plan.filed}
    archive_key = plan.archive_id or NEW_ARCHIVE
    made = {NEW_ARCHIVE, *(new_year(year) for year in plan.years_made)}

    def pinned(row: Any) -> inbox_order.Child:
        # THE LANDING'S READING, so the two orders agree: an Old beside Archive
        # just above it (U1120), and one a landing added to by that day (U1217).
        one = inbox_order.child(
            row, last=plan.archive_display, bottom=native.ANALYZE, raised=raised
        )
        # ARCHIVE PINNED LAST BY IDENTIFIER, so the Old renamed this run is too.
        return replace(one, role=inbox_order.LAST) if one.playlist_id == plan.archive_id else one

    inbox = [pinned(row) for row in children if str(row.ID) not in moved]
    if plan.creates_archive:
        inbox.append(inbox_order.Child(NEW_ARCHIVE, inbox_order.LAST, None, 0))
    order = inbox_order.target(inbox)
    orders = [Order(INTAKE_FOLDER, plan.tree_id, plan.root_id, order, _counted(inbox, order, skip=made))]
    if archive_row is None and not plan.creates_archive:
        return tuple(orders)
    within = [inbox_order.child(row) for row in held]
    within += [inbox_order.Child(new_year(year), inbox_order.HELD, None, 0) for year in plan.years_made]
    keyed = {**{key: year for year, key in plan.years}, **{new_year(y): y for y in plan.years_made}}
    order = archive_order(within, keyed)
    orders.append(
        Order(ARCHIVE_FOLDER, plan.archive_place, archive_key, order, _counted(within, order, skip=made))
    )
    joining: dict[int, list[Any]] = {}
    sources = {str(row.ID): row for row in children}
    for one in (*plan.moves, *plan.filed):
        joining.setdefault(one.year, []).append(one.playlist_id)
    for year, key in (*plan.years, *((y, new_year(y)) for y in plan.years_made)):
        rows = [] if key in made else [
            row for row in _live_children(db, key) if str(row.ID) not in gone
        ]
        rows += [sources[pid] if pid in sources else db.get_playlist(ID=pid) for pid in joining.get(year, ())]
        inside = [inbox_order.child(row, raised=raised) for row in rows]
        order = inbox_order.target(inside)
        orders.append(
            Order(year_folder(year), plan.archive_place, key, order, _counted(inside, order, skip=moved))
        )
    return tuple(orders)


def archive_order(children: Sequence[inbox_order.Child], years: Mapping[str, int]) -> tuple[str, ...]:
    """Archive's order: its years newest year first, then every other child in its order now.

    PURE. ``years`` maps each year folder's identifier, or placeholder, to its year.
    """
    now = inbox_order.current(children)
    dated = sorted((one for one in now if one.playlist_id in years), key=lambda one: -years[one.playlist_id])
    rest = [one for one in now if one.playlist_id not in years]
    return tuple(one.playlist_id for one in (*dated, *rest))


def _counted(
    children: Sequence[inbox_order.Child], order: Sequence[str], *, skip: Iterable[str]
) -> tuple[str, ...]:
    left_out = set(skip)
    return tuple(key for key in inbox_order.repositioned(children, order) if key not in left_out)


@dataclass(frozen=True, slots=True)
class Live:
    """The batches directly under INBOX now, what the account mirror copies (U150)."""

    root_id: str
    root_name: str
    #: Each live batch, ``(playlist id, name)``, ordered by name then id.
    batches: tuple[tuple[str, str], ...]
    #: The name of every live node directly under INBOX, so a mirror tells a
    #: batch that LEFT INBOX from one that no longer reads as a batch.
    present: frozenset[str]
    #: Every other live node directly under INBOX with its kind and reason (U214).
    left: tuple[Left, ...] = ()


def live_batches(
    cfg: config.Config,
    db: Any,
    *,
    declared: taxonomy.Taxonomy,
    registry: tree_registry.Registry,
    today: date,
) -> Live:
    """Every batch directly under INBOX, by this module's one rule of what a batch is.

    The same classifier as :func:`plan_rotation`, so the mirror and the
    rotation never disagree. A BATCH IS LIVE WHILE IT SITS UNDER INBOX, stale,
    undated or not, since whether a rotation moves it this run is not known
    when the mirror is planned. Everything else directly under INBOX is in
    ``left`` with its reason, Archive among them, so nothing in Archive or its
    years is ever mirrored (U1120). Needs no ``[intake_old]``; refuses as
    :func:`anchored_root` does.
    """
    tree_id = declared.intake.id
    root_id = anchored_root(db, tree_id, registry)
    found = landings(cfg)
    children = _live_children(db, root_id)
    kinds = archive_kinds(children, inbox_order.archive_display(declared))
    batches: list[tuple[str, str]] = []
    left: list[Left] = []
    for row in children:
        classified = _classify(cfg, db, row, place=tree_id, found=found, today=today, archives=kinds)
        if isinstance(classified, Batch) or classified.kind == LEFT_UNDATED:
            batches.append((classified.playlist_id, classified.name))
        else:
            left.append(classified)
    return Live(
        root_id=str(root_id),
        root_name=str(getattr(db.get_playlist(ID=root_id), "Name", "") or ""),
        batches=tuple(sorted(batches, key=lambda one: (one[1], one[0]))),
        present=frozenset(str(getattr(row, "Name", "") or "") for row in children),
        left=tuple(sorted(left, key=lambda node: (node.name, node.playlist_id))),
    )


def _record_rotation_commit(
    record: session.SessionRecord, plan: RotationPlan, created: int, changed: int, cfg: config.Config
) -> None:
    """Record the commit under the intake tree: the folders it made, the nodes it changed.

    ``updated`` for a move, a filing, a rename and a removal alike: each row is
    still there, and a restore that discards the session discards that change to it.
    """
    if created <= 0 and changed <= 0:
        return
    change = session.TreeChange(tree=plan.tree_id, created=created, updated=changed)
    session.record_commit(record, plan.tree_id, session.ChangeSummary((change,)), cfg)


def _read_back(db: Any, plan: RotationPlan, made: Mapping[str, str]) -> list[str]:
    """Where every planned node sits now, and Archive's name, read from SQL after the commit.

    ``made`` maps each placeholder to the identifier the commit gave it.
    """
    from sqlalchemy import text

    def resolved(key: str) -> str:
        return made.get(key, key)

    node = (
        f"SELECT ParentID, {rb_writer.SOFT_DELETE_COLUMN}, Name FROM {rb_writer.PLAYLIST_TABLE} "
        f"WHERE ID = :id"
    )
    homes = {year: key for year, key in plan.years} | {
        year: new_year(year) for year in plan.years_made
    }
    problems: list[str] = []
    for one in (*plan.moves, *plan.filed):
        home = resolved(homes.get(one.year, ""))
        row = db.session.execute(text(node), {"id": one.playlist_id}).first()
        if row is None or str(row[0]) != home or row[1]:
            problems.append(
                f"{one.name!r} ({one.playlist_id}) is not live under the year {one.year} ({home})"
            )
    songs = (
        f"SELECT COUNT(*) FROM {rb_writer.MEMBERSHIP_TABLE} WHERE PlaylistID = :id "
        f"AND COALESCE({rb_writer.SOFT_DELETE_COLUMN}, 0) = 0"
    )
    for gone in plan.removals:
        row = db.session.execute(text(node), {"id": gone.playlist_id}).first()
        still = db.session.execute(text(songs), {"id": gone.playlist_id}).scalar()
        if row is None or not row[1] or still:
            problems.append(f"{gone.name!r} ({gone.playlist_id}) is not removed with its memberships")
    archive_id = resolved(plan.archive_id or NEW_ARCHIVE)
    if plan.archive_id is not None or plan.creates_archive:
        row = db.session.execute(text(node), {"id": archive_id}).first()
        if row is None or row[1] or str(row[2]) != plan.archive_display:
            problems.append(f"the Archive folder ({archive_id}) is not live as {plan.archive_display!r}")
    for order in plan.orders:
        folder_id = resolved(order.key)
        expected = [resolved(key) for key in order.order]
        rows = db.session.execute(
            text(
                f"SELECT ID, Seq FROM {rb_writer.PLAYLIST_TABLE} WHERE ParentID = :id "
                f"AND COALESCE({rb_writer.SOFT_DELETE_COLUMN}, 0) = 0 ORDER BY Seq, ID"
            ),
            {"id": folder_id},
        ).all()
        found = [str(row[0]) for row in rows]
        places = [int(row[1] or 0) for row in rows]
        if found != expected or places != list(range(1, len(rows) + 1)):
            problems.append(
                f"the {order.folder} folder ({folder_id}) reads {found} at {places}, "
                f"not {expected} at 1 to {len(expected)}"
            )
    return problems


def _put_in_order(db: Any, plan: RotationPlan, made: Mapping[str, Any]) -> dict[str, str]:
    """Renumber each folder the plan orders, in the plan's own order (U1119).

    Answers each row it wrote a position on, by its folder, for the
    confinement check, a row this run made aside.
    """
    written: dict[str, str] = {}
    created = {str(row.ID) for row in made.values()}

    def row_of(key: str) -> Any:
        return made[key] if key in made else db.get_playlist(ID=key)

    for order in plan.orders:
        folder = row_of(order.key)
        rows = [row_of(key) for key in order.order]
        for key in rb_writer.reorder_children(db, folder, rows):
            if key not in created:
                written[key] = str(folder.ID)
    return written


def apply_rotation(
    cfg: config.Config,
    db: Any,
    plan: RotationPlan,
    *,
    declared: taxonomy.Taxonomy,
    analysis_roots: Iterable[Path | str],
    reading: config.Config | None = None,
) -> Rotated:
    """Write the approved plan: the rename, Archive and years if absent, the moves, the removals, the order.

    One commit, which admits a removal only when the plan names one, and EACH
    HOLDING PLAYLIST READ AGAIN once the removals are pending on it (U1232).
    THE PLAN IS TAKEN AGAIN ON THIS HANDLE FIRST, and a digest that moved
    refuses with nothing written: the approved plan was read on a handle since
    closed. The session spine is called as every tree writer calls it.
    CONFINED BEFORE IT COMMITS: SQL readings before and after the writes must
    show no change the plan does not name and every change it does, a rename
    only Archive's name and bookkeeping, or everything rolls back.
    ``reading`` is the library whose records and music folder the plan is
    taken again against, ``cfg``'s by default: a rehearsal writes a copy whose
    area holds no music folder, so it plans against the live one (U1119).
    """
    watched = watched_roots(analysis_roots)
    # THE READING BEFORE IS TAKEN FIRST, with the automatic flush suspended
    # (U1174, as U1104 did for the twins): SQLAlchemy 2.1 flushes on the textual
    # reads in the recheck, the gates and the capture, and 2.0 does not, so a
    # reading after them held work pending on the handle on one version only.
    with db.session.no_autoflush:
        before = rb_writer.node_tables(db)
    registry = tree_registry.read(cfg)
    planned_by = reading if reading is not None else cfg
    planned_registry = tree_registry.read(planned_by)
    again = plan_rotation(
        planned_by, db, declared=declared, registry=planned_registry, today=plan.as_of
    )
    if again.digest != plan.digest:
        raise refuse(
            "decision-stale",
            "INBOX is not as the approved plan read it, so nothing was written",
            steps=("run `crate inbox rotate` again and approve the plan as it is now",),
            origin=_ORIGIN,
            detail={"approved": plan.digest, "now": again.digest},
        )
    convergence.assert_tree_writable(cfg, db, plan.tree_id, registry)

    created: list[str] = []
    moved: dict[str, str] = {}
    renamed: dict[str, str] = {}
    made: dict[str, Any] = {}
    with (
        session.assert_gates(
            cfg, workflow=WORKFLOW, analysis_roots=watched, keep=session.Keep.RECORD
        ) as gates,
        rb_writer.commit_witness(db) as witness,
    ):
        record, capture = trees.attached_capture(gates, cfg, db)
        changed = (
            len(plan.moves) + len(plan.filed) + len(plan.removals) + plan.repositioned
            + bool(plan.renamed_from)
        )
        try:
            archive = db.get_playlist(ID=plan.archive_id) if plan.archive_id else None
            if plan.renamed_from is not None:
                # THE OLD FOLDER BECOMES ARCHIVE BY IDENTIFIER (U1120), its name alone.
                db.rename_playlist(archive, plan.archive_display)
                renamed[plan.renamed_from] = plan.archive_display
            if plan.creates_archive:
                archive = db.create_playlist_folder(
                    plan.archive_display, parent=db.get_playlist(ID=plan.root_id)
                )
                made[NEW_ARCHIVE] = archive
            homes = {year: db.get_playlist(ID=key) for year, key in plan.years}
            for year in plan.years_made:
                homes[year] = db.create_playlist_folder(str(year), parent=archive)
                made[new_year(year)] = homes[year]
            created.extend(str(row.ID) for row in made.values())
            for one in (*plan.moves, *plan.filed):
                home = homes[one.year]
                rb_writer.move_playlist_node(db, db.get_playlist(ID=one.playlist_id), home)
                moved[one.playlist_id] = str(home.ID)
            for gone in plan.removals:
                rb_writer.remove_playlist_node(db, db.get_playlist(ID=gone.playlist_id))
            if plan.removals:
                # FLUSHED FIRST, so the handle holds the database's own write lock and
                # the holding playlists read here are the ones the commit leaves (U1232).
                db.session.flush()
                archive_removal.assert_still_held(
                    plan.removals,
                    archive_removal.elsewhere(
                        db, declared=declared, registry=planned_registry, root_id=plan.root_id
                    ),
                )
            # THE ORDER LAST, in the plan's own order: each row it repositions
            # is declared a move into its own folder (U1119).
            for key, folder_id in _put_in_order(db, plan, made).items():
                moved.setdefault(key, folder_id)
            rb_writer.assert_node_changes_confined(
                db, before, moved=moved, removed=[one.playlist_id for one in plan.removals],
                created=created, renamed=renamed,
            )
            if plan.removals:
                # AS CRATEKIT'S OWN, by playlist, for the finder a landing asks (U1217,
                # U1232), and ON DISK BEFORE THE COMMIT, so a run killed just after it
                # never leaves a removal that reads as a person's.
                record.detail[inbox_join.MERGE_KEY] = archive_removal.recorded(plan.removals)
                session.write_record(record, cfg)
            rb_writer.commit_guarded(
                db, removals=archive_removal.REMOVALS if plan.removals else ()
            )
        except BaseException:
            trees.rollback_quietly(db)
            if not witness.landed:
                record.detail.pop(inbox_join.MERGE_KEY, None)
            else:
                _record_rotation_commit(record, plan, len(created), changed, cfg)
            raise

        _record_rotation_commit(record, plan, len(created), changed, cfg)
        convergence.record_fingerprint(cfg, db)
        ids = {key: str(row.ID) for key, row in made.items()}
        problems = _read_back(db, plan, ids)
        session_id = record.session_id

    return Rotated(
        moved=tuple(batch.playlist_id for batch in plan.moves),
        filed=tuple(one.playlist_id for one in plan.filed),
        archive_id=ids.get(NEW_ARCHIVE, plan.archive_id or ""),
        archive_created=NEW_ARCHIVE in made,
        years_created=len(plan.years_made),
        renamed=bool(renamed),
        session_id=session_id,
        disagreements=tuple(problems),
        # THE PLAN'S COUNT, which the read back proves: the binding's close up
        # may already have put a row where the order wants it (U1119).
        repositioned=plan.repositioned,
        removed=tuple(one.playlist_id for one in plan.removals),
    )


def assert_read_back(rotated: Rotated) -> None:
    """Refuse when the committed database is not what the plan said, as a defect.

    The confinement check holds this before the commit, so reaching here is one.
    """
    if rotated.disagreements:
        raise refuse(
            "internal-error",
            "the rotation committed and the database read back does not agree "
            "with the approved plan: " + "; ".join(rotated.disagreements),
            remedy=Remedy.REPORT_DEFECT,
            origin=_ORIGIN,
            detail={"disagreements": list(rotated.disagreements)},
        )
