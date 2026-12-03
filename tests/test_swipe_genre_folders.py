"""U1065: Sift's genre list is every genre folder a genre word files into.

The list is read from the taxonomy, the tree organize and adoption file into:
each bucket's own folder in the taxonomy's order, then the source filed
bucket's style subs and every genre sub, alphabetical, each with the word
``tag set`` writes to file a row there. ``tests/test_swipe_service.py`` drives
the route and ``tests/test_swipe_genres.py`` a non electronic answer's plan.
"""

from __future__ import annotations

import json

import pytest

from cratekit.core import routing, taxonomy
from cratekit.core.cause import CratekitError
from cratekit.swipe import answers, genres
from cratekit.tagging import suggest

DECLARED = taxonomy.default_taxonomy()
FOLDERS = genres.folders(DECLARED)
BY_NAME = {(one.parent, one.folder): one for one in FOLDERS}

#: The shipped taxonomy's non electronic folders, each with the word that files it.
NON_ELECTRONIC = {
    "Afrobeat": "Afrobeat", "Caribbean": "Caribbean", "Classical": "Classical",
    "Folk": "Folk", "Funk": "Funk", "Pop": "NonElectronic / Pop", "Rock": "Rock",
}


def test_every_non_electronic_folder_is_offered_with_the_word_that_files_it():
    offered = {one.folder: one.genre for one in FOLDERS if one.parent == "NonElectronic"}
    assert offered == NON_ELECTRONIC


def test_the_buckets_come_first_in_the_taxonomys_order_and_the_rest_alphabetical():
    own = [one.folder for one in FOLDERS if not one.parent]
    declared = [bucket.display for bucket in DECLARED.buckets]
    assert own == [name for name in declared if name in own]
    assert own[:3] == ["Deep House", "Tech House", "Minimal / Deep Tech"]
    rest = [one.folder for one in FOLDERS if one.parent]
    assert rest == sorted(rest, key=str.casefold)
    assert [one for one in FOLDERS if one.parent] == list(FOLDERS[len(own):])
    assert BY_NAME[("Minimal / Deep Tech", "Rominimal")].genre == "Rominimal"


def test_the_list_keeps_every_genre_offered_before():
    """An older Mac offered each bucket whose name passed; every one is still offered."""
    before = [b.display for b in DECLARED.buckets if suggest.suggestable(DECLARED, b.display)]
    assert [one.genre for one in FOLDERS if not one.parent] == before


def test_each_word_files_a_row_into_its_own_folder():
    for one in FOLDERS:
        assert suggest.suggestable(DECLARED, one.genre), one
        bucket = next(b for b in DECLARED.buckets if b.display == (one.parent or one.folder))
        place = DECLARED.named_folder(one.genre)
        assert place is not None and place[0] == bucket.id, one
        sub = next((s for s in bucket.subs if s.display == one.folder), None)
        assert place[1] == (sub.id if sub is not None and bucket.sub_by_source else None), one
    assert len({one.genre for one in FOLDERS}) == len(FOLDERS)


def test_a_genre_subs_word_files_into_the_genre_sub_and_a_buckets_into_none():
    """The genre sub is a folder beside the bands: its word must reach it, a bucket's must not."""
    for one in FOLDERS:
        if not one.parent:
            bucket = next(b for b in DECLARED.buckets if b.display == one.folder)
            assert routing.genre_sub(DECLARED, bucket.id, one.genre) is None, one
    rominimal = BY_NAME[("Minimal / Deep Tech", "Rominimal")]
    assert routing.genre_sub(DECLARED, "minimal_deep_tech", rominimal.genre).id == "rominimal"


# Variants of the shipped taxonomy, as another library's copy may read.
SHIPPED = taxonomy.shipped_template_text("default")


def _variant(text: str) -> dict[tuple[str, str], str]:
    assert text != SHIPPED
    return {(one.parent, one.folder): one.genre for one in genres.folders(taxonomy.load_taxonomy(text))}


def test_a_style_sub_no_word_names_is_left_out_rather_than_given_another_genre():
    """With Caribbean's own row, alias and tag rows gone, only Bollywood, Latin and
    the like reach the folder: none names it, so it is not offered."""
    text = SHIPPED.replace('  { source = "Caribbean", sub = "caribbean" },\n', "")
    text = text.replace('  "Caribbean",\n  "Classical",', '  "Classical",', 1)
    text = "\n".join(line for line in text.split("\n") if 'tag = "Caribbean"' not in line)
    offered = _variant(text)
    assert ("NonElectronic", "Caribbean") not in offered
    assert offered[("NonElectronic", "Pop")] == "NonElectronic / Pop"


def test_a_bucket_never_takes_its_genre_subs_word():
    """With the bucket's own name too coarse, its folder is not offered by Rominimal,
    which files into the genre sub, and the genre sub keeps its own entry."""
    text = SHIPPED.replace("too_coarse_as_source = [", 'too_coarse_as_source = [\n  "Minimal / Deep Tech",', 1)
    offered = _variant(text)
    assert offered.get(("", "Minimal / Deep Tech")) != "Rominimal"
    assert offered[("Minimal / Deep Tech", "Rominimal")] == "Rominimal"


@pytest.mark.parametrize(("word", "folder", "names"), [
    ("Pop", "Pop", True), ("NonElectronic / Pop", "Pop", True), (" pop ", "Pop", True),
    ("Dance / Pop", "Dance / Pop", True), ("NonElectronic / Dance / Pop", "Dance / Pop", True),
    ("Bollywood", "Caribbean", False), ("K-Pop", "Pop", False), ("Popcorn", "Pop", False),
    ("Pop / Rock", "Pop", False),
])
def test_a_source_word_names_a_style_sub_only_by_its_whole_name(word, folder, names):
    assert genres._names(word, folder) is names


def test_a_style_sub_whose_name_holds_a_slash_is_offered_by_the_word_naming_it():
    text = SHIPPED.replace('id = "pop"\ndisplay = "Pop"', 'id = "pop"\ndisplay = "Dance / Pop"', 1)
    text = text.replace('"NonElectronic / Pop"', '"NonElectronic / Dance / Pop"')
    assert _variant(text)[("NonElectronic", "Dance / Pop")] == "NonElectronic / Dance / Pop"


def test_a_genre_sub_is_offered_by_the_tagger_word_its_sources_name_first():
    text = SHIPPED.replace('display = "Rominimal"\nsources = ["Rominimal"]',
                           'display = "Romanian Minimal"\nsources = ["Rominimal", "Romanian Minimal"]', 1)
    text = text.replace('  "Minimal / Deep Tech",\n  "Rominimal",\n', '  "Minimal / Deep Tech",\n  "Romanian Minimal",\n  "Rominimal",\n', 1)
    assert _variant(text)[("Minimal / Deep Tech", "Romanian Minimal")] == "Rominimal"


@pytest.mark.parametrize("name", [
    "NonElectronic", "Electronica / Other", "Favorites", "with vox", "Candy", "WIP", "INBOX",
    "Old", "Undated", "Low", "Med", "High", "Unsorted", "Record Labels", "INSPIRATION",
    "Sets and Long Tracks", "BY GENRE + ENERGY",
])
def test_no_working_parent_or_catch_all_folder_is_offered(name):
    assert all(name not in (one.folder, one.genre) for one in FOLDERS)


def test_no_month_or_quarter_folder_is_offered():
    assert not [one for one in FOLDERS if one.folder[:2].isdigit() or one.folder[:1] == "Q"]


def _batch(value: str) -> str:
    return json.dumps({"version": answers.BATCH_VERSION, "answers": [{
        "phone": "phone-a", "id": "a1", "content_id": "10", "location": "/music/a.flac",
        "kind": "genre", "value": value, "phone_time": "2026-12-01T10:00:00.000Z",
    }]})


def _is_genre(word: str) -> bool:
    return suggest.suggestable(DECLARED, word)


@pytest.mark.parametrize("word", sorted({one.genre for one in FOLDERS}))
def test_every_word_offered_is_accepted_by_the_answer_store(word):
    (answer,) = answers.parse_batch(_batch(word), _is_genre)
    assert answer.value == word


@pytest.mark.parametrize("word", ["NonElectronic", "Electronica / Other", "Not A Folder", "WIP"])
def test_a_name_that_is_no_genre_folder_is_refused_with_the_existing_cause(word):
    with pytest.raises(CratekitError) as refused:
        answers.parse_batch(_batch(word), _is_genre)
    assert refused.value.cause.reason == "swipe-batch-invalid"
    assert "is not a genre the active taxonomy declares" in str(refused.value)


def test_a_folder_reads_as_json_with_no_parent_for_a_buckets_own():
    assert BY_NAME[("NonElectronic", "Pop")].to_json() == {
        "genre": "NonElectronic / Pop", "folder": "Pop", "parent": "NonElectronic"}
    assert BY_NAME[("", "Techno")].to_json() == {"genre": "Techno", "folder": "Techno", "parent": None}
