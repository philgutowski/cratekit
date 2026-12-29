"""U1234: ``crate repair records`` takes a credential an older build wrote out of its records.

Every record is written here in the words a build before R-3149 kept. Each address,
identifier and name is made up, and nothing reaches a provider or a real library.
"""

from __future__ import annotations

import gzip
import json
import os
import sqlite3
import stat
from collections import Counter
from pathlib import Path

import pytest

from cratekit.acquire import cli as acquire_cli
from cratekit.cli import record_cleanup
from cratekit.core import config, jobs, review
from cratekit.core.cause import refuse
from cratekit.core.exit_codes import ExitCode
from tests.cli_drive import drive, drive_human
from tests.test_config import valid_data

#: Made up, and no form a real identifier takes.
IDENTIFIER = "made-up-session-0001"
ENDPOINT = "https://api.example.invalid/v1/tracks/1/playback"
SIGNED = f"{ENDPOINT}?sessionId={IDENTIFIER}&countryCode=ZZ"
ORDINARY = "https://example.invalid/list?page=2&sort=name"
SAID = f"401 for url: {SIGNED}; asked from {ORDINARY}"
TOLD = f"401 for url: {ENDPOINT}; asked from {ORDINARY}"


@pytest.fixture
def cfg(tmp_path, monkeypatch) -> config.Config:
    """A saved config naming a made up library in this test's own directory."""
    root = tmp_path / "library"
    (root / "Music").mkdir(parents=True)
    monkeypatch.setenv(config.ENV_LIBRARY_ROOT, str(root))
    built = config.from_dict(valid_data(root))
    config.save(built)
    config.reset_cache()
    return built


# The records, as an older build wrote them


def _cause(message: str = SAID, detail: dict | None = None, inner: dict | None = None) -> str:
    held = refuse("unavailable-transient", "made up", detail={}).cause.to_json()
    return json.dumps({**held, "message": message, "detail": detail or {}, "inner": inner})


def _raw(path: Path, statement: str, *values) -> None:
    """One statement run on a database as a build that zeroes nothing would leave it."""
    conn = sqlite3.connect(path, isolation_level=None)
    conn.execute("PRAGMA secure_delete = OFF")
    conn.execute(statement, values)
    conn.close()


def _job(cfg, cause: str | None = None, *, items=("t-1", "t-2"), payload=None) -> str:
    """A job that failed on its first item, whose stored cause is ``cause``."""
    with jobs.open_store() as store:
        job = jobs.enqueue(
            store, handler_key="acquire.run", payload=payload or {"list": "made-up"}, cfg=cfg,
            item_ids=items,
        )
        refusal = refuse("unavailable-transient", "made up").cause
        jobs.fail_item(store, job.job_id, items[0], refusal)
    if cause is not None:
        _raw(
            jobs.queue_path(), "UPDATE job_items SET cause = ? WHERE job_id = ? AND item_id = ?",
            cause, job.job_id, items[0],
        )
    return job.job_id


def _ended(job_id: str, state: str = "failed") -> None:
    _raw(jobs.queue_path(), "UPDATE jobs SET state = ? WHERE job_id = ?", state, job_id)


def _document(path: Path, held, *, mode: int = 0o600) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(held, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    path.chmod(mode)
    return path


def _quality(job_id: str, ordinal: int = 0, why: str = SAID, **kw) -> Path:
    return _document(
        acquire_cli.quality_path(job_id, ordinal),
        {"item_id": f"t-{ordinal}", "passed_over": why, "tier": "cd"}, **kw,
    )


def _label_sync(cfg) -> Path:
    offered = {"identity": "r-1", "title": "Réleasé", "payload": {"genre_gate_note": SAID}}
    return _document(
        config.state_path("label_sync", cfg),
        {"version": 1, "answers": [], "labels": {"l-1": {"asked": ["r-1"], "pending": {
            "releases": [offered, {"identity": "r-2", "payload": {}}]}}}},
    )


def _leftovers(cfg) -> Path:
    return _document(
        config.state_path("sync_leftovers", cfg),
        {"version": 1, "library_id": cfg.library.volume_id, "tracks": [
            {"track_id": "t-1", "why": SAID, "at": "2026-12-01T00:00:00+00:00"},
            {"track_id": "t-2", "why": f"see {ORDINARY}", "at": "2026-12-01T00:00:00+00:00"},
        ]},
    )


def _review(cfg, payload=None, identity=None) -> str:
    with review.open_store(cfg) as store:
        return review.offer(
            store, queue=str(review.Queue.LABEL_RELEASE), kind="made-up",
            identity=identity or {"release": "r-1"}, payload=payload or {"note": SAID},
            handler_key="made-up",
        ).item_id


def _everywhere(cfg) -> str:
    """One record in each of the five places, of a job that ended."""
    job_id = _job(cfg, _cause())
    _ended(job_id)
    _quality(job_id)
    _label_sync(cfg)
    _leftovers(cfg)
    _review(cfg)
    return job_id


def _run(*flags: str, code: int = 0) -> dict:
    got, envelope = drive(["repair", "records", *flags])
    assert got == code, envelope
    assert IDENTIFIER not in json.dumps(envelope)
    return envelope["data"]["summary"] if code == 0 else envelope


def _every(root: Path) -> list[Path]:
    """Every path under ``root`` but the run record each verb keeps of having run."""
    runs = config.state_path("run_state")
    return [path for path in sorted(root.rglob("*")) if path != runs and runs not in path.parents]


def _files(root: Path) -> dict[str, bytes]:
    return {
        str(path.relative_to(root)): path.read_bytes() for path in _every(root) if path.is_file()
    }


def _holding(tmp_path: Path) -> list[str]:
    """Every file under the test's roots whose raw bytes hold the identifier."""
    roots = {tmp_path, config.installation_state_dir(), config.config_dir()}
    return sorted({
        path.name for root in roots for path in root.rglob("*")
        if path.is_file() and IDENTIFIER.encode() in path.read_bytes()
    })


PLACES = ("job_queue", "acquired_quality", "label_sync", "review_queue", "sync_leftovers")


# 1. The count


def test_the_plain_command_counts_each_place_and_writes_nothing(cfg, tmp_path):
    _everywhere(cfg)
    state, library = config.installation_state_dir(), tmp_path
    before = _files(state), _files(library)

    summary = _run()

    assert {key: one["holding"] for key, one in summary["places"].items()} == dict.fromkeys(PLACES, 1)
    assert (summary["holding"], summary["rewritable"], summary["rewritten"]) == (5, 5, 0)
    assert summary["applied"] is False
    assert (_files(state), _files(library)) == before


def test_the_count_leaves_the_log_a_stopped_command_left(cfg, tmp_path):
    """A log with nobody behind it is read, and neither folded in nor deleted."""
    with jobs.open_store():
        _job(cfg, _cause())
        queue = jobs.queue_path()
        log = queue.with_name("queue.db-wal")
        held = queue.read_bytes(), log.read_bytes()
    queue.write_bytes(held[0])
    log.write_bytes(held[1])
    assert _run()["places"]["job_queue"]["holding"] == 1
    assert (queue.read_bytes(), log.read_bytes()) == held
    _run("--apply")
    assert _holding(tmp_path) == []


def test_nothing_anywhere_counts_nothing_and_an_apply_writes_nothing(cfg, tmp_path):
    job_id = _job(cfg)
    _quality(job_id, why=f"see {ORDINARY}")
    before = _files(config.installation_state_dir()), _files(tmp_path)
    assert _run()["holding"] == 0
    summary = _run("--apply")
    assert (summary["holding"], summary["rewritten"], summary["places"]) == (0, 0, {})
    assert (_files(config.installation_state_dir()), _files(tmp_path)) == before


def test_a_person_reads_counts_and_kinds_and_never_a_value_an_address_or_a_track(cfg, tmp_path):
    job_id = _everywhere(cfg)
    said = ""
    for flags in ([], ["--apply"], []):
        code, words = drive_human(["repair", "records", *flags])
        assert code == 0, words
        said += words
    assert "the label sync record: 1 record holds one; 1 can be rewritten" in said
    assert "5 records were rewritten" in said
    assert "no record that was read holds an account credential" in said
    assert "still hold whatever they held" in said
    for never in (IDENTIFIER, "example.invalid", "t-1", "r-1", job_id, str(tmp_path)):
        assert never not in said


def test_the_run_record_it_keeps_holds_counts_and_never_a_value(cfg):
    _everywhere(cfg)
    runs = config.state_path("run_state", cfg)
    for flags in ([], ["--apply"]):
        _run(*flags)
    kept = [path.read_text(encoding="utf-8") for path in runs.rglob("*") if path.is_file()]
    assert sum("repair" in text for text in kept) >= 2, "no record was kept, so nothing is tested"
    for never in (IDENTIFIER, "example.invalid", "t-1", "r-1"):
        assert not any(never in text for text in kept)


# 2. The rewrite


def test_apply_takes_every_one_out_and_no_file_keeps_its_bytes(cfg, tmp_path):
    _everywhere(cfg)
    assert _holding(tmp_path)

    summary = _run("--apply")

    assert (summary["rewritten"], summary["holding"], summary["traces"]) == (5, 0, 0)
    assert _holding(tmp_path) == []


def test_only_the_credential_goes_from_a_document(cfg):
    paths = _label_sync(cfg), _leftovers(cfg)
    before = [path.read_text(encoding="utf-8") for path in paths]
    _run("--apply")
    assert [path.read_text(encoding="utf-8") for path in paths] == [
        text.replace(SAID, TOLD) for text in before
    ]


def test_a_document_keeps_its_spacing_its_order_its_numbers_and_its_repeated_keys():
    text = (
        '{ "z":1.50,\t"a" : "é \\u00e9 \\"q\\" ' + SAID + '",\n "a":1e3, "n": "\\u00e9 '
        + SAID + '", "l":[ "' + ORDINARY + '" ] }\r\n'
    )
    reading = record_cleanup.read_document(text)
    plain = text.replace(SAID, TOLD)
    assert json.loads(reading.clean) == json.loads(plain)
    assert reading.clean == plain.replace("é \\u00e9 \\\"q", "é é \\\"q")


def test_a_document_kept_inside_a_text_is_still_one_afterwards():
    inner = json.dumps({"why": f"said \"{SIGNED}\"", "n": 1})
    clean = record_cleanup.read_document(json.dumps({"cause": inner})).clean
    assert json.loads(json.loads(clean)["cause"]) == {"why": f"said \"{ENDPOINT}\"", "n": 1}


def test_a_job_keeps_every_other_word_its_state_its_times_and_its_order(cfg):
    ids = [_job(cfg, _cause(), items=("t-1", "t-2", "t-3")) for _ in range(3)]

    def rows() -> list[tuple]:
        conn = sqlite3.connect(jobs.queue_path())
        found = [
            row for table in ("jobs", "job_items", "queue_schema")
            for row in conn.execute(f"SELECT rowid, * FROM {table}")
        ]
        conn.close()
        return found

    with jobs.open_store() as store:
        listed = jobs.list_jobs(store)
    before = rows()
    _run("--apply")
    assert rows() == [
        tuple(one.replace(SAID, TOLD) if isinstance(one, str) else one for one in row)
        for row in before
    ]
    with jobs.open_store() as store:
        assert jobs.list_jobs(store) == listed
        assert {job.job_id for job in listed} == set(ids)
        # It still resumes: the item left pending is the next one claimed.
        assert jobs.claim(store, ids[0], "a-driver").item_id == "t-2"


def test_a_value_in_a_causes_message_its_detail_and_its_inner_cause_is_one_record(cfg, tmp_path):
    inner = json.loads(_cause(f"under: {SIGNED}"))
    _job(cfg, _cause(SAID, {"asked": [SIGNED], "tries": 3}, inner))
    summary = _run()
    assert summary["places"]["job_queue"]["holding"] == 1
    _run("--apply")
    assert _holding(tmp_path) == []
    conn = sqlite3.connect(jobs.queue_path())
    ((held,),) = conn.execute("SELECT cause FROM job_items WHERE cause IS NOT NULL")
    conn.close()
    assert json.loads(held)["detail"] == {"asked": [ENDPOINT], "tries": 3}
    assert json.loads(held)["inner"]["message"] == f"under: {ENDPOINT}"


def test_a_job_that_stopped_on_one_is_cleaned_in_its_own_row(cfg, tmp_path):
    job_id = _job(cfg)
    _raw(jobs.queue_path(), "UPDATE jobs SET cause = ?, state = 'blocked' WHERE job_id = ?", _cause(), job_id)
    assert _run("--apply")["rewritten"] == 1
    assert _holding(tmp_path) == []


def test_a_job_report_is_rewritten(cfg, tmp_path):
    job_id = _job(cfg)
    report = _document(
        jobs.store_dir() / "intake-artifacts" / job_id / "0000.json", {"rows": [{"why": SAID}, {}]}
    )
    assert _run("--apply")["rewritten"] == 1
    assert json.loads(report.read_text()) == {"rows": [{"why": TOLD}, {}]}


def test_a_review_item_and_a_hold_are_cleaned_and_keep_their_identity(cfg, tmp_path):
    item = _review(cfg)
    _raw(
        review.queue_path(cfg),
        "INSERT INTO held_offers VALUES ('q', 'i', 'k', '{}', ?, 'g', 'n', 'r', ?, 'held', 'run', 'c', 'u')",
        json.dumps({"note": SAID}), json.dumps({"why": SAID}),
    )
    with review.open_store(cfg) as store:
        before = review.get(store, item)
    assert _run()["places"]["review_queue"]["holding"] == 2
    _run("--apply")
    assert _holding(tmp_path) == []
    with review.open_store(cfg) as store:
        assert review.get(store, item) == before


def test_a_record_an_older_build_left_under_another_owners_lock_is_cleaned_too(cfg, tmp_path):
    path = _document(
        config.state_path("sync_unavailable_record", cfg), {"version": 1, "seen": [{"why": SAID}]}
    )
    assert _run("--apply")["places"] == {}
    assert json.loads(path.read_text())["seen"] == [{"why": TOLD}]


def test_a_files_permissions_are_kept(cfg):
    job_id = _job(cfg)
    path = _quality(job_id, mode=0o640)
    _run("--apply")
    assert IDENTIFIER not in path.read_text()
    assert stat.S_IMODE(path.stat().st_mode) == 0o640


# 3. What the databases keep beside their rows


def test_a_deleted_rows_words_leave_the_free_pages(cfg, tmp_path):
    _job(cfg)
    queue = jobs.queue_path()
    _raw(queue, "INSERT INTO job_items VALUES ('j', 'gone', 9, 'failed', NULL, NULL, NULL, ?)", _cause(SAID * 200))
    _raw(queue, "DELETE FROM job_items WHERE item_id = 'gone'")
    assert IDENTIFIER.encode() in queue.read_bytes(), "the page was zeroed, so nothing is tested"

    summary = _run()
    assert summary["holding"] == 0 and summary["traces"] > 0
    summary = _run("--apply")
    assert (summary["traces"], _holding(tmp_path)) == (0, [])


def test_the_log_another_connection_keeps_is_emptied(cfg, tmp_path):
    with jobs.open_store() as other:
        _job(cfg, _cause())
        log = jobs.queue_path().with_name("queue.db-wal")
        assert IDENTIFIER.encode() in log.read_bytes()
        _run("--apply")
        assert _holding(tmp_path) == []
        assert len(jobs.list_jobs(other)) == 1


def test_a_log_a_reader_holds_is_told_and_the_next_run_finishes(cfg, tmp_path, monkeypatch):
    monkeypatch.setattr(record_cleanup, "BUSY_MS", 50)
    _job(cfg, _cause())
    reader = sqlite3.connect(jobs.queue_path(), isolation_level=None)
    reader.execute("BEGIN")
    reader.execute("SELECT COUNT(*) FROM jobs").fetchone()
    summary = _run("--apply")
    assert (summary["rewritten"], summary["holding"]) == (1, 0)
    assert summary["traces"] > 0
    reader.close()
    assert _run("--apply")["traces"] == 0
    assert _holding(tmp_path) == []


# 4. What is left, and named


def _left(key: str) -> dict:
    counted = _run("--apply")
    place = counted["places"][key]
    assert place["left"] == 1 and place["rewritable"] == 0
    assert counted["rewritten"] == 0
    return place


def test_a_jobs_frozen_payload_and_settings_are_left(cfg):
    _job(cfg, payload={"address": SIGNED})
    before = jobs.queue_path().read_bytes()
    _left("job_queue")
    assert jobs.queue_path().read_bytes() == before
    _code, words = drive_human(["repair", "records"])
    assert record_cleanup.FROZEN in words


def test_a_review_items_identity_is_left(cfg):
    item = _review(cfg, payload={"note": "n"}, identity={"release": SIGNED})
    _left("review_queue")
    with review.open_store(cfg) as store:
        assert review.identity_of(store, item) == {"release": SIGNED}


@pytest.mark.parametrize("record", [
    {"digest": "abc", "why": SAID}, {"plan_fingerprint": "abc", "items": {"a": {"why": SAID}}},
    {"id": SIGNED}, {"item_id": SIGNED}, {SIGNED: "a"}, {"identity": {"address": SIGNED}},
], ids=["digest", "digest-above", "id", "suffixed-id", "name", "identity"])
def test_a_record_a_digest_covers_or_an_identity_is_left(cfg, record):
    path = _document(
        config.state_path("sync_leftovers", cfg), {"tracks": [record, {"why": f"see {ORDINARY}"}]}
    )
    before = path.read_bytes()
    _left("sync_leftovers")
    assert path.read_bytes() == before


def test_a_record_beside_one_that_is_left_is_still_cleaned(cfg):
    path = _document(
        config.state_path("sync_leftovers", cfg),
        {"tracks": [{"digest": "abc", "why": SAID}, {"why": SAID}]},
    )
    summary = _run("--apply")
    assert (summary["rewritten"], summary["left"]) == (1, 1)
    assert json.loads(path.read_text())["tracks"] == [{"digest": "abc", "why": SAID}, {"why": TOLD}]


def test_a_log_and_a_run_record_are_counted_by_kind_and_left(cfg):
    log = jobs.store_dir() / "made-up.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    log.write_text(f"{SAID}\nfine\n{SAID}\n", encoding="utf-8")
    kept = _document(config.state_path("run_state", cfg) / "run.json", {"said": SAID})
    packed = config.state_path("backup_manifest", cfg)
    packed.write_bytes(gzip.compress(json.dumps({"said": SAID}).encode()))
    before = log.read_bytes(), kept.read_bytes(), packed.read_bytes()
    places = _run("--apply")["places"]
    assert {key: one["left"] for key, one in places.items()} == {
        "job_queue": 2, "run_state": 1, "backup_manifest": 1,
    }
    assert (log.read_bytes(), kept.read_bytes(), packed.read_bytes()) == before


def test_a_phones_store_is_counted_and_left(cfg):
    path = config.state_path("swipe_answers", cfg) / "answers.db"
    path.parent.mkdir(parents=True)
    _raw(path, "CREATE TABLE made_up (said TEXT)")
    _raw(path, "INSERT INTO made_up VALUES (?)", SAID)
    before = path.read_bytes()
    _left("swipe_answers")
    assert path.read_bytes() == before


def test_another_builds_database_is_left_and_counted(cfg):
    _job(cfg, _cause())
    _raw(jobs.queue_path(), "UPDATE queue_schema SET version = 99")
    before = jobs.queue_path().read_bytes()
    _left("job_queue")
    assert jobs.queue_path().read_bytes() == before


def test_a_file_that_cannot_be_read_is_named_and_the_rest_is_cleaned(cfg):
    job_id = _job(cfg, _cause())
    torn = _quality(job_id, 1)
    torn.write_text('{"passed_over": "' + SIGNED, encoding="utf-8")
    shut = _quality(job_id, 2)
    shut.chmod(0)
    queue = review.queue_path(cfg)
    queue.parent.mkdir(parents=True)
    queue.write_bytes(b"not a database " + SIGNED.encode())
    summary = _run("--apply")
    assert summary["rewritten"] == 1
    assert (summary["places"]["acquired_quality"]["unread"], summary["unread"]) == (2, 3)
    assert IDENTIFIER in torn.read_text() and IDENTIFIER.encode() in queue.read_bytes()
    _code, words = drive_human(["repair", "records"])
    assert "3 files could not be read" in words
    assert "FAIL] records.count" in words


@pytest.mark.parametrize("key", ["review_queue", "job_queue", "acquired_quality"])
@pytest.mark.parametrize("mode", [0, 0o600])  # neither listed nor searched, and listed alone
def test_a_folder_that_cannot_be_entered_is_named_and_the_rest_is_counted(
    cfg, tmp_path, key, mode
):
    _everywhere(cfg)
    shut = config.state_path(key, cfg)
    shut.chmod(mode)
    try:
        summary = _run()
        _code, words = drive_human(["repair", "records"])
    finally:
        shut.chmod(0o700)
    assert summary["places"][key]["unread"] >= 1
    assert summary["holding"] == 4
    assert "could not be read" in words and str(tmp_path) not in words


def test_a_database_a_command_began_to_write_as_it_was_read_is_read_again(cfg, monkeypatch):
    _everywhere(cfg)
    before, rows, failed = _run(), record_cleanup._rows, []

    def torn_once(conn, spec):
        if not failed:
            failed.append(spec)
            raise sqlite3.DatabaseError("database disk image is malformed")
        return rows(conn, spec)

    monkeypatch.setattr(record_cleanup, "_rows", torn_once)
    assert _run()["places"] == before["places"] and failed


@pytest.mark.parametrize("name", ["tmpab12_cd3.tmp", ".beside.json.tmp", "record.json.tmp"])
def test_what_a_killed_write_left_is_counted_and_named(cfg, name):
    """A write killed before its rename leaves its bytes under a name of its own."""
    beside = _leftovers(cfg).with_name(name)
    beside.write_text(json.dumps({"why": SAID}), encoding="utf-8")
    inside = _quality("job-1", why="fine").with_name("tmpab12_cd4.tmp")
    inside.write_text(SAID, encoding="utf-8")
    places = _run("--apply")["places"]
    assert places[record_cleanup.TORN_FILES]["left"] == 1
    assert places["acquired_quality"]["left"] == 1
    _code, words = drive_human(["repair", "records"])
    assert "files a stopped write left behind: 1 record holds one" in words


def test_a_link_is_not_followed_and_is_said(cfg, tmp_path):
    elsewhere = tmp_path / "elsewhere"
    _document(elsewhere / "0.json", {"why": SAID})
    folder = _quality("job-1", why="fine").parent
    folder.with_name("job-2").symlink_to(elsewhere, target_is_directory=True)
    (folder / "1.json").symlink_to(elsewhere / "0.json")
    summary = _run("--apply")
    assert (summary["unopened"], summary["holding"]) == (2, 0)
    assert IDENTIFIER in (elsewhere / "0.json").read_text()


def test_a_linked_record_stays_a_link(cfg, tmp_path):
    path = _leftovers(cfg)
    kept = path.rename(tmp_path / "kept.json")
    path.symlink_to(kept)
    _run("--apply")
    assert path.is_symlink() and IDENTIFIER not in kept.read_text()


def test_half_a_character_does_not_stop_the_rest(cfg, tmp_path):
    _job(cfg, '{"message": "\\ud800 é ' + SAID + '"}')
    _job(cfg, _cause())
    assert _run("--apply")["rewritten"] == 2
    assert _holding(tmp_path) == []


def test_a_drive_that_is_away_is_said_and_never_read_as_clean(cfg, tmp_path):
    _job(cfg, _cause())
    (tmp_path / "library").rename(tmp_path / "elsewhere")
    summary = _run("--apply")
    assert summary["library_read"] is False and summary["rewritten"] == 1
    assert not (tmp_path / "library").exists()
    _code, words = drive_human(["repair", "records"])
    assert "the library's own records were not read" in words


# 5. What is never opened


def test_backups_the_rekordbox_database_and_music_are_left_byte_for_byte(cfg, tmp_path):
    _everywhere(cfg)
    said = SIGNED.encode()
    snapshot = config.state_path("snapshots", cfg) / "one" / "label_sync.json"
    live = Path(cfg.library.db_path)
    music = tmp_path / "library" / "Music" / "a.flac"
    copied = config.state_path("rehearsals", cfg) / "one" / "master.db"
    never = snapshot, live, live.with_name(live.name + "-wal"), music, copied
    for path in never:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(said)
        path.chmod(0)  # opened by nothing, or it would be counted as unread
    summary = _run("--apply")
    assert (summary["unread"], summary["holding"], summary["unopened"]) == (0, 0, 1)
    for path in never:
        path.chmod(0o600)
        assert path.read_bytes() == said


# 6. The refusals


def _refused(tmp_path) -> dict:
    before = _holding(tmp_path)
    envelope = _run("--apply", code=int(ExitCode.LIBRARY_BUSY))
    assert "nothing was rewritten" in envelope["cause"]["message"]
    assert _holding(tmp_path) == before
    return envelope


def test_it_refuses_while_a_job_runs(cfg, tmp_path):
    _everywhere(cfg)
    running = _job(cfg)
    with jobs.driver_lock(running):
        assert "a job is running" in _refused(tmp_path)["cause"]["message"]
        assert _run()["holding"] == 5, "the count alone does not wait"
    assert _run("--apply")["rewritten"] == 5


def test_it_refuses_while_the_job_a_quality_record_is_of_runs_again(cfg, tmp_path):
    job_id = _job(cfg)
    _ended(job_id)
    _quality(job_id)
    with jobs.driver_lock(job_id):
        _refused(tmp_path)


@pytest.mark.parametrize("key", ["label_sync", "sync_leftovers"])
def test_it_refuses_while_another_command_holds_a_record(cfg, tmp_path, key):
    _everywhere(cfg)
    with config.exclusive_lock(config.state_path(f"{key}_lock", cfg)):
        assert "another command holds" in _refused(tmp_path)["cause"]["message"]


@pytest.mark.parametrize("which", ["jobs", "review"])
def test_it_refuses_while_another_command_writes_a_database(cfg, tmp_path, monkeypatch, which):
    monkeypatch.setattr(record_cleanup, "BUSY_MS", 50)
    _everywhere(cfg)
    writer = sqlite3.connect(
        jobs.queue_path() if which == "jobs" else review.queue_path(cfg), isolation_level=None
    )
    writer.execute("BEGIN IMMEDIATE")
    try:
        _refused(tmp_path)
    finally:
        writer.close()


def test_a_held_lock_on_a_record_with_nothing_to_take_out_does_not_refuse(cfg):
    _job(cfg, _cause())
    with config.exclusive_lock(config.state_path("label_sync_lock", cfg)):
        assert _run("--apply")["rewritten"] == 1


def test_it_refuses_while_a_job_runs_though_the_job_database_cannot_be_read(cfg, tmp_path):
    _leftovers(cfg)
    queue = jobs.queue_path()
    config.mkdir_private(queue.parent)
    queue.write_bytes(b"not a database")
    with jobs.driver_lock("a-job"):
        _refused(tmp_path)
    assert _run("--apply")["rewritten"] == 1, "nothing runs, so the rest is cleaned"
    assert queue.read_bytes() == b"not a database"


def test_many_jobs_need_few_handles(cfg, tmp_path):
    """Every job's lock is asked, one at a time, whatever the number of jobs."""
    resource = pytest.importorskip("resource")
    many = 120
    for number in range(many):
        with jobs.driver_lock(f"job-{number}"):
            pass
        _quality(f"job-{number}")
    soft, hard = resource.getrlimit(resource.RLIMIT_NOFILE)
    opened = max(int(one) for one in os.listdir("/dev/fd"))
    resource.setrlimit(resource.RLIMIT_NOFILE, (min(opened + 40, soft), hard))
    try:
        assert _run("--apply")["rewritten"] == many
    finally:
        resource.setrlimit(resource.RLIMIT_NOFILE, (soft, hard))
    assert _holding(tmp_path) == []


def test_a_job_run_again_after_the_locks_were_asked_keeps_its_file(cfg, tmp_path, monkeypatch):
    path = _quality("job-1")
    _leftovers(cfg)
    before = path.read_bytes()
    monkeypatch.setattr(record_cleanup, "_refuse_while_a_job_runs", lambda: None)
    with jobs.driver_lock("job-1"):
        summary = _run("--apply")
    assert (summary["rewritten"], summary["rewritable"]) == (1, 1)
    assert path.read_bytes() == before


def test_a_lock_that_cannot_be_asked_for_is_not_called_a_running_command(cfg, tmp_path):
    _leftovers(cfg)
    lock = config.state_path("sync_leftovers_lock", cfg)
    lock.touch()
    before = _holding(tmp_path)
    lock.chmod(0)
    envelope = _run("--apply", code=int(ExitCode.PRECONDITION))
    assert "a lock could not be asked for" in envelope["cause"]["message"]
    assert str(tmp_path) not in json.dumps(envelope)
    lock.chmod(0o600)
    assert _holding(tmp_path) == before


def test_a_decision_store_is_written_under_its_own_lock(cfg, tmp_path):
    path = _document(config.state_path("declines", cfg), {"decisions": [{"payload": {"why": SAID}}]})
    lock = config.state_path("decision_store_locks", cfg) / "declines.lock"
    with config.exclusive_lock(lock):
        _refused(tmp_path)
    _run("--apply")
    assert json.loads(path.read_text()) == {"decisions": [{"payload": {"why": TOLD}}]}


# 7. A stop part way


def _readable(cfg, job_id: str) -> None:
    with jobs.open_store() as store:
        assert len(jobs.items(store, job_id)) == 2
    with review.open_store(cfg) as store:
        assert len(review.list_items(store)) == 1
    for path in (config.state_path("label_sync", cfg), config.state_path("sync_leftovers", cfg),
                 acquire_cli.quality_path(job_id, 0)):
        json.loads(path.read_text(encoding="utf-8"))


class Stopped(BaseException):
    """A kill, which nothing here may catch."""


@pytest.mark.parametrize("after", [0, 1, 2])
def test_a_stop_between_two_files_leaves_each_whole_and_a_second_run_finishes(
    cfg, tmp_path, monkeypatch, after
):
    job_id = _everywhere(cfg)
    write, done = config.atomic_write_bytes, []

    def stopping(payload, path, **kw):
        if len(done) == after:
            raise Stopped
        done.append(path)
        write(payload, path, **kw)

    with monkeypatch.context() as broken:
        broken.setattr(config, "atomic_write_bytes", stopping)
        with pytest.raises(Stopped):
            record_cleanup.clean(cfg, record_cleanup.census(cfg))
    _readable(cfg, job_id)
    assert _holding(tmp_path)
    assert _run("--apply")["holding"] == 0
    assert _holding(tmp_path) == []


def test_a_stop_inside_a_file_leaves_the_old_one(cfg, monkeypatch):
    path = _leftovers(cfg)
    before = path.read_bytes()

    def torn(*_):
        raise Stopped

    with monkeypatch.context() as broken:
        broken.setattr(os, "replace", torn)
        with pytest.raises(Stopped):
            record_cleanup.clean(cfg, record_cleanup.census(cfg))
    assert path.read_bytes() == before
    assert not [one.name for one in path.parent.iterdir() if one.suffix == ".tmp"]


@pytest.mark.parametrize("at", ["UPDATE", "VACUUM", "wal_checkpoint"])
def test_a_stop_inside_a_database_leaves_it_readable_and_a_second_run_finishes(
    cfg, tmp_path, monkeypatch, at
):
    job_id = _everywhere(cfg)
    rewrite = record_cleanup._rewrite_database

    class Breaking:
        def __init__(self, conn):
            object.__setattr__(self, "conn", conn)

        def __getattr__(self, name):
            return getattr(self.conn, name)

        def __setattr__(self, name, value):
            setattr(self.conn, name, value)

        def execute(self, statement, *values):
            if at in statement:
                raise Stopped
            return self.conn.execute(statement, *values)

    def broken(store, spec):
        store.conn = Breaking(store.conn)
        rewrite(store, spec)

    with monkeypatch.context() as patched:
        patched.setattr(record_cleanup, "_rewrite_database", broken)
        with pytest.raises(Stopped):
            record_cleanup.clean(cfg, record_cleanup.census(cfg))
    _readable(cfg, job_id)
    assert _run("--apply")["holding"] == 0
    assert _holding(tmp_path) == []


def test_a_file_that_cannot_be_written_is_told_and_the_rest_is_cleaned(cfg, monkeypatch):
    _everywhere(cfg)
    write = config.atomic_write_bytes
    label = config.state_path("label_sync", cfg)

    def full(payload, path, **kw):
        if path == label:
            raise OSError(28, "No space left on device", str(path))
        write(payload, path, **kw)

    monkeypatch.setattr(config, "atomic_write_bytes", full)
    code, envelope = drive(["repair", "records", "--apply"])
    assert code == 0 and IDENTIFIER not in json.dumps(envelope)
    summary = envelope["data"]["summary"]
    assert (summary["rewritten"], summary["rewritable"]) == (4, 1)
    (row,) = [one for one in envelope["data"]["checks"] if one["key"] == "records.label_sync"]
    assert row["status"] == "fail" and "could not be rewritten" in row["detail"]


# 8. A second run


def test_a_second_run_after_a_full_one_writes_nothing(cfg, tmp_path):
    _everywhere(cfg)
    _run("--apply")
    roots = config.installation_state_dir(), tmp_path

    def seen() -> Counter:
        return Counter(
            (str(path), path.stat().st_ino, path.stat().st_mtime_ns)
            for root in roots for path in _every(root) if path not in roots
        )

    before = seen()
    summary = _run("--apply")
    assert summary["rewritten"] == 0
    assert seen() == before
