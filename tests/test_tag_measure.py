"""U1203: ``crate tag measure`` scores a small model on the library's own tracks and writes none.

The sources and the split, pure; the model on synthetic vectors; then the verb
through the real dispatcher over real containers, a fake network standing where
the vocals extra's does. Every name is made up. D1 applies.
"""

from __future__ import annotations

import hashlib
import json
import shutil
from dataclasses import replace
from datetime import date, datetime, timezone
from pathlib import Path

import numpy as np
import pytest

from cratekit import cli
from cratekit.analysis import sound, vocals
from cratekit.cli import registry, tag_writes
from cratekit.cli.verbs import tag_measure
from cratekit.core import config, profiles, tag_write_log, tags, taxonomy
from cratekit.core.exit_codes import ExitCode
from cratekit.modules import extras
from cratekit.tagging import artifacts, feature_cache, genre_sources, measure, measure_report
from cratekit.tagging.genre_sources import Track
from tests import test_analysis_workers as _analysis_suite
from tests.cli_drive import drive

cfg = _analysis_suite.cfg
silence = _analysis_suite.silence

DECLARED = taxonomy.default_taxonomy()
DAY, LATER = date(2026, 12, 1), date(2026, 12, 9)
DEEP, TECH, TRANCE = "Deep House", "Tech House", "Trance"
ROOT = Path("/library")
NONE = genre_sources.index((), {})


@pytest.fixture(autouse=True)
def _unbound(monkeypatch):
    for name, value in (
        ("_VOCAL_LOADER", None), ("_VOCAL_MODEL", None), ("_VOCAL_FAILED", False),
        ("_VOCAL_FAILURE", None), ("_VOCAL_COLUMNS", None), ("_DECODER", None),
    ):
        monkeypatch.setattr(vocals, name, value)


def _track(name: str, artist: str = "Ana Vale", genre: str = DEEP, **fields) -> Track:
    return Track(ROOT / f"{name}.flac", artist, fields.pop("title", name), (genre,), **fields)


def _report(path: str, **fields) -> tuple[str, dict]:
    return "job", {"path": path, "genre_written": None, "skipped": None, "source": "", **fields}


def _source(track: Track, reports=(), logged=None) -> str:
    return genre_sources.source_of(track, genre_sources.index(reports, logged or {}), DECLARED)


# 1. Who gave a genre


def test_a_hand_mark_is_a_persons_genre_until_a_later_guess():
    marked = _track("a", by_hand=DAY)
    assert _source(marked) == genre_sources.BY_HAND
    # A guess the person then settled, the same day or a later one.
    assert _source(marked, logged={str(marked.path): DAY}) == genre_sources.BY_HAND
    # A file blanked since its mark, and guessed after.
    assert _source(marked, logged={str(marked.path): LATER}) == genre_sources.GUESSED


def test_a_guessed_genre_is_never_a_label_even_beside_a_catalogues_record():
    track = _track("a")
    gave = _report(str(track.path), genre_written=DEEP, source="discogs")
    assert _source(track, [gave]) == genre_sources.BY_CATALOGUE
    assert _source(track, [gave], {str(track.path): DAY}) == genre_sources.GUESSED


def test_a_guess_made_in_staging_is_tied_to_the_landed_file_by_artist_and_title():
    landed = _track("08A - 122 - Low Tide", "Ana Vale", title="Low Tide")
    staged = "/staging/pass/01 download.flac"
    missed = _report(staged, skipped="no-hit", asked={"artist": "Ana Vale", "title": "Low Tide"})
    assert _source(landed, [missed], {staged: DAY}) == genre_sources.GUESSED
    named = {"/staging/pass/Ana Vale - Low Tide.flac": DAY}
    assert _source(landed, (), named) == genre_sources.GUESSED, "the name alone ties it"
    assert _source(_track("b", title="High Tide"), [missed], named) == genre_sources.NO_RECORD


def test_a_catalogues_record_counts_only_while_the_file_carries_its_genre():
    gave = _report("/staging/x.flac", genre_written=DEEP, source="beatport",
                   asked={"artist": "Ana Vale", "title": "Low Tide"})
    track = _track("a", title="Low Tide")
    assert _source(track, [gave]) == genre_sources.BY_CATALOGUE
    assert _source(replace(track, genres=(TECH,)), [gave]) == genre_sources.NO_RECORD


def test_a_retag_answer_is_a_label_and_a_label_registrys_genre_is_not():
    track = _track("a")
    retag = ("job", {"path": str(track.path), "current": "Dance", "written": DEEP, "reason": ""})
    assert _source(track, [retag]) == genre_sources.BY_CATALOGUE
    by_label = _report(str(track.path), genre_written=DEEP, source="label-genre")
    assert _source(track, [by_label]) == genre_sources.BY_LABEL


@pytest.mark.parametrize(
    ("before", "after"),
    [
        ("Ana Vale - Low Tide", "08A - 122 - Ana Vale - Low Tide"),
        ("01 Low Tide", "08A - 122 - 01 Low Tide"),
        ("08A - 122 - Low Tide (Extended Mix)", "09A - 123 - Low Tide (Extended Mix)"),
        ("Low Tide (Extended Mix)", "whatever a person named it"),
        ("03. Low Tide (Extended Mix) - Ana Vale", "whatever a person named it"),
    ],
)
def test_a_guess_follows_its_file_through_a_rename(before, after):
    landed = _track(after, "Ana Vale", title="09A - 123 - Low Tide (Extended Mix)")
    records = genre_sources.index((), {f"/staging/{before}.flac": DAY})
    assert genre_sources.source_of(landed, records, DECLARED) == genre_sources.GUESSED
    assert genre_sources.untied(records, [landed]) == 0
    # A name with no artist is another artist's title too, and never outranks a hand mark.
    same = replace(_track("b", "Zed Marsh", title="Low Tide (Extended Mix)"), by_hand=DAY)
    assert genre_sources.source_of(same, records, DECLARED) == genre_sources.BY_HAND
    stranger = _track("08A - 122 - High Noon", "Bo Reed", title="High Noon")
    assert genre_sources.source_of(stranger, records, DECLARED) == genre_sources.NO_RECORD
    assert genre_sources.untied(records, [stranger]) == 1, "a guess nothing answers to is counted"


def test_the_last_of_two_guesses_is_the_one_a_hand_mark_is_read_against():
    track = _track("a", title="Low Tide", by_hand=date(2026, 12, 5))
    name = "/staging/Ana Vale - Low Tide.flac"
    for logged in ({str(track.path): LATER, name: DAY}, {name: LATER, str(track.path): DAY},
                   {name: LATER, "/staging/2/Ana Vale - Low Tide.flac": DAY}):
        assert _source(track, logged=logged) == genre_sources.GUESSED
    row = tag_write_log.Row(
        at=datetime(2026, 12, 9, 12, tzinfo=timezone.utc), path="/a.flac", verb="tag guess",
        action=tag_write_log.WRITE, fields=("genre",), size_before=1, size_after=1, no_op=False,
    )
    rows = (row, replace(row, at=datetime(2026, 12, 1, 12, tzinfo=timezone.utc)),
            replace(row, path="/b.flac", verb="tag folder"))
    reading = tag_write_log.Reading(rows=rows, unreadable=0)
    assert tag_writes.last_written(reading, "genre", genre_sources.GUESSING) == {"/a.flac": LATER}


def test_a_hand_mark_with_no_day_still_marks_and_every_guess_is_later(silence, tmp_path):
    path = tmp_path / "a.flac"
    shutil.copy2(silence, path)
    assert tags.write_tags(path, {"artist": "Ana Vale", "genre": DEEP, "genrehand": "yes"})
    track = genre_sources.read_track(path)
    assert track.by_hand == date.min and track.title == "a", "the title is read off the name"
    assert _source(track) == genre_sources.BY_HAND
    assert _source(track, logged={str(path): DAY}) == genre_sources.GUESSED


@pytest.mark.parametrize("skipped", ["no-hit", "unmapped-genre", "sources-unread", "no-isrc"])
def test_a_genre_on_a_file_every_catalogue_missed_is_left_out(skipped):
    track = _track("a")
    assert _source(track, [_report(str(track.path), skipped=skipped)]) == genre_sources.MISSED
    had = _report(str(track.path), skipped="has-genre")
    assert _source(track, [had]) == genre_sources.NO_RECORD


def test_every_other_file_is_left_out_by_name():
    assert _source(replace(_track("a"), readable=False)) == genre_sources.UNREADABLE
    assert _source(replace(_track("a"), genres=())) == genre_sources.NO_GENRE
    assert _source(replace(_track("a"), genres=(DEEP, TECH))) == genre_sources.SEVERAL
    assert _source(_track("a", genre="Electronic")) == genre_sources.TOO_COARSE
    assert _source(_track("a", artist="Various Artists")) == genre_sources.NO_ARTIST
    assert _source(_track("a", artist="", by_hand=DAY)) == genre_sources.NO_ARTIST
    assert _source(_track("a")) == genre_sources.NO_RECORD


# 2. What two tracks share


@pytest.mark.parametrize(
    ("one", "other"),
    [
        (("Ana Vale", "Low Tide"), ("ANA VALE", "Another")),
        (("Ana Vale & Bo Reed", "Low Tide"), ("Bo Reed", "Another")),
        (("Ana Vale x Bo Reed", "Low Tide"), ("Bo Reed", "Another")),
        (("Ana Vale", "Low Tide (feat. Bo Reed)"), ("Bo Reed", "Another")),
        (("Ana Vale", "Low Tide feat. Bo Reed"), ("Bo Reed", "Another")),
        (("Ana Vale", "Low Tide (Bo Reed Extended Remix)"), ("Bo Reed", "Another")),
        (("Ana Vale", "Low Tide (Cy Marsh & Bo Reed Remix)"), ("Bo Reed", "Another")),
        (("Ana Vale", "Low Tide - Bo Reed Remix"), ("Bo Reed", "Another")),
        (("Ana Vale", "Low Tide (Extended Mix)"), ("Cy Marsh", "Low Tide (Cy Marsh Dub)")),
        (("Ana Vale", "08A - 122 - Low Tide (Extended Mix)"), ("Cy Marsh", "09A - 126 - Low Tide (Dub)")),
        (("Cy Marsh", "Ana Vale - Low Tide (Cy Marsh Remix)"), ("Bo Reed", "Low Tide")),
        (("Cy Marsh", "Ana Vale - Low Tide (Cy Marsh Remix)"), ("Ana Vale", "Another")),
        *(
            ((artist, "Low Tide"), ("Bo Reed", "Another"))
            for artist in (
                "Ana Vale (feat. Bo Reed)", "Ana Vale [Bo Reed]", "Ana Vale \u00d7 Bo Reed",
                "Ana Vale \u00b7 Bo Reed", "Ana Vale a.k.a. Bo Reed", "Bo Reed (UK)", "DJ Bo Reed",
                "The Bo Reed", "B\u00f8 Reed", "BoReed", "Ana Vale y Bo Reed",
            )
        ),
        *(
            (("Ana Vale", f"Low Tide {version}"), ("Bo Reed", "Another"))
            for version in (
                "(Bo Reed Rmx)", "(Bo Reed Re-Edit)", "(Bo Reed Re-Work)", "(Bo Reed Refix)",
                "(Bo Reed Warehouse Mix)", "(Bo Reed Deep Remix)", "(Bo Reed's Night Mix)",
                "(Remixed by Bo Reed)", "(Remix by Bo Reed)", "(prod. Bo Reed)", "{Bo Reed Remix}",
                "Bo Reed Remix", "- Bo Reed Rmx", "w/ Bo Reed",
            )
        ),
        # Names a describing word, a version word or a number opens or ends.
        *(
            (("Ana Vale", f"Low Tide ({name} {version})"), (name, "Another"))
            for name in (
                "Deep Tide", "A-Vale", "A Man Called Reed", "New Harbour", "Radio Reed", "707 Reed",
                "Session Vale", "Vale Disco", "Deep House", "The Dub",
            )
            for version in ("Remix", "Extended Remix", "Night Mix")
        ),
        (("Ana Vale - Bo Reed", "Low Tide"), ("Bo Reed", "Another")),
        (("Ana Vale", "Low Tide 2019"), ("Bo Reed", "Low Tide")),
        (("Ana Vale", "Low Tide / High Noon"), ("Bo Reed", "High Noon")),
        *(
            (("Ana Vale", f"Low Tide{version}"), ("Bo Reed", "Low Tide"))
            for version in (" - Live", " Remix", " VIP", " Extended Mix", " Bo Reed Remix", " w/ Cy")
        ),
    ],
)
def test_two_tracks_sharing_an_artist_or_a_title_share_a_key(one, other):
    first, second = measure.keyed([_track("a", artist, title=title) for artist, title in (one, other)])
    assert not first.isdisjoint(second)


def test_two_strangers_share_nothing_and_one_isrc_is_one_recording():
    first = _track("a", "Ana Vale (UK)", title="08A - 122 - Low Tide (Extended Mix)")
    for title in ("High Noon (Extended Mix)", "08A - 122 - High Noon - Live", "High Remix (Dub)"):
        second = _track("b", "Bo Reed (UK)", title=title)
        assert measure.keys_of(first).isdisjoint(measure.keys_of(second)), title
    first, second = (replace(one, isrc="GBABC2600001") for one in (first, second))
    assert not measure.keys_of(first).isdisjoint(measure.keys_of(second))


def test_every_value_of_an_artist_tag_is_an_artist(silence, tmp_path):
    path = tmp_path / "a.flac"
    shutil.copy2(silence, path)
    assert tags.write_tag_values(path, "artist", ("Ana Vale", "Bo Reed"))
    track = genre_sources.read_track(path)
    assert track.artist == "Ana Vale" and track.credits == ("Ana Vale", "Bo Reed")
    first, second = measure.keyed([track, _track("b", "Bo Reed", title="Another")])
    assert not first.isdisjoint(second)


# 3. The model


SPOTS = {DEEP: 0, TECH: 1, TRANCE: 2}


def _example(name: str, artist: str, genre: str, *, says: str = "", title: str = "",
             source: str = genre_sources.BY_CATALOGUE) -> measure.Example:
    """A track whose vector points at ``says``, its own genre when not given, with a
    little noise of its own."""
    noise = np.random.default_rng(int(hashlib.sha256(name.encode()).hexdigest()[:8], 16))
    vector = noise.normal(scale=0.2, size=12)
    vector[SPOTS[says or genre]] += 2.0
    return measure.Example(_track(name, artist, genre, title=title or name), source, vector)


def _library(genres=(DEEP, TECH, TRANCE), artists: int = 12, each: int = 3) -> list:
    return [
        _example(f"{genre} {who} {at}", f"{genre} Player {who}", genre)
        for genre in genres for who in range(artists) for at in range(each)
    ]


def _answered(examples, *, floor: int = 10, seed: int = 0) -> measure.Measured:
    rule = measure.Rule.over([one.track for one in examples], DECLARED)
    return measure.measure(examples, rule, floor=floor, seed=seed)


def _measured(examples, **asked) -> dict:
    return measure.figures(_answered(examples, **asked))


def test_a_genre_that_can_be_heard_is_named_and_beats_the_commonest():
    # One track an artist, so tag guess's rule has nothing to go on.
    found = _measured(_library(artists=30, each=1))
    assert found["tracks"] == 90
    assert found["model"]["right"] >= 88
    assert found["rule"]["answered"] == 0 and found["rule"]["right"] == 0
    assert found["commonest"]["right"] == 30
    assert found["beats_both"] is True


def test_no_part_shares_a_key_with_what_its_model_was_taught():
    examples = [
        *_library(),
        # A remixer in every genre, and one title three artists made versions of.
        *(_example(f"r{at}", f"Lone {at}", TECH, title=f"Song {at} (Bo Reed Remix)") for at in range(8)),
        *(_example(f"v{at}", f"Cover {at}", DEEP, title=f"Low Tide (Take {at} Edit)") for at in range(8)),
    ]
    tracks = [one.track for one in examples]
    keys = measure.keyed(tracks)
    scored = []
    taken = 0
    for fold in range(measure.FOLDS):
        training, scoring = measure.split(tracks, keys, fold, seed=3)
        taught = frozenset().union(*(keys[at] for at in training))
        heard = frozenset().union(*(keys[at] for at in scoring))
        assert training and scoring and taught.isdisjoint(heard)
        scored += scoring
        taken += len(examples) - len(training) - len(scoring)
    assert sorted(scored) == list(range(len(examples))), "every track is scored once"
    assert taken, "the shared remixer and title cost some tracks their place"


def test_an_artists_own_sound_never_counts_as_knowing_the_genre():
    """Every artist sounds like nobody else and nothing says the genre, so a model
    scored on artists it was taught would read near perfect."""
    examples = []
    for who in range(40):
        genre = (DEEP, TECH)[who % 2]
        vector = np.random.default_rng(who).normal(size=60)
        examples += [
            measure.Example(_track(f"{who} {at}", f"Player {who}", genre), "by-hand", vector)
            for at in range(4)
        ]
    found = _measured(examples)
    assert found["tracks"] == 160
    assert found["model"]["right_share"] < 75
    assert found["rule"]["right"] == 160, "the rule keeps the artist's other tracks"
    assert found["beats_both"] is False


def test_a_genre_under_the_floor_is_named_and_left_out():
    few = [_example(f"few {at}", f"Few {at}", TRANCE) for at in range(9)]
    one_artist = [_example(f"solo {at}", "Solo", "Disco", says=TRANCE) for at in range(20)]
    found = _measured([*_library((DEEP, TECH)), *few, *one_artist])
    assert found["tracks"] == 72, "the headline counts neither"
    assert [one["genre"] for one in found["genres"]] == [DEEP, TECH]
    assert found["too_small"] == [
        {"genre": "Disco", "tracks": 20, "artists": 1},
        {"genre": TRANCE, "tracks": 9, "artists": 9},
    ]
    assert TRANCE not in {one["named"] for one in found["confused"]}


def test_the_confused_pairs_and_the_cuts_count_what_was_said():
    wrong = [_example(f"odd {at}", f"Odd {at}", DEEP, says=TECH) for at in range(4)]
    found = _measured([*_library((DEEP, TECH)), *wrong])
    assert found["confused"][0] == {"genre": DEEP, "named": TECH, "tracks": 4, "share": 10.0}
    every, *rest = found["cuts"]
    assert every["cut"] == 0 and every["unanswered_share"] == 0
    assert every["right_share"] == found["model"]["right_share"]
    left = [one["unanswered_share"] for one in found["cuts"]]
    assert left == sorted(left) and len(rest) == len(measure.CUTS) - 1
    assert all(one["right"] <= one["answered"] for one in found["cuts"])


def test_a_cut_no_answer_reaches_is_none_right_and_not_zero():
    answers = (measure.Answer(DEEP, said=DEEP, sure=0.6, ruled="", common=DEEP),)
    found = measure.figures(measure.Measured(answers, (), {}))
    top = found["cuts"][-1]
    assert top == {"cut": 0.95, "answered": 0, "right": 0, "right_share": None,
                   "unanswered_share": 100.0}


def test_two_runs_give_the_same_figures_and_the_order_handed_in_is_no_matter():
    examples = _library(each=2)
    once = _answered(examples, seed=7)
    assert _answered(list(reversed(examples)), seed=7) == once, "to the last digit"
    assert _answered(examples, seed=8).parts != once.parts


def test_the_rule_is_given_the_track_with_its_own_genre_hidden():
    alone = _track("alone", "Solo", DEEP)
    beside = _track("beside", "Solo", TECH)
    assert measure.Rule.over([alone], DECLARED).answer(alone) == ""
    assert measure.Rule.over([alone, beside], DECLARED).answer(alone) == TECH


def test_the_verdict_reads_beating_one_of_the_two_as_not_worth_it():
    figures = {"tracks": 10, "beats_both": False}
    assert measure_report.verdict(figures) == measure_report.NOT_WORTH
    assert measure_report.verdict({"tracks": 10, "beats_both": True}) == measure_report.WORTH
    assert measure_report.verdict({"tracks": 0, "beats_both": False}) == measure_report.NOTHING
    # Beating the rule alone, by one that always says the commonest being right as often.
    alone = (measure.Answer(DEEP, DEEP, 0.9, "", DEEP), measure.Answer(TECH, DEEP, 0.9, "", DEEP))
    assert measure.figures(measure.Measured(alone, (), {}))["beats_both"] is False
    # Beating the commonest alone, by a rule being right as often.
    tie = (measure.Answer(DEEP, DEEP, 0.9, DEEP, TRANCE), measure.Answer(TECH, DEEP, 0.9, "", TRANCE))
    assert measure.figures(measure.Measured(tie, (), {}))["beats_both"] is False


def test_each_genres_shares_are_of_the_right_whole():
    answers = (
        measure.Answer(DEEP, DEEP, 0.9, TECH, DEEP), measure.Answer(DEEP, TECH, 0.9, DEEP, DEEP),
        measure.Answer(DEEP, TECH, 0.9, "", DEEP), measure.Answer(DEEP, DEEP, 0.4, "", DEEP),
        measure.Answer(TECH, DEEP, 0.9, TECH, DEEP),
    )
    deep, tech = measure.figures(measure.Measured(answers, (), {}))["genres"]
    assert (deep["right_share"], deep["named_right_share"], deep["rule_right_share"]) == (50, 66.7, 25)
    assert (tech["right_share"], tech["named_right_share"], tech["rule_right_share"]) == (0, 0, 100)


# 4. How a track is heard


class _Layer:
    """The network's last layer, as far as a hook on it goes."""

    def __init__(self) -> None:
        self.hooks: list = []

    def register_forward_pre_hook(self, hook):
        self.hooks.append(hook)
        return self

    def remove(self) -> None:
        self.hooks.clear()


class _Row(np.ndarray):
    """An array answering the three calls a tensor is read through."""

    def detach(self):
        return self

    cpu = detach

    def numpy(self):
        return np.asarray(self)


class FakeNetwork:
    """Hears a file's level as one of two sounds, and counts how often it is asked."""

    labels = ("Singing", "Male singing", "Female singing")
    asked = 0

    def __init__(self) -> None:
        self.model = type("Net", (), {"fc_audioset": _Layer()})()

    def inference(self, batch):
        type(self).asked += 1
        kept = np.zeros((1, 2, 16))
        kept[0, :, int(round(float(batch.max()) * 10))] = [1.0, 3.0]
        for hook in self.model.fc_audioset.hooks:
            hook(self.model.fc_audioset, (kept.view(_Row),))
        return np.zeros((1, 2, 3))


def test_the_vector_is_the_mean_of_what_reaches_the_last_layer():
    network = FakeNetwork()
    found = sound.vector(network, np.full(32000, 0.4, dtype=np.float32))
    assert found.shape == (16,) and found[4] == 2.0 and found.sum() == 2.0
    assert network.model.fc_audioset.hooks == [], "the hook is taken off again"
    with pytest.raises(ValueError, match="fc_audioset"):
        sound.vector(object(), np.zeros(32000))


def test_a_number_that_is_not_one_and_a_set_too_large_are_reasons(monkeypatch, tmp_path):
    class Broken(FakeNetwork):
        def inference(self, batch):
            self.model.fc_audioset.hooks[0](None, (np.full((1, 1, 4), np.nan).view(_Row),))

    monkeypatch.setattr(vocals, "_VOCAL_LOADER", Broken)
    monkeypatch.setattr(vocals, "_DECODER", lambda path: np.ones(32000, dtype=np.float32))
    path = tmp_path / "a.flac"
    path.write_bytes(b"x")
    assert sound.hear(path) == (None, vocals.REASON_INFERENCE_FAILED)
    monkeypatch.setattr(vocals, "is_oversize", lambda path: True)
    assert sound.hear(path) == (None, vocals.REASON_AUDIO_TOO_LARGE)


def test_a_vector_reads_back_as_it_was_handed_over_and_only_for_its_recipe(cfg, tmp_path):
    path = tmp_path / "a.flac"
    path.write_bytes(b"x")
    cache = feature_cache.Cache(cfg, "one")
    made = cache.put(path, np.array([0.1, 1 / 3]), 1.5)
    found = feature_cache.Cache(cfg, "one").get(path)
    assert (made.vector == found.vector).all() and found.seconds == 1.5
    assert feature_cache.Cache(cfg, "another").get(path) is None


def test_a_long_track_is_heard_in_even_windows_and_a_short_one_whole():
    size = sound.WINDOW_SAMPLES
    long = np.arange(size * 60, dtype=np.float32)
    heard = sound.windows(long)
    assert [one.size for one in heard] == [size] * sound.WINDOWS
    assert heard[0][0] == 0 and heard[-1][-1] == long[-1]
    assert sum(one.size for one in sound.windows(long[: size * 2 + 40000])) == size * 2 + 40000
    assert sound.windows(np.ones(10))[0].size == 32000


# 5. The verb


LEVELS = {DEEP: 0.1, TECH: 0.2, TRANCE: 0.3}


@pytest.fixture
def library(cfg, silence, monkeypatch):
    """Two genres of six artists each on record, tagged on real files, and the fake network."""
    FakeNetwork.asked = 0
    monkeypatch.setattr(vocals, "_VOCAL_LOADER", FakeNetwork)

    def decode(path):
        level = LEVELS[Path(path).parent.name]
        return None if "broken" in Path(path).name else np.full(32000, level, dtype=np.float32)

    monkeypatch.setattr(vocals, "_DECODER", decode)
    root = Path(cfg.library.root) / "Music"

    def add(name: str, artist: str, genre: str, *, by: str = "hand") -> Path:
        path = root / genre / f"{name}.flac"
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(silence, path)
        fields = {"title": name, "artist": artist, "genre": genre}
        if by == "hand":
            fields["genrehand"] = "2026-12-01"
        with tag_write_log.verb(by if by.startswith("tag ") else "test"):
            assert tags.write_tags(path, fields)
        return path

    for genre in (DEEP, TECH):
        for who in range(6):
            add(f"{genre} tune {who}", f"{genre} Player {who}", genre)
    return add


def _run(*flags: str) -> dict:
    code, envelope = drive(["tag", "measure", "--floor", "5", *flags])
    assert code == int(ExitCode.OK), envelope
    return envelope


def _tree(root: Path) -> dict[str, tuple[str, int]]:
    return {
        str(path.relative_to(root)): (
            hashlib.sha256(path.read_bytes()).hexdigest(), path.stat().st_mtime_ns
        )
        for path in sorted(root.rglob("*")) if path.is_file()
    }


def test_the_verb_scores_the_library_and_writes_its_two_files_alone(cfg, library):
    library("a guess", "Guess Player", TECH, by="tag guess")
    library("unsourced", "Old Player", DEEP, by="nobody")
    library("broken", "Broken Player", DEEP)
    root = Path(cfg.library.root)
    before = _tree(root)
    summary = _run()["data"]["summary"]
    after = _tree(root)

    cache = config.state_path(feature_cache.STATE_KEY, cfg)
    report = config.state_path(measure_report.STATE_KEY, cfg)
    wrote = {str(one.relative_to(root)) for one in (cache, report)}
    assert {name for name in after if before.get(name) != after[name]} - {
        f"{cache.relative_to(root)}.lock"
    } == wrote
    assert not set(before) - set(after)

    assert summary["sources"] == {"by-hand": 13, "by-catalogue": 0, "no-record": 1}
    assert summary["left_out"]["guessed"] == 1
    assert summary["heard"]["now"] == 13
    assert summary["heard"]["failed"] == {vocals.REASON_AUDIO_UNDECODABLE: 1}
    assert summary["heard"]["seconds_per_track"] is not None
    assert summary["on_record"]["tracks"] == 12, "neither the guess nor the unsourced one"
    assert summary["with_no_record"]["tracks"] == 13
    assert summary["on_record"]["model"]["right"] == 12
    assert summary["verdict"] == measure_report.WORTH

    text = report.read_text(encoding="utf-8")
    assert "1 a genre tag guess or tag suggest wrote" in text and "could not be decoded" in text
    assert "Player" not in text and "tune" not in text, "genres and counts alone"
    assert "a guess" not in cache.read_text(), "a guess is not even listened to"


def test_a_catalogues_record_in_the_job_store_makes_a_track_a_label(cfg, library):
    path = library("matched", "New Player", DEEP, by="nobody")
    artifacts.commit(cfg, "a-job", 0, _report(str(path), genre_written=DEEP, source="discogs")[1])
    assert _run()["data"]["summary"]["sources"]["by-catalogue"] == 1


def test_a_stopped_run_resumes_and_no_vector_is_made_twice(cfg, library, monkeypatch):
    whole = vocals._DECODER
    calls = []

    def stops(path):
        calls.append(path)
        if len(calls) == 6:
            raise KeyboardInterrupt
        return whole(path)

    monkeypatch.setattr(vocals, "_DECODER", stops)
    with pytest.raises(KeyboardInterrupt):
        drive(["tag", "measure", "--floor", "5"])
    assert FakeNetwork.asked == 5
    monkeypatch.setattr(vocals, "_DECODER", whole)

    resumed = _run()["data"]["summary"]
    assert (resumed["heard"]["kept"], resumed["heard"]["now"]) == (5, 7)
    assert FakeNetwork.asked == 12, "each track once over the two runs"
    # Kept vectors need no network, and give the same figures.
    monkeypatch.setattr(vocals, "_VOCAL_LOADER", None)
    monkeypatch.setattr(vocals, "_VOCAL_MODEL", None)
    again = _run()["data"]["summary"]
    assert again["heard"]["now"] == 0
    for key in ("on_record", "with_no_record", "verdict"):
        assert again[key] == resumed[key]
    assert again["heard"]["seconds_per_track"] == resumed["heard"]["seconds_per_track"]


def test_a_changed_file_is_heard_again_and_a_torn_line_is_counted(cfg, library):
    _run()
    cache = config.state_path(feature_cache.STATE_KEY, cfg)
    whole = cache.read_bytes()
    cache.write_bytes(whole[:-40])
    summary = _run()["data"]["summary"]
    assert summary["cache_lines_unread"] == 1 and summary["heard"]["now"] == 1
    path = Path(cfg.library.root) / "Music" / DEEP / f"{DEEP} tune 0.flac"
    assert tags.write_tags(path, {"title": "renamed"})
    summary = _run()["data"]["summary"]
    assert summary["cache_lines_unread"] == 1 and summary["heard"]["now"] == 1
    lines = [json.loads(line) for line in cache.read_bytes().splitlines() if line.endswith(b"}")]
    assert len(lines) == 11 + 1 + 1


def test_a_sample_listens_to_that_many_and_to_the_ones_on_record_first(cfg, library):
    for who in range(6):
        library(f"old {who}", f"Old Player {who}", TRANCE, by="nobody")
    summary = _run("--sample", "4")["data"]["summary"]
    assert summary["chosen"] == 4 and FakeNetwork.asked == 4
    assert summary["with_no_record"]["tracks"] == 0
    summary = _run("--sample", "14")["data"]["summary"]
    assert summary["heard"] | {"seconds_per_track": 0, "failed": {}} == {
        "kept": 4, "now": 10, "failed": {}, "seconds_per_track": 0}
    assert summary["on_record"]["tracks"] == 12, "every one on record, and two with none"


def test_without_the_extra_the_verb_prints_its_install_command(cfg, library, monkeypatch):
    monkeypatch.setattr(vocals, "_VOCAL_LOADER", None)
    monkeypatch.setattr(
        vocals, "requirement",
        lambda: (vocals.MISSING_EXTRA, f"the 'vocals' extra is not installed; {vocals.install()}"),
    )
    code, envelope = drive(["tag", "measure", "--floor", "5"])
    assert code == int(ExitCode.MODULE_UNAVAILABLE)
    assert envelope["cause"]["reason"] == "module-extras-missing"
    assert extras.install_command("vocals") in envelope["cause"]["message"]
    assert not config.state_path(measure_report.STATE_KEY, cfg).exists()

    def importer(name: str):
        raise ImportError("torch is not installed", name="torch")

    parser = cli.build_parser(
        [registry.entry("tag.measure")], membership=profiles.resolve("full"), importer=importer
    )
    args = parser.parse_args(["tag", "measure"])
    assert cli._stub_cause(args._entry, args._stub).detail["install"] == vocals.install()


def test_a_model_that_will_not_load_stops_the_run_and_blames_no_track(cfg, library, monkeypatch):
    def fails():
        raise OSError("the checkpoint is cut short")

    monkeypatch.setattr(vocals, "_VOCAL_LOADER", fails)
    code, envelope = drive(["tag", "measure", "--floor", "5"])
    assert code == int(ExitCode.MODULE_UNAVAILABLE), envelope
    assert not config.state_path(feature_cache.STATE_KEY, cfg).exists()


def _said(envelope: dict, key: str) -> str:
    return next(
        one["detail"] for one in envelope["data"]["checks"] if one["key"] == f"measure.{key}"
    )


def test_a_folder_is_measured_against_the_rule_of_the_whole_library(cfg, library):
    for who in range(6):
        for at in range(3):
            path = library(f"more {who} {at}", f"{DEEP} Player {who}", DEEP, by="nobody")
            path.rename(path.parent.parent / path.name)
    folder = Path(cfg.library.root) / "Music" / DEEP
    envelope = _run(str(folder))
    summary = envelope["data"]["summary"]
    assert summary["tracks"] == 6 and summary["on_record"]["rule"]["right"] == 6
    assert summary["part"] == f"Music/{DEEP}" and f"the folder Music/{DEEP}" in _said(envelope, "measured")
    link = Path(cfg.library.root).parent / "way in"
    link.symlink_to(folder, target_is_directory=True)
    again = _run(str(link))["data"]["summary"]
    assert again["heard"]["now"] == 0 and again["on_record"] == summary["on_record"]


@pytest.mark.parametrize("name", ["linked", ".held", "outside", "above"])
def test_a_folder_the_librarys_own_walk_passes_over_is_measured(cfg, library, name):
    root = Path(cfg.library.root)
    away = root.parent / "away" / DEEP
    home = root / "Music" / DEEP
    asked = {"linked": root / "Linked", ".held": root / ".held", "outside": away,
             "above": root.parent / "up"}[name]
    if name == "above":
        asked.symlink_to(root.parent, target_is_directory=True)
    else:
        target = root / ".held" / DEEP if name == ".held" else away
        target.mkdir(parents=True)
        for who in range(6):
            made = library(f"other {who}", f"{DEEP} Player {who}", DEEP)
            made.rename(target / made.name)
        if name == "linked":
            asked.symlink_to(away.parent, target_is_directory=True)
    library("123", "Lost Player", TECH, by="tag guess").rename(home / "gone.flac")
    summary = _run(str(asked))["data"]["summary"]
    if name == "above":
        # Every file once, as the library spells it, so no track's own genre is a vote.
        assert summary["on_record"]["tracks"] == 12 and summary["on_record"]["rule"]["answered"] == 0
        return
    assert summary["tracks"] == 6
    assert summary["on_record"]["rule"]["right"] == 6, "the library's tracks beside them"


def test_a_real_guess_renamed_since_is_left_out_and_one_lost_is_counted(cfg, library):
    path = library("01 Night Swim", "New Player", TECH, by="tag guess")
    path = path.rename(path.with_name("08A - 122 - 01 Night Swim.flac"))
    assert tags.write_tags(path, {"title": "08A - 122 - 01 Night Swim"})
    lost = library("123456789", "Other Player", TECH, by="tag guess")
    lost = lost.rename(lost.with_name("09A - 122 - Slow Boat.flac"))
    assert tags.write_tags(lost, {"title": "Slow Boat"})
    envelope = _run()
    summary = envelope["data"]["summary"]
    assert summary["left_out"]["guessed"] == 1 and summary["guesses_untied"] == 1
    assert "1 files a guess was written on answer to no track" in _said(envelope, "guesses")
    tag_write_log.path_for().unlink()
    assert "no record of tag writes" in _said(_run(), "guesses")


def test_when_nothing_is_scored_the_reason_is_the_true_one(cfg, library, monkeypatch):
    envelope = _run("--sample", "4")
    assert _said(envelope, "verdict").startswith("The sample is too small")
    assert "A sample of 4 tracks" in _said(envelope, "measured")
    folder = library("lone", "Lone Player", TRANCE, by="nobody").parent
    for who in range(5):
        library(f"more {who}", f"Lone Player {who}", TRANCE, by="nobody")
    envelope = _run(str(folder), "--sample", "5")
    assert envelope["data"]["summary"]["with_no_record"]["tracks"] == 5
    assert _said(envelope, "verdict").startswith("No genre has enough tracks whose genre is on")
    shutil.rmtree(folder)
    config.state_path(feature_cache.STATE_KEY, cfg).unlink()
    monkeypatch.setattr(vocals, "_DECODER", lambda path: None)
    envelope = _run()
    assert envelope["data"]["summary"]["verdict"] == measure_report.NOTHING
    assert _said(envelope, "verdict").startswith("None of the 12 tracks could be listened to")


def test_every_genre_not_scored_is_named_heard_or_not(cfg, library):
    for who in range(6):
        library(f"broken {who}", f"Low Player {who}", TRANCE)
    library("rare", "Rare Player", "Disco")
    for flags in ((), ("--sample", "500")):
        summary = _run(*flags)["data"]["summary"]
        assert summary["sample"] is None, "a sample that takes every track is no sample"
        assert summary["on_record"]["unscored"] == [
            {"genre": TRANCE, "tracks": 6, "artists": 6, "heard": 0},
            {"genre": "Disco", "tracks": 1, "artists": 1, "heard": 0},
        ]
    report = config.state_path(measure_report.STATE_KEY, cfg).read_text(encoding="utf-8")
    assert "| Disco | 1 | 1 | 0 |" in report


def test_records_that_cannot_be_read_are_said(cfg, library):
    torn = artifacts.commit(cfg, "a-job", 0, _report("/staging/x.flac", skipped="no-hit")[1])
    torn.write_text("{", encoding="utf-8")
    with tag_write_log.path_for().open("ab") as handle:
        handle.write(b"torn\n")
    envelope = _run()
    summary = envelope["data"]["summary"]
    assert (summary["records_unread"], summary["log_lines_unread"]) == (1, 1)
    assert "1 tagging records and 1 lines" in _said(envelope, "records-unread")


def test_nothing_to_score_is_said_and_is_no_verdict(cfg):
    code, envelope = drive(["tag", "measure"])
    assert code == int(ExitCode.OK) and envelope["outcome"] == "no_op"
    assert envelope["data"]["summary"]["verdict"] == measure_report.NOTHING
    code, envelope = drive(["tag", "measure", str(Path(cfg.library.root) / "absent")])
    assert envelope["cause"]["reason"] == "source-missing"


def test_the_verb_declares_no_write_and_no_gate():
    entry = registry.entry("tag.measure")
    assert not entry.writes and not entry.gates and not entry.destructive
    assert tag_measure.spread(list(range(10)), 4) == [0, 2, 5, 7]
