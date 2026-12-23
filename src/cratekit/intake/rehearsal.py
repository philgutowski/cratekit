"""A rehearsal of a gated database write, on a scratch area of its own (U162).

Each :class:`Area` is per run and never shared, its moved files CLONED and never
linked, so no live ledger or file is reached; the ISRC cache (U206) and provider
gate (U278) stay live, and the rekordbox version record is carried in as a copy
(U1099). :func:`assert_untouched` proves the live library unmoved, the database by
its content and never by its files (U1209, :mod:`cratekit.intake.rehearsal_content`),
and a watched folder by its listing, what another verb did meanwhile told apart
(R-2971, R-2987, R-3000).
"""

from __future__ import annotations

import dataclasses
import json
import logging
import os
import re
import shutil
import subprocess
import sys
import unicodedata
from collections.abc import Iterable, Iterator, Mapping
from contextlib import contextmanager, suppress
from datetime import UTC, datetime
from pathlib import Path
from stat import S_ISDIR
from typing import Any

from cratekit.core import config, locations, rb_writer
from cratekit.core.cause import CratekitError, refuse
from cratekit.core.exit_codes import Remedy
from cratekit.intake.rehearsal_content import committed_content

_ORIGIN = ("core", "rehearsal")

#: The live database moved while a rehearsal ran (U1209): not a gate's code, so a
#: chain that rehearses stops on it and says why rather than wait for an answer.
LIBRARY_MOVED = "rehearsal-library-moved"

logger = logging.getLogger(__name__)

#: Never copied: the database (its own file set), locks (held on an inode), the
#: active run sentinel, and histories such as the snapshots and rehearsal areas.
_NOT_COPIED = frozenset(
    {
        "rekordbox_db",
        "active_run_sentinel",
        "session_log",
        "snapshots",
        "decision_store_locks",
        "adoption_locks",
        "mirror_plans",
        "set_workspaces",
        "rehearsal_areas",
    }
)

#: The installation entries a rehearsal reads as the live installation holds
#: them, copied into the area's own installation state (U1099). The version
#: record (``rb_versions.STATE_KEY``) is the one a write intent open reads to
#: accept the database (``rb_versions.admit``); no other is: the pin and its date
#: are the config the area writes, the binding's key is the keychain, and the
#: ISRC cache and provider gate stay live by their own pointers (U206, U278).
INSTALLATION_CARRIED = ("rekordbox_versions",)


@dataclasses.dataclass(frozen=True, slots=True)
class Area:
    """One rehearsal's scratch area, its two halves, and the config that points at them."""

    #: The run the rehearsal belongs to, as the run record names it.
    run_id: str
    #: The library volume half, beside the library so a clone stays a clone.
    volume: Path
    #: The local state disk half, where locks and run records belong.
    local: Path
    #: The database copy the rehearsal opens.
    database: Path
    #: The config the rehearsal runs under, every library path redirected.
    cfg: config.Config

    @property
    def staging(self) -> Path:
        """Where the files a verb moves are cloned to."""
        return self.volume / "staging"

    @property
    def paths(self) -> tuple[Path, ...]:
        """Both halves, the way a refusal names an area it kept."""
        return (self.volume, self.local)


def slug(run_id: str) -> str:
    """A run id as a folder name every volume accepts (exFAT refuses a colon)."""
    return re.sub(r"[^A-Za-z0-9-]+", "-", run_id).strip("-") or "run"


def volume_root(cfg: config.Config) -> Path:
    """Where every rehearsal's volume half lives, under the library state directory."""
    return config.state_path("rehearsal_areas", cfg)


def local_root() -> Path:
    """Where every rehearsal's local half and record lives."""
    return config.state_path("rehearsals")


def clone(source: Path, destination: Path) -> None:
    """A clone of ``source`` where the volume clones, else its bytes, NEVER A HARD LINK."""
    config.mkdir_mounted(destination.parent)
    if sys.platform == "darwin":
        done = subprocess.run(
            ["/bin/cp", "-c", "-p", str(source), str(destination)],
            capture_output=True,
            check=False,
        )
        if done.returncode == 0:
            return
        destination.unlink(missing_ok=True)
    shutil.copy2(source, destination)


def open_area(
    cfg: config.Config,
    run_id: str,
    *,
    files: Iterable[Path] = (),
    staging: Path | None = None,
    history: bool = False,
) -> Area:
    """Make the run's scratch area and copy into it what a rehearsal reads.

    ``history`` carries the session log too (U1138), for a verb whose scope a
    landing's session record names; it is a copy, so what the rehearsal
    records goes with the area. REFUSES WHILE REKORDBOX OR ITS AGENT IS
    RUNNING, as the copy would be torn, and REFUSES AN AREA THAT EXISTS, since
    an area is never shared.
    """
    rb_writer.assert_rekordbox_closed("copying the database for a rehearsal")
    live = rb_writer.live_db_path(cfg)
    rb_writer.require_present(live)
    name = slug(run_id)
    volume = volume_root(cfg) / name
    local = local_root() / name
    for path in (volume, local):
        if path.exists():
            raise refuse(
                "output-exists",
                f"a rehearsal area for run {run_id} already exists at {path}; an area "
                f"belongs to one rehearsal, so nothing was copied",
                origin=_ORIGIN,
                detail={"area": str(path), "run_id": run_id},
            )
    made: list[Path] = []
    try:
        for path in (volume, local):
            config.mkdir_mounted(path, exist_ok=False)
            made.append(path)
        (volume / "db").mkdir()
        database = rb_writer.copy_file_set(live, volume / "db")
        relative = volume.relative_to(cfg.library.root)
        library = dataclasses.replace(
            cfg.library,
            db_path=database,
            state_dirname=str(relative / "state"),
            music_dir=str(relative / cfg.library.music_dir),
        )
        paths = (
            dataclasses.replace(cfg.paths, download_staging=volume / "staging")
            if staging is not None
            else cfg.paths
        )
        redirected_cfg = dataclasses.replace(cfg, library=library, paths=paths)
        _copy_library_state(cfg, redirected_cfg, history=history)
        (volume / "staging").mkdir()
        for one in files:
            clone(one, volume / "staging" / one.name)
        (local / "config").mkdir()
        (local / "state").mkdir()
        # A NEW DOCUMENT IN A NEW FOLDER, so the locked cycle has nothing to erase.
        config.update(
            lambda _absent: redirected_cfg.to_toml_dict(),
            local / "config" / config.CONFIG_FILENAME,
        )
        area = Area(run_id=run_id, volume=volume, local=local, database=database, cfg=redirected_cfg)
        _carry_installation_state(area)
    except BaseException:
        for path in made:
            shutil.rmtree(path, ignore_errors=True)
        raise
    return area


#: The library state history a rehearsal may carry when asked (U1138).
HISTORY = "session_log"


def _copy_library_state(
    cfg: config.Config, redirected: config.Config, *, history: bool = False
) -> None:
    """Copy the library state a rehearsal reads, and none of what it must not share."""
    live_root = config.library_state_dir(cfg)
    for entry in config.STATE_FILES:
        if entry.root is not config.StateRoot.LIBRARY or not entry.relative:
            continue
        carried = history and entry.key == HISTORY
        if (entry.key in _NOT_COPIED and not carried) or entry.key.endswith("_lock"):
            continue
        found = config.state_path(entry.key, cfg)
        if not found.is_relative_to(live_root):
            continue
        target = config.state_path(entry.key, redirected)
        if entry.medium is config.Medium.DIRECTORY:
            if found.is_dir():
                shutil.copytree(found, target)
        elif found.is_file():
            config.mkdir_mounted(target.parent)
            shutil.copy2(found, target)


def _carry_installation_state(area: Area) -> None:
    """Copy each carried installation entry to where the area's own installation state holds it.

    THE LIVE FILE IS ONLY READ, and what the rehearsal writes to its copy (a
    probe's acceptance, a confirmation, a first baseline) goes with the area.
    An entry live lacks is not made, so the area refuses as live does. One that
    cannot be read is not carried either, and warns: under the pin live reads
    the record only after a commit, and only warns then, so refusing the area
    would block a rehearsal live lets through; off the pin both refuse, the
    area for no record rather than an unreadable one (U1099).
    """
    found: dict[str, bytes] = {}
    for key in INSTALLATION_CARRIED:
        path = config.state_path(key)
        try:
            found[key] = path.read_bytes()
        except FileNotFoundError:
            continue
        except OSError as exc:
            logger.warning("%s could not be read, so the rehearsal carries none: %s", path, exc)
    with redirected(area):
        for key, data in found.items():
            config.atomic_write_bytes(data, config.state_path(key))


#: The areas whose body is running now, innermost last (U1194).
_RUNNING: list[Area] = []


def running() -> bool:
    """Whether a rehearsal's own body is running in this process now."""
    return bool(_RUNNING)


def assert_on_copy(db: Any, *, doing: str) -> None:
    """Refuse ``db`` unless it is open on the copy of the rehearsal running now (U1194).

    A write that leaves a live half out, as a shelve that renames no folder, is
    a rehearsal's alone, so it asks here rather than trust a flag its caller passed.
    """
    opened = rb_writer.handle_path(db)
    if _RUNNING and opened and Path(opened).resolve() == _RUNNING[-1].database.resolve():
        return
    raise refuse(
        "internal-error",
        f"{doing} was asked for on {opened or 'a handle that names no file'}, which is not "
        f"the copy of a rehearsal running now, so nothing was written; this is a defect, "
        f"report it",
        remedy=Remedy.REPORT_DEFECT,
        origin=_ORIGIN,
        detail={"database": opened},
    )


@contextmanager
def redirected(area: Area) -> Iterator[config.Config]:
    """Run the body with config and installation state pointed into the area.

    Restored on the way out; the ISRC cache and provider gate stay live (U206, U278).
    """
    keys = (config.ENV_CONFIG_DIR, config.ENV_STATE_DIR, config.ENV_ISRC_CACHE_DIR)
    saved = {key: os.environ.get(key) for key in keys}
    # THE ISRC ANSWERS STAY LIVE (U206), resolved before the state moves; they mark nothing done.
    os.environ[config.ENV_ISRC_CACHE_DIR] = saved[config.ENV_ISRC_CACHE_DIR] or str(
        config.state_path("isrc_cache").parent
    )
    os.environ[config.ENV_CONFIG_DIR] = str(area.local / "config")
    os.environ[config.ENV_STATE_DIR] = str(area.local / "state")
    config.reset_cache()
    _RUNNING.append(area)
    try:
        yield area.cfg
    finally:
        _RUNNING.pop()
        for key, value in saved.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        config.reset_cache()


def open_copy(area: Area) -> Any:
    """A write intent handle on the area's database, opened under the area's installation state.

    So the version check reads the area's copy of the record, and a probe's
    acceptance or refusal is written there, NEVER TO THE LIVE RECORD (U1099).
    """
    with redirected(area):
        return rb_writer.open_db(area.database, require_closed=True, cfg=area.cfg)


def assert_copy_sound(database: Path, *, origin: tuple[str, ...], after: str) -> None:
    """Refuse a rehearsal's database copy that fails SQLite's integrity check ``after`` its write.

    The check copies to the temporary volume, so its room is measured first and
    no room is never named a failed check (R-1677).
    """
    from cratekit.core import session  # noqa: PLC0415 - the session spine, read at the check

    session.assert_room_for_check(database)
    try:
        sound = rb_writer.integrity_ok(database, raise_copy_failure=True)
    except rb_writer.IntegrityCheckCopyFailed as failed:
        no_room = session.check_had_no_room(failed, origin=origin)
        if no_room is not None:
            raise no_room from failed
        sound = False
    if not sound:
        raise refuse(
            "snapshot-integrity-failed",
            f"the database copy {database} fails SQLite's integrity check after {after}",
            origin=origin,
            detail={"database": str(database)},
        )


def remove(area: Area) -> None:
    """Take the area away, both halves."""
    for path in area.paths:
        shutil.rmtree(path, ignore_errors=True)


# The live library, before and after


#: One entry of a folder: its name, size, time, inode and whether it is a folder.
_Entry = tuple[str, int, int, int, bool]

#: A folder's entries.
Listing = tuple[_Entry, ...]


@dataclasses.dataclass(frozen=True, slots=True)
class Witness:
    """What the live library looked like before a rehearsal, to be asked again after."""

    database: Path
    #: What the database holds, by :func:`committed_content`; ``None`` where there is no file.
    content: str | None
    folders: tuple[tuple[str, Listing | None], ...]
    #: Each folder directly in one of ``folders``, NEVER REFUSED FOR ITSELF: what it
    #: held says whether another verb alone moved the time ``folders`` lists it by.
    within: Mapping[str, Listing | None]
    #: The library whose session log and prefix map say what another verb did.
    cfg: config.Config
    #: The live session log's records, ``None`` where it could not be read.
    log: frozenset[tuple[str, int, int]] | None
    #: Each file a removal in that log named already, so a pass that adds to its
    #: record while the rehearsal runs names none of them anew (R-2987).
    removed: frozenset[str] = frozenset()
    #: Each step the journal of verbs that keep no record held already, which says nothing of
    #: what moved since (R-3013); ``None`` where it could not be read, so no step in it does.
    noted: frozenset[Any] | None = frozenset()


def _listed(folder: Path) -> Listing | None:
    if not folder.is_dir():
        return None
    rows = []
    for entry in sorted(folder.iterdir(), key=lambda p: p.name):
        stat = entry.lstat()
        rows.append(
            (entry.name, stat.st_size, stat.st_mtime_ns, stat.st_ino, S_ISDIR(stat.st_mode))
        )
    return tuple(rows)


def _within(folder: str, listed: Mapping[str, Listing | None]) -> dict[str, Listing | None]:
    """The listing of each folder directly in ``folder``, taken from ``listed`` where it is there.

    ONE THAT CANNOT BE READ IS ``None`` AND NEVER A REFUSAL, since nobody asked
    for it to be watched: it says nothing of what left it.
    """
    found: dict[str, Listing | None] = {}
    with suppress(OSError):
        for one in [one.path for one in os.scandir(folder) if one.is_dir(follow_symlinks=False)]:
            found[one] = listed.get(one)
            if one not in listed:
                with suppress(OSError):
                    found[one] = _listed(Path(one))
    return found


def _depth(folder: str) -> int:
    return len(Path(folder).parts)


def _logged(cfg: config.Config) -> frozenset[tuple[str, int, int]] | None:
    """The live session log's records, each its name, size and time; ``None`` where unread."""
    found = set()
    try:
        for entry in config.state_path("session_log", cfg).iterdir():
            # A record's own writer renames its temporary file away as this reads.
            with suppress(FileNotFoundError):
                stat = entry.lstat()
                found.add((entry.name, stat.st_size, stat.st_mtime_ns))
    except FileNotFoundError:
        return frozenset()
    except OSError:
        return None
    return frozenset(found)


def witness(cfg: config.Config, folders: Iterable[Path]) -> Witness:
    """The live database's content and each live folder's listing, now.

    THE SESSION LOG AND THE JOURNAL ARE READ FIRST, so what is recorded as this reads
    is written while the rehearsal ran. They are read only where a folder is watched.
    A folder is listed before the one above it, so a file that leaves between
    the two is one the listings still hold.
    """
    folders = tuple(str(folder) for folder in folders)
    log, journal = (_logged(cfg), _journal(cfg)) if folders else (None, ())
    database = rb_writer.live_db_path(cfg)
    content = committed_content(database)
    listed: dict[str, Listing | None] = {}
    within: dict[str, Listing | None] = {}
    for folder in sorted(folders, key=_depth, reverse=True):
        within |= _within(folder, listed)
        listed[folder] = _listed(Path(folder))
    return Witness(
        database=database,
        content=content,
        folders=tuple((folder, listed[folder]) for folder in folders),
        within=within,
        cfg=cfg,
        log=log,
        removed=_recorded(cfg, log or ()).removed,
        noted=None if journal is None else frozenset(journal),
    )


@dataclasses.dataclass(frozen=True, slots=True)
class _Swiped:
    """What the records written since a witness say other verbs did to the music files."""

    #: Each file a row ``swipe apply`` removed named: its record is written before the file leaves.
    removed: frozenset[str] = frozenset()
    #: Each file any verb noted as it was rewritten, taken away or brought, what it was to what
    #: it became, each its size, time and inode, ``None`` for not there (R-2987, R-3000, R-3013).
    steps: Mapping[str, Mapping[Any, Any]] = dataclasses.field(default_factory=dict)
    #: What each file was as a verb brought it, every one where several came to one name.
    brought: Mapping[str, set[Any]] = dataclasses.field(default_factory=dict)

    def led(self, path: str, was: _Entry | None, now: _Entry | None) -> bool:
        """Whether the noted steps lead ``path`` from exactly what it was to exactly what it is.

        SO A WRITE NO STEP NOTES BREAKS THE CHAIN, before a verb's or after it,
        and the rehearsal's own is never read as the verb's.
        """
        steps = self.steps.get(locations.norm_for_compare(path), {})
        return leads(steps, *(None if one is None else one[1:4] for one in (was, now)))

    def left(self, path: str) -> int:
        """How many files the steps bring to ``path`` from nothing and no step takes on. The
        ``._`` file macOS makes beside one goes with the file it is beside."""
        folder, name = os.path.split(path)
        beside = os.path.join(folder, name.removeprefix("._"))
        if path in self.removed or (beside != path and beside in self.steps and not self.left(beside)):
            return 0
        return sum(not self.led(path, (None, *at), None) for at in self.brought.get(path, ()))


def leads(steps: Mapping[Any, Any], at: Any, to: Any) -> bool:
    """Whether ``steps``, each what a file was to what it became, lead from ``at`` to ``to``."""
    left = dict(steps)
    while at != to:
        if at not in left:
            return False
        at = left.pop(at)
    return True


def logged_records(cfg: config.Config, names: Iterable[str]) -> Iterator[tuple[str, Any]]:
    """Each session record among the files ``names`` of the live log, with its name. One this
    build cannot read is passed over, and so vouches for nothing."""
    from cratekit.core import session  # noqa: PLC0415 - the session spine, read at the check

    log = config.state_path("session_log", cfg)
    for name in sorted(name for name in names if name.endswith(".json")):
        with suppress(
            OSError, ValueError, KeyError, TypeError, AttributeError, RecursionError, CratekitError
        ):
            yield name, session.SessionRecord.from_json(json.loads((log / name).read_text()))


def _there(path: str) -> bool:
    """Whether a file is at ``path``, in either form a disk may hold its accents in."""
    return any(os.path.lexists(unicodedata.normalize(form, path)) for form in ("NFC", "NFD"))


def _recorded(cfg: config.Config, logged: Iterable[tuple[str, int, int]]) -> _Swiped:
    """What the session records among ``logged`` say was done to the music files.

    A step is read whatever verb recorded it: only :func:`file_steps.noted` writes
    one, and never while a rehearsal's body runs (R-3000).
    """
    from cratekit.intake import file_steps  # noqa: PLC0415 - it imports this module
    from cratekit.swipe import apply  # noqa: PLC0415 - a toggle owns the package

    removed: set[str] = set()
    steps: dict[str, dict[Any, Any]] = {}
    for _name, record in logged_records(cfg, {name for name, _size, _time in logged}):
        # One whose detail is not as written names no file, so its folder stays the defect.
        with suppress(OSError, ValueError, KeyError, TypeError, AttributeError, CratekitError):
            removed |= apply.files_removed(cfg, [record])
            for path, one in file_steps.taken([record]).items():
                steps.setdefault(path, {}).update(one)
    return _Swiped(frozenset(removed), steps)


def _journal(cfg: config.Config) -> tuple[Any, ...] | None:
    """Each step the verbs that keep no session record noted, oldest first; ``None`` where unread."""
    from cratekit.intake import file_steps  # noqa: PLC0415 - it imports this module

    return file_steps.journal(cfg)


def _swiped_since(before: Witness) -> _Swiped:
    """What each session record and each step written since ``before`` says was done to the music files.

    A rehearsal's own records go to its area, so one in the live log is another
    process's. Nothing where either reading of the log failed: what cannot be
    read vouches for nothing. A FILE ITS REMOVAL HAD NAMED ALREADY is vouched
    for by a step alone, since a pass finishing that removal's files adds to the
    record and removes no row by it. A STEP THE JOURNAL HELD ALREADY vouches for
    nothing either: it was taken before the folder was listed.
    """
    now = _logged(before.cfg) if before.log is not None else None
    found = _Swiped() if now is None else _recorded(before.cfg, now - before.log)
    steps = {path: dict(one) for path, one in found.steps.items()}
    brought: dict[str, set[Any]] = {}
    for step in (_journal(before.cfg) or ()) if before.noted is not None else ():
        if step not in before.noted:
            path, was, became = step
            steps.setdefault(path, {})[was] = became
            if was is None:
                brought.setdefault(path, set()).add(became)
    return _Swiped(found.removed - before.removed, steps, brought)


def _lost(before: Witness, swiped: _Swiped) -> set[str]:
    """Each watched folder a verb brought a file to that then went with nothing saying a verb
    took it, which no listing holds: neither the witness's nor the one after (R-3013).

    LOOKED FOR ON THE DISK, AND THE NOTES READ AGAIN AFTER, since a verb still at work brings
    files, and takes them on, past the moment the folder was listed.
    """
    def gone(now: _Swiped) -> set[str]:
        return {path for path in now.brought if (left := now.left(path)) > 1 or (left and not _there(path))}

    missing = gone(swiped)
    if missing:
        missing &= gone(dataclasses.replace(_swiped_since(before), removed=swiped.removed))
    watched = {folder: Path(locations.norm_for_compare(folder)) for folder, _listing in before.folders}
    return {
        max(above, key=_depth) for path in missing
        if (above := [folder for folder, at in watched.items() if Path(path).is_relative_to(at)])
    }


def _accounted(
    folder: str, name: str, was: Mapping[str, _Entry], now: Mapping[str, _Entry], swiped: _Swiped
) -> bool:
    """Whether what became of ``name`` in ``folder`` is another verb's: a file it took away,
    rewrote or brought, or gone, the ``._`` file macOS keeps beside a file listed here that it
    took away, on a volume with no extended attributes. An entry added is nobody's unless a step
    leads from nothing to it (R-3013)."""
    path = str(Path(folder, name))
    if name in now:
        return swiped.led(path, was.get(name), now[name])
    if name not in was:
        return False
    if locations.norm_for_compare(path) in swiped.removed or swiped.led(path, was[name], None):
        return True
    beside = name.removeprefix("._")
    return beside != name and beside not in now and _accounted(folder, beside, was, now, swiped)


def _only_swiped(
    folder: str, before: Listing | None, after: Listing | None, swiped: _Swiped
) -> bool:
    """Whether other verbs' files are all that moved in ``folder``: some gone or brought, none
    of them, and none rewritten, but by a verb. A folder in it is held to being the same one, its
    time its own."""
    was, now = ({one[0]: one for one in rows or ()} for rows in (before, after))
    return bool(was.keys() ^ now.keys()) and all(
        (one := was.get(name)) == (new := now.get(name))
        or (one is not None and new is not None and one[4] and new[4] and one[3] == new[3])
        or _accounted(folder, name, was, now, swiped)
        for name in was.keys() | now.keys()
    )


def _by_a_swipe(
    folder: str, before: Listing | None, after: Listing | None, swiped: _Swiped,
    was_within: Mapping[str, Listing | None], now_within: Mapping[str, Listing | None],
) -> bool:
    """Whether everything that moved in ``folder`` is another verb's, in it or in a folder in it.

    ANYTHING ELSE, an entry added, rewritten or gone with nothing saying a verb
    did it, is not, and neither is a folder in it that anything else moved too. A
    NEW FOLDER is another verb's where every file in it is one a verb brought.
    """
    if before is None or after is None:
        return False
    was, now = {one[0]: one for one in before}, {one[0]: one for one in after}
    for name in {one[0] for one in set(before) ^ set(after)}:
        path, one, new = str(Path(folder, name)), was.get(name), now.get(name)
        if _accounted(folder, name, was, now, swiped):
            continue
        if new is None or not new[4] or (one is not None and one[3] != new[3]):
            return False
        if not _only_swiped(path, was_within.get(path), now_within.get(path), swiped):
            return False
    return True


def assert_untouched(before: Witness, *, kept: Iterable[Path] = ()) -> None:
    """Refuse when the live library moved under a rehearsal.

    THE DATABASE IS JUDGED BY ITS CONTENT (U1209), so a reader opening or closing
    beside the rehearsal never fails it and a commit still held in the log does.
    Who wrote it cannot be read here, and rehearsal code opens only its copy, so
    the refusal says it moved, never that the rehearsal did it, and to plan
    again. A live folder that moved is refused as the defect it would be, UNLESS
    what other verbs did meanwhile accounts for every difference in it: that
    folder moved, as the database did. Their session records say so two ways. A
    file a verb noted as it rewrote it, took it away or brought it (R-2987, R-3000, R-3013) is
    followed from what the witness listed to what is there now, and one brought and gone
    again is one a verb took on or the defect (:func:`_lost`), whether the
    database moved or not, since a hand mark is written to the file alone and a
    stopped pass's files are finished after their rows left. A file a row a swipe
    pass removed since the witness named (R-2971) is one it took away only where
    the database moved too.

    A dislike commits its row, records it, then moves its file and notes it, so
    where a folder moved the database is read again after it, and the session
    log last.
    A folder is listed before the ones in it, the witness's order turned round.
    """
    moved = committed_content(before.database) != before.content
    changed = {
        folder: (listing, now)
        for folder, listing in sorted(before.folders, key=lambda one: _depth(one[0]))
        if (now := _listed(Path(folder))) != listing
    }
    if changed and not moved:
        moved = committed_content(before.database) != before.content
    if not moved and not changed:
        return
    now_within = {path: rows for folder in changed for path, rows in _within(folder, {}).items()}
    swiped = _swiped_since(before) if changed else _Swiped()
    if not moved:
        swiped = dataclasses.replace(swiped, removed=frozenset())
    beside = [f"the live database {before.database}"] if moved else []
    lost = _lost(before, swiped)
    wrote = [f"the live folder {folder}" for folder in sorted(lost - changed.keys())]
    for folder, (listing, now) in changed.items():
        excused = folder not in lost and _by_a_swipe(
            folder, listing, now, swiped, before.within, now_within)
        (beside if excused else wrote).append(f"the live folder {folder}")
    kept = tuple(kept)
    area = f"; the rehearsal area is kept at {', '.join(map(str, kept))}" if kept else ""
    detail = {"changed": [*beside, *wrote], "kept": [str(path) for path in kept]}
    if wrote:
        too = f"; {_and(beside)} moved while the rehearsal ran too" if beside else ""
        raise refuse(
            "internal-error",
            f"a rehearsal changed {', '.join(wrote)}, which rehearsal code must never "
            f"touch; this is a defect, report it{too}{area}",
            origin=_ORIGIN,
            detail=detail,
        )
    raise refuse(
        LIBRARY_MOVED,
        f"{_and(beside)} moved while the rehearsal ran, so what was rehearsed may no longer be "
        f"what the library holds; plan again, and report it if nothing else was writing "
        f"the library{area}",
        remedy=Remedy.PLAN_AGAIN,
        origin=_ORIGIN,
        detail=detail,
    )


def _and(named: list[str]) -> str:
    """``named`` as one phrase: the last joined by "and", the rest by commas."""
    return " and ".join(one for one in (", ".join(named[:-1]), named[-1]) if one)


# The record a live run compares against


def lines(identity: Any, prefix: str = "") -> list[str]:
    """Every leaf of a plan's identity as one ``path = value`` line, so a difference is named."""
    if isinstance(identity, Mapping):
        out: list[str] = []
        for key in sorted(identity):
            out.extend(lines(identity[key], f"{prefix}.{key}" if prefix else str(key)))
        return out or [f"{prefix} = {{}}"]
    if isinstance(identity, (list, tuple)):
        out = []
        for index, one in enumerate(identity):
            out.extend(lines(one, f"{prefix}[{index}]"))
        return out or [f"{prefix} = []"]
    return [f"{prefix} = {json.dumps(identity, sort_keys=True, default=str)}"]


def differing(rehearsed: Iterable[str], live: Iterable[str]) -> list[str]:
    """The lines only the rehearsal has, marked ``-``, then those only the live plan has, ``+``."""
    before, after = list(rehearsed), list(live)
    seen_before, seen_after = set(before), set(after)
    return [f"- {one}" for one in before if one not in seen_after] + [
        f"+ {one}" for one in after if one not in seen_before
    ]


def record(
    run_id: str,
    *,
    verb: str,
    key: Mapping[str, str],
    digest: str,
    plan: list[str],
    facts: Mapping[str, Any],
    fingerprint: str | None = None,
) -> Path:
    """Keep what a live run of the same verb over the same input compares against."""
    root = local_root()
    config.mkdir_mounted(root)
    path = root / f"{slug(run_id)}.json"
    body = {
        "run_id": run_id,
        "at": datetime.now(UTC).isoformat(timespec="seconds"),
        "verb": verb,
        "key": dict(key),
        "digest": digest,
        "plan": plan,
        "facts": dict(facts),
    }
    if fingerprint is not None:
        # THE WRITE CODE REHEARSED (U1092), so a live apply after it proves only that code.
        body["fingerprint"] = fingerprint
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(body, sort_keys=True, indent=1, default=str))
    os.replace(temporary, path)
    return path


def latest(*, verb: str, key: Mapping[str, str]) -> dict[str, Any] | None:
    """The newest readable rehearsal of ``verb`` over ``key``, or None when none was kept."""
    return max(kept(verb=verb, key=key), key=lambda body: str(body.get("at") or ""), default=None)


def kept(*, verb: str, key: Mapping[str, str]) -> list[dict[str, Any]]:
    """Every readable rehearsal of ``verb`` over ``key``, in no order (U1138)."""
    root = local_root()
    if not root.is_dir():
        return []
    found: list[dict[str, Any]] = []
    for path in root.glob("*.json"):
        try:
            body = json.loads(path.read_text())
        except (OSError, ValueError):
            continue
        if (
            isinstance(body, dict)
            and body.get("verb") == verb
            and body.get("key") == dict(key)
            and isinstance(body.get("plan"), list)
        ):
            found.append(body)
    return found


def mapped(value: Any, replacements: Iterable[tuple[str, str]]) -> Any:
    """``value`` with every string's scratch spelling replaced by its live one.

    THE LONGEST SCRATCH SPELLING FIRST, so one holding another is not half mapped (U188).
    """
    pairs = tuple(
        sorted(
            ((scratch, live) for scratch, live in replacements if scratch),
            key=lambda pair: len(pair[0]),
            reverse=True,
        )
    )
    if isinstance(value, str):
        for scratch, live in pairs:
            value = value.replace(scratch, live)
        return value
    if isinstance(value, Mapping):
        return {mapped(key, pairs): mapped(one, pairs) for key, one in value.items()}
    if isinstance(value, (list, tuple)):
        return [mapped(one, pairs) for one in value]
    return value
