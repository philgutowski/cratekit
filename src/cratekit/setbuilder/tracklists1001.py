"""1001tracklists' tracklists, read only from pages a person saved (U1147).

1001tracklists answers a plain fetch with a redirect stub and reads only to a
signed in browser, so NOTHING HERE FETCHES IT, decided by Phillip's standing
rule on 2026-12-18: at an attended sitting a person opens each tracklist page
in the browser and saves it, and ``crate setbuild --from-sets --saved-pages
PATH`` reads those files. :func:`reader` answers a source reader that never
calls the page getter it is handed.

A tracklist page is read by its schema.org markup: each track is an element
marked ``itemprop="tracks"`` whose ``meta itemprop="name"`` holds ``Artist -
Title``. A page without it is read by its ``span.trackValue`` text instead.
The set's title is the page's ``h1#pageTitle``, else its ``<title>`` less the
site's suffix; the DJ is what comes before `` @ ``, the date the first
``YYYY-MM-DD`` in the title; the address is the page's canonical link.

A FILE THAT CANNOT BE READ IS :class:`Unreachable`; a page with no track is
:class:`LayoutChanged`, the redirect stub a plain fetch is answered with
among them, and either names the file. Every mix of the anchor's release is
read, since the anchor is found in a set version aside (:mod:`.pairings`).

Layer: modules.
"""

from __future__ import annotations

from collections.abc import Sequence
from html.parser import HTMLParser
from pathlib import Path

from cratekit.setbuilder import tracklists
from cratekit.setbuilder.tracklists import Get, LayoutChanged, PlayedSet, Unreachable

#: The site's address, so a page saved without a canonical link is still placed.
SITE = "https://www.1001tracklists.com"

#: The file names read from a folder of saved pages.
SAVED_SUFFIXES = (".html", ".htm")

#: The site's suffix on a page's ``<title>``.
_TITLE_SUFFIXES = (" Tracklist", " | 1001Tracklists", " - 1001Tracklists")


class _Page(HTMLParser):
    """One saved page's tracks, title and address, in document order."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.marked: list[str] = []
        self.valued: list[str] = []
        self.heading = ""
        self.title = ""
        self.canonical = ""
        self._depth = 0
        #: The depth each open ``itemprop="tracks"`` element opened at.
        self._tracks: list[int] = []
        #: The depth each open ``itemscope`` element opened at, so a nested item's
        #: name (a ``byArtist``) is never read as the track's.
        self._scopes: list[int] = []
        self._named = False
        self._value: list[str] | None = None
        self._value_depth = 0
        self._in_heading = False
        self._in_title = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        held = {name: value or "" for name, value in attrs}
        if tag == "meta":
            # The track's own name: no item nested inside the track is open.
            own = bool(self._tracks) and not any(d > self._tracks[-1] for d in self._scopes)
            if own and not self._named and held.get("itemprop") == "name":
                self.marked.append(held.get("content", ""))
                self._named = True
            return
        if tag == "link":
            if "canonical" in held.get("rel", "").split():
                self.canonical = self.canonical or held.get("href", "")
            return
        if tag in ("br", "img", "input", "hr", "source", "wbr"):
            return
        self._depth += 1
        if "itemscope" in held:
            self._scopes.append(self._depth)
        if "tracks" in held.get("itemprop", "").split():
            self._tracks.append(self._depth)
            self._named = False
        if self._value is None and "trackValue" in held.get("class", "").split():
            self._value, self._value_depth = [], self._depth
        if tag == "h1" and held.get("id") == "pageTitle":
            self._in_heading = True
        if tag == "title":
            self._in_title = True

    def handle_endtag(self, tag: str) -> None:
        if tag in ("meta", "link", "br", "img", "input", "hr", "source", "wbr"):
            return
        if self._value is not None and self._depth == self._value_depth:
            self.valued.append(" ".join("".join(self._value).split()))
            self._value = None
        if self._scopes and self._depth == self._scopes[-1]:
            self._scopes.pop()
        if self._tracks and self._depth == self._tracks[-1]:
            self._tracks.pop()
            self._named = False
        if tag == "h1":
            self._in_heading = False
        if tag == "title":
            self._in_title = False
        self._depth = max(0, self._depth - 1)

    def handle_data(self, data: str) -> None:
        if self._value is not None:
            self._value.append(data)
        if self._in_heading:
            self.heading += data
        if self._in_title:
            self.title += data


def _set_title(page: _Page) -> str:
    title = " ".join((page.heading or page.title).split())
    for suffix in _TITLE_SUFFIXES:
        if title.endswith(suffix):
            title = title[: -len(suffix)].strip()
    return title


def read_page(text: str, name: str) -> PlayedSet:
    """One saved tracklist page as a set, or :class:`LayoutChanged` naming the file."""
    page = _Page()
    page.feed(text)
    page.close()
    lines = [line for line in (page.marked or page.valued) if line.strip()]
    if not lines:
        raise LayoutChanged(
            f"the saved page {name} holds no tracklist (no itemprop tracks and no "
            f"trackValue), as the page the site gives a reader that is not a signed in "
            f"browser; save it again from the browser once it shows the tracks"
        )
    title = _set_title(page) or name
    date = tracklists.date_of(title)
    dj = title.split(" @ ", 1)[0].strip() if " @ " in title else ""
    address = page.canonical if page.canonical.startswith(SITE) else f"saved page {name}"
    return PlayedSet(
        tracklists.ONE001, dj, title, date, address,
        tuple(tracklists.played(line) for line in lines),
    )


def saved_files(paths: Sequence[Path]) -> tuple[Path, ...]:
    """Each saved page a path names: the file, or a folder's pages in name order."""
    found: list[Path] = []
    for path in paths:
        if path.is_dir():
            found += sorted(
                one for one in path.iterdir()
                if one.is_file() and one.suffix.lower() in SAVED_SUFFIXES
            )
        else:
            found.append(path)
    return tuple(dict.fromkeys(found))


def read_saved(paths: Sequence[Path]) -> tuple[PlayedSet, ...]:
    """Every saved page's set, or the first file that could not be read or parsed, named."""
    files = saved_files(paths)
    if not files:
        raise Unreachable(
            "no saved page (.html) was found in "
            + ", ".join(path.name or str(path) for path in paths)
        )
    sets: list[PlayedSet] = []
    seen: set[str] = set()
    for path in files:
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            raise Unreachable(f"the saved page {path.name} could not be read ({exc})") from exc
        one = read_page(text, path.name)
        # A page saved twice (``Set.html``, ``Set (1).html``) is one set, by its address.
        if one.url.startswith(SITE + "/tracklist/") and one.url in seen:
            continue
        seen.add(one.url)
        sets.append(one)
    return tuple(sets)


def reader(paths: Sequence[Path]) -> tracklists.Reader:
    """A source reader over saved pages, which never calls the page getter it is handed."""
    held = tuple(paths)

    def read(artist: str, title: str, get: Get) -> tuple[PlayedSet, ...]:
        del artist, title, get  # the pages a person saved are the whole source
        return read_saved(held)

    return read


__all__ = ["SAVED_SUFFIXES", "SITE", "read_page", "read_saved", "reader", "saved_files"]
