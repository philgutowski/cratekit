"""The tag write log: one line per tag write, so a report shows which verbs
rewrite which audio files between backups (U1103).

Every writer in :mod:`cratekit.core.tags` reaches :func:`record` through its one
save seam, so no verb logs for itself. A backup sends a rewritten audio file
whole, so how often a file was rewritten, and by which verb, is what makes a
backup large.

THE VERB. :func:`verb` stamps the running verb's name on a context variable,
set once by the dispatcher around every verb and every job, so a writer never
passes it; a write outside any verb reads :data:`UNATTRIBUTED`.

NEVER IN THE WAY. A row that cannot be appended is logged at debug and
dropped: the log explains a backup's size, and a tag write must not fail
because its explanation could not be kept. A write that fails logs nothing.

INSTALLATION STATE. The log lives in the installation state directory, never
on the music volume, so no backup carries it; rows older than
:data:`RETENTION_DAYS` are dropped on the next append that finds one.
"""

from __future__ import annotations

import json
import logging
import os
from collections.abc import Iterable, Iterator, Sequence
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

from cratekit.core import config

log = logging.getLogger(__name__)

#: The inventory entry this module owns.
STATE_KEY = "tag_write_log"

#: How long a row is kept. Long enough to span many backups at the five day rule.
RETENTION_DAYS = 90

#: The verb a write outside any dispatched verb is logged under.
UNATTRIBUTED = "unattributed"

#: What a writer did: set fields, removed fields, removed every tag block, or
#: embedded or repaired cover art.
WRITE = "write"
CLEAR = "clear"
STRIP = "strip"
ART = "art"
ACTIONS = (WRITE, CLEAR, STRIP, ART)

#: Slack past :data:`RETENTION_DAYS` before an append rewrites the log, so a
#: job run at one time each day does not rewrite it on every append.
PRUNE_SLACK = timedelta(days=1)

_VERB: ContextVar[str | None] = ContextVar("cratekit_tag_write_verb", default=None)


@contextmanager
def verb(name: str) -> Iterator[None]:
    """Attribute every tag write inside this block to verb ``name``."""
    token = _VERB.set(name.replace(".", " "))
    try:
        yield
    finally:
        _VERB.reset(token)


def current_verb() -> str:
    """The verb a write now would be logged under."""
    return _VERB.get() or UNATTRIBUTED


@dataclass(frozen=True, slots=True)
class Row:
    """One logged write."""

    at: datetime
    path: str
    verb: str
    action: str
    fields: tuple[str, ...]
    size_before: int | None
    size_after: int | None
    no_op: bool

    def to_json(self) -> dict[str, object]:
        return {
            "at": self.at.isoformat(),
            "path": self.path,
            "verb": self.verb,
            "action": self.action,
            "fields": list(self.fields),
            "size_before": self.size_before,
            "size_after": self.size_after,
            "no_op": self.no_op,
        }


def path_for() -> Path:
    """Where the log lives, through ``state_path`` so the inventory knows it."""
    return config.state_path(STATE_KEY)


def file_size(path: Path) -> int | None:
    """``path``'s size in bytes, or None when it cannot be read."""
    try:
        return path.stat().st_size
    except OSError:
        return None


def record(
    path: Path,
    *,
    action: str,
    fields: Sequence[str],
    size_before: int | None,
    size_after: int | None,
    no_op: bool,
    now: datetime | None = None,
) -> None:
    """Append one row for a write that finished. Never raises."""
    row = Row(
        at=now or datetime.now(timezone.utc),
        # Absolute, so one file written by two spellings of its path is one file.
        path=os.path.abspath(path),
        verb=current_verb(),
        action=action,
        fields=tuple(fields),
        size_before=size_before,
        size_after=size_after,
        no_op=no_op,
    )
    try:
        _append(row)
    except Exception as exc:  # noqa: BLE001 - the log must never fail a tag write
        log.debug("could not log the tag write on %s: %s", path, exc)


def _encode(row: Row) -> bytes:
    return (json.dumps(row.to_json(), sort_keys=True) + "\n").encode()


def _append(row: Row) -> None:
    target = path_for()
    with config.exclusive_lock(target.with_name(target.name + ".lock")):
        if not target.exists():
            config.atomic_write_bytes(_encode(row), target)
            return
        if _first_is_stale(target, row.at - PRUNE_SLACK):
            kept = [one for one in _parse(target) if not _expired(one, row.at)]
            config.atomic_write_bytes(b"".join(_encode(one) for one in [*kept, row]), target)
            return
        # A torn last line (a write cut off) is closed first, so it stays one
        # unreadable line and never swallows this row.
        lead = b"" if _ends_whole(target) else b"\n"
        config.append_durable_bytes(lead + _encode(row), target)


def _ends_whole(target: Path) -> bool:
    """True when the log is empty or its last byte ends a line."""
    with target.open("rb") as handle:
        handle.seek(0, os.SEEK_END)
        if handle.tell() == 0:
            return True
        handle.seek(-1, os.SEEK_END)
        return handle.read(1) == b"\n"


def _expired(row: Row, now: datetime) -> bool:
    return row.at < now - timedelta(days=RETENTION_DAYS)


def _first_is_stale(target: Path, now: datetime) -> bool:
    """True when the oldest row has aged out, read off the first line alone."""
    with target.open("rb") as handle:
        first = handle.readline()
    one = _row(first)
    return one is None or _expired(one, now)


def _row(line: bytes) -> Row | None:
    """One line as a row, or None for a torn or foreign line."""
    try:
        data = json.loads(line)
        at = datetime.fromisoformat(data["at"])
        if at.tzinfo is None:
            return None
        return Row(
            at=at,
            path=str(data["path"]),
            verb=str(data["verb"]),
            action=str(data["action"]),
            fields=tuple(str(f) for f in data["fields"]),
            size_before=_size(data["size_before"]),
            size_after=_size(data["size_after"]),
            no_op=bool(data["no_op"]),
        )
    except (ValueError, KeyError, TypeError):
        return None


def _size(value: object) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError("a size is a whole number of bytes")
    return value


def _parse(target: Path) -> list[Row]:
    with target.open("rb") as handle:
        return [one for one in map(_row, handle) if one is not None]


@dataclass(frozen=True, slots=True)
class Reading:
    """The log as read: its rows in order, and how many lines did not parse."""

    rows: tuple[Row, ...]
    unreadable: int


def read(*, since: datetime | None = None) -> Reading:
    """Every row at or after ``since``; an absent log reads as empty.

    A line that does not parse is counted, never silently dropped, since a
    report over rows it could not read must say so.
    """
    target = path_for()
    if not target.exists():
        return Reading(rows=(), unreadable=0)
    rows: list[Row] = []
    unreadable = 0
    with target.open("rb") as handle:
        for line in handle:
            if not line.strip():
                continue
            one = _row(line)
            if one is None:
                unreadable += 1
            elif since is None or one.at >= since:
                rows.append(one)
    return Reading(rows=tuple(rows), unreadable=unreadable)


@dataclass(frozen=True, slots=True)
class FileTally:
    """One file the rows rewrote: how often, by which verbs, what a backup sends."""

    path: str
    rewrites: int
    no_ops: int
    #: The verbs that rewrote it, most rewrites first.
    verbs: tuple[str, ...]
    #: Its size after the latest rewrite, which is what the next backup sends
    #: whole, or None where that size could not be read.
    size: int | None


@dataclass(frozen=True, slots=True)
class VerbTally:
    """One verb: how many rewrites it made, of how many files, and its no ops."""

    verb: str
    rewrites: int
    files: int
    no_ops: int


@dataclass(frozen=True, slots=True)
class Summary:
    """What the rows say, ranked: files by rewrites, then verbs by rewrites."""

    files: tuple[FileTally, ...]
    verbs: tuple[VerbTally, ...]
    rewrites: int
    no_ops: int
    #: The sum of every rewritten file's latest size.
    bytes: int
    #: Rewritten files whose size could not be read, so ``bytes`` leaves them out.
    unsized: int


def summarize(rows: Sequence[Row]) -> Summary:
    """Tally ``rows`` per file and per verb, the most rewritten first."""
    per_file: dict[str, list[Row]] = {}
    for one in rows:
        per_file.setdefault(one.path, []).append(one)
    files: list[FileTally] = []
    for path, written in per_file.items():
        rewrites = [one for one in written if not one.no_op]
        if not rewrites:
            continue
        files.append(
            FileTally(
                path=path,
                rewrites=len(rewrites),
                no_ops=len(written) - len(rewrites),
                verbs=_ranked(one.verb for one in rewrites),
                size=max(rewrites, key=lambda one: one.at).size_after,
            )
        )
    files.sort(key=lambda one: (-one.rewrites, one.path))
    verbs: dict[str, tuple[int, set[str], int]] = {}
    for one in rows:
        count, touched, quiet = verbs.get(one.verb, (0, set(), 0))
        if one.no_op:
            verbs[one.verb] = (count, touched, quiet + 1)
        else:
            verbs[one.verb] = (count + 1, touched | {one.path}, quiet)
    verb_tallies = sorted(
        (
            VerbTally(verb=name, rewrites=count, files=len(touched), no_ops=quiet)
            for name, (count, touched, quiet) in verbs.items()
        ),
        key=lambda one: (-one.rewrites, one.verb),
    )
    return Summary(
        files=tuple(files),
        verbs=tuple(verb_tallies),
        rewrites=sum(one.rewrites for one in files),
        no_ops=sum(1 for one in rows if one.no_op),
        bytes=sum(one.size for one in files if one.size is not None),
        unsized=sum(1 for one in files if one.size is None),
    )


def _ranked(names: Iterable[str]) -> tuple[str, ...]:
    counts: dict[str, int] = {}
    for name in names:
        counts[name] = counts.get(name, 0) + 1
    return tuple(sorted(counts, key=lambda name: (-counts[name], name)))
