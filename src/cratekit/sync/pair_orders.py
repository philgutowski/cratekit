"""How many tracks a pair's sync moves on each side, and the order each side had before (U1224).

A sync that only changes an order adds and takes off nothing, so its gate says
how many tracks change place, the fewest that have to move
(:func:`cratekit.sync.pair_merge.fewest_moves`), read off the plan as made. It
is no part of what the gate's digest covers, which already holds both orders.

THE EARLIER ORDERS OUTLIVE THE RUN: its held plan goes as it ends and the pair's
snapshot is replaced, so before the first write each pair whose tracks move, or
whose account order is sent, is kept in a private file of its own, both sides by
id and name, for :data:`KEEP`.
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
from cratekit.write import playlist_pair

#: ``pair_model.PairPlan`` and its ``Named``, by name alone: that module is in the largest
#: circle of modules, which importing it here would join (U1227).
PairPlan = Any
Named = Any

#: The declared state directory, one file per pair and run.
STATE_KEY = "pair_orders"

#: The kept document's own schema version.
VERSION = 1

#: How long an earlier order is kept; the first ``crate sync pair`` after that removes it.
KEEP = timedelta(days=30)


def rekordbox_moves(one: PairPlan) -> int:
    """How many rows the rekordbox playlist holds change place in it, one taken off or added never.

    None where the sync writes no change there, a playlist holding a track twice among them.
    """
    if one.change.empty:
        return 0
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
    return pair_merge.fewest_moves(
        one.account_before or one.account_now, _account_order(one, rekordbox=rekordbox)
    )


def _account_order(one: PairPlan, *, rekordbox: bool) -> tuple[str, ...]:
    return (one.order_skipping if one.adds_before and not rekordbox else one.account_order) or ()


def _account_disturbed(one: PairPlan, *, rekordbox: bool) -> bool:
    """Whether the order sent takes held tracks to the front, one put among them counted as no move.

    A stop part way leaves those held tracks out of the order they had.
    """
    held = set(one.account_before or one.account_now)
    return len(held.intersection(_account_order(one, rekordbox=rekordbox))) > 1


def named(one: PairPlan) -> tuple[dict[str, Named | None], dict[str, Named]]:
    """Each track of a pair in words, by its rekordbox row and by its account id."""
    by_content = {content_id: one.names.get(key) for key, content_id in one.content_of.items()}
    by_remote = {track.remote_id: track for track in one.names.values() if track.remote_id}
    by_remote.update(one.siblings)
    return by_content, by_remote


def folder() -> Path:
    """Where the earlier orders are kept."""
    return config.state_path(STATE_KEY)


def path(run_id: str, key: str, orders: object = ()) -> Path:
    """One pair's earlier ``orders``. A key may hold any character, so digests name the file."""
    return folder() / f"{run_id}.{_short(key)}.{_short(json.dumps(orders))}.json"


def _short(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def keep(
    run_id: str, pairs: Sequence[PairPlan], *, rekordbox: bool, account: bool,
    reason: str, origin: str,
) -> int:
    """Keep both sides' orders of each pair a written side moves tracks of, and say how many are kept.

    NO ORDER IS WRITTEN OVER: a continue may plan again over lists the run moved
    part of, or a person has reordered since, and its orders go in a second file
    beside the first. One that cannot be kept refuses the write as ``reason`` of
    ``origin``, called before anything is written.
    """
    for one in pairs:
        moves = {
            "rekordbox": rekordbox_moves(one) if rekordbox else 0,
            "account": account_moves(one, rekordbox=rekordbox) if account else 0,
        }
        disturbed = account and _account_disturbed(one, rekordbox=rekordbox)
        if not moves["rekordbox"] and not disturbed:
            continue
        where = path(run_id, one.target.key, [one.rekordbox_before, _account_had(one)])
        if where.exists():
            continue
        payload = json.dumps(_document(run_id, one, moves), ensure_ascii=False, indent=1)
        try:
            # A lone surrogate in a title is written as its JSON escape.
            config.atomic_write_bytes(payload.encode(errors="backslashreplace") + b"\n", where)
        except OSError as exc:
            raise _unkept(run_id, exc, reason, origin) from None
    held = {one.name.rsplit(".", 2)[0] for one in folder().glob("*.json")}
    return sum(f"{run_id}.{_short(one.target.key)}" in held for one in pairs)


def _account_had(one: PairPlan) -> tuple[str, ...]:
    return tuple(one.account_before or one.account_listed or one.account_now)


def _unkept(run_id: str, exc: OSError, reason: str, origin: str) -> CratekitError:
    return refuse(
        reason,
        f"the order the pairs of run {run_id} have now could not be kept "
        f"({type(exc).__name__}: {exc}), so nothing was written rather than an order moved "
        f"that no record holds",
        steps=(
            "make Cratekit's state directory writable, then run crate sync pair again and "
            "answer both gates over the plan it shows",
        ),
        origin=origin,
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
                for remote_id in _account_had(one)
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
