"""``crate restore list``, ``run`` and ``bare-metal``: the history, and its undo.

:mod:`cratekit.core.restore` decides and performs; this decides what the person
asked for, asks the one explicit question (R34), and holds ONE destructive
session around everything that follows. Both halves of ``restore run``, the
off-machine pull and the capture rollback, run inside one
:func:`cratekit.core.restore.recovery_session`, the pull taking the open
``held.guard`` as its ``gates`` so the lock is never given back and retaken.

The gate is asked before the session opens, since a session refuses an
unacknowledged library first and the question would never be asked. Its digest
is over the restore's identity (the session, its change summary, the discard
set, the pull, its resolved snapshot, the target and the rehearsal flag), not
the step list, which only exists under the lock.

``restore bare-metal`` is the case the other two cannot serve: the library
volume is gone, and every gate ``restore run`` passes was on it, so it spends
:func:`cratekit.core.restore.bare_metal_session` instead and rolls no session
back.

Layer: modules. It names :mod:`cratekit.cli.output` and :mod:`cratekit.cli.exit_codes`
and nothing else from the command-line layer, both foundation-ranked under
KTD25. The backup module is imported where it is used, so the verbs build with
it toggled off.
"""

from __future__ import annotations

import shlex
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, replace
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING, Any

# Aliased: ``cratekit.cli.exit_codes`` is the reserved-cause table a refusal's
# remediation is looked up in, not ``cratekit.core.exit_codes``.
from cratekit.cli import exit_codes as reservations
from cratekit.cli.output import Envelope, digest_of, from_cause, load_config
from cratekit.core import analysis_store, config, rb_writer, restore, session
from cratekit.core.cause import Cause, CratekitError, Outcome, Remediation, rebuilt
from cratekit.core.exit_codes import Remedy

if TYPE_CHECKING:
    from cratekit.modules.tools import backup

#: What ``review_set`` calls this listing. Deliberately not a
#: :class:`cratekit.core.review.Queue` member: nothing here is adjudicated.
LISTING = "restore"


def _refused(exc: backup.BackupRefused) -> CratekitError:
    """One off-machine refusal as a cause, with its reserved remediation.

    The slug is carried unchanged and its remediation read from the reservation
    table, never replaced by a class default.
    """
    slug = str(exc.refusal)
    return CratekitError(
        Cause(
            reason=slug,
            message=exc.detail,
            remediation=reservations.remediation_for(slug),
            origin=("modules.tools.backup", "session.restore_cli"),
            detail={"refusal": slug},
        )
    )


def _verb_refusal(reason: str, message: str, step: str, **detail: Any) -> CratekitError:
    """A refusal this verb owns, with its one step written beside the condition.

    The verb's own slugs are registered in ``cratekit.core.cause``, not in the
    reservation table, which holds only what a module's refusal enum raises.
    """
    return CratekitError(
        Cause(
            reason=reason,
            message=message,
            remediation=Remediation(steps=(step,)),
            origin=("session.restore_cli",),
            detail=detail,
        )
    )


# ---------------------------------------------------------------------------
# restore list
# ---------------------------------------------------------------------------


def build_list(parser, entry) -> None:
    """Declare the listing's arguments, which are none. ``entry`` is unannotated (KTD23)."""
    del entry
    parser.set_defaults(_handler=list_restorable)


#: The guarded writer's ``RECORDED_REMOVALS_KEY``, spelled here so this package
#: reaches no more of the core; a test holds them equal.
RECORDED_REMOVALS_KEY = "collection_removed"


def _listed(entry: restore.Restorable) -> dict[str, Any]:
    """One session as a listing row; an unusable one is reported, never filtered."""
    listed: dict[str, Any] = {
        "session_id": entry.session_id, "started": entry.started, "workflow": entry.workflow,
        "restorable": entry.restorable,
        "unusable": entry.unusable,
        "change": [tree.to_json() for tree in entry.change.trees],
    }
    # A session that took rows out of the collection names each one (U288).
    recorded = entry.record.detail.get(RECORDED_REMOVALS_KEY)
    if isinstance(recorded, dict):
        listed["removed"] = [
            {key: str(row.get(key, "")) for key in ("content_id", "artist", "title", "file")}
            for row in recorded.get("rows") or ()
            if isinstance(row, dict)
        ]
    return listed


def list_restorable(ctx) -> Envelope:
    """Every recorded session, newest first, with what it changed.

    Read only and outside the session gates, so it answers on a busy library or
    one never acknowledged. ``unresolved`` is zero: nothing here awaits a verdict.
    """
    cfg = load_config(("session.restore_cli",))
    listed = restore.list_sessions(cfg)
    return ctx.envelope(
        data={
            "queue": LISTING,
            "items": [_listed(entry) for entry in listed],
            "unresolved": 0,
        }
    )


# ---------------------------------------------------------------------------
# restore run
# ---------------------------------------------------------------------------


def build_run(parser, entry) -> None:
    """Declare the verb's arguments. The parameters are unannotated on purpose.

    No ``--yes`` or ``--confirm``: the confirmation is the recorded answer to
    the explicit gate (R34). ``--discard`` takes repeated identifiers, never a
    boolean.
    """
    del entry
    parser.add_argument(
        "session_id",
        nargs="?",
        default=None,
        help=(
            "the write session to roll back to; omitted means the newest one "
            "whose capture is spendable"
        ),
    )
    parser.add_argument(
        "--discard",
        action="append",
        default=[],
        metavar="SESSION_ID",
        dest="discard",
        help=(
            "a later session whose committed work this restore destroys, named "
            "explicitly; repeat once per session, and the set must match what "
            "the refusal listed"
        ),
    )
    parser.add_argument("--dry-run", action="store_true", help=(
        "walk every step and perform none of them, under the same gates; the "
        "code requires no rehearsal of a restore, because it is recovery, so this "
        "is how one is walked before it writes"
    ))
    parser.add_argument("--from-backup", action="store_true", dest="from_backup", help=(
        "pull the database back from the off-machine mirror first, for the "
        "case where the volume itself was replaced and no local capture "
        "survived"
    ))
    parser.add_argument("--snapshot", default=None, metavar="STAMP", help=(
        "which dated off-machine snapshot to pull; the newest by default"
    ))
    parser.add_argument(
        "--snapshot-volume", default=None, dest="snapshot_volume", metavar="IDENTITY",
        help=(
            "the volume identity the snapshot, and with --include-mirror the "
            "mirror, is expected to record, for a library whose drive was "
            "replaced since they were taken; checked against both, used once "
            "and never recorded"
        ),
    )
    parser.add_argument("--include-mirror", action="store_true", dest="include_mirror", help=(
        "pull the music and everything else the mirror carried, not only the "
        "database; hundreds of gigabytes, so it is off by default"
    ))
    parser.add_argument("--target", default=None, metavar="DIRECTORY", help=(
        "restore the database into this directory instead of the live "
        "library, which is how a restore is rehearsed; needs the off-machine "
        "pull, and rolls no session back"
    ))
    parser.set_defaults(_handler=perform_restore)


#: The invocation, not the directory, is what this refuses: a target without
#: the pull and a target beside a capture rollback both misread ``--target``.
_target_invalid = partial(_verb_refusal, "restore-target-invalid", step=(
    "a restore target takes the database from the off-machine "
    "snapshot and rolls no write session back; ask for the "
    "off-machine pull, and name either a session to roll back or "
    "a target, never both"
))

#: A destination that is the live library, by either check; ``detail`` says which.
_target_is_live = partial(_verb_refusal, "restore-target-is-live-root", step=(
    "name a directory the live library is not inside and does "
    "not contain, and check where the database itself would land "
    "when the database sits outside the library root; restoring "
    "onto the live library is this verb with no target named"
))


def _same_place(one: Path, other: Path) -> bool:
    """Whether two paths name ONE place on the disk, rather than one spelling.

    ``samefile`` compares device and inode, so a differently cased spelling on a
    case insensitive filesystem (APFS, exFAT) is the same place. A path that
    does not exist cannot be the live library, so it falls back to ``==``.
    """
    try:
        return one.samefile(other)
    except OSError:
        return one == other


def _holds_or_is(root: Path, place: Path) -> bool:
    """Whether ``place`` IS ``root`` or sits underneath it, ancestor by ancestor.

    The string test answers first and cheaply; each ancestor is then asked with
    :func:`_same_place`, so a differently cased root still contains it.
    """
    if place == root or place.is_relative_to(root):
        return True
    return any(_same_place(ancestor, root) for ancestor in (place, *place.parents))


def _restore_target(cfg: config.Config, args) -> Path | None:
    """The directory ``--target`` names, resolved and refused, or ``None``.

    ``None`` is the live restore, unchanged. A target refuses before the gate
    and before any session. Both paths are resolved first, a relative path
    comparing equal to nothing. Two checks: containment of the library root
    either way, and where the database itself would land, asked through
    ``backup.database_target_for`` because a database outside the root is
    rebased as ``target / name``. Existence is ``backup.plan_restore``'s check.
    """
    raw = getattr(args, "target", None)
    if raw is None:
        return None
    if not args.from_backup:
        raise _target_invalid(
            "a restore target is a place to put a database pulled from the "
            "off-machine snapshot, so it needs the off-machine pull; ask for it, "
            "or drop the target and restore the live library",
            target=str(raw),
        )
    if args.session_id is not None or args.discard:
        raise _target_invalid(
            "a restore into a directory that is not the library restores the "
            "database and nothing else; rolling a write session back moves state "
            "coupled to the live library and cannot be pointed elsewhere, so name "
            "a session or a target and not both",
            target=str(raw), session_id=args.session_id, discard=list(args.discard),
        )
    resolved = Path(raw).expanduser().resolve()
    root = Path(cfg.library.root).resolve()
    if _holds_or_is(root, resolved) or _holds_or_is(resolved, root):
        raise _target_is_live(
            f"{resolved} is the live library at {root}, or holds it, or sits "
            f"inside it; a rehearsal restores somewhere the live library is not, "
            f"and restoring onto the live library is this verb without a target",
            target=str(resolved),
            library_root=str(root),
            check="containment",
        )
    from cratekit.modules.tools import backup

    landing = backup.database_target_for(cfg, resolved).resolve()
    live = config.state_path("rekordbox_db", cfg).resolve()
    if _same_place(landing, live) or (
        landing.name == live.name and _same_place(landing.parent, live.parent)
    ):
        raise _target_is_live(
            f"the database would land on {landing}, which is this library's live "
            f"database; the target is outside the library root and the database "
            f"is too, so naming its directory restores over it in place",
            target=str(resolved), database_target=str(landing), live_database=str(live),
            check="destination",
        )
    return resolved


def _newest_restorable(cfg: config.Config) -> restore.Restorable | None:
    """The session a bare ``crate restore run`` means: the newest restorable one."""
    for entry in restore.list_sessions(cfg):
        if entry.restorable:
            return entry
    return None


def _named(cfg: config.Config, session_id: str) -> restore.Restorable:
    """The session a person named, or a refusal that says which of the two is wrong.

    No such session and an unusable capture get different messages, the second
    the listing's own sentence. Refused before any session opens, so a pull
    never runs ahead of a capture that cannot be spent.
    """
    for entry in restore.list_sessions(cfg):
        if entry.session_id != session_id:
            continue
        if entry.unusable:
            raise _verb_refusal(
                "restore-record-unusable",
                f"session {session_id} cannot be restored: {entry.unusable}",
                "run the restore listing and choose a session whose "
                "capture is still spendable",
                session_id=session_id, unusable=entry.unusable,
            )
        return entry
    raise CratekitError(
        Cause(
            reason="restore-record-unusable",
            message=(
                f"no write session on this library is recorded under "
                f"{session_id!r}; the listing verb shows every one that is"
            ),
            remediation=Remediation(
                steps=("run the restore listing to see the sessions this library recorded",)
            ),
            origin=("session.restore_cli",),
            detail={"session_id": session_id},
        )
    )


def _offer(
    chosen: restore.Restorable | None, *, discarding: Sequence[str], from_backup: bool,
    snapshot: backup.ResolvedSnapshot | None, include_mirror: bool,
    snapshot_volume: str | None = None, target: Path | None = None, dry_run: bool = False,
) -> dict[str, Any]:
    """What the person is being asked to approve, as a ``plan/1`` payload.

    The items are the restore's two halves, each separately refusable. Every
    field that changes what happens is digested so a stale or different answer
    is refused: the change summary, the discard set, the resolved snapshot stamp
    and whose it is, the target (``"library"`` when absent), and the rehearsal
    flag, which belongs to the whole run.
    """
    items: list[dict[str, Any]] = []
    if from_backup:
        items.append(
            {
                "half": "off-machine",
                # Read directly: this half is offered only over a resolved snapshot.
                "snapshot": snapshot.stamp,
                "snapshot_named": snapshot.named,
                "recorded_volume": snapshot.recorded_volume,
                "expected_volume": snapshot_volume,
                "include_mirror": include_mirror,
                "target": str(target) if target is not None else "library",
            }
        )
    if chosen is not None:
        items.append(
            {
                "half": "capture", "session_id": chosen.session_id, "started": chosen.started,
                "workflow": chosen.workflow,
                "change": [tree.to_json() for tree in chosen.change.trees],
                "discarding": list(discarding),
            }
        )
    return {
        "digest": digest_of(
            {"kind": "restore.run", "items": items, "dry_run": dry_run}
        ),
        "items": items, "totals": {"halves": len(items), "dry_run": dry_run}, "chunk": None,
    }


#: What the confirmation says of the rehearsal rule (U1196). The code refuses no
#: restore for want of a rehearsal, on purpose: recovery has to stay usable on a
#: library that is already wrong, and a rehearsal past its steps would write real
#: files (R-1924). ``ON_PURPOSE`` in tests/test_rehearsal_coverage.py holds it.
NO_REHEARSAL_REQUIRED = (
    "none: the code requires no rehearsal of a restore, because this is recovery; "
    "the dry run walks the same steps and performs none of them"
)
#: The ``dry run`` fact of a run that is one already, which has no other to name.
IS_THE_DRY_RUN = "this run is the dry run, and performs no step"


def _dry_run_command(
    args, *, chosen: restore.Restorable | None, pulling: backup.ResolvedSnapshot | None,
    target: Path | None,
) -> str:
    """The ``--dry-run`` of the restore being offered, as a person types it.

    It spells what was OFFERED, not what was typed: the session a bare run
    resolved to, the stamp the gate shows and the target as a whole path, so it
    walks this restore and not whatever is newest when it is run.
    """
    words = ["crate", "restore", "run"]
    if chosen is not None:
        words.append(chosen.session_id)
    for discarded in args.discard:
        words += ["--discard", discarded]
    if pulling is not None:
        words += ["--from-backup", "--snapshot", pulling.stamp]
        if args.snapshot_volume is not None:
            words += ["--snapshot-volume", args.snapshot_volume]
        if args.include_mirror:
            words.append("--include-mirror")
        if target is not None:
            words += ["--target", str(target)]
    return shlex.join([*words, "--dry-run"])


#: The flags that describe the off-machine pull and mean nothing without it,
#: as the attribute argparse stores and the spelling a person typed.
_PULL_FLAGS = (
    ("snapshot", "--snapshot"),
    ("snapshot_volume", "--snapshot-volume"),
    ("include_mirror", "--include-mirror"),
)


def _refuse_pull_flags_without_the_pull(args) -> None:
    """A flag about the off-machine pull, with no pull asked for, is refused.

    Silently dropping it would roll the live library back while a person
    believed they had authorised a pull. ``--target`` has its own refusal.
    """
    if args.from_backup:
        return
    typed = [
        spelling
        for attribute, spelling in _PULL_FLAGS
        if getattr(args, attribute, None) not in (None, False)
    ]
    if not typed:
        return
    raise _verb_refusal(
        "restore-flag-needs-pull",
        f"{' and '.join(typed)} describe the off-machine pull, and this "
        f"restore did not ask for one, so it would have rolled the live "
        f"library back to a recorded session and ignored "
        f"{'them' if len(typed) > 1 else 'it'}",
        "add --from-backup to pull the database from the off-machine "
        "snapshot, or drop the flag to roll back a recorded session",
        flags=typed,
    )


def _confirm_gate(entry):
    """The explicit confirmation gate off the entry, found by digest source, not index."""
    for spec in entry.gates:
        if spec.digest_source == "plan":
            return spec
    raise CratekitError(
        Cause(
            reason="internal-error",
            message=(
                f"{entry.name} declares no gate digested against the plan, so "
                f"there is no question to ask before restoring"
            ),
            remediation=Remediation(remedy=Remedy.REPORT_DEFECT),
            origin=("session.restore_cli",),
            detail={"verb": entry.name},
        )
    )


@dataclass(frozen=True, slots=True)
class RestoreReport:
    """What one restore did, in both halves, so neither can hide behind the other.

    ``pulled`` is the off-machine transfers by label, empty when no pull was
    asked; ``outcome`` is the capture restore, ``None`` when no session was
    named. ``absent`` is the suffixes the snapshot did not hold.
    """

    pulled: tuple[str, ...]
    outcome: restore.RestoreOutcome | None
    dry_run: bool
    absent: tuple[str, ...] = ()
    #: The snapshot the pull took and the identity its marker recorded, read
    #: off the plan built under the gates, so the report names what arrived.
    snapshot: str | None = None
    recorded_volume: str | None = None
    #: What the pull did about the analysis share, in the engine's own word
    #: (``backup.ShareRestore``), or None when it did not run (R-338).
    share: str | None = None
    #: U1220. What was let go of beside the database, or None where it was not replaced.
    pairs: PairsForgotten | None = None


#: The warnings a restore gives on the playlist pairs (U1220).
PAIRS_FORGOTTEN = "restore-pairs-forgotten"
PAIRS_KEPT = "restore-pairs-not-forgotten"
#: A recovery's alone (R-3307): the record on the new drive could not be read, and it stands
#: there as no sync should read it.
PAIRS_SET_ASIDE = "restore-pairs-set-aside"
PAIRS_LEFT = "restore-pairs-left"


@dataclass(frozen=True)
class PairsForgotten:
    """How many playlist pairs' memory of the replaced database was let go of (U1220).

    ``trouble`` is why it could not be, or empty. ``set_aside`` is the name a record that
    could not be read was moved to whole, ``trouble`` then saying why, ``volume`` the new
    drive's identity the record names since, and ``left`` what to do of one that stands
    there as no sync should read it (R-3307).
    """

    forgotten: int = 0
    trouble: str = ""
    set_aside: str = ""
    volume: str = ""
    left: str = ""

    def to_json(self) -> dict[str, Any]:
        return {
            "forgotten": self.forgotten,
            **({"trouble": self.trouble} if self.trouble else {}),
            **({"set_aside": self.set_aside} if self.set_aside else {}),
            **({"volume": self.volume} if self.volume else {}),
            **({"left": self.left} if self.left else {}),
        }

    def warnings(self) -> tuple[dict[str, str], ...]:
        """What the report says of it, nothing where no pair remembered anything."""
        found: list[dict[str, str]] = []
        if self.forgotten:
            found.append(
                {
                    "code": PAIRS_FORGOTTEN,
                    "message": (
                        f"{self.forgotten} playlist pair(s) let go of what they remembered of the "
                        f"rekordbox database this restore replaced, and kept all they hold of the "
                        f"account: the next crate sync pair takes no track off the account for one "
                        f"this database lacks. It puts back in rekordbox each its collection still "
                        f"holds; one it no longer holds stays on the account, and that sync names it with "
                        f"the command that lands it again where its landed file is in the library, and "
                        f"otherwise leaves it to the download a sync queued, or queues one. A track taken off the account or a rekordbox playlist since the last sync "
                        f"this database holds may come back"
                        + (
                            f". The record is of the new drive from now on, so give crate setup "
                            f"exactly --volume-id {self.volume}"
                            if self.volume
                            else ""
                        )
                    ),
                }
            )
        if self.set_aside:
            found.append(
                {
                    "code": PAIRS_SET_ASIDE,
                    "message": (
                        f"the playlist pairs record on the new drive could not be read "
                        f"({self.trouble}), so every pair was let go of and the record moved aside "
                        f"as {self.set_aside}, with all it holds: the next crate sync pair takes "
                        f"nothing off either side, and leaves out a playlist whose copy the other "
                        f"side already holds until the two are paired again"
                    ),
                }
            )
        elif self.trouble and not self.left:
            found.append(
                {
                    "code": PAIRS_KEPT,
                    "message": (
                        f"the rekordbox database is not the one it was, and what the playlist pairs "
                        f"remember of that one could not be let go of ({self.trouble}); repair the playlist "
                        f"pairs record and read the plan of the next crate sync pair before "
                        f"approving its account gate, which may take off the account each track "
                        f"added since this database was made"
                    ),
                }
            )
        if self.left:
            found.append({"code": PAIRS_LEFT, "message": self.left})
        return tuple(found)


def _forget_pairs(cfg: config.Config, drive: str | None = None) -> PairsForgotten:
    """Let go of what each playlist pair remembers of the database just replaced (U1220).

    NOTHING OF THE ACCOUNT'S SIDE, which no restore changes. A pairs record that cannot be
    read or written never undoes a restore that landed: it is said, and the next sync refuses
    a record it cannot read and lets go by itself of a pair remembered from a later database.
    ``drive`` is the volume a recovery put the record on (R-3307).
    """
    # Inside the function, as the session package names no outbound module at its import.
    from cratekit.modules.outbound import pairs  # noqa: PLC0415

    try:
        forgotten = pairs.PairStore(cfg).forget_rekordbox(drive=drive)
        return PairsForgotten(len(forgotten), volume=drive or "")
    except CratekitError as error:
        return PairsForgotten(trouble=error.cause.message)
    except (config.ConfigError, OSError) as error:
        return PairsForgotten(trouble=f"{type(error).__name__}: {error}")


def _forget_recovered_pairs(
    cfg: config.Config, *, ours: Sequence[str | None], drive: str | None
) -> PairsForgotten | None:
    """What :func:`_forget_pairs` does, to the record a recovery laid down on the new drive (R-3307).

    ``cfg`` is rooted at that drive, whose identity is ``drive``. THE RECORD'S OWN VOLUME SAYS
    WHOSE IT IS: one of none of ``ours`` is left as it was, and said, since one that names this
    very drive is read by the next sync as this library's. Ours is of the new drive from then
    on. One that cannot be read is moved aside. None with no record.
    """
    from cratekit.modules.outbound import pairs  # noqa: PLC0415

    store = pairs.PairStore(cfg)
    if not store.path.exists():
        return None
    try:
        whose = store.recorded_library()
        if session.normalize_identity(whose) not in {session.normalize_identity(one) for one in ours if one}:
            return PairsForgotten(
                left=(
                    f"the playlist pairs record on the new drive names volume {whose}, not the "
                    f"drive that was lost, so it was left as it was: move it out of the library's "
                    f"state folder before crate sync pair, which refuses a record of another "
                    f"volume and reads one that names this drive as this library's, taking off "
                    f"the account what it says was taken out of rekordbox"
                )
            )
        recorded = replace(cfg, library=replace(cfg.library, volume_id=whose))
        pairs.PairStore(recorded).all()
    except CratekitError as error:
        why = (error.cause.detail or {}).get("problem", error.cause.message)
        try:
            return PairsForgotten(trouble=why, set_aside=store.set_aside().name)
        except (CratekitError, OSError) as failed:
            return PairsForgotten(
                trouble=f"{why}, and it could not be moved aside: {failed}",
                left=(
                    f"the playlist pairs record on the new drive could be neither read ({why}) nor "
                    f"moved aside ({failed}): crate sync pair refuses it until it is moved out of "
                    f"the library's state folder"
                ),
            )
    found = _forget_pairs(recorded, drive)
    if found.trouble:
        return replace(
            found,
            left=(
                f"the playlist pairs record on the new drive could not be rewritten "
                f"({found.trouble}), so it still holds what it remembers of the lost database: run "
                f"no crate sync pair before the recovery is run again, which needs the database "
                f"it put down removed first"
            ),
        )
    if drive:
        return found
    return replace(
        found,
        left=(
            f"the new drive reports no identity, so the playlist pairs record still names volume "
            f"{whose}: crate sync pair refuses it until its library_id is the one given to crate setup"
        ),
    )


#: The warnings a restore gives on the landings it undid (R-3304).
LANDINGS_UNDONE = "restore-landings-undone"
LANDINGS_UNREAD = "restore-landings-unread"


@dataclass(frozen=True)
class LandingsUndone:
    """Each landed file still in the library whose row this database does not hold (R-3304).

    ``moved`` counts those not found where their landing put them, and ``trouble`` is why
    some or all could not be told, or empty.
    """

    files: tuple[Any, ...] = ()
    moved: int = 0
    trouble: str = ""

    def to_json(self) -> dict[str, Any]:
        return {
            "files": [
                {"artist": one.artist, "title": one.title, "file": str(one.path), "command": one.command}
                for one in self.files
            ],
            "moved": self.moved,
        }

    def warnings(self) -> tuple[dict[str, str], ...]:
        found: list[dict[str, str]] = []
        said: list[str] = []
        if self.files:
            said.append(
                f"{len(self.files)} landed file(s) are in the library with no row in this "
                f"rekordbox database, and no landing takes them again by itself; land each "
                f"you want back with the command beside it: "
                + "; ".join(one.said() for one in self.files)
            )
        if self.moved:
            said.append(
                f"{self.moved} landed file(s) with no row in this rekordbox database were not found "
                f"where their landing put them; one that was moved is landed by crate intake file "
                f"FILE on where it is now, and a crate sync pair may download its track again"
            )
        if said:
            found.append({"code": LANDINGS_UNDONE, "message": "; ".join(said)})
        if self.trouble:
            found.append(
                {
                    "code": LANDINGS_UNREAD,
                    "message": (
                        f"which landed files this rekordbox database holds no row for could not be "
                        f"read whole ({self.trouble}), so one may be in the library and not named here"
                    ),
                }
            )
        return tuple(found)


def _landings_undone(cfg: config.Config) -> LandingsUndone:
    """The landings the database just put back does not hold, read on a copy of it.

    A FAILURE HERE IS SAID AND NEVER RAISED, since the restore has landed.
    """
    # Inside the function, as the session package names no intake module at its import.
    from cratekit.intake import native, undone  # noqa: PLC0415

    try:
        records, unread = session.scan_log(cfg)
        said = session.unread_clause(unread, cfg) if unread else ""
        if not any(native.LANDED_ROWS_KEY in record.detail for record in records):
            return LandingsUndone(trouble=said)
        with rb_writer.read_only_copy(rb_writer.live_db_path(cfg), cfg=cfg) as copy:
            found = undone.undone(
                cfg, copy, [record.detail for record in records], rows_on=native.content_ids_for
            )
    except CratekitError as error:
        return LandingsUndone(trouble=error.cause.message)
    except Exception as error:  # noqa: BLE001 - the restore landed whatever this read met
        return LandingsUndone(trouble=f"{type(error).__name__}: {error}")
    lost = [one for one in found if not one.row]
    return LandingsUndone(
        files=tuple(one for one in lost if one.there),
        moved=sum(1 for one in lost if not one.there),
        trouble=said,
    )


def _is_live_database(cfg: config.Config, path: Path | str | None) -> bool:
    """Whether ``path`` is the rekordbox database this library is run on."""
    return path is not None and Path(path).resolve() == Path(rb_writer.live_db_path(cfg)).resolve()


def _database_as_it_stands(cfg: config.Config) -> tuple[tuple[int, int, int] | None, ...]:
    """What tells the live database from one put in its place: its file, and its log where that holds anything."""
    live, found = Path(rb_writer.live_db_path(cfg)), []
    for path in (live, live.with_name(live.name + "-wal")):
        try:
            stat = path.stat()
        except OSError:
            found.append(None)
            continue
        found.append((stat.st_ino, stat.st_size, stat.st_mtime_ns) if stat.st_size else None)
    return tuple(found)


@contextmanager
def _pairs_let_go_on_a_failure(
    cfg: config.Config, forget: Callable[[config.Config], PairsForgotten | None] = _forget_pairs
) -> Iterator[None]:
    """Let go of the pairs' memory where a restore REPLACED the database and then failed (U1220).

    A transfer beside the database's own, or a step after it, can fail with the database already
    another one, and the next sync would read each track it lacks as taken out. So can one that
    cleared a log holding what was not yet in the database. A failure that left the database as
    it was, and so every dry run, leaves the pairs as they were. ``forget`` lets go of them.
    """
    before = _database_as_it_stands(cfg)
    try:
        yield
    except BaseException as error:
        if _database_as_it_stands(cfg) == before:
            raise
        forgotten = forget(cfg)
        said = " ".join(one["message"] for one in (forgotten.warnings() if forgotten else ()))
        if not said:
            raise
        if not isinstance(error, CratekitError):
            error.add_note(said)
            raise
        told = error.declared_cause
        raise rebuilt(
            error,
            replace(
                told,
                message=f"{told.message.rstrip('. ')}. The database had changed before that: {said}.",
            ),
        ) from error.__cause__


def restore_under_one_session(
    cfg: config.Config, *, session_id: str | None, discarding: Sequence[str] = (),
    dry_run: bool = False, from_backup: bool = False, snapshot: str | None = None,
    snapshot_volume: str | None = None, accept_unrecorded: bool | None = None,
    include_mirror: bool = False, target: Path | str | None = None,
    identity_provider: object | None = None, mount_enumerator: object | None = None,
    runner: object | None = None, process_lister: object | None = None,
) -> RestoreReport:
    """Both halves of a restore, inside ONE acquisition of the destructive gates.

    :func:`cratekit.core.restore.recovery_session` is entered once and
    ``held.guard`` is handed to the off-machine half as its ``gates``, so the
    lock is never taken twice. The pull runs first, then the capture rolls back
    onto what it laid down. ``confirmed=True`` states the explicit decision
    already recorded (R33). The verb refuses a target beside a session; this
    seam still takes both so the composition test can drive them together.
    ``analysis_roots`` names what the analysis watch must cover (R-14). Both
    halves are reported separately, ``outcome`` staying ``None`` when no
    capture was spent.
    """
    from cratekit.modules.tools import backup

    watched: tuple[Path, ...] = analysis_store.watch_roots(cfg)
    with restore.recovery_session(
        cfg,
        analysis_roots=watched,
        identity_provider=identity_provider,
        mount_enumerator=mount_enumerator,
    ) as held, _pairs_let_go_on_a_failure(cfg):
        transferred: tuple[str, ...] = ()
        missing: tuple[str, ...] = ()
        arrived: dict[str, Any] = {}
        replaced: tuple[Path, ...] = ()
        if from_backup:
            where = Path(target) if target is not None else Path(cfg.library.root)
            try:
                pulled = backup.plan_restore(
                    cfg, target=where,
                    confirmed=True,
                    snapshot=snapshot, snapshot_volume=snapshot_volume,
                    accept_unrecorded=accept_unrecorded,
                    include_mirror=include_mirror,
                    gates=held.guard,
                    **_seam("runner", runner), **_seam("process_lister", process_lister),
                )
                ran = backup.run_restore(
                    pulled,
                    cfg,
                    dry_run=dry_run,
                    gates=held.guard, **_seam("runner", runner),
                )
            except backup.BackupRefused as exc:
                raise _refused(exc) from exc
            # The results, not the plan's commands, one label per result, zipped
            # strictly so a short result list fails rather than reports less.
            transferred = tuple(
                command.label
                for command, _result in zip(pulled.commands, ran, strict=True)
            )
            missing = pulled.absent_sidecars
            arrived = {
                "snapshot": pulled.snapshot,
                "recorded_volume": pulled.recorded_volume,
                "share": str(pulled.share),
            }
            replaced = () if dry_run else (pulled.database_target,)
        if session_id is None:
            if any(_is_live_database(cfg, one) for one in replaced):
                arrived["pairs"] = _forget_pairs(cfg)
            return RestoreReport(
                pulled=transferred, outcome=None, dry_run=dry_run, absent=missing, **arrived
            )
        decided = restore.plan(
            cfg,
            session_id,
            held=held,
            discarding=discarding,
            process_lister=process_lister,
        )
        outcome = restore.run(
            decided,
            cfg,
            held=held,
            dry_run=dry_run,
            process_lister=process_lister,
        )
        if any(_is_live_database(cfg, one) for one in (*replaced, *outcome.replaced)):
            arrived["pairs"] = _forget_pairs(cfg)
        return RestoreReport(
            pulled=transferred, outcome=outcome, dry_run=dry_run, absent=missing, **arrived
        )


def _seam(name: str, value: object) -> dict[str, Any]:
    """One injectable seam as keyword arguments, omitted entirely when unsupplied.

    ``backup.plan_restore`` defaults its runner to a real subprocess and reads
    ``None`` as no runner at all, so an absent seam must be an absent argument.
    """
    return {} if value is None else {name: value}


def _performed(report: RestoreReport, offered: dict[str, Any]) -> dict[str, Any]:
    """The result as a ``plan/1`` payload, keeping the digest the gate answered.

    Both halves are in ``items`` in the order they happened; ``converged`` is
    reported only when a capture was spent.
    """
    outcome = report.outcome
    items: list[dict[str, Any]] = [
        {"half": "off-machine", "transfer": label} for label in report.pulled
    ]
    items += [
        {
            "half": "capture", "act": str(step.act),
            "target": str(step.target) if step.target else None, "detail": step.detail,
        }
        for step in (outcome.performed if outcome is not None else ())
    ]
    totals: dict[str, Any] = {
        "transfers": len(report.pulled),
        "steps": len(outcome.performed) if outcome is not None else 0,
        "dry_run": report.dry_run, "absent_sidecars": list(report.absent),
    }
    if report.pulled:
        totals["snapshot"] = report.snapshot
        totals["recorded_volume"] = report.recorded_volume
        # One word: mirrored, pulled, absent or withheld (a live restore).
        totals["analysis_share"] = report.share
    if report.pairs is not None:
        totals["playlist_pairs"] = report.pairs.to_json()
    if outcome is not None:
        totals["converged"] = outcome.converged
        totals["outstanding"] = len(outcome.outstanding)
        # The files' half (R-1924): planned, read back, not written, not reading back.
        totals["file_tags"] = outcome.file_tags.to_json()
    return {"digest": offered["digest"], "items": items, "totals": totals, "chunk": None}


def perform_restore(ctx) -> Envelope:
    """Ask the confirmation gate, then restore under one session, or say there is nothing.

    Nothing to restore is a no-op that opens no session, but the gate still
    fires (conformance 3). A target selects no capture at all, so the default
    newest session is never rolled back beside a rehearsal.
    """
    cfg = load_config(("session.restore_cli",))
    target = _restore_target(cfg, ctx.args)
    _refuse_pull_flags_without_the_pull(ctx.args)
    requested = ctx.args.session_id
    if target is not None:
        chosen = None
    elif requested is None:
        chosen = _newest_restorable(cfg)
    else:
        chosen = _named(cfg, requested)

    pulling = _snapshot_offered(cfg, ctx.args) if ctx.args.from_backup else None
    offered = _offer(
        chosen, discarding=tuple(ctx.args.discard), from_backup=ctx.args.from_backup,
        snapshot=pulling, include_mirror=ctx.args.include_mirror,
        snapshot_volume=ctx.args.snapshot_volume, target=target, dry_run=ctx.args.dry_run,
    )
    spec = _confirm_gate(ctx.entry)
    shown: dict[str, Any] = {}
    if pulling is not None:
        # Shown as well as digested: which snapshot, taken when, and whose.
        shown["off_machine"] = next(i for i in offered["items"] if i["half"] == "off-machine")
    # SHOWN AND NEVER DIGESTED (U1196), so an answer already recorded stays good.
    shown["rehearsal requirement"] = NO_REHEARSAL_REQUIRED
    shown["dry run"] = (
        IS_THE_DRY_RUN
        if ctx.args.dry_run
        else _dry_run_command(ctx.args, chosen=chosen, pulling=pulling, target=target)
    )
    option = ctx.gate.require(spec, digest=offered["digest"], context=shown)
    if option == "abort":
        return ctx.envelope(data=offered, outcome=Outcome.NO_OP)
    if chosen is None and not ctx.args.from_backup:
        return ctx.envelope(data=offered, outcome=Outcome.NO_OP)

    report = restore_under_one_session(
        cfg,
        session_id=chosen.session_id if chosen is not None else None,
        discarding=tuple(ctx.args.discard),
        dry_run=ctx.args.dry_run,
        from_backup=ctx.args.from_backup,
        # The stamp that was offered, never the flag, so the engine cannot
        # resolve a newer snapshot after the approval; ``accept_unrecorded``
        # keeps a listed stamp from looking typed.
        snapshot=pulling.stamp if pulling is not None else None,
        snapshot_volume=ctx.args.snapshot_volume,
        accept_unrecorded=pulling.named if pulling is not None else None,
        include_mirror=ctx.args.include_mirror,
        target=target,
    )
    data, warnings = _performed(report, offered), ()
    if report.pairs is not None:
        landings = _landings_undone(cfg)
        data["totals"]["landings_undone"] = landings.to_json()
        warnings = (*report.pairs.warnings(), *landings.warnings())
    answered = ctx.envelope(data=data, warnings=warnings)
    if report.outcome is None or not report.outcome.file_tags.unwritten:
        return answered
    # A DRY RUN THAT FINDS A FILE IT COULD NOT PUT BACK REFUSES AS THE RUN WOULD,
    # so the rehearsal proves this refusal too (review round one).
    # A FILE THAT DID NOT TAKE ITS OLD TAGS BACK REFUSES, after the rest landed,
    # through ``from_cause``, what the restore did kept as its data (R-1924).
    refused = from_cause(
        verb=ctx.entry.name,
        run_id=ctx.run.run_id,
        started=ctx.started,
        cause=_tags_unwritten(report.outcome).cause,
        schema=ctx.entry.output_schema,
        data=answered.data,
    )
    # U1220. The database landed all the same, so what was let go of with it is said here too.
    return replace(refused, warnings=(*refused.warnings, *warnings))


#: The refusal of a restore whose database half landed and whose files did not all
#: take back the tags the session kept (a title tag, a key tag or a genre).
TAGS_UNWRITTEN = "restore-tags-unwritten"


def _tags_unwritten(outcome: restore.RestoreOutcome) -> CratekitError:
    """Refuse naming every file that does not carry its old tags, after the rest landed."""
    files = outcome.file_tags
    session_id = outcome.plan.session_id
    if outcome.dry_run:
        return CratekitError(
            Cause(
                reason=TAGS_UNWRITTEN,
                message=(
                    f"a dry run of the restore of session {session_id} wrote nothing, "
                    f"and {len(files.failed)} of {files.planned} file(s) whose kept tags "
                    f"it would put back are gone or cannot be read: "
                    + ", ".join(files.failed)
                ),
                remediation=Remediation(
                    steps=(
                        "put each named file back where it was, or make it readable, "
                        "then walk the restore again",
                    )
                ),
                origin=("session.restore_cli",),
                detail={"failed": list(files.failed), "wrong": [], "session": session_id},
            )
        )
    parts = []
    if files.failed:
        parts.append(f"{len(files.failed)} could not be written: {', '.join(files.failed)}")
    if files.wrong:
        parts.append(
            f"{len(files.wrong)} do not read back as they were: {', '.join(files.wrong)}"
        )
    return CratekitError(
        Cause(
            reason=TAGS_UNWRITTEN,
            message=(
                f"session {session_id} was restored, the database and "
                f"{len(files.read_back)} of {files.planned} file(s) put back, and these "
                f"files do not carry the tags the session kept: "
                + "; ".join(parts)
            ),
            remediation=Remediation(
                steps=(
                    "check each named file is there, can be written and is not open "
                    "elsewhere",
                    f"run the same restore of session {session_id} again, which puts "
                    f"the files back from its record and asks no new discard",
                )
            ),
            origin=("session.restore_cli",),
            detail={
                "failed": list(files.failed),
                "wrong": list(files.wrong),
                "session": session_id,
            },
        )
    )


def _snapshot_offered(cfg: config.Config, args) -> backup.ResolvedSnapshot:
    """Which snapshot this restore would pull, asked of the remote BEFORE the gate.

    The one network reach before the answer, made only for a pull, so the
    approval names the database it approves. The engine checks again under the
    gates.
    """
    from cratekit.modules.tools import backup

    try:
        return backup.resolve_snapshot(
            cfg, snapshot=args.snapshot, snapshot_volume=args.snapshot_volume
        )
    except backup.BackupRefused as exc:
        raise _refused(exc) from exc


# ---------------------------------------------------------------------------
# restore bare-metal
# ---------------------------------------------------------------------------

#: The two halves of a recovery, in the only order in which a failure of the
#: first leaves nothing of the second.
MIRROR_HALF = "mirror"
DATABASE_HALF = "database"


def build_bare_metal(parser, entry) -> None:
    """Declare the recovery's arguments. The parameters are unannotated on purpose.

    ``--target`` is required: the configured volume is the one place this verb
    can never point. ``--accept-replacement`` is the acknowledgment, since the
    recorded one died with the volume, and the engine refuses it without a
    terminal. No flag names an occupied target for replacement.
    """
    del entry
    parser.add_argument(
        "--target",
        required=True,
        metavar="DIRECTORY",
        help=(
            "the mounted replacement volume to recover onto; it must exist, hold "
            "no database, and not be the folder the lost volume left behind"
        ),
    )
    parser.add_argument(
        "--accept-replacement", action="store_true", dest="accept_replacement",
        help=(
            "accept that a whole library is written onto the target; refused "
            "without it, and refused with it when nobody is at a terminal"
        ),
    )
    parser.add_argument("--snapshot", default=None, metavar="STAMP", help=(
        "which dated off-machine snapshot to pull; the newest by default"
    ))
    parser.add_argument(
        "--snapshot-volume", default=None, dest="snapshot_volume", metavar="IDENTITY",
        help=(
            "the volume identity the snapshot and the mirror are expected to "
            "record, when it is not the one this installation remembers; used "
            "once, never recorded"
        ),
    )
    parser.add_argument("--dry-run", action="store_true", help=(
        "rehearse both halves and transfer nothing, under the same gates"
    ))
    parser.set_defaults(_handler=perform_bare_metal)


@dataclass(frozen=True, slots=True)
class BareMetalReport:
    """What one recovery did, a half at a time.

    ``mirror`` and ``database`` are the transfers of each half that completed.
    ``database_elsewhere`` is where the configured database lives when it was
    never on the lost volume, and ``None`` otherwise.
    """

    target: Path
    database_target: Path
    mirror: tuple[str, ...]
    database: tuple[str, ...]
    dry_run: bool
    absent: tuple[str, ...] = ()
    snapshot: str | None = None
    recorded_volume: str | None = None
    database_elsewhere: Path | None = None
    #: R-3307. What was let go of on the new drive, or None where nothing there called for it.
    pairs: PairsForgotten | None = None


def rerun_step(database_target: Path) -> str:
    """What a rerun needs after a failure that may have landed the database.

    The engine refuses only the fileset at ``database_target`` (R-592), and the
    session opened over a target holding none of it, so whatever is there
    arrived during this run and removing it loses nothing.
    """
    return (
        f"before running the recovery again, remove {database_target.name} and any "
        f"companion of it in {database_target.parent} if one is there, because a "
        f"target already holding this library's database is refused; whatever is "
        f"there arrived during this run, and the rerun transfers the database "
        f"again. Nothing else on the target needs removing"
    )


def _database_elsewhere(cfg: config.Config) -> Path | None:
    """The configured database's path when it is NOT under the library root.

    In that layout, rekordbox's default, the database was never on the volume
    that died, and rebasing it onto the target would recover a file nothing reads.
    """
    database = config.state_path("rekordbox_db", cfg)
    try:
        database.relative_to(cfg.library.root)
    except ValueError:
        return database
    return None


def _halves(decided: backup.RestorePlan) -> tuple[tuple[str, backup.RestorePlan], ...]:
    """One plan, read as the two halves it already holds. Nothing is re-planned.

    ``backup.run_restore`` runs every command before reading a return code, so
    spending the halves separately keeps a failed mirror from landing a database
    the rerun would then be refused over. Split by label, in the plan's order.
    """
    from cratekit.modules.tools import backup

    mirror = tuple(c for c in decided.commands if c.label == backup.RESTORE_MIRROR)
    database = tuple(c for c in decided.commands if c.label != backup.RESTORE_MIRROR)
    return (
        (MIRROR_HALF, replace(decided, commands=mirror)),
        (DATABASE_HALF, replace(decided, commands=database)),
    )


def _absence_unconfirmed(
    exc: session.AbsenceUnconfirmed, completed: Sequence[str], decided: backup.RestorePlan,
    *, dry_run: bool,
) -> session.AbsenceUnconfirmed:
    """The scan's refusal at the database half, saying what the mirror half left (U211)."""
    declared = exc.declared_cause
    steps = tuple(declared.remediation.steps)
    if not dry_run:
        steps = (*steps, rerun_step(decided.database_target))
    cause = replace(
        declared,
        remediation=replace(declared.remediation, steps=steps),
        message=(
            f"{declared.message}. The mirror half completed onto {decided.target} "
            f"and the database half was not attempted"
        ),
        detail={
            **dict(declared.detail or {}), "half": DATABASE_HALF,
            "completed_halves": list(completed), "target": str(decided.target),
        },
    )
    return session.AbsenceUnconfirmed(cause, exc.read)


def _half_failed(
    exc: backup.BackupRefused, half: str, *, completed: Sequence[str],
    decided: backup.RestorePlan, dry_run: bool,
) -> CratekitError:
    """A refusal from inside one half, saying which half and what is on the target.

    The reserved sentence for a failed transfer says companions were cleared and
    to rerun, which is false here, so the slug is kept and the sentence
    replaced; the engine's own rides in the detail. Only a real failure at the
    database half carries :func:`rerun_step`.
    """
    from cratekit.modules.tools import backup

    slug = str(exc.refusal)
    detail: dict[str, Any] = {
        "refusal": slug, "half": half, "completed_halves": list(completed),
        "target": str(decided.target), "dry_run": dry_run, "engine": exc.detail,
    }
    if exc.refusal is backup.Refusal.REKORDBOX_RUNNING:
        message = (
            f"{exc.detail} The mirror half completed onto {decided.target} and "
            f"the database half was not attempted."
        )
        steps: tuple[str, ...] = ("quit rekordbox and its background agent",)
    elif exc.refusal is not backup.Refusal.RESTORE_TRANSFER_FAILED:
        message = exc.detail
        steps = reservations.remediation_for(slug).steps
    elif dry_run:
        message = (
            f"the rehearsal's {half} half failed against the remote and nothing "
            f"was written to {decided.target}"
        )
        steps = ("check the remote is reachable, then rehearse again",)
    elif half == MIRROR_HALF:
        message = (
            f"the mirror half of the recovery onto {decided.target} failed part "
            f"way, and the database half was not attempted, so the target holds "
            f"no database from the snapshot"
        )
        steps = (
            "check the remote is reachable, then run the recovery again; what "
            "arrived stays and nothing needs removing first",
        )
    else:
        message = (
            f"the mirror half completed and the database half of the recovery "
            f"onto {decided.target} failed, so {decided.database_target.name} or "
            f"one of its companions may have arrived without the rest"
        )
        steps = ("do not open the library", "check the remote is reachable")
    if not dry_run and half == DATABASE_HALF:
        steps = (*steps, rerun_step(decided.database_target))
    return CratekitError(
        Cause(
            reason=slug,
            message=message,
            remediation=Remediation(
                remedy=None if steps else reservations.remediation_for(slug).remedy,
                steps=steps,
            ),
            origin=("modules.tools.backup", "session.restore_cli"),
            detail=detail,
        )
    )


def recover_under_bare_metal_session(
    cfg: config.Config, *, target: Path | str, accepted: bool, dry_run: bool = False,
    snapshot: str | None = None, snapshot_volume: str | None = None,
    terminal: object | None = None, identity_provider: object | None = None,
    mount_enumerator: object | None = None, mount_probe: object | None = None,
    runner: object | None = None, process_lister: object | None = None,
) -> BareMetalReport:
    """The mirror and the database, onto a replacement drive, inside ONE session.

    :func:`cratekit.core.restore.bare_metal_session` refuses, before its lock,
    unless the library is gone, the target is a real filesystem holding no
    database where this one lands, a person is at a terminal and ``accepted``
    is true. ``held.guard`` is the ``gates`` seam for both engine calls and
    ``held.authorises`` the only target path. rekordbox is asked about again
    before the database half, hours after the plan asked. A database that was
    never on the lost volume is not recovered; the mirror half runs alone. A
    rehearsal passes the same gates. What the playlist pairs the mirror brought
    remember of the lost database is let go of, as ``restore run`` does, once
    the snapshot's is down (R-3307).
    """
    from cratekit.modules.tools import backup

    with restore.bare_metal_session(
        cfg, target=target,
        acknowledged=accepted,
        terminal=terminal, identity_provider=identity_provider,
        mount_enumerator=mount_enumerator, mount_probe=mount_probe,
        # The recovered state is the replacement drive's (U975); a rehearsal
        # writes nothing.
        records_target_volume=not dry_run,
    ) as held:
        try:
            decided = backup.plan_restore(
                cfg, target=held.authorises, confirmed=True,
                snapshot=snapshot, snapshot_volume=snapshot_volume,
                include_mirror=True,
                # An outside share rides the database half, which is skipped
                # exactly when the share is outside (R-338).
                pull_share=False,
                gates=held.guard,
                **_seam("runner", runner), **_seam("process_lister", process_lister),
            )
        except backup.BackupRefused as exc:
            raise _refused(exc) from exc
        elsewhere = _database_elsewhere(cfg)
        # THE NEW DRIVE'S OWN PATHS, so no record of this machine's is ever opened (R-3307).
        landed = replace(
            cfg, library=replace(cfg.library, root=decided.target, db_path=decided.database_target)
        )
        forget = partial(
            _forget_recovered_pairs, ours=(cfg.library.volume_id, snapshot_volume),
            drive=held.volume,
        )
        ran_labels: dict[str, tuple[str, ...]] = {MIRROR_HALF: (), DATABASE_HALF: ()}
        completed: list[str] = []
        with _pairs_let_go_on_a_failure(landed, forget):
            for half, portion in _halves(decided):
                if half == DATABASE_HALF and elsewhere is not None:
                    continue
                try:
                    if half == DATABASE_HALF:
                        try:
                            running = backup.rekordbox_processes_running(lister=process_lister)
                        except session.AbsenceUnconfirmed as exc:
                            raise _absence_unconfirmed(
                                exc, completed, decided, dry_run=dry_run
                            ) from exc
                        if running:
                            raise backup.BackupRefused(
                                backup.Refusal.REKORDBOX_RUNNING,
                                f"{', '.join(running)} started while the mirror was "
                                f"arriving, and restoring a database underneath a "
                                f"live rekordbox replaces the file it holds open.",
                            )
                    ran = backup.run_restore(
                        portion,
                        cfg,
                        dry_run=dry_run,
                        gates=held.guard,
                        **_seam("runner", runner),
                    )
                except backup.BackupRefused as exc:
                    raise _half_failed(
                        exc, half, completed=tuple(completed), decided=decided, dry_run=dry_run
                    ) from exc
                # One result per command or a hard failure.
                ran_labels[half] = tuple(
                    command.label for command, _result in zip(portion.commands, ran, strict=True)
                )
                completed.append(half)
        forgotten = None if dry_run or elsewhere is not None else forget(landed)
        return BareMetalReport(
            target=decided.target, database_target=decided.database_target,
            mirror=ran_labels[MIRROR_HALF], database=ran_labels[DATABASE_HALF], dry_run=dry_run,
            absent=decided.absent_sidecars if elsewhere is None else (),
            snapshot=decided.snapshot, recorded_volume=decided.recorded_volume,
            database_elsewhere=elsewhere, pairs=forgotten,
        )


def _recovered(report: BareMetalReport) -> dict[str, Any]:
    """The recovery as a ``plan/1`` payload, one item per transfer, named by half.

    The digest is an identity only: this verb declares no gate.
    """
    items: list[dict[str, Any]] = [
        {"half": MIRROR_HALF, "transfer": label} for label in report.mirror
    ]
    items += [{"half": DATABASE_HALF, "transfer": label} for label in report.database]
    return {
        "digest": digest_of({
            "kind": "restore.bare-metal", "target": str(report.target),
            "snapshot": report.snapshot, "recorded_volume": report.recorded_volume,
            "dry_run": report.dry_run,
        }),
        "items": items,
        "totals": {
            "mirror_transfers": len(report.mirror), "database_transfers": len(report.database),
            "dry_run": report.dry_run, "absent_sidecars": list(report.absent),
            "snapshot": report.snapshot, "recorded_volume": report.recorded_volume,
            "target": str(report.target),
            # Where the database is, whichever half put it there.
            "database_target": str(report.database_elsewhere or report.database_target),
            # A boolean, not a slug shaped word, which would join the pinned census.
            "database_was_on_the_lost_volume": report.database_elsewhere is None,
            **({"playlist_pairs": report.pairs.to_json()} if report.pairs is not None else {}),
        },
        "chunk": None,
    }


def perform_bare_metal(ctx) -> Envelope:
    """Recover the mirror and the database onto the named replacement drive.

    No gate is asked: the flag is the explicit act. The path is made absolute
    and every judgement about it is the engine's.
    """
    cfg = load_config(("session.restore_cli",))
    report = recover_under_bare_metal_session(
        cfg, target=Path(ctx.args.target).expanduser().absolute(),
        accepted=ctx.args.accept_replacement,
        dry_run=ctx.args.dry_run, snapshot=ctx.args.snapshot,
        snapshot_volume=ctx.args.snapshot_volume,
    )
    warnings = report.pairs.warnings() if report.pairs is not None else ()
    return ctx.envelope(data=_recovered(report), warnings=warnings)


__all__ = [
    "DATABASE_HALF", "LISTING", "MIRROR_HALF", "BareMetalReport", "RestoreReport",
    "build_bare_metal", "build_list", "build_run", "list_restorable", "perform_bare_metal",
    "perform_restore", "recover_under_bare_metal_session", "rerun_step",
    "restore_under_one_session",
]
