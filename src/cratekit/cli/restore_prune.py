"""``crate restore prune``: the snapshot store's backlog, shown and deleted at a gate (U1101).

Every guarded write leaves a capture of the database in the library's snapshot store, and
the session gate prunes only those made on or after
:data:`cratekit.core.restore.AUTOMATIC_PRUNE_FLOOR`. This verb is the rest: it
shows what U32's retention rule would delete, each capture with its size, asks the one
explicit question, and deletes exactly what it showed, under the session lock. A write
session still open keeps the one capture its own record names, the undo ``restore run``
would read for it, and is shown holding it, or holding none when its write took none;
it holds nothing else (U1109).

Layer: cli, beside ``fork``, so the core names it reads are the command line's rather than
a feature package's.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from cratekit.cli.output import Envelope, digest_of, load_config
from cratekit.core import config, reconcile, restore, restore_retention, session
from cratekit.core.cause import Cause, CratekitError, Outcome, Remediation
from cratekit.core.exit_codes import Remedy

#: The verb's one question, by name.
CONFIRM = "restore.prune.confirm"


def build_prune(parser, entry) -> None:
    """No arguments: the policy is the shipped one, whose numbers are Phillip's. Unannotated (KTD23)."""
    del entry
    parser.set_defaults(_handler=prune_captures)


def _row(entry: restore.StoredCapture) -> dict[str, Any]:
    return {
        "capture": entry.root.name,
        "modified": datetime.fromtimestamp(entry.modified, tz=timezone.utc).isoformat(),
        "bytes": entry.size,
    }


def _held_row(entry: restore.StoredCapture) -> dict[str, Any]:
    return {**_row(entry), "sessions": list(entry.held_by)}


def _waiting(hold: restore_retention.SessionHold) -> dict[str, Any]:
    """An open session whose write took no capture, as the screen says it."""
    state = hold.state
    if hold.awaiting_placement:
        state = f"{state}, import proven, placement waits for a cutover"
    return {"session": hold.session_id, "state": state, "capture": None}


def _offer(
    decided: restore.RetentionPlan, read: restore_retention.OpenHolds
) -> dict[str, Any]:
    """What the person is asked to approve, as a ``plan/1`` payload digested over the store,
    each capture it would delete and each an open session holds, so a store or a session
    that moved refuses the answer as stale."""
    items = [_row(entry) for entry in decided.deleting]
    held = [
        _held_row(entry)
        for entry in (*decided.keeping, *decided.deleting)
        if entry.held_by
    ]
    holding_none = [_waiting(hold) for hold in read.holding_none]
    totals = {
        "captures": len(decided.keeping) + len(decided.deleting),
        "keeping": len(decided.keeping),
        "deleting": len(items),
        "bytes": decided.total_bytes,
        "reclaimed_bytes": decided.reclaimed_bytes,
        "keep": decided.policy.keep,
        "max_age_days": decided.policy.max_age.days if decided.policy.max_age else None,
        # An unread protection keeps every capture; said, so an empty plan is not
        # read as a store within the policy (U1101).
        "protection_read": not decided.protection_unread,
        # Kept as an open session's undo, and of those, the ones the rule would delete.
        "held": len(held),
        "held_past_rule": len(decided.held_back),
        "open_sessions": len(read.holds),
    }
    return {
        "digest": digest_of(
            {
                "kind": "restore.prune",
                "store": str(decided.root),
                "items": items,
                "held": [[row["capture"], row["sessions"]] for row in held],
            }
        ),
        "items": items,
        "held": held,
        "holding_none": holding_none,
        "totals": totals,
        "chunk": None,
    }


def _gate(entry):
    for spec in entry.gates:
        if spec.name == CONFIRM:
            return spec
    raise CratekitError(
        Cause(
            reason="internal-error",
            message=f"{entry.name} declares no gate called {CONFIRM!r}, so there is no "
            f"question to ask before deleting",
            remediation=Remediation(remedy=Remedy.REPORT_DEFECT),
            origin=("cli.restore_prune",),
            detail={"verb": entry.name, "gate": CONFIRM},
        )
    )


def _read_holds(cfg: config.Config) -> restore_retention.OpenHolds:
    """Each open session's hold, refusing when a session record could not be read.

    Asked before the question, so nobody answers ``prune`` on a plan that will refuse,
    and again under the lock, where the deletion reads them.
    """
    read = restore_retention.open_session_holds(cfg)
    if read.unread:
        raise _refuse_unread(read.unread, cfg)
    return read


def _refuse_unread(unread: tuple[Any, ...], cfg: config.Config) -> CratekitError:
    # A log that cannot be listed is said as that, never as a damaged record (R-1255).
    said = session.unread_clause(unread, cfg)
    if not session.log_unlisted(unread, cfg):
        said = f"{said} ({', '.join(path.name for path in unread)})"
    return CratekitError(
        Cause(
            reason="restore-prune-session-open",
            message=(
                f"{said}, so which snapshot a session still open needs as its undo "
                f"is unknown, and nothing was deleted"
            ),
            remediation=Remediation(
                steps=(
                    "crate doctor says what in the session log could not be read under "
                    "session.unresolved; once it reads, run crate restore prune again",
                )
            ),
            origin=("cli.restore_prune",),
            detail={"unread": [str(path) for path in unread]},
        )
    )


def prune_captures(ctx) -> Envelope:
    """Show the captures the retention rule would delete, ask, and delete exactly those.

    The gate fires over an empty plan too (conformance 3). ``abort`` deletes nothing.
    What an open session holds is shown before the question and kept.
    """
    cfg: config.Config = load_config(("cli.restore_prune",))
    # Before the question, so it never lists the capture an unfinished restore needs;
    # ``prune`` asks again under the lock (review round two).
    reconcile.assert_converged(cfg)
    read = _read_holds(cfg)
    decided = restore.retention_plan(cfg, holds=read.holds)
    offered = _offer(decided, read)
    # The plan itself, so the screen lists every capture the answer deletes, and beside
    # it what open sessions hold.
    option = ctx.gate.require(
        _gate(ctx.entry),
        plan=offered,
        context={
            "totals": offered["totals"],
            "held": offered["held"],
            "holding_none": offered["holding_none"],
        },
    )
    if option == "abort" or not decided.deleting:
        return ctx.envelope(data=offered, outcome=Outcome.NO_OP)
    with session.session_lock(cfg):
        _read_holds(cfg)
        removed = restore.prune(
            cfg,
            only=frozenset(entry.root for entry in decided.deleting),
            hold_open_sessions=True,
        )
    gone = {path.name for path in removed}
    items = [item for item in offered["items"] if item["capture"] in gone]
    totals = dict(offered["totals"])
    totals["deleted"] = len(items)
    totals["deleted_bytes"] = sum(item["bytes"] for item in items)
    return ctx.envelope(
        data={
            "digest": offered["digest"],
            "items": items,
            "held": offered["held"],
            "holding_none": offered["holding_none"],
            "totals": totals,
            "chunk": None,
        }
    )
