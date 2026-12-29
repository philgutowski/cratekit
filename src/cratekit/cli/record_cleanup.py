"""What ``crate repair records`` reads and rewrites: a credential an older build wrote (U1234).

A build before R-3149 kept the address of a refused request, the account's
session identifier in its query, in Cratekit's own records. Every reader takes it
out since; this takes it out of the files. :func:`census` counts and writes
nothing. :func:`clean` asks every lock it needs first, so a job still running or
a command holding a record refuses with nothing written, then replaces each
record whole. ``cause.without_credentials`` decides what goes, on each text as the
record's own format decodes it, and only a text that changes is written again, so
every other byte of a document stays.

Left as it is, and named: a job's frozen payload and settings, an identity, a
name other records are kept under, a record holding a digest that may cover the
words, and any file with no owner whose write is safe to repeat here (a log, a run
record). Never opened: the rekordbox database, the snapshots, music, and any
database that is not Cratekit's own.

NOTHING HERE QUOTES WHAT IT READ. A failure is told by its kind alone, because an
exception's own words may carry the text it failed on, and a path may too.

Layer: cli, so the core names it reads are the command line's rather than a
feature package's.
"""

from __future__ import annotations

import contextlib
import gzip
import json
import os
import re
import sqlite3
import stat
import zlib
from collections import Counter
from collections.abc import Callable, Collection, Iterator, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from cratekit.core import config, jobs, review
from cratekit.core.cause import CratekitError, refuse, without_credentials
from cratekit.core.exit_codes import Remedy
from cratekit.core.private_store import PrivateStore
from cratekit.core.state_files import STATE_FILES, Medium, StateFile, StateRoot

_ORIGIN = ("cli.record_cleanup",)

#: Entries never opened: the live rekordbox database, and the snapshots, which are backups.
NEVER_OPENED = frozenset({"rekordbox_db", "snapshots"})

#: The kinds of file read as text. Anything else in a folder is counted as not opened.
_TEXT_SUFFIXES = frozenset(
    {".json", ".jsonl", ".toml", ".md", ".log", ".txt", ".lock", ".tmp"}
)

#: What every writer here ends the name of the file it renames with, so a killed one leaves it.
_TORN = ".tmp"

#: The place such files beside the single records are counted under.
TORN_FILES = "unfinished_writes"

#: What a person is told each place is. Any other entry is told by its inventory key.
_CALLED: Mapping[str, str] = {
    "job_queue": "the job database, the job reports and the job logs",
    "acquired_quality": "the downloads' quality records",
    "label_sync": "the label sync record",
    "review_queue": "the review queue",
    "sync_leftovers": "the leftovers log",
    TORN_FILES: "files a stopped write left behind",
}

# Why a record that holds one is left as it is.
DIGESTED = "a stored digest may cover the words that would change"
IDENTITY = "it is part of a name or an identity other records are kept under"
FROZEN = "it is part of what a job or a question is, not of how it ended"
NO_WRITER = "nothing rewrites that kind of file safely"
OTHER_BUILD = "another build's database is not rewritten"

#: What reading one file may raise, none of it quoted.
_UNREADABLE = (OSError, ValueError, EOFError, RecursionError, zlib.error, sqlite3.Error)


# One text, and one document


class _Object(list):
    """A JSON object as its pairs in file order, so a repeated key keeps its place."""


_LITERAL = re.compile(r'"[^"\\]*(?:\\.[^"\\]*)*"', re.DOTALL)
#: What the rule needs in a text, as itself or escaped, so most texts are not tried.
_HINT = re.compile(r"[?#]|\\u00")
_DIGEST_KEY = re.compile(r"digest|fingerprint|checksum|sha\d|hash", re.IGNORECASE)
_IDENTITY_KEY = re.compile(r"(?:^|_)(?:id|ids|identity|identities|key)$", re.IGNORECASE)


@dataclass(frozen=True, slots=True)
class Reading:
    """One document: its words with what may go taken out, and the records that hold one."""

    clean: str
    #: The records the clean words take one out of.
    taken: frozenset[Any] = frozenset()
    #: Each record left holding one, and why.
    kept: Mapping[Any, str] = field(default_factory=dict)


def _texts(node: Any, path: tuple[Any, ...], why: str | None) -> Iterator[tuple]:
    """Every text of a parsed document in file order, with where it is and why it stays."""
    if isinstance(node, _Object):
        if any(_DIGEST_KEY.search(name) and held for name, held in node):
            why = why or DIGESTED
        for name, held in node:
            yield (*path, name), name, why or IDENTITY
            yield from _texts(
                held, (*path, name), why or (IDENTITY if _IDENTITY_KEY.search(name) else None)
            )
    elif isinstance(node, list):
        for place, held in enumerate(node):
            yield from _texts(held, (*path, place), why)
    elif isinstance(node, str):
        yield path, node, why


def _record_of(path: tuple[Any, ...]) -> tuple[Any, ...]:
    """The record a text belongs to: its entry in the outermost list, or its own object."""
    first = next((at for at, step in enumerate(path) if isinstance(step, int)), None)
    return path[:-1] if first is None else path[: first + 1]


def _told(text: str) -> tuple[str, str | None]:
    """``text`` without a credential, and why it must stay when it is itself a document."""
    if not _HINT.search(text):
        return text, None
    if text.lstrip()[:1] in ("{", "["):
        try:
            inner = read_document(text)
        except (ValueError, RecursionError):
            pass
        else:
            return inner.clean, next(iter(inner.kept.values()), None)
    return without_credentials(text), None


def read_document(text: str) -> Reading:
    """Read one JSON document, or raise ``ValueError`` for what is not one.

    The texts are replaced where they stand in ``text``, so its spacing, its
    order, its numbers and every other text stay byte for byte.
    """
    whole = json.loads(text, object_pairs_hook=_Object)
    pieces: list[str] = []
    taken: set[Any] = set()
    kept: dict[Any, str] = {}
    at = 0
    for (path, value, why), spelled in zip(
        _texts(whole, (), None), _LITERAL.finditer(text), strict=True
    ):
        clean, inner = _told(value)
        if clean == value and inner is None:
            continue
        if why or inner:
            kept[_record_of(path)] = why or inner
            continue
        if json.loads(spelled.group()) != value:
            raise ValueError("the document's texts could not be placed")
        # Half a character, escaped in the file, has no spelling but the escape.
        escaped = spelled.group().isascii() or any("\ud800" <= one <= "\udfff" for one in clean)
        pieces += text[at:spelled.start()], json.dumps(clean, ensure_ascii=escaped)
        at = spelled.end()
        taken.add(_record_of(path))
    return Reading("".join((*pieces, text[at:])), frozenset(taken), kept)


def _holds(text: str) -> bool:
    clean, why = _told(text)
    return why is not None or clean != text


# One place


@dataclass(slots=True)
class Place:
    """One inventory entry's count. Numbers and reasons, never a path or a word read."""

    key: str
    #: Records that hold one, each counted once.
    holding: int = 0
    #: Records :func:`clean` can take one out of.
    records: int = 0
    #: Copies in a database's free pages or its journal, which no record shows.
    traces: int = 0
    #: Records left holding one, by why; one it can only partly clean is here too.
    left: Counter[str] = field(default_factory=Counter)
    #: Files that could not be read.
    unread: int = 0
    #: Files not opened, for what they are.
    unopened: int = 0
    #: The files :func:`clean` would write, never told to anybody.
    targets: list[Path] = field(default_factory=list, repr=False)

    @property
    def called(self) -> str:
        return _CALLED.get(self.key, self.key.replace("_", " "))

    def add(self, taken: Collection[Any], kept: Mapping[Any, str]) -> None:
        """Count a file's records: what may go is taken out of ``taken``, ``kept`` stay."""
        self.holding += len(set(taken) | set(kept))
        self.records += len(taken)
        self.left.update(kept.values())


def _count_document(place: Place, path: Path, text: str, *, writable: bool) -> None:
    reading = read_document(text)
    if not writable:
        place.add((), dict.fromkeys((*reading.taken, *reading.kept), NO_WRITER))
        return
    place.add(reading.taken, reading.kept)
    if reading.taken:
        place.targets.append(path)


def _count_file(place: Place, path: Path, *, writable: bool) -> None:
    """Count one text file: a document by its records, anything else by its lines."""
    try:
        data = path.read_bytes()
        if path.suffix == ".gz":
            data = gzip.decompress(data)
        if path.name.endswith((".json", ".json.gz")):
            _count_document(place, path, data.decode("utf-8"), writable=writable)
            return
    except FileNotFoundError:
        return
    except _UNREADABLE:
        place.unread += 1
        return
    lines = data.decode("utf-8", errors="replace").splitlines()
    held = [number for number, line in enumerate(lines) if _holds(line)]
    place.add((), dict.fromkeys(held, NO_WRITER))


# Cratekit's own databases


@dataclass(frozen=True, slots=True)
class _Database:
    """One database of Cratekit's own, and the columns whose words may be rewritten."""

    filename: str
    version_table: str = ""
    version: int = 0
    columns: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    open: Callable[[Path], PrivateStore] | None = None


#: Keyed by the inventory entry whose folder holds each. The swipe store holds a
#: phone's answers and nothing a provider said, so it is counted and never written.
_DATABASES: Mapping[str, _Database] = {
    "job_queue": _Database(
        jobs.QUEUE_FILENAME, "queue_schema", jobs.SCHEMA_VERSION,
        {"jobs": ("cause",), "job_items": ("cause",)}, lambda path: jobs.open_store(path),
    ),
    "review_queue": _Database(
        review.QUEUE_FILENAME, "review_schema", review.SCHEMA_VERSION,
        {"review_items": ("payload",), "held_offers": ("payload", "detail")},
        lambda path: review.open_store(path=path),
    ),
    "swipe_answers": _Database("answers.db"),
}

#: How long a database another command is writing is waited for, in milliseconds.
BUSY_MS = 2000

#: An address as a raw page spells it, tried with the rule itself.
_ADDRESS = re.compile(r"(?:https?://|url: )[^\s\"<>]*", re.IGNORECASE)


def _beside(path: Path, suffix: str) -> Path:
    return path.with_name(path.name + suffix)


@contextlib.contextmanager
def _reading(path: Path) -> Iterator[sqlite3.Connection]:
    """``path`` opened so that nothing is written, its sidecar files included.

    With no log beside it, it is read as a file nobody is writing, which makes no
    sidecar; with one, some other command has it open and the sidecars are there.
    """
    how = "mode=ro" if _beside(path, "-wal").exists() else "immutable=1"
    conn = sqlite3.connect(
        f"{path.absolute().as_uri()}?{how}", uri=True, timeout=BUSY_MS / 1000,
        isolation_level=None,
    )
    try:
        yield conn
    finally:
        conn.close()


@dataclass(slots=True)
class _Rows:
    """The rows of one database that hold one: what to write, and what stays and why."""

    updates: list[tuple[str, str, int, str]] = field(default_factory=list)
    taken: set[tuple[str, int]] = field(default_factory=set)
    kept: dict[tuple[str, int], str] = field(default_factory=dict)


def _rows(conn: sqlite3.Connection, spec: _Database) -> _Rows:
    found = _Rows()
    names = [name for (name,) in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")]
    for table in names:
        cursor = conn.execute(f'SELECT rowid, * FROM "{table}"')
        columns = [one[0] for one in cursor.description][1:]
        for rowid, *cells in cursor:
            for column, cell in zip(columns, cells, strict=True):
                if isinstance(cell, bytes):
                    cell = cell.decode("latin-1")
                if not isinstance(cell, str):
                    continue
                if column not in spec.columns.get(table, ()):
                    if _holds(cell):
                        found.kept[table, rowid] = FROZEN if spec.columns else NO_WRITER
                    continue
                try:
                    reading = read_document(cell)
                except (ValueError, RecursionError):
                    if _holds(cell):
                        found.kept[table, rowid] = NO_WRITER
                    continue
                if reading.kept:
                    found.kept[table, rowid] = next(iter(reading.kept.values()))
                if reading.taken:
                    found.updates.append((table, column, rowid, reading.clean))
                    found.taken.add((table, rowid))
    return found


def _addresses(data: bytes) -> Counter[str]:
    """Each address holding a credential in raw bytes, held in memory and told to nobody."""
    found = (one.group() for one in _ADDRESS.finditer(data.decode("latin-1")))
    return Counter(one for one in found if without_credentials(one) != one)


def _traces(conn: sqlite3.Connection, path: Path) -> int:
    """How many copies the files hold beyond what the rows themselves would, written afresh.

    A row that is rewritten or deleted stays in a free page, and in the log, until
    a vacuum and a checkpoint. The rows written afresh are a vacuumed copy in memory.
    """
    raw = _addresses(path.read_bytes())
    for suffix in ("-wal", "-journal"):
        with contextlib.suppress(FileNotFoundError):
            raw += _addresses(_beside(path, suffix).read_bytes())
    if not raw:
        return 0
    with contextlib.closing(sqlite3.connect(":memory:", isolation_level=None)) as afresh:
        conn.backup(afresh)
        afresh.execute("VACUUM")
        return (raw - _addresses(afresh.serialize())).total()


def _count_database(place: Place, path: Path, spec: _Database, *, again: int = 2) -> None:
    try:
        if not path.exists():
            return
        with _reading(path) as conn:
            found = _rows(conn, spec)
            if spec.open is None:
                place.add((), found.kept)
                return
            row = conn.execute(f"SELECT version FROM {spec.version_table}").fetchone()
            if row is None or row[0] != spec.version:
                place.add((), dict.fromkeys((*found.kept, *found.taken), OTHER_BUILD))
                return
            traces = _traces(conn, path)
    except sqlite3.DatabaseError if again else ():
        # A command that began writing as it was read; its log is there now to read by.
        return _count_database(place, path, spec, again=again - 1)
    except _UNREADABLE:
        place.unread += 1
        return
    place.add(found.taken, found.kept)
    place.traces += traces
    if found.updates or traces:
        place.targets.append(path)


def _rewrite_database(store: PrivateStore, spec: _Database) -> None:
    """Take the credentials out in one transaction, then write the file afresh.

    The vacuum rebuilds every page from the rows and the checkpoint empties the
    log, so neither a free page nor the log keeps what a row held. Each is atomic,
    and a stop between them leaves traces the next census finds.
    """
    store.conn.execute("PRAGMA secure_delete = ON")
    store.conn.execute("PRAGMA temp_store = MEMORY")
    store.conn.row_factory = None
    with store.immediate() as conn:
        for table, column, rowid, words in _rows(conn, spec).updates:
            conn.execute(f'UPDATE "{table}" SET "{column}" = ? WHERE rowid = ?', (words, rowid))
    store.conn.execute("VACUUM")
    store.conn.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchall()


# Every place


def _lock_of(entry: StateFile, cfg: config.Config) -> Path | None:
    """The lock the entry's owner writes it under, or None when it declares none."""
    if entry.decision_store:
        return config.state_path("decision_store_locks", cfg) / f"{entry.key}.lock"
    if any(one.key == f"{entry.key}_lock" for one in STATE_FILES):
        return config.state_path(f"{entry.key}_lock", cfg)
    return None


def _job_of(key: str, relative: Path) -> str | None:
    """The job a file of a job's own belongs to, by where its owner puts it.

    A quality record is ``<job>/<ordinal>.json``; a report ``<kind>/<job>/...``.
    """
    place = {"acquired_quality": 0, "job_queue": 1}.get(key)
    if place is None or len(relative.parts) < place + 2:
        return None
    return relative.parts[place]


def _count_folder(place: Place, root: Path, own: _Database | None) -> None:
    def refused(exc: OSError) -> None:
        place.unread += not isinstance(exc, FileNotFoundError)

    for folder, inner, names in os.walk(root, onerror=refused):
        # A linked folder is not entered, so it is said.
        place.unopened += sum(1 for name in inner if os.path.islink(Path(folder) / name))
        for name in sorted(names):
            path = Path(folder) / name
            if own is not None and folder == str(root) and name.startswith(own.filename):
                continue
            # Asked through ``os.path``, which answers in a folder that may not be searched.
            if os.path.islink(path) or path.suffix not in _TEXT_SUFFIXES:
                place.unopened += 1
                continue
            owned = _job_of(place.key, path.relative_to(root)) is not None
            _count_file(place, path, writable=owned)


def library_away(cfg: config.Config) -> bool:
    """Whether the library's own folder is not there to be read, so its records are unknown."""
    try:
        config.refuse_unless_mounted(cfg.library.root, what="the library", origin=_ORIGIN)
        return not cfg.library.root.is_dir()
    except (CratekitError, OSError):
        return True


def _count_torn(place: Place, folders: set[Path]) -> None:
    """Count what a killed write left beside the single records. A folder not there holds none."""
    for folder in sorted(folders):
        try:
            names = sorted(os.listdir(folder))
        except FileNotFoundError:
            continue
        except OSError:
            place.unread += 1
            continue
        for name in names:
            if name.endswith(_TORN):
                _count_file(place, folder / name, writable=False)


def census(cfg: config.Config) -> tuple[Place, ...]:
    """Count every place of the inventory that can be read. Writes nothing."""
    away = library_away(cfg)
    found: list[Place] = []
    beside: set[Path] = set()
    for entry in STATE_FILES:
        if entry.medium is Medium.KEYCHAIN or entry.key in NEVER_OPENED:
            continue
        if away and entry.root is StateRoot.LIBRARY:
            continue
        place = Place(entry.key)
        path = config.state_path(entry.key, cfg)
        if entry.medium is Medium.DIRECTORY:
            own = _DATABASES.get(entry.key)
            if own is not None:
                _count_database(place, path / own.filename, own)
            _count_folder(place, path, own)
        else:
            _count_file(place, path, writable=_lock_of(entry, cfg) is not None)
            if not entry.at_library_root:
                beside.add(path.parent)
        found.append(place)
    torn = Place(TORN_FILES)
    _count_torn(torn, beside)
    return (*found, torn)


# The rewrite


def _held(what: str) -> CratekitError:
    return refuse(
        "job-driver-held",
        f"{what}, so nothing was rewritten; a record another command is using is "
        f"never replaced under it",
        remedy=Remedy.WAIT_FOR_HOLDER,
        retryable=True,
        origin=_ORIGIN,
    )


def _unlockable() -> CratekitError:
    return refuse(
        "path-permission-denied",
        "a lock could not be asked for, so whether another command is using a record is "
        "unknown and nothing was rewritten",
        steps=("make Cratekit's state folders readable and writable by this account",),
        origin=_ORIGIN,
    )


@contextlib.contextmanager
def _holding(lock: Path, busy: str) -> Iterator[None]:
    """Hold ``lock``, or refuse at once, a lock that is held told apart from one not to be had."""
    try:
        handle, had = config.lock_now(lock)
    except OSError:
        raise _unlockable() from None
    with contextlib.closing(handle):
        if not had:
            raise _held(busy)
        yield


#: What a job's lock being held is said as.
_JOB_RUNS = "a job is running"


def _refuse_while_a_job_runs() -> None:
    """Refuse when any job's driver lock is held.

    Every job ever driven left its lock file, so the files answer whether or not the
    job database can be read. One at a time, so ten thousand jobs hold one handle.
    """
    try:
        locks = sorted(one for one in os.listdir(jobs.store_dir()) if one.endswith(".lock"))
    except FileNotFoundError:
        return
    except OSError:
        raise _unlockable() from None
    for name in locks:
        with _holding(jobs.store_dir() / name, _JOB_RUNS):
            pass


def _rewrite_file(path: Path) -> None:
    """Replace one document whole, with its own permissions, reading it again under the lock."""
    path = path.resolve()
    text = path.read_bytes().decode("utf-8")
    reading = read_document(text)
    if reading.taken:
        config.atomic_write_bytes(
            reading.clean.encode("utf-8"), path, mode=stat.S_IMODE(path.stat().st_mode)
        )


def clean(cfg: config.Config, places: tuple[Place, ...]) -> int:
    """Rewrite every record ``places`` can be cleaned of, and count the files that could not be.

    Every job's lock is asked, every record's own is held, and each database is
    asked for its write lock, before the first write. A job's file is replaced
    holding that job's lock, asked again there, since a finished job can be run
    again. A file that cannot be written is left whole and the rest go on.
    """
    if not any(place.targets for place in places):
        return 0
    entries = {entry.key: entry for entry in STATE_FILES}
    failed = 0
    with contextlib.ExitStack() as stack:
        _refuse_while_a_job_runs()
        stores: dict[Path, tuple[PrivateStore, _Database]] = {}
        for place in places:
            own = _DATABASES.get(place.key)
            lock = _lock_of(entries[place.key], cfg) if place.targets else None
            if lock is not None:
                stack.enter_context(_holding(lock, f"another command holds {place.called}"))
            for path in place.targets:
                if own is None or path.name != own.filename:
                    continue
                try:
                    store = own.open(path)
                    stack.callback(store.close)
                    store.conn.execute(f"PRAGMA busy_timeout = {BUSY_MS}")
                    with store.immediate():
                        pass
                except (OSError, sqlite3.Error, CratekitError):
                    raise _held(f"another command holds {place.called}") from None
                stores[path] = store, own
        for place in places:
            root = config.state_path(place.key, cfg) if place.targets else None
            for path in place.targets:
                try:
                    if path in stores:
                        _rewrite_database(*stores[path])
                    elif path != root and (job := _job_of(place.key, path.relative_to(root))):
                        with _holding(jobs.lock_path(job), _JOB_RUNS):
                            _rewrite_file(path)
                    else:
                        _rewrite_file(path)
                except (*_UNREADABLE, CratekitError):
                    failed += 1
    return failed


__all__ = [
    "BUSY_MS", "DIGESTED", "FROZEN", "IDENTITY", "NEVER_OPENED", "NO_WRITER", "OTHER_BUILD",
    "TORN_FILES", "Place", "Reading", "census", "clean", "library_away", "read_document",
]
