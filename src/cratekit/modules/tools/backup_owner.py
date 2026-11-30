"""Whose a files backup destination is: the one rule, read by every caller (U977).

Two libraries can back up to one cloud drive only if each keeps to its own
mirror and archive root, so each carries a marker naming the library it belongs
to, by volume identity: the snapshot marker's file, ``library-volume.<id>``,
from :func:`backup.identity_marker`. It sits in the destination's top folder,
written as the first act of the first real backup there, before anything is
sent, so a first backup cut off part way is retried as this library's; the
mirror's exclude set keeps the sync from deleting it.

:func:`decide` is the rule, over one listing of the destination's top folder;
:func:`destinations` lists the mirror and the archive root once each and reads
the facts only when an unmarked destination holds files. The plan, and so the
run and its rehearsal, ``crate setup``, ``crate doctor`` and the restore of the
mirror read the verdict from here, so none holds a copy of the rule.

:mod:`cratekit.modules.tools.backup` re-exports every public name here and is
the module to import.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from cratekit.core import backup_facts, config, session
from cratekit.modules.tools.backup import (
    CLAIM_DESTINATION,
    IDENTITY_MARKER_PREFIX,
    LIST_DESTINATION,
    RCLONE_DIRECTORY_NOT_FOUND,
    BackupRefused,
    Command,
    CommandResult,
    Refusal,
    Runner,
    identity_marker,
)

#: The configuration keys of the two destinations a library must not share.
MIRROR_KEY = "backup.dest"
ARCHIVE_KEY = "backup.archive_root"
DESTINATION_KEYS = (MIRROR_KEY, ARCHIVE_KEY)
#: The files fact's summary key naming the archive root a completed backup
#: archived into, so an unmarked archive root is vouched for by its own record.
ARCHIVE_RECORDED = "archive_root"


class Verdict(StrEnum):
    """Whose one destination is, as its listing and the facts say."""

    #: Its markers name this library and no other.
    OURS = "ours"
    #: Empty or absent: the first backup to it claims it.
    CLAIMABLE = "claimable"
    #: Unmarked and holding files, and this library's files fact records a
    #: completed backup to it: the library that backs up there today.
    CLAIMED_BY_RECORD = "recorded"
    #: A marker names another library.
    FOREIGN = "foreign"
    #: Unmarked and holding files the facts do not account for.
    UNMARKED = "unmarked"
    #: The listing failed, so whose it is is unknown: an outage, never a pass.
    UNREADABLE = "unreadable"


#: The verdicts a backup to the destination may not proceed past.
REFUSED = frozenset({Verdict.FOREIGN, Verdict.UNMARKED, Verdict.UNREADABLE})
#: The verdicts under which a backup writes this library's marker first.
CLAIMING = frozenset({Verdict.CLAIMABLE, Verdict.CLAIMED_BY_RECORD})


@dataclass(frozen=True, slots=True)
class Ownership:
    """One destination's verdict, with what it was read from."""

    key: str
    location: str
    verdict: Verdict
    #: Every identity the destination's markers record, normalized and sorted.
    owners: tuple[str, ...] = ()
    #: The marker filename a backup writes before it sends, or None: nothing
    #: to claim, or this library has no identity a path can carry.
    claim: str | None = None
    detail: str = ""

    @property
    def refused(self) -> bool:
        return self.verdict in REFUSED


def listing(rclone: str, location: str) -> Command:
    """The one call that reads a destination: its top folder, files and folders."""
    return Command(label=LIST_DESTINATION, argv=(rclone, "lsf", f"{location}/"))


def _listed(runner: Runner, rclone: str, location: str) -> CommandResult:
    """One listing, an rclone that could not be started read as a failed one,
    never as an answer."""
    try:
        return runner(listing(rclone, location))
    except OSError as exc:
        return CommandResult(returncode=-1, stderr=str(exc))


def claim_command(rclone: str, ownership: Ownership) -> Command | None:
    """The command writing this library's marker into a destination, or None."""
    if ownership.claim is None:
        return None
    return Command(
        label=CLAIM_DESTINATION,
        argv=(rclone, "touch", f"{ownership.location}/{ownership.claim}"),
    )


def _marker_identities(names: Sequence[str]) -> tuple[str, ...]:
    """The identities the listed marker files record; a folder is never a marker."""
    return tuple(sorted({
        session.normalize_identity(name[len(IDENTITY_MARKER_PREFIX):])
        for name in names
        if name.startswith(IDENTITY_MARKER_PREFIX) and not name.endswith("/")
    }))


def _same_place(one: object, other: str) -> bool:
    return isinstance(one, str) and one.rstrip("/") == other.rstrip("/")


def decide(
    key: str, location: str, result: CommandResult, *, identity: str | None,
    vouched: bool = False, unread: str = "",
) -> Ownership:
    """The verdict on one destination from its listing.

    ``identity`` is this library's volume identity. ``vouched`` is whether this
    library's files fact records a completed backup to this destination (see
    :func:`_vouched`), the one thing that claims an unmarked destination
    holding files. ``unread`` is why the facts could not be read, which
    vouches for nothing and is said.
    """
    marker = identity_marker(identity)
    ours = None if marker is None else marker[len(IDENTITY_MARKER_PREFIX):]
    if result.returncode == RCLONE_DIRECTORY_NOT_FOUND:
        names: list[str] = []
    elif result.returncode != 0:
        return Ownership(
            key, location, Verdict.UNREADABLE,
            detail=(
                f"{key} ({location}) could not be listed (exit {result.returncode}), so "
                f"which library it belongs to is unknown and nothing was sent or archived; "
                f"check the remote is reachable and its credential current, then back up again"
            ),
        )
    else:
        names = [line.strip() for line in result.stdout.splitlines() if line.strip()]
    owners = _marker_identities(names)
    if owners:
        if ours is not None and owners == (ours,):
            return Ownership(key, location, Verdict.OURS, owners=owners)
        return Ownership(
            key, location, Verdict.FOREIGN, owners=owners,
            detail=(
                f"{key} ({location}) is marked as the backup of the library on volume "
                f"{' and '.join(o or '(empty)' for o in owners)}, and "
                + (
                    f"this library is volume {ours}"
                    if ours is not None
                    else f"this library records no {config.VOLUME_IDENTITY_KEY} a marker can name"
                )
                + ". Each library needs its own destination, so nothing was sent or archived; "
                f"set {key} to a folder of this library's own"
                + (
                    f". If it is this same library on a replacement drive, recorded before as "
                    f"volume {owners[0]}, delete the file {IDENTITY_MARKER_PREFIX}{owners[0]} "
                    f"from backup.dest and from backup.archive_root (rclone deletefile) and run "
                    f"this again: they are claimed if this library's record of its backups, "
                    f"which a mirror carries from the second backup sent to it, names them, "
                    f"and otherwise they are refused and an empty folder is the way on"
                    if len(owners) == 1 and owners[0]
                    else ""
                )
            ),
        )
    held = [name for name in names if name]
    if not held:
        return Ownership(key, location, Verdict.CLAIMABLE, claim=marker)
    if vouched:
        return Ownership(key, location, Verdict.CLAIMED_BY_RECORD, claim=marker)
    why = (
        f"this library's record of its backups could not be read ({unread})"
        if unread
        else f"this library's record of its backups does not name {location}"
    )
    return Ownership(
        key, location, Verdict.UNMARKED,
        detail=(
            f"{key} ({location}) holds files and no marker saying which library they "
            f"belong to, and {why}, so the folder may be another library's backup and "
            f"nothing was sent or archived. Each library needs its own destination: "
            f"set {key} to an empty folder"
        ),
    )


def _files_fact(cfg: config.Config) -> tuple[Any, str]:
    """The files fact, or None, and why the facts could not be read, or empty.
    An unreadable fact file is no record: it vouches for no destination."""
    try:
        return backup_facts.read_facts(cfg).get(backup_facts.Portion.FILES), ""
    except backup_facts.BackupFactsUnreadable as exc:
        return None, str(exc)


def _vouched(
    fact: Any, key: str, location: str, *, mirror: str
) -> bool:
    """Whether the files fact records a completed backup to this destination.

    The mirror is the fact's ``destination``. The archive root is the one the
    fact records under :data:`ARCHIVE_RECORDED` since U977; a fact from before
    then names no archive root, and its mirror vouches for the archive root
    configured beside it, which is how every library backing up today carries
    on with no step.
    """
    if fact is None:
        return False
    if key == MIRROR_KEY:
        return _same_place(fact.destination, location)
    summary = fact.summary or {}
    if ARCHIVE_RECORDED in summary:
        return _same_place(summary[ARCHIVE_RECORDED], location)
    return _same_place(fact.destination, mirror)


def destinations(
    cfg: config.Config, *, rclone: str, runner: Runner, identity: str | None = None,
) -> tuple[Ownership, ...]:
    """The mirror's verdict and the archive root's, one listing each.

    ``identity`` replaces this library's for a caller told to expect another;
    otherwise the configured ``volume_id``.
    """
    whose = cfg.library.volume_id if identity is None else identity
    mirror = str(cfg.backup.dest or "")
    places = ((MIRROR_KEY, mirror), (ARCHIVE_KEY, str(cfg.backup.archive_root or "")))
    results = [(key, location, _listed(runner, rclone, location)) for key, location in places]
    # The files fact (``read_facts``' own type), named by no core name here.
    fact: Any = None
    unread = ""
    if any(r.returncode == 0 and r.stdout.strip() for _, _, r in results):
        fact, unread = _files_fact(cfg)
    return tuple(
        decide(
            key, location, result, identity=whose,
            vouched=_vouched(fact, key, location, mirror=mirror), unread=unread,
        )
        for key, location, result in results
    )


def first_refused(found: Sequence[Ownership]) -> Ownership | None:
    """The first destination a backup may not proceed past, an outage first."""
    for verdict in (Verdict.UNREADABLE, Verdict.FOREIGN, Verdict.UNMARKED):
        for ownership in found:
            if ownership.verdict is verdict:
                return ownership
    return None


def assert_mirror_restorable(
    cfg: config.Config, *, rclone: str, runner: Runner, identity: str | None, stated: bool,
) -> None:
    """Refuse a restore of a files mirror marked for another library (U977).

    ``identity`` is the one the restore expects, ``stated`` whether a person
    named it with ``--snapshot-volume``. An unmarked mirror passes, as every
    mirror written before the markers does; a listing that fails refuses.
    """
    location = str(cfg.backup.dest or "")
    found = decide(
        MIRROR_KEY, location, _listed(runner, rclone, location), identity=identity,
    )
    if found.verdict is Verdict.UNREADABLE:
        raise BackupRefused(
            Refusal.DESTINATION_UNREADABLE,
            f"the mirror {location} could not be listed, so which library it belongs "
            f"to is unknown; a restore is not planned against a mirror this account "
            f"cannot see, and nothing was pulled or cleared",
        )
    if found.verdict is not Verdict.FOREIGN:
        return
    expected = session.normalize_identity(identity) if identity is not None else None
    whose = (
        f"the volume this restore was told to expect is {expected or 'empty'}"
        if stated
        else f"this library is recorded as volume {expected}"
        if expected
        else f"this library records no {config.VOLUME_IDENTITY_KEY} to compare it with"
    )
    if len(found.owners) > 1:
        named = (
            f"carries {len(found.owners)} identities, {' and '.join(found.owners)}, so two "
            f"libraries wrote into it and no named volume can vouch for it"
        )
    else:
        named = (
            f"is marked as the backup of the library on volume {found.owners[0] or '(empty)'}, "
            f"and {whose}. Restoring it would put another library's files here; if it is "
            f"the one to restore, name its volume with --snapshot-volume {found.owners[0]}, "
            f"which holds the snapshot to that volume too"
        )
    raise BackupRefused(Refusal.DESTINATION_FOREIGN, f"the mirror {location} {named}")


def described(ownership: Ownership) -> str:
    """One line saying whose a destination is, for doctor and setup."""
    where = f"{ownership.key} ({ownership.location})"
    if ownership.verdict is Verdict.OURS:
        return f"{where} is this library's, volume {ownership.owners[0]}"
    marks = (
        "the next backup marks it" if ownership.claim is not None
        else "this library has no identity a marker can name, so it stays unmarked"
    )
    if ownership.verdict is Verdict.CLAIMABLE:
        return f"{where} is empty or absent; {marks}"
    if ownership.verdict is Verdict.CLAIMED_BY_RECORD:
        return (
            f"{where} is not marked yet, and this library's record of its backups names "
            f"it; {marks}"
        )
    return ownership.detail


__all__ = [
    "ARCHIVE_KEY", "ARCHIVE_RECORDED", "CLAIMING", "assert_mirror_restorable", "DESTINATION_KEYS", "MIRROR_KEY", "REFUSED", "Ownership",
    "Verdict", "claim_command", "decide", "described", "destinations", "first_refused",
    "listing",
]
