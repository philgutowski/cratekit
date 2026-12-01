"""Each row's genre and vox as Cratekit last left or saw them: how a hand change in rekordbox is told (U1026).

Phillip's rule of 2026-12-01: A VALUE A PERSON SET IS NEVER OVERWRITTEN BY AN
AUTOMATIC PASS. A change made by hand in rekordbox itself leaves no answer,
mark or record Cratekit can read, so this keeps one: for each row, by content
id, the genre word and whether it carries the ``vox`` My Tag as Cratekit last
left or saw them. A row that now says otherwise, with no Cratekit write since
to explain it, was changed by hand. ``tag rows`` and ``metadata mytags-vocals``
read it; each records what it saw and what it wrote, so its own change is
never read as a hand one.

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

#: The two surfaces a baseline keeps: the genre word, and whether ``vox`` is carried.
GENRE = "genre"
VOX = "vox"
FIELDS: tuple[str, ...] = (GENRE, VOX)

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


def _field(path: Path, found: Any, name: str) -> Mapping[str, Any]:
    kept = found.get(name, {})
    if not isinstance(kept, dict):
        raise _unreadable(path, f"its {name} entries are not a mapping")
    wanted = str if name == GENRE else bool
    for content_id, value in kept.items():
        if type(value) is not wanted:
            raise _unreadable(path, f"row {content_id}'s {name} is {value!r}")
    return MappingProxyType(dict(kept))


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


def read(cfg: config.Config, db: Any) -> Baseline:
    """The baseline, judged against ``db``'s local update count: a count lower than
    the recorded one makes every row unjudged (the module docstring says why)."""
    recorded = read_recorded(cfg)
    if recorded.local_usn is None:
        return recorded
    current = convergence.probe(db).local_usn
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
    current = convergence.probe(db).local_usn
    with config.exclusive_lock(config.state_path(LOCK_KEY, cfg)):
        was = read_recorded(cfg)
        backward = was.local_usn is not None and current < was.local_usn
        values = {
            one: ({} if backward else dict(was.values[one])) for one in FIELDS
        }
        values[name].update({str(key): value for key, value in seen.items()})
        _save(cfg, values, current)


def _save(cfg: config.Config, values: Mapping[str, Mapping[str, Any]], usn: int) -> None:
    payload = {
        "schema_version": SCHEMA_VERSION,
        "local_usn": usn,
        **{name: dict(sorted(values[name].items())) for name in FIELDS},
    }
    config.atomic_write_bytes(
        json.dumps(payload, indent=1, sort_keys=True).encode("utf-8") + b"\n", path_of(cfg)
    )


def unjudged(verdicts: Iterable[Verdict]) -> int:
    """How many of the verdicts could not judge."""
    return sum(1 for verdict in verdicts if verdict is Verdict.UNJUDGED)


__all__: Sequence[str] = (
    "FIELDS", "GENRE", "LOCK_KEY", "SCHEMA_VERSION", "STATE_KEY", "UNREADABLE", "VOX", "Baseline",
    "Verdict", "path_of", "read", "read_recorded", "record", "unjudged",
)
