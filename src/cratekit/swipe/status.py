"""The swipe facts a phone and the menu bar read: what waits, the last apply, and why (U1009).

One reader for both: ``crate status``'s glance carries :func:`read`'s answer
as its ``swipe`` key, and ``crate swipe serve`` answers a paired phone's
``GET /api/v1/status`` from :func:`facts` over the connection it already
holds, so the two never read differently.

* ``waiting`` is the answers each phone has waiting that an applier settles (a
  dislike, a favourite, a vocals answer, a genre, an energy band), by phone; a
  like, a skip or an undo waits for nothing and is not counted. ONLY ONES A REVIEW CAN ACT ON
  (U1230), so ``Review N swipes...`` opens on that many: an answer a later one
  replaced, a genre only confirmed, and one the last plan that read it left, kept
  or found of no effect (not the track the phone was shown, say) are not counted
  and are named with why by ``crate swipe verdicts`` and the phone's History
  (:func:`cratekit.swipe.left.unacted`). What a plan said holds only while what its
  reason rests on does, so an answer kept or left is counted again once that, or the
  row's answers, change.
* ``last_apply`` is the latest apply that recorded who made it (U994's
  ``applied_by``): when, by whom, on which run, and how many rows it removed,
  favourited and gave a genre, a vocals answer and an energy band. ``None``
  before the first.
* ``reason`` is one stable code for why answers wait: ``none`` when nothing
  waits or the next sync applies them; ``rekordbox_open`` and
  ``backup_stale`` when the last unattended run waited for that; and
  ``needs_person`` when no unattended run will apply them (the setting off, a
  run kept as off, only a vocals answer, a genre or an energy band waiting) or
  the last run waited for anything else. It is the reason the last run recorded, never a
  probe of the Mac now: it lifts at the next sync, as the wait does.
* ``blockers`` is what holds them right now (U1080), read live at the status
  read while answers wait: :func:`blockers`, each of the apply gate's
  rekordbox, backup age and volume checks that would refuse now, each
  ``{code, known}``, ``known`` false where the check could not read its facts,
  which is never clear. Empty when nothing waits. What only a run finds (the
  rehearsal, the plan, a Trash) is not read here, so an empty list is said as
  those three clear, never as nothing in the way.

* ``over_limit`` is ``{remove, limit}`` while answers wait because the last
  unattended run's plan would remove more tracks than may go with nobody at the
  gate (U1235), as that run recorded them, ``remove`` null where it could not
  count them; None otherwise, and once a person's apply has gone through since.
  ``reason`` is ``needs_person`` then.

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
from collections import Counter
from collections.abc import Callable, Iterable, Mapping
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from cratekit.core import config, session
from cratekit.core.cause import CratekitError
from cratekit.swipe import answers, deck, left, store

#: The waiting reasons, the stable codes the glance and the phone read.
NONE = "none"
REKORDBOX_OPEN = "rekordbox_open"
BACKUP_STALE = "backup_stale"
NEEDS_PERSON = "needs_person"
REASONS: tuple[str, ...] = (NONE, REKORDBOX_OPEN, BACKUP_STALE, NEEDS_PERSON)

#: A blocker beside the two reasons above (U1080): the library volume away.
VOLUME_AWAY = "volume_away"
#: What :func:`blockers` names, in the order it lists them.
BLOCKERS: tuple[str, ...] = (REKORDBOX_OPEN, BACKUP_STALE, VOLUME_AWAY)
#: The volume refusals of ``session.assert_backup_record_reachable`` and
#: ``session.assert_volume_identity`` that say the volume is away; any other
#: refusal there could not tell.
_VOLUME_REFUSALS: frozenset[str] = frozenset({"library-volume-unmounted", "library-volume-mismatch"})
#: ``preflight.MountState``'s two verdicts where no identity was read, spelled
#: here (a test pins them): the identity rule refuses them, having read nothing.
_IDENTITY_UNREAD: frozenset[str] = frozenset({"identity_unavailable", "identity_not_recorded"})


def _away(exc: BaseException, *, unread: frozenset[str] = frozenset()) -> bool:
    """Whether a volume check's refusal says the volume is away, not that it could not tell."""
    if not isinstance(exc, CratekitError) or exc.cause.reason not in _VOLUME_REFUSALS:
        return False
    found = (exc.cause.detail or {}).get("state")
    if found is None:
        # A root that could not be examined names no state: which volume it is on is unknown.
        return False
    # The identity rule says the state as the enum prints, ``MountState.X``.
    return str(found).rsplit(".", 1)[-1].lower() not in unread

#: The answers an applier settles, ``auto_apply.APPLIED_KINDS`` spelled in the
#: store's text; a test pins the two equal, energy having been left out (U1225).
_COUNTED: tuple[str, ...] = tuple(
    str(kind) for kind in (answers.Kind.DISLIKE, answers.Kind.FAVORITE, answers.Kind.VOCALS,
                           answers.Kind.GENRE, answers.Kind.ENERGY)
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
RUN_OVER_LIMIT = "over-removal-limit"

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

#: The last apply's counts, each the answers of one kind its run applied, one
#: for every kind counted above.
_COUNTS: Mapping[str, str] = {
    str(answers.Kind.DISLIKE): "removed",
    str(answers.Kind.FAVORITE): "favourited",
    str(answers.Kind.GENRE): "genres",
    str(answers.Kind.VOCALS): "vocals",
    str(answers.Kind.ENERGY): "energy",
}

def _waiting(conn: sqlite3.Connection, cfg: config.Config) -> list[tuple[str, str]]:
    """Each waiting answer a review can act on, its phone and its kind (U1230)."""
    marks = ", ".join("?" for _ in _COUNTED)
    rows = conn.execute(
        f"SELECT phone, kind, arrival FROM answers WHERE state = ? AND kind IN ({marks})",  # noqa: S608 - marks only
        (str(answers.State.WAITING), *_COUNTED),
    ).fetchall()
    unacted = left.unacted(conn, cfg) if rows else {}
    return [(str(row[0]), str(row[1])) for row in rows if int(row[2]) not in unacted]


def _by_phone(waiting: Iterable[tuple[str, str]]) -> dict[str, int]:
    """How many of ``waiting`` are each phone's."""
    return dict(Counter(phone for phone, _kind in waiting))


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


def lifted(conn: sqlite3.Connection) -> bool:
    """Whether the last run waited over the limit (U1235) and an apply was recorded since it
    ended, so what it said is past and the answers that wait now came after."""
    last = _last_run(conn)
    if last != (WAITED, RUN_OVER_LIMIT):
        return False
    return conn.execute(
        "SELECT 1 FROM applied_by WHERE applied_at > "
        "(SELECT ended_at FROM unattended_runs ORDER BY number DESC LIMIT 1) LIMIT 1"
    ).fetchone() is not None


def _over_limit(conn: sqlite3.Connection) -> dict[str, Any] | None:
    """What the last run would have removed and the limit it waited on (U1235), or None when
    it waited on something else, or its wait is :func:`lifted`."""
    if _last_run(conn) != (WAITED, RUN_OVER_LIMIT) or lifted(conn):
        # The table is asked only below, so a store kept before it is still read.
        return None
    held = conn.execute(
        "SELECT removals, allowed FROM unattended_removals "
        "WHERE number = (SELECT MAX(number) FROM unattended_runs)"
    ).fetchone()
    if held is None:
        return None
    return {"remove": None if held[0] is None else int(held[0]), "limit": int(held[1])}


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


def blockers(
    cfg: config.Config, *, now: datetime | None = None, lister: session.ProcessLister | None = None,
) -> list[dict[str, Any]]:
    """The apply gate's rekordbox, backup age and volume checks that would refuse now,
    each ``{code, known}`` (U1080).

    The gate's own functions, unchanged and only asked, through ``core.session``:
    rekordbox and its agent by ``rekordbox_processes_running``, the shared
    process list and the scan the write handle's probe falls back to, as the
    glance's ``rekordbox`` reads it; the volume by
    ``assert_backup_record_reachable``, which every acknowledgment asks first;
    and the run's destructive identity rule, ``assert_volume_identity``,
    which also refuses an identity the first lets by; the backup ages by
    ``stale_portions``, the ages rule
    the app and a phone mint by. Each is asked whatever the others answer, so a
    second blocker is never hidden behind the first. Anything a check raises
    makes its blocker ``known`` false, never clear, and the ages are not read
    off a volume that check did not establish. Reads only, and loads none of
    the modules ``crate status`` keeps out (U1004). ``now`` and ``lister`` are the clock and the process table
    to read, the glance's own when it asks.
    """
    held: dict[str, bool] = {}
    try:
        if session.rekordbox_processes_running(lister=lister):
            held[REKORDBOX_OPEN] = True
    except Exception:  # noqa: BLE001 - could not tell is never clear
        held[REKORDBOX_OPEN] = False
    try:
        session.assert_backup_record_reachable(cfg)
    except Exception as exc:  # noqa: BLE001 - could not tell is never clear
        held[VOLUME_AWAY] = _away(exc)
        held[BACKUP_STALE] = False
    else:
        try:
            session.assert_volume_identity(cfg)
        except Exception as exc:  # noqa: BLE001 - could not tell is never clear
            held[VOLUME_AWAY] = _away(exc, unread=_IDENTITY_UNREAD)
        try:
            if session.stale_portions(cfg, now or datetime.now(timezone.utc)):
                held[BACKUP_STALE] = True
        except Exception:  # noqa: BLE001 - could not tell is never clear
            held[BACKUP_STALE] = False
    return [{"code": code, "known": held[code]} for code in BLOCKERS if code in held]


def facts(
    conn: sqlite3.Connection, *, cfg: config.Config, on: bool,
    holding: Callable[[], list[dict[str, Any]]],
) -> dict[str, Any]:
    """``{waiting, last_apply, reason, blockers, over_limit}`` off one connection to the answers store.

    ``holding`` reads the blockers, :func:`blockers` for the library, asked only
    while answers wait, so a quiet library probes nothing.
    """
    waiting = _waiting(conn, cfg)
    return {
        "waiting": dict(sorted(_by_phone(waiting).items())),
        "last_apply": _last_apply(conn),
        "reason": reason(
            (kind for _phone, kind in waiting), None if lifted(conn) else _last_run(conn), on=on),
        "blockers": holding() if waiting else [],
        "over_limit": _over_limit(conn) if waiting else None,
    }


#: What :func:`shares` counts for each phone and for all of them (U1058).
SHARES: tuple[str, ...] = ("waiting", "applied", "held")


def shares(
    conn: sqlite3.Connection, *, cfg: config.Config, now: datetime, waits: deck.Waits,
) -> dict[str, Any]:
    """Each phone's share of the work and all phones' together (U1058): answers
    ``waiting``, as :func:`facts` counts them, and ``applied`` (the kinds an applier
    settles) and rows ``held`` in a deal not yet answered. ``all`` counts a row two
    phones hold once."""
    marks = ", ".join("?" for _ in _COUNTED)
    phones: dict[str, dict[str, int]] = {}
    for phone, count in _by_phone(_waiting(conn, cfg)).items():
        phones.setdefault(phone, dict.fromkeys(SHARES, 0))["waiting"] = count
    for phone, count in conn.execute(
        f"SELECT phone, COUNT(*) FROM answers WHERE kind IN ({marks}) "  # noqa: S608 - marks only
        "AND state = ? GROUP BY phone",
        (*_COUNTED, str(answers.State.APPLIED)),
    ):
        phones.setdefault(str(phone), dict.fromkeys(SHARES, 0))["applied"] = int(count)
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
    return {"waiting": {}, "last_apply": None, "reason": NONE, "blockers": [], "over_limit": None}


def read(
    cfg: config.Config, *, now: datetime | None = None, lister: session.ProcessLister | None = None,
) -> dict[str, Any]:
    """:func:`facts` for ``cfg``'s library, read through a connection that cannot write.

    No store file reads as :func:`quiet`; a store this build cannot read, or a
    schema it does not know, raises, so the caller says it could not read it.
    """
    path = store.store_path(cfg)
    if not path.exists():
        return quiet()
    conn = _read_only(path)
    try:
        return facts(
            conn, cfg=cfg, on=cfg.swipe.auto_apply, holding=lambda: blockers(cfg, now=now, lister=lister))
    finally:
        conn.close()


def _read_only(path: Path) -> sqlite3.Connection:
    """A connection to the answers store that cannot write, refused at a schema this
    build does not read."""
    conn = sqlite3.connect(f"{path.absolute().as_uri()}?mode=ro", uri=True, timeout=5.0)
    conn.row_factory = sqlite3.Row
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
    "BACKUP_STALE", "BLOCKERS", "NEEDS_PERSON", "NONE", "REASONS", "REKORDBOX_OPEN", "SHARES",
    "VOLUME_AWAY", "blockers", "facts", "quiet", "read", "reason", "shares", "trash_refusal",
]
