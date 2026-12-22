"""``crate route inbox`` on the rehearsal rule, with ``--rehearse`` (U1194).

The shell of the verb: its gate shows where every intake file goes, and an
approved plan is filed. The plan and the write are
:mod:`cratekit.write.routing_cli`'s; the shell is here, a layer above, since
the write layer sits below the rehearsal area the rule reads, as ``route
resort``'s is (:mod:`cratekit.cli.verbs.route_resort`).

ALWAYS REHEARSED: the plan names where each file goes and not whether the
place already holds it, so no membership reads as an add with certainty and
each counts as a change. ``--rehearse`` files the same plan on a copy of the
database and the library state, reading the live intake and music folders,
which it never writes, and records the plan's digest. An apply no equal
rehearsal covers is refused ``rehearsal-required`` for every actor. ``--export``
writes a file and no database, and keeps its own gate and answer.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from cratekit.cli.output import Envelope, approving_actor, load_config
from cratekit.core import active_taxonomy, config
from cratekit.core.cause import Outcome
from cratekit.intake import rehearsal, rehearsal_rule, rehearsal_scoped, rehearsal_verbs
from cratekit.write import rebuild, routing_cli, routing_export, routing_pass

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


def classify(planned: routing_cli.InboxPlan) -> rehearsal_rule.Classified:
    """Every membership a change: the plan never says which its place already holds."""
    changed = tuple(
        f"file {path} into {playlist} of the tree {tree}"
        for tree, playlist, path in _placed(planned)
    )
    return rehearsal_rule.Classified(adds=0, changes=len(changed), changed=changed)


def scope_key(planned: routing_cli.InboxPlan) -> dict[str, str]:
    """The scope a rehearsal is kept under: the intake folder and the trees it files into."""
    return {"intake": str(planned.folder), "trees": ",".join(sorted(planned.native))}


def plan_lines(planned: routing_cli.InboxPlan) -> list[str]:
    """The plan as lines, one per file and one per membership, so other files are named."""
    return sorted(json.dumps(one, sort_keys=True) for one in [*planned.items, *_placed(planned)])


def digest(planned: routing_cli.InboxPlan) -> str:
    """The digest the gate shows over this plan."""
    return routing_export.plan_data(planned.items, kind="inbox")["digest"]


def _judged(cfg: config.Config, planned: routing_cli.InboxPlan) -> tuple[Any, dict[str, Any]] | None:
    """The rule's requirement and its verdict, or None for a plan that files nothing."""
    if not _placed(planned):
        return None
    needed = rehearsal_verbs.requirement(VERB, classify(planned), cfg)
    return needed, rehearsal_scoped.verdict(
        VERB, scope_key(planned), digest=digest(planned), plan=plan_lines(planned), needed=needed
    )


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
        done = routing_cli.apply_inbox(rehearsal_scoped.reading_live_music(area, cfg), planned)
        rehearsal.assert_copy_sound(area.database, origin=_ORIGIN, after="the rehearsal's filing")
        return digest(planned), plan_lines(planned), {
            "trees": done["trees"], "added": done["added"], "skipped": done["skipped"],
            "integrity": "ok",
        }

    kept = rehearsal_scoped.rehearse(
        cfg, ctx.run.run_id, VERB, key=scope_key(planned), body=body, needed=judged[0],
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
        shown.update(rehearsal_scoped.facts(*judged))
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
            VERB, gate.name, judged[1], judged[0], actor=approving_actor(ctx, gate)
        )
    result = routing_cli.apply_inbox(cfg, planned)
    if judged is not None:
        rehearsal_verbs.prove(VERB, ctx.run.run_id, judged[1], judged[0])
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
