"""``crate inbox refill``: rebuild an INBOX account playlist from its recorded pass (U134).

The engine is :mod:`cratekit.intake.refill`. The order a person meets it in is
``inbox rotate``'s, AN EMPTY PLAN STILL ASKS and ends ``no_op``, and only
``apply`` over a plan that adds a membership opens the database to write. The
items are every row of every playlist, added, held or left with why, then each
account playlist no INBOX playlist answers.

ON THE REHEARSAL RULE (U1180): every membership the refill makes is new, so a
plan of those only adds and goes straight to its gate, read ``skipped``, unless
it adds more than ``gates.rehearsal_threshold`` or its write is unproven or
changed since its last equal rehearsal. A MEMBERSHIP ALREADY HELD THAT THE
COMMIT WOULD RENUMBER, closing up a playlist's gaps, is a change, so a plan
holding one is rehearsed first. ``--rehearse`` writes the plan on a copy, given
the jobs, the session records and the files of the live library, which the
copy does not hold. The write's handle is marked adds only when the plan is.

Layer: modules. It names :mod:`cratekit.cli.output` and nothing else from the
command-line layer, for the reason ``adopt.apply_cli`` gives.
"""

from __future__ import annotations

from collections import Counter
from typing import Any, Callable, TypeVar

from cratekit.cli.output import Envelope, load_config
from cratekit.core import active_taxonomy, analysis_store, config, rb_writer, session, tree_registry
from cratekit.core.cause import Outcome
from cratekit.intake import (
    account_playlists,
    land_cli,
    land_native,
    refill,
    rehearsal_ask,
    rehearsal_rule,
    rehearsal_verbs,
)

#: The verb on the rehearsal rule, as its records and refusals name it.
VERB = rehearsal_verbs.Verb(name="inbox refill", rehearse="crate inbox refill --rehearse")

#: The explicit gate the refill is asked behind.
APPROVE_GATE = "inbox.refill.approve"

#: The plan adds no membership.
NOTHING = "refill-nothing-planned"

#: What the apply added, read back.
REFILLED = "refill-applied"

#: The refill written on a copy and recorded.
REHEARSED = "refill-rehearsed"

#: Rows of an account playlist its INBOX playlist will not hold.
LEFT_OUT = "refill-left-out"

#: Account playlists of the pass no single INBOX playlist answers.
UNFOUND = "refill-playlist-unfound"

#: Session records that could not be read, so no playlist was found by name.
RECORDS_UNREADABLE = "refill-records-unreadable"

_T = TypeVar("_T")


def build(parser, entry) -> None:
    """Declare the verb. THERE IS NO ``--yes``: the gate is the only answer."""
    del entry
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument(
        "--pass",
        dest="pass_name",
        metavar="PASS",
        help=(
            "the pass whose account playlists are refilled, as crate intake missing "
            "--run printed it, for example 2026-10-08T141649Z-d4ce_synced"
        ),
    )
    source.add_argument(
        "--jobs",
        dest="job_ids",
        nargs="+",
        metavar="JOB",
        help=(
            "in place of a pass, the intake playlist jobs a landing or crate inbox split "
            "gave INBOX playlists, as crate job list names them"
        ),
    )
    rehearsal_ask.add_arguments(parser, writes="every membership the playlists lack")
    parser.set_defaults(_handler=inbox_refill)


def classify(plan: refill.RefillPlan) -> rehearsal_rule.Classified | None:
    """Each membership added an add, each one held that the commit renumbers a change (U1180).

    None when the plan adds nothing, since it then writes nothing.
    """
    if not plan.writes:
        return None
    changed = tuple(land_native.gap_changes(plan.gaps))
    return rehearsal_rule.Classified(adds=plan.adds, changes=len(changed), changed=changed)


def payload(plan: refill.RefillPlan) -> dict[str, Any]:
    """The plan as the gate digests it and the envelope carries it."""
    items: list[dict[str, Any]] = []
    for target in plan.targets:
        items.extend(
            {"playlist": target.name, "playlist_id": target.playlist_id, **row}
            for row in target.rows()
        )
    items.extend({"action": "unfound", **one.identity()} for one in plan.unfound)
    counted = Counter(item["action"] for item in items)
    return {
        "digest": plan.digest,
        "items": items,
        "totals": {
            "count": len(items),
            "playlists": len(plan.targets),
            "add": counted[refill.ADD],
            "held": counted[refill.HELD],
            "again": counted[refill.AGAIN],
            "left": counted["leave"],
            "unfound": counted["unfound"],
        },
        "chunk": None,
    }


def facts(plan: refill.RefillPlan) -> dict[str, Any]:
    """What the gate puts in front of the items, one line per playlist."""
    return {
        **({"jobs": ", ".join(plan.jobs)} if plan.jobs else {"pass": plan.pass_name}),
        "intake folder": f"{plan.root_name} ({plan.root_id})",
        "playlists": [
            f"{one.name} (row {one.playlist_id}, {one.found_by}): {len(one.distinct)} "
            f"track(s) the library owns, {len(one.adds)} to add, {len(one.left)} left out"
            for one in plan.targets
        ],
        "writes": "memberships only: no content row, no playlist row, no file",
        **account_playlists.asked_facts(plan.asked),
    }


def warnings_of(plan: refill.RefillPlan) -> list[dict[str, str]]:
    """The left rows and the unanswered account playlists, each named."""
    found: list[dict[str, str]] = []
    left = [(one.name, row) for one in plan.targets for row in one.left]
    if left:
        named = "; ".join(
            f"{playlist} {row.position}. {row.artist} - {row.title} ({row.why})"
            for playlist, row in left
        )
        message = (
            f"{len(left)} track(s) of the account playlists are not in their "
            f"INBOX playlist, each named with why: {named}"
        )
        found.append({"code": LEFT_OUT, "message": message})
    if plan.unfound:
        named = "; ".join(f"{one.account_name} ({one.why})" for one in plan.unfound)
        message = f"{len(plan.unfound)} account playlist(s) of the pass were not refilled: {named}"
        found.append({"code": UNFOUND, "message": message})
    if plan.unreadable:
        found.append(
            {
                "code": RECORDS_UNREADABLE,
                "message": (
                    (
                        "the session log could not be listed"
                        if plan.log_unlisted
                        else f"{plan.unreadable} session record(s) could not be read"
                    )
                    + ", so no account playlist without a readable landing record was "
                    "found by its name"
                ),
            }
        )
    return found


def reading(cfg: config.Config, plan: Callable[[Any], _T]) -> _T:
    """``plan(db)`` over a handle opened to read and closed, as every INBOX verb plans."""
    db = rb_writer.open_db(
        rb_writer.live_db_path(cfg), require_closed=False, check_app_version=False, cfg=cfg
    )
    try:
        return plan(db)
    finally:
        rb_writer.close_db(db)


def writing(cfg: config.Config, apply: Callable[[Any, Any], _T]) -> _T:
    """``apply(db, analysis_roots)`` through a handle of its own, opened to write and closed."""
    db = rb_writer.open_db(rb_writer.live_db_path(cfg), require_closed=True, cfg=cfg)
    try:
        return apply(db, analysis_store.watch_roots(cfg))
    finally:
        rb_writer.close_db(db)


def planned(
    cfg: config.Config, declared, pass_name: str, job_ids: tuple[str, ...] = ()
) -> refill.RefillPlan:
    """The plan over INBOX as it stands, through a handle opened to read and closed."""
    return reading(
        cfg,
        lambda db: refill.plan_refill(
            cfg, db, declared=declared, registry=tree_registry.read(cfg), pass_name=pass_name,
            job_ids=job_ids,
        ),
    )


def written(
    cfg: config.Config, declared, plan: refill.RefillPlan, *, adds_only: bool = False
) -> refill.Refilled:
    """Apply the plan through a handle of this function's own, opened to write.

    MARKED ADDS ONLY when the plan is (U1180), the guarded writer's backstop.
    """

    def apply(db: Any, roots: Any) -> refill.Refilled:
        with rb_writer.adds_only(db, adds_only):
            return refill.apply_refill(cfg, db, plan, declared=declared, analysis_roots=roots)

    return writing(cfg, apply)


def _command(ctx) -> tuple[str, ...]:
    """The words that name this refill's pass or jobs, as the command was given."""
    if ctx.args.pass_name:
        return ("--pass", str(ctx.args.pass_name))
    return ("--jobs", *(str(one) for one in ctx.args.job_ids))


def _nothing(plan: refill.RefillPlan) -> dict[str, str]:
    return {
        "code": NOTHING,
        "message": (
            f"every track the library owns of the pass's {len(plan.targets)} "
            f"INBOX playlist(s) is in its playlist already, so nothing was written"
        ),
    }


def _rehearse(ctx, cfg: config.Config, declared, plan: refill.RefillPlan, asked, data) -> Envelope:
    """``--rehearse``: the refill written on a copy and recorded, or skipped when not required."""
    # READ LIVE, before the copy's redirected state is all a read would find.
    read = refill.read_pass(cfg, plan) if plan.writes else None

    def write(area_cfg: config.Config, db: Any) -> dict[str, Any]:
        done = refill.apply_refill(
            area_cfg, db, plan, declared=declared,
            analysis_roots=analysis_store.watch_roots(area_cfg), read=read, records=cfg,
        )
        refill.assert_read_back(done)
        return {"added": done.added, "playlists": len(done.filled)}

    def said(facts) -> dict[str, str]:
        return {
            "code": REHEARSED,
            "message": (
                f"the refill was rehearsed on a copy: {facts['added']} membership(s) added "
                f"across {facts['playlists']} playlist(s), read back and checked; nothing in "
                f"the library was written, so run {rehearsal_ask.applies(asked.verb)} to "
                f"apply it"
            ),
        }

    return rehearsal_ask.answer(
        ctx, cfg, asked, data=data, lines=[str(one) for one in data["items"]], write=write,
        nothing=_nothing(plan), done=said, notes=warnings_of(plan),
    )


def inbox_refill(ctx) -> Envelope:
    """Plan the refill, ask, then add what each playlist lacks and read it back."""
    cfg = load_config(("intake.refill_cli",))
    declared = active_taxonomy.load(cfg)
    spec = land_cli.gate_named(ctx.entry, APPROVE_GATE)
    # BEFORE THE PLAN IS BUILT AND BEFORE THE GATE (R-733).
    session.assert_backup_acknowledged(cfg)

    job_ids = tuple(str(one) for one in getattr(ctx.args, "job_ids", None) or ())
    plan = planned(cfg, declared, str(ctx.args.pass_name or ""), job_ids)
    data = payload(plan)
    warnings = warnings_of(plan)
    writes = classify(plan)
    asked = rehearsal_ask.judged(
        cfg, rehearsal_ask.named(VERB, *_command(ctx)), plan.digest, writes,
        unsaid=writes.changed if writes is not None else (),
    )
    if rehearsal_ask.wanted(ctx.args):
        return _rehearse(ctx, cfg, declared, plan, asked, data)
    if ctx.gate.require(spec, plan=data, context={**facts(plan), **asked.facts()}) != "apply":
        return ctx.envelope(data=data, outcome=Outcome.NO_OP, warnings=warnings)
    if not plan.writes:
        warnings.append(_nothing(plan))
        return ctx.envelope(data=data, outcome=Outcome.NO_OP, warnings=warnings)
    # ANY ANSWER ONLY OVER ONE THE RULE REQUIRES, before a handle is opened to write.
    rehearsal_ask.assert_may_apply(ctx, spec, asked)

    refilled = written(cfg, declared, plan, adds_only=asked.adds_only)
    refill.assert_read_back(refilled)
    # PROVEN ONLY BY A WRITE THAT READ BACK (U1094).
    asked.prove(ctx.run.run_id)
    data["totals"] = {
        **data["totals"],
        "added": refilled.added,
        "read back": sum(len(one.read_back) for one in refilled.filled),
    }
    across = ", ".join(
        f"{one.name} ({len(one.added)}, now {len(one.read_back)})" for one in refilled.filled
    )
    done = (
        f"{refilled.added} membership(s) added across {across}; every one read back from "
        f"the database, and no content row was written; undo with a restore of session "
        f"{refilled.session_id}"
    )
    return ctx.envelope(data=data, warnings=[*warnings, {"code": REFILLED, "message": done}])
