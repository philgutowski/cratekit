"""``crate fork``: a second person's own library, made on a new drive from this one (U975).

Bare metal recovery's shape with the library present rather than gone. Four
halves, in the only order in which a stop leaves a target nobody can mistake for
finished:

1. the fork record, written IN PROGRESS before any other byte;
2. the music and rekordbox's own folder, copied off the live drive by the backup
   mirror's rclone plan and its excludes, plus this library's state folder, then
   checked by content;
3. the database, from a dated snapshot the backup took of THIS library, marked
   with its identity and taken since the database last changed, through the
   restore's own plan; the live database is never opened;
4. the state, filtered by each inventory entry's fork answer, with the paths a
   travelling entry stores moved onto the fork's root.

Then the fork's own volume record, and the fork record FINISHED, last. Every
check of the library, the target, the snapshot and the state runs before the
first write; a transfer that fails, rekordbox started, or the database changed
during the copy refuses after it and leaves the fork unfinished, which a rerun
resumes. Nothing on the source is written but its session lock, which keeps a
writer off it while the fork reads.

The backup module is imported where it is used, as the restore verbs do, so the
verb builds with the backup toggle off.
"""

from __future__ import annotations

import json
import re
from contextlib import nullcontext
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING, Any, Callable, Mapping

from cratekit.cli import exit_codes as reservations
from cratekit.cli.output import Envelope, digest_of, load_config
from cratekit.core import config, library_identity, locations, preflight, session
from cratekit.core.cause import Cause, CratekitError, Scope, refuse
from cratekit.core.exit_codes import Remedy

if TYPE_CHECKING:
    from cratekit.modules.tools import backup

#: The two command labels of the music half, spelled once.
FORK_COPY = "fork-copy"
FORK_CHECK = "fork-check"

#: Answers "is this directory the root of its own filesystem". A seam, since the
#: real answer needs a mounted volume.
MountProbe = Callable[[Path], bool]


def _refused(message: str, *, steps: tuple[str, ...] = (), remedy: Remedy | None = None,
             **detail: object) -> Exception:
    return refuse(
        "fork-refused", message, remedy=remedy, steps=steps, scope=Scope.RUN,
        origin=("cli.fork",), detail=dict(detail),
    )


#: The backup engine's refusals the fork carries under their own slug, since
#: their remedy is the same here; every other is the fork's own.
_CARRIED: frozenset[str] = frozenset({"rclone-missing", "rekordbox-running"})

#: What a refusal over the snapshot asks for: a fresh one of this library.
#: ``--check``, since a plain backup takes no snapshot of a database whose bytes
#: match the last one, which a restored database's do while its change time is new.
TAKE_A_BACKUP = (
    "take a fresh snapshot of this library with crate backup run --check, which "
    "snapshots the database whether or not it changed, with rekordbox quit, then run "
    "the fork again; it forks from the snapshot that backup takes",
)


def _engine(exc: backup.BackupRefused, context: str, *, steps: tuple[str, ...] = ()) -> Exception:
    """A refusal of the backup engine's, inside the fork."""
    slug = str(exc.refusal)
    if slug in _CARRIED:
        return CratekitError(
            Cause(
                reason=slug,
                message=f"{context}: {exc.detail}",
                remediation=reservations.remediation_for(slug),
                origin=("modules.tools.backup", "cli.fork"),
                detail={"refusal": slug},
            )
        )
    return _refused(f"{context}: {exc.detail}", steps=steps, refusal=slug)


# ---------------------------------------------------------------------------
# Where the fork lands
# ---------------------------------------------------------------------------


def forked_config(cfg: config.Config, target: Path, identity: str) -> config.Config:
    """This configuration rooted at ``target``: what every fork path is resolved from.

    Built with ``dataclasses.replace``, as the restore's rooted copy is, so no
    environment override relocates it. The database lands where the restore
    plan lands it.
    """
    from cratekit.modules.tools import backup

    library = replace(
        cfg.library,
        root=target,
        volume_id=identity,
        db_path=backup.database_target_for(cfg, target),
    )
    return replace(cfg, library=library)


def _under(path: Path, root: Path) -> str | None:
    """``path`` relative to ``root`` in rclone's anchored form, or None."""
    try:
        relative = path.relative_to(root)
    except ValueError:
        return None
    return "/" + relative.as_posix() if relative.parts else None


def fork_excludes(cfg: config.Config) -> tuple[str, ...]:
    """What the music half never copies: the backup mirror's own excludes (the
    database comes from the snapshot), this library's state folder, its run
    sentinel and set workspaces, which the state half decides entry by entry, and
    the download staging, which holds the first person's unfiled downloads."""
    from cratekit.modules.tools import backup

    root = Path(cfg.library.root)
    patterns = list(backup.mirror_excludes(cfg))
    for path, folder in (
        (config.library_state_dir(cfg), True),
        (config.state_path("active_run_sentinel", cfg), False),
        (config.state_path("set_workspaces", cfg), True),
        (Path(cfg.paths.download_staging), True),
    ):
        anchored = _under(path, root)
        if anchored is not None:
            patterns.append(anchored + "/**" if folder else anchored)
    return tuple(patterns)


@dataclass(frozen=True, slots=True)
class Target:
    """A target the gates accepted: where, whose volume, and whether a fork of
    this library already began there."""

    path: Path
    identity: str
    resuming: bool


def assert_fork_target(
    cfg: config.Config,
    target: Path | str,
    *,
    source_identity: str,
    identity_provider: preflight.IdentityProvider | None = None,
    mount_probe: MountProbe | None = None,
) -> Target:
    """Refuse a target that is not a mounted volume of its own, distinct by
    identity from this library's, holding no database where this one lands and no
    library state, unless it is this library's own unfinished fork. Reads only."""
    where = Path(target)
    if not where.is_dir():
        raise _refused(
            f"the fork target {where} is not a directory that exists",
            steps=("mount the second person's drive, then run the fork again",),
            target=str(where),
        )
    probe = mount_probe or preflight.is_mount_point
    if not probe(where):
        raise _refused(
            f"{where} is not a mounted volume, it is a folder on another one; a fork "
            f"is made on a drive of its own, which the second person takes away",
            steps=("name the mount point of the second person's drive",),
            target=str(where),
        )
    identity_of = identity_provider or preflight.default_identity_provider()
    observed = identity_of(where)
    if observed is None:
        raise _refused(
            f"the identity of the volume at {where} could not be read, so whether it is "
            f"this library's own drive cannot be told; a fork never writes onto a "
            f"volume it cannot tell from the source",
            target=str(where),
        )
    for known in (cfg.library.volume_id, source_identity):
        if known is not None and preflight.same_identity(known, observed):
            raise _refused(
                f"{where} is volume {observed}, the drive this library is on; a fork is "
                f"made on a different drive",
                steps=("name the second person's drive, not this library's",),
                target=str(where), observed_identity=observed,
            )
    forked = forked_config(cfg, where, observed)
    resuming = False
    if config.library_state_dir(forked).exists():
        record = library_identity.fork_record(forked)
        resuming = (
            record is not None
            and record.get("state") == library_identity.ForkState.IN_PROGRESS
            and preflight.same_identity(str(record.get("source", "")), source_identity)
        )
        if not resuming:
            raise _refused(
                f"{where} already holds library state at "
                f"{config.library_state_dir(forked)}, which is not an unfinished fork "
                f"of this library; a fork never writes over another library",
                steps=("name an empty drive, or one this library's fork was begun on",),
                target=str(where), holds=str(config.library_state_dir(forked)),
            )
    from cratekit.modules.tools import backup

    landing = backup.database_target_for(cfg, where)
    existing = [
        path for path in (landing, *(
            landing.with_name(landing.name + sidecar.suffix)
            for sidecar in config.state_file("rekordbox_db").sidecars
        )) if path.exists()
    ]
    if existing and not resuming:
        raise _refused(
            f"{where} already holds {existing[0].name} where this library's database "
            f"lands; a fork never replaces a database nobody named for replacement",
            steps=("name an empty drive",),
            target=str(where), holds=[str(path) for path in existing],
        )
    return Target(path=where, identity=observed, resuming=resuming)


# ---------------------------------------------------------------------------
# Which snapshot
# ---------------------------------------------------------------------------


def last_database_write(cfg: config.Config) -> datetime | None:
    """When the live database fileset last changed, read off the filesystem
    alone: the database is stat-ed, never opened. None when it is absent.

    The later of each file's modification time and its inode change time,
    whole seconds as a stamp is: a restore copies a file's old modification
    time back with it (``core.restore_perform``), and no copy can set the
    change time, which the restore moves to now.
    """
    from cratekit.modules.tools import backup

    seen = []
    for path in backup.database_fileset(cfg):
        try:
            facts = path.stat()
        except FileNotFoundError:
            continue
        seen.append(max(facts.st_mtime, facts.st_ctime))
    if not seen:
        return None
    return datetime.fromtimestamp(int(max(seen)), tz=timezone.utc)


def assert_snapshot_current(cfg: config.Config, stamp: str) -> None:
    """Refuse a snapshot older than the live database's last change. Asked
    before the first write and again before the fork is written finished."""
    from cratekit.modules.tools import backup

    written = last_database_write(cfg)
    if written is None:
        raise _refused(
            f"no database is at {config.state_path('rekordbox_db', cfg)}, so whether "
            f"the snapshot {stamp} is still this library's database cannot be told",
            steps=TAKE_A_BACKUP, snapshot=stamp,
        )
    if not backup.is_stamp(stamp) or backup.stamp_time(stamp) < written:
        raise _refused(
            f"the database changed at {written.isoformat()}, after the snapshot "
            f"{stamp} was taken, so the fork would miss what was written since",
            steps=TAKE_A_BACKUP,
            snapshot=stamp, database_written=written.isoformat(),
        )


def snapshot_for_fork(
    cfg: config.Config, *, snapshot: str | None, runner: backup.Runner
) -> backup.ResolvedSnapshot:
    """A dated snapshot of THIS library, marked with its identity, taken since the
    database last changed; anything else refuses and names the backup."""
    from cratekit.modules.tools import backup

    try:
        resolved = backup.resolve_snapshot(
            cfg, snapshot=snapshot, accept_unrecorded=False, runner=runner
        )
    except backup.BackupRefused as exc:
        raise _engine(
            exc, "no snapshot of this library's database can be forked from",
            steps=TAKE_A_BACKUP,
        ) from exc
    assert_snapshot_current(cfg, resolved.stamp)
    return resolved


# ---------------------------------------------------------------------------
# The state half
# ---------------------------------------------------------------------------


def _moved(text: str, source: Path, target: Path) -> str:
    """``text`` moved from under ``source`` to under ``target`` when it is a path
    there, else unchanged."""
    origin = locations.norm_for_compare(str(source)).rstrip("/")
    form = locations.norm_for_compare(text)
    if form == origin or form.startswith(origin + "/"):
        return str(target) + form[len(origin):]
    return text


def _moved_location(location: str, source: Path, target: Path) -> str:
    """A ``file://`` location moved the same way, re-encoded as rekordbox spells it."""
    if not locations.looks_like_location(location):
        return _moved(location, source, target)
    decoded = locations.location_to_path(location)
    moved = _moved(decoded, source, target)
    return location if moved == decoded else locations.location_url(moved)


def _moved_prose(text: str, source: Path, target: Path) -> str:
    """Every mention of ``source`` as a whole path in free text moved."""
    pattern = re.escape(locations.norm_for_compare(str(source))) + r"(?=/|\s|$|[,.;:)])"
    return re.sub(pattern, lambda _match: str(target), locations.norm_for_compare(text))


def _routing_intents(document: Any, source: Path, target: Path) -> Any:
    """Each intent's location moved, and its track key with it, since the key is
    a digest of the location (``write.routing_pass.track_id``)."""
    import hashlib

    for intent in document.get("intents", ()):
        old = str(intent.get("location", ""))
        new = _moved_location(old, source, target)
        if new == old:
            continue
        intent["location"] = new
        digest = hashlib.sha256(locations.location_to_path(old).encode("utf-8")).hexdigest()
        if intent.get("track") == digest:
            intent["track"] = hashlib.sha256(
                locations.location_to_path(new).encode("utf-8")
            ).hexdigest()
    return document


def _decisions(document: Any) -> list[dict[str, Any]]:
    return [d for d in document.get("decisions", ()) if isinstance(d, dict)]


def _declines(document: Any, source: Path, target: Path) -> Any:
    """The resolved path moved. ``recorded`` is rekordbox's own ``FolderPath``,
    which matches the database's row and resolves through the prefix rule, so it
    is left as stored."""
    for decision in _decisions(document):
        payload = decision.get("payload")
        if isinstance(payload, dict) and isinstance(payload.get("resolved"), str):
            payload["resolved"] = _moved(payload["resolved"], source, target)
    return document


def _tombstones(document: Any, source: Path, target: Path) -> Any:
    """Where a removed file was trashed is emptied: the file is in the first
    person's Trash, which the fork never copies, so the fork moved none."""
    del source, target
    for decision in _decisions(document):
        payload = decision.get("payload")
        if isinstance(payload, dict) and payload.get("trashed_to"):
            payload["trashed_to"] = ""
    return document


def _calibration(document: Any, source: Path, target: Path) -> Any:
    """The note names the folder it was fitted over; moved with the library."""
    if isinstance(document.get("note"), str):
        document["note"] = _moved_prose(document["note"], source, target)
    return document


#: The travelling entries that store a path, each with how the fork moves it. An
#: entry not named here stores none; ``tests/test_fork.py`` holds every
#: travelling entry to one answer or the other.
REWRITTEN: Mapping[str, Callable[[Any, Path, Path], Any]] = {
    "routing_intents": _routing_intents,
    "declines": _declines,
    "tombstones": _tombstones,
    "energy_calibration": _calibration,
    "vocal_calibration": _calibration,
}


def travelling_entries() -> tuple[config.StateFile, ...]:
    """The library entries the state half copies: every one that travels, but the
    database, which comes from the snapshot."""
    return tuple(
        entry for entry in config.STATE_FILES
        if entry.root is config.StateRoot.LIBRARY
        and entry.fork is config.ForkAnswer.TRAVELS
        and entry.key != "rekordbox_db"
    )


def _carried(key: str, raw: bytes, source: Path, target: Path) -> bytes:
    rewrite = REWRITTEN.get(key)
    if rewrite is None:
        return raw
    try:
        document = json.loads(raw.decode("utf-8"))
        moved = rewrite(document, source, target)
    except (UnicodeDecodeError, ValueError, AttributeError, TypeError, KeyError) as exc:
        raise _refused(
            f"the {key} state of this library could not be read in the shape it is "
            f"written in, so the paths it stores cannot be moved onto the fork; this run "
            f"wrote nothing to the target",
            entry=key,
        ) from exc
    return (json.dumps(moved, indent=2, sort_keys=True) + "\n").encode("utf-8")


def prepare_state(
    cfg: config.Config, forked: config.Config
) -> tuple[tuple[str, Path, bytes], ...]:
    """Every travelling entry this library holds, read and its paths moved,
    with where it lands: all of it before the first write, so a state the fork
    cannot carry refuses before the music and the database are on the target."""
    source, target = Path(cfg.library.root), Path(forked.library.root)
    prepared = []
    for entry in travelling_entries():
        if entry.medium is not config.Medium.FILE:
            raise _refused(
                f"the travelling entry {entry.key} is not a file, and the fork copies "
                f"files only; this is a defect in the inventory",
                remedy=Remedy.REPORT_DEFECT, entry=entry.key,
            )
        origin = config.state_path(entry.key, cfg)
        try:
            raw = origin.read_bytes()
        except FileNotFoundError:
            continue
        landing = config.state_path(entry.key, forked)
        prepared.append((entry.key, landing, _carried(entry.key, raw, source, target)))
    return tuple(prepared)


def write_state(prepared: tuple[tuple[str, Path, bytes], ...]) -> tuple[str, ...]:
    """The prepared state, onto the fork; the keys carried."""
    for _key, landing, payload in prepared:
        landing.parent.mkdir(parents=True, exist_ok=True)
        config.atomic_write_bytes(payload, landing)
    return tuple(key for key, _landing, _payload in prepared)


# ---------------------------------------------------------------------------
# The fork
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class ForkReport:
    """What one fork did."""

    target: Path
    identity: str
    snapshot: str
    music: tuple[str, ...]
    database: tuple[str, ...]
    state: tuple[str, ...]
    dry_run: bool
    resumed: bool


def _music_commands(cfg: config.Config, target: Path, rclone: str) -> tuple[backup.Command, ...]:
    from cratekit.modules.tools import backup

    excludes = backup.exclude_args(fork_excludes(cfg))
    source = str(cfg.library.root)
    return (
        backup.Command(
            label=FORK_COPY,
            argv=(rclone, "copy", source, str(target), *excludes,
                  "--transfers", "8", "--checkers", "16"),
        ),
        # By content, one way: every file of the source is on the target and
        # hashes the same.
        backup.Command(
            label=FORK_CHECK,
            argv=(rclone, "check", source, str(target), "--one-way", *excludes,
                  "--checkers", "16"),
        ),
    )


def _run_music(
    commands: tuple[backup.Command, ...], *, runner: backup.Runner, dry_run: bool
) -> tuple[str, ...]:
    from cratekit.modules.tools import backup

    ran = []
    for command in commands:
        if dry_run and command.label == FORK_CHECK:
            # A rehearsal copied nothing, so there is nothing to check.
            continue
        # Its own flag, not ``backup.dry_run_argv``, which neutralizes only the
        # backup's labels and would run this copy for real.
        argv = (*command.argv, "--dry-run") if dry_run else command.argv
        result = runner(backup.Command(label=command.label, argv=argv))
        if result.returncode != 0:
            said = (result.stderr or result.stdout or "").strip()[-400:]
            raise _refused(
                (
                    f"the music half's {command.label} exited {result.returncode}, so "
                    f"the fork onto {command.argv[3]} is unfinished and is not used; run "
                    f"the fork again, which resumes it"
                    if command.label == FORK_COPY
                    else f"the music on {command.argv[3]} does not match this library's "
                    f"by content (rclone check exited {result.returncode}), so the fork "
                    f"is unfinished and is not used; run the fork again, which copies "
                    f"what differs"
                ),
                label=command.label, returncode=result.returncode, said=said,
            )
        ran.append(command.label)
    return tuple(ran)


def fork_library(
    cfg: config.Config,
    *,
    target: Path | str,
    snapshot: str | None = None,
    dry_run: bool = False,
    runner: backup.Runner | None = None,
    identity_provider: preflight.IdentityProvider | None = None,
    mount_enumerator: preflight.MountEnumerator | None = None,
    mount_probe: MountProbe | None = None,
    process_lister: backup.ProcessLister | None = None,
    now: datetime | None = None,
) -> ForkReport:
    """Make the fork on ``target``.

    Every check of the library, the target, the snapshot and the state comes
    before the first write. What can still refuse after it, a failed transfer,
    rekordbox started or the database changed during the copy, leaves the fork
    unfinished, which a rerun resumes.
    """
    from cratekit.modules.tools import backup

    run = runner or backup.subprocess_runner
    # THE LIBRARY IS PRESENT, BY IDENTITY, AND ITS OWN: a fork of a copy made
    # without the verb would carry another library on.
    status = session.assert_volume_identity(
        cfg, identity_provider=identity_provider, mount_enumerator=mount_enumerator
    )
    source_identity = status.observed_identity or cfg.library.volume_id
    library_identity.assert_library_belongs_here(cfg, source_identity)
    accepted = assert_fork_target(
        cfg, target, source_identity=source_identity,
        identity_provider=identity_provider, mount_probe=mount_probe,
    )
    forked = forked_config(cfg, accepted.path, accepted.identity)
    try:
        rclone = backup.rclone_path()
    except backup.BackupRefused as exc:
        raise _engine(exc, "the fork copies with rclone") from exc
    resolved = snapshot_for_fork(cfg, snapshot=snapshot, runner=run)
    held = lambda: nullcontext()  # noqa: E731 - the source's lock is held below
    with session.session_lock(cfg):
        try:
            decided = backup.plan_restore(
                cfg, target=accepted.path, confirmed=True, snapshot=resolved.stamp,
                accept_unrecorded=False, include_mirror=False, pull_share=True,
                runner=run, process_lister=process_lister, gates=held,
            )
        except backup.BackupRefused as exc:
            raise _engine(exc, "the database half could not be planned") from exc
        prepared = prepare_state(cfg, forked)
        if not dry_run:
            library_identity.record_fork_started(forked, source_identity, now=now)
        music = _run_music(_music_commands(cfg, accepted.path, rclone), runner=run,
                           dry_run=dry_run)
        try:
            # ASKED AGAIN, hours after the plan asked, as the recovery asks.
            running = backup.rekordbox_processes_running(lister=process_lister)
            if running:
                raise backup.BackupRefused(
                    backup.Refusal.REKORDBOX_RUNNING,
                    f"{', '.join(running)} started while the music was copied, and the "
                    f"database it writes is the one this fork comes from.",
                )
            ran = backup.run_restore(decided, cfg, runner=run, dry_run=dry_run, gates=held)
        except backup.BackupRefused as exc:
            raise _engine(
                exc, "the database half failed, so the fork is unfinished and is not used",
                steps=("check the backup remote is reachable, then run the fork again, which "
                       "resumes it",),
            ) from exc
        database = tuple(
            command.label for command, _result in zip(decided.commands, ran, strict=True)
        )
        state = tuple(key for key, _landing, _payload in prepared)
        if not dry_run:
            write_state(prepared)
            # The database is asked again too: written during the copy, the
            # snapshot is no longer this library's latest, and the fork stays
            # unfinished.
            assert_snapshot_current(cfg, resolved.stamp)
            library_identity.record_volume(forked, accepted.identity, now=now)
            # LAST: nothing that passes for a finished fork exists before this.
            library_identity.record_fork_finished(forked, now=now)
    return ForkReport(
        target=accepted.path, identity=accepted.identity, snapshot=resolved.stamp,
        music=music, database=database, state=state, dry_run=dry_run,
        resumed=accepted.resuming,
    )


# ---------------------------------------------------------------------------
# The verb
# ---------------------------------------------------------------------------


def build(parser, entry) -> None:
    """Declare the fork's arguments. The parameters are unannotated on purpose."""
    del entry
    parser.add_argument(
        "--target", required=True, metavar="DIRECTORY",
        help=(
            "the mounted drive the second person's library is made on; a volume of its "
            "own, not this library's, holding no rekordbox database and no library state"
        ),
    )
    parser.add_argument("--snapshot", default=None, metavar="STAMP", help=(
        "which dated database snapshot of this library to fork from; the newest marked "
        "with this library's identity by default"
    ))
    parser.add_argument("--dry-run", action="store_true", help=(
        "check every gate and rehearse each transfer, writing nothing"
    ))
    parser.set_defaults(_handler=perform_fork)


def _forked(report: ForkReport) -> dict[str, Any]:
    """The fork as a ``plan/1`` payload. The digest is an identity only."""
    items: list[dict[str, Any]] = [{"half": "music", "transfer": label} for label in report.music]
    items += [{"half": "database", "transfer": label} for label in report.database]
    items += [{"half": "state", "entry": key} for key in report.state]
    return {
        "digest": digest_of({
            "kind": "fork", "target": str(report.target), "snapshot": report.snapshot,
            "dry_run": report.dry_run,
        }),
        "items": items,
        "totals": {
            "target": str(report.target), "target_identity": report.identity,
            "snapshot": report.snapshot, "dry_run": report.dry_run,
            "resumed": report.resumed, "state_entries": len(report.state),
            "finished": not report.dry_run,
        },
        "chunk": None,
    }


def perform_fork(ctx) -> Envelope:
    """Make the fork onto the named drive."""
    cfg = load_config(("cli.fork",))
    report = fork_library(
        cfg, target=Path(ctx.args.target).expanduser().absolute(),
        snapshot=ctx.args.snapshot, dry_run=ctx.args.dry_run,
    )
    return ctx.envelope(data=_forked(report))


__all__ = [
    "FORK_CHECK", "FORK_COPY", "REWRITTEN", "ForkReport", "Target", "assert_fork_target",
    "assert_snapshot_current", "build", "fork_excludes", "fork_library", "forked_config",
    "last_database_write", "perform_fork", "prepare_state", "snapshot_for_fork",
    "travelling_entries", "write_state",
]
