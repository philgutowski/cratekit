"""U1: the catalogue searcher, its network seam, and the two refusals it owes.

An unread source must not report nothing: an answer, an absence and a silence are told apart, and
only an absence declines. No socket opens; genres come from ``default_taxonomy()``."""

from __future__ import annotations

import ast
import json
import random
from pathlib import Path

import pytest

from cratekit.core import routing
from cratekit.core.cause import CratekitError
from cratekit.core.exit_codes import Remedy
from cratekit.core.taxonomy import default_taxonomy, load_taxonomy
from cratekit.tagging import catalogues, discogs, searchers, shops

TAXONOMY = default_taxonomy()

#: Every display name the template declares, which no catalogue module may hold (R19).
DISPLAYS = frozenset(
    {bucket.display for bucket in TAXONOMY.buckets}
    | {sub.display for bucket in TAXONOMY.buckets for sub in bucket.subs})

#: A source string the template declares an outright refusal for.
REFUSED = sorted(
    {needle for rule in TAXONOMY.suggest if rule.equals and rule.decline for needle in rule.equals})


def _source_genre_for(*, sub: bool) -> str:
    """A vendor genre string the taxonomy resolves, to a sub or to a bucket, as asked."""
    for bucket in TAXONOMY.buckets:
        entries = bucket.subs if sub else (bucket,)
        for entry in entries:
            answer = routing.suggest_tag(TAXONOMY, entry.display)
            if answer.declined or answer.tag != entry.display:
                continue
            if (answer.sub_id is not None) is sub:
                return entry.display
    raise AssertionError("the template declares no genre that resolves at this level")


def _source_genre_aliasing_to_the_fallback() -> str:
    """A vendor string aliased onto the fallback bucket, read off the alias table (AE5)."""
    fallback = TAXONOMY.fallback.bucket
    for key, (bucket_id, _sub_id) in TAXONOMY._tagging_alias.items():  # noqa: SLF001
        if bucket_id != fallback:
            continue
        answer = routing.suggest_tag(TAXONOMY, key)
        if not answer.declined and answer.tag and TAXONOMY.is_too_coarse_as_source(answer.tag):
            return key
    raise AssertionError("the template aliases nothing onto the fallback bucket")


BUCKET_GENRE = _source_genre_for(sub=False)
SUB_GENRE = _source_genre_for(sub=True)
FALLBACK_GENRE = _source_genre_aliasing_to_the_fallback()

ARTIST = "Bernard Badie"
TITLE = "Sunrise Mood"


class _Response:
    """The attributes this module reads off an HTTP response: ``text`` and ``content``."""

    def __init__(self, status_code: int, text: str = "", *, content: bytes = b"") -> None:
        self.status_code = status_code
        self.text = text
        self.content = content


# Synthetic pages in the shapes the parsers read; live captures are attended.
def _beatport_track(artist: str, title: str, genre: str, *, mix: str = "") -> dict:
    return {
        "track_name": title,
        "mix_name": mix,
        "artists": [{"artist_name": artist}],
        "genre": [{"genre_name": genre}] if genre else [],
    }


def _beatport_page(tracks: list[dict]) -> str:
    queries = [{"state": {"data": {"tracks": {"data": tracks}}}}]
    payload = {"props": {"pageProps": {"dehydratedState": {"queries": queries}}}}
    script = '<script id="__NEXT_DATA__" type="application/json">'
    return f"<html>{script}{json.dumps(payload)}</script></html>"


UNREACHABLE = searchers.Fetched(note="synthetic transport failure")
EMPTY_BEATPORT = _beatport_page([])

#: The only shop a walk can still name (U1072).
BEATPORT_WALK = (searchers.BEATPORT,)


class _Discogs:
    """A fake Discogs asker giving one fixed answer, so no token or socket is needed."""

    def __init__(self, answer: searchers.Answer) -> None:
        self.answer = answer

    def ask(self, artist, title, *, track=None):
        return searchers.SourceOutcome(searchers.DISCOGS, self.answer, note="synthetic")


DISCOGS_MISS = _Discogs(searchers.Answer.MISS)
DISCOGS_DOWN = _Discogs(searchers.Answer.UNREACHABLE)


def _routed(routes: dict[str, str | searchers.Fetched], seen: list[str] | None = None):
    """A fetch seam that answers by URL prefix and records what it was asked for."""

    def fetch(url: str) -> searchers.Fetched:
        if seen is not None:
            seen.append(url)
        for marker, answer in routes.items():
            if url.startswith(marker) or marker in url:
                fetched = isinstance(answer, searchers.Fetched)
                return answer if fetched else searchers.Fetched(text=answer)
        return searchers.Fetched(note=f"no route for {url}")
    return fetch


def _shop(*, beatport: str | searchers.Fetched = EMPTY_BEATPORT, seen: list[str] | None = None):
    """Beatport's search page, an empty result unless named."""
    return _routed({searchers.BEATPORT_SEARCH: beatport}, seen)


def _no_hit(hit, walk=BEATPORT_WALK) -> bool:
    """The decline every source earned by answering MISS: a hit with no genre (R-791)."""
    return (
        hit is not None and hit.genre is None and hit.source == "" and hit.unread == ()
        and len(hit.answers) == len(walk)
    )


def _searcher(fetch, *, naps: list[float] | None = None, pacing=None, walk=BEATPORT_WALK,
              discogs=None):
    """The searcher over ``walk``, Beatport alone unless named."""
    sleep = naps.append if naps is not None else lambda _seconds: None
    return searchers.catalogue_searcher(
        TAXONOMY, fetch=fetch, sleep=sleep, pacing=pacing, walk=walk, discogs=discogs)


def _hit(*, naps: list[float] | None = None, pacing=None, walk=BEATPORT_WALK, discogs=None,
         **pages):
    """The walk's hit for ARTIST and TITLE over :func:`_shop`'s page."""
    search = _searcher(_shop(**pages), naps=naps, pacing=pacing, walk=walk, discogs=discogs)
    return search(ARTIST, TITLE)


def _row(genre: str, *, artist: str = ARTIST, title: str = TITLE) -> str:
    """A Beatport page of one row for the track, carrying ``genre``."""
    return _beatport_page([_beatport_track(artist, title, genre)])


# A. The walk, and the order it takes
def test_a_beatport_match_carries_the_tag_the_source_name_and_the_raw_genre():
    """The hit names where it came from and the raw string, which R24's report spends."""
    hit = _hit(beatport=_row(BUCKET_GENRE))
    assert hit is not None
    assert hit.genre == BUCKET_GENRE
    assert hit.source == searchers.BEATPORT
    assert hit.source_genre == BUCKET_GENRE
    assert hit.art_url == "", "a row naming no release picture names no picture"


@pytest.mark.parametrize("retired", [searchers.TRAXSOURCE, searchers.BANDCAMP])
@pytest.mark.parametrize("before", [(), BEATPORT_WALK], ids=["alone", "after beatport"])
def test_a_walk_naming_a_retired_searcher_is_refused(retired, before):
    """U1072: the name stays in SOURCES for old records, but no walk may ask it."""
    with pytest.raises(ValueError, match=retired):
        searchers.catalogue_searcher(
            TAXONOMY, fetch=_shop(), sleep=lambda _s: None, walk=(*before, retired))


# B. The two refusals, and the decline that is not one
def test_a_source_that_answered_with_no_match_declines():
    """A catalogue answering without the track is absence, a decline, not failure."""
    hit = _hit()
    assert _no_hit(hit)
    assert [said.answer for said in hit.answers] == ["miss"]


def test_a_source_that_never_answered_raises_rather_than_declining():
    """A silence is not an absence: the refusal is typed and names the network."""
    with pytest.raises(CratekitError) as raised:
        _hit(beatport=UNREACHABLE)
    cause = raised.value.cause
    assert cause.reason == searchers.UNREACHABLE_REASON
    assert cause.remediation.remedy is Remedy.RETRY_LATER
    assert cause.detail["sources"] == [searchers.BEATPORT]


def test_one_source_that_answered_holds_back_the_refusal():
    """A catalogue did answer, so an ordinary bootleg is no failed job."""
    hit = _hit(beatport=UNREACHABLE, walk=searchers.WALK, discogs=DISCOGS_MISS)
    assert hit is not None and hit.genre is None and hit.source == ""
    assert hit.unread == (searchers.BEATPORT,)


def test_a_page_that_parsed_to_nothing_recognizable_raises_its_own_refusal():
    """AE6. A markup change is a permanent defect, not an outage."""
    with pytest.raises(CratekitError) as raised:
        _hit(beatport="<html>a page this parser has never seen</html>")
    cause = raised.value.cause
    assert cause.reason == searchers.PARSE_BREAK_REASON
    assert cause.reason != searchers.UNREACHABLE_REASON
    assert cause.remediation.remedy is Remedy.REPORT_DEFECT
    assert cause.detail["sources"] == [searchers.BEATPORT]
    assert searchers.BEATPORT in " ".join(cause.remediation.steps)


def test_a_beatport_page_with_no_rows_at_all_is_a_miss_rather_than_a_parse_break():
    """A search that found nothing must not be reported as a scraper that broke."""
    hit = _hit(walk=searchers.WALK)
    assert hit is not None and hit.genre is None
    assert [said.answer for said in hit.answers] == [searchers.NOT_ASKED, "miss"]


# C. Resolution through the shipped resolver
def test_a_source_genre_that_aliases_to_a_sub_resolves_to_the_subs_display():
    """``suggest_tag``, since a bare alias lookup's caller writes the parent's name."""
    hit = _hit(beatport=_row(SUB_GENRE))
    assert hit is not None
    answer = routing.suggest_tag(TAXONOMY, SUB_GENRE)
    assert answer.sub_id is not None
    assert hit.genre == SUB_GENRE
    assert hit.genre != TAXONOMY.bucket(answer.bucket_id).display


@pytest.mark.parametrize("word", [*REFUSED, FALLBACK_GENRE])
def test_a_genre_refused_outright_or_aliased_to_the_fallback_declines_naming_it(word: str):
    """A catch-all as a final tag is the blanket genre bug (AE5); the decline names both (AE1)."""
    hit = _hit(beatport=_row(word))
    assert hit is not None
    assert hit.genre is None
    assert hit.source == searchers.BEATPORT
    assert hit.source_genre == word


def test_the_resolver_fixtures_still_reach_the_tiers_they_name():
    assert routing.suggest_tag(TAXONOMY, "gqom").off_taxonomy is True
    declared = routing.suggest_tag(TAXONOMY, "melodic techno")
    assert declared.bucket_id is None and declared.tag and not declared.declined


@pytest.mark.parametrize(
    ("word", "written", "flagged"),
    [
        ("gqom", "gqom", True),
        ("melodic techno", routing.suggest_tag(TAXONOMY, "melodic techno").tag, False),
        (f"  {BUCKET_GENRE}\n", BUCKET_GENRE, None),
    ],
    ids=["unknown word", "declared tag with no bucket", "padded genre"])
def test_a_genre_resolves_to_what_is_written_and_flags_only_the_unknown(word, written, flagged):
    """R-650: the last tier's word reaches the file and says so; padding is trimmed."""
    hit = _hit(beatport=_row(word))
    assert hit is not None
    assert hit.genre == written
    if flagged is not None:
        assert hit.off_taxonomy is flagged


def test_an_unknown_source_genre_a_taxonomy_calls_too_coarse_is_a_plain_decline():
    """One file, one disposition: a decline outranks the flag, under a taxonomy a person makes."""
    template = (Path(__file__).parent / "taxonomies" / "second.toml").read_text(encoding="utf-8")
    coarse = 'too_coarse_as_source = ["", "Misc"'
    edited = template.replace(f"{coarse}]", f'{coarse}, "Bootleg"]')
    assert edited != template
    other = load_taxonomy(edited)
    answer = routing.suggest_tag(other, "Bootleg")
    assert (answer.off_taxonomy, answer.tag) == (True, "Bootleg")
    assert other.is_too_coarse_as_source("Bootleg")
    hit = searchers.catalogue_searcher(
        other, fetch=_shop(beatport=_row("Bootleg")), sleep=lambda _seconds: None,
        walk=BEATPORT_WALK)(ARTIST, TITLE)
    assert hit is not None
    assert hit.genre is None
    assert hit.off_taxonomy is False
    assert hit.source_genre == "Bootleg"


# D. Pacing and the rate limit
def test_the_pacer_sleeps_before_every_fetch_including_the_first():
    """A pacer waiting only BETWEEN touches opens every run with a burst."""
    naps: list[float] = []
    seen: list[str] = []
    search = _searcher(_shop(seen=seen), naps=naps)
    search(ARTIST, TITLE)
    search(ARTIST, TITLE)
    assert len(naps) == len(seen) == 2
    assert all(nap >= searchers.MIN_INTERVAL_S for nap in naps)


def test_jitter_is_drawn_from_the_injected_random_source():
    """Runs waiting one fixed interval stay in step, a shared limit's shared retry."""

    def schedule(seed: int) -> list[float]:
        naps: list[float] = []
        search = _searcher(
            _shop(), pacing=searchers.Pacer(entropy=random.Random(seed), sleep=naps.append))
        for _ in range(3):
            search(ARTIST, TITLE)
        return naps
    assert schedule(1) == schedule(1)
    assert schedule(1) != schedule(2)
    assert len(set(schedule(1))) > 1


def test_a_source_answering_429_twice_then_200_succeeds_and_the_backoff_grew():
    """A rate limit is a wait that grows, or the retry lands in the refusing window."""
    waits: list[float] = []
    replies = iter([_Response(429), _Response(429), _Response(200, "ok")])
    fetch = searchers.default_fetch(
        get=lambda url, headers, timeout: next(replies), sleep=waits.append)
    assert fetch(SEARCH).text == "ok"
    assert waits == [searchers.RATE_LIMIT_BASE_WAIT_S, searchers.RATE_LIMIT_BASE_WAIT_S * 2]


def test_a_source_that_spends_its_attempts_on_429_is_unreachable():
    """A spent rate limit is no miss, capped, with no sleep after the last refusal."""
    waits: list[float] = []
    calls: list[str] = []

    def get(url, headers, timeout):
        calls.append(url)
        return _Response(429)
    assert searchers.default_fetch(get=get, sleep=waits.append)(SEARCH).text is None
    assert len(calls) == searchers.RATE_LIMIT_ATTEMPTS
    assert len(waits) == searchers.RATE_LIMIT_ATTEMPTS - 1


SEARCH = "https://example.test/search"
COVER = "https://example.test/cover.jpg"


def _no_route(url, headers, timeout):
    raise OSError("no route to host")


@pytest.mark.parametrize(
    ("get", "named"),
    [(lambda url, headers, timeout: _Response(503), "503"), (_no_route, "no route to host")],
    ids=["503", "transport failure"])
def test_a_non_200_or_a_transport_failure_is_unreachable_rather_than_a_miss(get, named):
    """R22: a 503 or a raise read as "not carried" completes an outage clean."""
    page = searchers.default_fetch(get=get, sleep=lambda _s: None)(SEARCH)
    assert page.text is None
    assert named in page.note


def test_the_default_fetch_passes_its_timeout_to_the_http_getter():
    """A fetch with no timeout blocks for ever; the VALUE is asserted."""
    seen: dict[str, object] = {}

    def get(url, headers, timeout):
        seen["timeout"] = timeout
        seen["headers"] = headers
        return _Response(200, "ok")
    searchers.default_fetch(get=get, sleep=lambda _s: None)(SEARCH)
    assert seen["timeout"] == searchers.REQUEST_TIMEOUT_S
    assert seen["headers"] is searchers.HEADERS


# E. The seam, the binders, and the rule the module has to keep
def test_an_artist_and_title_that_need_escaping_reach_the_seam_as_a_quoted_url():
    """An unescaped ampersand truncates the query and reports another page as a miss."""
    seen: list[str] = []
    _searcher(_shop(seen=seen))("Fred & Ginger", "Trois / Quatre?")
    first = seen[0]
    assert first.startswith(searchers.BEATPORT_SEARCH)
    assert " " not in first
    assert "%26" in first and "%2F" in first and "%3F" in first


def test_the_injected_seam_and_the_binders_never_reach_the_http_getter(monkeypatch):
    """R18 and KTD11: an injected fetch displaces the real getter; binders touch no network."""

    def detonate(*args, **kwargs):
        raise AssertionError("the suite reached the network")
    monkeypatch.setattr(searchers, "_requests_get", detonate)
    assert _hit(beatport=_row(BUCKET_GENRE)) is not None
    assert callable(searchers.for_taxonomy(TAXONOMY))
    assert callable(searchers.for_images())


@pytest.mark.parametrize("module", [searchers, catalogues, discogs, shops])
def test_the_module_names_no_declared_genre_display(module):
    """R19 over the source: no vendor to folder map that works for one library only."""
    tree = ast.parse(Path(module.__file__).read_text(encoding="utf-8"))
    constants = [node for node in ast.walk(tree) if isinstance(node, ast.Constant)]
    literals = {node.value for node in constants if isinstance(node.value, str)}
    assert not literals & DISPLAYS


# F. U85: the picture rides the genre's row, and is fetched on the same terms
BEATPORT_ART = "https://geo-media.beatport.com/image_size/250x250/cover-one.jpg"
OTHER_ART = "https://geo-media.beatport.com/image_size/250x250/cover-two.jpg"


def _with_art(track: dict, uri: str) -> dict:
    return {**track, "release": {"release_image_uri": uri}}


def _beatport_only(tracks: list[dict]):
    return _shop(beatport=_beatport_page(tracks))


def _pictured(uri) -> object:
    """The hit over a Beatport page of the track's one row, carrying the picture ``uri``."""
    fetch = _beatport_only([_with_art(_beatport_track(ARTIST, TITLE, BUCKET_GENRE), uri)])
    return _searcher(fetch)(ARTIST, TITLE)


def test_a_beatport_hit_carries_its_release_picture_resized_to_the_source_edge():
    hit = _pictured(BEATPORT_ART)
    assert hit is not None
    assert hit.art_url == "https://geo-media.beatport.com/image_size/1400x1400/cover-one.jpg"


def test_the_picture_comes_off_the_same_row_as_the_genre_and_never_another():
    """Another row's cover is the wrong one; the losing third row is scanned last, so it shows."""
    genreless = _with_art(_beatport_track(ARTIST, TITLE, ""), OTHER_ART)
    winner = _with_art(_beatport_track(ARTIST, TITLE, BUCKET_GENRE), BEATPORT_ART)
    loser = _with_art(_beatport_track(ARTIST, f"{TITLE} Reprise Dub", SUB_GENRE), OTHER_ART)
    hit = _searcher(_beatport_only([genreless, winner, loser]))(ARTIST, TITLE)
    assert hit is not None
    assert hit.source_genre == BUCKET_GENRE
    assert hit.art_url.endswith("/image_size/1400x1400/cover-one.jpg")


def test_a_row_whose_artist_does_not_match_lends_neither_genre_nor_picture():
    stranger = _with_art(_beatport_track("Somebody Else", TITLE, BUCKET_GENRE), BEATPORT_ART)
    hit = _hit(beatport=_beatport_page([stranger]))
    assert _no_hit(hit)
    assert hit.art_url == ""


@pytest.mark.parametrize("uri", ["", "file:///etc/passwd", "javascript:alert(1)", 7])
def test_a_release_picture_that_is_not_a_web_address_is_no_picture(uri):
    hit = _pictured(uri)
    assert hit is not None and hit.genre == BUCKET_GENRE
    assert hit.art_url == ""


def test_the_image_fetch_is_paced_and_answers_the_bytes():
    naps: list[float] = []
    calls: list[str] = []

    def get(url, headers, timeout):
        calls.append(url)
        assert len(naps) == 1, "the pace wait must come before the request"
        return _Response(200, content=b"\xff\xd8picture")
    fetch_image = searchers.default_image_fetch(get=get, sleep=naps.append)
    assert fetch_image(COVER) == b"\xff\xd8picture"
    assert calls == [COVER]
    assert searchers.MIN_INTERVAL_S <= naps[0] <= searchers.MIN_INTERVAL_S * 1.5


@pytest.mark.parametrize(
    "get",
    [
        lambda url, headers, timeout: _Response(404, content=b"page"),
        lambda url, headers, timeout: _Response(500, content=b"page"),
        _no_route,
    ],
    ids=["404", "500", "transport failure"])
def test_an_image_that_cannot_be_had_is_none_rather_than_a_refusal(get):
    assert searchers.default_image_fetch(get=get, sleep=lambda _s: None)(COVER) is None


def test_an_image_fetch_that_meets_a_rate_limit_backs_off_like_a_search():
    waits: list[float] = []
    replies = iter([_Response(429), _Response(200, content=b"bytes")])
    pacer = searchers.Pacer(sleep=lambda _s: None)
    fetch_image = searchers.default_image_fetch(
        get=lambda url, headers, timeout: next(replies), sleep=waits.append, pacing=pacer)
    assert fetch_image(COVER) == b"bytes"
    assert waits == [searchers.RATE_LIMIT_BASE_WAIT_S]


# R-791. A bot challenge is its own answer, and no-hit needs every source's MISS. The pages are the
# two measured on 2026-10-01, reduced, served through the shipped ``default_fetch``.
CLOUDFLARE_INTERSTITIAL = (
    '<!DOCTYPE html><html lang="en-US"><head><title>Just a moment...</title>'
    '<meta http-equiv="refresh" content="390"></head><body>'
    "<script>window._cf_chl_opt={}</script>"
    '<script src="/cdn-cgi/challenge-platform/h/b/orchestrate/chl_page/v1"></script>'
    "</body></html>"
)
CLIENT_CHALLENGE = (
    "<!DOCTYPE html><html><head><title>Client Challenge</title></head>"
    '<body><div id="loading-error" hidden>A required part of this site '
    "couldn't load.</div><script src=\"/challenge.js\"></script></body></html>"
)


def _wire(*, title=TITLE, beatport=None, walk=searchers.WALK, discogs=DISCOGS_MISS):
    """The hit over the shipped fetch, Beatport answering an empty 200 unless named."""
    reply = beatport or _Response(200, EMPTY_BEATPORT)

    def get(url, headers, timeout):
        if url.startswith(searchers.BEATPORT_SEARCH):
            return reply
        raise OSError(f"no route for {url}")
    fetch = searchers.default_fetch(get=get, sleep=lambda _s: None)
    return _searcher(fetch, walk=walk, discogs=discogs)(ARTIST, title)


def _said(hit) -> list[tuple[str, str]]:
    return [(said.source, said.answer) for said in hit.answers]


_FORBIDDEN = _Response(403, CLOUDFLARE_INTERSTITIAL)
_RETITLED = CLOUDFLARE_INTERSTITIAL.replace("Just a moment...", "Verifying")
_CHALLENGED = _Response(200, CLIENT_CHALLENGE)


def test_a_client_challenge_page_is_blocked_rather_than_a_miss():
    """A 200 with no rows whose title is a bot check is no empty result."""
    hit = _wire(beatport=_CHALLENGED)
    assert hit.genre is None and hit.source == ""
    assert _said(hit) == [(searchers.DISCOGS, "miss"), (searchers.BEATPORT, "blocked")]
    assert hit.unread == (searchers.BEATPORT,)
    assert "Client Challenge" in hit.answers[1].note


@pytest.mark.parametrize(
    ("reply", "word"),
    [
        (_Response(403, CLOUDFLARE_INTERSTITIAL), "blocked"),
        (_Response(200, CLOUDFLARE_INTERSTITIAL), "blocked"),
        (_Response(429), "blocked"),
        (_Response(200, _RETITLED), "blocked"),
        (_Response(503), "unreachable"),
    ],
    ids=["403 interstitial", "title on a 200", "spent 429", "challenge script", "503 outage"])
def test_a_shops_refusal_is_blocked_and_its_outage_unreachable(reply, word):
    """Refused by status, challenge title or Cloudflare's script is BLOCKED; a fall, an outage."""
    hit = _wire(beatport=reply)
    assert _said(hit)[1] == (searchers.BEATPORT, word)
    assert hit.unread == (searchers.BEATPORT,)
    if reply.status_code == 403:
        assert "403" in hit.answers[1].note


def test_a_beatport_miss_beside_an_unasked_discogs_is_not_a_no_hit():
    """R-791's cost: a file no catalogue carries when one was never read."""
    hit = _wire(discogs=None)
    assert not _no_hit(hit, searchers.WALK)
    assert hit.genre is None
    assert hit.unread == (searchers.DISCOGS,)
    assert [answer for _source, answer in _said(hit)] == [searchers.NOT_ASKED, "miss"]


def test_misses_on_real_empty_listings_are_still_a_no_hit():
    hit = _wire()
    assert _no_hit(hit, searchers.WALK)
    assert [answer for _source, answer in _said(hit)] == ["miss", "miss"]


def test_a_match_records_the_sources_it_never_reached_as_not_asked():
    """Every record lists every answer, never an absent entry to guess at."""
    walk = (searchers.BEATPORT, searchers.DISCOGS)
    hit = _wire(beatport=_Response(200, _row(BUCKET_GENRE)), walk=walk)
    assert hit.genre == BUCKET_GENRE
    assert _said(hit) == [
        (searchers.BEATPORT, "matched"),
        (searchers.DISCOGS, searchers.NOT_ASKED),
    ]
    assert hit.answers[0].source_genre == BUCKET_GENRE
    assert hit.unread == ()


def _unreachable(**replies):
    """The cause of the refusal the walk raises over ``replies``, beside Discogs down."""
    with pytest.raises(CratekitError) as raised:
        _wire(discogs=DISCOGS_DOWN, **replies)
    return raised.value.cause


def test_beatport_answering_403_is_blocked_rather_than_an_outage():
    """U281: Beatport's 403 on every lookup from 2026-11-13 is a refusal, not an outage."""
    cause = _unreachable(beatport=_FORBIDDEN)
    assert cause.reason == searchers.UNREACHABLE_REASON
    assert cause.detail["answers"] == ["unreachable", "blocked"]
    assert cause.detail["notes"][1] == "the catalogue refused this client, HTTP 403"


def test_a_refusal_beside_an_outage_raises_unreachable_and_says_which_was_blocked():
    """With no MISS the file is refused, and a network check will not move a bot check."""
    cause = _unreachable(beatport=_CHALLENGED)
    assert cause.reason == searchers.UNREACHABLE_REASON
    assert cause.detail["answers"] == ["unreachable", "blocked"]
    assert "beatport refused this client" in " ".join(cause.remediation.steps)


def test_a_track_called_just_a_moment_in_a_real_listing_is_not_a_challenge():
    """The check reads the page TITLE, so a row carrying the phrase is a result."""
    title = "Just a moment..."
    hit = _wire(title=title, beatport=_Response(200, _row(BUCKET_GENRE, title=title)))
    assert hit.source == searchers.BEATPORT and hit.genre == BUCKET_GENRE


def test_the_interstitial_title_written_with_one_ellipsis_character_is_blocked():
    page = "<html><head><title>Just a moment\N{HORIZONTAL ELLIPSIS}</title></head></html>"
    hit = _wire(beatport=_Response(200, page))
    assert _said(hit)[1] == (searchers.BEATPORT, "blocked")


def test_a_match_after_an_unreachable_source_names_it_in_unread_too():
    """The record's two fields agree, though the match decides the disposition."""
    hit = _wire(beatport=_Response(200, _row(BUCKET_GENRE)), discogs=DISCOGS_DOWN)
    assert hit.source == searchers.BEATPORT
    assert hit.unread == (searchers.DISCOGS,)
