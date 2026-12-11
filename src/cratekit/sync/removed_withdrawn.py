"""The releases ``crate sync removed`` kept since the service took them off, not a person (R-2653).

R-2650 keeps a removed track the catalogue no longer offers, or cannot say it
offers, since only a person's removal is acted on. Asked again on a later run,
a withdrawal the catalogue has since lifted, while the playlist still lacks the
track, would read as a person's removal and be offered. This record keeps the
answer, as U1112's pair sync keeps ``kept_off``: a release kept so is kept on
every later run without asking again.

AN ENTRY IS THE CATALOGUE'S OWN ANSWER, never a failed read and never a
release with no id, each of which keeps the track on this run alone and is
asked again on the next.

AN ENTRY IS LET GO once a playlist it was taken off, read whole, lists its
release again (:func:`cratekit.sync.removed.held_withdrawn`); a later removal of it is
then asked as any other.

ONE LOCKED DOCUMENT, ``sync_removed_withdrawn.json``, library scoped and never
restored, since a database restore does not undo what the catalogue answered.

AN UNREAD RECORD REFUSES, never reading as empty, so it offers nothing: empty
would ask the catalogue again of every release it holds.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from cratekit.core import config
from cratekit.core.cause import CratekitError, Scope, refuse
from cratekit.sync import record_file

RECORD_VERSION = 1

_ORIGIN = ("sync.removed",)

UNUSABLE = "sync-removed-withdrawn-record-unusable"

#: Why a release was kept, as the record spells it: the catalogue no longer
#: offers it, or answered naming nothing.
NOT_OFFERED = "withdrawn"
UNTOLD = "untold"
REASONS = frozenset({NOT_OFFERED, UNTOLD})


@dataclass(frozen=True, slots=True)
class Kept:
    """One release kept since the catalogue said it no longer offers it, or could not say."""

    release: str
    #: One of :data:`REASONS`.
    reason: str
    #: The downloaded playlists it was taken off, by account id, each once.
    playlists: tuple[str, ...]
    #: When it was first kept, an ISO 8601 instant.
    first: str

    def to_json(self) -> dict[str, Any]:
        return {
            "release": self.release,
            "reason": self.reason,
            "playlists": list(self.playlists),
            "first": self.first,
        }


class WithdrawnRecord:
    """The locked document of the releases ``sync removed`` kept as the service's edit."""

    def __init__(self, cfg: config.Config) -> None:
        self.cfg = cfg
        self.path: Path = config.state_path("sync_removed_withdrawn_record", cfg)
        self.lock_path: Path = config.state_path("sync_removed_withdrawn_record_lock", cfg)

    def _unusable(self, what: str) -> CratekitError:
        return refuse(
            "sync-removed-withdrawn-record-unusable",
            f"the record of the removed tracks kept since the service took them off, "
            f"{self.path.name}, could not be read ({what}), so which of them a person "
            f"never took off is unknown and nothing is offered",
            steps=("repair or restore the record before running sync removed",),
            scope=Scope.RUN,
            origin=_ORIGIN,
            detail={"problem": what, "path": str(self.path)},
        )

    def read(self) -> dict[str, Kept]:
        """Every entry by release id, or the refusal; an absent record holds none."""
        raw = record_file.read_json(self.path, self._unusable)
        return {} if raw is None else self._recognize(raw)

    def _recognize(self, raw: Any) -> dict[str, Kept]:
        if not isinstance(raw, Mapping):
            raise self._unusable(f"the document is a {type(raw).__name__}, not a record")
        version = raw.get("version")
        if isinstance(version, bool) or version != RECORD_VERSION:
            raise self._unusable(
                f"it says version {version!r} and this build reads {RECORD_VERSION}"
            )
        if raw.get("library_id") != self.cfg.library.volume_id:
            raise self._unusable(
                f"it was written for library {raw.get('library_id')!r} and this library "
                f"is {self.cfg.library.volume_id}"
            )
        entries = raw.get("releases")
        if not isinstance(entries, list):
            raise self._unusable("it has no list of releases")
        found: dict[str, Kept] = {}
        for number, entry in enumerate(entries, start=1):
            if not isinstance(entry, Mapping):
                raise self._unusable(f"entry {number} is not an object")
            release, reason, first = (entry.get(key) for key in ("release", "reason", "first"))
            playlists = entry.get("playlists")
            if not all(isinstance(value, str) and value for value in (release, reason, first)):
                raise self._unusable(f"entry {number} names no release, reason or time")
            if reason not in REASONS:
                raise self._unusable(f"entry {number} is kept for {reason!r}")
            if not isinstance(playlists, list) or not all(
                isinstance(one, str) and one for one in playlists
            ):
                raise self._unusable(f"entry {number} has no list of playlists")
            try:
                if datetime.fromisoformat(first).tzinfo is None:  # type: ignore[arg-type]
                    raise ValueError(first)
            except ValueError as exc:
                raise self._unusable(f"entry {number} has a time that is not an instant") from exc
            if release in found:
                raise self._unusable(f"entry {number} names {release} a second time")
            found[release] = Kept(  # type: ignore[index]
                release=release,  # type: ignore[arg-type]
                reason=reason,  # type: ignore[arg-type]
                playlists=tuple(playlists),
                first=first,  # type: ignore[arg-type]
            )
        return found

    def update(self, changes: Mapping[str, Kept | None]) -> dict[str, Kept]:
        """Apply ``changes`` under the lock, ``None`` dropping an entry; writes only on a change.

        An entry already held is kept as it stands, so the date a person was
        shown does not move.
        """
        try:
            with config.exclusive_lock(self.lock_path):
                return self._apply(changes)
        except config.ConfigLockUnavailable as exc:
            raise refuse(
                "sync-removed-withdrawn-record-unusable",
                f"the record of the removed tracks kept since the service took them off "
                f"could not be locked ({exc}), and writing it unlocked discards what a "
                f"second run records at the same time",
                steps=("make the library's state directory writable by this account",),
                scope=Scope.RUN,
                origin=_ORIGIN,
                detail={"lock": str(self.lock_path)},
            ) from exc

    def _apply(self, changes: Mapping[str, Kept | None]) -> dict[str, Kept]:
        entries = self.read()
        after = {key: value for key, value in entries.items() if changes.get(key, value) is not None}
        after.update(
            {key: value for key, value in changes.items() if value is not None and key not in after}
        )
        if after != entries:
            document = {
                "version": RECORD_VERSION,
                "library_id": self.cfg.library.volume_id,
                "releases": [after[key].to_json() for key in sorted(after)],
            }
            text = json.dumps(document, indent=2, sort_keys=True) + "\n"
            config.atomic_write_bytes(text.encode("utf-8"), self.path)
        return after


__all__ = ["NOT_OFFERED", "REASONS", "RECORD_VERSION", "UNTOLD", "UNUSABLE", "Kept", "WithdrawnRecord"]
