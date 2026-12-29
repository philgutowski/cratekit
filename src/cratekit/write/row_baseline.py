"""Each row's genre and vox as Cratekit last left or saw them: how a hand change in rekordbox is told (U1026).

Phillip's rule of 2026-12-01: A VALUE A PERSON SET IS NEVER OVERWRITTEN BY AN
AUTOMATIC PASS. A change made by hand in rekordbox itself leaves no answer,
mark or record Cratekit can read, so this keeps one: for each row, by content
id, the genre word and the vocal My Tags it carries (``vox``, ``male vox``,
``female vox``) as Cratekit last left or saw them. A row that now says otherwise, with no Cratekit write since
to explain it, was changed by hand. ``tag rows`` and ``metadata mytags-vocals``
read it and record what they saw; EVERY WRITER OF A ROW'S GENRE OR VOCAL TAGS
records what it wrote (``tag rows``, ``tag suggest``, ``tag set`` and the
phone's genres, the account's mirror edits, ``mytags-vocals`` and ``swipe
apply``'s vocals, the native landing's genre and vocals), so a Cratekit change
is never read as a hand one.

A HAND CHANGE IS STICKY UNTIL IT IS SETTLED: a reader records only the rows it
did not judge changed by hand, so a hand row keeps differing from its baseline
on every run until a write settles it (the genre copied to its file, a phone
answer applied).

NO BASELINE IS NOT NO CHANGE. A row with none (every row on the first run) is
read as before this unit and counted as unjudged, so a run says how much it
could not judge. A DATABASE THAT WENT BACKWARD is read the same way: the
baseline keeps rekordbox's local update count, and a count lower than it means
the rows were put back by hand from an older copy, whose values would read as
hand changes; every row is then unjudged. A Cratekit restore puts the baseline
back with the rows, since the entry is COUPLED (:mod:`cratekit.core.state_files`).

AN UNREADABLE BASELINE REFUSES. Read as empty it would call every hand change
unjudged and write over it.

Layer: write. It reads and writes one state file and opens no database.
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path
from types import MappingProxyType
from typing import Any

from cratekit.core import config, convergence
from cratekit.core.cause import refuse

#: The state entry the baseline is kept in, under the library's state.
STATE_KEY = "row_baseline"

#: The lock serializing every read-modify-write of the entry, a declared entry.
LOCK_KEY = "row_baseline_lock"

#: Bumped only on an incompatible change; another version is refused, not guessed.
SCHEMA_VERSION = 1

#: The two surfaces a baseline keeps: the genre word, and the vocal My Tags
#: carried, kept sorted.
GENRE = "genre"
VOCALS = "vocals"
FIELDS: tuple[str, ...] = (GENRE, VOCALS)

#: How many rows one query names.
_CHUNK = 500

#: The refusal an unreadable baseline gives.
UNREADABLE = "row-baseline-unreadable"

_ORIGIN = ("write", "row_baseline")


class Verdict(StrEnum):
    """What a row's value says against its baseline."""

    #: As Cratekit last left or saw it.
    SAME = "same"
    #: Otherwise than Cratekit last left or saw it: changed by hand.
    HAND = "hand"
    #: No baseline to judge against.
    UNJUDGED = "unjudged"


@dataclass(frozen=True, slots=True)
class Baseline:
    """The recorded values, by field then content id, and the update count they were taken at."""

    values: Mapping[str, Mapping[str, Any]] = field(
        default_factory=lambda: MappingProxyType({name: MappingProxyType({}) for name in FIELDS})
    )
    local_usn: int | None = None
    #: True when the database's update count is lower than the one recorded.
    went_backward: bool = False

    def judge(self, name: str, content_id: str, value: Any) -> Verdict:
        """The verdict on one row's ``name`` field now holding ``value``."""
        if self.went_backward:
            return Verdict.UNJUDGED
        recorded = self.values[name]
        if content_id not in recorded:
            return Verdict.UNJUDGED
        return Verdict.SAME if recorded[content_id] == value else Verdict.HAND


def path_of(cfg: config.Config) -> Path:
    return config.state_path(STATE_KEY, cfg)


def _unreadable(path: Path, why: str) -> Exception:
    return refuse(
        UNREADABLE,
        f"the record of each row's genre and vox as Cratekit last left them, at "
        f"{path}, could not be read ({why}), so a change a person made by hand in "
        f"rekordbox cannot be told from a row lagging its file, and nothing is "
        f"planned over it",
        steps=(
            f"delete {path}; the next run then judges no row, says how many it "
            f"could not judge, and records the library as it finds it",
        ),
        origin=_ORIGIN,
        detail={"baseline": str(path)},
    )


def vocals(values: Iterable[str]) -> tuple[str, ...]:
    """The vocal values a row carries, as the baseline keeps them: sorted, once each."""
    return tuple(sorted(set(values)))


def _field(path: Path, found: Any, name: str) -> Mapping[str, Any]:
    kept = found.get(name, {})
    if not isinstance(kept, dict):
        raise _unreadable(path, f"its {name} entries are not a mapping")
    read: dict[str, Any] = {}
    for content_id, value in kept.items():
        if name == GENRE and type(value) is str:
            read[content_id] = value
        elif (
            name == VOCALS
            and type(value) is list
            and all(type(one) is str for one in value)
            and list(vocals(value)) == value
        ):
            read[content_id] = tuple(value)
        else:
            raise _unreadable(path, f"row {content_id}'s {name} is {value!r}")
    return MappingProxyType(read)


def read_recorded(cfg: config.Config) -> Baseline:
    """The baseline as recorded, with no database consulted. A missing file is an
    empty baseline; any other failure refuses."""
    path = path_of(cfg)
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return Baseline()
    except (OSError, ValueError) as exc:
        raise _unreadable(path, f"{type(exc).__name__}: {exc}") from exc
    try:
        found = json.loads(text)
    except ValueError as exc:
        raise _unreadable(path, f"not JSON: {exc}") from exc
    if not isinstance(found, dict) or found.get("schema_version") != SCHEMA_VERSION:
        raise _unreadable(path, f"not a baseline of schema version {SCHEMA_VERSION}")
    usn = found.get("local_usn")
    if usn is not None and (not isinstance(usn, int) or isinstance(usn, bool)):
        raise _unreadable(path, f"its update count is {usn!r}")
    values = MappingProxyType({name: _field(path, found, name) for name in FIELDS})
    return Baseline(values=values, local_usn=usn)


def update_count(db: Any) -> int:
    """How many updates the database has counted, a number rekordbox only ever raises."""
    return convergence.probe(db).local_usn


def read(cfg: config.Config, db: Any) -> Baseline:
    """The baseline, judged against ``db``'s local update count: a count lower than
    the recorded one makes every row unjudged (the module docstring says why)."""
    recorded = read_recorded(cfg)
    if recorded.local_usn is None:
        return recorded
    current = update_count(db)
    if current >= recorded.local_usn:
        return recorded
    return Baseline(values=recorded.values, local_usn=recorded.local_usn, went_backward=True)


def record(cfg: config.Config, db: Any, name: str, seen: Mapping[str, Any]) -> None:
    """Record each named row's ``name`` field as ``seen``, beside every other row's,
    at ``db``'s update count now. A baseline from a database that went backward is
    dropped first, since its values describe rows the database no longer has.

    CALLED AFTER A COMMIT, NEVER BEFORE, so a crash between the two leaves a row
    reading as changed by hand, which writes over nothing.
    """
    if name not in FIELDS:
        raise ValueError(f"{name!r} is not a baseline field; fields: {FIELDS}")
    current = update_count(db)
    with config.exclusive_lock(config.state_path(LOCK_KEY, cfg)):
        was = read_recorded(cfg)
        backward = was.local_usn is not None and current < was.local_usn
        values = {
            one: ({} if backward else dict(was.values[one])) for one in FIELDS
        }
        values[name].update(
            {str(key): (vocals(value) if name == VOCALS else value) for key, value in seen.items()}
        )
        _save(cfg, values, current)


def genres(db: Any, content_ids: Iterable[str]) -> dict[str, str]:
    """Each named live row's genre word as the database holds it, from SQL; a row
    gone or soft deleted is not named."""
    from sqlalchemy import bindparam, text

    wanted = sorted({str(one) for one in content_ids})
    found: dict[str, str] = {}
    query = text(
        "SELECT c.ID, g.Name FROM djmdContent c LEFT JOIN djmdGenre g ON g.ID = c.GenreID "
        "WHERE c.ID IN :ids AND COALESCE(c.rb_local_deleted, 0) = 0"
    ).bindparams(bindparam("ids", expanding=True))
    for start in range(0, len(wanted), _CHUNK):
        for content_id, name in db.session.execute(query, {"ids": wanted[start : start + _CHUNK]}):
            found[str(content_id)] = str(name or "").strip()
    return found


def record_genres(cfg: config.Config, db: Any, content_ids: Iterable[str]) -> None:
    """Record each named row's genre as the database now holds it: what every
    writer of a row's genre calls after its commit, so its own change is never
    read as a hand one."""
    record(cfg, db, GENRE, genres(db, content_ids))


def _save(cfg: config.Config, values: Mapping[str, Mapping[str, Any]], usn: int) -> None:
    payload = {
        "schema_version": SCHEMA_VERSION,
        "local_usn": usn,
        GENRE: dict(sorted(values[GENRE].items())),
        VOCALS: {key: list(value) for key, value in sorted(values[VOCALS].items())},
    }
    config.atomic_write_bytes(
        json.dumps(payload, indent=1, sort_keys=True).encode("utf-8") + b"\n", path_of(cfg)
    )


def assert_readable(cfg: config.Config) -> None:
    """Refuse now, before a write, over a baseline the write could not record into,
    so no writer commits and then refuses (U1026)."""
    read_recorded(cfg)


def unjudged(verdicts: Iterable[Verdict]) -> int:
    """How many of the verdicts could not judge."""
    return sum(1 for verdict in verdicts if verdict is Verdict.UNJUDGED)


__all__: Sequence[str] = (
    "FIELDS", "GENRE", "LOCK_KEY", "SCHEMA_VERSION", "STATE_KEY", "UNREADABLE", "VOCALS",
    "Baseline", "Verdict", "assert_readable", "genres", "path_of", "read", "read_recorded", "record",
    "record_genres", "unjudged", "vocals",
)
