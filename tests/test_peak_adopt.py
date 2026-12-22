"""U1125: adoption and the landing file by the peak hand mark, and never move a track out of Peak.

Peak is a band only a person fills. The census reads the mark off the file with
the energy level, the plan files a marked track into its bucket's Peak band
whatever its level, ``adopt move`` moves a marked track there and says the mark
decided it, and a track sitting in a Peak place with no mark on its file is
listed and never moved, since a person may have put it there in rekordbox.
Every file is a real container tagged by the product's own writer, and every
name is made up.
"""

from __future__ import annotations

import shutil
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest

from cratekit.adopt import move as adopt_move
from cratekit.adopt import move_cli
from cratekit.adopt import plan as adopt_plan
from cratekit.adopt import scan as adopt_scan
from cratekit.core import tags, taxonomy
from cratekit.intake import filing, ingest
from tests.test_adopt_energy import _row, _track
from tests.test_adopt_energy import cfg as cfg  # noqa: PLC0414
from tests.test_adopt_energy import library as library  # noqa: PLC0414
from tests.test_adopt_energy import silence as silence  # noqa: PLC0414
from tests.test_adopt_move import (
    DECLARED,
    HERE,
    HIGH,
    MED,
    SINK,
    THERE,
    TREE_ID,
    _adoption,
    _left_counts,
    _moves,
    _refused,
    _scanned,
)

PEAK = DECLARED.energy.peak.id
GENRE = DECLARED.bucket(HERE).display
DAY = "2026-12-16"

#: A bucket the shipped taxonomy files with no energy split, so it has no Peak band.
FLAT = next(
    bucket for bucket in DECLARED.buckets if taxonomy.peak_place(bucket, DECLARED.energy) is None
)


def _marked(library: Path, silence: Path, name: str, *, energy: str | None) -> Path:
    path = _track(library, silence, name, energy=energy)
    assert tags.write_tags(path, {"peakhand": DAY}) is True
    return path


def _census(cfg, rows, **readers) -> dict[str, adopt_scan.ScannedTrack]:
    scanned = adopt_scan.scan_rows(rows, DECLARED, root=cfg.library.root, **readers)
    return {track.content_id: track for track in scanned}


def _entries(cfg, rows) -> dict[str, adopt_plan.PlanEntry]:
    plan = adopt_plan.build_adoption_plan(list(_census(cfg, rows).values()), DECLARED, tree=TREE_ID)
    return {entry.content_id: entry for entry in plan.entries}


# The census


def test_the_census_reads_the_level_and_the_mark_through_one_open(
    cfg, library, silence, monkeypatch
):
    path = _marked(library, silence, "rooftop anthem.flac", energy="10")
    opened: list[tuple[str, ...]] = []
    real = tags._read_tags

    def counting(target, fields, **kwargs):
        opened.append(tuple(fields))
        return real(target, fields, **kwargs)

    monkeypatch.setattr(tags, "_read_tags", counting)
    found = _census(cfg, [_row(path, GENRE, "a")], second_reader=adopt_scan.NO_SECOND_GENRE)["a"]

    assert (found.energy, found.peak, found.energy_unreadable) == (10, True, False)
    assert opened == [("energylevel", "peakhand")], "the mark cost a second read of the file"


def test_a_marked_track_plans_into_peak_whatever_its_level_and_an_unmarked_one_by_its_level(
    cfg, library, silence
):
    rows = [
        _row(_marked(library, silence, "ten marked.flac", energy="10"), GENRE, "ten-marked"),
        _row(_track(library, silence, "ten plain.flac", energy="10"), GENRE, "ten-plain"),
        _row(_marked(library, silence, "five marked.flac", energy="5"), GENRE, "five-marked"),
        _row(_marked(library, silence, "no level.flac", energy=None), GENRE, "no-level"),
        _row(_track(library, silence, "five plain.flac", energy="5"), GENRE, "five-plain"),
    ]
    found = _entries(cfg, rows)

    assert {key: entry.sub for key, entry in found.items()} == {
        "ten-marked": PEAK,
        "ten-plain": HIGH,
        "five-marked": PEAK,
        "no-level": PEAK,
        "five-plain": MED,
    }
    assert found["five-marked"].energy == 5, "the level is carried as the file has it"
    assert [key for key, entry in found.items() if entry.peak] == [
        "ten-marked", "five-marked", "no-level",
    ]


def test_a_marked_tracks_second_genre_entry_plans_into_that_folders_peak_too(cfg, library, silence):
    second = DECLARED.bucket(THERE).display
    path = _marked(library, silence, "two folders.flac", energy="10")
    assert tags.write_tags(path, {"secondgenre": second}) is True
    plan = adopt_plan.build_adoption_plan(
        list(_census(cfg, [_row(path, GENRE, "two")]).values()), DECLARED, tree=TREE_ID
    )
    assert sorted((entry.bucket, entry.sub) for entry in plan.entries) == sorted(
        [(HERE, PEAK), (THERE, PEAK)]
    ), "each folder's entry is filed by the one mark, never by the level"


def test_a_file_that_cannot_be_read_is_unreadable_and_never_read_as_unmarked(
    cfg, library, silence
):
    damaged = library / "Music" / "damaged.flac"
    damaged.write_bytes(b"\x00" * 64)
    worded = _marked(library, silence, "worded.flac", energy="loud")
    found = _census(cfg, [_row(damaged, GENRE, "damaged"), _row(worded, GENRE, "worded")])

    for track in found.values():
        assert (track.energy, track.peak, track.energy_unreadable) == (None, False, True)
    entry = _entries(cfg, [_row(worded, GENRE, "worded")])["worded"]
    assert entry.energy_unreadable is True and entry.sub == SINK


def test_a_reader_handed_in_reads_no_mark_unless_a_peak_reader_is_handed_in_too(
    cfg, library, silence
):
    path = _marked(library, silence, "handed.flac", energy="3")
    rows = [_row(path, GENRE, "a")]
    plain = _census(cfg, rows, energy_reader=lambda _path: 8)["a"]
    both = _census(cfg, rows, energy_reader=lambda _path: 8, peak_reader=lambda _path: True)["a"]

    assert (plain.energy, plain.peak) == (8, False)
    assert (both.energy, both.peak) == (8, True)

    def failing(_path: Path) -> bool:
        raise tags.TagReadFailed("no mark could be read")

    unread = _census(cfg, rows, energy_reader=lambda _path: 8, peak_reader=failing)["a"]
    assert (unread.energy, unread.peak, unread.energy_unreadable) == (None, False, True)


# The plan


def test_a_prediction_files_a_marked_track_into_peak():
    marked = adopt_plan.predicted_place(DECLARED, GENRE, 4, vox=False, peak=True)
    plain = adopt_plan.predicted_place(DECLARED, GENRE, 4, vox=False)

    assert (marked.bucket, marked.sub) == (HERE, PEAK)
    assert (plain.bucket, plain.sub) == (HERE, MED)


def test_a_bucket_with_no_energy_split_ignores_the_mark():
    genre = FLAT.display
    assert adopt_scan.classify_genre(DECLARED, genre)[1] == FLAT.id
    marked = adopt_plan.predicted_place(DECLARED, genre, 9, vox=False, peak=True)
    plain = adopt_plan.predicted_place(DECLARED, genre, 9, vox=False)

    assert marked == plain and marked.sub != PEAK


def test_a_genre_answered_later_files_by_the_mark_the_census_read():
    track = replace(
        _scanned("a", HERE, energy=9),
        disposition=adopt_scan.Disposition.NEEDS_GENRE, bucket="", genre="", peak=True,
    )
    plan = adopt_plan.build_adoption_plan([track], DECLARED, tree=TREE_ID)
    (answered,) = adopt_plan.with_verdicts(plan, {"a": HERE}, DECLARED).entries

    assert (answered.bucket, answered.sub, answered.peak) == (HERE, PEAK, True)


def test_an_unmarked_plan_reads_and_digests_as_it_did_and_a_mark_moves_both():
    plain = [_scanned("a", HERE, energy=9), _scanned("b", HERE, energy=2)]
    held = {HERE: {"a": (MED,)}}
    before = _adoption(plain, held)
    document = adopt_plan.to_json(before)

    assert all("peak" not in entry for entry in document["entries"])
    assert all("peak" not in row for row in document["held_elsewhere"])
    assert document["held_elsewhere"], "the review list is what the digest covers"

    marked = [_peak(plain[0]), plain[1]]
    after = _adoption(marked, held)
    shown = adopt_plan.to_json(after)
    assert [entry.get("peak") for entry in shown["entries"]] == [True, None]
    assert [row.get("peak") for row in shown["held_elsewhere"]] == [True]
    assert after.digest() != before.digest()


def _peak(track: adopt_scan.ScannedTrack) -> adopt_scan.ScannedTrack:
    """The track as the census reads it off a marked file."""
    return replace(track, peak=True)


# The move


def test_a_marked_track_in_its_levels_band_moves_into_peak_decided_by_the_mark():
    plan = _moves([_peak(_scanned("a", HERE, energy=9))], {HERE: {"a": (HIGH,)}})
    (move,) = plan.moves

    assert (move.target, move.add, move.remove) == (PEAK, PEAK, (HIGH,))
    assert move.decided_by == adopt_move.DECIDED_BY_PEAK
    assert move.energy == 9, "the level is shown as the file has it"
    document = adopt_move.to_json(plan)
    assert document["moves"][0]["peak"] is True
    assert document["moves"][0]["decided_by"] == adopt_move.DECIDED_BY_PEAK
    assert adopt_move.from_rows(document["moves"]) == plan.moves
    assert adopt_move.document_digest(document) == plan.digest()


def test_a_move_no_mark_decides_shows_and_digests_as_it_did():
    plan = _moves([_scanned("a", HERE, energy=9)], {HERE: {"a": (MED,)}})
    (row,) = adopt_move.to_json(plan)["moves"]

    assert tuple(row) == ("id", *adopt_move._MOVE_ROW)
    assert row["decided_by"] == adopt_move.DECIDED_BY_ENERGY
    assert adopt_move.from_rows([row]) == plan.moves and plan.moves[0].peak is False


def test_a_marked_track_already_in_peak_and_its_band_leaves_the_band_alone_adds_nothing():
    plan = _moves([_peak(_scanned("a", HERE, energy=9))], {HERE: {"a": (HIGH, PEAK)}})
    (move,) = plan.moves

    assert (move.add, move.remove) == ("", (HIGH,))
    assert _moves([_peak(_scanned("a", HERE, energy=9))], {HERE: {"a": (PEAK,)}}).moves == ()


@pytest.mark.parametrize("held", [(PEAK,), (HIGH, PEAK), (MED, PEAK)], ids=["alone", "beside", "stale"])
def test_an_unmarked_track_in_peak_is_listed_and_never_moved_out(held):
    plan = _moves([_scanned("a", HERE, energy=9)], {HERE: {"a": held}})

    assert plan.moves == ()
    (left,) = plan.left
    assert (left.reason, left.target, left.holds) == (
        adopt_move.LEFT_PEAK_UNMARKED, HIGH, tuple(sorted(held)),
    )
    assert plan.counts()["left"] == _left_counts(**{adopt_move.LEFT_PEAK_UNMARKED: 1})


def test_the_tree_path_keeps_the_rule_in_a_bucket_the_genre_does_not_name():
    held = {HERE: {"a": (HIGH, PEAK)}, THERE: {"a": (HIGH,)}}
    unmarked = _moves([_scanned("a", THERE, energy=9)], held)
    assert unmarked.moves == ()
    assert [(left.bucket, left.reason) for left in unmarked.left] == [
        (HERE, adopt_move.LEFT_PEAK_UNMARKED)
    ]

    marked = _moves([_peak(_scanned("a", THERE, energy=9))], {**held, THERE: {"a": (PEAK,)}})
    (move,) = marked.moves
    assert (move.bucket, move.target, move.add, move.remove) == (HERE, PEAK, "", (HIGH,))
    assert move.decided_by == adopt_move.DECIDED_BY_PEAK


def test_a_genre_a_person_moved_does_not_take_an_unmarked_track_out_of_the_old_peak():
    held = {HERE: {"a": (PEAK,)}, THERE: {"a": (HIGH,)}}
    plan = adopt_move.build_move_plan(
        _adoption([_scanned("a", THERE, energy=9)], held), DECLARED, {"a": frozenset({HERE})}
    )
    assert plan.moves == ()
    assert [(left.bucket, left.reason) for left in plan.left] == [
        (HERE, adopt_move.LEFT_PEAK_UNMARKED)
    ]

    marked = adopt_move.build_move_plan(
        _adoption([_peak(_scanned("a", THERE, energy=9))], held), DECLARED,
        {"a": frozenset({HERE})},
    )
    across = [move for move in marked.moves if move.bucket == HERE]
    assert [(move.into, move.target, move.remove) for move in across] == [(THERE, PEAK, (PEAK,))]
    assert across[0].decided_by == adopt_move.DECIDED_BY_GENRE


def test_a_marked_track_with_no_level_is_still_not_moved_out_of_a_band():
    plan = _moves([_peak(_scanned("a", HERE, energy=None))], {HERE: {"a": (HIGH,)}})

    assert plan.moves == ()
    assert [left.reason for left in plan.left] == [adopt_move.LEFT_NO_READING]


def test_a_mark_taken_off_since_the_approval_is_a_stale_decision():
    held = {HERE: {"a": (HIGH,)}}
    start = _adoption([_peak(_scanned("a", HERE, energy=9))], held)
    approved = adopt_move.build_move_plan(start, DECLARED).moves
    assert move_cli.remaining(approved, start, DECLARED) == (approved, ())

    cleared = _adoption([_scanned("a", HERE, energy=9)], held)
    cause = _refused(lambda: move_cli.remaining(approved, cleared, DECLARED))
    assert "another place" in cause.detail["moved_under"]["a"]


# The landing


def test_the_landing_places_a_file_that_arrives_marked_into_peak(cfg, library, silence):
    marked = _marked(library, silence, "arrives marked.flac", energy="6")
    plain = _track(library, silence, "arrives plain.flac", energy="6")
    for path in (marked, plain):
        assert tags.write_tags(path, {"genre": GENRE}) is True

    assert ingest.file_meta(marked, cfg=cfg)["peak"] is True
    assert ingest.file_meta(plain, cfg=cfg)["peak"] is False
    assert ingest.decide_placement(ingest.file_meta(marked, cfg=cfg), DECLARED) == (
        TREE_ID, HERE, PEAK,
    )
    assert ingest.decide_placement(ingest.file_meta(plain, cfg=cfg), DECLARED) == (
        TREE_ID, HERE, MED,
    )
    assert ingest.decide_placement({"genre": GENRE, "energy": 6}, DECLARED) == (TREE_ID, HERE, MED)


def test_the_filing_after_a_landing_predicts_by_the_mark_through_one_open(
    cfg, library, silence, monkeypatch
):
    marked = _marked(library, silence, "to file marked.flac", energy="6")
    plain = _track(library, silence, "to file plain.flac", energy="6")
    damaged = library / "Music" / "to file damaged.flac"
    shutil.copyfile(marked, damaged)
    damaged.write_bytes(b"\x00" * 64)
    rows = [
        SimpleNamespace(source=path, target=path, genre=SimpleNamespace(name=GENRE), vox=False)
        for path in (marked, plain, damaged)
    ]
    opened: list[tuple[str, ...]] = []
    real = tags._read_tags

    def counting(target, fields, **kwargs):
        opened.append(tuple(fields))
        return real(target, fields, **kwargs)

    monkeypatch.setattr(tags, "_read_tags", counting)
    found = filing.predict(DECLARED, rows, tools=None)

    assert [one.place.sub for one in found] == [PEAK, MED, SINK]
    assert opened == [("energylevel", "peakhand")] * 3
