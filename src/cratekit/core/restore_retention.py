"""Which stored captures to keep, and the prune that deletes the rest (R30).

Part of :mod:`cratekit.core.restore`, which re-exports every name its callers read; read
them there. It ranks infrastructure, below the rest of the restore, since the session gate
calls :func:`prune_after_write` when a guarded write closes clean (U1101), so it reads its
own ``os`` and ``shutil`` and logs as the restore does, and imports nothing write ranked.
"""

from __future__ import annotations

import logging
import os
import shutil
from collections.abc import Collection, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable

from cratekit.core import (
    config,
    preflight,
    rb_writer,
    reconcile,
    session,
    snapshot,
)
from cratekit.core.cause import CratekitError, refuse
from cratekit.core.exit_codes import Remedy

#: The restore's own logger, so a prune reads in the log beside the restore it serves.
logger = logging.getLogger("cratekit.core.restore")

#: How many captures survive on count alone.
DEFAULT_KEEP = 5

#: How old a capture may be before count stops protecting it.
DEFAULT_MAX_AGE = timedelta(days=30)

#: How many attempts' worth of staged companion files survive. Shares only the
#: default with :data:`DEFAULT_KEEP`: the prune runs at RELEASE with no policy in
#: scope, so a retention argument must not decide how much log a restore discards.
#: ``tests/test_restore.py`` pins both with literal values.
KEEP_STAGED_ATTEMPTS = DEFAULT_KEEP

#: The automatic prune touches only captures made on or after this moment (U1101): a
#: store of hundreds made before the prune existed is a gated step a person sees, the
#: restore's own prune verb, never a silent deletion after the next write.
AUTOMATIC_PRUNE_FLOOR = datetime(2026, 12, 11, tzinfo=timezone.utc)


@dataclass(frozen=True, slots=True)
class RetentionPolicy:
    """Three bounds, and a capture survives only if it clears all of them.

    Count, age and bytes each catch what the others miss. ``max_bytes`` defaults
    to None because the right number depends on the volume.
    """

    keep: int = DEFAULT_KEEP
    max_age: timedelta | None = DEFAULT_MAX_AGE
    max_bytes: int | None = None


@dataclass(frozen=True, slots=True)
class SessionHold:
    """What one OPEN session needs from the store as its undo (U1109).

    ``recorded`` is the capture its own record names, the only one ``restore run``
    reads for it, or None when its write took no capture and so needs none.
    """

    session_id: str
    state: str
    recorded: Path | None
    #: Open, no capture, and a proven import whose placement waits for a cutover.
    awaiting_placement: bool = False
    #: When it began, as its record spells it.
    started: str = ""


@dataclass(frozen=True, slots=True)
class AutomaticPrune:
    """What the prune after a write deleted, and why it stopped if it did (U1236)."""

    removed: tuple[Path, ...] = ()
    refused: str | None = None


@dataclass(frozen=True, slots=True)
class RecordedPrune:
    """An automatic prune as the session it followed recorded it (U1236)."""

    at: str
    refused: str | None = None


@dataclass(frozen=True, slots=True)
class OpenHolds:
    """Every open session's hold, and every session record that could not be read.

    A record not read holds what nobody can say, so a prune that keeps only what
    the holds name refuses while ``unread`` is not empty.
    """

    holds: tuple[SessionHold, ...] = ()
    unread: tuple[Path, ...] = ()
    #: The last automatic prune any readable record names, or None when none does.
    last_prune: RecordedPrune | None = None
    #: The last two parts of every snapshot path a readable record names, ended or open.
    recorded_names: frozenset[str] = frozenset()

    @property
    def holding_none(self) -> tuple[SessionHold, ...]:
        return tuple(hold for hold in self.holds if hold.recorded is None)


def open_session_holds(cfg: config.Config) -> OpenHolds:
    """Read the session log once: each open session's capture, and what was not read.

    A log that cannot be listed is returned as unread, the log directory itself, never
    as a log holding no open session (R-1255).
    """
    parsed, unread = session.scan_log(cfg)
    holds = tuple(
        SessionHold(
            session_id=record.session_id,
            state=str(record.state),
            recorded=Path(record.snapshot_path) if record.snapshot_path else None,
            awaiting_placement=session.owes_only_deferred_routing(record),
            started=record.started,
        )
        for record in parsed
        if not record.terminal
    )
    recorded = [Path(r.snapshot_path) for r in parsed if isinstance(r.snapshot_path, str)]
    return OpenHolds(
        holds=holds,
        unread=tuple(unread),
        last_prune=_last_prune(parsed),
        recorded_names=frozenset(
            name for path in recorded for name in (path.name, path.parent.name)
        ),
    )


def _last_prune(parsed: Sequence[session.SessionRecord]) -> RecordedPrune | None:
    """The newest automatic prune the records name, refused or not."""
    kept = [record.detail.get(session.AUTOMATIC_PRUNE_KEY) for record in parsed]
    named = [
        RecordedPrune(at=str(entry["at"]), refused=entry.get("refused"))
        for entry in kept
        if isinstance(entry, dict) and entry.get("at")
    ]
    return max(named, key=lambda entry: entry.at, default=None)


def _held_by(directory: Path, holds: Sequence[SessionHold]) -> tuple[str, ...]:
    """The open sessions whose recorded capture is this directory or a file directly in it.

    A superset of :func:`cratekit.core.restore.capture_root_of`, the reading
    ``restore run`` gives the same value, so no spelling of a record frees its capture.
    The directory's own name is enough (U1236): a library mounted at another path
    records every capture under the old one.
    """
    held: list[str] = []
    for hold in holds:
        if hold.recorded is None:
            continue
        if directory.name in (hold.recorded.name, hold.recorded.parent.name):
            held.append(hold.session_id)
            continue
        try:
            here, named = directory.resolve(), hold.recorded.resolve()
        except (OSError, RuntimeError, ValueError):
            continue
        if here in (named, named.parent):
            held.append(hold.session_id)
    return tuple(held)


def _made(entry: StoredCapture) -> float:
    """When a capture was made: its own name's stamp, unless its directory's time is earlier.

    Anything written into the directory since moves its time on, and never the stamp.
    """
    try:
        stamp = datetime.strptime(entry.root.name[:18], "%Y-%m-%dT%H%M%SZ")
    except ValueError:
        return entry.modified
    return min(entry.modified, stamp.replace(tzinfo=timezone.utc).timestamp())


def _restorable(entry: StoredCapture) -> bool:
    """Whether this capture verified and its files are there, as a restore asks of it. What
    a failed or a killed write leaves is neither."""
    try:
        capture = snapshot.read_manifest(entry.root)
        snapshot.assert_verified(capture)
        snapshot.assert_sources_present(capture)
    except (AttributeError, CratekitError, OSError, KeyError, TypeError, ValueError):
        return False
    return True


def ways_back(
    decided: RetentionPlan, read: OpenHolds
) -> tuple[dict[Path, tuple[str, ...]], dict[Path, tuple[str, ...]]]:
    """What puts the database back to before each open session holding no good capture here.

    The newest capture made before it began that a session names and that is good, and every
    newer one passed over on the way to it, since a capture not known to be good is kept
    and never counted (R-2630): the good ones first, the passed over second, apart because
    no restore could be run from those. Each maps to its sessions. The prune after
    a write keeps them, and the gated prune offers them to a person. A start that cannot
    be read refuses, since then no capture is known to precede it.
    """
    stored = (*decided.keeping, *decided.deleting)
    good: dict[Path, tuple[str, ...]] = {}
    passed: dict[Path, tuple[str, ...]] = {}
    for hold in read.holds:
        if any(hold.session_id in entry.held_by and _restorable(entry) for entry in stored):
            continue
        try:
            began = datetime.fromisoformat(hold.started)
        except ValueError as exc:
            raise refuse(
                "internal-error",
                f"open session {hold.session_id} does not say when it began "
                f"({hold.started!r}), so which snapshot came before it is unknown",
                remedy=Remedy.REPORT_DEFECT,
                detail={"session_id": hold.session_id, "started": hold.started},
            ) from exc
        if began.tzinfo is None:
            began = began.replace(tzinfo=timezone.utc)
        before = [entry for entry in stored if _made(entry) <= began.timestamp()]
        for entry in sorted(before, key=_made, reverse=True):
            usable = entry.root.name in read.recorded_names and _restorable(entry)
            kept = good if usable else passed
            kept[entry.root] = (*kept.get(entry.root, ()), hold.session_id)
            if usable:
                break
    return good, passed


@dataclass(frozen=True, slots=True)
class StoredCapture:
    """One capture directory on disk, with what retention needs to judge it.

    Not ``Capture``, which ``snapshot.Capture`` already names.
    """

    root: Path
    modified: float
    size: int
    protected: bool
    #: The open sessions whose undo this capture is (U1109).
    held_by: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class RetentionPlan:
    """What retention would delete, what it would keep, and why."""

    root: Path
    policy: RetentionPolicy
    keeping: tuple[StoredCapture, ...] = ()
    deleting: tuple[StoredCapture, ...] = ()
    total_bytes: int = 0
    shares_the_database_volume: bool = False
    #: The protected-capture provider raised, so every capture was kept as
    #: protected and an empty ``deleting`` says nothing about the policy (U1101).
    protection_unread: bool = False
    #: Captures an open session holds that the rule would otherwise delete (U1109).
    held_back: tuple[StoredCapture, ...] = ()

    @property
    def reclaimed_bytes(self) -> int:
        return sum(entry.size for entry in self.deleting)


def _directory_size(root: Path) -> int:
    total = 0
    for current, _directories, files in os.walk(root):
        here = Path(current)
        for name in files:
            try:
                total += (here / name).stat().st_size
            except OSError:
                continue
    return total


def shares_the_database_volume(cfg: config.Config, *, root: Path | None = None) -> bool:
    """Whether the capture store sits on the same filesystem as the database.

    R30 asks that it does not; the default layout answers True. Reported rather
    than refused, since refusing would break the recommended layout. Compared on
    the filesystem identifier, since bind mounts and symlinks fool prefixes.
    Computed but rendered nowhere yet, recorded under
    :data:`RESIDUAL_CAPTURE_VOLUME_UNREPORTED`.
    """
    store = root if root is not None else snapshot.store_root(cfg)
    database = config.state_path(snapshot.DATABASE_KEY, cfg)
    left = preflight.device_of(store)
    right = preflight.device_of(database)
    return left is not None and left == right


def retention_plan(
    cfg: config.Config,
    *,
    policy: RetentionPolicy | None = None,
    root: Path | str | None = None,
    protected_provider: Callable[[], set[Path]] | None = None,
    now: datetime | None = None,
    holds: Sequence[SessionHold] = (),
) -> RetentionPlan:
    """Decide what retention would delete. Reads only.

    A capture an OPEN session references is spared whatever else holds (R30),
    using the guarded writer's own provider, and so is one ``holds`` names, marked
    with the sessions holding it (U1109). A provider that raises deletes
    nothing, since a kept capture costs only disk.
    """
    rules = policy or RetentionPolicy()
    store = Path(root) if root is not None else snapshot.store_root(cfg)
    moment = now or datetime.now(timezone.utc)
    plan_shares = shares_the_database_volume(cfg, root=store)
    if not store.is_dir():
        return RetentionPlan(
            root=store, policy=rules, shares_the_database_volume=plan_shares
        )

    provider = protected_provider
    if provider is None:
        provider = lambda: rb_writer.default_protected_snapshot_paths(cfg)  # noqa: E731
    try:
        spared = provider()
    except Exception as exc:  # noqa: BLE001 - see the docstring
        logger.warning(
            "the protected-capture provider failed, so every capture is kept: %s", exc
        )
        spared = None

    found: list[StoredCapture] = []
    for directory in sorted(store.iterdir()):
        if not directory.is_dir():
            continue
        database = rb_writer.snapshot_database_in(directory)
        if database is None:
            continue
        try:
            modified = directory.stat().st_mtime
        except OSError:
            continue
        held_by = _held_by(directory, holds)
        found.append(
            StoredCapture(
                root=directory,
                modified=modified,
                size=_directory_size(directory),
                protected=spared is None
                or bool(held_by)
                or _is_protected(directory, database, spared),
                held_by=held_by,
            )
        )
    found.sort(key=lambda entry: entry.modified, reverse=True)

    cutoff = (moment - rules.max_age).timestamp() if rules.max_age is not None else None
    keeping: list[StoredCapture] = []
    candidates: list[StoredCapture] = []
    held_back: list[StoredCapture] = []
    for position, entry in enumerate(found):
        counted = position < max(rules.keep, 0)
        if entry.held_by and not counted and cutoff is not None and entry.modified < cutoff:
            held_back.append(entry)
        if entry.protected or counted:
            keeping.append(entry)
        else:
            candidates.append(entry)

    deleting: list[StoredCapture] = []
    if cutoff is not None:
        for entry in list(candidates):
            if entry.modified < cutoff:
                candidates.remove(entry)
                deleting.append(entry)
    if rules.max_bytes is not None:
        # Oldest first, the least useful capture going first.
        for entry in sorted(candidates, key=lambda e: e.modified):
            held = sum(e.size for e in keeping) + sum(e.size for e in candidates)
            if held <= rules.max_bytes:
                break
            candidates.remove(entry)
            deleting.append(entry)
    keeping.extend(candidates)
    keeping.sort(key=lambda entry: entry.modified, reverse=True)
    deleting.sort(key=lambda entry: entry.modified, reverse=True)
    return RetentionPlan(
        root=store,
        policy=rules,
        keeping=tuple(keeping),
        deleting=tuple(deleting),
        total_bytes=sum(entry.size for entry in found),
        shares_the_database_volume=plan_shares,
        protection_unread=spared is None,
        held_back=tuple(held_back),
    )


def _is_protected(directory: Path, database: Path, spared: set[Path]) -> bool:
    """Whether either spelling of this capture appears in the protected set."""
    for candidate in (directory, database):
        try:
            if candidate.resolve() in spared:
                return True
        except (OSError, ValueError):
            continue
    return False


def prune(
    cfg: config.Config,
    *,
    policy: RetentionPolicy | None = None,
    owning: session.SessionRecord | None = None,
    root: Path | str | None = None,
    protected_provider: Callable[[], set[Path]] | None = None,
    now: datetime | None = None,
    made_since: datetime | None = None,
    only: Collection[Path] | None = None,
    hold_open_sessions: bool = False,
    unattended: bool = False,
) -> tuple[Path, ...]:
    """Delete what :func:`retention_plan` decided, and refuse before a commit.

    A non-terminal ``owning`` session refuses, so pruning never precedes the commit
    its snapshot protects. ``owning=None`` widens the check to every session in
    the log. An unreconciled restore refuses too, since its latch, not a session,
    is what names the capture it restores from. What is deleted is the plan a caller could have been shown, narrowed
    to captures made on or after ``made_since`` and to those in ``only`` (U1101):
    a capture the plan no longer names is kept even when ``only`` names it.

    ``hold_open_sessions`` is the gated prune's (U1109): instead of refusing while any
    session is open, it reads each open session's hold itself and keeps the capture
    that session's undo reads, refusing only when a session record cannot be read.
    The caller holds the session lock, so no session opens while it deletes.

    ``unattended`` is the prune after a write (U1236), which nobody answers: it reads the
    holds the same way, keeps besides each one's way back (:func:`ways_back`), and refuses
    when the protected captures could not be read rather than reporting a clean prune.
    """
    if owning is not None and not owning.terminal:
        raise refuse(
            "internal-error",
            f"session {owning.session_id} is {str(owning.state)!r} and has not "
            f"committed, so pruning now would delete recovery points the run "
            f"still behind them may need",
            remedy=Remedy.REPORT_DEFECT,
            detail={"session_id": owning.session_id, "state": str(owning.state)},
        )
    read = OpenHolds()
    if owning is None and (hold_open_sessions or unattended):
        read = open_session_holds(cfg)
        if read.unread:
            raise refuse(
                "internal-error",
                f"{session.unread_clause(read.unread, cfg)}, so which capture an open "
                f"session needs as its undo is unknown and nothing is pruned",
                remedy=Remedy.REPORT_DEFECT,
                detail={"unread": [str(path) for path in read.unread[:20]]},
            )
    elif owning is None:
        open_runs = [entry for entry in session.records(cfg) if not entry.terminal]
        if open_runs:
            raise refuse(
                "internal-error",
                "pruning was asked for with no session named, and "
                + (
                    f"{len(open_runs)} session has not reached a terminal state"
                    if len(open_runs) == 1
                    else f"{len(open_runs)} sessions have not reached a terminal state"
                )
                + ": "
                + ", ".join(entry.session_id for entry in open_runs[:20])
                + ". Pruning now would delete recovery points a run still behind "
                "them may need",
                remedy=Remedy.REPORT_DEFECT,
                detail={"open_sessions": [entry.session_id for entry in open_runs[:20]]},
            )
    # A RESTORE NOT SEEN TO FINISH NAMES THE CAPTURE IT IS RESTORING FROM in its
    # latch, which outlives its abandoned session, so nothing is pruned until it is
    # reconciled (U1101, review round one): the latch's own refusal says how.
    reconcile.assert_converged(cfg)
    decided = retention_plan(
        cfg,
        policy=policy,
        root=root,
        protected_provider=protected_provider,
        now=now,
        holds=read.holds,
    )
    if unattended and decided.protection_unread:
        raise refuse(
            "internal-error",
            "which snapshots an open session references could not be read, so nothing is pruned",
            remedy=Remedy.REPORT_DEFECT,
        )
    good, passed = ways_back(decided, read) if unattended else ({}, {})
    floor = made_since.timestamp() if made_since is not None else None
    allowed = frozenset(only) if only is not None else None
    removed: list[Path] = []
    for entry in decided.deleting:
        if floor is not None and entry.modified < floor:
            continue
        if allowed is not None and entry.root not in allowed:
            continue
        if entry.root in good or entry.root in passed:
            continue
        shutil.rmtree(entry.root, ignore_errors=False)
        removed.append(entry.root)
        logger.info("pruned capture %s", entry.root.name)
    return tuple(removed)


def prune_after_write(
    cfg: config.Config, *, floor: datetime | None = None, now: datetime | None = None
) -> AutomaticPrune:
    """The prune a guarded write runs once its session closes clean (U1101). Never raises.

    Only captures made on or after ``floor`` (:data:`AUTOMATIC_PRUNE_FLOOR`) are
    deleted; older ones are the prune verb's, at its gate. A session still open keeps
    what it could need and no longer stops the rest (U1236). A refusal or a failure
    logs, is returned for the write's own record, and deletes nothing more, since a kept
    capture costs only disk and the write it follows has already committed. The caller
    holds the session lock.
    """
    try:
        return AutomaticPrune(
            removed=prune(
                cfg,
                now=now,
                made_since=floor if floor is not None else AUTOMATIC_PRUNE_FLOOR,
                unattended=True,
            )
        )
    except Exception as exc:  # noqa: BLE001 - see the docstring
        logger.warning(
            "the snapshot store was not pruned after this write, and every snapshot "
            "it had not yet deleted is kept: %s",
            exc,
        )
        return AutomaticPrune(refused=str(exc) or type(exc).__name__)
