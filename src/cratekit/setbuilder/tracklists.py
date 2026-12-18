"""What DJs played around a track, read from the tracklist sites (U1087).

Three sources and no other: set79, whose tracklists are identified by machine,
and MixesDB and 1001tracklists, whose tracklists people write. 1001tracklists
is never fetched, since it answers only a signed in browser: it is read from
pages a person saved at an attended sitting (U1147). Each source's reader lives in its
own module and answers :class:`PlayedSet` records, the DJ, the set's title and
date, its address and its tracks in order.

A SOURCE THAT FAILS IS NAMED, NEVER READ AS HOLDING NOTHING. A page that could
not be fetched is :class:`Unreachable`; a page that came back and no longer has
the shape its reader knows is :class:`LayoutChanged`; a source whose every
address for the anchor answered 404 is :class:`NotListed` (U1100), read and
holding no page for it, said as such. :func:`read_sources` asks
every source, and a failure of one is carried beside the other's sets in its
:class:`SourceRead`, so the report shows what was read and says what was not.

EVERY FETCH IS PACED AND CACHED. The fetch is ``tagging``'s own seam, its one
timeout and rate limit policy, paced by its :class:`Pacer` with the first
request included; a page fetched in the last :data:`CACHE_DAYS` days is read
from the declared state file ``setbuild_page_cache`` instead, so a second run
on the same anchor asks the sites nothing.

AN ENTRY A SOURCE LISTS AS UNKNOWN IS UNIDENTIFIED (:func:`played`): ``ID``,
``?`` or ``unknown`` on either side, or a line naming no artist, is kept in its
place, shown, and never matched. A line's two sides are split at a hyphen or
an en dash, and a trailing ``[Label]`` is not part of either (U1100).

Layer: modules.
"""

from __future__ import annotations

import json
import re
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from cratekit.core import config

#: The three sources, in the order they are asked and reported.
SET79 = "set79"
MIXESDB = "mixesdb"
ONE001 = "1001tracklists"
SOURCES = (SET79, MIXESDB, ONE001)

#: How each source's tracklists come to be, said beside every neighbour.
IDENTIFIED_BY = {
    SET79: "automatic identification", MIXESDB: "edited by people",
    ONE001: "edited by people, read from saved pages",
}

#: Each source as a person writes it.
NAMES = {SET79: "set79", MIXESDB: "MixesDB", ONE001: "1001tracklists"}

#: Why a source gave no sets, beside its sets being absent.
UNREACHABLE = "unreachable"
LAYOUT = "layout"
NOT_LISTED = "not listed"

#: The failures that leave a source's sets unread, as against not listed.
UNREAD = frozenset({UNREACHABLE, LAYOUT})

#: How long a fetched page is read from the cache rather than asked for again.
CACHE_DAYS = 7

#: The cache's own version, so a later shape refuses nothing and starts over.
CACHE_VERSION = 1

#: Words a tracklist writes for a track nobody identified, compared folded.
UNKNOWN_WORDS = frozenset({"id", "?", "??", "???", "unknown", "unknown artist", "unknown track"})

#: The separators between the two sides of a tracklist line, a hyphen or an en dash.
_DASH = re.compile(r" [-\u2013] ")

#: A record label in brackets at the end of a line, ``[Label - CAT01]``.
_LABEL = re.compile(r"\s*\[[^\[\]]*\]\s*$")


class Unreachable(Exception):
    """A source's page could not be fetched; the message names the address and why."""


class NotFound(Unreachable):
    """A page answered HTTP 404: there is no such page, which a reader may read as not listed."""


class LayoutChanged(Exception):
    """A source's page came back without the shape its reader knows; the message says which."""


class NotListed(Exception):
    """A source answered and lists no page for the anchor; the message names the addresses."""


@dataclass(frozen=True, slots=True)
class Played:
    """One tracklist entry: who and what, as listed, or unidentified."""

    artist: str
    #: The title as the tracklist spells it, a named version included.
    title: str
    identified: bool = True
    #: The source could not say which side is the artist, so the order is a guess.
    either_way: bool = False

    @property
    def display(self) -> str:
        return f"{self.artist} - {self.title}" if self.artist else self.title


@dataclass(frozen=True, slots=True)
class PlayedSet:
    """One set a source lists: who played it, where, and its tracks in order."""

    source: str
    dj: str
    title: str
    #: ``YYYY-MM-DD`` when the source gives one, else empty.
    date: str
    url: str
    tracks: tuple[Played, ...]


@dataclass(frozen=True, slots=True)
class SourceRead:
    """One source's answer: its sets, or why it has none to give."""

    source: str
    sets: tuple[PlayedSet, ...] = ()
    #: ``""`` when read, else :data:`UNREACHABLE`, :data:`LAYOUT` or :data:`NOT_LISTED`.
    failure: str = ""
    why: str = ""

    def said(self) -> dict[str, Any]:
        return {
            "source": self.source,
            "identified_by": IDENTIFIED_BY.get(self.source, ""),
            "sets": len(self.sets),
            "failure": self.failure,
            "why": self.why,
        }


def _folded(text: str) -> str:
    return " ".join(str(text or "").lower().split())


def played(line: str) -> Played:
    """One tracklist line as an entry, unidentified when either side is unknown."""
    text = " ".join(str(line or "").split())
    sides = _DASH.split(_LABEL.sub("", text), maxsplit=1)
    artist, title = (sides[0].strip(), sides[1].strip()) if len(sides) == 2 else ("", "")
    if not artist or not title:
        return Played("", text, identified=False)
    if _folded(artist) in UNKNOWN_WORDS or _folded(title) in UNKNOWN_WORDS:
        return Played(artist, title, identified=False)
    return Played(artist, title)


#: One page's text for an address, or :class:`Unreachable`.
Get = Callable[[str], str]

#: A source's reader: the anchor's artist and title, and the page getter.
Reader = Callable[[str, str, Get], tuple[PlayedSet, ...]]


def read_sources(
    artist: str, title: str, get: Get, readers: Mapping[str, Reader]
) -> tuple[SourceRead, ...]:
    """Every source asked about the anchor, each answer or failure kept apart."""
    answers: list[SourceRead] = []
    for source, reader in readers.items():
        try:
            answers.append(SourceRead(source, tuple(reader(artist, title, get))))
        except Unreachable as exc:
            answers.append(SourceRead(source, failure=UNREACHABLE, why=str(exc)))
        except LayoutChanged as exc:
            answers.append(SourceRead(source, failure=LAYOUT, why=str(exc)))
        except NotListed as exc:
            answers.append(SourceRead(source, failure=NOT_LISTED, why=str(exc)))
    return tuple(answers)


class PageCache:
    """Pages fetched lately, by address, in the declared state file.

    An unreadable cache is read as empty and rewritten, since it only saves
    fetches; it never answers for a page older than :data:`CACHE_DAYS`.
    """

    def __init__(self, path: Path, *, now: Callable[[], float] = time.time) -> None:
        self._path = path
        self._now = now
        self._pages: dict[str, dict[str, Any]] | None = None

    def _load(self) -> dict[str, dict[str, Any]]:
        if self._pages is None:
            try:
                raw = json.loads(self._path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                raw = {}
            pages = raw.get("pages") if isinstance(raw, dict) else None
            ok = isinstance(raw, dict) and raw.get("version") == CACHE_VERSION
            self._pages = {
                str(url): dict(entry)
                for url, entry in (pages.items() if ok and isinstance(pages, dict) else ())
                if isinstance(entry, dict) and isinstance(entry.get("text"), str)
                and isinstance(entry.get("at"), (int, float))
            }
        return self._pages

    def get(self, url: str) -> str | None:
        entry = self._load().get(url)
        if entry is None or self._now() - float(entry["at"]) > CACHE_DAYS * 86400:
            return None
        return str(entry["text"])

    def put(self, url: str, text: str) -> None:
        pages = self._load()
        pages[url] = {"at": self._now(), "text": text}
        payload = json.dumps({"version": CACHE_VERSION, "pages": pages}, sort_keys=True)
        config.atomic_write_bytes(payload.encode("utf-8"), self._path)


def cached_get(fetch: Callable[[str], Any], wait: Callable[[], Any], cache: PageCache) -> Get:
    """A getter reading the cache first, then one paced fetch, cached when it answered.

    ``fetch`` is ``tagging.searchers.default_fetch``'s shape and ``wait`` a
    pacer's, called before every request that leaves the machine.
    """

    def get(url: str) -> str:
        held = cache.get(url)
        if held is not None:
            return held
        wait()
        answer = fetch(url)
        if answer.text is None:
            if getattr(answer, "status", None) == 404:
                raise NotFound(f"{url} did not answer ({answer.note or 'HTTP 404'})")
            raise Unreachable(f"{url} did not answer ({answer.note or 'no answer'})")
        cache.put(url, answer.text)
        return answer.text

    return get


def date_of(text: str) -> str:
    """The first ``YYYY-MM-DD`` in ``text``, or empty."""
    found = re.search(r"\b(\d{4}-\d{2}-\d{2})\b", str(text or ""))
    return found.group(1) if found else ""


def unique(urls: Sequence[str]) -> tuple[str, ...]:
    """Addresses in first-seen order, each once."""
    return tuple(dict.fromkeys(url for url in urls if url))


__all__ = [
    "CACHE_DAYS", "IDENTIFIED_BY", "LAYOUT", "MIXESDB", "NAMES", "NOT_LISTED", "ONE001", "SET79",
    "SOURCES",
    "UNKNOWN_WORDS", "UNREACHABLE", "UNREAD", "Get", "LayoutChanged", "NotFound", "NotListed",
    "PageCache", "Played", "PlayedSet", "Reader",
    "SourceRead", "Unreachable", "cached_get", "date_of", "played", "read_sources", "unique",
]
