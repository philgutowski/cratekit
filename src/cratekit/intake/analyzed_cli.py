"""``crate inbox analyzed``: take the analysed rows out of INBOX / Analyze (U166).

The engine is :mod:`cratekit.intake.analyzed`. The order a person meets it in
is ``inbox rotate``'s, AN EMPTY PLAN STILL ASKS and ends ``no_op``, and only
``apply`` over a plan that clears a row opens the database to write. The items
are every row the playlist holds, cleared or left with why.

ON THE REHEARSAL RULE, ALWAYS REHEARSED (U1138): every row cleared is a
membership removed, a change to what is there. ``--rehearse`` writes the clear
on a copy in a scratch area of the run's own, reads it back, records the
plan's digest under the playlist it clears and removes the area; the gate
shows ``equal`` or the lines that differ, and an apply is refused
``rehearsal-required`` for every actor unless an equal rehearsal of today's
write code was kept.

``--leave CONTENT_ID``, repeatable, keeps a row in the playlist for the next
visit (U1154), such as a ``dyn`` row the visit could not give its Dynamic run;
the rehearsal is run with the same leaves, since they are in the digest, and
the command a refusal names to rehearse carries them.

Layer: modules. It names :mod:`cratekit.cli.output` and nothing else from the
command-line layer, for the reason ``adopt.apply_cli`` gives.
"""

from __future__ import annotations

import shlex
from collections import Counter
from dataclasses import replace
from typing import Any

from cratekit.cli.output import Envelope, approving_actor, load_config
from cratekit.core import active_taxonomy, config, session, tree_registry
from cratekit.core.cause import Outcome
from cratekit.intake import (
    analyzed,
    land_cli,
    refill_cli,
    rehearsal,
    rehearsal_rule,
    rehearsal_scoped,
    rehearsal_verbs,
)

#: The explicit gate the clear is asked behind.
APPROVE_GATE = "inbox.analyzed.approve"

#: The plan clears no row.
NOTHING = "analyzed-nothing-planned"

#: What the apply removed, read back.
CLEARED = "analyzed-cleared"

#: Rows that stay because rekordbox has not finished with them.
WAITING = "analyzed-rows-waiting"

#: The clear written on a copy and recorded (U1138).
REHEARSED = "analyzed-rehearsed"

#: The verb on the rehearsal rule, as its records and refusals name it.
VERB = rehearsal_verbs.Verb(name="inbox analyzed", rehearse="crate inbox analyzed --rehearse")


def build(parser, entry) -> None:
    """Declare the verb. THERE IS NO ``--yes``: the gate is the only answer."""
    del entry
    parser.add_argument(
        "--leave",
        action="append",
        default=[],
        metavar="CONTENT_ID",
        help=(
            "keep this row in INBOX / Analyze for the next rekordbox visit though "
            "rekordbox analysed it, such as a dyn row whose Dynamic run did not happen; "
            "repeat it for each row, give the same rows to --rehearse and to the run "
            "that applies, and a row the playlist does not hold is refused"
        ),
    )
    parser.add_argument(
        "--rehearse", action="store_true",
        help=(
            "rehearse the clear instead of asking to apply it: write it on a copy of the "
            "database and the library state in a scratch area of this run's own, read it "
            "back, record the plan's digest and remove the area; nothing in the library "
            "is written"
        ),
    )
    parser.set_defaults(_handler=inbox_analyzed)


def payload(plan: analyzed.AnalyzedPlan) -> dict[str, Any]:
    """The plan as the gate digests it and the envelope carries it."""
    items = [{"playlist": plan.name, **one.identity()} for one in plan.members]
    counted = Counter(item["action"] for item in items)
    return {
        "digest": plan.digest,
        "items": items,
        "totals": {
            "count": len(items),
            "clear": counted[analyzed.CLEAR],
            "wait": counted[analyzed.WAIT],
        },
        "chunk": None,
    }


def facts(plan: analyzed.AnalyzedPlan) -> dict[str, Any]:
    """What the gate puts in front of the items, the rows ``--leave`` kept named."""
    shown = {
        "playlist": (
            f"{plan.name} (row {plan.playlist_id})"
            if plan.playlist_id
            else f"{plan.name}, which the intake folder does not hold"
        ),
        "intake folder": f"{plan.root_name} ({plan.root_id})",
        "clears": f"{len(plan.clears())} row(s) rekordbox has analysed",
        "keeps": f"{len(plan.waits())} row(s) still waiting, each named with why",
        "writes": "memberships of this one playlist only: no track, no file, no other playlist",
    }
    if plan.leave:
        titles = {one.content_id: one.title for one in plan.members}
        shown["leaves"] = f"{len(plan.leave)} row(s) kept for the next visit by --leave: " + "; ".join(
            f"{titles.get(one) or one} ({one})" for one in plan.leave
        )
    return shown


def warnings_of(plan: analyzed.AnalyzedPlan) -> list[dict[str, str]]:
    """Each row the clear leaves, named with why."""
    waits = plan.waits()
    if not waits:
        return []
    named = "; ".join(f"{one.title or one.content_id} ({one.why})" for one in waits)
    message = f"{len(waits)} row(s) stay in {plan.name} for the next rekordbox visit: {named}"
    return [{"code": WAITING, "message": message}]


def none_cleared(plan: analyzed.AnalyzedPlan) -> str:
    """Why a plan clears no row: nothing analysed, or every analysed row left (review round one)."""
    left = sum(1 for one in plan.members if one.why == analyzed.LEFT)
    if left:
        return (
            f"every row of {plan.name} rekordbox has analysed, {left} of them, is left for "
            f"the next visit by --leave"
        )
    return f"{plan.name} holds no row rekordbox has analysed"


def planned(cfg: config.Config, declared, leave: tuple[str, ...] = ()) -> analyzed.AnalyzedPlan:
    """The plan over the playlist as it stands, through a handle opened to read and closed."""
    return refill_cli.reading(
        cfg,
        lambda db: analyzed.plan_clear(
            cfg, db, declared=declared, registry=tree_registry.read(cfg), leave=leave
        ),
    )


def leaves(args) -> tuple[str, ...]:
    """The rows ``--leave`` named, in the order given."""
    return tuple(str(one) for one in getattr(args, "leave", None) or ())


def command(left: tuple[str, ...], *, rehearse: bool) -> str:
    """The command that runs this plan again, its rows left the same."""
    words = ["crate", "inbox", "analyzed"]
    for one in left:
        words += ["--leave", one]
    return shlex.join([*words, "--rehearse"] if rehearse else words)


def written(cfg: config.Config, declared, plan: analyzed.AnalyzedPlan) -> analyzed.Cleared:
    """Apply the plan through a handle of this function's own, opened to write."""
    return refill_cli.writing(
        cfg,
        lambda db, roots: analyzed.apply_clear(
            cfg, db, plan, declared=declared, analysis_roots=roots
        ),
    )


def classify(plan: analyzed.AnalyzedPlan) -> rehearsal_rule.Classified:
    """Every row cleared a change, a membership removed; the clear adds nothing."""
    changed = tuple(
        f"take {one.title or one.content_id} ({one.content_id}) out of {plan.name}"
        for one in plan.members
        if one.action == analyzed.CLEAR
    )
    return rehearsal_rule.Classified(adds=0, changes=len(changed), changed=changed)


def scope_key(plan: analyzed.AnalyzedPlan) -> dict[str, str]:
    """The scope a rehearsal is kept under: the playlist the clear takes rows out of."""
    return {"playlist": f"{plan.playlist_id or plan.name}"}


def plan_lines(plan: analyzed.AnalyzedPlan) -> list[str]:
    """The plan as lines, one per value, so a rehearsal of other rows is named by row."""
    return rehearsal.lines({
        "playlist": plan.playlist_id,
        "rows": {one.content_id: one.identity() for one in plan.members},
        **({"leave": list(plan.leave)} if plan.leave else {}),
    })


def _rehearse(ctx, cfg: config.Config, declared, plan, data, warnings, needed, verb) -> Envelope:
    """``--rehearse``: the clear written on a copy, read back and recorded; the library untouched."""
    if not plan.clears():
        nothing = f"{none_cleared(plan)}, so nothing was rehearsed"
        return ctx.envelope(
            data=data, outcome=Outcome.NO_OP, warnings=[*warnings, {"code": NOTHING, "message": nothing}]
        )

    def body(area: rehearsal.Area) -> tuple[str, list[str], dict[str, Any]]:
        cleared = written(area.cfg, declared, plan)
        analyzed.assert_read_back(plan, cleared)
        rehearsal.assert_copy_sound(
            area.database, origin=("intake.analyzed_cli",), after="the rehearsal's clear"
        )
        return plan.digest, plan_lines(plan), {
            "removed": len(cleared.removed), "read back": len(cleared.read_back), "integrity": "ok",
        }

    facts_kept = rehearsal_scoped.rehearse(
        cfg, ctx.run.run_id, verb, key=scope_key(plan), body=body, needed=needed, history=True,
    )
    said = (
        f"the clear was rehearsed on a copy of "
        f"{rehearsal_scoped.copied_sentence(facts_kept['copied'])}: {facts_kept['removed']} "
        f"row(s) taken out of {plan.name}, read back and checked, and "
        f"{rehearsal_scoped.removal_said(facts_kept)}; "
        f"nothing in the library was written, so run "
        f"{command(plan.leave, rehearse=False)} to apply it"
    )
    return ctx.envelope(
        data={**data, "totals": {**data["totals"], "rehearsal": facts_kept}},
        warnings=[*warnings, {"code": REHEARSED, "message": said}],
    )


def inbox_analyzed(ctx) -> Envelope:
    """Plan the clear, ask, then remove what rekordbox analysed and read it back."""
    cfg = load_config(("intake.analyzed_cli",))
    declared = active_taxonomy.load(cfg)
    spec = land_cli.gate_named(ctx.entry, APPROVE_GATE)
    # BEFORE THE PLAN IS BUILT AND BEFORE THE GATE (R-733).
    session.assert_backup_acknowledged(cfg)

    plan = planned(cfg, declared, leaves(ctx.args))
    # THE REHEARSE COMMAND A REFUSAL NAMES leaves the same rows (U1154).
    verb = replace(VERB, rehearse=command(plan.leave, rehearse=True))
    data = payload(plan)
    warnings = warnings_of(plan)
    needed = rehearsal_verbs.requirement(verb, classify(plan), cfg) if plan.clears() else None
    if getattr(ctx.args, "rehearse", False):
        return _rehearse(ctx, cfg, declared, plan, data, warnings, needed, verb)
    shown = facts(plan)
    found = None
    if needed is not None:
        found = rehearsal_scoped.verdict(
            verb, scope_key(plan), digest=plan.digest, plan=plan_lines(plan), needed=needed
        )
        shown.update(rehearsal_scoped.facts(needed, found))
    if ctx.gate.require(spec, plan=data, context=shown) != "apply":
        return ctx.envelope(data=data, outcome=Outcome.NO_OP, warnings=warnings)
    if needed is None or found is None:
        nothing = f"{none_cleared(plan)}, so nothing was written"
        warnings.append({"code": NOTHING, "message": nothing})
        return ctx.envelope(data=data, outcome=Outcome.NO_OP, warnings=warnings)
    # ANY ANSWER ONLY OVER AN EQUAL REHEARSAL: every row cleared is a change.
    rehearsal_scoped.assert_may_apply(
        verb, spec.name, found, needed, actor=approving_actor(ctx, spec)
    )

    cleared = written(cfg, declared, plan)
    analyzed.assert_read_back(plan, cleared)
    rehearsal_verbs.prove(verb, ctx.run.run_id, found, needed)
    data["totals"] = {
        **data["totals"],
        "removed": len(cleared.removed),
        "read back": len(cleared.read_back),
    }
    done = (
        f"{len(cleared.removed)} analysed row(s) left {plan.name}, which now "
        f"holds {len(cleared.read_back)}, read back from the database; every "
        f"track stays in the collection and in every other playlist; undo "
        f"with a restore of session {cleared.session_id}"
    )
    return ctx.envelope(data=data, warnings=[*warnings, {"code": CLEARED, "message": done}])
