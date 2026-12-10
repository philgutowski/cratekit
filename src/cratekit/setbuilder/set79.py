"""set79's tracklists, read from its pages (U1087, U1100).

set79 identifies the tracks in a recorded set by machine, so its tracklists
are automatic. Two kinds of page are read, both by a plain GET with no token,
no cookie and no login: the anchor track's own page, which lists every set
that played it, and each of those sets' pages with the tracklist in order.
set79's search is a POST behind a form token, so it is never asked; the track
page is found by its name instead, the address built as set79's own pages
build it, title first as set79 mostly writes it and artist first when that
answers 404, then both again without the title's version. Both answering 404 is set79 not listing the track
(:class:`NotListed`), never unreachable and never silently no sets.

THE LAYOUT IS NAMED IN ONE PLACE, the markers below, recorded from the live
site on 2026-12-10 (A263, sitting 125; the pages are the ``live_set79_*``
fixtures). A page without its marker is :class:`LayoutChanged`, never no sets:
a track page with no set row, a set page with no track row. A link inside a
script's text is never a set, since the parser reads a script as text. The set
page's JSON-LD playlist is not read: it leaves out the unknown rows, and the
rows keep them in place.

NAMES EITHER WAY ROUND: set79 mostly writes ``title - artist``, sometimes
``artist - title``. A row whose one side ends in a version, ``(... Remix)``,
is oriented by it; any other row is read title first and marked
``either_way``, so the anchor is found in either order and a neighbour is
tried both ways against the library (``from_sets.marked``).

Layer: modules.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from html.parser import HTMLParser
from urllib.parse import quote, urldefrag, urljoin

from cratekit.setbuilder import pairings, tracklists
from cratekit.setbuilder.tracklists import (
    Get,
    LayoutChanged,
    NotFound,
    NotListed,
    Played,
    PlayedSet,
)

SITE = "https://set79.com"

#: The track page's address, and the set rows it lists the anchor's sets in.
TRACK_PATH = "/track/"
SET_ROW = "set-row"
SET_ROW_LINK = "set-row-link"
SET_ROW_DJ = "set-row-dj"
SET_ROW_TITLE = "set-row-title"
SET_ROW_DATE = "set-row-date"
SET_PATH = "/tracklist/"

#: A set page's tracklist rows, each named in its label.
TRACK_ROW = "track-row"
TRACK_LABEL = re.compile(r"^Track \d+: (?P<name>.*) at \d{1,2}:\d{2}:\d{2}$")

#: How set79 names a row it could not identify, ``Unknown track`` or
#: ``Unknown track of <release> - <artist>``, compared folded.
UNKNOWN_ROW = "unknown track"

#: The versions set79 may leave off a name, so the anchor is also asked for without them.
_PLAIN_MIXES = frozenset({"original mix", "extended mix", "original", "extended"})

#: A version tail that says which side of a row is the title.
_VERSION_WORDS = re.compile(
    r"\b(remix|mix|mixed|edit|dub|version|rework|vip|bootleg|remaster(ed)?|instrumental)\b",
    re.IGNORECASE,
)


@dataclass
class Node:
    """One element: its tag, attributes, text and children, in document order."""

    tag: str
    attrs: dict[str, str]
    #: Child elements and text, interleaved in document order.
    parts: list[Node | str] = field(default_factory=list)

    @property
    def classes(self) -> frozenset[str]:
        return frozenset(self.attrs.get("class", "").split())

    def walk(self):
        yield self
        for part in self.parts:
            if isinstance(part, Node):
                yield from part.walk()

    def _text(self):
        for part in self.parts:
            if isinstance(part, Node):
                yield from part._text()
            else:
                yield part

    def words(self) -> str:
        """The element's text in document order, whitespace collapsed."""
        return " ".join("".join(self._text()).split())

    def find(self, marker: str) -> Node | None:
        return next((one for one in self.walk() if marker in one.classes), None)

    def every(self, marker: str, tag: str) -> list[Node]:
        return [one for one in self.walk() if one.tag == tag and marker in one.classes]


_VOID = frozenset({"br", "img", "meta", "link", "input", "hr", "source", "wbr", "area", "col"})


class _Builder(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = Node("document", {})
        self._open = [self.root]

    def handle_starttag(self, tag, attrs):
        node = Node(tag, {name: value or "" for name, value in attrs})
        self._open[-1].parts.append(node)
        if tag not in _VOID:
            self._open.append(node)

    def handle_endtag(self, tag):
        for depth in range(len(self._open) - 1, 0, -1):
            if self._open[depth].tag == tag:
                del self._open[depth:]
                return

    def handle_data(self, data):
        self._open[-1].parts.append(data)


def parse(text: str) -> Node:
    builder = _Builder()
    builder.feed(text)
    builder.close()
    return builder.root


def track_url(name: str) -> str:
    """A track page's address, the name encoded whole as set79's links encode it."""
    return f"{SITE}{TRACK_PATH}{quote(name, safe='')}"


def track_urls(artist: str, title: str) -> tuple[str, ...]:
    """The anchor's track page, title first as set79 mostly names it, then artist first.

    A title with an original or extended mix is asked for as written and then
    without it, since set79 drops ``(Original Mix)``; a remix keeps its name,
    so a remix is never read from the original's page.
    """
    base, version = pairings.split_version(title)
    plain = version.lower() in _PLAIN_MIXES
    titles = dict.fromkeys((title, base if plain else title))
    return tracklists.unique([
        track_url(name) for one in titles if one
        for name in (f"{one} - {artist}", f"{artist} - {one}")
    ])


@dataclass(frozen=True, slots=True)
class SetRow:
    """One set a track page lists: its address, and what the row says of it."""

    url: str
    dj: str
    title: str
    #: ``YYYY-MM-DD`` from the row's ``datetime``, empty when set79 has none.
    date: str


def _said(row: Node, marker: str) -> str:
    found = row.find(marker)
    return found.words() if found else ""


def set_rows(text: str, url: str) -> tuple[SetRow, ...]:
    """Every set a track page lists, in order, each once."""
    rows = parse(text).every(SET_ROW, "div")
    if not rows:
        raise LayoutChanged(f"set79's track page {url} has no {SET_ROW!r} row")
    held: dict[str, SetRow] = {}
    for row in rows:
        link = next(
            (one for one in row.walk() if one.tag == "a" and SET_ROW_LINK in one.classes
             and one.attrs.get("href", "").startswith(SET_PATH)),
            None,
        )
        if link is None:
            continue
        address = urldefrag(urljoin(SITE, link.attrs["href"]))[0]
        dated = row.find(SET_ROW_DATE)
        stamp = dated.attrs.get("datetime", "") if dated else ""
        held.setdefault(address, SetRow(
            address, _said(row, SET_ROW_DJ), _said(row, SET_ROW_TITLE),
            tracklists.date_of(stamp),
        ))
    if not held:
        raise LayoutChanged(f"set79's track page {url} has set rows with no {SET_PATH} link")
    return tuple(held.values())


def _versioned(side: str) -> bool:
    tail = pairings.split_version(side)[1]
    return bool(tail) and bool(_VERSION_WORDS.search(tail))


def named(name: str) -> Played:
    """One set79 row's name as an entry, its two sides put the right way round."""
    text = " ".join(str(name or "").split())
    if text.lower().startswith(UNKNOWN_ROW):
        return Played("", text, identified=False)
    entry = tracklists.played(text)
    if not entry.identified:
        return entry
    left, right = entry.artist, entry.title
    if _versioned(right) and not _versioned(left):
        return Played(left, right)
    if _versioned(left) and not _versioned(right):
        return Played(right, left)
    return Played(right, left, either_way=True)


def tracks(text: str, url: str) -> tuple[Played, ...]:
    """A set page's tracklist, every row in its place."""
    rows = parse(text).every(TRACK_ROW, "tr")
    if not rows:
        raise LayoutChanged(f"set79's set page {url} has no {TRACK_ROW!r} row")
    listed: list[Played] = []
    for row in rows:
        label = TRACK_LABEL.match(" ".join(row.attrs.get("aria-label", "").split()))
        if label is None:
            raise LayoutChanged(f"set79's set page {url} has a track row with no track label")
        listed.append(named(label["name"]))
    return tuple(listed)


def one_set(text: str, row: SetRow) -> PlayedSet:
    """One set page as a set, named and dated by the track page's row for it."""
    return PlayedSet(
        tracklists.SET79, row.dj, row.title, row.date or tracklists.date_of(row.title),
        row.url, tracks(text, row.url),
    )


def track_page(artist: str, title: str, get: Get) -> tuple[str, str]:
    """The anchor's track page and its address, or :class:`NotListed`."""
    urls = track_urls(artist, title)
    for url in urls:
        try:
            return get(url), url
        except NotFound:
            continue
    raise NotListed(f"set79 lists no track page for {artist} - {title} ({', '.join(urls)} "
                    f"answered HTTP 404)")


def read(artist: str, title: str, get: Get) -> tuple[PlayedSet, ...]:
    """Every set set79 lists as playing the anchor, each with its tracklist."""
    text, url = track_page(artist, title, get)
    return tuple(one_set(get(row.url), row) for row in set_rows(text, url))


__all__ = [
    "SITE", "SetRow", "named", "one_set", "parse", "read", "set_rows", "track_page",
    "track_url", "track_urls", "tracks",
]
