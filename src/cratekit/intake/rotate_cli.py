"""``crate inbox rotate``: keep INBOX and its Archive short, no track ever removed (U111, U1232).

The engine is :mod:`cratekit.intake.rotate`. This is the order a person meets
it in, ``tag rows``'s: the backup acknowledgment before the plan and the gate
(R-733); the plan on a handle opened to READ and closed before the gate; the
explicit gate over the digested plan, AND AN EMPTY PLAN STILL ASKS, since every
declared gate fires; only ``apply`` over a plan that writes opens the database
to write, where the engine takes the plan again and refuses ``decision-stale``.

THE GATE TAKES NO INLINE ANSWER: a move changes where a person finds a
playlist, so it is answered by a separate recorded act with an actor (R34).
AN ARCHIVED PLAYLIST A LANDING MADE IS REMOVED (U1232) once one playlist
elsewhere holds every track of it, or 90 days after its newest landing; the
gate names each one, why, and the playlist that holds its tracks. The items are
every node looked at, what stays as well as what moves or goes, and the totals
count the rows the plan repositions in each folder (U1119).

ON THE REHEARSAL RULE, ALWAYS REHEARSED (U1119): a move, a filing, a removal, the
rename of Old and a reorder each change what is there, so no plan that writes is adds
only; making Archive or a year folder is the one add.
``--rehearse`` writes the approved plan on a copy and records its digest, and
an apply is refused ``rehearsal-required`` for every actor unless an equal
rehearsal of today's write code was kept. ``--if-writes`` ends a plan that
writes nothing with no question, so a sync pass leaves no empty gate waiting.

Layer: modules. It names :mod:`cratekit.cli.output` and nothing else from the
command-line layer, for the reason ``adopt.apply_cli`` gives.
"""

from __future__ import annotations

from datetime import date
from typing import Any

from cratekit.cli.output import Envelope, approving_actor, load_config
from cratekit.core import active_taxonomy, analysis_store, config, rb_writer, session, tree_registry
from cratekit.core.cause import Outcome, refuse
from cratekit.core.exit_codes import Remedy
from cratekit.intake import inbox_order, native, rehearsal_rule, rehearsal_verbs, rotate

#: The explicit gate the rotation is asked behind.
APPROVE_GATE = "inbox.rotate.approve"

#: The plan moves, files, removes and reorders nothing.
NOTHING_TO_ROTATE = "rotate-nothing-planned"

#: What the apply moved, filed and removed, read back.
ROTATED = "rotate-applied"

#: Session records that could not be read, so some batches aged from the row.
RECORDS_UNREADABLE = "rotate-records-unreadable"

#: What a node the rotation leaves alone is marked on the screen.
LEAVE = "leave alone"

#: The rotation written on a copy and recorded (U1119).
REHEARSED = "rotate-rehearsed"

#: The verb on the rehearsal rule, as its records and refusals name it.
VERB = rehearsal_verbs.Verb(name="inbox rotate", rehearse="crate inbox rotate --rehearse")

_ORIGIN = ("intake", "rotate_cli")


def build(parser, entry) -> None:
    """Declare the verb. THERE IS NO ``--yes``: the gate is the only answer."""
    del entry
    parser.add_argument(
        "--as-of",
        dest="as_of",
        default=None,
        metavar="DATE",
        help=(
            "the ISO date to age batches against; today by default. Give the "
            "same date on the run that applies, or the plan is a different one"
        ),
    )
    parser.add_argument(
        "--rehearse", action="store_true",
        help=(
            "rehearse the rotation instead of asking to apply it: write the moves, the "
            "filing, the removals and the order on a copy of the database in a scratch area of this "
            "run's own, check the copy, record the plan's digest and remove the area; "
            "nothing in the library is written"
        ),
    )
    parser.add_argument(
        "--if-writes", dest="if_writes", action="store_true",
        help=(
            "end with no question when the plan moves, files, removes, renames and reorders nothing, "
            "as a sync pass asks it"
        ),
    )
    parser.set_defaults(_handler=inbox_rotate)


def as_of(ctx) -> date:
    """The day batches are aged against, the local calendar's, as a batch is named.

    ``is None`` and not falsiness: an empty string is something a person typed.
    """
    raw = getattr(ctx.args, "as_of", None)
    if raw is None:
        return date.today()
    try:
        return date.fromisoformat(str(raw))
    except ValueError as exc:
        raise refuse(
            "report-as-of-invalid",
            f"{raw!r} is not a date; a rotation run for a day nobody can name "
            f"would age every batch against a value this verb invented",
            remedy=Remedy.FIX_COMMAND_LINE,
            steps=("pass --as-of as an ISO date, for example 2026-10-03",),
            origin=_ORIGIN,
            detail={"as_of": str(raw)},
        ) from exc


def _approve_gate(entry):
    """The verb's own gate by name, never by position, for ``tag rows``'s reason."""
    for spec in entry.gates:
        if spec.name == APPROVE_GATE:
            return spec
    raise refuse(
        "internal-error",
        f"{entry.name} declares no gate named {APPROVE_GATE!r}, so there is no "
        f"question to ask before it moves anything",
        remedy=Remedy.REPORT_DEFECT,
        origin=_ORIGIN,
        detail={"verb": entry.name, "gate": APPROVE_GATE},
    )


def plan_payload(plan: rotate.RotationPlan) -> dict[str, Any]:
    """The plan as the gate digests it and the envelope carries it, public for ``crate organize``."""
    items = [one.to_json() for one in plan.removals]
    items += [batch.to_json() for batch in plan.moves]
    items += [one.to_json() for one in plan.filed]
    items += [batch.to_json() for batch in plan.kept]
    items += [one.to_json() for one in plan.archived]
    items += [{"action": LEAVE, **node.to_json()} for node in plan.left]
    return {
        "digest": plan.digest,
        "items": items,
        "totals": {
            "count": len(items),
            "remove": len(plan.removals),
            "move": len(plan.moves),
            "file": len(plan.filed),
            "keep": len(plan.kept),
            "keep in archive": len(plan.archived),
            "left alone": len(plan.left),
            "rename": int(plan.renamed_from is not None),
            "years made": len(plan.years_made),
            **{f"repositioned in {order.folder}": len(order.repositioned) for order in plan.orders},
        },
        "chunk": None,
    }


def _facts(plan: rotate.RotationPlan) -> dict[str, Any]:
    """What the gate puts in front of the items."""
    folder = f"{plan.root_name} / {plan.archive_display}"
    years = ", ".join(str(year) for year in plan.years_made)
    return {
        "intake folder": f"{plan.root_name} ({plan.root_id})",
        "archive folder": (
            f"{plan.root_name} / {inbox_order.LEGACY_OLD} ({plan.archive_id}), renamed "
            f"{plan.archive_display} by this run"
            if plan.renamed_from is not None
            else f"{folder} ({plan.archive_id})"
            if plan.archive_id is not None
            else f"{folder}, created by this run"
            if plan.creates_archive
            else f"{folder}, absent and not needed"
        ),
        "year folders made": years or "none",
        "as of": plan.as_of.isoformat(),
        "moves into the archive after": f"{plan.stale_days} days",
        "playlists removed": [one.said() for one in plan.removals] or "none",
        "removed from the archive": (
            f"a playlist a landing made, once one playlist elsewhere holds every track of it, or "
            f"{plan.expired_days} days after its newest landing; only the playlist goes, and "
            f"every track stays in the collection and every other playlist"
        ),
        "order": _order_said(plan),
    }


def _order_said(plan: rotate.RotationPlan) -> str:
    """Each folder's count of rows repositioned, as the screen says it (U1119)."""
    archive = f"{plan.root_name} / {plan.archive_display}"

    def named(folder: str) -> str:
        if folder == rotate.INTAKE_FOLDER:
            return plan.root_name
        return archive + folder[len(rotate.ARCHIVE_FOLDER):]

    counts = ", ".join(
        f"{len(order.repositioned)} row(s) repositioned in {named(order.folder)}"
        for order in plan.orders
    )
    return (
        f"{counts}, so {plan.root_name} reads newest first, then {plan.archive_display}, "
        f"then {native.ANALYZE} last, {plan.archive_display} reads newest year first, "
        f"and each year reads newest first"
    )


def classify(plan: rotate.RotationPlan) -> rehearsal_rule.Classified:
    """Every removal, move, filing, rename and repositioned row a change; making a folder the one add."""
    archive = plan.archive_display
    changed = [f"remove the playlist {one.name!r}: {one.why}" for one in plan.removals]
    changed += [f"move {batch.name!r} into {archive} / {batch.year}" for batch in plan.moves]
    changed += [f"file {one.name!r} into {archive} / {one.year}" for one in plan.filed]
    if plan.renamed_from is not None:
        changed.append(f"rename {inbox_order.LEGACY_OLD} ({plan.renamed_from}) {archive}")
    changed += [
        f"reposition the playlist {key} in the {order.folder} folder"
        for order in plan.orders
        for key in order.repositioned
    ]
    return rehearsal_rule.Classified(
        adds=int(plan.creates_archive) + len(plan.years_made),
        changes=len(changed),
        changed=tuple(changed),
    )


def records_warnings(plan: rotate.RotationPlan) -> list[dict[str, str]]:
    """The warning a plan over unread session records carries, empty when every one was read.

    Public for ``crate organize``, which warns exactly as this verb does. An
    unlisted log is named as one, not as a count (R-1255).
    """
    if not plan.unreadable_records:
        return []
    unread = (
        "the session log could not be listed, so a batch a record in it names"
        if plan.log_unlisted
        else f"{plan.unreadable_records} session record(s) could not be read, so a "
        f"batch one of them names"
    )
    message = (
        f"{unread} was aged from its playlist's creation date, and nothing is removed from the "
        f"archive until every one can be read"
    )
    return [{"code": RECORDS_UNREADABLE, "message": message}]


def planned(
    cfg: config.Config,
    declared,
    today: date,
    *,
    one_read: rb_writer.SharedRead | None = None,
) -> rotate.RotationPlan:
    """The plan over INBOX as it stands, through a handle opened to read and closed.

    Public for ``crate organize`` (U112), which plans exactly as this verb
    does; its ``--report`` passes ``one_read``, its one read handle (U267).
    """
    db = (
        one_read.handle()
        if one_read is not None
        else rb_writer.open_db(
            rb_writer.live_db_path(cfg), require_closed=False, check_app_version=False, cfg=cfg
        )
    )
    try:
        return rotate.plan_rotation(
            cfg, db, declared=declared, registry=tree_registry.read(cfg), today=today
        )
    finally:
        rb_writer.done_reading(db, one_read)


def written(cfg: config.Config, declared, plan: rotate.RotationPlan) -> rotate.Rotated:
    """Apply the plan through a handle of its own, public for ``crate organize`` (U112)."""
    db = rb_writer.open_db(rb_writer.live_db_path(cfg), require_closed=True, cfg=cfg)
    try:
        return rotate.apply_rotation(
            cfg, db, plan, declared=declared, analysis_roots=analysis_store.watch_roots(cfg)
        )
    finally:
        rb_writer.close_db(db)


def _nothing(plan: rotate.RotationPlan) -> dict[str, str]:
    said = (
        f"no batch is old enough to move, nothing waits to be filed, removed or renamed and every "
        f"row is in its place: "
        f"{len(plan.kept)} kept, {len(plan.archived)} kept in {plan.archive_display} and "
        f"{len(plan.left)} node(s) left alone, each listed"
    )
    return {"code": NOTHING_TO_ROTATE, "message": said}


def _rehearsed_write(cfg: config.Config, declared, approved: rotate.RotationPlan):
    """The rotation written on the area's copy, planned again against the live library's
    records and music folder, which the area does not hold."""

    def write(area_cfg: config.Config, db: Any) -> dict[str, Any]:
        done = rotate.apply_rotation(
            area_cfg, db, approved, declared=declared,
            analysis_roots=analysis_store.watch_roots(area_cfg), reading=cfg,
        )
        rotate.assert_read_back(done)
        return {
            "moved": len(done.moved), "filed": len(done.filed), "removed": len(done.removed),
            "renamed": done.renamed, "repositioned": done.repositioned,
        }

    return write


def written_on_copy(
    area_cfg: config.Config, cfg: config.Config, declared, plan: rotate.RotationPlan
) -> dict[str, Any]:
    """The rotation written on a rehearsal's copy for ``crate organize`` (U1194), through a
    handle of its own, as :func:`written` opens one live."""
    db = rb_writer.open_db(rb_writer.live_db_path(area_cfg), require_closed=True, cfg=area_cfg)
    try:
        return _rehearsed_write(cfg, declared, plan)(area_cfg, db)
    finally:
        rb_writer.close_db(db)


def _rehearse(ctx, cfg, declared, plan, data, warnings, needed) -> Envelope:
    """``--rehearse``: the plan written on a copy and recorded; the library is not touched."""
    if not plan.writes:
        return ctx.envelope(data=data, outcome=Outcome.NO_OP, warnings=[*warnings, _nothing(plan)])
    facts = rehearsal_verbs.rehearse(
        cfg, ctx.run.run_id, VERB, digest=plan.digest,
        plan=[str(item) for item in data["items"]] + [str(order.to_json()) for order in plan.orders],
        needed=needed, write=_rehearsed_write(cfg, declared, plan),
    )
    said = (
        f"the rotation was rehearsed on a copy: {facts['moved']} moved, {facts['filed']} "
        f"filed, {facts['removed']} removed and {facts['repositioned']} repositioned, read back and checked; nothing "
        f"in the library was written, so run crate inbox rotate to apply it"
    )
    return ctx.envelope(
        data={**data, "totals": {**data["totals"], "rehearsal": facts}},
        warnings=[*warnings, {"code": REHEARSED, "message": said}],
    )


def inbox_rotate(ctx) -> Envelope:
    """Plan the rotation, ask, then move, file, remove and reorder, and read it back."""
    cfg = load_config(("intake.rotate_cli",))
    declared = active_taxonomy.load(cfg)
    spec = _approve_gate(ctx.entry)
    # BEFORE THE PLAN IS BUILT AND BEFORE THE GATE (R-733).
    session.assert_backup_acknowledged(cfg)

    plan = planned(cfg, declared, as_of(ctx))
    data = plan_payload(plan)
    warnings = records_warnings(plan)
    if getattr(ctx.args, "if_writes", False) and not plan.writes:
        # A PASS ASKS NO EMPTY QUESTION (U1119), and a run that showed its gate
        # and now plans nothing waits no more, its offer withdrawn unless
        # answered, so no window offers an Approve that writes nothing (R-2669).
        said = _nothing(plan)
        if ctx.run.withdraw(spec.name):
            said = {
                **said,
                "message": f"{said['message']}; run {ctx.run.run_id} waits no more at "
                f"{spec.name}, its offer withdrawn",
            }
        return ctx.envelope(data=data, outcome=Outcome.NO_OP, warnings=[*warnings, said])
    needed = rehearsal_verbs.requirement(VERB, classify(plan), cfg) if plan.writes else None
    if getattr(ctx.args, "rehearse", False):
        return _rehearse(ctx, cfg, declared, plan, data, warnings, needed)
    found = rehearsal_verbs.verdict(VERB, plan.digest, needed) if needed is not None else None
    shown = _facts(plan)
    if needed is not None and found is not None:
        shown.update(rehearsal_verbs.facts(needed, found))
    if ctx.gate.require(spec, plan=data, context=shown) != "approve":
        return ctx.envelope(data=data, outcome=Outcome.NO_OP, warnings=warnings)
    if not plan.writes:
        warnings.append(_nothing(plan))
        return ctx.envelope(data=data, outcome=Outcome.NO_OP, warnings=warnings)
    if needed is not None and found is not None:
        # ANY ANSWER ONLY OVER AN EQUAL REHEARSAL: every write here is a change.
        rehearsal_verbs.assert_may_apply(
            VERB, spec.name, found, needed, actor=approving_actor(ctx, spec)
        )

    rotated = written(cfg, declared, plan)
    rotate.assert_read_back(rotated)
    if needed is not None and found is not None:
        rehearsal_verbs.prove(VERB, ctx.run.run_id, found, needed)
    data["totals"] = {
        **data["totals"],
        "moved": len(rotated.moved),
        "filed": len(rotated.filed),
        "removed": len(rotated.removed),
        "archive created": rotated.archive_created,
        "years created": rotated.years_created,
        "renamed": rotated.renamed,
        "repositioned": rotated.repositioned,
    }
    renamed = (
        f"{inbox_order.LEGACY_OLD} renamed {plan.archive_display}, " if rotated.renamed else ""
    )
    done = (
        f"{renamed}{len(rotated.moved)} batch playlist(s) moved and {len(rotated.filed)} "
        f"filed into the years of {plan.archive_display}, {len(rotated.removed)} archived "
        f"playlist(s) removed, {rotated.repositioned} row(s) repositioned so INBOX, {plan.archive_display} and "
        f"each year read newest first; every node read back from the database where the "
        f"plan put it and no track left the collection; undo with a "
        f"restore of session {rotated.session_id}"
    )
    return ctx.envelope(data=data, warnings=[*warnings, {"code": ROTATED, "message": done}])
