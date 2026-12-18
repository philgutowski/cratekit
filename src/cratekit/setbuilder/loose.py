"""A neighbour the strict match refuses, picked loosely for a person to see at the gate (U1147). PURE.

``export set``'s row match names a track only when the search holds one exact
candidate, so a tracklist row with a featured artist (``none matches it
exactly``) or a title on more than one release (``several match it
exactly``) is left out. Here such a row is offered instead, decided by
Phillip's standing rule on 2026-12-18: matched loosely, WITH THE PICK SHOWN ON
THE GATE'S SCREEN, written only when a person answers that gate. The strict
match is unchanged and never lists a loose pick on its own.

A candidate is a loose match when all three hold:

- its title, less a featured artist and its version, folds to the row's;
- the row's first artist is among the candidate's artists;
- its version is the one the row names, or, when the row names none, the
  Extended Mix or else the original. A VIP, a rework or any remix the row did
  not name is never picked.

A title whose bracketed tail names another cut than its version field is never
picked. Among the loose matches the version asked for first wins, then, within
one version, a copy on a release that is no compilation, then the provider's order, so a rerun picks the
same. The other loose matches are kept as the pick's alternates and shown.

Layer: modules.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass

from cratekit.modules.tools import setbuilder
from cratekit.setbuilder import pairings

#: A featured artist in a title, ``Song (feat. Someone)``, never its version.
_FEATURING = re.compile(r"\s*[\(\[]\s*(?:feat\.?|ft\.?|featuring)\s[^\(\)\[\]]*[\)\]]", re.I)

#: Where one artist ends and the next begins in an artist field.
_ARTISTS = re.compile(r"\s*(?:,|&|\+|/|\bfeat\.?|\bft\.?|\bfeaturing\b|\bvs\.?|\bx\b|\band\b)\s*", re.I)

#: The versions read as the original recording when the row names none.
ORIGINAL = frozenset({"", "original", "original mix"})

#: The version asked for first when the row names none.
EXTENDED = "extended mix"

#: Words in a release's name that mark a compilation copy, taken last.
_COMPILATION = re.compile(
    r"\b(?:compilation|various artists|mixed by|selected|best of|sampler|essentials|"
    r"collection|anthems|presents)\b", re.I,
)

#: The reason a loose pick is offered, beside the strict match's.
OFFERED = "loose"


def _fold(text: str) -> str:
    return " ".join(str(text or "").lower().split())


def _cut(version: str) -> str:
    """A version folded without a trailing ``mix``, so ``(Extended)`` is the Extended Mix."""
    folded = _fold(version)
    return folded[: -len(" mix")] if folded.endswith(" mix") else folded


def accepted(track: object) -> Loose:
    """The track a person accepted in review for the loose search's spelling, as the pick."""
    option = Option(
        str(getattr(track, "ref", "")), str(getattr(track, "artist", "")),
        bare_title(str(getattr(track, "title", ""))), str(getattr(track, "version", "") or ""), "",
    )
    return Loose(option, (), by_review=True)


def bare_title(title: str) -> str:
    """A title less a featured artist and its bracketed version."""
    return pairings.split_version(_FEATURING.sub("", str(title or "")))[0]


def first_artist(artist: str) -> str:
    """The first of the artists an artist field names."""
    return next((one.strip() for one in _ARTISTS.split(str(artist or "")) if one.strip()), "")


def named_version(title: str, version: str) -> str:
    """The version a row names, a featured artist read as no version."""
    if version:
        return "" if _FEATURING.fullmatch(f"({version})") else version
    return pairings.split_version(_FEATURING.sub("", str(title or "")))[1]


@dataclass(frozen=True, slots=True)
class Option:
    """One provider track a loose pick chose between."""

    ref: str
    artist: str
    title: str
    version: str
    album: str

    @property
    def display(self) -> str:
        shown = f"{self.artist} - {self.title}"
        shown += f" ({self.version})" if self.version else ""
        return shown + (f", on {self.album}" if self.album else "")


@dataclass(frozen=True, slots=True)
class Loose:
    """The loose pick and the other loose matches, for the gate's screen."""

    pick: Option
    others: tuple[Option, ...]
    #: A person accepted this track in review for the loose spelling.
    by_review: bool = False

    @property
    def said(self) -> str:
        if self.by_review:
            return f"accepted in review as {self.pick.display}"
        if not self.others:
            return f"picked {self.pick.display}"
        return f"picked {self.pick.display}; also {'; '.join(o.display for o in self.others)}"


def _artist_among(wanted: str, held: str) -> bool:
    first = setbuilder.match_key(first_artist(wanted), "")
    names = {setbuilder.match_key(one, "") for one in _ARTISTS.split(str(held or "")) if one.strip()}
    return bool(first) and first in names


def _tier(asked: str, version: str) -> int | None:
    """How good a candidate's version is for the row, lower first, ``None`` never."""
    have = _fold(version)
    if asked:
        return 0 if have == _fold(asked) else None
    if have == EXTENDED:
        return 0
    return 1 if have in ORIGINAL else None


def pick(artist: str, title: str, version: str, candidates: Sequence[object]) -> Loose | None:
    """The loose pick among ``candidates`` (``intake.candidates.Candidate``), or ``None``.

    ``version`` is the one the tracklist named, empty for none.
    """
    asked = named_version(title, version)
    wanted = setbuilder.match_key("", bare_title(title))
    if not wanted:
        return None
    ranked: list[tuple[int, int, int, Option]] = []
    seen: set[str] = set()
    for position, one in enumerate(candidates):
        track = getattr(one, "track", None)
        ref = str(getattr(track, "ref", "") or "")
        if not ref or ref in seen:
            continue
        held_title = str(getattr(track, "title", "") or "")
        held_version = named_version(held_title, str(getattr(track, "version", "") or ""))
        # A tail in the title that is not the version said (``(VIP)`` beside an
        # Extended Mix) is another cut, never the one asked for.
        tail = named_version(held_title, "")
        if tail and _cut(tail) != _cut(held_version):
            continue
        if setbuilder.match_key("", bare_title(held_title)) != wanted:
            continue
        if not _artist_among(artist, str(getattr(track, "artist", "") or "")):
            continue
        tier = _tier(asked, held_version)
        if tier is None:
            continue
        album = str(getattr(one, "album", "") or "")
        seen.add(ref)
        option = Option(ref, str(getattr(track, "artist", "")), bare_title(held_title),
                        held_version, album)
        ranked.append((tier, 1 if _COMPILATION.search(album) else 0, position, option))
    if not ranked:
        return None
    ranked.sort(key=lambda entry: entry[:3])
    return Loose(ranked[0][3], tuple(entry[3] for entry in ranked[1:]))


__all__ = ["EXTENDED", "OFFERED", "ORIGINAL", "Loose", "Option", "accepted", "bare_title",
           "first_artist",
           "named_version", "pick"]
