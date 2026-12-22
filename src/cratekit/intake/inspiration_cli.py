"""``crate intake inspiration``: the set's permanent playlist for a set already landed (U121).

``intake land --set`` writes the playlist in the landing's own commit; this
verb is the backfill for a set job landed before that, or without ``--set``.
It names the playlist the same way, resolves every row against the library as
it is now, asks its explicit gate and writes in a session of its own through
the guarded writer, read back from SQL. It adds nothing to INBOX and touches
no content row. The order is the native landing's (:func:`land_cli.ask_then_write`):
plan, acknowledgment before the gate (R-733), write only on ``apply``.
Database native intake trees only, since the playlist is a database node.

ON THE REHEARSAL RULE (U1180): the playlist, its folder and each membership it
lacks are new, so a plan of those only adds and goes straight to its gate, read
``skipped``, unless it adds more than ``gates.rehearsal_threshold`` or its write
is unproven or changed since its last equal rehearsal. A MEMBERSHIP ALREADY
HELD THAT THE COMMIT WOULD RENUMBER, closing up the playlist's gaps, is a
change, so a plan holding one is rehearsed first. ``--rehearse`` writes the plan
on a copy, given the session records and the files of the live library, which
the copy does not hold. ``crate intake land-set`` rehearses the backfill it
leaves waiting. The write's handle is marked adds only when the plan is.

Layer: modules.
"""

from __future__ import annotations

from typing import Any

from cratekit.cli.output import Envelope, load_config
from cratekit.core import analysis_store, config, jobs, rb_writer, session
from cratekit.core.cause import Outcome
from cratekit.intake import (
    ingest,
    land_cli,
    land_native,
    rehearsal_ask,
    rehearsal_rule,
    rehearsal_verbs,
    set_playlist,
)

#: The verb on the rehearsal rule, as its records and refusals name it.
VERB = rehearsal_verbs.Verb(
    name="intake inspiration", rehearse="crate intake inspiration --rehearse"
)

#: The playlist written on a copy and recorded, and a plan with no row to add.
REHEARSED = "inspiration-rehearsed"
NOTHING = "inspiration-nothing"

#: The gate, explicit: a playlist the library keeps for good is a new node
#: written outside the intake flow, answered by a recorded act (R34).
APPROVE_GATE = "intake.inspiration.approve"


def build(parser, entry) -> None:
    parser.add_argument(
        "--job",
        required=True,
        metavar="JOB",
        help="the intake set job the playlist is made from, as crate intake set printed it",
    )
    set_playlist.add_word_arguments(parser)
    rehearsal_ask.add_arguments(parser, writes="the playlist and every row it lacks")
    parser.set_defaults(_handler=intake_inspiration)


def classify(plan: set_playlist.SetPlaylistPlan) -> rehearsal_rule.Classified | None:
    """Each row, playlist and folder made an add, each held membership moved a change (U1180).

    None when the plan makes nothing: no member, or every one held already.
    """
    if not plan.adds:
        return None
    changed = tuple(land_native.gap_changes(plan.gaps))
    return rehearsal_rule.Classified(adds=plan.adds, changes=len(changed), changed=changed)


def planned(
    cfg: config.Config,
    declared,
    job: jobs.Job,
    words: set_playlist.SetWords,
    reports: tuple[dict[str, Any], ...],
    *,
    posted: str | None = None,
) -> set_playlist.SetPlaylistPlan:
    """The plan over the library as it stands, through a handle opened to read and closed."""
    db = rb_writer.open_db(
        rb_writer.live_db_path(cfg), require_closed=False, check_app_version=False, cfg=cfg
    )
    try:
        return set_playlist.plan_for_backfill(
            cfg, db, declared, job, words, reports, posted=posted
        )
    finally:
        rb_writer.close_db(db)


def written(
    cfg: config.Config,
    declared,
    plan: set_playlist.SetPlaylistPlan,
    job: jobs.Job,
    words: set_playlist.SetWords,
    reports: tuple[dict[str, Any], ...],
    *,
    adds_only: bool = False,
) -> set_playlist.Written | None:
    """Apply the plan through a handle of this function's own, opened to write.

    MARKED ADDS ONLY when the plan is (U1180), the guarded writer's backstop.
    """
    db = rb_writer.open_db(rb_writer.live_db_path(cfg), require_closed=True, cfg=cfg)
    try:
        with rb_writer.adds_only(db, adds_only):
            return set_playlist.apply_alone(
                cfg,
                db,
                plan,
                declared=declared,
                job=job,
                words=words,
                reports=reports,
                analysis_roots=analysis_store.watch_roots(cfg),
            )
    finally:
        rb_writer.close_db(db)


def _command(ctx) -> tuple[str, ...]:
    """The words that name this set and its playlist, as the command was given."""
    given = {
        "--dj": ctx.args.dj, "--set-name": ctx.args.set_name, "--set-date": ctx.args.set_date,
        "--posted": getattr(ctx.args, "posted", None),
    }
    words = [word for flag, value in given.items() if value is not None for word in (flag, value)]
    return ("--job", str(ctx.args.job), *words)


def _rehearse(ctx, cfg: config.Config, plan, asked, payload, given) -> Envelope:
    """``--rehearse``: the playlist written on a copy and recorded, or skipped when not required.

    ``given`` is the set's own arguments to :func:`set_playlist.apply_alone`, its reports read
    live among them; the copy is given the live library's records too.
    """

    def write(area_cfg: config.Config, db: Any) -> dict[str, Any]:
        kept = set_playlist.apply_alone(
            area_cfg, db, plan, **given,
            analysis_roots=analysis_store.watch_roots(area_cfg), records=cfg,
        )
        set_playlist.assert_read_back(kept)
        return {"playlist": kept.name, "added": kept.added, "read_back": len(kept.read_back)}

    def done(facts) -> dict[str, str]:
        return {
            "code": REHEARSED,
            "message": (
                f"the set's playlist {facts['playlist']!r} was rehearsed on a copy: "
                f"{facts['added']} track(s) added, {facts['read_back']} read back and the copy "
                f"checked; nothing in the library was written, so run "
                f"{rehearsal_ask.applies(asked.verb)} to write it"
            ),
        }

    nothing = {
        "code": NOTHING,
        "message": (
            f"the set's playlist {plan.name!r} lacks no track the library holds, so there is "
            f"nothing to rehearse"
        ),
    }
    notes = [*set_playlist.posted_note(plan), *set_playlist.left_warning(plan.left)]
    return rehearsal_ask.answer(
        ctx, cfg, asked, data=payload, lines=[str(one) for one in payload["items"]], write=write,
        nothing=nothing, done=done, notes=notes,
    )


def intake_inspiration(ctx) -> Envelope:
    """Name the set, plan its playlist over the library now, ask, write, read back.

    The rotation's order: the plan on a read handle, the acknowledgment before
    the gate (R-733), the write on a handle opened to write that takes the
    plan again and refuses a digest that moved.
    """
    cfg = load_config(("intake.inspiration_cli",))
    medium = ingest.intake_medium(cfg)
    set_playlist.assert_native(medium, landing=False)
    declared = medium.declared
    posted = getattr(ctx.args, "posted", None)
    with jobs.open_store() as store:
        job = set_playlist.set_job_or_refuse(store, str(ctx.args.job))
        words = set_playlist.words_for(
            job, dj=ctx.args.dj, set_name=ctx.args.set_name, set_date=ctx.args.set_date
        )
        reports = set_playlist.reports_of(store, job)
    spec = land_cli.gate_named(ctx.entry, APPROVE_GATE)
    plan = planned(cfg, declared, job, words, reports, posted=posted)
    payload = set_playlist.payload(plan)
    session.assert_backup_acknowledged(cfg)
    writes = classify(plan)
    # A PLAYLIST IT MAKES holds every member the digest names; one it joins, the rows it lacks.
    joined = (plan.joins, *plan.lacking) if plan.joins else ()
    asked = rehearsal_ask.judged(
        cfg, rehearsal_ask.named(VERB, *_command(ctx)), plan.digest, writes,
        unsaid=(*joined, *(writes.changed if writes is not None else ())),
    )
    if rehearsal_ask.wanted(ctx.args):
        given = {"declared": declared, "job": job, "words": words, "reports": reports}
        return _rehearse(ctx, cfg, plan, asked, payload, given)
    shown = {**set_playlist.facts(plan), **asked.facts()}
    if ctx.gate.require(spec, plan=payload, context=shown) != "apply":
        return ctx.envelope(data=payload, outcome=Outcome.NO_OP)
    if not plan.members:
        # An empty plan is still one a person can abort, so the gate was asked.
        return ctx.envelope(
            data=payload,
            outcome=Outcome.NO_OP,
            warnings=[
                *set_playlist.posted_note(plan),
                *set_playlist.nothing_note(plan),
                *set_playlist.left_warning(plan.left),
            ],
        )
    # ANY ANSWER ONLY OVER ONE THE RULE REQUIRES, before a handle is opened to write.
    rehearsal_ask.assert_may_apply(ctx, spec, asked)
    kept = written(cfg, declared, plan, job, words, reports, adds_only=asked.adds_only)
    assert kept is not None, "a plan with members writes"
    set_playlist.assert_read_back(kept)
    # PROVEN ONLY BY A WRITE THAT READ BACK (U1094).
    asked.prove(ctx.run.run_id)
    data: dict[str, Any] = {
        **payload,
        "items": [*payload["items"], land_cli.set_playlist_item(kept, session_id="")],
        "totals": {**payload["totals"], "added": kept.added, "read back": len(kept.read_back)},
    }
    return ctx.envelope(
        data=data,
        warnings=[
            *set_playlist.posted_note(plan),
            *set_playlist.written_note(kept),
            *set_playlist.left_warning(kept.left),
        ],
    )
