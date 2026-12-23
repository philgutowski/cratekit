"""Each step ``crate swipe apply`` takes on a music file, noted as it takes it (R-2987).

A genre or an energy band chosen on the phone rewrites the row's file, and a
disliked row's file goes to its volume's Trash. A rehearsal that watches the
music folders beside the pass sees them move, and asks these notes whether the
pass is what moved them (:func:`cratekit.intake.rehearsal.assert_untouched`).

A step is the file's path and its size, time and inode JUST BEFORE AND JUST
AFTER, so whoever reads it can follow the file from what it saw to what it sees,
and a write of anybody else's, to the same file too, breaks the chain.

Each is kept in the session record the write already belongs to: a genre's and
an energy band's own, and for a disliked file the record of the removal that
took its row out, which a pass finishing a stopped one's files adds to. NO
SESSION OF ITS OWN, which ``crate restore`` would list after every pass with
nothing to restore. Only this pass hands the writers it borrows a way to note,
so no other verb's record carries a step, and NOTHING IS NOTED WHILE A
REHEARSAL'S OWN BODY RUNS in this process, so no rehearsal can vouch for itself.

What else a pass writes, the library state beside its record, is told the same way
(R-3001): each state file its writers rewrite after the row is a step as a music
file is, and WHAT ITS SNAPSHOT HELD AT THE FIRST STEP, the next thing after it was
taken, is kept as one digest, so a file added to it or altered in it since is
nobody's.

A NOTE IS EVIDENCE AND NEVER A GATE: one that cannot be written is logged and
the pass goes on, and a rehearsal beside it reads the folder as it always did.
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

#: Where a session record's detail keeps the steps.
KEY = "swipe_files"

#: Where it keeps what the session's snapshot held, by :func:`held_in`.
CAPTURE_KEY = "swipe_capture"

#: Where a session's close names the captures it pruned, spelled as
#: ``core.session.PRUNED_KEY`` spells it, so this package names no more of the core.
PRUNED_KEY = "pruned_captures"

#: A file's size, time and inode; empty where it could not be read, which no
#: listing holds.
Stamp = tuple[int, ...]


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
    return hashlib.sha256("\0\0".join(sorted(found)).encode("utf-8", "surrogateescape")).hexdigest() if found else ""


@contextmanager
def noted(cfg: config.Config, record: session.SessionRecord, path: Path | str) -> Iterator[None]:
    """Run the body, which may rewrite ``path`` or take it away, and note what it did in ``record``.

    PERSISTED AT ONCE, before the next file, so a rehearsal that ends part way
    through the pass can read it. A body that changed nothing notes nothing, and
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
            except Exception:  # noqa: BLE001 - evidence for a rehearsal, never the pass's own error
                logger.warning("the step on %s could not be noted", path, exc_info=True)


def leaving(
    cfg: config.Config, sessions: Mapping[str, str]
) -> Callable[[str, str], AbstractContextManager[None]]:
    """What notes each removed row's file leaving, given the row and the file.

    ``sessions`` is each row's removal, by its session: this pass's, or the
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


__all__ = ["CAPTURE_KEY", "KEY", "PRUNED_KEY", "Stamp", "held_in", "leaving", "noted", "taken"]
