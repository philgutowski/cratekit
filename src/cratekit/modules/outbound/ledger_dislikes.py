"""The ledger's record of each disliked version taken off the account's playlists (U1001).

``swipe unlist`` takes a version a dislike removed from the collection off the
synced playlists that still list it. Each arrival's entry holds three things:

* ``reserved``, the tracks a removal is about to be asked for, by playlist. It
  is written BEFORE the call and released after it, whatever the call did, and
  while it stands it is the one record that vouches for taking those tracks off
  a playlist the product did not make (:func:`dislike_reserved`);
* ``removed``, the tracks the account said were taken off, by playlist, so a
  removal is settled once;
* ``settled``, true once a pass read every synced playlist whole and every
  removal it planned for the version landed. A settled version is never
  planned again;
* ``heart`` (U1002), the same three for the heart of a version that was a
  favourite: the one heart reserved before ``swipe unheart`` asks the account
  to take it off, the hearts the account said are off, and whether a pass
  settled it. It settles apart from the playlists.

``_write`` is looked up on :mod:`.ledger` at call time, as the settlement's is.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from cratekit.core import config


def dislikes_document(path: Any, value: Any) -> dict[str, Any]:
    """The ``dislikes`` map as read, REFUSED when it or an entry is not a map.

    A map read as empty would plan every version again and forget every track
    a person put back, and the next write would erase the rest.
    """
    if not _maps(value):
        raise ledger._unusable(path, "dislikes must be a map of disliked version records")
    return {
        str(arrival): {
            "reserved": _by_playlist(entry.get("reserved")),
            "removed": _by_playlist(entry.get("removed")),
            "settled": entry.get("settled") is True,
            "heart": _heart(entry.get("heart")),
        }
        for arrival, entry in value.items()
    }


def _maps(value: Any) -> bool:
    return isinstance(value, Mapping) and all(isinstance(one, Mapping) for one in value.values())


def _by_playlist(value: Any) -> dict[str, list[str]]:
    if not isinstance(value, Mapping):
        return {}
    return {
        str(playlist): [str(one) for one in ids]
        for playlist, ids in value.items()
        if isinstance(ids, list) and ids
    }


def _entry(document: dict[str, Any], arrival: int) -> dict[str, Any]:
    return document["dislikes"].setdefault(
        str(arrival), {"reserved": {}, "removed": {}, "settled": False, "heart": _heart(None)}
    )


def settled_dislikes(cfg: config.Config) -> frozenset[int]:
    """Every arrival whose version a pass settled, never planned again."""
    document = ledger._load(cfg)
    return frozenset(
        int(arrival)
        for arrival, entry in document["dislikes"].items()
        if entry["settled"] and arrival.isdigit()
    )


def dislike_removed(cfg: config.Config, arrival: int) -> dict[str, tuple[str, ...]]:
    """The tracks the account said were taken off for one arrival, by playlist."""
    entry = ledger._load(cfg)["dislikes"].get(str(arrival)) or {}
    return {playlist: tuple(ids) for playlist, ids in (entry.get("removed") or {}).items()}


def dislike_reserved(cfg: config.Config, playlist_id: str, remote_ids: Iterable[str]) -> bool:
    """Whether a dislike's removal holds every one of these tracks reserved on this playlist now.

    THE THIRD VOUCHER of the account's removal (U1001), for THOSE TRACKS ALONE:
    a track no reservation names is not vouched for, so a reservation a killed
    run left standing never opens the playlist to any other removal. It stands
    only between :func:`reserve_dislike_removal` and :func:`record_dislike_removal`,
    and :func:`release_dislike_reservations` clears what a killed run left.
    """
    wanted = str(playlist_id or "")
    asked = {str(one) for one in remote_ids if str(one)}
    if not wanted or not asked:
        return False
    held: set[str] = set()
    for entry in ledger._load(cfg)["dislikes"].values():
        held.update(entry["reserved"].get(wanted, ()))
    return asked <= held


def release_dislike_reservations(cfg: config.Config) -> int:
    """Clear every standing reservation, which only a run stopped mid call leaves; how many.

    Called before a pass plans: the account is read again, so a removal that
    landed reads off the playlist and one that did not is planned again.
    """
    with _open(cfg) as document:
        stale = sum(len(entry["reserved"]) for entry in document["dislikes"].values())
        if stale:
            for entry in document["dislikes"].values():
                entry["reserved"] = {}
            ledger._write(cfg, document)
    return stale


def reserve_dislike_removal(
    cfg: config.Config, arrival: int, playlist_id: str, remote_ids: Iterable[str]
) -> None:
    """Reserve, before the call, the tracks a removal for one arrival will ask of one playlist."""
    ids = [str(one) for one in remote_ids if str(one)]
    if not ids or not str(playlist_id):
        return
    with _open(cfg) as document:
        _entry(document, arrival)["reserved"][str(playlist_id)] = ids
        ledger._write(cfg, document)


def record_dislike_removal(
    cfg: config.Config, arrival: int, playlist_id: str, gone: Iterable[str]
) -> None:
    """Settle what the account said it took off, and release the reservation either way."""
    with _open(cfg) as document:
        entry = _entry(document, arrival)
        entry["reserved"].pop(str(playlist_id), None)
        taken = [str(one) for one in gone if str(one)]
        if taken:
            held = entry["removed"].setdefault(str(playlist_id), [])
            held += [one for one in taken if one not in held]
        ledger._write(cfg, document)


def settle_dislikes(cfg: config.Config, arrivals: Iterable[int]) -> None:
    """Mark each arrival's version settled, so no later pass plans it."""
    wanted = sorted({int(one) for one in arrivals})
    if not wanted:
        return
    with _open(cfg) as document:
        for arrival in wanted:
            entry = _entry(document, arrival)
            entry["settled"] = True
            entry["reserved"] = {}
        ledger._write(cfg, document)


# ── The heart of a disliked favourite (U1002) ────────────────────────────────


def _heart(value: Any) -> dict[str, Any]:
    """An entry's ``heart`` record as read; anything that is not one reads as nothing done."""
    held = value if isinstance(value, Mapping) else {}
    return {
        "reserved": _ids(held.get("reserved")),
        "removed": _ids(held.get("removed")),
        "settled": held.get("settled") is True,
    }


def _ids(value: Any) -> list[str]:
    return [str(one) for one in value if str(one)] if isinstance(value, list) else []


def settled_hearts(cfg: config.Config) -> frozenset[int]:
    """Every arrival whose favourite's heart a pass settled, never planned again."""
    return frozenset(
        int(arrival)
        for arrival, entry in ledger._load(cfg)["dislikes"].items()
        if entry["heart"]["settled"] and arrival.isdigit()
    )


def heart_removed(cfg: config.Config, arrival: int) -> tuple[str, ...]:
    """The hearts the account said were taken off for one arrival."""
    entry = ledger._load(cfg)["dislikes"].get(str(arrival))
    return tuple(entry["heart"]["removed"]) if entry else ()


def heart_reserved(cfg: config.Config, remote_id: str) -> bool:
    """Whether a dislike's removal holds this heart reserved now.

    THE ONE VOUCHER of the account's heart removal (U1002): it stands only
    between :func:`reserve_heart_removal` and :func:`record_heart_removal`, and
    :func:`release_heart_reservations` clears what a killed run left.
    """
    wanted = str(remote_id or "")
    return bool(wanted) and any(
        wanted in entry["heart"]["reserved"] for entry in ledger._load(cfg)["dislikes"].values()
    )


def release_heart_reservations(cfg: config.Config) -> int:
    """Clear every standing heart reservation, which only a run stopped mid call leaves; how many.

    Read first, so a run with none standing takes no lock and writes nothing.
    """
    if not any(entry["heart"]["reserved"] for entry in ledger._load(cfg)["dislikes"].values()):
        return 0
    with _open(cfg) as document:
        stale = sum(len(entry["heart"]["reserved"]) for entry in document["dislikes"].values())
        if stale:
            for entry in document["dislikes"].values():
                entry["heart"]["reserved"] = []
            ledger._write(cfg, document)
    return stale


def reserve_heart_removal(cfg: config.Config, arrival: int, remote_id: str) -> None:
    """Reserve, before the call, the heart a removal for one arrival will ask the account to take off."""
    if not str(remote_id):
        return
    with _open(cfg) as document:
        _entry(document, arrival)["heart"]["reserved"] = [str(remote_id)]
        ledger._write(cfg, document)


def record_heart_removal(cfg: config.Config, arrival: int, remote_id: str, *, gone: bool) -> None:
    """Record a heart the account said is off, and release the reservation either way.

    A heart taken off leaves the recorded hearts too, so ``sync favorites``
    hearts it again for any favourite the library still holds that matches it.
    """
    with _open(cfg) as document:
        heart = _entry(document, arrival)["heart"]
        heart["reserved"] = []
        if gone and str(remote_id):
            if str(remote_id) not in heart["removed"]:
                heart["removed"].append(str(remote_id))
            document["hearts"].pop(str(remote_id), None)
        ledger._write(cfg, document)


def settle_hearts(cfg: config.Config, arrivals: Iterable[int]) -> None:
    """Mark each arrival's favourite settled, so no later pass plans its heart."""
    wanted = sorted({int(one) for one in arrivals})
    if not wanted:
        return
    with _open(cfg) as document:
        for arrival in wanted:
            heart = _entry(document, arrival)["heart"]
            heart["settled"] = True
            heart["reserved"] = []
        ledger._write(cfg, document)


# AT THE FOOT, as the settlement's: ``ledger`` re-exports these names at its own foot.
from cratekit.modules.outbound import ledger  # noqa: E402
from cratekit.modules.outbound.ledger import _open  # noqa: E402
