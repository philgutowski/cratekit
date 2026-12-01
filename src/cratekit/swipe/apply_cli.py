"""``crate swipe apply``: take disliked tracks out of the collection and into the Trash, behind a gate (U991).

The rules are :mod:`cratekit.swipe.apply`'s; this is the order a person meets them in:

* the waiting dislikes are read from the answers store; none is a no op that
  opens no database;
* the plan is made on a read only copy of the database; with no row to remove
  and no removed row to finish, nothing is written, the answers included;
* rekordbox and its agent gone (the copy refuses them), the volume under its
  identity and the backup acknowledgment, each asked before the gate;
* the REHEARSAL: the removal applied to a scratch area's copy, the plan made
  there equal to this one, the live database witnessed unmoved;
* the explicit gate ``swipe.apply.confirm`` over the digest, every row shown
  with what it does and why; the app answers it only over the digest it was
  shown (U962);
* only ``apply`` opens the database to write, where the engine rechecks the
  session gates and replans, refusing ``decision-stale`` on any change.

Layer: modules. It names :mod:`cratekit.cli.output` and nothing else from the
command-line layer.
"""

from __future__ import annotations

import argparse
from typing import Any

from cratekit.cli.output import Envelope
from cratekit.core import active_taxonomy, analysis_store, config, rb_writer, session, tree_registry
from cratekit.core.cause import Outcome
from cratekit.swipe import apply as engine
from cratekit.swipe import plan, store

#: The explicit gate a disliked row's removal and its file's move are asked behind.
CONFIRM_GATE = "swipe.apply.confirm"

#: What the pass did, read back.
APPLIED = "swipe-apply-applied"

#: Files that stayed where they were, each said.
STAYED = "swipe-apply-files-stayed"


def build_apply(parser: argparse.ArgumentParser, entry: Any) -> None:
    """Declare ``swipe apply``."""
    del entry
    parser.set_defaults(_handler=swipe_apply)


def _why(planned: engine.ApplyPlan, one: plan.Planned) -> str:
    return engine.STOPPED if one.arrival in planned.sessions else one.why


def payload(planned: engine.ApplyPlan) -> dict[str, Any]:
    """The plan as the envelope carries it: one item per standing dislike, its action what this pass does."""
    items = [
        {**one.identity(), "action": planned.action(one), "why": _why(planned, one)}
        for one in planned.swiped.answers
    ]
    return {
        "digest": planned.digest,
        "items": items,
        "totals": {
            "count": len(items),
            **{
                kind: sum(1 for item in items if item["action"] == kind)
                for kind in (plan.OFFERED, engine.FINISH, plan.KEPT, plan.LEFT, plan.NO_EFFECT)
            },
            "memberships renumbered": planned.swiped.renumbered,
        },
        "chunk": None,
    }


def facts(planned: engine.ApplyPlan, rehearsed: dict[str, Any]) -> dict[str, Any]:
    """What the gate puts in front of the items: every row and why, the rehearsal, what is written."""
    def shown(one: plan.Planned) -> str:
        return f"{one.dealt.artist} - {one.dealt.title}: {one.dealt.location}"

    return {
        "offered": [shown(one) for one in planned.offered],
        "to finish": [f"{shown(one)} ({engine.STOPPED})" for one in planned.finishing],
        "kept": [
            f"{shown(one)} ({one.why}"
            + (f": {', '.join(one.kept_by)}" if one.kept_by else "")
            + ")"
            for one in planned.swiped.answers
            if one.answer == plan.KEPT
        ],
        "no effect or left": [
            f"{shown(one)} ({one.answer}, {one.why})"
            for one in planned.swiped.answers
            if one.answer in (plan.NO_EFFECT, plan.LEFT) and one.arrival not in planned.sessions
        ],
        "memberships renumbered": planned.swiped.renumbered,
        "rehearsal": rehearsed,
        "writes": (
            "each offered row out of the rekordbox collection, with every membership, cue, "
            "history entry, analysis file row and mixer row naming it, as rekordbox's Remove "
            "from Collection does, the tracks after it in each playlist moved up; then each "
            "removed row's file moved into its own volume's Trash, never deleted, and its "
            "version tombstoned so no sync acquires it again; then each answer settled, an "
            "applied one with a record that its version is to come off the account's "
            "playlists. A file the Trash refuses stays where it is and crate delete review "
            "offers it"
        ),
    }


def _gate(entry) -> Any:
    for spec in entry.gates:
        if spec.name == CONFIRM_GATE:
            return spec
    raise LookupError(f"{entry.name} declares no {CONFIRM_GATE} gate")


def _preconditions(cfg: config.Config) -> None:
    """The volume under its identity and the acknowledgment valid. Rekordbox and its agent
    are refused by the copy the plan is read on, the rehearsal's copy and the write handle."""
    session.assert_volume_identity(cfg)
    session.assert_backup_acknowledged(cfg)


def swipe_apply(ctx) -> Envelope:
    """Plan, rehearse, ask, and only on ``apply`` remove, trash and settle."""
    cfg = config.load()
    with store.open_store(cfg) as held:
        dislikes = plan.waiting_dislikes(store.history(held))
    if not dislikes:
        return ctx.envelope(data=payload(engine.ApplyPlan()), outcome=Outcome.NO_OP)
    asked = {
        "declared": active_taxonomy.load(cfg),
        "registry": tree_registry.read(cfg),
        "records": session.scan_log(cfg)[0],
        "dislikes": dislikes,
    }
    with rb_writer.read_only_copy(rb_writer.live_db_path(cfg), cfg=cfg) as copy:
        planned = engine.plan_apply(cfg, copy, **asked)
    data = payload(planned)
    if not planned.anything:
        return ctx.envelope(data=data, outcome=Outcome.NO_OP)
    # BEFORE THE GATE, and again on the write handle.
    _preconditions(cfg)
    roots = analysis_store.watch_roots(cfg)
    rehearsed = engine.rehearse(cfg, ctx.run.run_id, planned, analysis_roots=roots, **asked)
    if ctx.gate.require(_gate(ctx.entry), plan=data, context=facts(planned, rehearsed)) != "apply":
        return ctx.envelope(data=data, outcome=Outcome.NO_OP)
    # AGAIN JUST BEFORE THE WRITE: the handle refuses rekordbox, the engine's
    # session gates the volume and the acknowledgment, and its replan the digest.
    db = rb_writer.open_db(rb_writer.live_db_path(cfg), require_closed=True, cfg=cfg)
    try:
        with store.open_store(cfg) as held:
            done = engine.apply(
                cfg, db, planned.digest, held=held, analysis_roots=roots, **asked
            )
    finally:
        rb_writer.close_db(db)
    return ctx.envelope(data=data, warnings=warnings_of(done))


def warnings_of(done: engine.Applied) -> list[dict[str, str]]:
    """What the pass did, and every file that stayed where it was."""
    files = done.files
    trashed = len(files.trashed) if files is not None else 0
    removal = done.removal
    found = [
        {
            "code": APPLIED,
            "message": (
                f"{len(done.applied)} disliked track(s) taken "
                f"out of the collection or finished, "
                f"{sum(removal.deleted.values()) if removal else 0} row(s) in all and "
                f"{removal.renumbered if removal else 0} playlist membership(s) renumbered, "
                f"each read back; {trashed} file(s) moved to the Trash and each version "
                f"tombstoned; {len(done.settled)} answer(s) kept or of no effect, each with "
                f"its reason"
                + (f". Undo the removal with a restore of session {removal.session_id}" if removal else "")
            ),
        }
    ]
    stayed = list(files.stayed) if files is not None else []
    unreached = list(files.unreached) if files is not None else []
    if stayed or unreached:
        found.append(
            {
                "code": STAYED,
                "message": (
                    f"{len(stayed) + len(unreached)} removed track(s)' file(s) not moved to the "
                    f"Trash, each where it was; crate delete review offers each: "
                    + "; ".join(
                        [f"{one.resolved or one.row.recorded} ({one.category}: {one.problem})" for one in stayed]
                        + [f"row {one} (no removal the deletion pass could read)" for one in unreached]
                    )
                ),
            }
        )
    return found


__all__ = ["APPLIED", "CONFIRM_GATE", "STAYED", "build_apply", "facts", "payload", "swipe_apply", "warnings_of"]
