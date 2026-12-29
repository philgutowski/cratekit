"""``crate route resort`` on the rehearsal rule, with ``--rehearse`` (U1138).

The shell of the verb: its gate shows every add the rebuild would make, and
an approved plan is frozen in a job :mod:`cratekit.write.routing_cli`'s worker
drives. The plan, the resume and the worker are that module's; the shell is
here, a layer above it, since the write layer sits below the rehearsal area
(:mod:`cratekit.intake.rehearsal`) the rule reads.

ON THE REHEARSAL RULE, ALWAYS REHEARSED: a resort can move or replace what the
trees hold with no plan that reads as adds only with certainty, so every add
counts as a change. ``--rehearse`` writes the approved adds on a copy of the
database and the library state in a scratch area of the run's own, through
the same rebuild engine the job's worker runs, inline and with no job;
refuses if the copy plans other adds; records the plan's digest under the
routed trees; and removes the area. The gate shows ``equal`` or the lines that
differ, and an apply is refused ``rehearsal-required`` for every actor, before
anything is queued, unless an equal rehearsal of today's write code was kept.

The rehearsal writes on the copy and reads the live music folder, which it
never writes: a resort places memberships, never a file.
"""

from __future__ import annotations

import dataclasses
import json
from typing import Any

from cratekit.cli.output import Envelope, approving_actor, digest_of, load_config, no_job
from cratekit.core import config, jobs
from cratekit.core.cause import Outcome
from cratekit.intake import rehearsal, rehearsal_rule, rehearsal_scoped, rehearsal_verbs
from cratekit.write import metadata_cli, rebuild, routing_cli

#: The verb on the rehearsal rule, as its records and refusals name it.
VERB = rehearsal_verbs.Verb(name="route resort", rehearse="crate route resort --rehearse")

#: The adds written on a copy and recorded.
REHEARSED = "resort-rehearsed"

#: The job worker's command line, the write module's own.
resort_argv = routing_cli.resort_argv

_ORIGIN = ("cli", "route_resort")


def build_resort(parser, entry) -> None:
    """Declare the verb: continue a queued resort, or rehearse a plan, never both."""
    del entry
    which = parser.add_mutually_exclusive_group()
    which.add_argument(
        "--job",
        default=None,
        metavar="JOB_ID",
        help="continue the resort already queued under this identifier",
    )
    which.add_argument(
        "--rehearse", action="store_true",
        help=(
            "rehearse the resort instead of asking to queue it: write every add on a copy "
            "of the database and the library state in a scratch area of this run's own, "
            "record the plan's digest and remove the area; nothing in the library is "
            "written and no job is queued"
        ),
    )
    parser.set_defaults(_handler=route_resort)


def classify(adds: list[dict[str, str]]) -> rehearsal_rule.Classified:
    """Every add a change: a resort's plan never reads as adds only with certainty."""
    changed = tuple(
        f"file {row.get('path') or row.get('content_id')} into {row.get('playlist')} "
        f"of the tree {row.get('tree')}"
        for row in adds
    )
    return rehearsal_rule.Classified(adds=0, changes=len(changed), changed=changed)


def scope_key(planned: routing_cli.ResortPlan) -> dict[str, str]:
    """The scope a rehearsal is kept under: the routed trees."""
    return {"trees": ",".join(sorted(planned.routed))}


def plan_lines(adds: list[dict[str, str]]) -> list[str]:
    """The plan as lines, one per add, so a rehearsal of other adds is named by add."""
    return sorted(json.dumps(row, sort_keys=True) for row in adds)


def digest(adds: list[dict[str, str]]) -> str:
    """The digest the gate shows over these adds, taken as the write module's plan takes it."""
    return digest_of({"kind": "resort", "items": adds})


def _judged(cfg: config.Config, planned: routing_cli.ResortPlan) -> tuple[Any, dict[str, Any]]:
    """The rule's requirement over ``planned`` and its verdict on the rehearsals kept."""
    needed = rehearsal_verbs.requirement(VERB, classify(planned.adds), cfg)
    found = rehearsal_scoped.verdict(
        VERB, scope_key(planned), digest=digest(planned.adds),
        plan=plan_lines(planned.adds), needed=needed,
    )
    return needed, found


def _written_on(area: rehearsal.Area, live: config.Config, planned: routing_cli.ResortPlan):
    """The adds written on the area's copy by the rebuild engine, the trees in order.

    The copy's config reads THE LIVE MUSIC FOLDER, which a resort reads to
    derive each tree and never writes; every other library path is the area's.
    """
    reading = dataclasses.replace(
        area.cfg, library=dataclasses.replace(area.cfg.library, music_dir=live.library.music_dir)
    )
    threshold = metadata_cli.load_vocal_threshold(reading)
    trees = sorted({row["tree"] for row in planned.adds})
    due = 0
    for tree in trees:
        report = rebuild.rebuild_governed_tree(
            reading,
            tree_id=tree,
            workflow=routing_cli.RESORT_WORKFLOW,
            vocal_threshold=threshold,
            # THE APPROVED ADDS, beyond which the engine refuses: a copy that plans
            # other adds is refused, never written differently.
            approved=[dict(row) for row in planned.adds if row.get("tree") == tree],
        )
        due += len(report.after.missing)
    rehearsal.assert_copy_sound(area.database, origin=_ORIGIN, after="the rehearsal's resort")
    return {"trees": len(trees), "added": len(planned.adds), "due again": due, "integrity": "ok"}


def _rehearse(ctx) -> Envelope:
    """``--rehearse``: the adds written on a copy and recorded; nothing queued or written live."""
    cfg = load_config(_ORIGIN)
    planned = routing_cli.resort_plan(cfg)
    if not planned.adds:
        return ctx.envelope(
            data=no_job("nothing-to-add", trees=len(planned.routed)),
            outcome=Outcome.NO_OP,
            warnings=planned.warnings,
        )
    needed = rehearsal_verbs.requirement(VERB, classify(planned.adds), cfg)

    def body(area: rehearsal.Area) -> tuple[str, list[str], dict[str, Any]]:
        return digest(planned.adds), plan_lines(planned.adds), _written_on(area, cfg, planned)

    kept = rehearsal_scoped.rehearse(
        cfg, ctx.run.run_id, VERB, key=scope_key(planned), body=body, needed=needed,
        history=True,
    )
    said = (
        f"the resort was rehearsed on a copy of "
        f"{rehearsal_scoped.copied_sentence(kept['copied'])}: {kept['added']} add(s) "
        f"written across {kept['trees']} tree(s), checked, and "
        f"{rehearsal_scoped.removal_said(kept)}; nothing "
        f"in the library was written and no job was queued, so run crate route resort "
        f"to apply it"
    )
    return ctx.envelope(
        data=no_job("rehearsed", rehearsal=kept),
        warnings=[*planned.warnings, {"code": REHEARSED, "message": said}],
    )


def route_resort(ctx) -> Envelope:
    """Show every add, ask, then queue the resort. Long work is a job, never an inline sweep.

    THE GATE FIRST (U219): read only, it shows every add the rebuild would make,
    and the rule's verdict on the rehearsals kept. The answer is pinned to the
    database file read (U161), the adds are frozen in the job, and the worker
    refuses if they moved. Only the routed trees (R-789). An empty plan still
    asks, then queues nothing. AN APPROVED PLAN NO EQUAL REHEARSAL COVERS IS
    REFUSED BEFORE ANYTHING IS QUEUED (U1138).
    """
    if getattr(ctx.args, "rehearse", False):
        return _rehearse(ctx)
    cfg = load_config(("routing_cli",))
    if ctx.args.job:
        with jobs.open_store() as store:
            return routing_cli.resume_resort(ctx, store, ctx.args.job)
    planned = routing_cli.resort_plan(cfg)
    adds, warnings = planned.adds, planned.warnings
    gate = routing_cli.resort_gate(ctx)
    shown = routing_cli.resort_facts(adds, planned.facts)
    judged = _judged(cfg, planned) if adds else None
    if judged is not None:
        shown.update(rehearsal_scoped.facts(*judged))
    option = ctx.gate.require(
        gate, plan=planned.gate_plan, context=shown, pinned=routing_cli.resort_pin(planned.payload)
    )
    if option != "apply":
        return ctx.envelope(data=no_job("declined"), outcome=Outcome.NO_OP, warnings=warnings)
    if not planned.routed:
        return ctx.envelope(
            # A NATIVE TREE THE TAXONOMY DOES NOT DERIVE IS STILL NATIVE.
            data=no_job(
                "no-derivable-tree" if planned.native else "no-native-tree",
                native=len(planned.native),
            ),
            outcome=Outcome.NO_OP,
            warnings=warnings,
        )
    if judged is None:
        return ctx.envelope(
            data=no_job("nothing-to-add", trees=len(planned.routed)),
            outcome=Outcome.NO_OP,
            warnings=warnings,
        )
    # ANY ANSWER ONLY OVER AN EQUAL REHEARSAL, before anything is queued (U1138).
    rehearsal_scoped.assert_may_apply(
        VERB, gate.name, judged[1], judged[0], actor=approving_actor(ctx, gate)
    )
    with jobs.open_store() as store:
        job = jobs.enqueue(
            store,
            handler_key=ctx.entry.handler_key,
            payload={
                **planned.payload,
                # THE APPROVED ADDS, FROZEN, for the resume's gate and the worker.
                routing_cli.RESORT_ADDS_KEY: adds,
                # And the facts the screen showed in front of them.
                routing_cli.RESORT_FACTS_KEY: planned.facts,
                # THE GATE RUN, so the respawned child names it. See resort_argv.
                jobs.GATE_RUN_KEY: ctx.run.run_id,
            },
            # ONE TREE IS ONE ITEM, and only a tree with something to add.
            item_ids=tuple(sorted({row["tree"] for row in adds})),
            cfg=cfg,
        )
        return ctx.envelope(
            data=jobs.reported(store, job),
            # QUEUED IS NOT WRITTEN (U1213), with the command that writes it.
            warnings=[*warnings, ctx.approved_not_run(job)],
        )


__all__ = [
    "REHEARSED", "VERB", "build_resort", "classify", "digest", "plan_lines", "resort_argv",
    "route_resort", "scope_key",
]
