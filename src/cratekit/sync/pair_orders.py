"""How many tracks a pair's sync moves on each side, and the order each side had before (U1224).

A sync that only changes an order adds and takes off nothing, so its gate says
how many tracks change place, the fewest that have to move
(:func:`cratekit.sync.pair_merge.fewest_moves`), read off the plan as made. It
is no part of what the gate's digest covers, which already holds both orders.

THE EARLIER ORDERS OUTLIVE THE RUN: its held plan goes as it ends and the pair's
snapshot is replaced, so before the first write each pair whose tracks move is
kept in a private file of its own, both sides by id and name, for :data:`KEEP`.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from datetime import timedelta
from pathlib import Path
from typing import Any

from cratekit.cli.output import timestamp
from cratekit.core import config
from cratekit.core.cause import CratekitError, refuse
from cratekit.sync import held_plan, pair_merge
from cratekit.sync.pair_model import _ORIGIN, STEPS_UNWRITTEN, Named, PairPlan
from cratekit.write import playlist_pair

#: The declared state directory, one file per pair and run.
STATE_KEY = "pair_orders"

#: The kept document's own schema version.
VERSION = 1

#: How long an earlier order is kept; the first ``crate sync pair`` after that removes it.
KEEP = timedelta(days=30)


def rekordbox_moves(one: PairPlan) -> int:
    """How many rows the rekordbox playlist holds change place in it, one taken off or added never."""
    gone = set(one.change.removes)
    held = [
        (row_id, content_id, place)
        for place, (content_id, row_id) in enumerate(one.change.before)
        if content_id not in gone
    ]
    return pair_merge.fewest_moves(
        [row_id for row_id, _content, _place in held], playlist_pair.numbered(held, one.change.order)
    )


def account_moves(one: PairPlan, *, rekordbox: bool = True) -> int:
    """How many tracks the account playlist holds change place in it.

    ``rekordbox`` is whether that side is written too, since a sync that skips
    it sends the order without the places of its added rows (R-3131).
    """
    order = one.order_skipping if one.adds_before and not rekordbox else one.account_order
    return pair_merge.fewest_moves(one.account_before or one.account_now, order or ())


def named(one: PairPlan) -> tuple[dict[str, Named | None], dict[str, Named]]:
    """Each track of a pair in words, by its rekordbox row and by its account id."""
    by_content = {content_id: one.names.get(key) for key, content_id in one.content_of.items()}
    by_remote = {track.remote_id: track for track in one.names.values() if track.remote_id}
    by_remote.update(one.siblings)
    return by_content, by_remote


def folder() -> Path:
    """Where the earlier orders are kept."""
    return config.state_path(STATE_KEY)


def path(run_id: str, key: str) -> Path:
    """One pair's earlier orders. The key may hold any character, so its digest names the file."""
    return folder() / f"{run_id}.{hashlib.sha256(key.encode()).hexdigest()[:16]}.json"


def keep(run_id: str, pairs: Sequence[PairPlan], *, rekordbox: bool, account: bool) -> int:
    """Keep both sides' orders of each pair a written side moves tracks of, and say how many are kept.

    THE FIRST ORDER A RUN KEPT STANDS: a continue may plan again over lists the
    run already moved part of, and those are not the order the person had.
    One that cannot be kept refuses the write, called before anything is written.
    """
    kept = 0
    for one in pairs:
        where = path(run_id, one.target.key)
        if where.exists():
            kept += 1
            continue
        moves = {
            "rekordbox": rekordbox_moves(one) if rekordbox else 0,
            "account": account_moves(one, rekordbox=rekordbox) if account else 0,
        }
        if not any(moves.values()):
            continue
        payload = json.dumps(_document(run_id, one, moves), ensure_ascii=False, indent=1)
        try:
            config.atomic_write_bytes(payload.encode() + b"\n", where)
        except OSError as exc:
            raise _unkept(run_id, exc) from None
        kept += 1
    return kept


def _unkept(run_id: str, exc: OSError) -> CratekitError:
    return refuse(
        STEPS_UNWRITTEN,
        f"the order the pairs of run {run_id} have now could not be kept "
        f"({type(exc).__name__}: {exc}), so nothing was written rather than an order moved "
        f"that no record holds",
        steps=(
            "make Cratekit's state directory writable, then run crate sync pair again and "
            "answer both gates over the plan it shows",
        ),
        origin=_ORIGIN,
        detail={"run_id": run_id, "error": f"{type(exc).__name__}: {exc}"},
    )


def _document(run_id: str, one: PairPlan, moves: dict[str, int]) -> dict[str, Any]:
    by_content, by_remote = named(one)
    by_remote.update({track.remote_id: track for track in one.unread})

    def words(track: Named | None) -> dict[str, str]:
        return {"artist": track.artist, "title": track.title} if track is not None else {}

    return {
        "version": VERSION,
        "run_id": run_id,
        "kept": timestamp(),
        "pair": one.target.key,
        # The run whose stopped order this sync finishes, whose own file holds the order before it.
        "finishes": one.finishing,
        "rekordbox": {
            "id": one.target.rekordbox_id,
            "name": one.rekordbox_name,
            "moves": moves["rekordbox"],
            "tracks": [
                {"content_id": content_id, "row_id": row_id, **words(by_content.get(content_id))}
                for content_id, row_id in one.rekordbox_before
            ],
        },
        "account": {
            "id": one.target.account_id,
            "name": one.name,
            "moves": moves["account"],
            "tracks": [
                {"remote_id": remote_id, **words(by_remote.get(remote_id))}
                for remote_id in one.account_before or one.account_listed or one.account_now
            ],
        },
    }


def prune(*, now: float | None = None) -> int:
    """Remove the earlier orders kept longer than :data:`KEEP`. Returns how many."""
    return held_plan.prune(key=STATE_KEY, keep_for=KEEP, now=now)


__all__ = [
    "KEEP", "STATE_KEY", "account_moves", "folder", "keep", "named", "path", "prune",
    "rekordbox_moves",
]
