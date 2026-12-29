"""U1125: ``crate tag peak`` marks a track Peak by hand, files it into its genre's Peak playlist,
and takes it back; the write is rehearsed on a copy and gated like every other library write.

Driven on the genre favourites suite's disposable database with the routing tree cut over, the
rows carrying real containers. D1 applies: every name is synthesized.
"""

from __future__ import annotations

import dataclasses
import shutil
import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path

import pytest

from cratekit.core import rb_writer, restore_tags, session, tags
from cratekit.core.cause import CratekitError
from cratekit.core.exit_codes import ExitCode
from cratekit.intake import rehearsal_verbs
from cratekit.organize import mirror_edits
from cratekit.tagging import peak, peak_cli
from cratekit.write import hand_marks, rebuild, routing_pass
from tests import _today
from tests._beside_a_rehearsal import assert_said_to_have_moved, watched
from tests.cli_drive import drive
from tests.test_genre_favorites import AFRO, DECLARED, DEEP, _closed
from tests.test_genre_favorites import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_genre_favorites import (
    _release_process_locks as _release_process_locks,  # noqa: PLC0414
)
from tests.test_genre_favorites import cfg as cfg  # noqa: PLC0414
from tests.test_genre_favorites import db as db  # noqa: PLC0414
from tests.test_genre_favorites import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_genre_favorites import library as library  # noqa: PLC0414
from tests.test_genre_favorites import tree as tree  # noqa: PLC0414
from tests.test_swipe_apply_genres import silence as silence  # noqa: PLC0414

GATE = peak_cli.CONFIRM_GATE
PEAK = DECLARED.energy.peak.display

#: A bucket the shipped taxonomy files with no energy split.
FLAT = DECLARED.bucket("chill_ambient")


@pytest.fixture(autouse=True)
def today(monkeypatch) -> str:
    """The hand mark's stamp, the day read once and pinned where the write reads it (U1175)."""
    return hand_marks.stamp(_today.pin(monkeypatch))


def _file(cfg, row: str) -> Path:
    return Path(cfg.library.root) / "Music" / f"track {row}.flac"


@pytest.fixture
def filed(tree, db, cfg, silence):
    """Rows 1 and 2 in Deep House at level 10, filed High; row 3 at level 5, filed Med."""
    ids = {
        "High": str(tree.playlist(DEEP, "High", "1", "2").ID),
        "Med": str(tree.playlist(DEEP, "Med", "3").ID),
    }
    _file(cfg, "1").parent.mkdir(parents=True, exist_ok=True)
    for row, level in (("1", 10), ("2", 10), ("3", 5)):
        shutil.copyfile(silence, _file(cfg, row))
        assert tags.write_tags(_file(cfg, row), {"genre": DEEP.display, "energylevel": level})
    _closed(db)
    return cfg, ids


def _members(cfg, playlist_id: str) -> set[str]:
    with closing(sqlite3.connect(cfg.library.db_path)) as conn:
        return {
            str(row[0]) for row in conn.execute(
                f"SELECT ContentID FROM {rb_writer.MEMBERSHIP_TABLE} WHERE PlaylistID = ? "
                f"AND COALESCE({rb_writer.SOFT_DELETE_COLUMN}, 0) = 0",
                (playlist_id,),
            )
        }


def _playlist(cfg, folder: str, name: str) -> str | None:
    """The one live playlist of ``name`` under the genre folder ``folder``, by id, or None."""
    with closing(sqlite3.connect(cfg.library.db_path)) as conn:
        found = conn.execute(
            f"SELECT p.ID FROM djmdPlaylist p JOIN djmdPlaylist f ON p.ParentID = f.ID "
            f"WHERE f.Name = ? AND p.Name = ? AND COALESCE(p.{rb_writer.SOFT_DELETE_COLUMN}, 0) = 0",
            (folder, name),
        ).fetchall()
    assert len(found) <= 1, found
    return str(found[0][0]) if found else None


def _bands_of(cfg, row: str) -> set[str]:
    """The playlists routing files the row's file into, read off its tags as ``route resort`` does."""
    placements, _gaps = rebuild.derive_from_taxonomy(
        DECLARED, [rebuild.read_truth(_file(cfg, row))], vocal_threshold=None, tools=None
    )
    return {routing_pass.destination(DECLARED, one.bucket, one.sub)[1] for one in placements}


def _state(cfg) -> tuple[bytes, dict[str, bytes]]:
    return Path(cfg.library.db_path).read_bytes(), {
        row: _file(cfg, row).read_bytes() for row in ("1", "2", "3")
    }


def _gated(*args: str) -> dict:
    code, refused = drive(["tag", "peak", *args])
    assert code == int(ExitCode.DECISION_REQUIRED), refused
    detail = refused["cause"]["detail"]
    assert detail["gate"] == GATE and detail["explicit"] is True
    return refused


def _answer(refused: dict, *args: str, answer: str = "apply") -> tuple[int, dict]:
    decided, envelope = drive(["run", "decide", refused["run_id"], GATE, answer, "--actor", "a-person"])
    assert decided == int(ExitCode.OK), envelope
    return drive(["--run", refused["run_id"], "tag", "peak", *args])


def _applied(*args: str) -> dict:
    """Rehearse, bring the plan to its gate, answer apply. The envelope of the apply."""
    code, rehearsed = drive(["tag", "peak", *args, "--rehearse"])
    assert code == int(ExitCode.OK), rehearsed
    code, out = _answer(_gated(*args), *args)
    assert code == int(ExitCode.OK), out
    return out


def test_with_no_acknowledgment_the_verb_refuses_before_the_gate(cfg, db):
    _closed(db)
    before = Path(cfg.library.db_path).read_bytes()
    code, refused = drive(["tag", "peak", "1"])
    assert code != int(ExitCode.DECISION_REQUIRED), refused
    assert refused["cause"]["reason"] == "backup-acknowledgment-missing"
    assert Path(cfg.library.db_path).read_bytes() == before


def test_a_marked_energy_10_track_files_peak_and_an_unmarked_one_stays_high(filed, today):
    cfg, ids = filed
    assert _playlist(cfg, DEEP.display, PEAK) is None, "no Peak playlist before a track is marked"

    out = _applied("1")

    made = _playlist(cfg, DEEP.display, PEAK)
    assert made is not None and _members(cfg, made) == {"1"}
    assert _members(cfg, ids["High"]) == {"2"}, "the marked row left High, the unmarked one stays"
    assert tags.read_tag(_file(cfg, "1"), "peakhand") == today
    assert tags.read_energy_from_file(_file(cfg, "1")) == 10, "the level is never raised or rewritten"
    assert tags.read_tag(_file(cfg, "1"), "energyhand") is None, "the level is not marked set by hand"
    assert tags.read_tag(_file(cfg, "2"), "peakhand") is None
    assert _bands_of(cfg, "1") == {PEAK} and _bands_of(cfg, "2") == {"High"}
    totals = out["data"]["totals"]
    assert (totals["written"], totals["joined"], totals["left"]) == (1, 1, 1)
    assert totals["made"] == [f"{DEEP.display} / {PEAK}"]


def test_a_marked_med_track_files_peak_whatever_its_level(filed):
    cfg, ids = filed
    _applied("3")
    assert _members(cfg, _playlist(cfg, DEEP.display, PEAK)) == {"3"}
    assert _members(cfg, ids["Med"]) == set()
    assert tags.read_energy_from_file(_file(cfg, "3")) == 5
    assert _bands_of(cfg, "3") == {PEAK}


def test_clearing_the_mark_returns_each_track_to_the_band_its_level_names(filed):
    cfg, ids = filed
    _applied("1", "3")
    made = _playlist(cfg, DEEP.display, PEAK)
    assert _members(cfg, made) == {"1", "3"}

    out = _applied("1", "3", "--clear")

    assert _members(cfg, made) == set()
    assert _members(cfg, ids["High"]) == {"1", "2"} and _members(cfg, ids["Med"]) == {"3"}
    for row, level in (("1", 10), ("3", 5)):
        assert tags.read_tag(_file(cfg, row), "peakhand") is None
        assert tags.read_energy_from_file(_file(cfg, row)) == level
    assert _bands_of(cfg, "1") == {"High"} and _bands_of(cfg, "3") == {"Med"}
    assert out["data"]["totals"]["made"] == [], "the bands were there to go back to"


def test_the_session_record_names_each_file_marked_with_the_mark_it_carried(filed):
    cfg, _ids = filed
    _applied("1", "3")
    records, unread = session.scan_log(cfg)
    assert not unread
    (record,) = [one for one in records if peak.RECORD_KEY in one.detail]
    assert record.workflow == peak.WORKFLOW
    assert record.detail[peak.RECORD_KEY] == [
        {"content_id": "1", "path": str(_file(cfg, "1")), "peakhand": ""},
        {"content_id": "3", "path": str(_file(cfg, "3")), "peakhand": ""},
    ]
    # A RESTORE READS THE SAME KEY, and puts each file's mark back to none.
    kept = restore_tags.kept_by(record)
    assert [(one.path, one.peakhand, one.kept) for one in kept] == [
        (_file(cfg, "1"), "", ("peakhand",)), (_file(cfg, "3"), "", ("peakhand",)),
    ]
    put = restore_tags.put_back(kept)
    assert len(put.read_back) == 2 and not put.unwritten
    assert tags.read_tag(_file(cfg, "1"), "peakhand") is None


def test_an_apply_with_no_rehearsal_is_refused_for_every_actor_and_writes_nothing(filed):
    cfg, _ids = filed
    before = _state(cfg)
    refused = _gated("1")
    shown = refused["cause"]["detail"]["shown"]
    assert shown["rehearsal_verdict"]["verdict"] == rehearsal_verbs.VERDICT_NONE
    assert shown["plan writes"] == {"adds": 0, "changes": 1}
    assert shown["energy levels written"] == 0

    code, out = _answer(refused, "1")

    assert code != int(ExitCode.OK), out
    assert out["cause"]["reason"] == rehearsal_verbs.REHEARSAL_REQUIRED
    assert "--rehearse" in out["cause"]["message"]
    assert _state(cfg) == before


def test_a_rehearsal_on_a_copy_equals_the_live_plan_and_writes_nothing_live(filed):
    cfg, _ids = filed
    before = _state(cfg)

    code, out = drive(["tag", "peak", "1", "3", "--rehearse"])

    assert code == int(ExitCode.OK), out
    assert _state(cfg) == before, "the rehearsal moved neither the library nor a file"
    facts = out["data"]["totals"]["rehearsal"]
    assert facts["plan_digest"] == out["data"]["digest"]
    assert (facts["rows moved"], facts["memberships joined"], facts["memberships left"]) == (2, 2, 2)
    assert facts["playlists made"] == [f"{DEEP.display} / {PEAK}"]
    assert facts["file marks compared, not written there"] == 2
    assert facts["integrity"] == "ok" and facts["area removed"] is True
    # THE LIVE PLAN, TAKEN AFTER IT, IS THE REHEARSED ONE: same digest, verdict equal.
    refused = _gated("1", "3")
    shown = refused["cause"]["detail"]["shown"]
    assert shown["digest"] == facts["plan_digest"]
    assert shown["rehearsal_verdict"]["verdict"] == rehearsal_verbs.VERDICT_EQUAL


def test_a_rehearsal_of_other_rows_is_no_rehearsal_of_this_plan(filed):
    cfg, _ids = filed
    code, _out = drive(["tag", "peak", "1", "--rehearse"])
    assert code == int(ExitCode.OK)
    before = _state(cfg)
    code, out = _answer(_gated("1", "3"), "1", "3")
    assert out["cause"]["reason"] == rehearsal_verbs.REHEARSAL_REQUIRED, out
    assert _state(cfg) == before


def test_from_playlist_marks_exactly_the_playlists_rows(filed, tree, db):
    cfg, ids = filed
    with closing(sqlite3.connect(cfg.library.db_path)) as conn:
        (parent,) = conn.execute("SELECT ParentID FROM djmdPlaylist WHERE ID = ?", (ids["Med"],)).fetchone()
        del parent
    handle = rb_writer.open_db(cfg.library.db_path, unlock=False, cfg=cfg)
    try:
        folder = handle.create_playlist_folder("Crate Digs")
        row = handle.create_playlist("Late Hour Picks", parent=folder)
        for content_id in ("1", "3"):
            handle.add_to_playlist(row, content_id)
        handle.session.commit()
        picks = str(row.ID)
    finally:
        rb_writer.close_db(handle)

    out = _applied("--from-playlist", "Crate Digs / Late Hour Picks")

    assert _members(cfg, _playlist(cfg, DEEP.display, PEAK)) == {"1", "3"}
    assert _members(cfg, ids["High"]) == {"2"}
    assert tags.read_tag(_file(cfg, "2"), "peakhand") is None, "a row the playlist does not hold"
    assert _members(cfg, picks) == {"1", "3"}, "the playlist itself is only read"
    assert [item["content_id"] for item in out["data"]["items"]] == ["1", "3"]
    assert out["data"]["totals"]["playlist"] == "Crate Digs / Late Hour Picks"


def test_a_playlist_that_does_not_exist_is_refused_and_nothing_is_written(filed):
    cfg, _ids = filed
    before = _state(cfg)
    code, out = drive(["tag", "peak", "--from-playlist", "Crate Digs / No Such List"])
    assert code != int(ExitCode.OK)
    assert out["cause"]["reason"] == "tag-peak-playlist-unknown", out
    assert "Crate Digs / No Such List" in out["cause"]["message"]
    assert _state(cfg) == before


def test_no_rows_named_is_refused_before_anything_is_read(filed):
    code, out = drive(["tag", "peak"])
    assert code != int(ExitCode.OK) and out["cause"]["reason"] == "tag-peak-no-rows", out


def test_a_genre_with_no_energy_split_refuses_the_mark_with_the_genre_named(filed):
    cfg, ids = filed
    assert tags.write_genre(_file(cfg, "2"), FLAT.display)
    before = _state(cfg)

    refused = _gated("2")

    (item,) = refused["cause"]["detail"]["shown"]["items"]
    assert item["action"] == peak.NO_SPLIT
    assert FLAT.display in item["reason"] and "no energy split" in item["reason"]
    code, out = _answer(refused, "2")
    assert code == int(ExitCode.OK), out
    assert out["outcome"] == "no_op"
    assert [one["code"] for one in out["warnings"]] == [peak_cli.NOTHING_TO_WRITE, peak_cli.ROWS_LEFT]
    assert FLAT.display in out["warnings"][1]["message"]
    assert _state(cfg) == before and _members(cfg, ids["High"]) == {"1", "2"}


def test_an_unreadable_files_mark_reads_as_a_mark_and_the_row_is_left(filed):
    cfg, ids = filed
    _file(cfg, "1").write_bytes(b"fLaC not audio")
    assert hand_marks.is_hand_set(_file(cfg, "1"), "peak"), "unreadable is never read as unmarked"
    assert hand_marks.read_mark(_file(cfg, "1"), "peak") is None

    for flags in ((), ("--clear",)):
        refused = _gated("1", *flags)
        (item,) = refused["cause"]["detail"]["shown"]["items"]
        assert item["action"] == peak.FILE_UNREADABLE, flags
    assert _file(cfg, "1").read_bytes() == b"fLaC not audio"
    assert _members(cfg, ids["High"]) == {"1", "2"}


def test_a_row_already_marked_and_filed_is_left_and_a_second_run_writes_nothing(filed):
    cfg, _ids = filed
    _applied("1")
    before = _state(cfg)
    refused = _gated("1")
    (item,) = refused["cause"]["detail"]["shown"]["items"]
    assert (item["action"], item["file"]) == (peak.ALREADY, "as it is")
    code, out = _answer(refused, "1")
    assert code == int(ExitCode.OK) and out["outcome"] == "no_op", out
    assert _state(cfg) == before


def test_a_file_marked_whose_memberships_are_behind_is_moved_with_no_file_write(filed):
    cfg, ids = filed
    assert tags.write_tags(_file(cfg, "1"), {"peakhand": "2026-12-02"})
    held = _file(cfg, "1").read_bytes()

    out = _applied("1")

    (item,) = out["data"]["items"]
    assert (item["action"], item["file"], item["peak_mark_was"]) == (peak.MARK, "as it is", "2026-12-02")
    assert _file(cfg, "1").read_bytes() == held, "the day the mark carries is kept"
    assert _members(cfg, _playlist(cfg, DEEP.display, PEAK)) == {"1"}
    assert _members(cfg, ids["High"]) == {"2"}


def test_a_clear_of_an_unmarked_row_in_no_peak_playlist_files_nothing(filed):
    cfg, _ids = filed
    with closing(sqlite3.connect(cfg.library.db_path)) as conn:
        conn.execute(f"DELETE FROM {rb_writer.MEMBERSHIP_TABLE} WHERE ContentID = '3'")
        conn.commit()
    refused = _gated("3", "--clear")
    (item,) = refused["cause"]["detail"]["shown"]["items"]
    assert item["action"] == peak.NOT_MARKED and not item["joins"] and not item["makes"]


def test_a_held_out_row_and_a_row_gone_are_left_and_named(filed):
    cfg, _ids = filed
    refused = _gated("1", "2", "999", "--leave", "2")
    actions = {one["content_id"]: one["action"] for one in refused["cause"]["detail"]["shown"]["items"]}
    assert actions == {"1": peak.MARK, "2": peak.HELD_OUT, "999": peak.ROW_GONE}


def test_a_library_that_moved_between_the_gate_and_the_write_is_refused_as_stale(filed):
    cfg, ids = filed
    code, _out = drive(["tag", "peak", "1", "--rehearse"])
    assert code == int(ExitCode.OK)
    refused = _gated("1")
    with closing(sqlite3.connect(cfg.library.db_path)) as conn:
        conn.execute(
            f"UPDATE {rb_writer.MEMBERSHIP_TABLE} SET PlaylistID = ? WHERE ContentID = '1'", (ids["Med"],)
        )
        conn.commit()
    files = {row: _file(cfg, row).read_bytes() for row in ("1", "2", "3")}

    code, out = _answer(refused, "1")

    assert code != int(ExitCode.OK) and out["cause"]["reason"] == "decision-stale", out
    assert {row: _file(cfg, row).read_bytes() for row in ("1", "2", "3")} == files
    assert _playlist(cfg, DEEP.display, PEAK) is None and _members(cfg, ids["Med"]) == {"1", "3"}


def test_a_file_that_does_not_take_keeps_its_memberships_and_the_run_refuses(filed, monkeypatch):
    cfg, ids = filed
    code, _out = drive(["tag", "peak", "1", "3", "--rehearse"])
    assert code == int(ExitCode.OK)
    refused = _gated("1", "3")
    real = tags.write_tags

    def failing(path, fields, **kwargs):
        return False if Path(path) == _file(cfg, "3") else real(path, fields, **kwargs)

    monkeypatch.setattr(tags, "write_tags", failing)

    code, out = _answer(refused, "1", "3")

    assert code != int(ExitCode.OK) and out["cause"]["reason"] == peak_cli.UNWRITTEN, out
    assert _members(cfg, _playlist(cfg, DEEP.display, PEAK)) == {"1"}
    assert _members(cfg, ids["Med"]) == {"3"}, "the row whose file did not take stays where it was"
    assert tags.read_tag(_file(cfg, "3"), "peakhand") is None


def test_a_taxonomy_with_no_peak_band_refuses_a_mark_and_names_the_upgrade(filed, monkeypatch):
    import dataclasses

    from cratekit.core import active_taxonomy

    cfg, _ids = filed
    bare = dataclasses.replace(DECLARED, energy=dataclasses.replace(DECLARED.energy, peak=None))
    monkeypatch.setattr(active_taxonomy, "load", lambda *_args, **_kwargs: bare)
    before = _state(cfg)
    code, out = drive(["tag", "peak", "1"])
    assert code != int(ExitCode.OK) and out["cause"]["reason"] == "tag-peak-no-band", out
    assert "crate taxonomy upgrade" in " ".join(out["cause"]["remediation"]["steps"])
    assert _state(cfg) == before


def test_the_plan_moves_only_band_places_of_the_folder_that_files_the_track(filed, tree, db):
    cfg, ids = filed
    handle = rb_writer.open_db(cfg.library.db_path, unlock=False, cfg=cfg)
    try:
        folder = handle.get_playlist(ID=handle.get_playlist(ID=ids["High"]).ParentID)
        beside = {}
        for name in ("with vox", "Hand Picked"):
            row = handle.create_playlist(name, parent=folder)
            handle.add_to_playlist(row, "1")
            beside[name] = str(row.ID)
        handle.session.commit()
    finally:
        rb_writer.close_db(handle)

    out = _applied("1")

    (item,) = out["data"]["items"]
    assert item["leaves"] == [f"{DEEP.display} / High"] and item["makes"] == [f"{DEEP.display} / {PEAK}"]
    for name, playlist_id in beside.items():
        assert _members(cfg, playlist_id) == {"1"}, f"{name} is not a band and is not touched"


def _doubled(cfg, ids, name: str) -> None:
    """Two playlists of ``name`` under Deep House, so the name decides no place."""
    handle = rb_writer.open_db(cfg.library.db_path, unlock=False, cfg=cfg)
    try:
        folder = handle.get_playlist(ID=handle.get_playlist(ID=ids["High"]).ParentID)
        have = [row for row in handle.get_playlist(Name=name) if str(row.ParentID) == str(folder.ID)]
        for _ in range(2 - len(have)):
            handle.create_playlist(name, parent=folder)
        handle.session.commit()
    finally:
        rb_writer.close_db(handle)


def test_two_peak_playlists_of_one_name_leave_the_row_whole_and_its_file_unmarked(filed):
    cfg, ids = filed
    _doubled(cfg, ids, PEAK)
    before = _state(cfg)

    refused = _gated("1")

    (item,) = refused["cause"]["detail"]["shown"]["items"]
    assert (item["action"], item["file"]) == (peak.UNREACHABLE, "as it is")
    assert item["cannot be reached"] == [f"{DEEP.display} / {PEAK}"]
    assert not item["leaves"] and not item["joins"] and not item["makes"]
    assert "two playlists there share the name" in item["reason"]
    code, out = _answer(refused, "1")
    assert code == int(ExitCode.OK) and out["outcome"] == "no_op", out
    assert _state(cfg) == before, "a file marked and filed nowhere is never left behind"


def test_a_clear_whose_level_band_is_doubled_leaves_the_row_marked_and_in_peak(filed, today):
    cfg, ids = filed
    _applied("1")
    made = _playlist(cfg, DEEP.display, PEAK)
    _doubled(cfg, ids, "High")

    refused = _gated("1", "--clear")

    (item,) = refused["cause"]["detail"]["shown"]["items"]
    assert (item["action"], item["file"]) == (peak.UNREACHABLE, "as it is")
    assert item["cannot be reached"] == [f"{DEEP.display} / High"]
    assert tags.read_tag(_file(cfg, "1"), "peakhand") == today, "the mark stays with the membership"
    assert _members(cfg, made) == {"1"}


def test_a_genre_folder_the_tree_does_not_hold_is_named_and_nothing_is_made(filed):
    cfg, _ids = filed
    assert tags.write_genre(_file(cfg, "2"), "Tech House")
    before = _state(cfg)

    refused = _gated("2")

    (item,) = refused["cause"]["detail"]["shown"]["items"]
    assert item["action"] == peak.UNREACHABLE and not item["makes"]
    assert item["cannot be reached"] == [f"Tech House / {PEAK}"]
    assert "crate route resort" in item["reason"]
    assert _playlist(cfg, "Tech House", PEAK) is None and _state(cfg) == before


def test_the_mark_is_read_back_as_the_day_written_and_nothing_else(filed, monkeypatch, today):
    cfg, _ids = filed
    change = mirror_edits.Change(
        "1", "t", mirror_edits.PEAK, "t", str(_file(cfg, "1")), peak=True, hand=today,
    )
    real = tags.write_tags
    monkeypatch.setattr(
        tags, "write_tags", lambda path, fields, **kw: real(path, {"peakhand": "2026-01-01"}, **kw)
    )
    assert mirror_edits._write_tags(change) is False, "another day on the file is not this write"
    monkeypatch.setattr(tags, "write_tags", real)
    assert tags.clear_tags(_file(cfg, "1"), ["peakhand"])
    assert mirror_edits._write_tags(change) is True
    assert tags.read_tag(_file(cfg, "1"), "peakhand") == today


def _afro(cfg, *bands: str) -> dict[str, str]:
    """An Afro House folder under the tree's root with these band playlists, by name to id."""
    handle = rb_writer.open_db(cfg.library.db_path, unlock=False, cfg=cfg)
    try:
        (root,) = [row for row in handle.get_playlist(Name=DECLARED.tree.display) if rb_writer.is_folder(row)]
        folder = handle.create_playlist_folder(AFRO.display, parent=root)
        made = {name: str(handle.create_playlist(name, parent=folder).ID) for name in bands}
        handle.session.commit()
        return made
    finally:
        rb_writer.close_db(handle)


def test_a_clear_after_the_genre_changed_leaves_the_old_folders_peak_playlist_too(filed):
    """Review round two: the track was marked in Deep House and then given Afro House, so the
    clear files it by its level in Afro House and must not leave it, unmarked, in Deep House's
    Peak playlist, where no automatic pass would ever take it out."""
    cfg, ids = filed
    _applied("1")
    old_peak = _playlist(cfg, DEEP.display, PEAK)
    afro = _afro(cfg, "High")
    assert tags.write_genre(_file(cfg, "1"), AFRO.display)

    out = _applied("1", "--clear")

    (item,) = out["data"]["items"]
    assert item["leaves"] == [f"{DEEP.display} / {PEAK}"]
    assert item["joins"] == [f"{AFRO.display} / High"]
    assert _members(cfg, old_peak) == set(), "cleared, and in no Peak playlist anywhere"
    assert _members(cfg, afro["High"]) == {"1"}
    assert tags.read_tag(_file(cfg, "1"), "peakhand") is None


def test_a_clear_of_an_unmarked_row_takes_it_out_of_a_peak_playlist_its_genre_no_longer_files(filed):
    cfg, ids = filed
    _applied("1")
    old_peak = _playlist(cfg, DEEP.display, PEAK)
    _afro(cfg, "High")
    assert tags.write_genre(_file(cfg, "1"), AFRO.display)
    assert tags.clear_tags(_file(cfg, "1"), ["peakhand"])
    held = _file(cfg, "1").read_bytes()

    out = _applied("1", "--clear")

    (item,) = out["data"]["items"]
    assert (item["action"], item["file"]) == (peak.CLEAR, "as it is"), "not read as not marked"
    assert item["leaves"] == [f"{DEEP.display} / {PEAK}"] and not item["joins"]
    assert _members(cfg, old_peak) == set() and _file(cfg, "1").read_bytes() == held


def test_a_band_held_beside_a_second_playlist_of_its_name_is_still_left(filed):
    """Review round two: what is left is read by each held playlist's own names."""
    cfg, ids = filed
    _doubled(cfg, ids, "High")

    out = _applied("1")

    (item,) = out["data"]["items"]
    assert item["leaves"] == [f"{DEEP.display} / High"] and item["makes"] == [f"{DEEP.display} / {PEAK}"]
    assert _members(cfg, ids["High"]) == {"2"}, "the High it held is left, though another High sits beside it"
    assert _members(cfg, _playlist(cfg, DEEP.display, PEAK)) == {"1"}


def test_a_clear_leaves_the_peak_playlist_it_holds_beside_a_second_one_of_its_name(filed):
    cfg, ids = filed
    _applied("1")
    held_peak = _playlist(cfg, DEEP.display, PEAK)
    _doubled(cfg, ids, PEAK)

    out = _applied("1", "--clear")

    (item,) = out["data"]["items"]
    assert item["leaves"] == [f"{DEEP.display} / {PEAK}"] and item["joins"] == [f"{DEEP.display} / High"]
    assert _members(cfg, held_peak) == set() and _members(cfg, ids["High"]) == {"1", "2"}
    assert tags.read_tag(_file(cfg, "1"), "peakhand") is None


def test_a_change_that_makes_a_playlist_digests_apart_from_one_that_makes_none():
    plain = mirror_edits.Change("1", "t", mirror_edits.BAND, "t", hand="2026-12-17", genre_row=False)
    making = dataclasses.replace(plain, make=(("9", DEEP.display, PEAK),))
    elsewhere = dataclasses.replace(plain, make=(("8", AFRO.display, PEAK),))
    assert plain.identity() != making.identity() != elsewhere.identity()
    assert mirror_edits.Change("1", "t", "move", "t").identity() == [
        "1", "t", "move", "", None, None, [], [], ["", "", False],
    ], "a change that is no peak move and makes nothing digests as it did"


def test_the_change_never_carries_a_new_energy_level_and_its_writer_writes_the_mark_alone(filed, today):
    cfg, _ids = filed
    handle = rb_writer.open_db(cfg.library.db_path, unlock=False, cfg=cfg)
    try:
        from cratekit.core import tree_registry

        planned = peak.plan(cfg, handle, DECLARED, tree_registry.read(cfg), ("1", "3"))
    finally:
        rb_writer.close_db(handle)
    for change in planned.changes:
        assert change.outcome == mirror_edits.PEAK and change.peak is True
        assert (change.energy_was, change.genre_was) == (change.energy, change.genre)
        assert change.genre_row is False, "the row's genre is never asked to agree"
    before = {
        name: tags.read_tag(_file(cfg, "1"), name)
        for name in tags.FIELDS if name != "peakhand"
    }
    assert mirror_edits._write_tags(planned.changes[0])
    after = {name: tags.read_tag(_file(cfg, "1"), name) for name in before}
    assert after == before and tags.read_tag(_file(cfg, "1"), "peakhand") == today


def test_a_write_with_no_file_half_admits_no_band_that_writes_a_genre(filed):
    cfg, _ids = filed
    other = mirror_edits.Change("1", "t", mirror_edits.BAND, "t")
    with pytest.raises(ValueError, match="rehearsal of peak moves alone"):
        mirror_edits.write(
            cfg, None, mirror_edits.Planned(changes=(other,)), tree_id=DECLARED.tree.id,
            registry=None, files=False,
        )


def test_a_file_whose_mark_moved_since_the_plan_is_not_written_and_does_not_take(filed, today):
    """The mutation table's zero M16: the plan taken again on the write handle covers a mark
    that moved before it, so the writer's own check is driven here, on the file alone."""
    cfg, _ids = filed
    path = _file(cfg, "1")
    marking = mirror_edits.Change("1", "t", mirror_edits.PEAK, "t", str(path), peak=True, hand=today)
    assert tags.write_tags(path, {"peakhand": "2026-11-11"})
    assert mirror_edits._write_tags(marking) is False, "the plan read no mark and the file has one"
    assert tags.read_tag(path, "peakhand") == "2026-11-11", "and it is not written over"
    clearing = mirror_edits.Change(
        "1", "t", mirror_edits.PEAK, "t", str(path), peak=False, peak_was="2026-12-01",
    )
    assert mirror_edits._write_tags(clearing) is False, "the plan read another day's mark"
    assert tags.read_tag(path, "peakhand") == "2026-11-11"


def test_the_read_back_refuses_a_track_missing_from_the_playlist_the_write_made(filed):
    """The mutation table's zero M21: nothing a test can stage loses a membership between the
    commit and the read back, so the read back is driven on a change whose made playlist the
    track is not in."""
    cfg, ids = filed
    handle = rb_writer.open_db(cfg.library.db_path, unlock=False, cfg=cfg)
    try:
        folder = str(handle.get_playlist(ID=ids["High"]).ParentID)
        change = mirror_edits.Change(
            "1", "t", mirror_edits.PEAK, "t", peak=True, make=((folder, DEEP.display, PEAK),),
        )
        with pytest.raises(CratekitError) as refused:
            mirror_edits.assert_read_back(handle, [change], made={(folder, PEAK): ids["Med"]})
        assert refused.value.cause.reason == "session-committed-unverified"
        assert refused.value.cause.detail["absent"] == [f"{DEEP.display} / {PEAK} (not made)"]
        # In the playlist the write made, the same change is vouched for.
        mirror_edits.assert_read_back(handle, [change], made={(folder, PEAK): ids["High"]})
    finally:
        rb_writer.close_db(handle)


def test_a_library_that_moves_after_the_gate_read_it_is_refused_on_the_write_handle(filed, monkeypatch):
    """The mutation table's zero M25: the gate's own digest covers a library that moved before
    the answering run plans, so the move is made after that plan and before the write handle
    takes it again."""
    cfg, ids = filed
    code, _out = drive(["tag", "peak", "1", "--rehearse"])
    assert code == int(ExitCode.OK)
    refused = _gated("1")
    real = peak_cli.read_plan

    def read_then_moved(*args, **kwargs):
        planned = real(*args, **kwargs)
        with closing(sqlite3.connect(cfg.library.db_path)) as conn:
            conn.execute(
                f"UPDATE {rb_writer.MEMBERSHIP_TABLE} SET PlaylistID = ? WHERE ContentID = '1'",
                (ids["Med"],),
            )
            conn.commit()
        return planned

    monkeypatch.setattr(peak_cli, "read_plan", read_then_moved)
    files = {row: _file(cfg, row).read_bytes() for row in ("1", "2", "3")}

    code, out = _answer(refused, "1")

    assert code != int(ExitCode.OK) and out["cause"]["reason"] == "decision-stale", out
    assert "the handle opened to write" in out["cause"]["message"]
    assert {row: _file(cfg, row).read_bytes() for row in ("1", "2", "3")} == files
    assert _playlist(cfg, DEEP.display, PEAK) is None and _members(cfg, ids["Med"]) == {"1", "3"}


def test_a_run_crossing_midnight_marks_peak_with_the_day_it_read(filed, monkeypatch):
    """U1175: the day read at 23:59:59 and the write at 00:00:01 read one day."""
    readings = iter([datetime(2026, 12, 11, 23, 59, 59), datetime(2026, 12, 12, 0, 0, 1)])
    day = _today.pin(monkeypatch, lambda: next(readings))
    cfg, _ids = filed
    _applied("1")
    assert tags.read_tag(_file(cfg, "1"), "peakhand") == hand_marks.stamp(day) == "2026-12-11"


def test_a_peak_mark_beside_a_rehearsal_is_said_to_have_moved_its_folder(filed):
    """R-3000: the mirror's writer notes its files for each verb that writes through it."""
    cfg, _ids = filed
    before = watched(cfg)
    _applied("1")
    assert_said_to_have_moved(before, _file(cfg, "1"))
