"""U1125: the account mirror shows a Peak playlist as any other band, and an edit made on the
account never moves a track into or out of one, since the band is the mark's. D1 applies."""

from __future__ import annotations

import pytest

from cratekit.core import rb_writer, tags, taxonomy
from cratekit.organize import mirror_edits
from tests import test_organize_mirror_edits as _suite
from tests.test_organize_mirror_edits import _field_policies as _field_policies  # noqa: PLC0414
from tests.test_routing_workers import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_routing_workers import _release_process_locks as _release_process_locks
from tests.test_routing_workers import acknowledged as acknowledged  # noqa: PLC0414
from tests.test_routing_workers import configured as configured  # noqa: PLC0414
from tests.test_routing_workers import library as library  # noqa: PLC0414

DEEP = "Deep House"
DECLARED = taxonomy.default_taxonomy()
PEAK = DECLARED.energy.peak.display
MARKED = "2026-12-10"


class WithPeak(_suite.Machine):
    """U201's library with a Peak playlist under Deep House, track 1 marked by hand and filed
    there out of its level's band."""

    def build(self, scratch):
        names = super().build(scratch)
        assert tags.write_tags(self.files["1"], {"peakhand": MARKED})
        handle = rb_writer.open_db(self.db, unlock=False, cfg=self.cfg)
        try:
            low = handle.get_playlist(ID=names["playlists"][(DEEP, "Low")])
            peak = handle.create_playlist(PEAK, parent=handle.get_playlist(ID=low.ParentID))
            rb_writer.add_memberships(handle, peak, ["1"])
            rb_writer.remove_memberships(handle, low, ["1"])
            handle.session.commit()
            names["playlists"][(DEEP, PEAK)] = str(peak.ID)
        finally:
            rb_writer.close_db(handle)
        return names


@pytest.fixture
def machine(acknowledged, tmp_path, monkeypatch) -> WithPeak:
    _suite.without_fsync(monkeypatch)
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    built = WithPeak(acknowledged, scratch)
    built.run()
    return built


def _unchanged(machine, content_id: str, places: set[tuple[str, str]]) -> None:
    assert machine.places(content_id) == places
    assert tags.read_tag(machine.files["1"], "peakhand") == MARKED


def test_the_mirror_shows_the_peak_playlist_as_any_other_band(machine):
    assert machine.places("1") == {(DEEP, PEAK)}
    assert machine.held(f"{DEEP} {PEAK}") == ["r1"]
    assert "r1" not in machine.held(f"{DEEP} Low")


def test_the_peak_playlist_is_a_band_place_and_no_level_files_into_it(machine):
    bucket = DECLARED.bucket_for_display(DEEP)
    assert PEAK in mirror_edits._primary(DECLARED, bucket)
    assert mirror_edits.peak_place(DECLARED, bucket) == PEAK
    assert mirror_edits.band_places(DECLARED, bucket)[DECLARED.energy.peak.id] == PEAK
    for level in (None, *range(1, DECLARED.energy.scale_max + 1)):
        assert mirror_edits.target_tags(DECLARED, DEEP, PEAK, DEEP, level) is None
    flat = "chill_ambient"
    assert mirror_edits.peak_place(DECLARED, flat) == "" and mirror_edits.band_places(DECLARED, flat) == {}


def test_a_move_into_peak_on_the_account_is_named_and_not_taken_never_an_unfile(machine):
    energy = tags.read_energy_from_file(machine.files["2"])
    machine.take_off(f"{DEEP} Med", "r2")
    machine.put_in(f"{DEEP} {PEAK}", "r2")

    _area, step = machine.run()

    assert [one for one in step.items if one.get("edit")] == []
    (named,) = [one for one in step.items if one.get("track") == "r2"]
    assert named["outcome"] == "not taken" and "crate tag peak" in named["why"]
    assert machine.places("2") == {(DEEP, "Med")}
    assert tags.read_genre_from_file(machine.files["2"]) == DEEP, "its genre is not cleared"
    assert tags.read_energy_from_file(machine.files["2"]) == energy
    assert tags.read_tag(machine.files["2"], "peakhand") is None, "an edit sets no mark"


def test_a_move_of_a_marked_track_out_of_peak_on_the_account_is_named_and_not_taken(machine):
    energy = tags.read_energy_from_file(machine.files["1"])
    machine.take_off(f"{DEEP} {PEAK}", "r1")
    machine.put_in(f"{DEEP} High", "r1")

    _area, step = machine.run()

    assert [one for one in step.items if one.get("edit")] == []
    (named,) = [one for one in step.items if one.get("track") == "r1"]
    assert named["outcome"] == "not taken" and "crate tag peak --clear" in named["why"]
    _unchanged(machine, "1", {(DEEP, PEAK)})
    assert tags.read_energy_from_file(machine.files["1"]) == energy, "the level is not rewritten"


def test_an_unmarked_track_a_person_dragged_into_peak_moves_out_by_an_account_edit(machine):
    """Peak competes as a band, so a track with no mark leaves it for the band the edit names."""
    assert tags.clear_tags(machine.files["1"], ["peakhand"])
    machine.take_off(f"{DEEP} {PEAK}", "r1")
    machine.put_in(f"{DEEP} High", "r1")
    machine.run()
    assert machine.places("1") == {(DEEP, "High")}
    assert tags.read_tag(machine.files["1"], "peakhand") is None


class _Place:
    def __init__(self, folder: str, playlist: str) -> None:
        self.folder, self.playlist = folder, playlist


class _Decision:
    def __init__(self, outcome: str, folder: str, playlist: str) -> None:
        self.outcome, self.to = outcome, _Place(folder, playlist)


class _Truth:
    def __init__(self, peak: bool) -> None:
        self.peak = peak


def test_the_edit_rule_reads_only_a_move(machine):
    assert mirror_edits._peak_edit(DECLARED, _Decision("move", DEEP, PEAK), _Truth(False)) == mirror_edits.PEAK_NOT_BY_EDIT
    assert mirror_edits._peak_edit(DECLARED, _Decision("move", DEEP, "High"), _Truth(False)) == ""
    assert mirror_edits._peak_edit(DECLARED, _Decision("unfile", DEEP, PEAK), _Truth(False)) == ""
    assert mirror_edits._peak_edit(DECLARED, _Decision("folder", "Tech House", ""), _Truth(False)) == ""
    # ANY EDIT OF A MARKED FILE is the mark's: an unfile would empty a Peak playlist a person
    # filled, and a folder edit would strand it where the new folder has no Peak playlist.
    for outcome in ("move", "folder", "unfile"):
        found = mirror_edits._peak_edit(DECLARED, _Decision(outcome, "Tech House", ""), _Truth(True))
        assert found == mirror_edits.PEAK_MARKED, outcome


def test_taking_a_marked_track_off_its_peak_playlist_on_the_account_never_unfiles_it(machine):
    machine.take_off(f"{DEEP} {PEAK}", "r1")

    _area, step = machine.run()

    assert [one for one in step.items if one.get("edit")] == []
    (named,) = [one for one in step.items if one.get("track") == "r1"]
    assert named["outcome"] == "not taken" and "crate tag peak --clear" in named["why"]
    _unchanged(machine, "1", {(DEEP, PEAK)})
    assert tags.read_genre_from_file(machine.files["1"]) == DEEP, "its genre is not cleared"
