"""The pairing playlists ``setbuild --from-sets`` made, in a record of its own (U1087).

Each anchor keeps two playlists on the account, its close one and its related
one, recorded by the account's identifier with every track added to each and
every one the provider refused. A second run on the anchor finds both here and
adds only what neither list holds, so a track a person took off is not put
back and a refused one is not asked for again.

A RECORD OF ITS OWN, NEVER THE OUTBOUND LEDGER'S SET MAP: ``crate sync`` reads
that map as the set playlists ``export set`` made and leaves them out of every
pass (R-837), and a pairing playlist is to be queued like any custom playlist a
person made. The ``Pairings`` folder itself is a kind folder in the outbound
ledger (``kinds``), so ``sync pair`` never takes it for one of its own.

THE CREATE IS MADE UNDER THE LOCK AND RECORDED BEFORE IT IS RELEASED, so two
runs never both make the anchor's playlist; an unreadable record refuses,
since read as empty it would make every playlist again.

Layer: modules.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from cratekit.core import config
from cratekit.core.cause import CratekitError, Scope, refuse

RECORD_VERSION = 1

#: The account folder every pairing playlist is filed in.
FOLDER = "Pairings"

_ORIGIN = ("setbuilder", "pairing_record")


@dataclass(frozen=True, slots=True)
class Kept:
    """One pairing playlist as recorded."""

    remote_id: str
    name: str
    added: frozenset[str] = frozenset()
    refused: frozenset[str] = frozenset()


def _unusable(path: Path, why: str) -> CratekitError:
    return refuse(
        "setbuild-pairings-unusable",
        f"the record of the pairing playlists at {path} cannot be read ({why}), and read "
        f"as empty it would make every anchor's playlists again on the account",
        steps=("move the file aside if it is damaged, then run again",),
        scope=Scope.RUN,
        origin=_ORIGIN,
        detail={"path": str(path)},
    )


def _locked(exc: Exception) -> CratekitError:
    return refuse(
        "setbuild-pairings-unusable",
        f"the record of the pairing playlists could not be locked ({exc}), and writing it "
        f"unlocked could make one anchor's playlist twice",
        steps=("make the library state directory writable by this account",),
        scope=Scope.RUN,
        origin=_ORIGIN,
    )


def _strings(value: Any) -> list[str]:
    return [str(one) for one in value] if isinstance(value, list) else []


def _load(cfg: config.Config) -> dict[str, Any]:
    path = config.state_path("setbuild_pairings", cfg)
    raw = config.read_json_map(path, lambda why: _unusable(path, why))
    if raw is None:
        return {"version": RECORD_VERSION, "anchors": {}}
    anchors = raw.get("anchors", {})
    if raw.get("version") != RECORD_VERSION or not isinstance(anchors, Mapping):
        raise _unusable(path, "it is not a version 1 record of anchors")
    document: dict[str, Any] = {"version": RECORD_VERSION, "anchors": {}}
    for key, kept in anchors.items():
        if not isinstance(kept, Mapping):
            raise _unusable(path, f"the anchor {key!r} is not a record")
        document["anchors"][str(key)] = {
            str(which): {
                "remote_id": str(entry.get("remote_id") or ""),
                "name": str(entry.get("name") or ""),
                "added": _strings(entry.get("added")),
                "refused": _strings(entry.get("refused")),
            }
            for which, entry in kept.items()
            if isinstance(entry, Mapping) and entry.get("remote_id")
        }
    return document


def _write(cfg: config.Config, document: Mapping[str, Any]) -> None:
    payload = json.dumps(document, indent=2, sort_keys=True) + "\n"
    config.atomic_write_bytes(payload.encode("utf-8"), config.state_path("setbuild_pairings", cfg))


def kept(cfg: config.Config, anchor: str, which: str) -> Kept | None:
    """The anchor's ``which`` playlist as recorded, or ``None`` before it is made."""
    entry = _load(cfg)["anchors"].get(anchor, {}).get(which)
    if entry is None:
        return None
    return Kept(
        entry["remote_id"], entry["name"], frozenset(entry["added"]), frozenset(entry["refused"])
    )


def playlist_ids(cfg: config.Config) -> frozenset[str]:
    """Every pairing playlist recorded, for a check that sync queues them."""
    return frozenset(
        entry["remote_id"]
        for kept_ in _load(cfg)["anchors"].values()
        for entry in kept_.values()
    )


def reserve(
    cfg: config.Config, anchor: str, which: str, name: str, create: Callable[[], str]
) -> tuple[str, bool]:
    """The anchor's ``which`` playlist, made by ``create`` only when none is recorded."""
    with config.held(config.state_path("setbuild_pairings_lock", cfg), _locked):
        document = _load(cfg)
        entry = document["anchors"].setdefault(anchor, {}).get(which)
        if entry is not None:
            return entry["remote_id"], False
        remote_id = create()
        document["anchors"][anchor][which] = {
            "remote_id": remote_id, "name": name, "added": [], "refused": [],
        }
        _write(cfg, document)
        return remote_id, True


def record_tracks(
    cfg: config.Config, anchor: str, which: str, *, added: Iterable[str], refused: Iterable[str]
) -> None:
    """Hold what one add put on the playlist and what the provider refused."""
    with config.held(config.state_path("setbuild_pairings_lock", cfg), _locked):
        document = _load(cfg)
        entry = document["anchors"].get(anchor, {}).get(which)
        if entry is None:
            raise _unusable(
                config.state_path("setbuild_pairings", cfg), f"the {which} playlist of {anchor!r} is not recorded")
        entry["added"] = list(dict.fromkeys([*entry["added"], *added]))
        entry["refused"] = list(dict.fromkeys([*entry["refused"], *refused]))
        _write(cfg, document)


__all__ = ["FOLDER", "Kept", "kept", "playlist_ids", "record_tracks", "reserve"]
