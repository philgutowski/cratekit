"""MixesDB's tracklists, read through its MediaWiki interface (U1087).

MixesDB is a wiki people edit, so its tracklists are human identified. It is
read through the wiki's own interface rather than its pages: a full text
search for the anchor's artist and title, then each hit's wikitext, whose
``Tracklist`` section is an ordered list, one ``#`` line per track.

A mix page's title is ``YYYY-MM-DD - DJ @ Event``: the date and the DJ are
read from it. A tracklist line loses its time (``[012]``, ``[01:02:03]``), its
trailing label (``[Label - CAT01]``), and its wiki markup; ``?`` is unknown.

AN ANSWER WITHOUT THE SHAPE IS A LAYOUT CHANGE, never no sets: a search answer
with no result list, a page answer with no wikitext, hits none of which has a
``Tracklist`` heading (one without it, an artist's page, is passed over), or a
search that goes on past :data:`SEARCH_PAGES` pages.

Layer: modules.
"""

from __future__ import annotations

import json
import re
from typing import Any
from urllib.parse import urlencode

from cratekit.setbuilder import tracklists
from cratekit.setbuilder.tracklists import Get, LayoutChanged, PlayedSet

#: The wiki's interface and its pages.
API = "https://www.mixesdb.com/db/api.php"
PAGE = "https://www.mixesdb.com/db/index.php"

#: The most search hits read for one anchor.
SEARCH_LIMIT = 50

_HEADING = re.compile(r"^\s*(=+)\s*(.*?)\s*\1\s*$")
_TIME = re.compile(r"^\s*\[[0-9:?]+\]\s*")
_TRAILING_LABEL = re.compile(r"\s*\[[^\[\]]*\]\s*$")
_LINK = re.compile(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]")
_TAGS = re.compile(r"<[^>]+>|\{\{[^}]*\}\}|'{2,}")


#: The most result pages read, so a search answering for ever ends.
SEARCH_PAGES = 4


def search_url(artist: str, title: str, offset: int = 0) -> str:
    query = {
        "action": "query", "list": "search", "srsearch": f'"{artist}" "{title}"',
        "srwhat": "text", "srlimit": str(SEARCH_LIMIT), "format": "json",
    }
    if offset:
        query["sroffset"] = str(offset)
    return f"{API}?{urlencode(query)}"


def page_url(title: str) -> str:
    query = {
        "action": "parse", "page": title, "prop": "wikitext", "format": "json",
        "formatversion": "2",
    }
    return f"{API}?{urlencode(query)}"


def _json(text: str, what: str) -> Any:
    try:
        return json.loads(text)
    except ValueError as exc:
        raise LayoutChanged(f"MixesDB answered {what} with something that is not JSON") from exc


def hits(text: str) -> tuple[tuple[str, ...], int | None]:
    """The page titles a search answer names and the offset of its next page, if any."""
    answer = _json(text, "the search")
    query = answer.get("query") if isinstance(answer, dict) else None
    found = query.get("search") if isinstance(query, dict) else None
    if not isinstance(found, list):
        raise LayoutChanged("MixesDB's search answer carries no result list")
    more = answer.get("continue") if isinstance(answer, dict) else None
    offset = more.get("sroffset") if isinstance(more, dict) else None
    titles = tracklists.unique([str(hit.get("title") or "") for hit in found if isinstance(hit, dict)])
    return titles, int(offset) if isinstance(offset, int) else None


def searched(artist: str, title: str, get: Get) -> tuple[str, ...]:
    """Every hit, page after page, or :class:`LayoutChanged` past :data:`SEARCH_PAGES` pages."""
    titles: list[str] = []
    offset: int | None = 0
    for _ in range(SEARCH_PAGES):
        found, offset = hits(get(search_url(artist, title, offset or 0)))
        titles.extend(found)
        if offset is None:
            return tracklists.unique(titles)
    raise LayoutChanged(
        f"MixesDB's search for {artist} - {title} goes on past {SEARCH_PAGES * SEARCH_LIMIT} "
        f"hits, so the sets it lists cannot all be read"
    )


def wikitext(text: str, title: str) -> str:
    """A page answer's wikitext, or :class:`LayoutChanged`."""
    answer = _json(text, f"the page {title!r}")
    parsed = answer.get("parse") if isinstance(answer, dict) else None
    found = parsed.get("wikitext") if isinstance(parsed, dict) else None
    if isinstance(found, dict):
        found = found.get("*")
    if not isinstance(found, str):
        raise LayoutChanged(f"MixesDB's answer for the page {title!r} carries no wikitext")
    return found


def _clean(line: str) -> str:
    text = _LINK.sub(r"\1", line)
    text = _TAGS.sub("", text)
    text = _TIME.sub("", text.strip())
    previous = None
    while previous != text:
        previous, text = text, _TRAILING_LABEL.sub("", text)
    return text.strip()


def tracklist(text: str, title: str) -> tuple[tracklists.Played, ...] | None:
    """The ``Tracklist`` section's ordered list, or ``None`` for a page with no such section."""
    inside, seen, rows = False, False, []
    for line in text.splitlines():
        heading = _HEADING.match(line)
        if heading:
            inside = "tracklist" in heading.group(2).lower()
            seen = seen or inside
            continue
        # ``#:`` and ``#*`` lines are notes under a track, not tracks.
        if inside and line.startswith("#") and not line.startswith(("#:", "#*", "##")):
            rows.append(tracklists.played(_clean(line.lstrip("#"))))
    return tuple(rows) if seen else None


def described(title: str) -> tuple[str, str]:
    """The date and the DJ a mix page's title names, each empty when it does not."""
    date = tracklists.date_of(title)
    rest = title.split(" - ", 1)[1] if date and " - " in title else title
    return date, rest.split(" @ ", 1)[0].strip()


def read(artist: str, title: str, get: Get) -> tuple[PlayedSet, ...]:
    """Every mix whose page mentions the anchor, with its tracklist."""
    found: list[PlayedSet] = []
    pages = searched(artist, title, get)
    for page in pages:
        rows = tracklist(wikitext(get(page_url(page)), page), page)
        if rows is None:
            # An artist's or a label's page names the track too; it is no mix.
            continue
        date, dj = described(page)
        address = f"{PAGE}?{urlencode({'title': page})}"
        found.append(PlayedSet(tracklists.MIXESDB, dj, page, date, address, rows))
    if pages and not found:
        raise LayoutChanged(
            f"none of the {len(pages)} MixesDB page(s) naming the track has a Tracklist section"
        )
    return tuple(found)


__all__ = ["API", "PAGE", "SEARCH_PAGES", "described", "hits", "page_url", "read", "search_url",
           "searched", "tracklist", "wikitext"]
