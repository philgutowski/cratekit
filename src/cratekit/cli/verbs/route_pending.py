"""``crate route pending`` on the rehearsal rule, with ``--rehearse`` (U1194).

The shell of the verb. The plan, the write and the close are
:mod:`cratekit.write.routing_cli`'s and :mod:`cratekit.write.routing_pass`'s;
the shell is here, a layer above, as ``route resort``'s is
(:mod:`cratekit.cli.verbs.route_resort`).

IT ASKS NOTHING, SO IT REFUSES: the verb has no gate of its own and gains
none. A pass that would place a track plans every placement of every run on
the handle that writes it, and is refused ``rehearsal-required`` before the
first write unless an equal rehearsal of today's write code was kept; the
refusal carries the verdict and the command. A pass with nothing to place, no
native tree or no row imported yet is never refused, and a settled run still
closes, since none of them writes the database.

``--rehearse`` runs the same pass on a copy of the database and the library
state, the session log with it, so the live ledger keeps every track
outstanding and no live run closes. ALWAYS REHEARSED: each membership counts
as a change, since the plan does not say which its place already holds.
"""

from __future__ import annotations

import dataclasses
import json
import shlex
from typing import Any

from cratekit.cli.output import Envelope, load_config
from cratekit.core import config, tree_registry
from cratekit.core.cause import Outcome, refuse
from cratekit.core.exit_codes import Remedy
from cratekit.intake import (
    land_native,
    rehearsal,
    rehearsal_rule,
    rehearsal_scoped,
    rehearsal_verbs,
)
from cratekit.write import routing_cli, routing_export

#: The verb on the rehearsal rule, as its records and refusals name it.
VERB = rehearsal_verbs.Verb(name="route pending", rehearse="crate route pending --rehearse")

#: The placements made on a copy and recorded.
REHEARSED = "pending-rehearsed"

#: What a refusal's gate and actor say, since the verb asks nobody.
ASKS_NOTHING = "none, the verb asks nothing"

_ORIGIN = ("cli", "route_pending")


def build_pending(parser, entry) -> None:
    del entry
    parser.add_argument(
        "--session",
        default=None,
        metavar="SESSION_ID",
        help="place outstanding tracks for this run only; every open run by default",
    )
    parser.add_argument(
        "--rehearse", action="store_true",
        help=(
            "rehearse the pass instead of running it: place every outstanding track on a "
            "copy of the database and the library state in a scratch area of this run's own, "
            "record the plan's digest and remove the area; nothing in the library is written "
            "and no run is closed. A pass that would place a track is refused until an equal "
            "rehearsal was kept"
        ),
    )
    parser.set_defaults(_handler=route_pending)


def command(session_id: str | None) -> str:
    """The command that rehearses this pass, for the run it names."""
    words = ["crate", "route", "pending"]
    if session_id:
        words += ["--session", session_id]
    return shlex.join([*words, "--rehearse"])


def classify(planned: routing_cli.PendingPlan) -> rehearsal_rule.Classified:
    """Every placement a change, and every held membership the write moves."""
    changed = (
        *(
            f"file {row['path']} into {row['playlist']} of the tree {row['tree']}"
            for row in planned.items
        ),
        *land_native.gap_changes(planned.filing.gaps),
    )
    return rehearsal_rule.Classified(adds=0, changes=len(changed), changed=changed)


def scope_key(session_id: str | None) -> dict[str, str]:
    """The scope a rehearsal is kept under: the run named, or every open run."""
    return {"runs": session_id or "every open run"}


def plan_lines(planned: routing_cli.PendingPlan) -> list[str]:
    """The plan as lines, one per placement and one per write, so what differs is named."""
    writes = [*planned.filing.lines, *planned.filing.gaps]
    return sorted(json.dumps(row, sort_keys=True) for row in [*planned.items, *writes])


def _rehearse(ctx, cfg: config.Config, session_ids: tuple[str, ...]) -> Envelope:
    """``--rehearse``: the pass run on a copy and recorded; nothing live is written or closed."""
    wanted = ctx.args.session
    verb = dataclasses.replace(VERB, rehearse=command(wanted))
    rows = [{"session_id": one} for one in session_ids]
    # PLANNED LIVE FIRST, read only, for the requirement, and to say so when
    # nothing would be placed rather than record a rehearsal of nothing.
    live = routing_cli.plan_pending(cfg, session_ids)
    if not live.items:
        if live.refusal is not None:
            raise live.refusal
        return ctx.envelope(
            data=routing_export.plan_data(rows, kind="pending", reason="nothing-to-place"),
            outcome=Outcome.NO_OP,
        )
    needed = rehearsal_verbs.requirement(verb, classify(live), cfg)

    def same(planned: routing_cli.PendingPlan) -> None:
        if planned.digest == live.digest:
            return
        raise refuse(
            rehearsal_scoped.COPY_INCOMPLETE,
            f"the copy plans other placements than the library, so nothing was placed on it: "
            f"{'; '.join(rehearsal.differing(plan_lines(live), plan_lines(planned))[:3])}",
            remedy=Remedy.REPORT_DEFECT,
            origin=_ORIGIN,
        )

    def body(area: rehearsal.Area) -> tuple[str, list[str], dict[str, Any]]:
        placed = routing_cli.apply_pending(
            rehearsal_scoped.reading_live_music(area, cfg), live.runs, admit=same
        )
        # AND AGAIN OF A PASS THAT PLACED NOTHING, which admits nothing.
        same(placed)
        rehearsal.assert_copy_sound(area.database, origin=_ORIGIN, after="the rehearsal's pass")
        return placed.digest, plan_lines(placed), {
            "placed": len(placed.items), "runs": len(live.runs), "integrity": "ok",
        }

    kept = rehearsal_scoped.rehearse(
        cfg, ctx.run.run_id, verb, key=scope_key(wanted), body=body, needed=needed, history=True,
    )
    said = (
        f"the pass was rehearsed on a copy of "
        f"{rehearsal_scoped.copied_sentence(kept['copied'])}: {kept['placed']} placement(s) "
        f"for {kept['runs']} run(s), checked, and {rehearsal_scoped.removal_said(kept)}; "
        f"nothing in the library was written and no run was closed, so run it again without "
        f"--rehearse to place them"
    )
    if live.refusal is not None:
        said += (
            f"; run {session_ids[len(live.runs)]} was not rehearsed and will be refused in its "
            f"turn, after the runs before it: {live.refusal.cause.message}"
        )
    return ctx.envelope(
        data=routing_export.plan_data(rows, kind="pending", reason="rehearsed", rehearsal=kept),
        warnings=[{"code": REHEARSED, "message": said}],
    )


def route_pending(ctx) -> Envelope:
    """Place tracks whose routing was decided before the library held a row.

    On a library with no outstanding intents this is a no-op: nothing is
    opened and no session is closed. On a library with no database native
    tree it is a no-op too, and says so. When a named session's outstanding
    set becomes empty, the run closes through ``routing_cli._close_run``. A
    pass that would place a track is refused unless it was rehearsed.
    """
    cfg = load_config(("routing_cli",))
    wanted = ctx.args.session
    session_ids = routing_cli.pending_sessions(cfg, wanted)
    if not session_ids:
        return ctx.envelope(data=routing_export.plan_data([], kind="pending"), outcome=Outcome.NO_OP)

    items = [{"session_id": session_id} for session_id in session_ids]
    if not routing_export.native_trees(tree_registry.read(cfg)):
        # NOTHING WAS READ, SO NOTHING IS CLAIMED (R-436, R-501).
        return ctx.envelope(
            data=routing_export.plan_data(items, kind="pending"),
            outcome=Outcome.NO_OP,
            warnings=[{"code": "no-native-tree", "message": routing_cli.PENDING_REMEDY}],
        )
    if getattr(ctx.args, "rehearse", False):
        return _rehearse(ctx, cfg, session_ids)

    verb = dataclasses.replace(VERB, rehearse=command(wanted))
    judged: list[tuple[rehearsal_rule.Requirement, dict[str, Any]]] = []

    def admit(planned: routing_cli.PendingPlan) -> None:
        needed = rehearsal_verbs.requirement(verb, classify(planned), cfg)
        found = rehearsal_scoped.verdict(
            verb, scope_key(wanted), digest=planned.digest, plan=plan_lines(planned),
            needed=needed,
        )
        rehearsal_scoped.assert_may_apply(
            verb, ASKS_NOTHING, found, needed, actor=ASKS_NOTHING, again="run it again",
        )
        judged.append((needed, found))

    routing_cli.apply_pending(cfg, session_ids, admit=admit)
    for needed, found in judged:
        rehearsal_verbs.prove(verb, ctx.run.run_id, found, needed)
    totals = {"rehearsal_verdict": judged[0][1]} if judged else {}
    return ctx.envelope(
        data=routing_export.plan_data(items, kind="pending", **totals), outcome=Outcome.OK
    )


__all__ = [
    "REHEARSED", "VERB", "build_pending", "classify", "command", "plan_lines", "route_pending",
    "scope_key",
]
