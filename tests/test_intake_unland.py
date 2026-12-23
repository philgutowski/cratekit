"""U1156: ``crate intake unland`` takes rows a landing added by false match out of the collection.

Real files are landed on a disposable library through ``crate intake land``, as the
landed row deletion suite lands them, and the verb is driven through the dispatcher
(D1): a landed row leaves, its file goes to the Trash and its version is tombstoned;
a row no landing added, one a playlist under a keep folder holds, and a plan whose
rehearsal or replan moved all refuse with nothing written. Never the live library.
"""

from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from cratekit.core import config, locations, rb_writer, session
from cratekit.core.cause import CratekitError
from cratekit.core.exit_codes import ExitCode
from cratekit.deletion import run as deletion_run
from cratekit.deletion import stores, trash
from cratekit.intake import file_steps, native, rehearsal, unland, unland_cli
from tests._beside_a_rehearsal import assert_said_to_have_moved, watched
from tests.cli_drive import drive
from tests.test_delete_landed_removed import _deletion_on, _land, _row
from tests.test_intake_land_native import _hold, _query
from tests.test_intake_land_native import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_intake_land_native import (
    _release_process_locks as _release_process_locks,  # noqa: PLC0414
)
from tests.test_intake_land_native import acknowledged as acknowledged  # noqa: PLC0414
from tests.test_intake_land_native import library as library  # noqa: PLC0414
from tests.test_intake_land_native import machine as machine  # noqa: PLC0414
from tests.test_intake_land_native import native_library as native_library  # noqa: PLC0414
from tests.test_intake_land_native import silence as silence  # noqa: PLC0414

GATE = unland_cli.CONFIRM_GATE


def _sql(cfg: config.Config, statement: str, *params) -> None:
    with closing(sqlite3.connect(cfg.library.db_path)) as conn, conn:
        conn.execute(statement, params)


def _keep_folders(cfg: config.Config, *, folders=config.DEFAULT_KEEP_FOLDERS) -> dict[str, str]:
    """The keep folders at the root, empty, as a library holds them (U1059). Answers name to id."""
    db = rb_writer.open_db(Path(cfg.library.db_path), unlock=False, cfg=cfg)
    try:
        made = {name: str(db.create_playlist_folder(name).ID) for name in folders}
        db.session.commit()
    finally:
        rb_writer.close_db(db)
    return made


def _hand_playlist(cfg: config.Config, name: str, parent_id: str, *members: str) -> None:
    """A playlist made by hand under ``parent_id``, holding ``members``."""
    db = rb_writer.open_db(Path(cfg.library.db_path), unlock=False, cfg=cfg)
    try:
        row = db.create_playlist(name, parent=db.get_playlist(ID=parent_id))
        for content_id in members:
            db.add_to_playlist(row, content_id)
        db.session.commit()
    finally:
        rb_writer.close_db(db)


@pytest.fixture
def landed(native_library, silence, monkeypatch, tmp_path):
    """Two files landed by Cratekit, deletion on with a Trash, the keep folders at the root."""
    cfg, _root = native_library
    _land(cfg, silence, "One", "Two")
    _deletion_on(cfg, monkeypatch)
    folders = _keep_folders(cfg)
    return cfg, folders


def _rows_file(tmp_path: Path, *lines: str) -> Path:
    path = tmp_path / "rows.txt"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def _verb(rows: Path) -> list[str]:
    return ["intake", "unland", "--rows", str(rows)]


def _gated(rows: Path) -> dict:
    code, refused = drive(_verb(rows))
    assert code == int(ExitCode.DECISION_REQUIRED), refused
    detail = refused["cause"]["detail"]
    assert detail["gate"] == GATE and detail["explicit"] is True
    return refused


def _apply(rows: Path, refused: dict, *, actor: str = "a-person") -> tuple[int, dict]:
    decide = ["run", "decide", refused["run_id"], GATE, "apply", "--actor", actor]
    if actor != "a-person":
        # The app and a phone answer only over the digest their screen was shown (U962, U1010).
        shown, screen = drive(["run", "show", refused["run_id"]])
        assert shown == int(ExitCode.OK), screen
        decide += ["--expect-digest", screen["data"]["summary"]["gate"]["digest"]]
    decided, envelope = drive(decide)
    assert decided == int(ExitCode.OK), envelope
    return drive(["--run", refused["run_id"], *_verb(rows)])


def _held(cfg: config.Config) -> set[str]:
    return {str(one[0]) for one in _query(cfg, "SELECT ID FROM djmdContent WHERE rb_local_deleted = 0")}


def _database(cfg: config.Config) -> bytes:
    return Path(cfg.library.db_path).read_bytes()


# The scenarios the brief names


def test_a_landed_row_leaves_the_collection_its_file_trashed_and_tombstoned(landed, tmp_path):
    cfg, _folders = landed
    one, music = _row(cfg, "One")
    two, other = _row(cfg, "Two")
    before = music.read_bytes()
    rows = _rows_file(tmp_path, "# false matches", one)
    refused = _gated(rows)
    shown = refused["cause"]["detail"]["shown"]
    (offered,) = shown["offered"]
    assert f"row {one}" in offered and str(music) in offered and "session" in offered, shown
    assert shown["rehearsal"]["rehearsed"] is True and shown["rehearsal"]["integrity"] == "ok"
    assert shown["rehearsal"]["removed"] == 1, shown
    # The gate's screen wrote nothing: the row and its file are where they were.
    assert one in _held(cfg) and music.exists()
    code, out = _apply(rows, refused)
    assert code == int(ExitCode.OK), out
    assert one not in _held(cfg) and two in _held(cfg)
    assert not music.exists() and other.exists()
    (trashed,) = [path for path in tmp_path.rglob(music.name) if path != music]
    assert "Trash" in str(trashed) and trashed.read_bytes() == before
    (stone,) = stores.list_tombstones(cfg)
    assert stone.payload["title"].endswith(" - One"), stone.payload
    # The removal's session record names the row under this verb's workflow, for a restore.
    (record,) = [one_ for one_ in session.records(cfg) if one_.workflow == "intake-unland"]
    assert record.detail["collection_removed"]["rows"], record.detail


def test_a_rerun_after_the_write_plans_nothing_and_opens_no_gate(landed, tmp_path):
    cfg, _folders = landed
    one, _music = _row(cfg, "One")
    rows = _rows_file(tmp_path, one)
    code, out = _apply(rows, _gated(rows))
    assert code == int(ExitCode.OK), out
    written = _database(cfg)
    code, again = drive(_verb(rows))
    assert code == int(ExitCode.OK), again
    assert again["outcome"] == "no_op", again
    (item,) = again["data"]["items"]
    assert item["action"] == unland.NO_EFFECT and item["why"] == unland.ALREADY_REMOVED
    assert _database(cfg) == written


def test_a_hand_imported_row_refuses_the_whole_plan_naming_it(landed, tmp_path):
    cfg, _folders = landed
    one, music = _row(cfg, "One")
    hand = "990001"
    _hold(cfg, hand, str(music.parent / "by hand.flac"))
    before = _database(cfg)
    code, refused = drive(_verb(_rows_file(tmp_path, one, hand)))
    assert code == int(ExitCode.PRECONDITION), refused
    cause = refused["cause"]
    assert cause["reason"] == unland.ROW_REFUSED, cause
    assert f"row {hand}" in cause["message"] and unland.NOT_LANDED in cause["message"], cause
    assert [one_["content_id"] for one_ in cause["detail"]["refused"]] == [hand]
    # One refused row refuses all: the landed row named beside it stays too.
    assert _database(cfg) == before and music.exists()


def test_a_row_a_keep_folder_playlist_holds_refuses_naming_the_playlist(landed, tmp_path):
    cfg, folders = landed
    one, music = _row(cfg, "One")
    _hand_playlist(cfg, "Marked for later", folders["WIP"], one)
    before = _database(cfg)
    code, refused = drive(_verb(_rows_file(tmp_path, one)))
    assert code == int(ExitCode.PRECONDITION), refused
    cause = refused["cause"]
    assert cause["reason"] == unland.ROW_REFUSED, cause
    assert "Marked for later" in cause["message"] and unland.IN_YOURS in cause["message"], cause
    (kept,) = cause["detail"]["refused"]
    assert kept["kept_by"] == ["Marked for later"]
    assert _database(cfg) == before and music.exists()


def test_a_playlist_outside_the_keep_folders_does_not_keep_the_row(landed, tmp_path):
    cfg, _folders = landed
    one, music = _row(cfg, "One")
    db = rb_writer.open_db(Path(cfg.library.db_path), unlock=False, cfg=cfg)
    try:
        row = db.create_playlist("At the root")
        db.add_to_playlist(row, one)
        db.session.commit()
    finally:
        rb_writer.close_db(db)
    rows = _rows_file(tmp_path, one)
    code, out = _apply(rows, _gated(rows))
    assert code == int(ExitCode.OK), out
    assert one not in _held(cfg) and not music.exists()


def test_a_keep_folder_it_cannot_name_refuses_the_plan(native_library, silence, monkeypatch, tmp_path):
    cfg, _root = native_library
    _land(cfg, silence, "One")
    _deletion_on(cfg, monkeypatch)
    _keep_folders(cfg, folders=("GIG READY", "ARCHIVE", "Bandcamp Purchases"))
    one, music = _row(cfg, "One")
    before = _database(cfg)
    code, refused = drive(_verb(_rows_file(tmp_path, one)))
    assert code != int(ExitCode.OK), refused
    assert refused["cause"]["reason"] == "keep-folder-unresolved", refused["cause"]
    assert "WIP" in refused["cause"]["message"]
    assert _database(cfg) == before and music.exists()


def test_a_stale_rehearsal_refuses_with_nothing_written(landed, tmp_path, monkeypatch):
    cfg, _folders = landed
    one, music = _row(cfg, "One")
    opened = rehearsal.open_copy

    def moved_copy(area):
        """The rehearsal's copy, its row retitled after the live plan was read."""
        with closing(sqlite3.connect(area.database)) as conn, conn:
            conn.execute("UPDATE djmdContent SET Title = 'moved' WHERE ID = ?", (one,))
        return opened(area)

    monkeypatch.setattr(rehearsal, "open_copy", moved_copy)
    before = _database(cfg)
    code, refused = drive(_verb(_rows_file(tmp_path, one)))
    assert code == int(ExitCode.DECISION_STALE), refused
    assert refused["cause"]["reason"] == "decision-stale"
    assert "rehearsal" in refused["cause"]["message"], refused["cause"]
    assert _database(cfg) == before and music.exists()


def test_a_plan_moved_since_its_approval_refuses_on_the_write_handle(landed, tmp_path):
    cfg, _folders = landed
    one, music = _row(cfg, "One")
    records, _unreadable = session.scan_log(cfg)
    db = rb_writer.open_db(Path(cfg.library.db_path), unlock=False, cfg=cfg)
    try:
        approved = unland.plan_unland(cfg, db, (one,), records=records).digest
    finally:
        rb_writer.close_db(db)
    _sql(cfg, "UPDATE djmdContent SET Title = 'retitled' WHERE ID = ?", one)
    before = _database(cfg)
    db = rb_writer.open_db(Path(cfg.library.db_path), require_closed=True, cfg=cfg)
    try:
        with pytest.raises(CratekitError) as refused:
            unland.apply(
                cfg, db, approved, (one,), records=records, declared=None, registry=None,
                analysis_roots=(),
            )
    finally:
        rb_writer.close_db(db)
    assert refused.value.cause.reason == "decision-stale"
    assert _database(cfg) == before and music.exists()


# What a green suite cannot see


def test_an_id_held_under_another_uuid_is_no_landing_of_this_row(landed, tmp_path):
    cfg, _folders = landed
    one, music = _row(cfg, "One")
    _sql(cfg, "UPDATE djmdContent SET UUID = 'drawn-again' WHERE ID = ?", one)
    code, refused = drive(_verb(_rows_file(tmp_path, one)))
    assert code == int(ExitCode.PRECONDITION), refused
    assert refused["cause"]["reason"] == unland.ROW_REFUSED
    assert unland.NOT_LANDED in refused["cause"]["message"]
    assert music.exists()


def test_a_landing_record_of_another_database_names_nothing(landed, tmp_path):
    cfg, _folders = landed
    one, _music = _row(cfg, "One")
    records, _unreadable = session.scan_log(cfg)
    (record,) = [one_ for one_ in records if native.LANDED_ROWS_KEY in one_.detail]
    held = dict(record.detail[native.LANDED_ROWS_KEY])
    assert unland.landings([record], database_identity=str(held["database_identity"]))
    assert unland.landings([record], database_identity="another") == {}


@pytest.mark.parametrize("actor", ["app", "phone-a1b2c3d4e5f6"])
def test_an_answer_the_app_or_a_phone_recorded_refuses(landed, tmp_path, actor):
    cfg, _folders = landed
    one, music = _row(cfg, "One")
    rows = _rows_file(tmp_path, one)
    refused = _gated(rows)
    before = _database(cfg)
    code, out = _apply(rows, refused, actor=actor)
    assert code == int(ExitCode.REFUSED_BY_POLICY), out
    assert out["cause"]["reason"] == "refused-by-policy"
    assert _database(cfg) == before and music.exists()


@pytest.mark.parametrize(
    "lines", [("12 and more",), ("",), ("# only a note",), ("abc",)], ids=["words", "blank", "note", "letters"]
)
def test_a_rows_file_naming_no_content_id_refuses(landed, tmp_path, lines):
    code, refused = drive(_verb(_rows_file(tmp_path, *lines)))
    assert code == int(ExitCode.PRECONDITION), refused
    assert refused["cause"]["reason"] == unland.ROWS_INVALID


def test_a_rows_file_reads_each_id_once_in_its_order():
    import tempfile

    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "rows.txt"
        path.write_text("7\n\n  3  # a note\n7\n", encoding="utf-8")
        assert unland.read_rows(path) == ("7", "3")


def test_a_row_marked_removed_has_no_effect_and_plans_nothing(landed, tmp_path):
    cfg, _folders = landed
    one, music = _row(cfg, "One")
    _sql(cfg, "UPDATE djmdContent SET rb_local_deleted = 1 WHERE ID = ?", one)
    before = _database(cfg)
    code, out = drive(_verb(_rows_file(tmp_path, one)))
    assert code == int(ExitCode.OK) and out["outcome"] == "no_op", out
    (item,) = out["data"]["items"]
    assert (item["action"], item["why"]) == (unland.NO_EFFECT, unland.ALREADY_REMOVED)
    assert _database(cfg) == before and music.exists()


def test_a_row_a_table_the_removal_never_measured_names_refuses(landed, tmp_path):
    cfg, _folders = landed
    one, music = _row(cfg, "One")
    _sql(cfg, 'INSERT INTO "djmdSongSampler" (ID, ContentID) VALUES (?, ?)', "ss-1", one)
    before = _database(cfg)
    code, refused = drive(_verb(_rows_file(tmp_path, one)))
    assert code == int(ExitCode.PRECONDITION), refused
    (kept,) = refused["cause"]["detail"]["refused"]
    assert (kept["why"], kept["kept_by"]) == (unland.UNMEASURED, ["djmdSongSampler"])
    assert _database(cfg) == before and music.exists()


def test_a_missing_acknowledgment_refuses_before_the_gate_and_writes_nothing(landed, tmp_path):
    cfg, _folders = landed
    one, music = _row(cfg, "One")
    before = _database(cfg)
    session.ack_path(cfg).unlink()
    code, out = drive(_verb(_rows_file(tmp_path, one)))
    assert code == int(ExitCode.ACK_REQUIRED), out
    assert _database(cfg) == before and music.exists()


def test_a_rehearsal_copy_failing_its_integrity_check_refuses(landed, tmp_path, monkeypatch):
    cfg, _folders = landed
    one, music = _row(cfg, "One")
    checked = rb_writer.integrity_ok
    live = Path(cfg.library.db_path)
    monkeypatch.setattr(
        rb_writer, "integrity_ok",
        lambda target, **kwargs: Path(target) == live and checked(target, **kwargs),
    )
    before = _database(cfg)
    code, refused = drive(_verb(_rows_file(tmp_path, one)))
    assert code != int(ExitCode.OK), refused
    assert refused["cause"]["reason"] == "snapshot-integrity-failed", refused["cause"]
    assert "rehearsal_area" in refused["cause"]["detail"]
    assert _database(cfg) == before and music.exists()


def _seal_trash(music: Path) -> Path:
    """The Trash the landed file would move into, made and left unwritable."""
    files = trash.layout_for(music).files
    files.mkdir(parents=True, exist_ok=True)
    files.chmod(0o500)
    return files


def test_an_unwritable_trash_refuses_before_the_gate_with_nothing_removed(landed, tmp_path):
    cfg, _folders = landed
    one, music = _row(cfg, "One")
    _seal_trash(music)
    before = _database(cfg)
    code, out = drive(_verb(_rows_file(tmp_path, one)))
    assert code not in (int(ExitCode.OK), int(ExitCode.DECISION_REQUIRED)), out
    assert out["cause"]["reason"] == "trash-unavailable", out
    assert _database(cfg) == before and music.exists()


def test_the_write_handle_asks_the_trash_again_when_the_copy_said_yes(landed, tmp_path, monkeypatch):
    """The check on the write handle alone: the copy's check is let through, as a Trash
    sealed in the seconds between the two would be."""
    cfg, _folders = landed
    one, music = _row(cfg, "One")
    rows = _rows_file(tmp_path, one)
    refused = _gated(rows)
    real = deletion_run.assert_files_answerable
    calls = []

    def checked(config, handle, **kwargs):
        calls.append(kwargs.get("content_ids"))
        if len(calls) == 1:
            return real(config, handle)  # the copy's check, without the Trash
        return real(config, handle, **kwargs)

    monkeypatch.setattr(deletion_run, "assert_files_answerable", checked)
    _seal_trash(music)
    before = _database(cfg)
    code, out = _apply(rows, refused)
    assert len(calls) == 2, calls
    assert code != int(ExitCode.OK), out
    assert out["cause"]["reason"] == "trash-unavailable", out
    assert _database(cfg) == before and music.exists()


# Round one: an id the library never held is said, never read as a removal


def test_an_id_the_library_never_held_refuses_naming_it_and_nothing_is_taken(landed, tmp_path):
    cfg, _folders = landed
    one, music = _row(cfg, "One")
    before = _database(cfg)
    code, refused = drive(_verb(_rows_file(tmp_path, one, "424242")))
    assert code == int(ExitCode.PRECONDITION), refused
    (missing,) = refused["cause"]["detail"]["refused"]
    assert (missing["content_id"], missing["why"]) == ("424242", unland.NOT_HELD)
    assert _database(cfg) == before and music.exists()


def test_an_id_with_a_leading_zero_refuses_the_file(landed, tmp_path):
    cfg, _folders = landed
    one, music = _row(cfg, "One")
    code, refused = drive(_verb(_rows_file(tmp_path, "0" + one)))
    assert code == int(ExitCode.PRECONDITION), refused
    assert refused["cause"]["reason"] == unland.ROWS_INVALID
    assert music.exists()


def test_a_valid_id_beside_a_bad_line_still_refuses_the_file(landed, tmp_path):
    cfg, _folders = landed
    one, music = _row(cfg, "One")
    code, refused = drive(_verb(_rows_file(tmp_path, one, "1042 33")))
    assert code == int(ExitCode.PRECONDITION), refused
    assert refused["cause"]["reason"] == unland.ROWS_INVALID
    assert refused["cause"]["detail"]["invalid"] == ["line 2: '1042 33'"]
    assert music.exists()


def test_a_row_gone_and_named_by_a_recorded_removal_has_no_effect():
    record = session.SessionRecord(
        session_id="s-1", workflow="any", started="2026-12-01T00:00:00Z",
        detail={unland.RECORDED_REMOVALS_KEY: {"database_identity": "db-1", "rows": [{"content_id": "7"}]}},
    )
    assert unland.recorded_gone([record], database_identity="db-1") == {"7"}
    assert unland.recorded_gone([record], database_identity="db-2") == frozenset()


def test_the_removal_key_is_spelled_as_the_guarded_writer_spells_it():
    assert unland.RECORDED_REMOVALS_KEY == rb_writer.RECORDED_REMOVALS_KEY


def test_the_refusal_says_when_session_records_could_not_be_read():
    planned = unland.UnlandPlan(rows=(unland.Named(content_id="5", answer=unland.REFUSED, why=unland.NOT_LANDED),))
    with pytest.raises(CratekitError) as refused:
        unland.assert_whole(planned, unreadable=2)
    assert "2 session record(s) could not be read" in refused.value.cause.message
    assert refused.value.cause.detail["records unreadable"] == 2


def test_a_landed_row_deleted_outright_reads_already_removed_by_its_landing_record(landed, tmp_path):
    """rekordbox's own Remove from Collection deletes the row outright (A178) and writes no
    removal record of Cratekit's, so the landing's record alone says the row was this library's."""
    cfg, _folders = landed
    one, music = _row(cfg, "One")
    _sql(cfg, "DELETE FROM djmdSongPlaylist WHERE ContentID = ?", one)
    _sql(cfg, "DELETE FROM djmdContent WHERE ID = ?", one)
    before = _database(cfg)
    code, out = drive(_verb(_rows_file(tmp_path, one)))
    assert code == int(ExitCode.OK) and out["outcome"] == "no_op", out
    (item,) = out["data"]["items"]
    assert (item["action"], item["why"]) == (unland.NO_EFFECT, unland.ALREADY_REMOVED)
    assert _database(cfg) == before and music.exists()


def test_a_file_unlanded_beside_a_rehearsal_is_said_to_have_moved_its_folder(landed, tmp_path):
    """R-3000: the file goes to the Trash, noted in the record of the removal that took its row."""
    cfg, _folders = landed
    one, music = _row(cfg, "One")
    rows = _rows_file(tmp_path, one)
    refused = _gated(rows)
    before = watched(cfg)
    code, out = _apply(rows, refused)
    assert code == int(ExitCode.OK) and not music.exists(), out
    steps = file_steps.taken(session.records(cfg))
    assert list(steps.pop(locations.norm_for_compare(str(music))).values()) == [None]
    # Its tombstone is noted beside it (R-3015), and nothing else is.
    assert [Path(one).name for one in steps] == ["tombstones.json"]
    assert_said_to_have_moved(before, music)
