"""``crate route resort`` on the rehearsal rule, with ``--rehearse`` (U1138).

The verb is :mod:`cratekit.write.routing_cli`'s: its gate shows every add the
rebuild would make, and an approved plan is frozen in a job its worker
drives. That module sits in the write layer, below the rehearsal area
(:mod:`cratekit.intake.rehearsal`), so the rule is joined here, a layer above,
and handed down as the check ``routing_cli.route_resort`` calls.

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
from cratekit.core import config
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


@dataclasses.dataclass(frozen=True, slots=True)
class _Rule:
    """The rule's half of the gate ``routing_cli.route_resort`` asks."""

    ctx: Any
    cfg: config.Config

    def _judged(self, planned: routing_cli.ResortPlan) -> tuple[Any, dict[str, Any]]:
        needed = rehearsal_verbs.requirement(VERB, classify(planned.adds), self.cfg)
        found = rehearsal_scoped.verdict(
            VERB, scope_key(planned), digest=digest(planned.adds),
            plan=plan_lines(planned.adds), needed=needed,
        )
        return needed, found

    def facts(self, planned: routing_cli.ResortPlan) -> dict[str, Any]:
        needed, found = self._judged(planned)
        return rehearsal_scoped.facts(needed, found)

    def check(self, planned: routing_cli.ResortPlan, gate: str) -> None:
        needed, found = self._judged(planned)
        spec = next(one for one in self.ctx.entry.gates if one.name == gate)
        rehearsal_scoped.assert_may_apply(
            VERB, gate, found, needed, actor=approving_actor(self.ctx, spec)
        )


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
        f"written across {kept['trees']} tree(s), checked, and the area removed; nothing "
        f"in the library was written and no job was queued, so run crate route resort "
        f"to apply it"
    )
    return ctx.envelope(
        data=no_job("rehearsed", rehearsal=kept),
        warnings=[*planned.warnings, {"code": REHEARSED, "message": said}],
    )


def route_resort(ctx) -> Envelope:
    """The resort, its rehearsal, or the gate with the rule's check handed down."""
    if getattr(ctx.args, "rehearse", False):
        return _rehearse(ctx)
    return routing_cli.route_resort(ctx, rehearsal=_Rule(ctx, load_config(_ORIGIN)))


__all__ = [
    "REHEARSED", "VERB", "build_resort", "classify", "digest", "plan_lines", "resort_argv",
    "route_resort", "scope_key",
]
