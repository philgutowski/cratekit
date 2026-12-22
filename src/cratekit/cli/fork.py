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

Before the first of them, the drive is named as the person chose (U981): the
first drive's name, a new one, or its own, asked at a terminal or answered by
``--drive-name``. A rename runs after every check and before the fork record, and
the drive is found again by its identity, so every path the fork writes is under
its final mount, and every path the state stores under where it mounts once the
first drive is not attached.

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
import plistlib
import re
import subprocess
import sys
import unicodedata
from contextlib import nullcontext
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from enum import StrEnum
from pathlib import Path
from typing import TYPE_CHECKING, Any, Callable, Mapping

from cratekit.cli import exit_codes as reservations
from cratekit.cli import prompt
from cratekit.cli.output import Envelope, digest_of, load_config
from cratekit.core import config, library_identity, locations, preflight, session, session_ack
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

#: Builds the prompter the drive's name is asked through, the package's one
#: reader of standard input. A seam, as ``label.sync_cli.PROMPTER`` is.
PROMPTER: Callable[[], prompt.Prompter] = prompt.Prompter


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
    """What the music half never copies: the library's own excludes the backup
    mirror starts from (the database comes from the snapshot), but not a folder
    ``backup.exclude`` names, which a fork still copies (U1124), this library's
    state folder, its run
    sentinel and set workspaces, which the state half decides entry by entry, and
    the download staging, which holds the first person's unfiled downloads, with
    the folder beside it for copies a pass set aside (U1198)."""
    from cratekit.modules.tools import backup

    root = Path(cfg.library.root)
    patterns = list(backup.library_excludes(cfg))
    for path, folder in (
        (config.library_state_dir(cfg), True),
        (config.state_path("active_run_sentinel", cfg), False),
        (config.state_path("set_workspaces", cfg), True),
        (Path(cfg.paths.download_staging), True),
        (cfg.paths.set_aside, True),
    ):
        # The folder copies are set aside in is spelled resolved, as the root may not be.
        anchored = _under(path, root) or _under(path, root.resolve())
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
# What the fork's drive is called (U981)
# ---------------------------------------------------------------------------


class DriveAnswer(StrEnum):
    """What the second person's drive is called. A library is the drive it lives
    on, so the drive's name is the library's name as Finder and rekordbox show it."""

    #: The first drive's name, so rekordbox's stored paths match on the second
    #: Mac as they are and no ``library.location_prefix_map`` rule is needed.
    SOURCE = "source"
    #: A name the person types.
    NEW = "new"
    #: The name the drive already has; no rename.
    KEEP = "keep"


#: The flags that answer the question without a terminal, spelled once.
DRIVE_FLAG = "--drive-name"
NEW_NAME_FLAG = "--new-drive-name"

#: ``diskutil`` by its absolute path, so no directory on the search path stands in.
DISKUTIL = "/usr/sbin/diskutil"


@dataclass(frozen=True, slots=True)
class VolumeFacts:
    """A mounted volume's name, empty for a drive with no label, and its
    filesystem as ``diskutil`` spells it."""

    name: str
    filesystem: str | None


#: Reads a mounted volume's facts, or None when they cannot be read. A seam,
#: since the real read needs a mounted volume and ``diskutil``.
VolumeReader = Callable[[Path], "VolumeFacts | None"]


@dataclass(frozen=True, slots=True)
class RenameResult:
    """What one rename returned: its exit code and the tail of what it said."""

    returncode: int
    said: str


#: Renames the volume mounted at a path. A seam, so no test renames a volume.
VolumeRenamer = Callable[[Path, str], RenameResult]


def macos_volume_facts(path: Path) -> VolumeFacts | None:
    """The name and filesystem of the volume at ``path``, from ``diskutil info``.

    A subprocess with no shell; anything it cannot answer reads as None, since
    "cannot tell" refuses upstream where a rename needs the answer.
    """
    try:
        done = subprocess.run(
            [DISKUTIL, "info", "-plist", str(path)],
            capture_output=True, check=False, timeout=60,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if done.returncode != 0:
        return None
    try:
        facts = plistlib.loads(done.stdout)
    except Exception:  # noqa: BLE001 - a plist parser's failures are not a closed set
        return None
    if not isinstance(facts, dict):
        return None
    name = facts.get("VolumeName")
    if not isinstance(name, str):
        return None
    filesystem = facts.get("FilesystemType")
    return VolumeFacts(name=name, filesystem=filesystem if isinstance(filesystem, str) else None)


def no_volume_facts(path: Path) -> VolumeFacts | None:
    """No reader on this platform: every name reads as unknown."""
    del path
    return None


def default_volume_reader(platform: str | None = None) -> VolumeReader:
    """The volume reader for ``platform``, this one's by default."""
    return macos_volume_facts if (platform or sys.platform) == "darwin" else no_volume_facts


def diskutil_rename(mount: Path, name: str) -> RenameResult:
    """``diskutil rename MOUNT NAME``: a subprocess with no shell, the name one
    argument whatever it holds, its exit code and output read."""
    try:
        done = subprocess.run(
            [DISKUTIL, "rename", str(mount), name],
            capture_output=True, text=True, check=False, timeout=120,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return RenameResult(returncode=-1, said=str(exc) or type(exc).__name__)
    return RenameResult(
        returncode=done.returncode, said=(done.stderr or done.stdout or "").strip()[-400:]
    )


#: Characters a FAT or exFAT volume name cannot hold.
_FAT_RESERVED = frozenset('"*+,./:;<=>?[\\]|')
_EXFAT_RESERVED = frozenset('"*/:<>?\\|')


def name_problem(name: str, filesystem: str | None) -> str | None:
    """What is wrong with ``name`` as the name of a volume of ``filesystem``, or
    None when it is a legal one. The limits are ``diskutil``'s filesystems':
    255 bytes on APFS and Mac OS Extended, 11 UTF-16 characters on exFAT
    (``newfs_exfat(8)``), 11 on FAT. Any other filesystem, or one that cannot be
    read, refuses."""
    if not name.strip():
        return "it is empty"
    if name != name.strip():
        return "it begins or ends with a space"
    if ":" in name:
        return "it holds a colon, which macOS keeps as a separator in a volume's name"
    if "/" in name:
        return "it holds a slash, which would name a folder under the mount, not the drive"
    if any(ord(character) < 32 or ord(character) == 127 for character in name):
        return "it holds a control character"
    if name.startswith("."):
        return "it begins with a dot, which hides the drive in Finder"
    kind = (filesystem or "").lower()
    if kind in ("apfs", "hfs"):
        size = len(name.encode("utf-8"))
        if size > 255:
            return f"it is {size} bytes long, over the 255 a {kind} volume's name holds"
        return None
    if kind == "exfat":
        reserved = sorted(set(name) & _EXFAT_RESERVED)
        if reserved:
            return f"it holds {''.join(reserved)!r}, which an exFAT volume's name cannot"
        units = len(name.encode("utf-16-le")) // 2
        if units > 11:
            return f"it is {units} characters long, over the 11 an exFAT volume's name holds"
        return None
    if kind == "msdos":
        if not name.isascii():
            return "it holds a character outside ASCII, which a FAT volume's name cannot"
        reserved = sorted(set(name) & _FAT_RESERVED)
        if reserved:
            return f"it holds {''.join(reserved)!r}, which a FAT volume's name cannot"
        if len(name) > 11:
            return f"it is {len(name)} characters long, over the 11 a FAT volume's name holds"
        if name != name.upper():
            return "it holds lowercase letters, which a FAT volume's name keeps as capitals"
        return None
    return (
        f"the drive's filesystem is {filesystem or 'unreadable'}, not one whose naming "
        f"rules the fork knows (apfs, hfs, exfat, msdos)"
    )


@dataclass(frozen=True, slots=True)
class DriveName:
    """What the fork's drive is called: the answer, its name before and after,
    and whether a rename is part of the fork (run, or in a rehearsal, would run)."""

    answer: DriveAnswer
    before: str | None
    after: str | None
    rename: bool

    def recorded(self) -> dict[str, Any]:
        """The fork record's ``drive`` block."""
        return {
            "answer": str(self.answer), "before": self.before, "after": self.after,
            "renamed": self.rename,
        }


def _name_refused(refusal: str, message: str, *, steps: tuple[str, ...] = (),
                  **detail: object) -> Exception:
    """A refusal over the drive's name: the fork's cause, the stable ``refusal``
    in its detail, the flag named in its steps."""
    return _refused(message, steps=steps, refusal=refusal, **detail)


def same_name(left: str | None, right: str | None) -> bool:
    """Whether two spellings are one volume name: compared composed, since a
    filesystem may hand back decomposed what was typed composed."""
    if left is None or right is None:
        return left is right
    return unicodedata.normalize("NFC", left) == unicodedata.normalize("NFC", right)


def _shell_word(text: str) -> str:
    """``text`` as one word a POSIX shell reads back as it is, for a step a
    person pastes: single quoted, a single quote inside closed and escaped."""
    return "'" + text.replace("'", "'\\''") + "'"


def _shown(name: str | None) -> str:
    return repr(name) if name is not None else "unreadable here"


def _ask(prompter: prompt.Prompter, *, source: str | None, before: str | None
         ) -> tuple[DriveAnswer, str | None]:
    """The question at a terminal: the answer, and a typed name for ``new``."""
    chosen = prompter.choose(
        f"What is the second person's drive called? source takes the first drive's "
        f"name {_shown(source)}, so rekordbox's paths match with no remap; new takes a "
        f"name you type; keep leaves the drive's own name {_shown(before)}",
        tuple(str(answer) for answer in DriveAnswer),
        default=str(DriveAnswer.KEEP),
    )
    answer = DriveAnswer(chosen)
    if answer is not DriveAnswer.NEW:
        return answer, None
    return answer, prompter.ask("The drive's new name")


def decide_drive_name(
    *,
    target: Path,
    source_mount: Path,
    answer: str | None,
    new_name: str | None,
    reader: VolumeReader,
    platform: str,
    terminal: Callable[[], bool],
    prompter: Callable[[], prompt.Prompter],
) -> DriveName:
    """The drive's name for a fork begun now, before any write: from the flags,
    else asked at a terminal, else refused naming the flag."""
    target_facts = reader(target)
    source_facts = reader(source_mount)
    before = target_facts.name if target_facts is not None else None
    source_name = source_facts.name if source_facts is not None else None
    chosen = DriveAnswer(answer) if answer is not None else None
    if new_name is not None and chosen not in (None, DriveAnswer.NEW):
        raise _name_refused(
            "drive-name-conflict",
            f"{NEW_NAME_FLAG} names the drive only with {DRIVE_FLAG} new, and "
            f"{DRIVE_FLAG} {chosen} was given",
            steps=(f"drop {NEW_NAME_FLAG}, or answer {DRIVE_FLAG} new",),
        )
    if chosen is None and new_name is not None:
        chosen = DriveAnswer.NEW
    if chosen is None or (chosen is DriveAnswer.NEW and new_name is None):
        if not terminal():
            flag = DRIVE_FLAG if chosen is None else NEW_NAME_FLAG
            raise _name_refused(
                "drive-name-unanswered",
                f"what the second person's drive is called is asked at a terminal, and "
                f"nobody is at one; answer it with {flag}",
                steps=(
                    f"run the fork again with {DRIVE_FLAG} source (the first drive's name "
                    f"{_shown(source_name)}), {DRIVE_FLAG} new {NEW_NAME_FLAG} NAME, or "
                    f"{DRIVE_FLAG} keep (the drive's own name {_shown(before)})",
                ),
                flag=flag,
            )
        try:
            if chosen is None:
                chosen, new_name = _ask(prompter(), source=source_name, before=before)
            else:
                new_name = prompter().ask("The drive's new name")
        except prompt.PromptUnavailable as exc:
            raise _name_refused(
                "drive-name-unanswered",
                f"what the second person's drive is called was asked and not answered "
                f"({exc}); answer it with {DRIVE_FLAG}",
                steps=(f"run the fork again with {DRIVE_FLAG}",), flag=DRIVE_FLAG,
            ) from exc
    if chosen is DriveAnswer.KEEP:
        if platform == "darwin" and before is None:
            # Where the drive mounts once the first is not attached is read off
            # its name, so a name that cannot be read is not taken as no name.
            raise _name_refused(
                "drive-name-unreadable",
                f"the name of the drive at {target} could not be read, so where it "
                f"mounts once the first drive is not attached cannot be told",
                steps=("check the drive with diskutil info, then run the fork again",),
            )
        return DriveName(answer=chosen, before=before, after=before, rename=False)
    if platform != "darwin":
        raise _name_refused(
            "drive-rename-unsupported",
            f"a drive is renamed with diskutil on macOS only, and this is {platform}; "
            f"{DRIVE_FLAG} {chosen} cannot be done here",
            steps=(f"answer {DRIVE_FLAG} keep, or run the fork on a Mac",),
            platform=platform,
        )
    if target_facts is None:
        raise _name_refused(
            "drive-name-unreadable",
            f"the name and filesystem of the drive at {target} could not be read, so "
            f"whether it can take a name cannot be told",
            steps=("check the drive with diskutil info, then run the fork again",),
        )
    if chosen is DriveAnswer.SOURCE:
        if source_name is None:
            raise _name_refused(
                "drive-name-unreadable",
                f"the name of this library's drive at {source_mount} could not be read, "
                f"so the second drive cannot be given it",
                steps=(f"answer {DRIVE_FLAG} new {NEW_NAME_FLAG} NAME with that name",),
            )
        name = source_name
    else:
        name = str(new_name)
    problem = name_problem(name, target_facts.filesystem)
    if problem is not None:
        raise _name_refused(
            "drive-name-invalid",
            f"{name!r} cannot name the drive at {target}: {problem}",
            steps=(f"choose another name with {NEW_NAME_FLAG}, or answer {DRIVE_FLAG} keep",),
            name=name, problem=problem, filesystem=target_facts.filesystem,
        )
    return DriveName(answer=chosen, before=before, after=name,
                     rename=not same_name(name, before))


def resumed_drive_name(
    record: Mapping[str, Any], *, target: Path, answer: str | None, new_name: str | None,
    reader: VolumeReader,
) -> DriveName:
    """The drive's name for a fork being resumed: read off its record, never
    asked again, and the drive checked to carry it still. A fork begun before
    the question existed resumes as ``keep``."""
    facts = reader(target)
    now = facts.name if facts is not None else None
    block = record.get("drive")
    if block is None:
        return DriveName(answer=DriveAnswer.KEEP, before=now, after=now, rename=False)
    try:
        chosen = DriveAnswer(block["answer"])
        before, after, renamed = block["before"], block["after"], block["renamed"]
    except (TypeError, KeyError, ValueError) as exc:
        raise _name_refused(
            "drive-name-unreadable",
            f"the fork record on {target} names the drive's name in a shape that cannot "
            f"be read, so whether the drive still carries it cannot be told",
        ) from exc
    if (answer is not None and DriveAnswer(answer) is not chosen) or (
        new_name is not None and not same_name(new_name, after)
    ):
        raise _name_refused(
            "drive-name-already-chosen",
            f"the fork begun on {target} chose {DRIVE_FLAG} {chosen} (the drive named "
            f"{_shown(after)}), and a resumed fork keeps what it chose",
            steps=(f"run the fork again without {DRIVE_FLAG} and {NEW_NAME_FLAG}",),
        )
    if after is not None and now is None:
        raise _name_refused(
            "drive-name-unreadable",
            f"the fork begun on {target} named the drive {_shown(after)}, and its name "
            f"cannot be read now, so whether it still carries it cannot be told",
            steps=("check the drive with diskutil info, then run the fork again",),
        )
    if after is not None and not same_name(now, after):
        raise _name_refused(
            "drive-renamed-since",
            f"the fork begun on {target} named the drive {_shown(after)}, and it is "
            f"called {_shown(now)} now; a drive renamed since its fork began is not "
            f"resumed, since the paths the fork writes follow its name",
            steps=(f"rename the drive back to {_shown(after)}, then run the fork again",),
            expected=after, observed=now,
        )
    return DriveName(answer=chosen, before=before, after=after, rename=bool(renamed))


def rename_target(
    accepted: Target,
    drive: DriveName,
    *,
    source_identity: str,
    identity_of: preflight.IdentityProvider,
    mount_enumerator: preflight.MountEnumerator,
    renamer: VolumeRenamer,
    reader: VolumeReader,
) -> Path:
    """Rename the target and find it again by identity: where it is mounted now.

    The drive is asked its identity right before the rename, so the first
    drive is never the one renamed. Anything short of the one volume of the
    target's identity carrying the chosen name refuses, before any transfer.
    """
    name = str(drive.after)
    observed = identity_of(accepted.path)
    if observed is None or not preflight.same_identity(observed, accepted.identity) or (
        preflight.same_identity(observed, source_identity)
    ):
        raise _name_refused(
            "drive-rename-refused",
            f"the volume at {accepted.path} is {observed or 'of an unreadable identity'}, "
            f"not the second drive {accepted.identity} the fork accepted, so it is not "
            f"renamed; nothing was transferred",
            target=str(accepted.path),
        )
    result = renamer(accepted.path, name)
    if result.returncode != 0:
        raise _name_refused(
            "drive-rename-failed",
            f"diskutil rename of the drive at {accepted.path} to {name!r} exited "
            f"{result.returncode}, so the fork is not begun; nothing was transferred",
            steps=("read what diskutil said, then run the fork again",),
            returncode=result.returncode, said=result.said,
        )
    found = list(dict.fromkeys(
        Path(mount) for mount in mount_enumerator()
        if (seen := identity_of(Path(mount))) is not None
        and preflight.same_identity(seen, accepted.identity)
    ))
    if len(found) != 1:
        raise _name_refused(
            "drive-not-found-after-rename",
            f"after the rename to {name!r}, {len(found)} mounted volumes are of the second "
            f"drive's identity {accepted.identity}, so where it is mounted now cannot be "
            f"told; nothing was transferred",
            steps=("check the drive is mounted once, then run the fork again",),
            found=[str(mount) for mount in found],
        )
    where = found[0]
    facts = reader(where)
    if facts is None or not same_name(facts.name, name):
        raise _name_refused(
            "drive-name-not-taken",
            f"the drive was renamed to {name!r} and reads as "
            f"{_shown(facts.name if facts else None)} at {where}, so the fork is not "
            f"begun; nothing was transferred",
            steps=(f"choose a name the drive keeps as typed with {NEW_NAME_FLAG}",),
            expected=name, observed=facts.name if facts else None,
        )
    return where


def lasting_root(mount: Path, name: str | None, *, platform: str) -> Path:
    """Where the fork's library lives once the first drive is not attached.

    macOS mounts a drive whose name another mounted volume has under a suffixed
    path (``/Volumes/<name> 1`` beside ``/Volumes/<name>``); on the second Mac it
    mounts under the plain name. Only that suffixed form is read back to the
    plain one.
    """
    if platform != "darwin" or not name:
        return mount
    composed = unicodedata.normalize("NFC", name)
    if re.fullmatch(re.escape(composed) + r" [0-9]+", unicodedata.normalize("NFC", mount.name)):
        return mount.parent / name
    return mount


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
    cfg: config.Config, forked: config.Config, *, lasting: Path | None = None
) -> tuple[tuple[str, Path, bytes], ...]:
    """Every travelling entry this library holds, read and its paths moved,
    with where it lands: all of it before the first write, so a state the fork
    cannot carry refuses before the music and the database are on the target.

    The paths are moved onto ``lasting``, where the fork lives once the first
    drive is not attached, and land under ``forked``, where it is mounted now."""
    source = Path(cfg.library.root)
    target = Path(lasting) if lasting is not None else Path(forked.library.root)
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
        config.mkdir_mounted(landing.parent)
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
    drive: DriveName
    #: The fork's configuration as it lasts: rooted where the drive mounts once
    #: the first drive is not attached, never under a suffixed mount.
    lasting: config.Config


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
    drive_name: str | None = None,
    new_drive_name: str | None = None,
    volume_reader: VolumeReader | None = None,
    volume_renamer: VolumeRenamer | None = None,
    platform: str | None = None,
    terminal: Callable[[], bool] | None = None,
    prompter: Callable[[], prompt.Prompter] | None = None,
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
    system = platform or sys.platform
    read = volume_reader or default_volume_reader(system)
    if accepted.resuming:
        drive = resumed_drive_name(
            library_identity.fork_record(forked_config(cfg, accepted.path, accepted.identity))
            or {},
            target=accepted.path, answer=drive_name, new_name=new_drive_name, reader=read,
        )
    else:
        drive = decide_drive_name(
            target=accepted.path,
            source_mount=status.mount_point or preflight.containing_mount(Path(cfg.library.root)),
            answer=drive_name, new_name=new_drive_name, reader=read, platform=system,
            terminal=terminal or session_ack.has_controlling_terminal,
            prompter=prompter or PROMPTER,
        )
        # ASKED AGAIN after the question, which can wait minutes at a terminal: the
        # drive at the target is still the one the gates accepted.
        again = assert_fork_target(
            cfg, accepted.path, source_identity=source_identity,
            identity_provider=identity_provider, mount_probe=mount_probe,
        )
        if not preflight.same_identity(again.identity, accepted.identity) or again.resuming:
            raise _refused(
                f"the drive at {accepted.path} is {again.identity} now, not the drive "
                f"{accepted.identity} the fork accepted before asking its name"
                if not again.resuming else
                f"a fork of this library was begun on the drive at {accepted.path} while "
                f"its name was asked; run the fork again, which resumes that one",
                steps=("run the fork again with the second person's drive mounted",),
                target=str(accepted.path), observed_identity=again.identity,
            )
    first_mount = accepted.path
    forked = forked_config(cfg, accepted.path, accepted.identity)
    try:
        rclone = backup.rclone_path()
    except backup.BackupRefused as exc:
        raise _engine(exc, "the fork copies with rclone") from exc
    resolved = snapshot_for_fork(cfg, snapshot=snapshot, runner=run)
    held = lambda: nullcontext()  # noqa: E731 - the source's lock is held below

    def planned(where: Path) -> backup.RestorePlan:
        try:
            return backup.plan_restore(
                cfg, target=where, confirmed=True, snapshot=resolved.stamp,
                accept_unrecorded=False, include_mirror=False, pull_share=True,
                runner=run, process_lister=process_lister, gates=held,
            )
        except backup.BackupRefused as exc:
            raise _engine(exc, "the database half could not be planned") from exc

    def lasting_for(where: Path) -> config.Config:
        if drive.rename and drive.after and not accepted.resuming and where == first_mount:
            # Not renamed yet, in a rehearsal or before the rename: where the
            # drive mounts under its new name, which a rename never suffixes
            # once the first drive is not attached.
            return forked_config(cfg, where.parent / drive.after, accepted.identity)
        return forked_config(cfg, lasting_root(where, drive.after, platform=system),
                             accepted.identity)

    with session.session_lock(cfg):
        decided = planned(accepted.path)
        prepared = prepare_state(cfg, forked, lasting=lasting_for(accepted.path).library.root)
        if drive.rename and not dry_run and not accepted.resuming:
            # THE RENAME, after every check and before the first byte of the fork,
            # then the drive found again by identity and every check of the target
            # and the plan made again where it is mounted now.
            where = rename_target(
                accepted, drive, source_identity=source_identity,
                identity_of=identity_provider or preflight.default_identity_provider(),
                mount_enumerator=mount_enumerator or preflight.local_mount_points,
                renamer=volume_renamer or diskutil_rename, reader=read,
            )
            again = assert_fork_target(
                cfg, where, source_identity=source_identity,
                identity_provider=identity_provider, mount_probe=mount_probe,
            )
            if not preflight.same_identity(again.identity, accepted.identity) or again.resuming:
                raise _name_refused(
                    "drive-not-found-after-rename",
                    f"the volume found at {where} after the rename is not the empty second "
                    f"drive the fork accepted; nothing was transferred",
                    found=[str(where)],
                )
            accepted = again
            forked = forked_config(cfg, accepted.path, accepted.identity)
            decided = planned(accepted.path)
            prepared = prepare_state(
                cfg, forked, lasting=lasting_for(accepted.path).library.root
            )
        if not dry_run:
            library_identity.record_fork_started(
                forked, source_identity, now=now, drive=drive.recorded()
            )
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
                steps=(f"check the backup remote is reachable, then run the fork again "
                       f"with --target {_shell_word(str(accepted.path))}, which resumes it",),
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
            library_identity.record_fork_finished(forked, now=now, drive=drive.recorded())
    return ForkReport(
        target=accepted.path, identity=accepted.identity, snapshot=resolved.stamp,
        music=music, database=database, state=state, dry_run=dry_run,
        resumed=accepted.resuming, drive=drive, lasting=lasting_for(accepted.path),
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
        "check every gate and rehearse each transfer, writing nothing; renames nothing, "
        "and the JSON report says the name the drive would take"
    ))
    parser.add_argument(
        DRIVE_FLAG, dest="drive_name", default=None,
        choices=tuple(str(answer) for answer in DriveAnswer), help=(
            "what the second person's drive is called: source takes the first drive's "
            "name, so rekordbox's paths match with no remap; new takes the name given "
            "by --new-drive-name; keep leaves the drive's own name. Asked at a "
            "terminal when not given, and required without one"
        ),
    )
    parser.add_argument(NEW_NAME_FLAG, dest="new_drive_name", default=None, metavar="NAME",
                        help="the drive's new name, with --drive-name new (macOS only)")
    parser.set_defaults(_handler=perform_fork)


def _forked(report: ForkReport) -> dict[str, Any]:
    """The fork as a ``plan/1`` payload. The digest is an identity only."""
    items: list[dict[str, Any]] = [{"half": "music", "transfer": label} for label in report.music]
    items += [{"half": "database", "transfer": label} for label in report.database]
    items += [{"half": "state", "entry": key} for key in report.state]
    return {
        "digest": digest_of({
            "kind": "fork", "target": str(report.target), "snapshot": report.snapshot,
            "dry_run": report.dry_run, "drive": report.drive.after,
        }),
        "items": items,
        "totals": {
            "target": str(report.target), "target_identity": report.identity,
            "snapshot": report.snapshot, "dry_run": report.dry_run,
            "resumed": report.resumed, "state_entries": len(report.state),
            "finished": not report.dry_run,
            "drive_answer": str(report.drive.answer),
            "drive_name_before": report.drive.before,
            "drive_name_after": report.drive.after,
            # Whether a rename is part of this fork, and whether one ran.
            "drive_rename": report.drive.rename,
            "drive_renamed": report.drive.rename and (report.resumed or not report.dry_run),
            # Where the library lives once the first drive is not attached; the
            # target above is where it is mounted now.
            "library_root": str(report.lasting.library.root),
            "db_path": str(report.lasting.library.db_path),
        },
        "chunk": None,
    }


def perform_fork(ctx) -> Envelope:
    """Make the fork onto the named drive."""
    cfg = load_config(("cli.fork",))
    report = fork_library(
        cfg, target=Path(ctx.args.target).expanduser().absolute(),
        snapshot=ctx.args.snapshot, dry_run=ctx.args.dry_run,
        drive_name=ctx.args.drive_name, new_drive_name=ctx.args.new_drive_name,
    )
    return ctx.envelope(data=_forked(report))


__all__ = [
    "DISKUTIL", "DRIVE_FLAG", "FORK_CHECK", "FORK_COPY", "NEW_NAME_FLAG", "PROMPTER",
    "REWRITTEN", "DriveAnswer", "DriveName", "ForkReport", "RenameResult", "Target",
    "VolumeFacts", "VolumeReader", "VolumeRenamer", "assert_fork_target",
    "assert_snapshot_current", "build", "decide_drive_name", "default_volume_reader",
    "diskutil_rename", "fork_excludes", "fork_library", "forked_config",
    "last_database_write", "lasting_root", "macos_volume_facts", "name_problem",
    "no_volume_facts", "perform_fork", "prepare_state", "rename_target",
    "resumed_drive_name", "snapshot_for_fork", "travelling_entries", "write_state",
]
