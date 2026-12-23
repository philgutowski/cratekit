"""U244: a track Beatport misses gets its genre from the Discogs API, with a person's own token.

Absence is never an answer (no token, rejection, refusal, outage, reshape); a wrong release is
worse than a miss; the token goes only in the Authorization header; a style becomes a tag only
through the resolver. Offline, with a fixture token.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from types import MappingProxyType

import pytest

from cratekit import __version__
from cratekit.core import routing, secrets, tags
from cratekit.core.cause import CratekitError, Scope
from cratekit.core.exit_codes import Remedy
from cratekit.core.taxonomy import default_taxonomy
from cratekit.tagging import cli as tag_cli
from cratekit.tagging import published, searchers, tag
from cratekit.tagging.discogs import _discogs_name, _remaining
from tests._containers import synth_container
from tests.test_catalogue_searcher import (
    ARTIST,
    BUCKET_GENRE,
    FALLBACK_GENRE,
    TITLE,
    _beatport_page,
    _beatport_track,
)

TAXONOMY = default_taxonomy()


@pytest.fixture(scope="module")
def silence(tmp_path_factory) -> Path:
    return synth_container(tmp_path_factory.mktemp("silence"), ".flac")


#: A fixture word standing in for a personal token. Never a real one.
SENT = "fixture0discogs0value"

#: The styles the brief requires the default template to file in a folder.
BRIEF_STYLES = (
    "Nu-Disco", "Disco", "Deep House", "House", "Tech House", "Afro House", "Italo-Disco", "Boogie",
    "Funk", "Electro", "Balearic", "Downtempo", "Leftfield", "Acid House", "Minimal", "Techno",
    "Progressive House", "Garage House", "UK Garage", "Soulful House",
)


# Recorded answers, in the shapes Discogs' database search and release read serve


def results(*numbers: int, kind: str = "release") -> str:
    return json.dumps(
        {
            "pagination": {"page": 1, "pages": 1, "items": len(numbers)},
            "results": [
                {"id": number, "type": kind, "title": f"{ARTIST} - {TITLE}"} for number in numbers
            ],
        })


def release(
    number: int, *, artist: str = ARTIST, title: str = "An EP", tracks: list[dict] | None = None,
    styles: tuple[str, ...] = ("Nu-Disco",), genres: tuple[str, ...] = ("Electronic",),
) -> str:
    if tracks is None:
        tracks = [
            {"position": "A1", "type_": "track", "title": "Opener"},
            {"position": "A2", "type_": "track", "title": TITLE},
        ]
    return json.dumps({
        "id": number, "title": title, "artists": [{"name": artist}], "tracklist": tracks,
        "styles": list(styles), "genres": list(genres),
    })


EMPTY_BEATPORT = searchers.Fetched(text=_beatport_page([]), status=200)


def routed(
        *, search: searchers.Fetched | str,
        releases: dict[int, searchers.Fetched | str] | None = None,
        beatport: searchers.Fetched | str = EMPTY_BEATPORT, seen: list[str] | None = None):
    """A fetch answering Beatport and Discogs by URL, a release by its exact URL."""
    by_release = {f"{searchers.DISCOGS_RELEASE}{n}": page for n, page in (releases or {}).items()}

    def fetch(url: str) -> searchers.Fetched:
        if seen is not None:
            seen.append(url)
        if url.startswith(searchers.BEATPORT_SEARCH):
            answer = beatport
        elif url.startswith(searchers.DISCOGS_SEARCH):
            answer = search
        elif url in by_release:
            answer = by_release[url]
        else:
            return searchers.Fetched(note=f"no route for {url}")
        if isinstance(answer, searchers.Fetched):
            return answer
        return searchers.Fetched(text=answer, status=200)
    return fetch


def asker(fetch, *, token: str | None = SENT, naps: list[float] | None = None):
    return searchers.discogs_asker(
        token=token, fetch=fetch, sleep=(naps.append if naps is not None else lambda _s: None))


def searcher(fetch, *, token: str | None = SENT, naps: list[float] | None = None, discogs=None):
    sleep = naps.append if naps is not None else (lambda _s: None)
    return searchers.catalogue_searcher(
        TAXONOMY, fetch=fetch, sleep=sleep,
        discogs=discogs if discogs is not None else asker(fetch, token=token, naps=naps))


def said(hit) -> list[tuple[str, str]]:
    return [(one.source, one.answer) for one in hit.answers]


def discogs_answer(hit):
    (one,) = [entry for entry in hit.answers if entry.source == searchers.DISCOGS]
    return one


def _releases(*pages, seen: list[str] | None = None):
    """A fetch whose Discogs search names releases 1, 2 and so on, read as ``pages``."""
    numbers = range(1, len(pages) + 1)
    return routed(search=results(*numbers), releases=dict(zip(numbers, pages)), seen=seen)


def _track(title: str, *, artist: str | None = None, kind: str = "track", **more) -> dict:
    row = {"position": "1", "type_": kind, "title": title, **more}
    if artist is not None:
        row["artists"] = [{"name": artist}]
    return row


GONE = searchers.Fetched(note="HTTP 404", status=404)
BAD_GATEWAY = searchers.Fetched(note="HTTP 502", status=502)
DOWN = searchers.Fetched(note="HTTP 503", status=503)


# A. The walk: Discogs first since U282, Beatport when it gives no genre


def test_the_default_walk_is_discogs_then_beatport_and_names_no_scraped_shop():
    assert searchers.WALK == (searchers.DISCOGS, searchers.BEATPORT)
    # The retired shops stay in SOURCES so an old record still counts them (U1072).
    assert {searchers.TRAXSOURCE, searchers.BANDCAMP} < set(searchers.SOURCES)


@pytest.mark.parametrize("retired", ["TRAXSOURCE", "BANDCAMP"])
def test_a_walk_naming_a_retired_shop_is_refused(retired):
    with pytest.raises(ValueError):
        searchers.catalogue_searcher(
            TAXONOMY, walk=(searchers.BEATPORT, getattr(searchers, retired)))


def test_the_default_walk_asks_discogs_then_beatport_and_nothing_else():
    seen: list[str] = []
    fetch = routed(search=results(), seen=seen)
    searcher(fetch)(ARTIST, TITLE)
    assert [url.split("?")[0] for url in seen] == [
        searchers.DISCOGS_SEARCH, searchers.BEATPORT_SEARCH
    ]


def test_no_retired_shop_search_url_remains_in_the_source():
    """Bandcamp purchases still name bandcamp.com; only a search address is retired."""
    src = Path(__file__).resolve().parents[1] / "src" / "cratekit"
    named = [
        f"{path.relative_to(src)}: {needle}"
        for path in sorted(src.rglob("*.py"))
        for needle in ("traxsource.com", "bandcamp.com/search")
        if needle in path.read_text(encoding="utf-8")
    ]
    assert named == []


def test_a_discogs_match_never_asks_beatport():
    seen: list[str] = []
    beatport = _beatport_page([_beatport_track(ARTIST, TITLE, BUCKET_GENRE)])
    fetch = routed(search=results(1), releases={1: release(1)}, beatport=beatport, seen=seen)
    hit = searcher(fetch)(ARTIST, TITLE)
    assert hit.source == searchers.DISCOGS
    assert said(hit) == [(searchers.DISCOGS, "matched"), (searchers.BEATPORT, searchers.NOT_ASKED)]
    assert not any(url.startswith(searchers.BEATPORT_SEARCH) for url in seen)


def test_a_matched_release_whose_first_style_resolves_is_written():
    fetch = routed(search=results(7), releases={7: release(7, styles=("Nu-Disco", "Disco"))})
    hit = searcher(fetch)(ARTIST, TITLE)
    expected = routing.suggest_tag(TAXONOMY, "Nu-Disco", source=searchers.DISCOGS).tag
    assert expected and TAXONOMY.named_folder(expected) is not None
    assert hit.genre == expected
    assert (hit.source, hit.source_genre) == (searchers.DISCOGS, "Nu-Disco")
    assert hit.off_taxonomy is False
    assert said(hit) == [(searchers.DISCOGS, "matched"), (searchers.BEATPORT, searchers.NOT_ASKED)]
    note = discogs_answer(hit).note
    assert "release 7" in note and "Nu-Disco, Disco" in note and "Electronic" in note
    assert hit.unread == ()


def test_a_first_style_that_resolves_only_to_the_fallback_gives_way_to_the_second():
    suggestion = routing.suggest_tag(TAXONOMY, FALLBACK_GENRE, source=searchers.DISCOGS)
    assert suggestion.bucket_id == TAXONOMY.fallback.bucket, "the fixture word lands on the fallback"
    fetch = routed(
        search=results(3), releases={3: release(3, styles=(FALLBACK_GENRE, "Deep House"))})
    hit = searcher(fetch)(ARTIST, TITLE)
    assert hit.source_genre == "Deep House"
    assert hit.genre == routing.suggest_tag(TAXONOMY, "Deep House", source=searchers.DISCOGS).tag
    assert FALLBACK_GENRE in discogs_answer(hit).note, "every style read rides the record"


def test_no_style_that_names_a_folder_is_a_decline_naming_the_first_style():
    words = ("Hauntological Hymnals", FALLBACK_GENRE)
    for word in words:
        assert searchers.choose_word(TAXONOMY, [word], source=searchers.DISCOGS, named_only=True) is None
    fetch = routed(search=results(4), releases={4: release(4, styles=words)})
    hit = searcher(fetch)(ARTIST, TITLE)
    assert hit.genre is None
    assert (hit.source, hit.source_genre) == (searchers.DISCOGS, words[0])
    assert hit.off_taxonomy is False, "a pass through word is never written for Discogs"


def test_a_matched_release_with_no_style_declines_with_nothing_to_map():
    fetch = routed(search=results(5), releases={5: release(5, styles=())})
    hit = searcher(fetch)(ARTIST, TITLE)
    assert hit.genre is None and hit.source == searchers.DISCOGS and hit.source_genre == ""
    assert "styles none" in discogs_answer(hit).note


def test_an_empty_result_set_is_a_miss_and_two_misses_are_no_hit():
    hit = searcher(routed(search=results()))(ARTIST, TITLE)
    assert said(hit) == [(searchers.DISCOGS, "miss"), (searchers.BEATPORT, "miss")]
    assert hit.genre is None and hit.source == "" and hit.unread == ()


BRACKETED = "(Not Just) Knee Deep (Part 1)"


@pytest.mark.parametrize(
    ("artist", "title", "pages", "answer"),
    [
        (ARTIST, TITLE, [release(1, title="Another", tracks=[_track("Different Song")])], "miss"),
        (ARTIST, TITLE, [release(1, artist="Somebody Else Entirely")], "miss"),
        (
            ARTIST,
            TITLE,
            [
                release(
                    1, artist="Various",
                    tracks=[_track("Not This", artist="Nobody"), _track(TITLE, artist=ARTIST)])
            ],
            "matched",
        ),
        (ARTIST, TITLE, [release(1, tracks=[_track(TITLE, artist="Nobody")])], "miss"),
        (ARTIST, TITLE, [release(1, title=TITLE, tracks=[{"position": "A", "title": "Dub"}])], "matched"),
        (ARTIST, TITLE, [release(1, tracks=[_track(TITLE, kind="heading")])], "miss"),
        (
            ARTIST,
            TITLE,
            [release(1, tracks=[_track("Suite", kind="index", sub_tracks=[_track(TITLE)])])],
            "matched",
        ),
        (ARTIST, TITLE, [release(1, tracks=[_track("(Skit)")])], "miss"),
        ("Funkadelic", BRACKETED, [release(1, artist="Funkadelic", tracks=[_track("(Not Just) Knee Deep")])], "matched"),
        ("The Orb", "Higher", [release(1, artist="Various", tracks=[_track("Higher", artist="Prodigy, The")])], "miss"),
        ("Moodymann", TITLE, [release(1, artist="Moodymann (2)")], "matched"),
        (ARTIST, TITLE, [json.dumps({"id": 1, "styles": ["Disco"]})], "parse-break"),
        (ARTIST, TITLE, [BAD_GATEWAY, release(2, artist="Somebody Else Entirely")], "unreachable"),
        (ARTIST, TITLE, [BAD_GATEWAY, release(2)], "matched"),
        (ARTIST, TITLE, [GONE, release(2)], "matched"),
        (ARTIST, TITLE, [GONE], "miss"),
        (ARTIST, TITLE, [release(1, styles=()), DOWN], "unreachable"),
    ],
    ids=[
        "title differs", "artist differs", "compilation credit", "compilation other credit",
        "single's own title", "heading row", "index row's track", "skit row",
        "title of brackets", "article filed last", "disambiguation numeral",
        "no tracklist", "unread beside misses", "unread then a match", "gone then a match",
        "only gone", "styleless beside unread",
    ])
def test_a_release_is_taken_only_when_a_track_and_its_artist_match(artist, title, pages, answer):
    """A release needs a matching track and artist; unread is no miss, gone is passed (R4)."""
    hit = searcher(_releases(*pages))(artist, title)
    assert discogs_answer(hit).answer == answer
    if answer == "miss":
        assert hit.genre is None
    if answer == "unreachable":
        assert hit.unread == (searchers.DISCOGS,)


def test_the_search_asks_by_artist_and_the_title_without_its_mix():
    seen: list[str] = []
    searcher(routed(search=results(), seen=seen))(ARTIST, f"{TITLE} (Extended Mix)")
    (asked,) = [url for url in seen if url.startswith(searchers.DISCOGS_SEARCH)]
    assert "type=release" in asked
    assert "artist=Bernard+Badie" in asked
    assert "track=Sunrise+Mood&" in asked or asked.endswith("track=Sunrise+Mood")


def test_only_the_first_releases_are_read_and_by_their_own_number():
    seen: list[str] = []
    numbers = (21, 22, 23, 24, 25)
    misses = {n: release(n, artist="Somebody Else Entirely") for n in numbers}
    searcher(routed(search=results(*numbers), releases=misses, seen=seen))(ARTIST, TITLE)
    read = [url for url in seen if url.startswith(searchers.DISCOGS_RELEASE)]
    assert read == [f"{searchers.DISCOGS_RELEASE}{n}" for n in numbers[: searchers.DISCOGS_RELEASES_READ]]


def test_a_result_that_names_a_master_or_no_number_is_not_read():
    seen: list[str] = []
    payload = json.dumps(
        {"results": [{"id": "77", "type": "release"}, {"id": 78, "type": "master"}, {"id": 79}]})
    fetch = routed(search=payload, releases={79: release(79)}, seen=seen)
    hit = searcher(fetch)(ARTIST, TITLE)
    assert [url for url in seen if url.startswith(searchers.DISCOGS_RELEASE)] == [
        f"{searchers.DISCOGS_RELEASE}79"
    ]
    assert discogs_answer(hit).answer == "matched"


def test_a_walk_names_known_sources_once():
    with pytest.raises(ValueError):
        searchers.catalogue_searcher(TAXONOMY, walk=(searchers.BEATPORT, "juno"))
    with pytest.raises(ValueError):
        searchers.catalogue_searcher(TAXONOMY, walk=(searchers.BEATPORT, searchers.BEATPORT))


# B. What is not an answer: no token, a rejection, refusals, outages, reshapes


def test_no_token_is_not_asked_with_how_to_record_one_and_never_no_hit():
    seen: list[str] = []
    hit = searcher(routed(search=results(1), seen=seen), token=None)(ARTIST, TITLE)
    entry = discogs_answer(hit)
    assert entry.answer == searchers.NOT_ASKED
    assert entry.note == searchers.DISCOGS_NO_TOKEN
    assert "crate login discogs-token --from-file" in entry.note
    assert hit.unread == (searchers.DISCOGS,)
    assert not any(url.startswith(searchers.DISCOGS_API) for url in seen)


def test_a_searcher_built_with_no_asker_has_no_token_and_reads_no_keychain(monkeypatch):
    def detonate(*_a, **_k):
        raise AssertionError("a direct caller reached the keychain")
    monkeypatch.setattr(secrets, "exists", detonate)
    monkeypatch.setattr(secrets, "get", detonate)
    hit = searchers.catalogue_searcher(
        TAXONOMY, fetch=routed(search=results()), sleep=lambda _s: None)(ARTIST, TITLE)
    assert discogs_answer(hit).note == searchers.DISCOGS_NO_TOKEN


def test_a_file_swept_without_a_token_is_sources_unread_not_no_hit(tmp_path, silence):
    path = tmp_path / "a.flac"
    path.write_bytes(Path(silence).read_bytes())
    assert tags.write_tags(path, {"artist": ARTIST, "title": TITLE})
    result = tag.tag_one(path, searcher=searcher(routed(search=results()), token=None))
    assert result.skipped == tag.SOURCES_UNREAD
    assert result.skipped != tag.NO_HIT
    assert tags.read_genre_from_file(path) is None


def test_the_general_catalogue_is_still_asked_beside_an_unasked_discogs(tmp_path, silence):
    """Beatport answered, so the catalogue is asked; Discogs unasked leaves the file askable."""
    path = tmp_path / "b.flac"
    path.write_bytes(Path(silence).read_bytes())
    assert tags.write_tags(path, {"artist": ARTIST, "title": TITLE, "isrc": "GBAYE0000001"})
    asked: list[object] = []

    def lookup(isrc):
        asked.append(isrc)
        return published.Published(published.SOURCE, "miss")
    result = tag.tag_one(
        path, searcher=searcher(routed(search=results()), token=None),
        published=published.second_opinion(TAXONOMY, lookup=lookup))
    assert asked, "the general catalogue was asked"
    assert result.skipped == tag.SOURCES_UNREAD


def test_a_rejected_token_is_a_run_refusal_typed_as_a_rejection():
    fetch = routed(search=searchers.Fetched(note="HTTP 401", status=401))
    with pytest.raises(CratekitError) as raised:
        searcher(fetch)(ARTIST, TITLE)
    cause = raised.value.cause
    assert cause.reason == "credential-missing"
    assert cause.remediation.remedy is Remedy.REAUTHENTICATE
    assert cause.scope is Scope.RUN
    assert isinstance(raised.value.__cause__, secrets.CredentialRejected)
    assert "crate login discogs-token" in " ".join(cause.remediation.steps)
    assert SENT not in cause.message and SENT not in json.dumps(cause.detail)


def test_a_401_on_a_release_read_is_the_same_rejection():
    fetch = routed(search=results(1), releases={1: searchers.Fetched(note="HTTP 401", status=401)})
    with pytest.raises(CratekitError) as raised:
        searcher(fetch)(ARTIST, TITLE)
    assert isinstance(raised.value.__cause__, secrets.CredentialRejected)


def test_a_token_that_is_not_one_printable_word_is_refused_and_never_sent():
    seen: list[str] = []
    with pytest.raises(CratekitError) as raised:
        searcher(routed(search=results(), seen=seen), token="two words")(ARTIST, TITLE)
    assert isinstance(raised.value.__cause__, secrets.CredentialRejected)
    assert "two words" not in raised.value.cause.message
    assert not any(url.startswith(searchers.DISCOGS_API) for url in seen)


@pytest.mark.parametrize(
    ("page", "answer"),
    [
        (searchers.Fetched(note="HTTP 403", status=403), "blocked"),
        (searchers.Fetched(text="<html><title>Just a moment...</title></html>", status=200), "blocked"),
        (DOWN, "unreachable"),
        (searchers.Fetched(note="transport failure: timed out"), "unreachable"),
        (searchers.Fetched(text="<html>captive portal</html>", status=200), "unreachable"),
        (GONE, "unreachable"),
        (json.dumps({"pagination": {}}), "parse-break"),
        (json.dumps([1, 2, 3]), "parse-break"),
        (json.dumps({"results": [{"title": "no number here"}]}), "parse-break"),
    ])
def test_a_search_nobody_can_read_a_result_off_is_unread_and_never_a_miss(page, answer):
    """Blocked, unreachable and parse break each by their own cause, never a miss."""
    hit = searcher(routed(search=page))(ARTIST, TITLE)
    assert discogs_answer(hit).answer == answer
    assert hit.unread == (searchers.DISCOGS,)


def test_a_block_on_a_release_read_ends_the_walk_over_releases():
    seen: list[str] = []
    hit = searcher(_releases(searchers.Fetched(note="HTTP 403", status=403), release(2), seen=seen))(
        ARTIST, TITLE)
    assert discogs_answer(hit).answer == "blocked"
    assert f"{searchers.DISCOGS_RELEASE}2" not in seen


def test_beatport_unreachable_and_discogs_unasked_refuse_as_an_outage_naming_the_token():
    fetch = routed(search=results(), beatport=searchers.Fetched(note="HTTP 503", status=503))
    with pytest.raises(CratekitError) as raised:
        searcher(fetch, token=None)(ARTIST, TITLE)
    cause = raised.value.cause
    assert cause.reason == searchers.UNREACHABLE_REASON
    assert any(searchers.DISCOGS_NO_TOKEN in step for step in cause.remediation.steps)


def test_beatport_unreachable_and_a_discogs_parse_break_refuse_as_a_defect():
    fetch = routed(
        search=json.dumps({"pagination": {}}),
        beatport=searchers.Fetched(note="HTTP 503", status=503))
    with pytest.raises(CratekitError) as raised:
        searcher(fetch)(ARTIST, TITLE)
    assert raised.value.cause.reason == searchers.PARSE_BREAK_REASON
    assert raised.value.cause.detail["sources"] == [searchers.DISCOGS]


def test_a_walk_that_asked_nothing_is_a_decline_naming_what_it_passed_over():
    hit = searchers.catalogue_searcher(
        TAXONOMY, walk=(searchers.DISCOGS,), sleep=lambda _s: None)(ARTIST, TITLE)
    assert hit.genre is None and hit.unread == (searchers.DISCOGS,)


# C. The rate limit: one pacer, the remaining count, the ladder, the memory


class Reply:
    """What the shipped fetch reads off a response: a status, a body, headers."""

    def __init__(self, status: int, text: str = "", headers: dict | None = None) -> None:
        self.status_code = status
        self.text = text
        self.headers = headers or {}


def first_release(search: Reply, read: Reply | None = None) -> dict:
    """Replies by URL: the search, then release 1 read as ``read`` (its page by default)."""
    read = read or Reply(200, release(1))
    return {searchers.DISCOGS_SEARCH: search, f"{searchers.DISCOGS_RELEASE}1": read}


def over_the_wire(replies: dict, *, sent: list | None = None, naps: list[float] | None = None):
    """The shipped asker over the shipped fetch; ``replies`` by URL prefix, ``sent`` recorded."""
    queues = {key: list(value) if isinstance(value, list) else value for key, value in replies.items()}
    naps = naps if naps is not None else []

    def get(url, headers, timeout):
        if sent is not None:
            sent.append((url, dict(headers)))
        for prefix in sorted(queues, key=len, reverse=True):
            if url == prefix or (prefix.endswith("search") and url.startswith(prefix)):
                answer = queues[prefix]
                return answer.pop(0) if isinstance(answer, list) else answer
        raise OSError(f"no route for {url}")
    fetch = searchers.default_fetch(get=get, sleep=naps.append, headers=searchers.discogs_headers(SENT))
    return searchers.discogs_asker(token=SENT, fetch=fetch, sleep=naps.append)


def test_a_429_then_an_answer_within_the_ladder_is_read():
    naps: list[float] = []
    discogs = over_the_wire(first_release([Reply(429), Reply(200, results(1))]), naps=naps)
    said_ = discogs.ask(ARTIST, TITLE)
    assert said_.answer is searchers.Answer.MATCHED
    assert searchers.RATE_LIMIT_BASE_WAIT_S in naps


def test_a_429_on_every_attempt_is_blocked_and_remembered_for_the_run():
    sent: list = []
    naps: list[float] = []
    discogs = over_the_wire({searchers.DISCOGS_SEARCH: Reply(429)}, sent=sent, naps=naps)
    first = discogs.ask(ARTIST, TITLE)
    assert first.answer is searchers.Answer.BLOCKED
    assert len(sent) == searchers.RATE_LIMIT_ATTEMPTS
    ladder = naps.count(searchers.RATE_LIMIT_BASE_WAIT_S) + naps.count(2 * searchers.RATE_LIMIT_BASE_WAIT_S)
    second = discogs.ask("Another Artist", "Another Title")
    assert second.answer is searchers.Answer.BLOCKED
    assert "earlier in this run" in second.note
    assert len(sent) == searchers.RATE_LIMIT_ATTEMPTS, "nothing more was sent"
    assert (
        naps.count(searchers.RATE_LIMIT_BASE_WAIT_S) + naps.count(2 * searchers.RATE_LIMIT_BASE_WAIT_S)
        == ladder
    ), "no file after the first sleeps the ladder again"


def test_a_low_remaining_count_slows_the_next_request_and_a_high_one_does_not():
    naps: list[float] = []
    low = {searchers.DISCOGS_REMAINING_HEADER.upper(): str(searchers.DISCOGS_REMAINING_FLOOR)}
    high = Reply(200, release(1), {"X-Discogs-Ratelimit-Remaining": "50"})
    discogs = over_the_wire(first_release(Reply(200, results(1), low), high), naps=naps)
    discogs.ask(ARTIST, TITLE)
    assert naps.count(searchers.DISCOGS_SLOWDOWN_S) == 1, naps
    discogs.ask(ARTIST, TITLE)
    assert naps.count(searchers.DISCOGS_SLOWDOWN_S) == 2, "the low count is read again"


def test_one_floor_above_does_not_slow_down():
    naps: list[float] = []
    count = {"X-Discogs-Ratelimit-Remaining": str(searchers.DISCOGS_REMAINING_FLOOR + 1)}
    replies = first_release(Reply(200, results(1), count), Reply(200, release(1), count))
    discogs = over_the_wire(replies, naps=naps)
    discogs.ask(ARTIST, TITLE)
    discogs.ask(ARTIST, TITLE)
    assert searchers.DISCOGS_SLOWDOWN_S not in naps


def test_every_touch_is_paced_by_one_pacer_across_files():
    waits: list[float] = []
    pacer = searchers.Pacer(sleep=waits.append)
    fetch = routed(search=results(1), releases={1: release(1)})
    discogs = searchers.discogs_asker(token=SENT, fetch=fetch, pacing=pacer)
    discogs.ask(ARTIST, TITLE)
    discogs.ask(ARTIST, TITLE)
    assert len(waits) == 4, "a search and a release read per file, each paced"
    assert all(searchers.MIN_INTERVAL_S <= wait for wait in waits)


def test_the_shipped_fetch_carries_the_answer_headers_lowercased():
    fetch = searchers.default_fetch(
        get=lambda url, headers, timeout: Reply(200, "{}", {"X-Thing": "1"}), sleep=lambda _s: None)
    page = fetch("https://example.invalid/")
    assert dict(page.headers) == {"x-thing": "1"}
    assert isinstance(page.headers, MappingProxyType)
    refused = searchers.default_fetch(
        get=lambda url, headers, timeout: Reply(503, "", {"X-Thing": "1"}), sleep=lambda _s: None
    )("https://example.invalid/")
    assert dict(refused.headers) == {}


# D. The token goes in one place


def test_the_token_is_sent_in_the_authorization_header_and_the_agent_names_cratekit():
    sent: list = []
    discogs = over_the_wire(first_release(Reply(200, results(1))), sent=sent)
    discogs.ask(ARTIST, TITLE)
    assert sent
    for url, headers in sent:
        assert headers["Authorization"] == f"Discogs token={SENT}"
        assert headers["User-Agent"] == f"Cratekit/{__version__}"
        assert SENT not in url


def test_the_token_reaches_no_url_note_record_log_or_refusal(caplog, tmp_path, silence):
    """Every path a Discogs answer takes to a person is scanned for the token, scrubbed too."""
    caplog.set_level(logging.DEBUG)
    sent: list = []
    seen_text: list[str] = []

    def leaky(url, headers, timeout):
        sent.append((url, dict(headers)))
        raise ValueError(f"Invalid header value {headers['Authorization']!r}")
    leaking = searchers.discogs_asker(
        token=SENT,
        fetch=searchers.default_fetch(get=leaky, sleep=lambda _s: None, headers=searchers.discogs_headers(SENT)),
        sleep=lambda _s: None)
    hits = [searcher(routed(search=results()), discogs=leaking)(ARTIST, TITLE)]
    for replies in (
        first_release(Reply(200, results(1))),
        {searchers.DISCOGS_SEARCH: Reply(429)},
        {searchers.DISCOGS_SEARCH: Reply(200, "not json")},
        {searchers.DISCOGS_SEARCH: Reply(200, json.dumps({"x": 1}))},
    ):
        discogs = over_the_wire(replies, sent=sent)
        hits.append(searcher(routed(search=results()), discogs=discogs)(ARTIST, TITLE))
    try:
        over_the_wire({searchers.DISCOGS_SEARCH: Reply(401)}, sent=sent).ask(ARTIST, TITLE)
    except CratekitError as exc:
        seen_text.append(exc.cause.message)
        seen_text.append(json.dumps(exc.cause.detail))
        seen_text.extend(exc.cause.remediation.steps)
    path = tmp_path / "c.flac"
    path.write_bytes(Path(silence).read_bytes())
    assert tags.write_tags(path, {"artist": ARTIST, "title": TITLE})
    result = tag.tag_one(path, searcher=searcher(routed(search=results()), discogs=leaking))
    assert "Invalid header value" in discogs_answer(hits[0]).note, "the leak was exercised"
    for hit in hits:
        seen_text.extend(entry.note for entry in hit.answers)
        seen_text.append(repr(hit))
    seen_text.append(repr(result))
    seen_text.append(caplog.text)
    seen_text.extend(url for url, _headers in sent)
    assert sent, "requests were made"
    for text in seen_text:
        assert SENT not in text, text


# E. The token's keychain read, and the worker's process wide asker


@pytest.fixture
def fresh_asker(monkeypatch):
    monkeypatch.setattr(searchers, "_shared_discogs", [])


def test_no_recorded_token_reads_no_keychain_and_is_not_asked(monkeypatch, fresh_asker):
    monkeypatch.setattr(secrets, "exists", lambda name: False)

    def detonate(_name):
        raise AssertionError("the keychain was read for a token nobody recorded")
    monkeypatch.setattr(secrets, "get", detonate)
    discogs = searchers.for_discogs()
    assert discogs.token is None
    assert discogs.ask(ARTIST, TITLE) == searchers.NotAsked(searchers.DISCOGS, searchers.DISCOGS_NO_TOKEN)


def test_a_recorded_token_the_keychain_lost_is_not_asked_and_says_so(monkeypatch, fresh_asker):
    monkeypatch.setattr(secrets, "exists", lambda name: True)

    def missing(name):
        raise secrets.CredentialMissing("gone", name=name)
    monkeypatch.setattr(secrets, "get", missing)
    said_ = searchers.for_discogs().ask(ARTIST, TITLE)
    assert said_ == searchers.NotAsked(searchers.DISCOGS, searchers.DISCOGS_TOKEN_LOST)
    assert searchers.DISCOGS_TOKEN_LOST in searchers.DISCOGS_UNASKED_NOTES


def test_a_keychain_that_cannot_be_read_is_refused_not_read_as_no_token(monkeypatch, fresh_asker):
    monkeypatch.setattr(secrets, "exists", lambda name: True)

    def broken(name):
        raise secrets.CredentialBackendUnavailable("no backend", name=name)
    monkeypatch.setattr(secrets, "get", broken)
    with pytest.raises(CratekitError) as raised:
        searchers.for_discogs()
    assert raised.value.cause.remediation.remedy is Remedy.INSTALL_KEYCHAIN_BACKEND
    assert searchers._shared_discogs == [], "a refusal is not remembered as an asker"


def test_the_worker_asker_is_one_per_process_and_reads_the_recorded_token(monkeypatch, fresh_asker):
    reads: list[str] = []
    monkeypatch.setattr(secrets, "exists", lambda name: name == "discogs-token")

    def get(name):
        reads.append(name)
        return SENT
    monkeypatch.setattr(secrets, "get", get)
    first, second = searchers.for_discogs(), searchers.for_discogs()
    assert first is second and first.token == SENT
    assert reads == ["discogs-token"]
    assert first.fetch is not None


def test_for_taxonomy_hands_the_worker_asker_to_the_searcher(monkeypatch):
    calls: list[tuple[str, str, str | None]] = []

    class Recording:
        def ask(self, artist, title, *, track=None):
            calls.append((artist, title, track))
            return searchers.SourceOutcome(searchers.DISCOGS, searchers.Answer.MISS)
    monkeypatch.setattr(searchers, "for_discogs", lambda: Recording())
    monkeypatch.setattr(searchers, "default_fetch", lambda **_k: routed(search=results()))
    monkeypatch.setattr(searchers.Pacer, "wait", lambda self: 0.0)
    hit = searchers.for_taxonomy(TAXONOMY)(ARTIST, TITLE)
    # The question's title rides beside the file's own text (U289).
    assert calls == [(ARTIST, TITLE, TITLE)]
    assert said(hit) == [(searchers.DISCOGS, "miss"), (searchers.BEATPORT, "miss")]


# F. The taxonomy files every listed style, through the resolver


@pytest.mark.parametrize("style", BRIEF_STYLES)
def test_every_listed_style_names_a_folder_in_the_default_taxonomy(style):
    picked = searchers.choose_word(TAXONOMY, [style], source=searchers.DISCOGS, named_only=True)
    assert picked is not None, style
    word, written = picked
    assert word == style
    place = TAXONOMY.named_folder(written)
    assert place is not None and place[0] != TAXONOMY.fallback.bucket
    assert not TAXONOMY.is_too_coarse_as_source(written)


#: U1208: the styles a pass left unmapped whose folder was already in the tree.
LATER_STYLES = (
    ("Contemporary R&B", "R&B", "rnb"),
    ("Rhythm & Blues", "R&B", "rnb"),
    ("RnB/Swing", "R&B", "rnb"),
    ("Neo Soul", "Soul", "soul"),
    ("Soul-Jazz", "Jazz", "jazz"),
    ("Drum n Bass", "Breaks / D&B / Dubstep", "breaks_dnb_dubstep"),
)


@pytest.mark.parametrize("style, tag, bucket", LATER_STYLES)
def test_a_style_whose_folder_exists_is_written_and_files_there(style, tag, bucket):
    fetch = routed(search=results(61), releases={61: release(61, styles=(style,))})
    hit = searcher(fetch)(ARTIST, TITLE)
    assert (hit.genre, hit.source_genre) == (tag, style)
    assert routing.resolve_bucket(TAXONOMY, tag).bucket_id == bucket


def test_an_rnb_style_before_boogie_writes_rnb():
    """Boogie, the second style, was the first that named a folder, so an R&B track took Nu Disco."""
    fetch = routed(search=results(62), releases={62: release(62, styles=("RnB/Swing", "Boogie"))})
    hit = searcher(fetch)(ARTIST, TITLE)
    assert (hit.genre, hit.source_genre) == ("R&B", "RnB/Swing")


@pytest.mark.parametrize("style", ["Tribal House", "Broken Beat", "Dub", "Alt-Pop"])
def test_a_style_left_for_a_person_to_place_stays_unmapped(style):
    fetch = routed(search=results(63), releases={63: release(63, styles=(style,))})
    hit = searcher(fetch)(ARTIST, TITLE)
    assert hit.genre is None and hit.source_genre == style


def test_the_discogs_table_holds_only_words_the_aliases_did_not_file():
    """No row duplicates an alias; the measured nine, and four more from round one."""
    (table,) = [one for one in TAXONOMY.vocabularies if one.source == searchers.DISCOGS]
    rows = {row.word for row in table.words}
    assert rows == {
        "Nu-Disco",
        "Italo-Disco",
        "Boogie",
        "Electro",
        "Leftfield",
        "Acid House",
        "Techno",
        "Garage House",
        "Soulful House",
        # Round one's three substring rows and Heavy Metal; no Jazz row (round two).
        "Progressive Trance",
        "Progressive Rock",
        "Progressive Metal",
        "Heavy Metal",
        *(style for style, _tag, _bucket in LATER_STYLES),
    }
    plain = TAXONOMY.vocabulary(searchers.DISCOGS)
    assert plain is not None and set(plain) == {word.lower() for word in rows}


def test_the_genre_is_resolved_by_suggest_tag_and_not_by_a_map(monkeypatch):
    """Replace the resolver and the written tag follows it: no second answer."""
    real = routing.suggest_tag

    def moved(declared, raw, *, bpm=None, source=None):
        if raw == "Nu-Disco":
            return real(declared, "Deep House", source=source)
        return real(declared, raw, bpm=bpm, source=source)
    monkeypatch.setattr(routing, "suggest_tag", moved)
    fetch = routed(search=results(7), releases={7: release(7, styles=("Nu-Disco",))})
    hit = searcher(fetch)(ARTIST, TITLE)
    assert hit.genre == real(TAXONOMY, "Deep House", source=searchers.DISCOGS).tag


def test_the_general_catalogue_chooses_by_the_same_chooser(monkeypatch):
    calls: list[tuple] = []
    monkeypatch.setattr(
        searchers, "choose_word", lambda declared, words, **kw: calls.append((tuple(words), kw)))
    published.choose(TAXONOMY, ["Rock"])
    assert calls == [(("Rock",), {"source": published.SOURCE, "named_only": True})]


# G. The reports: old records still summarise, a missing token is said


def _summarised(monkeypatch, reports: list[dict]) -> dict:
    monkeypatch.setattr(tag_cli.artifacts, "committed", lambda cfg, job_id: iter(reports))
    return tag_cli._summary(None, "job", {})


def test_a_record_written_by_the_old_three_sources_still_summarises(monkeypatch):
    old = {
        "item": "a.flac",
        "skipped": tag.SOURCES_UNREAD,
        "answers": [
            {"source": "beatport", "answer": "miss"},
            {"source": "traxsource", "answer": "blocked"},
            {"source": "bandcamp", "answer": "blocked"},
            {"source": "deezer", "answer": "miss"},
        ],
    }
    summary = _summarised(monkeypatch, [old])
    assert summary["answers"][searchers.TRAXSOURCE]["blocked"] == 1
    assert summary["answers"][searchers.BANDCAMP]["blocked"] == 1
    assert summary["answers"][searchers.DISCOGS] == dict.fromkeys(
        summary["answers"][searchers.DISCOGS], 0)
    assert summary["discogs_without_token"] == 0
    assert tag_cli._discogs_warnings(summary) == ()


def test_files_discogs_was_not_asked_about_for_want_of_a_token_are_counted_and_warned(monkeypatch):
    def report(item: str, note: str) -> dict:
        return {
            "item": item,
            "skipped": tag.SOURCES_UNREAD,
            "answers": [
                {"source": "beatport", "answer": "miss"},
                {"source": "discogs", "answer": searchers.NOT_ASKED, "note": note},
            ],
        }
    matched_first = {
        "item": "c.flac",
        "genre_written": "Deep House",
        "source": "beatport",
        "answers": [
            {"source": "beatport", "answer": "matched"},
            {"source": "discogs", "answer": searchers.NOT_ASKED, "note": ""},
        ],
    }
    summary = _summarised(
        monkeypatch,
        [
            report("a.flac", searchers.DISCOGS_NO_TOKEN),
            report("b.flac", searchers.DISCOGS_TOKEN_LOST),
            matched_first,
        ])
    assert summary["discogs_without_token"] == 2
    assert summary["answers"][searchers.DISCOGS][searchers.NOT_ASKED] == 3
    (warning,) = tag_cli._discogs_warnings(summary)
    assert warning["code"] == tag_cli.DISCOGS_NO_TOKEN_FILES == "tag-folder-discogs-no-token"
    assert "2 file(s)" in warning["message"]
    assert "crate login discogs-token --from-file PATH" in warning["message"]


def test_a_discogs_blocked_on_every_search_is_named_like_any_shop():
    summary = {
        "skipped": {tag.SOURCES_UNREAD: 2},
        "answers": {
            searchers.BEATPORT: {"miss": 2},
            searchers.DISCOGS: {"blocked": 2, searchers.NOT_ASKED: 0},
        },
    }
    codes = [w["code"] for w in tag_cli._unread_warnings(summary)]
    assert tag_cli.SOURCE_BLOCKED in codes
    blocked = [w for w in tag_cli._unread_warnings(summary) if w["code"] == tag_cli.SOURCE_BLOCKED]
    assert searchers.DISCOGS in blocked[0]["message"]


# H. Round one's fixes


def test_a_title_of_brackets_is_searched_whole_and_matches_no_other_track():
    """B1: a title of brackets is searched whole, never as an empty match."""
    seen: list[str] = []
    other = [{"position": "A1", "type_": "track", "title": "Maggot Brain"}]
    fetch = routed(
        search=results(31), releases={31: release(31, title="Maggot Brain", tracks=other)}, seen=seen
    )
    hit = searcher(fetch)("Funkadelic", BRACKETED)
    assert discogs_answer(hit).answer == "miss"
    assert hit.genre is None
    (asked,) = [url for url in seen if url.startswith(searchers.DISCOGS_SEARCH)]
    assert "track=%28Not+Just%29+Knee+Deep&" in asked


def test_an_empty_title_on_either_side_matches_nothing():
    assert not searchers._title_matches("", TITLE, artist=ARTIST)
    assert not searchers._title_matches(TITLE, "", artist=ARTIST)
    assert searchers._title_matches(f"{TITLE} (Extended Mix)", TITLE, artist=ARTIST)


def test_a_rejected_token_is_not_sent_again_in_the_run():
    """R1: after the first 401 later files are refused with no request."""
    sent: list = []
    discogs = over_the_wire({searchers.DISCOGS_SEARCH: Reply(401)}, sent=sent)
    for _ in range(3):
        with pytest.raises(CratekitError) as raised:
            discogs.ask(ARTIST, TITLE)
        assert isinstance(raised.value.__cause__, secrets.CredentialRejected)
    assert len(sent) == 1
    assert "earlier in this run" in raised.value.cause.message


def test_the_general_catalogue_waits_for_a_discogs_that_was_asked_and_unread():
    """R2: an album word written while Discogs was unread would stand for good."""
    asked: list[object] = []

    def lookup(isrc):
        asked.append(isrc)
        return published.Published(published.SOURCE, "matched", genres=("Rock",))
    hit = searcher(routed(search=searchers.Fetched(note="HTTP 503", status=503)))(ARTIST, TITLE)
    decided = published.second_opinion(TAXONOMY, lookup=lookup)(hit, "GBAYE0000001")
    assert asked == []
    assert decided.genre is None
    assert decided.answers[-1].answer == searchers.NOT_ASKED
    assert "discogs was asked and not read" in decided.answers[-1].note
    unasked = searcher(routed(search=results()), token=None)(ARTIST, TITLE)
    published.second_opinion(TAXONOMY, lookup=lookup)(unasked, "GBAYE0000001")
    assert asked == ["GBAYE0000001"], "a Discogs nobody asked does not hold it back"


def test_discogs_names_are_read_as_a_tag_spells_them():
    """R4. "Prodigy, The" is one artist, so The Orb does not match it."""
    assert _discogs_name("Prodigy, The") == "The Prodigy"
    assert _discogs_name("Moodymann (2)") == "Moodymann"
    assert _discogs_name("Theo Parrish*") == "Theo Parrish"


def test_a_pressing_with_no_style_gives_way_to_one_with_styles():
    """R5. The styleless match is kept only when no later pressing has styles."""
    fetch = routed(
        search=results(36, 37),
        releases={36: release(36, styles=()), 37: release(37, styles=("Deep House",))})
    hit = searcher(fetch)(ARTIST, TITLE)
    assert hit.source_genre == "Deep House" and hit.genre is not None


def _one(number: int, **words) -> dict:
    return {"search": results(number), "releases": {number: release(number, **words)}}


@pytest.mark.parametrize(
    "genre, tag_written, bucket", [("Hip Hop", "Hip-Hop", "hip_hop"), ("Jazz", "Jazz", "jazz")])
def test_a_release_with_no_style_files_by_a_genre_that_is_a_folders_word(genre, tag_written, bucket):
    """U1210. The record says the word was the release's genre."""
    seen: list[str] = []
    hit = searcher(routed(**_one(71, styles=(), genres=(genre,)), seen=seen))(ARTIST, TITLE)
    assert (hit.genre, hit.source, hit.source_genre) == (tag_written, searchers.DISCOGS, genre)
    assert routing.resolve_bucket(TAXONOMY, tag_written).bucket_id == bucket
    answered = discogs_answer(hit)
    assert (answered.source_genre, answered.word_kind) == (genre, "genre")
    assert not any(url.startswith(searchers.BEATPORT_SEARCH) for url in seen)


def test_a_style_is_recorded_as_a_style_and_beatports_word_as_neither():
    hit = searcher(routed(**_one(72, styles=("Deep House",), genres=("Jazz",))))(ARTIST, TITLE)
    assert (hit.source_genre, discogs_answer(hit).word_kind) == ("Deep House", "style")
    assert [one.word_kind for one in hit.answers if one.source != searchers.DISCOGS] == [""]


def test_a_style_no_folder_holds_is_never_covered_by_the_genre():
    hit = searcher(routed(**_one(73, styles=("Hauntological Hymnals",), genres=("Hip Hop",))))(
        ARTIST, TITLE)
    assert (hit.genre, hit.source_genre) == (None, "Hauntological Hymnals")
    assert discogs_answer(hit).word_kind == "style"


@pytest.mark.parametrize("genres", [
    ("Electronic",), ("Funk / Soul",), ("Pop",), ("Rock",), ("Reggae",), ("Classical",), (),
    ("Electronic", "Hip Hop"), ("Hip Hop", "Electronic"), ("Hip Hop", "Jazz"),
], ids=" and ".join)
def test_a_genre_that_is_not_one_folder_stays_a_decline_and_beatport_is_asked(genres):
    """Rock, Pop, Reggae and Classical name a folder by alias and are still not taken."""
    beatport = _beatport_page([_beatport_track(ARTIST, TITLE, BUCKET_GENRE)])
    one = _one(74, styles=(), genres=genres)
    alone = searcher(routed(**one))(ARTIST, TITLE)
    assert (alone.genre, alone.source_genre) == (None, "")
    assert discogs_answer(alone).word_kind == ""
    assert searcher(routed(**one, beatport=beatport))(ARTIST, TITLE).source == searchers.BEATPORT


@pytest.mark.parametrize("style, genre", [("Deep House", "Deep House"), ("Hauntological Hymnals", None)])
def test_a_later_pressing_with_a_style_wins_over_one_with_a_genre_alone(style, genre):
    fetch = routed(search=results(75, 76), releases={
        75: release(75, styles=(), genres=("Hip Hop",)), 76: release(76, styles=(style,))})
    hit = searcher(fetch)(ARTIST, TITLE)
    assert (hit.genre, hit.source_genre) == (genre, style)


def test_an_unread_pressing_outranks_one_with_a_genre_alone():
    fetch = routed(search=results(77, 78), releases={
        77: release(77, styles=(), genres=("Jazz",)), 78: searchers.Fetched(note="down", status=500)})
    hit = searcher(fetch)(ARTIST, TITLE)
    assert hit.genre is None and searchers.DISCOGS in hit.unread


def test_a_genre_the_librarys_copy_has_no_folder_for_declines_naming_it():
    """A copy with no Jazz folder and none of its words, read by the real chooser."""
    from cratekit.core.taxonomy import load_taxonomy
    from tests import test_taxonomy_upgrade as copies
    text = copies._without_jazz_words(copies.before_jazz()).replace(copies.JAZZ_VOCABULARY_ROW, "")
    fetch = routed(**_one(79, styles=(), genres=("Jazz",)))
    hit = searchers.catalogue_searcher(
        load_taxonomy(text), fetch=fetch, sleep=lambda _s: None, discogs=asker(fetch))(ARTIST, TITLE)
    assert (hit.genre, hit.source_genre) == (None, "Jazz")
    assert discogs_answer(hit).word_kind == "genre"
    assert ("beatport", "miss") in said(hit), "the walk went on past the decline"


@pytest.mark.parametrize("first, second, genre", [
    ("Hip Hop", "Electronic", "Hip-Hop"), ("Electronic", "Hip Hop", None), ("Hip Hop", "Jazz", "Hip-Hop")])
def test_of_two_pressings_with_no_style_the_first_is_the_accepted_one(first, second, genre):
    fetch = routed(search=results(80, 81), releases={
        80: release(80, styles=(), genres=(first,)), 81: release(81, styles=(), genres=(second,))})
    assert searcher(fetch)(ARTIST, TITLE).genre == genre


def test_a_styles_list_with_no_word_in_it_is_not_read_as_no_style():
    payload = json.loads(release(82, styles=(), genres=("Jazz",)))
    payload["styles"] = [{"name": "House"}]
    fetch = routed(search=results(82), releases={82: json.dumps(payload)})
    hit = searcher(fetch)(ARTIST, TITLE)
    assert hit.genre is None and searchers.DISCOGS in hit.unread


def test_a_file_searched_only_for_its_picture_is_not_counted_as_owed_discogs(monkeypatch):
    """R6. It already has a genre, so Discogs was owed it nothing."""
    summary = _summarised(
        monkeypatch,
        [
            {
                "item": "a.flac",
                "skipped": tag.HAS_GENRE,
                "answers": [
                    {"source": "beatport", "answer": "miss"},
                    {"source": "discogs", "answer": searchers.NOT_ASKED, "note": searchers.DISCOGS_NO_TOKEN},
                ],
            }
        ])
    assert summary["discogs_without_token"] == 0


def test_the_token_is_not_in_the_askers_repr():
    """R9."""
    assert SENT not in repr(searchers.discogs_asker(token=SENT, fetch=routed(search=results())))


def test_a_remaining_count_that_is_not_ascii_digits_is_no_count():
    assert _remaining({searchers.DISCOGS_REMAINING_HEADER: "²"}) is None
    assert _remaining({searchers.DISCOGS_REMAINING_HEADER: " 7 "}) == 7
    assert _remaining({}) is None


def test_the_shipped_asker_sends_the_token_to_discogs_only(monkeypatch):
    """The default wiring sends the token and agent to Discogs; Beatport is asked as a browser."""
    sent: list[tuple[str, dict]] = []

    def get(url, *, headers, timeout):
        sent.append((url, dict(headers)))
        if url.startswith(searchers.BEATPORT_SEARCH):
            return Reply(200, _beatport_page([]))
        if url.startswith(searchers.DISCOGS_SEARCH):
            return Reply(200, results())
        raise OSError(url)
    monkeypatch.setattr(searchers, "_requests_get", get)
    discogs = searchers.discogs_asker(token=SENT, sleep=lambda _s: None)
    searchers.catalogue_searcher(TAXONOMY, sleep=lambda _s: None, discogs=discogs)(ARTIST, TITLE)
    by_host = {url.split("?")[0]: headers for url, headers in sent}
    assert by_host[searchers.DISCOGS_SEARCH]["Authorization"] == f"Discogs token={SENT}"
    assert by_host[searchers.DISCOGS_SEARCH]["User-Agent"] == f"Cratekit/{__version__}"
    assert "Authorization" not in by_host[searchers.BEATPORT_SEARCH]
    assert by_host[searchers.BEATPORT_SEARCH] == searchers.HEADERS


def test_the_numbers_this_source_spends_are_the_ones_stated():
    """Pinned numbers: three releases a miss, ten results a page, a ten second wait at five."""
    assert searchers.DISCOGS_RELEASES_READ == 3
    assert searchers.DISCOGS_RESULTS_PER_PAGE == 10
    assert searchers.DISCOGS_REMAINING_FLOOR == 5
    assert searchers.DISCOGS_SLOWDOWN_S == 10.0


def test_discogs_chooses_only_a_named_folder_even_on_a_copy_with_no_table():
    """``named_only`` is always on: a bucket's bare name with no declaration is not written."""
    word = "NonElectronic"
    assert TAXONOMY.named_folder(word) is None
    assert searchers.choose_word(TAXONOMY, [word], source=searchers.DISCOGS, named_only=True) is None
    fetch = routed(search=results(39), releases={39: release(39, styles=(word,))})
    assert searcher(fetch)(ARTIST, TITLE).genre is None


def test_a_word_resolving_to_the_fallback_is_passed_over_where_its_name_is_not_too_coarse():
    """M19: the fallback check stands alone on a copy whose fallback is not in its coarse list."""
    from cratekit.core.taxonomy import load_taxonomy, shipped_template_text
    text = shipped_template_text("default")
    line = 'too_coarse_as_source = ["", "Electronica", "Electronic", "Electronica / Other"]'
    assert text.count(line) == 1
    copy = load_taxonomy(text.replace(line, 'too_coarse_as_source = [""]'))
    suggestion = routing.suggest_tag(copy, FALLBACK_GENRE, source=searchers.DISCOGS)
    assert suggestion.bucket_id == copy.fallback.bucket
    assert not copy.is_too_coarse_as_source(suggestion.tag)
    assert searchers.choose_word(copy, [FALLBACK_GENRE], source=published.SOURCE, named_only=False) is None
