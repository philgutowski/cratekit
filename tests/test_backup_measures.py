"""U1127: a backup says where its time went and why it sent what it sent, a
quick run that fails keeps the last good record, and a rename is a move only
by its hash.

Driven over a stand in for rclone at the runner seam, since the container has
no real one. Its log lines are the ones rclone 1.60.1 wrote on a local remote
for the same four cases (a new file, a changed one, a renamed one, a removed
one), read once by hand; every path and name here is made up.
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from cratekit.cli import doctor
from cratekit.core import backup_facts, config
from cratekit.modules.tools import backup, backup_measure, backup_record
from tests.test_backup_cli import MOMENT
from tests.test_backup_cli import _nothing_is_running as _nothing_is_running  # noqa: PLC0414
from tests.test_backup_cli import cfg as cfg  # noqa: PLC0414
from tests.test_backup_cli import rclone as rclone  # noqa: PLC0414

FILES = backup_facts.Portion.FILES
DATABASE = backup_facts.Portion.DATABASE
OLD = MOMENT - timedelta(days=30)
LATER = MOMENT + timedelta(hours=3)


def _write(path: Path, content: bytes, *, at=OLD) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    os.utime(path, (at.timestamp(), at.timestamp()))


def _line(message: str, name: str, level: str = "info") -> str:
    return json.dumps({"level": level, "msg": message, "object": name, "objectType": "*local.Object"})


def _totals(**stats) -> str:
    held = {"bytes": 0, "checks": 0, "deletes": 0, "renames": 0, "transfers": 0, "transferTime": 0}
    return json.dumps({"level": "warning", "msg": "Transferred", "stats": {**held, **stats}})


def _log(*lines: str, **stats) -> str:
    return "\n".join([*lines, _totals(**stats)]) + "\n"


class Remote:
    """rclone at the runner seam: every destination is this library's own, a
    command named in ``fail`` fails, and each other answers the log it is given
    or bare totals."""

    def __init__(self, cfg, *, fail: str | None = None, logs: dict[str, str] | None = None):
        self.marker = backup.identity_marker(cfg.library.volume_id)
        self.fail = fail
        self.logs = logs or {}
        self.ran: list[backup.Command] = []
        self.before_failing = lambda: None

    def __call__(self, command: backup.Command) -> backup.CommandResult:
        self.ran.append(command)
        if command.label == backup.LIST_DESTINATION:
            return backup.CommandResult(returncode=0, stdout=f"{self.marker}\n")
        if command.label == self.fail:
            self.before_failing()
            said = _line("couldn't list files: dial tcp: lookup failed", "", level="error")
            return backup.CommandResult(returncode=1, stderr=said + "\n")
        return backup.CommandResult(returncode=0, stderr=self.logs.get(command.label, _log()))

    def labels(self) -> list[str]:
        return [c.label for c in self.ran if c.label != backup.LIST_DESTINATION]

    def fed(self, label: str) -> set[str]:
        (command,) = [c for c in self.ran if c.label == label]
        return {p for p in backup_record.paths_from(command.feed) if not p.endswith(".json")}


def _backup(cfg, remote, *, at, check=False, only=FILES, publish=True):
    plan = backup.plan_backup(
        cfg, now=at, check=check, only=only, settings_dirs=(), runner=remote
    )
    return plan, backup.run_backup(cfg, plan, runner=remote, now=at, publish=publish)


def _portion(outcome, which=FILES):
    (found,) = [p for p in outcome.portions if p.portion is which]
    return found


@pytest.fixture
def music(cfg, rclone) -> Path:
    """A library backed up once in full, its record kept."""
    music = cfg.library.root / "Music"
    for name in ("kept.flac", "retagged.flac", "removed.flac", "moved.flac"):
        _write(music / name, f"{name}, generation one".encode())
    _, first = _backup(cfg, Remote(cfg), at=MOMENT)
    assert _portion(first).ran and _portion(first).kind == backup_facts.KIND_FULL
    assert backup_record.read_manifest()[0] is not None
    return music


def _change(music: Path) -> None:
    _write(music / "added.flac", b"added")
    _write(music / "retagged.flac", b"genre: house, a longer tag", at=OLD + timedelta(days=1))
    (music / "removed.flac").unlink()


# The commands: each file sent is logged, and only the full mirror tracks renames


def test_the_full_mirror_logs_each_file_and_moves_a_rename_only_by_its_hash(cfg, rclone):
    remote = Remote(cfg)
    plan, _ = _backup(cfg, remote, at=MOMENT, check=True)
    (mirror,) = [c.argv for c in plan.portion(FILES).commands if c.label == backup.MIRROR]
    assert backup_measure.TRACK_RENAMES_ARGS == ("--track-renames", "--track-renames-strategy", "hash")
    at = mirror.index("--track-renames")
    assert mirror[at : at + 3] == backup_measure.TRACK_RENAMES_ARGS
    assert mirror[mirror.index("--log-level") + 1] == "INFO"
    # What the sync replaces or removes still moves to the dated archive first.
    assert "--backup-dir" in mirror and "--use-json-log" in mirror


def test_a_quick_run_logs_each_file_and_tracks_no_rename(cfg, music):
    _change(music)
    remote = Remote(cfg)
    plan, _ = _backup(cfg, remote, at=LATER)
    commands = {c.label: c.argv for c in plan.portion(FILES).commands}
    assert backup.QUICK_SEND in commands and backup.QUICK_ARCHIVE in commands
    send = commands[backup.QUICK_SEND]
    assert send[send.index("--log-level") + 1] == "INFO"
    for argv in commands.values():
        assert "--track-renames" not in argv, "a quick copy cannot track a rename"
    assert "--log-level" not in commands[backup.QUICK_ARCHIVE]


def test_the_database_snapshot_asks_for_no_file_log(cfg, rclone):
    plan = backup.plan_backup(cfg, now=MOMENT, only=DATABASE, settings_dirs=())
    assert plan.portion(DATABASE).commands
    for command in plan.portion(DATABASE).commands:
        assert "--log-level" not in command.argv and "--track-renames" not in command.argv


# The measures, read off the log


#: What rclone 1.60.1 logged for a mirror that sent a new file and a changed
#: one, moved a renamed one, and archived a removed one.
MIRROR_LOG = _log(
    _line("Making map for --track-renames", "Local file system at /remote/mirror"),
    _line("Moved (server-side)", "Music/retagged.flac"),
    _line('Moved (server-side) to: Music/moved to here.flac', "Music/moved.flac"),
    _line('Renamed from "Music/moved.flac"', "Music/moved to here.flac"),
    _line("Copied (new)", "Music/added.flac"),
    _line("Copied (new)", "Music/retagged.flac"),
    _line("Moved (server-side)", "Music/removed.flac"),
    _line("Moved into backup dir", "Music/removed.flac"),
    bytes=905007, checks=7, deletes=1, renames=3, transfers=2, transferTime=12.5,
)


def test_the_sent_counts_by_reason_match_the_log(cfg, music):
    _change(music)
    os.rename(music / "moved.flac", music / "moved to here.flac")
    remote = Remote(cfg, logs={backup.MIRROR: MIRROR_LOG})

    _, outcome = _backup(cfg, remote, at=LATER, check=True)

    files = _portion(outcome)
    assert files.ran and files.measures["sent"] == {
        "new": {"files": 1, "bytes": len(b"added")},
        "changed": {"files": 1, "bytes": len(b"genre: house, a longer tag")},
        "renamed": {"files": 1, "bytes": len(b"moved.flac, generation one")},
    }
    assert files.measures[backup_facts.SENDING_SECONDS] == 12.5
    # The upload is the new and the changed file, never what was moved on the remote.
    assert files.measures[backup_facts.UPLOADED_BYTES] == len(b"added") + 26
    assert files.comparison["sent_bytes"] == 905007, "rclone's own total is kept beside it"
    (row,) = backup.outcome_payload(outcome)["portions"]
    assert row["measures"] == dict(files.measures)
    summary = backup_facts.read_facts(cfg)[FILES].summary
    assert (summary["sent_new"], summary["sent_changed"], summary["sent_renamed"]) == (1, 1, 1)
    assert summary[backup_facts.SENDING_SECONDS] == 12.5 and backup_facts.LISTING_SECONDS in summary


def test_listing_is_the_portions_time_that_was_not_spent_sending():
    logs = [_log(transferTime=40.25), _log(transferTime=20)]
    found = backup_measure.measures(100.0, logs, by_reason=False)
    assert found == {
        "listing_seconds": 39.8, "sending_seconds": 60.2, "sent": None, "uploaded_bytes": None,
    }
    assert backup_measure.measures(5.0, logs, by_reason=False)["listing_seconds"] == 0.0
    assert backup_measure.measures(None, logs, by_reason=False)["listing_seconds"] is None


def test_a_log_with_no_totals_is_unread_never_zero():
    unread = [_line("Copied (new)", "Music/a.flac") + "\n"]
    found = backup_measure.measures(9.0, unread, by_reason=True)
    assert found["sent"] is None and found["sending_seconds"] is None
    assert found["listing_seconds"] is None and found["uploaded_bytes"] is None
    assert backup_measure.summary_fields(found) == {}
    plain = ["2026/01/01 00:00:00 NOTICE: not a json line\n"]
    assert backup_measure.sent_by_reason(plain) is None
    assert backup_measure.sending_seconds([_log(transferTime=True)]) is None, "a bool is no number"


def test_a_portion_that_ran_no_command_sent_nothing_and_says_zero():
    found = backup_measure.measures(2.0, [], by_reason=True)
    assert found["sending_seconds"] == 0.0 and found["listing_seconds"] == 2.0
    assert found["sent"] == {why: {"files": 0, "bytes": 0} for why in backup_measure.REASONS}


def test_a_copy_is_changed_by_the_log_or_by_the_record_and_new_otherwise():
    log = _log(
        _line("Copied (replaced existing)", "a"), _line("Multi-thread Copied (new)", "b"),
        _line("Copied (new)", "c"), _line("Copied (new)", "d"),
        _line("Moved (server-side) to: e", "d"),
    )
    found = backup_measure.sent_by_reason([log], sizes={"a": 1, "b": 2, "c": 4}, known={"c"})
    assert found == {
        "new": {"files": 2, "bytes": None}, "changed": {"files": 2, "bytes": 5},
        "renamed": {"files": 0, "bytes": 0},
    }, "d was moved to another name, never aside, and its size is unknown"


def test_a_renamed_file_whose_hash_differs_is_logged_and_counted_as_an_upload():
    # rclone 1.60.1, a file under a new name with the old size and time and
    # other content: no Renamed line, the new name copied, the old archived.
    log = _log(
        _line("Copied (new)", "Music/same size.flac"),
        _line("Moved (server-side)", "Music/old name.flac"),
        _line("Moved into backup dir", "Music/old name.flac"),
        transfers=1, renames=1,
    )
    found = backup_measure.sent_by_reason([log], sizes={"Music/same size.flac": 200})
    assert found["renamed"]["files"] == 0 and found["new"] == {"files": 1, "bytes": 200}


def test_a_quick_run_counts_by_reason_from_its_record(cfg, music):
    _change(music)
    log = _log(_line("Copied (new)", "Music/added.flac"), _line("Copied (new)", "Music/retagged.flac"),
               transfers=2, transferTime=3)
    remote = Remote(cfg, logs={backup.QUICK_SEND: log})
    _, outcome = _backup(cfg, remote, at=LATER)
    files = _portion(outcome)
    assert files.kind == backup_facts.KIND_QUICK
    assert {why: said["files"] for why, said in files.measures["sent"].items()} == {
        "new": 1, "changed": 1, "renamed": 0,
    }


def test_a_file_sent_is_no_part_of_why_a_command_failed():
    stderr = "\n".join([
        _line("Failed to copy: googleapi: quota exceeded", "Music/a.flac", level="error"),
        *[_line("Copied (new)", f"Music/{n}.flac") for n in range(40)],
        _totals(transfers=40),
    ])
    assert backup._said(stderr) == "Failed to copy: googleapi: quota exceeded"


def test_doctor_says_where_the_last_run_spent_its_time_and_why_it_sent(cfg, music):
    _change(music)
    os.rename(music / "moved.flac", music / "moved to here.flac")
    _backup(cfg, Remote(cfg, logs={backup.MIRROR: MIRROR_LOG}), at=LATER, check=True)

    from tests import doctor_machines

    inputs = doctor._Inputs(cfg, None, doctor_machines.green(now=LATER))  # noqa: SLF001
    row = doctor._check_backup_portion("backup.age.files", inputs)  # noqa: SLF001
    assert "seconds listing and comparing and 12 sending" in row.detail
    assert "1 new, 1 changed and 1 renamed on the remote" in row.detail


def test_the_measure_keys_are_spelled_the_same_on_each_side():
    assert backup_measure.LISTING_SECONDS == backup_facts.LISTING_SECONDS
    assert backup_measure.SENDING_SECONDS == backup_facts.SENDING_SECONDS
    assert backup_measure.UPLOADED_BYTES == backup_facts.UPLOADED_BYTES
    assert backup_measure.REASONS == backup_facts.SENT_REASONS
    assert dict(backup_measure.SENT_KEYS) == dict(backup_facts.SENT_KEYS)


def test_the_clause_says_only_what_the_fact_kept():
    assert backup_facts.where(None) == ""
    assert backup_facts.where({"listing_seconds": 4.2}) == "", "half a split is not said"
    assert backup_facts.where({"sent_new": 1, "sent_changed": 2}) == ""
    assert backup_facts.where({"sent_new": 1, "sent_changed": 2, "sent_renamed": True}) == ""
    said = backup_facts.where({"listing_seconds": 4.2, "sending_seconds": 0})
    assert said == "; 4 seconds listing and comparing and 0 sending"


# A rename a quick run sends whole is counted, never moved


def test_a_quick_run_counts_the_renames_it_sends_whole(cfg, music):
    os.rename(music / "moved.flac", music / "moved to here.flac")
    _write(music / "added.flac", b"moved.flac, generation one", at=OLD + timedelta(days=2))
    remote = Remote(cfg)
    plan, outcome = _backup(cfg, remote, at=LATER)

    size = len(b"moved.flac, generation one")
    assert plan.portion(FILES).rename_candidates == {"files": 1, "bytes": size}, (
        "the same size at another time is a rewrite, never a rename"
    )
    assert _portion(outcome).rename_candidates == {"files": 1, "bytes": size}
    (row,) = backup.outcome_payload(outcome)["portions"]
    assert row["rename_candidates"] == {"files": 1, "bytes": size}
    assert remote.fed(backup.QUICK_SEND) == {"Music/added.flac", "Music/moved to here.flac"}
    assert remote.fed(backup.QUICK_ARCHIVE) == {"Music/moved.flac"}


def test_one_removed_file_is_one_rename_however_many_added_files_are_its_size():
    entry = backup_record.Entry(size=7, mtime_ns=5)
    found = backup_record.Difference(added=("a", "b"), removed=("gone", "unknown"))
    recorded = {"gone": entry, "unknown": backup_record.MAYBE}
    walked = {"a": entry, "b": entry}
    assert backup_record.rename_candidates(recorded, walked, found) == {"files": 1, "bytes": 7}


# A quick run that fails keeps the last good record, its paths unknown


@pytest.mark.parametrize("fails", [backup.QUICK_SEND, backup.QUICK_ARCHIVE, backup.PRUNE_ARCHIVE])
def test_a_quick_run_that_fails_keeps_the_record_and_the_next_run_is_quick(cfg, music, fails):
    before, _ = backup_record.read_manifest()
    old_token = backup_facts.read_facts(cfg)[FILES].summary[backup.RECORD_TOKEN]
    _change(music)

    _, outcome = _backup(cfg, Remote(cfg, fail=fails), at=LATER)

    files = _portion(outcome)
    if fails == backup.PRUNE_ARCHIVE:
        # A failed rotation never fails a portion whose transfers completed.
        assert files.ran
        return
    assert files.ran is False and files.kind == backup_facts.KIND_QUICK
    assert [w["code"] for w in files.warnings] == [backup.BACKUP_RECORD_KEPT_UNSETTLED]
    assert "3 path(s)" in files.warnings[0]["message"]
    kept, why = backup_record.read_manifest()
    assert kept is not None, why
    fact = backup_facts.read_facts(cfg)[FILES]
    assert fact.completed_at == MOMENT, "a failed run moved the backup's age"
    assert fact.summary[backup.RECORD_TOKEN] == kept.token != old_token
    # Every path the run was fed is unknown, and every other entry stands.
    unknown = {"Music/added.flac", "Music/retagged.flac", "Music/removed.flac"}
    marked = {rel for rel, e in kept.entries.items() if e == backup_record.MAYBE}
    # The backup's own fact file is fed too, and is no change to any run.
    assert {rel for rel in marked if not rel.endswith("backup_facts.json")} == unknown
    for rel, entry in before.entries.items():
        if rel not in unknown and not rel.endswith("backup_facts.json"):
            assert kept.entries[rel] == entry, rel

    again = Remote(cfg)
    plan, retried = _backup(cfg, again, at=LATER + timedelta(hours=1))
    assert plan.portion(FILES).kind == backup_facts.KIND_QUICK, plan.portion(FILES).why
    assert backup.MIRROR not in again.labels(), "the retry listed the whole remote"
    assert again.fed(backup.QUICK_SEND) == {"Music/added.flac", "Music/retagged.flac"}
    assert again.fed(backup.QUICK_ARCHIVE) == {"Music/removed.flac"}
    # The backup's own fact file moved under the failed run, so it alone is a doubt.
    assert again.fed(backup.QUICK_RESEND) == set()
    assert _portion(retried).ran


def test_a_path_the_failed_run_may_have_sent_is_never_skipped_whatever_became_of_it(cfg, music):
    _change(music)
    _backup(cfg, Remote(cfg, fail=backup.QUICK_SEND), at=LATER)
    # The added file is taken away again and the removed one comes back as it was.
    (music / "added.flac").unlink()
    _write(music / "removed.flac", b"removed.flac, generation one")

    again = Remote(cfg)
    plan, _ = _backup(cfg, again, at=LATER + timedelta(hours=1))

    assert plan.portion(FILES).kind == backup_facts.KIND_QUICK
    assert again.fed(backup.QUICK_ARCHIVE) == {"Music/added.flac"}, (
        "a file the failed run may have sent, gone since, is archived off the mirror"
    )
    assert again.fed(backup.QUICK_SEND) == {"Music/retagged.flac", "Music/removed.flac"}, (
        "a file the failed run may have archived, back as it was, is sent again"
    )


def test_a_second_failure_running_keeps_no_record_so_a_full_check_follows(cfg, music):
    """ONE FAILURE, NEVER TWO: whatever keeps failing a quick run meets the
    full check on the run after, not the same quick run until the weekly one."""
    _change(music)
    _, first = _backup(cfg, Remote(cfg, fail=backup.QUICK_SEND), at=LATER)
    assert [w["code"] for w in _portion(first).warnings] == [backup.BACKUP_RECORD_KEPT_UNSETTLED]

    plan, second = _backup(
        cfg, Remote(cfg, fail=backup.QUICK_SEND), at=LATER + timedelta(hours=1)
    )

    assert plan.portion(FILES).kind == backup_facts.KIND_QUICK
    assert _portion(second).ran is False and not _portion(second).warnings
    assert backup.RECORD_TOKEN not in backup_facts.read_facts(cfg)[FILES].summary
    _next_is_full_after(cfg, LATER + timedelta(hours=2))


def test_a_second_failure_keeps_no_record_though_every_path_it_fed_is_a_doubt(cfg, music):
    """A file written within the racy window is hashed, so the failed run
    leaves it a doubt and no path a maybe: the record's own mark, never what
    its entries read as, is what the second failure is known by."""
    _write(music / "fresh.flac", b"just written", at=datetime.now(timezone.utc))
    _, first = _backup(cfg, Remote(cfg, fail=backup.QUICK_SEND), at=LATER)
    kept, why = backup_record.read_manifest()
    assert kept is not None and kept.unsettled, why
    assert kept.entries["Music/fresh.flac"] == backup_record.DOUBT
    assert backup_record.MAYBE not in kept.entries.values()

    plan, second = _backup(
        cfg, Remote(cfg, fail=backup.QUICK_RESEND), at=LATER + timedelta(hours=1)
    )

    assert plan.portion(FILES).kind == backup_facts.KIND_QUICK
    assert _portion(second).ran is False and not _portion(second).warnings
    _next_is_full_after(cfg, LATER + timedelta(hours=2))


def test_a_completed_run_after_a_failure_writes_a_record_marked_settled_again(cfg, music):
    _change(music)
    _backup(cfg, Remote(cfg, fail=backup.QUICK_SEND), at=LATER)
    assert backup_record.read_manifest()[0].unsettled
    _, retried = _backup(cfg, Remote(cfg), at=LATER + timedelta(hours=1))
    assert _portion(retried).ran
    settled, _ = backup_record.read_manifest()
    assert settled.unsettled is False and backup_record.MAYBE not in settled.entries.values()
    # So the failure after that is the first again, and keeps its record.
    _write(music / "later.flac", b"later")
    _, failed = _backup(cfg, Remote(cfg, fail=backup.QUICK_SEND), at=LATER + timedelta(hours=2))
    assert [w["code"] for w in _portion(failed).warnings] == [backup.BACKUP_RECORD_KEPT_UNSETTLED]


def test_a_run_its_own_check_refused_keeps_no_record_so_a_full_check_mends_it(cfg, music):
    """A file replaced by a link is removed to the walk and there to the check
    before the archive, on every run: kept, the record would plan the same
    refused quick run each day until the weekly full check."""
    (music / "moved.flac").unlink()
    (music / "moved.flac").symlink_to(music / "kept.flac")
    remote = Remote(cfg)

    plan, outcome = _backup(cfg, remote, at=LATER)

    assert plan.portion(FILES).kind == backup_facts.KIND_QUICK
    assert backup.QUICK_ARCHIVE not in remote.labels(), "the refused archive ran"
    files = _portion(outcome)
    assert files.ran is False and "is there again" in files.detail
    assert not files.warnings and backup_record.read_manifest()[0] is None
    again = Remote(cfg)
    retried, healed = _backup(cfg, again, at=LATER + timedelta(days=1))
    assert retried.portion(FILES).kind == backup_facts.KIND_FULL
    assert backup.MIRROR in again.labels() and _portion(healed).ran


def test_the_retry_counts_a_path_the_failed_run_left_unknown_by_the_log_alone(cfg, music):
    _change(music)
    _backup(cfg, Remote(cfg, fail=backup.QUICK_SEND), at=LATER)
    # Nothing reached the remote: the added file is still new there, and the
    # changed one's old copy is moved aside before its new one is sent.
    log = _log(
        _line("Copied (new)", "Music/added.flac"),
        _line("Moved (server-side)", "Music/retagged.flac"),
        _line("Copied (new)", "Music/retagged.flac"), transfers=2,
    )
    _, retried = _backup(
        cfg, Remote(cfg, logs={backup.QUICK_SEND: log}), at=LATER + timedelta(hours=1)
    )
    sent = _portion(retried).measures["sent"]
    assert (sent["new"]["files"], sent["changed"]["files"]) == (1, 1)


def test_a_full_run_that_fails_keeps_no_record_and_the_next_run_is_full(cfg, music):
    _change(music)
    _, outcome = _backup(cfg, Remote(cfg, fail=backup.MIRROR), at=LATER, check=True)

    files = _portion(outcome)
    assert files.ran is False and not files.warnings
    assert backup_record.read_manifest()[0] is None, "a failed full run left a record"
    assert backup.RECORD_TOKEN not in backup_facts.read_facts(cfg)[FILES].summary

    again = Remote(cfg)
    plan, _ = _backup(cfg, again, at=LATER + timedelta(hours=1))
    assert plan.portion(FILES).kind == backup_facts.KIND_FULL
    assert "no record of the last completed backup" in plan.portion(FILES).why
    assert backup.MIRROR in again.labels()


def _next_is_full_after(cfg, at) -> None:
    assert backup_record.read_manifest()[0] is None
    plan, _ = _backup(cfg, Remote(cfg), at=at)
    assert plan.portion(FILES).kind == backup_facts.KIND_FULL


def _next_is_full(cfg) -> None:
    _next_is_full_after(cfg, LATER + timedelta(hours=1))


def test_a_fact_another_writer_published_under_the_failed_run_keeps_no_record(cfg, music):
    _change(music)
    remote = Remote(cfg, fail=backup.QUICK_SEND)
    remote.before_failing = lambda: backup_facts.record(
        cfg, FILES, completed_at=LATER - timedelta(minutes=1), destination=str(cfg.backup.dest),
        kind=backup_facts.KIND_FULL, summary={"seconds": 1.0},
    )
    _, outcome = _backup(cfg, remote, at=LATER)
    assert not _portion(outcome).warnings
    _next_is_full(cfg)


def test_a_fact_carrying_another_token_under_the_failed_run_keeps_no_record(cfg, music):
    _change(music)
    remote = Remote(cfg, fail=backup.QUICK_SEND)
    remote.before_failing = lambda: backup_facts.record(
        cfg, FILES, completed_at=MOMENT, destination=str(cfg.backup.dest),
        kind=backup_facts.KIND_QUICK, summary={backup.RECORD_TOKEN: "another installation's"},
    )
    _backup(cfg, remote, at=LATER)
    assert backup_facts.read_facts(cfg)[FILES].summary[backup.RECORD_TOKEN] == (
        "another installation's"
    )
    _next_is_full(cfg)


def test_a_library_that_cannot_be_walked_after_the_failure_keeps_no_record(
    cfg, music, monkeypatch
):
    _change(music)
    remote = Remote(cfg, fail=backup.QUICK_SEND)
    real = backup_record.walk

    def refuse(*args, **kwargs):
        raise backup_record.WalkRefused("the volume went away")

    remote.before_failing = lambda: monkeypatch.setattr(backup_record, "walk", refuse)
    _, outcome = _backup(cfg, remote, at=LATER)
    assert not _portion(outcome).warnings
    monkeypatch.setattr(backup_record, "walk", real)
    _next_is_full(cfg)


def test_a_token_the_fact_would_not_take_leaves_no_record_behind(cfg, music, monkeypatch):
    _change(music)
    remote = Remote(cfg, fail=backup.QUICK_SEND)
    real = backup_facts.record

    def refuse(*args, **kwargs):
        raise OSError("the volume is read only")

    remote.before_failing = lambda: monkeypatch.setattr(backup_facts, "record", refuse)
    _, outcome = _backup(cfg, remote, at=LATER)
    assert not _portion(outcome).warnings
    monkeypatch.setattr(backup_facts, "record", real)
    _next_is_full(cfg)


def test_a_run_asked_to_publish_nothing_keeps_no_record_when_it_fails(cfg, music):
    _change(music)
    _, outcome = _backup(cfg, Remote(cfg, fail=backup.QUICK_SEND), at=LATER, publish=False)
    assert _portion(outcome).ran is False and not _portion(outcome).warnings
    assert backup_record.read_manifest()[0] is None


def _walk(**entries: backup_record.Entry) -> backup_record.Walk:
    return backup_record.Walk(entries=entries, racy_after_ns=0, seconds=0.0)


def test_only_a_fed_path_both_walks_agree_on_with_no_hash_is_compared_by_time():
    plain = backup_record.Entry(size=3, mtime_ns=10)
    hashed = backup_record.Entry(size=3, mtime_ns=10, sha256="aa")
    recorded = {"untouched": plain, "old": plain, "gone": plain, "rewritten": hashed}
    before = _walk(steady=plain, racy=hashed, moved=plain, vanished=plain, old=plain)
    after = _walk(
        steady=plain, racy=hashed, old=plain,
        moved=backup_record.Entry(size=4, mtime_ns=11),
    )

    kept = backup_record.unsettled(
        recorded, before, after, sent=("steady", "racy", "moved", "vanished", "old"),
        resent=("rewritten",), archived=("gone",),
    )

    assert kept == {
        "untouched": plain,
        "steady": backup_record.MAYBE, "old": backup_record.MAYBE, "gone": backup_record.MAYBE,
        "racy": backup_record.DOUBT, "moved": backup_record.DOUBT,
        "vanished": backup_record.DOUBT, "rewritten": backup_record.DOUBT,
    }
    # No unknown entry is one a file can agree with, so none is ever a skip.
    for unknown in (backup_record.MAYBE, backup_record.DOUBT):
        found = backup_record.difference({"p": unknown}, {"p": plain})
        assert found.anything and backup_record.difference({"p": unknown}, {}).removed == ("p",)
    assert backup_record.difference({"p": backup_record.MAYBE}, {"p": plain}).changed == ("p",)
    assert backup_record.difference({"p": backup_record.DOUBT}, {"p": plain}).doubted == ("p",)


# What the mirror already leaves out


def test_spotlights_store_is_left_out_at_any_depth_and_never_entered(cfg):
    root = cfg.library.root
    for rel in (
        ".Spotlight-V100/Store-V2/ABCD/store.db", "Music/.Spotlight-V100/Store-V2/x/y.db",
        "Music/kept.flac", "Music/Spotlight-V100 notes.txt",
    ):
        _write(root / rel, b"x")
    walked = set(backup_record.walk(root, backup.mirror_excludes(cfg)).entries)
    assert not [rel for rel in walked if ".Spotlight-V100/" in rel]
    assert {"Music/kept.flac", "Music/Spotlight-V100 notes.txt"} <= walked


def test_the_write_snapshot_store_is_left_out_of_the_mirror_the_walk_and_the_record(cfg, music):
    store = config.state_path("snapshots", cfg)
    assert store == cfg.library.root / ".cratekit" / "history" / "snapshots"
    assert backup.write_snapshots(cfg) == ("/.cratekit/history/snapshots/**",)
    assert backup.write_snapshots(cfg)[0] in backup.mirror_excludes(cfg)
    assert backup.write_snapshots(cfg)[0] not in backup.library_excludes(cfg), (
        "a fork and a restore carry what they find of the store"
    )
    recorded, _ = backup_record.read_manifest()
    _write(store / "2026-01-31T235959Z-0011223344556677" / "db" / "master.db", b"a whole copy")
    _write(cfg.library.root / ".cratekit" / "history" / "sessions.jsonl", b"kept")

    plan = backup.plan_backup(cfg, now=LATER, only=FILES, settings_dirs=(), runner=Remote(cfg))

    files = plan.portion(FILES)
    assert files.kind == backup_facts.KIND_QUICK, "the history beside the store is still sent"
    (send,) = [c for c in files.commands if c.label == backup.QUICK_SEND]
    fed = backup_record.paths_from(send.feed)
    assert ".cratekit/history/sessions.jsonl" in fed
    assert not [rel for rel in fed if "/history/snapshots/" in rel], "a write snapshot was sent"
    assert not [rel for rel in recorded.entries if "/history/snapshots/" in rel]
    full = backup.plan_backup(
        cfg, now=LATER, only=FILES, check=True, settings_dirs=(), runner=Remote(cfg)
    )
    (mirror,) = [c.argv for c in full.portion(FILES).commands if c.label == backup.MIRROR]
    assert mirror[mirror.index("/.cratekit/history/snapshots/**") - 1] == "--exclude"
    assert "--delete-excluded" not in mirror, "the mirror keeps the captures it already holds"


def test_a_new_write_snapshot_alone_is_no_change_to_the_backup(cfg, music):
    store = config.state_path("snapshots", cfg)
    _write(store / "2026-01-31T235959Z-0011223344556677" / "capture.json", b"{}")
    plan = backup.plan_backup(cfg, now=LATER, only=FILES, settings_dirs=(), runner=Remote(cfg))
    assert plan.portion(FILES).kind == backup_facts.KIND_SKIPPED


def test_a_store_kept_off_the_library_volume_adds_no_pattern(cfg, monkeypatch, tmp_path):
    real = config.state_path

    def elsewhere(key, *args, **kwargs):
        if key == "snapshots":
            return tmp_path / "another volume" / "snapshots"
        return real(key, *args, **kwargs)

    monkeypatch.setattr(config, "state_path", elsewhere)
    assert backup.write_snapshots(cfg) == ()
    assert not [p for p in backup.mirror_excludes(cfg) if "snapshots" in p]
