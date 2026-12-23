"""``crate route inbox`` on the rehearsal rule, with ``--rehearse`` (U1194).

The shell of the verb: its gate shows where every intake file goes, and an
approved plan is filed. The plan and the write are
:mod:`cratekit.write.routing_cli`'s; the shell is here, a layer above, since
the write layer sits below the rehearsal area the rule reads, as ``route
resort``'s is (:mod:`cratekit.cli.verbs.route_resort`).

ALWAYS REHEARSED: each placement counts as a change. ``--rehearse`` files the
same plan on a copy of the database and the library state, reading the live
intake and music folders, which it never writes, and records the plan's digest,
bound to what the write does with it there: a file with no row yet, one already
filed, a gap closed. So a rehearsal that skipped a file covers no apply that
files it. An apply no equal rehearsal covers is refused ``rehearsal-required``
for every actor. ``--export`` writes a file and no database, and keeps its own
gate and answer.
"""

from __future__ import annotations

import dataclasses
import json
from pathlib import Path
from typing import Any

from cratekit.cli.output import Envelope, approving_actor, digest_of, load_config
from cratekit.core import active_taxonomy, config
from cratekit.core.cause import Outcome, Remedy, refuse
from cratekit.intake import (
    land_native,
    rehearsal,
    rehearsal_rule,
    rehearsal_scoped,
    rehearsal_verbs,
)
from cratekit.write import filing, rebuild, routing_cli, routing_export, routing_pass

#: The verb on the rehearsal rule, as its records and refusals name it.
VERB = rehearsal_verbs.Verb(name="route inbox", rehearse="crate route inbox --rehearse")

#: The intake filed on a copy and recorded.
REHEARSED = "inbox-rehearsed"

#: Why a rehearsal wrote nothing: no file, no native tree, or no place derived.
NOTHING_TO_FILE = "nothing-to-file"

_ORIGIN = ("cli", "route_inbox")


def build_inbox(parser, entry) -> None:
    """Declare the verb: file an export's intake, or rehearse the database's, never both."""
    del entry
    which = parser.add_mutually_exclusive_group()
    which.add_argument(
        "--export",
        default=None,
        metavar="PATH",
        help="route the INBOX playlist of this fresh export and write "
        "<name>_routed.xml beside it, for a tree that has not cut over",
    )
    which.add_argument(
        "--rehearse", action="store_true",
        help=(
            "rehearse the plan instead of asking to apply it: file the intake folder on a "
            "copy of the database and the library state in a scratch area of this run's own, "
            "record the plan's digest and remove the area; nothing in the library is written. "
            "An apply no equal rehearsal covers is refused"
        ),
    )
    parser.set_defaults(_handler=route_inbox)


def _placed(planned: routing_cli.InboxPlan) -> list[tuple[str, str, str]]:
    """Every membership the plan would write: the tree, the playlist and the file."""
    found = []
    for tree_id in sorted(planned.placements):
        for one in planned.placements[tree_id]:
            folder, sub = routing_pass.destination(planned.declared, one.bucket, one.sub)
            found.append((tree_id, f"{folder}/{sub}", str(one.location)))
    return found


def classify(planned: routing_cli.InboxPlan, writes: filing.Filing) -> rehearsal_rule.Classified:
    """Every placement a change, and every held membership the write moves."""
    changed = (
        *(
            f"file {path} into {playlist} of the tree {tree}"
            for tree, playlist, path in _placed(planned)
        ),
        *land_native.gap_changes(writes.gaps),
    )
    return rehearsal_rule.Classified(adds=0, changes=len(changed), changed=changed)


def scope_key(planned: routing_cli.InboxPlan) -> dict[str, str]:
    """The scope a rehearsal is kept under: the intake folder and the trees it files into."""
    return {"intake": str(planned.folder), "trees": ",".join(sorted(planned.native))}


def plan_lines(planned: routing_cli.InboxPlan, writes: filing.Filing) -> list[str]:
    """The plan as lines, one per file and one per write, so what differs is named."""
    return sorted(
        json.dumps(one, sort_keys=True) for one in [*planned.items, *writes.lines, *writes.gaps]
    )


def digest(planned: routing_cli.InboxPlan, writes: filing.Filing) -> str:
    """What a rehearsal is kept under: the gate's digest, and what the write does when it is
    anything but a new membership for each file, as ``adopt apply`` keeps its gaps."""
    gate = routing_export.plan_data(planned.items, kind="inbox")["digest"]
    if writes.plain:
        return gate
    return digest_of({"plan": gate, "writes": writes.lines, "gaps": writes.gaps})


@dataclasses.dataclass(frozen=True, slots=True)
class _Judged:
    """The rule's requirement and verdict over what the write would do, as it was read."""

    writes: filing.Filing
    needed: rehearsal_rule.Requirement
    found: dict[str, Any]


def _judged(cfg: config.Config, planned: routing_cli.InboxPlan) -> _Judged | None:
    """The rule over this plan on this library, or None for a plan that files nothing."""
    if not _placed(planned):
        return None
    writes = routing_cli.inbox_filing(cfg, planned)
    needed = rehearsal_verbs.requirement(VERB, classify(planned, writes), cfg)
    return _Judged(writes, needed, rehearsal_scoped.verdict(
        VERB, scope_key(planned), digest=digest(planned, writes),
        plan=plan_lines(planned, writes), needed=needed,
    ))


def _same(judged: _Judged | None, reason: str, said: str, remedy: Remedy):
    """The write's own check: what it will do is what was judged, or nothing is written."""

    def admit(writes: filing.Filing) -> None:
        if writes == (judged.writes if judged is not None else filing.Filing()):
            return
        raise refuse(reason, said, remedy=remedy, origin=_ORIGIN)

    return admit


def _rehearse(ctx, cfg: config.Config, planned: routing_cli.InboxPlan) -> Envelope:
    """``--rehearse``: the plan filed on a copy and recorded; nothing live is written."""
    shown = lambda **totals: routing_export.plan_data(planned.items, kind="inbox", applied=False, **totals)  # noqa: E731
    judged = _judged(cfg, planned)
    if judged is None:
        reason = (
            "no-native-tree" if not planned.native
            else "inbox-empty" if not planned.items else NOTHING_TO_FILE
        )
        return ctx.envelope(
            data=shown(reason=reason), outcome=Outcome.NO_OP, warnings=planned.warnings
        )

    def body(area: rehearsal.Area) -> tuple[str, list[str], dict[str, Any]]:
        done = routing_cli.apply_inbox(
            rehearsal_scoped.reading_live_music(area, cfg), planned,
            admit=_same(
                judged, rehearsal_scoped.COPY_INCOMPLETE,
                "the copy would file these tracks otherwise than the library, so nothing was "
                "filed on it", Remedy.REPORT_DEFECT,
            ),
        )
        rehearsal.assert_copy_sound(area.database, origin=_ORIGIN, after="the rehearsal's filing")
        return digest(planned, judged.writes), plan_lines(planned, judged.writes), {
            "trees": done["trees"], "added": done["added"], "skipped": done["skipped"],
            "integrity": "ok",
        }

    kept = rehearsal_scoped.rehearse(
        cfg, ctx.run.run_id, VERB, key=scope_key(planned), body=body, needed=judged.needed,
        history=True,
    )
    said = (
        f"the intake was filed on a copy of "
        f"{rehearsal_scoped.copied_sentence(kept['copied'])}: {kept['added']} membership(s) "
        f"written across {kept['trees']} tree(s) and {kept['skipped']} file(s) skipped, "
        f"checked, and {rehearsal_scoped.removal_said(kept)}; nothing in the library was "
        f"written, so run crate route inbox to apply it"
    )
    return ctx.envelope(
        data=shown(reason="rehearsed", rehearsal=kept),
        warnings=[*planned.warnings, {"code": REHEARSED, "message": said}],
    )


def route_inbox(ctx) -> Envelope:
    """Offer a plan for the intake folder, then apply it if the person says so.

    Written as "not apply" rather than "is abort", so only the one answer that
    means yes may write. With ``--export`` the intake is the export's and the
    write is a new file: see :func:`cratekit.write.routing_export.route_inbox_export`.
    AN APPROVED PLAN NO EQUAL REHEARSAL COVERS IS REFUSED BEFORE ANY WRITE; one
    that files nothing answers as it is, since nothing is there to rehearse.
    """
    cfg = load_config(("routing_cli",))
    if ctx.args.export:
        return routing_export.route_inbox_export(ctx, cfg, Path(ctx.args.export))
    # ONE READ PER VERB (R-685): the write files by the plan's declaration.
    planned = routing_cli.plan_inbox(cfg, active_taxonomy.load(cfg))
    if getattr(ctx.args, "rehearse", False):
        return _rehearse(ctx, cfg, planned)
    items = planned.items
    plan = routing_export.plan_data(items, kind="inbox")
    judged = _judged(cfg, planned)
    shown = routing_cli.inbox_facts(planned)
    if judged is not None:
        shown.update(rehearsal_scoped.facts(judged.needed, judged.found))
    option = routing_cli.apply_gate(ctx, plan, shown)
    # THE PLANNER'S WARNINGS RIDE ON EVERY ANSWER, declined included.
    if option != "apply":
        return ctx.envelope(
            data=routing_export.plan_data(items, kind="inbox", applied=False),
            outcome=Outcome.NO_OP,
            warnings=planned.warnings,
        )
    if not items:
        # AN EMPTY FOLDER IS NOT A WRITE.
        return ctx.envelope(
            data=routing_export.plan_data(items, kind="inbox", applied=False, reason="inbox-empty"),
            outcome=Outcome.NO_OP,
            warnings=planned.warnings,
        )
    if judged is not None:
        gate = ctx.entry.gates[0]
        rehearsal_scoped.assert_may_apply(
            VERB, gate.name, judged.found, judged.needed, actor=approving_actor(ctx, gate)
        )
    result = routing_cli.apply_inbox(cfg, planned, admit=_same(
        judged, "decision-stale",
        "the library moved while this plan was judged, so nothing was filed; run crate route "
        "inbox again and answer what it shows now", Remedy.REPLAN_THEN_DECIDE,
    ))
    if judged is not None:
        rehearsal_verbs.prove(VERB, ctx.run.run_id, judged.found, judged.needed)
    # THE GAPS RIDE AS A WARNING, NOT IN THE TOTALS, in the engine's words.
    not_compared = result.pop("not_compared", ())
    return ctx.envelope(
        data=routing_export.plan_data(items, kind="inbox", **result),
        outcome=Outcome.OK if result["applied"] else Outcome.NO_OP,
        warnings=(
            [{"code": "no-native-tree", "message": routing_export.export_remedy(planned.declared)}]
            if result["reason"] == "no-native-tree"
            else [
                # The plan's own, the untagged vocal files among them (R-2062).
                *planned.warnings,
                *rebuild.not_compared_warnings(not_compared),
                *routing_cli.skipped_warnings(result["skipped_files"]),
            ]
        ),
    )


__all__ = [
    "NOTHING_TO_FILE", "REHEARSED", "VERB", "build_inbox", "classify", "digest", "plan_lines",
    "route_inbox", "scope_key",
]
