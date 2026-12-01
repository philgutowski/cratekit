"""``crate audit titles``: which titles in the whole collection lack a proper head (U1017).

A head is the ``KEY - TEMPO - `` prefix the naming engine sets before a title.
``analyze check`` and ``analyze adopt`` read only the landed rows; this reads
every active row of a disposable copy of the database, and its file's title
tag, and sorts each into one kind:

- ``agrees``: a head whose key equals rekordbox's Key column and whose tempo is
  within one beat of its BPM rounded half up, ``analyze adopt``'s own rule;
- ``differs``: a head whose key or tempo is not rekordbox's;
- ``no-head``: no head on a row rekordbox analysed (it has a key or a BPM);
- ``no-head-unanalysed``: no head, and rekordbox has no key and no BPM for it;
- ``tag-differs``: the row's ``Title`` and the file's title tag disagree about
  the head, its own kind since ``analyze adopt`` reads the tag first (R-1926);
- ``unchecked``: a head on a row with no key and no BPM, nothing to check it by;
- ``tag-unread``: a row that would agree, or be unchecked, by its ``Title``,
  whose file was not found or whose tags could not be read, so nothing says the
  tag agrees. A row of another kind whose tag was not read keeps its kind and
  says why.

The five kinds a person acts on are listed by artist, title and content id, and
the summary counts all seven. A title with no head that holds one the parser
does not read as leading, at its end, behind the marker or off the wheel, is
named ``near-head`` (R-1986, R-1989). A head missing its key or its tempo is no
head, as ``analyze adopt`` reads it.

WRITES NOTHING: a copy of the database, read, and each file's title tag, read.
It refuses while rekordbox or its agent runs, as every reader of a copy does,
and when most rows record an unmapped path, with ``metadata mytags-vocals``'s
cause. Never a beat grid, a tempo tag or a BPM field, read as a thing to write.

Layer: modules, gated by the analysis module as ``analyze adopt`` is.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from cratekit.analysis import head_adopt as ha
from cratekit.cli import output
from cratekit.cli.output import Envelope, load_config
from cratekit.core import config, rb_writer
from cratekit.core.cause import Outcome
from cratekit.core.naming import NameTemplate, parse_camelot, parse_head
from cratekit.intake import rekordbox_check as rc
from cratekit.intake.check_cli import template_of
from cratekit.modules import audit_listing
from cratekit.write import metadata_cli, trees

_ORIGIN = ("analysis", "title_audit")

AGREES = "agrees"
DIFFERS = "differs"
NO_HEAD = "no-head"
NO_HEAD_UNANALYSED = "no-head-unanalysed"
TAG_DIFFERS = "tag-differs"
UNCHECKED = "unchecked"
TAG_UNREAD = "tag-unread"

KINDS: tuple[str, ...] = (
    AGREES, DIFFERS, NO_HEAD, NO_HEAD_UNANALYSED, TAG_DIFFERS, UNCHECKED, TAG_UNREAD,
)
#: The kinds a person acts on, in the order they are listed.
LISTED: tuple[str, ...] = (TAG_DIFFERS, TAG_UNREAD, DIFFERS, NO_HEAD, NO_HEAD_UNANALYSED)

#: Notes on a row: a near head, and why the file's title tag was not read.
NEAR_HEAD = "near-head"
FILE_UNRESOLVED = "file-unresolved"
FILE_UNREADABLE = ha.FILE_UNREADABLE

#: How many rows a run lists before it says it stopped, as ``audit coverage``.
DEFAULT_LIMIT = 200

#: What a near head is read with after it, so a head with nothing after it
#: (``06A - 124``) reads as one.
_FOLLOWED = " - x"


@dataclass(frozen=True, slots=True)
class Row(audit_listing.Sorted):
    """One active row, its kind, and what it was sorted by."""

    notes: tuple[str, ...] = ()
    head_key: str | None = None
    head_tempo: int | None = None
    key: str | None = None
    tempo: int | None = None
    tag_title: str | None = None


@dataclass(frozen=True, slots=True)
class TitleAudit:
    """Every active row sorted, and how the collection resolved on this machine."""

    totals: metadata_cli.ResolutionTotals
    rows: tuple[Row, ...] = ()


def _complete(name: str, template: NameTemplate) -> dict[str, str] | None:
    """The leading head's fields when it carries both a key and a tempo, else None."""
    parsed = parse_head(name, template=template)
    if not parsed or "key" not in parsed or "bpm" not in parsed:
        return None
    return parsed


def _value(head: Mapping[str, str] | None) -> tuple[Any, int] | None:
    """A head as a value, so ``8A - 124`` and ``08A - 124`` are one head."""
    if head is None:
        return None
    return parse_camelot(head["key"]), int(head["bpm"])


def near_head(name: str, *, template: NameTemplate) -> bool:
    """Whether a title the parser reads no leading head in still holds one.

    The naming engine's own parser, asked at every position of the title with
    a body after it: so a head at the end, a head alone, one behind the marker
    and one whose key is off the wheel (``13A`` holds ``3A``) are each named.
    """
    return any(
        parse_head(name[start:] + _FOLLOWED, template=template) is not None
        for start in range(len(name))
    )


def classify(
    title: str,
    *,
    key: str | None,
    tempo: int | None,
    template: NameTemplate,
    tag_title: str | None = None,
) -> str:
    """The kind of one title, pure. ``tag_title`` None is a tag that was not read."""
    head = _complete(title, template)
    if tag_title is not None and _value(_complete(tag_title, template)) != _value(head):
        return TAG_DIFFERS
    analysed = key is not None or tempo is not None
    if head is None:
        return NO_HEAD if analysed else NO_HEAD_UNANALYSED
    if not analysed:
        return UNCHECKED
    if key is not None and parse_camelot(head["key"]) != parse_camelot(key):
        return DIFFERS
    if rc.tempo_differs(int(head["bpm"]), tempo):
        return DIFFERS
    return AGREES


def _active(db: Any) -> list[Any]:
    """Every collection row rekordbox has not removed, its marker read, never defaulted."""
    return [content for content in db.get_content() if not trees.soft_delete_marker(content)]


def audit(cfg: config.Config, db: Any, *, template: NameTemplate) -> TitleAudit:
    """Sort every active row on ``db``. Reads each resolved file's title tag; writes nothing.

    A majority of unmapped rows returns the totals and no row, read by the
    verb as its refusal, so no file is read for a library that cannot be.
    """
    walk = metadata_cli.survey(cfg, db)
    if walk.totals.majority_unmapped:
        return TitleAudit(walk.totals)
    paths: dict[str, Path] = {row.content_id: path for row, path in walk.resolved}
    keys = {str(one.ID): one.ScaleName for one in db.get_key()}
    rows: list[Row] = []
    for content in _active(db):
        content_id = str(content.ID)
        title = str(getattr(content, "Title", "") or "")
        key_id = getattr(content, "KeyID", None)
        key, _ = ha.reference_key(key_id, keys.get(str(key_id)) if key_id else None)
        tempo, _ = ha.reference_tempo(getattr(content, "BPM", None))
        notes: list[str] = []
        tag_title: str | None = None
        path = paths.get(content_id)
        if path is None:
            notes.append(FILE_UNRESOLVED)
        else:
            read, _initialkey, unreadable = ha._file_tags(path)
            if unreadable:
                notes.append(FILE_UNREADABLE)
            else:
                tag_title = read
        kind = classify(title, key=key, tempo=tempo, template=template, tag_title=tag_title)
        if tag_title is None and kind in (AGREES, UNCHECKED):
            kind = TAG_UNREAD
        if kind in (NO_HEAD, NO_HEAD_UNANALYSED) and near_head(title, template=template):
            notes.append(NEAR_HEAD)
        head = _complete(title, template)
        rows.append(
            Row(
                content_id=content_id,
                artist=str(getattr(content, "ArtistName", "") or ""),
                title=title,
                kind=kind,
                notes=tuple(notes),
                head_key=head["key"] if head else None,
                head_tempo=int(head["bpm"]) if head else None,
                key=key,
                tempo=tempo,
                tag_title=tag_title,
            )
        )
    return TitleAudit(walk.totals, tuple(rows))


def describe(row: Row) -> str:
    """What one listed row says: its kind in words, rekordbox's answer, and its notes."""
    reference = f"rekordbox reads {row.key or 'no key'} at {row.tempo or 'no tempo'}"
    if row.kind == TAG_DIFFERS:
        said = f"the title and the file's title tag {row.tag_title!r} disagree about the head"
    elif row.kind == DIFFERS:
        said = f"the head says {row.head_key} at {row.head_tempo}; {reference}"
    elif row.kind == TAG_UNREAD:
        said = (
            f"the file's title tag was not read, so nothing says it agrees with the "
            f"title's head; {reference}"
        )
    elif row.kind == NO_HEAD:
        said = f"no head; {reference}"
    else:
        said = "no head, and rekordbox has not analysed it"
    notes = {
        NEAR_HEAD: "it holds a head the parser does not read as leading",
        FILE_UNRESOLVED: "its file was not found, so its title tag was not read",
        FILE_UNREADABLE: "its file's tags could not be read",
    }
    return "; ".join([said, *(notes[note] for note in row.notes)])


def build(parser: Any, entry: Any) -> None:
    """Declare the verb: a limit on the list, never on the counts."""
    del entry
    audit_listing.add_limit(parser, DEFAULT_LIMIT)
    parser.set_defaults(_handler=audit_titles)


def audit_titles(ctx: Any) -> Envelope:
    """Read a copy of the database and every resolved file's title tag, and list the gaps."""
    cfg = load_config(_ORIGIN)
    with rb_writer.read_only_copy(cfg.library.db_path, cfg=cfg) as db:
        found = audit(cfg, db, template=template_of(cfg))
    data, to_act_on = audit_listing.payload(
        found.rows,
        kinds=KINDS,
        listed=LISTED,
        limit=ctx.args.limit,
        describe=describe,
        noun="titles",
        summary={**found.totals.as_dict(), "library": str(cfg.library.root)},
    )
    if found.totals.majority_unmapped:
        return output.from_cause(
            verb=ctx.entry.name,
            run_id=ctx.run.run_id,
            started=ctx.started,
            cause=metadata_cli.majority_unmapped_cause(
                cfg, found.totals, blocked="no title can be audited"
            ),
            schema=ctx.entry.output_schema,
            data=data,
        )
    return ctx.envelope(data=data, outcome=Outcome.OK if to_act_on else Outcome.NO_OP)


__all__ = [
    "AGREES", "DIFFERS", "KINDS", "LISTED", "NEAR_HEAD", "NO_HEAD", "NO_HEAD_UNANALYSED",
    "TAG_DIFFERS", "TAG_UNREAD", "UNCHECKED", "Row", "TitleAudit", "audit", "audit_titles", "build",
    "classify", "describe", "near_head",
]
