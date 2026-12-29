"""U1237: no guarded write lands while a backup copies the database, and a copy of a
database that moved is not a good backup.

One advisory lock beside the library, held alone by a backup's database portion and
shared by every guarded write. Driven on a scratch library with a stand in rclone;
the holders that must die are real processes. D1 applies.
"""

from __future__ import annotations

import contextlib
import dataclasses
import json
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone

import pytest

from cratekit.backup import cli as backup_cli
from cratekit.cli import exit_codes as reservations
from cratekit.core import backup_facts, backup_lock, config, jobs, session, session_holders
from cratekit.core.cause import CratekitError
from cratekit.core.exit_codes import ExitCode, Remedy
from cratekit.modules.tools import backup, backup_alone, backup_record
from tests.test_backup_cli import _drive, _driven_ok, _queued_id
from tests.test_backup_cli import _nothing_is_running as _nothing_is_running  # noqa: PLC0414
from tests.test_backup_cli import cfg as cfg  # noqa: PLC0414
from tests.test_backup_cli import rclone as rclone  # noqa: PLC0414
from tests.test_write_session import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_write_session import acknowledge, open_gates

MOMENT = datetime(2026, 12, 29, 12, 0, 0, tzinfo=timezone.utc)
DATABASE, FILES = backup_facts.Portion.DATABASE, backup_facts.Portion.FILES
RECOVERY = session.Intent.RECOVERY


@pytest.fixture(autouse=True)
def _rclone_answers(rclone):
    return rclone


@pytest.fixture
def short(monkeypatch):
    """A backup that waits a fifth of a second."""
    monkeypatch.setattr(backup_alone, "WAIT_SECONDS", 0.2)
    monkeypatch.setattr(backup_alone, "POLL_SECONDS", 0.05)


def _write(cfg, **arguments):
    """One guarded session, its body doing nothing."""
    return session.assert_gates(cfg, workflow="a-write", **open_gates(cfg), **arguments)


def _refused(cfg, **arguments):
    with pytest.raises(CratekitError) as caught, _write(cfg, **arguments):
        pytest.fail("the write was let in")
    return caught.value.cause


def _run(cfg, *, portion=DATABASE, runner=None, payload=None, **arguments):
    return backup_cli.perform_backup(
        payload or {}, portion=portion, cfg=cfg, now=MOMENT, process_lister=lambda: (),
        runner=runner or (lambda command: backup.CommandResult(returncode=0)),
        read_back=False, **arguments,
    )


def _during(act, label=backup.SNAPSHOT_DATABASE):
    """A runner that does ``act`` once, as the command ``label`` names runs."""
    done = []

    def runner(command):
        if command.label == label and not done:
            done.append(True)
            act()
        return backup.CommandResult(returncode=0)

    runner.done = done
    return runner


def _age(cfg, portion=DATABASE):
    fact = backup_facts.read_facts(cfg).get(portion)
    return None if fact is None else fact.completed_at


# A write beside a backup


def test_a_write_during_a_database_portion_is_refused_by_name_and_writes_nothing(cfg):
    acknowledge(cfg)
    met = []

    def write():
        met.append(_refused(cfg, keep=session.Keep.RECORD))

    _run(cfg, runner=_during(write), outcome_to=("job-7", "database"))
    (cause,) = met
    assert cause.reason == "database-backup-running" and cause.code is ExitCode.LIBRARY_BUSY
    assert cause.retryable and cause.remediation.remedy is Remedy.WAIT_FOR_HOLDER
    assert cause.detail["job_id"] == "job-7"
    assert "job-7" in cause.message and "crate job show job-7" in cause.message
    assert "nothing was written" in cause.message
    assert session.records(cfg) == (), "a refused write left a session record"
    # The backup it met is good, and the next write goes on.
    assert _age(cfg) == MOMENT
    with _write(cfg):
        pass


def test_the_last_command_of_the_portion_still_holds_a_write_off(cfg):
    acknowledge(cfg)
    met = []
    _run(cfg, runner=_during(lambda: met.append(_refused(cfg)), backup.SNAPSHOT_IDENTITY))
    assert [cause.reason for cause in met] == ["database-backup-running"]


def test_a_write_during_a_files_portion_goes_on(cfg):
    acknowledge(cfg)
    runner = _during(lambda: _write(cfg).__enter__(), backup.MIRROR)
    _run(cfg, portion=FILES, runner=runner)
    assert runner.done and _age(cfg, FILES) == MOMENT


def test_a_rehearsed_backup_holds_no_write_off(cfg):
    acknowledge(cfg)
    entered = []

    def write():
        with _write(cfg):
            entered.append(True)

    _run(cfg, runner=_during(write), payload={backup_cli.DRY_RUN: True})
    assert entered == [True]


def test_the_queued_job_names_itself_to_the_write_it_refuses(cfg, monkeypatch):
    acknowledge(cfg)
    job = _queued_id("--only", "database")
    met = []
    monkeypatch.setattr(
        backup, "subprocess_runner", _during(lambda: met.append(_refused(cfg)))
    )
    _driven_ok(["backup", "run", "--job", job])
    assert [cause.detail["job_id"] for cause in met] == [job]


def test_a_rehearsal_on_a_copy_is_not_refused_beside_the_backup_of_the_library(cfg, tmp_path):
    root = tmp_path / "copy"
    (root / "db").mkdir(parents=True)
    copied = dataclasses.replace(
        cfg, library=dataclasses.replace(cfg.library, root=root, db_path=root / "db" / "master.db")
    )
    copied.library.db_path.write_bytes(b"a copy")
    acknowledge(copied)
    entered = []

    def rehearse():
        with _write(copied):
            entered.append(True)

    _run(cfg, runner=_during(rehearse))
    assert entered == [True] and _age(cfg) == MOMENT


def test_a_lock_that_cannot_be_opened_refuses_a_write_and_never_a_recovery(cfg, monkeypatch):
    acknowledge(cfg)
    real = config.lock_now

    def sealed(path, **how):
        if path.name == "database-backup.lock":
            raise PermissionError(13, "denied", str(path))
        return real(path, **how)

    monkeypatch.setattr(config, "lock_now", sealed)
    with pytest.raises(PermissionError), _write(cfg):
        pytest.fail("the write was let in")
    with _write(cfg, intent=RECOVERY):
        pass


# A recovery


def test_a_recovery_goes_on_beside_a_backup_which_then_is_no_good_backup(cfg):
    acknowledge(cfg)
    database = config.state_path("rekordbox_db", cfg)
    _run(cfg)
    before = _age(cfg)

    def restore():
        with _write(cfg, intent=RECOVERY):
            database.write_bytes(b"put back by a restore")

    database.write_bytes(b"changed since the last backup")
    with pytest.raises(CratekitError) as caught:
        _run(cfg, runner=_during(restore))
    assert caught.value.cause.reason == "backup-database-changed"
    assert _age(cfg) == before == MOMENT


def test_a_backup_waits_for_a_recovery_under_way(cfg, short):
    acknowledge(cfg)
    with _write(cfg, intent=RECOVERY), pytest.raises(CratekitError) as caught:
        _run(cfg)
    assert caught.value.cause.reason == "session-lock-held"


# A backup beside a write


def test_a_backup_asked_for_during_a_write_waits_then_says_so_with_nothing_sent(cfg, short):
    acknowledge(cfg)
    sent = []
    with _write(cfg), pytest.raises(CratekitError) as caught:
        _run(cfg, runner=lambda command: sent.append(command))
    cause = caught.value.cause
    assert cause.reason == "session-lock-held" and cause.retryable
    assert cause.remediation.remedy is Remedy.WAIT_FOR_HOLDER
    assert "a write to this library was still under way" in cause.message
    assert "The last backup's age stands" in cause.message
    assert sent == [] and _age(cfg) is None


def test_the_wait_is_bounded_and_short(cfg, monkeypatch):
    acknowledge(cfg)
    slept = []
    monkeypatch.setattr(backup_alone.time, "sleep", slept.append)
    with _write(cfg), pytest.raises(CratekitError):
        _run(cfg)
    assert sum(slept) == backup_alone.WAIT_SECONDS == 120.0


def test_a_backup_runs_once_the_write_it_waited_for_ends_and_copies_what_it_left(cfg, monkeypatch):
    acknowledge(cfg)
    database = config.state_path("rekordbox_db", cfg)
    writing = _write(cfg)
    writing.__enter__()

    def ends(_seconds):
        # The write commits and ends while the backup waits.
        database.write_bytes(b"what the write left")
        writing.__exit__(None, None, None)

    monkeypatch.setattr(backup_alone.time, "sleep", ends)
    copied = []
    _run(cfg, runner=_during(lambda: copied.append(database.read_bytes())))
    assert copied == [b"what the write left"] and _age(cfg) == MOMENT


def test_a_second_backup_of_the_database_waits_for_the_first_and_never_blames_a_write(cfg, short):
    met = []

    def second():
        with pytest.raises(CratekitError) as caught:
            _run(cfg)
        met.append(caught.value.cause)

    _run(cfg, runner=_during(second))
    assert [cause.reason for cause in met] == ["session-lock-held"]
    assert "another backup of this database" in met[0].message


def test_a_dead_writes_words_are_never_blamed_for_a_backup_in_the_way(cfg, short):
    lock = session.lock_path(cfg)
    lock.parent.mkdir(parents=True, exist_ok=True)
    lock.write_text(json.dumps({"holder": session_holders.current_holder().to_json()}))
    for held, said in ((backup_lock.held_by_write(cfg), "a write to this library"),
                       (backup_alone.held(cfg, job_id="job-1"), "another backup of this")):
        with held, pytest.raises(CratekitError) as caught:
            _run(cfg)
        assert said in caught.value.cause.message


def test_a_library_that_is_not_there_gains_no_folder_and_is_refused_as_before(cfg, tmp_path):
    gone = dataclasses.replace(
        cfg, library=dataclasses.replace(
            cfg.library, root=tmp_path / "away", db_path=tmp_path / "away" / "master.db")
    )
    with pytest.raises(CratekitError) as caught:
        _run(gone)
    assert caught.value.cause.reason == "database-absent"
    with backup_lock.held_by_write(gone):
        pass
    assert not (tmp_path / "away").exists()


def test_a_folder_that_refuses_the_lock_file_is_never_read_as_a_write_under_way(cfg, monkeypatch):
    def sealed(self, *_args, **_kwargs):
        raise PermissionError(13, "denied", str(self))

    monkeypatch.setattr(type(config.state_path("session_lock", cfg)), "touch", sealed)
    with pytest.raises(PermissionError):
        _run(cfg)


# A holder that dies, and two that meet


HOLDER = """
import sys, time
from pathlib import Path
from cratekit.core import config
if sys.argv[2] == "backup":
    held = config.lock_within(Path(sys.argv[1]), wait_s=1, poll_s=0.1, sleep=time.sleep)
    assert held.__enter__()
    Path(sys.argv[1]).write_text('{"job_id": "job-dead", "pid": 1}')
else:
    handle, had = config.lock_now(Path(sys.argv[1]), shared=True)
    assert had
print("held", flush=True)
time.sleep(60)
"""


@contextlib.contextmanager
def _another_process(cfg, kind: str):
    path = config.state_path(backup_lock.STATE_KEY, cfg)
    held = subprocess.Popen(
        [sys.executable, "-c", HOLDER, str(path), kind], stdout=subprocess.PIPE, text=True
    )
    try:
        assert held.stdout.readline() == "held\n"
        yield held
    finally:
        held.kill()
        held.wait()
        held.stdout.close()


def test_a_backup_killed_as_it_copies_blocks_no_write_once_it_is_gone(cfg):
    acknowledge(cfg)
    with _another_process(cfg, "backup") as job:
        assert _refused(cfg).detail["job_id"] == "job-dead"
        job.kill()
        job.wait()
        # Its words are still in the file, and nobody cleared them.
        assert "job-dead" in config.state_path(backup_lock.STATE_KEY, cfg).read_text()
        with _write(cfg):
            pass


def test_a_recovery_goes_on_over_the_words_a_dead_backup_left_and_holds_the_next_off(cfg, short):
    with _another_process(cfg, "backup") as job:
        job.kill()
        job.wait()
    path = config.state_path(backup_lock.STATE_KEY, cfg)
    assert "job-dead" in path.read_text()
    with backup_lock.held_by_write(cfg, recovery=True):
        with pytest.raises(CratekitError):
            _run(cfg)
    _run(cfg)
    assert _age(cfg) == MOMENT


def test_a_write_killed_part_way_blocks_no_backup_once_it_is_gone(cfg, short):
    with _another_process(cfg, "write") as write:
        with pytest.raises(CratekitError):
            _run(cfg)
        write.kill()
        write.wait()
        _run(cfg)
    assert _age(cfg) == MOMENT


def test_writes_and_backups_that_meet_are_never_in_together_and_never_wait_for_ever(cfg, monkeypatch):
    """Four writers and two backups hammer one lock: none overlap, and all of them end."""
    monkeypatch.setattr(backup_alone, "WAIT_SECONDS", 0.3)
    monkeypatch.setattr(backup_alone, "POLL_SECONDS", 0.01)
    inside, clashes, ran = set(), [], {"write": 0, "backup": 0}
    guard = threading.Lock()
    until = time.monotonic() + 2

    def goes(kind: str, take):
        while time.monotonic() < until:
            with contextlib.suppress(CratekitError), take():
                me = (kind, threading.get_ident())
                with guard:
                    inside.add(me)
                    kinds = {one for one, _ in inside}
                    if "backup" in kinds and len(inside) > 1:
                        clashes.append(sorted(kinds))
                    ran[kind] += 1
                time.sleep(0.002)
                with guard:
                    inside.discard(me)
            time.sleep(0.002)

    threads = [
        threading.Thread(target=goes, args=("write", lambda: backup_lock.held_by_write(cfg)), daemon=True)
        for _ in range(4)
    ] + [
        threading.Thread(
            target=goes, args=("backup", lambda: backup_alone.held(cfg, job_id=None)), daemon=True)
        for _ in range(2)
    ]
    for one in threads:
        one.start()
    for one in threads:
        one.join(timeout=20)
    assert not any(one.is_alive() for one in threads)
    assert clashes == [] and ran["write"] and ran["backup"], ran


# A database that moved under its copy


@pytest.mark.parametrize("label", [backup.SNAPSHOT_DATABASE, backup.SNAPSHOT_IDENTITY])
def test_a_database_changed_as_it_is_copied_publishes_no_age_and_the_last_stands(cfg, label):
    database = config.state_path("rekordbox_db", cfg)
    _run(cfg)
    before, record = _age(cfg), backup_record.read_fingerprint()
    assert before is not None and record is not None
    database.write_bytes(b"changed since the last backup")
    with pytest.raises(CratekitError) as caught:
        _run(cfg, runner=_during(lambda: database.write_bytes(b"torn"), label))
    cause = caught.value.cause
    assert cause.reason == "backup-database-changed"
    assert cause.remediation == reservations.remediation_for("backup-database-changed")
    assert "the database changed while it was copied" in cause.message
    assert "rekordbox and its agent have quit" not in cause.message
    assert "The last backup's age stands" in cause.message
    assert _age(cfg) == before


def test_a_database_that_could_not_be_read_as_planned_is_not_called_unchanged(cfg, monkeypatch):
    real = backup_record.database_fingerprint
    monkeypatch.setattr(backup_record, "database_fingerprint", lambda files, folders: None)
    plan = backup.plan_backup(
        cfg, now=MOMENT, process_lister=lambda: (), only=DATABASE, settings_dirs=(),
        runner=lambda command: backup.CommandResult(returncode=0),
    )
    monkeypatch.setattr(backup_record, "database_fingerprint", real)
    outcome = backup.run_backup(
        cfg, plan, runner=lambda command: backup.CommandResult(returncode=0), now=MOMENT)
    (portion,) = outcome.portions
    assert not portion.ran and portion.refusal is backup.Refusal.DATABASE_CHANGED
    assert "could not be read" in portion.detail and _age(cfg) is None


# What the lock leaves behind


def test_the_lock_a_backup_names_itself_in_is_no_change_to_the_next_files_backup(cfg):
    _run(cfg, portion=FILES)
    _run(cfg)
    lock = config.state_path(backup_lock.STATE_KEY, cfg)
    assert lock.read_text() == "", "a later backup would be named as this one"
    assert lock.stat().st_mode & 0o777 == 0o600
    report = _run(cfg, portion=FILES)
    assert [one["kind"] for one in report["portions"]] == ["skipped"], report


def test_the_two_halves_name_one_lock_and_the_drive_queues_as_before(cfg):
    assert backup_alone.STATE_KEY == backup_lock.STATE_KEY
    code, _queued = _drive(["backup", "run", "--only", "database"])
    assert code == int(ExitCode.OK)
    with jobs.open_store() as store:
        assert len(jobs.list_jobs(store)) == 1
