"""``crate audit vocals``: which tracks in the whole collection are not vocal tagged right (U1017).

``metadata mytags-vocals`` plans the rows it would tag and says nothing of a row
it would not touch. This reads every active row of a disposable copy of the
database, its file's ``voxlevel`` and whether it carries the ``vox`` My Tag, and
sorts each into one kind by the tagger's own answer, ``vocal_tag_values`` at
``vocal_cut`` with the row's standing hand answer (U999), so the two read a
row alike (a ``vox`` association rekordbox marked removed aside, which the
tagger reads as present and this as absent, R-2063):

- ``agrees``: the tag is what the tagger would give it;
- ``untagged-vocal``: the level clears the cut and the row carries no ``vox``;
- ``tagged-under-cut``: the row carries ``vox`` and its level is under the cut;
- ``no-level``: the file carries no vocal level, so nothing can say yet;
- ``hand-differs``: a person's standing answer and the tag disagree;
- ``no-file``: no file was found for the row, so no level could be read;
- ``file-unreadable``: its file was found and its tags could not be read.

A hand answer is read first, as the tagger reads it, so a row a person decided
needs no level and a hand answer the tag honours is never listed.

A ``no-level`` row names rekordbox's own vocal reading (U1031), read as
``crate analyze adopt`` reads it (:func:`cratekit.intake.rekordbox_check.row_vocal`):
``read``, with the level it would take at the strength floor, whether that
clears rekordbox's cut, and ``crate analyze adopt --library`` as the verb that
gives it; ``outside-root``, read but its file outside the library root, which
adopt leaves by adoption's own test (U956); or why there is none,
``not-analysed``, ``absent`` (analysed with Vocal off), ``missing`` or
``unreadable``. The summary counts them under
``no_level``. Only a ``no-level`` row's analysis file is read. Every kind
but ``agrees`` is listed by artist, title and content id, and the summary
counts all seven.

WRITES NOTHING: a copy of the database, read, each file's vocal level, read,
and each ``no-level`` row's extended analysis file, read. It refuses while rekordbox or its agent runs, and when most rows record
an unmapped path, with ``metadata mytags-vocals``'s cause.

Layer: modules, so it reads the swipe answers store (KTD23) through
:func:`cratekit.vocals.mytags.hand_answers`, gated by the vocals module.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from cratekit.adopt import scan as adopt_scan
from cratekit.cli import output
from cratekit.cli.output import Envelope, load_config
from cratekit.core import config, rb_writer, tags
from cratekit.core.cause import Outcome
from cratekit.intake import analyzed
from cratekit.intake import rekordbox_check as rc
from cratekit.modules import audit_listing
from cratekit.vocals import mytags
from cratekit.write import metadata_cli, trees, vox_tag

_ORIGIN = ("vocals", "audit")

AGREES = "agrees"
UNTAGGED_VOCAL = "untagged-vocal"
TAGGED_UNDER_CUT = "tagged-under-cut"
NO_LEVEL = "no-level"
HAND_DIFFERS = "hand-differs"
NO_FILE = "no-file"
FILE_UNREADABLE = "file-unreadable"

KINDS: tuple[str, ...] = (
    AGREES, UNTAGGED_VOCAL, TAGGED_UNDER_CUT, NO_LEVEL, HAND_DIFFERS, NO_FILE, FILE_UNREADABLE,
)
#: The kinds a person acts on, in the order they are listed.
LISTED: tuple[str, ...] = (
    HAND_DIFFERS, UNTAGGED_VOCAL, TAGGED_UNDER_CUT, NO_LEVEL, FILE_UNREADABLE, NO_FILE,
)

#: What rekordbox read on a ``no-level`` row (U1031): its reading, or why none.
NOT_ANALYSED = "not-analysed"
#: Read, and its file outside the library root, which ``analyze adopt`` never writes.
OUTSIDE_ROOT = "outside-root"
READINGS: tuple[str, ...] = (
    rc.READ, OUTSIDE_ROOT, NOT_ANALYSED, rc.ABSENT, rc.MISSING, rc.UNREADABLE,
)

#: How many rows a run lists before it says it stopped, as ``audit coverage``.
DEFAULT_LIMIT = 200


@dataclass(frozen=True, slots=True)
class Row(audit_listing.Sorted):
    """One active row, its kind, and what it was sorted by."""

    level: int | None = None
    tagged: bool = False
    hand: str | None = None
    #: A ``no-level`` row's reading state, empty on every other kind (U1031).
    reading: str = ""
    #: The level rekordbox's reading gives at the strength floor, when read.
    rekordbox_level: int | None = None
    #: Why a ``no-level`` row has no reading of rekordbox's.
    why: str = ""


@dataclass(frozen=True, slots=True)
class VocalAudit:
    """Every active row sorted, the cut it was sorted by, and how the collection resolved."""

    totals: metadata_cli.ResolutionTotals
    cut: float | None = None
    rows: tuple[Row, ...] = ()


def classify(
    *,
    level: int | None,
    tagged: bool,
    hand: str | None,
    resolved: bool,
    cut: float,
    readable: bool = True,
    detector: str | None = None,
) -> str:
    """The kind of one row, pure: the tagger's answer against the tag it carries.

    A hand answer is read first, so a row a person decided needs no file.
    """
    if hand not in (metadata_cli.HAND_YES, metadata_cli.HAND_NO):
        hand = None
    if hand is None and not resolved:
        return NO_FILE
    if hand is None and not readable:
        return FILE_UNREADABLE
    if hand is None and level is None:
        return NO_LEVEL
    wants = metadata_cli.VALUE_VOX in metadata_cli.vocal_tag_values(
        level, None, cut, hand, detector=detector
    )
    if wants == tagged:
        return AGREES
    if hand is not None:
        return HAND_DIFFERS
    return UNTAGGED_VOCAL if wants else TAGGED_UNDER_CUT


def reading_state(*, analysed: bool, reading: rc.VocalReading | None) -> str:
    """What rekordbox read on one ``no-level`` row, pure: not analysed, or the reading's state."""
    if not analysed or reading is None:
        return NOT_ANALYSED
    return reading.state


def _with_reading(cfg: config.Config, row: Row, content: Any, path: Path | None) -> Row:
    """A ``no-level`` row with rekordbox's reading, as adopt reads it; any other as it is.

    A FILE OUTSIDE THE ROOT IS NAMED SO (review round one): adopt leaves it by
    adoption's own test, so the audit never promises a level adopt does not write."""
    if row.kind != NO_LEVEL:
        return row
    judged = analyzed.judge(row.content_id, content)
    analysed = judged.action == analyzed.CLEAR
    reading = rc.row_vocal(cfg, content) if analysed else None
    state = reading_state(analysed=analysed, reading=reading)
    if state != rc.READ or reading is None:
        return replace(row, reading=state, why=judged.why if reading is None else reading.why)
    # ROUNDED AS ADOPT ROUNDS IT (``head_vocal.level_of``), so the level named is the one written.
    level = int(round(reading.at(cfg.analysis.rekordbox_vocal_strength)))
    if path is not None and not adopt_scan.within_root(str(path), Path(cfg.library.root)):
        state = OUTSIDE_ROOT
    return replace(row, reading=state, rekordbox_level=level)


def audit(cfg: config.Config, db: Any, hand: Mapping[str, str]) -> VocalAudit:
    """Sort every active row on ``db``. Reads each resolved file's vocal level; writes nothing.

    A majority of unmapped rows returns the totals and no row, read by the
    verb as its refusal, so no file is read for a library that cannot be.
    """
    walk = metadata_cli.survey(cfg, db)
    if walk.totals.majority_unmapped:
        return VocalAudit(walk.totals)
    cut = metadata_cli.vocal_cut(cfg)
    paths: dict[str, Path] = {row.content_id: path for row, path in walk.resolved}
    carrying = vox_tag.vox_tagged(db) or frozenset()
    rows: list[Row] = []
    for content in db.get_content():
        if trees.soft_delete_marker(content):
            continue
        content_id = str(content.ID)
        path = paths.get(content_id)
        readable = path is None or _readable(path)
        # The tagger's own read of the level, so the two never parse it apart.
        level, detector = (
            metadata_cli.read_vocal_level(path) if path is not None and readable else (None, None)
        )
        answer = hand.get(content_id)
        tagged = content_id in carrying
        row = Row(
                content_id=content_id,
                artist=str(getattr(content, "ArtistName", "") or ""),
                title=str(getattr(content, "Title", "") or ""),
                kind=classify(
                    level=level, tagged=tagged, hand=answer, resolved=path is not None,
                    cut=cut, readable=readable, detector=detector,
                ),
                level=level,
                tagged=tagged,
                hand=answer if answer in (metadata_cli.HAND_YES, metadata_cli.HAND_NO) else None,
        )
        rows.append(_with_reading(cfg, row, content, path))
    return VocalAudit(walk.totals, cut, tuple(rows))


def _readable(path: Path) -> bool:
    """Whether the file's tags can be read at all, apart from a level that is absent."""
    try:
        tags.read_tags_checked(path, ("voxlevel",))
    except (tags.TagReadFailed, ValueError):
        return False
    return True


def describe(row: Row, cut: float) -> str:
    """What one listed row says: its level, its tag, and the verb that settles it."""
    tag = "carries vox" if row.tagged else "carries no vox"
    if row.kind == HAND_DIFFERS:
        return f"a person answered {row.hand!r} for its vocals and it {tag}"
    if row.kind == UNTAGGED_VOCAL:
        return (
            f"vocal level {row.level} clears the cut of {cut:g} and it carries no vox; "
            f"crate metadata mytags-vocals --apply tags a row that never carried it"
        )
    if row.kind == TAGGED_UNDER_CUT:
        return f"it carries vox and its vocal level {row.level} is under the cut of {cut:g}"
    if row.kind == NO_LEVEL:
        return f"its file carries no vocal level, and it {tag}; " + _reading(row, cut)
    if row.kind == FILE_UNREADABLE:
        return f"its file's tags could not be read, so its vocal level was not, and it {tag}"
    return f"no file was found for it, so its vocal level was not read, and it {tag}"


def _reading(row: Row, cut: float) -> str:
    """What rekordbox read on a ``no-level`` row, and what gives it that level."""
    if row.rekordbox_level is None:
        return f"rekordbox has no vocal reading for it: {row.why}"
    clears = metadata_cli.clears_vocal_cut(
        row.rekordbox_level, metadata_cli.DETECTOR_REKORDBOX, cut
    )
    held = float(getattr(cut, "rekordbox", cut))
    heard = (
        f"rekordbox heard vocals on {row.rekordbox_level} percent of it, which "
        f"{'clears' if clears else 'is under'} rekordbox's cut of {held:g}; "
    )
    if row.reading == OUTSIDE_ROOT:
        return heard + "its file lies outside the library root, so crate analyze adopt leaves it"
    return heard + "crate analyze adopt --library gives it that level"


def no_level_readings(rows: Sequence[Row]) -> dict[str, int]:
    """How many ``no-level`` rows each reading state holds, every state named."""
    found = dict.fromkeys(READINGS, 0)
    for row in rows:
        if row.kind == NO_LEVEL:
            found[row.reading] += 1
    return found


def build(parser: Any, entry: Any) -> None:
    """Declare the verb: a limit on the list, never on the counts."""
    del entry
    audit_listing.add_limit(parser, DEFAULT_LIMIT)
    parser.set_defaults(_handler=audit_vocals)


def audit_vocals(ctx: Any) -> Envelope:
    """Read a copy of the database, the hand answers and every resolved file's level, and list."""
    cfg = load_config(_ORIGIN)
    with rb_writer.read_only_copy(cfg.library.db_path, cfg=cfg) as db:
        found = audit(cfg, db, mytags.standing_answers(cfg, db))
    cut = found.cut
    data, to_act_on = audit_listing.payload(
        found.rows,
        kinds=KINDS,
        listed=LISTED,
        limit=ctx.args.limit,
        describe=lambda row: describe(row, cut if cut is not None else 0.0),
        noun="vocals",
        summary={
            **found.totals.as_dict(),
            "cut": cut,
            "library": str(cfg.library.root),
            "no_level": no_level_readings(found.rows),
        },
    )
    if found.totals.majority_unmapped:
        return output.from_cause(
            verb=ctx.entry.name,
            run_id=ctx.run.run_id,
            started=ctx.started,
            cause=metadata_cli.majority_unmapped_cause(cfg, found.totals),
            schema=ctx.entry.output_schema,
            data=data,
        )
    return ctx.envelope(data=data, outcome=Outcome.OK if to_act_on else Outcome.NO_OP)


__all__ = [
    "AGREES", "FILE_UNREADABLE", "HAND_DIFFERS", "KINDS", "LISTED", "NOT_ANALYSED", "NO_FILE", "OUTSIDE_ROOT",
    "NO_LEVEL", "READINGS", "TAGGED_UNDER_CUT",
    "UNTAGGED_VOCAL", "Row", "VocalAudit", "audit", "audit_vocals", "build", "classify",
    "describe", "no_level_readings", "reading_state",
]
