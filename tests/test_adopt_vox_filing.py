"""U1158: ``crate analyze adopt`` files each row it gives ``vox`` into its genre folder's
``with vox`` in the same write, through the derivation ``route resort`` runs.

The visit fixture of the vocal reading suite, its library calibrated and given a
native genre tree holding the landed genre's folder and its ``with vox``. Expected
values come from the fixture's own rows and playlists, never the code under test.
"""

from __future__ import annotations

import dataclasses
import sqlite3
from datetime import date
from types import SimpleNamespace

import pytest

from cratekit.analysis import head_adopt as ha
from cratekit.analysis import head_adopt_cli, head_vox_filing
from cratekit.core import config, session, tags, taxonomy, tree_registry
from cratekit.core.cause import Scope, refuse
from cratekit.core.exit_codes import ExitCode, Remedy
from cratekit.write import rebuild, routing_cli
from tests import cutover_fixtures
from tests.cli_drive import drive
from tests.test_adopt_vocal_reading import _warned
from tests.test_adopt_vocal_reading import heard as heard  # noqa: PLC0414
from tests.test_analyze_adopt import (
    AFTER,
    VERB,
    _applied,
    _file,
    _id,
    _rehearsed,
    _surfaces,
    _two_acts,
    plan_handle,
)
from tests.test_analyze_adopt import _field_policies as _field_policies  # noqa: PLC0414
from tests.test_analyze_adopt import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_analyze_adopt import (
    _release_process_locks as _release_process_locks,  # noqa: PLC0414
)
from tests.test_analyze_adopt import full_machine as full_machine  # noqa: PLC0414
from tests.test_analyze_adopt import library as library  # noqa: PLC0414
from tests.test_analyze_adopt import native_library as native_library  # noqa: PLC0414
from tests.test_analyze_adopt import offline as offline  # noqa: PLC0414
from tests.test_analyze_adopt import pinned_day as pinned_day  # noqa: PLC0414
from tests.test_analyze_adopt import silence as silence  # noqa: PLC0414
from tests.test_analyze_adopt import visited as visited  # noqa: PLC0414
from tests.test_intake_land_vox_native import _calibrate
from tests.test_restore_tags import _restore

DECLARED = taxonomy.default_taxonomy()
#: The genre every landed file of the visit fixture is tagged with, and its folder.
GENRE = "Deep House"
WITH_VOX = "with vox"
#: The rows the readings take over rekordbox's cut, and the one a hand answered No.
GAINING = ("Alpha", "Charlie")


def _query(cfg: config.Config, sql: str, *params) -> list:
    with sqlite3.connect(cfg.library.db_path) as conn:
        found = list(conn.execute(sql, params))
    conn.close()
    return found


def _execute(cfg: config.Config, sql: str, *params) -> None:
    with sqlite3.connect(cfg.library.db_path) as conn:
        conn.execute(sql, params)
    conn.close()


def _memberships(cfg: config.Config) -> set[tuple[str, str]]:
    """Every live (playlist, content row) membership of the library."""
    return {
        (str(playlist), str(content))
        for playlist, content in _query(
            cfg,
            "SELECT PlaylistID, ContentID FROM djmdSongPlaylist "
            "WHERE COALESCE(rb_local_deleted, 0) = 0",
        )
    }


def _held(cfg: config.Config, playlist_id: str) -> list[str]:
    """The rows one playlist holds, a row held twice listed twice."""
    return sorted(
        str(content)
        for (content,) in _query(
            cfg,
            "SELECT ContentID FROM djmdSongPlaylist WHERE PlaylistID = ? "
            "AND COALESCE(rb_local_deleted, 0) = 0",
            playlist_id,
        )
    )


def _playlists(cfg: config.Config) -> int:
    ((count,),) = _query(cfg, "SELECT COUNT(*) FROM djmdPlaylist")
    return count


def _add_playlist(cfg: config.Config, name: str, folder_id: str) -> str:
    from cratekit.core import rb_writer

    handle = rb_writer.open_db(rb_writer.live_db_path(cfg), cfg=cfg)
    try:
        row = handle.create_playlist(name, parent=handle.get_playlist(ID=folder_id))
        handle.session.commit()
        return str(row.ID)
    finally:
        rb_writer.close_db(handle)


def _join(cfg: config.Config, playlist_id: str, content_id: str) -> None:
    from cratekit.core import rb_writer

    handle = rb_writer.open_db(rb_writer.live_db_path(cfg), cfg=cfg)
    try:
        handle.add_to_playlist(handle.get_playlist(ID=playlist_id), content_id)
        handle.session.commit()
    finally:
        rb_writer.close_db(handle)


def _genre_tree(cfg: config.Config, *, folder: bool = True, with_vox: bool = True) -> dict[str, str]:
    """Cut the genre tree over beside the intake tree: its root, the genre's folder and its with vox."""
    made = {"root": cutover_fixtures.add_folder(cfg, DECLARED.tree.display)}
    if folder:
        made["folder"] = cutover_fixtures.add_folder(cfg, GENRE, under=made["root"])
        if with_vox:
            made["with_vox"] = _add_playlist(cfg, WITH_VOX, made["folder"])
    tree_registry.write(
        cfg,
        tree_registry.read(cfg).with_record(
            tree_registry.TreeRecord(
                tree_id=DECLARED.tree.id, mode=tree_registry.Mode.DATABASE,
                cutover_on=date(2026, 9, 29), root_id=made["root"],
                source=tree_registry.DerivationSource.TAXONOMY,
            )
        ),
    )
    return made


@pytest.fixture
def filed(heard) -> tuple[config.Config, dict[str, str]]:
    """The heard visit, calibrated, with the genre tree, its folder and its with vox."""
    _calibrate(heard)
    return heard, _genre_tree(heard)


def _ids(cfg: config.Config, *stems: str) -> list[str]:
    return sorted(_id(cfg, stem) for stem in stems)


def _resort_vox_adds(cfg: config.Config, *stems: str) -> list[dict[str, str]]:
    """What ``route resort`` would add into a with vox for these rows' files, as its gate reads it."""
    files = {str(_file(cfg, stem)) for stem in stems}
    return [
        row for row in routing_cli.resort_plan(cfg).adds
        if row["playlist"] == WITH_VOX and row["path"] in files
    ]


# The place, written and read back


def test_rows_gaining_vox_are_placed_in_their_genre_s_with_vox_and_read_back(filed):
    cfg, made = filed
    before = _memberships(cfg)
    gaining = {_id(cfg, stem) for stem in GAINING}
    # Before the adopt the rows carry no vox, so the resort files them nowhere.
    assert _resort_vox_adds(cfg, *GAINING) == []

    acted = _applied()

    assert _held(cfg, made["with_vox"]) == sorted(gaining)
    # ADDS ONLY: every membership there was is still there, and the two are the only new.
    assert _memberships(cfg) - before == {(made["with_vox"], one) for one in gaining}
    assert before <= _memberships(cfg)
    warned = _warned(acted)
    assert head_adopt_cli.VOX_TO_FILE not in warned, warned
    assert "2 membership(s) were added to a genre folder's with vox" in warned[
        head_adopt_cli.HEADS_WRITTEN
    ]
    # THE RESORT NOW PLANS NO WITH VOX ADD for the rows the adopt tagged.
    assert _resort_vox_adds(cfg, *GAINING) == []
    totals = acted["data"]["totals"]
    assert totals["changes"]["with_vox"] == {"to_add": 2, "present": 0, "left": {}}
    assert {
        (place["content_id"], place["playlist_id"]) for place in totals["with_vox"]
    } == {(one, made["with_vox"]) for one in gaining}


def test_the_resort_owed_them_before_the_adopt_tagged_them(filed):
    """The derivation is the resort's: once a row carries vox, it is what the resort would add."""
    cfg, made = filed
    with plan_handle(cfg) as plan:
        places = {place.content_id: place for place in plan.filing.places}
    assert set(places) == {_id(cfg, stem) for stem in GAINING}
    assert {(p.folder, p.playlist, p.playlist_id) for p in places.values()} == {
        (GENRE, WITH_VOX, made["with_vox"])
    }


def test_the_gate_shows_the_places_and_counts_them(filed):
    cfg, _made = filed
    code, refused = drive(VERB)
    assert code == int(ExitCode.DECISION_REQUIRED), refused
    shown = refused["cause"]["detail"]["shown"]
    assert shown["changes"]["with_vox"] == {"to_add": 2, "present": 0, "left": {}}


def test_a_row_already_in_its_with_vox_is_not_added_twice(filed):
    cfg, made = filed
    alpha = _id(cfg, "Alpha")
    _join(cfg, made["with_vox"], alpha)
    with plan_handle(cfg) as plan:
        (present,) = plan.filing.present
    assert present.content_id == alpha

    acted = _applied()

    assert _held(cfg, made["with_vox"]) == _ids(cfg, *GAINING)
    assert acted["data"]["totals"]["changes"]["with_vox"] == {"to_add": 1, "present": 1, "left": {}}


def test_a_row_under_the_cut_or_answered_no_is_placed_nowhere(filed):
    cfg, made = filed
    _applied()
    held = set(_held(cfg, made["with_vox"]))
    for stem in ("Bravo", "Hotel", "Echo", "Foxtrot"):
        assert _id(cfg, stem) not in held, stem


# R-2815: a file that is not its row's alone, each of the two ways alone


def _checked_as(monkeypatch, change) -> None:
    """The resort's derivation as it runs, its check's report changed by ``change``."""
    real = rebuild.vox_filing

    def derived(*args, **kwargs):
        found = real(*args, **kwargs)
        return found._replace(report=change(found.report))

    monkeypatch.setattr(rebuild, "vox_filing", derived)


def test_a_file_the_check_left_unmatched_is_not_read_as_already_placed(filed, monkeypatch):
    """No single active row holds Alpha's file, so its with vox membership is not its row's."""
    cfg, made = filed
    alpha = _id(cfg, "Alpha")
    _join(cfg, made["with_vox"], alpha)
    location = str(_file(cfg, "Alpha"))
    _checked_as(monkeypatch, lambda report: dataclasses.replace(
        report, unmatched=(*report.unmatched, SimpleNamespace(requested=location)),
    ))
    with plan_handle(cfg) as plan:
        places = {place.content_id: place for place in plan.filing.places}
    assert places[alpha].reason == head_vox_filing.NOT_ONE_ROW
    assert not places[alpha].present
    assert alpha not in {place.content_id for place in plan.filing.present}


def test_a_file_the_check_matched_to_another_row_is_not_placed_for_this_one(
        filed, monkeypatch):
    """The check's missing entry for Alpha's file names Bravo's row, another single active row."""
    cfg, _made = filed
    alpha, bravo = _id(cfg, "Alpha"), _id(cfg, "Bravo")
    location = str(_file(cfg, "Alpha"))

    def to_bravo(report):
        missing = tuple(
            dataclasses.replace(entry, content_id=bravo) if entry.location == location else entry
            for entry in report.missing
        )
        assert missing != report.missing, "the check named Alpha's file missing"
        return dataclasses.replace(report, missing=missing)

    _checked_as(monkeypatch, to_bravo)
    with plan_handle(cfg) as plan:
        places = {place.content_id: place for place in plan.filing.places}
    assert places[alpha].reason == head_vox_filing.NOT_ONE_ROW
    assert alpha not in {place.content_id for place in plan.filing.adds}
    assert places[_id(cfg, "Charlie")].adds


# A place that cannot be made is left and named, and never fails the titles


@pytest.mark.parametrize(
    ("folder", "with_vox", "reason"),
    [(False, False, head_vox_filing.NO_GENRE_FOLDER), (True, False, head_vox_filing.NO_WITH_VOX)],
    ids=["no-genre-folder", "no-with-vox"],
)
def test_a_place_with_nowhere_to_go_is_left_named_and_the_titles_land(
        heard, folder, with_vox, reason):
    cfg = heard
    _calibrate(cfg)
    _genre_tree(cfg, folder=folder, with_vox=with_vox)
    before, playlists = _memberships(cfg), _playlists(cfg)

    acted = _applied()

    # NOTHING MADE, nothing filed, and the titles adopted as ever.
    assert _memberships(cfg) == before
    assert _playlists(cfg) == playlists
    assert _surfaces(cfg, "Alpha")[0] == AFTER["Alpha"]
    said = _warned(acted)[head_adopt_cli.VOX_TO_FILE]
    for stem in GAINING:
        assert stem in said, said
    assert head_vox_filing.SAID[reason] in said, said
    assert head_adopt_cli.ROUTE_RESORT in said, said
    assert acted["data"]["totals"]["changes"]["with_vox"]["left"] == {reason: 2}


def test_an_uncalibrated_library_files_no_with_vox_and_says_so(heard):
    cfg = heard
    _genre_tree(cfg)
    before = _memberships(cfg)
    acted = _applied()
    assert _memberships(cfg) == before
    said = _warned(acted)[head_adopt_cli.VOX_TO_FILE]
    assert head_vox_filing.SAID[head_vox_filing.NO_VOCAL_SUB] in said, said


def test_a_derivation_that_refuses_leaves_the_places_named_and_the_titles_land(
        filed, monkeypatch):
    cfg, made = filed

    def refuses(*args, **kwargs):
        raise refuse(
            "tree-unconverged", "a probe refusal", remedy=Remedy.FIX_CONFIG_VALUES,
            scope=Scope.RUN, origin=("probe",),
        )

    monkeypatch.setattr(rebuild, "vox_filing", refuses)
    acted = _applied()
    assert _held(cfg, made["with_vox"]) == []
    said = _warned(acted)[head_adopt_cli.VOX_TO_FILE]
    assert "tree-unconverged" in said, said
    assert "2 row(s) gained the vox My Tag" in _warned(acted)[head_adopt_cli.HEADS_WRITTEN]


def test_a_file_that_did_not_take_its_level_is_not_placed(filed, monkeypatch):
    """The place follows the tag, which follows the level."""
    cfg, made = filed
    alpha = _file(cfg, "Alpha")
    real = tags.write_tags

    def refuses_alpha(path, fields):
        return False if path == alpha else real(path, fields)

    monkeypatch.setattr(tags, "write_tags", refuses_alpha)
    code, acted, _refused = _two_acts()
    assert code != int(ExitCode.OK), acted
    assert _held(cfg, made["with_vox"]) == _ids(cfg, "Charlie")
    assert "Alpha" not in _warned(acted).get(head_adopt_cli.VOX_TO_FILE, "")


# The rehearsal covers the places


def test_a_rehearsal_that_differs_in_a_place_refuses_the_apply(filed):
    cfg, made = filed
    _rehearsed()
    # The live library moves after the rehearsal: one row is filed by hand.
    _join(cfg, made["with_vox"], _id(cfg, "Alpha"))
    before = _memberships(cfg)

    code, acted, refused = _two_acts(rehearse=False)

    shown = refused["cause"]["detail"]["shown"]
    assert shown["rehearsal_verdict"]["verdict"] != "equal", shown
    assert code != int(ExitCode.OK), acted
    assert acted["cause"]["reason"] == "rehearsal-required", acted
    assert _memberships(cfg) == before


def test_a_rehearsal_plans_the_same_places_on_its_copy(filed):
    cfg, _made = filed
    rehearsed = _rehearsed()
    kept = rehearsed["data"]["totals"]["rehearsal"]
    assert kept["live plan"] == "equal", kept
    code, refused = drive(VERB)
    assert refused["cause"]["detail"]["shown"]["rehearsal_verdict"]["verdict"] == "equal"


def test_a_place_changes_the_digest_and_one_applied_does_not_move_the_rest(filed):
    cfg, made = filed
    with plan_handle(cfg) as plan:
        first = plan.digest
    _join(cfg, made["with_vox"], _id(cfg, "Alpha"))
    with plan_handle(cfg) as plan:
        assert plan.digest != first
        assert [p.content_id for p in plan.filing.present] == [_id(cfg, "Alpha")]


# The library scope, the record and the restore


def test_the_library_scope_places_the_rows_it_gives_vox(filed):
    cfg, made = filed
    _applied([*VERB, "--library"])
    held = set(_held(cfg, made["with_vox"]))
    # Charlie's file carried no level, so the library scope takes its reading and files it.
    assert _id(cfg, "Charlie") in held


def test_the_record_keeps_the_places_and_a_restore_takes_them_back_out(filed):
    cfg, made = filed
    _applied()
    (record,) = [r for r in session.records(cfg) if r.workflow == ha.WORKFLOW]
    kept = record.detail[head_vox_filing.RECORD_KEY]
    assert sorted(entry["content_id"] for entry in kept) == _ids(cfg, *GAINING)

    envelope = _restore(record.session_id)

    assert envelope["outcome"] == "ok"
    assert _held(cfg, made["with_vox"]) == []


def test_a_place_that_does_not_read_back_is_named(filed, monkeypatch):
    cfg, _made = filed
    monkeypatch.setattr(
        head_vox_filing, "read_back", lambda db, places: tuple(places)[:1]
    )
    acted = _applied()
    said = _warned(acted)[head_adopt_cli.WITH_VOX_NOT_CARRIED]
    assert "Alpha" in said or "Charlie" in said, said


def test_a_library_with_no_genre_tree_leaves_the_rows_named(heard):
    cfg = heard
    _calibrate(cfg)
    before = _memberships(cfg)
    acted = _applied()
    assert _memberships(cfg) == before
    said = _warned(acted)[head_adopt_cli.VOX_TO_FILE]
    assert head_vox_filing.SAID[head_vox_filing.NO_GENRE_TREE] in said, said
    assert acted["data"]["totals"]["changes"]["with_vox"]["left"] == {
        head_vox_filing.NO_GENRE_TREE: 2
    }


def test_a_with_vox_rekordbox_removed_is_never_written_into(filed):
    cfg, made = filed
    _execute(cfg, "UPDATE djmdPlaylist SET rb_local_deleted = 1 WHERE ID = ?", made["with_vox"])
    before = _memberships(cfg)
    acted = _applied()
    assert _memberships(cfg) == before
    said = _warned(acted)[head_adopt_cli.VOX_TO_FILE]
    assert head_vox_filing.SAID[head_vox_filing.NO_WITH_VOX] in said, said


def test_a_file_outside_the_music_folder_is_left_and_no_row_is_read_for_it(filed, tmp_path):
    cfg, _made = filed
    outside = tmp_path / "elsewhere" / "Kilo.flac"
    item = SimpleNamespace(
        content_id="9", title="Kilo", file=str(outside),
        vocal=SimpleNamespace(writes=True, gains_vox=True),
    )
    # No handle: a row with no file under the music folder reads nothing off one.
    filing = head_vox_filing.plan_filing(cfg, None, [item], declared=DECLARED)
    assert [(p.content_id, p.reason) for p in filing.places] == [
        ("9", head_vox_filing.OUTSIDE_MUSIC)
    ]


def test_the_read_back_names_a_place_whose_membership_is_missing_or_marked_removed():
    places = [
        head_vox_filing.Place("1", playlist_id="p"),
        head_vox_filing.Place("2", playlist_id="p"),
        head_vox_filing.Place("3", playlist_id="p"),
    ]
    songs = [
        SimpleNamespace(ID="m1", ContentID="1", rb_local_deleted=0),
        SimpleNamespace(ID="m2", ContentID="2", rb_local_deleted=1),
    ]
    db = SimpleNamespace(get_playlist_songs=lambda PlaylistID: list(songs))  # noqa: N803
    assert [place.content_id for place in head_vox_filing.read_back(db, places)] == ["2", "3"]


def test_a_with_vox_of_no_recorded_kind_is_left_and_the_titles_land(filed):
    """Review round one: the writer refuses such a row at the commit, which would fail
    the titles with it, so the plan leaves the place instead."""
    cfg, made = filed
    _execute(cfg, "UPDATE djmdPlaylist SET Attribute = NULL WHERE ID = ?", made["with_vox"])
    before = _memberships(cfg)
    acted = _applied()
    assert _memberships(cfg) == before
    assert _surfaces(cfg, "Alpha")[0] == AFTER["Alpha"]
    said = _warned(acted)[head_adopt_cli.VOX_TO_FILE]
    assert head_vox_filing.SAID[head_vox_filing.NOT_A_PLAYLIST] in said, said


def test_a_place_left_names_the_folder_it_was_left_out_of():
    """Review round one: a row placed in one genre folder and left out of its second
    is named by the folder it was left out of, never as unfiled."""
    left = head_vox_filing.Place(
        "1", title="Kilo", folder="Techno", playlist=WITH_VOX,
        reason=head_vox_filing.NO_WITH_VOX,
    )
    assert left.shown() == "Kilo (Techno: its genre folder holds no with vox playlist)"
