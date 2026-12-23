"""Each step a verb takes on a music file, noted as it takes it (R-2987, R-3000).

A rehearsal that watches the music folders sees a file move when another verb
writes its tags or takes it away beside it, and asks these notes whether that
verb is what moved it (:func:`cratekit.intake.rehearsal.assert_untouched`).

A step is the file's path and its size, time and inode JUST BEFORE AND JUST
AFTER, so whoever reads it can follow the file from what it saw to what it sees,
and a write of anybody else's, to the same file too, breaks the chain.

Each is kept in the session record the write already belongs to: a tag write's
own, and for a file whose row a removal took out the record of that removal,
which a later pass finishing a stopped one's files adds to. NO SESSION OF ITS
OWN, which ``crate restore`` would list with nothing to restore, so a verb that
keeps no record notes nothing, and its write stays the defect.
``tests/test_music_file_writers.py`` names every module that
writes a music file's tags or art or trashes one, those that note and those that
do not; a rename or a file landed is noted by none.

NOTHING IS NOTED WHILE A REHEARSAL'S OWN BODY RUNS in this process, and a
rehearsal's own records go to its area, so no rehearsal can vouch for itself:
which verb wrote a note is never asked.

What else a verb writes, the library state beside its record, is told the same way
(R-3001): each state file ``tag set`` and ``mirror-edits`` rewrite after the row is
a step as a music file is, and WHAT ITS SNAPSHOT HELD AT THE FIRST STEP, the
next thing after it was taken, is kept as one digest, so a file added to it or
altered in it since is nobody's.

A NOTE IS EVIDENCE AND NEVER A GATE: one that cannot be written is logged and
the write goes on, and a rehearsal beside it reads the folder as it always did.
"""

from __future__ import annotations

import functools
import hashlib
import logging
import os
from collections.abc import Callable, Iterable, Iterator, Mapping
from contextlib import AbstractContextManager, contextmanager, nullcontext
from pathlib import Path

from cratekit.core import config, locations, session
from cratekit.intake import rehearsal

logger = logging.getLogger(__name__)

#: Where a session record's detail keeps the steps. Named when ``swipe apply`` alone took
#: them, and kept, so a service still running that build is read.
KEY = "swipe_files"

#: Where it keeps what the session's snapshot held, by :func:`held_in`.
CAPTURE_KEY = "swipe_capture"

#: Where a session's close names the captures it pruned, spelled as
#: ``core.session.PRUNED_KEY`` spells it, so this package names no more of the core.
PRUNED_KEY = "pruned_captures"

#: A file's size, time and inode; empty where it could not be read, which no
#: listing holds.
Stamp = tuple[int, ...]

#: What a writer runs each file's write inside, given the file.
Noting = Callable[[Path], AbstractContextManager[None]]


def _stamp(path: Path | str) -> Stamp | None:
    """The file as a folder's listing would name it, or ``None`` where there is none."""
    try:
        found = os.lstat(path)
    except FileNotFoundError:
        return None
    except OSError:
        return ()
    return (found.st_size, found.st_mtime_ns, found.st_ino)


def held_in(folder: Path | str) -> str:
    """A digest of every file under ``folder``, its name, size and time; empty where one
    cannot be read or none is there, which vouches for nothing."""
    found = []
    try:
        for root, _dirs, files in os.walk(folder):
            for name in files:
                path = os.path.join(root, name)
                stat = os.lstat(path)
                found.append(f"{os.path.relpath(path, folder)}\0{stat.st_size}\0{stat.st_mtime_ns}")
    except OSError:
        return ""
    return hashlib.sha256(os.fsencode("\0\0".join(sorted(found)))).hexdigest() if found else ""


@contextmanager
def noted(cfg: config.Config, record: session.SessionRecord, path: Path | str) -> Iterator[None]:
    """Run the body, which may rewrite ``path`` or take it away, and note what it did in ``record``.

    PERSISTED AT ONCE, before the next file, so a rehearsal that ends part way
    through the verb can read it. A body that changed nothing notes nothing, and
    neither does one a rehearsal runs. The first of a session notes what its
    snapshot holds, taken just before it.
    """
    if rehearsal.running():
        yield
        return
    if record.snapshot_path and CAPTURE_KEY not in record.detail:
        record.detail[CAPTURE_KEY] = held_in(record.snapshot_path)
    before = _stamp(path)
    try:
        yield
    finally:
        after = _stamp(path)
        if after != before:
            record.detail.setdefault(KEY, []).append(
                {"path": str(path), "before": before, "after": after}
            )
            try:
                session.write_record(record, cfg)
            except Exception:  # noqa: BLE001 - evidence for a rehearsal, never the write's own error
                logger.warning("the step on %s could not be noted", path, exc_info=True)


def noting(cfg: config.Config, record: session.SessionRecord) -> Noting:
    """What notes each file one session writes, in its own record."""
    return functools.partial(noted, cfg, record)


def leaving(
    cfg: config.Config, sessions: Mapping[str, str]
) -> Callable[[str, str], AbstractContextManager[None]]:
    """What notes each removed row's file leaving, given the row and the file.

    ``sessions`` is each row's removal, by its session: the caller's own, or the
    stopped one's whose files it finishes. A record that cannot be read again
    takes no note.
    """

    @functools.cache
    def record_of(session_id: str) -> session.SessionRecord | None:
        try:
            return session.read_record(session_id, cfg)
        except Exception:  # noqa: BLE001 - as above
            logger.warning("session %s could not be read to note its files", session_id, exc_info=True)
            return None

    def note(content_id: str, path: str) -> AbstractContextManager[None]:
        record = record_of(sessions.get(content_id, ""))
        return nullcontext() if record is None else noted(cfg, record, path)

    return note


def taken(records: Iterable[session.SessionRecord]) -> dict[str, dict[Stamp | None, Stamp | None]]:
    """Each file the records note a step on: what it was to what it became."""
    found: dict[str, dict[Stamp | None, Stamp | None]] = {}
    for record in records:
        for one in record.detail.get(KEY) or ():
            before, after = (None if at is None else tuple(at) for at in (one["before"], one["after"]))
            found.setdefault(locations.norm_for_compare(str(one["path"])), {})[before] = after
    return found


__all__ = [
    "CAPTURE_KEY", "KEY", "PRUNED_KEY", "Noting", "Stamp", "held_in", "leaving", "noted", "noting", "taken",
]
