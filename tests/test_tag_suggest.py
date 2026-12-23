"""U114: ``crate tag suggest`` offers a genre for a row with none, behind one gate.

The rules, pure; the plan against a disposable database and real containers;
then the verb through the real dispatcher, both acts, the acknowledgment, the
stale digest, and file and row agreeing after the write. D1 applies.
"""

from __future__ import annotations

import hashlib
import shutil
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import quote_plus

import pytest

from cratekit.adopt import collection
from cratekit.cli import gates, registry
from cratekit.core import active_taxonomy, config, locations, rb_writer, session, tags, taxonomy
from cratekit.core.cause import refuse
from cratekit.core.exit_codes import ExitCode
from cratekit.tagging import published, rows, searchers, suggest, suggest_cli
from cratekit.tagging.tag import SearchHit, SourceAnswer
from tests import test_tag_rows as _rows_suite
from tests._beside_a_rehearsal import assert_said_to_have_moved, watched
from tests.cli_drive import drive
from tests.test_outbound_workers import _less_work as _less_work  # noqa: PLC0414
from tests.test_rb_writer_db import _build_disposable_database, _row

# The row verb's fixtures, shared rather than copied: the machine, its
# acknowledgment, the synthesized container, and the four autouse seams.
machine = _rows_suite.machine
acknowledged = _rows_suite.acknowledged
silence = _rows_suite.silence
_release_process_locks = _rows_suite._release_process_locks
_field_policies = _rows_suite._field_policies
_reader_cache = _rows_suite._reader_cache
_platform_seams = _rows_suite._platform_seams
_content = _rows_suite._content
_genre_of = _rows_suite._genre_of
acts, decided, opened = _rows_suite.acts, _rows_suite.decided, _rows_suite.opened

DECLARED = taxonomy.default_taxonomy()
VERB = ["tag", "suggest"]
GATE = suggest_cli.CONFIRM_GATE

MELODIC = "Melodic House"
DEEP = "Deep House"
PROGRESSIVE = "Progressive House"
#: Declared by the taxonomy and given no lookup row here.
AFRO = "Afro House"
#: A word adoption routes and the taxonomy does not name exactly.
LOOSE = "Dance"
#: A word the shipped taxonomy calls too coarse to be a final genre.
COARSE = next(word for word in DECLARED.fallback.too_coarse_as_source if word)

LOOKUPS = (MELODIC, DEEP, PROGRESSIVE, LOOSE, COARSE)

#: The two rows ``_build_disposable_database`` seeds. They record no path.
BASELINE = 2

ABSENT = object()


@dataclass(frozen=True)
class Track:
    """One row to seed and the file it names, under ``folder`` by ``artist``."""

    content_id: str
    row: str = ""
    file: object = ""
    artist: str = ""
    folder: str = "inbox"
    deleted: bool = False


def _genre_ids() -> dict[str, str]:
    return {name: str(ordinal) for ordinal, name in enumerate(LOOKUPS, start=100)}


def _file(cfg: config.Config, track: Track) -> Path:
    return Path(cfg.library.root) / "Music" / track.folder / f"track-{track.content_id}.flac"


def build(cfg: config.Config, silence: Path, *tracks: Track) -> dict[str, Path]:
    """A disposable database holding ``tracks``, each with the file it names."""
    from pyrekordbox.db6 import tables
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session

    db_path = Path(cfg.library.db_path)
    _build_disposable_database(db_path, with_tag_category=False)
    ids = _genre_ids()
    artists: dict[str, str] = {}
    paths: dict[str, Path] = {}
    engine = create_engine(f"sqlite:///{db_path}")
    with Session(engine) as db_session:
        for name, genre_id in ids.items():
            db_session.add(_row(tables.DjmdGenre, ID=genre_id, Name=name))
        for track in tracks:
            if track.artist and track.artist not in artists:
                artists[track.artist] = str(500 + len(artists))
                db_session.add(
                    _row(tables.DjmdArtist, ID=artists[track.artist], Name=track.artist)
                )
            path = _file(cfg, track)
            path.parent.mkdir(parents=True, exist_ok=True)
            if track.file is not ABSENT:
                shutil.copyfile(silence, path)
                if track.file:
                    assert tags.write_tags(path, {"genre": str(track.file)})
            paths[track.content_id] = path
            db_session.add(_row(
                tables.DjmdContent, ID=track.content_id, Title=f"track {track.content_id}",
                ArtistID=artists.get(track.artist), GenreID=ids.get(track.row), BPM=12400,
                Rating=3, Commnt="a comment a person typed",
                rb_local_deleted=1 if track.deleted else 0,
                FolderPath=locations.location_url(path),
            ))
        db_session.commit()
    engine.dispose()
    collection.reset_cache()
    return paths


def _bytes(paths: dict[str, Path]) -> dict[str, str]:
    return {key: hashlib.sha256(path.read_bytes()).hexdigest() for key, path in paths.items()}


def _planned(cfg: config.Config, **kwargs) -> suggest.SuggestPlan:
    with opened(cfg) as db:
        return suggest.plan_suggestions(cfg, db, active_taxonomy.load(cfg), **kwargs)


def _item(plan: suggest.SuggestPlan, content_id: str) -> suggest.Item:
    (found,) = [item for item in plan.items if item.content_id == content_id]
    return found


def _artist_of_eight(genre: str = MELODIC) -> list[Track]:
    """Eight tracks by one artist, all one genre, in a folder of their own."""
    return [Track(f"2{n}", genre, genre, artist="The Artist", folder="one") for n in range(8)]


def _labelled(*genres: str) -> list[Track]:
    """Rows 30 on carrying ``genres`` in folder ``label``, an artist each, and blank row 10."""
    return [
        *(Track(f"3{n}", g, g, artist="abcd"[n], folder="label") for n, g in enumerate(genres)),
        Track("10", artist="e", folder="label"),
    ]


class _Lookup:
    """A catalogue that answers from a table and counts what it was asked."""

    def __init__(self, answers: dict[str, suggest.Asked]):
        self.answers = answers
        self.asked: list[tuple[str, str, str]] = []

    def __call__(self, artist: str, title: str, isrc: str) -> suggest.Asked:
        self.asked.append((artist, title, isrc))
        return self.answers.get(title, suggest.Asked(suggest.DECLINED))


# 1. The rules


@pytest.mark.parametrize(
    ("weight", "total", "band"),
    [
        (16, 16, suggest.HIGH),
        (6, 6, suggest.HIGH),
        (5, 5, suggest.MEDIUM),
        (8, 10, suggest.HIGH),
        (7, 10, suggest.MEDIUM),
        (6, 10, suggest.MEDIUM),
        (5, 10, suggest.LOW),
        (2, 2, suggest.LOW),
        (3, 3, suggest.MEDIUM),
        (0, 4, suggest.NONE),
        (0, 0, suggest.NONE),
    ],
)
def test_the_band_is_the_share_over_enough_votes(weight, total, band):
    assert suggest.band_of(weight, total) == band


def test_only_a_genre_adoption_files_by_its_exact_name_is_suggestable():
    assert suggest.suggestable(DECLARED, MELODIC)
    assert suggest.suggestable(DECLARED, AFRO)
    for word in (LOOSE, COARSE, "", "Zydeco Polka Fusion"):
        assert not suggest.suggestable(DECLARED, word), word


def test_an_undeclared_word_lowers_the_agreement_and_is_never_suggested():
    genre, band, options = suggest.weigh(DECLARED, {LOOSE: 5, DEEP: 5})
    assert (genre, options) == (DEEP, (DEEP,))
    assert band == suggest.LOW
    assert suggest.weigh(DECLARED, {LOOSE: 9, COARSE: 3}) == ("", suggest.NONE, ())


def test_a_tie_between_declared_genres_is_a_split_with_no_default():
    assert suggest.weigh(DECLARED, {MELODIC: 2, DEEP: 2, LOOSE: 4}) == (
        "", suggest.SPLIT, (DEEP, MELODIC),
    )


# 2. The plan


def test_an_artist_with_eight_tracks_all_melodic_house_suggests_it_high(machine, silence):
    build(machine, silence, *_artist_of_eight(), Track("10", artist="The Artist"))
    item = _item(_planned(machine), "10")
    assert (item.genre, item.band, item.action) == (MELODIC, suggest.HIGH, suggest.WRITE)
    assert item.votes == ((MELODIC, 8 * suggest.ARTIST_WEIGHT),)
    assert item.genre_id == _genre_ids()[MELODIC] and item.reason == ""


def test_a_folder_that_splits_evenly_offers_both_genres_and_no_default(machine, silence):
    build(machine, silence, *_labelled(MELODIC, MELODIC, DEEP, DEEP))
    plan = _planned(machine)
    item = _item(plan, "10")
    assert (item.genre, item.band, item.options) == ("", suggest.SPLIT, (DEEP, MELODIC))
    assert (item.action, item.reason) == (suggest.LEAVE, suggest.TIED)
    assert plan.writes == ()


def test_a_neighbour_by_the_artist_in_the_same_folder_votes_once_at_the_artist_weight(
    machine, silence
):
    build(
        machine, silence, Track("30", DEEP, DEEP, artist="a", folder="label"),
        Track("10", artist="a", folder="label"),
    )
    assert _item(_planned(machine), "10").votes == ((DEEP, suggest.ARTIST_WEIGHT),)


def test_the_artist_outweighs_the_folder(machine, silence):
    build(
        machine, silence,
        Track("30", DEEP, DEEP, artist="a", folder="elsewhere"),
        Track("31", DEEP, DEEP, artist="a", folder="elsewhere"),
        Track("32", MELODIC, MELODIC, artist="b", folder="label"),
        Track("33", MELODIC, MELODIC, artist="c", folder="label"),
        Track("34", MELODIC, MELODIC, artist="d", folder="label"),
        Track("10", artist="A ", folder="label"),
    )
    item = _item(_planned(machine), "10")
    assert item.votes == ((DEEP, 4), (MELODIC, 3))
    assert (item.genre, item.band) == (DEEP, suggest.LOW)


def test_a_row_whose_file_carries_a_genre_its_row_lacks_votes_with_the_files_word(
    machine, silence
):
    build(
        machine, silence, *[Track(f"3{n}", "", DEEP, artist="a", folder="x") for n in range(3)],
        Track("10", artist="a", folder="y"),
    )
    plan = _planned(machine)
    assert plan.counts[suggest.FILE_HAS_GENRE] == 3
    item = _item(plan, "10")
    assert item.votes == ((DEEP, 3 * suggest.ARTIST_WEIGHT),)
    assert (item.genre, item.band) == (DEEP, suggest.HIGH)


def test_a_row_held_out_or_picked_is_not_looked_up(machine, silence):
    build(machine, silence, Track("10"), Track("11"), Track("12"))
    lookup = _Lookup({})
    with suggest.KeptCatalogue(machine, lookup) as kept:
        _planned(machine, catalogue=kept, leave=["10"], chosen={"11": DEEP})
    assert [title for _artist, title, _isrc in lookup.asked] == ["track 12"]


def test_a_catalogue_answer_outside_the_taxonomy_is_never_suggested(machine, silence):
    build(machine, silence, Track("10"), Track("11"), Track("12"))
    lookup = _Lookup({
        "track 10": suggest.Asked(suggest.MATCHED, genre="Funky Groove", off_taxonomy=True),
        "track 11": suggest.Asked(suggest.MATCHED, genre=LOOSE),
        "track 12": suggest.Asked(suggest.MATCHED, genre=MELODIC, source="beatport"),
    })
    with suggest.KeptCatalogue(machine, lookup) as kept:
        plan = _planned(machine, catalogue=kept)
    assert _item(plan, "10").votes == () and _item(plan, "10").reason == suggest.NO_VOTES
    assert _item(plan, "11").votes == () and _item(plan, "11").genre == ""
    twelve = _item(plan, "12")
    assert twelve.votes == ((MELODIC, suggest.CATALOGUE_WEIGHT),)
    assert (twelve.genre, twelve.band, twelve.action) == (MELODIC, suggest.HIGH, suggest.WRITE)
    assert twelve.catalogue.source == "beatport"


def test_a_row_with_a_genre_on_the_file_and_not_the_row_is_left_to_tag_rows(machine, silence):
    build(machine, silence, *_artist_of_eight(), Track("10", "", DEEP, artist="The Artist"))
    plan = _planned(machine)
    assert [item.content_id for item in plan.items] == []
    assert plan.counts[suggest.FILE_HAS_GENRE] == 1


def test_a_row_carrying_a_genre_is_counted_and_never_offered(machine, silence):
    build(machine, silence, Track("10", DEEP, ""), Track("11", DEEP, DEEP, deleted=True))
    plan = _planned(machine)
    assert plan.items == ()
    assert plan.counts[suggest.ROW_HAS_GENRE] == 1
    assert plan.rows == 1 + BASELINE


def test_every_live_row_lands_in_exactly_one_outcome(machine, silence):
    build(
        machine, silence, *_artist_of_eight(), Track("10", artist="The Artist"),
        Track("11", file=DEEP, folder="elsewhere"), Track("12", file=ABSENT), Track("13"),
    )
    plan = _planned(machine)
    assert dict(plan.counts) == {
        **dict.fromkeys(suggest.OUTCOMES, 0),
        suggest.WRITE: 1, suggest.ROW_HAS_GENRE: 8, suggest.FILE_HAS_GENRE: 1, "file-missing": 1,
        suggest.NO_VOTES: 1, "no-path": BASELINE,
    }
    assert [item.content_id for item in plan.items] == ["10", "13"]


def test_a_suggestion_below_the_band_is_offered_and_written_only_when_widened(machine, silence):
    build(machine, silence, *_labelled(MELODIC, MELODIC, MELODIC, DEEP))
    held = _item(_planned(machine), "10")
    assert (held.genre, held.band, held.reason) == (MELODIC, suggest.MEDIUM, suggest.BELOW_BAND)
    widened = _item(_planned(machine, band=suggest.MEDIUM), "10")
    assert (widened.action, widened.genre) == (suggest.WRITE, MELODIC)
    assert _planned(machine).digest != _planned(machine, band=suggest.MEDIUM).digest


def test_a_person_picks_a_genre_for_a_split(machine, silence):
    build(
        machine, silence, Track("30", MELODIC, MELODIC, artist="a", folder="label"),
        Track("32", DEEP, DEEP, artist="c", folder="label"),
        Track("10", artist="e", folder="label"),
    )
    item = _item(_planned(machine, chosen={"10": PROGRESSIVE}), "10")
    assert (item.genre, item.action, item.chosen) == (PROGRESSIVE, suggest.WRITE, True)
    assert item.band == suggest.SPLIT and item.options == (DEEP, MELODIC)


def test_a_held_row_is_listed_and_left_and_a_stray_identifier_is_carried(machine, silence):
    build(machine, silence, *_artist_of_eight(), Track("10", artist="The Artist"))
    plan = _planned(machine, leave=["10", "99"], chosen={"98": DEEP})
    item = _item(plan, "10")
    assert (item.action, item.reason, item.genre) == (suggest.LEAVE, suggest.HELD_OUT, MELODIC)
    assert plan.unmatched == ("98", "99")
    assert plan.digest != _planned(machine, leave=["10"]).digest


def test_a_declared_genre_the_library_has_no_lookup_row_for_is_left(machine, silence):
    """A neighbour cannot carry such a genre, so it comes from a pick or a catalogue."""
    build(machine, silence, Track("10"))
    item = _item(_planned(machine, chosen={"10": AFRO}), "10")
    assert (item.genre, item.action, item.reason) == (AFRO, suggest.LEAVE, suggest.GENRE_UNKNOWN)


def test_the_plan_groups_by_genre_and_band(machine, silence):
    build(
        machine, silence, *_artist_of_eight(), Track("10", artist="The Artist"),
        Track("11", artist="The Artist"), Track("12"),
    )
    assert _planned(machine).groups() == [
        {"genre": MELODIC, "band": suggest.HIGH, "action": suggest.WRITE, "rows": 2},
        {"genre": "", "band": suggest.NONE, "action": suggest.LEAVE, "rows": 1},
    ]


# 3. The catalogue and its kept answers


def _searcher(*hits):
    found = list(hits)
    calls: list[tuple[str, str]] = []

    def search(artist, title):
        calls.append((artist, title))
        hit = found.pop(0)
        if isinstance(hit, Exception):
            raise hit
        return hit

    return search, calls


def test_a_miss_is_asked_again_once_and_a_match_is_not():
    search, calls = _searcher(SearchHit(), SearchHit(genre=MELODIC, source="beatport"))
    answer = suggest.catalogue_lookup(search)("a", "t", "")
    assert (answer.said, answer.genre, len(calls)) == (suggest.MATCHED, MELODIC, 2)

    search, calls = _searcher(SearchHit(genre=DEEP, source="beatport"))
    assert suggest.catalogue_lookup(search)("a", "t", "").genre == DEEP and len(calls) == 1

    search, calls = _searcher(SearchHit(source="beatport", source_genre="Weird"))
    answer = suggest.catalogue_lookup(search)("a", "t", "")
    assert (answer.said, answer.source_genre, len(calls)) == (suggest.DECLINED, "Weird", 1)


def test_a_catalogue_that_cannot_be_read_is_this_rows_answer_and_is_not_asked_twice():
    unreachable = refuse("catalogue-unreachable", "no network")
    search, calls = _searcher(unreachable, unreachable)
    answer = suggest.catalogue_lookup(search)("a", "t", "")
    assert answer.said == suggest.UNREAD and "catalogue-unreachable" in answer.note
    assert len(calls) == 1

    search, calls = _searcher(SearchHit(unread=("beatport",)), SearchHit())
    assert suggest.catalogue_lookup(search)("a", "t", "").said == suggest.UNREAD
    assert len(calls) == 1


def test_three_rows_in_a_row_nobody_could_read_stop_the_walk_asking(machine):
    lookup = _Lookup({})
    lookup.answers = {f"t{n}": suggest.Asked(suggest.UNREAD, note="blocked") for n in range(9)}
    lookup.answers["t5"] = suggest.Asked(suggest.MATCHED, genre=DEEP)
    with suggest.KeptCatalogue(machine, lookup) as kept:
        answers = [kept.answer(str(n), "a", f"t{n}", "") for n in range(6)]
    assert [title for _artist, title, _isrc in lookup.asked] == ["t0", "t1", "t2"]
    assert kept.stopped and all(answer.said == suggest.UNREAD for answer in answers)
    assert "not asked" in answers[3].note


def test_an_unread_answer_between_two_reads_does_not_stop_the_walk(machine):
    unread = suggest.Asked(suggest.UNREAD)
    lookup = _Lookup({
        "t0": unread, "t1": unread, "t2": suggest.Asked(suggest.MATCHED, genre=DEEP),
        "t3": unread, "t4": unread,
    })
    with suggest.KeptCatalogue(machine, lookup) as kept:
        for n in range(5):
            kept.answer(str(n), "a", f"t{n}", "")
    assert not kept.stopped and len(lookup.asked) == 5


def test_rows_unread_only_by_a_catalogue_nobody_asked_do_not_stop_the_walk(machine):
    """U244 review B2: rows unread only by a catalogue nobody asked are no refusal."""
    from tests.test_catalogue_searcher import _beatport_page, _beatport_track

    carried = {"Song Four", "Song Five"}
    titles = ["Song One", "Song Two", "Song Three", "Song Four", "Song Five"]
    searched: list[str] = []

    def fetch(url: str) -> searchers.Fetched:
        searched.append(url)
        hits = [
            _beatport_track("Bernard Badie", title, "Deep House")
            for title in carried
            if quote_plus(title) in url
        ]
        return searchers.Fetched(text=_beatport_page(hits), status=200)

    search = searchers.catalogue_searcher(DECLARED, fetch=fetch, sleep=lambda _s: None)
    with suggest.KeptCatalogue(machine, suggest.catalogue_lookup(search)) as kept:
        answers = [kept.answer(str(n), "Bernard Badie", t, "") for n, t in enumerate(titles)]

    assert not kept.stopped
    assert len({url for url in searched if url.startswith(searchers.BEATPORT_SEARCH)}) == 5
    assert [a.said for a in answers] == [suggest.UNREAD] * 3 + [suggest.MATCHED] * 2
    assert answers[0].passed_over == (searchers.DISCOGS,)
    assert searchers.DISCOGS_NO_TOKEN in answers[0].note
    assert "could not be read" not in answers[2].note


def test_a_row_a_catalogue_refused_beside_one_nobody_asked_still_counts():
    hit = SearchHit(
        answers=(
            SourceAnswer("beatport", "blocked"),
            SourceAnswer("discogs", searchers.NOT_ASKED, note=searchers.DISCOGS_NO_TOKEN),
        ),
        unread=("beatport", "discogs"),
    )
    asked = suggest._asked_from(hit)
    assert asked.said == suggest.UNREAD and asked.passed_over == ()
    assert asked.note == "unread: beatport"


#: A row Discogs passed over for want of a token.
PASSED = suggest.Asked(suggest.UNREAD, note="unread: discogs", passed_over=("discogs",))


def test_a_kept_answer_keeps_what_it_passed_over(machine):
    today = date(2026, 11, 12)
    lookup = _Lookup({"t": PASSED})
    with suggest.KeptCatalogue(machine, lookup, today=today) as kept:
        kept.answer("1", "a", "t", "")
    with suggest.KeptCatalogue(machine, lookup, today=today) as kept:
        again = kept.answer("1", "a", "t", "")
    assert again == PASSED and len(lookup.asked) == 1


def test_a_kept_row_that_passed_over_discogs_is_asked_again_once_a_token_is_recorded(machine):
    """U244 round two, B2: a token recorded later the same day asks again."""
    today = date(2026, 11, 12)
    lookup = _Lookup({"t": PASSED})
    for _ in range(2):
        unasked = frozenset({"discogs"})
        with suggest.KeptCatalogue(machine, lookup, today=today, unasked=unasked) as kept:
            kept.answer("1", "a", "t", "")
    assert len(lookup.asked) == 1, "still no token: the day's answer is kept"
    lookup.answers["t"] = suggest.Asked(suggest.MATCHED, genre=DEEP)
    with suggest.KeptCatalogue(machine, lookup, today=today, unasked=frozenset()) as kept:
        again = kept.answer("1", "a", "t", "")
    assert len(lookup.asked) == 2 and again.said == suggest.MATCHED


def test_a_row_passed_over_is_said_as_not_asked_and_not_as_unreadable():
    """U244 round two, D1: passed over for want of a token is not refused, and login is named."""
    def item(content_id: str, asked: suggest.Asked) -> suggest.Item:
        return suggest.Item(
            content_id=content_id, path="", artist="a", title="t", genre="", band="",
            options=(), votes=(), catalogue=asked, action="leave",
        )

    plan = suggest.SuggestPlan(
        items=(item("1", suggest.Asked(suggest.UNREAD, note="unread: beatport")),
               item("2", PASSED)),
        counts=defaultdict(int), changes=None, band="", catalogue=True,
    )
    (warning,) = [w for w in suggest_cli._advisories(plan) if w["code"] == suggest_cli.CATALOGUE_UNREAD]
    assert "could not be read for 1 row(s), 1," in warning["message"]
    assert "Discogs was not asked about 1 row(s), 2," in warning["message"]
    assert searchers.DISCOGS_LOGIN_STEPS in warning["message"]


def test_the_general_catalogue_is_asked_only_when_the_shops_gave_no_genre():
    asked: list[str | None] = []

    def general(hit, isrc):
        asked.append(isrc)
        return SearchHit(genre=PROGRESSIVE, source="deezer")

    search, _ = _searcher(SearchHit(), SearchHit())
    answer = suggest.catalogue_lookup(search, general)("a", "t", "ISRC1")
    assert (answer.genre, asked) == (PROGRESSIVE, ["ISRC1"])

    search, _ = _searcher(SearchHit(genre=DEEP))
    suggest.catalogue_lookup(search, general)("a", "t", "ISRC2")
    assert asked == ["ISRC1"]


def test_a_kept_answer_is_reused_and_one_a_week_old_is_asked_again(machine):
    today = date(2026, 10, 9)
    lookup = _Lookup({"t": suggest.Asked(suggest.MATCHED, genre=DEEP)})
    with suggest.KeptCatalogue(machine, lookup, today=today) as kept:
        assert kept.answer("1", "a", "t", "").genre == DEEP
    assert suggest.catalogue_path(machine).is_file()

    with suggest.KeptCatalogue(machine, lookup, today=today + timedelta(days=6)) as kept:
        assert kept.answer("1", "a", "t", "").genre == DEEP and kept.asked == 0
        # Asked for another title, the row is asked again.
        kept.answer("1", "a", "other", "")
        assert kept.asked == 1
    with suggest.KeptCatalogue(machine, lookup, today=today + timedelta(days=30)) as kept:
        kept.answer("1", "a", "other", "")
        assert kept.asked == 1


def test_an_answer_nobody_could_read_is_kept_for_the_day_only(machine):
    today = date(2026, 10, 9)
    lookup = _Lookup({"t": suggest.Asked(suggest.UNREAD, note="blocked")})
    with suggest.KeptCatalogue(machine, lookup, today=today) as kept:
        kept.answer("1", "a", "t", "")
    with suggest.KeptCatalogue(machine, lookup, today=today) as kept:
        assert kept.answer("1", "a", "t", "").note == "blocked" and kept.asked == 0
    with suggest.KeptCatalogue(machine, lookup, today=today + timedelta(days=1)) as kept:
        kept.answer("1", "a", "t", "")
        assert kept.asked == 1
    assert len(lookup.asked) == 2


def test_a_kept_file_that_cannot_be_read_is_asked_again(machine):
    path = suggest.catalogue_path(machine)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("{not json", encoding="utf-8")
    lookup = _Lookup({"t": suggest.Asked(suggest.MATCHED, genre=DEEP)})
    with suggest.KeptCatalogue(machine, lookup) as kept:
        assert kept.answer("1", "a", "t", "").genre == DEEP and kept.asked == 1


# 4. The verb


def _first_act(verb: list[str] = VERB) -> tuple[str, dict]:
    code, refused = drive(verb)
    assert code == int(ExitCode.DECISION_REQUIRED), refused
    assert refused["cause"]["detail"]["gate"] == GATE
    return refused["run_id"], refused


def _offered(cfg: config.Config, silence: Path, *more: Track) -> dict[str, Path]:
    """The artist's eight Melodic House tracks, row 10 by the artist with no genre, and ``more``."""
    return build(cfg, silence, *_artist_of_eight(), Track("10", artist="The Artist"), *more)


def _refusing_writes(monkeypatch, path: Path) -> None:
    """``tags.write_tags`` answering no for ``path`` and writing every other file."""
    real = tags.write_tags
    monkeypatch.setattr(
        tags, "write_tags", lambda file, fields: False if file == path else real(file, fields)
    )


def test_the_file_and_the_row_carry_the_genre_and_nothing_else_moved(acknowledged, silence):
    cfg = acknowledged
    paths = _offered(cfg, silence, Track("11"))
    before = _content(cfg)
    untouched = _bytes({key: path for key, path in paths.items() if key != "10"})

    code, acted, refused = acts(VERB, GATE)

    assert code == int(ExitCode.OK), acted
    shown = refused["cause"]["detail"]["shown"]
    assert shown["digest"] == acted["data"]["digest"]
    group = {"genre": MELODIC, "band": suggest.HIGH, "action": suggest.WRITE, "rows": 1}
    assert group in shown["groups"]
    assert tags.read_genre_from_file(paths["10"]) == MELODIC
    assert _genre_of(cfg, "10") == MELODIC and _genre_of(cfg, "11") == ""
    assert _bytes({key: path for key, path in paths.items() if key != "10"}) == untouched
    assert _rows_suite.moved_columns(before, _content(cfg)) == {"10": {"GenreID"}}
    totals = acted["data"]["totals"]
    assert (totals["written"], totals["read_back"]) == (1, 1)
    codes = [warning["code"] for warning in acted["warnings"]]
    assert codes[0] == suggest_cli.GENRES_WRITTEN and suggest_cli.ROWS_LEFT in codes
    (record,) = session.records(cfg)
    assert record.workflow == suggest.WORKFLOW


def test_the_catalogues_answer_is_not_marked_and_a_persons_pick_is(acknowledged, silence):
    """U1025: only a ``--set`` pick is a genre a person set."""
    cfg = acknowledged
    paths = _offered(cfg, silence, Track("11", artist="The Artist"))
    code, acted, _refused = acts([*VERB, "--set", f"11={DEEP}"], GATE)
    assert code == int(ExitCode.OK), acted
    assert [tags.read_genre_from_file(paths[cid]) for cid in ("10", "11")] == [MELODIC, DEEP]
    assert tags.read_tag(paths["10"], "genrehand") is None
    assert tags.read_tag(paths["11"], "genrehand") == date.today().isoformat()


def test_a_declined_plan_writes_nothing_and_the_row_is_offered_again(acknowledged, silence):
    cfg = acknowledged
    paths = _offered(cfg, silence)
    before, files = _content(cfg), _bytes(paths)

    code, declined, refused = acts(VERB, GATE, "abort")
    assert code == int(ExitCode.OK) and declined["outcome"] == "no_op", declined
    assert _content(cfg) == before and _bytes(paths) == files and session.records(cfg) == ()

    _again, shown = _first_act()
    assert shown["cause"]["detail"]["shown"]["digest"] == (
        refused["cause"]["detail"]["shown"]["digest"]
    )


def test_a_row_left_out_stays_as_it_is_and_is_offered_next_run(acknowledged, silence):
    cfg = acknowledged
    _offered(cfg, silence, Track("11", artist="The Artist"))
    code, acted, _ = acts([*VERB, "--leave", "11"], GATE)
    assert code == int(ExitCode.OK), acted
    assert (_genre_of(cfg, "10"), _genre_of(cfg, "11")) == (MELODIC, "")
    plan = _planned(cfg)
    assert [(item.content_id, item.action) for item in plan.items] == [("11", suggest.WRITE)]


def test_the_gate_refuses_a_plan_that_changed(acknowledged, silence):
    cfg = acknowledged
    paths = _offered(cfg, silence, Track("11"))
    run_id, _ = decided(VERB, GATE)
    assert tags.write_tags(paths["11"], {"genre": DEEP})
    before, files = _content(cfg), _bytes(paths)

    code, stale = drive(["--run", run_id, *VERB])
    assert stale["cause"]["reason"] == "decision-stale", stale
    assert code != int(ExitCode.OK)
    assert _content(cfg) == before and _bytes(paths) == files and session.records(cfg) == ()


def test_the_gate_takes_no_inline_answer(acknowledged, silence):
    cfg = acknowledged
    _offered(cfg, silence)
    code, refused = drive(["-d", f"{GATE}=apply", *VERB])
    assert code == int(ExitCode.DECISION_REQUIRED), refused
    assert _genre_of(cfg, "10") == ""


def test_with_no_acknowledgment_the_verb_refuses_before_the_gate(machine, silence):
    _offered(machine, silence)
    code, envelope = drive(VERB)
    assert envelope["cause"]["reason"] == "backup-acknowledgment-missing", envelope
    assert code != int(ExitCode.OK)
    assert not gates.run_path(envelope["run_id"]).exists()
    assert _genre_of(machine, "10") == ""


def test_with_rekordbox_open_the_plan_is_read_and_no_file_is_written(
    acknowledged, silence, monkeypatch
):
    cfg = acknowledged
    paths = _offered(cfg, silence)
    files = _bytes(paths)
    monkeypatch.setattr(rb_writer, "rekordbox_running", lambda: True)
    code, offered = drive(VERB)
    assert code == int(ExitCode.DECISION_REQUIRED), offered
    monkeypatch.setattr(rb_writer, "rekordbox_running", lambda: False)
    run_id, _ = decided(VERB, GATE)
    monkeypatch.setattr(rb_writer, "rekordbox_running", lambda: True)
    code, running = drive(["--run", run_id, *VERB])
    assert code != int(ExitCode.OK) and running["cause"]["reason"] == "rekordbox-running"
    assert _bytes(paths) == files and _genre_of(cfg, "10") == ""


def test_a_file_that_will_not_take_its_genre_leaves_its_row_and_the_rest_land(
    acknowledged, silence, monkeypatch
):
    cfg = acknowledged
    paths = _offered(cfg, silence, Track("11", artist="The Artist"))
    _refusing_writes(monkeypatch, paths["11"])
    code, refused, _ = acts(VERB, GATE)
    assert code != int(ExitCode.OK) and refused["cause"]["reason"] == "tag-suggest-unwritten"
    assert refused["cause"]["detail"]["failed"] == ["11"]
    assert (_genre_of(cfg, "10"), _genre_of(cfg, "11")) == (MELODIC, "")
    assert tags.read_genre_from_file(paths["11"]) in (None, "")


def test_a_session_gate_that_refuses_leaves_every_file_as_it_was(
    acknowledged, silence, monkeypatch
):
    """The files are written inside the row session, behind its lock."""
    cfg = acknowledged
    paths = _offered(cfg, silence)
    files = _bytes(paths)
    run_id, _ = decided(VERB, GATE)

    def busy(*args, **kwargs):
        raise refuse("library-volume-mismatch", "the volume is not the recorded one")

    monkeypatch.setattr(rows.session, "assert_gates", busy)
    code, refused = drive(["--run", run_id, *VERB])
    assert code != int(ExitCode.OK) and refused["cause"]["reason"] == "library-volume-mismatch"
    assert _bytes(paths) == files and _genre_of(cfg, "10") == ""


def test_a_row_that_reads_back_wrong_also_names_the_files_that_did_not_take_it(
    acknowledged, silence, monkeypatch
):
    paths = _offered(acknowledged, silence, Track("11", artist="The Artist"))
    _refusing_writes(monkeypatch, paths["11"])
    run_id, _ = decided(VERB, GATE)
    monkeypatch.setattr(rows, "judge", lambda writes, *rest: (("10: reads wrong",), ()))
    code, refused = drive(["--run", run_id, *VERB])
    assert code != int(ExitCode.OK) and refused["cause"]["reason"] == "internal-error"
    assert "could not be written: 11" in refused["cause"]["message"]
    assert refused["cause"]["detail"]["files"]["failed"] == ["11"]


def test_a_file_given_a_genre_after_the_gate_is_left_and_named(
    acknowledged, silence, monkeypatch
):
    """Approved blank, carrying a genre by the time the write reaches it."""
    cfg = acknowledged
    paths = _offered(cfg, silence)
    real = rows.apply_rows

    def a_person_got_there_first(*args, **kwargs):
        assert tags.write_tags(paths["10"], {"genre": DEEP})
        return real(*args, **kwargs)

    run_id, _ = decided(VERB, GATE)
    monkeypatch.setattr(rows, "apply_rows", a_person_got_there_first)
    code, refused = drive(["--run", run_id, *VERB])
    assert code != int(ExitCode.OK) and refused["cause"]["reason"] == "tag-suggest-unwritten"
    assert refused["cause"]["detail"]["moved"] == ["10"]
    assert tags.read_genre_from_file(paths["10"]) == DEEP and _genre_of(cfg, "10") == ""


def test_a_file_the_writer_says_it_wrote_and_that_does_not_read_back_leaves_its_row(
    acknowledged, silence, monkeypatch
):
    cfg = acknowledged
    paths = _offered(cfg, silence)
    monkeypatch.setattr(tags, "write_tags", lambda path, fields: True)
    code, refused, _ = acts(VERB, GATE)
    assert code != int(ExitCode.OK) and refused["cause"]["reason"] == "tag-suggest-unwritten"
    assert refused["cause"]["detail"]["wrong"] == ["10"]
    assert _genre_of(cfg, "10") == "" and not tags.read_genre_from_file(paths["10"])


def test_a_pick_outside_the_taxonomy_is_refused_before_any_row_is_read(acknowledged, silence):
    build(acknowledged, silence, Track("10"))
    for value in (f"10={LOOSE}", "10", "=Deep House", f"10={DEEP}"):
        argv = [*VERB, "--set", value]
        if value == f"10={DEEP}":
            argv += ["--set", f"10={MELODIC}"]
        code, refused = drive(argv)
        assert refused["cause"]["reason"] == "review-selection-invalid", (value, refused)
        assert code != int(ExitCode.OK)


def test_an_empty_plan_still_asks_and_opens_nothing_to_write(acknowledged, silence, monkeypatch):
    build(acknowledged, silence, Track("10", DEEP, DEEP))
    _rows_suite.read_only_opens(monkeypatch)
    code, acted, refused = acts(VERB, GATE)
    assert refused["cause"]["detail"]["shown"]["count"] == 0
    assert code == int(ExitCode.OK) and acted["outcome"] == "no_op", acted
    assert acted["warnings"][0]["code"] == suggest_cli.NOTHING_TO_WRITE


def test_the_catalogue_is_asked_once_across_the_two_acts(acknowledged, silence, monkeypatch):
    cfg = acknowledged
    paths = build(cfg, silence, Track("10"))
    calls: list[tuple[str, str]] = []

    def search(artist, title):
        calls.append((artist, title))
        return SearchHit(genre=DEEP, source="beatport")

    monkeypatch.setattr(searchers, "for_taxonomy", lambda declared: search)
    monkeypatch.setattr(published, "for_suggestions", lambda declared: lambda hit, isrc: hit)
    code, acted, _ = acts([*VERB, "--catalogue"], GATE)
    assert code == int(ExitCode.OK), acted
    assert calls == [("", "track 10")]
    assert tags.read_genre_from_file(paths["10"]) == DEEP and _genre_of(cfg, "10") == DEEP


def test_the_verb_declares_the_file_and_the_row():
    entry = registry.find("tag.suggest") if hasattr(registry, "find") else None
    if entry is None:
        (entry,) = [one for one in registry.ENTRIES if one.name == "tag.suggest"]
    assert entry.writes == frozenset({"files", "db_metadata"}) and entry.destructive
    assert [gate.name for gate in entry.gates][0] == GATE
    assert entry.gates[0].explicit


def test_tag_suggest_asks_deezer_past_a_refusing_beatport_by_each_files_isrc(
    acknowledged, silence, monkeypatch
):
    """U322: a row Discogs missed and Beatport refused is still asked by ISRC."""
    from tests.test_beatport_refusal import REFUSED, _over_the_wire
    from tests.test_discogs_searcher import SENT

    paths = build(acknowledged, silence, *(Track(str(10 + n)) for n in range(4)))
    for n, path in enumerate(sorted(paths.values())):
        assert tags.write_tags(path, {"isrc": f"GBAYE00000{n:02d}"})
    fetch = _over_the_wire(REFUSED)
    asker = searchers.discogs_asker(token=SENT, fetch=fetch, sleep=lambda _s: None)
    search = searchers.catalogue_searcher(
        DECLARED, fetch=fetch, sleep=lambda _s: None, discogs=asker
    )
    asked: list[object] = []

    def general(isrc):
        asked.append(isrc)
        return published.Published(published.SOURCE, "miss")

    monkeypatch.setattr(searchers, "for_taxonomy", lambda declared: search)
    monkeypatch.setattr(published, "for_lookup", lambda: general)
    _first_act([*VERB, "--catalogue"])
    assert sorted(asked) == [f"GBAYE00000{n:02d}" for n in range(4)]


# The --playlist scope (U1153)

#: A playlist row id the tree is seeded with, by its path, and its kind.
_TREE = {
    "Batch": ("700", "root", 0),
    "Gigs": ("710", "root", 1),
    "Gigs / Warmup": ("711", "710", 0),
    "Gigs / Late": ("712", "710", 0),
    "Gigs / Auto": ("713", "710", 4),
    "Smart Picks": ("720", "root", 4),
    "Empty Folder": ("730", "root", 1),
    "Gigs / Retired": ("714", "710", 0),
    "Gone": ("740", "root", 0),
}

#: The nodes the tree holds removed.
_REMOVED = frozenset({"714", "740"})


def _playlists(
    cfg: config.Config, holds: dict[str, tuple[str, ...]], marks: dict[str, object] | None = None
) -> None:
    """The tree above seeded, each playlist holding the rows ``holds`` names, a
    membership's removal marker ``marks[PATH + ':' + ROW]`` where given, else 0."""
    from pyrekordbox.db6 import tables
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session

    engine = create_engine(f"sqlite:///{cfg.library.db_path}")
    with Session(engine) as db_session:
        for seq, (path, (key, parent, kind)) in enumerate(_TREE.items(), 1):
            db_session.add(_row(
                tables.DjmdPlaylist, ID=key, Name=path.rsplit(" / ", 1)[-1], ParentID=parent,
                Attribute=kind, Seq=seq, rb_local_deleted=1 if key in _REMOVED else 0,
            ))
        member = 900
        for path, content_ids in holds.items():
            for number, content_id in enumerate(content_ids, 1):
                member += 1
                db_session.add(_row(
                    tables.DjmdSongPlaylist, ID=str(member), PlaylistID=_TREE[path][0],
                    ContentID=content_id, TrackNo=number,
                    rb_local_deleted=(marks or {}).get(f"{path}:{content_id}", 0),
                ))
        db_session.commit()
    engine.dispose()


def _scoped_library(cfg: config.Config, silence: Path) -> dict[str, Path]:
    """Rows 10, 11 and 12 by the artist of eight, none with a genre, and the tree:
    Batch holds 10, Warmup 10 and 11, Late 12, and every artist row is outside."""
    paths = _offered(
        cfg, silence, Track("11", artist="The Artist"), Track("12", artist="The Artist")
    )
    _playlists(cfg, {
        "Batch": ("10",), "Gigs / Warmup": ("10", "11"), "Gigs / Late": ("12",),
        "Gigs / Retired": ("11",), "Gone": ("11",),
    })
    return paths


def _read(cfg: config.Config, scope: list[str] | None, **kwargs) -> suggest.SuggestPlan:
    options = {"band": suggest.HIGH, "leave": [], "chosen": {}, "catalogue": False}
    return suggest_cli.read_plan(
        cfg, active_taxonomy.load(cfg), progress=None, scope=scope, **{**options, **kwargs}
    )


def _offered_ids(plan: suggest.SuggestPlan) -> list[str]:
    return sorted(item.content_id for item in plan.items)


def test_a_playlist_scope_plans_only_its_rows_and_votes_from_the_whole_library(
    acknowledged, silence
):
    cfg = acknowledged
    _scoped_library(cfg, silence)
    whole = _read(cfg, None)
    batch = _read(cfg, ["Batch"])
    assert _offered_ids(whole) == ["10", "11", "12"]
    assert _offered_ids(batch) == ["10"] and batch.rows == 1
    # The artist's eight tracks are outside the scope and still vote.
    assert _item(batch, "10").genre == MELODIC and _item(batch, "10").action == suggest.WRITE
    assert batch.scope is not None and batch.scope.playlists == ("700",)


def test_a_folder_scope_takes_every_playlist_under_it_and_passes_a_smart_one(
    acknowledged, silence
):
    cfg = acknowledged
    _scoped_library(cfg, silence)
    gigs = _read(cfg, ["Gigs"])
    assert _offered_ids(gigs) == ["10", "11", "12"]
    assert gigs.scope.playlists == ("711", "712") and gigs.scope.passed == ("Gigs / Auto",)
    warmup = _read(cfg, ["Gigs / Warmup"])
    assert _offered_ids(warmup) == ["10", "11"]
    by_id = _read(cfg, ["712"])
    assert _offered_ids(by_id) == ["12"]


@pytest.mark.parametrize(
    ("named", "reason"),
    [
        ("Nowhere", "playlist-add-unknown"),
        ("Smart Picks", "review-selection-invalid"),
        ("Empty Folder", "review-selection-invalid"),
    ],
)
def test_a_scope_that_names_nothing_refuses_before_any_catalogue_call(
    acknowledged, silence, monkeypatch, named, reason
):
    cfg = acknowledged
    _scoped_library(cfg, silence)
    calls: list[str] = []
    monkeypatch.setattr(searchers, "for_taxonomy", lambda declared: calls.append("built"))

    def never(*args, **kwargs):
        calls.append("kept")
        raise AssertionError("the kept catalogue was opened")

    monkeypatch.setattr(suggest_cli.plan_verbs, "kept", never)
    code, refused = drive([*VERB, "--catalogue", "--playlist", named])
    assert code != int(ExitCode.OK) and refused["cause"]["reason"] == reason, refused
    if named == "Smart Picks":
        assert refused["cause"]["detail"] == {"playlist": named, "kind": 4}
    assert calls == []
    assert not suggest.catalogue_path(cfg).exists()


def test_a_continue_with_no_arguments_keeps_the_scope_and_writes_only_its_rows(
    acknowledged, silence
):
    cfg = acknowledged
    paths = _scoped_library(cfg, silence)
    run_id, refused = decided([*VERB, "--playlist", "Batch"], GATE)
    assert refused["cause"]["detail"]["shown"]["count"] == 1
    code, acted = drive(["--run", run_id, *VERB])
    assert code == int(ExitCode.OK), acted
    assert (_genre_of(cfg, "10"), _genre_of(cfg, "11"), _genre_of(cfg, "12")) == (MELODIC, "", "")
    assert tags.read_genre_from_file(paths["11"]) in (None, "")


def test_a_continue_naming_another_scope_is_refused_and_writes_nothing(acknowledged, silence):
    cfg = acknowledged
    paths = _scoped_library(cfg, silence)
    files = _bytes(paths)
    run_id, _ = decided([*VERB, "--playlist", "Batch"], GATE)
    code, refused = drive(["--run", run_id, *VERB, "--playlist", "Gigs"])
    assert code != int(ExitCode.OK)
    assert refused["cause"]["reason"] == "review-selection-invalid", refused
    assert refused["cause"]["detail"] == {"recorded": ["Batch"], "given": ["Gigs"]}
    assert _bytes(paths) == files and _genre_of(cfg, "10") == ""


def test_an_unscoped_approval_continued_with_a_scope_is_refused_as_another_plan(
    acknowledged, silence
):
    """The scope is in the digest, so an approval of the whole library is not one
    of a scope: the gate refuses it as a changed plan and nothing is written."""
    cfg = acknowledged
    paths = _scoped_library(cfg, silence)
    files = _bytes(paths)
    run_id, _ = decided(VERB, GATE)
    code, refused = drive(["--run", run_id, *VERB, "--playlist", "Batch"])
    assert code == int(ExitCode.DECISION_STALE), refused
    assert refused["cause"]["detail"]["gate"] == GATE
    assert _bytes(paths) == files and _genre_of(cfg, "10") == ""


def test_leave_works_inside_a_scope_and_a_row_outside_it_is_unmatched(acknowledged, silence):
    cfg = acknowledged
    _scoped_library(cfg, silence)
    plan = _read(cfg, ["Gigs / Warmup"], leave=["11", "12"])
    assert _offered_ids(plan) == ["10", "11"]
    assert _item(plan, "11").reason == suggest.HELD_OUT and _item(plan, "10").action == "write"
    assert plan.unmatched == ("12",)
    (said,) = [one for one in suggest_cli._advisories(plan) if one["code"] == suggest_cli.UNMATCHED]
    assert "in the --playlist scope" in said["message"]


def test_the_scope_is_digested_only_when_set(acknowledged, silence):
    from dataclasses import replace

    cfg = acknowledged
    _scoped_library(cfg, silence)
    plan = _read(cfg, ["Gigs"])
    bare = replace(plan, scope=None)
    other = replace(plan, scope=replace(plan.scope, named=("710",)))
    assert len({plan.digest, bare.digest, other.digest}) == 3
    assert "scope" not in suggest_cli._payload(bare)["totals"]
    assert suggest_cli._facts(plan)["scope"] == {
        "named": ["Gigs"], "playlists": 2, "passed": ["Gigs / Auto"],
    }


def test_a_removed_playlist_named_by_its_row_id_refuses_and_one_under_a_folder_is_left_out(
    acknowledged, silence
):
    cfg = acknowledged
    _scoped_library(cfg, silence)
    code, refused = drive([*VERB, "--playlist", "740"])
    assert code != int(ExitCode.OK), refused
    assert refused["cause"]["reason"] == "review-selection-invalid"
    assert refused["cause"]["detail"] == {"playlist": "740"}
    # Retired, removed under Gigs, holds row 11 alone; Late holds 12.
    assert _read(cfg, ["Gigs"]).scope.playlists == ("711", "712")


@pytest.mark.parametrize("marker", [1, None])
def test_a_membership_removed_or_unsaid_is_not_in_the_scope(acknowledged, silence, marker):
    cfg = acknowledged
    _offered(cfg, silence, Track("11", artist="The Artist"))
    _playlists(cfg, {"Batch": ("10", "11")}, {"Batch:11": 1})
    if marker is None:
        import sqlite3

        with sqlite3.connect(cfg.library.db_path) as raw:
            raw.execute(
                "UPDATE djmdSongPlaylist SET rb_local_deleted = NULL WHERE ContentID = '11'"
            )
        raw.close()
    assert _offered_ids(_read(cfg, ["Batch"])) == ["10"]


def test_a_scoped_continue_of_a_whole_library_run_keeps_no_scope(acknowledged, silence):
    cfg = acknowledged
    _scoped_library(cfg, silence)
    run_id, _ = decided(VERB, GATE)
    code, _ = drive(["--run", run_id, *VERB, "--playlist", "Batch"])
    assert code == int(ExitCode.DECISION_STALE)
    assert GATE not in gates.load(run_id).frozen


def test_a_genre_suggested_beside_a_rehearsal_is_said_to_have_moved_its_folder(acknowledged, silence):
    """R-3000: the file is written in the engine's narrow step, noted in the same record."""
    paths = _offered(acknowledged, silence)
    before = watched(acknowledged)
    code, acted, _refused = acts(VERB, GATE)
    assert code == int(ExitCode.OK), acted
    assert tags.read_genre_from_file(paths["10"]) == MELODIC
    assert_said_to_have_moved(before, paths["10"])
