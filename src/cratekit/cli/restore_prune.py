"""``crate restore prune``: the snapshot store's backlog, shown and deleted at a gate (U1101).

Every guarded write leaves a capture of the database in the library's snapshot store, and
the session gate prunes only those made on or after
:data:`cratekit.core.restore.AUTOMATIC_PRUNE_FLOOR`. This verb is the rest: it
shows what U32's retention rule would delete, each capture with its size, asks the one
explicit question, and deletes exactly what it showed, under the session lock and never
while a write session is open.

Layer: cli, beside ``fork``, so the core names it reads are the command line's rather than
a feature package's.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from cratekit.cli.output import Envelope, digest_of, load_config
from cratekit.core import config, reconcile, restore, session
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


def _offer(decided: restore.RetentionPlan) -> dict[str, Any]:
    """What the person is asked to approve, as a ``plan/1`` payload digested over the store
    and each capture it would delete, so a store that moved refuses the answer as stale."""
    items = [_row(entry) for entry in decided.deleting]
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
    }
    return {
        "digest": digest_of(
            {"kind": "restore.prune", "store": str(decided.root), "items": items}
        ),
        "items": items,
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


def _refuse_open(open_runs: list[str]) -> CratekitError:
    return CratekitError(
        Cause(
            reason="restore-prune-session-open",
            message=(
                f"{len(open_runs)} write session(s) have not ended "
                f"({', '.join(open_runs)}), and a capture is the undo a session "
                f"still behind may need, so nothing was deleted"
            ),
            remediation=Remediation(
                steps=(
                    "finish or resolve the open session (crate doctor names it), then "
                    "run crate restore prune again",
                )
            ),
            origin=("cli.restore_prune",),
            detail={"open_sessions": open_runs},
        )
    )


def prune_captures(ctx) -> Envelope:
    """Show the captures the retention rule would delete, ask, and delete exactly those.

    The gate fires over an empty plan too (conformance 3). ``abort`` deletes nothing.
    """
    cfg: config.Config = load_config(("cli.restore_prune",))
    # Before the question, so it never lists the capture an unfinished restore needs;
    # ``prune`` asks again under the lock (review round two).
    reconcile.assert_converged(cfg)
    decided = restore.retention_plan(cfg)
    offered = _offer(decided)
    # The plan itself, so the screen lists every capture the answer deletes.
    option = ctx.gate.require(
        _gate(ctx.entry), plan=offered, context={"totals": offered["totals"]}
    )
    if option == "abort" or not decided.deleting:
        return ctx.envelope(data=offered, outcome=Outcome.NO_OP)
    with session.session_lock(cfg):
        open_runs = [record.session_id for record in session.records(cfg) if not record.terminal]
        if open_runs:
            raise _refuse_open(open_runs)
        removed = restore.prune(
            cfg, only=frozenset(entry.root for entry in decided.deleting)
        )
    gone = {path.name for path in removed}
    items = [item for item in offered["items"] if item["capture"] in gone]
    totals = dict(offered["totals"])
    totals["deleted"] = len(items)
    totals["deleted_bytes"] = sum(item["bytes"] for item in items)
    return ctx.envelope(
        data={"digest": offered["digest"], "items": items, "totals": totals, "chunk": None}
    )
