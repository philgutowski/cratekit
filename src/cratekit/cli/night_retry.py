"""The night pass's retries after a firing refused for no internet or a drive away.

A firing that finds no connection (U1140) or a drive it needs not mounted
(U1199), the two of :data:`WAITS`, refuses holding nothing, and mends itself
when the Wi-Fi or the drive comes back. A scheduled firing refused that way
writes one retry agent through
:mod:`cratekit.cli.schedule` and keeps this module's state: the night, the end
of its budget window, the calendar slots the agent fires at, how many tries are
left, and each attempt's line.

THE SLOTS ARE HOURLY, INSIDE THE WINDOW. The first is an hour after the
refusal and the last starts at least :data:`MARGIN` before the window's end
(``budget_window.until``); none is written past it, and a firing of the agent
after it, a Mac that slept through its slots, runs nothing.

ONLY THOSE TWO TAKE A TRY, FROM ONE COUNT. :data:`TRIES` of them, in any mix,
spend the retry; a retry refused for anything else (rekordbox, a held lock, a
live job, staging that holds a pass, another drive where the library's mounts)
is refused as the firing is and takes none, which is why the agent carries more
slots than tries (:data:`MAX_SLOTS`). A retry past every check is a firing like
any other, and the retry is done.

A FIRING OF THE AGENT WITH NOTHING PENDING RUNS NOTHING AND WRITES NOTHING, so
a slot left after the retry ran or was spent costs one start of ``crate``.

Layer: cli. It reads a clock it is given, never one of its own.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from datetime import datetime, timedelta
from pathlib import Path
from types import MappingProxyType
from typing import Any

from cratekit.core import config, night_budget
from cratekit.core.cause import Cause, CratekitError

#: The declared state entry the retry is kept in, and its schema.
STATE_KEY = "night_retry"
SCHEMA = 1

#: The detail key the night's own policy refusals are told apart by, and its
#: value for no connection to the provider when the firing checked (U1069).
REFUSAL_KEY = "night_refusal"
OFFLINE = "offline"

#: ``config.VOLUME_NOT_MOUNTED``, spelled here since a module reads no config
#: name at import; the suite holds the two equal.
DRIVE_AWAY = "library-volume-not-mounted"

#: The refusals worth a retry, each with what a retry waits for and what one
#: that ran had found, in words. Every other refusal schedules none.
WAITS: Mapping[str, tuple[str, str]] = MappingProxyType(
    {
        OFFLINE: ("waiting for the internet", "found the internet"),
        DRIVE_AWAY: (
            "waiting for the drive to be mounted", "found the drive mounted",
        ),
    }
)

#: How many refusals in :data:`WAITS` its retries take before a night gives up.
TRIES = 3

#: The time between one slot and the next.
EVERY = timedelta(hours=1)

#: The last slot starts at least this long before the budget window ends, and a
#: retry later than that runs nothing.
MARGIN = timedelta(hours=1)

#: The most slots one agent carries: the tries, and as many again for retries
#: refused for anything not in :data:`WAITS`, which take no try.
MAX_SLOTS = 2 * TRIES

#: Where a retry stands.
PENDING = "pending"
RAN = "ran"
SPENT = "spent"
SUPERSEDED = "superseded"
STATUSES: tuple[str, ...] = (PENDING, RAN, SPENT, SUPERSEDED)


def waits_for(cause: Cause) -> str | None:
    """The key in :data:`WAITS` of a refusal a retry may mend, None for any other."""
    if (cause.detail or {}).get(REFUSAL_KEY) == OFFLINE:
        return OFFLINE
    return cause.reason if cause.reason in WAITS else None


def _kept_wait(state: Mapping[str, Any]) -> tuple[str, str]:
    """What ``state`` waits for, in words. One written before U1199 was offline."""
    return WAITS[str(state.get("waits_for", OFFLINE))]


def state_path() -> Path:
    return config.state_path(STATE_KEY)


def _clock_words(moment: datetime) -> str:
    return moment.astimezone().strftime("%H:%M")


def slots(refused_at: datetime) -> list[datetime]:
    """The hourly slots after ``refused_at`` that start before the window's last hour.

    Each is the local time of its own instant, so a change of the clocks in the
    night moves the slot's wall time with it.
    """
    start = refused_at.astimezone().replace(second=0, microsecond=0)
    last = night_budget.frees_at(refused_at) - MARGIN
    found: list[datetime] = []
    for step in range(1, MAX_SLOTS + 1):
        at = (start + step * EVERY).astimezone()
        if at > last:
            break
        found.append(at)
    return found


def load_json(target: Path) -> Any:
    """The JSON at ``target``, None when absent, ``ValueError`` when unreadable or not JSON."""
    try:
        text = target.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None
    except OSError as exc:
        raise ValueError(f"{target} could not be read ({exc})") from None
    try:
        return json.loads(text)
    except ValueError:
        raise ValueError(f"{target} is not JSON") from None


def save_json(target: Path, record: Mapping[str, Any], what: str) -> str | None:
    """Write ``record`` to ``target`` whole; answer why it could not be, or None."""
    try:
        config.mkdir_private(target.parent)
        payload = json.dumps(dict(record), indent=2, sort_keys=True) + "\n"
        config.atomic_write_bytes(payload.encode("utf-8"), target)
    except OSError as exc:
        return f"{what} could not be written to {target} ({exc})"
    return None


def read(path: Path | None = None) -> dict[str, Any] | None:
    """The retry kept, None when there is none, ``ValueError`` when unreadable."""
    target = path if path is not None else state_path()
    state = load_json(target)
    if state is None:
        return None
    if (
        not isinstance(state, dict)
        or state.get("schema") != SCHEMA
        or state.get("status") not in STATUSES
        or type(state.get("left")) is not int
        or not isinstance(state.get("until"), str)
        or not isinstance(state.get("slots"), list)
        or not isinstance(state.get("attempts"), list)
        or str(state.get("waits_for", OFFLINE)) not in WAITS
    ):
        raise ValueError(f"{target} is not a night retry this build reads")
    try:
        times = [datetime.fromisoformat(str(when)) for when in (state["until"], *state["slots"])]
    except ValueError:
        raise ValueError(f"{target} names a time this build cannot read") from None
    if any(when.tzinfo is None for when in times):
        raise ValueError(f"{target} names a time with no zone")
    return state


def write(state: Mapping[str, Any]) -> str | None:
    """Write the retry; answer why it could not be, or None."""
    return save_json(state_path(), state, "the night pass's retry")


def new(
    night: str, refused_at: datetime, at: list[datetime], line: str, *, waits: str = OFFLINE
) -> dict[str, Any]:
    """A retry, pending, for the firing refused at ``refused_at`` over ``waits``."""
    return {
        "schema": SCHEMA,
        "night": night,
        "until": night_budget.frees_at(refused_at).isoformat(timespec="minutes"),
        "slots": [slot.isoformat(timespec="minutes") for slot in at],
        "tries": TRIES,
        "left": TRIES,
        "status": PENDING,
        "waits_for": waits,
        "refused": {"at": refused_at.isoformat(timespec="seconds"), "line": line},
        "attempts": [],
    }


def _times(state: Mapping[str, Any]) -> list[datetime]:
    return [datetime.fromisoformat(str(slot)) for slot in state.get("slots") or ()]


def latest_start(state: Mapping[str, Any]) -> datetime:
    """The last moment a retry of ``state`` may start."""
    return datetime.fromisoformat(str(state["until"])) - MARGIN


def next_slot(state: Mapping[str, Any], now: datetime) -> datetime | None:
    """The first slot after ``now`` a retry may still start at, or None."""
    for slot in _times(state):
        if slot > now and slot <= latest_start(state):
            return slot
    return None


def number(state: Mapping[str, Any]) -> int:
    """Which retry this is, counted by the tries taken: the first is 1."""
    return int(state.get("tries", TRIES)) - int(state["left"]) + 1


def due(now: datetime) -> tuple[dict[str, Any] | None, str]:
    """The retry a firing at ``now`` runs as, or None and why none is pending.

    Never pending past :func:`latest_start`, so a Mac that slept through its
    slots runs nothing after the window's last hour.
    """
    try:
        state = read()
    except ValueError as exc:
        return None, f"the retry's state cannot be read ({exc})"
    if state is None:
        return None, "no retry is scheduled"
    night = state.get("night")
    if state["status"] == RAN:
        return None, f"the retry of the night of {night} has run its pass"
    if state["status"] == SUPERSEDED:
        return None, f"a later firing ran in place of the retry of the night of {night}"
    if state["status"] == SPENT or state["left"] <= 0:
        return None, f"the retry of the night of {night} has no try left"
    if now > latest_start(state):
        return None, (
            f"the retry of the night of {night} may start until "
            f"{_clock_words(latest_start(state))}, an hour before its budget window ends"
        )
    return state, ""


def pending_words(state: Mapping[str, Any] | None, now: datetime) -> str | None:
    """A retry still to come, in words, or None when none is."""
    if not state or state.get("status") != PENDING or int(state.get("left", 0)) <= 0:
        return None
    coming = next_slot(state, now)
    if coming is None:
        return None
    left = int(state["left"])
    return (
        f"retry {number(state)} of {state.get('tries', TRIES)} of the night of "
        f"{state.get('night')} at {_clock_words(coming)}, {left} {_tries(left)} left, "
        f"{_kept_wait(state)[0]}"
    )


def _tries(count: int) -> str:
    return "try" if count == 1 else "tries"


def after_refusal(
    state: dict[str, Any], now: datetime, *, waits: str | None, reason: str, line: str
) -> tuple[dict[str, Any], str]:
    """The retry after a retry firing was refused, and the line's clause saying it.

    One in :data:`WAITS`, ``waits``, takes a try and is what the next retry waits
    for; anything else, None, is refused as the firing is and takes none.
    """
    kept = dict(state)
    attempt = {"retry": number(state), "at": now.isoformat(timespec="seconds"),
               "outcome": "refused", "reason": reason, "waits_for": waits, "line": line}
    kept["attempts"] = [*state.get("attempts", ()), attempt]
    if waits is not None:
        kept["left"] = int(state["left"]) - 1
        kept["waits_for"] = waits
    left = int(kept["left"])
    coming = next_slot(kept, now)
    if left <= 0:
        kept["status"] = SPENT
        words = "no try left, so the night's pass waits for the next night or the Mac"
    elif coming is None:
        kept["status"] = SPENT
        words = (
            f"{left} {_tries(left)} left but no slot before "
            f"{_clock_words(latest_start(kept))}, so the night's pass waits for the next "
            f"night or the Mac"
        )
    elif waits is not None:
        words = f"{left} {_tries(left)} left, the next at {_clock_words(coming)}"
    else:
        words = (
            f"not for no internet or a drive away, so it took no try: {left} {_tries(left)} left, "
            f"the next at {_clock_words(coming)}"
        )
    return kept, words


def ran(state: dict[str, Any], now: datetime) -> dict[str, Any]:
    """The retry once its firing is past every check and starts the pass."""
    kept = dict(state)
    kept["status"] = RAN
    kept["attempts"] = [
        *state.get("attempts", ()),
        {"retry": number(state), "at": now.isoformat(timespec="seconds"),
         "outcome": "ran", "reason": None, "waits_for": None, "line": None},
    ]
    return kept


def ended(state: dict[str, Any], outcome: str | None, line: str | None) -> dict[str, Any]:
    """The retry with its pass's outcome and line on the attempt that ran it."""
    kept = dict(state)
    attempts = [dict(entry) for entry in state.get("attempts", ())]
    if attempts and attempts[-1].get("outcome") == "ran":
        attempts[-1].update(pass_outcome=outcome, line=line)
    kept["attempts"] = attempts
    return kept


def superseded(state: dict[str, Any]) -> dict[str, Any]:
    kept = dict(state)
    kept["status"] = SUPERSEDED
    return kept


def schedule(night: str, refused_at: datetime, line: str, *, waits: str, run_id: str) -> str:
    """Write the retry agent and the retry for a firing refused over ``waits``; the line's clause.

    Only on macOS with the night's agent installed as install writes it, and
    under the staging lock (:func:`cratekit.cli.schedule.install_retry`).
    Whatever stops it is said, never raised: the refusal stands as it was.
    """
    try:
        kept = read()
    except ValueError:
        kept = None
    if kept is not None and kept.get("night") == night and kept["status"] in (PENDING, SPENT):
        # One retry at a time a night, so a firing by hand never adds tries to it;
        # one that ran or was superseded leaves the night free to retry again.
        return f"no retry, since the night's retry was scheduled already ({kept['status']})"
    at = slots(refused_at)
    if not at:
        last = night_budget.frees_at(refused_at) - MARGIN
        return f"no retry, since none could start before {_clock_words(last)}"
    from cratekit.cli import schedule as agents  # noqa: PLC0415 - it imports the night

    try:
        agents.install_retry(at, run_id=run_id)
    except CratekitError as exc:
        return f"no retry, since {exc.cause.message}"
    trouble = write(new(night, refused_at, at, line, waits=waits))
    if trouble:
        return f"no retry, since {trouble}"
    return f"retry 1 of {TRIES} at {_clock_words(at[0])}"


def clear() -> None:
    """Boot out a retry agent left from an earlier refusal, and supersede its retry.

    Called by a firing that is not a retry, under the staging lock, as its
    pass starts. Never fatal: an agent left loaded finds nothing pending.
    """
    from cratekit.cli import schedule as agents  # noqa: PLC0415 - it imports the night

    try:
        agents.clear_retry()
    except CratekitError:
        pass
    supersede()


def supersede() -> None:
    """Mark a pending retry superseded, so nothing says one is still to come."""
    try:
        state = read()
    except ValueError:
        return
    if state is not None and state["status"] == PENDING:
        write(superseded(state))


def attempt_rows(state: Mapping[str, Any] | None) -> list[dict[str, Any]]:
    """The night's refusal and each retry of it, as ``--last`` rows."""
    if not state:
        return []
    rows: list[dict[str, Any]] = []
    refused = state.get("refused")
    if isinstance(refused, Mapping):
        rows.append(_row("sync.night.retry.refused", "refused, retry scheduled",
                         str(refused.get("line"))))
    for entry in state.get("attempts") or ():
        if not isinstance(entry, Mapping):
            continue
        if entry.get("outcome") == "ran":
            said = (
                f"{_kept_wait(state)[1]} and ran the pass: "
                f"{entry.get('pass_outcome') or 'unread'}"
            )
            if entry.get("line"):
                said += f"; {entry['line']}"
        else:
            said = str(entry.get("line"))
        rows.append(_row("sync.night.retry.attempt", f"retry {entry.get('retry')}", said))
    return rows


def _row(key: str, title: str, detail: str) -> dict[str, Any]:
    return {"key": key, "title": title, "status": "info", "detail": detail, "remedy": None}


__all__ = [
    "DRIVE_AWAY",
    "EVERY",
    "MARGIN",
    "MAX_SLOTS",
    "OFFLINE",
    "PENDING",
    "RAN",
    "REFUSAL_KEY",
    "SPENT",
    "STATE_KEY",
    "SUPERSEDED",
    "TRIES",
    "WAITS",
    "after_refusal",
    "attempt_rows",
    "clear",
    "due",
    "ended",
    "latest_start",
    "new",
    "next_slot",
    "number",
    "pending_words",
    "ran",
    "read",
    "schedule",
    "slots",
    "supersede",
    "superseded",
    "waits_for",
    "write",
]
