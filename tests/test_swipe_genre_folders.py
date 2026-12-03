"""U1064-b: Sift's genre list is every genre folder a genre word files into.

The list is read from the taxonomy, the tree organize and adoption file into:
each bucket's own folder in the taxonomy's order, then the source filed
bucket's style subs and every genre sub, alphabetical, each with the word
``tag set`` writes to file a row there. ``tests/test_swipe_service.py`` drives
the route and ``tests/test_swipe_genres.py`` a non electronic answer's plan.
"""

from __future__ import annotations

import json

import pytest

from cratekit.core import taxonomy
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
