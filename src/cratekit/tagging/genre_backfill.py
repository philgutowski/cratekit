"""Offer the rows Cratekit already gave a genre that the fallback folder still holds (U1117).

Before U1117 a verb that gave a row its first genre, or replaced one too coarse
to be a genre, recorded no move: ``tag set`` recorded a row only when its old
word named a folder, and ``tag rows`` and ``tag suggest`` recorded nothing. So
a track filed in Electronica / Other while it had no genre, given one since,
sits in its proper folder and in Electronica / Other besides. This is the one
time backfill: it offers each such row as a :mod:`cratekit.adopt.genre_moves`
entry, the question ``adopt move`` then answers under its own gate.

A ROW IS OFFERED ONLY ON EVIDENCE THAT CRATEKIT CHANGED ITS GENRE, never on its
place alone, since a person may have filed it in that folder or changed its
genre by hand. Every one of these must hold:

- the tree holds it in the fallback bucket, in a sub of that folder;
- its row's genre files it into another bucket (never blank, never too coarse,
  never a word only the fallback tier places);
- the row baseline (:mod:`cratekit.write.row_baseline`) judges that genre as
  Cratekit last left or saw it: a change made by hand in rekordbox reads
  ``hand``, and a row with no baseline cannot be judged, so neither is offered;
- its file carries that one word, since rekordbox writes the row alone;
- a Cratekit write of its genre is on record: a genre write the tag write log
  (:func:`cratekit.cli.tag_writes.logged_field_writes`, read by the verb, U1103) attributes to a verb, the file's
  genre hand mark (``tag set``, ``tag suggest --set``, the phone;
  :mod:`cratekit.write.hand_marks`), or an accepted ``tag retag`` answer for the
  file naming it;
- and NO COPY OF A HAND CHANGE is on record: ``tag rows`` copies a row a person
  changed by hand in rekordbox to its file WITH THE HAND MARK (U1026), so its
  sessions' records of the rows it copied, and its genre writes in the log,
  each leave the row ``copied-from-a-hand-change``. A session log with a record
  that cannot be read could hide such a copy, so a hand mark and a logged write
  are then no evidence, only a retag answer is, and the plan says so.

Every row the tree holds in the folder with a genre naming another is listed,
offered or left with its reason, so nothing is counted and not shown.

THE WRITE IS THE ENTRIES AND NOTHING ELSE, inside a guarded session after its
capture, so a restore of that session takes them back (the entry is COUPLED).
It writes no row and removes no membership; ``adopt move`` does, adding before
it removes and leaving a keep folder, a Favorites another playlist holds and a
second genre's folder (U340) as it always has.

Layer: modules. It opens no database of its own and names no verb.
"""

from __future__ import annotations

import os
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Any

from cratekit.adopt import genre_moves
from cratekit.adopt import scan as adopt_scan
from cratekit.adopt.plan import Placements
from cratekit.cli.output import digest_of
from cratekit.core import config, review, routing, session, taxonomy
from cratekit.core.cause import refuse
from cratekit.tagging import retag, rows
from cratekit.write import hand_marks, row_baseline, row_defaults, trees

_ORIGIN = ("tagging", "genre_backfill")

#: The name a session record carries for this write, and a digest is kinded by.
WORKFLOW = "adopt-backfill"

#: What a listed row comes to.
OFFER = "offer"
LEAVE = rows.LEAVE

#: Why a listed row is not offered.
CHANGED_BY_HAND = rows.CHANGED_BY_HAND
NO_BASELINE = "no-baseline"
FILE_DIFFERS = "file-differs"
NO_WRITE_RECORD = "no-write-on-record"
COPIED_BY_HAND = "copied-from-a-hand-change"
ALREADY_RECORDED = "already-recorded"

#: The evidence an offered row carries: a logged genre write, the file's hand
#: mark, or a retag answer.
BY_TAG_WRITE = "tag-write-log"
BY_HAND_MARK = "hand-mark"
BY_RETAG_ANSWER = "retag-answer"

#: The verb, as the tag write log names it, whose genre write on a file is a copy
#: of a person's hand change in rekordbox (U1026), never evidence of Cratekit's.
COPY_VERB = "tag rows"

#: The outcomes, in the order a summary lists them, zero filled. The last two
#: are counted and not listed: rows the folder holds that still need a genre,
#: and rows whose genre files them into the fallback bucket itself.
NEEDS_GENRE = "needs-genre"
ITS_OWN_FOLDER = "its-own-folder"
OUTCOMES: tuple[str, ...] = (
    OFFER, CHANGED_BY_HAND, COPIED_BY_HAND, NO_BASELINE, FILE_DIFFERS, NO_WRITE_RECORD,
    ALREADY_RECORDED, NEEDS_GENRE, ITS_OWN_FOLDER,
)


@dataclass(frozen=True, slots=True)
class Item:
    """One row the fallback folder holds whose genre names another folder."""

    content_id: str
    path: str
    genre: str
    #: The bucket its genre files it into, the one ``adopt move`` adds it to.
    into: str
    action: str
    reason: str = ""
    #: What shows Cratekit wrote the genre, on an offered row.
    evidence: str = ""

    def digested(self) -> dict[str, str]:
        """What the digest covers. NOT THE PATH, so a rehearsal digests equal."""
        return {
            "content_id": self.content_id,
            "genre": self.genre,
            "into": self.into,
            "action": self.action,
            "reason": self.reason,
            "evidence": self.evidence,
        }

    def to_json(self) -> dict[str, str]:
        return {**self.digested(), "path": self.path}


@dataclass(frozen=True, slots=True)
class Backfill:
    """Every listed row, the count of every outcome, and the folder they leave."""

    bucket: str
    items: tuple[Item, ...]
    counts: Mapping[str, int]
    #: False when the tree could not be read, so nothing could be offered.
    tree_read: bool = True
    #: True when a session record could not be read, so only a retag answer
    #: is evidence (:class:`Records`).
    records_unread: bool = False

    @property
    def offers(self) -> tuple[Item, ...]:
        return tuple(item for item in self.items if item.action == OFFER)

    @property
    def digest(self) -> str:
        """The fingerprint an approval is bound to, with no path and no time."""
        return digest_of(
            {
                "kind": WORKFLOW,
                "bucket": self.bucket,
                "tree_read": self.tree_read,
                "records_unread": self.records_unread,
                "items": [item.digested() for item in self.items],
                "counts": dict(self.counts),
            }
        )


@dataclass(frozen=True, slots=True)
class Records:
    """What is on record about who wrote each file's genre, read once a plan."""

    #: Files a verb's genre write changed, by absolute path, the copies aside.
    written: frozenset[str] = frozenset()
    #: Files ``tag rows`` wrote a genre on, by absolute path: copies of hand changes.
    copied_paths: frozenset[str] = frozenset()
    #: Rows a ``tag rows`` session record names as copied to their file.
    copied_ids: frozenset[str] = frozenset()
    #: True when a session record could not be read, so a copy may be unseen.
    copies_unread: bool = False
    answers: Mapping[str, review.Item] = MappingProxyType({})


def read_records(cfg: config.Config, logged: Mapping[str, frozenset[str]]) -> Records:
    """The tag write log's genre writes, ``logged`` (each file a verb's genre write
    changed and the verbs, read by the caller), the ``tag rows`` session records
    and the retag answers."""
    copied_paths = {path for path, verbs in logged.items() if COPY_VERB in verbs}
    written = {path for path, verbs in logged.items() if verbs - {COPY_VERB}}
    parsed, unread = session.scan_log(cfg)
    copied_ids = {
        str(entry.get("content_id"))
        for record in parsed
        if record.workflow == rows.WORKFLOW
        for entry in record.detail.get(rows.RECORD_KEY) or ()
        if isinstance(entry, Mapping)
    }
    return Records(
        written=frozenset(written),
        copied_paths=frozenset(copied_paths),
        copied_ids=frozenset(copied_ids),
        copies_unread=bool(unread),
        answers=MappingProxyType(dict(_retag_answers(cfg))),
    )


def _retag_answers(cfg: config.Config) -> Mapping[str, review.Item]:
    """Every ``tag retag`` item ever offered, by item identifier, read once. NO QUEUE
    IS NO ANSWER: a store that does not exist is not made by a plan."""
    if not review.queue_path(cfg).exists():
        return {}
    with review.open_store(cfg) as store:
        return retag.decided_index(store)


def _retag_answered(answers: Mapping[str, review.Item], path: str, genre: str) -> bool:
    """Whether a person's ``tag retag`` answer for this file named ``genre``."""
    item_id = review.item_id_for(str(review.Queue.GENRE), retag.KIND, retag.identity_for(path))
    found = answers.get(item_id)
    return found is not None and retag.accepted_genre(found) == genre


def _evidence(path: Path, genre: str, records: Records) -> str:
    """What shows Cratekit wrote this genre, or empty. AN UNREADABLE MARK IS NO
    EVIDENCE here, the reverse of every automatic writer's reading, since this
    reading offers a removal."""
    # A RECORD THAT COULD NOT BE READ MAY HIDE A COPY, which carries the mark
    # and a logged write under any verb that drove ``tag rows``' engine.
    if records.copies_unread:
        return BY_RETAG_ANSWER if _retag_answered(records.answers, str(path), genre) else ""
    if os.path.abspath(path) in records.written:
        return BY_TAG_WRITE
    if hand_marks.read_mark(path, "genre"):
        return BY_HAND_MARK
    if _retag_answered(records.answers, str(path), genre):
        return BY_RETAG_ANSWER
    return ""


def plan_backfill(
    cfg: config.Config,
    db: Any,
    declared: taxonomy.Taxonomy,
    held: Placements,
    *,
    logged: Mapping[str, frozenset[str]],
    probe: Callable[[Path], adopt_scan.Readability] = adopt_scan.probe_readability,
) -> Backfill:
    """Read every row the fallback folder holds and give each one outcome.

    ``logged`` is the tag write log's genre writes, read by the verb
    (:func:`cratekit.cli.tag_writes.logged_field_writes`); it is required, since
    a log not asked would hide a ``tag rows`` copy it names.

    ``held`` is the tree as adoption reads it. A TREE THAT COULD NOT BE READ
    OFFERS NOTHING AND SAYS SO: a row is offered only where the tree is read to
    hold it. Only values are returned, so the handle may be a read one.
    """
    bucket = declared.fallback.bucket
    counts = dict.fromkeys(OUTCOMES, 0)
    if not held.read:
        return Backfill(bucket, (), MappingProxyType(counts), tree_read=False)
    mapped = {
        str(row.ID): row
        for row in db.get_content()
        if not trees.soft_delete_marker(row) and held.holds(bucket, str(row.ID))
    }
    if not mapped:
        return Backfill(bucket, (), MappingProxyType(counts))
    baseline = row_baseline.read(cfg, db)
    moved = genre_moves.read(cfg)
    records = read_records(cfg, logged)
    items: list[Item] = []
    for track in rows.scanned(cfg, mapped, declared, probe):
        genre = track.genre.strip()
        into = routing.files_by_genre(declared, genre)
        if into is None:
            counts[NEEDS_GENRE] += 1
            continue
        if into == bucket:
            counts[ITS_OWN_FOLDER] += 1
            continue
        reason, evidence = _judged(track, genre, baseline, moved, records, bucket)
        counts[reason or OFFER] += 1
        items.append(
            Item(
                track.content_id, str(track.path or ""), genre, into,
                LEAVE if reason else OFFER, reason=reason, evidence=evidence,
            )
        )
    items.sort(key=lambda item: item.content_id)
    return Backfill(
        bucket, tuple(items), MappingProxyType(counts), records_unread=records.copies_unread
    )


def _judged(
    track: adopt_scan.ScannedTrack,
    genre: str,
    baseline: row_baseline.Baseline,
    moved: Mapping[str, frozenset[str]],
    records: Records,
    bucket: str,
) -> tuple[str, str]:
    """Why a row is left, or empty and the evidence it is offered on."""
    if bucket in moved.get(track.content_id, frozenset()):
        return ALREADY_RECORDED, ""
    verdict = baseline.judge(row_baseline.GENRE, track.content_id, genre)
    if verdict is row_baseline.Verdict.HAND:
        return CHANGED_BY_HAND, ""
    if verdict is not row_baseline.Verdict.SAME:
        return NO_BASELINE, ""
    if track.readability is not adopt_scan.Readability.READABLE or track.path is None:
        return FILE_DIFFERS, ""
    path = Path(track.path)
    word, outcome = rows._file_word(path)
    if outcome or word != genre or rows._file_words(path):
        return FILE_DIFFERS, ""
    # A PERSON'S HAND CHANGE COPIED TO THE FILE IS STILL A PERSON'S (U1026).
    if track.content_id in records.copied_ids or os.path.abspath(path) in records.copied_paths:
        return COPIED_BY_HAND, ""
    evidence = _evidence(path, genre, records)
    return ("", evidence) if evidence else (NO_WRITE_RECORD, "")


def assert_plan_unchanged(approved: Backfill, again: Backfill) -> None:
    """Refuse, writing nothing, when the plan taken again is not the plan approved."""
    if again.digest == approved.digest:
        return
    shown = {item.content_id: item.digested() for item in approved.items}
    found = {item.content_id: item.digested() for item in again.items}
    moved = sorted(key for key in set(shown) | set(found) if shown.get(key) != found.get(key))
    raise refuse(
        "decision-stale",
        f"the plan taken again is not the approved plan ({len(moved)} row(s) moved), so "
        f"nothing was written: " + row_defaults.named(moved or ["the plan's totals"]),
        steps=("run the verb again and approve the plan as it is now",),
        origin=_ORIGIN,
        detail={"moved": moved},
    )


def entries(plan: Backfill) -> tuple[dict[str, frozenset[str]], dict[str, str]]:
    """What :func:`cratekit.adopt.genre_moves.record` is given: each offered row
    and the bucket it leaves, and the bucket each now files into."""
    offers = plan.offers
    return (
        {item.content_id: frozenset({plan.bucket}) for item in offers},
        {item.content_id: item.into for item in offers},
    )


def write(
    cfg: config.Config, db: Any, plan: Backfill, *, analysis_roots: Iterable[Path | str]
) -> str:
    """Record every offered row's entry inside one guarded session, after its
    capture, and answer the session. Writes no row."""
    moved, into = entries(plan)
    with session.assert_gates(
        cfg,
        workflow=WORKFLOW,
        analysis_roots=row_defaults.watched_roots(analysis_roots),
        keep=session.Keep.RECORD,
    ) as gates:
        record, _capture = trees.attached_capture(gates, cfg, db)
        # AFTER THE CAPTURE, so a restore of this session takes them back.
        genre_moves.record(cfg, moved, into=into)
        # THE ENTRIES ARE THIS SESSION'S COMMIT, recorded as one, so a restore
        # reads the session as work it would discard (R-12).
        row_defaults.record_commit(record, genre_moves.STATE_KEY, len(moved), cfg)
        return record.session_id


def unrecorded(cfg: config.Config, plan: Backfill) -> tuple[str, ...]:
    """The offered rows whose entry does not read back holding the bucket."""
    found = genre_moves.read(cfg)
    return tuple(
        item.content_id
        for item in plan.offers
        if plan.bucket not in found.get(item.content_id, frozenset())
    )


def payload(plan: Backfill) -> dict[str, Any]:
    """What the gate shows: the folder, every listed row and the counts."""
    return {
        "digest": plan.digest,
        "items": [item.to_json() for item in plan.items],
        "totals": {
            "bucket": plan.bucket, "tree_read": plan.tree_read,
            "records_unread": plan.records_unread, "offered": len(plan.offers),
            **dict(plan.counts),
        },
        "chunk": None,
    }


__all__ = [
    "ALREADY_RECORDED", "BY_HAND_MARK", "BY_RETAG_ANSWER", "BY_TAG_WRITE", "CHANGED_BY_HAND",
    "COPIED_BY_HAND", "COPY_VERB", "FILE_DIFFERS", "Records", "read_records",
    "ITS_OWN_FOLDER", "LEAVE", "NEEDS_GENRE", "NO_BASELINE", "NO_WRITE_RECORD", "OFFER",
    "OUTCOMES", "WORKFLOW", "Backfill", "Item", "assert_plan_unchanged", "entries",
    "payload", "plan_backfill", "unrecorded", "write",
]
