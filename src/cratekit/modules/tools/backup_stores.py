"""The library's own SQLite stores in a files backup: a whole copy, never the live files (U1231).

The swipe answers and the review queue are written while a backup runs, by the
swipe service and by any verb. In write-ahead mode a store is three files: a
commit can sit in the ``-wal`` alone until a checkpoint moves it, and both side
files come and go as connections open and close. Sent file by file, a side file
that came back failed a finished backup, and a checkpoint between two sends
left a copy lacking a committed answer that read as whole.

So the walk, the mirror and the record leave out each store's three files,
matched by the store the state inventory names (:func:`excludes`) and never by
an ending, and the run sends one consistent copy of each store to its place in
the mirror, taken after the library's other files. What the mirror still holds
of the side files goes to the dated archive first, since SQLite would replay a
stale log onto the copy. A store that cannot be copied whole fails the portion.

:mod:`cratekit.modules.tools.backup` imports this module and hands it what it
needs of its own, so nothing here imports it back.
"""

from __future__ import annotations

import hashlib
import itertools
import os
import sqlite3
import tempfile
import time
from collections.abc import Callable, Iterable, Mapping, Sequence
from contextlib import closing, suppress
from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING

from cratekit.core import config
from cratekit.modules.tools import backup_measure, backup_record

if TYPE_CHECKING:
    from cratekit.modules.tools.backup import Command, PortionPlan

#: The source a planned send names: the copies are taken as it runs, into a
#: private folder that is gone after it, and the command as run names that one.
COPIES = "<store copies>"
#: The labels of this module's commands: the whole copies sent, and the archive
#: of what the mirror holds of the stores' side files.
STORE_SEND = "store-send"
STORE_ARCHIVE = "store-archive"
LABELS: frozenset[str] = frozenset({STORE_ARCHIVE, STORE_SEND})
#: What the private folder the copies are taken into is named from.
_PREFIX = "cratekit-stores-"
#: What a restore renames a log to when it could not be folded into its store.
SET_ASIDE = ".set-aside"


class StoreUnread(Exception):
    """A store that is there and could not be copied whole."""


def names(cfg: config.Config) -> tuple[str, ...]:
    """Each store's path under the library root, there or not, as the walk spells it."""
    found = []
    for entry in config.STATE_FILES:
        if not entry.store:
            continue
        path = config.state_path(entry.key, cfg) / entry.store
        try:
            found.append(path.relative_to(cfg.library.root).as_posix())
        except ValueError:
            # State kept off the library volume is not in the mirror's tree.
            continue
    return tuple(found)


def sides(stores: Iterable[str]) -> tuple[str, ...]:
    """The side files SQLite keeps beside ``stores``, by the suffixes the state
    inventory gives any SQLite database."""
    kept = config.state_file("rekordbox_db").sidecars
    return tuple(f"{store}{sidecar.suffix}" for store in stores for sidecar in kept)


def excludes(cfg: config.Config) -> tuple[str, ...]:
    """Every store's files, each anchored at the root by its whole path."""
    stores = names(cfg)
    return tuple(f"/{path}" for path in (*stores, *sides(stores)))


#: How long a copy waits on a lock another process holds on the store, and how
#: long one attempt at it does.
COPY_SECONDS = 30.0
LOCK_SECONDS = 2.0


def copy_whole(source: Path, target: Path) -> None:
    """``source`` copied to ``target`` as one database file holding everything
    committed to it, what only its write-ahead log holds included (U1231).

    Through SQLite's own backup in one step, so the copy is one moment of the
    store whoever is writing it, and off a connection that cannot write. The
    copy is then opened and checked, so a damaged store raises here rather than
    being kept as a copy nobody can read. Raises ``sqlite3.Error``.
    """
    deadline = time.monotonic() + COPY_SECONDS

    def waiting(status: int, remaining: int, total: int) -> None:
        # The driver retries a locked store for as long as it is locked.
        if status != sqlite3.SQLITE_DONE and time.monotonic() > deadline:
            raise sqlite3.OperationalError("the store stayed locked by another process")

    with closing(sqlite3.connect(
        f"{source.absolute().as_uri()}?mode=ro", uri=True, timeout=LOCK_SECONDS
    )) as live, closing(sqlite3.connect(str(target))) as copy:
        live.backup(copy, progress=waiting)
    # Immutable: read as the one file it is, with no side file made beside it.
    with closing(sqlite3.connect(
        f"{target.absolute().as_uri()}?mode=ro&immutable=1", uri=True
    )) as copy:
        found = [str(row[0]) for row in copy.execute("PRAGMA quick_check(1)")]
    if found != ["ok"]:
        raise sqlite3.DatabaseError(f"its copy did not pass SQLite's check: {'; '.join(found)}")


def fold_log(path: Path) -> None:
    """Checkpoint a store's write-ahead log into its main file, as far as it goes:
    a store that cannot be opened, or that another process is reading, keeps
    what is left of its log for the caller to find."""
    with (
        suppress(sqlite3.Error),
        closing(sqlite3.connect(str(path), timeout=LOCK_SECONDS)) as conn,
    ):
        conn.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()


def _there(path: Path) -> bool:
    """Whether a store is there. Only a missing path is absence: one that cannot
    be looked at raises, and is never read as a store nobody made."""
    try:
        os.stat(path)
    except FileNotFoundError:
        return False
    except OSError as exc:
        raise StoreUnread(f"{path.name} could not be read: {exc}") from exc
    return True


def _copy(root: Path, store: str, into: Path) -> backup_record.Entry | None:
    """One store copied whole to its own place under ``into``, or None when it
    is not there. No time is kept: the copy's hash is what a record compares."""
    source, target = root / store, into / store
    if not _there(source):
        return None
    try:
        config.mkdir_private(target.parent)
        copy_whole(source, target)
        return backup_record.Entry(
            size=target.stat().st_size, mtime_ns=0, sha256=hashlib.sha256(target.read_bytes()).hexdigest()
        )
    except (sqlite3.Error, OSError) as exc:
        raise StoreUnread(
            f"{store} could not be copied whole ({exc}), so this backup does not hold what "
            f"is recorded in it"
        ) from exc


def walked(cfg: config.Config, walk: backup_record.Walk) -> backup_record.Walk:
    """The walk with an entry for each store there, by the copy it would send.
    One that cannot be copied is a DOUBT, so the run is never a skip over it and
    says why when it sends."""
    entries = dict(walk.entries)
    stores = present(cfg)
    entries.update(dict.fromkeys(stores, backup_record.DOUBT))
    if stores:
        with suppress(OSError), tempfile.TemporaryDirectory(prefix=_PREFIX) as folder:
            for store in stores:
                with suppress(StoreUnread):
                    entry = _copy(cfg.library.root, store, Path(folder))
                    if entry is None:
                        del entries[store]
                    else:
                        entries[store] = entry
    return replace(walk, entries=entries)


def present(cfg: config.Config) -> tuple[str, ...]:
    """The stores the root holds, one that cannot be looked at included."""
    found = []
    for store in names(cfg):
        try:
            if _there(cfg.library.root / store):
                found.append(store)
        except StoreUnread:
            found.append(store)
    return tuple(found)


def commands(
    cfg: config.Config, make: Callable[..., Command], stats: Sequence[str],
    *, rclone: str, archive: str, send: Sequence[str], gone: Sequence[str],
) -> tuple[Command, ...]:
    """What sends ``send`` and archives ``gone``, with the side files of both
    archived first: a copy beside another copy's log would be read through it.
    ``make`` builds each command and ``stats`` is what every transfer reports by."""
    dest = str(cfg.backup.dest)
    listed = ("--files-from-raw", "-", "--no-traverse")
    out: list[Command] = []
    stale = (*sides(dict.fromkeys((*send, *gone))), *gone)
    if stale:
        out.append(make(
            label=STORE_ARCHIVE,
            argv=(rclone, "move", dest, archive, *listed, *stats),
            feed=backup_record.paths_list(stale),
        ))
    if send:
        out.append(make(
            label=STORE_SEND,
            argv=(
                rclone, "copy", COPIES, dest, *listed, "--ignore-times", "--backup-dir", archive,
                *stats, *backup_measure.SENT_LOG_ARGS,
            ),
            feed=backup_record.paths_list(send),
        ))
    return tuple(out)


class Staging:
    """The copies one run sends, taken when the first store command is due and
    gone when it closes."""

    def __init__(self, cfg: config.Config, entry: PortionPlan, *, quick: bool) -> None:
        self._cfg = cfg
        self._quick = quick
        self._entry = entry
        basis = entry.basis
        self._planned = basis.entries if isinstance(basis, backup_record.Walk) else {}
        self._folder: tempfile.TemporaryDirectory | None = None
        self._copied: dict[str, backup_record.Entry] = {}
        #: What the send was given, by the copy itself: what the record keeps.
        self.sent: dict[str, backup_record.Entry] = {}
        #: True when a store the walk found gone was there again.
        self.came_back = False

    def ready(self, command: Command) -> tuple[Command | None, str]:
        """The command as it runs now, or None when nothing is left of it, and
        why the portion must stop instead, or an empty string."""
        root = self._cfg.library.root
        fed = backup_record.paths_from(command.feed)
        archiving = command.label == STORE_ARCHIVE
        stores = names(self._cfg)
        # A quick run archives what its walk found gone, so a store that is back
        # refuses as any other path does. A side file is not asked about.
        gone = tuple(p for p in fed if p in stores) if archiving and self._quick else ()
        lost = backup_record.still_removed(root, self._entry.root_dev, gone)
        if lost:
            self.came_back = bool(gone)
            return None, f"no store was sent or archived: {lost}"
        if self._folder is None:
            # EVERY COPY BEFORE THE FIRST COMMAND, so one that fails leaves the
            # mirror's own copy and its log where they were.
            try:
                self._folder = tempfile.TemporaryDirectory(prefix=_PREFIX)
                for store in stores:
                    copied = _copy(root, store, Path(self._folder.name))
                    if copied is not None:
                        self._copied[store] = copied
                    elif store in self._planned:
                        # What it held is in no copy, so this run cannot say it
                        # succeeded; the next one reads the store as removed.
                        raise StoreUnread(
                            f"{store} was there when this backup was planned and is gone now, "
                            f"so what was recorded in it since the last backup was not sent"
                        )
            except StoreUnread as exc:
                return None, str(exc)
            except OSError as exc:
                return None, f"no private folder could be made to copy the stores into: {exc}"
        if archiving:
            # A full run was fed every store its plan did not find; one made
            # since is sent, not archived.
            left = tuple(p for p in fed if p not in self._copied)
        else:
            left = tuple(p for p in fed if p in self._copied)
            self.sent = {p: self._copied[p] for p in left}
        if not left:
            return None, ""
        argv = tuple(self._folder.name if arg == COPIES else arg for arg in command.argv)
        return replace(command, argv=argv, feed=backup_record.paths_list(left)), ""

    def unsent(self) -> str:
        """Why a run that did all it planned still lacks a store, or an empty
        string: one first made after the plan was in no list to send."""
        made = [s for s in present(self._cfg) if s not in self._planned and s not in self.sent]
        if not made:
            return ""
        return (
            f"{made[0]} was made while this backup ran, so what is recorded in it was not "
            f"sent; the next backup sends it"
        )

    def close(self) -> None:
        if self._folder is not None:
            self._folder.cleanup()


def settled(
    cfg: config.Config, planned: Mapping[str, backup_record.Entry],
    sent: Mapping[str, backup_record.Entry],
) -> dict[str, backup_record.Entry]:
    """What the record keeps of each store after a completed run: the copy sent,
    or the entry a quick run found unchanged and so did not send."""
    return {**{store: planned[store] for store in names(cfg) if store in planned}, **sent}


def _free(path: Path) -> Path:
    """``path``, or the first numbered name after it that nothing holds."""
    numbered = (path.with_name(f"{path.name}-{n}") for n in itertools.count(2))
    return next(one for one in itertools.chain((path,), numbered) if not one.exists())


def fold_target(cfg: config.Config, target: Path) -> None:
    """Before a restore copies the mirror over ``target``: no store there keeps a
    log SQLite would replay onto the restored copy.

    The mirror carries a store as one file, so nothing overwrites a log left
    beside it. The log is folded into its store and never deleted, because the
    mirror may hold no copy of that store; one that cannot be folded is renamed
    aside with everything it holds.
    """
    for store in names(cfg):
        path = target / store
        log, index = (target / side for side in sides((store,)))
        if path.exists():
            fold_log(path)
        if log.exists() and log.stat().st_size:
            os.replace(log, _free(log.with_name(log.name + SET_ASIDE)))
            index.unlink(missing_ok=True)


__all__ = [
    "COPIES", "LABELS", "SET_ASIDE", "STORE_ARCHIVE", "STORE_SEND", "Staging", "StoreUnread",
    "commands", "copy_whole", "excludes", "fold_log", "fold_target", "names", "present",
    "settled", "sides", "walked",
]
