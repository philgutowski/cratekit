"""Write a row's genre from its file where the two disagree (R-816).

WHAT IT WRITES ON A ROW IS ``GenreID`` AND NOTHING ELSE, planned by
:func:`cratekit.write.metadata.plan_genre_retag` and applied by
:func:`cratekit.tagging.retag.apply_library`, then read back from SQL: the genre
must be the file's word and no other column but bookkeeping may move. The one
file it writes is a row changed by hand's, below: its genre and hand mark, in
:func:`copy_files`. A genre lookup row is linked, never created.

EVERY DISAGREEMENT IS READ AS THE ROW LAGGING ITS FILE, except a row changed
by hand in rekordbox (below), a row held out,
a too coarse file word against a specific row word, a file with several genres,
and a word with no lookup row, each listed with its reason and left. Every live
row lands in exactly one outcome, zero filled, an unreadable file apart from a
blank one. ``cratekit.intake.native`` has a ``plan_rows`` and ``apply_rows``
that mean something else.

A ROW CHANGED BY HAND IN REKORDBOX IS NEVER WRITTEN OVER (U1026). A row that
differs from its file and from its baseline (:mod:`cratekit.write.row_baseline`)
is ``changed-by-hand``: its word is copied to its file with the hand mark
(:mod:`cratekit.write.hand_marks`), the file's old genre and mark kept in the
session record first, as ``tag set`` keeps them, so a restore puts the file
back. A hand row made blank, or whose file holds several genres, is only left,
since a copy would lose what a restore cannot put back. A differing row with no baseline is
judged as before and counted ``unjudged``. The plan's read records the rows that
agree or are left; the apply records what it wrote and copied, so the two
invocations of a gate digest equal.

Layer: modules. It opens no database of its own and names no verb.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
from contextlib import nullcontext
from dataclasses import dataclass, replace
from datetime import date
from pathlib import Path
from types import MappingProxyType
from typing import Any

from cratekit.adopt import collection, genre_moves
from cratekit.adopt import scan as adopt_scan
from cratekit.adopt.plan import Placements
from cratekit.cli.output import digest_of
from cratekit.core import (
    config,
    convergence,
    locations,
    rb_writer,
    session,
    tags,
    taxonomy,
    tree_registry,
)
from cratekit.core.cause import refuse
from cratekit.core.exit_codes import Remedy
from cratekit.intake import file_steps
from cratekit.tagging import file_half, retag
from cratekit.write import hand_marks, metadata, row_baseline, row_defaults, trees

#: The name a session record carries for this write.
WORKFLOW = "tag-rows"

#: What the write is filed under in a session record's change summary, a stable
#: identifier for the reason ``cratekit.write.metadata_cli.CHANGE_KEY`` gives.
CHANGE_KEY = "content.genre"

#: The outcomes, in the order a summary lists them.
AGREE = "agree"
WRITE = "write"
HELD_OUT = "held-out"
#: A row whose genre differs from its file and from what Cratekit last left or
#: saw on it: changed by hand in rekordbox (U1026).
CHANGED_BY_HAND = "changed-by-hand"
FILE_TOO_COARSE = "file-too-coarse"
FILE_MULTI_VALUED = "file-multi-valued"
GENRE_UNKNOWN = "genre-unknown"
FILE_BLANK = "file-blank"
FILE_UNREADABLE = "file-unreadable"
FILE_ONLINE_ONLY = "file-online-only"
FILE_MISSING = "file-missing"
PATH_UNMAPPED = "path-unmapped"
NO_PATH = "no-path"

OUTCOMES: tuple[str, ...] = (
    AGREE, WRITE, HELD_OUT, CHANGED_BY_HAND, FILE_TOO_COARSE, FILE_MULTI_VALUED, GENRE_UNKNOWN, FILE_BLANK,
    FILE_UNREADABLE, FILE_ONLINE_ONLY, FILE_MISSING, PATH_UNMAPPED, NO_PATH,
)

#: The outcomes of a row that differs from its file and is left, each an item.
#: A row changed by hand is kept on its own line (U1026), since its file may be written.
LEFT: tuple[str, ...] = (HELD_OUT, FILE_TOO_COARSE, FILE_MULTI_VALUED, GENRE_UNKNOWN)

#: The outcomes in which the file's genre was never learned, named apart.
UNREAD: tuple[str, ...] = (FILE_UNREADABLE, FILE_ONLINE_ONLY, FILE_MISSING, PATH_UNMAPPED, NO_PATH)

#: What the census's answers about a row's file count as; a new one reads as
#: unreadable until named.
_PROBED: Mapping[adopt_scan.Readability, str] = MappingProxyType(
    {
        adopt_scan.Readability.UNMAPPED: PATH_UNMAPPED,
        adopt_scan.Readability.MISSING: FILE_MISSING,
        adopt_scan.Readability.UNREADABLE: FILE_UNREADABLE,
        adopt_scan.Readability.ONLINE_ONLY: FILE_ONLINE_ONLY,
        adopt_scan.Readability.NOT_A_PATH: NO_PATH,
    }
)

#: What an item whose row is not written says it does.
LEAVE = "leave"

#: What an item does whose row was changed by hand: its word is copied to its
#: file with the hand mark, and the row is not written.
COPY = "copy-to-file"

#: Where the session record keeps each copied file's genre and hand mark before
#: the copy, the key ``tag set`` keeps them under, which a restore reads
#: (``cratekit.core.restore_tags.GENRE_RECORD_KEY``).
RECORD_KEY = "genre_set_before"

#: The entry key of a file's hand mark in that record.
MARK_KEY = "genrehand"

#: How many word pairs a summary names.
NAMED_PAIRS = 5

_ORIGIN = ("tagging", "rows")


@dataclass(frozen=True, slots=True)
class Item:
    """One row whose word differs from a non blank word on its file: a write's
    ``genre_id``, or a left or copied row's ``reason``."""

    content_id: str
    path: str
    row: str
    file: str
    action: str
    reason: str = ""
    genre_id: str = ""
    #: The genre folder a written row leaves, which ``adopt move`` takes it out
    #: of (U1117, :func:`cratekit.adopt.genre_moves.bucket_left`), or empty.
    leaves: str = ""
    #: The bucket its new word names, which a recorded move no longer leaves.
    into: str = ""

    def digested(self) -> dict[str, str]:
        """What the digest covers: what is written, why a row is not, and the
        folder a written row leaves, where it leaves one."""
        digested = {
            "content_id": self.content_id,
            "row": self.row,
            "file": self.file,
            "action": self.action,
            "reason": self.reason,
            "genre_id": self.genre_id,
        }
        return {**digested, "leaves": self.leaves} if self.leaves else digested

    def to_json(self) -> dict[str, str]:
        """The item as the gate shows it, with the file it was read from."""
        return {**self.digested(), "path": self.path}


class Tallied:
    """What a plan of items and zero filled outcome counts answers, ``tag suggest``'s too."""

    __slots__ = ()

    @property
    def writes(self) -> tuple[Any, ...]:
        return tuple(item for item in self.items if item.action == WRITE)

    @property
    def copies(self) -> tuple[Any, ...]:
        """The rows changed by hand whose word is copied to their file (U1026)."""
        return tuple(item for item in self.items if item.action == COPY)

    @property
    def rows(self) -> int:
        """Every live row the walk counted."""
        return sum(self.counts.values())

    @property
    def unread(self) -> int:
        """Rows whose file's genre was never learned."""
        return sum(self.counts[name] for name in UNREAD)


@dataclass(frozen=True, slots=True)
class RowsPlan(Tallied):
    """Every differing row, the count of every outcome, and the write itself."""

    items: tuple[Item, ...]
    counts: Mapping[str, int]
    changes: metadata.Plan
    #: ``--leave`` identifiers naming no differing row, shown and digested, since
    #: a mistyped one is a row the person meant to hold and the plan writes.
    leave_unmatched: tuple[str, ...] = ()
    #: Rows to be written that had no baseline to judge a hand change by, so
    #: were judged as before U1026; shown and digested, so a first run says how
    #: many writes it could not judge.
    unjudged: int = 0
    #: The word each agreeing or left row was seen with, which the plan's read
    #: records; never a row to be written or copied, so the next read of an
    #: unapplied plan judges every row as this one did.
    seen: Mapping[str, str] = MappingProxyType({})

    def unknown_words(self) -> list[tuple[str, int]]:
        """The file words with no lookup row, each with its rows, largest first."""
        seen = Counter(item.file for item in self.items if item.reason == GENRE_UNKNOWN)
        return sorted(seen.items(), key=lambda entry: (-entry[1], entry[0]))

    @property
    def digest(self) -> str:
        """The fingerprint an approval is bound to: the items and the counts and
        NOTHING THAT NAMES A COPY, no path and no time, so a rehearsal on a copy
        digests equal to the live plan."""
        return digest_of(
            {
                "kind": WORKFLOW,
                "items": [item.digested() for item in self.items],
                "counts": dict(self.counts),
                "leave_unmatched": list(self.leave_unmatched),
                "unjudged": self.unjudged,
            }
        )

    def pairs(self, limit: int = NAMED_PAIRS) -> list[dict[str, Any]]:
        """The most common (row word, file word) pairs among the writes."""
        seen = Counter((item.row, item.file) for item in self.writes)
        ordered = sorted(seen.items(), key=lambda entry: (-entry[1], entry[0]))
        return [{"row": row, "file": file, "rows": rows} for (row, file), rows in ordered[:limit]]


@dataclass(frozen=True, slots=True)
class Written(row_defaults.RowsWritten):
    """What one apply did, and what the database says afterwards; see :func:`judge`.
    ``copied`` names each hand row whose word its file now carries with the hand
    mark, read back; ``not_copied`` each that was not, with why (U1026)."""

    copied: tuple[str, ...] = ()
    not_copied: tuple[str, ...] = ()


def _no_energy(path: Path) -> int | None:
    """The energy reader the census is handed: this walk does not route, so it
    opens nothing."""
    del path
    return None


def scanned(
    cfg: config.Config,
    mapped: Mapping[str, Any],
    declared: taxonomy.Taxonomy,
    probe: Callable[[Path], adopt_scan.Readability],
) -> Iterable[adopt_scan.ScannedTrack]:
    """Adoption's census over the mapped rows, the walk ``tag rows``, ``tag
    suggest`` and ``tag backlog`` share, its probe handed through. Not confined
    to the library root, since it files nothing (U956)."""
    return adopt_scan.scan_rows(
        collection.collection_rows(mapped.values()),
        declared,
        root=Path(cfg.library.root),
        prefix_map=locations.prefix_rules(cfg.resolved_prefix_map()),
        probe=probe,
        energy_reader=_no_energy,
        second_reader=adopt_scan.NO_SECOND_GENRE,
        confine_to_root=False,
    )


def _file_word(path: Path) -> tuple[str, str]:
    """The file's genre, or why it has none: (word, outcome). The first non empty
    value on every container, ID3's null joined values split."""
    try:
        text = tags.read_tags_checked(path, ("genre",))["genre"] or ""
    except tags.TagReadFailed:
        return "", FILE_UNREADABLE
    word = next((part.strip() for part in text.split("\x00") if part.strip()), "")
    return word, ("" if word else FILE_BLANK)


def _file_words(path: Path) -> tuple[str, ...]:
    """Every genre value the file holds, when it holds more than one, else empty;
    asked again only of a differing row, since :func:`_file_word` reads the first."""
    values = tags.read_tag_values(path, "genre") or ()
    words = tuple(word for word in (value.strip() for value in values) if word)
    return words if len(words) > 1 else ()


def _protected(declared: taxonomy.Taxonomy, row_word: str, file_word: str) -> bool:
    """A too coarse file word does not replace a specific (non blank, not too
    coarse) word on the row; a blank or catch all row is written."""
    return (
        declared.is_too_coarse_as_source(file_word)
        and bool(row_word)
        and not declared.is_too_coarse_as_source(row_word)
    )


def plan_rows(
    cfg: config.Config,
    db: Any,
    declared: taxonomy.Taxonomy,
    *,
    leave: Iterable[str] = (),
    probe: Callable[[Path], adopt_scan.Readability] = adopt_scan.probe_readability,
    held: Placements | None = None,
) -> RowsPlan:
    """Walk the collection once and sort every live row into one outcome.

    THE WALK IS ADOPTION'S CENSUS, :func:`scanned`, which reads no bytes to probe.
    ``leave`` names rows held out, one naming no differing row carried. Items are
    sorted by content identifier, and only values are returned, so the handle may
    be a read one closed before the gate. ``held`` is the tree as adoption reads
    it, which says the genre folder each written row leaves (U1117); with none
    given, no row is asked, and with one unread every row records its old folder.
    """
    held_out = frozenset(str(content_id) for content_id in leave)
    counts = dict.fromkeys(OUTCOMES, 0)
    baseline = row_baseline.read(cfg, db)
    mapped = {str(row.ID): row for row in db.get_content()}
    differing: dict[str, tuple[Any, str, str, str]] = {}
    items: list[Item] = []
    seen: dict[str, str] = {}
    unjudged: set[str] = set()

    census = scanned(cfg, mapped, declared, probe)
    for track in census:
        content_id = track.content_id
        if track.readability is not adopt_scan.Readability.READABLE or track.path is None:
            counts[_PROBED.get(track.readability, FILE_UNREADABLE)] += 1
            continue
        path = Path(track.path)
        file_word, outcome = _file_word(path)
        if outcome:
            counts[outcome] += 1
            continue
        row_word = track.genre.strip()
        if row_word == file_word:
            counts[AGREE] += 1
            seen[content_id] = row_word
            continue
        verdict = row_baseline.Verdict.UNJUDGED
        if content_id not in held_out:
            verdict = baseline.judge(row_baseline.GENRE, content_id, row_word)
            if verdict is row_baseline.Verdict.UNJUDGED:
                unjudged.add(content_id)
        if verdict is row_baseline.Verdict.HAND:
            # NEVER WRITTEN OVER, AND NOT RECORDED: it stays a hand row until
            # its copy reads back. A word made blank is only left.
            counts[CHANGED_BY_HAND] += 1
            action = COPY if row_word and not _file_words(path) else LEAVE
            items.append(Item(content_id, str(path), row_word, file_word, action, CHANGED_BY_HAND))
            continue
        reason = ""
        if content_id in held_out:
            reason = HELD_OUT
        elif _protected(declared, row_word, file_word):
            reason = FILE_TOO_COARSE
        else:
            several = _file_words(path)
            if several:
                reason, file_word = FILE_MULTI_VALUED, "; ".join(several)
        if reason:
            counts[reason] += 1
            items.append(Item(content_id, str(path), row_word, file_word, LEAVE, reason=reason))
            if reason != HELD_OUT:
                seen[content_id] = row_word
            continue
        differing[content_id] = (mapped[content_id], str(path), row_word, file_word)

    changes = metadata.plan_genre_retag(
        [entry[0] for entry in differing.values()],
        {content_id: entry[3] for content_id, entry in differing.items()},
        db=db,
    )
    linked = {change.content_id: str(change.new) for change in changes.changes}

    for content_id, (_row, path, row_word, file_word) in differing.items():
        genre_id = linked.get(content_id)
        if genre_id is None:
            counts[GENRE_UNKNOWN] += 1
            items.append(Item(content_id, path, row_word, file_word, LEAVE, reason=GENRE_UNKNOWN))
            seen[content_id] = row_word
            continue
        counts[WRITE] += 1
        items.append(
            Item(
                content_id, path, row_word, file_word, WRITE, genre_id=genre_id,
                **_moved(declared, file_word, row_word, content_id, held),
            )
        )
    items.sort(key=lambda item: item.content_id)
    listed = {item.content_id for item in items}
    return RowsPlan(
        items=tuple(items),
        counts=MappingProxyType(counts),
        changes=changes,
        leave_unmatched=tuple(sorted(held_out - listed)),
        unjudged=len(unjudged & set(linked)),
        seen=MappingProxyType(seen),
    )


def _moved(
    declared: taxonomy.Taxonomy,
    genre: str,
    row_word: str,
    content_id: str,
    held: Placements | None,
) -> dict[str, str]:
    """The folder a row written ``genre`` over ``row_word`` leaves and the one it
    files into, as :mod:`cratekit.adopt.genre_moves` asks; none with no tree asked."""
    if held is None:
        return {}
    return {
        "leaves": genre_moves.bucket_left(declared, genre, row_word, content_id, held),
        "into": genre_moves.named_bucket(declared, genre),
    }


def moved_out_of(writes: Iterable[Item]) -> dict[str, frozenset[str]]:
    """The genre folder each written row leaves, none where it leaves none: what
    :func:`cratekit.adopt.genre_moves.record` is given. EVERY ROW IS NAMED, so a
    row given back the genre of a folder it still waits to leave spends that
    entry (U339)."""
    return {item.content_id: frozenset({item.leaves} - {""}) for item in writes}


def narrowed(plan: RowsPlan, keep: Iterable[str]) -> RowsPlan:
    """The plan with every write not named in ``keep`` held out, as ``--leave``
    holds it, for ``tag campaign`` (U294). Pure."""
    kept = frozenset(str(content_id) for content_id in keep)
    held = {item.content_id for item in plan.writes if item.content_id not in kept}
    # A ROW CHANGED BY HAND IS LEFT, NEVER COPIED, unless it is named (U1026).
    unpicked = {item.content_id for item in plan.copies if item.content_id not in kept}
    if not held and not unpicked:
        return plan
    items = tuple(
        Item(item.content_id, item.path, item.row, item.file, LEAVE, reason=HELD_OUT)
        if item.content_id in held
        else replace(item, action=LEAVE)
        if item.content_id in unpicked
        else item
        for item in plan.items
    )
    counts = dict(plan.counts)
    counts[WRITE] -= len(held)
    counts[HELD_OUT] += len(held)
    changes = metadata.Plan(
        owner=plan.changes.owner,
        changes=tuple(change for change in plan.changes.changes if change.content_id not in held),
        skipped=plan.changes.skipped,
    )
    return RowsPlan(
        items=items,
        counts=MappingProxyType(counts),
        changes=changes,
        leave_unmatched=plan.leave_unmatched,
        unjudged=plan.unjudged,
        seen=plan.seen,
    )


def _genre_names(db: Any) -> dict[str, str]:
    """Every genre lookup row's name by identifier, from SQL."""
    from sqlalchemy import text

    result = db.session.execute(text("SELECT ID, Name FROM djmdGenre"))
    return {str(row[0]): str(row[1] or "").strip() for row in result}


def judge(
    writes: Sequence[Item],
    before: Mapping[str, Mapping[str, Any]],
    after: Mapping[str, Mapping[str, Any]],
    names: Mapping[str, str],
) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """What the read back found wrong: (wrong, moved), a row not carrying its
    file's word, and one with another column than the genre or bookkeeping changed."""
    wrong: list[str] = []
    moved: list[str] = []
    for item in writes:
        was, now = before.get(item.content_id), after.get(item.content_id)
        if was is None or now is None:
            wrong.append(f"{item.content_id}: the row could not be read")
            continue
        word = names.get(str(now.get("GenreID") or ""), "")
        if word != item.file:
            wrong.append(f"{item.content_id}: reads {word!r}, the file says {item.file!r}")
        changed = sorted(
            column
            for column in now
            if column != "GenreID"
            and column not in rb_writer.BOOKKEEPING_COLUMNS
            and now[column] != was.get(column)
        )
        if changed:
            moved.append(f"{item.content_id}: {', '.join(changed)}")
    return tuple(wrong), tuple(moved)


def _row_word(db: Any, content_id: str, names: Mapping[str, str]) -> str | None:
    """The word one live row carries on the write handle, or None for a row gone."""
    row = db.get_content(ID=content_id)
    if row is None or trees.soft_delete_marker(row):
        return None
    return names.get(str(getattr(row, "GenreID", None) or ""), "")


def befores(copies: Sequence[Item]) -> list[dict[str, str]]:
    """Each copied file's genre and hand mark as they stand, for the session
    record, in ``tag set``'s form; a mark that cannot be read is kept as none,
    so a restore clears the mark the copy made."""
    return [
        {
            "content_id": item.content_id,
            "path": item.path,
            "genre": item.file,
            MARK_KEY: hand_marks.read_mark(Path(item.path), "genre") or "",
        }
        for item in copies
    ]


def copy_files(
    db: Any, copies: Sequence[Item], names: Mapping[str, str], *, on: date,
    noting: file_steps.Noting = nullcontext,
) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """Copy each hand row's word to its file with the hand mark for ``on``, then
    read both back: (copied, not copied with why). EACH ROW AND FILE IS READ
    AGAIN FIRST, and one no longer as the plan read it is named and left, so a
    word a person changed again is never copied stale. Nothing raises for one.
    REFUSED WHILE A REHEARSAL HOLDS THE FILE HALF (U1179). Each write runs inside
    ``noting`` of its file."""
    file_half.assert_free(len(copies))
    copied: list[str] = []
    missed: list[str] = []
    for item in copies:
        path = Path(item.path)
        if _row_word(db, item.content_id, names) != item.row:
            missed.append(f"{item.content_id}: its row changed since the plan")
            continue
        word, outcome = _file_word(path)
        # A SECOND GENRE ADDED SINCE THE PLAN would be lost, and its record
        # keeps the first alone, so the file is named and left.
        if outcome == FILE_UNREADABLE or word != item.file or _file_words(path):
            missed.append(f"{item.content_id}: its file changed since the plan")
            continue
        stamp = hand_marks.stamp(on)
        with noting(path):
            wrote = tags.write_tags(path, {"genre": item.row, hand_marks.mark_of("genre"): stamp})
        if not wrote:
            missed.append(f"{item.content_id}: its file could not be written")
            continue
        if _file_word(path)[0] != item.row or hand_marks.read_mark(path, "genre") != stamp:
            missed.append(f"{item.content_id}: its file does not read back as copied")
            continue
        copied.append(item.content_id)
    return tuple(copied), tuple(missed)


def _empty(value: Any) -> bool:
    return value in rb_writer.FIELD_EMPTIES["GenreID"]


def assert_rows_as_planned(plan: RowsPlan, mapped: Mapping[str, Any]) -> None:
    """Refuse, writing nothing, when a row to be written no longer carries the
    genre the plan read or is no longer live, read on the write handle's rows."""
    moved: list[str] = []
    for change in plan.changes.changes:
        row = mapped.get(change.content_id)
        if row is None or trees.soft_delete_marker(row):
            moved.append(f"{change.content_id}: no longer a live row")
            continue
        held, planned = getattr(row, "GenreID", None), change.current
        if (_empty(held) and _empty(planned)) or str(held) == str(planned):
            continue
        moved.append(f"{change.content_id}: its genre changed since the plan")
    if moved:
        raise refuse(
            "decision-stale",
            f"{len(moved)} of {len(plan.changes.changes)} row(s) to be written are "
            f"not as the plan read them, so nothing was written: " + row_defaults.named(moved),
            steps=("run the verb again and approve the plan as it is now",),
            origin=_ORIGIN,
            detail={"moved": moved},
        )


def apply_rows(
    cfg: config.Config,
    db: Any,
    plan: RowsPlan,
    *,
    analysis_roots: Iterable[Path | str],
    workflow: str = WORKFLOW,
    narrow: Callable[[RowsPlan, file_steps.Noting], RowsPlan] | None = None,
    files: bool = True,
) -> Written:
    """Write the plan's genres, commit behind the guard, and read them back.

    THE SESSION SPINE IS CALLED, NOT REBUILT, the rows checked and an out of band
    restore looked for first. Nothing is read between the first set and the commit.
    The caller judges the read back once the session closed, so a refusal leaves
    the capture as the undo. ``narrow`` runs inside the session before the first
    set and answers the part to write; ``tag suggest`` writes its files there,
    each inside the noting it is handed. EACH FILE WRITTEN IS NOTED in this
    session's record, for a rehearsal that watches the folder beside it
    (:mod:`cratekit.intake.file_steps`).

    ``files`` is False only for A REHEARSAL ON A COPY OF THE DATABASE (U1179),
    whose rows name the library's own files: no hand row's word is copied to its
    file, and the copies are reported neither made nor missed.
    """
    watched = [Path(root) for root in analysis_roots]
    if not watched:
        raise ValueError(
            "analysis_roots is empty, so the analysis-file watch would watch nothing "
            "and this session would report itself clean whatever happened to the "
            "library's grids; name the roots this write could touch"
        )
    writes = plan.writes
    content_ids = [item.content_id for item in writes]
    mapped = row_defaults.read_mapped(db, content_ids)
    assert_rows_as_planned(plan, mapped)
    # A BASELINE THIS WRITE COULD NOT RECORD INTO REFUSES NOW, never after the
    # commit (U1026): ``tag suggest`` plans without reading it.
    row_baseline.assert_readable(cfg)
    # THE EVIDENCE IS READ BEFORE IT IS REPLACED: a fingerprint recorded over a
    # restored database would leave the trees it emptied unmarked.
    convergence.detect_out_of_band_restore(cfg, db, tree_registry.read(cfg))
    with (
        session.assert_gates(
            cfg, workflow=workflow, analysis_roots=watched, keep=session.Keep.RECORD
        ) as gates,
        rb_writer.commit_witness(db) as witness,
    ):
        # BEFORE THE CAPTURE IS ATTACHED, WHICH PERSISTS THE RECORD: every
        # copied file's old genre and mark are on disk before the first copy.
        if plan.copies:
            gates.record.detail[RECORD_KEY] = befores(plan.copies)
        record, capture = trees.attached_capture(gates, cfg, db)

        noting = file_steps.noting(cfg, record)
        if narrow is not None:
            plan = narrow(plan, noting)
            writes = plan.writes
            content_ids = [item.content_id for item in writes]
        names = _genre_names(db)
        copied, not_copied = (
            copy_files(db, plan.copies, names, on=date.today(), noting=noting) if files else ((), ())
        )
        before = row_defaults.read_columns(db, content_ids)
        written = 0
        try:
            report = retag.apply_library(retag.LibraryPlan(plan=plan.changes), mapped)
            written = len(report.written)
            # AFTER THE CAPTURE AND BEFORE THE COMMIT, so a restore takes them
            # back with the rows (U1117, U339's order).
            genre_moves.record(
                cfg, moved_out_of(writes), into={item.content_id: item.into for item in writes}
            )
            rb_writer.commit_guarded(db)
        except BaseException:
            trees.rollback_quietly(db)
            # AN EXCEPTION IS NOT PROOF NOTHING LANDED. The witness is the
            # engine's own answer, for the reason the membership writer gives.
            if witness.landed:
                row_defaults.record_commit(record, CHANGE_KEY, written, cfg)
            raise
        # RECORDED THE INSTANT THE COMMIT RETURNS.
        row_defaults.record_commit(record, CHANGE_KEY, written, cfg)
        convergence.record_fingerprint(cfg, db)

        after = row_defaults.read_columns(db, content_ids)
        names = _genre_names(db)
        session_id = record.session_id
        wrong, moved = judge(writes, before, after, names)
        # AFTER THE COMMIT AND AFTER THE CAPTURE, so a restore takes it back.
        # A hand row not copied is not recorded, so it stays a hand row.
        row_baseline.record_genres(cfg, db, [*content_ids, *copied])

    # The process wide collection cache holds the words as they were.
    collection.reset_cache()
    return Written(
        session_id=session_id,
        written=written,
        read_back=len(writes) - len(wrong),
        wrong=wrong,
        moved=moved,
        copied=copied,
        not_copied=not_copied,
    )


def assert_read_back(written: Written) -> None:
    """Refuse when the database does not say what the plan said it would, naming
    the session that undoes the durable write."""
    if not written.wrong and not written.moved:
        return
    undo = (
        f"the write is durable; restore session {written.session_id} to undo it",
    )
    if written.moved:
        raise refuse(
            "whitelist-violation",
            "a row written for its genre has another column changed after the "
            "commit, which the guard should have refused before it: "
            + row_defaults.named(written.moved),
            remedy=Remedy.REPORT_DEFECT,
            steps=undo,
            origin=_ORIGIN,
            detail={"moved": list(written.moved), "session": written.session_id},
        )
    raise refuse(
        "internal-error",
        f"{len(written.wrong)} of {written.written} row(s) written do not read "
        f"back as their file's genre: " + row_defaults.named(written.wrong),
        remedy=Remedy.REPORT_DEFECT,
        steps=undo,
        origin=_ORIGIN,
        detail={"wrong": list(written.wrong), "session": written.session_id},
    )


__all__ = [
    "AGREE", "CHANGED_BY_HAND", "CHANGE_KEY", "COPY", "FILE_BLANK", "FILE_MISSING", "FILE_MULTI_VALUED", "FILE_ONLINE_ONLY",
    "FILE_TOO_COARSE", "FILE_UNREADABLE", "GENRE_UNKNOWN", "HELD_OUT", "LEAVE", "LEFT",
    "NAMED_PAIRS", "NO_PATH", "OUTCOMES", "PATH_UNMAPPED", "UNREAD", "WORKFLOW", "WRITE", "Item",
    "RowsPlan", "Tallied", "Written", "apply_rows", "assert_read_back", "assert_rows_as_planned",
    "befores", "copy_files", "judge", "narrowed", "plan_rows", "scanned",
]
