"""``crate adopt backfill``: the one time backfill of the genre moves the tag verbs never recorded (U1117).

Every row the fallback folder (Electronica / Other) holds whose genre now names
another folder, and that a Cratekit verb gave that genre, is offered as an
``adopt move`` entry (:mod:`cratekit.tagging.genre_backfill` says which rows and
why). The verb writes the entries and nothing else; ``crate adopt move`` then
plans the moves under its own gate, adding before it removes.

ON THE REHEARSAL RULE (U1092), EVERY ITEM A CHANGE: an entry is a removal
``adopt move`` will make, so the plan is never adds only and the gate refuses
an apply, for every actor, unless an equal rehearsal of this plan and today's
write code was kept. ``--rehearse`` writes the entries on a copy of the
library in a scratch area of the run's own and records the plan's digest.

THE ORDER IS THE OTHER DATABASE WRITERS': the backup acknowledgment before
anything is read (R-733), the plan on a read handle closed after, the gate
(asked on an empty plan too), then the plan taken again on the write handle,
refusing ``decision-stale`` if it moved, and the write.

Layer: cli. It reads the tag write log, as ``report tag-writes`` does, and hands
what it says to the engine, which reaches no cli module.
"""

from __future__ import annotations

from typing import Any

from cratekit.adopt import placements
from cratekit.cli import tag_writes
from cratekit.cli.output import Envelope, approving_actor, declared_gate, load_config
from cratekit.core import active_taxonomy, analysis_store, config, rb_writer, session
from cratekit.core.cause import Outcome, refuse
from cratekit.core.exit_codes import Remedy
from cratekit.intake import rehearsal_rule, rehearsal_verbs
from cratekit.tagging import genre_backfill as backfill
from cratekit.tagging import plan_verbs

_ORIGIN = ("cli", "adopt_backfill")

#: The gate, explicit: the entries are removals ``adopt move`` will make.
APPROVE_GATE = "adopt.backfill.approve"

#: The notes the verb carries on its warnings channel.
NOTHING = "adopt-backfill-nothing"
TREE_UNREAD = "adopt-backfill-tree-unread"
RECORDS_UNREAD = "adopt-backfill-records-unread"
LEFT = "adopt-backfill-left"
RECORDED = "adopt-backfill-recorded"
REHEARSED = "adopt-backfill-rehearsed"

#: The verb on the rehearsal rule, as its records and refusals name it.
VERB = rehearsal_verbs.Verb(name="adopt backfill", rehearse="crate adopt backfill --rehearse")

_BLOCKED = "no row's file can be read to tell what Cratekit wrote"


def build(parser, entry) -> None:
    """Declare the surface. ``entry`` is untyped so this layer does not name it."""
    del entry
    parser.add_argument(
        "--rehearse", action="store_true",
        help=(
            "rehearse the backfill instead of asking to apply it: write the entries "
            "on a copy of the library in a scratch area of this run's own, read them "
            "back, record the plan's digest and remove the area; nothing in the "
            "library is written"
        ),
    )
    parser.set_defaults(_handler=adopt_backfill)


def classify(plan: backfill.Backfill) -> rehearsal_rule.Classified:
    """Every offered row is a change: ``adopt move`` removes its memberships."""
    offers = plan.offers
    return rehearsal_rule.Classified(
        adds=0,
        changes=len(offers),
        changed=tuple(f"{item.content_id} leaves {plan.bucket}" for item in offers),
    )


def _logged() -> dict[str, frozenset[str]]:
    """Each file a verb's genre write changed, and the verbs, from the tag write log."""
    return tag_writes.logged_field_writes("genre")


def read_plan(cfg: config.Config, declared) -> backfill.Backfill:
    """The plan over the library as it stands, the tree read first through its
    own read handle, then the rows through one opened to read."""
    held = placements.read_placements(cfg, declared)
    with plan_verbs.reading(cfg, _BLOCKED) as db:
        return backfill.plan_backfill(cfg, db, declared, held, logged=_logged())


def written(cfg: config.Config, declared, approved: backfill.Backfill) -> str:
    """Take the plan again on a handle opened to write, refuse if it moved, then
    record the entries and read them back. Answers the session."""
    held = placements.read_placements(cfg, declared)
    db = rb_writer.open_db(rb_writer.live_db_path(cfg), require_closed=True, cfg=cfg)
    try:
        again = backfill.plan_backfill(cfg, db, declared, held, logged=_logged())
        backfill.assert_plan_unchanged(approved, again)
        session_id = backfill.write(
            cfg, db, approved, analysis_roots=analysis_store.watch_roots(cfg)
        )
    finally:
        rb_writer.close_db(db)
    _assert_recorded(cfg, approved)
    return session_id


def _assert_recorded(cfg: config.Config, plan: backfill.Backfill) -> None:
    """Refuse when an offered row's entry does not read back holding the folder."""
    missing = backfill.unrecorded(cfg, plan)
    if missing:
        raise refuse(
            "internal-error",
            f"{len(missing)} genre move entry(ies) did not read back after the write: "
            + ", ".join(missing[:10]),
            remedy=Remedy.REPORT_DEFECT,
            origin=_ORIGIN,
            detail={"missing": list(missing)},
        )


def _rehearsed_write(approved: backfill.Backfill):
    """The backfill's write on a rehearsal's copy, read back there."""

    def write(area_cfg: config.Config, _db: Any) -> dict[str, Any]:
        db = rb_writer.open_db(rb_writer.live_db_path(area_cfg), require_closed=True, cfg=area_cfg)
        try:
            backfill.write(
                area_cfg, db, approved, analysis_roots=analysis_store.watch_roots(area_cfg)
            )
        finally:
            rb_writer.close_db(db)
        _assert_recorded(area_cfg, approved)
        return {"recorded": len(approved.offers)}

    return write


def _notes(plan: backfill.Backfill) -> list[dict[str, str]]:
    """What a person reads beside the counts, whatever the answer."""
    if not plan.tree_read:
        return [
            {
                "code": TREE_UNREAD,
                "message": (
                    "the library's tree could not be read, so no row could be read as "
                    "held in the fallback folder and none is offered"
                ),
            }
        ]
    notes: list[dict[str, str]] = []
    if plan.records_unread:
        notes.append(
            {
                "code": RECORDS_UNREAD,
                "message": (
                    "a session record could not be read and may hide a tag rows copy of a "
                    "change made by hand, so a hand mark or a logged genre write is no "
                    "evidence on this run and only a tag retag answer is; crate restore "
                    "list names the record"
                ),
            }
        )
    left = [item for item in plan.items if item.action != backfill.OFFER]
    if not left:
        return notes
    by_reason: dict[str, int] = {}
    for item in left:
        by_reason[item.reason] = by_reason.get(item.reason, 0) + 1
    return [
        *notes,
        {
            "code": LEFT,
            "message": (
                f"{len(left)} row(s) the fallback folder holds are not offered, each "
                f"listed with its reason: "
                + ", ".join(f"{count} {reason}" for reason, count in sorted(by_reason.items()))
            ),
        }
    ]


def adopt_backfill(ctx) -> Envelope:
    """Plan every row owed a move, ask, then record their entries."""
    cfg = load_config(_ORIGIN)
    declared = active_taxonomy.load(cfg)
    spec = declared_gate(ctx.entry, APPROVE_GATE)
    # BEFORE THE PLAN IS BUILT AND BEFORE THE GATE (R-733).
    session.assert_backup_acknowledged(cfg)
    plan = read_plan(cfg, declared)
    data = backfill.payload(plan)
    notes = _notes(plan)
    needed = rehearsal_verbs.requirement(VERB, classify(plan), cfg)
    if getattr(ctx.args, "rehearse", False):
        return _rehearse(ctx, cfg, plan, data, notes, needed)
    found = rehearsal_verbs.verdict(VERB, plan.digest, needed)
    shown = {"offered": len(plan.offers), **rehearsal_verbs.facts(needed, found)}
    # AN EMPTY PLAN STILL ASKS, so the gate is one a run always reaches.
    if ctx.gate.require(spec, plan=data, context=shown) != "approve":
        return ctx.envelope(data=data, outcome=Outcome.NO_OP, warnings=notes)
    if not plan.offers:
        return ctx.envelope(
            data=data,
            outcome=Outcome.NO_OP,
            warnings=[
                *notes,
                {
                    "code": NOTHING,
                    "message": (
                        "no row the fallback folder holds is owed a move on a write "
                        "Cratekit made, so nothing was written"
                    ),
                },
            ],
        )
    # ANY ANSWER, ONLY OVER AN EQUAL REHEARSAL: every entry is a change.
    rehearsal_verbs.assert_may_apply(
        VERB, spec.name, found, needed, actor=approving_actor(ctx, spec)
    )
    session_id = written(cfg, declared, plan)
    rehearsal_verbs.prove(VERB, ctx.run.run_id, found, needed)
    data["totals"] = {**data["totals"], "recorded": len(plan.offers)}
    return ctx.envelope(
        data=data,
        warnings=[
            *notes,
            {
                "code": RECORDED,
                "message": (
                    f"{len(plan.offers)} row(s) recorded as leaving {plan.bucket}; run "
                    f"crate adopt move to plan their moves, adding each to its folder "
                    f"before it leaves this one; session {session_id}"
                ),
            },
        ],
    )


def _rehearse(ctx, cfg, plan, data, notes, needed) -> Envelope:
    """``--rehearse``: the entries written on a copy and recorded."""
    facts = rehearsal_verbs.rehearse(
        cfg, ctx.run.run_id, VERB, digest=plan.digest,
        plan=[item.content_id for item in plan.offers], needed=needed,
        write=_rehearsed_write(plan), own_handles=True,
    )
    return ctx.envelope(
        data={**data, "totals": {**data["totals"], "rehearsal": facts}},
        warnings=[
            *notes,
            {
                "code": REHEARSED,
                "message": (
                    f"the backfill was rehearsed on a copy: {facts['recorded']} entry(ies) "
                    f"written and read back; nothing in the library was written, so run "
                    f"crate adopt backfill to record them"
                ),
            },
        ],
    )


__all__ = ["APPROVE_GATE", "VERB", "adopt_backfill", "build", "classify", "read_plan", "written"]
