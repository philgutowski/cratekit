"""U1087: ``crate setbuild --from-sets`` reads what DJs played around an anchor.

The sources are read from hand written fixture pages in each site's live
layout and from the pages recorded live on 2026-12-10 (``tests/fixtures/
setbuild_sets``, whose README says which is which, U1100), the catalogue and
the account are faked, and the verb runs through the real dispatcher. A live
run is attended.
"""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from cratekit.cli import gates, registry
from cratekit.core import config, tags
from cratekit.core.exit_codes import ExitCode
from cratekit.label import catalogue
from cratekit.label.catalogue import AccountPlaylist
from cratekit.modules.outbound import ledger
from cratekit.modules.outbound.account import provider_failure
from cratekit.setbuilder import (
    from_sets,
    loose,
    mixesdb,
    pairing_record,
    pairings,
    set79,
    tracklists,
    tracklists1001,
)
from cratekit.setbuilder.tracklists import Played, PlayedSet
from cratekit.sync import playlists as sync_playlists
from cratekit.tagging.catalogues import Fetched
from tests import outbound_fakes
from tests._containers import synth_container
from tests.cli_drive import drive, drive_human
from tests.label_fakes import FakeCatalogue, catalogue_factory
from tests.test_intake_missing_search import Hit
from tests.test_label_workers import installed as installed  # noqa: PLC0414 - fixture
from tests.test_outbound_stale_count import lagged, said_stale
from tests.test_outbound_workers import _asked
from tests.test_outbound_workers import bind as bind_account
from tests.test_setbuilder_cli import configured as configured  # noqa: PLC0414 - fixture
from tests.test_setbuilder_cli import library as library  # noqa: PLC0414 - fixture
from tests.test_setbuilder_cli import place as place  # noqa: PLC0414 - fixture
from tests.test_setbuilder_cli import silence as silence  # noqa: PLC0414 - fixture

FIXTURES = Path(__file__).parent / "fixtures" / "setbuild_sets"
GATE = "setbuild.from_sets.confirm"
ANCHOR = ("Rowan Vale", "Night Garden")
LABEL = "Rowan Vale - Night Garden"
SET_A = set79.SITE + "/tracklist/soundcloud.com/kestrel/live-at-harbour"
SET_B = set79.SITE + "/tracklist/soundcloud.com/heron/sunrise-session"


def track_row(name: str) -> str:
    """One set79 tracklist row as the live page writes it, numbered as any row."""
    return f'<tr class="track-row" aria-label="Track 9: {name} at 00:00:00"></tr>\n'


def before_anchor(name: str, page_name: str = "set79_set_b.html", anchor: str = "Night Garden") -> str:
    """A set page with one more row just before the anchor's."""
    text = page(page_name)
    at = text.index(anchor, text.index('<tr class="track-row"'))
    at = text.rindex("<tr ", 0, at)
    return text[:at] + track_row(name) + text[at:]


def page(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def site() -> dict[str, str]:
    """Every fixture page by the address its reader asks for."""
    return {
        set79.track_urls(*ANCHOR)[0]: page("set79_track.html"),
        SET_A: page("set79_set_a.html"),
        SET_B: page("set79_set_b.html"),
        mixesdb.search_url(*ANCHOR): page("mixesdb_search.json"),
        mixesdb.page_url("2025-09-20 - Sable @ Pier Stage, Open Air"): page("mixesdb_page.json"),
    }


def getter(pages: dict[str, str], asked: list[str] | None = None):
    def get(url: str) -> str:
        if asked is not None:
            asked.append(url)
        if url not in pages:
            raise tracklists.Unreachable(f"{url} did not answer (HTTP 503)")
        return pages[url]

    return get


def read_all(pages: dict[str, str]) -> tuple[tracklists.SourceRead, ...]:
    anchor = from_sets.Anchor(*ANCHOR, owned=False)
    return tracklists.read_sources(*ANCHOR, getter(pages), from_sets.readers(anchor))


def one(artist: str, title: str) -> Played:
    return Played(artist, title)


def played_set(url: str, *tracks: Played, source: str = tracklists.SET79) -> PlayedSet:
    return PlayedSet(source, "DJ", url, "", url, tuple(tracks))


ANCHORED = one(*ANCHOR)


# ── the readers, over the fixture pages ─────────────────────────────────────


def test_set79_reads_the_track_page_and_each_set_in_order():
    sets = set79.read(*ANCHOR, getter(site()))
    assert [s.url for s in sets] == [SET_A, SET_B]
    first = sets[0]
    assert (first.dj, first.title, first.date) == ("Kestrel", "Live at Harbour", "2025-06-14")
    assert sets[1].date == ""
    assert [t.display for t in first.tracks] == [
        "Linden - First Light", "Moss Arc - Tidewater (Extended Mix)", "Rowan Vale - Night Garden",
        "Fennel - Copper Sky", "Unknown track", "Ash Field - Late Bloom",
    ]
    assert [t.identified for t in first.tracks] == [True, True, True, True, False, True]


def test_set79_follows_only_the_set_rows_never_a_footer_or_a_script():
    asked: list[str] = []
    set79.read(*ANCHOR, getter(site(), asked))
    assert asked == [set79.track_urls(*ANCHOR)[0], SET_A, SET_B], asked


def test_mixesdb_reads_the_tracklist_section_its_date_and_dj():
    (mix,) = mixesdb.read(*ANCHOR, getter(site()))
    assert (mix.source, mix.dj, mix.date) == (tracklists.MIXESDB, "Sable", "2025-09-20")
    assert mix.url.endswith("title=2025-09-20+-+Sable+%40+Pier+Stage%2C+Open+Air")
    # Times, labels and wiki links gone; a note line and the comments' list are not tracks.
    assert [t.display for t in mix.tracks] == [
        "Linden - First Light", "Quill - Paper Moon", "?", "Moss Arc - Tidewater",
        "Rowan Vale - Night Garden",
    ]
    assert mix.tracks[2].identified is False


@pytest.mark.parametrize("line", ["ID - ID", "?", "Unknown - Unknown", "Someone - ?",
                                  "id - Something", "No separator here"])
def test_an_unknown_entry_is_unidentified(line):
    assert tracklists.played(line).identified is False


# ── set79 as it is live, read from the pages recorded on 2026-12-10 ─────────

LIVE_TRACK = "/track/Body%20Stars%20-%20Tim%20Green"
LIVE_SET_A = "/tracklist/soundcloud.com/djvince/steady-progression-vol-72"
LIVE_SET_B = "/tracklist/soundcloud.com/nigelasmith1970/organica-july-mixed-by-nigel-s"


def live_rows() -> tuple[set79.SetRow, ...]:
    return set79.set_rows(page("live_set79_track.html"), set79.SITE + LIVE_TRACK)


def test_the_live_track_page_gives_its_eight_sets_in_order_and_nothing_from_scripts():
    rows = live_rows()
    assert [row.url.removeprefix(set79.SITE) for row in rows] == [
        LIVE_SET_A,
        LIVE_SET_B,
        "/tracklist/soundcloud.com/fuzzeesounds/burning-man-2025",
        "/tracklist/soundcloud.com/hurricanetrax/bmm062",
        "/tracklist/soundcloud.com/myrne/rasa",
        "/tracklist/soundcloud.com/bengomori/live-at-sisyphos-wintergarten-berlin-200925",
        "/tracklist/soundcloud.com/atsou/atsou-at-burning-man-2025-polaris-art-car",
        "/tracklist/soundcloud.com/jimridermusic/jim-rider-all-day-i-dream-radio-show-sirius-xm",
    ]
    assert (rows[0].dj, rows[0].title, rows[0].date) == (
        "DJ Vince", "Steady Progression Vol. 72", ""
    )
    assert {row.date for row in rows} == {"", "2025-09-20", "2026-06-27"}
    assert dict((row.url, row.date) for row in rows)[set79.SITE + "/tracklist/soundcloud.com/myrne/rasa"] == "2026-06-27"


def test_the_live_anchor_address_is_title_first_as_set79_encodes_it():
    title_first, artist_first = set79.track_urls("Tim Green", "Body Stars")
    assert title_first == set79.SITE + LIVE_TRACK
    assert artist_first == set79.SITE + "/track/Tim%20Green%20-%20Body%20Stars"
    assert set79.track_url("Sunday's Memory (Edit) - A & B") == (
        set79.SITE + "/track/Sunday%27s%20Memory%20%28Edit%29%20-%20A%20%26%20B"
    )


def test_the_live_set_a_gives_25_rows_the_anchor_second_its_neighbours_the_right_way_round():
    (row, *_) = live_rows()
    played = set79.one_set(page("live_set79_set_a.html"), row)
    assert (played.dj, played.title, len(played.tracks)) == ("DJ Vince", "Steady Progression Vol. 72", 25)
    (found,) = pairings.found_in([played], "Tim Green", "Body Stars")
    assert found.position == 2
    near = [(n.offset, n.entry.artist, n.entry.title, n.entry.identified) for n in found.near]
    assert near == [
        (-1, "Makebo", "Molecules", True),
        (1, "Cary Crank & Taylan", "November Rain (Taylan Remix)", True),
        (2, "Kasey Taylor & Amega", "Impressions (GMJ & Matter Remix)", True),
    ]
    # set79's own words for a row it could not name keep their place.
    unknown = played.tracks[4]
    assert not unknown.identified and unknown.title.startswith("Unknown track of Electrifying Love")


def test_the_live_set_b_gives_18_rows_the_anchor_17th_an_artist_first_row_read_right():
    row = live_rows()[1]
    played = set79.one_set(page("live_set79_set_b.html"), row)
    assert (played.dj, len(played.tracks)) == ("Nigel S.", 18)
    (found,) = pairings.found_in([played], "Tim Green", "Body Stars")
    assert found.position == 17
    near = {n.offset: (n.entry.artist, n.entry.title) for n in found.near}
    assert near[-2] == ("Erre", "Always The Same Eyes (Andres Luque Remix)")
    assert near[-1] == ("Luna Solstice", "Oleander")
    assert near[1] == ("Molac", "Sacred Hoop")


def test_the_whole_live_read_follows_the_track_page_to_each_set():
    rows = live_rows()
    pages = {set79.SITE + LIVE_TRACK: page("live_set79_track.html"),
             rows[0].url: page("live_set79_set_a.html"),
             rows[1].url: page("live_set79_set_b.html")}
    # The other six set pages were not recorded; a trimmed copy of set b stands for each.
    for other in rows[2:]:
        pages[other.url] = page("live_set79_set_b.html").replace("Body Stars - Tim Green", "Elsewhere - Someone")
    asked: list[str] = []
    sets = set79.read("Tim Green", "Body Stars", getter(pages, asked))
    assert len(sets) == 8 and asked[0] == set79.SITE + LIVE_TRACK
    assert not any("search" in url for url in asked)
    found = pairings.found_in(sets, "Tim Green", "Body Stars")
    assert [(f.played.dj, f.position) for f in found] == [("DJ Vince", 2), ("Nigel S.", 17)]


@pytest.mark.parametrize("name, artist, title, either_way", [
    ("Molecules - Makebo", "Makebo", "Molecules", True),
    ("November Rain (Taylan Remix) - Cary Crank & Taylan", "Cary Crank & Taylan",
     "November Rain (Taylan Remix)", False),
    ("Erre - Always The Same Eyes (Andres Luque Remix)", "Erre",
     "Always The Same Eyes (Andres Luque Remix)", False),
    ("Kerri Chandler – Bar A Thym (Dub) [Madhouse]", "Kerri Chandler", "Bar A Thym (Dub)", False),
    ("Bar A Thym – Kerri Chandler [Madhouse]", "Kerri Chandler", "Bar A Thym", True),
    ("Aurora - WESLEY (BR) & Trigger Finger", "WESLEY (BR) & Trigger Finger", "Aurora", True),
])
def test_a_set79_name_is_read_either_way_round(name, artist, title, either_way):
    entry = set79.named(name)
    assert (entry.artist, entry.title, entry.identified, entry.either_way) == (
        artist, title, True, either_way
    )


@pytest.mark.parametrize("name", ["Unknown track", "Unknown track of Electrifying Love - Alex O'Rion"])
def test_a_set79_unknown_track_is_unidentified_and_holds_its_place(name):
    text = page("set79_set_a.html").replace("Track 2: Tidewater (Extended Mix) - Moss Arc", f"Track 2: {name}")
    rows = set79.tracks(text, "set")
    assert len(rows) == 6 and not rows[1].identified and rows[2].display == "Rowan Vale - Night Garden"


def test_the_anchor_is_found_written_either_way_round():
    for entry in (Played("Body Stars", "Tim Green"), Played("Tim Green", "Body Stars")):
        assert pairings.is_anchor(entry, "Tim Green", "Body Stars"), entry
    assert not pairings.is_anchor(Played("Body Stars", "Someone Else"), "Tim Green", "Body Stars")


def test_a_404_on_both_track_addresses_is_not_listed_named_beside_the_other_source():
    pages = {url: text for url, text in site().items() if "set79" not in url}

    def get(url: str) -> str:
        if url.startswith(set79.SITE):
            raise tracklists.NotFound(f"{url} did not answer (HTTP 404)")
        return pages[url]

    anchor = from_sets.Anchor(*ANCHOR, owned=False)
    answers = tracklists.read_sources(*ANCHOR, get, from_sets.readers(anchor))
    by = {a.source: a for a in answers}
    assert by[tracklists.SET79].failure == tracklists.NOT_LISTED
    assert set79.track_urls(*ANCHOR)[1] in by[tracklists.SET79].why
    assert len(by[tracklists.MIXESDB].sets) == 1


def test_the_artist_first_address_is_asked_when_the_title_first_one_is_404():
    title_first, artist_first = set79.track_urls(*ANCHOR)
    pages = site()
    pages[artist_first] = pages.pop(title_first)
    asked: list[str] = []

    def get(url: str) -> str:
        asked.append(url)
        if url not in pages:
            raise tracklists.NotFound(f"{url} did not answer (HTTP 404)")
        return pages[url]

    assert len(set79.read(*ANCHOR, get)) == 2
    assert asked[:2] == [title_first, artist_first]


def test_a_404_from_the_fetch_is_not_found_and_another_refusal_is_unreachable(tmp_path):
    cache = tracklists.PageCache(tmp_path / "cache.json")
    get = tracklists.cached_get(lambda url: Fetched(note="HTTP 404", status=404), lambda: None, cache)
    with pytest.raises(tracklists.NotFound):
        get("u")
    get = tracklists.cached_get(lambda url: Fetched(note="HTTP 405", status=405), lambda: None, cache)
    with pytest.raises(tracklists.Unreachable) as caught:
        get("u")
    assert not isinstance(caught.value, tracklists.NotFound)


@pytest.mark.parametrize("reader, name, url", [
    (set79.set_rows, "live_set79_track.html", "track"),
    (set79.tracks, "live_set79_set_a.html", "set"),
])
def test_a_live_page_stripped_of_its_rows_is_layout_changed(reader, name, url):
    stripped = page(name).replace('class="set-row"', 'class="set-line"').replace(
        'class="track-row"', 'class="track-line"'
    )
    with pytest.raises(tracklists.LayoutChanged):
        reader(stripped, url)


# ── the engine ──────────────────────────────────────────────────────────────


def test_the_fixture_run_names_every_set_its_position_and_its_neighbours():
    answers = read_all(site())
    assert [a.failure for a in answers] == ["", ""]
    found = pairings.found_in((s for a in answers for s in a.sets), *ANCHOR)
    assert [(f.played.dj, f.position) for f in found] == [
        ("Kestrel", 3), ("Heron b2b Wren", 1), ("Sable", 5)
    ]
    near = {f.played.dj: [(n.offset, n.entry.display) for n in f.near] for f in found}
    assert near["Kestrel"] == [
        (-2, "Linden - First Light"), (-1, "Moss Arc - Tidewater (Extended Mix)"),
        (1, "Fennel - Copper Sky"), (2, "Unknown track"),
    ]
    # First and last: only the neighbours that exist.
    assert near["Heron b2b Wren"] == [(1, "Fennel - Copper Sky"), (2, "Quill - Paper Moon")]
    assert near["Sable"] == [(-2, "?"), (-1, "Moss Arc - Tidewater")]


def test_the_ranking_merges_across_sets_and_leaves_the_unidentified_out():
    answers = read_all(site())
    found = pairings.found_in((s for a in answers for s in a.sets), *ANCHOR)
    ranked = pairings.ranked(found)
    assert [(n.display, n.sets, n.nearest, n.version) for n in ranked] == [
        ("Fennel - Copper Sky", 2, 1, ""),
        ("Moss Arc - Tidewater", 2, 1, "Extended Mix"),
        ("Linden - First Light", 1, 2, ""),
        ("Quill - Paper Moon", 1, 2, ""),
    ]
    assert ranked[1].sources == (tracklists.SET79, tracklists.MIXESDB)


def test_three_sets_rank_above_one_and_a_tie_goes_to_the_nearer():
    sets = [
        played_set("a", one("A", "Thrice"), ANCHORED, one("B", "Once Far")),
        played_set("b", one("A", "Thrice"), one("X", "Filler"), ANCHORED),
        played_set("c", ANCHORED, one("C", "Once Near"), one("A", "Thrice")),
    ]
    ranked = pairings.ranked(pairings.found_in(sets, *ANCHOR))
    order = [n.display for n in ranked]
    assert order[0] == "A - Thrice"
    assert order.index("C - Once Near") < order.index("X - Filler")
    assert order.index("B - Once Far") < order.index("X - Filler")


def test_one_away_anywhere_is_close_only():
    sets = [
        played_set("a", one("A", "Both"), ANCHORED),
        played_set("b", ANCHORED, one("X", "Gap"), one("A", "Both")),
    ]
    close, related = pairings.split(pairings.ranked(pairings.found_in(sets, *ANCHOR)))
    assert [n.display for n in close] == ["A - Both", "X - Gap"]
    assert related == ()


def test_a_set_that_never_names_the_anchor_is_not_one_of_its_sets():
    assert pairings.found_in([played_set("a", one("A", "B"), one("C", "D"))], *ANCHOR) == ()


# ── failures are named, never zero sets ─────────────────────────────────────


def test_a_source_that_cannot_be_reached_is_named_and_the_other_still_shows():
    pages = {url: text for url, text in site().items() if "set79" not in url}
    answers = read_all(pages)
    by = {a.source: a for a in answers}
    assert by[tracklists.SET79].failure == tracklists.UNREACHABLE
    assert "HTTP 503" in by[tracklists.SET79].why
    assert len(by[tracklists.MIXESDB].sets) == 1


@pytest.mark.parametrize("name, broken", [
    ("set79_track.html", "<html><body><p>a new design</p></body></html>"),
    ("set79_set_a.html", "<html><body><h1>Kestrel</h1></body></html>"),
    ("set79_set_b.html", page("set79_set_b.html").replace("aria-label=\"Track 2:", "aria-label=\"Row 2:")),
    ("mixesdb_page.json", json.dumps({"parse": {"title": "x", "wikitext": "no headings"}})),
    ("mixesdb_search.json", "<html>not json</html>"),
])
def test_a_page_whose_layout_no_longer_parses_is_named_never_read_as_no_sets(name, broken):
    pages = site()
    for url, text in list(pages.items()):
        if text == page(name):
            pages[url] = broken
    answers = read_all(pages)
    failed = [a for a in answers if a.failure]
    assert [a.failure for a in failed] == [tracklists.LAYOUT]
    assert failed[0].sets == ()


def test_a_cached_page_is_not_fetched_again_and_an_old_one_is(tmp_path):
    clock = [1000.0]
    fetched: list[str] = []
    waits: list[int] = []

    def fetch(url):
        fetched.append(url)
        return Fetched(text=f"page {url}", status=200)

    cache = tracklists.PageCache(tmp_path / "cache.json", now=lambda: clock[0])
    get = tracklists.cached_get(fetch, lambda: waits.append(1), cache)
    assert get("u") == "page u"
    assert get("u") == "page u"
    assert fetched == ["u"] and waits == [1]
    again = tracklists.cached_get(fetch, lambda: waits.append(1),
                                  tracklists.PageCache(tmp_path / "cache.json", now=lambda: clock[0]))
    assert again("u") == "page u" and fetched == ["u"], "a second run read from the cache"
    clock[0] += tracklists.CACHE_DAYS * 86400 + 1
    assert again("u") == "page u" and fetched == ["u", "u"]


def test_an_unanswered_fetch_is_unreachable_and_not_cached(tmp_path):
    cache = tracklists.PageCache(tmp_path / "cache.json")
    get = tracklists.cached_get(lambda url: Fetched(note="HTTP 403"), lambda: None, cache)
    with pytest.raises(tracklists.Unreachable, match="HTTP 403"):
        get("u")
    assert cache.get("u") is None


# ── the verb, through the dispatcher ────────────────────────────────────────

SEARCHES = {
    ("Rowan Vale", "Night Garden Extended Mix"): [],
    ("Rowan Vale", "Night Garden"): [Hit("t-anchor", "Rowan Vale", "Night Garden")],
    ("Fennel", "Copper Sky Extended Mix"): [
        Hit("t-fennel-ext", "Fennel", "Copper Sky", version="Extended Mix")
    ],
    ("Fennel", "Copper Sky"): [Hit("t-fennel", "Fennel", "Copper Sky")],
    ("Moss Arc", "Tidewater Extended Mix"): [
        Hit("t-moss-ext", "Moss Arc", "Tidewater", version="Extended Mix")
    ],
    ("Linden", "First Light Extended Mix"): [],
    ("Linden", "First Light"): [Hit("t-linden", "Linden", "First Light")],
    ("Quill", "Paper Moon Extended Mix"): [],
    ("Quill", "Paper Moon"): [],
}


class Row:
    """A catalogue row carrying its album, as the provider's track does."""

    def __init__(self, track_id: str, artist: str, name: str, album: str) -> None:
        self.id = track_id
        self.name = name
        self.artist = {"name": artist}
        self.isrc = ""
        self.album = {"id": album, "name": "Garden EP"}


@pytest.fixture
def world(installed, monkeypatch):
    """The fixture sites, a catalogue that can search and list a release, and an account."""
    searches = dict(SEARCHES)
    searches[("Rowan Vale", "Night Garden")] = [
        Row("t-anchor", "Rowan Vale", "Night Garden", "rel-1")
    ]
    fake = FakeCatalogue(searches=searches)
    fake.releases = {"rel-1": (
        [Row("t-anchor", "Rowan Vale", "Night Garden", "rel-1"),
         Row("t-mate", "Rowan Vale", "Day Garden", "rel-1")], "2025",
    )}
    monkeypatch.setattr(catalogue, "resolve", catalogue_factory(fake))
    held = outbound_fakes.FakeAccount()
    bind_account(monkeypatch, held)
    pages = site()
    monkeypatch.setattr(from_sets, "page_getter", lambda cfg: getter(pages))
    return SimpleNamespace(cfg=installed, catalogue=fake, account=held, pages=pages)


def own(cfg, artist: str, title: str, tmp_path: Path, key: str | None = None) -> Path:
    """One tagged file in the library, so the match calls the track owned."""
    folder = Path(cfg.library.root) / cfg.library.music_dir
    path = folder / f"{artist} - {title}.flac"
    path.write_bytes(synth_container(tmp_path, ".flac").read_bytes())
    assert tags.write_tags(path, {"title": title, "artist": artist, "initialkey": key})
    return path


ARGV = ["setbuild", "--from-sets", "--unowned", LABEL]


def two_acts(option: str = "apply") -> tuple[int, dict]:
    refused = _asked(ARGV)
    assert refused["cause"]["detail"]["gate"] == GATE
    run_id = refused["run_id"]
    code, decided = drive(["run", "decide", run_id, GATE, option, "--actor", "a-person"])
    assert code == int(ExitCode.OK), decided
    return drive(["--run", run_id, *ARGV])


def test_the_gate_shows_the_sets_the_ranking_and_both_playlists(world, tmp_path):
    own(world.cfg, "Fennel", "Copper Sky", tmp_path)
    refused = _asked(ARGV)
    plan = refused["cause"]["detail"]
    assert plan["gate"] == GATE
    assert world.account.created == [], "nothing is written before the gate"
    shown = json.dumps(refused)
    for said in ("Kestrel", "Heron b2b Wren", "Sable", "Fennel - Copper Sky (2 set(s), owned)",
                 "Quill - Paper Moon (1 set(s), missing)"):
        assert said in shown, said


def test_apply_makes_both_playlists_in_the_pairings_folder(world):
    code, done = two_acts()
    assert code == int(ExitCode.OK), done
    account = world.account
    assert account.created == ["Night Garden", "Night Garden related"]
    close_id, related_id = "pl-1", "pl-2"
    # The anchor first, then the close neighbours, the Extended Mix where it exists.
    assert account.playlists[close_id] == ["t-anchor", "t-fennel-ext", "t-moss-ext"]
    # Two away, the original where no Extended Mix exists, and the release's other track.
    assert account.playlists[related_id] == ["t-linden", "t-mate"]
    (folder,) = account.folder_names
    assert account.folder_names[folder] == pairing_record.FOLDER
    assert account.placed == {close_id: folder, related_id: folder}
    assert account.private == {close_id, related_id}
    left = done["data"]["totals"]["left_out"]
    assert [x["track"] for x in left] == ["Quill - Paper Moon"], "named on the gate and left out"


def test_the_terminal_report_lists_every_set_then_the_ranking(world):
    refused = _asked(ARGV)
    run_id = refused["run_id"]
    drive(["run", "decide", run_id, GATE, "apply", "--actor", "a-person"])
    code, said = drive_human(["--run", run_id, *ARGV])
    assert code == int(ExitCode.OK), said
    sets_at, ranked_at = said.index("Played around"), said.index("Ranked:")
    assert sets_at < said.index("Kestrel, Live at Harbour") < ranked_at
    assert "+2  Unknown track (unidentified)" in said
    assert "Fennel - Copper Sky: 2 set(s), nearest 1, missing, close" in said[ranked_at:]
    assert "left out of the playlists: Quill - Paper Moon" in said


def test_plain_setbuild_prints_no_pairing_report(configured, place):
    anchor = place("Alder", "Anchor Work", "08A", 124, energy=6)
    code, said = drive_human(["setbuild", str(anchor)])
    assert code == int(ExitCode.OK), said
    assert "Played around" not in said and "Ranked:" not in said


def test_sync_queues_a_pairings_playlist_and_excludes_none(world, monkeypatch):
    two_acts()
    cfg = config.load()
    made = pairing_record.playlist_ids(cfg)
    assert len(made) == 2
    assert not made & ledger.set_playlist_ids(cfg), "never recorded as a set playlist"
    handed: dict = {}

    class Stop(Exception):
        pass

    def plan(store, cfg_, found, *, handler_key, **kept):
        handed.update(kept)
        raise Stop

    from cratekit.sync import cli as sync_cli

    monkeypatch.setattr(sync_playlists, "plan", plan)
    with pytest.raises(Stop):
        sync_cli._plan_playlists(SimpleNamespace(handler_key="intake.playlist"), None)
    assert set(handed) == {"label_built", "set_built", "paired", "released", "mirrored"}
    for playlist_id in made:
        listed = AccountPlaylist(playlist_id=playlist_id, name="Night Garden", tracks=3)
        assert sync_playlists.exclusion(
            listed, recorded=set(), in_flight=set(), **handed
        ) is None


def test_a_rerun_reuses_both_and_never_puts_back_a_track_taken_off(world):
    two_acts()
    account = world.account
    account.playlists["pl-1"].remove("t-fennel-ext")
    code, again = two_acts()
    assert code == int(ExitCode.OK), again
    assert account.created == ["Night Garden", "Night Garden related"]
    assert "t-fennel-ext" not in account.playlists["pl-1"]
    totals = again["data"]["totals"]["playlists"]
    assert totals["close"]["action"] == from_sets.REUSE and totals["close"]["add"] == []
    assert totals["close"]["taken_off"] == 1


def test_an_aborted_gate_writes_nothing_on_the_account(world):
    code, done = two_acts("abort")
    assert code == int(ExitCode.OK), done
    assert world.account.created == [] and world.account.chunks == []
    assert not config.state_path("setbuild_pairings", config.load()).exists()


def test_no_set_found_refuses_saying_both_sources_were_read(world):
    # The track page answers, and its sets never name the anchor.
    for url in (SET_A, SET_B):
        world.pages[url] = world.pages[url].replace("Night Garden", "Day Garden")
    world.pages[mixesdb.search_url(*ANCHOR)] = json.dumps({"query": {"search": []}})
    code, document = drive(ARGV)
    assert document["cause"]["reason"] == "setbuild-no-sets", document
    assert world.account.created == []


def test_every_source_unread_refuses_naming_each(world):
    world.pages.clear()
    code, document = drive(ARGV)
    assert document["cause"]["reason"] == "setbuild-sources-unread", document
    assert "set79" in document["cause"]["message"] and "mixesdb" in document["cause"]["message"]


def test_one_source_unreachable_is_a_warning_beside_the_others_sets(world):
    for url in [u for u in world.pages if "set79" in u]:
        del world.pages[url]
    refused = _asked(ARGV)
    assert "Sable" in json.dumps(refused)
    code, done = two_acts()
    assert [w["code"] for w in done["warnings"]] == ["setbuild-source-unread"]


def test_an_unowned_anchor_needs_no_key_and_a_ranking_flag_is_refused(world):
    code, document = drive([*ARGV, "--key", "8A"])
    assert code == int(ExitCode.PRECONDITION), document
    assert document["cause"]["reason"] == "setbuild-from-sets-flag-unused"


def test_the_entry_writes_the_account_behind_one_gate_and_is_not_destructive():
    entry = registry.entry("setbuild")
    assert entry.destructive is False
    assert [gate.name for gate in entry.gates] == [GATE]


def test_an_owned_anchor_named_or_by_path_reads_the_same_sets(world, tmp_path):
    path = own(world.cfg, *ANCHOR, tmp_path, key="8A")
    for anchor in (["--named", LABEL], [str(path)]):
        refused = _asked(["setbuild", "--from-sets", *anchor])
        totals = refused["cause"]["detail"]
        assert totals["gate"] == GATE
        said = json.dumps(refused)
        assert "Kestrel" in said and "Sable" in said, anchor


def test_a_named_version_is_asked_for_as_named_never_as_the_extended_mix(world):
    world.pages[SET_B] = page("set79_set_b.html").replace(
        "Track 2: Copper Sky - Fennel", "Track 2: Copper Sky (Dub) - Fennel"
    )
    world.catalogue.searches[("Fennel", "Copper Sky Dub")] = [
        Hit("t-fennel-dub", "Fennel", "Copper Sky", version="Dub")
    ]
    code, done = two_acts()
    assert code == int(ExitCode.OK), done
    assert "t-fennel-dub" in world.account.playlists["pl-1"]
    assert "t-fennel-ext" not in world.account.playlists["pl-1"]


def test_a_track_on_one_playlist_never_joins_the_other_on_a_rerun(world):
    """Review round one: Linden two away first, then one away in a later set."""
    two_acts()
    world.pages[SET_B] = before_anchor("First Light - Linden")
    code, again = two_acts()
    assert code == int(ExitCode.OK), again
    close, related = world.account.playlists["pl-1"], world.account.playlists["pl-2"]
    assert "t-linden" in related and "t-linden" not in close
    assert not set(close) & set(related)


def test_the_bpm_refusal_names_the_flag_a_person_types(world):
    code, document = drive([*ARGV, "--bpm", "124", "--vox-threshold", "3"])
    said = json.dumps(document["cause"])
    assert "--bpm" in said and "--vox-threshold" in said
    assert "tempo," not in said and "vox_threshold" not in said


def test_a_mixesdb_hit_that_is_no_mix_is_passed_over_and_more_hits_are_read(world):
    artist_page = "Rowan Vale (artist)"
    first = json.loads(page("mixesdb_search.json"))
    first["query"]["search"] = [{"title": artist_page}]
    first["continue"] = {"sroffset": 50, "continue": "-||"}
    world.pages[mixesdb.search_url(*ANCHOR)] = json.dumps(first)
    world.pages[mixesdb.search_url(*ANCHOR, 50)] = page("mixesdb_search.json")
    world.pages[mixesdb.page_url(artist_page)] = json.dumps(
        {"parse": {"title": artist_page, "wikitext": "An artist.\n# a list that is no tracklist"}}
    )
    answers = read_all(world.pages)
    (mix,) = [a for a in answers if a.source == tracklists.MIXESDB]
    assert mix.failure == "" and [s.dj for s in mix.sets] == ["Sable"]


def test_a_search_past_its_page_bound_is_named_not_cut_short():
    def get(url: str) -> str:
        return json.dumps({"query": {"search": [{"title": url}]}, "continue": {"sroffset": 50}})

    with pytest.raises(tracklists.LayoutChanged, match="cannot all be read"):
        mixesdb.searched(*ANCHOR, get)


def test_two_pairings_folders_refuse_and_write_nothing(world):
    world.account.create_folder(pairing_record.FOLDER)
    world.account.create_folder(pairing_record.FOLDER)
    code, document = drive(ARGV)
    assert document["cause"]["reason"] == "setbuild-pairings-folder-ambiguous", document
    assert world.account.created == []


def test_a_damaged_pairing_record_refuses_rather_than_making_the_playlists_again(world):
    path = config.state_path("setbuild_pairings", config.load())
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("{not json", encoding="utf-8")
    code, document = drive(ARGV)
    assert document["cause"]["reason"] == "setbuild-pairings-unusable", document
    assert world.account.created == []


def test_a_rerun_onto_a_taken_playlist_warns_the_new_tracks_will_not_download(world, monkeypatch):
    two_acts()
    world.account.playlists["pl-1"].remove("t-moss-ext")
    world.catalogue.searches[("Moss Arc", "Tidewater Extended Mix")] = [
        Hit("t-moss-new", "Moss Arc", "Tidewater", version="Extended Mix")
    ]
    monkeypatch.setattr(sync_playlists, "taken_ids", lambda cfg: frozenset({"pl-1"}))
    code, again = two_acts()
    assert [w["code"] for w in again["warnings"]] == ["setbuild-pairings-taken"]


def _rerun_with_linden_one_away(world) -> dict:
    two_acts()
    world.pages[SET_B] = before_anchor("First Light - Linden")
    code, again = two_acts()
    assert code == int(ExitCode.OK), again
    return again


def test_a_rerun_reports_each_track_on_the_playlist_that_holds_it(world):
    """Review round two: the report reads the plan, never this run's ranking."""
    again = _rerun_with_linden_one_away(world)
    item = next(i for i in again["data"]["items"] if i["track"] == "Linden - First Light")
    assert (item["nearest"], item["playlist"]) == (1, "related")


def test_a_track_taken_off_by_hand_is_reported_on_neither_playlist(world):
    two_acts()
    world.account.playlists["pl-2"].remove("t-linden")
    code, again = two_acts()
    item = next(i for i in again["data"]["items"] if i["track"] == "Linden - First Light")
    assert item["playlist"] == from_sets.NOWHERE


def test_a_release_track_played_one_away_is_close_only(world):
    world.pages[SET_B] = page("set79_set_b.html").replace(
        "Track 2: Copper Sky - Fennel", "Track 2: Day Garden - Rowan Vale"
    )
    world.catalogue.searches[("Rowan Vale", "Day Garden Extended Mix")] = []
    world.catalogue.searches[("Rowan Vale", "Day Garden")] = [
        Row("t-mate", "Rowan Vale", "Day Garden", "rel-1")
    ]
    code, done = two_acts()
    assert code == int(ExitCode.OK), done
    assert "t-mate" in world.account.playlists["pl-1"]
    assert "t-mate" not in world.account.playlists["pl-2"]


def test_a_close_track_later_heard_only_two_away_stays_close_only(world):
    two_acts()
    for name, url in (("set79_set_a.html", SET_A), ("set79_set_b.html", SET_B)):
        world.pages[url] = before_anchor("Gap - Spacer", name, anchor="Copper Sky")
    world.catalogue.searches[("Spacer", "Gap Extended Mix")] = []
    world.catalogue.searches[("Spacer", "Gap")] = []
    code, again = two_acts()
    assert code == int(ExitCode.OK), again
    assert "t-fennel-ext" in world.account.playlists["pl-1"]
    assert "t-fennel-ext" not in world.account.playlists["pl-2"]


def test_a_track_refused_on_related_may_still_be_asked_for_on_close(world):
    world.account.unaddable.add("t-linden")
    two_acts()
    world.account.unaddable.clear()
    world.pages[SET_B] = before_anchor("First Light - Linden")
    code, again = two_acts()
    assert code == int(ExitCode.OK), again
    assert "t-linden" in world.account.playlists["pl-1"]


def test_two_sets_two_away_outrank_one_set_one_away():
    sets = [
        played_set("a", one("A", "Twice Far"), one("X", "Filler"), ANCHORED),
        played_set("b", ANCHORED, one("Y", "Filler Two"), one("A", "Twice Far")),
        played_set("c", one("C", "Once Near"), ANCHORED),
    ]
    order = [n.display for n in pairings.ranked(pairings.found_in(sets, *ANCHOR))]
    assert order.index("A - Twice Far") < order.index("C - Once Near")


def test_an_unidentified_entry_with_the_anchors_title_is_never_the_anchor():
    unknown = tracklists.played("? - Night Garden")
    assert not unknown.identified
    sets = [played_set("a", one("A", "Before"), unknown, one("B", "After"))]
    assert pairings.found_in(sets, *ANCHOR) == ()


def test_a_track_the_provider_refused_is_not_asked_for_again_on_a_rerun(world):
    world.account.unaddable.add("t-linden")
    two_acts()
    held = [pid for pid, members in world.account.playlists.items() if "t-linden" in members]
    assert held == []
    world.account.unaddable.clear()
    code, again = two_acts()
    assert code == int(ExitCode.OK), again
    assert all("t-linden" not in members for members in world.account.playlists.values())
    totals = again["data"]["totals"]["playlists"]
    assert totals["close"]["refused"] + totals["related"]["refused"] == 1


def test_a_track_not_known_to_have_landed_is_counted_apart_from_a_refused_one(world):
    """R-2941."""
    world.account.unsaid.add("t-linden")
    code, done = two_acts()
    assert code == int(ExitCode.OK), done
    applied = [one for one in done["data"]["totals"]["applied"].values() if one.get("unconfirmed")]
    assert [(one["refused"], one["unconfirmed"]) for one in applied] == [(0, 1)]
    code, again = two_acts()
    totals = again["data"]["totals"]["playlists"]
    assert totals["close"]["refused"] + totals["related"]["refused"] == 0


def test_a_playlist_whose_read_back_fails_records_none_refused_and_the_rerun_adds_nothing_twice(world):
    """R-2982."""
    world.account.unsaid.add("t-linden")
    world.account.read_back_fails = provider_failure(ConnectionError("lost"), "open the playlist")
    code, stopped = two_acts()
    assert code != int(ExitCode.OK)
    assert "whether 1 more track(s) were added is not known" in stopped["cause"]["message"]
    world.account.read_back_fails = None
    code, done = two_acts()
    assert code == int(ExitCode.OK), done
    totals = done["data"]["totals"]["playlists"]
    assert totals["close"]["refused"] + totals["related"]["refused"] == 0
    assert all(len(held) == len(set(held)) for held in world.account.playlists.values())


def test_a_music_folder_that_is_not_there_refuses_rather_than_calling_all_missing(world):
    music = Path(world.cfg.library.root) / world.cfg.library.music_dir
    for child in music.iterdir():
        child.unlink()
    music.rmdir()
    code, out = drive(ARGV)
    assert code != int(ExitCode.OK), out
    assert out["cause"]["reason"] == "library-root-absent", out
    assert world.account.created == []


# ── U1100: names either way round, and a track set79 does not list ──────────


def test_a_guessed_order_is_turned_round_when_only_the_other_order_is_owned(world, tmp_path):
    world.pages[SET_B] = page("set79_set_b.html").replace(
        "Track 3: Paper Moon - Quill", "Track 3: Quill - Paper Moon"
    )
    own(world.cfg, "Quill", "Paper Moon", tmp_path)
    code, done = two_acts()
    items = done["data"]["items"]
    item = next(i for i in items if "Paper Moon" in i["track"])
    assert (item["track"], item["library"]) == ("Quill - Paper Moon", from_sets.OWNED)


def test_a_guessed_order_the_library_cannot_tell_keeps_set79s_usual_order(world):
    world.pages[SET_B] = page("set79_set_b.html").replace(
        "Track 3: Paper Moon - Quill", "Track 3: Quill - Paper Moon"
    )
    code, done = two_acts()
    tracks = [i["track"] for i in done["data"]["items"]]
    assert "Paper Moon - Quill" in tracks and "Quill - Paper Moon" not in tracks


def test_a_decided_order_speaks_over_a_guessed_one_and_both_merge():
    guessed = Played("Copper Sky", "Fennel", either_way=True)
    sets = [
        played_set("a", guessed, ANCHORED),
        played_set("b", ANCHORED, one("Fennel", "Copper Sky")),
    ]
    (merged,) = pairings.ranked(pairings.found_in(sets, *ANCHOR))
    assert (merged.display, merged.sets, merged.either_way) == ("Fennel - Copper Sky", 2, False)


def _set79_not_listing(world, monkeypatch):
    pages = {url: text for url, text in world.pages.items() if "set79" not in url}

    def get(url: str) -> str:
        if url.startswith(set79.SITE):
            raise tracklists.NotFound(f"{url} did not answer (HTTP 404)")
        if url not in pages:
            raise tracklists.Unreachable(f"{url} did not answer (HTTP 503)")
        return pages[url]

    monkeypatch.setattr(from_sets, "page_getter", lambda cfg: get)
    return pages


def test_a_track_set79_does_not_list_is_said_beside_mixesdbs_sets(world, monkeypatch):
    _set79_not_listing(world, monkeypatch)
    refused = _asked(ARGV)
    shown = refused["cause"]["detail"]["shown"]
    assert shown["unread"] == [] and shown["not listed"][0].startswith("set79: ")
    assert "Sable" in json.dumps(refused)
    code, done = two_acts()
    assert [w["code"] for w in done["warnings"]] == ["setbuild-source-not-listed"]


def test_not_listed_with_no_other_sets_is_no_sets_never_sources_unread(world, monkeypatch):
    pages = _set79_not_listing(world, monkeypatch)
    pages[mixesdb.search_url(*ANCHOR)] = json.dumps({"query": {"search": []}})
    code, document = drive(ARGV)
    assert document["cause"]["reason"] == "setbuild-no-sets", document


def test_the_anchors_record_key_keeps_its_order_so_a_saved_record_still_matches():
    """Review round one: the order blind key is for merging only; records keep theirs."""
    anchor = from_sets.Anchor(*ANCHOR, owned=False)
    assert anchor.key == "rowan vale night garden"
    assert pairings.merge_key("Night Garden", "Rowan Vale") == pairings.merge_key(*ANCHOR)


def test_a_remix_anchor_is_never_read_from_the_originals_page():
    assert set79.track_urls("Rowan Vale", "Night Garden (Kestrel Remix)") == (
        set79.track_url("Night Garden (Kestrel Remix) - Rowan Vale"),
        set79.track_url("Rowan Vale - Night Garden (Kestrel Remix)"),
    )


def test_an_anchor_with_a_version_finds_set79s_page_without_it():
    urls = set79.track_urls("Rowan Vale", "Night Garden (Original Mix)")
    assert urls[2:] == set79.track_urls(*ANCHOR)
    pages = site()

    def get(url: str) -> str:
        if url not in pages:
            raise tracklists.NotFound(f"{url} did not answer (HTTP 404)")
        return pages[url]

    assert len(set79.read("Rowan Vale", "Night Garden (Original Mix)", get)) == 2


def test_a_guessed_order_the_catalogue_matches_only_turned_round_is_asked_for_so(world):
    world.pages[SET_B] = page("set79_set_b.html").replace(
        "Track 3: Paper Moon - Quill", "Track 3: Quill - Paper Moon"
    )
    world.catalogue.searches[("Paper Moon", "Quill Extended Mix")] = []
    world.catalogue.searches[("Paper Moon", "Quill")] = []
    world.catalogue.searches[("Quill", "Paper Moon")] = [Hit("t-quill", "Quill", "Paper Moon")]
    code, done = two_acts()
    assert code == int(ExitCode.OK), done
    item = next(i for i in done["data"]["items"] if "Paper Moon" in i["track"])
    assert (item["track"], item["remote_id"]) == ("Quill - Paper Moon", "t-quill")
    assert (item["asked_as"], item["library"]) == ("original", from_sets.MISSING)
    assert "t-quill" in world.account.playlists["pl-2"]


def test_a_turned_neighbour_keeps_the_library_state_it_was_marked_with(world, tmp_path):
    world.pages[SET_B] = page("set79_set_b.html").replace(
        "Track 3: Paper Moon - Quill", "Track 3: Quill - Paper Moon"
    )
    own(world.cfg, "Paper Moon", "Quill", tmp_path)
    world.catalogue.searches[("Paper Moon", "Quill Extended Mix")] = []
    world.catalogue.searches[("Paper Moon", "Quill")] = []
    world.catalogue.searches[("Quill", "Paper Moon")] = [Hit("t-quill", "Quill", "Paper Moon")]
    code, done = two_acts()
    item = next(i for i in done["data"]["items"] if "Paper Moon" in i["track"])
    assert (item["track"], item["library"]) == ("Quill - Paper Moon", from_sets.OWNED)


def test_a_decided_order_the_catalogue_cannot_match_is_never_turned_round(world):
    world.pages[SET_B] = page("set79_set_b.html").replace(
        "Track 3: Paper Moon - Quill", "Track 3: Paper Moon (Dub) - Quill"
    )
    world.catalogue.searches[("Quill", "Paper Moon Dub")] = []
    world.catalogue.searches[("Paper Moon", "Quill Dub")] = [
        Hit("t-wrong", "Paper Moon", "Quill", version="Dub")
    ]
    code, done = two_acts()
    item = next(i for i in done["data"]["items"] if "Paper Moon" in i["track"])
    assert item["track"] == "Quill - Paper Moon" and item["remote_id"] == ""


def test_a_set_row_whose_link_is_no_set_is_passed_over_and_none_at_all_is_layout_changed():
    text = page("set79_track.html")
    first = text.index('href="/tracklist/soundcloud.com/kestrel')
    moved = text[:first] + 'href="/dj/kestrel' + text[first + len('href="/tracklist/soundcloud.com/kestrel'):]
    assert [row.url for row in set79.set_rows(moved, "track")] == [SET_B]
    nowhere = text.replace('href="/tracklist/', 'href="/dj/')
    with pytest.raises(tracklists.LayoutChanged, match="no /tracklist/ link"):
        set79.set_rows(nowhere, "track")


def test_the_first_set_row_for_an_address_names_it_and_a_title_dates_an_undated_set():
    text = page("set79_track.html").replace(
        "<div class=\"set-row-dj\">Heron b2b Wren</div>", "<div class=\"set-row-dj\">Heron</div>"
    ).replace("Sunrise Session</div>", "Sunrise Session 2025-08-02</div>")
    text = text.replace("soundcloud.com/heron/sunrise-session#", "soundcloud.com/kestrel/live-at-harbour#")
    (row,) = set79.set_rows(text, "track")
    assert row.dj == "Kestrel"
    dated = set79.SetRow(SET_B, "Heron", "Sunrise Session 2025-08-02", "")
    assert set79.one_set(page("set79_set_b.html"), dated).date == "2025-08-02"


def test_an_entry_naming_no_artist_is_never_the_anchor():
    assert not pairings.is_anchor(Played("", "Night Garden"), *ANCHOR)


def test_a_refusal_for_unread_sources_never_names_one_that_does_not_list_the_track(world, monkeypatch):
    pages = _set79_not_listing(world, monkeypatch)
    for url in [u for u in pages if "mixesdb" in u]:
        del pages[url]
    code, document = drive(ARGV)
    assert document["cause"]["reason"] == "setbuild-sources-unread", document
    message = document["cause"]["message"]
    assert "mixesdb" in message and "set79" not in message


# ── U1111: a continue applies the plan its gate showed ──────────────────────


def _record(run_id: str) -> dict:
    return json.loads(gates.run_path(run_id).read_text())


def _continue(refused: dict, option: str = "apply") -> tuple[int, dict]:
    run_id = refused["run_id"]
    code, decided = drive(["run", "decide", run_id, GATE, option, "--actor", "a-person"])
    assert code == int(ExitCode.OK), decided
    return drive(["--run", run_id, *ARGV])


def test_a_continue_applies_the_shown_plan_when_the_searches_answer_otherwise(world, monkeypatch):
    refused = _asked(ARGV)
    shown = refused["cause"]["detail"]["shown"]
    searched = len(world.catalogue.searched_for)
    assert searched, "the planning run searched"
    # A minute later the provider answers otherwise: a row with nothing now has
    # a hit, a row with one hit now has many, and a resolved id moved.
    world.catalogue.searches[("Quill", "Paper Moon")] = [Hit("t-quill", "Quill", "Paper Moon")]
    world.catalogue.searches[("Fennel", "Copper Sky Extended Mix")] = [
        Hit(f"t-fennel-{n}", "Fennel", "Copper Sky", version="Extended Mix") for n in range(119)
    ]
    world.catalogue.searches[("Moss Arc", "Tidewater Extended Mix")] = [
        Hit("t-moss-moved", "Moss Arc", "Tidewater", version="Extended Mix")
    ]
    asked: list[str] = []
    monkeypatch.setattr(from_sets, "page_getter", lambda cfg: getter(world.pages, asked))
    code, done = _continue(refused)
    assert code == int(ExitCode.OK), done
    assert asked == [], "the continue reads no set page"
    assert len(world.catalogue.searched_for) == searched, "the continue searches nothing"
    assert world.catalogue.releases_asked_for == ["rel-1"], "nor reads the release again"
    account = world.account
    assert account.playlists["pl-1"] == ["t-anchor", "t-fennel-ext", "t-moss-ext"]
    assert account.playlists["pl-2"] == ["t-linden", "t-mate"]
    assert done["data"]["digest"] == shown["digest"]
    assert [x["track"] for x in done["data"]["totals"]["left_out"]] == ["Quill - Paper Moon"]
    assert done["data"]["totals"]["applied"]["close"]["added"] == 3


def test_a_continue_spends_no_call_on_a_set_page_even_while_the_gate_waits(world, monkeypatch):
    refused = _asked(ARGV)
    searched = len(world.catalogue.searched_for)
    asked: list[str] = []
    monkeypatch.setattr(from_sets, "page_getter", lambda cfg: getter(world.pages, asked))
    code, again = drive(["--run", refused["run_id"], *ARGV])
    assert code == int(ExitCode.DECISION_REQUIRED), again
    assert asked == [] and len(world.catalogue.searched_for) == searched
    assert again["cause"]["detail"]["shown"]["digest"] == refused["cause"]["detail"]["shown"]["digest"]
    assert from_sets.CHANGED not in again["cause"]["detail"]["shown"]


def test_a_write_set_changed_on_the_account_refuses_naming_the_playlist_and_track(world):
    # The first pass made both playlists while Moss Arc had no match.
    world.catalogue.searches[("Moss Arc", "Tidewater Extended Mix")] = []
    two_acts()
    assert world.account.playlists["pl-1"] == ["t-anchor", "t-fennel-ext"]
    world.catalogue.searches[("Moss Arc", "Tidewater Extended Mix")] = [
        Hit("t-moss-ext", "Moss Arc", "Tidewater", version="Extended Mix")
    ]
    refused = _asked(ARGV)
    playlists = refused["cause"]["detail"]["shown"]["playlists"]
    assert "Night Garden: reuse, add 1" in playlists
    # A person puts the track on by hand before the answer is continued.
    world.account.playlists["pl-1"].append("t-moss-ext")
    chunks = list(world.account.chunks)
    code, stale = _continue(refused)
    assert code == int(ExitCode.DECISION_STALE), stale
    changed = stale["cause"]["detail"]["shown"][from_sets.CHANGED]
    assert changed == ["Night Garden: no longer adds Moss Arc - Tidewater"]
    assert world.account.chunks == chunks, "nothing was written"


def test_a_playlist_another_run_made_meanwhile_is_named_and_nothing_is_made_twice(world):
    refused = _asked(ARGV)
    two_acts()  # another run makes both playlists before this one is continued
    code, stale = _continue(refused)
    assert code == int(ExitCode.DECISION_STALE), stale
    changed = stale["cause"]["detail"]["shown"][from_sets.CHANGED]
    assert "Night Garden: action was 'create', now 'reuse'" in changed
    assert "Night Garden: remote_id was '', now 'pl-1'" in changed
    assert "Night Garden related: no longer adds Linden - First Light" in changed
    assert world.account.created == ["Night Garden", "Night Garden related"]
    # Answered again over the moved plan, it adds nothing and makes nothing.
    code, done = _continue(stale)
    assert code == int(ExitCode.OK), done
    assert done["outcome"] == "no_op"
    assert world.account.created == ["Night Garden", "Night Garden related"]


def test_a_second_continue_with_no_new_answer_still_names_what_moved_since_the_answer(world):
    refused = _asked(ARGV)
    two_acts()  # another run makes both playlists before this one is continued
    code, first = _continue(refused)
    assert code == int(ExitCode.DECISION_STALE), first
    code, second = drive(["--run", refused["run_id"], *ARGV])
    assert code == int(ExitCode.DECISION_STALE), second
    named = second["cause"]["detail"]["shown"][from_sets.CHANGED]
    assert named == first["cause"]["detail"]["shown"][from_sets.CHANGED]
    assert "Night Garden: action was 'create', now 'reuse'" in named
    # The frozen record keeps only the answered write set and the one last offered.
    record = _record(refused["run_id"])["frozen"][GATE]["writes"]
    assert set(record) == {
        first["cause"]["detail"]["expected"], first["cause"]["detail"]["actual"]
    }


def test_a_run_recorded_with_no_frozen_plan_plans_again_and_still_refuses_a_changed_one(world):
    refused = _asked(ARGV)
    path = gates.run_path(refused["run_id"])
    record = _record(refused["run_id"])
    assert set(record["frozen"]) == {GATE}
    del record["frozen"]  # as a build before U1111 recorded it
    path.write_text(json.dumps(record))
    world.catalogue.searches[("Moss Arc", "Tidewater Extended Mix")] = [
        Hit("t-moss-moved", "Moss Arc", "Tidewater", version="Extended Mix")
    ]
    code, stale = _continue(refused)
    assert code == int(ExitCode.DECISION_STALE), stale
    assert world.account.created == [], "nothing unseen is written"
    # The moved plan is frozen now, so its answer applies what it showed.
    searched = len(world.catalogue.searched_for)
    code, done = _continue(stale)
    assert code == int(ExitCode.OK), done
    assert world.account.playlists["pl-1"] == ["t-anchor", "t-fennel-ext", "t-moss-moved"]
    assert len(world.catalogue.searched_for) == searched


@pytest.mark.parametrize("damage", [
    lambda held: held.update(version=from_sets.FROZEN_VERSION + 1),
    lambda held: held.update(anchor="someone else - another track"),
    lambda held: held.pop("picks"),
    lambda held: held["report"].pop("items"),
    lambda held: held["picks"][0].pop("remote_id"),
    lambda held: held.update(picks=None),
    lambda held: held["report"]["items"][0].pop("remote_id"),
    lambda held: held["report"]["totals"].pop("sets"),
    lambda held: held.update(warnings=["a warning that is no mapping"]),
    lambda held: held["picks"][1].update(remote_id=None),
    lambda held: held.update(writes=["not", "a", "map"]),
])
def test_a_frozen_plan_of_another_shape_is_planned_again_never_trusted(world, damage):
    refused = _asked(ARGV)
    path = gates.run_path(refused["run_id"])
    record = _record(refused["run_id"])
    damage(record["frozen"][GATE])
    path.write_text(json.dumps(record))
    searched = len(world.catalogue.searched_for)
    code, done = _continue(refused)
    assert code == int(ExitCode.OK), done
    assert len(world.catalogue.searched_for) > searched, "planned afresh"
    assert world.account.playlists["pl-1"] == ["t-anchor", "t-fennel-ext", "t-moss-ext"]


def test_a_left_out_rows_search_wording_is_not_in_the_digest(world):
    first = _asked(ARGV)["cause"]["detail"]["shown"]
    # The same row is left out for another reason: two hits in place of none,
    # each a version no tracklist named, so no loose pick takes either (U1147).
    world.catalogue.searches[("Quill", "Paper Moon")] = [
        Hit("t-quill-a", "Quill", "Paper Moon", version="VIP Mix"),
        Hit("t-quill-b", "Quill", "Paper Moon", version="Rework"),
    ]
    second = _asked(ARGV)["cause"]["detail"]["shown"]
    reasons = [line for line in (first["left out"], second["left out"])]
    assert reasons[0] != reasons[1], "the wording moved"
    assert first["digest"] == second["digest"]


def test_the_frozen_plan_rides_the_run_record_and_an_older_record_keeps_its_shape():
    state = gates.RunState(run_id="r1", verb="setbuild", created="2026-12-10T00:00:00Z")
    assert "frozen" not in state.to_json()
    state.frozen[GATE] = {"version": 1, "picks": [{"display": "x"}]}
    again = gates.RunState.from_json(json.loads(json.dumps(state.to_json())))
    assert again.frozen == state.frozen
    assert gates.RunState.from_json({**state.to_json(), "frozen": ["not", "a", "map"]}).frozen == {}


def test_differences_name_each_playlist_field_and_track_and_nothing_when_equal():
    picks = [from_sets.Pick("A - One", "close", "t-1"), from_sets.Pick("B - Two", "close", "t-2")]
    before = {"anchor": "k", "folder": "f:create:", "close": {
        "name": "N", "action": "create", "remote_id": "", "add": ["t-1", "t-2"]}, "related": {}}
    assert from_sets.differences(before, before, picks) == []
    after = {**before, "folder": "f:reuse:9", "close": {**before["close"], "add": ["t-2", "t-3"]}}
    assert from_sets.differences(before, after, picks) == [
        "the folder: was 'f:create:', now 'f:reuse:9'",
        "N: now adds t-3",
        "N: no longer adds A - One",
    ]
    turned = {**before, "close": {**before["close"], "add": ["t-2", "t-1"]}}
    assert from_sets.differences(before, turned, picks) == ["N: adds the same tracks in another order"]
    assert from_sets.differences(before, {**before, "kind": "other"}, picks) == [
        "the write set, in a field this build does not name"
    ]


# ── U1147: 1001tracklists from saved pages, loose picks, the shortest spelling ──

SAVED_C = FIXTURES / "tl1001_set_c.html"
SAVED_D = FIXTURES / "tl1001_set_d.html"
STUB = FIXTURES / "tl1001_stub.html"
SAVED_ARGV = [*ARGV, "--saved-pages", str(SAVED_C), "--saved-pages", str(SAVED_D)]

#: The searches the saved sets add: a featured artist row, a title on two releases.
LOOSE_SEARCHES = {
    # The full credit's search finds nothing, so the row reaches the loose pick:
    # a credit it answers is matched strictly since U1164 (the test below).
    ("Thistle feat. Ivy Rook", "Lantern Extended Mix"): [],
    ("Thistle feat. Ivy Rook", "Lantern"): [],
    ("Thistle", "Lantern"): [
        Hit("t-lantern-vip", "Thistle, Ivy Rook", "Lantern", version="VIP Mix"),
        Hit("t-lantern-comp", "Thistle, Ivy Rook", "Lantern", version="Extended Mix",
            album="Harbour Essentials Vol. 3"),
        Hit("t-lantern", "Thistle, Ivy Rook", "Lantern"),
        Hit("t-lantern-ext", "Thistle, Ivy Rook", "Lantern", version="Extended Mix",
            album="Lantern"),
    ],
    ("Birch", "Low Tide Extended Mix"): [
        Hit("t-birch-comp", "Birch", "Low Tide", version="Extended Mix",
            album="Club Essentials Vol. 3"),
        Hit("t-birch", "Birch", "Low Tide", version="Extended Mix", album="Low Tide"),
    ],
    ("Birch", "Low Tide"): [
        Hit("t-birch-comp", "Birch", "Low Tide", version="Extended Mix",
            album="Club Essentials Vol. 3"),
        Hit("t-birch-rework", "Birch", "Low Tide", version="2024 Rework"),
        Hit("t-birch", "Birch", "Low Tide", version="Extended Mix", album="Low Tide"),
    ],
}


@pytest.fixture
def saved(world):
    """The world with the saved sets' searches answering."""
    world.catalogue.searches.update(LOOSE_SEARCHES)
    return world


def _saved_acts(argv: list[str], option: str = "apply") -> tuple[dict, int, dict]:
    refused = _asked(argv)
    run_id = refused["run_id"]
    code, decided = drive(["run", "decide", run_id, GATE, option, "--actor", "a-person"])
    assert code == int(ExitCode.OK), decided
    code, done = drive(["--run", run_id, *argv])
    return refused, code, done


def test_a_saved_page_with_schema_markup_is_read_in_order_and_a_script_is_not():
    (one_set,) = tracklists1001.read_saved([SAVED_C])
    assert one_set.source == tracklists.ONE001
    assert one_set.dj == "Marlow"
    assert one_set.date == "2025-11-02"
    assert one_set.title == "Marlow @ Quay Session, Harbour Hall 2025-11-02"
    assert one_set.url.startswith(tracklists1001.SITE + "/tracklist/")
    assert [t.display for t in one_set.tracks[:5]] == [
        "Alder Bloom - Salt Road", "Fennel - Copper Sky", "Rowan Vale - Night Garden (Dub Mix)",
        "Birch - Low Tide", "Thistle feat. Ivy Rook - Lantern",
    ]
    assert not one_set.tracks[5].identified, "ID - ID is unidentified"
    assert len(one_set.tracks) == 6, "a script's template is no track"


def test_a_saved_page_without_schema_markup_is_read_by_its_track_values():
    (one_set,) = tracklists1001.read_saved([SAVED_D])
    assert one_set.dj == "Wren" and one_set.date == "2025-12-01"
    assert one_set.url == "saved page tl1001_set_d.html"
    assert [t.display for t in one_set.tracks] == [
        "Fennel - Copper Sky", "Rowan Vale - Night Garden (Extended Mix)",
        "Cedar Line - Glass Harbour",
    ]


def test_a_folder_of_saved_pages_is_read_in_name_order(tmp_path):
    for fixture in (SAVED_D, SAVED_C):
        (tmp_path / fixture.name).write_text(fixture.read_text(encoding="utf-8"), encoding="utf-8")
    (tmp_path / "notes.txt").write_text("not a page", encoding="utf-8")
    sets = tracklists1001.read_saved([tmp_path])
    assert [s.dj for s in sets] == ["Marlow", "Wren"]


@pytest.mark.parametrize("bad", ["stub", "missing", "empty folder"])
def test_a_stub_an_unreadable_file_or_no_page_is_named_never_no_sets(bad, tmp_path):
    paths = {"stub": [STUB], "missing": [tmp_path / "gone.html"], "empty folder": [tmp_path]}[bad]
    reader = tracklists1001.reader(paths)
    (answer,) = tracklists.read_sources(*ANCHOR, getter({}), {tracklists.ONE001: reader})
    assert answer.failure in tracklists.UNREAD
    assert answer.failure == (tracklists.LAYOUT if bad == "stub" else tracklists.UNREACHABLE)
    assert answer.sets == ()
    if bad == "stub":
        assert "signed in browser" in answer.why and STUB.name in answer.why


def test_the_saved_source_never_asks_the_page_getter_for_anything():
    asked: list[str] = []
    anchor = from_sets.Anchor(*ANCHOR, owned=False)
    readers = from_sets.readers(anchor, saved=(SAVED_C,))
    assert list(readers) == [tracklists.SET79, tracklists.MIXESDB, tracklists.ONE001]
    answers = tracklists.read_sources(
        *ANCHOR, getter({}, asked), {tracklists.ONE001: readers[tracklists.ONE001]}
    )
    assert answers[0].sets and asked == []
    assert tracklists.ONE001 not in from_sets.readers(anchor), "asked only with saved pages"


def test_saved_pages_without_from_sets_are_refused(world):
    code, document = drive(["setbuild", "--unowned", LABEL, "--key", "8A",
                            "--saved-pages", str(SAVED_C)])
    assert code == int(ExitCode.PRECONDITION), document
    assert document["cause"]["reason"] == "setbuild-saved-pages-unused"


def test_a_track_beside_the_anchor_in_every_source_ranks_first_with_its_count(saved):
    refused = _asked(SAVED_ARGV)
    shown = refused["cause"]["detail"]["shown"]
    assert shown["ranking"][0].startswith("Fennel - Copper Sky (4 set(s)"), shown["ranking"]
    sets = json.dumps(shown["sets"])
    assert "Marlow" in sets and "Wren" in sets and "1001tracklists" in sets


def test_every_mix_of_the_anchors_release_finds_its_set():
    sets = tracklists1001.read_saved([SAVED_C, SAVED_D])
    found = pairings.found_in(sets, *ANCHOR)
    assert [f.position for f in found] == [3, 2], "the Dub Mix and the Extended Mix both count"


def test_a_featured_artist_row_is_picked_loosely_and_shown_on_the_gate(saved):
    refused, code, done = _saved_acts(SAVED_ARGV)
    loose = refused["cause"]["detail"]["shown"]["loose picks"]
    lantern = next(line for line in loose if line.startswith("Thistle feat. Ivy Rook - Lantern"))
    assert "picked Thistle, Ivy Rook - Lantern (Extended Mix), on Lantern" in lantern
    assert "Harbour Essentials Vol. 3" in lantern, "the compilation copy is shown as the other"
    assert "VIP" not in lantern, "a VIP is never a loose match"
    assert code == int(ExitCode.OK), done
    related = world_playlist(saved, "Night Garden related")
    assert "t-lantern-ext" in related and "t-lantern-vip" not in related
    item = next(i for i in done["data"]["items"] if i["track"].startswith("Thistle"))
    assert item["matched"] == "loose" and item["picked"].startswith("picked Thistle")


def test_a_title_on_two_releases_is_picked_off_the_compilation_and_shown(saved):
    refused, code, done = _saved_acts(SAVED_ARGV)
    loose = refused["cause"]["detail"]["shown"]["loose picks"]
    birch = next(line for line in loose if line.startswith("Birch - Low Tide"))
    assert "picked Birch - Low Tide (Extended Mix), on Low Tide" in birch
    assert "Rework" not in birch
    assert "t-birch" in world_playlist(saved, "Night Garden")
    assert "t-birch-comp" not in world_playlist(saved, "Night Garden")


def test_an_aborted_gate_writes_no_loose_pick(saved):
    _refused, code, done = _saved_acts(SAVED_ARGV, "abort")
    assert code == int(ExitCode.OK), done
    assert saved.account.created == [] and saved.account.chunks == []


def test_a_loose_pick_is_in_the_digest_so_a_changed_one_is_named(saved):
    first = _asked(SAVED_ARGV)
    saved.catalogue.searches[("Thistle", "Lantern")] = []
    second = _asked(SAVED_ARGV)
    assert first["cause"]["detail"]["shown"]["digest"] != second["cause"]["detail"]["shown"]["digest"]


def test_a_row_a_person_rejected_in_review_is_never_picked_loosely(saved, monkeypatch):
    from cratekit.intake import candidates

    real = candidates.settled

    def settled(items, wanted):
        # Only the tracklist's own spelling is answered, never the loose one.
        if wanted.artist == "Thistle feat. Ivy Rook":
            return candidates.Proposal(wanted, candidates.REJECTED, "a person rejected it")
        return real(items, wanted)

    monkeypatch.setattr(candidates, "settled", settled)
    refused = _asked(SAVED_ARGV)
    loose = refused["cause"]["detail"]["shown"]["loose picks"]
    assert not any(line.startswith("Thistle") for line in loose)


def test_an_owned_anchor_no_source_finds_in_full_is_asked_by_its_first_artist(world, tmp_path):
    own(world.cfg, "Rowan Vale & Cove", "Night Garden (Extended Mix)", tmp_path, key="8A")
    full = ["setbuild", "--from-sets", "--named", "Rowan Vale & Cove - Night Garden"]
    refused = _asked(full)
    said = json.dumps(refused)
    assert "Kestrel" in said and "Sable" in said
    detail = refused["cause"]["detail"]
    assert detail["shown"]["asked as"] == "Rowan Vale - Night Garden"


@pytest.mark.parametrize(("artist", "title", "short"), [
    ("Rowan Vale & Cove", "Night Garden (Extended Mix)", ("Rowan Vale", "Night Garden")),
    ("Rowan Vale feat. Ivy Rook", "Night Garden", ("Rowan Vale", "Night Garden")),
    ("Rowan Vale", "Night Garden (feat. Ivy Rook)", ("Rowan Vale", "Night Garden")),
    ("Rowan Vale", "Night Garden", None),
])
def test_the_shortest_spelling_is_the_first_artist_and_the_bare_title(artist, title, short):
    got = from_sets.shortest(from_sets.Anchor(artist, title, owned=True))
    assert (None if got is None else (got.artist, got.title)) == short


def test_an_unowned_anchor_is_never_asked_by_a_shorter_spelling():
    assert from_sets.shortest(from_sets.Anchor("A & B", "T (Dub)", owned=False)) is None


@pytest.mark.parametrize(("version", "expected"), [("", "t-ext"), ("Dub", "t-dub")])
def test_a_loose_pick_takes_the_named_version_else_the_extended_mix(version, expected):
    def cand(ref, version, album=""):
        track = SimpleNamespace(ref=ref, artist="Fennel", title="Copper Sky", version=version)
        return SimpleNamespace(track=track, album=album)

    found = loose.pick("Fennel", "Copper Sky", version, [
        cand("t-orig", ""), cand("t-vip", "VIP"), cand("t-dub", "Dub"), cand("t-ext", "Extended Mix"),
    ])
    assert found is not None and found.pick.ref == expected
    assert "t-vip" not in [o.ref for o in found.others]


def test_a_loose_pick_needs_the_title_and_the_first_artist():
    def cand(ref, artist, title):
        return SimpleNamespace(track=SimpleNamespace(ref=ref, artist=artist, title=title,
                                                     version=""), album="")

    assert loose.pick("Fennel", "Copper Sky", "", [cand("x", "Fennel", "Copper Skyline")]) is None
    assert loose.pick("Fennel", "Copper Sky", "", [cand("x", "Other", "Copper Sky")]) is None
    assert loose.pick("Fennel feat. Ivy", "Copper Sky", "", [
        cand("x", "Ivy & Fennel", "Copper Sky (feat. Ivy)")
    ]).pick.ref == "x"


def world_playlist(world, name: str) -> list[str]:
    """The tracks the fake account's playlist named ``name`` holds."""
    at = world.account.created.index(name)
    return world.account.playlists[f"pl-{at + 1}"]


# ── U1147, review round one ─────────────────────────────────────────────────


def test_a_loose_pick_a_person_rejected_under_its_short_spelling_is_never_picked(saved):
    """Driven through the real review store: rejected as ``Thistle - Lantern``."""
    from cratekit.core import review
    from cratekit.intake import candidates

    wanted = from_sets.wanted_for("Thistle", "Lantern", "", 1)
    with review.open_store(config.load()) as items:
        answer = candidates.read_answer(wanted, tuple(LOOSE_SEARCHES[("Thistle", "Lantern")]))
        proposal = candidates.propose(items, wanted, answer, handler_key="intake")
        assert proposal.item_id
        review.resolve(items, proposal.item_id, review.Verdict.REJECTED, actor="a-person")
    refused = _asked(SAVED_ARGV)
    loose_lines = refused["cause"]["detail"]["shown"]["loose picks"]
    assert not any(line.startswith("Thistle") for line in loose_lines), loose_lines


def test_a_title_tail_naming_another_cut_than_its_version_is_never_picked():
    def cand(ref, title, version):
        track = SimpleNamespace(ref=ref, artist="Birch", title=title, version=version)
        return SimpleNamespace(track=track, album="")

    found = loose.pick("Birch", "Low Tide", "", [
        cand("t-vip", "Low Tide (VIP)", "Extended Mix"),
        cand("t-rework", "Low Tide (2024 Rework)", "Extended Mix"),
        cand("t-ext", "Low Tide (Extended Mix)", "Extended Mix"),
    ])
    assert found is not None and found.pick.ref == "t-ext" and found.others == ()


def test_a_candidate_with_no_identifier_is_never_picked_loosely():
    def cand(ref, title):
        track = SimpleNamespace(ref=ref, artist="Birch", title=title, version="Extended Mix")
        return SimpleNamespace(track=track, album="")

    found = loose.pick("Birch", "Low Tide", "", [cand("", "Low Tide"), cand("t-ext", "Low Tide")])
    assert found is not None and found.pick.ref == "t-ext" and found.others == ()
    assert loose.pick("Birch", "Low Tide", "", [cand("", "Low Tide")]) is None


def test_a_featured_artist_written_as_a_version_is_no_version():
    assert loose.named_version("Lantern", "feat. Ivy Rook") == ""
    assert loose.named_version("Lantern (feat. Ivy Rook)", "") == ""
    assert loose.named_version("Lantern", "Dub") == "Dub"


def test_only_a_tracks_own_name_is_read_never_a_nested_items_or_a_second_one():
    text = (
        '<div itemprop="tracks" itemscope>'
        '<span itemprop="byArtist" itemscope><meta itemprop="name" content="Alder"></span>'
        '<meta itemprop="name" content="Alder - Salt Road">'
        '<meta itemprop="name" content="Not - This One"></div>'
    )
    played_set = tracklists1001.read_page(text, "page.html")
    assert [t.display for t in played_set.tracks] == ["Alder - Salt Road"]


def test_the_same_page_saved_twice_is_one_set(tmp_path):
    for name in ("Marlow.html", "Marlow (1).html"):
        (tmp_path / name).write_text(SAVED_C.read_text(encoding="utf-8"), encoding="utf-8")
    assert len(tracklists1001.read_saved([tmp_path])) == 1


def test_a_short_spelling_still_asks_the_sites_when_saved_pages_found_the_anchor(saved, tmp_path):
    own(saved.cfg, "Rowan Vale & Cove", "Night Garden (Extended Mix)", tmp_path, key="8A")
    argv = ["setbuild", "--from-sets", "--named", "Rowan Vale & Cove - Night Garden",
            "--saved-pages", str(SAVED_C)]
    refused = _asked(argv)
    shown = refused["cause"]["detail"]["shown"]
    assert shown["asked as"] == "Rowan Vale - Night Garden"
    sets = json.dumps(shown["sets"])
    assert "Kestrel" in sets and "Marlow" in sets, "the sites' sets and the saved page's both"


# ── U1147, review round two ─────────────────────────────────────────────────


def _typed_into_review(saved, tmp_path, line: str = "Thistle - Lantern"):
    """``intake missing`` over a typed list, so the line is a review item."""
    from cratekit.core import review
    from cratekit.intake import candidates

    typed = tmp_path / "typed.txt"
    typed.write_text(line + "\n", encoding="utf-8")
    drive(["intake", "missing", "--list", str(typed)])
    with review.open_store(saved.cfg) as store:
        (item,) = list(review.list_items(store, queue=candidates.QUEUE, include_resolved=True).items)
    return item


def _loose_lines(argv=SAVED_ARGV) -> list[str]:
    return [x for x in _asked(argv)["cause"]["detail"]["shown"]["loose picks"]
            if x.startswith("Thistle")]


def test_a_short_spelling_accepted_in_review_is_the_pick_and_written(saved, tmp_path):
    item = _typed_into_review(saved, tmp_path)
    code, _ = drive(["review", "resolve", item.item_id, "--verdict", "accepted",
                     "--option", "t-lantern-ext"])
    assert code == int(ExitCode.OK)
    (line,) = _loose_lines()
    assert "accepted in review as" in line, line
    _refused, code, done = _saved_acts(SAVED_ARGV)
    assert code == int(ExitCode.OK), done
    assert "t-lantern-ext" in world_playlist(saved, "Night Garden related")


def test_a_short_spelling_waiting_in_review_still_gets_its_loose_pick(saved, tmp_path):
    _typed_into_review(saved, tmp_path)
    (line,) = _loose_lines()
    assert line.endswith("on Lantern") or "picked Thistle, Ivy Rook - Lantern (Extended Mix)" in line


def test_the_short_extended_spelling_rejected_in_review_is_never_picked(saved, tmp_path):
    saved.catalogue.searches[("Thistle", "Lantern Extended Mix")] = LOOSE_SEARCHES[("Thistle", "Lantern")]
    item = _typed_into_review(saved, tmp_path, "Thistle - Lantern (Extended Mix)")
    code, _ = drive(["review", "resolve", item.item_id, "--verdict", "rejected"])
    assert code == int(ExitCode.OK)
    assert _loose_lines() == []


def test_a_saved_page_crediting_the_full_spelling_counts_after_the_short_re_read(world, tmp_path):
    own(world.cfg, "Rowan Vale", "Night Garden (feat. Ivy Rook) (Extended Mix)", tmp_path, key="8A")
    page_file = tmp_path / "full.html"
    page_file.write_text(SAVED_C.read_text(encoding="utf-8").replace(
        "Rowan Vale - Night Garden (Dub Mix)", "Rowan Vale - Night Garden (feat. Ivy Rook) (Extended Mix)"
    ), encoding="utf-8")
    refused = _asked(["setbuild", "--from-sets", "--named",
                      "Rowan Vale - Night Garden (feat. Ivy Rook) (Extended Mix)",
                      "--saved-pages", str(page_file)])
    shown = refused["cause"]["detail"]["shown"]
    assert shown["asked as"] == "Rowan Vale - Night Garden"
    sets = json.dumps(shown["sets"])
    assert "Kestrel" in sets and "Marlow" in sets


def test_two_pages_sharing_a_canonical_link_that_is_no_tracklist_stay_two(tmp_path):
    root = '<link rel="canonical" href="https://www.1001tracklists.com/">'
    for name, dj in (("a.html", "Marlow"), ("b.html", "Wren")):
        (tmp_path / name).write_text(
            f"<html><head>{root}<title>{dj} @ Room 2025-01-01</title></head><body>"
            '<span class="trackValue">Fennel - Copper Sky</span></body></html>', encoding="utf-8")
    assert [s.dj for s in tracklists1001.read_saved([tmp_path])] == ["Marlow", "Wren"]


def test_a_title_tail_spelling_the_same_cut_short_is_still_picked():
    track = SimpleNamespace(ref="t-ext", artist="Birch", title="Low Tide (Extended)",
                            version="Extended Mix")
    found = loose.pick("Birch", "Low Tide", "", [SimpleNamespace(track=track, album="")])
    assert found is not None and found.pick.ref == "t-ext"


def test_a_featured_credit_the_catalogue_bills_as_artists_is_matched_strictly(saved):
    """U1164: ``feat. Ivy Rook`` against ``Thistle, Ivy Rook`` is one artist set, no loose pick."""
    saved.catalogue.searches[("Thistle feat. Ivy Rook", "Lantern Extended Mix")] = [
        Hit("t-lantern-ext", "Thistle, Ivy Rook", "Lantern", version="Extended Mix")
    ]
    refused, code, _done = _saved_acts(SAVED_ARGV)
    assert code == int(ExitCode.OK)
    loose_lines = refused["cause"]["detail"]["shown"]["loose picks"]
    assert not any(line.startswith("Thistle") for line in loose_lines), loose_lines
    assert "t-lantern-ext" in world_playlist(saved, "Night Garden related")


# R-2966: a pairing playlist served stale is never read as tracks a person took off


@pytest.mark.parametrize("remote_id", ["pl-1", "pl-2"])
def test_a_pairing_playlist_served_stale_refuses_and_writes_nothing(world, monkeypatch, remote_id):
    two_acts()
    account = world.account
    count = 58 - len(account.playlists[remote_id])
    provider = lagged(world.cfg, monkeypatch, account, remote_id, before=count)
    before = ({one: list(held) for one, held in account.playlists.items()}, list(account.added))
    code, refused = drive(ARGV)
    assert code == int(ExitCode.UPSTREAM_UNAVAILABLE), refused
    said_stale(refused["cause"], "run crate setbuild --from-sets again")
    assert (account.playlists, account.added) == before
    provider.served_first, provider.reads = None, 0
    _asked(ARGV)
    assert provider.reads == 1, "a whole playlist asked for more than its own read"
    totals = two_acts("abort")[1]["data"]["totals"]["playlists"]
    assert (totals["close"]["taken_off"], totals["related"]["taken_off"]) == (0, 0)
