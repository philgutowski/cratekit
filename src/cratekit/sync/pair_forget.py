"""What a pair remembers of a rekordbox database that has been replaced since (U1220).

A pair's memory is two halves, what the account held at the last sync and what
rekordbox did, and only the account is still as it was once an older database
is put back. Read against that database, the rekordbox half says a person took
out every track added since, and the next sync would take each off the account.

TWO THINGS LET GO OF IT, both through ``pairs.PairStore.forget_rekordbox``:
``crate restore run`` once it replaced the live database, as ``crate restore
bare-metal`` does on the drive it lands the snapshot's on, and a plan that
finds the database counting fewer updates than when a pair was last
remembered, which is a copy put back by hand. The count is rekordbox's own and
never goes down, as :mod:`cratekit.write.row_baseline` reads it. A pair that
says no count, as in a record from before it was kept, reads as it always did.

The next sync then takes nothing off either side for want of a row, puts back
in rekordbox what the account holds, and records the pair anew.

Layer: sync.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import TYPE_CHECKING, Any

from cratekit.core import config, rb_writer
from cratekit.write import row_baseline

if TYPE_CHECKING:
    from cratekit.modules.outbound import pairs

#: The warning a sync gives on pairs planned with nothing remembered of rekordbox.
FORGOTTEN = "sync-pair-rekordbox-forgotten"


def current(store: pairs.PairStore, document: pairs.Document, db: Any) -> pairs.Document:
    """``document`` with every pair remembered from a later database than ``db`` let go of.

    Read again only where one was, so what the plan reads is what is kept.
    """
    counts = [one.counted for one in document.pairs.values() if one.counted is not None]
    if not counts:
        return document
    now = row_baseline.update_count(db)
    if max(counts) <= now:
        return document
    store.forget_rekordbox(above=now)
    return store._document()


def remember(cfg: config.Config, account_ids: Iterable[str], db: Any = None) -> None:
    """Keep on each pair how many updates the database it is remembered from had counted.

    BEFORE ANYTHING IS RECORDED OF IT, a stopped write's steps included, or a kill between
    would leave a memory with no count. On ``db`` where the caller holds one.
    """
    from cratekit.modules.outbound import pairs

    wanted = list(account_ids)
    if not wanted:
        return
    own = db is None
    if own:
        db = rb_writer.open_db(
            rb_writer.live_db_path(cfg), require_closed=False, check_app_version=False, cfg=cfg
        )
    try:
        usn = row_baseline.update_count(db)
    finally:
        if own:
            rb_writer.close_db(db)
    store = pairs.PairStore(cfg)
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
