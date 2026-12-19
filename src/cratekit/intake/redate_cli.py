"""``crate playlist redate``: rename the playlists Cratekit dated before U1091 and U1162 (U1097).

The engine is :mod:`cratekit.intake.redate`. The order is every database
writer's: the backup acknowledgment before anything is read (R-733); the plan
on a handle opened to read and closed; the gates; then the write on a handle
opened to write, which checks the plan again.

TWO GATES, ASKED BEFORE ANYTHING IS WRITTEN. ``playlist.redate.approve`` over
the rekordbox renames and the jobs refrozen with them, and, with ``--account``,
``playlist.redate.account`` over the account playlists retitled and their
ledger records moved, and the account's set playlists the ledger never
recorded retitled to match rekordbox and recorded (U1105), and the set copies
an export filed in the account's Exports folder retitled with their export
records (U1110), the account read before the plan. An abort at either writes nothing, since a set's
playlists, its job and its account playlist find one another by one name.

ON THE REHEARSAL RULE (U1092), ALWAYS REHEARSED: a rename changes a row that
existed, so no plan of it is adds only. ``--rehearse`` writes the renames on a
copy of the database in a scratch area of the run's own and records the plan's
digest; the account and the jobs are never touched by a rehearsal.

A SECOND RUN PLANS NOTHING, since a renamed playlist no longer ends in an old
form, so it asks nothing and ends NO_OP.

Layer: modules.
"""

from __future__ import annotations

from typing import Any

from cratekit.cli.output import Envelope, approving_actor, declared_gate, load_config
from cratekit.core import active_taxonomy, analysis_store, config, rb_writer, session, tree_registry
from cratekit.core.cause import CratekitError, Outcome, refuse
from cratekit.core.exit_codes import Remedy
from cratekit.intake import redate, rehearsal_rule, rehearsal_verbs

#: The gates: the rekordbox half and the account half, each explicit.
APPROVE_GATE = "playlist.redate.approve"
ACCOUNT_GATE = "playlist.redate.account"

#: The notes the verb carries on its warnings channel.
NOTHING = "redate-nothing"
HELD = "redate-held"
ELSEWHERE = "redate-elsewhere"
RENAMED = "redate-renamed"
REHEARSED = "redate-rehearsed"
#: U1105. Account folders that could not be listed, their playlists left.
UNREAD = "redate-unread"
#: U1105. Account playlists read again at the apply under another title, left.
STALE = "redate-stale"

#: The verb on the rehearsal rule, as its records and refusals name it.
VERB = rehearsal_verbs.Verb(name="playlist redate", rehearse="crate playlist redate --rehearse")

_ORIGIN = ("intake", "redate_cli")


def build(parser, entry) -> None:
    """Declare the surface. ``entry`` is untyped so this layer does not name it."""
    del entry
    parser.add_argument(
        "--account", action="store_true",
        help=(
            "also rename the set playlists this product made on the streaming account, "
            "by identifier, and move their ledger records, behind a gate of their own; "
            "a set whose account playlist is recorded under its old name is renamed only so. "
            "The account's set folders are read too, and a set playlist there the ledger "
            "never recorded is renamed to match its set in rekordbox and recorded; a set's "
            "copy in the account's Exports folder is renamed to match it when the export "
            "ledger records it from one of its set's playlists, or with no record when its set "
            "in rekordbox carries the name, and its export record moves with it"
        ),
    )
    parser.add_argument(
        "--rehearse", action="store_true",
        help=(
            "rehearse the rekordbox renames instead of asking to apply them: write them on "
            "a copy of the database in a scratch area of this run's own, check the copy, "
            "record the plan's digest and remove the area; nothing in the library, on the "
            "account or on a job is written"
        ),
    )
    parser.set_defaults(_handler=playlist_redate)


def classify(planned: redate.Plan) -> rehearsal_rule.Classified:
    """Every rename a change to a row that existed; nothing a redate writes is an add."""
    renames = planned.renames
    return rehearsal_rule.Classified(
        adds=0,
        changes=len(renames),
        changed=tuple(f"rename {one.name!r} to {one.to!r}" for one in renames),
    )


def planned(
    cfg: config.Config, *, declared, registry: tree_registry.Registry, account: bool,
    remote: Any = None,
) -> redate.Plan:
    """The plan, over a handle opened to read and closed after; ``remote`` read with ``account``."""
    db = rb_writer.open_db(
        rb_writer.live_db_path(cfg), require_closed=False, check_app_version=False, cfg=cfg
    )
    try:
        return redate.plan(
            cfg, db, declared=declared, registry=registry, account=account, remote=remote
        )
    finally:
        rb_writer.close_db(db)


def written(
    cfg: config.Config, approved: redate.Plan, registry: tree_registry.Registry
) -> redate.Written:
    """The renames, through a handle of this function's own, opened to write."""
    db = rb_writer.open_db(rb_writer.live_db_path(cfg), require_closed=True, cfg=cfg)
    try:
        return redate.write(
            cfg, db, approved, analysis_roots=analysis_store.watch_roots(cfg), registry=registry
        )
    finally:
        rb_writer.close_db(db)


def _item(one: redate.Item) -> dict[str, Any]:
    return {
        "id": one.playlist_id, "kind": one.kind, "where": one.where, "name": one.name,
        "to": one.to, "action": one.action, "why": one.why,
    }


def _job(one: redate.Refreeze) -> dict[str, Any]:
    return {
        "id": one.job_id, "kind": "job", "where": "frozen name", "name": one.name,
        "to": one.to, "action": "refreeze", "why": "its set's playlists are renamed with it",
    }


def _account_item(one: redate.AccountItem) -> dict[str, Any]:
    return {
        "id": one.remote_id, "kind": "account", "where": one.folder or "account",
        "name": one.key, "to": one.to, "action": one.action, "why": one.why,
        "recorded": one.recorded, "exported": one.exported,
    }


def _counts(items) -> dict[str, int]:
    counts: dict[str, int] = {}
    for one in items:
        counts[one.action] = counts.get(one.action, 0) + 1
    return counts


def payload(planned: redate.Plan) -> dict[str, Any]:
    """The rekordbox half's gate payload, the account half's inside its totals."""
    totals: dict[str, Any] = {
        "count": len(planned.items), **_counts(planned.items),
        "refreezes": len(planned.refreezes), "writes": planned.local_writes,
    }
    if planned.asked_account:
        totals["account"] = account_payload(planned)
    return {
        "digest": planned.digest,
        "items": [*map(_item, planned.items), *map(_job, planned.refreezes)],
        "totals": totals,
        "chunk": None,
    }


def account_payload(planned: redate.Plan) -> dict[str, Any]:
    """The account half's gate payload."""
    return {
        "digest": planned.account_digest,
        "items": [
            *map(_account_item, planned.account), *map(_job, planned.refreezes),
            *map(_job, planned.account_refreezes),
        ],
        "totals": {
            "count": len(planned.account), **_counts(planned.account),
            "writes": bool(planned.account_renames),
        },
        "chunk": None,
    }


def _shown(planned: redate.Plan) -> dict[str, Any]:
    """What the rekordbox gate shows: each rename and each job refrozen, one line each."""
    return {
        "renames": [f"{one.where} / {one.name} -> {one.to}" for one in planned.renames]
        or "none",
        "jobs refrozen": [f"{one.job_id}: {one.name} -> {one.to}" for one in planned.refreezes]
        or "none",
        "removes": "nothing: no track, playlist or folder is taken away",
    }


def _where(one: redate.AccountItem) -> str:
    """Where an account rename the ledger did not hold as a set is, for its gate line."""
    if one.recorded:
        return ""
    if not one.exported:
        return f" (in {one.folder}, not recorded)"
    if one.export_key == one.export_to and one.export_key:
        return f" (an export's copy in {one.folder}, its record already {one.export_key})"
    if one.export_key:
        return f" (an export's copy in {one.folder}, its record {one.export_key} -> {one.export_to})"
    return f" (an export's copy in {one.folder}, not recorded)"


def _account_shown(planned: redate.Plan) -> dict[str, Any]:
    return {
        "account playlists": [
            f"{one.remote_id}: {one.key} -> {one.to}" + _where(one)
            for one in planned.account_renames
        ],
        "jobs refrozen with them": [
            f"{one.job_id}: {one.name} -> {one.to}" for one in planned.account_refreezes
        ] or "none",
        "ledger records": (
            "each moves to its playlist's new title, after the title; one the ledger never "
            "recorded is read again first, recorded under its old title, then moved with it; "
            "an export's copy in the Exports folder is read again, never recorded as the set, "
            "and its export record moves to its library playlist's new name"
        ),
        "removes": "nothing: no track or playlist is taken away",
    }


def _notes(planned: redate.Plan) -> list[dict[str, str]]:
    """What a person reads beside the counts, whatever the answer."""
    notes: list[dict[str, str]] = []
    held = [
        one for one in (*planned.items, *planned.account)
        if one.action == redate.REFERENCED and (isinstance(one, redate.Item) or one.remote_id)
    ]
    if held:
        notes.append({
            "code": HELD,
            "message": f"{len(held)} name(s) are left as they are, since a reader finds "
            "them by that name: " + "; ".join(f"{_said(one)}: {one.why}" for one in held),
        })
    unread = [
        one for one in planned.account
        if one.action == redate.REFERENCED and not one.remote_id
    ]
    if unread:
        notes.append({
            "code": UNREAD,
            "message": f"{len(unread)} account folder(s) could not be listed, so whether "
            "they hold a set playlist to rename is not known; run again to read them: "
            + "; ".join(f"{one.folder}: {one.why}" for one in unread),
        })
    away = [one for one in planned.items if one.action == redate.ELSEWHERE]
    if away:
        notes.append({
            "code": ELSEWHERE,
            "message": f"{len(away)} playlist(s) outside INBOX and INSPIRATION end in an "
            "old form and are left: " + "; ".join(f"{one.where} / {one.name}" for one in away),
        })
    off = [one for one in planned.account if one.action == redate.ELSEWHERE]
    if off:
        notes.append({
            "code": ELSEWHERE,
            "message": f"{len(off)} account playlist(s) read as a set's but are not "
            "Cratekit's to rename, and are left: "
            + "; ".join(f"{one.folder} / {one.title}: {one.why}" for one in off),
        })
    return notes


def _said(one) -> str:
    return one.name if isinstance(one, redate.Item) else f"account playlist {one.key}"


def _rehearsed_write(approved: redate.Plan):
    def write(area_cfg: config.Config, db: Any) -> dict[str, Any]:
        done = redate.write(
            area_cfg, db, approved, analysis_roots=analysis_store.watch_roots(area_cfg)
        )
        redate.assert_read_back(approved, done)
        return {"renamed": len(done.renamed)}

    return write


def _rehearse(ctx, cfg, planned_now: redate.Plan, data, notes, needed) -> Envelope:
    """``--rehearse``: the renames written on a copy and recorded; nothing else is touched."""
    if not planned_now.renames:
        return ctx.envelope(
            data=data, outcome=Outcome.NO_OP,
            warnings=[*notes, {"code": NOTHING, "message": (
                "no playlist in rekordbox is to be renamed, so there is nothing to rehearse"
            )}],
        )
    facts = rehearsal_verbs.rehearse(
        cfg, ctx.run.run_id, VERB, digest=planned_now.digest,
        plan=[f"{one.playlist_id}: {one.name} -> {one.to}" for one in planned_now.renames],
        needed=needed, write=_rehearsed_write(planned_now),
    )
    return ctx.envelope(
        data={**data, "totals": {**data["totals"], "rehearsal": facts}},
        warnings=[*notes, {"code": REHEARSED, "message": (
            f"the renames were rehearsed on a copy: {facts['renamed']} playlist(s) renamed, "
            f"read back and checked; nothing in the library, on the account or on a job "
            f"was written, so run crate playlist redate to apply them"
        )}],
    )


def _failed(exc: Exception, wrote: redate.Written | None, done: redate.AccountDone) -> CratekitError:
    """The account or the jobs failed part way: what was written, and that a rerun finishes it."""
    from cratekit.export import set_common

    parts = []
    if wrote is not None and wrote.renamed:
        parts.append(f"{len(wrote.renamed)} playlist(s) were renamed in rekordbox")
    if done.renamed:
        parts.append(f"{len(done.renamed)} account playlist(s) were retitled")
    if done.rekeyed:
        parts.append(f"{len(done.rekeyed)} ledger record(s) moved")
    if done.refrozen:
        parts.append(f"{len(done.refrozen)} job(s) refrozen")
    said = set_common.before_failing(parts, ", ")
    again = (
        "run crate playlist redate --account again once the cause is cleared; what was "
        "written is not written twice"
    )
    detail = {"renamed": list(done.renamed), "rekeyed": list(done.rekeyed), "refrozen": list(done.refrozen)}
    return set_common.failed(exc, said, again, origin=_ORIGIN, detail=detail, credential=True) or refuse(
        "internal-error",
        f"{said}. The redate failed in a way this build does not expect "
        f"({type(exc).__name__}: {exc})",
        remedy=Remedy.REPORT_DEFECT,
        steps=(again,),
        origin=_ORIGIN,
        detail={**detail, "kind": type(exc).__name__},
    )


def playlist_redate(ctx) -> Envelope:
    """Plan the renames, ask each half's gate, then rename, retitle and refreeze."""
    cfg = load_config(_ORIGIN)
    account = bool(getattr(ctx.args, "account", False))
    # BEFORE THE PLAN IS BUILT AND BEFORE THE GATE (R-733).
    session.assert_backup_acknowledged(cfg)
    declared = active_taxonomy.load(cfg)
    registry = tree_registry.read(cfg)
    rehearse = bool(getattr(ctx.args, "rehearse", False))
    # THE ACCOUNT RESOLVED BEFORE THE PLAN, which reads its set folders (U1105),
    # so a missing sign in refuses with nothing written; a rehearsal reads none.
    remote = None
    if account and not rehearse:
        from cratekit.modules.outbound import account as outbound_account

        remote = outbound_account.resolve(cfg)
    built = planned(cfg, declared=declared, registry=registry, account=account, remote=remote)
    data = payload(built)
    notes = _notes(built)
    if not built.local_writes and not built.account_renames:
        # NOTHING TO RENAME, NO QUESTION: a second run ends here.
        return ctx.envelope(
            data=data, outcome=Outcome.NO_OP,
            warnings=[*notes, {"code": NOTHING, "message": (
                "no playlist Cratekit dated before U1091 is left to rename where it was read, "
                "so nothing was written"
            )}],
        )
    needed = rehearsal_verbs.requirement(VERB, classify(built), cfg) if built.renames else None
    if rehearse:
        return _rehearse(ctx, cfg, built, data, notes, needed)
    found = rehearsal_verbs.verdict(VERB, built.digest, needed) if needed is not None else None
    # BOTH GATES BEFORE ANY WRITE: a set's names move together or not at all.
    if built.local_writes:
        spec = declared_gate(ctx.entry, APPROVE_GATE)
        shown = _shown(built)
        if needed is not None and found is not None:
            shown.update(rehearsal_verbs.facts(needed, found))
        if ctx.gate.require(spec, plan=data, context=shown) != "approve":
            return ctx.envelope(data=data, outcome=Outcome.NO_OP, warnings=notes)
        if needed is not None and found is not None:
            # ANY ANSWER ONLY OVER AN EQUAL REHEARSAL (U1092): a rename is a change.
            rehearsal_verbs.assert_may_apply(
                VERB, spec.name, found, needed, actor=approving_actor(ctx, spec)
            )
    if built.account_renames:
        account_spec = declared_gate(ctx.entry, ACCOUNT_GATE)
        option = ctx.gate.require(
            account_spec, plan=account_payload(built), context=_account_shown(built)
        )
        if option != "approve":
            return ctx.envelope(data=data, outcome=Outcome.NO_OP, warnings=notes)
    wrote = None
    if built.renames:
        wrote = written(cfg, built, registry)
        # PROVEN ONLY BY A WRITE THAT READ BACK (U1094).
        redate.assert_read_back(built, wrote)
        if needed is not None and found is not None:
            rehearsal_verbs.prove(VERB, ctx.run.run_id, found, needed)
    done = redate.AccountDone()
    try:
        redate.apply_rest(cfg, remote, built, done)
    except Exception as exc:
        raise _failed(exc, wrote, done) from exc
    totals = {
        **data["totals"],
        "renamed": len(wrote.renamed) if wrote is not None else 0,
        "account_renamed": len(done.renamed),
        "account_stale": len(done.stale),
        "refrozen": len(done.refrozen),
    }
    said = (
        f"{totals['renamed']} playlist(s) renamed in rekordbox, "
        f"{totals['account_renamed']} on the account, {totals['refrozen']} job(s) refrozen"
    )
    if wrote is not None and wrote.session_id:
        said += f"; session {wrote.session_id}"
    if done.stale:
        notes = [*notes, {"code": STALE, "message": (
            f"{len(done.stale)} account playlist(s) read again under another title or "
            "elsewhere than planned, so each is left for the next run: "
            + "; ".join(f"{one.remote_id} ({one.title})" for one in done.stale)
        )}]
    return ctx.envelope(
        data={**data, "totals": totals},
        warnings=[*notes, {"code": RENAMED, "message": said}],
    )


__all__ = [
    "ACCOUNT_GATE", "APPROVE_GATE", "VERB", "account_payload", "build", "classify", "payload",
    "planned", "playlist_redate", "written",
]
