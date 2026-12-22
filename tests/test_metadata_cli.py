"""U25: ``metadata.mytags-vocals`` writes My Tags, never a content column."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
from pyrekordbox.db6 import tables
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from cratekit.cli import gates
from cratekit.cli.output import digest_of
from cratekit.core import config, locations, rb_writer, session, tags
from cratekit.core.cause import CratekitError
from cratekit.core.exit_codes import ExitCode
from cratekit.intake import rehearsal_rule
from cratekit.vocals import mytags
from cratekit.write import metadata_cli
from tests._containers import synth_container
from tests.adopt_fixtures import BASELINE_CONTENT_IDS
from tests.cli_drive import drive
from tests.test_config import valid_data
from tests.test_rb_writer_db import RECORDED_APP_VERSION, _build_disposable_database, _row


def _exited(result: tuple[int, dict], expected: ExitCode = ExitCode.OK) -> dict:
    """The envelope of a drive that exited ``expected``, OK unless told otherwise."""
    code, envelope = result
    assert code == int(expected), envelope
    return envelope


APPLY = ["metadata", "mytags-vocals", "--apply"]
GATE = metadata_cli.CONFIRM_GATE


def decide(run_id: str, answer: str = "apply") -> None:
    """Answer the confirm gate of run ``run_id`` as a separate recorded act (U1030)."""
    code, envelope = drive(["run", "decide", run_id, GATE, answer, "--actor", "a-person"])
    assert code == int(ExitCode.OK), envelope


def gated() -> dict:
    """The refusal ``--apply`` stops with at the confirm gate, which writes nothing."""
    code, refused = drive(APPLY)
    assert code == int(ExitCode.DECISION_REQUIRED), refused
    detail = refused["cause"]["detail"]
    assert detail["gate"] == GATE and detail["explicit"] is True, detail
    return refused


def through_gate(answer: str = "apply") -> tuple[int, dict]:
    """``--apply`` to its gate, the gate answered, then the run continued: both acts."""
    refused = gated()
    decide(refused["run_id"], answer)
    return drive(["--run", refused["run_id"], *APPLY])


def _voiced_row(db_path: Path, audio: Path) -> None:
    """Content row 3, recording ``audio``, added to the database at ``db_path``."""
    engine = create_engine(f"sqlite:///{db_path}")
    with Session(engine) as db_session:
        db_session.add(
            _row(
                tables.DjmdContent,
                ID="3",
                Title="voiced.flac",
                rb_local_deleted=0,
                FolderPath=locations.location_url(audio),
            )
        )
        db_session.commit()
    engine.dispose()


@pytest.fixture
def silence(tmp_path_factory) -> Path:
    return synth_container(tmp_path_factory.mktemp("silence"), ".flac")


def _proven_by_its_own_net(monkeypatch) -> None:
    """The verb read as proven over its own write code, wider than the landing's net the
    suite's stand in is taken over: the hand answers' two modules are in it (U1180)."""
    stands_in = rehearsal_rule.last_proven

    def proven(verb: str):
        kept = stands_in(verb)
        if kept is None or verb != mytags.VERB.name:
            return kept
        return {**kept, "fingerprint": rehearsal_rule.fingerprint(mytags.VERB.sources)}

    monkeypatch.setattr(rehearsal_rule, "last_proven", proven)


@pytest.fixture
def ready(tmp_path, monkeypatch, silence, request):
    """A machine that can plan and, with --apply, write My Tags on a copy."""
    if request.node.get_closest_marker("rehearsal_unproven") is None:
        _proven_by_its_own_net(monkeypatch)
    from pyrekordbox.db6 import database as binding

    from cratekit.core import preflight

    library = tmp_path / "library"
    music = library / "Music"
    music.mkdir(parents=True)
    db_path = library / "db" / "master.db"
    monkeypatch.setenv(config.ENV_LIBRARY_ROOT, str(library))
    cfg = config.from_dict(
        valid_data(
            library,
            profile={"name": "full"},
            rekordbox={"pinned_app_version": RECORDED_APP_VERSION, "validated_on": "2026-08-01"},
        )
    )
    config.save(cfg)
    config.reset_cache()
    monkeypatch.setattr(
        preflight, "default_identity_provider", lambda: (lambda _path: cfg.library.volume_id)
    )
    monkeypatch.setattr(preflight, "local_mount_points", lambda: ())
    monkeypatch.setattr(rb_writer, "rekordbox_running", lambda: False)
    monkeypatch.setattr(rb_writer, "rekordbox_agent_running", lambda: False)
    monkeypatch.setattr(binding, "get_rekordbox_pid", lambda *args, **kwargs: 0)
    monkeypatch.setattr(
        rb_writer, "read_rekordbox_settings", lambda *args, **kwargs: {rb_writer.LIBRARY_SYNC_SETTING: 0}
    )
    monkeypatch.setattr(rb_writer, "read_installed_app_version", lambda **_: RECORDED_APP_VERSION)
    real_integrity_ok = rb_writer.integrity_ok
    monkeypatch.setattr(
        rb_writer,
        "integrity_ok",
        lambda target, **kwargs: real_integrity_ok(target, unlock=False),
    )
    session.record_acknowledgment(cfg, terminal=lambda: True)

    _build_disposable_database(db_path, with_tag_category=True)
    audio = music / "voiced.flac"
    shutil.copy2(silence, audio)
    assert tags.write_tags(audio, {"voxlevel": 80, "voxgender": "M", "voxgenderconf": 90})
    _voiced_row(db_path, audio)
    return cfg, audio, db_path


def test_vocal_tag_values_are_empty_below_the_cut():
    assert metadata_cli.vocal_tag_values(None, "M", 12.0) == []
    assert metadata_cli.vocal_tag_values(11, "M", 12.0) == []
    assert metadata_cli.vocal_tag_values(12, None, 12.0) == ["vox"]
    assert metadata_cli.vocal_tag_values(12, "M", 12.0) == ["vox", "male vox"]
    assert metadata_cli.vocal_tag_values(90, "F", 12.0) == ["vox", "female vox"]
    assert metadata_cli.vocal_tag_values(90, "U", 12.0) == ["vox"]


def _vocal_calibration(cfg, text: str) -> Path:
    path = config.state_path(metadata_cli.STATE_KEY_VOCAL_CALIBRATION, cfg)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def test_an_absent_vocal_calibration_is_the_default_cut(tmp_path):
    cfg = config.from_dict(valid_data(tmp_path / "library"))
    assert not config.state_path(metadata_cli.STATE_KEY_VOCAL_CALIBRATION, cfg).exists()
    assert metadata_cli.vocal_cut(cfg) == 12.0


def test_a_present_vocal_calibration_is_its_own_threshold(tmp_path):
    cfg = config.from_dict(valid_data(tmp_path / "library"))
    _vocal_calibration(cfg, '{"threshold": 37.5, "method": "otsu"}')
    assert metadata_cli.vocal_cut(cfg) == 37.5


@pytest.mark.parametrize(
    "text",
    [
        pytest.param('{"threshold": 37.', id="truncated"),
        pytest.param("", id="empty"),
        pytest.param('["threshold", 37.5]', id="list"),
        pytest.param('{"method": "otsu"}', id="no-key"),
        pytest.param('{"threshold": "high"}', id="text"),
        pytest.param('{"threshold": null}', id="null"),
        pytest.param('{"threshold": NaN}', id="nan"),
        pytest.param('{"threshold": Infinity}', id="infinity"),
        pytest.param('{"threshold": 1' + "0" * 400 + "}", id="overflow"),
        pytest.param('{"threshold": true}', id="boolean"),
    ],
)
def test_an_unreadable_vocal_calibration_refuses_rather_than_defaulting(tmp_path, text):
    """R-342: a corrupt calibration is not an absent one, so it is never the default cut."""
    cfg = config.from_dict(valid_data(tmp_path / "library"))
    path = _vocal_calibration(cfg, text)
    with pytest.raises(CratekitError) as caught:
        metadata_cli.vocal_cut(cfg)
    assert caught.value.cause.reason == "vocal-calibration-unreadable"
    assert caught.value.cause.detail["calibration"] == str(path)


def test_a_vocal_calibration_this_account_cannot_read_refuses(tmp_path, monkeypatch):
    cfg = config.from_dict(valid_data(tmp_path / "library"))
    path = _vocal_calibration(cfg, '{"threshold": 37.5}')
    # Raised, not chmod, since an account bypassing permissions would read the file.
    real_read_text = Path.read_text

    def denied(self, *args, **kwargs):
        if self == path:
            raise PermissionError(13, "Permission denied", str(self))
        return real_read_text(self, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", denied)
    with pytest.raises(CratekitError) as caught:
        metadata_cli.vocal_cut(cfg)
    # The site's own slug, or the access slug ``cause.classified`` corrects it to; either
    # way a refusal and never the default cut.
    assert caught.value.declared_cause.reason == "vocal-calibration-unreadable"
    assert caught.value.declared_cause.detail["kind"] == "PermissionError"
    assert caught.value.cause.reason == "path-permission-denied"


def test_a_corrupt_vocal_calibration_refuses_through_the_verb_and_writes_nothing(ready):
    cfg, _audio, db_path = ready
    _vocal_calibration(cfg, '{"threshold": 37.')
    envelope = _exited(drive(APPLY), ExitCode.PRECONDITION)
    assert envelope["cause"]["reason"] == "vocal-calibration-unreadable"

    db = rb_writer.open_db(db_path, unlock=False, cfg=cfg)
    try:
        assert metadata_cli.VALUE_VOX not in [tag.Name for tag in db.get_my_tag()]
    finally:
        rb_writer.close_db(db)


def test_the_plan_names_existing_rows_and_writes_nothing(ready):
    cfg, _audio, db_path = ready
    envelope = _exited(drive(["metadata", "mytags-vocals"]))
    items = envelope["data"]["items"]
    assert [row["content_id"] for row in items] == ["3"]
    assert items[0]["values"] == [metadata_cli.VALUE_VOX, metadata_cli.VALUE_MALE]
    assert envelope["data"]["totals"]["written"] == 0
    assert envelope["data"]["chunk"] is None

    db = rb_writer.open_db(db_path, unlock=False, cfg=cfg)
    try:
        names = [tag.Name for tag in db.get_my_tag()]
        assert metadata_cli.VALUE_VOX not in names
        content = next(c for c in db.get_content() if str(c.ID) == "3")
        assert getattr(content, "GenreID", None) in (None, "")
    finally:
        rb_writer.close_db(db)


def test_apply_writes_my_tags_and_does_not_write_a_content_column(ready):
    cfg, _audio, db_path = ready
    before = rb_writer.open_db(db_path, unlock=False, cfg=cfg)
    try:
        row = next(c for c in before.get_content() if str(c.ID) == "3")
        title = row.Title
        genre = getattr(row, "GenreID", None)
        rating = getattr(row, "Rating", None)
        color = getattr(row, "ColorID", None)
    finally:
        rb_writer.close_db(before)

    envelope = _exited(through_gate())
    assert envelope["data"]["totals"]["written"] >= 1
    assert envelope["data"]["totals"]["written"] == 2, envelope["data"]["totals"]

    after = rb_writer.open_db(db_path, unlock=False, cfg=cfg)
    try:
        row = next(c for c in after.get_content() if str(c.ID) == "3")
        assert row.Title == title
        assert getattr(row, "GenreID", None) == genre
        assert getattr(row, "Rating", None) == rating
        assert getattr(row, "ColorID", None) == color
        vox = next(tag for tag in after.get_my_tag() if tag.Name == metadata_cli.VALUE_VOX)
        male = next(tag for tag in after.get_my_tag() if tag.Name == metadata_cli.VALUE_MALE)
        assert str(vox.ParentID) != "0"
        assert after.get_my_tag_songs(MyTagID=str(vox.ID), ContentID="3").first() is not None
        assert after.get_my_tag_songs(MyTagID=str(male.ID), ContentID="3").first() is not None
        for baseline in BASELINE_CONTENT_IDS:
            assert after.get_my_tag_songs(MyTagID=str(vox.ID), ContentID=baseline).first() is None
    finally:
        rb_writer.close_db(after)


def test_a_second_apply_is_idempotent(ready):
    through_gate()
    envelope = _exited(through_gate())
    assert envelope["data"]["totals"]["written"] == 0
    assert envelope["data"]["totals"]["already"] == 2


def test_a_library_with_no_tag_category_refuses_through_the_verb(ready, monkeypatch):
    """First caller of ensure_my_tag_value: the writer's refusal must reach the person."""
    cfg, _audio, db_path = ready
    db_path.unlink()
    _build_disposable_database(db_path, with_tag_category=False)
    _voiced_row(db_path, Path(cfg.library.root) / "Music" / "voiced.flac")
    code, envelope = through_gate()
    assert code != int(ExitCode.OK), envelope
    assert envelope["cause"]["reason"] == "mytag-category-template-missing"


def test_an_apply_is_listed_by_restore_list_as_a_restorable_session(ready):
    """The cost R-375 names, reproduced through both verbs a person would type."""
    cfg, _audio, _db_path = ready
    _exited(through_gate())

    listing = _exited(drive(["restore", "list"]))
    rows = listing["data"]["items"]
    assert len(rows) == 1, rows
    only = rows[0]
    assert only["workflow"] == metadata_cli.WORKFLOW
    assert only["restorable"] is True, only
    assert only["change"] == [{"tree": metadata_cli.CHANGE_KEY, "created": 2, "updated": 0}]

    record = session.read_record(only["session_id"], cfg)
    assert record.state is session.SessionState.CLOSED
    assert record.committed_sources() == (metadata_cli.CHANGE_KEY,)
    assert rb_writer.default_protected_snapshot_paths(cfg) == set()


def test_the_change_key_is_not_the_display_name_a_person_can_rename():
    assert metadata_cli.CHANGE_KEY != metadata_cli.CATEGORY


def test_a_plan_only_run_leaves_no_record(ready):
    cfg, _audio, _db_path = ready
    _exited(drive(["metadata", "mytags-vocals"]))
    assert session.records(cfg) == ()


def test_an_apply_that_refuses_mid_write_is_abandoned_and_claims_no_commit(ready, monkeypatch):
    cfg, _audio, _db_path = ready

    def refuse_the_commit(*args, **kwargs):
        raise RuntimeError("the commit never landed")

    monkeypatch.setattr(metadata_cli.rb_writer, "commit_guarded", refuse_the_commit)
    code, envelope = through_gate()
    assert code != int(ExitCode.OK), envelope

    recorded = session.records(cfg)
    assert len(recorded) == 1
    assert recorded[0].state is session.SessionState.ABANDONED
    assert recorded[0].snapshot_path
    assert recorded[0].committed_sources() == ()


def test_the_capture_is_protected_while_the_apply_is_in_flight(ready, monkeypatch):
    cfg, _audio, _db_path = ready
    seen: dict[str, object] = {}
    real_commit = rb_writer.commit_guarded

    def commit_and_look(handle, *args, **kwargs):
        seen["protected"] = rb_writer.default_protected_snapshot_paths(cfg)
        return real_commit(handle, *args, **kwargs)

    monkeypatch.setattr(metadata_cli.rb_writer, "commit_guarded", commit_and_look)
    _exited(through_gate())

    (record,) = session.records(cfg)
    assert seen["protected"] == {Path(record.snapshot_path).resolve()}


def test_a_second_apply_writes_nothing_and_claims_no_commit(ready):
    """A restore reads a committed source as work it would discard. A no-op is not work."""
    cfg, _audio, _db_path = ready
    through_gate()
    envelope = _exited(through_gate())
    assert envelope["data"]["totals"]["written"] == 0

    first, noop = sorted(session.records(cfg), key=lambda entry: entry.started)
    assert first.committed_sources() == (metadata_cli.CHANGE_KEY,)
    assert noop.committed_sources() == ()
    assert noop.change.trees == ()
    assert noop.state is session.SessionState.CLOSED


def test_an_apply_whose_commit_lands_and_then_raises_is_recorded_as_committed(ready, monkeypatch):
    """The binding commits and THEN saves a playlist file, so a raise can follow durable rows."""
    from pyrekordbox.db6 import database as binding

    cfg, _audio, _db_path = ready
    real_commit = binding.Rekordbox6Database.commit

    def lands_then_fails(self, *args, **kwargs):
        real_commit(self, *args, **kwargs)
        raise OSError("the playlist file could not be saved")

    monkeypatch.setattr(binding.Rekordbox6Database, "commit", lands_then_fails)
    code, envelope = through_gate()
    assert code != int(ExitCode.OK), envelope

    (record,) = session.records(cfg)
    assert record.state is session.SessionState.ABANDONED
    assert record.committed_sources() == (metadata_cli.CHANGE_KEY,)
    assert record.change.trees == (
        session.TreeChange(tree=metadata_cli.CHANGE_KEY, created=2, updated=0),
    )


# U1030: --apply stops at a confirm gate bound to the plan's digest.


def _carried(cfg, db_path: Path) -> set[str]:
    """The vocal My Tag values content row 3 carries."""
    db = rb_writer.open_db(db_path, unlock=False, cfg=cfg)
    try:
        return {
            tag.Name
            for tag in db.get_my_tag()
            if tag.Name in metadata_cli.VALUES
            and db.get_my_tag_songs(MyTagID=str(tag.ID), ContentID="3").first() is not None
        }
    finally:
        rb_writer.close_db(db)


def test_apply_stops_at_the_gate_showing_the_digest_and_counts_and_writes_nothing(ready):
    cfg, _audio, db_path = ready
    planned = _exited(drive(["metadata", "mytags-vocals"]))
    refused = gated()
    shown = refused["cause"]["detail"]["shown"]
    assert shown["digest"] == planned["data"]["digest"]
    assert shown["count"] == 1 and shown["rows"] == 1 and shown["decided"] == 0
    assert shown["values"] == {"vox": 1, "male vox": 1, "female vox": 0}
    assert shown["cut"] == 12.0
    # Rows 1 and 2 of the fixture record files that are not there, counted at the gate.
    assert shown["collection"] == {"active": 3, "unresolved": 2, "unmapped": 0}, shown
    assert _carried(cfg, db_path) == set()
    assert session.records(cfg) == ()


def test_the_gate_takes_no_inline_answer(ready):
    cfg, _audio, db_path = ready
    code, refused = drive(["-d", f"{GATE}=apply", *APPLY])
    assert code == int(ExitCode.DECISION_REQUIRED), refused
    assert _carried(cfg, db_path) == set()


def test_apply_writes_exactly_the_planned_associations(ready):
    cfg, _audio, db_path = ready
    planned = _exited(drive(["metadata", "mytags-vocals"]))["data"]
    applied = _exited(through_gate())["data"]
    assert applied["digest"] == planned["digest"]
    assert _carried(cfg, db_path) == set(planned["items"][0]["values"])
    assert applied["totals"]["written"] == 2


def test_abort_writes_nothing_and_settles_the_run(ready):
    cfg, _audio, db_path = ready
    code, declined = through_gate("abort")
    assert code == int(ExitCode.OK), declined
    assert declined["outcome"] == "no_op" and declined["data"]["totals"]["written"] == 0
    assert _carried(cfg, db_path) == set()
    assert session.records(cfg) == ()


def test_a_plan_changed_after_the_gate_refuses_naming_both_digests(ready):
    cfg, audio, db_path = ready
    refused = gated()
    decide(refused["run_id"])
    approved = refused["cause"]["detail"]["shown"]["digest"]
    # A new vocal reading between the answer and the continue: the plan is female now.
    assert tags.write_tags(audio, {"voxgender": "F"})
    code, stale = drive(["--run", refused["run_id"], *APPLY])
    assert code == int(ExitCode.DECISION_STALE), stale
    assert stale["cause"]["reason"] == "decision-stale"
    detail = stale["cause"]["detail"]
    assert detail["expected"] == approved and detail["actual"] not in ("", approved), detail
    assert _carried(cfg, db_path) == set()
    assert session.records(cfg) == ()


def test_a_plan_that_moves_on_the_write_handle_refuses_before_any_write(ready, monkeypatch):
    """The plan taken again on the write handle is the last word, past the gate's own check."""
    cfg, audio, db_path = ready
    refused = gated()
    decide(refused["run_id"])
    real = metadata_cli._plan_from
    calls: list[int] = []

    def plan_then_move(*args, **kwargs):
        calls.append(1)
        if len(calls) == 2:
            assert tags.write_tags(audio, {"voxgender": "F"})
        return real(*args, **kwargs)

    monkeypatch.setattr(metadata_cli, "_plan_from", plan_then_move)
    code, stale = drive(["--run", refused["run_id"], *APPLY])
    assert len(calls) == 2
    assert stale["cause"]["reason"] == "decision-stale", stale
    detail = stale["cause"]["detail"]
    assert detail["approved"] == refused["cause"]["detail"]["shown"]["digest"]
    assert detail["now"] != detail["approved"] and detail["moved"] == ["3"]
    assert detail["approved"] in stale["cause"]["message"] and detail["now"] in stale["cause"]["message"]
    assert "1 row(s) moved: 3" in stale["cause"]["message"]
    assert _carried(cfg, db_path) == set()
    assert session.records(cfg) == ()


def test_an_empty_plan_exits_ok_without_a_gate(ready):
    cfg, audio, db_path = ready
    assert tags.write_tags(audio, {"voxlevel": 1})
    code, envelope = drive(APPLY)
    assert code == int(ExitCode.OK), envelope
    assert envelope["data"]["items"] == [] and envelope["data"]["totals"]["written"] == 0
    run = gates.load(envelope["run_id"])
    assert run.offers == {} and run.decisions == {} and run.open_gate is None
    assert session.records(cfg) == ()


def test_the_plan_without_apply_is_unchanged_and_asks_nothing(ready):
    cfg, _audio, _db_path = ready
    code, envelope = drive(["metadata", "mytags-vocals"])
    assert code == int(ExitCode.OK), envelope
    items = envelope["data"]["items"]
    expected = digest_of({"kind": metadata_cli.WORKFLOW, "cut": 12.0, "items": items})
    assert envelope["data"]["digest"] == expected


def test_the_gate_is_declared_explicit_beside_the_cloud_sync_gate():
    from cratekit.cli import registry

    names = [spec.name for spec in registry.entry("metadata.mytags-vocals").gates]
    assert names == [metadata_cli.CONFIRM_GATE, "write.cloudsync.unreadable"]
    confirm = registry.entry("metadata.mytags-vocals").gates[0]
    assert confirm.explicit and confirm.options == ("apply", "abort")
    assert confirm.digest_source == "plan"


def test_the_cloud_sync_gate_still_fires_where_it_did(ready, monkeypatch):
    """An unreadable cloud sync state stops ``--apply`` at its own gate when the library
    is opened to write, before the plan and so before the confirm gate, as before U1030."""
    cfg, _audio, db_path = ready

    def unreadable(*args, **kwargs):
        raise OSError("the settings file could not be read")

    monkeypatch.setattr(rb_writer, "read_rekordbox_settings", unreadable)
    code, stopped = drive(APPLY)
    assert code == int(ExitCode.DECISION_REQUIRED), stopped
    assert stopped["cause"]["reason"] == "cloud-sync-unreadable", stopped
    assert stopped["outcome"] == "blocked" and stopped["resumable"] is True
    assert _carried(cfg, db_path) == set()
    # The plan alone reads, so no cloud sync question is asked of it.
    assert drive(["metadata", "mytags-vocals"])[0] == int(ExitCode.OK)


def test_a_plan_whose_cut_alone_moved_is_stale_and_says_so():
    item = {"content_id": "3", "values": ["vox"], "path": "x"}
    approved = {"digest": "aaaa", "items": [item]}
    again = {"digest": "bbbb", "items": [dict(item)]}
    with pytest.raises(CratekitError) as caught:
        metadata_cli.assert_plan_unchanged(approved, again)
    cause = caught.value.cause
    assert cause.reason == "decision-stale" and cause.detail["moved"] == []
    assert "the cut moved" in cause.message and "aaaa" in cause.message and "bbbb" in cause.message
    metadata_cli.assert_plan_unchanged(approved, {"digest": "aaaa", "items": []})


def test_without_an_acknowledgment_apply_refuses_before_the_gate(ready, monkeypatch):
    cfg, _audio, db_path = ready
    session.ack_path(cfg).unlink()
    walked: list[int] = []
    real = metadata_cli._survey
    monkeypatch.setattr(metadata_cli, "_survey", lambda *a, **k: walked.append(1) or real(*a, **k))
    code, refused = drive(APPLY)
    assert code not in (int(ExitCode.OK), int(ExitCode.DECISION_REQUIRED)), refused
    # Read before the plan is built, so no walk is spent on a refused apply.
    assert walked == []
    assert refused["cause"]["reason"] == "backup-acknowledgment-missing", refused
    assert "gate" not in (refused["cause"].get("detail") or {})
    assert _carried(cfg, db_path) == set()
    # The plan alone needs no acknowledgment.
    assert drive(["metadata", "mytags-vocals"])[0] == int(ExitCode.OK)


def test_a_hand_no_alone_adds_nothing_so_apply_asks_nothing(ready, monkeypatch):
    from cratekit.vocals import mytags

    cfg, _audio, db_path = ready
    monkeypatch.setattr(mytags, "hand_answers", lambda cfg, db: {"3": metadata_cli.HAND_NO})
    code, envelope = drive(APPLY)
    assert code == int(ExitCode.OK), envelope
    assert envelope["data"]["items"][0]["decided"] == metadata_cli.HAND_NO
    assert envelope["data"]["totals"]["written"] == 0
    assert gates.load(envelope["run_id"]).open_gate is None
    assert session.records(cfg) == ()


def test_a_hand_no_beside_a_valued_row_still_asks_and_writes_only_the_value(ready, monkeypatch):
    """The ordinary shape of a library with phone answers: one row decided No, one tagged."""
    from cratekit.vocals import mytags

    cfg, audio, db_path = ready
    other = audio.with_name("other.flac")
    shutil.copy2(audio, other)
    engine = create_engine(f"sqlite:///{db_path}")
    with Session(engine) as db_session:
        db_session.add(
            _row(tables.DjmdContent, ID="4", Title="other.flac", rb_local_deleted=0,
                 FolderPath=locations.location_url(other))
        )
        db_session.commit()
    engine.dispose()
    monkeypatch.setattr(mytags, "hand_answers", lambda cfg, db: {"3": metadata_cli.HAND_NO})
    shown = gated()["cause"]["detail"]["shown"]
    assert shown["count"] == 2 and shown["decided"] == 1
    code, applied = through_gate()
    assert code == int(ExitCode.OK), applied
    assert applied["data"]["totals"]["written"] == 2
    assert _carried(cfg, db_path) == set()
