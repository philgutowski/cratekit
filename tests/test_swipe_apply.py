"""U991: ``crate swipe apply`` takes disliked tracks out of the collection and into the Trash, with a tombstone.

Driven on U990's disposable database with the routing tree cut over, each row's
file made on disk under the library's Music folder and a Trash beside the
library's own home, never the live library. D1 applies."""

from __future__ import annotations

import ast
import dataclasses
import json
import os
import shutil
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from types import MappingProxyType

import pytest

from cratekit.acquire import match, match_cli
from cratekit.core import config, rb_versions, rb_writer, session
from cratekit.core.exit_codes import ExitCode
from cratekit.deletion import run as deletion_run
from cratekit.deletion import stores, trash
from cratekit.intake import rehearsal
from cratekit.swipe import answers, apply_cli, phones, plan, store
from cratekit.swipe import apply as engine
from tests.cli_drive import drive
from tests.test_genre_favorites import DECLARED, DEEP, _closed
from tests.test_rehearsal_version_record import UPDATED, live_baseline
from tests.test_swipe_plan import _batch, _kept_by
from tests.test_swipe_plan import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_swipe_plan import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_swipe_plan import cfg as cfg  # noqa: PLC0414
from tests.test_swipe_plan import db as db  # noqa: PLC0414
from tests.test_swipe_plan import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_swipe_plan import library as library  # noqa: PLC0414
from tests.test_swipe_plan import offline as offline  # noqa: PLC0414
from tests.test_swipe_plan import titled as titled  # noqa: PLC0414
from tests.test_swipe_plan import tree as tree  # noqa: PLC0414

VERB = ["swipe", "apply"]
GATE = apply_cli.CONFIRM_GATE


@pytest.fixture
def on(cfg, monkeypatch, tmp_path):
    """The swipe and deletion modules on, each row's file on disk, and a Trash for it."""
    explicit = MappingProxyType({**cfg.modules.explicit, "swipe": True, "deletion": True})
    switched = dataclasses.replace(cfg, modules=dataclasses.replace(cfg.modules, explicit=explicit))
    monkeypatch.setattr(config, "load", lambda *args, **kwargs: switched)
    music = Path(cfg.library.root) / "Music"
    music.mkdir(parents=True, exist_ok=True)
    for row in ("1", "2", "3"):
        (music / f"track {row}.flac").write_bytes(b"audio " + row.encode())
    home = tmp_path / "home"
    (home / ".Trash").mkdir(parents=True)
    monkeypatch.setattr("cratekit.deletion.trash.Path.home", lambda: home)
    monkeypatch.setenv("XDG_DATA_HOME", str(home / "share"))
    return switched


def _file(cfg, row: str) -> Path:
    return Path(cfg.library.root) / "Music" / f"track {row}.flac"


def _trashed(tmp_path, cfg, row: str) -> list[Path]:
    name = _file(cfg, row).name
    return [one for one in (tmp_path / "home").rglob(name)] + [
        one for one in Path(cfg.library.root).rglob(name) if "Trash" in str(one)
    ]


def _database(cfg) -> bytes:
    return Path(cfg.library.db_path).read_bytes()


def _rows(cfg) -> set[str]:
    with closing(sqlite3.connect(cfg.library.db_path)) as conn:
        return {str(one[0]) for one in conn.execute("SELECT ID FROM djmdContent")}


def _states(cfg) -> dict[str, tuple[str, str]]:
    with store.open_store(cfg) as held:
        return {one.answer.content_id: (str(one.state), one.reason) for one in store.history(held)}


def _record(tmp_path, cfg, *rows: tuple[str, str]) -> None:
    code, out = drive(["swipe", "record", _batch(tmp_path, cfg, *rows)])
    assert code == int(ExitCode.OK), out


def _gated() -> dict:
    code, refused = drive(VERB)
    assert code == int(ExitCode.DECISION_REQUIRED), refused
    detail = refused["cause"]["detail"]
    assert detail["gate"] == GATE and detail["explicit"] is True
    return refused


def _answer(refused: dict, answer: str = "apply") -> tuple[int, dict]:
    decided, envelope = drive(["run", "decide", refused["run_id"], GATE, answer, "--actor", "a-person"])
    assert decided == int(ExitCode.OK), envelope
    return drive(["--run", refused["run_id"], *VERB])


def _sized(cfg) -> None:
    """Each row records its file's size, as rekordbox does, so the deletion pass can prove it."""
    with closing(sqlite3.connect(cfg.library.db_path)) as conn:
        conn.executemany(
            "UPDATE djmdContent SET FileSize = ? WHERE ID = ?",
            [(_file(cfg, row).stat().st_size, row) for row in ("1", "2", "3")],
        )
        conn.commit()


def _ready(tree, db, tmp_path, cfg, *more: tuple[str, str]) -> None:
    """Row 1 only in its genre folder, row 2 also in a playlist of yours; both disliked."""
    tree.playlist(DEEP, "Med", "1", "2")
    _kept_by(db, "Warmup", "2")
    _closed(db)
    _sized(cfg)
    _record(tmp_path, cfg, ("1", "dislike"), ("2", "dislike"), *more)


# The scenarios the brief names


def test_an_offered_row_leaves_for_the_trash_tombstoned_and_a_kept_row_is_untouched(
    tree, db, on, tmp_path, offline
):
    cfg = on
    _ready(tree, db, tmp_path, cfg)
    refused = _gated()
    shown = refused["cause"]["detail"]["shown"]
    assert shown["offered"] == [f" - track 1: {_file(cfg, '1')}"], shown
    assert any("Warmup" in one for one in shown["kept"]), shown
    assert shown["rehearsal"]["rehearsed"] is True and shown["rehearsal"]["integrity"] == "ok"
    code, out = _answer(refused)
    assert code == int(ExitCode.OK), out
    assert "1" not in _rows(cfg) and "2" in _rows(cfg)
    assert not _file(cfg, "1").exists() and _file(cfg, "2").exists()
    assert len(_trashed(tmp_path, cfg, "1")) == 1
    (tombstone,) = stores.list_tombstones(cfg)
    assert tombstone.payload["content_id"] == "1" and tombstone.payload["trashed_to"]
    states = _states(cfg)
    assert states["1"] == (str(answers.State.APPLIED), "")
    assert states["2"][0] == str(answers.State.KEPT) and "Warmup" in states["2"][1]
    with store.open_store(cfg) as held:
        (off,) = store.off_account(held)
    assert (off.content_id, off.title) == ("1", "track 1") and off.session_id
    assert [w["code"] for w in out["warnings"]] == [apply_cli.APPLIED]
    # The kept row keeps every membership it had.
    with closing(sqlite3.connect(cfg.library.db_path)) as conn:
        held = conn.execute("SELECT COUNT(*) FROM djmdSongPlaylist WHERE ContentID = '2'").fetchone()
    assert held[0] == 2


def test_a_disliked_row_titled_with_its_head_is_not_acquired_again_from_its_listing(
    tree, db, on, tmp_path, offline
):
    """U1050, end to end: swipe apply removes a row the landing titled ``KEY - BPM - Title``,
    and the account's listing, spelled without the head, resolves suppressed by that
    tombstone, as the sync pass's missing list reads it, rather than missing."""
    cfg = on
    db.get_content(ID="1").Title = "03A - 120 - Basic Drum Beat Metronome"
    db.session.commit()
    tree.playlist(DEEP, "Med", "1", "2")
    _closed(db)
    _sized(cfg)
    batch = Path(_batch(tmp_path, cfg, ("1", "dislike")))
    dealt = json.loads(batch.read_text(encoding="utf-8"))
    dealt["answers"][0]["title"] = "03A - 120 - Basic Drum Beat Metronome"
    batch.write_text(json.dumps(dealt), encoding="utf-8")
    code, out = drive(["swipe", "record", str(batch)])
    assert code == int(ExitCode.OK), out
    code, out = _answer(_gated())
    assert code == int(ExitCode.OK), out
    (record,) = stores.list_tombstones(cfg)
    assert record.payload["title"] == "03A - 120 - Basic Drum Beat Metronome"
    assert record.identity["title"] == "basic drum beat metronome", "the store holds one spelling"
    index, suppresses, identify = match_cli.library_view(cfg)
    listed = match.Wanted(artist=record.payload["artist"], title="Basic Drum Beat Metronome")
    found = match.resolve_one(listed, index, suppresses=suppresses, suppression_id=identify)
    assert (found.state, found.suppression_id) == (match.MatchState.SUPPRESSED, record.suppression_id)
    other = match.Wanted(artist=record.payload["artist"], title="Basic Drum Beat Metronome (Live)")
    assert match.resolve_one(other, index, suppresses=suppresses, suppression_id=identify).state != (
        match.MatchState.SUPPRESSED
    )


def _untouched(cfg, before: bytes) -> None:
    """The live database byte identical, no file moved, every answer still waiting."""
    assert _database(cfg) == before
    assert all(_file(cfg, row).exists() for row in ("1", "2"))
    assert {state for state, _ in _states(cfg).values()} == {str(answers.State.WAITING)}
    assert stores.list_tombstones(cfg) == ()


def test_with_nothing_offered_nothing_is_written_and_no_gate_is_asked(tree, db, on, tmp_path, offline):
    cfg = on
    tree.playlist(DEEP, "Med", "2")
    _kept_by(db, "Warmup", "2")
    _closed(db)
    _record(tmp_path, cfg, ("2", "dislike"))
    before = _database(cfg)
    code, out = drive(VERB)
    assert code == int(ExitCode.OK) and out["outcome"] == "no_op", out
    assert out["data"]["items"][0]["action"] == plan.KEPT
    _untouched(cfg, before)


def test_a_second_run_with_nothing_waiting_writes_nothing_and_opens_no_database(
    tree, db, on, tmp_path, offline, monkeypatch
):
    cfg = on
    _ready(tree, db, tmp_path, cfg)
    assert _answer(_gated())[0] == int(ExitCode.OK)
    before, states = _database(cfg), _states(cfg)

    def opened(*_args, **_kwargs):
        raise AssertionError("a run with nothing waiting opened the database")

    monkeypatch.setattr(rb_writer, "read_only_copy", opened)
    code, out = drive(VERB)
    assert code == int(ExitCode.OK) and out["outcome"] == "no_op", out
    assert _database(cfg) == before and _states(cfg) == states


def test_a_revoked_phones_dislike_removes_nothing_and_its_verdict_says_why(tree, db, on, tmp_path, offline):
    """R-2270: a phone records a dislike and is revoked as lost; apply removes nothing."""
    cfg = on
    tree.playlist(DEEP, "Med", "1")
    _closed(db)
    _sized(cfg)
    now = datetime.now(timezone.utc)
    with store.open_store(cfg) as held:
        code, _expires = phones.new_code(held, now)
        paired = phones.exchange(held, code, "lost", now)
    assert paired is not None
    phone = paired[0]
    batch = json.loads(Path(_batch(tmp_path, cfg, ("1", "dislike"))).read_text(encoding="utf-8"))
    for one in batch["answers"]:
        one["phone"] = phone
    sent = tmp_path / "lost.json"
    sent.write_text(json.dumps(batch), encoding="utf-8")
    assert drive(["swipe", "record", str(sent)])[0] == int(ExitCode.OK)
    revoked, out = drive(["swipe", "phones", "--revoke", phone])
    assert revoked == int(ExitCode.OK), out
    before = _database(cfg)
    code, out = drive(VERB)
    assert code == int(ExitCode.OK) and out["outcome"] == "no_op", out
    assert _database(cfg) == before and _file(cfg, "1").exists() and "1" in _rows(cfg)
    assert stores.list_tombstones(cfg) == ()
    assert _states(cfg)["1"] == (str(answers.State.KEPT), phones.REVOKED)


def test_rekordbox_running_refuses_before_the_gate_and_writes_nothing(tree, db, on, tmp_path, offline, monkeypatch):
    cfg = on
    _ready(tree, db, tmp_path, cfg)
    before = _database(cfg)
    monkeypatch.setattr(rb_writer, "rekordbox_running", lambda: True)
    code, out = drive(VERB)
    assert code not in (int(ExitCode.OK), int(ExitCode.DECISION_REQUIRED)), out
    assert "rekordbox" in out["cause"]["message"]
    _untouched(cfg, before)


def test_the_volume_away_refuses_before_the_gate_and_writes_nothing(tree, db, on, tmp_path, offline, monkeypatch):
    from cratekit.core import preflight

    cfg = on
    _ready(tree, db, tmp_path, cfg)
    before = _database(cfg)
    monkeypatch.setattr(preflight, "default_identity_provider", lambda: (lambda _path: "another-volume"))
    code, out = drive(VERB)
    assert code not in (int(ExitCode.OK), int(ExitCode.DECISION_REQUIRED)), out
    _untouched(cfg, before)


def test_a_stale_acknowledgment_refuses_before_the_gate_and_writes_nothing(tree, db, on, tmp_path, offline):
    cfg = on
    _ready(tree, db, tmp_path, cfg)
    before = _database(cfg)
    session.ack_path(cfg).unlink()
    code, out = drive(VERB)
    assert code == int(ExitCode.ACK_REQUIRED), out
    _untouched(cfg, before)


def test_the_app_answering_with_no_digest_is_refused_and_records_nothing(tree, db, on, tmp_path, offline):
    cfg = on
    _ready(tree, db, tmp_path, cfg)
    refused = _gated()
    before = _database(cfg)
    code, out = drive(["run", "decide", refused["run_id"], GATE, "apply", "--actor", "app"])
    assert code != int(ExitCode.OK) and out["cause"]["reason"] == "decision-digest-required", out
    code, out = drive(["--run", refused["run_id"], *VERB])
    assert code == int(ExitCode.DECISION_REQUIRED), out
    _untouched(cfg, before)


def _engine(cfg, approved: str):
    """The engine over a handle opened to write, as the verb opens it."""
    with store.open_store(cfg) as held:
        handle = rb_writer.open_db(Path(cfg.library.db_path), unlock=False, cfg=cfg)
        try:
            return engine.apply(
                cfg, handle, approved, held=held, declared=DECLARED,
                registry=engine_registry(cfg), records=session.scan_log(cfg)[0],
                analysis_roots=[Path(cfg.library.root)],
            )
        finally:
            rb_writer.close_db(handle)


def engine_registry(cfg):
    from cratekit.core import tree_registry

    return tree_registry.read(cfg)


def test_a_plan_that_moved_between_the_gate_and_the_write_refuses_with_nothing_written(
    tree, db, on, tmp_path, offline
):
    cfg = on
    _ready(tree, db, tmp_path, cfg)
    approved = _gated()["cause"]["detail"]["shown"]["digest"]
    with closing(sqlite3.connect(cfg.library.db_path)) as conn:
        conn.execute("UPDATE djmdContent SET Title = 'renamed' WHERE ID = '1'")
        conn.commit()
    before = _database(cfg)
    with pytest.raises(Exception) as caught:
        _engine(cfg, approved)
    assert caught.value.cause.reason == "decision-stale"
    _untouched(cfg, before)


def test_a_rehearsal_whose_plan_differs_stops_with_the_live_database_byte_identical(
    tree, db, on, tmp_path, offline, monkeypatch
):
    cfg = on
    _ready(tree, db, tmp_path, cfg)
    before = _database(cfg)
    real = rehearsal.open_area

    def drifted(*args, **kwargs):
        area = real(*args, **kwargs)
        with closing(sqlite3.connect(area.database)) as conn:
            conn.execute("UPDATE djmdContent SET Title = 'drifted' WHERE ID = '1'")
            conn.commit()
        return area

    monkeypatch.setattr(rehearsal, "open_area", drifted)
    code, out = drive(VERB)
    assert code not in (int(ExitCode.OK), int(ExitCode.DECISION_REQUIRED)), out
    assert out["cause"]["reason"] == "decision-stale" and out["cause"]["detail"]["rehearsal_area"]
    _untouched(cfg, before)


def test_a_rehearsal_that_fails_stops_with_nothing_live_written(tree, db, on, tmp_path, offline, monkeypatch):
    cfg = on
    _ready(tree, db, tmp_path, cfg)
    before = _database(cfg)
    real, opened = rb_writer.integrity_ok, rehearsal.open_area
    areas: list[Path] = []

    def remembered(*args, **kwargs):
        area = opened(*args, **kwargs)
        areas.append(Path(area.database))
        return area

    def unsound(target, *args, **kwargs):
        # Only the area's own database after the removal, not the capture's snapshot of it.
        if areas and Path(target) == areas[0]:
            return False
        return real(target, *args, **kwargs)

    monkeypatch.setattr(rehearsal, "open_area", remembered)
    monkeypatch.setattr(rb_writer, "integrity_ok", unsound)
    code, out = drive(VERB)
    assert out["cause"]["reason"] == "snapshot-integrity-failed", out
    _untouched(cfg, before)


def test_a_failed_trash_move_leaves_the_file_reports_it_and_delete_review_finds_it(
    tree, db, on, tmp_path, offline, monkeypatch
):
    cfg = on
    _ready(tree, db, tmp_path, cfg)

    def refused(*_args, **_kwargs):
        raise OSError("the Trash refused the move")

    monkeypatch.setattr(trash, "move_to_trash", refused)
    code, out = _answer(_gated())
    assert code == int(ExitCode.OK), out
    assert "1" not in _rows(cfg) and _file(cfg, "1").exists()
    (stayed,) = [w for w in out["warnings"] if w["code"] == apply_cli.STAYED]
    assert "track 1.flac" in stayed["message"] and "the Trash refused the move" in stayed["message"]
    assert _states(cfg)["1"][0] == str(answers.State.APPLIED)
    (tombstone,) = [one for one in stores.list_tombstones(cfg) if one.payload.get("content_id") == "1"]
    assert tombstone.payload["trashed_to"] == ""
    handle = rb_writer.open_db(Path(cfg.library.db_path), unlock=False, cfg=cfg)
    try:
        found = deletion_run.plan(cfg, handle, actor="cli")
    finally:
        rb_writer.close_db(handle)
    assert {one.row.content_id: one.deletable for one in found.candidates} == {"1": True}


def test_a_run_stopped_after_its_removal_finishes_on_the_next(tree, db, on, tmp_path, offline, monkeypatch):
    cfg = on
    _ready(tree, db, tmp_path, cfg)
    real = deletion_run.finish_removed

    def stopped(*_args, **_kwargs):
        raise RuntimeError("stopped part way")

    monkeypatch.setattr(deletion_run, "finish_removed", stopped)
    code, out = _answer(_gated())
    assert code != int(ExitCode.OK), out
    assert "1" not in _rows(cfg) and _file(cfg, "1").exists()
    assert _states(cfg)["1"][0] == str(answers.State.WAITING)
    monkeypatch.setattr(deletion_run, "finish_removed", real)
    refused = _gated()
    items = {item["content_id"]: item for item in refused["cause"]["detail"]["shown"]["items"]}
    assert (items["1"]["action"], items["1"]["why"]) == (engine.FINISH, engine.STOPPED)
    assert refused["cause"]["detail"]["shown"]["to finish"]
    code, out = _answer(refused)
    assert code == int(ExitCode.OK), out
    assert not _file(cfg, "1").exists() and len(_trashed(tmp_path, cfg, "1")) == 1
    assert _states(cfg)["1"][0] == str(answers.State.APPLIED)
    (removal,) = [r for r in session.records(cfg) if r.workflow == engine.WORKFLOW]
    with store.open_store(cfg) as held:
        (off,) = store.off_account(held)
    assert off.session_id == removal.session_id


def test_a_dislike_another_phone_sent_after_the_removal_is_no_effect_and_not_finished():
    """Only the answer the removal names is finished (decision 10)."""
    records = [session.SessionRecord(
        session_id="s-1", workflow=engine.WORKFLOW, started="2026-12-01T10:00:00Z",
        state=session.SessionState.CLOSED,
        detail={engine.RECORDED_REMOVALS_KEY: {"rows": [{"content_id": "1", "arrival": 1}]}},
    ), session.SessionRecord(
        session_id="s-2", workflow="sync-removed", started="2026-12-01T10:00:00Z",
        state=session.SessionState.CLOSED,
        detail={engine.RECORDED_REMOVALS_KEY: {"rows": [{"content_id": "2", "arrival": 2}]}},
    )]
    assert engine.removed_by_swipe(records) == {1: ("1", "s-1")}


# Nothing is unlinked


#: The modules of this card, and the function the deletion pass gained for it.
_CARD = (engine, apply_cli)


def test_no_code_path_of_the_card_unlinks():
    import inspect

    sources = [inspect.getsource(module) for module in _CARD]
    sources.append(inspect.getsource(deletion_run.finish_removed))
    sources.append(inspect.getsource(deletion_run.assert_files_answerable))
    sources.append(inspect.getsource(store.settle_pass))
    from cratekit.sync import removed

    sources.append(inspect.getsource(removed.commit_removal))
    sources.append(inspect.getsource(deletion_run._moved_to_trash))
    for source in sources:
        for node in ast.walk(ast.parse(source)):
            if isinstance(node, ast.Attribute):
                assert node.attr not in {"unlink", "rmtree", "remove_file"}, node.attr
                if isinstance(node.value, ast.Name) and node.value.id == "os":
                    assert node.attr not in {"remove", "unlink", "rmdir"}, node.attr


def test_a_whole_pass_unlinks_no_music_file(tree, db, on, tmp_path, offline, monkeypatch):
    """Planted: every unlink, remove and tree removal raises when it reaches the Music folder."""
    cfg = on
    _ready(tree, db, tmp_path, cfg)
    music = (Path(cfg.library.root) / "Music").resolve()
    reached: list[str] = []

    def guarded(real):
        def call(path, *args, **kwargs):
            if Path(path).resolve().is_relative_to(music):
                reached.append(str(path))
                raise AssertionError(f"unlinked {path}")
            return real(path, *args, **kwargs)
        return call

    monkeypatch.setattr(os, "unlink", guarded(os.unlink))
    monkeypatch.setattr(os, "remove", guarded(os.remove))
    monkeypatch.setattr(shutil, "rmtree", guarded(shutil.rmtree))
    code, out = _answer(_gated())
    assert code == int(ExitCode.OK), out
    assert reached == [] and len(_trashed(tmp_path, cfg, "1")) == 1


def test_an_answer_of_abort_writes_nothing(tree, db, on, tmp_path, offline):
    cfg = on
    _ready(tree, db, tmp_path, cfg)
    refused = _gated()
    before = _database(cfg)
    code, out = _answer(refused, "abort")
    assert code == int(ExitCode.OK) and out["outcome"] == "no_op", out
    _untouched(cfg, before)


def test_the_engine_with_nothing_to_remove_or_finish_writes_nothing(tree, db, on, tmp_path, offline):
    cfg = on
    tree.playlist(DEEP, "Med", "2")
    _kept_by(db, "Warmup", "2")
    _closed(db)
    _record(tmp_path, cfg, ("2", "dislike"))
    before = _database(cfg)
    digest = drive(VERB)[1]["data"]["digest"]
    done = _engine(cfg, digest)
    assert done == engine.Applied()
    _untouched(cfg, before)


def test_a_stale_acknowledgment_leaves_no_rehearsal_behind(tree, db, on, tmp_path, offline):
    cfg = on
    _ready(tree, db, tmp_path, cfg)
    session.ack_path(cfg).unlink()
    drive(VERB)
    area = rehearsal.volume_root(cfg)
    assert not area.exists() or not any(area.iterdir())


def test_a_dislike_of_a_row_already_gone_reads_no_effect_beside_an_applied_one(
    tree, db, on, tmp_path, offline
):
    cfg = on
    _ready(tree, db, tmp_path, cfg, ("9", "dislike"))
    code, out = _answer(_gated())
    assert code == int(ExitCode.OK), out
    states = _states(cfg)
    assert states["9"] == (str(answers.State.NO_EFFECT), plan.ALREADY_REMOVED)
    assert states["1"][0] == str(answers.State.APPLIED)
    with store.open_store(cfg) as held:
        assert [one.content_id for one in store.off_account(held)] == ["1"]


def test_a_file_the_deletion_pass_cannot_prove_stays_and_is_reported(tree, db, on, tmp_path, offline):
    cfg = on
    _ready(tree, db, tmp_path, cfg)
    with closing(sqlite3.connect(cfg.library.db_path)) as conn:
        conn.execute("UPDATE djmdContent SET FileSize = NULL WHERE ID = '1'")
        conn.commit()
    code, out = _answer(_gated())
    assert code == int(ExitCode.OK), out
    assert "1" not in _rows(cfg) and _file(cfg, "1").exists()
    (stayed,) = [w for w in out["warnings"] if w["code"] == apply_cli.STAYED]
    assert "size" in stayed["message"] and "does not offer it" in stayed["message"]
    assert [one.payload["content_id"] for one in stores.list_tombstones(cfg)] == ["1"]


def test_the_files_finished_are_only_the_rows_it_was_named(tree, db, on, tmp_path, offline):
    """A removal the deletion pass holds open from before is left to delete review."""
    cfg = on
    _ready(tree, db, tmp_path, cfg)
    handle = rb_writer.open_db(Path(cfg.library.db_path), unlock=False, cfg=cfg)
    try:
        mark = deletion_run.plan(cfg, handle, actor="cli").watermark.sequence
    finally:
        rb_writer.close_db(handle)
    with closing(sqlite3.connect(cfg.library.db_path)) as conn:
        conn.execute(
            "UPDATE djmdContent SET rb_local_deleted = 1, rb_local_usn = ? WHERE ID = '3'", (mark + 50,)
        )
        conn.commit()
    handle = rb_writer.open_db(Path(cfg.library.db_path), unlock=False, cfg=cfg)
    try:
        held_open = {one.row.content_id for one in deletion_run.plan(cfg, handle, actor="cli").candidates}
    finally:
        rb_writer.close_db(handle)
    assert held_open == {"3"}
    code, out = _answer(_gated())
    assert code == int(ExitCode.OK), out
    assert _file(cfg, "3").exists() and not _file(cfg, "1").exists()
    assert [one.payload["content_id"] for one in stores.list_tombstones(cfg)] == ["1"]


def test_the_removals_key_is_spelled_as_the_guarded_writer_writes_it():
    assert engine.RECORDED_REMOVALS_KEY == rb_writer.RECORDED_REMOVALS_KEY


def test_the_gone_category_is_spelled_as_the_deletion_pass_spells_it():
    from cratekit.deletion.candidates import Category

    assert apply_cli.GONE == str(Category.GONE)


def test_a_path_the_deletion_pass_cannot_resolve_refuses_before_the_gate_with_nothing_removed(
    tree, db, on, tmp_path, offline
):
    cfg = on
    _ready(tree, db, tmp_path, cfg)
    with closing(sqlite3.connect(cfg.library.db_path)) as conn:
        conn.execute("UPDATE djmdContent SET FolderPath = 'C:/Music/other.flac' WHERE ID = '4'")
        conn.commit()
    before = _database(cfg)
    code, out = drive(VERB)
    assert code not in (int(ExitCode.OK), int(ExitCode.DECISION_REQUIRED)), out
    assert out["cause"]["reason"] == "deletion-reference-set-incomplete", out
    _untouched(cfg, before)


def test_a_refusal_after_the_removal_names_the_removal(tree, db, on, tmp_path, offline, monkeypatch):
    from cratekit.core.cause import refuse

    cfg = on
    _ready(tree, db, tmp_path, cfg)

    def refused(*_args, **_kwargs):
        raise refuse("trash-unavailable", "the Trash went away", origin=("test",), detail={})

    monkeypatch.setattr(deletion_run, "finish_removed", refused)
    code, out = _answer(_gated())
    assert out["cause"]["reason"] == "trash-unavailable", out
    assert "left the collection" in out["cause"]["message"] and out["cause"]["detail"]["session_id"]


def test_a_stopped_run_finishes_after_another_phone_disliked_the_row(
    tree, db, on, tmp_path, offline, monkeypatch
):
    cfg = on
    _ready(tree, db, tmp_path, cfg)
    real = deletion_run.finish_removed

    def stopped(*_args, **_kwargs):
        raise RuntimeError("stopped part way")

    monkeypatch.setattr(deletion_run, "finish_removed", stopped)
    _answer(_gated())
    monkeypatch.setattr(deletion_run, "finish_removed", real)
    later = tmp_path / "later.json"
    later.write_text(json.dumps({"version": answers.BATCH_VERSION, "answers": [{
        "phone": "phone-b", "id": "b0", "content_id": "1", "artist": "", "title": "track 1",
        "location": str(_file(cfg, "1")), "kind": "dislike", "phone_time": "2026-12-01T11:00:00Z",
    }]}), encoding="utf-8")
    assert drive(["swipe", "record", str(later)])[0] == int(ExitCode.OK)
    refused = _gated()
    assert refused["cause"]["detail"]["shown"]["to finish"]
    code, out = _answer(refused)
    assert code == int(ExitCode.OK), out
    assert not _file(cfg, "1").exists() and len(_trashed(tmp_path, cfg, "1")) == 1
    with store.open_store(cfg) as held:
        states = {one.answer.phone: (str(one.state), one.reason) for one in store.history(held)
                  if one.answer.content_id == "1"}
        assert [one.content_id for one in store.off_account(held)] == ["1"]
    assert states["phone-a"][0] == str(answers.State.APPLIED)
    assert states["phone-b"] == (str(answers.State.NO_EFFECT), plan.ALREADY_REMOVED)


def test_the_write_handle_replans_over_the_answers_read_again(tree, db, on, tmp_path, offline, monkeypatch):
    """An undo recorded after the rehearsal moves the plan, and nothing is written."""
    cfg = on
    _ready(tree, db, tmp_path, cfg)
    refused = _gated()
    real = engine.rehearse

    def then_undone(*args, **kwargs):
        facts = real(*args, **kwargs)
        undo = tmp_path / "undo.json"
        undo.write_text(json.dumps({"version": answers.BATCH_VERSION, "answers": [{
            "phone": "phone-a", "id": "u0", "content_id": "1", "artist": "", "title": "track 1",
            "location": str(_file(cfg, "1")), "kind": "undo", "phone_time": "2026-12-01T10:30:00Z",
        }]}), encoding="utf-8")
        assert drive(["swipe", "record", str(undo)])[0] == int(ExitCode.OK)
        return facts

    monkeypatch.setattr(engine, "rehearse", then_undone)
    before = _database(cfg)
    code, out = _answer(refused)
    assert out["cause"]["reason"] == "decision-stale", out
    assert _database(cfg) == before and _file(cfg, "1").exists()


def _undo(tmp_path, cfg, name: str = "undo.json") -> None:
    """Phone a takes back its dislike of row 1, through the verb a phone's sync uses."""
    path = tmp_path / name
    path.write_text(json.dumps({"version": answers.BATCH_VERSION, "answers": [{
        "phone": "phone-a", "id": "u0", "content_id": "1", "artist": "", "title": "track 1",
        "location": str(_file(cfg, "1")), "kind": "undo", "phone_time": "2026-12-01T10:30:00Z",
    }]}), encoding="utf-8")
    assert drive(["swipe", "record", str(path)])[0] == int(ExitCode.OK)


def test_an_undo_that_lands_while_the_pass_runs_is_said_with_the_session(
    tree, db, on, tmp_path, offline, monkeypatch
):
    cfg = on
    _ready(tree, db, tmp_path, cfg)
    real = deletion_run.finish_removed

    def then_undone(*args, **kwargs):
        finished = real(*args, **kwargs)
        _undo(tmp_path, cfg)
        return finished

    monkeypatch.setattr(deletion_run, "finish_removed", then_undone)
    code, out = _answer(_gated())
    assert code == int(ExitCode.OK), out
    (undone,) = [w for w in out["warnings"] if w["code"] == apply_cli.UNDONE]
    (removal,) = [r for r in session.records(cfg) if r.workflow == engine.WORKFLOW]
    assert removal.session_id in undone["message"]
    with store.open_store(cfg) as held:
        dislikes = {one.answer.content_id: one.state for one in store.history(held)
                    if one.answer.kind is answers.Kind.DISLIKE}
        assert store.off_account(held) == ()
    assert dislikes == {"1": answers.State.NO_EFFECT, "2": answers.State.KEPT}


def test_a_stopped_pass_whose_dislike_was_undone_is_said_on_every_run(
    tree, db, on, tmp_path, offline, monkeypatch
):
    cfg = on
    _ready(tree, db, tmp_path, cfg)
    real = deletion_run.finish_removed

    def stopped(*_args, **_kwargs):
        raise RuntimeError("stopped part way")

    monkeypatch.setattr(deletion_run, "finish_removed", stopped)
    _answer(_gated())
    monkeypatch.setattr(deletion_run, "finish_removed", real)
    _undo(tmp_path, cfg)
    (removal,) = [r for r in session.records(cfg) if r.workflow == engine.WORKFLOW]
    for _ in range(2):
        code, out = drive(VERB)
        (undone,) = [w for w in out["warnings"] if w["code"] == apply_cli.UNDONE]
        assert removal.session_id in undone["message"]
    assert "1" not in _rows(cfg) and _file(cfg, "1").exists()


def _pink(cfg, row: str) -> None:
    """Colour one row Pink, as rekordbox names the colour ``sync favorites`` reads."""
    with closing(sqlite3.connect(cfg.library.db_path)) as conn:
        if not conn.execute("SELECT 1 FROM djmdColor WHERE Commnt = 'Pink'").fetchone():
            conn.execute(
                "INSERT INTO djmdColor (ID, ColorCode, SortKey, Commnt, rb_local_deleted) "
                "VALUES ('91', 1, 1, 'Pink', 0)"
            )
        pink = conn.execute("SELECT ID FROM djmdColor WHERE Commnt = 'Pink'").fetchone()[0]
        conn.execute("UPDATE djmdContent SET ColorID = ? WHERE ID = ?", (pink, row))
        conn.commit()


def test_a_favourite_removed_is_recorded_as_one_so_its_heart_comes_off(tree, db, on, tmp_path, offline):
    """U1002. A removed row that was Pink, or in All Favorites, is recorded a favourite; one
    that was neither is not."""
    cfg = on
    tree.playlist(DEEP, "Med", "1", "2", "3")
    tree.source("2")
    _closed(db)
    _sized(cfg)
    _pink(cfg, "1")
    _record(tmp_path, cfg, ("1", "dislike"), ("2", "dislike"), ("3", "dislike"))
    code, out = _answer(_gated())
    assert code == int(ExitCode.OK), out
    with store.open_store(cfg) as held:
        recorded = {one.content_id: one.favourite for one in store.off_account(held)}
    assert recorded == {"1": True, "2": True, "3": False}


def test_a_favourite_the_library_keeps_under_the_same_name_keeps_the_heart(
    tree, db, on, tmp_path, offline
):
    """U1002. Row 4 stays Pink under row 1's artist and title, so it may be the same recording:
    row 1 is recorded as no favourite and its heart stays on the account."""
    cfg = on
    tree.playlist(DEEP, "Med", "1", "3")
    db.get_content(ID="4").Title = "track 1"
    db.session.commit()
    _closed(db)
    _sized(cfg)
    for row in ("1", "3", "4"):
        _pink(cfg, row)
    _record(tmp_path, cfg, ("1", "dislike"), ("3", "dislike"))
    code, out = _answer(_gated())
    assert code == int(ExitCode.OK), out
    with store.open_store(cfg) as held:
        recorded = {one.content_id: one.favourite for one in store.off_account(held)}
    assert recorded == {"1": False, "3": True}


def test_a_favourite_a_stopped_pass_removed_is_recorded_as_one_when_it_is_finished(
    tree, db, on, tmp_path, offline, monkeypatch
):
    """U1002. The row is gone when the next pass finishes it, so the removal's record says it."""
    cfg = on
    tree.playlist(DEEP, "Med", "1")
    _closed(db)
    _sized(cfg)
    _pink(cfg, "1")
    _record(tmp_path, cfg, ("1", "dislike"))
    real = deletion_run.finish_removed

    def stopped(*_args, **_kwargs):
        raise RuntimeError("stopped part way")

    monkeypatch.setattr(deletion_run, "finish_removed", stopped)
    code, out = _answer(_gated())
    assert code != int(ExitCode.OK), out
    monkeypatch.setattr(deletion_run, "finish_removed", real)
    code, out = _answer(_gated())
    assert code == int(ExitCode.OK), out
    with store.open_store(cfg) as held:
        (off,) = store.off_account(held)
    assert (off.content_id, off.favourite) == ("1", True)


def test_the_favourites_leaving_are_in_the_apply_digest():
    """U1002. A favourite read differently on the rehearsal copy and the live handle refuses."""
    plain = engine.identity(engine.ApplyPlan())
    marked = engine.identity(engine.ApplyPlan(leaving_favourites=frozenset({"1"})))
    assert plain != marked and marked["leaving_favourites"] == ["1"]


def test_a_twin_swiped_up_in_the_same_pass_keeps_the_heart(tree, db, on, tmp_path, offline):
    """U1002. Row 4 is made a favourite by this very pass under row 1's name, so row 1's heart stays."""
    cfg = on
    tree.playlist(DEEP, "Med", "1", "4")
    tree.source("3")
    db.get_content(ID="4").Title = "track 1"
    db.session.commit()
    _closed(db)
    _sized(cfg)
    _pink(cfg, "1")
    path = Path(_batch(tmp_path, cfg, ("1", "dislike"), ("4", "favorite")))
    batch = json.loads(path.read_text(encoding="utf-8"))
    batch["answers"][1]["title"] = "track 1"
    path.write_text(json.dumps(batch), encoding="utf-8")
    code, out = drive(["swipe", "record", str(path)])
    assert code == int(ExitCode.OK), out
    code, out = _answer(_gated())
    assert code == int(ExitCode.OK), out
    with store.open_store(cfg) as held:
        recorded = {one.content_id: one.favourite for one in store.off_account(held)}
    assert recorded == {"1": False}


def test_a_disliked_vox_track_leaves_with_its_link_and_the_value_row_is_untouched(
    tree, db, on, tmp_path, offline
):
    """U1051: rehearsed on a copy to the same digest, then the link deleted outright as A252 measured."""
    cfg = on
    _ready(tree, db, tmp_path, cfg)
    with closing(sqlite3.connect(cfg.library.db_path)) as conn, conn:
        conn.execute(
            "INSERT INTO djmdMyTag (ID, Seq, Name, Attribute, ParentID, rb_local_deleted) "
            "VALUES ('u1051-vox', 1, 'vox', 0, 'root', 0)"
        )
        conn.execute(
            "INSERT INTO djmdSongMyTag (ID, MyTagID, ContentID, TrackNo, rb_local_deleted) "
            "VALUES ('l-vox', 'u1051-vox', '1', 0, 0)"
        )
    with closing(sqlite3.connect(cfg.library.db_path)) as conn:
        values = conn.execute("SELECT * FROM djmdMyTag ORDER BY ID").fetchall()
    refused = _gated()
    shown = refused["cause"]["detail"]["shown"]
    assert shown["offered"] == [f" - track 1: {_file(cfg, '1')}"], shown
    assert shown["rehearsal"]["rehearsed"] is True and shown["rehearsal"]["integrity"] == "ok"
    code, out = _answer(refused)
    assert code == int(ExitCode.OK), out
    assert "1" not in _rows(cfg)
    with closing(sqlite3.connect(cfg.library.db_path)) as conn:
        assert conn.execute("SELECT COUNT(*) FROM djmdSongMyTag WHERE ContentID = '1'").fetchone() == (0,)
        assert conn.execute("SELECT * FROM djmdMyTag ORDER BY ID").fetchall() == values
    assert _states(cfg)["1"] == (str(answers.State.APPLIED), "")


def test_a_rehearsal_off_the_pin_probes_on_its_area_and_records_nothing_live(
    tree, db, on, tmp_path, offline, monkeypatch
):
    """U1099: the rehearsal's open reads and writes the area's copy of the version record."""
    cfg = on
    _ready(tree, db, tmp_path, cfg)
    rb_versions.save_record(rb_versions.Record(baseline=live_baseline(cfg)))
    live = rb_versions.record_path().read_bytes()
    monkeypatch.setattr(rb_writer, "read_installed_app_version", lambda **_: UPDATED)
    shown = _gated()["cause"]["detail"]["shown"]
    assert shown["rehearsal"]["rehearsed"] is True and shown["rehearsal"]["integrity"] == "ok"
    assert rb_versions.record_path().read_bytes() == live, "the area's probe wrote the live record"
