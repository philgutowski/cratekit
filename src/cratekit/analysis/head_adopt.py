"""Take rekordbox's key and tempo into a landed track's head, after the visit (U327, U342).

Cratekit stamps a head before rekordbox has analysed anything; this corrects it
afterwards, on Phillip's decision of 2026-11-22 that rekordbox's key and tempo
are the more reliable. **The key is the Key column's**, padded Camelot, and
wins on any difference, one step included. **The tempo is the BPM column's**,
rounded half up, and wins only when the head is more than one beat away.
Only those two spans of the leading head are spliced: every other byte of a
title, the lossy marker and the body included, stays as it was.

**A TITLE WITH NO HEAD IS STAMPED** (U342), so a landing that wrote no head
before the visit still ends with one: rekordbox's key and tempo, both, rendered
by the naming engine (:func:`cratekit.core.naming.stamp_head`) and set before
the whole title, the lossy marker after them as a lossy render places it. Such
a row is planned ``stamped``, apart from the corrected ones. It is never
stamped half: a key without a tempo, or a tempo without a key, leaves the row
named ``no-head-unanswered`` with the half that is missing.

THREE SURFACES, ONE ANSWER: the database ``Title``, the file's title tag (its
own head spliced, so a run stopped after the files is continued by planning
again) and the file's ``initialkey``. THE FILE NAME IS NEVER CHANGED, since no
verb renames a file the collection references; every reader of a head that
would put the file name's old head back reads the title tag's first.

A SECOND ANSWER, BESIDE THE HEAD (U973): a row whose ``.2EX`` carries rekordbox's
Vocal reading takes it into its file's ``voxlevel`` and ``voxdetector``, and
gains the ``vox`` My Tag when it clears rekordbox's cut, in the same file write
and the same guarded commit (:mod:`cratekit.analysis.head_vocal`). A row whose
head is agreed or left still takes its vocal answer; ``--leave`` holds both.

AND A ROW GAINING ``vox`` IS FILED (U1158) into its genre folder's ``with vox``
in that same commit, the places derived as ``route resort`` derives them
(:mod:`cratekit.analysis.head_vox_filing`), only for a row whose file took its
level, adds only, and a place that cannot be made is left and named.

WHAT IS NEVER WRITTEN: ``KeyID``, the BPM column, a grid, a tempo tag or an
average tempo, in any container, and no vocal gender. The tempo appears only
as text in the head, as the naming engine writes it (R17). The content write is
``Title`` and nothing else, under :data:`cratekit.write.metadata.ADOPT_REKORDBOX_HEAD`;
the vocal answer adds a ``vox`` My Tag association and a ``with vox`` membership
and nothing more.

THE SCOPE is ``analyze check``'s: a named pass or landing session, else INBOX /
Analyze. When that playlist is empty the scope is empty, never the check's fall
back to every unanalysed row, so the back catalogue is never in scope unasked.
``--library`` asks for it (U1018): every active row of the collection, planned
by the same rules, save that a file already carrying a vocal level keeps it
unread, so only a row with none takes rekordbox's reading (U1031).

A TITLE WHOSE HEAD THIS ENGINE CANNOT READ IS NAMED (U1018, R-1986, R-1989): a
key and tempo at its front, spaced as the engine writes them, that the parser
does not read leaves it ``head-unread`` rather than stamped again, and a stamp
refused while the title ends like a head is named ``head-at-end``. A head in
another spacing or case, or behind a marker not in square brackets, is not
recognised and is still stamped (R-1986 holds for it). A file outside the library root, by a prefix rule or a path
that climbs out of it, is left ``outside-root`` by adoption's own test (U956).

Layer: modules. It opens no database of its own and names no verb.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from contextlib import nullcontext
from dataclasses import dataclass, replace
from pathlib import Path
from types import MappingProxyType
from typing import Any

from cratekit.adopt import scan as adopt_scan
from cratekit.analysis import agreement, head_vocal, head_vox_filing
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
from cratekit.core.naming import (
    NameTemplate,
    parse_camelot,
    parse_head,
    split_head,
    stamp_head,
)
from cratekit.intake import analyzed, file_steps, native, refill
from cratekit.intake import rekordbox_check as rc
from cratekit.write import metadata, metadata_cli, row_baseline, row_defaults, trees

_ORIGIN = ("analysis", "head_adopt")

#: The name a session record carries for this write, and a digest is kinded by.
WORKFLOW = "analyze-adopt"

#: What the row write is filed under in a session record's change summary.
CHANGE_KEY = "content.title"

#: Where the session record keeps every surface's value before the write, so a
#: restore can put the files back beside the database.
RECORD_KEY = "head_adopt_before"

#: What each row in scope comes to, in the order a summary lists them.
ADOPT = "adopt"
#: A title that carried no head, given one built from rekordbox's key and tempo (U342).
STAMPED = "stamped"
AGREE = "agree"
HELD_OUT = "held-out"
NOT_ANALYSED = "not-analysed"
GONE = "gone"
NO_HEAD = "no-head"
#: A title with no head whose row rekordbox gave no Camelot key or no tempo: never stamped half.
NO_HEAD_UNANSWERED = "no-head-unanswered"
NO_REFERENCE = "no-reference"
TAG_DIFFERS = "title-tag-differs"
FILE_MISSING = "file-missing"
FILE_UNREADABLE = "file-unreadable"
PATH_UNMAPPED = "path-unmapped"
NO_PATH = "no-path"
#: A title with no head this engine reads that begins, after any marker, with a key
#: and a tempo it cannot read as one (R-1986): never given a second head (U1018).
HEAD_UNREAD = "head-unread"
#: A title with no head at its front that ends like one (R-1989), named apart from
#: ``no-head`` (U1018).
HEAD_AT_END = "head-at-end"
#: A file outside the library root, by a prefix rule or a path that climbs out of it,
#: left as adoption leaves it (U956).
OUTSIDE_ROOT = "outside-root"

OUTCOMES: tuple[str, ...] = (
    ADOPT, STAMPED, AGREE, HELD_OUT, NOT_ANALYSED, GONE, NO_HEAD, NO_HEAD_UNANSWERED,
    HEAD_UNREAD, HEAD_AT_END, NO_REFERENCE, TAG_DIFFERS, FILE_MISSING, FILE_UNREADABLE,
    PATH_UNMAPPED, OUTSIDE_ROOT, NO_PATH,
)

#: The actions that write a row and its file.
WRITING: tuple[str, ...] = (ADOPT, STAMPED)

#: The outcomes of a row that is left alone, each named with why.
LEFT: tuple[str, ...] = tuple(
    outcome for outcome in OUTCOMES if outcome not in (*WRITING, AGREE)
)

#: Why one half of rekordbox's answer could not be read: the other half still
#: counts, so these are notes on an item, never its outcome alone.
KEY_EMPTY = "key-empty"
KEY_NOT_CAMELOT = "key-not-camelot"
TEMPO_ZERO = "tempo-zero"
NOTES: tuple[str, ...] = (KEY_EMPTY, KEY_NOT_CAMELOT, TEMPO_ZERO)

#: What an item whose row is not written says it does.
LEAVE_ACTION = "leave"

#: How far, in whole beats, a head's tempo may sit from rekordbox's and stand:
#: the check's own rule, so the two never disagree about which rows differ.
TEMPO_TOLERANCE = rc.TEMPO_TOLERANCE
tempo_differs = rc.tempo_differs


# The answer, pure.


def unread_head(title: str, *, template: NameTemplate) -> str:
    """``head-unread`` for a title :func:`parse_head` reads no head in that begins,
    after any bracketed marker, with a key and a tempo spaced as this engine
    writes them, off the wheel, alone, or behind the marker (R-1986); else empty.
    Asked before stamping, so such a title is never given a second head this way.
    """
    return HEAD_UNREAD if template.unread_head(title) == "front" else ""


def refused_stamp(title: str, *, template: NameTemplate) -> str:
    """Why :func:`stamp_head` refused a title with no head: ``head-at-end`` when the
    title ends like a head, read loosely, the usual cause (R-1989), else
    ``no-head``. Names a refusal already made, never decides one, so a title
    refused for another cause that also ends like a head reads ``head-at-end``."""
    return HEAD_AT_END if template.unread_head(title) == "end" else NO_HEAD


def reference_key(key_id: Any, scale_name: str | None) -> tuple[str | None, str]:
    """rekordbox's key as padded Camelot, or None and why: no key, or no Camelot key.

    Either notation of the Key column reads (``8A``, ``08A``, ``Am``).
    """
    if key_id in rb_writer.FIELD_EMPTIES["KeyID"] or not str(scale_name or "").strip():
        return None, KEY_EMPTY
    camelot = agreement.camelot_from_scale_name(scale_name)
    if camelot is None:
        return None, KEY_NOT_CAMELOT
    return camelot, ""


def reference_tempo(hundredths: Any) -> tuple[int | None, str]:
    """rekordbox's tempo as the whole number a head carries, or None and why.

    The column holds hundredths; 124.84 is 125, and 126.50 is 127.
    """
    tempo = rc.reference_tempo(hundredths)
    return (tempo, "") if tempo is not None else (None, TEMPO_ZERO)


def adopted(
    name: str, *, key: str | None, tempo: int | None, template: NameTemplate
) -> str | None:
    """``name`` with its leading head carrying ``key`` and ``tempo``, or None for no head.

    Only the key's span and the tempo's span are replaced, the key when it is
    another key than ``key`` (an unpadded spelling of the same key stands), the
    tempo when :func:`tempo_differs`. A ``None`` answer leaves its span alone.
    A body that itself begins like a head is body, never spliced.
    """
    parsed = parse_head(name, template=template)
    head, body = split_head(name, template=template)
    if not parsed or "key" not in parsed or "bpm" not in parsed or not head:
        return None
    # THE KEY LEADS THE HEAD (a tempo cannot, ``naming``'s anchor rule), so its
    # first occurrence is its span, and the tempo's is the first after it.
    written_key, written_tempo = parsed["key"], parsed["bpm"]
    key_start = head.find(written_key)
    key_end = key_start + len(written_key)
    tempo_start = head.find(written_tempo, key_end)
    tempo_end = tempo_start + len(written_tempo)
    new_key = written_key
    if key is not None and parse_camelot(written_key) != parse_camelot(key):
        new_key = key
    new_tempo = written_tempo
    if tempo is not None and tempo_differs(int(written_tempo), tempo):
        new_tempo = str(tempo)
    spliced = (
        head[:key_start]
        + new_key
        + head[key_end:tempo_start]
        + new_tempo
        + head[tempo_end:]
    )
    return spliced + body


# The plan.


@dataclass(frozen=True, slots=True)
class Item:
    """One row in scope: its three surfaces before and after, rekordbox's answer,
    and what the plan does with it. An after equal to its before is not written."""

    content_id: str
    action: str
    reason: str = ""
    notes: tuple[str, ...] = ()
    path: str = ""
    title: str = ""
    new_title: str = ""
    tag_title: str = ""
    new_tag_title: str = ""
    initialkey: str = ""
    new_initialkey: str = ""
    head_key: str | None = None
    key: str | None = None
    relation: str = rc.KEY_UNKEYED
    head_tempo: int | None = None
    #: rekordbox's tempo as the column holds it, in hundredths, and as the head would carry it.
    tempo_hundredths: int | None = None
    tempo: int | None = None
    #: rekordbox's vocal reading and what is done with it (U973).
    vocal: head_vocal.Vocal = head_vocal.Vocal()

    @property
    def writes_head(self) -> bool:
        return self.action in WRITING

    @property
    def writes(self) -> bool:
        """Whether the apply writes this row at all: its head, its vocal answer or both."""
        return self.writes_head or self.vocal.writes

    @property
    def writes_title(self) -> bool:
        return self.writes_head and self.new_title != self.title

    @property
    def writes_head_file(self) -> bool:
        return self.writes_head and (
            self.new_tag_title != self.tag_title or self.new_initialkey != self.initialkey
        )

    @property
    def writes_file(self) -> bool:
        return self.writes_head_file or self.vocal.writes_file

    @property
    def file(self) -> str:
        """The file the apply writes: the head's, else the one the vocal answer read."""
        return self.path or self.vocal.path

    def digested(self) -> dict[str, Any]:
        """What the digest covers: every value written and why a row is not.
        NOTHING THAT NAMES A COPY, so a rehearsal digests equal to the live plan."""
        return {
            "content_id": self.content_id,
            "action": self.action,
            "reason": self.reason,
            "notes": list(self.notes),
            "title": self.title,
            "new_title": self.new_title,
            "tag_title": self.tag_title,
            "new_tag_title": self.new_tag_title,
            "initialkey": self.initialkey,
            "new_initialkey": self.new_initialkey,
            "head_key": self.head_key,
            "key": self.key,
            "relation": self.relation,
            "head_tempo": self.head_tempo,
            "tempo_hundredths": self.tempo_hundredths,
            "tempo": self.tempo,
            "vocal": self.vocal.digested(),
        }

    def to_json(self) -> dict[str, Any]:
        """The item as the gate shows it, with the file it was read from."""
        return {**self.digested(), "path": self.path}

    def before(self) -> dict[str, str]:
        """Every surface this item writes, as it stood, for the session record."""
        return {
            "content_id": self.content_id,
            "path": self.path,
            "title": self.title,
            "tag_title": self.tag_title,
            "initialkey": self.initialkey,
        }


@dataclass(frozen=True, slots=True)
class AdoptPlan:
    """Every row in scope as one item, the count of every outcome and note, and
    the ``--leave`` identifiers that named no row this plan writes."""

    scope: rc.Scope
    items: tuple[Item, ...]
    counts: Mapping[str, int]
    notes: Mapping[str, int]
    leave_unmatched: tuple[str, ...] = ()
    #: What the write changes, counted for the screen before the gate (U1018): the
    #: titles stamped, those whose key or tempo changes, those whose file alone is
    #: continued, and the rows left by reason. Out of the digest, which the items bind.
    changes: Mapping[str, Any] = MappingProxyType({})
    #: rekordbox's vocal strength floor and with vox cut the items were read by (U973).
    vocal_floor: int = 1
    vocal_cut: float = 10.0
    #: Where each row gaining ``vox`` is filed, or why it is left (U1158).
    filing: head_vox_filing.Filing = head_vox_filing.Filing()

    @property
    def writes(self) -> tuple[Item, ...]:
        return tuple(item for item in self.items if item.writes)

    @property
    def rows(self) -> int:
        return len(self.items)

    def identity(self) -> dict[str, Any]:
        """What the digest covers: the scope, the items, the counts, never a time.
        A rehearsal maps its copy's paths in it back to the live ones (U1138),
        since a reason may name the analysis file it looked for."""
        return {
            "kind": WORKFLOW,
            "scope": [self.scope.kind, self.scope.name],
            "items": [item.digested() for item in self.items],
            "counts": dict(self.counts),
            "notes": dict(self.notes),
            "leave_unmatched": list(self.leave_unmatched),
            "vocal": {"floor": self.vocal_floor, "cut": float(self.vocal_cut)},
            "with_vox": self.filing.digested(),
        }

    @property
    def digest(self) -> str:
        """The fingerprint an approval is bound to: :meth:`identity`, digested."""
        return digest_of(self.identity())

    def relations(self) -> dict[str, int]:
        """The key relation of every row whose head was compared with a key."""
        seen = Counter(item.relation for item in self.items if item.head_key and item.key)
        return {name: seen.get(name, 0) for name in (rc.KEY_EQUAL, rc.KEY_ONE_STEP, rc.KEY_FAR)}


def resolve_scope(
    cfg: config.Config,
    db: Any,
    *,
    declared: taxonomy.Taxonomy,
    registry: tree_registry.Registry,
    pass_name: str | None = None,
    session_id: str | None = None,
    library: bool = False,
) -> rc.Scope:
    """The check's scope, less its fall back: an empty INBOX / Analyze is an empty scope.

    ``library`` is every active row of the collection (U1018), asked for by name,
    and reads no intake tree.

    OVER INBOX / ANALYZE, AN INTAKE TREE THAT CANNOT BE READ REFUSES with its own
    reason (review round two): an empty plan over a playlist nobody read would read as nothing to
    correct. An Analyze playlist that is absent or empty is read, and is empty.
    """
    if library:
        return rc.library_scope(db)
    if pass_name is not None or session_id is not None:
        return rc.resolve_scope(
            cfg, db, declared=declared, registry=registry, pass_name=pass_name, session_id=session_id
        )
    refill.anchored_root(db, declared.intake.id, registry)
    members, why = rc.analyze_members(db, declared, registry)
    return rc.Scope(
        kind=rc.SCOPE_ANALYZE,
        name=f"INBOX / {native.ANALYZE}",
        content_ids=members,
        passed_over=(why,) if why else (),
    )


def _resolved(cfg: config.Config, content: Any, rules: Sequence[Any]) -> tuple[Path | None, str]:
    """The row's file on this machine, or why there is none."""
    recorded = str(getattr(content, "FolderPath", "") or "")
    if not recorded:
        return None, NO_PATH
    try:
        decoded = locations.location_to_path(recorded)
    except ValueError:
        return None, NO_PATH
    root = Path(cfg.library.root)
    resolved = locations.resolve_recorded_path(decoded, root=root, prefix_map=rules)
    if resolved.resolution is locations.Resolution.NOT_A_PATH:
        return None, NO_PATH
    if resolved.path is None:
        return None, PATH_UNMAPPED
    path = Path(resolved.path)
    if not adopt_scan.within_root(str(path), root):
        # OUTSIDE THE ROOT, by a prefix rule or by dots that climb out of it: left as
        # adoption leaves it, by adoption's own test (U956), which reads a root
        # reached by a link or another case as the root.
        return path, OUTSIDE_ROOT
    try:
        present = path.is_file()
    except (OSError, ValueError):
        return path, FILE_UNREADABLE
    return (path, "") if present else (path, FILE_MISSING)


def _file_tags(path: Path) -> tuple[str, str, str]:
    """The file's title tag and ``initialkey``, or why they could not be read."""
    try:
        read = tags.read_tags_checked(path, ("title", "initialkey"))
    except (tags.TagReadFailed, ValueError):
        return "", "", FILE_UNREADABLE
    return str(read["title"] or ""), str(read["initialkey"] or ""), ""


def plan_row(
    cfg: config.Config,
    content_id: str,
    content: Any,
    *,
    keys: Mapping[str, str | None],
    template: NameTemplate,
    rules: Sequence[Any],
    floor: int | None = None,
    unlevelled: bool = False,
) -> Item:
    """One row's item: its head left with why, agreeing, adopting, or stamped, and
    rekordbox's vocal reading on an analysed row, its ``vox`` not yet judged (U973).
    ``unlevelled`` reads a reading only for a file carrying no level, as over the
    whole library (U1031)."""
    item = _plan_head(cfg, content_id, content, keys=keys, template=template, rules=rules)
    if item.reason in (GONE, NOT_ANALYSED):
        return item
    vocal = head_vocal.read(
        cfg,
        content,
        floor=cfg.analysis.rekordbox_vocal_strength if floor is None else floor,
        resolve=lambda: _resolved(cfg, content, rules),
        unlevelled=unlevelled,
    )
    return replace(item, vocal=vocal)


def _plan_head(
    cfg: config.Config,
    content_id: str,
    content: Any,
    *,
    keys: Mapping[str, str | None],
    template: NameTemplate,
    rules: Sequence[Any],
) -> Item:
    """One row's head: left with why, agreeing, adopting, or stamped. Reads the row's file."""
    judged = analyzed.judge(content_id, content)
    if judged.why in (analyzed.NO_ROW, analyzed.ROW_REMOVED):
        return Item(content_id, LEAVE_ACTION, reason=GONE, title=judged.title)
    title = str(getattr(content, "Title", "") or "")
    if judged.action != analyzed.CLEAR:
        return Item(content_id, LEAVE_ACTION, reason=NOT_ANALYSED, title=title)
    key_id = getattr(content, "KeyID", None)
    key, key_note = reference_key(key_id, keys.get(str(key_id)) if key_id else None)
    hundredths = getattr(content, "BPM", None)
    tempo, tempo_note = reference_tempo(hundredths)
    parsed = parse_head(title, template=template)
    fields = parsed or {}
    head_tempo = int(fields["bpm"]) if "bpm" in fields else None
    common = {
        "title": title,
        "new_title": title,
        "notes": tuple(note for note in (key_note, tempo_note) if note),
        "head_key": fields.get("key"),
        "key": key,
        "relation": rc.key_relation(fields.get("key"), key),
        "head_tempo": head_tempo,
        "tempo_hundredths": int(hundredths) if tempo is not None else None,
        "tempo": tempo,
    }
    if parsed is None:
        # A HEAD THE ENGINE CANNOT READ IS NAMED, NEVER GIVEN A SECOND (U1018).
        unread = unread_head(title, template=template)
        if unread:
            return Item(content_id, LEAVE_ACTION, reason=unread, **common)
        # NO HEAD: STAMPED WHOLE OR NOT AT ALL (U342), never a key without a tempo.
        if key is None or tempo is None:
            return Item(content_id, LEAVE_ACTION, reason=NO_HEAD_UNANSWERED, **common)
        action = STAMPED
        new_title = stamp_head(title, key=key, bpm=tempo, template=template)
    else:
        action = ADOPT
        new_title = adopted(title, key=key, tempo=tempo, template=template)
    if new_title is None:
        why = refused_stamp(title, template=template) if parsed is None else NO_HEAD
        return Item(content_id, LEAVE_ACTION, reason=why, **common)
    if key is None and tempo is None:
        return Item(content_id, LEAVE_ACTION, reason=NO_REFERENCE, **common)
    common["new_title"] = new_title
    path, missing = _resolved(cfg, content, rules)
    shown = str(path) if path is not None else ""
    if missing:
        return Item(content_id, LEAVE_ACTION, reason=missing, path=shown, **common)
    tag_title, initialkey, unreadable = _file_tags(path)
    if unreadable:
        return Item(content_id, LEAVE_ACTION, reason=unreadable, path=shown, **common)
    on_file = {"path": shown, "tag_title": tag_title, "new_tag_title": tag_title,
               "initialkey": initialkey, "new_initialkey": initialkey}
    new_tag = _tag_after(
        action, tag_title, title, new_title, key=key, tempo=tempo, template=template
    )
    if new_tag is None:
        return Item(content_id, LEAVE_ACTION, reason=TAG_DIFFERS, **common, **on_file)
    on_file["new_tag_title"] = new_tag
    if new_title == title and new_tag == tag_title:
        # A TITLE THAT AGREES IS LEFT WHOLE, its key tag too: this verb corrects a
        # head, and a key tag beside an agreeing head is not its to fill.
        return Item(content_id, AGREE, **common, **on_file)
    if key is not None and parse_camelot(initialkey) != parse_camelot(key):
        on_file["new_initialkey"] = key
    return Item(content_id, action, **common, **on_file)


def _tag_after(
    action: str,
    tag_title: str,
    title: str,
    new_title: str,
    *,
    key: str | None,
    tempo: int | None,
    template: NameTemplate,
) -> str | None:
    """The file's title tag after the write, or None when it says another title.

    A corrected head splices the tag's own head, over the same body as the
    row's. A STAMPED TITLE'S TAG MUST READ AS THE ROW'S TITLE, or already as the
    stamped title, a run stopped after the files and before the rows; a tag
    carrying a head of its own is another title, never stamped twice.
    """
    if action == STAMPED:
        return new_title if tag_title in (title, new_title) else None
    new_tag = adopted(tag_title, key=key, tempo=tempo, template=template)
    if new_tag is None or split_head(tag_title, template=template)[1] != split_head(
        title, template=template
    )[1]:
        return None
    return new_tag


def plan_adopt(
    cfg: config.Config,
    db: Any,
    scope: rc.Scope,
    *,
    template: NameTemplate,
    declared: taxonomy.Taxonomy,
    leave: Iterable[str] = (),
) -> AdoptPlan:
    """Read every row the scope names, once, and plan each, and where each row
    gaining ``vox`` is filed (U1158).

    Only values are returned, so the handle may be a read one closed before the
    gate. Items keep the scope's order.
    """
    held = frozenset(str(content_id) for content_id in leave)
    keys = {str(key.ID): key.ScaleName for key in db.get_key()}
    rows = dict(scope.read)
    rows.update(rc.rows_by_id(db, [c for c in scope.content_ids if c not in rows]))
    rules = locations.prefix_rules(cfg.resolved_prefix_map())
    floor = cfg.analysis.rekordbox_vocal_strength
    cut = head_vocal.cut_of(cfg)
    # THE BACK CATALOGUE'S LEVELS ARE NOT THIS VERB'S TO RESCORE (U973): over
    # ``--library`` a file carrying a level keeps it, and only a row with none takes
    # rekordbox's reading (U1031).
    unlevelled = scope.kind == rc.SCOPE_LIBRARY
    items: list[Item] = [
        plan_row(
            cfg, content_id, rows.get(content_id), keys=keys, template=template, rules=rules,
            floor=floor, unlevelled=unlevelled,
        )
        for content_id in scope.content_ids
    ]
    # THE LIBRARY IS READ ONLY WHEN A ROW HAS A READING, so a batch with no vocal
    # section plans as it did before U973 and reads no hand answer.
    if any(item.vocal.action == head_vocal.WRITE for item in items):
        library = head_vocal.read_library(cfg, db)
        items = [
            replace(item, vocal=head_vocal.judge(item.vocal, item.content_id, library, cut))
            for item in items
        ]
    items = [_held(item) if item.writes and item.content_id in held else item for item in items]
    counts = dict.fromkeys(OUTCOMES, 0)
    for item in items:
        counts[item.reason or item.action] += 1
    notes = dict.fromkeys(NOTES, 0)
    for item in items:
        for note in item.notes:
            notes[note] += 1
    held_out = {item.content_id for item in items if item.reason == HELD_OUT}
    filing = head_vox_filing.plan_filing(cfg, db, items, declared=declared)
    return AdoptPlan(
        scope=scope,
        items=tuple(items),
        counts=MappingProxyType(counts),
        notes=MappingProxyType(notes),
        leave_unmatched=tuple(sorted(held - held_out)),
        changes=MappingProxyType(
            {
                **changed(items, counts, template=template),
                "vocal": vocal_changes(items),
                "with_vox": filing.counts(),
            }
        ),
        vocal_floor=floor,
        vocal_cut=cut,
        filing=filing,
    )


def vocal_changes(items: Sequence[Item]) -> dict[str, Any]:
    """What the vocal half writes, counted for the screen (U973): the levels written,
    the rows gaining ``vox``, those kept tagged under the cut, those held, and the
    readings named by state."""
    vocals = [item.vocal for item in items]
    unread: Counter[str] = Counter(v.action for v in vocals if v.action in head_vocal.UNREAD)
    return {
        "levels_written": sum(1 for v in vocals if v.writes_file),
        "vox_gained": sum(1 for v in vocals if v.writes and v.gains_vox),
        "under_cut": sum(1 for v in vocals if v.under_cut),
        "held": sum(1 for v in vocals if v.action == head_vocal.HELD),
        "carried": sum(1 for v in vocals if v.action == head_vocal.CARRIED),
        "level_carried": sum(1 for v in vocals if v.action == head_vocal.LEVEL_CARRIED),
        "unread": dict(sorted(unread.items())),
    }


def changed(
    items: Sequence[Item], counts: Mapping[str, int], *, template: NameTemplate
) -> dict[str, Any]:
    """What the plan's writes change, counted by action, and the rows left by reason."""
    out: dict[str, Any] = {"stamped": 0, "key_changed": 0, "tempo_changed": 0, "file_only": 0}
    for item in items:
        if item.action == STAMPED:
            out["stamped"] += 1
        elif item.action == ADOPT:
            before = parse_head(item.title, template=template) or {}
            after = parse_head(item.new_title, template=template) or {}
            out["key_changed"] += before.get("key") != after.get("key")
            out["tempo_changed"] += before.get("bpm") != after.get("bpm")
            out["file_only"] += item.new_title == item.title
    out["left"] = {reason: counts[reason] for reason in LEFT if counts[reason]}
    return out


def _held(item: Item) -> Item:
    """A writing item held out by ``--leave``, its head and its vocal answer alike,
    their before and after kept for the screen."""
    return Item(
        item.content_id,
        LEAVE_ACTION,
        reason=HELD_OUT,
        notes=item.notes,
        path=item.path,
        title=item.title,
        new_title=item.new_title,
        tag_title=item.tag_title,
        new_tag_title=item.new_tag_title,
        initialkey=item.initialkey,
        new_initialkey=item.new_initialkey,
        head_key=item.head_key,
        key=item.key,
        relation=item.relation,
        head_tempo=item.head_tempo,
        tempo_hundredths=item.tempo_hundredths,
        tempo=item.tempo,
        vocal=item.vocal.held(),
    )


def assert_plan_unchanged(approved: AdoptPlan, again: AdoptPlan) -> None:
    """Refuse, writing nothing, when the plan taken again on the write handle is
    not the plan approved: a title, a tag or rekordbox's answer moved between."""
    if again.digest == approved.digest:
        return
    was = {item.content_id: item.digested() for item in approved.items}
    now = {item.content_id: item.digested() for item in again.items}
    moved = sorted(
        content_id for content_id in set(was) | set(now) if was.get(content_id) != now.get(content_id)
    )
    raise refuse(
        "decision-stale",
        f"{len(moved)} row(s) of {again.scope.name} are not as the approved plan read "
        f"them, so nothing was written: " + row_defaults.named(moved or ["the plan's totals"]),
        steps=("run the verb again and approve the plan as it is now",),
        origin=_ORIGIN,
        detail={"moved": moved},
    )


# The write.


@dataclass(frozen=True, slots=True)
class FilesWritten:
    """Each file the apply set out to write: read back as planned, not written, or
    written and reading back otherwise. A row whose file did not read back is not written."""

    read_back: tuple[str, ...] = ()
    failed: tuple[str, ...] = ()
    wrong: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class Written(row_defaults.RowsWritten):
    """What one apply did, files and rows; see :func:`assert_read_back`."""

    files: FilesWritten = FilesWritten()
    #: The rows given the vox My Tag (U973), and those that do not read back carrying it.
    vox_written: int = 0
    vox_missing: tuple[str, ...] = ()
    #: Why the vox My Tag could not be read back after the commit, empty when it was.
    vox_unread: str = ""
    #: The ``with vox`` places made (U1158), and those that do not read back holding their row.
    placed: tuple[head_vox_filing.Place, ...] = ()
    place_missing: tuple[head_vox_filing.Place, ...] = ()


#: Every tag the apply reads back, in one container open.
_READ_BACK = ("title", "initialkey", "voxlevel", "voxdetector")


def write_files(
    items: Sequence[Item], *, noting: file_steps.Noting = nullcontext
) -> FilesWritten:
    """Write each item's title tag and ``initialkey`` where its head changes them,
    and its ``voxlevel`` and ``voxdetector`` where its vocal answer does, then read
    them back. Nothing raises for one file. An item whose file is already as
    planned writes nothing and reads back. Each write runs inside ``noting`` of its file."""
    read_back: list[str] = []
    failed: list[str] = []
    wrong: list[str] = []
    for item in items:
        path = Path(item.file)
        fields: dict[str, object] = dict(head_vocal.fields(item.vocal))
        if item.writes_head_file:
            if item.new_tag_title != item.tag_title:
                fields["title"] = item.new_tag_title
            if item.new_initialkey != item.initialkey:
                fields["initialkey"] = item.new_initialkey
        if fields:
            with noting(path):
                wrote = tags.write_tags(path, fields)
            if not wrote:
                failed.append(item.content_id)
                continue
        try:
            held = tags.read_tags_checked(path, _READ_BACK)
        except (tags.TagReadFailed, ValueError):
            wrong.append(item.content_id)
            continue
        head = (str(held["title"] or ""), str(held["initialkey"] or ""))
        if (
            item.writes_head and head != (item.new_tag_title, item.new_initialkey)
        ) or not head_vocal.reads_back(item.vocal, held):
            wrong.append(item.content_id)
            continue
        read_back.append(item.content_id)
    return FilesWritten(tuple(read_back), tuple(failed), tuple(wrong))


def row_changes(items: Iterable[Item]) -> metadata.Plan:
    """The ``Title`` writes of the items given, under the one operation that owns them."""
    owner = metadata.ADOPT_REKORDBOX_HEAD
    return metadata.Plan(
        owner,
        tuple(
            metadata.Change(item.content_id, owner, "Title", item.title, item.new_title)
            for item in items
            if item.writes_title
        ),
    )


def judge(
    items: Sequence[Item],
    before: Mapping[str, Mapping[str, Any]],
    after: Mapping[str, Mapping[str, Any]],
) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """What the read back found wrong: (wrong, moved), a row not carrying its new
    title, and one with a column beside ``Title`` and the bookkeeping changed."""
    wrong: list[str] = []
    moved: list[str] = []
    for item in items:
        was, now = before.get(item.content_id), after.get(item.content_id)
        if was is None or now is None:
            wrong.append(f"{item.content_id}: the row could not be read")
            continue
        if str(now.get("Title") or "") != item.new_title:
            wrong.append(f"{item.content_id}: reads {now.get('Title')!r}, not {item.new_title!r}")
        changed = row_defaults.moved_columns(was, now, planned=("Title",))
        if changed:
            moved.append(f"{item.content_id}: {', '.join(changed)}")
    return tuple(wrong), tuple(moved)


def apply_adopt(
    cfg: config.Config,
    db: Any,
    plan: AdoptPlan,
    *,
    analysis_roots: Iterable[Path | str],
) -> Written:
    """Write the plan inside one guarded session: the before values into the
    record, the files, then the rows whose files read back, committed behind the
    guard and read back.

    THE CALLER TOOK THE PLAN AGAIN ON THIS HANDLE (:func:`assert_plan_unchanged`),
    so the rows are the rows approved. The analysis file watch is armed over the
    roots given, so a write that touched a grid fails the session.
    """
    watched = row_defaults.watched_roots(analysis_roots)
    writes = plan.writes
    content_ids = [item.content_id for item in writes]
    if any(item.vocal.writes and item.vocal.gains_vox for item in writes):
        # BEFORE ANY WRITE: a vox this write could not record into the vocal
        # baseline would read as a hand change next time (U1026).
        row_baseline.assert_readable(cfg)
    mapped = row_defaults.read_mapped(db, content_ids)
    # THE EVIDENCE IS READ BEFORE IT IS REPLACED, as every content row write reads it.
    convergence.detect_out_of_band_restore(cfg, db, tree_registry.read(cfg))
    metadata.enable((metadata.ADOPT_REKORDBOX_HEAD,))
    # THE POLICY IS ASKED OF THE WHOLE PLAN BEFORE THE FIRST FILE, so a plan
    # naming a column the operation does not own writes no file either.
    metadata.assert_within_policy(row_changes(writes))
    with (
        session.assert_gates(
            cfg, workflow=WORKFLOW, analysis_roots=watched, keep=session.Keep.RECORD
        ) as gates,
        rb_writer.commit_witness(db) as witness,
    ):
        # BEFORE THE CAPTURE IS ATTACHED, WHICH PERSISTS THE RECORD: every
        # surface's old value is on disk before the first file is written.
        gates.record.detail[RECORD_KEY] = [item.before() for item in writes if item.writes_head]
        vocal = [head_vocal.before(item.vocal) for item in writes if item.vocal.writes]
        if vocal:
            gates.record.detail[head_vocal.RECORD_KEY] = vocal
        if plan.filing.adds:
            gates.record.detail[head_vox_filing.RECORD_KEY] = [
                place.digested() for place in plan.filing.adds
            ]
        record, _capture = trees.attached_capture(gates, cfg, db)
        # NOTED IN THIS RECORD, for a rehearsal that watches the folder beside it (R-3000).
        files = write_files(writes, noting=file_steps.noting(cfg, record))
        landed = frozenset(files.read_back)
        rowed = [item for item in writes if item.content_id in landed and item.writes_title]
        # THE TAG FOLLOWS THE LEVEL: a row whose file did not take its level gains no ``vox``.
        voxed = [
            item.content_id
            for item in writes
            if item.content_id in landed and item.vocal.writes and item.vocal.gains_vox
        ]
        changes = row_changes(rowed)
        ids = [item.content_id for item in rowed]
        before = row_defaults.read_columns(db, ids)
        written, vox_written, committed = 0, 0, False
        placed: tuple[head_vox_filing.Place, ...] = ()
        try:
            written = len(metadata.write_plan(changes, mapped).written)
            vox_written = head_vocal.tag_vox(cfg, db, voxed)
            # THE PLACE FOLLOWS THE TAG, in the same commit (U1158): adds only.
            placed = head_vox_filing.write_filing(db, plan.filing, voxed)
            rb_writer.commit_guarded(db)
            committed = True
        except BaseException:
            trees.rollback_quietly(db)
            raise
        finally:
            # RECORDED THE INSTANT THE COMMIT RETURNS, and after a failure only when
            # the witness says it landed: an exception is not proof nothing did.
            if committed or witness.landed:
                row_defaults.record_commit(record, CHANGE_KEY, written, cfg)
                metadata_cli.record_mytags_commit(record, vox_written, cfg)
                row_defaults.record_commit(record, head_vox_filing.CHANGE_KEY, len(placed), cfg)
        convergence.record_fingerprint(cfg, db)
        after = row_defaults.read_columns(db, ids)
        vox_missing: tuple[str, ...] = ()
        vox_unread = ""
        if voxed:
            # AFTER THE COMMIT AND THE CAPTURE, so a restore takes it back and
            # this write is never read as a hand change (U1026).
            metadata_cli.record_vocals(cfg, db, voxed)
            carried, vox_unread = head_vocal.read_back_vox(db)
            # A READ THAT FAILED IS NOT A TAG MISSING (review round one): it is said as unread.
            if carried is not None:
                vox_missing = tuple(one for one in voxed if one not in carried)
        place_missing = head_vox_filing.read_back(db, placed)
        session_id = record.session_id
    wrong, moved = judge(rowed, before, after)
    return Written(
        session_id=session_id,
        written=written,
        read_back=len(rowed) - len(wrong),
        wrong=wrong,
        moved=moved,
        files=files,
        vox_written=vox_written,
        vox_missing=vox_missing,
        vox_unread=vox_unread,
        placed=placed,
        place_missing=place_missing,
    )


def assert_read_back(written: Written) -> None:
    """Refuse when the database does not say what the plan said it would, naming
    the session that undoes the durable write. A moved column outranks a title
    not carried: the guard should have refused it before the commit."""
    if written.moved:
        reason, said, offenders, remedy_key = (
            "whitelist-violation",
            "a row written for its title has another column changed after the commit, "
            "which the guard should have refused before it",
            written.moved,
            "moved",
        )
    elif written.wrong:
        reason, said, offenders, remedy_key = (
            "internal-error",
            f"{len(written.wrong)} of {written.written} row(s) written do not read back "
            f"with their new title",
            written.wrong,
            "wrong",
        )
    else:
        return
    raise refuse(
        reason,
        f"{said}: {row_defaults.named(offenders)}",
        remedy=Remedy.REPORT_DEFECT,
        steps=(f"the write is durable; restore session {written.session_id} to undo it",),
        origin=_ORIGIN,
        detail={remedy_key: list(offenders), "session": written.session_id},
    )


__all__: Sequence[str] = (
    "ADOPT", "AGREE", "CHANGE_KEY", "FILE_MISSING", "FILE_UNREADABLE", "GONE", "HEAD_AT_END",
    "HEAD_UNREAD", "HELD_OUT", "KEY_EMPTY", "KEY_NOT_CAMELOT", "LEAVE_ACTION", "LEFT", "NOTES",
    "NOT_ANALYSED", "NO_HEAD", "NO_HEAD_UNANSWERED", "NO_PATH", "NO_REFERENCE", "OUTCOMES",
    "OUTSIDE_ROOT", "PATH_UNMAPPED", "RECORD_KEY", "STAMPED", "TAG_DIFFERS", "TEMPO_TOLERANCE",
    "TEMPO_ZERO", "WORKFLOW", "WRITING", "AdoptPlan", "FilesWritten", "Item", "Written",
    "adopted", "apply_adopt", "assert_plan_unchanged", "assert_read_back", "changed", "judge",
    "plan_adopt", "plan_row", "reference_key", "reference_tempo", "refused_stamp", "resolve_scope",
    "row_changes", "tempo_differs", "unread_head", "write_files",
)
