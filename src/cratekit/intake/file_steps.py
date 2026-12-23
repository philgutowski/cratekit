"""Each step a verb takes on a music file, noted as it takes it (R-2987, R-3000, R-3013).

A rehearsal that watches the music folders sees a file move when another verb
writes its tags, takes it away or brings one beside it, and asks these notes whether that
verb is what moved it (:func:`cratekit.intake.rehearsal.assert_untouched`).

A step is the file's path and its size, time and inode JUST BEFORE AND JUST
AFTER, so whoever reads it can follow the file from what it saw to what it sees,
and a write of anybody else's, to the same file too, breaks the chain.

Each is kept in the session record the write already belongs to: a tag write's
own, and for a file whose row a removal took out the record of that removal,
which a later pass finishing a stopped one's files adds to. A verb that keeps no
record, and any that brings a file to a new name, notes in A JOURNAL OF THEIR OWN
(R-3013), never a session made for it, which ``crate restore`` would list with
nothing to restore. It is installation state, so a rehearsal that lists the library
state never sees it, and one line a step, kept :data:`KEPT_FOR` at least: a later note
drops those past it once the oldest is past the :data:`SLACK` too.
``tests/test_music_file_writers.py`` names every module that writes a music file's
tags or art, trashes one or renames one, those that note and those that do not, whose
write stays the defect.

NOTHING IS NOTED WHILE A REHEARSAL'S OWN BODY RUNS in this process, and a
rehearsal's own records go to its area, so no rehearsal can vouch for itself:
which verb wrote a note is never asked.

What else a verb writes, the library state beside its record, is told the same way
(R-3001): each state file ``tag set`` and ``mirror-edits`` rewrite after the row is
a step as a music file is, and WHAT ITS SNAPSHOT HELD AT THE FIRST STEP, the
next thing after it was taken, is kept as one digest, so a file added to it or
altered in it since is nobody's.

A LATER PASS THAT FINISHES A STOPPED REMOVAL'S FILES ADDS TO A RECORD THE LIBRARY
HELD ALREADY (R-3015), so each step also keeps that record's size and time as it
stood before the step was written into it, and the time the record was then given.
A record cannot name its own size, so that time, set on it once written, is what
says nothing has written it since (:func:`since`). The tombstones are noted with
the file they are written for.

A NOTE IS EVIDENCE AND NEVER A GATE: one that cannot be written is logged and
the write goes on, and a rehearsal beside it reads the folder as it always did.
"""

from __future__ import annotations

import functools
import hashlib
import json
import logging
import os
import time
from collections.abc import Callable, Iterable, Iterator, Mapping
from contextlib import AbstractContextManager, contextmanager, nullcontext, suppress
from datetime import datetime, timedelta, timezone
from itertools import pairwise
from pathlib import Path
from typing import Any

from cratekit.core import config, locations, session
from cratekit.intake import rehearsal

logger = logging.getLogger(__name__)

#: Where a session record's detail keeps the steps. Named when ``swipe apply`` alone took
#: them, and kept, so a service still running that build is read.
KEY = "swipe_files"

#: The inventory entry of the journal, for the steps no session record keeps.
STATE_KEY = "file_steps"

#: How long the journal keeps a step at least: past any rehearsal that could ask of it.
KEPT_FOR = timedelta(days=2)

#: How far past that its first line may be before an append rewrites it, so few do.
SLACK = timedelta(days=1)

#: Where it keeps what the session's snapshot held, by :func:`held_in`.
CAPTURE_KEY = "swipe_capture"

#: Where a session's close names the captures it pruned, spelled as
#: ``core.session.PRUNED_KEY`` spells it, so this package names no more of the core.
PRUNED_KEY = "pruned_captures"

#: Two seconds in nanoseconds, the coarsest a volume keeps a file's time (FAT's), so the
#: time a record is given reads back as it was given on any.
_TICK = 2_000_000_000

#: A file's size, time and inode; empty where it could not be read, which no
#: listing holds.
Stamp = tuple[int, ...]

#: One step: the file, by the name paths are compared by, what it was and what it became.
Step = tuple[str, Stamp | None, Stamp | None]

#: What a writer runs each file's write inside, given the file.
Noting = Callable[[Path], AbstractContextManager[None]]


def _stamp(path: Path | str) -> Stamp | None:
    """The file as a folder's listing would name it, or ``None`` where there is none."""
    try:
        found = os.lstat(path)
    except FileNotFoundError:
        return None
    except (OSError, ValueError):  # the second for a path holding a null, which no file has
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


def _written(cfg: config.Config, record: session.SessionRecord, steps: Iterable[dict[str, Any]]) -> None:
    """Write ``steps`` into ``record``, each with the record as it stood and the time it is given."""
    path = config.state_path("session_log", cfg) / f"{rehearsal.slug(record.session_id)}.json"
    stood, given = _stamp(path), time.time_ns() // _TICK * _TICK
    record.detail.setdefault(KEY, []).extend(
        {**step, "record": list((stood or ())[:2]), "given": given} for step in steps
    )
    os.utime(session.write_record(record, cfg), ns=(given, given))


@contextmanager
def noted(
    cfg: config.Config, record: session.SessionRecord | None, *paths: Path | str
) -> Iterator[None]:
    """Run the body, which may rewrite, take away or bring each of ``paths``, and note what it
    did in ``record``, or in the journal where the verb keeps none.

    PERSISTED AT ONCE, before the next file, so a rehearsal that ends part way
    through the verb can read it. A body that changed nothing notes nothing, and
    neither does one a rehearsal runs. The first of a session notes what its
    snapshot holds, taken just before it.
    """
    if rehearsal.running():
        yield
        return
    if record is not None and record.snapshot_path and CAPTURE_KEY not in record.detail:
        record.detail[CAPTURE_KEY] = held_in(record.snapshot_path)
    before = [_stamp(path) for path in paths]
    try:
        yield
    finally:
        steps = [
            {"path": str(path), "before": was, "after": now}
            for path, was in zip(paths, before, strict=True) if (now := _stamp(path)) != was
        ]
        if steps:
            try:
                if record is None:
                    _journalled(cfg, steps)
                else:
                    _written(cfg, record, steps)
            except Exception:  # noqa: BLE001 - evidence for a rehearsal, never the write's own error
                logger.warning("the step on %s could not be noted", steps[0]["path"], exc_info=True)


def noting(cfg: config.Config, record: session.SessionRecord | None = None) -> Noting:
    """What notes each file one verb writes, in its session's record, or in the journal."""
    return functools.partial(noted, cfg, record)


def brought(cfg: config.Config, path: Path | str, target: Path | str) -> AbstractContextManager[None]:
    """What notes a file going from ``path`` to ``target``, with the ``._`` file macOS makes
    beside the new name on a volume with no extended attributes.

    TAKEN BEFORE THE NAME IS CLAIMED, since a claim makes an empty file there, and a
    file that arrives is followed from nothing.
    """
    target = Path(target)
    return noted(cfg, None, path, target, target.with_name(f"._{target.name}"))


def _journalled(cfg: config.Config, steps: Iterable[Mapping[str, Any]]) -> None:
    """Append ``steps`` to the journal, first dropping the lines past their time.

    EACH APPEND OPENS A LINE OF ITS OWN, so one cut off part way swallows none after it.
    """
    now, path = datetime.now(timezone.utc), config.state_path(STATE_KEY, cfg)
    lines = "".join("\n" + json.dumps({"at": now.isoformat(), **step}) for step in steps) + "\n"
    with config.exclusive_lock(path.with_name(path.name + ".lock")):
        held = path.read_bytes().split(b"\n") if path.exists() and _aged(path, now) else None
        if held is None and path.exists():
            config.append_durable_bytes(lines.encode(), path)
            return
        kept = [line for line in held or () if (at := _at(line)) is not None and at >= now - KEPT_FOR]
        config.atomic_write_bytes(b"\n".join(kept) + lines.encode(), path)


def _at(line: bytes) -> datetime | None:
    """When one line of the journal was noted, or ``None`` where it does not say."""
    try:
        at = datetime.fromisoformat(json.loads(line)["at"])
    except (ValueError, KeyError, TypeError):
        return None
    return at if at.tzinfo is not None else None


def _aged(path: Path, now: datetime) -> bool:
    """Whether the journal's oldest line is past its time and the slack, or does not say."""
    with path.open("rb") as lines:
        first = next((line for line in lines if line.strip()), b"")
    at = _at(first)
    return at is None or at < now - KEPT_FOR - SLACK


def journal(cfg: config.Config) -> tuple[Step, ...] | None:
    """Every step the journal holds, in the order they were noted; ``None`` where it is there
    and cannot be read, which vouches for nothing. A line cut off or not as written is no step."""
    try:
        lines = config.state_path(STATE_KEY, cfg).read_bytes().split(b"\n")
    except FileNotFoundError:
        return ()
    except OSError:
        return None
    found = []
    for line in lines:
        with suppress(ValueError, KeyError, TypeError, OverflowError, RecursionError):
            found.append(_step(json.loads(line)))
    return tuple(found)


def leaving(
    cfg: config.Config, sessions: Mapping[str, str]
) -> Callable[[str, str], AbstractContextManager[None]]:
    """What notes each removed row's file leaving, given the row and the file, and the tombstone
    written for it.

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
        if record is None:
            return nullcontext()
        return noted(cfg, record, path, config.state_path("tombstones", cfg))

    return note


def _step(one: Mapping[str, Any]) -> Step:
    """One step as it was written down."""
    before, after = (None if at is None else tuple(map(int, at)) for at in (one["before"], one["after"]))
    return locations.norm_for_compare(str(one["path"])), before, after


def _followed(steps: Iterable[Mapping[str, Any]]) -> dict[str, dict[Stamp | None, Stamp | None]]:
    found: dict[str, dict[Stamp | None, Stamp | None]] = {}
    for path, before, after in map(_step, steps):
        found.setdefault(path, {})[before] = after
    return found


def taken(records: Iterable[session.SessionRecord]) -> dict[str, dict[Stamp | None, Stamp | None]]:
    """Each file the records note a step on: what it was to what it became."""
    return _followed(one for record in records for one in record.detail.get(KEY) or ())


def since(
    record: session.SessionRecord, was: Stamp, now: Stamp
) -> dict[str, dict[Stamp | None, Stamp | None]]:
    """What the record notes since its file stood as ``was``, a size and a time, where it is now ``now``.

    NOTHING UNLESS THE STEPS ACCOUNT FOR EVERY WRITE OF IT (R-3015): one kept it as it
    was, each after found it with the time the one before gave it, and it holds now the
    time the last gave it. So one written by anything else, before, between or after,
    vouches for nothing, and neither does one whose steps an older build noted.
    """
    steps = record.detail.get(KEY) or ()
    first = next((at for at, one in enumerate(steps) if tuple(one.get("record") or ()) == was), None)
    if first is None:
        return {}
    writes = list(dict.fromkeys((tuple(one["record"]), one["given"]) for one in steps[first:]))
    unbroken = all(stood[1] == given for (_, given), (stood, _) in pairwise(writes))
    return _followed(steps[first:]) if unbroken and writes[-1][1] == now[1] else {}


__all__ = [
    "CAPTURE_KEY", "KEPT_FOR", "KEY", "PRUNED_KEY", "STATE_KEY", "Noting", "Stamp", "Step", "brought",
    "held_in", "journal", "leaving", "noted", "noting", "since", "taken",
]
