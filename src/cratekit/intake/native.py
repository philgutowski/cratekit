"""Land a batch in the collection through the guarded database writer (R-746).

On a library whose intake tree has cut over: one content row per landed file
and one batch playlist under the adopted intake root, through the session
spine every database tree writer uses, behind a plan and an approval.

A CONTENT ROW IS THE ROW REKORDBOX ANALYSES INTO, so it carries only what the
file's tags and the filesystem say, asserted from SQL before the commit in
``rb_writer`` and read back after it here; every analysis column stays empty
(:data:`LEFT_EMPTY`). Its path is under the base drive, its device the
library's own (A8), its file id the landed file's inode (U115) and its
ContentLink the library's (U126): rekordbox will not load a row without them.

THE PLAN IS BUILT AGAINST THE DATABASE AND THE APPLY REBUILDS NOTHING: it asks
again only whether a row appeared since the approved digest. The plan and the
readers are in ``native_plan``, each reached through this module too. Opens
no database of its own.
"""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import TYPE_CHECKING, Any, Collection, Iterable, Mapping, Sequence

from cratekit.adopt import placements as adopt_placements
from cratekit.core import config, convergence, rb_writer, session, tree_registry
from cratekit.core.cause import CratekitError, Remedy, refuse
from cratekit.intake import drift, inbox_join, inbox_order, ingest, label_filing, set_playlist
from cratekit.write import metadata_cli, row_baseline, row_link, trees

if TYPE_CHECKING:
    from datetime import datetime

    from cratekit.favorites import colour as colour_mod
    from cratekit.favorites import placement

    # Annotation only: the module that defines them reaches this one.
    from cratekit.intake.account_playlists import Left, Member

#: What a planned row will do. A file the binding has no file type for is
#: UNSUPPORTED and left in staging alone, as an occupied target is; the batch lands.
ADD = "add"
PRESENT = "already present"
UNSUPPORTED = "unsupported"

#: The columns a landed row leaves for rekordbox: THE WRITER'S LIST, so what a
#: person reads and what the guard enforces cannot differ.
LEFT_EMPTY: tuple[str, ...] = tuple(sorted(rb_writer.CONTENT_ROW_EMPTY_COLUMNS))

#: The screen's file id for a row to be added, read on the landed file when made (U115).
FILE_ID_AT_LANDING = "the landed file's inode number, read when the row is made"

#: The session workflow a native landing is recorded under, the intake's own.
WORKFLOW = ingest.INTAKE_WORKFLOW

#: Record field naming the batch playlist a landing wrote, which ``inbox rotate`` ages.
BATCH_PLAYLIST_KEY = "batch_playlist"
#: Record field naming the batch and its folder (U164), so the name stays taken.
FILED_BATCH_KEY = "filed_batch"
#: Key on a batch playlist entry naming its set job (U135), so a later landing adds to it.
INBOX_JOB_KEY = "job"
#: Record field naming the ``--pass`` (R-777), which ``sync mark --pass`` reads as proof.
PASS_KEY = "pass"
#: Record field naming the rows a landing kept out of its batch playlist (U1121),
#: since their placement went in the same commit: a heart into All Favorites
#: and its month, a label row into its year. ``analyze check --pass`` reads them.
HOMED_KEY = "inbox_homed"
#: Record field saying a landing made no batch playlist, and why (U1121).
NO_BATCH_KEY = "inbox_no_batch"

#: Record field naming every row a landing made (R-1037): rekordbox deletes a
#: removed row outright, so this is the only place its file and identity are
#: written down. Spelled again in ``deletion.library``.
LANDED_ROWS_KEY = "collection_landed"
#: Each landed row's fresh UUID (R-1844): a row still held under it proves the
#: landing was not rolled back. Spelled again in ``deletion.library``.
LANDED_UUID_KEY = "uuid"
#: The columns a landed row is named by, ``rb_writer.RECORDED_COLUMNS`` spelled
#: here so this package reaches no further into the core.
LANDED_COLUMNS: tuple[str, ...] = (
    "ID", "FolderPath", "FileSize", "ArtistName", "Title", "ISRC", "RemixerName", "Subtitle"
)

#: Record field listing the account playlists a landing wrote (U113).
INBOX_PLAYLISTS_KEY = ingest.INBOX_PLAYLISTS_KEY

#: The playlist under the intake root every created row joins (U166), so the
#: visit selects one playlist. Reserved for batches; ``batch_name.ANALYZE``
#: spells it again, held equal by a test.
ANALYZE = "Analyze"

#: Why a playlist member is not in its INBOX playlist when its file made no row (U128).
NOT_LANDED = "its file did not land"

#: Where a row's vocal level comes from since U974, a sync pass scoring none:
#: said by every reason below and by the landing's own line.
VOCAL_LEVELS_LATER = (
    "vocal levels come from rekordbox through crate analyze adopt after the visit"
)

#: Why a landing plans no vox My Tag (U127): with no calibration there is no
#: cut, and the default cut would file a vocal sub the derivation never would.
#: Adopt holds rekordbox's level to rekordbox's own cut, which needs none.
VOX_UNCALIBRATED = (
    "the library has no vocal calibration, so no level a file carries can be read "
    f"against the model's cut; {VOCAL_LEVELS_LATER}, with the vox My Tag at "
    "rekordbox's cut, and a level scored by hand is tagged by crate analyze "
    "calibrate and then crate metadata mytags-vocals --apply"
)
#: No My Tag category for the writer to copy a row's shape from.
VOX_NO_CATEGORY = (
    "the library holds no My Tag category to copy a new one's shape from, so the "
    "Vocals category cannot be made; make any My Tag in rekordbox, and then "
    f"{VOCAL_LEVELS_LATER}, with the vox My Tag, and a level scored by hand is "
    "tagged by crate metadata mytags-vocals --apply"
)
#: The calibration is there and cannot be read.
VOX_UNREADABLE = (
    "the vocal calibration could not be read ({why}), so no level a file carries "
    f"can be read against the model's cut; {VOCAL_LEVELS_LATER}, with the vox My "
    "Tag at rekordbox's cut, and a level scored by hand is tagged by crate analyze "
    "calibrate again and then crate metadata mytags-vocals --apply"
)

#: The My Tag every added row whose drift reads variable gets (U157), so Analyze
#: Tracks selects them for Dynamic; ``intake.rekordbox_check`` imports it.
DYN_VALUE = "dyn"
DYN_CATEGORY = "Analysis"
#: What the dyn tags are filed under in a record's change summary (R19).
DYN_CHANGE_KEY = "my-tags.analysis"
#: Why no variable row is given the dyn My Tag, asked before the gate.
DYN_NO_CATEGORY = (
    "the library holds no My Tag category to copy a new one's shape from, so the "
    "Analysis category cannot be made; make any My Tag in rekordbox and run the "
    "rows this landing names with Analysis Mode Dynamic by hand, before any Normal "
    "run and left out of it"
)

_ORIGIN = ("intake.native",)

logger = logging.getLogger(__name__)

#: The content columns linked to a lookup row (U163), the year, and the album's artist.
ARTIST_COLUMN = "ArtistID"
ALBUM_COLUMN = "AlbumID"
GENRE_COLUMN = "GenreID"
YEAR_COLUMN = "ReleaseYear"
ALBUM_ARTIST = "AlbumArtistID"

#: What the screen and the digest show for a word the commit mints a row for (U163).
MINTED = "mint"


def _name(word: Word | None) -> str:
    return word.name if word is not None else ""


@dataclass(frozen=True, slots=True)
class Word:
    """One artist, album or genre word a row to be added carries, and the lookup row it takes (U163).

    THE FIRST ACTIVE ROW BY EXACT NAME, or a row the commit mints, as Reload
    Tags did. An album is found by name and album artist together, so two
    albums of one name by two artists stay two.
    """

    table: str
    name: str
    #: The active row the plan found, empty when the commit mints one.
    row_id: str = ""
    #: The album artist an album word links, by its own artist word.
    album_artist: Word | None = None
    #: What a minted artist or album row stores in ``SearchStr``; None is NULL.
    search: str | None = None

    def key(self) -> tuple[str, str, str]:
        """What one commit mints once: the table, the name and an album's artist."""
        return (self.table, self.name, _name(self.album_artist))

    def shown(self) -> dict[str, Any]:
        """The word, its row or ``mint``, and what a mint stores, for the screen and the digest."""
        shown: dict[str, Any] = {"name": self.name, "row": self.row_id or MINTED}
        if self.album_artist is not None:
            shown["album artist"] = self.album_artist.shown()
        if not self.row_id and self.table != rb_writer.GENRE_TABLE:
            shown["SearchStr"] = self.search
        return shown


@dataclass(frozen=True, slots=True)
class RowPlan:
    """One file, the row it would add, and every column that row would carry."""

    source: Path
    target: Path
    action: str
    title: str
    folder_path: str
    file_name: str
    file_size: int
    file_type: int
    #: The library's ContentLink (U126), set only on a row to be added.
    content_link: int | None
    #: The row already holding this file, when ``action`` is ``PRESENT``.
    content_id: str | None = None
    #: Why the file is planned as ``UNSUPPORTED``, in a sentence, else empty.
    why: str = ""
    #: The file's ``voxlevel`` (U127), None when unread, and whether it is tagged vox.
    voxlevel: int | None = None
    vox: bool = False
    #: The file's drift, its verdict against the cut (U157), and whether it is tagged dyn.
    drift: float | None = None
    drift_verdict: str = ""
    dyn: bool = False
    #: The file's artist, album and genre words (U163), None for one it does not carry.
    artist: Word | None = None
    album: Word | None = None
    genre: Word | None = None
    #: The year of the file's date tag, written to ``ReleaseYear`` (U163).
    year: int | None = None

    def columns(self) -> dict[str, Any]:
        """Every column the writer sets on the row, by name, for the screen."""
        words = {column: word.shown() for column, word in self.linked() if word is not None}
        return {
            "Title": self.title,
            "FolderPath": self.folder_path,
            "FileNameL": self.file_name,
            "FileSize": self.file_size,
            "FileType": self.file_type,
            rb_writer.FILE_ID_COLUMN: FILE_ID_AT_LANDING,
            **(
                {rb_writer.CONTENT_LINK_COLUMN: self.content_link}
                if self.content_link is not None
                else {}
            ),
            **words,
            **({YEAR_COLUMN: self.year} if self.year is not None else {}),
        }

    def linked(self) -> tuple[tuple[str, Word | None], ...]:
        """Each column linked to a lookup row, and the word it takes (U163)."""
        return ((ARTIST_COLUMN, self.artist), (ALBUM_COLUMN, self.album), (GENRE_COLUMN, self.genre))

    def words(self) -> dict[str, Any]:
        """The words the row is planned to read back with, by column (U163)."""
        album_artist = self.album.album_artist if self.album is not None else None
        return {
            ARTIST_COLUMN: _name(self.artist),
            ALBUM_COLUMN: _name(self.album),
            ALBUM_ARTIST: _name(album_artist),
            GENRE_COLUMN: _name(self.genre),
            YEAR_COLUMN: self.year,
        }


@dataclass(frozen=True, slots=True)
class PlaylistMember:
    """One track an account playlist's INBOX playlist holds (U128): a planned
    ``target`` or a held row's ``content_id``; ``member`` names it when its file
    does not land."""

    target: Path | None = None
    content_id: str = ""
    member: Member | None = None

    def identity(self) -> str:
        return str(self.target) if self.target is not None else f"row {self.content_id}"

    def key(self) -> str:
        """What tells it from a joined playlist's rows (U1217): its row, else its target."""
        return self.content_id or str(self.target)


@dataclass(frozen=True, slots=True)
class PlaylistPlan:
    """One INBOX playlist a landing writes for a playlist the author made on the account (U113)."""

    #: The name it is created under, chosen against what INBOX holds, or the one a
    #: joined playlist reads after.
    name: str
    #: The account's identifier for the playlist it carries.
    account: str
    #: Every member, planned and owned, in the account playlist's order (U128).
    members: tuple[PlaylistMember, ...]
    account_name: str = ""
    #: The account playlist's rows it does not hold, each with why (U128).
    left: tuple[Left, ...] = ()
    #: The job named outright it mirrors (U1171), recorded beside the account;
    #: ``""`` for a pass's, whose record names the pass.
    job_id: str = ""
    #: The live INBOX playlist it joins (U1217), None when it is created.
    joined: inbox_join.Joined | None = None
    #: Whether a person deleted its INBOX playlist, so none is written (U1217). Its
    #: tracks are still claimed, out of the batch, and still go to its twin.
    deleted: bool = False
    #: The path it lives at in a working folder, ``TOOLBOX / Warm Up Grooves``, so
    #: none is written either (U1239), and empty for any other.
    working: str = ""
    #: Why it gets an INBOX playlist all the same: its pair's playlist is gone, or
    #: the pairs could not be read (U1239).
    unhomed: str = ""

    @property
    def in_inbox(self) -> bool:
        """Whether the landing writes an INBOX playlist for it, made or joined."""
        return not self.deleted and not self.working

    def settled(self) -> inbox_join.Settled | None:
        """What the joined playlist reads once written, or None for a new one (U1217)."""
        if self.joined is None:
            return None
        return self.joined.settle(self.name, [one.key() for one in self.joining()])

    def joining(self) -> tuple[PlaylistMember, ...]:
        """The members it takes: all, but a listed row a joined playlist leaves off (U1217)."""
        if self.joined is None:
            return self.members
        off = set(self.joined.off)
        return tuple(
            one for one in self.members if one.target is not None or one.content_id not in off
        )

    @property
    def targets(self) -> tuple[Path, ...]:
        """The planned targets it holds, in the account playlist's order."""
        return tuple(one.target for one in self.members if one.target is not None)

    @property
    def owned(self) -> int:
        return sum(1 for one in self.members if one.target is None)


@dataclass(frozen=True, slots=True)
class HeartItem:
    """One planned file the pass's hearts asked for, and the month playlist it joins (U120, U145)."""

    target: Path
    #: The month playlist, or None when the job froze no date key: the backfill gives it.
    month: str | None
    ref: str


@dataclass(frozen=True, slots=True)
class OwnedHeartItem:
    """One heart of the pass on a track the library already holds, and its month (U146)."""

    content_id: str
    month: str
    ref: str
    title: str = ""


@dataclass(frozen=True, slots=True)
class FavoritesPlan:
    """The hearts a landing places (U120): their home, each one's month, or why none.

    PLANNED BEFORE THE GATE AND DIGESTED, so an answer given for one set of
    hearts is stale for another. ``skipped`` is the home's refusal when the
    source playlist is absent or doubled: the batch still lands, no heart is
    placed, and the backfill places them later.
    """

    source_name: str
    source_id: str
    folder_id: str
    folder_name: str
    items: tuple[HeartItem, ...]
    #: The month playlists live under the folder when the plan was made.
    present: tuple[str, ...] = ()
    skipped: str = ""
    #: Hearts on tracks the library holds that All Favorites lacks (U146).
    owned: tuple[OwnedHeartItem, ...] = ()
    #: The library's Pink row (U153), or empty with ``colour_skipped`` saying why.
    pink: str = ""
    colour_skipped: str = ""
    #: The owned hearts with no colour, which take Pink, and those coloured otherwise, left.
    colour: tuple[str, ...] = ()
    held: tuple[colour_mod.Held, ...] = ()

    @property
    def months(self) -> tuple[str, ...]:
        """Every month the hearts go to, by name, so the screen reads in one order."""
        months = {item.month for item in self.items if item.month}
        return tuple(sorted(months | {one.month for one in self.owned}))

    @property
    def unknown(self) -> int:
        """How many hearts take no month here, their job having frozen no date key."""
        return sum(1 for item in self.items if item.month is None)

    @property
    def creates(self) -> tuple[str, ...]:
        return tuple(month for month in self.months if month not in self.present)

    def home(self) -> placement.Home:
        from cratekit.favorites import placement  # noqa: PLC0415 - favorites is toggleable
        return placement.Home(
            source_name=self.source_name, source_id=self.source_id,
            folder_id=self.folder_id, folder_name=self.folder_name, present={},
        )

    def identity(self) -> dict[str, Any]:
        """The digest's view: the owned hearts a key only when there are any (U146)."""
        identity: dict[str, Any] = {
            "source": self.source_name,
            "source_id": self.source_id,
            "folder": self.folder_id,
            "skipped": self.skipped,
            "hearts": [
                {"to": str(item.target), "month": item.month, "ref": item.ref}
                for item in self.items
            ],
            # THE PINK ROW (U153): a heart coloured by hand between the two acts is another plan.
            "pink": self.pink,
        }
        if self.owned:
            identity["owned"] = [
                {"row": one.content_id, "month": one.month, "ref": one.ref} for one in self.owned
            ]
        if self.colour:
            identity["colour"] = list(self.colour)
        return identity


@dataclass(frozen=True, slots=True)
class WrittenPlaylist:
    """One INBOX playlist the commit wrote for an account playlist, read for the report."""

    name: str
    playlist_id: str
    account: str
    tracks: int
    #: The job named outright it mirrors (U1171), ``""`` for a pass's.
    job_id: str = ""
    #: What the landing did to a playlist it joined (U1217), and the last name
    #: Cratekit gave that one; None and empty for one it made.
    settled: inbox_join.Settled | None = None
    given: str = ""


@dataclass(frozen=True, slots=True)
class NativePlan:
    """What :func:`apply_rows` will write, and the fingerprint it was planned at."""

    tree_id: str
    root_id: str
    root_name: str
    playlist: str
    database: Path
    device_id: str
    master_db_id: str
    base_drive: str | None
    current_drive: str | None
    rows: tuple[RowPlan, ...]
    #: The ContentLink every added row is given and its counts (U126); None when none is added.
    link: row_link.LibraryLink | None
    digest: str
    #: The account playlists, each its own INBOX playlist (U113); the batch
    #: playlist holds only the rows none of them holds.
    playlists: tuple[PlaylistPlan, ...] = ()
    #: The ``--pass`` name, recorded with the commit (R-777).
    pass_name: str | None = None
    #: The hearts among the rows and where they go (U120).
    favorites: FavoritesPlan | None = None
    #: A ``--set`` landing's permanent playlist under INSPIRATION (U121).
    set_playlist: set_playlist.SetPlaylistPlan | None = None
    #: The label filing under the Record Labels tree (U156).
    labels: label_filing.LabelPlan | None = None
    #: The INBOX playlist an earlier landing of the same set job made (U135),
    #: added to; empty when the write finds or makes it by the set's name.
    batch_playlist_id: str = ""
    #: The set job a ``--set`` landing records on its batch playlist (U135).
    set_job_id: str = ""
    #: INBOX names that look like earlier parts of this set, shown and never joined.
    inbox_leftovers: tuple[str, ...] = ()
    #: Whether a set landing found a live INBOX playlist of its name no landing recorded.
    inbox_found_by_name: bool = False
    #: Whether ``playlist`` was chosen as a name nothing under INBOX held (U1162),
    #: so one holding it at the write is another batch's and the write refuses.
    playlist_named_free: bool = False
    #: The left rows of each account playlist holding nothing here (U128).
    unplanned_left: tuple[tuple[str, Left], ...] = ()
    #: The vox cut the scores were read against (U127), and why no row is tagged.
    vox_cut: float | None = None
    vox_blocked: str = ""
    #: The drift cut (U157), and why no variable row is tagged.
    drift_cut: float | None = None
    dyn_blocked: str = ""
    #: The live :data:`ANALYZE` playlist the plan found (U166), empty when made.
    analyze_playlist_id: str = ""
    #: The folder the files move into and the batch it is filed for (U164).
    folder: Path | None = None
    batch: str = ""
    #: Where adoption would file each added row (U165), from :func:`with_filing`.
    filing: tuple[Any, ...] | None = None
    #: The custom playlist twins written in the same commit (U149).
    twins: tuple[Any, ...] = ()
    #: Each membership already held that the commit's closing up (U958) would
    #: move, ``(playlist id, membership id, place now, place after)``, read from
    #: SQL with the plan over every playlist there the landing adds to (R-2585),
    #: and the filing after it files into (U1096).
    gaps: tuple[tuple[str, str, int, int], ...] = ()
    #: Each part of the filing after the landing that could not be read before
    #: it runs, in words, each a change to the rehearsal rule (U1096).
    filing_unread: tuple[str, ...] = ()
    #: The display of the folder a stale batch moves into, pinned last in INBOX's
    #: order (U1119); None when no ``[intake_old]`` is declared, so no folder is.
    old_display: str | None = None
    #: Each live INBOX row already there that putting INBOX newest first may
    #: move, ``(playlist id, place now)``, read with the plan (U1119). Classified
    #: changes, never digested: a rotation answered first changes it, and the
    #: landing it was approved for is still the same landing; the apply plans
    #: again, so its handle is marked from what INBOX holds then.
    inbox_moves: tuple[tuple[str, int], ...] = ()
    #: When each INBOX playlist last gained an earlier landing's tracks (U1217),
    #: :func:`inbox_join.raised`'s answer, read with the plan and never digested,
    #: for the order INBOX is put in.
    raised: Mapping[str, datetime] = field(default_factory=dict)
    #: The targets this commit places in their own home (U1121), a heart into
    #: All Favorites and its month, a label row into its year, which the batch
    #: playlist leaves out. Decided in the plan from the placement it plans,
    #: never from the source alone, so a skipped placement keeps its rows in
    #: the batch; empty for a set landing, which keeps its batch (U135).
    homed: tuple[str, ...] = ()

    def to_add(self) -> tuple[RowPlan, ...]:
        return tuple(row for row in self.rows if row.action == ADD)

    def vox_tagged(self) -> tuple[RowPlan, ...]:
        """The rows to be added that are given the vox My Tag (U127)."""
        return tuple(row for row in self.to_add() if row.vox)

    def vox_unscored(self) -> tuple[RowPlan, ...]:
        """The rows to be added whose file gave no score, empty when none was read."""
        if self.vox_cut is None or self.vox_blocked:
            return ()
        return tuple(row for row in self.to_add() if row.voxlevel is None)

    def dyn_tagged(self) -> tuple[RowPlan, ...]:
        """The rows to be added that are given the dyn My Tag (U157)."""
        return tuple(row for row in self.to_add() if row.dyn)

    def drift_variable(self) -> tuple[RowPlan, ...]:
        """The rows to be added whose drift reads as variable, tagged or not (U157)."""
        return tuple(row for row in self.to_add() if row.drift_verdict == drift.VARIABLE)

    def drift_unscored(self) -> tuple[RowPlan, ...]:
        """The rows to be added whose file carries no drift reading, and so no tag (U157)."""
        return tuple(row for row in self.to_add() if row.drift_verdict == drift.UNSCORED)

    def present(self) -> tuple[RowPlan, ...]:
        return tuple(row for row in self.rows if row.action == PRESENT)

    def batch_targets(self) -> tuple[str, ...]:
        """The targets the batch playlist will hold (U1121): written, and neither claimed nor homed.

        A set landing's batch is written whatever it holds (U135).
        """
        claimed = {str(target) for one in self.playlists for target in one.targets}
        left = {*claimed, *self.homed}
        return tuple(
            str(row.target)
            for row in self.rows
            if row.action != UNSUPPORTED and str(row.target) not in left
        )

    def makes_batch(self) -> bool:
        """Whether the commit writes a batch playlist: something is left for it, or a set's."""
        return self.set_playlist is not None or bool(self.batch_targets())

    def unsupported(self) -> tuple[RowPlan, ...]:
        return tuple(row for row in self.rows if row.action == UNSUPPORTED)


@dataclass(frozen=True, slots=True)
class AddedRow:
    """One row the commit landed, read back from SQL after it."""

    target: Path
    content_id: str
    title: str
    folder_path: str
    #: The analysis columns and what each holds, every one expected empty.
    empty: dict[str, Any]
    #: ``rb_file_id`` as text (U115) and ``ContentLink`` (U126), as stored.
    file_id: str = ""
    content_link: int | None = None
    #: Whether the row carries the vox (U127) and dyn (U157) My Tags as their readers see them.
    vox: bool = False
    dyn: bool = False
    #: The row's words and year as stored, through active lookup rows, and as planned (U163).
    words: dict[str, Any] = field(default_factory=dict)
    planned: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class NativeLanded:
    """What the commit landed: the rows, the playlist, and the memberships."""

    tree_id: str
    playlist: str
    playlist_id: str
    added: tuple[AddedRow, ...]
    present: tuple[RowPlan, ...]
    memberships_added: int
    session_id: str
    #: The account playlists written (U113); ``playlist_id`` is empty when they took every row.
    playlists: tuple[WrittenPlaylist, ...] = ()
    #: The hearts placed (U120), the set's playlist (U121) and the label
    #: filing (U156) the same commit wrote, each None when not planned.
    favorites: placement.Placed | None = None
    set_playlist: set_playlist.Written | None = None
    labels: label_filing.Written | None = None
    #: The ContentLink the plan gave every added row (U126), which the read back is held to.
    content_link: int | None = None
    #: Each account playlist track no INBOX playlist holds, by playlist name (U128).
    left: tuple[tuple[str, Left], ...] = ()
    #: The vox My Tag (U127): associations written, rows whose file gave no
    #: score, why none was tagged, rows tagged that adoption's reader does not
    #: answer after the commit, and why it could not read.
    vox_written: int = 0
    vox_unscored: tuple[Path, ...] = ()
    vox_blocked: str = ""
    vox_missing: tuple[Path, ...] = ()
    vox_unread: str = ""
    #: The dyn My Tag (U157), in the same shape, with the rows that read variable.
    dyn_written: int = 0
    dyn_variable: tuple[Path, ...] = ()
    dyn_unscored: tuple[Path, ...] = ()
    dyn_blocked: str = ""
    dyn_missing: tuple[Path, ...] = ()
    dyn_unread: str = ""
    #: The :data:`ANALYZE` playlist the rows joined (U166), its display name and
    #: the memberships added; empty when no row was added.
    analyze_id: str = ""
    analyze_name: str = ""
    analyze_added: int = 0
    #: The custom playlist twins the commit wrote (U149), which the caller pairs.
    twins: tuple[Any, ...] = ()

    def names(self) -> tuple[str, ...]:
        """Every INBOX playlist the commit wrote, the batch's first when it wrote one."""
        batch = (self.playlist,) if self.playlist_id else ()
        return (*batch, *(written.name for written in self.playlists))


def _playlist_identity(one: PlaylistPlan) -> dict[str, Any]:
    """One account playlist as the digest covers it; owned and left rows only when there are any."""
    identity: dict[str, Any] = {
        "name": one.name,
        "account": one.account,
        "targets": [str(target) for target in one.targets],
    }
    if one.owned:
        identity["members"] = [member.identity() for member in one.members]
    if one.left:
        identity["left"] = [row.identity() for row in one.left]
    if one.job_id:
        identity["job"] = one.job_id
    settled = one.settled()
    if one.joined is not None and settled is not None:
        identity["joined"] = one.joined.identity(settled)
    if one.deleted:
        identity["deleted"] = True
    if one.working:
        identity["lives"] = one.working
    if one.unhomed:
        identity["unhomed"] = one.unhomed
    return identity


def identity(plan: NativePlan) -> dict[str, Any]:
    """What the digest covers: every fact the apply writes, and the library it writes to.

    Each optional key only when it applies, so a plan without it digests as
    before. NEVER THE DATABASE'S PATH (U161): two copies of one library carry
    the same device, master id and rows, and a rehearsal on one must digest as
    the other.
    """
    found: dict[str, Any] = {}
    if plan.playlists:
        found["playlists"] = [_playlist_identity(one) for one in plan.playlists]
    if plan.twins:
        found["twins"] = [one.identity() for one in plan.twins]
    if plan.unplanned_left:
        found["unplanned_left"] = [[name, row.identity()] for name, row in plan.unplanned_left]
    if plan.set_playlist is not None:
        found["set_playlist"] = set_playlist.identity(plan.set_playlist)
    favorites = {"favorites": plan.favorites.identity()} if plan.favorites is not None else {}
    filed = {"labels": label_filing.identity(plan.labels)} if plan.labels is not None else {}
    if plan.to_add():
        # THE VOX (U127) AND DYN (U157) TAGS, each row's reading and answer, so
        # an approval given before a rescore or a new cut is stale.
        found.update(
            vox={
                "cut": plan.vox_cut,
                "blocked": plan.vox_blocked,
                "rows": [[str(row.target), row.voxlevel, row.vox] for row in plan.to_add()],
            },
            dyn={
                "cut": plan.drift_cut,
                "blocked": plan.dyn_blocked,
                "rows": [
                    [str(row.target), row.drift, row.drift_verdict, row.dyn]
                    for row in plan.to_add()
                ],
            },
        )
    analyze = {"analyze": plan.analyze_playlist_id} if plan.to_add() else {}
    # THE ROWS KEPT OUT OF THE BATCH (U1121), only when there are any.
    if plan.homed:
        found["homed"] = list(plan.homed)
    # THE GAPS ITS COMMIT CLOSES (R-2585), only when there are any.
    if plan.gaps:
        found["gaps"] = [list(one) for one in plan.gaps]
    if plan.filing_unread:
        found["filing unread"] = list(plan.filing_unread)
    filing = (
        {"filing": [one.identity() for one in plan.filing]} if plan.filing is not None else {}
    )
    return {
        **found,
        **favorites,
        **filed,
        **analyze,
        **filing,
        "kind": "land-native",
        "tree": plan.tree_id,
        "root": plan.root_id,
        "playlist": plan.playlist,
        "batch_playlist": plan.batch_playlist_id,
        "set_job": plan.set_job_id,
        "inbox_leftovers": list(plan.inbox_leftovers),
        "inbox_found_by_name": plan.inbox_found_by_name,
        "device": plan.device_id,
        "master_db_id": plan.master_db_id,
        "rows": [
            {
                "from": str(row.source),
                "to": str(row.target),
                "action": row.action,
                "content_id": row.content_id,
                "columns": row.columns(),
            }
            for row in plan.rows
        ],
        "left_empty": list(LEFT_EMPTY),
        # THE COUNTS AS WELL AS THE VALUE, since the screen shows both (U126).
        "content_link": (
            {"value": plan.link.value, "carriers": plan.link.carriers, "rows": plan.link.rows}
            if plan.link is not None
            else None
        ),
    }


def _restamp(content: Any, row: RowPlan, plan: NativePlan) -> None:
    """Put the planned path and device, the file id, the link and rekordbox's defaults on the row the binding made.

    ON THE OBJECT BEFORE THE GUARD'S FLUSH, so the guard judges the row as it
    will be stored; rekordbox will not load a row to a deck without each.
    """
    # TEXT, AS STORED (U153): a flush cannot order rows mixing int and text IDs.
    content.ID = str(content.ID)
    if str(content.FolderPath) != row.folder_path:
        content.FolderPath = row.folder_path
    if str(content.DeviceID) != plan.device_id:
        content.DeviceID = plan.device_id
    if str(content.MasterDBID) != plan.master_db_id:
        content.MasterDBID = plan.master_db_id
    # THE LANDED FILE'S INODE, read now (U115), never the binding's random id.
    setattr(content, rb_writer.FILE_ID_COLUMN, file_id_of(row.target))
    # THE LIBRARY'S CONTENTLINK, AS PLANNED (U126), never the menu counter.
    setattr(content, rb_writer.CONTENT_LINK_COLUMN, row.content_link)
    # REKORDBOX'S OWN DEFAULTS where the binding left NULL (R-923).
    for column, value in rb_writer.CONTENT_ROW_DEFAULTS.items():
        if getattr(content, column, None) is None:
            setattr(content, column, value)


def file_id_of(path: Path) -> int:
    """The value rekordbox writes to ``rb_file_id`` for a file it imports: its inode (U115)."""
    return os.stat(path).st_ino


def assert_names_still_free(db: Any, plan: NativePlan) -> None:
    """Refuse an account playlist name, or a batch's chosen free, INBOX came to hold after the plan chose it.

    A PLAYLIST JOINED CARRIES ITS NAME ALREADY (U1217), so only a new one's and
    the one a joined playlist is renamed to are asked.

    Asked before the first move, so a refusal leaves the files in staging, and
    again before the first row, for whatever took a name in between. A batch
    playlist named past every INBOX name (U1162) is found by that name at the
    write, so one another landing made since would take this batch's tracks.
    """
    if plan.makes_batch() and plan.playlist in {
        one.name for one in plan.playlists if one.in_inbox
    }:
        # ONE NAME PER PLAYLIST THIS PLAN MAKES (U1162): two of one name would be
        # one playlist to every reader that finds a batch by its name.
        raise refuse(
            "internal-error",
            f"this landing planned the batch playlist and an account playlist both as "
            f"{plan.playlist!r}, so nothing was written",
            remedy=Remedy.REPORT_DEFECT,
            origin=_ORIGIN,
            detail={"name": plan.playlist, "root": plan.root_id},
        )
    if not plan.playlists and not plan.playlist_named_free:
        return
    held = set(native_plan.inbox_held(db, plan.root_id))
    named = [
        one.name for one in plan.playlists
        if one.in_inbox and (one.joined is None or one.name != one.joined.was)
    ]
    if plan.playlist_named_free:
        named.append(plan.playlist)
    clash = sorted(name for name in named if name in held)
    if clash:
        raise refuse(
            "decision-stale",
            f"the intake folder holds {', '.join(repr(name) for name in clash)} since "
            f"this landing chose those names, so nothing was written; run the landing "
            f"again and it takes the next free name",
            origin=_ORIGIN,
            detail={"names": clash, "root": plan.root_id},
        )


def assert_rows_gridless(landed: NativeLanded) -> None:
    """Refuse when a row read back after the commit carries an analysis value.

    The guard holds this before the commit, so reaching here is the guard's
    defect; it is read anyway, because the record promises what the rows hold.
    """
    carried = [
        f"{row.content_id}: {name} = {value!r}"
        for row in landed.added
        for name, value in row.empty.items()
        if value not in rb_writer.EMPTY_ON_CREATE
    ]
    if carried:
        raise refuse(
            "whitelist-violation",
            "a landed row carries an analysis value after the commit, which the "
            "guard should have refused before it: " + "; ".join(carried),
            remedy=Remedy.REPORT_DEFECT,
            origin=_ORIGIN,
            detail={"carried": carried},
        )


def assert_rows_identified(landed: NativeLanded) -> None:
    """Refuse when a landed row's file id or link read back is not what it was given.

    The restamp sets them before the commit, so reaching here means a column
    was dropped on the way to the table and rekordbox will not load the row.
    The write is durable, so the refusal names the session that undoes it.
    """
    wrong = [
        f"{row.content_id}: {rb_writer.FILE_ID_COLUMN} = {row.file_id!r}, "
        f"the file's inode is {file_id_of(row.target)}"
        for row in landed.added
        if str(row.file_id) != str(file_id_of(row.target))
    ]
    # NO SKIP: a row added with no value planned is as wrong as one that did not take.
    wrong += [
        f"{row.content_id}: {rb_writer.CONTENT_LINK_COLUMN} = {row.content_link!r}, "
        f"the library's is {landed.content_link!r}"
        for row in landed.added
        if landed.content_link is None or row.content_link != landed.content_link
    ]
    # THE WORDS AND THE YEAR (U163): a link to a tombstone reads as missing.
    wrong += [
        f"{row.content_id}: {column} reads {row.words.get(column)!r}, the file's is {want!r}"
        for row in landed.added
        for column, want in row.planned.items()
        if row.words.get(column) != want
    ]
    if wrong:
        raise refuse(
            "internal-error",
            "a landed row does not carry the file id, link or words it was given "
            "after the commit, so rekordbox will not load it to a deck or will "
            "show it without them: " + "; ".join(wrong),
            remedy=Remedy.REPORT_DEFECT,
            steps=(f"the write is durable; restore session {landed.session_id} to undo it",),
            origin=_ORIGIN,
            detail={"wrong": wrong, "session": landed.session_id},
        )


def apply_rows(
    cfg: config.Config, db: Any, plan: NativePlan, *, analysis_roots: Iterable[Path | str]
) -> NativeLanded:
    """Write the plan: the rows, the playlist under the root, the memberships.

    THE SESSION SPINE IS CALLED, NOT REBUILT: the gates, a capture, the
    analysis watch, the commit witness and the guarded commit, whose
    ``creations`` admits the content rows (R-760). ALL OR NOTHING IN THE
    DATABASE: every write is pending on one handle until one commit.
    """
    watched = _assert_unchanged(cfg, db, plan, analysis_roots)
    # A BASELINE THE LANDING COULD NOT RECORD INTO REFUSES BEFORE ANY WRITE (U1026).
    row_baseline.assert_readable(cfg)
    added_ids: list[tuple[RowPlan, str]] = []
    present: list[RowPlan] = list(plan.present())
    memberships = vox_written = dyn_written = analyze_added = 0
    analyze_id = playlist_id = ""
    with (
        session.assert_gates(
            cfg, workflow=WORKFLOW, analysis_roots=watched, keep=session.Keep.RECORD
        ) as gates,
        rb_writer.commit_witness(db) as witness,
    ):
        record, capture = trees.attached_capture(gates, cfg, db)

        anchor = db.get_playlist(ID=plan.root_id)
        if anchor is None:
            raise tree_registry.RegistrySkew(
                f"the adopted intake root {plan.root_id!r} was reported present and "
                f"could not be read back, so the batch playlist has nothing to hang "
                f"from and would be created beside the tree instead",
                tree_id=plan.tree_id,
                root_id=plan.root_id,
            )
        # EVERY PLAYLIST ROW BEFORE THIS LANDING (R-1037), so its record names
        # only the playlists it MADE, which no rollback to before it can hold.
        playlists_before = frozenset(str(row.ID) for row in db.get_playlist())
        written: list[WrittenPlaylist] = []
        landed_for: list[tuple[PlaylistPlan, list[str]]] = []
        left: list[tuple[str, Left]] = [
            *plan.unplanned_left,
            *((one.name, row) for one in plan.playlists for row in one.left),
        ]
        placed: placement.Placed | None = None
        set_written: set_playlist.Written | None = None
        labels_written: label_filing.Written | None = None
        twins_written: tuple[Any, ...] = ()
        by_target: dict[str, str] = {}
        failed: BaseException | None = None
        try:
            # BEFORE THE FIRST ROW: an account playlist is created, so a name
            # taken since would show twice.
            assert_names_still_free(db, plan)
            inbox_join.recheck(
                db, [one.joined for one in plan.playlists if one.joined is not None]
            )
            if plan.twins:
                from cratekit.sync import twins as twin_mod

                twin_mod.recheck_landing(db, plan.twins)
            to_add = plan.to_add()
            # THE ONE QUESTION ASKED AGAIN, before the first row so the read
            # flushes nothing: a row that appeared since is present, not doubled.
            taken = native_plan.content_ids_for(db, cfg, [row.target for row in to_add])
            # THE WORDS ARE ASKED AGAIN (U163), so a lookup row made or retired
            # since the approval refuses rather than linking what nobody approved.
            _assert_words_unmoved(db, [row for row in to_add if str(row.target) not in taken])
            mints = _Mints(db)
            for row in to_add:
                held = taken.get(str(row.target))
                if held is not None:
                    present.append(replace(row, action=PRESENT, content_id=held))
                    continue
                content = db.add_content(row.target, Title=row.title)
                _restamp(content, row, plan)
                mints.link(content, row)
                added_ids.append((row, str(content.ID)))
            # THE VOX (U127) AND DYN (U157) MY TAGS, in the same commit, on the
            # rows this landing made that the plan tagged; additive.
            vox_written = _tag_vox(db, added_ids)
            dyn_written = _tag_dyn(db, added_ids)
            # Every file the plan named, new row or already there.
            by_target = {str(row.target): content_id for row, content_id in added_ids}
            by_target.update({str(row.target): row.content_id for row in present if row.content_id})
            claimed = {str(target) for one in plan.playlists for target in one.targets}
            # IN THE ACCOUNT PLAYLIST'S ORDER (U128). A member whose file made
            # no row is left, and named, rather than silently absent.
            accounts = []
            for one in plan.playlists:
                ids: list[str] = []
                for member in one.members:
                    held = (
                        member.content_id
                        if member.target is None
                        else by_target.get(str(member.target), "")
                    )
                    if held:
                        ids.append(held)
                    elif member.member is not None:
                        left.append((one.name, member.member.left(NOT_LANDED)))
                if ids:
                    accounts.append((one, ids))
            ordered = _batch_order(plan, by_target, claimed)
            # THE BATCH PLAYLIST HOLDS WHAT NO ACCOUNT PLAYLIST CLAIMED AND NO
            # HOME TOOK (U1121), and is not written when that is nothing; a
            # set's is, as before (U135).
            if ordered or (plan.set_playlist is not None and not accounts):
                playlist = _batch_playlist_row(db, plan, anchor)
                memberships = len(rb_writer.add_memberships(db, playlist, ordered))
                playlist_id = str(playlist.ID)
            for one, ids in accounts:
                if not one.in_inbox:
                    landed_for.append((one, ids))
                    continue
                if one.joined is not None:
                    # THE PLAYLIST IT HAS (U1217), added to and never taken from.
                    # A row left off goes to the twin below and not here.
                    off = set(one.joined.off)
                    settled = inbox_join.write(
                        db, one.joined, one.name, [key for key in ids if key not in off], root=anchor
                    )
                    memberships += len(settled.adds)
                    if settled.writes:
                        written.append(
                            WrittenPlaylist(
                                settled.name, one.joined.playlist_id, one.account,
                                len(settled.after), one.job_id, settled, one.joined.given,
                            )
                        )
                    continue
                created = db.create_playlist(one.name, parent=anchor)
                count = len(rb_writer.add_memberships(db, created, ids))
                memberships += count
                written.append(
                    WrittenPlaylist(one.name, str(created.ID), one.account, count, one.job_id)
                )
            # EACH ACCOUNT PLAYLIST'S TWIN (U149), the copy that stays when the
            # INBOX one rotates out.
            if plan.twins:
                twins_written = twin_mod.write_landing(
                    db, plan.twins, {one.account: ids for one, ids in accounts}
                )
            # EVERY ROW THIS LANDING MADE JOINS ANALYZE (U166); a row already
            # held is not added, since rekordbox has had it.
            if added_ids:
                analyze = _analyze_row(db, plan, anchor)
                analyze_id = str(analyze.ID)
                analyze_added = len(
                    rb_writer.add_memberships(
                        db, analyze, [content_id for _row, content_id in added_ids]
                    )
                )
            # INBOX NEWEST FIRST (U1119), once every INBOX playlist this landing
            # makes or finds is there, in this transaction, confined to positions.
            put_inbox_in_order(
                db, plan, anchor,
                _raised_now(plan, written, inbox_join.local_moment(record.started)),
            )
            # THE HEARTS (U120): into All Favorites and each one's month, a row
            # present as much as one added, and the owned hearts (U146).
            if plan.favorites is not None and (plan.favorites.items or plan.favorites.owned):
                pairs: list[tuple[str, str | None]] = [
                    (by_target[str(item.target)], item.month)
                    for item in plan.favorites.items
                    if str(item.target) in by_target
                ]
                # AND PINK (U153) on each new row and each uncoloured owned heart.
                to_colour = [content_id for content_id, _month in pairs]
                pairs.extend((one.content_id, one.month) for one in plan.favorites.owned)
                to_colour.extend(plan.favorites.colour)
                from cratekit.favorites import placement  # noqa: PLC0415 - favorites is toggleable
                placed = placement.place(
                    db, plan.favorites.home(), pairs, pink=plan.favorites.pink,
                    to_colour=to_colour, held=plan.favorites.held,
                    colour_skipped=plan.favorites.colour_skipped,
                )
            # THE SET'S PERMANENT PLAYLIST (U121) and THE LABEL FILING (U156),
            # by target; a member whose file made no row is left and named.
            if plan.set_playlist is not None:
                set_written = set_playlist.write_members(db, plan.set_playlist, by_target=by_target)
            if plan.labels is not None:
                labels_written = label_filing.write(db, plan.labels, by_target=by_target)
            # THE LOOKUP TABLES ONLY WHEN A WORD WAS MINTED (U163).
            rb_writer.commit_guarded(
                db, creations=(rb_writer.CONTENT_TABLE, *mints.tables())
            )
        except BaseException as exc:
            trees.rollback_quietly(db)
            if not witness.landed:
                raise
            # THE COMMIT LANDED BEFORE THE FAILURE, so it is recorded, then raised.
            failed = exc
        _record_landing_commit(
            record,
            plan,
            len(added_ids),
            memberships + analyze_added,
            cfg,
            landed=_landed_rows(
                db, plan, added_ids,
                _proof_playlists(
                    playlist_id, written, twins_written, placed, labels_written,
                    before=playlists_before,
                ),
                before=playlists_before,
            ),
            playlist_id=playlist_id, written=written, placed=placed, set_written=set_written,
            vox_written=vox_written, dyn_written=dyn_written, labels_written=labels_written,
            twins_written=twins_written,
            homed=_homed_rows(plan, by_target),
            made=[content_id for _row, content_id in added_ids], landed_for=landed_for,
        )
        if failed is not None:
            raise failed
        convergence.record_fingerprint(cfg, db)
        # EVERY ROW MADE, with the vocal tags it was given, none or ``vox``, and
        # its genre, so a hand change before the first run that reads it is told (U1026).
        made = [content_id for _row, content_id in added_ids]
        metadata_cli.record_vocals(cfg, db, made)
        row_baseline.record_genres(cfg, db, made)
        if set_written is not None and set_written.playlist_id:
            set_written = replace(
                set_written, read_back=set_playlist.read_back(db, set_written.playlist_id)
            )
        if labels_written is not None:
            labels_written = label_filing.read_back(db, labels_written)

        landed = []
        # ONLY WHEN A TAG WAS PLANNED: a new row carries no tag it was not given.
        voxed, vox_unread = (
            _vox_read_back(db) if any(row.vox for row, _ in added_ids) else (frozenset(), "")
        )
        dyned, dyn_unread = (
            _dyn_read_back(db) if any(row.dyn for row, _ in added_ids) else (frozenset(), "")
        )
        for row, content_id in added_ids:
            values, title, folder_path, file_id, link = _read_back(db, content_id)
            landed.append(
                AddedRow(
                    target=row.target, content_id=content_id, title=title,
                    folder_path=folder_path, empty=values, file_id=file_id, content_link=link,
                    vox=content_id in voxed,
                    dyn=content_id in dyned,
                    words=_words_back(db, content_id), planned=row.words(),
                )
            )
        session_id = record.session_id

    unscored = {row.target for row in plan.vox_unscored()}

    def targets(keep: Any) -> tuple[Path, ...]:
        return tuple(row.target for row, content_id in added_ids if keep(row, content_id))

    return NativeLanded(
        tree_id=plan.tree_id, playlist=plan.playlist, playlist_id=playlist_id,
        added=tuple(landed), present=tuple(present), memberships_added=memberships,
        session_id=session_id, playlists=tuple(written), favorites=placed,
        set_playlist=set_written, labels=labels_written,
        content_link=plan.link.value if plan.link is not None else None,
        left=tuple(left),
        vox_written=vox_written,
        vox_unscored=targets(lambda row, _id: row.target in unscored),
        vox_blocked=plan.vox_blocked if added_ids else "",
        vox_missing=tuple(
            row.target for row, content_id in added_ids if row.vox and content_id not in voxed
        ),
        vox_unread=vox_unread,
        dyn_written=dyn_written,
        dyn_variable=targets(lambda row, _id: row.drift_verdict == drift.VARIABLE),
        dyn_unscored=targets(lambda row, _id: row.drift_verdict == drift.UNSCORED),
        dyn_blocked=plan.dyn_blocked if added_ids else "",
        dyn_missing=targets(lambda row, content_id: row.dyn and content_id not in dyned),
        dyn_unread=dyn_unread,
        analyze_id=analyze_id,
        analyze_name=f"{plan.root_name} / {ANALYZE}" if analyze_id else "",
        analyze_added=analyze_added,
        twins=twins_written,
    )


def _record_landing_commit(
    record: session.SessionRecord, plan: NativePlan, rows: int, memberships: int,
    cfg: config.Config, *, playlist_id: str, landed: Mapping[str, Any] | None = None,
    written: Sequence[WrittenPlaylist] = (), placed: placement.Placed | None = None,
    set_written: set_playlist.Written | None = None, vox_written: int = 0, dyn_written: int = 0,
    labels_written: label_filing.Written | None = None, twins_written: Sequence[Any] = (),
    homed: Sequence[str] = (), made: Collection[str] = (),
    landed_for: Sequence[tuple[PlaylistPlan, Sequence[str]]] = (),
) -> None:
    """Record the commit on the session, once anything landed.

    TWO COUNTS UNDER TWO NAMES: the memberships under the intake tree, which
    ``restore list`` and ``tree cutover`` read, and the rows under the content
    table, since a restore that discards them discards tracks.
    """
    hearts = placed.added if placed is not None else 0
    coloured = len(placed.coloured) if placed is not None else 0
    if (
        rows <= 0
        and memberships <= 0
        and hearts <= 0
        and coloured <= 0
        and not any(one.settled is not None for one in written)
        and not (set_written and set_written.playlist_id)
        and not (labels_written and labels_written.changed())
        # A TWIN MADE WHERE NO INBOX PLAYLIST WAS (U1239) is a commit of its own.
        and not twins_written
    ):
        return
    # THE BATCH PLAYLIST BY ID AND NAME (U111), so ``inbox rotate`` ages it
    # from the day it landed.
    if playlist_id:
        kept = {"id": playlist_id, "name": plan.playlist}
        if plan.set_job_id:
            kept[INBOX_JOB_KEY] = plan.set_job_id
        record.detail[BATCH_PLAYLIST_KEY] = kept
    elif plan.set_playlist is None:
        # NO BATCH, AND WHY (U1121), so a reader of the record is not left to guess.
        record.detail[NO_BATCH_KEY] = {"name": plan.playlist, "why": NO_BATCH_WHY}
    # THE ROWS KEPT OUT OF IT (U1121), which ``analyze check --pass`` reads.
    if homed:
        record.detail[HOMED_KEY] = list(homed)
    # THE BATCH AND ITS FILED FOLDER (U164), so the name stays taken.
    if plan.folder is not None and plan.batch:
        record.detail[FILED_BATCH_KEY] = {"batch": plan.batch, "folder": str(plan.folder)}
    # EVERY ROW IT MADE (R-1037), so the deletion pass offers a landed row's
    # file once rekordbox has deleted the row outright.
    if landed is not None:
        record.detail[LANDED_ROWS_KEY] = dict(landed)
    # THE PASS (R-777), what ``sync mark --pass`` reads as proof it landed.
    if plan.pass_name:
        record.detail[PASS_KEY] = plan.pass_name
    # EACH ACCOUNT PLAYLIST BY ID (U113), aged from this record and never by
    # its name, whose date (U175) is a label.
    if written:
        # A JOB NAMED OUTRIGHT IS RECORDED BESIDE THE ACCOUNT (U1171), the pass
        # left empty, so a refill and a rerun of the jobs find the playlist.
        record.detail[INBOX_PLAYLISTS_KEY] = [
            {
                "id": one.playlist_id,
                "name": one.name,
                ingest.INBOX_ACCOUNT_KEY: one.account,
                ingest.INBOX_PASS_KEY: plan.pass_name or "",
                **({INBOX_JOB_KEY: one.job_id} if one.job_id else {}),
                **_joined_entry(one, made),
            }
            for one in written
        ]
    # EACH PLAYLIST A PERSON DELETED (U1217) OR THAT LIVES IN A WORKING FOLDER
    # (U1239), with the rows it lists, which no INBOX playlist holds, so
    # ``analyze check --pass`` and ``sync pair`` read them here.
    outside = [(one, _outside_entry(one, ids, made)) for one, ids in landed_for]
    for key, working in ((inbox_join.DELETED_KEY, False), (inbox_join.WORKING_KEY, True)):
        entries = [entry for one, entry in outside if bool(one.working) is working]
        if entries:
            record.detail[key] = entries
    # EACH LABEL ROW'S PROVIDER TRACK (U150), so the account mirror fills this
    # batch's INBOX playlist from its own tracks.
    if labels_written is not None and labels_written.provider:
        record.detail[label_filing.PROVIDER_KEY] = dict(labels_written.provider)
    # THE HEARTS UNDER THEIR OWN KEY (U120): the Favorites folder is nobody's
    # registered tree, so a restore sees them apart from the memberships.
    from cratekit.favorites import placement  # noqa: PLC0415 - favorites is toggleable
    if placed is not None and (hearts > 0 or coloured > 0):
        record.detail[placement.PLACED_KEY] = placed.to_json()
    changes = []
    # A JOINED PLAYLIST PUT IN ORDER, RENAMED OR BROUGHT BACK is an update (U1217).
    updated = sum(one.settled.updates for one in written if one.settled is not None)
    if memberships > 0 or updated > 0:
        changes.append(
            session.TreeChange(tree=plan.tree_id, created=memberships, updated=updated)
        )
    if rows > 0:
        changes.append(session.TreeChange(tree=rb_writer.CONTENT_TABLE, created=rows))
    # ONLY A TREE THAT CHANGED IS RECORDED COMMITTED, or a restore and a revert
    # would read a change the intake tree never had.
    if changes:
        session.record_commit(record, plan.tree_id, session.ChangeSummary(tuple(changes)), cfg)
    # Each of the rest is counted under its own key, apart from the batch.
    if hearts > 0 or coloured > 0:
        _record_count(record, placement.RECORD_KEY, cfg, created=hearts, updated=coloured)
    if set_written is not None and plan.set_playlist is not None:
        set_playlist.record_commit(record, set_written, plan.set_playlist, cfg)
    if labels_written is not None:
        label_filing.record_commit(record, labels_written, cfg)
    if twins_written:
        from cratekit.sync import twins as twin_mod

        record.detail[twin_mod.RECORD_KEY] = [
            {"id": one.playlist_id, "name": one.name, ingest.INBOX_ACCOUNT_KEY: one.account_id}
            for one in twins_written
        ]
        created = len(twins_written) + sum(one.tracks for one in twins_written)
        _record_count(record, twin_mod.RECORD_KEY, cfg, created=created)
    if vox_written > 0:
        _record_count(record, metadata_cli.CHANGE_KEY, cfg, created=vox_written)
    if dyn_written > 0:
        session.record_commit(
            record,
            DYN_CHANGE_KEY,
            session.ChangeSummary((session.TreeChange(tree=DYN_CHANGE_KEY, created=dyn_written),)),
            cfg,
        )


def _joined_entry(one: WrittenPlaylist, made: Collection[str]) -> dict[str, Any]:
    """What a joined playlist's entry says beside its identifier (U1217): the rows this landing added.

    ``owned`` names those of ``added`` the library held already, which joined
    the playlist and are not the landing's to take out of the collection, and
    ``given`` the last name Cratekit gave a playlist a person has renamed since.
    """
    if one.settled is None:
        return {}
    owned = [key for key in one.settled.adds if key not in made]
    return {
        inbox_join.JOINED_KEY: True,
        inbox_join.ADDED_KEY: list(one.settled.adds),
        **({inbox_join.OWNED_KEY: owned} if owned else {}),
        **({inbox_join.GIVEN_KEY: one.given} if one.given != one.name else {}),
    }


def _outside_entry(one: PlaylistPlan, ids: Sequence[str], made: Collection[str]) -> dict[str, Any]:
    """An account playlist with no INBOX playlist: the rows this landing made for it, and, for one
    in a working folder, those the library held and where it lives."""
    rows = list(dict.fromkeys(ids))
    owned = [key for key in rows if key not in made] if one.working else []
    return {
        ingest.INBOX_ACCOUNT_KEY: one.account, "name": one.account_name,
        inbox_join.ADDED_KEY: [key for key in rows if key in made],
        **({inbox_join.OWNED_KEY: owned} if owned else {}),
        **({inbox_join.LIVES_KEY: one.working} if one.working else {}),
    }


def _raised_now(
    plan: NativePlan, written: Sequence[WrittenPlaylist], began: datetime | None
) -> dict[str, datetime]:
    """When each INBOX playlist last gained a landing's tracks, this landing's among them (U1217).

    THIS SESSION'S OWN START, which its record says, so the next rotation reads
    the order this landing leaves.
    """
    found = dict(plan.raised)
    if began is not None:
        found.update(
            {
                one.playlist_id: began for one in written
                if one.settled is not None and one.settled.adds
            }
        )
    return found


def _record_count(
    record: session.SessionRecord, key: str, cfg: config.Config, *, created: int, updated: int = 0
) -> None:
    """Record a commit of ``created`` and ``updated`` under ``key``, its own tree."""
    change = session.TreeChange(tree=key, created=created, updated=updated)
    session.record_commit(record, key, session.ChangeSummary((change,)), cfg)


# ---------------------------------------------------------------------------
# The apply's steps, and the read back after its commit
# ---------------------------------------------------------------------------


def _read_back(db: Any, content_id: str) -> tuple[dict[str, Any], str, str, str, int | None]:
    """The analysis columns, title, path, file id and link of one row, from SQL after the commit."""
    from sqlalchemy import text

    selected = ", ".join(LEFT_EMPTY)
    row = db.session.execute(
        text(
            f"SELECT Title, FolderPath, {rb_writer.FILE_ID_COLUMN}, "
            f"{rb_writer.CONTENT_LINK_COLUMN}, {selected} "
            f"FROM djmdContent WHERE ID = :id"
        ),
        {"id": content_id},
    ).first()
    if row is None:
        raise refuse(
            "internal-error",
            f"the content row {content_id!r} was committed and could not be read "
            f"back, so the landing cannot say what it holds",
            remedy=Remedy.REPORT_DEFECT,
            origin=_ORIGIN,
            detail={"content_id": content_id},
        )
    values = dict(zip(LEFT_EMPTY, row[4:]))
    return (
        values, str(row[0] or ""), str(row[1] or ""), str(row[2] or ""),
        None if row[3] is None else int(row[3]),
    )


def _words_back(db: Any, content_id: str) -> dict[str, Any]:
    """One row's artist, album, album artist, genre and year, from SQL after the commit (U163).

    THROUGH ACTIVE LOOKUP ROWS ONLY, so a row linked to a tombstone reads as
    carrying no word, which is what rekordbox shows for it.
    """
    from sqlalchemy import text

    active = f"{rb_writer.SOFT_DELETE_COLUMN} = 0"
    row = db.session.execute(
        text(
            f"SELECT a.Name, al.Name, aa.Name, g.Name, c.{YEAR_COLUMN} "
            f"FROM {rb_writer.CONTENT_TABLE} c "
            f"LEFT JOIN {rb_writer.ARTIST_TABLE} a ON a.ID = c.{ARTIST_COLUMN} AND a.{active} "
            f"LEFT JOIN {rb_writer.ALBUM_TABLE} al ON al.ID = c.{ALBUM_COLUMN} AND al.{active} "
            f"LEFT JOIN {rb_writer.ARTIST_TABLE} aa ON aa.ID = al.{ALBUM_ARTIST} AND aa.{active} "
            f"LEFT JOIN {rb_writer.GENRE_TABLE} g ON g.ID = c.{GENRE_COLUMN} AND g.{active} "
            f"WHERE c.ID = :id"
        ),
        {"id": content_id},
    ).first()
    if row is None:
        return {}
    names = (ARTIST_COLUMN, ALBUM_COLUMN, ALBUM_ARTIST, GENRE_COLUMN)
    return {
        **{column: str(value or "") for column, value in zip(names, row)},
        YEAR_COLUMN: int(row[4]) if row[4] else None,
    }


def _resolved_now(resolver: native_plan._Resolver, word: Word) -> Word | None:
    """``word`` resolved again on the apply's handle, by the plan's own rule."""
    if word.table == rb_writer.ALBUM_TABLE:
        artist = (
            resolver.word(rb_writer.ARTIST_TABLE, word.album_artist.name)
            if word.album_artist is not None
            else None
        )
        return resolver.album(word.name, artist)
    return resolver.word(word.table, word.name)


def _rows_of(word: Word | None) -> tuple[str, str]:
    """The rows a word takes, its own and an album's artist, empty for a mint."""
    if word is None:
        return ("", "")
    artist = word.album_artist.row_id if word.album_artist is not None else ""
    return (word.row_id, artist)


def _assert_words_unmoved(db: Any, rows: Sequence[RowPlan]) -> None:
    """Refuse when a word resolves to another row now than the plan found (U163).

    The plan is what was approved and is not rebuilt: a lookup row minted,
    retired or renamed since changes what the screen showed.
    """
    resolver = native_plan._Resolver(db)
    moved = []
    for row in rows:
        for word in (row.artist, row.album, row.genre):
            if word is None:
                continue
            now = _resolved_now(resolver, word)
            if _rows_of(now) != _rows_of(word):
                moved.append(
                    f"{row.target.name}: {word.table} {word.name!r} was "
                    f"{word.row_id or MINTED} and is {(now.row_id if now else '') or MINTED}"
                )
    if moved:
        raise refuse(
            "decision-stale",
            "a word a row would carry resolves to another lookup row than the plan "
            "found, so nothing was written; plan the landing again: " + "; ".join(moved),
            origin=_ORIGIN,
            detail={"moved": moved},
        )


class _Mints:
    """The lookup rows one commit mints, each once per word, and the links to them (U163).

    BY HAND, NOT THROUGH ``add_artist`` AND KIN, which refuse a name even a
    tombstone holds. MINTED AND LINKED IN ONE COMMIT, because rekordbox
    garbage collects a lookup row nothing references (A4).
    """

    def __init__(self, db: Any) -> None:
        self._db = db
        self._made: dict[tuple[str, str, str], str] = {}

    def tables(self) -> tuple[str, ...]:
        """The lookup tables this commit minted a row in, to name in ``creations``."""
        return tuple(sorted({table for table, _name, _artist in self._made}))

    def link(self, content: Any, row: RowPlan) -> None:
        """Link the content row to each of its words' rows, minting a word's once, and write its year."""
        for column, word in row.linked():
            if word is not None:
                setattr(content, column, self.id_of(word))
        if row.year is not None:
            setattr(content, YEAR_COLUMN, row.year)

    def id_of(self, word: Word) -> str:
        """The row ``word`` links: the plan's active row, or the one this commit minted for it."""
        if word.row_id:
            return word.row_id
        key = word.key()
        if key not in self._made:
            self._made[key] = self._mint(word)
        return self._made[key]

    def _mint(self, word: Word) -> str:
        from uuid import uuid4

        kind = native_plan._lookup_class(word.table)
        # TEXT, AS THE STORED ROWS ARE (U153): the binding mints an int.
        columns: dict[str, Any] = {
            "ID": str(self._db.generate_unused_id(kind)),
            "Name": word.name,
            "UUID": str(uuid4()),
        }
        if word.table != rb_writer.GENRE_TABLE:
            columns["SearchStr"] = word.search
        if word.table == rb_writer.ALBUM_TABLE:
            columns[ALBUM_ARTIST] = (
                self.id_of(word.album_artist) if word.album_artist is not None else None
            )
        made = kind.create(**columns)
        self._db.add(made)
        # FLUSHED AT ONCE, so the next mint's unused id is drawn against this one.
        self._db.flush()
        return str(made.ID)


def _tag_vox(db: Any, added: Sequence[tuple[RowPlan, str]]) -> int:
    """Give each added row the plan tagged the vox My Tag (U127). Answers how many were written."""
    content_ids = [content_id for row, content_id in added if row.vox]
    return _tag(db, content_ids, metadata_cli.CATEGORY, metadata_cli.VALUE_VOX)


def _tag_dyn(db: Any, added: Sequence[tuple[RowPlan, str]]) -> int:
    """Give each added row the plan tagged the dyn My Tag (U157). Answers how many were written."""
    return _tag(db, [content_id for row, content_id in added if row.dyn], DYN_CATEGORY, DYN_VALUE)


def _tag(db: Any, content_ids: Sequence[str], category: str, name: str) -> int:
    """Give each row the My Tag ``name`` under ``category``, pending on the landing's handle.

    THE VOCALS VERB'S OWN WRITER, so the category and value are found or made
    as ``metadata mytags-vocals`` makes them and an association there is kept.
    """
    if not content_ids:
        return 0
    value = rb_writer.ensure_my_tag_value(db, category, name)
    return sum(1 for content_id in content_ids if rb_writer.add_my_tag(db, value, content_id))


def _dyn_read_back(db: Any) -> tuple[frozenset[str], str]:
    """Every row carrying the dyn My Tag as the check reads it, after the commit (U157).

    A refusal is the answer's reason, not a failure: the commit has landed.
    """
    try:
        return native_plan.dyn_marked(db), ""
    except CratekitError as exc:
        return frozenset(), exc.cause.message


def _vox_read_back(db: Any) -> tuple[frozenset[str], str]:
    """Every row carrying the vox My Tag as adoption reads it, after the commit (U127).

    ADOPTION'S OWN READER, since the promise is that the next ``adopt apply``
    files the row. A refusal is the answer's reason: the commit has landed.
    """
    try:
        tagged = adopt_placements.vox_tagged(db)
    except CratekitError as exc:
        return frozenset(), exc.cause.message
    return tagged or frozenset(), ""


def _batch_playlist_row(db: Any, plan: NativePlan, anchor: Any) -> Any:
    """The INBOX playlist the batch members go in: the recorded one, else found or made.

    THE RECORDED PLAYLIST of a set landing (U135) is checked live again. A
    removed playlist is never found: rekordbox soft deletes one a person
    removes, and memberships written into it are seen by nobody.
    """
    if plan.batch_playlist_id:
        row = db.get_playlist(ID=plan.batch_playlist_id)
        if row is None or rb_writer.is_folder(row) or rb_writer.node_removed(row):
            raise refuse(
                "decision-stale",
                f"the INBOX playlist {plan.playlist!r} (row {plan.batch_playlist_id}) "
                f"the plan adds to is not live any more, so nothing was written",
                origin=_ORIGIN,
                detail={"playlist": plan.batch_playlist_id, "name": plan.playlist},
            )
        return row
    found = batch_playlist_named(db, plan, str(anchor.ID))
    return found if found is not None else db.create_playlist(plan.playlist, parent=anchor)


def batch_playlist_named(db: Any, plan: NativePlan, parent_id: str) -> Any | None:
    """The live INBOX playlist of the batch's name directly under ``parent_id``, or None.

    THE ONE FIND, for the write and the plan's reading of the gaps its commit
    closes (R-2585), so the two never name different playlists.
    """
    for row in list(db.get_playlist(Name=plan.playlist)):
        if rb_writer.is_folder(row) or rb_writer.node_removed(row):
            continue
        if str(getattr(row, "ParentID", "") or "") == str(parent_id):
            return row
    return None


def inbox_children(
    db: Any, root_id: str, old_display: str | None, *,
    raised: Mapping[str, datetime] | None = None,
) -> list[tuple[Any, Any]]:
    """Every live child of INBOX, each with the order's reading of it, ``(row, child)``."""
    rows = [row for row in list(db.get_playlist(ParentID=str(root_id))) if not rb_writer.node_removed(row)]
    return [
        (row, inbox_order.child(row, last=old_display, bottom=ANALYZE, raised=raised)) for row in rows
    ]


def put_inbox_in_order(
    db: Any, plan: Any, anchor: Any, raised: Mapping[str, datetime] | None = None
) -> tuple[str, ...]:
    """Renumber INBOX's live children newest first, then Archive, then Analyze (U1119, U1248).

    THE ONE STEP a landing's plan and a split's (U1248) are both put in order by.
    Answers the rows it wrote a position on. The writer proves the change is
    positions alone from SQL before it returns. A row already there that moves
    is a change to the rehearsal rule, which the plan names in ``inbox_moves``,
    so a landing that moves one is rehearsed and its handle is not marked
    adds only; one the plan did not name is refused by the mark.
    """
    found = inbox_children(db, str(anchor.ID), plan.old_display, raised=raised)
    order = inbox_order.target([one for _row, one in found])
    by_id = {str(row.ID): row for row, _one in found}
    return tuple(rb_writer.reorder_children(db, anchor, [by_id[key] for key in order]))


def _analyze_row(db: Any, plan: NativePlan, anchor: Any) -> Any:
    """The :data:`ANALYZE` playlist the added rows join, found again at the write
    so one made since is joined, never made twice, and one removed is not written into."""
    del plan
    found = native_plan.analyze_playlist(db, str(anchor.ID))
    return found if found is not None else db.create_playlist(ANALYZE, parent=anchor)


def _plain(value: Any) -> Any:
    return value if value is None or isinstance(value, (int, float)) else str(value)


def _landed_rows(
    db: Any, plan: NativePlan, added_ids: Sequence[tuple[RowPlan, str]], joined: Iterable[str],
    *, before: frozenset[str],
) -> dict[str, Any] | None:
    """What :data:`LANDED_ROWS_KEY` records of a committed landing, read back from the database.

    THE ROWS AS THE DATABASE HOLDS THEM after the commit, with the update
    count it left, each row's UUID (R-1844), and the playlists of ``joined``
    this landing MADE, those not in ``before``: no database from before the
    landing holds one, which tells a removal from a rollback.

    A READ THAT FAILS RECORDS NOTHING and says so: the landing has committed,
    and a record naming no row only keeps the files.
    """
    if not added_ids:
        return None
    try:
        rows = []
        for _row, content_id in added_ids:
            content = db.get_content(ID=content_id)
            if content is None:
                raise LookupError(f"the row {content_id!r} could not be read back")
            rows.append(
                {
                    "content_id": str(content_id),
                    "columns": {name: _plain(getattr(content, name, None)) for name in LANDED_COLUMNS},
                    LANDED_UUID_KEY: str(getattr(content, "UUID", None) or ""),
                }
            )
        sequence = int(db.get_local_usn())
    except Exception as exc:  # noqa: BLE001 - any read failure records nothing
        logger.warning(
            "the rows this landing made could not be read back for its record (%s), so "
            "the deletion pass will not offer their files if they are removed in rekordbox",
            exc,
        )
        return None
    playlists = sorted({str(one) for one in joined if one and str(one) not in before})
    return {
        "database_identity": plan.master_db_id,
        "sequence": sequence,
        "playlists": playlists,
        "rows": rows,
    }


def _assert_unchanged(
    cfg: config.Config, db: Any, plan: NativePlan, analysis_roots: Iterable[Path | str]
) -> list[Path]:
    """The roots to watch, once the intake tree is still anchored where the plan found it.

    ``analysis_roots`` has no default: a watch that watches nothing reports
    every session clean.
    """
    watched = [Path(root) for root in analysis_roots]
    if not watched:
        raise ValueError(
            "analysis_roots is empty, so the analysis-file watch would watch nothing "
            "and this session would report itself clean whatever happened to the "
            "library's grids; name the roots this write could touch"
        )
    registry = tree_registry.read(cfg)
    root_id = native_plan.anchored_intake_root(db, plan.tree_id, registry)
    if root_id != plan.root_id:
        raise refuse(
            "decision-stale",
            f"the intake tree {plan.tree_id!r} is anchored to root {root_id!r} and the "
            f"plan was made against {plan.root_id!r}, so nothing was written",
            origin=_ORIGIN,
            detail={"planned": plan.root_id, "anchored": root_id},
        )
    convergence.assert_tree_writable(cfg, db, plan.tree_id, registry)
    return watched


#: Why a landing made no batch playlist (U1121), as its record says it.
NO_BATCH_WHY = (
    "every row it landed went to its own home (All Favorites and its month, or its "
    "label's year) or to an account playlist, so it left nothing for a batch"
)


def _homed_rows(plan: NativePlan, by_target: Mapping[str, str]) -> tuple[str, ...]:
    """The rows the batch left out for their home (U1121), each once, in the plan's order."""
    return tuple(dict.fromkeys(by_target[one] for one in plan.homed if one in by_target))


def _proof_playlists(
    playlist_id: str, written: Sequence[WrittenPlaylist], copies: Sequence[Any],
    placed: placement.Placed | None, labels: label_filing.Written | None, *,
    before: frozenset[str],
) -> tuple[str, ...]:
    """The playlists whose making proves the landing stood (R-1037): the INBOX playlists
    it MADE, or, when it made none, the permanent copies it made, as where each lives in
    a working folder (U1239), or, with none of those, the hearts' and labels' it joined (U1121).

    The record keeps only those the landing made, those not in ``before``, and
    ``sync removed`` asks that EVERY ONE is still held, so a home playlist joins
    the proof only when no INBOX playlist was made to prove it: a month deleted
    by hand never undoes the proof a batch gives, and a batch already there,
    joined, proves nothing and leaves the month it made to prove it.
    """
    inbox = tuple(
        one
        for one in (playlist_id, *(each.playlist_id for each in written))
        if one and str(one) not in before
    )
    return inbox or tuple(one.playlist_id for one in copies) or _home_playlists(placed, labels)


def _home_playlists(
    placed: placement.Placed | None, labels: label_filing.Written | None
) -> tuple[str, ...]:
    """Every playlist the hearts and the label filing joined, which the record keeps those made of (U1121)."""
    found: list[str] = []
    if placed is not None:
        found.append(placed.source_id)
        found.extend(playlist_id for _month, playlist_id, _count in placed.months)
    if labels is not None:
        found.extend(one.playlist_id for one in labels.years)
    return tuple(found)


def _batch_order(plan: NativePlan, by_target: Mapping[str, str], claimed: set[str]) -> list[str]:
    """The batch playlist's rows, each once: what no account playlist claimed and no home
    took (U1121), in the plan's order.

    IN SET ORDER FIRST FOR A SET LANDING (U135), so both landings' rows read in
    set order on the joined INBOX playlist; the set's members carry positions
    and landing files alone sort by name.
    """
    members = plan.set_playlist.members if plan.set_playlist is not None else ()
    targets = [str(member.target) for member in members if member.target]
    targets += [str(row.target) for row in plan.rows]
    left = {*claimed, *plan.homed}
    return list(
        dict.fromkeys(by_target[one] for one in targets if one in by_target and one not in left)
    )


def __getattr__(name: str) -> Any:
    """A name of the plan and its readers, defined in ``native_plan``, which imports this module.

    NEVER A DUNDER: the import system asks for ``__path__`` while the plan is
    still importing this module, and must be told there is none.
    """
    if name.startswith("__"):
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    return getattr(native_plan, name)


# Last, since it imports this module's names.
from cratekit.intake import native_plan  # noqa: E402
