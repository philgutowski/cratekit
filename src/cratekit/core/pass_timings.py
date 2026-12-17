"""The pass's timing record: where one sync pass's minutes went (U1127).

``crate sync land`` times each of its steps and keeps them here, so a pass
continued under ``--pass-run`` appends to what the earlier invocation
recorded, and the verbs an attended pass drives after it (:data:`PASS_VERBS`)
append their own start, end and seconds through one dispatcher seam,
:func:`record_verb`. ``crate sync land --timings`` prints the record.

ONE PASS AT A TIME. The record describes the latest pass alone: a pass under
another run replaces it, so it never grows past one pass, and
:data:`MAX_ENTRIES` bounds a pass nobody follows with another.

NEVER IN THE WAY. A record that cannot be read or written costs the timings
and nothing else: every function here answers rather than raises, since a
verb must not fail because where its time went could not be kept.

INSTALLATION STATE, never on the music volume, so no backup carries it.
"""

from __future__ import annotations

import json
import logging
import time
from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from cratekit.core import config

log = logging.getLogger(__name__)

#: The inventory entry this module owns.
STATE_KEY = "pass_timings"
SCHEMA = 1
#: The most entries one pass's record holds; what is past it is counted, not kept.
MAX_ENTRIES = 400

#: The verbs an attended pass drives after ``sync land``, by registry name:
#: the landing's apply, the visit's check, adopt and clear, the pairs, the
#: account's marks and filing, and what left the account.
PASS_VERBS: frozenset[str] = frozenset({
    "intake.land", "analyze.check", "analyze.adopt", "inbox.analyzed", "inbox.rotate",
    "sync.pair", "sync.mark", "sync.twins", "organize", "sync.removed",
    "swipe.unlist", "swipe.unheart",
})

#: The stopwatch and the wall clock, module attributes so a suite names both.
_monotonic = time.monotonic


def _clock() -> datetime:
    return datetime.now(timezone.utc)


def stamp(moment: datetime | None = None) -> str:
    """One instant as the record spells it: UTC, to the second."""
    return (moment or _clock()).astimezone(timezone.utc).replace(microsecond=0).isoformat()


def path_for() -> Path:
    """Where the record lives, through ``state_path`` so the inventory knows it."""
    return config.state_path(STATE_KEY)


# ---------------------------------------------------------------------------
# One measured stretch
# ---------------------------------------------------------------------------


@dataclass(slots=True)
class Stretch:
    """One stretch of wall time, filled in as its block ends."""

    started: str
    ended: str = ""
    seconds: float = 0.0
    #: False for a verb dispatched inside another verb, which the outer one times.
    outermost: bool = True


#: The verbs running now, outermost first.
_RUNNING: ContextVar[tuple[str, ...]] = ContextVar("cratekit_pass_timings_running", default=())

#: A verb that only hands a run on to the verb that owns it: ``run decide
#: --continue`` continues a landing or a pair run in its own process, and that
#: verb's time is the continued verb's.
HANDS_ON: frozenset[str] = frozenset({"run.decide"})


@contextmanager
def clocked() -> Iterator[Stretch]:
    """Time one block, whatever ends it."""
    stretch = Stretch(started=stamp())
    mark = _monotonic()
    try:
        yield stretch
    finally:
        stretch.seconds = round(max(0.0, _monotonic() - mark), 1)
        stretch.ended = stamp()


@contextmanager
def dispatching(verb: str) -> Iterator[Stretch]:
    """Time one dispatched verb. One a pass or another verb dispatched is not
    outermost, since its step times it; one ``run decide`` continued is."""
    running = _RUNNING.get()
    token = _RUNNING.set((*running, verb))
    try:
        with clocked() as stretch:
            stretch.outermost = all(outer in HANDS_ON for outer in running)
            yield stretch
    finally:
        _RUNNING.reset(token)


def step_entry(step: str, stretch: Stretch) -> dict[str, Any]:
    """One step's timing, as the pass's summary and the record carry it."""
    return {
        "step": step, "started": stretch.started, "ended": stretch.ended,
        "seconds": stretch.seconds,
    }


# ---------------------------------------------------------------------------
# The record
# ---------------------------------------------------------------------------


def read() -> dict[str, Any] | None:
    """The record, or None when there is none this build reads. Never raises."""
    try:
        record = json.loads(path_for().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if (
        not isinstance(record, dict)
        or record.get("schema") != SCHEMA
        or not isinstance(record.get("timings"), list)
        or not all(isinstance(entry, dict) for entry in record["timings"])
    ):
        return None
    return record


def _write(record: Mapping[str, Any]) -> None:
    target = path_for()
    config.mkdir_private(target.parent)
    payload = json.dumps(dict(record), indent=2, sort_keys=True) + "\n"
    config.atomic_write_bytes(payload.encode("utf-8"), target)


def _lock():
    target = path_for()
    config.mkdir_private(target.parent)
    return config.exclusive_lock(target.with_name(target.name + ".lock"))


def _bounded(record: dict[str, Any]) -> dict[str, Any]:
    """The record held to :data:`MAX_ENTRIES`, what it dropped counted."""
    over = len(record["timings"]) - MAX_ENTRIES
    if over > 0:
        record["timings"] = record["timings"][:MAX_ENTRIES]
        record["dropped"] = int(record.get("dropped") or 0) + over
    return record


def keep_steps(
    pass_run: str | None, land_run: str, timings: Sequence[Mapping[str, Any]]
) -> tuple[list[dict[str, Any]], str | None]:
    """Keep one ``sync land`` invocation's step timings; answer the pass's whole
    list and why it could not be kept, or None.

    The same pass, by its pass run, or the same invocation asked again, by its
    own run, appends: this invocation's entries replace what it kept before
    and every other entry stays. Any other pass starts the record afresh. A
    record that cannot be kept answers this invocation's entries alone.
    """
    own = [{**dict(entry), "run": land_run} for entry in timings]
    try:
        with _lock():
            record = read()
            same = record is not None and (
                (pass_run is not None and record.get("pass_run") == pass_run)
                or record.get("land_run") == land_run
            )
            if not same or record is None:
                record = {"schema": SCHEMA, "opened": stamp(), "timings": [], "dropped": 0}
            record["pass_run"] = pass_run
            record["land_run"] = land_run
            record["timings"] = [
                entry for entry in record["timings"] if entry.get("run") != land_run
            ] + own
            _write(_bounded(record))
            return list(record["timings"]), None
    except OSError as exc:
        return own, f"the pass's timing record could not be kept at {path_for()} ({exc})"


def record_verb(stretch: Stretch, *, verb: str, run_id: str, outcome: str) -> None:
    """Append one attended verb's time to the open pass's record. Never raises.

    Only a verb of :data:`PASS_VERBS` run on its own, never one a pass or
    another verb dispatched, and only while a pass's record exists.
    """
    if not stretch.outermost or verb not in PASS_VERBS:
        return
    try:
        with _lock():
            record = read()
            if record is None:
                return
            record["timings"].append({
                "verb": verb.replace(".", " "), "run": run_id, "outcome": outcome,
                "started": stretch.started, "ended": stretch.ended, "seconds": stretch.seconds,
            })
            _write(_bounded(record))
    except Exception as exc:  # noqa: BLE001 - the record must never fail a verb
        log.debug("could not keep the timing of %s: %s", verb, exc)


__all__ = [
    "HANDS_ON", "MAX_ENTRIES", "PASS_VERBS", "SCHEMA", "STATE_KEY", "Stretch", "clocked", "dispatching",
    "keep_steps", "path_for", "read", "record_verb", "stamp", "step_entry",
]
