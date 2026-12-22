"""U1125: the Peak band is filed by the mark alone, and the automatic writers of a file's tags
leave the mark and the band.

The derivation ``route resort`` writes by is driven on values; ``analyze restamp`` and a
landing's ``analyze run`` through the real job queue on synthesized containers (D1).
"""

from __future__ import annotations

import dataclasses

import pytest

from cratekit.analysis import energy
from cratekit.core import jobs, routing, tags, taxonomy
from cratekit.write import hand_marks, rebuild, routing_pass
from tests.test_analysis_workers import (
    bind_measuring,
    bind_scoring,
    calibration_over,
    item_states,
    place,
    queued,
    resumed_ok,
)
from tests.test_analysis_workers import cfg as cfg  # noqa: PLC0414
from tests.test_analysis_workers import folder as folder  # noqa: PLC0414
from tests.test_analysis_workers import silence as silence  # noqa: PLC0414
from tests.test_analysis_workers import unbound as unbound  # noqa: PLC0414

DECLARED = taxonomy.default_taxonomy()
PEAK = DECLARED.energy.peak
DEEP = "Deep House"
#: A genre the shipped taxonomy files into a bucket with no energy split.
FLAT = "Chill / Ambient"
MARKED = "2026-12-10"


def _filed(*truths: rebuild.Truth, declared=DECLARED) -> dict[str, set[tuple[str, str]]]:
    """Where the resort's derivation files each truth: ``(genre folder, playlist)`` by location."""
    placements, _gaps = rebuild.derive_from_taxonomy(declared, truths, vocal_threshold=None, tools=None)
    found: dict[str, set[tuple[str, str]]] = {truth.location: set() for truth in truths}
    for one in placements:
        found[one.location].add(routing_pass.destination(declared, one.bucket, one.sub))
    return found


def _truth(name: str, **readings) -> rebuild.Truth:
    return rebuild.Truth(location=name, **{"genre": DEEP, **readings})


def test_a_marked_energy_10_track_files_peak_and_an_unmarked_one_stays_high():
    filed = _filed(_truth("marked", energy=10, peak=True), _truth("plain", energy=10))
    assert filed == {"marked": {(DEEP, PEAK.display)}, "plain": {(DEEP, "High")}}


@pytest.mark.parametrize("level", [None, 1, 3, 4, 6, 7, 10])
def test_a_marked_track_files_peak_whatever_its_level_and_clearing_returns_it(level):
    marked = _truth("t", energy=level, peak=True)
    assert _filed(marked)["t"] == {(DEEP, PEAK.display)}
    cleared = dataclasses.replace(marked, peak=False)
    (place_,) = _filed(cleared)["t"]
    assert place_ == _filed(_truth("t", energy=level))["t"].pop()
    assert place_[1] != PEAK.display, "the band its level gives, never Peak"


def test_no_energy_level_files_a_track_into_peak_in_any_bucket():
    for bucket in DECLARED.buckets:
        for level in (None, *range(0, DECLARED.energy.scale_max + 3)):
            sub = routing.energy_sub(DECLARED, bucket.id, level)
            assert sub is None or sub.id != PEAK.id, (bucket.id, level)


def test_a_bucket_with_no_energy_split_ignores_the_mark():
    marked = _filed(_truth("t", genre=FLAT, energy=9, peak=True))["t"]
    assert marked == _filed(_truth("t", genre=FLAT, energy=9))["t"]
    assert all(name != PEAK.display for _folder, name in marked)


def test_a_taxonomy_with_no_peak_band_files_a_marked_track_by_its_level():
    bare = dataclasses.replace(DECLARED, energy=dataclasses.replace(DECLARED.energy, peak=None))
    assert _filed(_truth("t", energy=10, peak=True), declared=bare)["t"] == {(DEEP, "High")}
    assert PEAK.id not in routing.competing_subs(bare, "deep_house")[1]


def test_a_second_genre_folder_files_the_marked_track_peak_too():
    filed = _filed(_truth("t", energy=8, peak=True, second_genre="Tech House"))["t"]
    assert filed == {(DEEP, PEAK.display), ("Tech House", PEAK.display)}


def test_the_peak_playlist_takes_the_buckets_label_where_it_labels_its_bands():
    filed = _filed(_truth("t", genre="Minimal / Deep Tech", energy=9, peak=True))["t"]
    assert ("Minimal / Deep Tech", "Peak Energy") in filed
    assert routing_pass.destination(DECLARED, "minimal_deep_tech", PEAK.id)[1] == "Peak Energy"
    with pytest.raises(KeyError):
        routing_pass.destination(DECLARED, "chill_ambient", PEAK.id)


def test_peak_competes_with_the_bands_so_a_track_holds_one_of_them():
    kind, competing = routing.competing_subs(DECLARED, "deep_house")
    assert kind is routing.Competing.BAND and PEAK.id in competing
    assert PEAK.id not in routing.competing_subs(DECLARED, "chill_ambient")[1]


def test_the_truth_reads_the_mark_off_the_file_with_its_other_readings(silence, tmp_path):
    path = place(tmp_path, silence, "t", genre=DEEP, energylevel=10)
    assert rebuild.read_truth(path).peak is False
    assert tags.write_tags(path, {"peakhand": MARKED})
    truth = rebuild.read_truth(path)
    assert (truth.peak, truth.energy, truth.genre) == (True, 10, DEEP)
    assert tags.read_energy_and_peak_checked(path) == (10, True)


def test_a_file_whose_tags_cannot_be_read_is_never_filed_peak_by_the_resort(tmp_path):
    broken = tmp_path / "broken.flac"
    broken.write_bytes(b"fLaC not audio")
    assert rebuild.read_truth(broken).peak is False, "the additive resort fills Peak on no evidence"
    assert hand_marks.is_hand_set(broken, "peak"), "while every writer of the mark reads it as marked"
    with pytest.raises(tags.TagReadFailed):
        tags.read_energy_and_peak_checked(broken)


def test_a_level_that_is_not_a_number_fails_the_one_open_read(silence, tmp_path):
    path = place(tmp_path, silence, "t", energylevel="loud", peakhand=MARKED)
    with pytest.raises(tags.TagReadFailed, match="not a number"):
        tags.read_energy_and_peak_checked(path)


def test_a_restamp_moves_the_level_and_leaves_the_mark_and_the_band(cfg, folder, silence, monkeypatch):
    energy.save_calibration(cfg, calibration_over(count=20))
    marked = place(folder, silence, "marked", genre=DEEP, energylevel=8, peakhand=MARKED)
    bind_measuring(monkeypatch, {"marked": 0})

    job = queued("restamp", folder)
    resumed_ok(job)
    assert set(item_states(job.job_id).values()) == {jobs.ItemState.DONE}

    assert tags.read_energy_from_file(marked) == energy.LEVEL_MIN, "the level is the model's to restamp"
    assert tags.read_tag(marked, "peakhand") == MARKED, "the mark is not"
    assert tags.read_tag(marked, "energyhand") is None
    assert _filed(rebuild.read_truth(marked))[str(marked)] == {(DEEP, PEAK.display)}


def test_a_landings_analysis_leaves_the_mark_and_the_band(cfg, folder, silence, monkeypatch):
    marked = place(folder, silence, "a", genre=DEEP, peakhand=MARKED)
    bind_scoring(monkeypatch)

    resumed_ok(queued("run", folder))

    assert tags.read_tag(marked, "analyzed") == "1", "the measurement landed"
    assert tags.read_energy_from_file(marked) == 6, "the model's level is written"
    assert tags.read_tag(marked, "peakhand") == MARKED
    assert _filed(rebuild.read_truth(marked))[str(marked)] == {(DEEP, PEAK.display)}
