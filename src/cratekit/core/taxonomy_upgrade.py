"""What the shipped template declares that a library's active copy lacks, and the copy with it added (U132).

Every verb reads the copy setup made (R-685), so a later shipped entry reaches
no library on its own; doctor and the upgrade verb share this answer.

It only adds. A ``[[sub_class]]``, ``[[bucket]]`` or ``[vocabulary.SOURCE]``
table (U244) the copy lacks, and the Peak band's ``[energy.peak]`` table
(U1125), is cut verbatim from the shipped text with its comments, and
``schema_version`` is raised. Nothing the copy declares is changed, since a
person's edit and a stale entry cannot be told apart. The one addition inside
a table the copy holds is a row of :data:`LATER_ROWS` (U1208), and only for a
word no row, alias or tagging rule of the copy answers.

An addition the copy cannot take is held with the hand edit that would let it
in: when the copy would not load, when anything else would move, or, for a
bucket, when one of its words is already filed elsewhere in the copy. The
loader cannot catch that last case, since a new bucket's tagging word wins
over another bucket's routing word.

It returns names and text, never a parsed shipped taxonomy, so nothing routes
by it (``tests/test_active_taxonomy.py``).

Layer: core. Every function here is a function of its arguments except
:func:`read`, which resolves the two texts for a configured library.
"""

from __future__ import annotations

import json
import re
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping

from cratekit.core import config, routing, taxonomy
from cratekit.core.cause import CratekitError, refuse
from cratekit.core.exit_codes import Remedy

_ORIGIN = ("core", "taxonomy_upgrade")

#: The two kinds of entry the upgrade adds, as the template's array keys.
SUB_CLASS = "sub_class"
BUCKET = "bucket"

#: The third kind: a source's own vocabulary table, ``[vocabulary.SOURCE]``.
VOCABULARY = "vocabulary"

#: Rows added inside a vocabulary table the copy already holds (U1208).
VOCABULARY_ROW = "vocabulary_row"

#: The rows a shipped table gained after it first shipped, by source. A row not
#: named here and absent from a copy was taken out by hand, and stays out.
LATER_ROWS: Mapping[str, tuple[str, ...]] = {
    "discogs": (
        "Contemporary R&B",
        "Rhythm & Blues",
        "RnB/Swing",
        "Neo Soul",
        "Soul-Jazz",
        "Drum n Bass",
    ),
}

#: The fourth kind (U1125): a table of its own under a table the copy already
#: declares, named ``PARENT.CHILD``. One is shipped, the Peak band, a hand band
#: that is no row of ``[energy]``'s ordered bands, so a copy takes it whole.
TABLE = "table"
TABLES: tuple[tuple[str, str], ...] = (("energy", "peak"),)

#: What a person reads for each such table.
_TABLE_WORDS = {"energy.peak": "the Peak band [energy.peak]"}

#: The verb a person runs, as the sentences that tell them to name it.
VERB = "crate taxonomy upgrade"

#: The line the appended region opens with, marking what came from the shipped template.
MARKER = "# Added by {verb} from the shipped {template!r} template, schema_version {version}."

# A table or array of tables header at the start of a line. Every cut is
# checked against the parse rather than trusted.
_HEADER = re.compile(r"^\[\[?\s*([A-Za-z0-9_.-]+)\s*\]\]?\s*(?:#.*)?$")
# The line opening a table's rows, each row on a line of its own below it.
_ROWS_OPEN = re.compile(r"^\s*words\s*=\s*\[\s*(?:#.*)?$")
_VERSION = re.compile(r"^schema_version\s*=\s*(\d+)(\s*(?:#.*)?)$")


@dataclass(frozen=True, slots=True)
class Held:
    """One entry the shipped template declares that the copy could not take as it stands."""

    kind: str
    id: str
    reasons: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Plan:
    """The copy before and after, and what changed between them."""

    template: str
    from_version: int
    to_version: int
    shipped_version: int
    #: The entries appended, by id, in the shipped template's order.
    classes: tuple[str, ...]
    buckets: tuple[str, ...]
    held: tuple[Held, ...]
    before: str
    after: str
    #: A sentence per shipped keyword rule pointing at an added bucket that the
    #: copy points elsewhere or lacks. The copy's rule is never changed.
    keywords: tuple[str, ...] = ()
    #: The vocabulary tables appended, by source, in the shipped order (U244).
    vocabularies: tuple[str, ...] = ()
    #: The tables of :data:`TABLES` appended, each named ``PARENT.CHILD`` (U1125).
    tables: tuple[str, ...] = ()
    #: The rows added to a table the copy holds, as (source, word) (U1208).
    rows: tuple[tuple[str, str], ...] = ()

    @property
    def writes(self) -> bool:
        return self.after != self.before

    @property
    def missing_classes(self) -> tuple[str, ...]:
        """Every shipped class the copy lacks, added or held."""
        return (*self.classes, *(h.id for h in self.held if h.kind == SUB_CLASS))

    @property
    def missing_buckets(self) -> tuple[str, ...]:
        """Every shipped bucket the copy lacks, added or held."""
        return (*self.buckets, *(h.id for h in self.held if h.kind == BUCKET))

    @property
    def missing_vocabularies(self) -> tuple[str, ...]:
        """Every shipped vocabulary table the copy lacks, added or held, by source."""
        return (*self.vocabularies, *(h.id for h in self.held if h.kind == VOCABULARY))

    @property
    def missing_tables(self) -> tuple[str, ...]:
        """Every shipped table of :data:`TABLES` the copy lacks, added or held."""
        return (*self.tables, *(h.id for h in self.held if h.kind == TABLE))

    @property
    def behind(self) -> bool:
        """True when the copy states an older schema or lacks any shipped entry."""
        return (
            self.from_version < self.shipped_version
            or bool(self.missing_classes)
            or bool(self.missing_buckets)
            or bool(self.missing_vocabularies)
            or bool(self.missing_tables)
            or bool(self.rows)
            or any(h.kind == VOCABULARY_ROW for h in self.held)
        )


def _blocks(text: str) -> list[tuple[str, int, int]]:
    """Every header in ``text`` as (name, first line, header line).

    The first line starts the comment run directly above the header, so an
    entry carries the paragraph that explains it.
    """
    lines = text.splitlines(keepends=True)
    out: list[tuple[str, int, int]] = []
    floor = 0
    for index, line in enumerate(lines):
        match = _HEADER.match(line.rstrip("\n"))
        if match is None:
            continue
        start = index
        while start - 1 >= floor and lines[start - 1].startswith("#"):
            start -= 1
        out.append((match.group(1), start, index))
        floor = index + 1
    return out


def cut(shipped_text: str, kind: str, entry_id: str) -> str:
    """The text of one shipped ``[[kind]]`` entry, its comments and child tables included.

    Raises ``ValueError`` when the cut does not parse back to the shipped
    entry, rather than appending half an entry to a person's copy.
    """
    lines = shipped_text.splitlines(keepends=True)
    blocks = _blocks(shipped_text)
    shipped = [e for e in tomllib.loads(shipped_text).get(kind) or () if e.get("id") == entry_id]
    if len(shipped) != 1:
        raise ValueError(f"the shipped template declares {len(shipped)} [[{kind}]] {entry_id!r}")
    child = f"{kind}."
    for position, (name, start, _header) in enumerate(blocks):
        if name != kind:
            continue
        end = len(lines)
        for later, later_start, _ in blocks[position + 1 :]:
            if not later.startswith(child):
                end = later_start
                break
        text = "".join(lines[start:end])
        parsed = tomllib.loads(text).get(kind) or []
        if len(parsed) == 1 and parsed[0].get("id") == entry_id:
            if parsed[0] != shipped[0]:
                raise ValueError(
                    f"the shipped [[{kind}]] {entry_id!r} could not be cut from its "
                    f"text whole; what was cut parses to something else"
                )
            return text.rstrip("\n") + "\n"
    raise ValueError(f"the shipped [[{kind}]] {entry_id!r} has no header of its own to cut at")


def cut_table(shipped_text: str, source: str) -> str:
    """The shipped ``[vocabulary.SOURCE]`` table's text and comments, checked as :func:`cut` is."""
    return cut_child(shipped_text, VOCABULARY, source)


def cut_child(shipped_text: str, parent: str, child: str) -> str:
    """The shipped ``[PARENT.CHILD]`` table's text and comments, checked as :func:`cut` is."""
    shipped = (tomllib.loads(shipped_text).get(parent) or {}).get(child)
    if not isinstance(shipped, dict):
        raise ValueError(f"the shipped template declares no [{parent}.{child}] table")
    lines = shipped_text.splitlines(keepends=True)
    blocks = _blocks(shipped_text)
    for position, (name, start, _header) in enumerate(blocks):
        if name != f"{parent}.{child}":
            continue
        end = blocks[position + 1][1] if position + 1 < len(blocks) else len(lines)
        text = "".join(lines[start:end])
        if (tomllib.loads(text).get(parent) or {}).get(child) != shipped:
            raise ValueError(
                f"the shipped [{parent}.{child}] table could not be cut from its "
                f"text whole; what was cut parses to something else"
            )
        return text.rstrip("\n") + "\n"
    raise ValueError(f"the shipped [{parent}.{child}] table has no header of its own to cut at")


def _child_appended(
    text: str, parent: str, child: str, table: Mapping[str, Any], block: str, marker: str
) -> str | None:
    """``text`` with the table appended, or None unless ``parent`` gained only this table."""
    head = text if text.endswith("\n") or not text else text + "\n"
    gap = "" if not head or head.endswith("\n\n") else "\n"
    joined = head + gap + marker + "\n" + block
    old = tomllib.loads(text)
    try:
        new = tomllib.loads(joined)
    except tomllib.TOMLDecodeError:
        return None
    if {k: v for k, v in old.items() if k != parent} != {
        k: v for k, v in new.items() if k != parent
    }:
        return None
    before = old.get(parent) or {}
    if not isinstance(before, dict) or new.get(parent) != {**before, child: table}:
        return None
    return joined


def _child_added(
    text: str,
    kind: str,
    parent: str,
    child: str,
    table: Mapping[str, Any],
    block: str,
    marker: str,
    held: list[Held],
) -> str | None:
    """``text`` with the shipped ``[PARENT.CHILD]`` table appended and loading, or None.

    None holds the entry, with why and the hand edit: when the copy's text
    cannot take the table without anything else moving (a parent written
    inline cannot be added to), and when the loader refuses the result.
    """
    entry_id = child if kind == VOCABULARY else f"{parent}.{child}"
    placed = _child_appended(text, parent, child, table, block, marker)
    if placed is None:
        held.append(
            Held(
                kind=kind,
                id=entry_id,
                reasons=(
                    f"the copy's text could not take [{parent}.{child}] without "
                    f"moving something it holds; add it by hand from the shipped "
                    f"template",
                ),
            )
        )
        return None
    loaded = _loads(placed)
    if isinstance(loaded, list):
        held.append(Held(kind=kind, id=entry_id, reasons=tuple(loaded)))
        return None
    return placed


def _words(bucket: taxonomy.Bucket) -> dict[str, list[tuple[str, str]]]:
    """Every source or tag word a bucket answers to, folded, with each spelling and place that files it.

    Every place and spelling, not the first, so one hold names every line a
    person must take out (U133).
    """
    found: dict[str, list[tuple[str, str]]] = {}

    def add(word: str, where: str) -> None:
        places = found.setdefault(word.casefold().strip(), [])
        if (word, where) not in places:
            places.append((word, where))

    for word in (*bucket.aliases, *bucket.tag_aliases):
        add(word, bucket.id)
    subs = (*bucket.subs, *((bucket.single_sub,) if bucket.single_sub is not None else ()))
    for sub in subs:
        for word in sub.tag_aliases:
            add(word, f"{bucket.id}, its sub {sub.id}")
    if bucket.sub_by_source is not None:
        for source, sub_id in bucket.sub_by_source.map.items():
            add(source, f"{bucket.id}, its source map row to {sub_id}")
    return found


def _collisions(
    candidate: taxonomy.Bucket, held_by: taxonomy.Taxonomy, shipped: taxonomy.Taxonomy
) -> list[str]:
    """The sentences naming each place of the copy's that already files one of the candidate's words.

    A word the shipped template itself files in both places is not a clash,
    since that is the shipped shape. A vocabulary row writing a clashing word is
    named too, since the copy would not load with the word out and the row left
    (U133).
    """
    designed = {bucket.id: set(_words(bucket)) for bucket in shipped.buckets}
    filed: dict[str, list[tuple[str, str, str]]] = {}
    for bucket in held_by.buckets:
        for word, places in _words(bucket).items():
            filed.setdefault(word, []).extend((bucket.id, s, w) for s, w in places)
    clash: dict[str, list[str]] = {}
    clashing: set[tuple[str, str]] = set()
    for word in _words(candidate):
        for owner, spelling, where in filed.get(word, ()):
            if word in designed.get(owner, set()):
                continue
            if spelling not in clash.setdefault(where, []):
                clash[where].append(spelling)
            clashing.add((owner, word))
    out = [
        f"the copy's bucket {where} already files {', '.join(repr(w) for w in sorted(words))}; "
        f"take {'that word' if len(words) == 1 else 'those words'} out of it by hand"
        for where, words in sorted(clash.items())
    ]
    for table in held_by.vocabularies:
        for row in table.words:
            if (row.bucket, row.tag.casefold().strip()) in clashing:
                out.append(
                    f"the copy's [vocabulary.{table.source}] row {row.word!r} writes {row.tag!r}, "
                    f"and the copy does not load with that row once the word is out; take "
                    f"the row out with it, and write it back after the upgrade if the "
                    f"{candidate.id} bucket's own words do not answer for {row.word!r}"
                )
    return out


def _raise_version(text: str, version: int) -> str | None:
    """``text`` stating ``version``, or None when its one top level line cannot be found."""
    lines = text.splitlines(keepends=True)
    hits = []
    for index, line in enumerate(lines):
        if _HEADER.match(line.rstrip("\n")):
            break
        if _VERSION.match(line.rstrip("\n")):
            hits.append(index)
    if len(hits) != 1:
        return None
    index = hits[0]
    ending = "\n" if lines[index].endswith("\n") else ""
    match = _VERSION.match(lines[index].rstrip("\n"))
    assert match is not None
    lines[index] = f"schema_version = {version}{match.group(2)}{ending}"
    return "".join(lines)


def _loads(text: str) -> taxonomy.Taxonomy | list[str]:
    """The parsed copy, or every problem the loader names."""
    try:
        return taxonomy.load_taxonomy(text)
    except taxonomy.TaxonomyError as exc:
        return list(exc.problems)


def _kept_whole(before: str, after: str, kind: str, entry: Mapping[str, Any]) -> bool:
    """True when ``after`` is ``before`` with ``entry`` added to ``kind`` and nothing else moved.

    False, never a ``ValueError``, when ``after`` does not parse: an inline
    declaration is a hold for the person's hand, while a ``ValueError`` from the
    planner is read as a defect in the shipped template.
    """
    old = tomllib.loads(before)
    try:
        new = tomllib.loads(after)
    except tomllib.TOMLDecodeError:
        return False
    if {k: v for k, v in old.items() if k != kind} != {k: v for k, v in new.items() if k != kind}:
        return False
    listed = list(new.get(kind) or ())
    if listed.count(entry) != 1:
        return False
    listed.remove(entry)
    return listed == list(old.get(kind) or ())


def _placed(
    text: str, kind: str, entry: Mapping[str, Any], block: str, order: list[str], marker: str
) -> str | None:
    """``text`` with ``block`` where the shipped template places it among the copy's entries.

    Before the copy's entry that follows it in the shipped order, or after its
    last of that kind, since declared order is behaviour: menus list buckets in
    it and a tie between words goes to the first declared. Falls back to the
    end of the text, and returns None unless every entry the copy held is
    unchanged.
    """
    piece = marker + "\n" + block
    lines = text.splitlines(keepends=True)
    if lines and not lines[-1].endswith("\n"):
        lines[-1] += "\n"
    blocks = _blocks("".join(lines))
    own = [(position, start) for position, (name, start, _) in enumerate(blocks) if name == kind]
    held_ids = [str(e.get("id", "")) for e in tomllib.loads(text).get(kind) or ()]
    at: int | None = None
    if own and len(own) == len(held_ids):
        later = order[order.index(str(entry["id"])) + 1 :]
        following = [i for i in later if i in held_ids]
        if following:
            at = own[held_ids.index(following[0])][1]
        else:
            last = own[-1][0]
            at = len(lines)
            for name, start, _ in blocks[last + 1 :]:
                if not name.startswith(f"{kind}."):
                    at = start
                    break
    tries = [at] if at is not None else []
    tries.append(len(lines))
    for index in tries:
        head = "".join(lines[:index])
        tail = "".join(lines[index:])
        gap = "" if not head or head.endswith("\n\n") else "\n"
        joined = head + gap + piece + ("\n" + tail if tail else "")
        if _kept_whole(text, joined, kind, entry):
            return joined
    return None


def plan(active_text: str, shipped_text: str, *, template: str) -> Plan:
    """What the copy lacks and the copy with every entry it can take added.

    Raises ``taxonomy.TaxonomyError`` when the active copy does not load, and a
    plain ``ValueError`` when the shipped text does not load or cannot be cut,
    a defect in packaged data and never the person's copy.
    """
    active = taxonomy.load_taxonomy(active_text)
    try:
        shipped = taxonomy.load_taxonomy(shipped_text)
    except taxonomy.TaxonomyError as exc:
        raise ValueError(f"the shipped {template!r} template does not load: {exc}") from None
    shipped_data: Mapping[str, Any] = tomllib.loads(shipped_text)
    held: list[Held] = []

    text = active_text
    version = active.schema_version
    if active.schema_version < shipped.schema_version:
        raised = _raise_version(active_text, shipped.schema_version)
        if raised is None:
            held.append(
                Held(
                    kind="schema_version",
                    id=str(shipped.schema_version),
                    reasons=(
                        "the copy's one top level schema_version line could not be found to "
                        f"raise; write schema_version = {shipped.schema_version} by hand",
                    ),
                )
            )
        else:
            loaded = _loads(raised)
            if isinstance(loaded, list):
                held.append(Held(kind="schema_version", id=str(shipped.schema_version), reasons=tuple(loaded)))
            else:
                text, version = raised, shipped.schema_version

    added: dict[str, list[str]] = {SUB_CLASS: [], BUCKET: []}
    current = taxonomy.load_taxonomy(text)
    present = {
        SUB_CLASS: {entry.id for entry in active.sub_classes},
        BUCKET: {bucket.id for bucket in active.buckets},
    }
    marker = MARKER.format(verb=VERB, template=template, version=shipped.schema_version)
    for kind in (SUB_CLASS, BUCKET):
        order = [str(e.get("id", "")) for e in shipped_data.get(kind) or ()]
        for raw in shipped_data.get(kind) or ():
            entry_id = str(raw.get("id", ""))
            if entry_id in present[kind]:
                continue
            block = cut(shipped_text, kind, entry_id)
            if kind == BUCKET:
                (candidate,) = [b for b in shipped.buckets if b.id == entry_id]
                clashes = _collisions(candidate, current, shipped)
                if clashes:
                    held.append(Held(kind=kind, id=entry_id, reasons=tuple(clashes)))
                    continue
            placed = _placed(text, kind, raw, block, order, marker)
            if placed is None:
                held.append(
                    Held(
                        kind=kind,
                        id=entry_id,
                        reasons=(
                            "the copy's text could not be added to without moving an entry "
                            "it holds; add it by hand from the shipped template",
                        ),
                    )
                )
                continue
            loaded = _loads(placed)
            if isinstance(loaded, list):
                held.append(Held(kind=kind, id=entry_id, reasons=tuple(loaded)))
                continue
            text = placed
            added[kind].append(entry_id)
            current = loaded
    text, sources, rows = _vocabularies(text, shipped_text, shipped, shipped_data, marker, held)
    text, children = _child_tables(text, shipped_text, shipped_data, marker, held)
    return Plan(
        template=template,
        from_version=active.schema_version,
        to_version=version,
        shipped_version=shipped.schema_version,
        classes=tuple(added[SUB_CLASS]),
        buckets=tuple(added[BUCKET]),
        held=tuple(held),
        before=active_text,
        after=text,
        keywords=_keyword_rules(tuple(added[BUCKET]), active, shipped),
        vocabularies=sources,
        tables=children,
        rows=rows,
    )


def _row_line(row: taxonomy.VocabularyWord) -> str:
    """One row as the shipped table writes it, on a line of its own."""
    word, tag = json.dumps(row.word), json.dumps(row.tag)
    return f"  {{ word = {word}, tag = {tag} }},\n"


def _later_rows(
    copy: taxonomy.Taxonomy, shipped: taxonomy.Taxonomy, source: str
) -> tuple[list[taxonomy.VocabularyWord], list[taxonomy.VocabularyWord]]:
    """The shipped :data:`LATER_ROWS` of ``source`` the copy can take, and those it cannot.

    A row is left out when the copy already answers for the word, by a row, an
    alias or a rule of its own, which this row would override; and when its tag
    does not name in the copy the folder it names in the shipped template. A
    copy filing Jazz as a style of another bucket is one such: a row writing it
    would stop the copy loading once that style's words are taken out (U133).
    """
    later = LATER_ROWS.get(source, ())
    take: list[taxonomy.VocabularyWord] = []
    leave: list[taxonomy.VocabularyWord] = []
    for row in (shipped.vocabulary(source) or {}).values():
        if row.word not in later:
            continue
        try:
            unanswered = routing.suggest_tag(copy, row.word, source=source).off_taxonomy
        except ValueError:
            # A rule of the copy's own names this word and is mistyped: still the
            # person's answer, and never the shipped template's fault.
            unanswered = False
        same_folder = copy.named_folder(row.tag) == (row.bucket, row.sub)
        (take if unanswered and same_folder else leave).append(row)
    return take, leave


def _with_rows(
    text: str, source: str, rows: list[taxonomy.VocabularyWord], marker: str
) -> str | None:
    """``text`` with ``rows`` first in the copy's ``[vocabulary.SOURCE]``, or None.

    First, so no line of the copy's needs a comma added. None unless the rows
    are all that moved.
    """
    lines = text.splitlines(keepends=True)
    blocks = _blocks(text)
    for position, (name, _start, header) in enumerate(blocks):
        if name != f"{VOCABULARY}.{source}":
            continue
        end = blocks[position + 1][1] if position + 1 < len(blocks) else len(lines)
        for index in range(header + 1, end):
            if _ROWS_OPEN.match(lines[index].rstrip("\n")) is None:
                continue
            piece = [f"  {marker}\n", *(_row_line(row) for row in rows)]
            joined = "".join([*lines[: index + 1], *piece, *lines[index + 1 :]])
            wanted = tomllib.loads(text)
            table = wanted[VOCABULARY][source]
            table["words"] = [*({"word": r.word, "tag": r.tag} for r in rows), *table["words"]]
            try:
                return joined if tomllib.loads(joined) == wanted else None
            except tomllib.TOMLDecodeError:
                return None
    return None


def _rows_added(
    text: str, source: str, rows: list[taxonomy.VocabularyWord], marker: str, held: list[Held]
) -> str | None:
    """``text`` with ``rows`` in the table it holds, or None with the rows held for a hand edit."""
    placed = _with_rows(text, source, rows, marker)
    if placed is not None and not isinstance(_loads(placed), list):
        return placed
    held.append(
        Held(
            kind=VOCABULARY_ROW,
            id=source,
            reasons=(
                f"the copy's [{VOCABULARY}.{source}] is written in a shape this verb does not "
                f"edit; write these rows into it by hand, each in the shape the table's own "
                f"rows have: {' '.join(_row_line(row).strip() for row in rows)}",
            ),
        )
    )
    return None


def _vocabularies(
    text: str,
    shipped_text: str,
    shipped: taxonomy.Taxonomy,
    shipped_data: Mapping[str, Any],
    marker: str,
    held: list[Held],
) -> tuple[str, tuple[str, ...], tuple[tuple[str, str], ...]]:
    """``text`` with every shipped vocabulary table it lacks appended, their sources, and
    each row added to a table it holds.

    A table the copy already declares for that source gains the
    :data:`LATER_ROWS` it can take and is otherwise never touched; an empty one
    is the person's choice and gains nothing.
    """
    shipped_tables = shipped_data.get(VOCABULARY) or {}
    added: list[str] = []
    rows: list[tuple[str, str]] = []
    for source, table in shipped_tables.items():
        present = tomllib.loads(text).get(VOCABULARY)
        copy = taxonomy.load_taxonomy(text)
        take, leave = _later_rows(copy, shipped, source)
        if isinstance(present, dict) and source in present:
            grown = (
                _rows_added(text, source, take, marker, held)
                if take and copy.vocabulary(source)
                else None
            )
            if grown is not None:
                text = grown
                rows.extend((source, row.word) for row in take)
            continue
        if present is not None and not isinstance(present, dict):
            held.append(
                Held(
                    kind=VOCABULARY,
                    id=source,
                    reasons=(
                        f"the copy's {VOCABULARY} is not a table of sources, so "
                        f"[{VOCABULARY}.{source}] cannot be added; add it by hand from "
                        f"the shipped template",
                    ),
                )
            )
            continue
        left = {row.word for row in leave}
        out = {_row_line(row) for row in leave}
        lines = cut_table(shipped_text, source).splitlines(keepends=True)
        block = "".join(line for line in lines if line not in out)
        table = {**table, "words": [row for row in table["words"] if row["word"] not in left]}
        placed = _child_added(text, VOCABULARY, VOCABULARY, source, table, block, marker, held)
        if placed is not None:
            text = placed
            added.append(source)
    return text, tuple(added), tuple(rows)


def _child_tables(
    text: str,
    shipped_text: str,
    shipped_data: Mapping[str, Any],
    marker: str,
    held: list[Held],
) -> tuple[str, tuple[str, ...]]:
    """``text`` with each shipped table of :data:`TABLES` it lacks appended, and their names.

    After the version is raised, since the loader refuses the Peak band under
    an older one, and after every other entry, so a bucket added above is one
    the loader reads the band against. A table the copy already declares,
    with any values, is never touched. A copy that declares no parent table to
    add it beside is held.
    """
    added: list[str] = []
    for parent, child in TABLES:
        table = (shipped_data.get(parent) or {}).get(child)
        if not isinstance(table, dict):
            continue
        present = tomllib.loads(text).get(parent)
        if isinstance(present, dict) and child in present:
            continue
        name = f"{parent}.{child}"
        if not isinstance(present, dict):
            held.append(
                Held(
                    kind=TABLE,
                    id=name,
                    reasons=(
                        f"the copy declares no [{parent}] table, so [{name}] has nothing "
                        f"to sit beside; add both by hand from the shipped template",
                    ),
                )
            )
            continue
        block = cut_child(shipped_text, parent, child)
        placed = _child_added(text, TABLE, parent, child, table, block, marker, held)
        if placed is not None:
            text = placed
            added.append(name)
    return text, tuple(added)


def _keyword_rules(
    added: tuple[str, ...], active: taxonomy.Taxonomy, shipped: taxonomy.Taxonomy
) -> tuple[str, ...]:
    """The keyword rules the shipped template sends to an added bucket and the copy does not.

    The copy's rule is left for a person to repoint by hand (U133).
    """
    copy_rules = {rule.keyword.casefold(): rule.bucket for rule in active.fuzzy}
    out = []
    for rule in shipped.fuzzy:
        if rule.bucket not in added:
            continue
        there = copy_rules.get(rule.keyword.casefold())
        if there == rule.bucket:
            continue
        sends = (
            f"sends a partial match to {there}" if there is not None
            else "has no rule for it"
        )
        out.append(
            f"the shipped template's keyword rule {rule.keyword!r} sends a partial match "
            f"to the {rule.bucket} bucket this adds, and the copy {sends}; the copy's rule "
            f"is left as it is, so repoint it by hand to file those tracks in {rule.bucket}"
        )
    return tuple(out)


# The words a person reads, one wording for doctor and the verb.


def _named(ids: tuple[str, ...]) -> str:
    return ", ".join(ids)


def gap(found: Plan) -> str:
    """One sentence naming the versions and each shipped entry the copy lacks."""
    parts = [
        f"the active copy states schema_version {found.from_version} and the shipped "
        f"{found.template!r} template states {found.shipped_version}"
    ]
    if found.missing_classes:
        parts.append(f"it lacks the class(es) {_named(found.missing_classes)}")
    if found.missing_buckets:
        parts.append(f"it lacks the bucket(s) {_named(found.missing_buckets)}")
    if found.missing_vocabularies:
        parts.append(
            f"it lacks the vocabulary table(s) {_named(_tables(found.missing_vocabularies))}"
        )
    if found.missing_tables:
        parts.append(f"it lacks {_named(table_words(found.missing_tables))}")
    if found.rows:
        parts.append(f"it lacks {_named(row_words(found.rows))}")
    for one in found.held:
        if one.kind == VOCABULARY_ROW:
            parts.append(f"it lacks {held_words(one)}")
    return "; ".join(parts)


def _tables(sources: tuple[str, ...]) -> tuple[str, ...]:
    return tuple(f"[{VOCABULARY}.{source}]" for source in sources)


def table_words(names: tuple[str, ...]) -> tuple[str, ...]:
    """Each table of :data:`TABLES` as a person reads it, by its ``PARENT.CHILD`` name."""
    return tuple(_TABLE_WORDS.get(name, f"[{name}]") for name in names)


def row_words(rows: tuple[tuple[str, str], ...]) -> tuple[str, ...]:
    """Each added row as a person reads it, by its table and its word (U1208)."""
    return tuple(f"the [{VOCABULARY}.{source}] row {word!r}" for source, word in rows)


def remedy(found: Plan) -> str:
    """What the upgrade would do about the gap, and the hand edit for what it holds."""
    parts = []
    taken = [
        *found.classes, *found.buckets, *_tables(found.vocabularies), *table_words(found.tables),
        *row_words(found.rows),
    ]
    if found.writes:
        what = []
        if found.to_version != found.from_version:
            what.append(f"raises schema_version to {found.to_version}")
        if taken:
            what.append(f"adds {_named(tuple(taken))}")
        parts.append(f"{VERB} {' and '.join(what)}, never changing an entry the copy holds")
    for one in found.held:
        named = held_words(one)
        parts.append(f"{named} is held: {'; '.join(one.reasons)}")
    if found.held:
        parts.append(f"then run {VERB} again")
    parts.extend(found.keywords)
    return "; ".join(parts)


def held_words(one: Held) -> str:
    """A held entry as a sentence names it: a table by its header, any other by its id."""
    if one.kind == VOCABULARY:
        return _tables((one.id,))[0]
    if one.kind == VOCABULARY_ROW:
        return f"what [{VOCABULARY}.{one.id}] gained since"
    return table_words((one.id,))[0] if one.kind == TABLE else one.id


class NoCopy(CratekitError):
    """The library holds no active copy, so there is nothing to upgrade.

    Its own type so doctor can tell an absent copy, which is current, from one
    behind or unusable without reading the cause's detail for control flow.
    """


class ShippedUnreadable(CratekitError):
    """The shipped template the configuration names could not be read."""


def read(cfg: config.Config) -> tuple[Path, str, str]:
    """The active copy's path and text, and the shipped text the configuration names.

    Through the loader's read, but an absent copy refuses rather than falls back.
    The loader is imported here, where it is read, since it answers for the
    foreign tree too (U331) and the doctor's help would otherwise load it.
    """
    from cratekit.core import active_taxonomy

    path, active_text = active_taxonomy.read_text(cfg)
    if active_text is None:
        raise NoCopy(
            refuse(
                "config-unusable",
                f"this library has no active taxonomy copy at {path}, so there is nothing "
                f"to upgrade; setup makes one from the shipped template",
                remedy=Remedy.RUN_SETUP,
                origin=_ORIGIN,
                detail={"path": str(path)},
            ).cause
        )
    name = cfg.taxonomy.template
    try:
        shipped_text = taxonomy.shipped_template_text(name)
    except (OSError, ValueError) as exc:
        raise ShippedUnreadable(
            refuse(
                "config-unusable",
                f"the shipped template {name!r} could not be read ({exc}), so there is "
                f"nothing to compare the copy with",
                remedy=Remedy.RUN_SETUP,
                origin=_ORIGIN,
            ).cause
        ) from exc
    return path, active_text, shipped_text


def planned(cfg: config.Config) -> tuple[Path, Plan]:
    """The plan for a configured library, refusing a copy that does not load."""
    path, active_text, shipped_text = read(cfg)
    try:
        return path, plan(active_text, shipped_text, template=cfg.taxonomy.template)
    except taxonomy.TaxonomyError as exc:
        raise refuse(
            "config-unusable",
            f"the active taxonomy copy at {path} is not usable: {exc}; it is repaired by "
            f"hand before it can be upgraded",
            remedy=Remedy.FIX_CONFIG_VALUES,
            origin=_ORIGIN,
            detail={"path": str(path)},
        ) from exc
    except ValueError as exc:
        # A defect in the shipped text, not the person's copy, which is correct.
        raise refuse(
            "internal-error",
            f"the shipped {cfg.taxonomy.template!r} template could not be compared with "
            f"the copy ({exc}); the copy at {path} was not read as the fault",
            remedy=Remedy.REPORT_DEFECT,
            origin=_ORIGIN,
            detail={"path": str(path)},
        ) from exc


# Public names for the pieces the off taxonomy word answers reuse (U194), so
# they edit the copy by this module's rules.
blocks = _blocks
placed = _placed
loads = _loads


__all__ = [
    "BUCKET",
    "LATER_ROWS",
    "MARKER",
    "SUB_CLASS",
    "TABLE",
    "TABLES",
    "VERB",
    "VOCABULARY",
    "VOCABULARY_ROW",
    "Held",
    "NoCopy",
    "Plan",
    "ShippedUnreadable",
    "blocks",
    "cut",
    "cut_child",
    "cut_table",
    "gap",
    "held_words",
    "loads",
    "placed",
    "plan",
    "planned",
    "read",
    "remedy",
    "row_words",
    "table_words",
]
