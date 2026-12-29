"""Read rekordbox's own result for the landed rows, and say whether the visit is done right (U167).

Is every landed row analysed, is each grid the right shape, is the Key column
filled, and how far do rekordbox's key and tempo agree with the title head's: a
verdict a skill can wait on (sitting 47's throwaway script made a product).

READ ONLY: the database through ``rb_writer.read_only_copy``, which refuses
while rekordbox or its agent runs, and the analysis files as bytes. A grid is
parsed with pyrekordbox's structure and nothing here holds the serialiser R17
forbids. WHAT ANALYSED MEANS is :func:`cratekit.intake.analyzed.judge`'s, the
clear's own, so the two never disagree. The collection is read in a handful
of statements (U259), each row once.

THE VERDICT:

* **waiting** when any row in scope is not analysed.
* **suspect** when a variable grid sits on a row not marked ``dyn`` (U157), or an
  analysed row's grid could not be read. SUSPECT OUTRANKS WAITING: a wrong grid
  says the dialog's settings were wrong for the rows still to come as well.
  A TITLE KEY OR TEMPO THAT DIFFERS IS NEVER SUSPECT (U327): rekordbox's answer
  is the one kept, and ``crate analyze adopt`` gives it to the title.
* **done** otherwise. An empty scope says so rather than calling nothing done.

WHAT REKORDBOX'S VOCAL ANALYSIS HEARD (U971) is read beside the grid on every
analysed row, from the ``PVDI`` section of the ``.2EX`` file next to the row's
analysis file, with the file's own ``voxlevel`` and its ``vox`` My Tag. It is a
report and nothing more: it NEVER REACHES THE VERDICT OR THE EXIT STATUS. Its
layout was measured on rekordbox 7.2.x, so a section that departs from it in
any field whose value was measured reads ``unreadable``, never a guess; the one
field whose meaning is unknown is not held to its measured 1.

Layer: modules. In ``intake``, the landing the visit follows, because no toggle
gates the verb (U331): the helpers it borrows from the analysis module
are imported where they are called, so the verb builds with that module off.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

from cratekit.core import (
    analysis_store,
    config,
    locations,
    rb_writer,
    session,
    tags,
    taxonomy,
    tree_registry,
)
from cratekit.core.cause import CratekitError, refuse
from cratekit.core.naming import NameTemplate, pad_camelot, parse_camelot, parse_head
from cratekit.intake import analyzed, inbox_join, native, refill

#: The origin an envelope has always printed; the module moved, its name there did not.
_ORIGIN = ("analysis.rekordbox_check",)

#: The three verdicts, and the answer for a scope that holds no row.
DONE = "done"
WAITING = "waiting"
SUSPECT = "suspect"
NOTHING = "nothing"

#: Where the rows came from, in the order they are asked for.
SCOPE_PASS = "pass"
SCOPE_SESSION = "session"
SCOPE_ANALYZE = "analyze"
SCOPE_UNANALYSED = "unanalysed"
#: Every active row of the collection, which only ``analyze adopt --library`` asks for (U1018).
SCOPE_LIBRARY = "library"

#: What a row is, before its grid is read.
ANALYSED = "analysed"
NOT_ANALYSED = "not_analysed"
GONE = "gone"

#: What a row's grid reads as, five ways apart: each failure has its own fix.
CONSTANT = "constant"
VARIABLE = "variable"
ABSENT = "absent"
MISSING = "missing"
UNREADABLE = "unreadable"
#: The grid of a row that is not analysed, which nobody looked for.
NOT_READ = "not_read"
#: rekordbox's vocal section read (U971); it shares ABSENT, MISSING and UNREADABLE.
READ = "read"

#: The title key against rekordbox's key.
KEY_EQUAL = "equal"
KEY_ONE_STEP = "one_step"
KEY_FAR = "far"
KEY_UNKEYED = "unkeyed"

#: The My Tag value U157 writes on a row whose tempo really moves, where a
#: variable grid is right. The landing's own constant, read under any category.
DYN_VALUE = native.DYN_VALUE

#: How far, in whole beats, a head's tempo may sit from rekordbox's and stand (U327).
TEMPO_TOLERANCE = 1

#: The ANLZ header and every tag header: four ASCII bytes, then two big endian
#: lengths, the header's and the whole tag's (or the whole file's).
_HEADER = struct.Struct(">4sII")
_FILE_KIND = b"PMAI"
_GRID_KIND = b"PQTZ"

#: rekordbox's Vocal analysis section in a row's ``.2EX`` (U971), as measured on
#: 7.2.x: after the tag header, the frame size in samples, the sample rate, a
#: field whose meaning is unknown, and the frame count, then one byte a frame.
_VOCAL_KIND = b"PVDI"
_VOCAL_FIELDS = struct.Struct(">IHHI")
VOCAL_HEADER_LENGTH = _HEADER.size + _VOCAL_FIELDS.size
VOCAL_FRAME_SAMPLES = 1024
VOCAL_SAMPLE_RATE = 22050
#: The strengths a frame was measured to carry, 0 for no vocal.
VOCAL_STRENGTHS = (1, 2, 3, 4)
#: The extended analysis file beside a row's ``.DAT`` carries the same name and
#: this suffix (U971). Spelled here, not in ``core.analysis_store``, since a new
#: core name would cross the ceiling ``tests/test_import_rules.py`` holds.
EXTENDED_SUFFIX = ".2EX"


@dataclass(frozen=True, slots=True)
class Grid:
    """One row's beat grid as rekordbox wrote it, or why it could not be read."""

    state: str
    #: How many beats the grid carries, zero when it was not read.
    beats: int = 0
    #: The lowest and highest tempo the grid's beats carry, in hundredths, as
    #: the file stores them. Equal on a constant grid.
    low: int = 0
    high: int = 0
    #: Why a grid is missing or unreadable, empty otherwise.
    why: str = ""

    @property
    def span(self) -> float:
        """How far the tempo moves inside the track, in beats per minute."""
        return (self.high - self.low) / 100.0

    def as_dict(self) -> dict[str, Any]:
        read = self.state in (CONSTANT, VARIABLE)
        return {
            "grid": self.state,
            "beats": self.beats,
            "tempo_low": self.low / 100.0 if read else None,
            "tempo_high": self.high / 100.0 if read else None,
            "tempo_span": self.span if read else None,
            **({"why": self.why} if self.why else {}),
        }


def find_tag(data: bytes, kind: bytes) -> tuple[int, int] | None:
    """Where the first tag of ``kind`` is in one analysis file's bytes, its offset
    and whole length, or None when the file has none.

    Raises ``ValueError`` for bytes that are not an analysis file, a stated
    length that is not the size, or a tag past the end, so a damaged file is
    never read as one without the tag. ONE WALK for the ``.DAT`` and the ``.2EX``.
    """
    if len(data) < _HEADER.size:
        raise ValueError(f"{len(data)} bytes is shorter than an analysis file's header")
    begins, header_length, file_length = _HEADER.unpack_from(data, 0)
    if begins != _FILE_KIND:
        raise ValueError(f"the file begins {begins!r}, not {_FILE_KIND!r}")
    if file_length != len(data):
        raise ValueError(
            f"the header says {file_length} bytes and the file holds {len(data)}"
        )
    offset = header_length
    while offset < len(data):
        if offset + _HEADER.size > len(data):
            raise ValueError(f"a tag header at byte {offset} runs past the end of the file")
        tag, _tag_header, tag_length = _HEADER.unpack_from(data, offset)
        if tag_length < _HEADER.size or offset + tag_length > len(data):
            raise ValueError(
                f"the {tag!r} tag at byte {offset} says {tag_length} bytes and does not fit"
            )
        if tag == kind:
            return offset, tag_length
        offset += tag_length
    return None


def grid_ticks(data: bytes) -> list[Any] | None:
    """The beat grid tag's entries from one analysis file's bytes, or None when it has none.

    Raises ``ValueError`` as :func:`find_tag` does, and for a grid that will
    not parse, so a damaged file is never read as one with no grid.
    """
    from construct import ConstructError
    from pyrekordbox.anlz import structs

    found = find_tag(data, _GRID_KIND)
    if found is None:
        return None
    offset, tag_length = found
    try:
        parsed = structs.PQTZ.parse(data[offset + _HEADER.size : offset + tag_length])
    except ConstructError as exc:
        raise ValueError(f"the grid tag would not parse: {exc}") from exc
    return list(parsed.entries)


def read_grid(path: Path | None) -> Grid:
    """Read one row's grid from its analysis file. Every failure is named, never folded."""
    if path is None:
        return Grid(state=MISSING, why="the row names no analysis file")
    try:
        data = path.read_bytes()
    except FileNotFoundError:
        return Grid(state=MISSING, why=f"no analysis file at {path}")
    except OSError as exc:
        return Grid(state=UNREADABLE, why=f"{path} could not be read: {exc}")
    try:
        ticks = grid_ticks(data)
    except ValueError as exc:
        return Grid(state=UNREADABLE, why=f"{path}: {exc}")
    if not ticks:
        return Grid(state=ABSENT, why=f"{path} holds no beat grid")
    tempos = [int(tick.tempo) for tick in ticks]
    low, high = min(tempos), max(tempos)
    return Grid(
        state=CONSTANT if low == high else VARIABLE, beats=len(ticks), low=low, high=high
    )


def vocal_frames(data: bytes) -> bytes | None:
    """The vocal section's frames from one ``.2EX`` file's bytes, or None when it has none.

    Raises ``ValueError`` as :func:`find_tag` does, and for a section that
    departs from the measured layout in any field whose value was measured
    (U971): read on one rekordbox version, it is never guessed at on another.
    Bytes 18 to 19, read 1 on every file measured and of unknown meaning, are
    not held to it, since the brief names no reading that depends on them.
    """
    found = find_tag(data, _VOCAL_KIND)
    if found is None:
        return None
    offset, tag_length = found
    _kind, header_length, _ = _HEADER.unpack_from(data, offset)
    if header_length != VOCAL_HEADER_LENGTH:
        raise ValueError(
            f"the vocal section's header is {header_length} bytes, not {VOCAL_HEADER_LENGTH}"
        )
    if tag_length < VOCAL_HEADER_LENGTH:
        raise ValueError(
            f"the vocal section says {tag_length} bytes, shorter than its own header"
        )
    frame_samples, rate, _unknown, count = _VOCAL_FIELDS.unpack_from(
        data, offset + _HEADER.size
    )
    if frame_samples != VOCAL_FRAME_SAMPLES:
        raise ValueError(
            f"the vocal section's frames are {frame_samples} samples, not {VOCAL_FRAME_SAMPLES}"
        )
    if rate != VOCAL_SAMPLE_RATE:
        raise ValueError(f"the vocal section's rate is {rate}, not {VOCAL_SAMPLE_RATE}")
    frames = data[offset + VOCAL_HEADER_LENGTH : offset + tag_length]
    if count != len(frames):
        raise ValueError(
            f"the vocal section says {count} frames and holds {len(frames)} bytes of them"
        )
    if not frames:
        # A PERCENT OF NO FRAMES WOULD READ AS NO VOCAL, which nothing measured.
        raise ValueError("the vocal section holds no frames")
    strongest = max(frames)
    if strongest > VOCAL_STRENGTHS[-1]:
        raise ValueError(
            f"a vocal frame carries {strongest}, above the {VOCAL_STRENGTHS[-1]} measured"
        )
    return frames


@dataclass(frozen=True, slots=True)
class VocalReading:
    """What rekordbox's own Vocal analysis heard on one row (U971), or why it was not read."""

    state: str
    #: How many frames the section carries, zero when it was not read.
    frames: int = 0
    #: The percent of frames at or above each of :data:`VOCAL_STRENGTHS`, in order.
    shares: tuple[float, ...] = ()
    #: Why a reading is absent, missing or unreadable, empty when read.
    why: str = ""

    @property
    def seconds(self) -> float:
        """The length the frames cover, which is the track's."""
        return self.frames * VOCAL_FRAME_SAMPLES / VOCAL_SAMPLE_RATE

    def at(self, floor: int) -> float:
        """The percent of frames at or above the strength ``floor``, read or not (U1031)."""
        return self.shares[VOCAL_STRENGTHS.index(floor)]

    def as_dict(self) -> dict[str, Any]:
        read = self.state == READ
        return {
            "state": self.state,
            "frames": self.frames if read else None,
            "seconds": round(self.seconds, 2) if read else None,
            "percent_at_or_above": (
                {str(level): share for level, share in zip(VOCAL_STRENGTHS, self.shares)}
                if read
                else None
            ),
            **({"why": self.why} if self.why else {}),
        }


def extended_file(path: Path) -> Path:
    """The extended analysis file beside one row's analysis file: its path, the suffix changed."""
    return path.with_suffix(EXTENDED_SUFFIX)


def read_vocal(path: Path | None) -> VocalReading:
    """Read rekordbox's vocal section from the ``.2EX`` beside one row's analysis file.

    ``path`` is the row's ``.DAT``, None when the row names none. Every failure
    is named, never folded: no ``.2EX`` is ``missing``, a ``.2EX`` with no
    section, as on every row analysed with Vocal off, is ``absent``.
    """
    if path is None:
        return VocalReading(state=MISSING, why="the row names no analysis file")
    extended = extended_file(path)
    try:
        data = extended.read_bytes()
    except FileNotFoundError:
        return VocalReading(state=MISSING, why=f"no extended analysis file at {extended}")
    except OSError as exc:
        return VocalReading(state=UNREADABLE, why=f"{extended} could not be read: {exc}")
    try:
        frames = vocal_frames(data)
    except ValueError as exc:
        return VocalReading(state=UNREADABLE, why=f"{extended}: {exc}")
    if frames is None:
        return VocalReading(
            state=ABSENT,
            why=f"{extended} holds no vocal section, as a row analysed with Vocal off",
        )
    return VocalReading(
        state=READ,
        frames=len(frames),
        shares=tuple(
            100.0 * sum(1 for frame in frames if frame >= level) / len(frames)
            for level in VOCAL_STRENGTHS
        ),
    )


def row_vocal(cfg: config.Config, content: Any) -> VocalReading:
    """rekordbox's vocal reading on one collection row, the one read adopt and the
    vocals audit share (U1031), so the two never read rekordbox apart."""
    stored = str(getattr(content, "AnalysisDataPath", "") or "")
    try:
        analysis = analysis_store.analysis_file(cfg, stored)
    except ValueError as exc:
        return VocalReading(state=UNREADABLE, why=str(exc))
    return read_vocal(analysis)


def file_voxlevel(
    cfg: config.Config, content: Any, *, rules: Sequence[Any]
) -> tuple[int | None, str]:
    """The ``voxlevel`` the row's own file carries, and why when it was not read (U971).

    None with no reason is a file that carries none; a file this machine does
    not hold, or whose tags will not read, says so, never a file with none.
    """
    recorded = str(getattr(content, "FolderPath", "") or "")
    if not recorded:
        return None, "the row names no file"
    resolved = locations.resolve_recorded_path(
        recorded, root=cfg.library.root, prefix_map=rules
    )
    if resolved.path is None:
        return None, f"the row's file {recorded} maps to no path on this machine"
    path = Path(resolved.path)
    try:
        # A PATH THIS MACHINE CANNOT EVEN STAT (a name too long, a folder it may
        # not enter) is a level not read, never the check's failure (review round one).
        here = path.is_file()
    except OSError as exc:
        return None, f"the row's file {path} could not be read: {exc}"
    if not here:
        return None, f"no file at {path}"
    try:
        value = tags.read_tags_checked(path, ("voxlevel",))["voxlevel"]
    except tags.TagReadFailed as exc:
        return None, f"the tags of {path} could not be read: {exc}"
    if value is None:
        return None, ""
    try:
        return int(value), ""
    except ValueError:
        return None, f"{path} carries a voxlevel of {value!r}, not a whole number"


def vox_marked(db: Any) -> tuple[frozenset[str] | None, str]:
    """Every row carrying the vox My Tag as adoption reads it, or None and why (U971).

    A library with no such tag has no row carrying it. A read the library
    refuses is the reading's reason, never the check's refusal.
    """
    from cratekit.adopt import placements

    try:
        tagged = placements.vox_tagged(db)
    except CratekitError as exc:
        return None, exc.cause.message
    except Exception as exc:  # noqa: BLE001 - a tag row the binding cannot load is a tag not read
        # NEVER THE CHECK'S FAILURE (review round two): a My Tag row whose dates
        # the binding cannot parse ended the check exit 1 where main ends 0.
        return None, f"the vox My Tag could not be read: {type(exc).__name__}: {exc}"
    return tagged or frozenset(), ""


def key_relation(head: str | None, reference: str | None) -> str:
    """The title key against rekordbox's, on the Camelot wheel.

    One step is a neighbour number with the same letter, or the relative major
    or minor. Either side missing is unkeyed, not a disagreement.
    """
    one = parse_camelot(head) if head else None
    other = parse_camelot(reference) if reference else None
    if one is None or other is None:
        return KEY_UNKEYED
    if one == other:
        return KEY_EQUAL
    (number, letter), (other_number, other_letter) = one, other
    if letter == other_letter and (number - other_number) % 12 in (1, 11):
        return KEY_ONE_STEP
    if number == other_number:
        return KEY_ONE_STEP
    return KEY_FAR


def head_key(row: Any, *, template: NameTemplate) -> str | None:
    """The key the row's title head carries, the filename's when the title has no head."""
    for name in (getattr(row, "Title", None), getattr(row, "FileNameL", None)):
        parsed = parse_head(str(name or ""), template=template)
        if parsed and parsed.get("key"):
            return str(parsed["key"])
    return None


def head_tempo(row: Any, *, template: NameTemplate) -> int | None:
    """The tempo the row's title head carries, the filename's when the title has no head."""
    for name in (getattr(row, "Title", None), getattr(row, "FileNameL", None)):
        parsed = parse_head(str(name or ""), template=template)
        if parsed and parsed.get("bpm"):
            return int(parsed["bpm"])
    return None


def _carries_head(row: Any, *, template: NameTemplate) -> bool:
    """Whether the row's own title, not its file name, carries a key and a tempo."""
    parsed = parse_head(str(getattr(row, "Title", None) or ""), template=template) or {}
    return bool(parsed.get("key")) and bool(parsed.get("bpm"))


def reference_tempo(hundredths: Any) -> int | None:
    """rekordbox's tempo as the whole number a head carries, None for none.

    The column holds hundredths; 124.84 is 125, and 126.50 is 127.
    """
    try:
        value = int(hundredths or 0)
    except (TypeError, ValueError):
        return None
    from cratekit.analysis import agreement

    return agreement.round_half_up(value / 100.0) if value > 0 else None


def tempo_differs(head: int | None, reference: int | None) -> bool:
    """Whether a head's tempo is more than :data:`TEMPO_TOLERANCE` beats from rekordbox's.
    Either side missing is no difference."""
    if head is None or reference is None:
        return False
    return abs(head - reference) > TEMPO_TOLERANCE


@dataclass(frozen=True, slots=True)
class Scope:
    """Which rows the check reads, and where they came from."""

    kind: str
    #: What the scope names: a pass, a session, the playlist, or the collection.
    name: str
    content_ids: tuple[str, ...]
    #: Each step that was looked at and passed over on the way, with why.
    passed_over: tuple[str, ...] = ()
    #: The session records the log could not read, which a named landing might be among.
    unreadable_records: int = 0
    #: The collection rows the scope already read, by content ID, so none is
    #: read twice (U259). Not part of what a scope IS: out of equality and repr.
    read: Mapping[str, Any] = field(default_factory=dict, compare=False, repr=False)


def _recorded_playlists(record: session.SessionRecord) -> tuple[str, ...]:
    """Every batch and account playlist one landing record names by id.

    One the landing joined (U1217) holds earlier landings' rows too, so only the
    rows this one added are its own, :func:`_with_homed`'s to read.
    """
    ids: list[str] = []
    batch = record.detail.get(native.BATCH_PLAYLIST_KEY)
    if isinstance(batch, dict) and batch.get("id"):
        ids.append(str(batch["id"]))
    for entry in record.detail.get(native.INBOX_PLAYLISTS_KEY) or ():
        if isinstance(entry, dict) and entry.get("id") and not entry.get(inbox_join.JOINED_KEY):
            ids.append(str(entry["id"]))
    return tuple(ids)


def _joined_rows(record: session.SessionRecord) -> list[Any]:
    """The rows one landing added to the INBOX playlists it joined, or made for one a
    person deleted (U1217) or one that lives in a working folder (U1239)."""
    joined = [
        entry
        for entry in record.detail.get(native.INBOX_PLAYLISTS_KEY) or ()
        if isinstance(entry, dict) and entry.get(inbox_join.JOINED_KEY)
    ]
    return [
        one
        for entry in (
            *joined,
            *(record.detail.get(inbox_join.DELETED_KEY) or ()),
            *(record.detail.get(inbox_join.WORKING_KEY) or ()),
        )
        for one in entry.get(inbox_join.ADDED_KEY) or ()
    ]


def _landed(
    cfg: config.Config, *, pass_name: str | None, session_id: str | None
) -> tuple[tuple[session.SessionRecord, ...], int, bool]:
    """The closed native landings a pass or a session names, the unread count, and whether
    the log could not be listed at all (R-1255).

    A pass is :func:`cratekit.intake.native.landings_of_pass`'s proof; a
    session the same proof for one landing named by its id.
    """
    records, unreadable = session.scan_log(cfg)
    if session.log_unlisted(unreadable, cfg):
        # NO LANDING CAN BE READ, so the caller refuses naming the listing.
        return (), len(unreadable), True
    if pass_name is not None:
        wanted = set(native.landings_of_pass(cfg, pass_name))
    else:
        wanted = {
            record.session_id
            for record in records
            if record.session_id == session_id
            and record.workflow == native.WORKFLOW
            and record.state is session.SessionState.CLOSED
            and str(session.SourceState.COMMITTED) in record.sources.values()
        }
    return (
        tuple(record for record in records if record.session_id in wanted),
        len(unreadable),
        False,
    )


def _live_members(db: Any, playlist_ids: Iterable[str]) -> tuple[str, ...]:
    """Every live member of the playlists, first appearance kept; a playlist gone holds none."""
    seen: dict[str, None] = {}
    for playlist_id in playlist_ids:
        for content_id in analyzed.live_members(db, playlist_id):
            seen.setdefault(content_id, None)
    return tuple(seen)


def _with_homed(
    db: Any, members: tuple[str, ...], records: Iterable[session.SessionRecord]
) -> tuple[str, ...]:
    """``members`` and every row a landing kept out of its batch for its home (U1121),
    or added to an INBOX playlist it joined or for one deleted (U1217), live in the collection now, first appearance kept.

    A row rekordbox removed is out, as a member removed from a playlist is.
    """
    homed = [
        str(one)
        for record in records
        for one in (*(record.detail.get(native.HOMED_KEY) or ()), *_joined_rows(record))
        if isinstance(one, str) and one
    ]
    held = rows_by_id(db, [one for one in dict.fromkeys(homed) if one not in members])
    live = [
        one
        for one, row in held.items()
        if not rb_writer.soft_deleted(
            row,
            message=(
                f"the collection row {one!r} a landing placed in its own home cannot say "
                f"whether rekordbox removed it, so whether it was analysed was not read"
            ),
            origin=_ORIGIN,
            detail={"content_id": one},
        )
    ]
    return tuple(dict.fromkeys((*members, *(one for one in homed if one in live))))


def analyze_members(
    db: Any, declared: taxonomy.Taxonomy, registry: tree_registry.Registry
) -> tuple[tuple[str, ...], str]:
    """INBOX / Analyze's live members, or none with why it was passed over."""
    try:
        root_id = refill.anchored_root(db, declared.intake.id, registry)
    except CratekitError as exc:
        return (), f"INBOX / {native.ANALYZE} was not read: {exc.cause.message}"
    playlist = native.analyze_playlist(db, str(root_id))
    if playlist is None:
        return (), f"the intake folder holds no {native.ANALYZE} playlist"
    members = analyzed.live_members(db, str(playlist.ID))
    if not members:
        return (), f"INBOX / {native.ANALYZE} holds no row"
    return tuple(dict.fromkeys(members)), ""


def _judged(db: Any) -> tuple[tuple[tuple[Any, analyzed.Member], ...], int]:
    """Every collection row with the clear's judgment of it, in the collection's
    order, read in ONE STATEMENT, NOT ONE A ROW (U259), and how many rows were left
    out because their ID is stored as bytes, which the read by ID never finds; an
    integer ID is found by its text, so it stays in."""
    judged: list[tuple[Any, analyzed.Member]] = []
    as_bytes = 0
    for content in db.get_content():
        if isinstance(content.ID, bytes):
            as_bytes += 1
            continue
        judged.append((content, analyzed.judge(str(content.ID), content)))
    return tuple(judged), as_bytes


def _unanalysed(db: Any) -> dict[str, Any]:
    """Every live collection row rekordbox has not analysed, by the clear's own reading,
    each with the row the one read of the collection holds, in the collection's order."""
    judged, _as_bytes = _judged(db)
    return {
        one.content_id: content
        for content, one in judged
        if one.why == analyzed.NOT_ANALYSED or one.why == analyzed.NO_ANALYSIS_PATH
    }


def library_scope(db: Any) -> Scope:
    """Every active row of the collection, read once and carried with the scope (U1018).

    A row rekordbox removed is out of it. AN EMPTY SCOPE SAYS WHY, and a row whose
    ID is stored as bytes is counted in what the scope passed over, never dropped
    unsaid.
    """
    judged, as_bytes = _judged(db)
    rows = {one.content_id: content for content, one in judged if one.why != analyzed.ROW_REMOVED}
    passed: list[str] = []
    if not rows:
        passed.append("the collection holds no active row")
    if as_bytes:
        passed.append(
            f"{as_bytes} collection row(s) whose ID is stored as bytes were not read"
        )
    return Scope(
        kind=SCOPE_LIBRARY,
        name="every active row of the collection",
        content_ids=tuple(rows),
        passed_over=tuple(passed),
        read=rows,
    )


#: How many IDs one statement asks for, under every SQLite build's variable limit.
_CHUNK = 500


def rows_by_id(db: Any, content_ids: Sequence[str]) -> dict[str, Any]:
    """The collection rows named, by content ID, read a chunk of IDs to a statement (U259).

    A row the collection lacks is absent, which the caller reads as ``None``.
    """
    from pyrekordbox.db6 import tables

    found: dict[str, Any] = {}
    for start in range(0, len(content_ids), _CHUNK):
        chunk = list(content_ids[start : start + _CHUNK])
        query = db.query(tables.DjmdContent).filter(tables.DjmdContent.ID.in_(chunk))
        for row in query.all():
            found[str(row.ID)] = row
    return found


def resolve_scope(
    cfg: config.Config,
    db: Any,
    *,
    declared: taxonomy.Taxonomy,
    registry: tree_registry.Registry,
    pass_name: str | None = None,
    session_id: str | None = None,
) -> Scope:
    """The rows to read: a named landing, else INBOX / Analyze, else every unanalysed row.

    A NAME THE PERSON GAVE WINS, and a name nothing recorded REFUSES rather
    than reading as nothing to check.
    """
    if pass_name is not None or session_id is not None:
        kind = SCOPE_PASS if pass_name is not None else SCOPE_SESSION
        name = str(pass_name if pass_name is not None else session_id)
        records, unreadable, unlisted = _landed(
            cfg, pass_name=pass_name, session_id=session_id
        )
        if not records:
            unread = (
                "; the session log could not be listed and it may be in it"
                if unlisted
                else f"; {unreadable} session record(s) could not be read and it may be "
                "among them"
                if unreadable
                else ""
            )
            raise refuse(
                "analysis-check-landing-unknown",
                f"no closed landing is recorded for the {kind} {name!r}, so there are no "
                f"landed rows to check{unread}",
                origin=_ORIGIN,
                detail={
                    "kind": kind,
                    "name": name,
                    "unreadable_records": unreadable,
                    "log_unlisted": unlisted,
                },
            )
        playlists = [one for record in records for one in _recorded_playlists(record)]
        # AND THE ROWS A LANDING PUT IN THEIR OWN HOME AND NOT IN A BATCH (U1121).
        members = _with_homed(db, _live_members(db, playlists), records)
        # A LANDING WHOSE PLAYLISTS HOLD NO LIVE ROW REFUSES TOO: "nothing to
        # check" would exit 0, done's status, over rows nobody read.
        if not members:
            raise refuse(
                "analysis-check-landing-unknown",
                f"the {kind} {name!r} is recorded as landed, and the playlists it filed "
                f"into ({', '.join(playlists) or 'none recorded'}) hold no live row now, "
                f"so its landed rows cannot be found to check",
                origin=_ORIGIN,
                detail={"kind": kind, "name": name, "playlists": playlists},
            )
        return Scope(
            kind=kind,
            name=name,
            content_ids=members,
            unreadable_records=unreadable,
        )
    members, why = analyze_members(db, declared, registry)
    if members:
        return Scope(kind=SCOPE_ANALYZE, name=f"INBOX / {native.ANALYZE}", content_ids=members)
    waiting = dict(_unanalysed(db))
    return Scope(
        kind=SCOPE_UNANALYSED,
        name="every row rekordbox has not analysed",
        content_ids=tuple(waiting),
        passed_over=(why,),
        read=waiting,
    )


@dataclass(frozen=True, slots=True)
class Row:
    """One row in scope, as the check read it."""

    content_id: str
    title: str
    state: str
    #: Why a row is not analysed or gone, in the clear's words.
    why: str = ""
    grid: Grid = field(default_factory=lambda: Grid(state=NOT_READ))
    #: rekordbox's key as a padded Camelot code, None when the Key column is empty.
    key: str | None = None
    head_key: str | None = None
    relation: str = KEY_UNKEYED
    #: rekordbox's tempo as a head would carry it, and the head's, None when absent.
    tempo: int | None = None
    head_tempo: int | None = None
    #: The row's own title carries a head ``analyze adopt`` can correct, a key and
    #: a tempo; a head read off the file name alone is not one.
    headed: bool = False
    dyn: bool = False
    #: What rekordbox's Vocal analysis heard (U971), None on a row not analysed.
    vocal: VocalReading | None = None
    #: The file's own ``voxlevel``, None when it carries none or was not read, and why.
    voxlevel: int | None = None
    voxlevel_why: str = ""
    #: Whether the row carries the vox My Tag, None when that was not read.
    vox_tag: bool | None = None

    @property
    def differs(self) -> bool:
        """The title's own head names another key or tempo than rekordbox found,
        so ``analyze adopt`` would correct it (review round one)."""
        return self.headed and (
            self.relation in (KEY_ONE_STEP, KEY_FAR) or tempo_differs(self.head_tempo, self.tempo)
        )

    @property
    def suspect_grid(self) -> bool:
        """A variable grid on a row not marked dyn, or an analysed row's grid nobody could read."""
        if self.state != ANALYSED:
            return False
        if self.grid.state == VARIABLE:
            return not self.dyn
        return self.grid.state in (ABSENT, MISSING, UNREADABLE)

    def as_dict(self) -> dict[str, Any]:
        return {
            "content_id": self.content_id,
            "title": self.title,
            "state": self.state,
            **({"why": self.why} if self.why else {}),
            **self.grid.as_dict(),
            "key": self.key,
            "head_key": self.head_key,
            "key_agreement": self.relation,
            "tempo": self.tempo,
            "head_tempo": self.head_tempo,
            "differs": self.differs,
            "dyn": self.dyn,
            "suspect": self.suspect_grid,
            **(self._vocal_dict() if self.vocal is not None else {}),
        }

    def _vocal_dict(self) -> dict[str, Any]:
        """rekordbox's vocal reading with the file's own level and tag beside it (U971)."""
        assert self.vocal is not None
        return {
            "rekordbox_vocal": self.vocal.as_dict(),
            "voxlevel": self.voxlevel,
            **({"voxlevel_why": self.voxlevel_why} if self.voxlevel_why else {}),
            "vox_tag": self.vox_tag,
        }


#: The landing's own reader of the mark (U157).
dyn_marked = native.dyn_marked

#: What :func:`read_row` is handed when its caller holds no row, told apart
#: from ``None``, which is a row the collection lacks.
_UNREAD: Any = object()


def read_row(
    cfg: config.Config,
    db: Any,
    content_id: str,
    *,
    keys: dict[str, str | None],
    dyn: frozenset[str],
    template: NameTemplate,
    content: Any = _UNREAD,
    vox: frozenset[str] | None = None,
    rules: Sequence[Any] = (),
) -> Row:
    """Read one row: analysed or not, then its grid, its key and its mark.

    ONE READ OF THE ROW (U259): everything comes off ``content``, the row the
    caller holds (``None`` for one the collection lacks); a call that hands
    none reads it once by ID. An analysed row also carries rekordbox's vocal
    reading, its file's ``voxlevel`` and, unless ``vox`` is None (not read),
    whether it carries the vox My Tag (U971); ``rules`` map its file here.
    """
    if content is _UNREAD:
        content = db.get_content(ID=content_id)
    one = analyzed.judge(content_id, content)
    if one.why in (analyzed.NO_ROW, analyzed.ROW_REMOVED):
        return Row(content_id=content_id, title=one.title, state=GONE, why=one.why)
    from cratekit.analysis import agreement

    key_id = getattr(content, "KeyID", None)
    key = agreement.camelot_from_scale_name(keys.get(str(key_id))) if key_id else None
    head = head_key(content, template=template)
    common = {
        "content_id": content_id,
        "title": one.title,
        "key": key,
        "head_key": None if head is None else pad_camelot(head),
        "relation": key_relation(head, key),
        "tempo": reference_tempo(getattr(content, "BPM", None)),
        "head_tempo": head_tempo(content, template=template),
        "headed": _carries_head(content, template=template),
        "dyn": content_id in dyn,
    }
    if one.action != analyzed.CLEAR:
        return Row(state=NOT_ANALYSED, why=one.why, **common)
    voxlevel, voxlevel_why = file_voxlevel(cfg, content, rules=rules)
    common.update(
        voxlevel=voxlevel,
        voxlevel_why=voxlevel_why,
        vox_tag=None if vox is None else content_id in vox,
    )
    stored = str(getattr(content, "AnalysisDataPath", "") or "")
    try:
        path = analysis_store.analysis_file(cfg, stored)
    except ValueError as exc:
        return Row(
            state=ANALYSED,
            grid=Grid(state=UNREADABLE, why=str(exc)),
            vocal=VocalReading(state=UNREADABLE, why=str(exc)),
            **common,
        )
    return Row(state=ANALYSED, grid=read_grid(path), vocal=read_vocal(path), **common)


@dataclass(frozen=True, slots=True)
class Check:
    """The rows read, the counts, and the verdict."""

    scope: Scope
    rows: tuple[Row, ...]
    #: Why which rows carry the vox My Tag was not read, empty when it was (U971).
    vox_unread: str = ""

    def counted(self, state: str) -> int:
        return sum(1 for row in self.rows if row.state == state)

    @property
    def analysed(self) -> tuple[Row, ...]:
        return tuple(row for row in self.rows if row.state == ANALYSED)

    @property
    def key_counts(self) -> dict[str, int]:
        counts = {KEY_EQUAL: 0, KEY_ONE_STEP: 0, KEY_FAR: 0, KEY_UNKEYED: 0}
        for row in self.analysed:
            counts[row.relation] += 1
        return counts

    @property
    def key_compared(self) -> int:
        counts = self.key_counts
        return counts[KEY_EQUAL] + counts[KEY_ONE_STEP] + counts[KEY_FAR]

    @property
    def differing(self) -> tuple[Row, ...]:
        """The analysed rows whose title head names another key or tempo than rekordbox's."""
        return tuple(row for row in self.analysed if row.differs)

    @property
    def headless(self) -> tuple[Row, ...]:
        """The analysed rows with no head in the title or the file name, and both a
        key and a tempo from rekordbox: the rows ``analyze adopt`` can give a head
        built from them (U342). Every row a run since U343 landed is one until the
        visit's adopt. A bare title beside a headed file name is not, nor a row
        rekordbox answered half: adopt leaves both (review round one, R4, U343)."""
        return tuple(
            row
            for row in self.analysed
            if not row.headed
            and row.head_key is None
            and row.head_tempo is None
            and row.key is not None
            and row.tempo is not None
        )

    @property
    def dyn_constant(self) -> tuple[Row, ...]:
        """The analysed rows marked dyn whose grid reads one tempo (U1154).

        A Dynamic run is owed them unless the visit's record says one ran, and
        never suspect, since a Dynamic run can also find a constant tempo; read
        off the grid the check already read, nothing more.
        """
        return tuple(row for row in self.analysed if row.dyn and row.grid.state == CONSTANT)

    @property
    def vocal_counts(self) -> dict[str, int]:
        """How many analysed rows read each way for rekordbox's vocal section (U971)."""
        counts = {READ: 0, ABSENT: 0, MISSING: 0, UNREADABLE: 0}
        for row in self.analysed:
            if row.vocal is not None:
                counts[row.vocal.state] += 1
        return counts

    @property
    def verdict(self) -> str:
        if not self.rows or self.counted(GONE) == len(self.rows):
            return NOTHING
        if any(row.suspect_grid for row in self.rows):
            return SUSPECT
        if self.counted(NOT_ANALYSED):
            return WAITING
        return DONE

    def summary(self) -> dict[str, Any]:
        grids: dict[str, int] = {}
        for row in self.analysed:
            grids[row.grid.state] = grids.get(row.grid.state, 0) + 1
        return {
            "verdict": self.verdict,
            "scope": self.scope.kind,
            "scope_name": self.scope.name,
            "rows": len(self.rows),
            "analysed": self.counted(ANALYSED),
            "not_analysed": self.counted(NOT_ANALYSED),
            "gone": self.counted(GONE),
            "grids": {state: grids.get(state, 0) for state in (CONSTANT, VARIABLE, ABSENT, MISSING, UNREADABLE)},
            "variable_not_dyn": sum(
                1 for row in self.analysed if row.grid.state == VARIABLE and not row.dyn
            ),
            "dyn_constant": [
                {"content_id": row.content_id, "title": row.title} for row in self.dyn_constant
            ],
            "widest_span": max(
                (row.grid.span for row in self.analysed if row.grid.state == VARIABLE),
                default=0.0,
            ),
            "key_filled": sum(1 for row in self.analysed if row.key is not None),
            "key_agreement": self.key_counts,
            "tempo_differs": sum(
                1
                for row in self.analysed
                if row.headed and tempo_differs(row.head_tempo, row.tempo)
            ),
            "differs": len(self.differing),
            "headless": len(self.headless),
            "rekordbox_vocal": self.vocal_counts,
            **({"vox_tag_unread": self.vox_unread} if self.vox_unread else {}),
        }


def check_rows(
    cfg: config.Config, db: Any, scope: Scope, *, template: NameTemplate
) -> Check:
    """Read every row the scope names, once, off the handle given.

    IN A HANDFUL OF STATEMENTS (U259), each row then judged in the scope's
    order. A BATCH THE BINDING CANNOT LOAD IS READ A ROW AT A TIME, so the
    first failure in the scope's order is the answer, nothing swallowed.
    """
    keys = {str(key.ID): key.ScaleName for key in db.get_key()}
    dyn = dyn_marked(db)
    vox, vox_unread = vox_marked(db)
    rules = locations.prefix_rules(cfg.resolved_prefix_map())
    held: dict[str, Any] | None = dict(scope.read)
    try:
        held.update(
            rows_by_id(
                db, [content_id for content_id in scope.content_ids if content_id not in held]
            )
        )
    except Exception:  # noqa: BLE001 - every failure is met again, in order, below
        held = None
    rows = tuple(
        read_row(
            cfg,
            db,
            content_id,
            keys=keys,
            dyn=dyn,
            template=template,
            content=_UNREAD if held is None else held.get(content_id),
            vox=vox,
            rules=rules,
        )
        for content_id in scope.content_ids
    )
    # THE ROWS THE SCOPE CARRIED STAY WITH THE HANDLE, whose session closes.
    return Check(scope=replace(scope, read={}), rows=rows, vox_unread=vox_unread)


def check(
    cfg: config.Config,
    *,
    declared: taxonomy.Taxonomy,
    template: NameTemplate,
    pass_name: str | None = None,
    session_id: str | None = None,
    database: Path | None = None,
) -> Check:
    """Copy the database, resolve the scope on the copy, read every row in it."""
    source = database if database is not None else cfg.library.db_path
    registry = tree_registry.read(cfg)
    with rb_writer.read_only_copy(source, cfg=cfg) as db:
        scope = resolve_scope(
            cfg, db, declared=declared, registry=registry, pass_name=pass_name, session_id=session_id
        )
        found = check_rows(cfg, db, scope, template=template)
    # A NAMED LANDING WHOSE EVERY ROW HAS LEFT THE COLLECTION REFUSES TOO.
    if found.verdict == NOTHING and scope.kind in (SCOPE_PASS, SCOPE_SESSION):
        raise refuse(
            "analysis-check-landing-unknown",
            f"the {scope.kind} {scope.name!r} is recorded as landed, and every one of its "
            f"{len(found.rows)} row(s) has left the collection, so there is nothing of it "
            f"left to check",
            origin=_ORIGIN,
            detail={"kind": scope.kind, "name": scope.name, "gone": len(found.rows)},
        )
    return found


__all__: Sequence[str] = (
    "ABSENT",
    "ANALYSED",
    "CONSTANT",
    "DONE",
    "DYN_VALUE",
    "EXTENDED_SUFFIX",
    "GONE",
    "KEY_EQUAL",
    "KEY_FAR",
    "KEY_ONE_STEP",
    "KEY_UNKEYED",
    "MISSING",
    "NOTHING",
    "NOT_ANALYSED",
    "NOT_READ",
    "READ",
    "SCOPE_ANALYZE",
    "SCOPE_LIBRARY",
    "SCOPE_PASS",
    "SCOPE_SESSION",
    "SCOPE_UNANALYSED",
    "SUSPECT",
    "TEMPO_TOLERANCE",
    "UNREADABLE",
    "VARIABLE",
    "VOCAL_FRAME_SAMPLES",
    "VOCAL_HEADER_LENGTH",
    "VOCAL_SAMPLE_RATE",
    "VOCAL_STRENGTHS",
    "WAITING",
    "Check",
    "Grid",
    "Row",
    "Scope",
    "VocalReading",
    "check",
    "check_rows",
    "dyn_marked",
    "extended_file",
    "file_voxlevel",
    "find_tag",
    "grid_ticks",
    "head_key",
    "head_tempo",
    "key_relation",
    "library_scope",
    "read_grid",
    "read_row",
    "read_vocal",
    "reference_tempo",
    "resolve_scope",
    "row_vocal",
    "tempo_differs",
    "vocal_frames",
    "vox_marked",
)
