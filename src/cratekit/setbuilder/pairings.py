"""What was played around an anchor, merged across sets and ranked (U1087). PURE.

Each set is searched for the anchor; its first appearance is the anchor's
position, and the tracks up to :data:`SPAN` positions before and after it are
its neighbours. An anchor first or last in a set has only the neighbours that
exist. A set that never names the anchor is not one of its sets.

UNIDENTIFIED IS KEPT IN ITS PLACE AND NEVER MATCHED: it is shown under its set
at its distance, and is in no ranking and no playlist.

MERGED BY ARTIST AND TITLE, version aside and in either order, so one track
two sets list in two spellings of its version, or one source writes title
first, is one neighbour; the first version a set names is the one kept, and
an order a source decided replaces one it guessed (U1100).

THE ANCHOR IS FOUND IN EITHER ORDER (U1100), since set79 mostly writes
``title - artist``. RANKED by how many sets played it near the anchor, then by its
nearest position, then by name, so a tie is told the same way every run.

SPLIT, NEVER BOTH: a neighbour one position from the anchor in any set is
:data:`CLOSE`; one only ever two away is :data:`RELATED`, as are the other
tracks on the anchor's own release, unless already close.

Layer: modules.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from cratekit.modules.tools import setbuilder
from cratekit.setbuilder.tracklists import Played, PlayedSet

#: How many positions each side of the anchor are read.
SPAN = 2

#: The two playlists, by how near the anchor a track was played.
CLOSE = "close"
RELATED = "related"

#: A version in brackets at the end of a title, ``Body Stars (Extended Mix)``.
_VERSION = re.compile(r"\s*[\(\[]([^\(\)\[\]]*)[\)\]]\s*$")


def split_version(title: str) -> tuple[str, str]:
    """The title less a bracketed tail, and the tail, ``("", "")`` parts kept empty."""
    text = " ".join(str(title or "").split())
    found = _VERSION.search(text)
    if not found or not text[: found.start()].strip():
        return text, ""
    return text[: found.start()].strip(), found.group(1).strip()


def track_key(artist: str, title: str) -> str:
    """A track's key: artist and title folded, the version left out.

    The anchor's pairing record is filed under it, so it keeps its order.
    """
    return setbuilder.match_key(artist, split_version(title)[0])


def merge_key(artist: str, title: str) -> str:
    """The merge form: :func:`track_key` read either way round the same (U1100)."""
    base = split_version(title)[0]
    return min(setbuilder.match_key(artist, base), setbuilder.match_key(base, artist))


def _is_anchor_as(entry_artist: str, entry_title: str, artist: str, title: str) -> bool:
    if setbuilder.match_key("", split_version(entry_title)[0]) != setbuilder.match_key(
        "", split_version(title)[0]
    ):
        return False
    wanted = setbuilder.match_key(artist, "")
    held = setbuilder.match_key(entry_artist, "")
    return bool(wanted) and bool(held) and (wanted in held or held in wanted)


def is_anchor(entry: Played, artist: str, title: str) -> bool:
    """Whether an identified entry is the anchor, read either way round: its title, and the
    anchor's artist among its own."""
    if not entry.identified:
        return False
    return _is_anchor_as(entry.artist, entry.title, artist, title) or _is_anchor_as(
        entry.title, entry.artist, artist, title
    )


@dataclass(frozen=True, slots=True)
class Near:
    """One entry played near the anchor in one set, and how far, ``-2`` to ``2``."""

    entry: Played
    offset: int

    @property
    def distance(self) -> int:
        return abs(self.offset)


@dataclass(frozen=True, slots=True)
class Found:
    """One set that played the anchor: where, and what was around it."""

    played: PlayedSet
    #: The anchor's position, counted from one.
    position: int
    near: tuple[Near, ...]


def found_in(sets: Iterable[PlayedSet], artist: str, title: str) -> tuple[Found, ...]:
    """Each set naming the anchor, with its neighbours; the others are left out."""
    answers: list[Found] = []
    for one in sets:
        tracks = one.tracks
        at = next((n for n, entry in enumerate(tracks) if is_anchor(entry, artist, title)), None)
        if at is None:
            continue
        near = tuple(
            Near(tracks[at + offset], offset)
            for offset in (-SPAN, -1, 1, SPAN)
            if 0 <= at + offset < len(tracks)
            and not is_anchor(tracks[at + offset], artist, title)
        )
        answers.append(Found(one, at + 1, near))
    return tuple(answers)


@dataclass(frozen=True, slots=True)
class Neighbour:
    """One identified track played near the anchor, merged across every set."""

    artist: str
    title: str
    #: The version a tracklist named, the first one named; empty when none did.
    version: str
    key: str
    #: How many sets played it near the anchor.
    sets: int
    nearest: int
    #: Each place it was heard: source, set address, offset.
    heard: tuple[tuple[str, str, int], ...]
    #: No source decided which side is the artist, so the order is set79's usual guess.
    either_way: bool = False

    @property
    def display(self) -> str:
        return f"{self.artist} - {self.title}"

    @property
    def playlist(self) -> str:
        return CLOSE if self.nearest == 1 else RELATED

    @property
    def sources(self) -> tuple[str, ...]:
        return tuple(dict.fromkeys(source for source, _, _ in self.heard))


def ranked(found: Sequence[Found]) -> tuple[Neighbour, ...]:
    """Every identified neighbour once, most sets first, then nearest, then name."""
    held: dict[str, dict] = {}
    for one in found:
        counted: set[str] = set()
        for near in one.near:
            entry = near.entry
            if not entry.identified:
                continue
            key = merge_key(entry.artist, entry.title)
            base, version = split_version(entry.title)
            record = held.setdefault(key, {
                "artist": entry.artist, "title": base, "version": version,
                "sets": 0, "nearest": near.distance, "heard": [], "either_way": entry.either_way,
            })
            if record["either_way"] and not entry.either_way:
                # A source that decided the order speaks over one that guessed it.
                record.update(artist=entry.artist, title=base, either_way=False)
            record["version"] = record["version"] or version
            record["nearest"] = min(record["nearest"], near.distance)
            record["heard"].append((one.played.source, one.played.url, near.offset))
            if key not in counted:
                counted.add(key)
                record["sets"] += 1
    return tuple(sorted(
        (
            Neighbour(
                r["artist"], r["title"], r["version"], track_key(r["artist"], r["title"]),
                r["sets"], r["nearest"], tuple(r["heard"]), r["either_way"],
            )
            for r in held.values()
        ),
        key=lambda n: (-n.sets, n.nearest, n.key),
    ))


def split(neighbours: Sequence[Neighbour]) -> tuple[tuple[Neighbour, ...], tuple[Neighbour, ...]]:
    """The close neighbours and the related ones, in rank order, each in one only."""
    close = tuple(n for n in neighbours if n.playlist == CLOSE)
    related = tuple(n for n in neighbours if n.playlist == RELATED)
    return close, related


__all__ = [
    "CLOSE", "RELATED", "SPAN", "Found", "Near", "Neighbour", "found_in", "is_anchor", "ranked",
    "merge_key", "split", "split_version", "track_key",
]
