"""What a pair remembers of a rekordbox database that has been replaced since (U1220).

A pair's memory is two halves, what the account held at the last sync and what
rekordbox did, and only the account is still as it was once an older database
is put back. Read against that database, the rekordbox half says a person took
out every track added since, and the next sync would take each off the account.

THREE THINGS LET GO OF IT, all through ``pairs.PairStore.forget_rekordbox``:
``crate restore run`` once it replaced the live database, as ``crate restore
bare-metal`` does on the drive it lands the snapshot's on, and, for a copy put
back by hand, a plan that finds the database counting fewer updates than when a
pair was last remembered, or one of its rows stamped with a number it cannot
have had (R-3308). The count is rekordbox's own and never goes down, as
:mod:`cratekit.write.row_baseline` reads it. A pair that says no count, as in a
record from before it was kept, reads as it always did until another pair's count,
or what is kept of the rows, says the database is an older one.

A COPY THAT HAS COUNTED PAST THE PAIR IS TOLD BY ITS ROWS. rekordbox stamps each
row it writes with the count, and gives a number out once, so in one database a
row stamped no later than a reading was there at that reading. An older copy
gives the same numbers out again, to other rows. Only the numbers last given out
are kept, :data:`STAMPS_KEPT` rows of them. A MISSING ROW IS NO SIGN: Remove
from Playlist deletes the row outright (A86), so a person's removal leaves
exactly what an older copy does, and it stamps nothing in the past.

The next sync then takes nothing off either side for want of a row, puts back
in rekordbox what the account holds, and records the pair anew.

Layer: sync.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable
from typing import TYPE_CHECKING, Any

from cratekit.core import config, rb_writer
from cratekit.core.cause import CratekitError
from cratekit.write import row_baseline

if TYPE_CHECKING:
    from cratekit.modules.outbound import pairs

#: The warning a sync gives on pairs planned with nothing remembered of rekordbox.
FORGOTTEN = "sync-pair-rekordbox-forgotten"

#: How many of the rows last stamped are kept by name, a number with too many counting as one.
STAMPS_KEPT = 512

#: How many rows one number may have and still have them kept: renumbering a long playlist gives one
#: number to every row of it, which would leave no room for those before.
ROWS_A_NUMBER = 64


def current(store: pairs.PairStore, document: pairs.Document, db: Any) -> pairs.Document:
    """``document`` with every pair remembered from another history of ``db`` let go of.

    Read again only where one was, so what the plan reads is what is kept. ROWS THAT SAY SO
    LET GO OF EVERY PAIR, as a restore does, since how far back the copy was made is not known.
    """
    if _stamped_again(document.stamps, db):
        store.forget_rekordbox()
        return store._document()
    counts = [one.counted for one in document.pairs.values() if one.counted is not None]
    if document.stamps is not None:
        counts.append(document.stamps.upto)
    if not counts:
        return document
    now = row_baseline.update_count(db)
    if max(counts) <= now:
        return document
    store.forget_rekordbox(above=now)
    return store._document()


def _read(db: Any, wanted: str, **said: int) -> list[tuple[str, int, Any]]:
    """``wanted``, a query of two columns, of each table whose rows rekordbox stamps, the table first."""
    from sqlalchemy import text

    with db.session.no_autoflush:
        tables = db.session.execute(
            text(
                "SELECT m.name FROM sqlite_master m WHERE m.type = 'table' AND m.name GLOB 'djmd*' AND "
                "(SELECT COUNT(*) FROM pragma_table_info(m.name) c WHERE c.name IN ('ID', 'rb_local_usn')) = 2"
            )
        ).scalars()
        return [
            (table, int(usn), told)
            for table in tables.all()
            for usn, told in db.session.execute(text(wanted.format(table=f'"{table}"')), said)
        ]


def _rows(db: Any, since: int, upto: int) -> list[tuple[int, str]]:
    """Each row stamped above ``since`` and up to ``upto``, with its number."""
    query = "SELECT rb_local_usn, ID FROM {table} WHERE rb_local_usn > :since AND rb_local_usn <= :upto"
    return [(usn, f"{table} {row}") for table, usn, row in _read(db, query, since=since, upto=upto)]


def _maybe_open() -> bool:
    """Whether rekordbox or its agent is running, or could not be told not to be."""
    try:
        rb_writer.assert_rekordbox_closed("reading what the database stamped last up to its count")
    except CratekitError:
        return True
    return False


def _stamped(db: Any, now: int) -> pairs.Stamps:
    """The rows ``db`` stamped last by its count ``now``, back to the number :data:`STAMPS_KEPT` ends at.

    UP TO THE COUNT ONLY WITH REKORDBOX CLOSED, a number spent on a deletion being on no row. Open,
    it may have given one out and not written every row yet, so then up to the one before the last held.
    """
    from cratekit.modules.outbound import pairs

    is_open = _maybe_open()
    # One more number than can be kept, so where the last one kept leaves off is always read.
    query = (
        "SELECT rb_local_usn, COUNT(*) FROM {table} WHERE rb_local_usn > 0 AND rb_local_usn <= :now "
        "GROUP BY rb_local_usn ORDER BY rb_local_usn DESC LIMIT :numbers"
    )
    many: Counter[int] = Counter()
    for _table, usn, rows in _read(db, query, now=now, numbers=STAMPS_KEPT + 1):
        many[usn] += rows
    since, room, kept = 0, STAMPS_KEPT, {}
    for usn in sorted(many, reverse=True):
        room -= many[usn] if many[usn] <= ROWS_A_NUMBER else 1
        if room < 0:
            since = usn
            break
        kept[usn] = set()
    for usn, row in _rows(db, since, now):
        if many[usn] <= ROWS_A_NUMBER:
            kept.setdefault(usn, set()).add(row)
    return pairs.Stamps(
        since=since,
        upto=max(kept, default=since + 1) - 1 if is_open else max(now, since),
        rows={usn: frozenset(rows) for usn, rows in kept.items()},
    )


def _stamped_again(kept: pairs.Stamps | None, db: Any) -> bool:
    """Whether ``db`` holds a row stamped with a number ``kept`` was read past, and not there then."""
    return kept is not None and any(not kept.held(usn, row) for usn, row in _rows(db, kept.since, kept.upto))


def remember(cfg: config.Config, account_ids: Iterable[str], db: Any = None) -> None:
    """Keep on each pair how many updates the database it is remembered from had counted.

    BEFORE ANYTHING IS RECORDED OF IT, a stopped write's steps included, or a kill between
    would leave a memory with no count. On ``db`` where the caller holds one. What that database
    stamped last is kept beside them, and the other pairs are held against what was kept first,
    since a verb that plans no pair may be the first to see a copy put back (R-3308).
    """
    from cratekit.modules.outbound import pairs

    wanted = list(account_ids)
    if not wanted:
        return
    store = pairs.PairStore(cfg)
    # READ BEFORE THE DATABASE, so nothing kept is newer than the rows held against it.
    document = store._document()
    own = db is None
    if own:
        db = rb_writer.open_db(
            rb_writer.live_db_path(cfg), require_closed=False, check_app_version=False, cfg=cfg
        )
    try:
        current(store, document, db)
        usn = row_baseline.update_count(db)
        stamps = _stamped(db, usn)
    finally:
        if own:
            rb_writer.close_db(db)
    store.stamped(stamps)
    for account_id in wanted:
        store.count(account_id, usn)


def said(held: Iterable[Any]) -> tuple[tuple[str, str], ...]:
    """The warning over the pairs of ``held`` that remember nothing of rekordbox, none where all do."""
    names = [one.name or one.account_id for one in held if one is not None and one.forgotten]
    if not names:
        return ()
    return (
        (
            FORGOTTEN,
            f"the rekordbox database was replaced by an older one since {len(names)} pair(s) were "
            f"last synced, so what each remembered of rekordbox was let go of: a track a playlist "
            f"there lacks is put back from the collection and taken off no account playlist, one "
            f"the collection no longer holds stays on the account, named with the command that "
            f"lands it again where its landed file is in the library, and one taken off either side since the last sync that database holds "
            f"may come back: " + "; ".join(names),
        ),
    )
