"""``crate intake unland --rows FILE``: rows a landing added by false match, out of the collection, behind a gate (U1156).

The rules are :mod:`cratekit.intake.unland`'s; this is the order a person meets them in:

* the rows file is read, one rekordbox content id a line, and the session log
  for the landings' records;
* the plan is made on a read only copy of the database, which refuses rekordbox
  and its agent; a row no Cratekit landing added, one a playlist under a keep
  folder holds, or an id the library holds no row for and no record names,
  refuses the whole plan, each named; every named row already removed is a no
  op that writes nothing;
* what would stop the files once the rows are gone, the Trash each would move
  into included, is asked of that copy;
* the volume under its identity and the backup acknowledgment, both backups
  under five days, asked before the gate;
* the REHEARSAL: the removal applied to a scratch area's copy, the plan made
  there equal to this one, the live database witnessed unmoved;
* the explicit gate ``intake.unland.confirm`` over the digest, every row shown
  with its title, artist, file and the landing that added it. An answer the
  menu bar app or a phone recorded refuses: only ``crate swipe apply`` writes
  the live database with no person at its gate (CLAUDE.md);
* only ``apply`` opens the database to write, where the engine plans again and
  refuses ``decision-stale`` on any change, then removes and trashes.

Layer: modules. It names :mod:`cratekit.cli.output` and nothing else from the
command-line layer.
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

from cratekit.cli.output import Envelope, declared_gate
from cratekit.core import active_taxonomy, analysis_store, config, rb_writer, session, tree_registry
from cratekit.core.cause import Outcome, refuse
from cratekit.intake import unland as engine

_ORIGIN = ("intake", "unland_cli")

#: The explicit gate the rows' removal and their files' move are asked behind.
CONFIRM_GATE = "intake.unland.confirm"

#: Files that stayed where they were, each said.
STAYED = "intake-unland-files-stayed"

#: Session records that could not be read, so a landing's record may be among them.
RECORDS_UNREADABLE = "intake-unland-records-unreadable"


def build_unland(parser: argparse.ArgumentParser, entry: Any) -> None:
    """Declare ``intake unland``."""
    del entry
    parser.add_argument(
        "--rows", required=True, metavar="FILE",
        help=(
            "a text file naming the rows to take out, one rekordbox content id a line; a blank "
            "line and anything after # are ignored"
        ),
    )
    parser.set_defaults(_handler=intake_unland)


def _item(one: engine.Named) -> dict[str, Any]:
    return {
        **one.identity(),
        "action": one.answer,
        "landed by": one.landing.said() if one.landing is not None else "",
    }


def payload(planned: engine.UnlandPlan) -> dict[str, Any]:
    """The plan as the envelope carries it: one item per named row."""
    items = [_item(one) for one in planned.rows]
    return {
        "digest": planned.digest,
        "items": items,
        "totals": {
            "count": len(items),
            **{
                kind: sum(1 for item in items if item["action"] == kind)
                for kind in (engine.OFFERED, engine.REFUSED, engine.NO_EFFECT)
            },
            "memberships renumbered": planned.renumbered,
        },
        "chunk": None,
    }


def facts(planned: engine.UnlandPlan, rehearsed: dict[str, Any]) -> dict[str, Any]:
    """What the gate puts in front of the items: every row, the rehearsal, what is written."""
    return {
        "offered": [
            f"{engine.said(one)}: {one.file}; landed by {one.landing.said() if one.landing else ''}"
            for one in planned.offered
        ],
        "no effect": [
            f"row {one.content_id}: {one.why}" for one in planned.rows if one.answer == engine.NO_EFFECT
        ],
        "keep folders": list(planned.keep),
        "memberships renumbered": planned.renumbered,
        "rehearsal": rehearsed,
        "written": (
            "each offered row out of the rekordbox collection as rekordbox's own Remove from "
            "Collection takes it, its links and My Tags with it, recorded in one session a "
            "restore reads; then each file moved to its volume's Trash and its version "
            "tombstoned, so no sync lands it again. Nothing is unlinked, and no account "
            "playlist is touched"
        ),
    }


def _planned(cfg: config.Config, named: Any, records: Any, unreadable: int) -> engine.UnlandPlan:
    """The plan, made on a read only copy, which refuses rekordbox and its agent."""
    from cratekit.deletion import run as deletion_run

    with rb_writer.read_only_copy(rb_writer.live_db_path(cfg), cfg=cfg) as copy:
        planned = engine.plan_unland(cfg, copy, named, records=records)
        engine.assert_whole(planned, unreadable=unreadable)
        if planned.offered:
            # BEFORE THE GATE, what would stop the files once the rows are gone,
            # the Trash each would move into included (U1036).
            deletion_run.assert_files_answerable(
                cfg, copy, content_ids=[one.content_id for one in planned.offered]
            )
    return planned


#: What a paired phone's id begins with (U1010). Any actor so spelled refuses here,
#: a wider net than the paired id's own shape, so it refuses more, never less.
PHONE_PREFIX = "phone-"


def _unattended(ctx) -> str:
    """The actor of the recorded answer when it is the app's or a phone's, else empty."""
    answered = ctx.gate.state.decisions.get(CONFIRM_GATE)
    actor = str(answered.actor) if answered is not None else ""
    if ctx.gate.answered_by_app(CONFIRM_GATE) or actor.startswith(PHONE_PREFIX):
        return actor
    return ""


def intake_unland(ctx) -> Envelope:
    """Plan, rehearse, ask, and only on ``apply`` remove and trash."""
    cfg = config.load()
    named = engine.read_rows(Path(ctx.args.rows))
    records, unreadable = session.scan_log(cfg)
    warnings = _unreadable(unreadable)
    planned = _planned(cfg, named, records, len(unreadable))
    data = payload(planned)
    if not planned.offered:
        return ctx.envelope(data=data, outcome=Outcome.NO_OP, warnings=warnings)
    # BEFORE THE GATE, and again in the removal's session gates: the volume under its
    # identity and the acknowledgment, both backups under five days. Rekordbox and its
    # agent are refused by the copy the plan was read on, the rehearsal's copy and the
    # write handle.
    session.assert_volume_identity(cfg)
    session.assert_backup_acknowledged(cfg)
    asked = {"declared": active_taxonomy.load(cfg), "registry": tree_registry.read(cfg)}
    roots = analysis_store.watch_roots(cfg)
    rehearsed = engine.rehearse(
        cfg, ctx.run.run_id, planned, named, records=records, analysis_roots=roots, **asked
    )
    if ctx.gate.require(declared_gate(ctx.entry, CONFIRM_GATE), plan=data, context=facts(planned, rehearsed)) != "apply":
        return ctx.envelope(data=data, outcome=Outcome.NO_OP, warnings=warnings)
    unattended = _unattended(ctx)
    if unattended:
        raise refuse(
            "refused-by-policy",
            f"the answer to {CONFIRM_GATE} was recorded as {unattended}, and only a person at "
            f"the gate takes rows out of the collection here: crate swipe apply is the one verb "
            f"that writes the live database with no person at its gate; nothing was written",
            origin=_ORIGIN,
            detail={"actor": unattended, "gate": CONFIRM_GATE},
        )
    # AGAIN JUST BEFORE THE WRITE: the handle refuses rekordbox, the removal's
    # session gates the volume and the acknowledgment, the engine's replan the
    # digest, and the deletion pass's check the library.
    db = rb_writer.open_db(rb_writer.live_db_path(cfg), require_closed=True, cfg=cfg)
    try:
        done = engine.apply(
            cfg, db, planned.digest, named, records=records, analysis_roots=roots, **asked
        )
    finally:
        rb_writer.close_db(db)
    return ctx.envelope(data=data, warnings=[*warnings, *warnings_of(done)])


def _unreadable(unreadable: Any) -> list[dict[str, str]]:
    if not unreadable:
        return []
    return [
        {
            "code": RECORDS_UNREADABLE,
            "message": (
                f"{len(unreadable)} session record(s) could not be read, so a landing's record may "
                f"be among them, and a row it names reads as no Cratekit landing's, or, gone, as "
                f"no row the library held: "
                + ", ".join(str(one) for one in unreadable)
            ),
        }
    ]


def warnings_of(done: engine.Applied) -> list[dict[str, str]]:
    """Each file the deletion pass did not move, said."""
    files = done.files
    stayed = list(files.stayed) if files is not None else []
    unreached = list(files.unreached) if files is not None else []
    if not (stayed or unreached):
        return []
    return [
        {
            "code": STAYED,
            "message": (
                f"{len(stayed) + len(unreached)} removed row(s)' file(s) not moved to the Trash, "
                f"so crate delete review offers each as any removed row's: "
                + "; ".join(
                    [
                        f"row {one.row.content_id}: {one.resolved or one.row.recorded} "
                        f"({one.category}: {one.problem})"
                        for one in stayed
                    ]
                    + [
                        f"row {one}: the deletion pass holds no open removal for it, so nothing "
                        f"was moved or tombstoned here"
                        for one in unreached
                    ]
                )
            ),
        }
    ]


__all__ = [
    "CONFIRM_GATE", "PHONE_PREFIX", "RECORDS_UNREADABLE", "STAYED", "build_unland", "facts", "intake_unland",
    "payload", "warnings_of",
]
