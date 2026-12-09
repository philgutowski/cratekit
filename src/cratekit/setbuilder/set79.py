"""set79's tracklists, read from its pages (U1087).

set79 identifies the tracks in a recorded set by machine, so its tracklists
are automatic. Three pages are read: the search for the anchor, the anchor
track's own page, which lists every set that played it, and each of those
sets' pages with the tracklist in order.

THE LAYOUT IS NAMED IN ONE PLACE, the markers below, each a class a page's
element carries. They were written in the cloud from the site's described
shape and not from pages recorded live, so the attended run that records the
pages corrects them here (U1087's record). A page without its marker is
:class:`LayoutChanged`, never no sets: a search page with no results block, a
track page with no sets block, a set page with no tracklist.

Layer: modules.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from html.parser import HTMLParser
from urllib.parse import urlencode, urljoin

from cratekit.setbuilder import tracklists
from cratekit.setbuilder.tracklists import Get, LayoutChanged, PlayedSet

SITE = "https://set79.com"

#: Each page's marker class, and the address shape its links carry.
SEARCH_RESULTS = "search-results"
TRACK_SETS = "track-sets"
TRACKLIST = "tracklist"
SET_DJ = "set-dj"
TRACK_PATH = "/track/"
SET_PATH = "/set/"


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


def _block(page: Node, marker: str, what: str, url: str) -> Node:
    found = page.find(marker)
    if found is None:
        raise LayoutChanged(f"set79's {what} {url} has no {marker!r} block")
    return found


def _links(block: Node, path: str) -> list[tuple[str, str]]:
    return [
        (urljoin(SITE, one.attrs["href"]), one.words())
        for one in block.walk()
        if one.tag == "a" and one.attrs.get("href", "").startswith(path)
    ]


def search_url(artist: str, title: str) -> str:
    return f"{SITE}/search?{urlencode({'q': f'{artist} {title}'})}"


def track_pages(text: str, url: str, matches) -> tuple[str, ...]:
    """The anchor's track pages a search page links, by what each link says."""
    block = _block(parse(text), SEARCH_RESULTS, "search page", url)
    return tracklists.unique(
        [link for link, said in _links(block, TRACK_PATH) if matches(tracklists.played(said))]
    )


def set_pages(text: str, url: str) -> tuple[str, ...]:
    """Every set a track page lists."""
    block = _block(parse(text), TRACK_SETS, "track page", url)
    return tracklists.unique([link for link, _ in _links(block, SET_PATH)])


def one_set(text: str, url: str) -> PlayedSet:
    """One set page as a set, its tracklist in order."""
    page = parse(text)
    listed = _block(page, TRACKLIST, "set page", url)
    rows = tuple(tracklists.played(one.words()) for one in listed.walk() if one.tag == "li")
    heading = next((one.words() for one in page.walk() if one.tag == "h1"), "")
    dj = page.find(SET_DJ)
    stamp = next((one.attrs.get("datetime", "") for one in page.walk() if one.tag == "time"), "")
    return PlayedSet(
        tracklists.SET79, dj.words() if dj else "", heading,
        tracklists.date_of(stamp) or tracklists.date_of(heading), url, rows,
    )


def read(artist: str, title: str, get: Get, *, matches) -> tuple[PlayedSet, ...]:
    """Every set set79 lists as playing the anchor, each with its tracklist."""
    searched = search_url(artist, title)
    found: list[str] = []
    for track in track_pages(get(searched), searched, matches):
        found.extend(set_pages(get(track), track))
    return tuple(one_set(get(url), url) for url in tracklists.unique(found))


__all__ = ["SITE", "one_set", "parse", "read", "search_url", "set_pages", "track_pages"]
