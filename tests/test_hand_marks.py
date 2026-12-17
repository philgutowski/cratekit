"""The one rule for a value a person set by hand (U1025): ``cratekit.write.hand_marks``."""

from __future__ import annotations

import shutil
from datetime import date
from pathlib import Path

import pytest

from cratekit.core import tags
from cratekit.write import hand_marks
from tests._containers import synth_container


@pytest.fixture(scope="module")
def silence(tmp_path_factory) -> Path:
    return synth_container(tmp_path_factory.mktemp("silence"), ".flac")


def _copy(silence: Path, tmp_path: Path) -> Path:
    path = tmp_path / "track.flac"
    shutil.copy2(silence, path)
    return path


def test_an_unmarked_file_is_not_set_by_hand_and_a_marked_one_is(silence, tmp_path):
    path = _copy(silence, tmp_path)
    assert tags.write_genre(path, "Deep House")
    assert hand_marks.read_mark(path, "genre") == "" and not hand_marks.is_hand_set(path, "genre")
    assert tags.write_tags(path, {"genrehand": hand_marks.stamp(date(2026, 12, 1))})
    assert hand_marks.read_mark(path, "genre") == "2026-12-01"
    assert hand_marks.is_hand_set(path, "genre")


def test_a_file_whose_tags_cannot_be_read_counts_as_set_by_hand(tmp_path):
    """Absence is not read from a failure: a sweep would write over a person's value."""
    broken = tmp_path / "broken.flac"
    broken.write_bytes(b"not audio at all")
    assert hand_marks.read_mark(broken, "genre") is None
    assert hand_marks.is_hand_set(broken, "genre")
    assert hand_marks.is_hand_set(tmp_path / "gone.flac", "genre")


def test_a_field_nobody_marks_is_refused_rather_than_read_as_unmarked(silence, tmp_path):
    with pytest.raises(ValueError, match="no hand mark"):
        hand_marks.is_hand_set(_copy(silence, tmp_path), "title")


#: The marked fields that are nothing but their mark (U1125): a track is Peak exactly when a
#: person marked it, so there is no value beside the mark for the tag table to declare.
MARK_ONLY = frozenset({"peak"})


def test_every_marked_field_and_its_mark_are_fields_the_tag_table_declares():
    for field, mark in hand_marks.MARKS.items():
        assert mark in tags.FIELDS
        assert (field in tags.FIELDS) is (field not in MARK_ONLY)
        assert hand_marks.mark_of(field) == mark
    assert MARK_ONLY <= set(hand_marks.MARKS)


def test_the_peak_mark_is_read_as_every_mark_is(silence, tmp_path):
    path = _copy(silence, tmp_path)
    assert hand_marks.read_mark(path, "peak") == "" and not hand_marks.is_hand_set(path, "peak")
    assert tags.write_tags(path, {"peakhand": hand_marks.stamp(date(2026, 12, 16))})
    assert hand_marks.read_mark(path, "peak") == "2026-12-16"
    assert hand_marks.is_hand_set(path, "peak")
    assert not hand_marks.is_hand_set(path, "energylevel"), "one field's mark marks no other"
    broken = tmp_path / "broken.flac"
    broken.write_bytes(b"fLaC not audio")
    assert hand_marks.read_mark(broken, "peak") is None
    assert hand_marks.is_hand_set(broken, "peak"), "an unreadable mark is read as a mark"
