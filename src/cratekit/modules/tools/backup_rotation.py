"""The remote's dated database snapshots, ranked by the retention rule and rotated (U1102).

Every database portion that copies writes one dated folder under
``backup.db_dest_root``, and the menu bar app backs the database up each time
rekordbox quits, so without a rule the remote grows by a snapshot a session. The
rule is U1101's, :class:`cratekit.core.restore.RetentionPolicy` with its numbers
unchanged: keep the newest five and every one under thirty days.

Only a snapshot whose one marker names this library's volume is ever deleted; an
unmarked one (taken before markers, or a copy that was stopped before its marker)
and another library's are kept and listed. After a database portion completes,
:func:`rotate_after_backup` deletes what the rule no longer keeps among snapshots
taken on or after :data:`ROTATION_FLOOR`, and never raises. Older ones are the
backlog, which ``crate backup prune`` shows and deletes at its gate. Nothing is
deleted over a listing that failed.

:mod:`cratekit.modules.tools.backup` imports this module last; import that one.
"""

from __future__ import annotations

from collections.abc import Collection
from dataclasses import dataclass
from datetime import datetime, timezone

from cratekit.core import config, restore, session
from cratekit.modules.tools.backup import (
    IDENTITY_MARKER_PREFIX,
    RCLONE_DIRECTORY_NOT_FOUND,
    Command,
    CommandResult,
    Runner,
    _rclone,
    _require_destinations,
    _said,
    _warning,
    is_snapshot_name,
    is_stamp,
    stamp_time,
)

#: The automatic rotation deletes only snapshots taken on or after this moment; the
#: snapshots already on the remote when it landed are the gated verb's.
ROTATION_FLOOR = datetime(2026, 12, 11, tzinfo=timezone.utc)

#: The labels of the rotation's two commands.
LIST_ROTATION = "list-snapshot-rotation"
PRUNE_SNAPSHOT = "prune-snapshot"

#: The warnings a rotation that could not finish leaves on a completed backup.
ROTATION_LISTING_FAILED = "snapshot-rotation-listing-failed"
ROTATION_PURGE_FAILED = "snapshot-rotation-purge-failed"
ROTATION_FAILED = "snapshot-rotation-failed"


@dataclass(frozen=True, slots=True)
class RemoteSnapshot:
    """One dated folder under the snapshot root and the identities its markers name."""

    stamp: str
    identities: tuple[str, ...]

    @property
    def taken(self) -> datetime | None:
        """When it was taken, read off a stamp this product writes, else None."""
        return stamp_time(self.stamp) if is_stamp(self.stamp) else None


@dataclass(frozen=True, slots=True)
class RotationPlan:
    """What the rule keeps and deletes, newest first, and what it never judges."""

    root: str
    policy: restore.RetentionPolicy
    #: False when the remote did not answer: then nothing is to be deleted.
    listed: bool
    keeping: tuple[RemoteSnapshot, ...] = ()
    deleting: tuple[RemoteSnapshot, ...] = ()
    #: No marker: taken before markers, or stopped before its marker. Kept.
    unmarked: tuple[RemoteSnapshot, ...] = ()
    #: Another library's, or more than one marker. Kept.
    others: tuple[RemoteSnapshot, ...] = ()
    #: What the failed listing said, when it failed.
    said: str = ""


def listing(cfg: config.Config, rclone: str | None = None) -> Command:
    """One listing of every dated folder and the markers directly inside each."""
    return Command(
        label=LIST_ROTATION,
        argv=(rclone or _rclone(), "lsf", f"{cfg.backup.db_dest_root}/", "-R", "--max-depth", "2"),
    )


def _read(stdout: str) -> dict[str, set[str]]:
    """Each snapshot folder listed, with the identities its markers name."""
    found: dict[str, set[str]] = {}
    for line in (raw.strip() for raw in stdout.splitlines()):
        head, _, rest = line.partition("/")
        if not is_snapshot_name(head):
            continue
        names = found.setdefault(head, set())
        if rest.startswith(IDENTITY_MARKER_PREFIX) and "/" not in rest:
            names.add(session.normalize_identity(rest[len(IDENTITY_MARKER_PREFIX):]))
    return found


def rotation_plan(
    cfg: config.Config, *, runner: Runner, now: datetime | None = None,
    policy: restore.RetentionPolicy | None = None, rclone: str | None = None,
) -> tuple[RotationPlan, tuple[Command, CommandResult]]:
    """Decide what the rule would delete, reading the remote once. Deletes nothing.

    Returns the plan and the listing as run. A library with no recorded volume owns
    no snapshot, so nothing is deleted for it.
    """
    _require_destinations(cfg)
    rules = policy or restore.RetentionPolicy()
    moment = now or datetime.now(timezone.utc)
    command = listing(cfg, rclone)
    result = runner(command)
    root = str(cfg.backup.db_dest_root or "")
    if result.returncode == RCLONE_DIRECTORY_NOT_FOUND:
        return RotationPlan(root=root, policy=rules, listed=True), (command, result)
    if result.returncode != 0:
        return (
            RotationPlan(root=root, policy=rules, listed=False, said=_said(result.stderr)[-400:]),
            (command, result),
        )
    wanted = cfg.library.volume_id
    expected = (session.normalize_identity(wanted) or None) if wanted is not None else None
    mine: list[RemoteSnapshot] = []
    unmarked: list[RemoteSnapshot] = []
    others: list[RemoteSnapshot] = []
    for stamp, names in sorted(_read(result.stdout).items(), reverse=True):
        entry = RemoteSnapshot(stamp=stamp, identities=tuple(sorted(names)))
        if not names:
            unmarked.append(entry)
        elif expected is not None and entry.identities == (expected,) and entry.taken is not None:
            mine.append(entry)
        else:
            others.append(entry)
    keeping: list[RemoteSnapshot] = []
    deleting: list[RemoteSnapshot] = []
    cutoff = moment - rules.max_age if rules.max_age is not None else None
    for position, entry in enumerate(mine):
        old = cutoff is not None and entry.taken is not None and entry.taken < cutoff
        if position < max(rules.keep, 0) or not old:
            keeping.append(entry)
        else:
            deleting.append(entry)
    plan = RotationPlan(
        root=root, policy=rules, listed=True, keeping=tuple(keeping),
        deleting=tuple(deleting), unmarked=tuple(unmarked), others=tuple(others),
    )
    return plan, (command, result)


def rotate(
    cfg: config.Config, plan: RotationPlan, *, runner: Runner,
    made_since: datetime | None = None, only: Collection[str] | None = None,
    rclone: str | None = None,
) -> tuple[list[tuple[Command, CommandResult]], tuple[str, ...]]:
    """Delete what ``plan`` deletes, narrowed to snapshots taken on or after
    ``made_since`` and to the stamps in ``only``. Returns every purge as run and
    the stamps whose purge exited zero."""
    ran: list[tuple[Command, CommandResult]] = []
    removed: list[str] = []
    if not plan.listed:
        return ran, ()
    program = rclone or _rclone()
    for entry in plan.deleting:
        taken = entry.taken
        if taken is None or not is_stamp(entry.stamp):
            continue
        if made_since is not None and taken < made_since:
            continue
        if only is not None and entry.stamp not in only:
            continue
        command = Command(
            label=PRUNE_SNAPSHOT, argv=(program, "purge", f"{plan.root}/{entry.stamp}")
        )
        try:
            result = runner(command)
        except OSError as exc:
            result = CommandResult(returncode=-1, stderr=str(exc))
        ran.append((command, result))
        if result.returncode == 0:
            removed.append(entry.stamp)
    return ran, tuple(removed)


def rotate_after_backup(
    cfg: config.Config, *, runner: Runner, now: datetime | None = None,
    floor: datetime | None = None,
) -> tuple[list[tuple[Command, CommandResult]], dict[str, str] | None]:
    """The rotation a completed database portion runs. Never raises.

    Deletes only snapshots taken on or after ``floor``, :data:`ROTATION_FLOOR` when
    None, read at call time. Returns every command as run
    and one warning when the rotation did not finish; the backup it follows has
    already completed, so a kept snapshot costs only remote space.
    """
    ran: list[tuple[Command, CommandResult]] = []
    try:
        plan, read = rotation_plan(cfg, runner=runner, now=now)
        ran.append(read)
        if not plan.listed:
            return ran, _warning(
                ROTATION_LISTING_FAILED,
                f"the dated database snapshots were not rotated: listing "
                f"{plan.root}/ failed ({plan.said or 'no message'}), so none was "
                f"deleted. The backup itself completed",
            )
        purged, removed = rotate(
            cfg, plan, runner=runner, made_since=floor if floor is not None else ROTATION_FLOOR
        )
        ran.extend(purged)
    except Exception as exc:  # noqa: BLE001 - see the docstring
        return ran, _warning(
            ROTATION_FAILED,
            f"the dated database snapshots were not rotated: {exc}. Every snapshot it "
            f"had not deleted is kept. The backup itself completed",
        )
    unremoved = len(purged) - len(removed)
    if unremoved:
        return ran, _warning(
            ROTATION_PURGE_FAILED,
            f"the dated database snapshot rotation did not finish: {unremoved} snapshot(s) "
            f"under {plan.root}/ could not be removed and are kept until a later backup "
            f"removes them. The backup itself completed",
        )
    return ran, None


__all__ = [
    "LIST_ROTATION", "PRUNE_SNAPSHOT", "ROTATION_FAILED", "ROTATION_FLOOR",
    "ROTATION_LISTING_FAILED", "ROTATION_PURGE_FAILED", "RemoteSnapshot", "RotationPlan",
    "listing", "rotate", "rotate_after_backup", "rotation_plan",
]
