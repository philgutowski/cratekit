"""``crate metadata mytags-vocals`` with a person's vocals answers read first (U999).

The plan and the write are :mod:`cratekit.write.metadata_cli`'s. That module is
in the write layer, which may not read the swipe answers store (KTD23), so this
one reads each row's standing vocals answer and hands it down: a hand ``yes``
gives ``vox`` whatever the score, a hand ``no`` never has it added back.

THE ANSWER THAT STANDS is the latest by decision 10 of idea #1148, across every
phone, read by :func:`cratekit.swipe.vocals.hand_answers` on the verb's own
handle, the same test ``swipe apply`` plans by: an answer of no effect (save one over a
``vox`` taken off by hand, R-3366), or one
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

ON THE REHEARSAL RULE (U1180): the verb's handler sits here, a layer above the
plan and the write, since the write layer sits below the rehearsal area. Every
row it writes is new, a vocal value on a row that lacks it and a My Tag the
library lacks, so its plan only adds: it goes straight to its gate, read
``skipped``, unless it adds more than ``gates.rehearsal_threshold`` or its write
is unproven or changed since its last equal rehearsal. A value a row already
carries is no add. The write's handle is marked adds only, live and on the
copy. ``--rehearse`` READS THE HAND CHANGES AND RECORDS NONE live: the baseline
is moved on the copy alone.

Layer: modules. The swipe package is imported where it is called, so the verb
builds with the swipe toggle off.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from cratekit.cli.output import Envelope, confirm_gate, load_config
from cratekit.core import config, rb_writer, session
from cratekit.core.cause import Outcome
from cratekit.intake import rehearsal_ask, rehearsal_rule, rehearsal_verbs
from cratekit.write import metadata_cli, row_baseline, trees, vox_tag

#: The verb on the rehearsal rule, as its records and refusals name it. The hand
#: answers decide what is written, so this module and the swipe package's that read
#: them are its write code beside the landing's net.
VERB = rehearsal_verbs.Verb(
    name="metadata mytags-vocals",
    rehearse="crate metadata mytags-vocals --rehearse",
    sources=(
        *rehearsal_verbs.WRITE_SOURCES,
        "swipe/answers.py", "swipe/plan.py", "swipe/vocals.py", "vocals/mytags.py",
    ),
)

#: The gate ``--apply`` stops at, the write layer's own name for it.
CONFIRM_GATE = metadata_cli.CONFIRM_GATE

#: The tags written on a copy and recorded, and a plan with none to add.
REHEARSED = "mytags-vocals-rehearsed"
NOTHING = "mytags-vocals-nothing"

_ORIGIN = ("vocals", "mytags")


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
    """Declare the verb: ``--apply`` as the write layer does, and the rehearsal's two flags."""
    del entry
    metadata_cli.build_mytags_vocals(parser)
    rehearsal_ask.add_arguments(parser, writes="every planned My Tag")
    parser.set_defaults(_handler=mytags_vocals)


def classify(db: Any, plan: Mapping[str, Any]) -> rehearsal_rule.Classified:
    """What an apply of ``plan`` adds, read on ``db``: each vocal value its row does not
    carry, and each My Tag row the library lacks (U1180).

    NOTHING IT WRITES CHANGES A ROW, so every plan only adds; the handle's mark
    is the backstop. A value already carried is written by no apply and counted
    nowhere, so a library tagged before is not read as a large plan.
    """
    carried = vox_tag.vocal_carriers(db) or {}
    lacking = [
        value
        for item in plan["items"]
        for value in item["values"]
        if value not in carried.get(str(item["content_id"]), ())
    ]
    return rehearsal_rule.Classified(
        adds=len(lacking) + _tags_made(db, frozenset(lacking)), changes=0
    )


def _tags_made(db: Any, values: frozenset[str]) -> int:
    """How many My Tag rows adding ``values`` makes: the category and each value it lacks."""
    if not values:
        return 0
    category = next(iter(db.get_my_tag(Name=metadata_cli.CATEGORY)), None)
    if category is None:
        return 1 + len(values)
    return sum(
        not any(str(tag.ParentID) == str(category.ID) for tag in db.get_my_tag(Name=value))
        for value in values
    )


def _committed(cfg: config.Config, db: Any, approved: Mapping[str, Any]) -> dict[str, Any]:
    """The plan taken again on ``db``, refused if it moved, then committed there, adds only.

    ``db`` is a handle opened to write: the live library's, or a rehearsal's copy.
    """
    again, _refused = metadata_cli.planned(cfg, db, answered_and_recorded)
    metadata_cli.assert_plan_unchanged(approved, again)
    # MARKED ADDS ONLY AS THE PLAN IS, so a commit that would change a row is refused.
    with rb_writer.adds_only(db, classify(db, again).adds_only):
        counts = metadata_cli.commit_vocal_tags(cfg, db, again, workflow=metadata_cli.WORKFLOW)
    again["totals"]["written"] = counts["written"]
    again["totals"]["already"] = counts["already"]
    return again


def _rehearse(ctx: Any, cfg: config.Config, plan: dict[str, Any], asked: Any) -> Envelope:
    """``--rehearse``: the tags written on a copy and recorded, or skipped when not required."""

    def write(area_cfg: config.Config, db: Any) -> dict[str, Any]:
        totals = _committed(area_cfg, db, plan)["totals"]
        return {"written": totals["written"], "already": totals["already"]}

    def done(facts: Mapping[str, Any]) -> dict[str, str]:
        return {
            "code": REHEARSED,
            "message": (
                f"the vocal My Tags were rehearsed on a copy: {facts['written']} added, "
                f"{facts['already']} already there, and the copy checked; nothing in the "
                f"library was written, so run crate metadata mytags-vocals --apply to add them"
            ),
        }

    nothing = {
        "code": NOTHING,
        "message": (
            f"every vocal My Tag of the {len(plan['items'])} row(s) planned is on its row "
            f"already, so there is nothing to rehearse"
        ),
    }
    return rehearsal_ask.answer(
        ctx, cfg, asked, data=plan, lines=[str(one) for one in plan["items"]], write=write,
        nothing=nothing, done=done,
    )


def mytags_vocals(ctx: Any) -> Envelope:
    """Plan, and with ``--apply`` add, the vocal My Tags, the hand answers read first.

    U1030, THE ORDER IS ``analyze adopt``'S: with ``--apply``, the backup
    acknowledgment first (R-733); the plan on a handle closed before the gate; a
    plan that names no value writes nothing and asks nothing; ``--apply`` stops at
    :data:`CONFIRM_GATE`, explicit, so it takes no inline answer and is answered
    by a separate recorded decision, its digest the plan's; ``abort`` writes nothing;
    ``apply`` over a plan the rule wants rehearsed is refused unless an equal
    rehearsal was kept (U1180), then opens the database to write, takes the plan
    again on that handle and refuses ``decision-stale`` if its digest moved,
    before the session gates.
    """
    cfg = load_config(_ORIGIN)
    rehearsing = rehearsal_ask.wanted(ctx.args)
    writing = bool(getattr(ctx.args, "apply", False)) and not rehearsing
    spec = confirm_gate(ctx.entry, CONFIRM_GATE, origin=_ORIGIN) if writing else None
    if writing or rehearsing:
        # BEFORE THE PLAN IS BUILT AND BEFORE THE GATE, so a lapsed acknowledgment is
        # met before an approval is asked (R-733); the session gates' other checks
        # are still met after it.
        session.assert_backup_acknowledged(cfg)
    # Opened as the write will be, so a running rekordbox refuses before the gate. A
    # rehearsal's own copy refuses one too, and it opens the live library to read.
    db = metadata_cli.open_collection(cfg, writing=writing)
    try:
        # A REHEARSAL RECORDS NO HAND CHANGE LIVE, since it writes nothing there.
        plan, refused = metadata_cli.planned(
            cfg, db, standing_answers if rehearsing else answered_and_recorded
        )
        adding = classify(db, plan) if writing or rehearsing else None
    finally:
        rb_writer.close_db(db)
    # A majority unmapped refuses plan and apply alike, before the gate (R-372).
    if refused is not None:
        return metadata_cli.refused_plan(ctx, plan, refused)
    asked = rehearsal_ask.judged(
        cfg, VERB, plan["digest"], adding if adding is not None and adding.items else None
    )
    if rehearsing:
        return _rehearse(ctx, cfg, plan, asked)
    # A plan whose items name no value (a hand No alone) writes nothing, so no gate.
    if spec is None or not any(item["values"] for item in plan["items"]):
        return ctx.envelope(data=plan, outcome=Outcome.OK)
    shown = {**metadata_cli.facts(plan), **asked.facts()}
    if ctx.gate.require(spec, plan=plan, context=shown) != "apply":
        return ctx.envelope(data=plan, outcome=Outcome.NO_OP)
    # ANY ANSWER ONLY OVER ONE THE RULE REQUIRES, before a handle is opened to write.
    rehearsal_ask.assert_may_apply(ctx, spec, asked)
    handle = rb_writer.open_db(rb_writer.live_db_path(cfg), require_closed=True, cfg=cfg)
    try:
        written = _committed(cfg, handle, plan)
    finally:
        rb_writer.close_db(handle)
    asked.prove(ctx.run.run_id)
    return ctx.envelope(data=written, outcome=Outcome.OK)


__all__ = [
    "CONFIRM_GATE", "REHEARSED", "VERB", "InRekordbox", "answered_and_recorded",
    "build_mytags_vocals", "classify", "hand_answers", "in_rekordbox", "mytags_vocals",
    "standing_answers",
]
