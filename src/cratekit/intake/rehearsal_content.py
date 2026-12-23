"""What a SQLite database holds, read from its files and never by opening it (U1209).

A rehearsal proves the live database unmoved by reading its content before and
after. Its files are not its content: a reader that opens the database makes an
empty write ahead log and a shared memory file, and the last one to close folds
the log into the main file and removes both, with nothing written by anyone.

So the reading is the main file with the log's COMMITTED pages laid over it,
which is what any reader of the database is shown, whether or not the log has
been folded in. A log that is absent, empty or holds no commit lays nothing
over; one holding a commit nobody checkpointed yet changes the reading, as it
changed the database. THE SHARED MEMORY FILE IS NEVER READ, an index of the log
alone. Pages are laid over as the bytes on disk, so an encrypted database reads
the same way and needs no key. SQLite itself is never asked, since its close is
what folds the log.
"""

from __future__ import annotations

import hashlib
import struct
from pathlib import Path

#: The write ahead log's name beside its database.
LOG_SUFFIX = "-wal"

#: SQLite's log format, https://www.sqlite.org/fileformat2.html section 4: the
#: header's magic by the byte order its checksums are read in, and its version.
_ORDER = {0x377F0682: "<", 0x377F0683: ">"}
_VERSION = 3007000
_HEADER = 32
_FRAME = 24
_PAGE_SIZES = frozenset(512 << n for n in range(8))


def _checksum(data: bytes, order: str, first: int, second: int) -> tuple[int, int]:
    """SQLite's running log checksum over ``data``, carried on from ``first`` and ``second``."""
    for one, two in struct.iter_unpack(f"{order}II", data):
        first = (first + one + second) & 0xFFFFFFFF
        second = (second + two + first) & 0xFFFFFFFF
    return first, second


def _committed(log: bytes) -> tuple[int, int, dict[int, int]] | None:
    """The page size, the pages the database has, and where in ``log`` each committed page is.

    The pages are 0 and the places empty when no frame is committed, and ``None``
    answers a log whose header SQLite would not honour. Frames are read as
    SQLite's own recovery reads them, up to the first whose salts are not the
    header's or whose checksum does not follow, and kept up to the last commit:
    one past it was left by an earlier use of the log, or never committed.
    """
    if len(log) < _HEADER:
        return None
    magic, version, size, _sequence, *salts = struct.unpack(">6I", log[:24])
    order = _ORDER.get(magic)
    if order is None or version != _VERSION or size not in _PAGE_SIZES:
        return None
    running = _checksum(log[:24], order, 0, 0)
    if running != struct.unpack(">2I", log[24:_HEADER]):
        return None
    pages, places, waiting = 0, {}, {}
    for at in range(_HEADER, len(log) - _FRAME - size + 1, _FRAME + size):
        number, after, *held = struct.unpack(">4I", log[at : at + 16])
        if held != salts:
            break
        body = at + _FRAME
        running = _checksum(log[at : at + 8] + log[body : body + size], order, *running)
        if running != struct.unpack(">2I", log[at + 16 : body]):
            break
        waiting[number] = body
        if after:
            pages = after
            places.update(waiting)
            waiting.clear()
    return size, pages, places


def committed_content(database: Path) -> str | None:
    """The digest of what ``database`` holds, or ``None`` where there is no such file.

    THE LOG IS READ BEFORE THE MAIN FILE, and a log that goes as it is opened is
    read as absent: a reader that closes in the middle then folds in only pages
    already laid over. A log SQLite would not honour is no log to SQLite, and
    here is hashed whole beside the main file, never passed over as empty.
    """
    try:
        log = database.with_name(database.name + LOG_SUFFIX).read_bytes()
    except FileNotFoundError:
        log = b""
    found = _committed(log) if log else (0, 0, {})
    size, pages, places = found or (0, 0, {})
    digest = hashlib.sha256()
    try:
        with database.open("rb") as handle:
            if places:
                for number in range(1, pages + 1):
                    held = handle.read(size)
                    at = places.get(number)
                    digest.update(held if at is None else log[at : at + size])
            else:
                for block in iter(lambda: handle.read(1 << 20), b""):
                    digest.update(block)
    except FileNotFoundError:
        return None
    if found is None:
        digest.update(b"a log SQLite cannot read\0" + log)
    return digest.hexdigest()


__all__ = ["LOG_SUFFIX", "committed_content"]
