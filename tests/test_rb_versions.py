"""U978: a rekordbox update that leaves the database unchanged is accepted on its own.

The probe runs on a disposable copy, records five results, and accepts a new
version only when the schema fingerprint equals the recorded baseline; a
changed database refuses with ``app-version-probe-refused`` naming the check.
Every database here is built by the suite, the encrypted one with the
binding's own key (the solutions entry on an encrypted library in the suite).
"""

from __future__ import annotations

import itertools
import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path

import pytest

from cratekit.core import config, rb_versions
from cratekit.core import rb_writer as W
from cratekit.core.exit_codes import ExitCode, Remedy
from tests.cli_drive import drive
from tests.test_config import valid_data
from tests.test_rb_writer_db import (
    RECORDED_APP_VERSION,
    _build_disposable_database,
    _encrypt_in_place,
)
from tests.test_rb_writer_db import _rekordbox_closed as _rekordbox_closed  # noqa: PLC0414
from tests.test_rb_writer_db import cloud_sync_off as cloud_sync_off  # noqa: PLC0414
from tests.test_rb_writer_db import library as library  # noqa: PLC0414
from tests.test_rb_writer_db import pinned as pinned  # noqa: PLC0414

#: A rekordbox point release after the recorded pin.
UPDATED = "9.9.9.0002"

GATE = "rekordbox.accept.apply"

#: A fresh colour per committed write, so no write is skipped as the same value.
_COLOURS = itertools.count(1)


@pytest.fixture
def live(library, pinned, cloud_sync_off) -> Path:
    """The configured library's database, built by the suite, and the pin installed."""
    path = Path(pinned.library.db_path)
    _build_disposable_database(path)
    return path


@pytest.fixture
def copies(monkeypatch):
    """Every disposable copy the writer makes, counted at its seam."""
    made: list[Path] = []
    real = W.disposable_copy

    @contextmanager
    def counted(source):
        made.append(Path(source))
        with real(source) as copied:
            yield copied

    monkeypatch.setattr(W, "disposable_copy", counted)
    return made


def _installed(monkeypatch, version: str) -> None:
    monkeypatch.setattr(W, "read_installed_app_version", lambda **_: version)


def _write_open(path: Path, cfg):
    return W.open_db(path, require_closed=True, cfg=cfg)


def _commit_a_write(path: Path, cfg) -> None:
    db = _write_open(path, cfg)
    try:
        row = db.get_content().first()
        colour = str(next(_COLOURS) % 8 + 1)
        while str(row.ColorID) == colour:
            colour = str(next(_COLOURS) % 8 + 1)
        assert W.write_metadata_field(row, "track-color", "ColorID", colour) is W.Decision.WRITE
        W.commit_guarded(db)
    finally:
        W.close_db(db)


def _record_baseline(path: Path, cfg) -> dict:
    """The pinned version's first committed write records the baseline (the brief's way)."""
    _commit_a_write(path, cfg)
    record = rb_versions.load_record()
    assert record.baseline is not None
    return record.baseline


def _sql(path: Path, *statements: str) -> None:
    conn = sqlite3.connect(path)
    try:
        for statement in statements:
            conn.execute(statement)
        conn.commit()
    finally:
        conn.close()


def _refusal(path: Path, cfg) -> W.RekordboxUnavailable:
    with pytest.raises(W.RekordboxUnavailable) as excinfo:
        W.close_db(_write_open(path, cfg))
    return excinfo.value


# ── the pinned version ───────────────────────────────────────────────────────


def test_the_pinned_version_opens_as_today_with_no_copy(live, pinned, copies):
    W.close_db(_write_open(live, pinned))
    assert copies == []
    assert rb_versions.load_record().baseline is None, "an open is not a write"


def test_the_pinned_versions_first_committed_write_records_the_fingerprint(live, pinned):
    baseline = _record_baseline(live, pinned)
    assert baseline["app_version"] == RECORDED_APP_VERSION
    assert baseline["source"] == "first write"
    assert "djmdContent" in baseline["shape"]
    assert baseline["fingerprint"] == rb_versions.fingerprint(baseline["shape"])


def test_a_later_write_leaves_a_recorded_baseline_alone(live, pinned, monkeypatch):
    first = _record_baseline(live, pinned)
    monkeypatch.setattr(rb_versions, "_today", lambda: "2099-01-01")
    _commit_a_write(live, pinned)
    assert rb_versions.load_record().baseline == first


def test_a_refused_write_under_the_pin_records_no_baseline(live, pinned):
    db = _write_open(live, pinned)
    try:
        db.get_content().first().BPM = 12000  # an analysis column: the whitelist refuses
        with pytest.raises(W.RekordboxUnavailable):
            W.commit_guarded(db)
    finally:
        W.close_db(db)
    assert rb_versions.load_record().baseline is None


# ── a new version over an unchanged database ─────────────────────────────────


def test_a_new_version_with_no_recorded_fingerprint_refuses_as_today(
    live, pinned, monkeypatch, copies
):
    _installed(monkeypatch, UPDATED)
    refused = _refusal(live, pinned)
    assert refused.cause.reason == "app-version-pin-drift"
    assert refused.cause.remediation.remedy is Remedy.ACCEPT_REKORDBOX_VERSION
    assert copies == [], "no baseline, no probe"
    assert rb_versions.load_record().accepted == {}


def test_a_new_version_over_an_unchanged_database_is_accepted_and_the_open_continues(
    live, pinned, monkeypatch, copies
):
    _record_baseline(live, pinned)
    _installed(monkeypatch, UPDATED)
    db = _write_open(live, pinned)
    try:
        assert db.get_local_usn() is not None
    finally:
        W.close_db(db)
    assert copies == [live], "probed once, on a copy of the file being opened"
    entry = rb_versions.load_record().accepted[UPDATED]
    assert entry["checks"] == dict.fromkeys(rb_versions.CHECKS, "ok")
    assert entry["confirmed_on"] is None
    assert entry["against"] == RECORDED_APP_VERSION

    W.close_db(_write_open(live, pinned))
    assert copies == [live], "a second open under an accepted version copies nothing"


def test_the_first_committed_write_under_an_accepted_version_confirms_it(
    live, pinned, monkeypatch
):
    _record_baseline(live, pinned)
    _installed(monkeypatch, UPDATED)
    monkeypatch.setattr(rb_versions, "_today", lambda: "2026-12-01")
    _commit_a_write(live, pinned)
    assert rb_versions.load_record().accepted[UPDATED]["confirmed_on"] == "2026-12-01"


def test_a_refused_or_rolled_back_write_confirms_nothing(live, pinned, monkeypatch):
    _record_baseline(live, pinned)
    _installed(monkeypatch, UPDATED)
    db = _write_open(live, pinned)
    try:
        db.get_content().first().BPM = 12000
        with pytest.raises(W.RekordboxUnavailable):
            W.commit_guarded(db)
        db.rollback()
    finally:
        W.close_db(db)
    assert rb_versions.load_record().accepted[UPDATED]["confirmed_on"] is None


def test_an_accepted_version_refuses_a_database_changed_since(live, pinned, monkeypatch):
    _record_baseline(live, pinned)
    _installed(monkeypatch, UPDATED)
    W.close_db(_write_open(live, pinned))
    _sql(live, "ALTER TABLE djmdContent ADD COLUMN Later TEXT")
    refused = _refusal(live, pinned)
    assert refused.cause.reason == rb_versions.PROBE_REFUSED
    assert refused.cause.detail["failed_check"] == "fingerprint"
    assert "djmdContent.Later" in refused.cause.message


def test_an_encrypted_library_is_probed_through_the_key(live, pinned, monkeypatch, copies):
    _record_baseline(live, pinned)
    _encrypt_in_place(live)
    _installed(monkeypatch, UPDATED)
    W.close_db(_write_open(live, pinned))
    assert rb_versions.load_record().accepted[UPDATED]["checks"]["key"] == "ok"


# ── a new version over a changed database ────────────────────────────────────


def _wrong_key(path: Path) -> None:
    """Encrypt ``path`` under a key the binding does not hold."""
    from sqlcipher3 import dbapi2

    _sql(path, "PRAGMA wal_checkpoint(TRUNCATE)", "PRAGMA journal_mode=DELETE")
    sealed = path.with_name(path.name + ".sealed")
    conn = dbapi2.connect(str(path))
    try:
        conn.execute(f"ATTACH DATABASE '{sealed}' AS sealed KEY 'not-the-binding-key'")
        conn.execute("SELECT sqlcipher_export('sealed')")
        conn.execute("DETACH DATABASE sealed")
    finally:
        conn.close()
    sealed.replace(path)


CHANGES = {
    "an added column": ("fingerprint", ["ALTER TABLE djmdContent ADD COLUMN Added TEXT"]),
    "a dropped table": ("fingerprint", ["DROP TABLE djmdHistory"]),
    "a changed DBVersion": ("db_version", ["UPDATE djmdProperty SET DBVersion = '7000'"]),
    "a failed integrity check": (
        "integrity",
        [
            "CREATE TABLE torn(a)",
            "INSERT INTO torn VALUES (1), (2), (3)",
            "CREATE INDEX torn_a ON torn(a)",
            "PRAGMA writable_schema = ON",
            "UPDATE sqlite_master SET sql = 'CREATE INDEX torn_a ON torn(a DESC)' "
            "WHERE name = 'torn_a'",
        ],
    ),
    "a key the binding cannot open": ("key", None),
    "a canary table gone": ("canary", ["DROP TABLE agentRegistry"]),
}


@pytest.mark.parametrize("change", sorted(CHANGES))
def test_a_changed_database_refuses_naming_the_check_and_accepts_nothing(
    change, live, pinned, monkeypatch
):
    check, statements = CHANGES[change]
    _record_baseline(live, pinned)
    if statements is None:
        _wrong_key(live)
    else:
        _sql(live, *statements)
    _installed(monkeypatch, UPDATED)
    refused = _refusal(live, pinned)
    assert refused.cause.reason == rb_versions.PROBE_REFUSED
    assert refused.cause.code == ExitCode.VERSION_PIN
    assert refused.cause.detail["failed_check"] == check
    assert f"the {check} check failed" in refused.cause.message
    assert refused.cause.remediation.remedy is rb_versions.REMEDY_BY_CHECK[check]
    record = rb_versions.load_record()
    assert record.accepted == {}
    assert record.refused[UPDATED]["failed_check"] == check


def test_a_fingerprint_refusal_names_the_tables_and_columns(live, pinned, monkeypatch):
    _record_baseline(live, pinned)
    _sql(live, "ALTER TABLE djmdContent ADD COLUMN Added TEXT", "DROP TABLE djmdHistory")
    _installed(monkeypatch, UPDATED)
    refused = _refusal(live, pinned)
    changes = {(d["change"], d["table"], d["column"]) for d in refused.cause.detail["difference"]}
    assert changes == {
        ("column added", "djmdContent", "Added"),
        ("table removed", "djmdHistory", None),
    }
    assert "column added djmdContent.Added" in refused.cause.message
    assert "table removed djmdHistory" in refused.cause.message


def test_the_probe_refuses_while_rekordbox_runs_before_copying(
    live, pinned, monkeypatch, copies
):
    _record_baseline(live, pinned)
    _installed(monkeypatch, UPDATED)
    probes = iter([False, True])  # clear at the open's own check, up at the probe's
    monkeypatch.setattr(W, "rekordbox_running", lambda: next(probes, True))
    with pytest.raises(W.RekordboxRunning):
        W.close_db(_write_open(live, pinned))
    assert copies == []
    assert rb_versions.load_record().accepted == {}


def test_a_read_only_open_never_probes(live, pinned, monkeypatch, copies):
    _record_baseline(live, pinned)
    _installed(monkeypatch, UPDATED)
    W.close_db(W.open_db(live, cfg=pinned))
    assert copies == []
    assert rb_versions.load_record().accepted == {}


def test_force_keeps_its_meaning_and_probes_nothing(live, pinned, monkeypatch, copies):
    _record_baseline(live, pinned)
    _installed(monkeypatch, UPDATED)
    assert W.assert_app_version(force=True, cfg=pinned) is None
    assert copies == []


def test_an_unrecorded_pin_still_refuses_with_a_baseline(live, pinned, monkeypatch, copies):
    _record_baseline(live, pinned)
    unpinned = config.from_dict(valid_data(Path(pinned.library.root)))
    monkeypatch.setattr(config, "load", lambda *args, **kwargs: unpinned)
    _installed(monkeypatch, UPDATED)
    refused = _refusal(live, unpinned)
    assert refused.cause.reason == "app-version-pin-unrecorded"
    assert copies == []


def test_an_unreadable_record_is_no_baseline_and_is_never_written_over(
    live, pinned, monkeypatch
):
    path = rb_versions.record_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("{not json")
    _commit_a_write(live, pinned)
    assert path.read_text() == "{not json"
    _installed(monkeypatch, UPDATED)
    assert _refusal(live, pinned).cause.reason == "app-version-pin-drift"
    assert path.read_text() == "{not json"


# ── the fingerprint ──────────────────────────────────────────────────────────


def _shape_of(path: Path) -> dict:
    db = W.open_db(path)
    try:
        return rb_versions.schema_shape(db)
    finally:
        W.close_db(db)


def test_the_fingerprint_ignores_row_content_and_table_order(library, cloud_sync_off, tmp_path):
    first = tmp_path / "one" / "master.db"
    _build_disposable_database(first)
    before = _shape_of(first)
    _sql(first, "UPDATE djmdContent SET Title = 'renamed'", "DELETE FROM djmdMyTag")
    assert rb_versions.fingerprint(_shape_of(first)) == rb_versions.fingerprint(before)
    reversed_order = dict(reversed(list(before.items())))
    assert rb_versions.fingerprint(reversed_order) == rb_versions.fingerprint(before)


def test_the_fingerprint_changes_when_a_columns_type_changes(library, cloud_sync_off, tmp_path):
    path = tmp_path / "two" / "master.db"
    _build_disposable_database(path)
    before = _shape_of(path)
    _sql(
        path,
        "CREATE TABLE typed(a TEXT)",
    )
    with_text = _shape_of(path)
    _sql(path, "DROP TABLE typed", "CREATE TABLE typed(a INTEGER)")
    with_integer = _shape_of(path)
    assert rb_versions.fingerprint(with_text) != rb_versions.fingerprint(with_integer)
    assert rb_versions.difference(with_text, with_integer) == [
        {"change": "column changed", "table": "typed", "column": "a",
         "was": "TEXT", "now": "INTEGER"}
    ]
    assert rb_versions.fingerprint(before) != rb_versions.fingerprint(with_text)


# ── crate rekordbox accept ───────────────────────────────────────────────────


def _accept(*extra: str) -> tuple[int, dict]:
    return drive([*extra, "rekordbox", "accept"])


def _answer(run_id: str, option: str) -> None:
    code, envelope = drive(["run", "decide", run_id, GATE, option, "--actor", "a-person"])
    assert code == int(ExitCode.OK), envelope


def test_the_verb_shows_the_difference_at_its_gate_and_records_it_on_apply(
    live, pinned, monkeypatch
):
    before = _record_baseline(live, pinned)
    _sql(live, "ALTER TABLE djmdContent ADD COLUMN Added TEXT")
    _installed(monkeypatch, UPDATED)
    assert _refusal(live, pinned).cause.detail["failed_check"] == "fingerprint"

    code, refused = _accept()
    assert code == int(ExitCode.DECISION_REQUIRED), refused
    run_id = refused["run_id"]
    assert rb_versions.load_record().baseline == before, "nothing recorded before the answer"
    _answer(run_id, "apply")
    code, done = _accept("--run", run_id)
    assert code == int(ExitCode.OK), done
    items = done["data"]["items"]
    assert [(i["change"], i["table"], i["column"]) for i in items] == [
        ("column added", "djmdContent", "Added")
    ]

    record = rb_versions.load_record()
    assert record.baseline["app_version"] == UPDATED
    assert record.baseline["source"] == "accept"
    assert record.baseline["fingerprint"] != before["fingerprint"]
    assert record.accepted[UPDATED]["by"] == "accept"
    assert UPDATED not in record.refused
    assert config.load().rekordbox.pinned_app_version == RECORDED_APP_VERSION
    W.close_db(_write_open(live, pinned))


def test_the_verb_abort_records_nothing(live, pinned, monkeypatch):
    before = _record_baseline(live, pinned)
    _sql(live, "ALTER TABLE djmdContent ADD COLUMN Added TEXT")
    _installed(monkeypatch, UPDATED)
    code, refused = _accept()
    assert code == int(ExitCode.DECISION_REQUIRED), refused
    _answer(refused["run_id"], "abort")
    code, done = _accept("--run", refused["run_id"])
    assert code == int(ExitCode.OK), done
    assert rb_versions.load_record().baseline == before
    assert rb_versions.load_record().accepted == {}


def test_the_verb_refuses_a_changed_db_version(live, pinned, monkeypatch):
    _record_baseline(live, pinned)
    _sql(live, "UPDATE djmdProperty SET DBVersion = '7000'")
    _installed(monkeypatch, UPDATED)
    code, refused = _accept()
    assert code == int(ExitCode.VERSION_PIN), refused
    assert refused["cause"]["reason"] == rb_versions.PROBE_REFUSED
    assert refused["cause"]["detail"]["failed_check"] == "db_version"
    assert rb_versions.load_record().accepted == {}


def test_the_verb_refuses_while_rekordbox_runs(live, pinned, monkeypatch, copies):
    _record_baseline(live, pinned)
    _installed(monkeypatch, UPDATED)
    monkeypatch.setattr(W, "rekordbox_running", lambda: True)
    code, refused = _accept()
    assert code == int(ExitCode.REKORDBOX_OPEN), refused
    assert copies == []


def test_the_verb_records_an_unchanged_database_without_a_gate(live, pinned, monkeypatch):
    _record_baseline(live, pinned)
    _installed(monkeypatch, UPDATED)
    code, done = _accept()
    assert code == int(ExitCode.OK), done
    assert rb_versions.load_record().accepted[UPDATED]["by"] == "accept"


def test_the_verb_has_nothing_to_do_under_the_pin_with_a_baseline(live, pinned):
    _record_baseline(live, pinned)
    code, done = _accept()
    assert code == int(ExitCode.OK), done
    assert done["outcome"] == "no_op"


def test_the_verb_records_a_first_baseline_at_its_gate(live, pinned):
    code, refused = _accept()
    assert code == int(ExitCode.DECISION_REQUIRED), refused
    _answer(refused["run_id"], "apply")
    code, done = _accept("--run", refused["run_id"])
    assert code == int(ExitCode.OK), done
    assert done["data"]["items"][0]["change"] == "no recorded fingerprint"
    record = rb_versions.load_record()
    assert record.baseline["app_version"] == RECORDED_APP_VERSION
    assert record.accepted == {}


def test_the_record_is_installation_state_and_never_the_configuration(live, pinned):
    _record_baseline(live, pinned)
    entry = config.state_file(rb_versions.STATE_KEY)
    assert entry.root is config.StateRoot.INSTALLATION
    assert rb_versions.record_path().name == "rekordbox_versions.json"
    assert json.loads(rb_versions.record_path().read_text())["format"] == 1


def test_the_fingerprint_ignores_sqlites_own_statistics_tables(library, cloud_sync_off, tmp_path):
    """An ANALYZE adds ``sqlite_stat1``; rekordbox may run one, and it is no schema change."""
    path = tmp_path / "three" / "master.db"
    _build_disposable_database(path)
    before = _shape_of(path)
    _sql(path, "ANALYZE")
    assert rb_versions.fingerprint(_shape_of(path)) == rb_versions.fingerprint(before)


def test_the_fingerprint_changes_when_a_columns_nullability_or_key_changes(
    library, cloud_sync_off, tmp_path
):
    path = tmp_path / "four" / "master.db"
    _build_disposable_database(path)
    _sql(path, "CREATE TABLE shaped(a TEXT)")
    plain = _shape_of(path)
    _sql(path, "DROP TABLE shaped", "CREATE TABLE shaped(a TEXT NOT NULL)")
    required = _shape_of(path)
    _sql(path, "DROP TABLE shaped", "CREATE TABLE shaped(a TEXT PRIMARY KEY)")
    keyed = _shape_of(path)
    assert len({rb_versions.fingerprint(s) for s in (plain, required, keyed)}) == 3
    assert rb_versions.difference(plain, required)[0]["now"] == "TEXT not null"
    assert rb_versions.difference(plain, keyed)[0]["now"] == "TEXT primary key"


def test_the_verb_refuses_a_drifted_binding_before_copying(live, pinned, monkeypatch, copies):
    import pyrekordbox

    _record_baseline(live, pinned)
    _installed(monkeypatch, UPDATED)
    monkeypatch.setattr(pyrekordbox, "__version__", "0.0.1")
    code, refused = _accept()
    assert code == int(ExitCode.VERSION_PIN), refused
    assert refused["cause"]["reason"] == "pyrekordbox-pin-drift"
    assert copies == []


# ── round one's findings ─────────────────────────────────────────────────────


def test_a_database_changed_after_acceptance_leaves_a_way_out(live, pinned, monkeypatch):
    """The open withdraws the acceptance, doctor fails it, and the verb shows and records it."""
    _record_baseline(live, pinned)
    _installed(monkeypatch, UPDATED)
    W.close_db(_write_open(live, pinned))
    _sql(live, "ALTER TABLE djmdContent ADD COLUMN Later TEXT")
    refused = _refusal(live, pinned)
    assert "was accepted earlier" in refused.cause.message
    assert repr(RECORDED_APP_VERSION) in refused.cause.message
    record = rb_versions.load_record()
    assert UPDATED not in record.accepted
    assert record.refused[UPDATED]["failed_check"] == "fingerprint"

    code, gated = _accept()
    assert code == int(ExitCode.DECISION_REQUIRED), gated
    _answer(gated["run_id"], "apply")
    code, done = _accept("--run", gated["run_id"])
    assert code == int(ExitCode.OK), done
    W.close_db(_write_open(live, pinned))


def test_the_verb_probes_an_accepted_version_rather_than_trusting_the_record(
    live, pinned, monkeypatch, copies
):
    _record_baseline(live, pinned)
    _installed(monkeypatch, UPDATED)
    W.close_db(_write_open(live, pinned))
    code, done = _accept()
    assert code == int(ExitCode.OK), done
    assert done["outcome"] == "no_op"
    assert len(copies) == 2, "the open's probe, then the verb's own"


def test_the_verb_names_an_unreadable_record_it_would_replace_at_its_gate(
    live, pinned, monkeypatch
):
    _record_baseline(live, pinned)
    _installed(monkeypatch, UPDATED)
    rb_versions.record_path().write_text('{"format": 2}')
    code, gated = _accept()
    assert code == int(ExitCode.DECISION_REQUIRED), gated
    shown = [item["change"] for item in gated["cause"]["detail"]["shown"]["items"]]
    assert "unreadable record replaced" in shown


def test_a_baseline_without_its_shape_is_an_unreadable_record(live, pinned, monkeypatch):
    _record_baseline(live, pinned)
    data = json.loads(rb_versions.record_path().read_text())
    del data["baseline"]["shape"]
    rb_versions.record_path().write_text(json.dumps(data))
    assert rb_versions.load_record().unreadable is not None
    _installed(monkeypatch, UPDATED)
    refused = _refusal(live, pinned)
    assert refused.cause.reason == "app-version-pin-drift"
    assert "could not be read" in refused.cause.message


@pytest.mark.parametrize(
    "written",
    [
        {"format": 2},
        {"format": 1, "baseline": None, "accepted": {"9.9.9.0002": "yes"}, "refused": {}},
        {"format": 1, "baseline": {"fingerprint": "f", "shape": []}, "accepted": {},
         "refused": {}},
    ],
    ids=["another format", "an entry not a table", "a shape not a table"],
)
def test_a_record_in_another_shape_is_unreadable_never_misread(written):
    path = rb_versions.record_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(written))
    assert rb_versions.load_record().unreadable is not None


def test_the_verb_gates_a_changed_fingerprint_even_when_no_difference_can_be_named(
    live, pinned, monkeypatch
):
    _record_baseline(live, pinned)
    record = rb_versions.load_record()
    record.baseline["fingerprint"] = "0" * 64
    rb_versions.save_record(record)
    _installed(monkeypatch, UPDATED)
    code, gated = _accept()
    assert code == int(ExitCode.DECISION_REQUIRED), gated


def test_an_error_after_the_open_closes_the_handle(live, pinned, monkeypatch):
    _record_baseline(live, pinned)
    _installed(monkeypatch, UPDATED)
    W.close_db(_write_open(live, pinned))
    closed = []
    real = W.close_db
    monkeypatch.setattr(W, "close_db", lambda db: (closed.append(db), real(db)))

    def broken(db):
        raise ValueError("an unexpected schema read")

    monkeypatch.setattr(rb_versions, "schema_shape", broken)
    with pytest.raises(W.RekordboxUnavailable):
        _write_open(live, pinned)
    assert len(closed) == 1


def test_the_probe_copies_the_file_being_opened_not_the_configured_one(
    live, pinned, monkeypatch, copies, tmp_path
):
    _record_baseline(live, pinned)
    other = tmp_path / "elsewhere" / "master.db"
    _build_disposable_database(other)
    _installed(monkeypatch, UPDATED)
    W.close_db(_write_open(other, pinned))
    assert copies == [other]


@pytest.mark.parametrize("change", ["a key the binding cannot open", "a failed integrity check",
                                    "a canary table gone"])
def test_the_verb_refuses_what_no_person_may_accept(change, live, pinned, monkeypatch):
    check, statements = CHANGES[change]
    _record_baseline(live, pinned)
    if statements is None:
        _wrong_key(live)
    else:
        _sql(live, *statements)
    _installed(monkeypatch, UPDATED)
    code, refused = _accept()
    assert code == int(ExitCode.VERSION_PIN), refused
    assert refused["cause"]["detail"]["failed_check"] == check


def test_an_acceptance_clears_the_versions_earlier_refusal(live, pinned, monkeypatch):
    _record_baseline(live, pinned)
    _sql(live, "CREATE TABLE passing(a)")
    _installed(monkeypatch, UPDATED)
    _refusal(live, pinned)
    assert UPDATED in rb_versions.load_record().refused
    _sql(live, "DROP TABLE passing")
    W.close_db(_write_open(live, pinned))
    record = rb_versions.load_record()
    assert UPDATED in record.accepted and UPDATED not in record.refused


def test_a_confirmation_is_dated_once(live, pinned, monkeypatch):
    _record_baseline(live, pinned)
    _installed(monkeypatch, UPDATED)
    monkeypatch.setattr(rb_versions, "_today", lambda: "2026-12-01")
    _commit_a_write(live, pinned)
    monkeypatch.setattr(rb_versions, "_today", lambda: "2026-12-09")
    _commit_a_write(live, pinned)
    assert rb_versions.load_record().accepted[UPDATED]["confirmed_on"] == "2026-12-01"


# ── round two's findings ─────────────────────────────────────────────────────


def test_an_error_the_writer_does_not_convert_still_closes_the_handle(live, pinned, monkeypatch):
    closed = []
    real = W.close_db
    monkeypatch.setattr(W, "close_db", lambda db: (closed.append(db), real(db)))

    def broken(*args, **kwargs):
        raise RuntimeError("an unexpected failure after the open")

    monkeypatch.setattr(W, "assert_schema_version", broken)
    with pytest.raises(RuntimeError):
        _write_open(live, pinned)
    assert len(closed) == 1


def test_a_canary_refusal_closes_the_handle(live, pinned, monkeypatch):
    _sql(live, "DROP TABLE agentRegistry")
    closed = []
    real = W.close_db
    monkeypatch.setattr(W, "close_db", lambda db: (closed.append(db), real(db)))
    assert _refusal(live, pinned).cause.reason == "canary-read-failed"
    assert len(closed) == 1


def test_the_verbs_digest_covers_an_unreadable_record(live, pinned, monkeypatch):
    _installed(monkeypatch, UPDATED)
    _sql(live, "ALTER TABLE djmdContent ADD COLUMN Added TEXT")
    path = rb_versions.record_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    code, clean = _accept()
    assert code == int(ExitCode.DECISION_REQUIRED), clean
    path.write_text('{"format": 2}')
    code, unreadable = _accept()
    assert code == int(ExitCode.DECISION_REQUIRED), unreadable
    digests = {gated["cause"]["detail"]["shown"]["digest"] for gated in (clean, unreadable)}
    assert len(digests) == 2


def test_the_verb_refuses_a_schema_the_copy_could_not_read(live, pinned, monkeypatch):
    _record_baseline(live, pinned)
    _installed(monkeypatch, UPDATED)

    def unreadable(db):
        raise ValueError("no such module: nosuchmodule")

    monkeypatch.setattr(rb_versions, "schema_shape", unreadable)
    code, refused = _accept()
    assert code == int(ExitCode.VERSION_PIN), refused
    assert refused["cause"]["detail"]["failed_check"] == "fingerprint"
