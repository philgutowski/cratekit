"""Remove from Collection: its reads, its renumbering and its confinement proof (U288).

Part of :mod:`cratekit.core.rb_writer`, which re-exports every name here; read them there. A
name of the writer outside this file, and every seam a test patches, is read through
``rb_writer`` at call time so a patch on the writer bites here too (U300).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Iterable, Mapping

from cratekit.core.cause import Scope, refuse
from cratekit.core.exit_codes import Remedy
from cratekit.core.rb_call_time import writer as _writer
from cratekit.core.rb_tables import (
    COLLECTION_REMOVAL_TABLES,
    CONTENT_REFERENCE_COLUMN,
    CONTENT_TABLE,
    DELETABLE_TABLES,
    LOCAL_UPDATE_COUNT,
    MEMBERSHIP_TABLE,
    PLAYLIST_REFERENCE_COLUMN,
    RECORDED_COLUMNS,
    REMOVAL_LINK_TABLES,
    REMOVAL_REACH,
    TARGET_REFERENCE_COLUMN,
    TRACK_NUMBER_COLUMN,
    UNLINKABLE_TABLES,
)

#: The two columns rekordbox stamps on each membership row its Remove from
#: Collection renumbers, beside ``TrackNo`` (U955, A202 at sitting 104): the
#: update count and the time. Every other column stays as it was.
USN_STAMP_COLUMN = "rb_local_usn"
TIME_STAMP_COLUMN = "updated_at"


@dataclass(frozen=True)
class RenumberingStamp:
    """What a renumbered membership row is stamped with beside its new ``TrackNo`` (U955).

    ``counter``: the removal's final ``localUpdateCount``, the value rekordbox
    gives the row (A202). ``at``: the removal's time in rekordbox's own text
    form, ``YYYY-MM-DD HH:MM:SS.fff +00:00``.
    """

    counter: int
    at: str


def stamp_time(moment: datetime) -> str:
    """``moment`` in rekordbox's text form, ``YYYY-MM-DD HH:MM:SS.fff +00:00``, in UTC.

    Written here, not through the binding's ``datetime_to_str``, which cuts the
    seconds off a moment whose microseconds are zero.
    """
    if moment.tzinfo is None:
        raise ValueError("a stamp's moment must carry its time zone")
    utc = moment.astimezone(timezone.utc)
    return f"{utc:%Y-%m-%d %H:%M:%S}.{utc.microsecond // 1000:03d} +00:00"


#: The one form :func:`stamp_time` writes, the only form read back here. A
#: row's own old ``updated_at`` is never parsed: it may come from another clock.
_STAMP_FORM = re.compile(r"(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}\.\d{3}) \+00:00")


def stamp_moment(text: Any) -> datetime | None:
    """A time :func:`stamp_time` wrote, as an aware moment in UTC, or None for any other text.

    Read here, not through the binding's ``string_to_datetime``, which returns
    the machine's local time with its zone dropped.
    """
    found = _STAMP_FORM.fullmatch(text) if isinstance(text, str) else None
    if found is None:
        return None
    try:
        return datetime.fromisoformat(f"{found.group(1)}+00:00")
    except ValueError:
        return None


def _now() -> datetime:
    """The removal's time, a seam a test fixes."""
    return datetime.now(timezone.utc)


def counter_at_commit(db: Any) -> int:
    """The ``localUpdateCount`` the binding's commit will leave, read before it (U955).

    pyrekordbox 0.4.4's ``commit`` raises the count by one per entry of its
    process wide update buffer, so the final count is the count now plus the
    buffer's length. The renumbering's own SQL adds no entry. A REFUSAL ROLLS BACK.
    """
    from pyrekordbox.db6.registry import RekordboxAgentRegistry

    pending = getattr(RekordboxAgentRegistry, "__update_sequence__", None)
    current = db.get_local_usn()
    if not isinstance(pending, list) or current is None:
        db.rollback()
        raise _writer()._unavailable(
            "whitelist-violation",
            "the binding's update count or its buffer of changes could not be read, so "
            "the count a renumbered playlist row is stamped with cannot be said; "
            "nothing was written",
            detail={"column": USN_STAMP_COLUMN},
        )
    return int(current) + len(pending)


def removal_stamp(db: Any) -> RenumberingStamp:
    """The stamp for this removal's renumbered rows: the count its commit will leave, and now."""
    return RenumberingStamp(_writer().counter_at_commit(db), stamp_time(_now()))


def _tables(session: Any) -> tuple[str, ...]:
    from sqlalchemy import text

    rows = session.execute(
        text("SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name")
    ).fetchall()
    return tuple(str(row[0]) for row in rows if not str(row[0]).startswith("sqlite_"))


def _columns(session: Any, table: str) -> tuple[tuple[str, int], ...]:
    """Each column's name and its place in the primary key (0 when it is not in it)."""
    from sqlalchemy import text

    return tuple(
        (str(row[1]), int(row[5] or 0))
        for row in session.execute(text(f'PRAGMA table_info("{table}")')).fetchall()
    )


def content_references(db: Any, content_ids: Iterable[str]) -> dict[str, dict[str, int]]:
    """Every row naming one of ``content_ids`` in a table the removal does NOT delete from.

    From SQL over every table, by ``ContentID`` and by ``TargetID`` where present,
    so an unmapped table is asked too (``uuidIDMap``'s ``CurrentID`` is not).
    ``{content id: {table: rows}}``. A table A178 and A185 did not measure may
    hold a row rekordbox deletes or keeps, so the caller refuses rather than guesses.
    A My Tag link (:data:`UNLINKABLE_TABLES`, U1051) is asked only when its
    marker cannot be read: whether it is live, and so whether rekordbox would
    delete it or leave it, is not known.
    """
    from sqlalchemy import bindparam, text

    wanted = sorted({str(one) for one in content_ids})
    found: dict[str, dict[str, int]] = {}
    if not wanted:
        return found
    session = db.session
    for table in _tables(session):
        if table in DELETABLE_TABLES:
            continue
        unread = (
            f' AND "{_writer().SOFT_DELETE_COLUMN}" IS NULL' if table in UNLINKABLE_TABLES else ""
        )
        names = {name for name, _pk in _columns(session, table)}
        for column in (CONTENT_REFERENCE_COLUMN, TARGET_REFERENCE_COLUMN):
            if column not in names:
                continue
            statement = text(
                f'SELECT {column}, COUNT(*) FROM "{table}" '
                f"WHERE {column} IN :ids{unread} GROUP BY {column}"
            ).bindparams(bindparam("ids", expanding=True))
            for content_id, count in session.execute(statement, {"ids": wanted}).fetchall():
                held = found.setdefault(str(content_id), {})
                held[table] = held.get(table, 0) + int(count)
    return found


def _mapped(table: str) -> Any:
    from pyrekordbox.db6 import tables

    for mapper in tables.Base.registry.mappers:
        if getattr(mapper.class_, "__tablename__", None) == table:
            return mapper.class_
    raise _writer()._unavailable(
        "whitelist-violation",
        f"the binding maps no class for {table!r}, so a track's rows there cannot be "
        f"deleted through it; nothing was written",
        detail={"table": table},
    )


def database_id(db: Any) -> str | None:
    """rekordbox's own ``DjmdProperty.DBID``, or None, binding a recorded removal to its database."""
    held = db.get_property()
    row = held.first() if hasattr(held, "first") else held
    identity = getattr(row, "DBID", None) if row is not None else None
    return str(identity) if identity else None


def recorded_columns(row: Any) -> dict[str, Any]:
    """One collection row's :data:`RECORDED_COLUMNS`, read off it before it is deleted."""
    found: dict[str, Any] = {}
    for name in RECORDED_COLUMNS:
        value = getattr(row, name, None)
        found[name] = value if value is None or isinstance(value, (int, float)) else str(value)
    return found


def _leave_marked_links(row: Any) -> None:
    """Keep the binding from writing NULL into the ``ContentID`` of a marked link left in place.

    The binding maps the content row's links as a one to many relationship that
    nulls each child's reference when its parent is deleted, a change rekordbox
    does not make (A252) and the confinement refuses. Every live link is already
    deleted, so the collection is set empty, as committed, before the delete.
    """
    from sqlalchemy import inspect as sa_inspect
    from sqlalchemy.orm.attributes import set_committed_value

    for relation in sa_inspect(type(row)).relationships:
        if relation.mapper.local_table.name in UNLINKABLE_TABLES:
            set_committed_value(row, relation.key, [])


def remove_from_collection(
    db: Any, content_id: str, *, my_tag_links: dict[str, str] | None = None
) -> dict[str, tuple[str, ...]]:
    """Delete one live track's every row in :data:`REMOVAL_REACH`. Returns them by table.

    THE ONE HARD DELETE THIS PRODUCT MAKES, and it is rekordbox's own (A178,
    A185, A252): the content row and every row naming it in six tables, and
    every LIVE My Tag link naming it (U1051), outright, playlist and history list
    rows and ``djmdMyTag`` value rows left. A link already marked
    ``rb_local_deleted`` is left in place, as rekordbox leaves a marked
    membership. Following members are renumbered by :class:`CollectionRemoval`
    (R-1830); history is not. THROUGH THE BINDING'S OWN DELETE, children first,
    so the whitelist sees each row; ``my_tag_links``, when given, takes each
    deleted link's ID to its ``MyTagID``. REFUSED, WITH NOTHING DELETED: no live
    row, or a row named outside the removal set (:func:`content_references`).
    DOES NOT COMMIT: the caller commits with ``deletions`` and ``unlinks`` after
    :func:`assert_collection_removal_confined`.
    """
    key = str(content_id)
    row = _writer()._live_collection_row(db, _mapped(CONTENT_TABLE), key)
    held = content_references(db, (key,)).get(key, {})
    if held:
        named = ", ".join(f"{table} ({count})" for table, count in sorted(held.items()))
        raise _writer()._unavailable(
            "whitelist-violation",
            f"the collection row {key!r} is named by rows in {named}, which "
            f"rekordbox's Remove from Collection was never measured on, so what it "
            f"would do with them is not known; nothing was written",
            detail={"content_id": key, "tables": dict(sorted(held.items()))},
        )
    deleted: dict[str, tuple[str, ...]] = {}
    for table in COLLECTION_REMOVAL_TABLES[1:]:
        mapped = _mapped(table)
        found = list(
            db.session.query(mapped).filter(getattr(mapped, CONTENT_REFERENCE_COLUMN) == key)
        )
        for child in found:
            db.delete(child)
        deleted[table] = tuple(sorted(str(child.ID) for child in found))
    for table in REMOVAL_LINK_TABLES:
        mapped = _mapped(table)
        # LIVE LINKS ONLY: a marked one stays, and the confinement holds it unchanged.
        # The writer's one read of a link's marker, which refuses one it cannot read.
        found = [
            child
            for child in db.session.query(mapped).filter(
                getattr(mapped, CONTENT_REFERENCE_COLUMN) == key
            )
            if not _writer().my_tag_link_removed(child)
        ]
        for child in found:
            db.delete(child)
            if my_tag_links is not None:
                my_tag_links[str(child.ID)] = str(child.MyTagID)
        deleted[table] = tuple(sorted(str(child.ID) for child in found))
    _leave_marked_links(row)
    db.delete(row)
    deleted[CONTENT_TABLE] = (key,)
    return {table: deleted[table] for table in (*COLLECTION_REMOVAL_TABLES, *REMOVAL_LINK_TABLES)}


def renumbered_positions(
    memberships: Iterable[tuple[str, str, str, int | None, bool]],
    removed: Iterable[str],
) -> dict[str, tuple[str, int, int]]:
    """Which membership rows a removal renumbers, and to what. PURE (R-1830).

    ``memberships`` holds ``(membership id, playlist id, content id, TrackNo,
    live)``; returns ``{membership id: (playlist id, TrackNo now, TrackNo after)}``
    for rows that move. Measured (A197): each surviving LIVE row above a removed
    live row drops by one per such row below it, the binding's rule without its
    self-committing call. ONLY LIVE ROWS COUNT AND ONLY LIVE ROWS MOVE, or a
    marked row sharing a number would put two live rows on one place. A row with
    no number or an unreadable marker is neither lowered nor counted.
    """
    rows = [
        (str(key), str(playlist), str(content), number, bool(live))
        for key, playlist, content, number, live in memberships
    ]
    gone = {str(one) for one in removed}
    deleted: dict[str, list[int]] = {}
    for _key, playlist, content, number, live in rows:
        if content in gone and live and number is not None:
            deleted.setdefault(playlist, []).append(int(number))
    moved: dict[str, tuple[str, int, int]] = {}
    for key, playlist, content, number, live in rows:
        if content in gone or not live or number is None:
            continue
        below = sum(1 for one in deleted.get(playlist, ()) if one < int(number))
        if below:
            moved[key] = (playlist, int(number), int(number) - below)
    return moved


def removal_renumbering(db: Any, content_ids: Iterable[str]) -> dict[str, tuple[str, int, int]]:
    """The membership rows removing ``content_ids`` would renumber, read from SQL (R-1830).

    Asked on a read only copy for the plan's count and again on the write handle by
    :meth:`CollectionRemoval.prepare`. Reads and writes nothing else.
    """
    rb_writer = _writer()
    from sqlalchemy import bindparam, text

    wanted = sorted({str(one) for one in content_ids})
    if not wanted:
        return {}
    statement = text(
        f'SELECT "ID", "{PLAYLIST_REFERENCE_COLUMN}", "{CONTENT_REFERENCE_COLUMN}", '
        f'"{TRACK_NUMBER_COLUMN}", "{rb_writer.SOFT_DELETE_COLUMN}" FROM "{MEMBERSHIP_TABLE}" '
        f'WHERE "{PLAYLIST_REFERENCE_COLUMN}" IN (SELECT "{PLAYLIST_REFERENCE_COLUMN}" '
        f'FROM "{MEMBERSHIP_TABLE}" WHERE "{CONTENT_REFERENCE_COLUMN}" IN :ids)'
    ).bindparams(bindparam("ids", expanding=True))
    rows = db.session.execute(statement, {"ids": wanted}).fetchall()
    unreadable = sorted(str(row[0]) for row in rows if row[4] is None)
    if unreadable:
        # REFUSED, AS :func:`soft_deleted` REFUSES: other readers take NULL as live.
        raise refuse(
            "soft-delete-marker-unreadable",
            f"{len(unreadable)} playlist membership row(s) in a playlist this removal "
            f"would renumber cannot say whether rekordbox removed them, so where the "
            f"tracks after the removed one belong cannot be said; nothing was written",
            remedy=Remedy.RUN_DOCTOR,
            scope=Scope.RUN,
            origin=("rb_writer",),
            detail={"membership_ids": unreadable[:20], "column": rb_writer.SOFT_DELETE_COLUMN},
        )
    return renumbered_positions(
        ((row[0], row[1], row[2], None if row[3] is None else int(row[3]), _live(row[4])) for row in rows),
        wanted,
    )


def _live(marker: Any) -> bool:
    """Whether a membership row's soft delete marker reads live; unreadable reads not live."""
    return marker is not None and not bool(marker)


def renumber_memberships(
    db: Any, moved: Mapping[str, tuple[str, int, int]], *, stamp: RenumberingStamp
) -> None:
    """Write each planned ``TrackNo`` with rekordbox's stamp, inside the open transaction.

    ONE SQL UPDATE PER ROW, of ``TrackNo``, ``rb_local_usn`` and ``updated_at``
    and nothing else, as rekordbox's own removal writes them (U955, A202): the
    count is ``stamp.counter``, the removal's final ``localUpdateCount``, and the
    time ``stamp.at``. Each names the planned old number, so a row that moved
    refuses and the handle rolls back. Held objects are expired. DOES NOT COMMIT.
    """
    from sqlalchemy import text

    statement = text(
        f'UPDATE "{MEMBERSHIP_TABLE}" SET "{TRACK_NUMBER_COLUMN}" = :after, '
        f'"{USN_STAMP_COLUMN}" = :counter, "{TIME_STAMP_COLUMN}" = :at '
        f'WHERE "ID" = :key AND "{TRACK_NUMBER_COLUMN}" = :before'
    )
    session = db.session
    for key, (_playlist, before, after) in sorted(moved.items()):
        result = session.execute(
            statement,
            {"after": after, "counter": stamp.counter, "at": stamp.at, "key": key, "before": before},
        )
        if result.rowcount != 1:
            db.rollback()
            raise _writer()._unavailable(
                "whitelist-violation",
                f"the playlist membership {key!r} no longer holds the place {before} the "
                f"removal planned to renumber from, so its renumbering was not written and "
                f"nothing was committed",
                detail={"membership_id": key, "planned": before},
            )
    for held in list(session.identity_map.values()):
        if _writer()._table_of(held) == MEMBERSHIP_TABLE and str(getattr(held, "ID", "")) in moved:
            session.expire(held)


@dataclass(frozen=True)
class DatabaseReading:
    """Every table of the database as it stands, row by row, read from SQL.

    ``rows``: per table, primary key (or ``rowid``) to a row digest. ``named``:
    for :data:`REMOVAL_REACH`, the content row each names. ``marked``: for
    :data:`UNLINKABLE_TABLES`, the rows whose marker reads removed, which a
    removal leaves in place (U1051). ``counter``:
    ``localUpdateCount`` or None. ``positions``: per membership row its playlist,
    content, ``TrackNo``, liveness and a digest of the rest, the two stamp
    columns left out (R-1830, U955). ``stamps``: per membership row its
    ``rb_local_usn`` and ``updated_at`` as SQL holds them, None for a column the
    table lacks. ``read_at``: when it was read, in the stamp's form, so a
    renumbering's stamp can be held to a time after its plan (U955).
    """

    rows: Mapping[str, Mapping[str, str]]
    named: Mapping[str, Mapping[str, str]]
    counter: int | None
    positions: Mapping[str, tuple[str, str, int | None, bool, str]] = field(default_factory=dict)
    stamps: Mapping[str, tuple[Any, Any]] = field(default_factory=dict)
    read_at: str | None = None
    marked: Mapping[str, frozenset[str]] = field(default_factory=dict)


def database_reading(db: Any) -> DatabaseReading:
    """Read every table from SQL. Flushes nothing itself, as :func:`node_tables` does not."""
    import hashlib

    from sqlalchemy import text

    session = db.session
    read_at = stamp_time(_now())
    rows: dict[str, dict[str, str]] = {}
    named: dict[str, dict[str, str]] = {}
    positions: dict[str, tuple[str, str, int | None, bool, str]] = {}
    stamps: dict[str, tuple[Any, Any]] = {}
    marked: dict[str, frozenset[str]] = {}
    # A membership row's playlist, content, ``TrackNo`` and marker, in that order.
    placing = (
        PLAYLIST_REFERENCE_COLUMN,
        CONTENT_REFERENCE_COLUMN,
        TRACK_NUMBER_COLUMN,
        _writer().SOFT_DELETE_COLUMN,
    )
    for table in _tables(session):
        columns = _columns(session, table)
        keys = [name for name, place in sorted(columns, key=lambda one: one[1]) if place]
        names = [name for name, _place in columns]
        selected = ", ".join(f'"{name}"' for name in names)
        keyed = [names.index(name) for name in keys] if keys else [len(names)]
        result = session.execute(
            text(f'SELECT {selected}{"" if keys else ", rowid"} FROM "{table}"')
        )
        reference = (
            names.index("ID")
            if table == CONTENT_TABLE
            else (names.index(CONTENT_REFERENCE_COLUMN) if CONTENT_REFERENCE_COLUMN in names else None)
        )
        placed = (
            tuple(names.index(name) for name in placing)
            if table == MEMBERSHIP_TABLE and set(placing) <= set(names)
            else None
        )
        stamped = tuple(
            names.index(name) if name in names else None
            for name in (USN_STAMP_COLUMN, TIME_STAMP_COLUMN)
        )
        found: dict[str, str] = {}
        naming: dict[str, str] = {}
        marker = (
            names.index(_writer().SOFT_DELETE_COLUMN)
            if table in UNLINKABLE_TABLES and _writer().SOFT_DELETE_COLUMN in names
            else None
        )
        flagged: set[str] = set()
        for row in result:
            values = tuple(row)
            key = "|".join(str(values[at]) for at in keyed)
            found[key] = hashlib.sha256(repr(values[: len(names)]).encode("utf-8")).hexdigest()
            if table in REMOVAL_REACH and reference is not None:
                naming[key] = str(values[reference])
            # Only a marker that reads removed; NULL is not, and so is never left in place.
            if marker is not None and values[marker] is not None and bool(values[marker]):
                flagged.add(key)
            if placed is not None:
                playlist_at, content_at, number_at, marker_at = placed
                moving = {number_at, *(at for at in stamped if at is not None)}
                rest = tuple(
                    value for at, value in enumerate(values[: len(names)]) if at not in moving
                )
                stamps[key] = tuple(None if at is None else values[at] for at in stamped)
                number = values[number_at]
                positions[key] = (
                    str(values[playlist_at]),
                    str(values[content_at]),
                    None if number is None else int(number),
                    _live(values[marker_at]),
                    hashlib.sha256(repr(rest).encode("utf-8")).hexdigest(),
                )
        rows[table] = found
        if table in REMOVAL_REACH:
            named[table] = naming
        if marker is not None:
            marked[table] = frozenset(flagged)
    counter = session.execute(
        text("SELECT int_1 FROM agentRegistry WHERE registry_id = :id"),
        {"id": LOCAL_UPDATE_COUNT},
    ).scalar() if "agentRegistry" in rows else None
    return DatabaseReading(
        rows, named, None if counter is None else int(counter), positions, stamps, read_at, marked
    )


def collection_removal_violations(
    before: DatabaseReading,
    after: DatabaseReading,
    *,
    removed: Iterable[str],
    committed: bool = False,
    stamp: RenumberingStamp | None = None,
) -> list[str]:
    """Every difference between two readings the planned removal does not explain.

    PURE. Empty means confined AND made. It explains only: rows gone from
    :data:`REMOVAL_REACH` that named a ``removed`` row, EVERY such row gone but
    a My Tag link marked removed before, which stays unchanged (U1051), and
    each removed row live before; no table or row added; no row changed but a
    planned renumbering to exactly :func:`renumbered_positions`'s number, every
    planned one made (R-1830), stamped with ``stamp`` as rekordbox stamps it,
    at a time no earlier than ``before`` was read (U955), or moving ``TrackNo``
    alone when no stamp is planned; and with
    ``committed``, ``localUpdateCount`` moving forward, to ``stamp.counter``
    exactly when a row was renumbered.
    """
    gone = {str(one) for one in removed}
    violations: list[str] = []
    planned = renumbered_positions(
        (
            (key, playlist, content, number, live)
            for key, (playlist, content, number, live, _rest) in before.positions.items()
        ),
        gone,
    )
    for table in sorted(set(before.rows) ^ set(after.rows)):
        violations.append(f"the table {table!r} appeared or disappeared")
    for content_id in sorted(gone):
        if content_id not in before.named.get(CONTENT_TABLE, {}):
            violations.append(f"the planned {CONTENT_TABLE} row {content_id!r} was not there")
    for table in sorted(set(before.rows) & set(after.rows)):
        old, new = before.rows[table], after.rows[table]
        for key in sorted(set(new) - set(old)):
            violations.append(f"an unplanned {table} row {key!r} was added")
        naming = before.named.get(table, {})
        marked = before.marked.get(table, frozenset())
        for key in sorted(set(old) - set(new)):
            if table not in REMOVAL_REACH or naming.get(key) not in gone:
                violations.append(f"the {table} row {key!r} disappeared, which no planned removal explains")
            elif key in marked:
                violations.append(
                    f"the {table} row {key!r} was marked removed and is gone, and a removal "
                    f"leaves a marked link in place"
                )
        for key in sorted(set(old) & set(new)):
            if table == MEMBERSHIP_TABLE and key in planned:
                violations.extend(
                    _renumbering_violations(key, planned[key], before, after, stamp)
                )
                continue
            if old[key] == new[key]:
                continue
            if committed and table == "agentRegistry" and key == LOCAL_UPDATE_COUNT:
                continue
            violations.append(f"the {table} row {key!r} changed, and a removal changes no row")
        for key, names in sorted(naming.items()):
            if names in gone and key in new and key not in marked:
                violations.append(
                    f"the {table} row {key!r} still names the removed {CONTENT_TABLE} row {names!r}"
                )
    if committed and (
        before.counter is None or after.counter is None or after.counter <= before.counter
    ):
        violations.append(
            f"{LOCAL_UPDATE_COUNT} did not move forward ({before.counter} to {after.counter})"
        )
    if stamp is not None and planned:
        violations.extend(_stamp_after_plan(before, stamp))
    if committed and stamp is not None and planned and after.counter != stamp.counter:
        violations.append(
            f"{LOCAL_UPDATE_COUNT} reads {after.counter} after the commit, and the renumbered "
            f"rows were stamped {stamp.counter}, the count rekordbox would leave them at"
        )
    return violations


def _renumbering_violations(
    key: str,
    plan: tuple[str, int, int],
    before: DatabaseReading,
    after: DatabaseReading,
    stamp: RenumberingStamp | None = None,
) -> list[str]:
    """What is wrong with one membership row the removal was to renumber, or nothing.

    With ``stamp``, exactly three columns move: ``TrackNo`` to the planned
    number, ``rb_local_usn`` to ``stamp.counter`` from something else, and
    ``updated_at`` to ``stamp.at`` from another text (U955); that the stamp is
    no earlier than the plan is judged once, by :func:`_stamp_after_plan`.
    Without one, ``TrackNo`` alone.
    """
    _playlist, was, wanted = plan
    then = before.positions.get(key)
    now = after.positions.get(key)
    if then is None or now is None:
        return [f"the {MEMBERSHIP_TABLE} row {key!r} could not be read for its renumbering"]
    found: list[str] = []
    moving = (
        f"{TRACK_NUMBER_COLUMN}, and a renumbering with no stamp moves that column alone"
        if stamp is None
        else f"{TRACK_NUMBER_COLUMN}, {USN_STAMP_COLUMN} and {TIME_STAMP_COLUMN}, and a "
        f"renumbering moves those alone"
    )
    if (now[0], now[1], now[3], now[4]) != (then[0], then[1], then[3], then[4]):
        found.append(f"the {MEMBERSHIP_TABLE} row {key!r} changed in a column other than {moving}")
    if now[2] != wanted:
        found.append(
            f"the {MEMBERSHIP_TABLE} row {key!r} was to be renumbered from {was} to "
            f"{wanted} and holds {now[2]}"
        )
    old = before.stamps.get(key, (None, None))
    new = after.stamps.get(key, (None, None))
    if stamp is None:
        if new != old:
            found.append(
                f"the {MEMBERSHIP_TABLE} row {key!r} had its {USN_STAMP_COLUMN} or "
                f"{TIME_STAMP_COLUMN} moved, and a renumbering with no stamp planned "
                f"moves {TRACK_NUMBER_COLUMN} alone"
            )
        return found
    found.extend(_stamp_violations(key, old, new, stamp))
    return found


def _stamp_violations(
    key: str, old: tuple[Any, Any], new: tuple[Any, Any], stamp: RenumberingStamp
) -> list[str]:
    """What is wrong with one renumbered row's ``rb_local_usn`` and ``updated_at``, or nothing."""
    found: list[str] = []
    (old_counter, old_time), (new_counter, new_time) = old, new
    if new_counter != stamp.counter or new_counter == old_counter:
        found.append(
            f"the {MEMBERSHIP_TABLE} row {key!r} was to be stamped {USN_STAMP_COLUMN} "
            f"{stamp.counter} from {old_counter} and holds {new_counter}"
            + (", so the count did not move" if new_counter == old_counter else "")
        )
    if new_time != stamp.at or new_time == old_time:
        found.append(
            f"the {MEMBERSHIP_TABLE} row {key!r} was to be stamped {TIME_STAMP_COLUMN} "
            f"{stamp.at!r} from {old_time!r} and holds {new_time!r}"
            + (", so the time did not move" if new_time == old_time else "")
        )
    return found


def _stamp_after_plan(before: DatabaseReading, stamp: RenumberingStamp) -> list[str]:
    """Refuse a stamp's time earlier than the plan's own reading, or either unreadable (U955).

    The removal's clock against itself: a row's old ``updated_at`` may come from
    another clock (another machine, the binding's whole minutes), so forward is
    judged from the moment the plan was read, never against the row.
    """
    stamped, read = stamp_moment(stamp.at), stamp_moment(before.read_at)
    if stamped is None or read is None:
        return [
            f"the renumbering's {TIME_STAMP_COLUMN} stamp {stamp.at!r} or the plan's reading "
            f"time {before.read_at!r} cannot be read as a time, so the stamp moving "
            f"forward cannot be said"
        ]
    if stamped < read:
        return [
            f"the renumbering's {TIME_STAMP_COLUMN} stamp {stamp.at!r} is earlier than the "
            f"plan, read at {before.read_at!r}"
        ]
    return []


def assert_collection_removal_confined(
    db: Any,
    before: DatabaseReading,
    *,
    removed: Iterable[str],
    stamp: RenumberingStamp | None = None,
) -> None:
    """Refuse, before the commit, a removal that reached anything it did not plan.

    FROM SQL after a deliberate flush, judging whose rows went and that nothing
    else moved, which the table-level whitelist cannot. With ``stamp``, also that
    the binding's commit will leave ``localUpdateCount`` at the count the
    renumbered rows were stamped with (U955). A REFUSAL ROLLS BACK.
    """
    db.session.flush()
    violations = collection_removal_violations(
        before, database_reading(db), removed=removed, stamp=stamp
    )
    if stamp is not None:
        reaching = _writer().counter_at_commit(db)
        if reaching != stamp.counter:
            violations.append(
                f"the commit would leave {LOCAL_UPDATE_COUNT} at {reaching}, and the "
                f"renumbered rows were stamped {stamp.counter}"
            )
    if violations:
        db.rollback()
        raise _writer()._unavailable(
            "whitelist-violation",
            "the removal from the collection reached rows it did not plan, or did not "
            "make one it planned, read from SQL before the commit:\n  - "
            + "\n  - ".join(violations[:20]),
            detail={"violations": violations},
        )


