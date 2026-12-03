"""The scraped record shop, Beatport, asked by artist and title.

Each search is handed the fetch, the pacer and ``query``, the one escaping of
the question :mod:`cratekit.tagging.searchers` owns, and answers a
:class:`~cratekit.tagging.catalogues.SourceOutcome`. A page with no result to
read goes through :func:`~cratekit.tagging.catalogues.unread_outcome`, so a
refusal of this client is BLOCKED and an outage UNREACHABLE.

THE PICTURE RIDES THE GENRE'S ROW: both come off the one row that matched, or
a file wears another record's cover. Traxsource and Bandcamp, scraped here
before, are retired (U1072).

Layer: modules.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Any

from cratekit.tagging import titles
from cratekit.tagging.catalogues import (
    BEATPORT,
    Answer,
    Fetch,
    Pacer,
    SourceOutcome,
    _artist_parts,
    _identifies,
    _normalized,
    _words,
    unread_outcome,
)

BEATPORT_SEARCH = "https://www.beatport.com/search"

#: The escaped query a search sends, ``searchers._query``.
Query = Callable[[str, str], str]

_NEXT_DATA = re.compile(
    r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', re.DOTALL
)


def _beatport_tracks(page: str) -> list[dict[str, Any]] | None:
    """The track objects on a search page, or None when the shape is unknown.

    An empty list is a search that found nothing; None is a page this parser
    has never seen, since the payload is present with or without results.
    """
    found = _NEXT_DATA.search(page)
    if not found:
        return None
    try:
        payload = json.loads(found.group(1))
    except ValueError:
        return None
    queries = (
        payload.get("props", {})
        .get("pageProps", {})
        .get("dehydratedState", {})
        .get("queries", [])
    )
    for query in queries:
        data = query.get("state", {}).get("data", {})
        if "tracks" in data:
            return data["tracks"].get("data", [])
    return None


def _beatport_genre(track: dict[str, Any]) -> str:
    genres = track.get("genre") or []
    if not genres:
        return ""
    return genres[0].get("genre_name") or ""


_BEATPORT_IMAGE_SIZE = re.compile(r"image_size/\d+x\d+/")

#: The edge Beatport is asked to serve a cover at, large enough that the
#: re-encode to the CDJ size only ever shrinks.
BEATPORT_IMAGE_EDGE = 1400


def _web_url(value: object) -> str:
    """``value`` when it is an http or https URL, else empty: a payload field
    somebody else chose becomes a GET."""
    text = value.strip() if isinstance(value, str) else ""
    return text if text.startswith(("https://", "http://")) else ""


def _beatport_art(track: dict[str, Any]) -> str:
    """The row's release cover, resized, or empty when the row names none.

    ``release.release_image_uri`` is the field the source system read. Whether
    the payload this module parses still carries it is owed to an attended run.
    """
    release = track.get("release")
    uri = _web_url(release.get("release_image_uri") if isinstance(release, dict) else "")
    edge = BEATPORT_IMAGE_EDGE
    return _BEATPORT_IMAGE_SIZE.sub(f"image_size/{edge}x{edge}/", uri)


@dataclass(frozen=True, slots=True)
class _Pick:
    """The best scoring Beatport row's genre and picture, read off ONE row."""

    genre: str
    art_url: str = ""


def _beatport_best(tracks: Iterable[dict[str, Any]], artist: str, title: str) -> _Pick | None:
    """The genre and picture off the best scoring track, or None when nothing scores.

    A row with no genre is no candidate, or a title alone would turn an answer
    into a decline. The title is ranked past its ``KEY - BPM - `` head and read
    as the shared matcher reads it (R-1534, R-1631, R-1646): first the row's
    name with its mix in brackets, then the core title word for word, then
    :func:`titles.matches`. No tier reads a name inside the other's brackets,
    and an empty credit is no credit.
    """
    title_normalized = _normalized(title)
    if not _identifies(title_normalized):
        return None
    proper = titles.without_head(title_normalized)
    whole_title = _words(titles.own_core(proper)[0])
    searched_title = titles.read_file(title_normalized, artist)
    searched = _artist_parts(artist, r"[,&]")

    best_score = 0
    best: _Pick | None = None
    for track in tracks:
        genre = _beatport_genre(track)
        if not genre:
            continue
        name = _normalized(track.get("track_name", ""))
        if not _identifies(name):
            continue
        mix = _normalized(track.get("mix_name", ""))
        credited = [_normalized(entry.get("artist_name", "")) for entry in track.get("artists", [])]
        credited = [other for other in credited if other]

        artist_score = 0
        for part in searched:
            if any(part == other or part in other or other in part for other in credited):
                artist_score += 1
        if artist_score == 0:
            continue

        if _words(proper) == _words(f"{name} ({mix})"):
            title_score = 4
        elif whole_title == _words(name):
            title_score = 3
        elif titles.matches(searched_title, titles.read_beatport_row(name, mix)):
            title_score = 2
        else:
            continue

        # Title dominates: a shared artist over a different record is wrong,
        # a shared record with one credit missing is right.
        score = title_score * 10 + artist_score
        if score > best_score:
            best_score = score
            best = _Pick(genre, _beatport_art(track))
    return best


def _search_beatport(
    artist: str,
    title: str,
    *,
    fetch: Fetch,
    pacer: Pacer,
    query: Query,
    track: str | None = None,
    **_: Any,
) -> SourceOutcome:
    pacer.wait()
    page = fetch(f"{BEATPORT_SEARCH}?q={query(artist, title if track is None else track)}")
    # THE PAYLOAD IS READ FIRST, the refusal check only when there is none
    # (U281): a 200 challenge page has no payload and is BLOCKED, not a parser
    # defect (R-794), and a page with the payload is results whatever script
    # Cloudflare added to it.
    tracks = None if page.text is None else _beatport_tracks(page.text)
    if tracks is None:
        refused = unread_outcome(BEATPORT, page)
        if refused is not None:
            return refused
        return SourceOutcome(
            BEATPORT,
            Answer.PARSE_BREAK,
            note="the search page carries no readable track payload",
        )
    pick = _beatport_best(tracks, artist, title)
    if pick is None:
        return SourceOutcome(BEATPORT, Answer.MISS)
    return SourceOutcome(
        BEATPORT, Answer.MATCHED, source_genre=pick.genre, art_url=pick.art_url
    )
