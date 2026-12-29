"""U1102: one portion alone, a database copy stopped when rekordbox opens, the figures
each portion records, and the remote's dated snapshots rotated by U1101's rule.

The menu bar app backs the database up when rekordbox quits and the files on a
schedule, each through ``crate backup run --only``; the Swift side is proven by
the app's own tests. Everything here runs over stand ins: an rclone that answers,
a process table that names nothing or names rekordbox. No name here is a real
volume, person or remote account (D1).
"""

from __future__ import annotations

import json
import sys
import time
from dataclasses import replace
from datetime import datetime, timedelta, timezone

import pytest

from cratekit.backup import cli as backup_cli
from cratekit.backup import prune_cli
from cratekit.cli import doctor_backup, status_glance
from cratekit.core import backup_facts, config, jobs
from cratekit.core.cause import CratekitError
from cratekit.core.exit_codes import ExitCode
from cratekit.modules.tools import backup, backup_record, backup_rotation, backup_watch
from tests import _mounts
from tests.test_backup_cli import _drive, _driven_ok, _queued_id
from tests.test_backup_cli import _nothing_is_running as _nothing_is_running  # noqa: PLC0414
from tests.test_backup_cli import cfg as cfg  # noqa: PLC0414
from tests.test_backup_cli import rclone as rclone  # noqa: PLC0414

MOMENT = datetime(2026, 12, 20, 12, 0, 0, tzinfo=timezone.utc)
VOLUME = "f1e2-d3c4"


@pytest.fixture(autouse=True)
def _rclone_answers(rclone):
    """The stand in rclone on every test, so a plan finds the program it names."""
    return rclone


def _log(rclone) -> list[str]:
    return rclone.read_text().splitlines() if rclone.exists() else []


def _items(job_id: str) -> list[str]:
    with jobs.open_store() as store:
        return [item.item_id for item in jobs.items(store, job_id)]


# --only


@pytest.mark.parametrize("portion", ["files", "database"])
def test_one_portion_alone_queues_that_portions_item_and_publishes_only_its_age(
    cfg, rclone, portion
):
    job = _queued_id("--only", portion)
    assert _items(job) == [portion]
    _driven_ok(["backup", "run", "--job", job])
    ages = {str(entry.portion): entry for entry in backup_facts.ages(cfg)}
    other = "database" if portion == "files" else "files"
    assert ages[portion].state is backup_facts.AgeState.KNOWN
    assert ages[other].state is backup_facts.AgeState.NEVER_RECORDED


def test_the_files_portion_alone_never_touches_the_database(cfg, rclone):
    _driven_ok(["backup", "run", "--job", _queued_id("--only", "files")])
    database = str(config.state_path("rekordbox_db", cfg))
    calls = _log(rclone)
    assert calls, "the stand in rclone ran nothing"
    assert not [line for line in calls if database in line or "database-snapshots" in line]


def test_the_portion_is_frozen_only_when_named_and_the_resume_rebuilds_it():
    assert backup_cli.ONLY not in backup_cli.frozen_payload(False)
    payload = backup_cli.frozen_payload(False, only="database")
    assert payload[backup_cli.ONLY] == "database"

    class Job:
        job_id = "job-1"

    Job.payload = payload
    assert backup_cli.backup_argv(Job) == ["backup", "run", "--only", "database", "--job", "job-1"]
    Job.payload = backup_cli.frozen_payload(False)
    assert "--only" not in backup_cli.backup_argv(Job)
    assert backup_cli.backup_items() == ("files", "database")
    assert backup_cli.backup_items("files") == ("files",)


# The database copy stopped when rekordbox opens


def _lister(opens_after: int):
    """A process scan naming nothing for ``opens_after`` reads, then rekordbox."""
    reads = {"n": 0}

    def lister():
        reads["n"] += 1
        return ("rekordbox",) if reads["n"] > opens_after else ()

    lister.reads = reads  # type: ignore[attr-defined]
    return lister


def _database_plan(cfg, lister):
    return backup.plan_backup(
        cfg, now=MOMENT, process_lister=lister, only=backup_facts.Portion.DATABASE,
        settings_dirs=(), runner=lambda command: backup.CommandResult(returncode=0),
    )


def _recording(on_copy=None):
    seen: list[backup.Command] = []

    def runner(command: backup.Command) -> backup.CommandResult:
        seen.append(command)
        if on_copy is not None and command.label == backup.SNAPSHOT_DATABASE:
            on_copy()
        return backup.CommandResult(returncode=0)

    runner.seen = seen  # type: ignore[attr-defined]
    return runner


def test_rekordbox_opening_during_the_copy_stops_the_portion_before_its_marker(cfg):
    # One read for the plan, one before the copy; the read after it sees rekordbox.
    lister = _lister(opens_after=2)
    plan = _database_plan(cfg, lister)
    runner = _recording()
    outcome = backup.run_backup(cfg, plan, runner=runner, now=MOMENT)
    (portion,) = outcome.portions
    assert not portion.ran and portion.refusal is backup.Refusal.REKORDBOX_RUNNING
    assert "stopped before it finished" in portion.detail
    assert "not marked as this library's" in portion.detail
    labels = [command.label for command in runner.seen]
    assert backup.SNAPSHOT_DATABASE in labels
    assert backup.SNAPSHOT_IDENTITY not in labels
    assert backup_facts.ages(cfg)[1].state is backup_facts.AgeState.NEVER_RECORDED
    assert backup_record.read_fingerprint() is None


def test_a_database_changed_during_the_copy_is_stopped_before_its_marker(cfg):
    database = config.state_path("rekordbox_db", cfg)
    plan = _database_plan(cfg, lambda: ())
    runner = _recording(on_copy=lambda: database.write_bytes(b"written while copied"))
    outcome = backup.run_backup(cfg, plan, runner=runner, now=MOMENT)
    (portion,) = outcome.portions
    # U1237: its own reason, since rekordbox was closed throughout.
    assert portion.refusal is backup.Refusal.DATABASE_CHANGED
    assert "changed while it was copied" in portion.detail
    assert backup.SNAPSHOT_IDENTITY not in [command.label for command in runner.seen]
    assert backup_facts.read_facts(cfg) == {}


def test_a_copy_left_alone_is_marked_and_published(cfg):
    plan = _database_plan(cfg, lambda: ())
    runner = _recording()
    outcome = backup.run_backup(cfg, plan, runner=runner, now=MOMENT)
    assert outcome.portions[0].ran
    assert backup.SNAPSHOT_IDENTITY in [command.label for command in runner.seen]
    assert backup_facts.Portion.DATABASE in backup_facts.read_facts(cfg)


def test_a_rehearsal_is_never_stopped_by_the_watch(cfg):
    plan = _database_plan(cfg, _lister(opens_after=1))
    outcome = backup.run_backup(cfg, plan, runner=_recording(), now=MOMENT, dry_run=True)
    assert outcome.portions[0].ran


def test_the_narrowed_run_refuses_by_rekordbox_running(cfg, rclone):
    with pytest.raises(CratekitError) as caught:
        backup_cli.perform_backup(
            {}, portion=backup_facts.Portion.DATABASE, cfg=cfg, now=MOMENT,
            process_lister=_lister(opens_after=2), runner=_recording(), read_back=False,
        )
    assert caught.value.cause.reason == str(backup.Refusal.REKORDBOX_RUNNING)


def test_the_watch_stops_a_running_command_when_rekordbox_opens():
    command = backup.Command(label="t", argv=(sys.executable, "-c", "import time; time.sleep(30)"))
    began = time.monotonic()
    result = backup_watch.run_watched(command, _lister(opens_after=1), every=0.1)
    assert time.monotonic() - began < 15
    assert result.returncode != 0
    assert backup_watch.STOPPED in result.stderr


def test_the_watch_runs_a_command_through_with_rekordbox_gone():
    command = backup.Command(
        label="t", argv=(sys.executable, "-c", "import sys; sys.stdout.write(sys.stdin.read())"),
        feed="one\ntwo\n",
    )
    result = backup_watch.run_watched(command, lambda: (), every=0.1)
    assert (result.returncode, result.stdout) == (0, "one\ntwo\n")
    assert backup_watch.STOPPED not in result.stderr


def test_only_the_real_runner_is_replaced_by_the_watched_one():
    stand_in = _recording()
    assert backup_watch.watched_runner(stand_in, None) is stand_in
    assert backup_watch.watched_runner(backup.subprocess_runner, None) is not backup.subprocess_runner


def test_the_real_runner_is_stopped_end_to_end(cfg, monkeypatch, tmp_path):
    program = tmp_path / "slow-rclone"
    program.write_text(
        "#!/bin/sh\n"
        'case "$1" in copy) exec sleep 30 ;; esac\n'
        "exit 0\n"
    )
    program.chmod(0o755)
    monkeypatch.setenv("CRATEKIT_BIN_RCLONE", str(program))
    monkeypatch.setattr(backup_watch, "WATCH_EVERY", 0.1)
    began = time.monotonic()
    with pytest.raises(CratekitError) as caught:
        backup_cli.perform_backup(
            {}, portion=backup_facts.Portion.DATABASE, cfg=cfg,
            process_lister=_lister(opens_after=2), runner=backup.subprocess_runner,
            read_back=False,
        )
    assert time.monotonic() - began < 20
    assert caught.value.cause.reason == str(backup.Refusal.REKORDBOX_RUNNING)
    assert backup_facts.read_facts(cfg) == {}


# The figures


def _stats(transfers: int, size: int) -> str:
    return json.dumps({"level": "notice", "msg": "totals", "stats": {
        "transfers": transfers, "bytes": size, "checks": 0,
    }})


def test_the_database_portion_records_its_seconds_files_and_bytes(cfg):
    plan = _database_plan(cfg, lambda: ())

    def runner(command):
        if command.label == backup.SNAPSHOT_DATABASE:
            return backup.CommandResult(returncode=0, stderr=_stats(1, 2_500_000))
        return backup.CommandResult(returncode=0)

    backup.run_backup(cfg, plan, runner=runner, now=MOMENT)
    said = backup_facts.figures(backup_facts.read_facts(cfg)[backup_facts.Portion.DATABASE].summary)
    assert said["sent"] == 1 and said["sent_bytes"] == 2_500_000
    assert isinstance(said["seconds"], float)


def test_a_copy_that_logged_no_totals_records_no_count_rather_than_zero(cfg):
    backup.run_backup(cfg, _database_plan(cfg, lambda: ()), runner=_recording(), now=MOMENT)
    summary = backup_facts.read_facts(cfg)[backup_facts.Portion.DATABASE].summary
    assert "sent" not in summary and "sent_bytes" not in summary


def test_every_database_copy_logs_rclones_totals(cfg):
    plan = _database_plan(cfg, lambda: ())
    copies = [c for c in plan.portions[0].commands if c.label == backup.SNAPSHOT_DATABASE]
    assert copies and all("--use-json-log" in command.argv for command in copies)


def test_doctor_and_the_glance_say_the_last_runs_figures(cfg, monkeypatch):
    _mounts.recorded_volume(monkeypatch, cfg.library.root, cfg.library.volume_id)
    backup_facts.record(
        cfg, backup_facts.Portion.FILES, completed_at=MOMENT, destination="remote:mirror",
        kind=backup_facts.KIND_FULL, summary={"seconds": 7200.0, "sent": 12, "sent_bytes": 3_400_000_000},
    )
    (files, _database) = backup_facts.ages(cfg, now=MOMENT + timedelta(hours=1))
    said = doctor_backup._by_kind(files)
    assert "in 7200 seconds, sending 12 files (3.4 GB)" in said
    glance = status_glance.backup(cfg, MOMENT + timedelta(hours=1))
    assert glance["files"]["last_run"] == {"seconds": 7200, "sent": 12, "sent_bytes": 3_400_000_000}
    assert glance["database"]["last_run"] == {"seconds": None, "sent": None, "sent_bytes": None}


def test_a_count_is_said_only_where_one_was_recorded():
    assert backup_facts.sent(None) == ""
    assert backup_facts.sent({"sent": True}) == ""
    assert backup_facts.sent({"sent": 1}) == ", sending 1 file"
    assert backup_facts.sent({"sent": 2, "sent_bytes": 999}) == ", sending 2 files (999 bytes)"


# The rotation


def _listing(*stamps: str, unmarked: tuple[str, ...] = (), other: tuple[str, ...] = ()) -> str:
    lines = []
    for stamp in stamps:
        lines += [f"{stamp}/", f"{stamp}/db/", f"{stamp}/library-volume.{VOLUME}"]
    for stamp in unmarked:
        lines += [f"{stamp}/", f"{stamp}/db/"]
    for stamp in other:
        lines += [f"{stamp}/", f"{stamp}/library-volume.another-volume"]
    return "\n".join(lines) + "\n"


def _stamp(days_ago: float) -> str:
    return backup.stamp_for(MOMENT - timedelta(days=days_ago))


def _remote(listing: str, *, list_code: int = 0, purge_code: int = 0):
    seen: list[backup.Command] = []

    def runner(command):
        seen.append(command)
        if command.label == backup_rotation.LIST_ROTATION:
            return backup.CommandResult(returncode=list_code, stdout=listing, stderr="refused")
        return backup.CommandResult(returncode=purge_code)

    runner.seen = seen  # type: ignore[attr-defined]
    return runner


def _purged(runner) -> list[str]:
    return [
        command.argv[-1].rsplit("/", 1)[-1]
        for command in runner.seen if command.label == backup_rotation.PRUNE_SNAPSHOT
    ]


def test_the_rule_keeps_the_newest_five_and_every_one_under_thirty_days(cfg):
    old = [_stamp(days) for days in (40, 50, 60, 70, 80, 90, 100)]
    young = [_stamp(days) for days in (1, 29)]
    runner = _remote(_listing(*old, *young, unmarked=(_stamp(200),), other=(_stamp(300),)))
    plan, _ = backup_rotation.rotation_plan(cfg, runner=runner, now=MOMENT)
    kept = {entry.stamp for entry in plan.keeping}
    # Two young ones, then the three newest of the old reach five.
    assert kept == {*young, *old[:3]}
    assert [entry.stamp for entry in plan.deleting] == old[3:]
    assert [entry.stamp for entry in plan.unmarked] == [_stamp(200)]
    assert [entry.stamp for entry in plan.others] == [_stamp(300)]


def test_the_newest_five_are_kept_however_old(cfg):
    old = [_stamp(days) for days in (100, 200, 300, 400, 500, 600)]
    plan, _ = backup_rotation.rotation_plan(cfg, runner=_remote(_listing(*old)), now=MOMENT)
    assert [entry.stamp for entry in plan.keeping] == old[:5]
    assert [entry.stamp for entry in plan.deleting] == old[5:]


def test_a_listing_that_failed_deletes_nothing(cfg):
    runner = _remote(_listing(*[_stamp(d) for d in range(40, 50)]), list_code=1)
    plan, _ = backup_rotation.rotation_plan(cfg, runner=runner, now=MOMENT)
    assert not plan.listed and not plan.deleting
    ran, warning = backup_rotation.rotate_after_backup(cfg, runner=runner, now=MOMENT)
    assert warning["code"] == backup_rotation.ROTATION_LISTING_FAILED
    assert _purged(runner) == []


def test_a_root_never_written_is_empty_not_unlisted(cfg):
    runner = _remote("", list_code=backup.RCLONE_DIRECTORY_NOT_FOUND)
    plan, _ = backup_rotation.rotation_plan(cfg, runner=runner, now=MOMENT)
    assert plan.listed and plan.keeping == ()


def test_the_automatic_rotation_deletes_only_snapshots_taken_since_the_floor(cfg):
    floor = MOMENT - timedelta(days=60)
    stamps = [_stamp(days) for days in (1, 2, 3, 4, 5, 45, 50, 70, 80)]
    runner = _remote(_listing(*stamps))
    _ran, warning = backup_rotation.rotate_after_backup(cfg, runner=runner, now=MOMENT, floor=floor)
    assert warning is None
    assert _purged(runner) == [_stamp(45), _stamp(50)]


def test_the_rotation_never_raises_and_says_why(cfg):
    def runner(command):
        raise RuntimeError("the remote fell over")

    _ran, warning = backup_rotation.rotate_after_backup(cfg, runner=runner, now=MOMENT)
    assert warning["code"] == backup_rotation.ROTATION_FAILED


def test_a_purge_that_failed_is_said_and_the_backup_stands(cfg):
    runner = _remote(_listing(*[_stamp(d) for d in (1, 2, 3, 4, 5, 40)]), purge_code=1)
    floor = MOMENT - timedelta(days=60)
    _ran, warning = backup_rotation.rotate_after_backup(cfg, runner=runner, now=MOMENT, floor=floor)
    assert warning["code"] == backup_rotation.ROTATION_PURGE_FAILED


def test_a_library_with_no_volume_owns_no_snapshot(cfg):
    unnamed = replace(cfg, library=replace(cfg.library, volume_id=None))
    plan, _ = backup_rotation.rotation_plan(
        unnamed, runner=_remote(_listing(*[_stamp(d) for d in range(40, 50)])), now=MOMENT
    )
    assert plan.deleting == ()


def _snapshot_run(cfg, listing: str, *, dry_run=False, marker_code=0):
    plan = _database_plan(cfg, lambda: ())
    seen: list[backup.Command] = []

    def runner(command):
        seen.append(command)
        if command.label == backup_rotation.LIST_ROTATION:
            return backup.CommandResult(returncode=0, stdout=listing)
        if command.label == backup.SNAPSHOT_IDENTITY:
            return backup.CommandResult(returncode=marker_code)
        return backup.CommandResult(returncode=0)

    outcome = backup.run_backup(
        cfg, plan, runner=runner, now=datetime.now(timezone.utc), dry_run=dry_run
    )
    return outcome, [command.label for command in seen]


def test_a_completed_snapshot_rotates_after_its_age_is_published(cfg, monkeypatch):
    monkeypatch.setattr(backup_rotation, "ROTATION_FLOOR", datetime(2000, 1, 1, tzinfo=timezone.utc))
    now = datetime.now(timezone.utc)
    stamps = [backup.stamp_for(now - timedelta(days=days)) for days in (1, 2, 3, 4, 5, 40)]
    outcome, labels = _snapshot_run(cfg, _listing(*stamps))
    assert outcome.portions[0].ran
    assert labels.count(backup_rotation.PRUNE_SNAPSHOT) == 1
    assert labels.index(backup_rotation.LIST_ROTATION) > labels.index(backup.SNAPSHOT_IDENTITY)
    report = backup.outcome_payload(outcome)
    assert len(report["portions"][0]["commands"]) == len(labels)


def test_no_rotation_follows_a_rehearsal_or_an_unmarked_copy(cfg):
    listing = _listing(*[_stamp(d) for d in range(40, 50)])
    _outcome, labels = _snapshot_run(cfg, listing, dry_run=True)
    assert backup_rotation.LIST_ROTATION not in labels
    _outcome, labels = _snapshot_run(cfg, listing, marker_code=1)
    assert backup_rotation.LIST_ROTATION not in labels


# The gated backlog


@pytest.fixture
def remote(monkeypatch, cfg):
    stamps = [_stamp(days) for days in (1, 2, 3, 4, 5, 40, 50)]
    # ``later`` answers from the listing numbered ``from`` on.
    listing = {"text": _listing(*stamps), "code": 0, "reads": 0, "later": None, "from": 0}
    purged: list[str] = []

    def runner(command):
        if command.label == backup_rotation.LIST_ROTATION:
            listing["reads"] += 1
            text = listing["text"]
            if listing["later"] is not None and listing["reads"] >= listing["from"]:
                text = listing["later"]
            return backup.CommandResult(returncode=listing["code"], stdout=text)
        if command.label == backup_rotation.PRUNE_SNAPSHOT:
            purged.append(command.argv[-1].rsplit("/", 1)[-1])
        return backup.CommandResult(returncode=0)

    monkeypatch.setattr(backup, "subprocess_runner", runner)
    monkeypatch.setattr(backup_rotation, "datetime", _Frozen)
    return {"listing": listing, "purged": purged, "stamps": stamps}


class _Frozen(datetime):
    @classmethod
    def now(cls, tz=None):
        return MOMENT


def _answered(option: str) -> tuple[int, dict, dict]:
    code, refused = _drive(["backup", "prune"])
    assert code == int(ExitCode.DECISION_REQUIRED), refused
    code, answered = _drive(
        ["run", "decide", refused["run_id"], prune_cli.CONFIRM, option, "--actor", "a-person"]
    )
    assert code == int(ExitCode.OK), answered
    code, envelope = _drive(["--run", refused["run_id"], "backup", "prune"])
    return code, refused, envelope


def test_the_backlog_is_shown_and_abort_deletes_nothing(remote):
    code, _refused, envelope = _answered("abort")
    assert code == int(ExitCode.OK), envelope
    assert envelope["outcome"] == "no_op"
    assert [item["snapshot"] for item in envelope["data"]["items"]] == remote["stamps"][5:]
    assert envelope["data"]["totals"]["deleting"] == 2
    assert remote["purged"] == []


def test_prune_deletes_exactly_what_it_showed(remote):
    code, _refused, envelope = _answered("prune")
    assert code == int(ExitCode.OK), envelope
    assert remote["purged"] == remote["stamps"][5:]
    assert envelope["data"]["totals"]["deleted"] == 2


def test_a_snapshot_no_longer_deleted_on_the_second_read_is_kept(remote):
    # The third listing, the answered run's read again, lacks the youngest,
    # so the rule keeps one of the two it showed.
    remote["listing"]["later"] = _listing(*remote["stamps"][1:])
    remote["listing"]["from"] = 3
    code, _refused, envelope = _answered("prune")
    assert code == int(ExitCode.OK), envelope
    assert remote["purged"] == [remote["stamps"][6]]
    assert envelope["warnings"][0]["code"] == prune_cli.UNREMOVED


def test_a_remote_that_did_not_answer_refuses_before_the_question(remote):
    remote["listing"]["code"] = 1
    code, envelope = _drive(["backup", "prune"])
    assert envelope["cause"]["reason"] == str(backup.Refusal.SNAPSHOT_LISTING_FAILED)
    assert remote["purged"] == []


def test_a_library_with_no_remote_refuses_by_name_before_the_question(cfg):
    from tests.test_backup_cli import _saved, _without_destinations

    _saved(_without_destinations(cfg))
    code, envelope = _drive(["backup", "prune"])
    assert code != int(ExitCode.DECISION_REQUIRED), envelope
    assert envelope["cause"]["reason"] == str(backup.Refusal.REMOTE_NOT_CONFIGURED), envelope


def test_a_stop_after_the_marker_says_the_copy_is_marked(cfg):
    # The plan, the copy's two checks and the marker's check before read clear;
    # the read after the marker sees rekordbox.
    lister = _lister(opens_after=4)
    plan = _database_plan(cfg, lister)
    runner = _recording()
    outcome = backup.run_backup(cfg, plan, runner=runner, now=MOMENT)
    (portion,) = outcome.portions
    assert backup.SNAPSHOT_IDENTITY in [command.label for command in runner.seen]
    assert portion.refusal is backup.Refusal.REKORDBOX_RUNNING
    assert "whole and marked as this library's" in portion.detail
    assert "not marked" not in portion.detail
    assert backup_facts.read_facts(cfg) == {}


def test_a_command_that_ignores_its_stop_is_killed():
    script = "import signal, time; signal.signal(signal.SIGTERM, signal.SIG_IGN); time.sleep(60)"
    command = backup.Command(label="t", argv=(sys.executable, "-c", script))
    began = time.monotonic()
    original = backup_watch.STOP_GRACE
    try:
        backup_watch.STOP_GRACE = 0.5
        result = backup_watch.run_watched(command, _lister(opens_after=1), every=0.1)
    finally:
        backup_watch.STOP_GRACE = original
    assert time.monotonic() - began < 20
    assert result.returncode != 0 and backup_watch.STOPPED in result.stderr


def test_the_automatic_rotation_never_reaches_below_the_landed_floor(cfg):
    before = [backup.stamp_for(backup_rotation.ROTATION_FLOOR - timedelta(days=d)) for d in (1, 2)]
    young = [_stamp(days) for days in (1, 2, 3, 4, 5)]
    runner = _remote(_listing(*young, *before))
    _ran, warning = backup_rotation.rotate_after_backup(
        cfg, runner=runner, now=backup_rotation.ROTATION_FLOOR + timedelta(days=60)
    )
    assert warning is None
    assert _purged(runner) == []


def test_a_snapshot_marked_twice_is_never_deleted(cfg):
    stamps = [_stamp(days) for days in (1, 2, 3, 4, 5)]
    shared = _stamp(90)
    listing = _listing(*stamps, shared) + f"{shared}/library-volume.another-volume\n"
    plan, _ = backup_rotation.rotation_plan(cfg, runner=_remote(listing), now=MOMENT)
    assert [entry.stamp for entry in plan.others] == [shared]
    assert plan.deleting == ()


def test_a_sixth_snapshot_under_thirty_days_is_kept(cfg):
    stamps = [_stamp(days) for days in (1, 2, 3, 4, 5, 29.5, 31)]
    plan, _ = backup_rotation.rotation_plan(cfg, runner=_remote(_listing(*stamps)), now=MOMENT)
    assert [entry.stamp for entry in plan.deleting] == [_stamp(31)]


def test_rotate_deletes_only_the_stamps_it_is_given(cfg):
    stamps = [_stamp(days) for days in (1, 2, 3, 4, 5, 40, 50)]
    runner = _remote(_listing(*stamps))
    plan, _ = backup_rotation.rotation_plan(cfg, runner=runner, now=MOMENT)
    _ran, removed = backup_rotation.rotate(cfg, plan, runner=runner, only={_stamp(50)})
    assert removed == (_stamp(50),) and _purged(runner) == [_stamp(50)]


def test_a_snapshot_the_rule_deletes_but_did_not_show_is_kept(remote):
    # The answered run's read again finds an older snapshot the question never showed.
    remote["listing"]["later"] = _listing(*remote["stamps"], _stamp(60))
    remote["listing"]["from"] = 3
    code, _refused, envelope = _answered("prune")
    assert code == int(ExitCode.OK), envelope
    assert remote["purged"] == remote["stamps"][5:]
