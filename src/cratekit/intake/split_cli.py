"""``crate inbox split``: a batch landed by hand, given its account playlists (U1171).

The engine is :mod:`cratekit.intake.split`. The order a person meets it in is
``inbox analyzed``'s: AN EMPTY PLAN STILL ASKS and ends ``no_op``, and only
``apply`` over a plan that writes opens the database to write. The items are
every row of every planned playlist, then the batch's rows that stay.

ON THE REHEARSAL RULE, ALWAYS REHEARSED (U1092): every row the split takes
out of the batch is a membership removed, a change to what is there.
``--rehearse`` writes the split on a copy in a scratch area of the run's own,
reads it back, records the plan's digest under the batch's playlist and
removes the area; the gate shows ``equal`` or the lines that differ, and an
apply is refused ``rehearsal-required`` for every actor unless an equal
rehearsal of today's write code was kept.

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
    account_playlists,
    inbox_order,
    land_cli,
    native,
    refill_cli,
    rehearsal,
    rehearsal_rule,
    rehearsal_scoped,
    rehearsal_verbs,
    split,
)

#: The explicit gate the split is asked behind.
APPROVE_GATE = "inbox.split.approve"

#: The plan writes nothing: no job holds a row of the batch.
NOTHING = "split-nothing-planned"

#: What the apply wrote, read back.
SPLIT = "split-applied"

#: The split written on a copy and recorded.
REHEARSED = "split-rehearsed"

#: The batch rows no account playlist holds, which stay in the batch.
STAYS = "split-rows-stay"

#: The verb on the rehearsal rule, as its records and refusals name it.
VERB = rehearsal_verbs.Verb(name="inbox split", rehearse="crate inbox split --rehearse")


def build(parser, entry) -> None:
    """Declare the verb. THERE IS NO ``--yes``: the gate is the only answer."""
    del entry
    parser.add_argument(
        "batch",
        metavar="BATCH",
        help=(
            "the batch to split, as its folder under the music folder is named, for "
            "example 2026-12-01 Downloads, or the name a landing's INBOX playlist carries now; "
            "only a batch a landing made, never Analyze or a playlist made by hand"
        ),
    )
    parser.add_argument(
        "--jobs",
        dest="job_ids",
        nargs="+",
        required=True,
        metavar="JOB",
        help=(
            "the succeeded intake playlist jobs these files were downloaded for, as crate "
            "job list names them; each becomes one INBOX playlist in its account playlist's "
            "order, and a job that is not a succeeded playlist job on this library is "
            "refused; a job that recorded no account name has it read from the account"
        ),
    )
    parser.add_argument(
        "--rehearse",
        action="store_true",
        help=(
            "rehearse the split instead of asking to apply it: write it on a copy of the "
            "database and the library state in a scratch area of this run's own, read it "
            "back, record the plan's digest and remove the area; nothing in the library "
            "is written"
        ),
    )
    parser.set_defaults(_handler=inbox_split)


def payload(plan: split.SplitPlan) -> dict[str, Any]:
    """The plan as the gate digests it and the envelope carries it."""
    items: list[dict[str, Any]] = []
    for target in plan.targets:
        items.append({
            "action": "playlist", "playlist": target.name, "how": target.how,
            "playlist_id": target.playlist_id, "account": target.account, "job": target.job_id,
            "tracks": len(target.members), "removes": len(target.removes()),
            "adds": len(target.adds()),
        })
        items.extend(
            {"action": "member", "playlist": target.name, "position": place, "content_id": one,
             "title": plan.titles.get(one, "")}
            for place, one in enumerate(target.members, start=1)
        )
    items.extend(
        {"action": "stay", "playlist": plan.batch_playlist, "content_id": one,
         "title": plan.titles.get(one, "")}
        for one in plan.stays()
    )
    if plan.empties:
        items.append({"action": "remove", "playlist": plan.batch_playlist,
                      "playlist_id": plan.batch_playlist_id})
    counted = Counter(item["action"] for item in items)
    return {
        "digest": plan.digest,
        "items": items,
        "totals": {
            "count": len(items),
            "playlists": counted["playlist"],
            "adopted": sum(1 for one in plan.targets if one.playlist_id),
            "members": counted["member"],
            "moved": len(plan.moved()),
            "stay": counted["stay"],
            "batch_removed": plan.empties,
        },
        "chunk": None,
    }


def facts(plan: split.SplitPlan) -> dict[str, Any]:
    """What the gate puts in front of the items, one line per playlist."""
    return {
        "batch": f"{plan.batch_playlist} (row {plan.batch_playlist_id}), {len(plan.batch_members)} row(s)",
        "intake folder": f"{plan.root_name} ({plan.root_id})",
        "jobs": ", ".join(plan.jobs),
        "playlists": [
            f"{one.name} ({'adopted, row ' + one.playlist_id if one.playlist_id else 'made'}): "
            f"{len(one.members)} track(s) in the account's order"
            + (
                f", {len(one.removes())} taken out and {len(one.adds())} added to put it in order"
                if one.playlist_id
                else ""
            )
            for one in plan.targets
        ],
        "batch after": (
            f"{len(plan.moved())} row(s) leave it and it is removed, holding nothing"
            if plan.empties
            else f"{len(plan.moved())} row(s) leave it, {len(plan.stays())} stay"
        ),
        # ONLY OF A PLAN THAT MOVES ONE: a plan of nothing leaves INBOX however it reads.
        **({
            "order": inbox_order.order_said(
                plan.root_name, plan.inbox_moves, last=plan.old_display, bottom=native.ANALYZE
            )
        } if plan.inbox_moves else {}),
        "writes": (
            "memberships and places under the intake folder and, when the batch holds nothing "
            "after, its playlist: no track, no file, no row of the collection"
        ),
    }


def warnings_of(plan: split.SplitPlan) -> list[dict[str, str]]:
    """The left rows of every account playlist, and the batch rows that stay, each named."""
    left = [(one.name, row) for one in plan.targets for row in one.left]
    found = account_playlists.left_warning([*left, *plan.unplanned_left])
    stays = plan.stays()
    if stays and plan.targets:
        named = "; ".join(plan.titles.get(one) or one for one in stays)
        found.append({
            "code": STAYS,
            "message": (
                f"{len(stays)} row(s) of {plan.batch_playlist} stay in it, since no job "
                f"named holds them: {named}"
            ),
        })
    return found


def planned(cfg: config.Config, declared, batch: str, read: split.JobsRead) -> split.SplitPlan:
    """The plan over INBOX as it stands, through a handle opened to read and closed."""
    return refill_cli.reading(
        cfg,
        lambda db: split.plan_split(
            cfg, db, declared=declared, registry=tree_registry.read(cfg), batch=batch, read=read
        ),
    )


def command(batch: str, job_ids: tuple[str, ...], *, rehearse: bool) -> str:
    """The command that runs this plan again, its batch and jobs the same."""
    words = ["crate", "inbox", "split", batch, "--jobs", *job_ids]
    return shlex.join([*words, "--rehearse"] if rehearse else words)


def written(
    cfg: config.Config, declared, plan: split.SplitPlan, read: split.JobsRead,
    reads: config.Config | None = None,
) -> split.Split:
    """Apply the plan through a handle of this function's own, opened to write.

    ``reads`` is the live library a rehearsal's copy asks its records and files of.
    """
    return refill_cli.writing(
        cfg,
        lambda db, roots: split.apply_split(
            cfg, db, plan, declared=declared, analysis_roots=roots, read=read, reads=reads
        ),
    )


def classify(plan: split.SplitPlan) -> rehearsal_rule.Classified:
    """A row out of the batch or an adopted playlist, an emptied batch and an INBOX move are changes."""
    changed = [
        f"take {plan.titles.get(one) or one} ({one}) out of {plan.batch_playlist}"
        for one in plan.moved()
    ]
    changed.extend(
        f"take {one} out of {target.name} to put it in order"
        for target in plan.targets
        for one in target.removes()
    )
    if plan.empties:
        changed.append(f"remove the emptied {plan.batch_playlist} ({plan.batch_playlist_id})")
    changed.extend(inbox_order.moves_said(plan.inbox_moves))
    adds = sum(len(one.adds()) for one in plan.targets)
    return rehearsal_rule.Classified(adds=adds, changes=len(changed), changed=tuple(changed))


def scope_key(plan: split.SplitPlan) -> dict[str, str]:
    """The scope a rehearsal is kept under: the batch playlist the split takes rows out of."""
    return {"playlist": plan.batch_playlist_id}


def plan_lines(plan: split.SplitPlan) -> list[str]:
    """The plan as lines, one per value, so a rehearsal of other rows is named by row."""
    return rehearsal.lines(split.identity(plan))


def _rehearse(ctx, cfg: config.Config, declared, plan, read, data, warnings, needed, verb) -> Envelope:
    """``--rehearse``: the split written on a copy, read back and recorded; the library untouched."""
    if not plan.writes:
        nothing = f"no job named holds a row of {plan.batch_playlist}, so nothing was rehearsed"
        return ctx.envelope(
            data=data, outcome=Outcome.NO_OP, warnings=[*warnings, {"code": NOTHING, "message": nothing}]
        )

    def body(area: rehearsal.Area) -> tuple[str, list[str], dict[str, Any]]:
        done = written(area.cfg, declared, plan, read, reads=cfg)
        split.assert_read_back(plan, done)
        rehearsal.assert_copy_sound(
            area.database, origin=("intake.split_cli",), after="the rehearsal's split"
        )
        return plan.digest, plan_lines(plan), {
            "playlists": len(done.written), "batch removed": done.batch_removed, "integrity": "ok",
        }

    kept = rehearsal_scoped.rehearse(
        cfg, ctx.run.run_id, verb, key=scope_key(plan), body=body, needed=needed, history=True,
    )
    said = (
        f"the split was rehearsed on a copy of "
        f"{rehearsal_scoped.copied_sentence(kept['copied'])}: {kept['playlists']} INBOX "
        f"playlist(s) written from {plan.batch_playlist}, read back and checked, and "
        f"{rehearsal_scoped.removal_said(kept)}; nothing in the library was written, so run "
        f"{command(plan.batch, plan.jobs, rehearse=False)} to apply it"
    )
    return ctx.envelope(
        data={**data, "totals": {**data["totals"], "rehearsal": kept}},
        warnings=[*warnings, {"code": REHEARSED, "message": said}],
    )


def inbox_split(ctx) -> Envelope:
    """Plan the split, ask, then write each account playlist and read it back."""
    cfg = load_config(("intake.split_cli",))
    declared = active_taxonomy.load(cfg)
    spec = land_cli.gate_named(ctx.entry, APPROVE_GATE)
    # BEFORE THE PLAN IS BUILT AND BEFORE THE GATE (R-733).
    session.assert_backup_acknowledged(cfg)

    job_ids = tuple(str(one) for one in ctx.args.job_ids)
    # THE JOBS REFUSE BY NAME BEFORE THE DATABASE IS OPENED, read once here.
    read = split.read_jobs(cfg, job_ids)
    plan = planned(cfg, declared, str(ctx.args.batch), read)
    verb = replace(VERB, rehearse=command(plan.batch, job_ids, rehearse=True))
    data = payload(plan)
    warnings = warnings_of(plan)
    needed = rehearsal_verbs.requirement(verb, classify(plan), cfg) if plan.writes else None
    if getattr(ctx.args, "rehearse", False):
        return _rehearse(ctx, cfg, declared, plan, read, data, warnings, needed, verb)
    applied, found = rehearsal_scoped.asked(
        ctx, spec, verb, scope_key(plan), digest=plan.digest, plan=plan_lines(plan),
        needed=needed, data=data,
        shown={**facts(plan), **account_playlists.asked_facts(read.asked)},
    )
    if not applied:
        return ctx.envelope(data=data, outcome=Outcome.NO_OP, warnings=warnings)
    if needed is None or found is None:
        nothing = f"no job named holds a row of {plan.batch_playlist}, so nothing was written"
        warnings.append({"code": NOTHING, "message": nothing})
        return ctx.envelope(data=data, outcome=Outcome.NO_OP, warnings=warnings)
    # ANY ANSWER ONLY OVER AN EQUAL REHEARSAL: every row out of the batch is a change.
    rehearsal_scoped.assert_may_apply(
        verb, spec.name, found, needed, actor=approving_actor(ctx, spec)
    )

    done = written(cfg, declared, plan, read)
    split.assert_read_back(plan, done)
    rehearsal_verbs.prove(verb, ctx.run.run_id, found, needed)
    data["totals"] = {
        **data["totals"],
        "written": len(done.written),
        "read back": sum(len(one.read_back) for one in done.written),
    }
    across = ", ".join(f"{one.name} ({one.how}, {len(one.read_back)})" for one in done.written)
    after = (
        f"{plan.batch_playlist} held nothing after and was removed"
        if done.batch_removed
        else f"{plan.batch_playlist} keeps {len(done.batch_read_back)} row(s)"
    )
    said = (
        f"{len(done.written)} INBOX playlist(s) written from {plan.batch_playlist}: {across}; "
        f"{after}; every one read back from the database, no track or file was touched; "
        f"undo with a restore of session {done.session_id}"
    )
    return ctx.envelope(data=data, warnings=[*warnings, {"code": SPLIT, "message": said}])
