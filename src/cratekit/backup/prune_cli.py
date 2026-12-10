"""``crate backup prune``: the remote's dated database snapshots, shown and deleted at a gate (U1102).

Every database portion that copies leaves one dated folder under the snapshot root, and
a completed one rotates only those taken on or after
:data:`cratekit.modules.tools.backup_rotation.ROTATION_FLOOR`. This verb is the rest:
it lists the remote once, shows every snapshot of this library U1101's retention rule
would delete (newest five and the last thirty days kept), asks the one explicit
question, and deletes exactly what it showed and the rule still deletes. An unmarked
snapshot and another library's are listed as kept and never deleted. Nothing is deleted
on ``abort``, over a listing that failed, or before the answer.

Builders take an untyped ``entry`` so this file does not import the CLI registry (KTD23).
Layer: modules.
"""

from __future__ import annotations

from typing import Any

from cratekit.backup.cli import _engine_refusal

# Aliased: the reserved-cause table a refusal's remediation is looked up in.
from cratekit.cli import exit_codes as reservations
from cratekit.cli.output import Envelope, digest_of, load_config
from cratekit.core import config
from cratekit.core.cause import Cause, CratekitError, Outcome, Remediation
from cratekit.core.exit_codes import Remedy
from cratekit.modules.tools import backup, backup_rotation

#: The verb's one question, by name.
CONFIRM = "backup.prune.confirm"

#: The warning a prune whose purges did not all finish carries.
UNREMOVED = "backup-prune-unremoved"


def build(parser, entry) -> None:
    """No arguments: the rule is U1101's, whose numbers are Phillip's. Unannotated (KTD23)."""
    del entry
    parser.set_defaults(_handler=prune_snapshots)


def _row(entry: backup_rotation.RemoteSnapshot) -> dict[str, Any]:
    taken = entry.taken
    return {"snapshot": entry.stamp, "taken": taken.isoformat() if taken else None}


def _offer(plan: backup_rotation.RotationPlan) -> dict[str, Any]:
    """What the person is asked to approve, as a ``plan/1`` payload digested over the
    remote and each snapshot it would delete, so a remote that moved refuses the answer."""
    items = [_row(entry) for entry in plan.deleting]
    totals = {
        "snapshots": len(plan.keeping) + len(plan.deleting) + len(plan.unmarked) + len(plan.others),
        "keeping": len(plan.keeping),
        "deleting": len(items),
        # Never deleted, and counted so an empty plan is not read as a tidy remote.
        "unmarked": len(plan.unmarked),
        "other_libraries": len(plan.others),
        "keep": plan.policy.keep,
        "max_age_days": plan.policy.max_age.days if plan.policy.max_age else None,
    }
    return {
        "digest": digest_of({"kind": "backup.prune", "root": plan.root, "items": items}),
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
            origin=("backup.prune_cli",),
            detail={"verb": entry.name, "gate": CONFIRM},
        )
    )


def _listing_failed(plan: backup_rotation.RotationPlan) -> CratekitError:
    """The remote did not answer, so nothing is shown and nothing deleted."""
    slug = str(backup.Refusal.SNAPSHOT_LISTING_FAILED)
    return CratekitError(
        Cause(
            reason=slug,
            message=(
                f"the dated database snapshots under {plan.root} could not be listed "
                f"({plan.said or 'no message'}), so which ones the rule would delete is "
                f"unknown and nothing was deleted"
            ),
            remediation=reservations.remediation_for(slug),
            origin=("backup.prune_cli",),
            detail={"root": plan.root},
        )
    )


def prune_snapshots(ctx) -> Envelope:
    """Show the snapshots the rule would delete, ask, and delete exactly those.

    The gate fires over an empty plan too. ``abort`` deletes nothing.
    """
    cfg: config.Config = load_config(("backup.prune_cli",))
    runner = backup.subprocess_runner
    try:
        plan, _read = backup_rotation.rotation_plan(cfg, runner=runner)
    except backup.BackupRefused as exc:
        # No remote, no destination or no rclone: refused by name, before the question.
        raise _engine_refusal(exc.refusal, exc.detail, library=str(cfg.library.root)) from exc
    if not plan.listed:
        raise _listing_failed(plan)
    offered = _offer(plan)
    option = ctx.gate.require(
        _gate(ctx.entry), plan=offered, context={"totals": offered["totals"]}
    )
    if option == "abort" or not plan.deleting:
        return ctx.envelope(data=offered, outcome=Outcome.NO_OP)
    # The remote read again: a snapshot the rule no longer deletes is kept even
    # though it was shown, and one it now deletes but was not shown is kept too.
    again, _read = backup_rotation.rotation_plan(cfg, runner=runner)
    shown = frozenset(item["snapshot"] for item in offered["items"])
    _purged, removed = backup_rotation.rotate(cfg, again, runner=runner, only=shown)
    gone = set(removed)
    items = [item for item in offered["items"] if item["snapshot"] in gone]
    totals = dict(offered["totals"])
    totals["deleted"] = len(items)
    warnings: tuple[dict[str, str], ...] = ()
    if len(items) < len(shown):
        warnings = ({
            "code": UNREMOVED,
            "message": (
                f"{len(shown) - len(items)} snapshot(s) shown were not deleted: the remote "
                f"could not be listed again, a purge failed, or the rule no longer deletes "
                f"them. They are kept; run crate backup prune again"
            ),
        },)
    return ctx.envelope(
        data={"digest": offered["digest"], "items": items, "totals": totals, "chunk": None},
        warnings=warnings,
    )


__all__ = ["CONFIRM", "UNREMOVED", "build", "prune_snapshots"]
