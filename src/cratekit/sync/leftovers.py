"""The tracks a marked sync playlist was settled without, and why (U1088).

A playlist the pass landed is marked even when some of its tracks will never
come, or wait on a question: a track the download REFUSED for good (lossy only,
not streamable, not found, any decline the policy made permanent) or one ASKED
about in the review queue (another version held, a close title). Each such
track is an entry here, one per playlist and track, so nothing left behind is
left unsaid. A track simply missing, with no refusal and no question, is no
entry: it still holds its playlist (:mod:`cratekit.sync.mark_cli`).

AN ENTRY LEAVES when its track lands or is found in the library by a later
mark, when its question is answered keep, or when its playlist is unmarked.
One whose question is answered for the other version since is handed to the
next pass's listing by :func:`to_download` (R-2577), so the pass downloads and
lands it and the mark after finds it.
``sync mark`` (and so ``organize --only marks``) writes it after its gate,
and ``sync unmark`` drops a playlist's entries.

ONE LOCKED DOCUMENT, ``sync_leftovers.json``, library scoped and never
restored, beside the mark record it follows.

AN UNREAD RECORD REFUSES, never reading as empty: a mark over it could not
write its own entries either, so it would mark a playlist over tracks nobody
named.

NO ENTRY'S REASON HOLDS A CREDENTIAL (R-3149). An older log may hold the
account's session identifier, in the address a refused stream asked for: it is
taken out as the log is read, and the next write leaves it out of the file.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

from cratekit.core import config, review
from cratekit.core.cause import CratekitError, Scope, refuse, without_credentials
from cratekit.sync import record_file

RECORD_VERSION = 1

_ORIGIN = ("sync.leftovers",)

#: The two ways a track is settled without being in the library.
REFUSED = "refused"
ASKED = "asked"
KINDS = (REFUSED, ASKED)

#: The declared state entries the log and its lock are kept in.
RECORD_KEY = "sync_leftovers"
LOCK_KEY = "sync_leftovers_lock"

#: Every field an entry carries as text, in the order the document spells them.
_TEXT = (
    "pass_name", "playlist_id", "playlist", "track_id", "artist", "title", "version",
    "kind", "reason", "why", "item_id", "at",
)
#: The text fields an entry may not leave empty.
_REQUIRED = ("pass_name", "playlist_id", "track_id", "kind", "reason", "why", "at")

#: The refusal's reason, so a caller can tell it from its own.
UNUSABLE = "sync-leftovers-unusable"


def path_of(cfg: config.Config) -> Path:
    """Where the log is kept for ``cfg``'s library."""
    return config.state_path(RECORD_KEY, cfg)


@dataclass(frozen=True)
class Leftover:
    """One track a marked playlist was settled without, and why."""

    pass_name: str
    playlist_id: str
    playlist: str
    track_id: str
    artist: str
    title: str
    version: str
    #: One of :data:`KINDS`.
    kind: str
    #: The reason in one word: the refusal's own (``lossy-refused``) or the question's (``version-differs``).
    reason: str
    #: The reason in one plain sentence.
    why: str
    #: The review item the question waits in, ``""`` for a refusal.
    item_id: str
    #: When the mark recorded it, an ISO 8601 instant.
    at: str
    #: The track as its playlist's report froze it, so a later mark can ask the library again.
    track: Mapping[str, Any] = field(default_factory=dict, compare=False)

    @property
    def key(self) -> tuple[str, str]:
        return (self.playlist_id, self.track_id)

    @property
    def said(self) -> str:
        """The track as a person reads it."""
        named = f"{self.artist} - {self.title}" if self.artist else self.title or self.track_id
        return named + (f" ({self.version})" if self.version else "")

    def to_json(self) -> dict[str, Any]:
        return {**{name: getattr(self, name) for name in _TEXT}, "track": dict(self.track)}


def _cleaned(entries: Mapping[tuple[str, str], Leftover]) -> dict[tuple[str, str], Leftover]:
    """The entries with no credential in a reason, every other word as it was (R-3149)."""
    return {
        key: replace(one, why=without_credentials(one.why)) for key, one in entries.items()
    }


def grouped(entries: Iterable[Leftover]) -> list[dict[str, Any]]:
    """The entries by playlist, each with its counts by kind, in a stable order."""
    by: dict[str, list[Leftover]] = {}
    for entry in sorted(entries, key=lambda one: (one.playlist.casefold(), one.playlist_id, one.said)):
        by.setdefault(entry.playlist_id, []).append(entry)
    return [
        {
            "id": playlist_id,
            "name": held[0].playlist,
            "pass": held[0].pass_name,
            "count": len(held),
            **{kind: sum(1 for one in held if one.kind == kind) for kind in KINDS},
            "tracks": [
                {
                    "id": one.track_id,
                    "track": one.said,
                    "kind": one.kind,
                    "reason": one.reason,
                    "why": one.why,
                    "item_id": one.item_id,
                    "pass": one.pass_name,
                    "at": one.at,
                }
                for one in held
            ],
        }
        for playlist_id, held in by.items()
    ]


def answers(cfg: config.Config, entries: Iterable[Leftover]) -> dict[str, review.Verdict]:
    """The person's answer each question among ``entries`` has had since, by item.

    A question nobody answered, or one only the product settled, is absent. No
    review queue kept yet answers none; one that cannot be read refuses.
    """
    asked = [one.item_id for one in entries if one.kind == ASKED]
    if not asked or not review.queue_path(cfg).exists():
        return {}
    with review.open_store(cfg) as store:
        found = [review.find(store, item_id) for item_id in asked]
    return {
        item.item_id: item.verdict
        for item in found
        if item is not None and item.verdict in review.PERSON_VERDICTS
    }


def to_download(cfg: config.Config) -> tuple[Leftover, ...]:
    """Every entry whose question a person answered for the other version since,
    in the log's order: the tracks a pass's listing joins to its own (R-2577).

    A refusal is never here (another source is not this pass's), nor a question
    answered keep or still open. A log that cannot be read refuses.
    """
    entries = LeftoversLog(cfg).read()
    said = answers(cfg, entries.values())
    return tuple(
        entries[key]
        for key in sorted(entries)
        if entries[key].kind == ASKED
        and said.get(entries[key].item_id) is review.Verdict.REJECTED
    )


class LeftoversLog:
    """The locked document of the tracks marked playlists were settled without."""

    def __init__(self, cfg: config.Config) -> None:
        self.cfg = cfg
        self.path: Path = path_of(cfg)
        self.lock_path: Path = config.state_path(LOCK_KEY, cfg)

    def _unusable(self, what: str) -> CratekitError:
        return refuse(
            UNUSABLE,
            f"the log of the tracks marked playlists were settled without, "
            f"{self.path.name}, could not be read ({what}), so a mark could not "
            f"name what it leaves behind and nothing was marked",
            steps=("repair or restore the log, or move it aside, then mark again",),
            scope=Scope.RUN,
            origin=_ORIGIN,
            detail={"problem": what, "path": str(self.path)},
        )

    def read(self) -> dict[tuple[str, str], Leftover]:
        """Every entry by playlist and track, or the refusal; an absent log holds none."""
        return _cleaned(self._stored())

    def _stored(self) -> dict[tuple[str, str], Leftover]:
        """The entries exactly as the file spells them."""
        raw = record_file.read_json(self.path, self._unusable)
        return {} if raw is None else self._recognize(raw)

    def _recognize(self, raw: Any) -> dict[tuple[str, str], Leftover]:
        if not isinstance(raw, Mapping):
            raise self._unusable(f"the document is a {type(raw).__name__}, not a log")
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
        entries = raw.get("tracks")
        if not isinstance(entries, list):
            raise self._unusable("it has no list of tracks")
        found: dict[tuple[str, str], Leftover] = {}
        for number, entry in enumerate(entries, start=1):
            if not isinstance(entry, Mapping):
                raise self._unusable(f"entry {number} is not an object")
            fields = {name: entry.get(name) for name in _TEXT}
            if not all(isinstance(value, str) for value in fields.values()):
                raise self._unusable(f"entry {number} has a field that is not text")
            if not all(fields[name] for name in _REQUIRED):
                raise self._unusable(f"entry {number} names no pass, playlist, track or reason")
            if fields["kind"] not in KINDS:
                raise self._unusable(f"entry {number} is of kind {fields['kind']!r}")
            if fields["kind"] == ASKED and not fields["item_id"]:
                raise self._unusable(f"entry {number} is a question that names no review item")
            track = entry.get("track")
            if not isinstance(track, Mapping):
                raise self._unusable(f"entry {number} carries no track")
            one = Leftover(**fields, track=dict(track))
            if one.key in found:
                raise self._unusable(
                    f"entry {number} names track {one.track_id} of {one.playlist_id} a second time"
                )
            found[one.key] = one
        return found

    def update(
        self, change: Callable[[dict[tuple[str, str], Leftover]], dict[tuple[str, str], Leftover]]
    ) -> dict[tuple[str, str], Leftover]:
        """Apply ``change`` to the entries under the lock; writes only when the file would
        change, a credential taken out of an older entry among the changes."""
        try:
            with config.exclusive_lock(self.lock_path):
                stored = self._stored()
                after = _cleaned(change(_cleaned(stored)))
                if after != stored:
                    self._write(after)
                return after
        except config.ConfigLockUnavailable as exc:
            raise refuse(
                UNUSABLE,
                f"the log of the tracks marked playlists were settled without could not "
                f"be locked ({exc}), and writing it unlocked discards what a second mark "
                f"records at the same time",
                steps=("make the library's state directory writable by this account",),
                scope=Scope.RUN,
                origin=_ORIGIN,
                detail={"lock": str(self.lock_path)},
            ) from exc

    def _write(self, entries: Mapping[tuple[str, str], Leftover]) -> None:
        document = {
            "version": RECORD_VERSION,
            "library_id": self.cfg.library.volume_id,
            "tracks": [entries[key].to_json() for key in sorted(entries)],
        }
        text = json.dumps(document, indent=2, sort_keys=True) + "\n"
        config.atomic_write_bytes(text.encode("utf-8"), self.path)

    def settle(
        self,
        marked: Mapping[str, Iterable[Leftover]],
        *,
        found: Iterable[str] = (),
        kept: Iterable[str] = (),
    ) -> dict[tuple[str, str], Leftover]:
        """A mark's write: each playlist in ``marked`` holds exactly its own entries now,
        and every entry whose track id is in ``found`` (the library holds it) or whose
        review item is in ``kept`` (answered keep) leaves."""
        gone, answered = frozenset(found), frozenset(kept)

        def change(entries: dict[tuple[str, str], Leftover]) -> dict[tuple[str, str], Leftover]:
            after = {
                key: one
                for key, one in entries.items()
                if one.playlist_id not in marked
                and one.track_id not in gone
                and not (one.item_id and one.item_id in answered)
            }
            for held in marked.values():
                after.update({one.key: one for one in held})
            return after

        return self.update(change)

    def drop_playlists(self, playlist_ids: Iterable[str]) -> dict[tuple[str, str], Leftover]:
        """``sync unmark``'s write: every entry of these playlists leaves."""
        dropped = frozenset(playlist_ids)
        return self.update(
            lambda entries: {
                key: one for key, one in entries.items() if one.playlist_id not in dropped
            }
        )


__all__ = [
    "ASKED", "KINDS", "LOCK_KEY", "Leftover", "LeftoversLog", "RECORD_KEY", "RECORD_VERSION",
    "REFUSED", "UNUSABLE", "answers", "grouped", "path_of", "to_download",
]
