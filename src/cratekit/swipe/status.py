"""The swipe facts a phone and the menu bar read: what waits, the last apply, and why (U1009).

One reader for both: ``crate status``'s glance carries :func:`read`'s answer
as its ``swipe`` key, and ``crate swipe serve`` answers a paired phone's
``GET /api/v1/status`` from :func:`facts` over the connection it already
holds, so the two never read differently.

* ``waiting`` is the answers each phone has waiting that an applier settles (a
  dislike, a favourite, a vocals answer, a genre), by phone; a like, a skip or
  an undo waits for nothing and is not counted.
* ``last_apply`` is the latest apply that recorded who made it (U994's
  ``applied_by``): when, by whom, on which run, and how many rows it removed,
  favourited and gave a genre. ``None`` before the first.
* ``reason`` is one stable code for why answers wait: ``none`` when nothing
  waits or the next sync applies them; ``rekordbox_open`` and
  ``backup_stale`` when the last unattended run waited for that; and
  ``needs_person`` when no unattended run will apply them (the setting off, a
  run kept as off, only a vocals answer or a genre waiting) or the last run
  waited for anything else. It is the reason the last run recorded, never a
  probe of the Mac now: it lifts at the next sync, as the wait does.

:func:`shares` is each phone's answers waiting and applied and the tracks it
holds in a deal it has not answered, and all phones' together (U1058), which
``crate swipe serve`` answers a phone's ``GET /api/v1/shares`` from.

It only reads. :func:`read` opens the store through a connection that cannot
write, and reads a library with no store yet as nothing waiting, creating
nothing.

Layer: modules.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterable, Mapping
from datetime import datetime
from pathlib import Path
from typing import Any

from cratekit.core import config
from cratekit.swipe import answers, deck, store

#: The waiting reasons, the stable codes the glance and the phone read.
NONE = "none"
REKORDBOX_OPEN = "rekordbox_open"
BACKUP_STALE = "backup_stale"
NEEDS_PERSON = "needs_person"
REASONS: tuple[str, ...] = (NONE, REKORDBOX_OPEN, BACKUP_STALE, NEEDS_PERSON)

#: The answers an applier settles, U994's list, spelled in the store's text.
_COUNTED: tuple[str, ...] = tuple(
    str(kind) for kind in (answers.Kind.DISLIKE, answers.Kind.FAVORITE, answers.Kind.VOCALS,
                           answers.Kind.GENRE)
)
#: The kinds an unattended run applies, ``apply.UNATTENDED_KINDS`` spelled
#: here, since importing the engine would load the write modules ``crate
#: status`` keeps out (U1004); a test pins the two equal.
_UNATTENDED: frozenset[str] = frozenset(str(kind) for kind in (*answers.SWIPES, answers.Kind.UNDO))

#: U994's outcomes and wait reasons, as ``auto_apply`` keeps them, spelled here
#: for the same reason; a test pins each equal to its name there.
WAITED, PARTLY, OFF = "waiting", "partly applied", "off"
#: U1036: the outcome after which a Trash refusal is read as past.
APPLIED = "applied"
RUN_REKORDBOX, RUN_BACKUP = "rekordbox-running", "backup-not-fresh"

#: What a run waited for, by U994's reason, where a code names it; any other
#: wait is one a person settles.
_BY_RUN_REASON: Mapping[str, str] = {
    RUN_REKORDBOX: REKORDBOX_OPEN,
    RUN_BACKUP: BACKUP_STALE,
}

#: ``plan.JOINED_WHY`` spelled here, for the same reason: a dislike settled with the
#: one that stood took no row of its own, so the last apply does not count it (U1058).
JOINED = "removed with the dislike of this track that stood"
#: ``favourites.JOINED_WHY`` spelled here too: another phone's favourite settled with
#: the one that stood placed no row of its own (U1066).
JOINED_FAVOURITE = "made a favourite with the favourite of this track that stood"

#: The last apply's counts, each the answers of one kind its run applied.
_COUNTS: Mapping[str, str] = {
    str(answers.Kind.DISLIKE): "removed",
    str(answers.Kind.FAVORITE): "favourited",
    str(answers.Kind.GENRE): "genres",
}

def _waiting(conn: sqlite3.Connection) -> list[tuple[str, str]]:
    marks = ", ".join("?" for _ in _COUNTED)
    rows = conn.execute(
        f"SELECT phone, kind FROM answers WHERE state = ? AND kind IN ({marks})",  # noqa: S608 - marks only
        (str(answers.State.WAITING), *_COUNTED),
    )
    return [(str(row[0]), str(row[1])) for row in rows]


def _last_apply(conn: sqlite3.Connection) -> dict[str, Any] | None:
    latest = conn.execute(
        "SELECT run_id, actor, applied_at FROM applied_by ORDER BY applied_at DESC, arrival DESC LIMIT 1"
    ).fetchone()
    if latest is None:
        return None
    run_id, actor, at = str(latest[0]), str(latest[1]), str(latest[2])
    found = {name: 0 for name in _COUNTS.values()}
    for kind, count in conn.execute(
        "SELECT answers.kind, COUNT(*) FROM applied_by JOIN answers USING (arrival) "
        "WHERE applied_by.run_id = ? AND answers.state = ? AND answers.reason NOT IN (?, ?) "
        "GROUP BY answers.kind",
        (run_id, str(answers.State.APPLIED), JOINED, JOINED_FAVOURITE),
    ):
        name = _COUNTS.get(str(kind))
        if name is not None:
            found[name] = int(count)
    return {"at": at, "run_id": run_id, "actor": actor, **found}


def _last_run(conn: sqlite3.Connection) -> tuple[str, str] | None:
    row = conn.execute(
        "SELECT outcome, reason FROM unattended_runs ORDER BY number DESC LIMIT 1"
    ).fetchone()
    return None if row is None else (str(row[0]), str(row[1]))


def reason(kinds: Iterable[str], last: tuple[str, str] | None, *, on: bool) -> str:
    """The code for why ``kinds``, the waiting answers' kinds, wait.

    ``last`` is the latest unattended run's outcome and reason, and ``on``
    whether a phone's sync applies on its own.
    """
    held = set(kinds)
    if not held:
        return NONE
    if not on or not held & _UNATTENDED or (last is not None and last[0] == OFF):
        return NEEDS_PERSON
    if last is None or last[0] not in (WAITED, PARTLY):
        # Applied, or nothing to apply: these arrived since, and the next sync applies them.
        return NONE
    return _BY_RUN_REASON.get(last[1], NEEDS_PERSON)


def facts(conn: sqlite3.Connection, *, on: bool) -> dict[str, Any]:
    """``{waiting, last_apply, reason}`` off one connection to the answers store."""
    waiting = _waiting(conn)
    by_phone: dict[str, int] = {}
    for phone, _kind in waiting:
        by_phone[phone] = by_phone.get(phone, 0) + 1
    return {
        "waiting": dict(sorted(by_phone.items())),
        "last_apply": _last_apply(conn),
        "reason": reason((kind for _phone, kind in waiting), _last_run(conn), on=on),
    }


#: What :func:`shares` counts for each phone and for all of them (U1058).
SHARES: tuple[str, ...] = ("waiting", "applied", "held")


def shares(conn: sqlite3.Connection, *, now: datetime, waits: deck.Waits) -> dict[str, Any]:
    """Each phone's share of the work and all phones' together (U1058): answers
    ``waiting`` and ``applied`` (the kinds an applier settles, as ``waiting`` counts
    them) and rows ``held`` in a deal not yet answered. ``all`` counts a row two
    phones hold once."""
    marks = ", ".join("?" for _ in _COUNTED)
    phones: dict[str, dict[str, int]] = {}
    for phone, state, count in conn.execute(
        f"SELECT phone, state, COUNT(*) FROM answers WHERE kind IN ({marks}) "  # noqa: S608 - marks only
        "AND state IN (?, ?) GROUP BY phone, state",
        (*_COUNTED, str(answers.State.WAITING), str(answers.State.APPLIED)),
    ):
        name = "waiting" if state == answers.State.WAITING else "applied"
        phones.setdefault(str(phone), dict.fromkeys(SHARES, 0))[name] = int(count)
    held = store.holding(conn, now=now, waits=waits)
    for phone, rows in held.items():
        phones.setdefault(phone, dict.fromkeys(SHARES, 0))["held"] = len(rows)
    every = {
        "waiting": sum(one["waiting"] for one in phones.values()),
        "applied": sum(one["applied"] for one in phones.values()),
        "held": len(frozenset().union(*held.values())),
    }
    return {"phones": dict(sorted(phones.items())), "all": every}


def quiet() -> dict[str, Any]:
    """The facts of a library no phone has answered for."""
    return {"waiting": {}, "last_apply": None, "reason": NONE}


def read(cfg: config.Config) -> dict[str, Any]:
    """:func:`facts` for ``cfg``'s library, read through a connection that cannot write.

    No store file reads as :func:`quiet`; a store this build cannot read, or a
    schema it does not know, raises, so the caller says it could not read it.
    """
    path = store.store_path(cfg)
    if not path.exists():
        return quiet()
    conn = _read_only(path)
    try:
        return facts(conn, on=cfg.swipe.auto_apply)
    finally:
        conn.close()


def _read_only(path: Path) -> sqlite3.Connection:
    """A connection to the answers store that cannot write, refused at a schema this
    build does not read."""
    conn = sqlite3.connect(f"{path.absolute().as_uri()}?mode=ro", uri=True, timeout=5.0)
    try:
        row = conn.execute("SELECT version FROM swipe_schema").fetchone()
        if row is None or int(row[0]) != store.SCHEMA_VERSION:
            raise ValueError(
                f"the answers store is at schema {None if row is None else row[0]}, "
                f"and this build reads {store.SCHEMA_VERSION}"
            )
    except BaseException:
        conn.close()
        raise
    return conn


def trash_refusal(cfg: config.Config, reason: str) -> tuple[str, str, bool] | None:
    """The unattended runs' latest refusal for ``reason``: its message, when it ended,
    and whether a run applied after it; None with no store or no such refusal (U1036).

    Read through a connection that cannot write; a store this build cannot read
    raises, as :func:`read` does.
    """
    path = store.store_path(cfg)
    if not path.exists():
        return None
    conn = _read_only(path)
    try:
        row = conn.execute(
            "SELECT number, message, ended_at FROM unattended_runs WHERE reason = ? "
            "ORDER BY number DESC LIMIT 1",
            (reason,),
        ).fetchone()
        if row is None:
            return None
        later = conn.execute(
            "SELECT 1 FROM unattended_runs WHERE number > ? AND outcome = ? LIMIT 1",
            (int(row[0]), APPLIED),
        ).fetchone()
        return str(row[1]), str(row[2]), later is not None
    finally:
        conn.close()


__all__ = [
    "BACKUP_STALE", "NEEDS_PERSON", "NONE", "REASONS", "REKORDBOX_OPEN", "SHARES", "facts",
    "quiet", "read", "reason", "shares", "trash_refusal",
]
