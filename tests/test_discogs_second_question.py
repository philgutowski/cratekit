"""U1197: a track credited to several artists is asked of Discogs under its first artist
when the full credit finds nothing.

Every credited artist sent in the one ``artist`` field often finds nothing Discogs holds.
Guarded: only a plain miss is asked again, once and bounded; a file with one artist and no
credit in its title sends what it sent; what is accepted never loosens; a block, a rejected
token and an unread release keep their meaning on either question; the record says which
question it answers. The fetch answers only the question it holds, offline, made up names.
"""

from __future__ import annotations

import shutil
from urllib.parse import parse_qs, urlsplit

import pytest

from cratekit.core import tags
from cratekit.core.cause import CratekitError
from cratekit.core.exit_codes import ExitCode
from cratekit.tagging import artifacts, discogs, searchers, titles
from tests.test_discogs_searcher import (
    EMPTY_BEATPORT,
    SENT,
    discogs_answer,
    release,
    results,
    searcher,
)
from tests.test_tag_folder_copyright import cfg, silence, sweep  # noqa: F401
from tests.test_tag_workers import bound

BOTH = "Aurora Bloom, Tide Marsh"
ALONE = "Aurora Bloom"
TITLE = "Sunrise Mood"

NOTHING = searchers.Fetched(text=results(), status=200)
REFUSED = searchers.Fetched(status=403, note="HTTP 403")
REJECTED = searchers.Fetched(status=401, note="HTTP 401")
DOWN = searchers.Fetched(note="the connection timed out")


def listed(*names: str) -> list[dict]:
    return [{"position": "A1", "type_": "track", "title": name} for name in names]


def page(number: int, *tracks: str, artist: str = ALONE, **more) -> searchers.Fetched:
    text = release(number, artist=artist, tracks=listed(*tracks), **more)
    return searchers.Fetched(text=text, status=200)


def found(*numbers: int) -> searchers.Fetched:
    return searchers.Fetched(text=results(*numbers), status=200)


class Catalogue:
    """Answers a search only for the artist and track it holds, a release by its number."""

    def __init__(self, questions=None, releases=None):
        self.questions, self.releases = dict(questions or {}), dict(releases or {})
        self.asked: list[tuple[str, str]] = []
        self.read: list[int] = []

    def __call__(self, url: str) -> searchers.Fetched:
        if url.startswith(searchers.BEATPORT_SEARCH):
            return EMPTY_BEATPORT
        if url.startswith(searchers.DISCOGS_SEARCH):
            query = parse_qs(urlsplit(url).query, keep_blank_values=True)
            self.asked.append((query["artist"][0], query["track"][0]))
            return self.questions.get(self.asked[-1], NOTHING)
        number = int(url.removeprefix(searchers.DISCOGS_RELEASE))
        self.read.append(number)
        return self.releases[number]


def asker(catalogue: Catalogue, naps: list[float] | None = None):
    nap = (lambda _s: None) if naps is None else naps.append
    return searchers.discogs_asker(token=SENT, fetch=catalogue, sleep=nap)


# A. What is asked, and when


def test_several_artists_the_first_question_empty_and_the_second_matches():
    catalogue = Catalogue({(ALONE, TITLE): found(5)}, {5: page(5, TITLE)})
    said = asker(catalogue).ask(BOTH, f"{TITLE} (Extended Mix)")
    assert catalogue.asked == [(BOTH, TITLE), (ALONE, TITLE)]
    assert (said.answer, said.words) == (searchers.Answer.MATCHED, ("Nu-Disco",))
    assert said.question == "second"
    assert said.note == (
        "asked again as Aurora Bloom, Sunrise Mood; "
        "release 5 lists styles Nu-Disco and genres Electronic"
    )


def test_a_file_the_first_question_matches_is_asked_nothing_more():
    catalogue = Catalogue({(BOTH, TITLE): found(5)}, {5: page(5, TITLE)})
    said = asker(catalogue).ask(BOTH, TITLE)
    assert catalogue.asked == [(BOTH, TITLE)]
    assert (said.answer, said.question) == (searchers.Answer.MATCHED, "first")
    assert said.note == "release 5 lists styles Nu-Disco and genres Electronic"


def test_a_match_with_no_style_on_the_first_question_is_a_match_and_asked_nothing_more():
    catalogue = Catalogue({(BOTH, TITLE): found(5)}, {5: page(5, TITLE, styles=())})
    said = asker(catalogue).ask(BOTH, TITLE)
    assert (said.answer, said.words, len(catalogue.asked)) == (searchers.Answer.MATCHED, (), 1)


@pytest.mark.parametrize("artist", [
    "Aurora Bloom", "AC/DC", "R&B Allstars", "10,000 Tides", "Marsh X", "Tides, The", "  Aurora Bloom ",
])
@pytest.mark.parametrize("title", [TITLE, f"{TITLE} (Tide Remix)", f"{TITLE} (feat. Tide Marsh)", "What A Feat"])
def test_one_artist_with_nothing_to_leave_out_sends_one_search(artist, title):
    catalogue = Catalogue()
    said = asker(catalogue).ask(artist, title)
    assert catalogue.asked == [(artist.strip(), title.split(" (")[0])]
    assert (said.answer, said.question, said.note) == (searchers.Answer.MISS, "first", "")


@pytest.mark.parametrize(("title", "first"), [
    (f"{TITLE} feat. Tide Marsh", f"{TITLE} feat. Tide Marsh"),
    (f"{TITLE} (feat. Tide Marsh) (Extended Mix)", f"{TITLE} (feat. Tide Marsh)"),
    (f"{TITLE} [Ft Tide Marsh]", f"{TITLE} [Ft Tide Marsh]"),
    (f"{TITLE} (Dub) (Featuring Tide)", f"{TITLE} (Dub)"),
])
def test_a_feature_credit_is_left_out_of_the_second_question(title, first):
    """The credit gone, a mix left last is set aside as ever."""
    catalogue = Catalogue({(ALONE, TITLE): found(5)}, {5: page(5, TITLE)})
    said = asker(catalogue).ask(ALONE, title)
    assert catalogue.asked == [(ALONE, first), (ALONE, TITLE)]
    assert (said.answer, said.question) == (searchers.Answer.MATCHED, "second")


def test_a_file_with_no_artist_is_never_asked_again():
    """No artist matches no release, so a second question could only spend."""
    catalogue = Catalogue()
    asker(catalogue).ask("", f"{TITLE} feat. Tide Marsh")
    assert len(catalogue.asked) == 1


def test_the_second_question_asks_the_title_read_past_its_head():
    catalogue = Catalogue({(ALONE, TITLE): found(5)}, {5: page(5, TITLE)})
    hit = searcher(catalogue)(BOTH, f"08A - 124 - {TITLE}")
    assert catalogue.asked == [(BOTH, TITLE), (ALONE, TITLE)]
    assert discogs_answer(hit).answer == "matched"


@pytest.mark.parametrize(("credit", "first"), [
    ("Aurora Bloom & Tide", "Aurora Bloom"), ("Aurora Bloom x Tide", "Aurora Bloom"),
    ("Aurora Bloom vs. Tide", "Aurora Bloom"), ("Aurora Bloom feat. Tide", "Aurora Bloom"),
    ("Aurora Bloom (ft Tide)", "Aurora Bloom"), ("Aurora Bloom; Tide", "Aurora Bloom"),
    ("Aurora Bloom / Tide", "Aurora Bloom"), ("Marsh X, Tide", "Marsh X"),
    ("Aurora Bloom\x00Tide", "Aurora Bloom"), (", Tide", ", Tide"), ("", ""),
])
def test_the_first_artist_of_a_credit_is_read_as_written(credit, first):
    assert titles.first_credited(credit) == first


@pytest.mark.parametrize(("title", "left"), [
    ("Sunrise (Sun ft. Tide Remix) (Live)", "Sunrise"), ("Sunrise - FT Tide", "Sunrise"),
    ("feat. Tide", "feat. Tide"), ("() feat. Tide", "() feat. Tide"), ("(Intro) feat. Tide", "(Intro)"),
    ("(Sunrise feat. Tide)", "(Sunrise feat. Tide)"),
])
def test_a_credit_leaves_a_title_whole_or_not_at_all(title, left):
    assert titles.without_feature_credit(title) == left


# B. What is accepted does not loosen


def test_a_remix_is_still_refused_by_a_release_of_another_mix_on_the_second_question():
    title = f"{TITLE} (Marsh Remix)"
    catalogue = Catalogue({(ALONE, TITLE): found(5)}, {5: page(5, TITLE, f"{TITLE} (Dune Remix)")})
    said = asker(catalogue).ask(BOTH, title)
    assert (said.answer, said.question) == (searchers.Answer.MISS, "second")
    assert said.note == (
        "asked again as Aurora Bloom, Sunrise Mood; "
        "Discogs release 5 holds no track with this version (marsh)"
    )


@pytest.mark.parametrize(("credited", "answer"), [
    ("Aurora Bloom", "matched"), ("Aurora Bloom (2)", "matched"), ("AURORA BLOOM", "matched"),
    ("Aurora Bloom Orchestra", "miss"), ("Dune", "miss"),
])
def test_the_second_question_takes_only_a_release_by_an_artist_of_the_file(credited, answer):
    """The shared matcher reads part of a name, so "Aurora Bloom Orchestra" passes it."""
    catalogue = Catalogue({(ALONE, TITLE): found(5)}, {5: page(5, TITLE, artist=credited)})
    assert asker(catalogue).ask(BOTH, TITLE).answer.value == answer


def test_a_title_shortened_alone_is_held_to_the_whole_name_too():
    catalogue = Catalogue({(ALONE, TITLE): found(5)}, {5: page(5, TITLE, artist="Aurora Bloom Orchestra")})
    said = asker(catalogue).ask(ALONE, f"{TITLE} feat. Tide Marsh")
    assert (said.answer, said.question) == (searchers.Answer.MISS, "second")


def test_a_miss_keeps_what_the_first_question_refused_a_release_for():
    catalogue = Catalogue({(BOTH, TITLE): found(5)}, {5: page(5, f"{TITLE} (Dune Remix)")})
    assert asker(catalogue).ask(BOTH, f"{TITLE} (Marsh Remix)").note == (
        "Discogs release 5 holds no track with this version (marsh); "
        "asked again as Aurora Bloom, Sunrise Mood"
    )


def test_the_first_question_still_takes_part_of_a_name_as_before():
    catalogue = Catalogue({(BOTH, TITLE): found(5)}, {5: page(5, TITLE, artist="Aurora Bloom Orchestra")})
    assert asker(catalogue).ask(BOTH, TITLE).answer is searchers.Answer.MATCHED


def test_a_single_is_held_to_the_whole_name_too():
    single = page(5, "Side A", artist="Aurora Bloom Orchestra", title=TITLE)
    catalogue = Catalogue({(ALONE, TITLE): found(5)}, {5: single})
    assert asker(catalogue).ask(BOTH, TITLE).answer is searchers.Answer.MISS


def test_another_title_by_the_first_artist_is_a_miss():
    catalogue = Catalogue({(ALONE, TITLE): found(5)}, {5: page(5, "Moonset")})
    assert asker(catalogue).ask(BOTH, TITLE).answer is searchers.Answer.MISS


# C. A refusal and an unread answer keep their meaning


def test_a_block_on_the_second_question_is_blocked_and_remembered_for_the_run():
    catalogue = Catalogue({(ALONE, TITLE): REFUSED})
    one = asker(catalogue)
    said = one.ask(BOTH, TITLE)
    assert (said.answer, said.question) == (searchers.Answer.BLOCKED, "second")
    assert one.ask(ALONE, "Moonset").answer is searchers.Answer.BLOCKED
    assert len(catalogue.asked) == 2


def test_a_rejected_token_on_the_second_question_is_the_runs_refusal():
    catalogue = Catalogue({(ALONE, TITLE): REJECTED})
    one = asker(catalogue)
    for _again in range(2):
        with pytest.raises(CratekitError) as refusal:
            one.ask(BOTH, TITLE)
        assert refusal.value.cause.reason == discogs.CREDENTIAL_REASON
    assert len(catalogue.asked) == 2


@pytest.mark.parametrize(("first", "answer"), [
    (REFUSED, "blocked"), (DOWN, "unreachable"), (searchers.Fetched(text="[]", status=200), "parse-break"),
])
def test_a_first_question_nobody_could_read_is_not_asked_again(first, answer):
    catalogue = Catalogue({(BOTH, TITLE): first})
    assert asker(catalogue).ask(BOTH, TITLE).answer.value == answer
    assert catalogue.asked == [(BOTH, TITLE)]


def test_an_unread_release_on_the_first_question_is_not_made_a_miss_by_the_second():
    catalogue = Catalogue({(BOTH, TITLE): found(5)}, {5: DOWN})
    said = asker(catalogue).ask(BOTH, TITLE)
    assert (said.answer, said.question) == (searchers.Answer.UNREACHABLE, "first")
    assert catalogue.asked == [(BOTH, TITLE)]


@pytest.mark.parametrize("questions, releases", [
    ({(ALONE, TITLE): DOWN}, {}), ({(ALONE, TITLE): found(5)}, {5: DOWN}),
])
def test_an_outage_on_the_second_question_is_never_a_miss(questions, releases):
    said = asker(Catalogue(questions, releases)).ask(BOTH, TITLE)
    assert (said.answer, said.question) == (searchers.Answer.UNREACHABLE, "second")


# D. The bound


def test_a_file_spends_at_most_eight_paced_requests_and_reads_no_release_twice():
    catalogue = Catalogue(
        {(BOTH, TITLE): found(1, 2, 3, 4), (ALONE, TITLE): found(2, 3, 5, 6, 7, 8)},
        {number: page(number, "Moonset") for number in range(1, 9)})
    naps: list[float] = []
    assert asker(catalogue, naps).ask(BOTH, TITLE).answer is searchers.Answer.MISS
    assert len(catalogue.asked) == 2
    assert catalogue.read == [1, 2, 3, 5, 6, 7]
    # Two searches and six releases, each waiting its turn at the one pacer.
    assert len(naps) == 8


# E. The record


def test_the_record_says_which_question_each_file_was_answered_by(cfg, tmp_path, silence, monkeypatch):  # noqa: F811
    folder = tmp_path / "staging"
    folder.mkdir()
    for name, artist, title in (
        ("a.flac", BOTH, TITLE), ("b.flac", ALONE, TITLE), ("c.flac", BOTH, "Moonset")):
        shutil.copy2(silence, folder / name)
        assert tags.write_tags(folder / name, {"artist": artist, "title": title})
    catalogue = Catalogue({(ALONE, TITLE): found(5)}, {5: page(5, TITLE)})
    bound(monkeypatch, searcher(catalogue))
    code, job, resumed = sweep(str(folder))
    assert code == int(ExitCode.OK), resumed
    kept = {
        (report["item"], one["source"]): (one["answer"], one["question"])
        for report in artifacts.committed(cfg, job.job_id) for one in report["answers"]
    }
    assert kept["a.flac", searchers.DISCOGS] == ("matched", "second")
    assert kept["b.flac", searchers.DISCOGS] == ("matched", "first")
    assert kept["c.flac", searchers.DISCOGS] == ("miss", "second")
    assert kept["c.flac", searchers.BEATPORT] == ("miss", "")


def test_the_record_says_whether_discogs_word_was_a_style_or_a_genre(cfg, tmp_path, silence, monkeypatch):  # noqa: F811
    """U1210. The genre reaches the file and the kept record names it as one."""
    folder = tmp_path / "staging"
    folder.mkdir()
    for name, title in (("a.flac", TITLE), ("b.flac", "Moonset")):
        shutil.copy2(silence, folder / name)
        assert tags.write_tags(folder / name, {"artist": ALONE, "title": title})
    catalogue = Catalogue(
        {(ALONE, TITLE): found(5), (ALONE, "Moonset"): found(6)},
        {5: page(5, TITLE, styles=(), genres=("Hip Hop",)), 6: page(6, "Moonset", styles=("Deep House",))})
    bound(monkeypatch, searcher(catalogue))
    code, job, resumed = sweep(str(folder))
    assert code == int(ExitCode.OK), resumed
    kept = {
        (report["item"], one["source"]): (one["source_genre"], one["word_kind"])
        for report in artifacts.committed(cfg, job.job_id) for one in report["answers"]
    }
    assert kept["a.flac", searchers.DISCOGS] == ("Hip Hop", "genre")
    assert kept["b.flac", searchers.DISCOGS] == ("Deep House", "style")
    assert kept["a.flac", searchers.BEATPORT][1] == ""
    assert tags.read_tag(folder / "a.flac", "genre") == "Hip-Hop"
