"""``crate metadata mytags-vocals`` with a person's vocals answers read first (U999).

The plan and the write are :mod:`cratekit.write.metadata_cli`'s. That module is
in the write layer, which may not read the swipe answers store (KTD23), so this
one reads each row's standing vocals answer and hands it down: a hand ``yes``
gives ``vox`` whatever the score, a hand ``no`` never has it added back.

THE ANSWER THAT STANDS is the latest by decision 10 of idea #1148, across every
phone, read by :func:`cratekit.swipe.vocals.hand_answers` on the verb's own
handle, the same test ``swipe apply`` plans by: an answer of no effect, or one
on a row gone or no longer the track the phone was shown, is not read. A
missing store is no answers, and is never created here.

A CHANGE MADE BY HAND IN REKORDBOX IS AN ANSWER TOO (U1026): a row whose vocal
My Tags differ from what Cratekit last left or saw on it
(:mod:`cratekit.write.row_baseline`) was changed by hand: ``vox`` put on is a
hand ``yes`` and taken off a hand ``no``, a gender alone changed answers
nothing, and no value taken off by hand, a gender among them, is added back,
here or by ``swipe apply`` (:func:`cratekit.write.vox_tag.taken_off_by_hand`). It outranks a phone answer, since
every Cratekit write of the tags, ``swipe apply``'s too, moves the baseline, so a
difference from it is the latest act on the row. A library with no live Vocals
category reads as every row carrying none, as the tagger reads it. The verb records the rows it did not judge changed by
hand as it reads them; the audit only reads.

Layer: modules. The swipe package is imported where it is called, so the verb
builds with the swipe toggle off.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from cratekit.core import config
from cratekit.write import metadata_cli, row_baseline, trees, vox_tag


@dataclass(frozen=True, slots=True)
class InRekordbox:
    """What the vocal tags in rekordbox say against the baseline: each hand answer,
    the values taken off by hand, the rows with no baseline, and each other row's
    tags as seen."""

    answers: dict[str, str]
    withheld: dict[str, frozenset[str]]
    unjudged: int
    seen: dict[str, tuple[str, ...]]


def hand_answers(cfg: config.Config, db: Any) -> dict[str, str]:
    """Each row's standing vocals answer from the phones on ``db``, ``yes`` or ``no``, by content id."""
    from cratekit.swipe import store, vocals

    path = store.store_path(cfg)
    if not path.is_file():
        return {}
    with store.open_store(path=path) as held:
        history = store.history(held)
    return vocals.hand_answers(db, history)


def in_rekordbox(cfg: config.Config, db: Any) -> InRekordbox:
    """Each live row's vocal tags judged against its baseline. An unreadable
    baseline refuses."""
    baseline = row_baseline.read(cfg, db)
    carriers = vox_tag.vocal_carriers(db) or {}
    live = [str(row.ID) for row in db.get_content() if not trees.soft_delete_marker(row)]
    answers: dict[str, str] = {}
    withheld: dict[str, frozenset[str]] = {}
    seen: dict[str, tuple[str, ...]] = {}
    unjudged = 0
    for content_id in live:
        carries = row_baseline.vocals(carriers.get(content_id, ()))
        verdict = baseline.judge(row_baseline.VOCALS, content_id, carries)
        if verdict is row_baseline.Verdict.HAND:
            was = frozenset(baseline.values[row_baseline.VOCALS][content_id])
            # AN ANSWER ONLY WHEN ``vox`` ITSELF WAS PUT ON OR TAKEN OFF: a gender
            # alone changed answers nothing, and is never written over.
            vox = metadata_cli.VALUE_VOX
            if (vox in carries) != (vox in was):
                answers[content_id] = metadata_cli.HAND_YES if vox in carries else metadata_cli.HAND_NO
            withheld[content_id] = was - set(carries)
            continue
        unjudged += verdict is row_baseline.Verdict.UNJUDGED
        seen[content_id] = carries
    return InRekordbox(answers, withheld, unjudged, seen)


def _merged(cfg: config.Config, db: Any, found: InRekordbox) -> metadata_cli.HandAnswers:
    """The phones' answers with the hand changes in rekordbox over them."""
    merged = metadata_cli.HandAnswers({**hand_answers(cfg, db), **found.answers})
    merged.unjudged = found.unjudged
    merged.withheld = found.withheld
    return merged


def standing_answers(cfg: config.Config, db: Any) -> metadata_cli.HandAnswers:
    """Each row's standing vocals answer on ``db``, ``yes`` or ``no``, by content id:
    a hand change in rekordbox over a phone's answer. Reads only."""
    return _merged(cfg, db, in_rekordbox(cfg, db))


def answered_and_recorded(cfg: config.Config, db: Any) -> metadata_cli.HandAnswers:
    """:func:`standing_answers`, then every row not changed by hand recorded as seen,
    so the next run judges a change made after this one (U1026)."""
    found = in_rekordbox(cfg, db)
    row_baseline.record(cfg, db, row_baseline.VOCALS, found.seen)
    return _merged(cfg, db, found)


def build_mytags_vocals(parser: Any, entry: Any) -> None:
    """Declare the verb as the write layer does, with this handler."""
    metadata_cli.build_mytags_vocals(parser, entry)
    parser.set_defaults(_handler=mytags_vocals)


def mytags_vocals(ctx: Any) -> Any:
    """The write layer's verb, given the hand answers."""
    return metadata_cli.mytags_vocals(ctx, hand=answered_and_recorded)


__all__ = [
    "InRekordbox", "answered_and_recorded", "build_mytags_vocals", "hand_answers", "in_rekordbox",
    "mytags_vocals", "standing_answers",
]
