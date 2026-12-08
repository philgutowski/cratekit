"""The backup acknowledgment a destructive session requires, recorded and consulted (R34).

Part of :mod:`cratekit.core.session`, which re-exports every name its callers read; read them there. A
name of the session outside this file, and every seam a test patches, is read through
``session`` at call time so a patch on the session bites here too (U300).
"""

from __future__ import annotations

import json
import logging
import os
import re
import socket
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import MappingProxyType
from typing import Any, Callable, Mapping, Sequence

from cratekit.core import backup_facts, config, preflight
from cratekit.core.cause import (
    CratekitError,
    Scope,
    permission_denied,
    refuse,
)
from cratekit.core.exit_codes import Remedy
from cratekit.core.session_call_time import session as _session

#: The session logger, so a record reads as it did before the split.
logger = logging.getLogger("cratekit.core.session")


def _defect(message: str, **refusal: Any) -> CratekitError:
    """An ``internal-error`` refusal, whose remedy is to report the defect."""
    return refuse("internal-error", message, remedy=Remedy.REPORT_DEFECT, **refusal)


#: The library-scoped state entry this acknowledgment is written to.
ACK_KEY = "backup_ack"

#: Bumped only when the record's shape changes incompatibly.
ACK_SCHEMA_VERSION = 1

#: How long one acknowledgment answers for, bounded since an unbounded one is a
#: permanent affirmative (R34).
DEFAULT_ACK_VALIDITY = timedelta(hours=12)

#: The actor a session records its answer to the acknowledgment's gate under (U138).
SESSION_ACTOR = "session"

#: The actor the menu bar app records its answers under (U962). It mints by the
#: session's ages rule and never by the terminal rule, which checks no age.
APP_ACTOR = "app"

#: The answers :func:`record_acknowledgment` judges by the backup ages rather
#: than by a terminal (U138, U962): every other actor takes the terminal rule.
AGES_ACTORS: tuple[str, ...] = (SESSION_ACTOR, APP_ACTOR)

#: What a paired phone's id begins with, as ``swipe.phones`` makes one (U1010).
PHONE_ACTOR_PREFIX = "phone-"

#: A paired phone answers the swipe apply gate as its own id (U1010): the prefix
#: and twelve hex digits, nothing else, so a tap is told from a session or the app.
_PHONE_ACTOR = re.compile(PHONE_ACTOR_PREFIX + r"[0-9a-f]{12}")


def is_phone_actor(actor: object) -> bool:
    """Whether ``actor`` is a paired phone's id, the actor its Approve records (U1010)."""
    return isinstance(actor, str) and _PHONE_ACTOR.fullmatch(actor) is not None


def by_ages(actor: object) -> bool:
    """Whether ``actor`` mints by the backup ages rule: the session, the app (U962) or a
    paired phone (U1010). Every other actor takes the terminal rule, which checks no age."""
    return actor in AGES_ACTORS or is_phone_actor(actor)

#: The oldest any backup portion may be for a session to mint (U138).
SESSION_MAX_BACKUP_AGE = timedelta(days=5)

#: Which rule minted an acknowledgment; an older record reads as the terminal rule.
RULE_TERMINAL = "terminal"
RULE_SESSION_AGES = "session-ages"


@dataclass(frozen=True, slots=True)
class ShownAge:
    """One backup portion's age AS IT WAS SHOWN when the person answered,
    recorded rather than recomputed (KTD18)."""

    portion: str
    state: str
    age_seconds: float | None = None
    completed_at: str | None = None

    def to_json(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_json(cls, data: Mapping[str, Any]) -> ShownAge:
        return cls(
            portion=str(data["portion"]),
            state=str(data["state"]),
            age_seconds=data.get("age_seconds"),
            completed_at=data.get("completed_at"),
        )


@dataclass(frozen=True, slots=True)
class Acknowledgment:
    """One recorded acknowledgment, with the actor and the window it answers for."""

    actor: str
    recorded_at: datetime
    expires_at: datetime
    shown: tuple[ShownAge, ...] = ()
    #: The rule that minted it, :data:`RULE_TERMINAL` or :data:`RULE_SESSION_AGES`.
    rule: str = RULE_TERMINAL
    #: The actor the run record holds for the gate's answer, or None. Never
    #: :attr:`actor`, which is derived.
    decided_by: str | None = None

    def valid_at(self, moment: datetime) -> bool:
        return moment < self.expires_at

    def to_json(self) -> dict[str, Any]:
        # No version bump for the two U138 keys, so older builds still read it.
        return {
            "schema_version": ACK_SCHEMA_VERSION,
            "actor": self.actor,
            "recorded_at": self.recorded_at.isoformat(),
            "expires_at": self.expires_at.isoformat(),
            "shown": [entry.to_json() for entry in self.shown],
            "rule": self.rule,
            "decided_by": self.decided_by,
        }

    @classmethod
    def from_json(cls, data: Mapping[str, Any]) -> Acknowledgment:
        version = data.get("schema_version")
        if version != ACK_SCHEMA_VERSION:
            raise _defect(
                f"the backup acknowledgment declares schema {version!r} and this "
                f"build understands {ACK_SCHEMA_VERSION}",
                detail={"schema_version": version},
            )
        return cls(
            actor=str(data["actor"]),
            recorded_at=datetime.fromisoformat(str(data["recorded_at"])),
            expires_at=datetime.fromisoformat(str(data["expires_at"])),
            shown=tuple(ShownAge.from_json(entry) for entry in (data.get("shown") or ())),
            rule=str(data.get("rule") or RULE_TERMINAL),
            decided_by=(
                str(data["decided_by"]) if data.get("decided_by") is not None else None
            ),
        )


def has_controlling_terminal() -> bool:
    """Whether this invocation has a terminal a person could be sitting at.

    The one test lives in ``core.terminal``, which the keychain's unattended
    read asks too (U1013); imported on use, so no start loads it early.
    """
    from cratekit.core.terminal import has_controlling_terminal as probe  # noqa: PLC0415

    return probe()


def derive_actor() -> str:
    """Who this invocation is, derived from the invocation and never supplied (R34),
    or an agent could name itself into the audit trail.

    Reads ``pwd`` directly, since the convenience wrapper's module offers a
    password prompt the static guard forbids.
    """
    account = os.environ.get("USER") or os.environ.get("USERNAME") or _session().UNKNOWN_IDENTITY
    try:
        import pwd

        account = pwd.getpwuid(os.getuid()).pw_name
    except Exception as exc:  # noqa: BLE001 - no account database on this platform
        logger.debug("falling back to the environment for the account name: %s", exc)
    return f"{account}@{socket.gethostname()}"


def ack_path(cfg: config.Config) -> Path:
    """Where the acknowledgment lives, resolved through the state inventory."""
    return config.state_path(ACK_KEY, cfg)


#: The refusal each mount verdict but ``OK`` raises when a rule refuses it, total
#: over the rest of the enum (R-2096). A volume that answered and is not this
#: library's at the root is a mismatch; every other refusal is a root that is
#: not there, or a folder left where a volume mounts. The two identity rows
#: refuse here only for those two, so they read as unmounted, where the
#: destructive gate refuses them whatever the root and calls them a mismatch.
#: ``OK`` is refused by neither rule.
_REFUSED_AS: Mapping[preflight.MountState, str] = MappingProxyType(
    {
        preflight.MountState.NOT_MOUNTED: "library-volume-unmounted",
        preflight.MountState.LIBRARY_PATH_MISSING: "library-volume-unmounted",
        preflight.MountState.MOUNTED_ELSEWHERE: "library-volume-mismatch",
        preflight.MountState.FOREIGN_VOLUME: "library-volume-mismatch",
        preflight.MountState.IDENTITY_UNAVAILABLE: "library-volume-unmounted",
        preflight.MountState.IDENTITY_NOT_RECORDED: "library-volume-unmounted",
    }
)


def _what_was_found(status: preflight.MountStatus, *, left_behind: bool) -> str:
    """What the mount rule observed, said as a fact, for the refusal's first clause.

    ``left_behind`` is the write rule's refusal: the root is there, a folder in
    a mount slot that holds no volume, on the disk the mount folders live on.
    """
    root, state = status.configured_root, status.state
    if left_behind:
        return (
            f"{root} is a folder where a volume mounts, with no volume mounted there "
            f"and on the system's own disk, which is what an ejected volume leaves behind"
        )
    if state is preflight.MountState.LIBRARY_PATH_MISSING:
        return f"the library volume is mounted, and {root} is not a folder on it"
    if state is preflight.MountState.MOUNTED_ELSEWHERE:
        return f"the library volume is mounted at {status.found_at}, not at the configured {root}"
    if state is preflight.MountState.FOREIGN_VOLUME:
        return (
            f"another volume is at {root}, whose identity is {status.observed_identity} "
            f"where the library's is {status.recorded_identity}"
        )
    if state is preflight.MountState.IDENTITY_NOT_RECORDED:
        return f"nothing is at {root}, and no volume identity is recorded for this library"
    if state is preflight.MountState.IDENTITY_UNAVAILABLE:
        return f"nothing is at {root}, and no volume identity could be read to say where the volume is"
    return f"the library volume is not mounted, and nothing is at {root}"


def _on_a_volume_in_the_mount_folders(root: Path) -> bool:
    """Whether the filesystem ``root`` sits on is mounted at or inside a folder
    where this platform mounts volumes, from preflight's own two answers.

    The write rule refuses a root in a mount slot that holds no volume, which
    is a folder an ejected volume left behind only when it sits on the disk
    the mount folders live on. A volume mounted at the folder itself, deeper
    than a slot, or at a depth the table does not declare also leaves the slot
    empty while holding the library, so the refusal stands only when the root's
    filesystem is mounted above every mount folder.
    """
    mount = preflight.containing_mount(root)
    return any(
        mount == folder or folder in mount.parents
        for folder, _depth in preflight.volume_mount_locations()
    )


def assert_backup_record_reachable(
    cfg: config.Config,
    *,
    identity_provider: preflight.IdentityProvider | None = None,
    mount_enumerator: preflight.MountEnumerator | None = None,
) -> preflight.MountStatus:
    """Refuse unless ``core.preflight`` lets this run read and write library state (R-2096).

    The backup record and the acknowledgment both live on the library volume,
    where a missing file and a missing volume look the same. Off an ejected
    volume the ages would read as never recorded, and the write would recreate
    the root's state folder where the volume mounts. Both of the module's rules
    are asked, with no probe of its own, the read rule doctor's backup rows ask,
    then the write rule setup asks, which alone refuses a folder an ejected
    volume left in its mount slot. The write rule's refusal stands only on the
    disk the mount folders live on (:func:`_on_a_volume_in_the_mount_folders`),
    since a slot is also empty with the volume mounted beside it. Asked by
    every rule before an age is read and before anything is written. The two
    seams are the platform's, as :func:`assert_volume_identity` takes them, for
    a test that records a volume no disk here carries. A root that could not be
    examined refuses, as the record unreadable over a permission, as it did
    before the gate, and as the volume over anything else, a mount whose
    filesystem has gone among them.
    """
    root = cfg.library.root
    try:
        status = preflight.resolve_mount_state(
            root,
            cfg.library.volume_id,
            identity_provider=identity_provider,
            mount_enumerator=mount_enumerator,
        )
        readable = preflight.library_state_is_readable(status)
        if readable and (
            preflight.library_state_may_be_written(status)
            or _on_a_volume_in_the_mount_folders(root)
        ):
            return status
    except OSError as exc:
        examined = f"{root} could not be examined ({exc}), so which volume it sits on was not established"
        if permission_denied(exc) is not None:
            raise refuse(
                "backup-facts-unreadable",
                f"{examined}. This account cannot open it or a directory on the way "
                f"to it, so no backup age was read and nothing was recorded",
                remedy=Remedy.GRANT_PATH_ACCESS,
                scope=Scope.RUN,
                detail={"library": str(root), "errno": exc.errno},
            ) from exc
        raise refuse(
            "library-volume-unmounted",
            f"{examined}, no backup age was read and nothing was recorded. A volume "
            f"that went away without being ejected fails this way",
            remedy=Remedy.MOUNT_LIBRARY_VOLUME,
            scope=Scope.RUN,
            detail={"library": str(root), "errno": exc.errno},
        ) from exc
    raise refuse(
        _REFUSED_AS[status.state],
        f"{_what_was_found(status, left_behind=readable)}, so no backup age was "
        f"read and nothing was recorded. The backup record and this acknowledgment "
        f"live on the library volume, and off it a missing record says nothing "
        f"about when the last backup ran",
        remedy=Remedy.MOUNT_LIBRARY_VOLUME,
        scope=Scope.RUN,
        detail={
            "library": str(root),
            "state": status.state.value,
            "refused_by": "write" if readable else "read",
            "recorded_identity": status.recorded_identity,
            "observed_identity": status.observed_identity,
            "found_at": str(status.found_at) if status.found_at is not None else None,
        },
    )


def _shown_ages(cfg: config.Config, now: datetime) -> tuple[ShownAge, ...]:
    """The backup ages, read from the FACT file, since the backup module is opt-in.

    An unreadable fact file refuses rather than showing nothing, which would read
    as a library with no portions; an absent one mints normally, read only once
    :func:`assert_backup_record_reachable` has let this run believe the volume
    (R-2096). The remedy travels from ``read_facts``, so a permission is not
    reported as corruption.
    """
    try:
        reported = backup_facts.ages(cfg, now=now)
    except backup_facts.BackupFactsUnreadable as exc:
        raise refuse(
            "backup-facts-unreadable",
            f"the backup ages this acknowledgment has to show cannot be read: "
            f"{exc}. Recording an acknowledgment now would say a person was shown "
            f"a clean sheet they were never shown",
            remedy=Remedy(str(exc.remedy)),
            scope=Scope.RUN,
            detail={"path": str(exc.path), "library": str(cfg.library.root)},
        ) from exc
    return tuple(
        ShownAge(
            portion=str(entry.portion),
            state=str(entry.state),
            age_seconds=entry.age.total_seconds() if entry.age is not None else None,
            completed_at=(
                entry.completed_at.isoformat() if entry.completed_at is not None else None
            ),
        )
        for entry in reported
    )


def _too_old_for_a_session(shown: Sequence[ShownAge]) -> list[str]:
    """Each portion a session may not mint over, with why, in the order shown.

    An unknown age counts against the session, since could not tell is never
    fresh enough.
    """
    limit = SESSION_MAX_BACKUP_AGE.total_seconds()
    named = []
    for entry in shown:
        if entry.state != backup_facts.AgeState.KNOWN or entry.age_seconds is None:
            named.append(f"the {entry.portion} portion's age is not known ({entry.state})")
        elif entry.age_seconds >= limit:
            named.append(
                f"the {entry.portion} portion is {entry.age_seconds / 86400:.1f} days old"
            )
    return named


def stale_portions(cfg: config.Config, now: datetime) -> list[str]:
    """Each backup portion the ages rule refuses to mint over, with why; empty when
    every portion is under :data:`SESSION_MAX_BACKUP_AGE` (U1080).

    Read only, by the two functions :func:`record_acknowledgment`'s ages rule
    judges with, so a status read and a run never disagree about the rule. An
    unreadable fact file raises its ``backup-facts-unreadable`` refusal. Ask
    :func:`assert_backup_record_reachable` first, as every rule does.
    """
    return _too_old_for_a_session(_shown_ages(cfg, now))


def record_acknowledgment(
    cfg: config.Config,
    *,
    now: datetime | None = None,
    validity: timedelta = DEFAULT_ACK_VALIDITY,
    terminal: Callable[[], bool] | None = None,
    decided_by: str | None = None,
    identity_provider: preflight.IdentityProvider | None = None,
    mount_enumerator: preflight.MountEnumerator | None = None,
) -> Acknowledgment:
    """Mint the acknowledgment. A separate act from answering it, by a person.

    ``terminal``, ``identity_provider`` and ``mount_enumerator`` are test
    seams, not overrides. THERE IS NO ACTOR PARAMETER
    and no affirmative one, or the gate would be under the control of what it
    gates. ``decided_by`` is a rule selector (U138): an actor in
    :func:`by_ages`, the session, the app (U962) or a paired phone (U1010),
    swaps the terminal check for the rule that every portion reads under
    :data:`SESSION_MAX_BACKUP_AGE`, so none is ever given the terminal rule.
    Every rule first asks :func:`assert_backup_record_reachable`, so off a
    volume this run could not establish no age is read and nothing is written
    (R-2096).
    """

    moment = now or datetime.now(timezone.utc)
    # Through the session at call time, as every seam here is read (U300).
    _session().assert_backup_record_reachable(
        cfg, identity_provider=identity_provider, mount_enumerator=mount_enumerator
    )
    if by_ages(decided_by):
        shown = _shown_ages(cfg, moment)
        stale = _too_old_for_a_session(shown)
        if stale:
            who = {SESSION_ACTOR: "a session", APP_ACTOR: "the app"}.get(str(decided_by), "a phone")
            raise refuse(
                "backup-acknowledgment-backup-too-old",
                f"{who} mints the backup acknowledgment only while every backup "
                f"portion is under {SESSION_MAX_BACKUP_AGE.days} days old, and "
                f"{'; '.join(stale)}; run a backup first, or a person acknowledges "
                f"from a terminal",
                remedy=Remedy.RUN_BACKUP,
                scope=Scope.RUN,
                detail={
                    "library": str(cfg.library.root),
                    "portions": [entry.to_json() for entry in shown],
                    "max_age_days": SESSION_MAX_BACKUP_AGE.days,
                },
            )
        rule = RULE_SESSION_AGES
    else:
        probe = terminal or _session().has_controlling_terminal
        if not probe():
            raise refuse(
                "backup-acknowledgment-no-terminal",
                "this invocation has no controlling terminal, so there is nobody here "
                "to acknowledge that the database and the music files are backed up; "
                "the acknowledgment is recorded by a person and consulted by the run",
                remedy=Remedy.ACKNOWLEDGE_BACKUP,
                scope=Scope.RUN,
                detail={"library": str(cfg.library.root)},
            )
        shown = _shown_ages(cfg, moment)
        rule = RULE_TERMINAL
    acknowledgment = Acknowledgment(
        actor=_session().derive_actor(),
        recorded_at=moment,
        expires_at=moment + validity,
        shown=shown,
        rule=rule,
        decided_by=decided_by,
    )
    config.atomic_write_bytes(
        json.dumps(acknowledgment.to_json(), indent=2, sort_keys=True).encode("utf-8") + b"\n",
        ack_path(cfg),
    )
    return acknowledgment


def read_acknowledgment(cfg: config.Config) -> Acknowledgment | None:
    """The recorded acknowledgment, or None when this library has none.

    A file that exists and cannot be understood refuses, since reporting it as
    absent hides what is broken.
    """
    try:
        raw = ack_path(cfg).read_bytes()
    except FileNotFoundError:
        return None
    except OSError as exc:
        # A read that did not happen, which establishes nothing about presence.
        raise _defect(
            f"the backup acknowledgment could not be read, and whether it is "
            f"even there was not established: {exc}",
            detail={"path": str(ack_path(cfg))},
        ) from exc
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as exc:
        raise _defect(
            f"the backup acknowledgment is not readable as JSON: {exc}",
            detail={"path": str(ack_path(cfg))},
        ) from exc
    return Acknowledgment.from_json(data)


def assert_backup_acknowledged(
    cfg: config.Config, *, now: datetime | None = None
) -> Acknowledgment:
    """Consult the RECORD. Never an assertion made on this command line (R34).

    Absent and expired are one refusal, since the remedy is one act.
    """
    moment = now or datetime.now(timezone.utc)
    acknowledgment = read_acknowledgment(cfg)
    if acknowledgment is not None and acknowledgment.valid_at(moment):
        return acknowledgment
    recorded = acknowledgment.recorded_at.isoformat() if acknowledgment else None
    raise refuse(
        "backup-acknowledgment-missing",
        (
            "this destructive session has no backup acknowledgment within its "
            "validity window"
            + (f"; the last one was recorded at {recorded}" if recorded else "")
        ),
        remedy=Remedy.ACKNOWLEDGE_BACKUP,
        scope=Scope.SESSION,
        detail={
            "library": str(cfg.library.root),
            "recorded_at": recorded,
            "expired": acknowledgment is not None,
        },
    )
