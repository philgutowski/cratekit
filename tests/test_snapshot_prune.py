"""U1101: the guarded writer's snapshots pruned by U32's retention rule, and the backlog gated.

The automatic prune runs after a write session closes clean, keeps what an open session could
need (U1236) and touches only captures made on or after its floor; ``crate restore prune`` shows the rest and deletes them at its gate. Doctor
reads the store. Every path that cannot prune keeps every capture.
"""

from __future__ import annotations

import io
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from cratekit import cli
from cratekit.cli import doctor_state
from cratekit.cli.doctor_model import Finding, Probes, _Inputs
from cratekit.cli.findings import Status
from cratekit.core import rb_writer, restore, restore_retention, session
from cratekit.core.cause import CratekitError, Outcome
from cratekit.core.exit_codes import ExitCode
from tests import test_restore as restore_suite
from tests.test_restore import _nothing_is_running as _nothing_is_running  # noqa: PLC0414
from tests.test_restore import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_restore import acknowledge, gate_seams, take_capture

UTC = timezone.utc
cfg = restore_suite.cfg

#: The verb's gate, spelled once.
CONFIRM = "restore.prune.confirm"
#: A moment well past the floor, so the store's ages are read against it.
NOW = restore_retention.AUTOMATIC_PRUNE_FLOOR + timedelta(days=200)


def _aged(root: Path, *, days: float, now: datetime = NOW) -> Path:
    when = (now - timedelta(days=days)).timestamp()
    os.utime(root, (when, when))
    return root


def _store(cfg, ages) -> list[Path]:
    """One capture per age in days, named by its index."""
    return [
        _aged(take_capture(cfg, stamp=f"capture-{index:02d}").root, days=age)
        for index, age in enumerate(ages)
    ]


def _forty_over_sixty_days(cfg) -> list[Path]:
    return _store(cfg, [index * 1.5 + 0.25 for index in range(40)])


def _expected_survivors(made: list[Path], ages: list[float]) -> set[Path]:
    """The newest five, and every one under thirty days, read off the ages, not the code."""
    by_age = sorted(zip(ages, made, strict=True))
    return {path for _age, path in by_age[:5]} | {path for age, path in by_age if age < 30}


def test_forty_captures_over_sixty_days_prune_to_the_newest_five_and_the_last_thirty_days(cfg):
    ages = [index * 1.5 + 0.25 for index in range(40)]
    made = _store(cfg, ages)

    removed = restore.prune(cfg, protected_provider=set, now=NOW)

    survivors = {path for path in made if path.is_dir()}
    assert survivors == _expected_survivors(made, ages)
    assert len(survivors) == 20
    assert set(removed) == set(made) - survivors


def test_the_newest_five_survive_however_old(cfg):
    made = _store(cfg, [90, 91, 92, 93, 94, 95, 96])

    restore.prune(cfg, protected_provider=set, now=NOW)

    assert [path.is_dir() for path in made] == [True] * 5 + [False] * 2


def test_a_capture_an_open_run_references_survives_spelled_either_way(cfg):
    """By the directory or by the database inside it, since a log records the file."""
    made = _store(cfg, [1, 2, 3, 4, 5, 300, 301])
    by_directory, by_database = made[5], made[6]
    held = {by_directory.resolve(), rb_writer.snapshot_database_in(by_database).resolve()}

    removed = restore.prune(cfg, protected_provider=lambda: held, now=NOW)

    assert removed == ()
    assert by_directory.is_dir() and by_database.is_dir()


def test_a_capture_is_released_once_its_session_ends(cfg):
    """Protection that never releases is a store that never shrinks."""
    made = _store(cfg, [1, 2, 3, 4, 5, 300])
    record = session.open_session(cfg, workflow="library-sweep")
    session.attach_capture(record, made[5], cfg)
    record.state = session.SessionState.AWAITING_IMPORT
    session.write_record(record, cfg)
    open_plan = restore.retention_plan(cfg, now=NOW)
    assert made[5] in [entry.root for entry in open_plan.keeping]

    session.close_session(record, cfg, state=session.SessionState.ABANDONED)

    assert restore.prune(cfg, now=NOW) == (made[5],)


def test_a_protection_provider_that_raises_deletes_nothing_and_says_so(cfg):
    made = _store(cfg, [1, 2, 3, 4, 5, 300, 400])

    def broken() -> set[Path]:
        raise RuntimeError("the session log could not be read")

    decided = restore.retention_plan(cfg, protected_provider=broken, now=NOW)
    removed = restore.prune(cfg, protected_provider=broken, now=NOW)

    assert decided.deleting == () and decided.protection_unread
    assert removed == ()
    assert all(path.is_dir() for path in made)


def test_prune_deletes_only_what_it_was_shown(cfg):
    made = _store(cfg, [1, 2, 3, 4, 5, 300, 400])

    removed = restore.prune(cfg, protected_provider=set, now=NOW, only=frozenset({made[6]}))

    assert removed == (made[6],)
    assert made[5].is_dir()


def test_prune_after_a_floor_leaves_what_came_before_it(cfg):
    made = _store(cfg, [1, 2, 3, 4, 5, 40, 300])
    floor = NOW - timedelta(days=100)

    removed = restore.prune(cfg, protected_provider=set, now=NOW, made_since=floor)

    assert removed == (made[5],)
    assert made[6].is_dir(), "a capture made before the floor was pruned automatically"


# The automatic prune, after a guarded write


def _write(
    cfg, *, raising: BaseException | None = None, stamp: str = "this-write"
) -> session.SessionRecord:
    """One gated write that takes a capture, the way every verb that keeps a record does."""
    acknowledge(cfg)
    with session.assert_gates(cfg, workflow="library-sweep", keep=session.Keep.RECORD,
                              **gate_seams(cfg)) as gates:
        captured = take_capture(cfg, stamp=stamp)
        # As made now on the test's clock, never the real one.
        _aged(captured.root, days=0)
        session.attach_capture(gates.record, captured.root, cfg)
        if raising is not None:
            raise raising
    return gates.record


@pytest.fixture
def floored(monkeypatch):
    """The floor and the clock moved so a store made now reads as made after it."""
    monkeypatch.setattr(restore_retention, "AUTOMATIC_PRUNE_FLOOR", NOW - timedelta(days=100))
    real = restore_retention.prune

    def at_now(*arguments, **keywords):
        if keywords.get("now") is None:
            keywords["now"] = NOW
        return real(*arguments, **keywords)

    monkeypatch.setattr(restore_retention, "prune", at_now)


def test_a_clean_write_prunes_what_was_made_after_the_floor(cfg, floored):
    made = _store(cfg, [1, 2, 3, 4, 5, 40, 300])

    record = _write(cfg)

    assert record.state is session.SessionState.CLOSED
    assert not made[5].exists(), "the write did not prune a capture past the policy"
    assert made[6].is_dir(), "the write pruned a capture made before the floor"
    assert Path(record.snapshot_path).is_dir()


def test_a_write_that_raises_prunes_nothing(cfg, floored):
    made = _store(cfg, [1, 2, 3, 4, 5, 40])

    with pytest.raises(RuntimeError):
        _write(cfg, raising=RuntimeError("the write failed part way"))

    assert made[5].is_dir(), "a failed write pruned a capture"


def test_a_prune_that_fails_never_fails_the_write(cfg, floored, monkeypatch, caplog):
    made = _store(cfg, [1, 2, 3, 4, 5, 40])

    def failing(*_arguments, **_keywords):
        raise OSError("the store went away")

    monkeypatch.setattr(restore_retention.shutil, "rmtree", failing)

    record = _write(cfg)

    assert record.state is session.SessionState.CLOSED
    assert made[5].is_dir()
    assert "the store went away" in caplog.text


# crate restore prune, the gated backlog


@pytest.fixture
def installed(cfg, monkeypatch):
    """The library with the platform seams answered, and the clock at ``NOW``."""
    from cratekit.core import preflight

    monkeypatch.setattr(
        preflight, "default_identity_provider", lambda: (lambda _path: cfg.library.volume_id)
    )
    monkeypatch.setattr(preflight, "local_mount_points", lambda: ())
    real = restore.retention_plan

    def at_now(*arguments, **keywords):
        if keywords.get("now") is None:
            keywords["now"] = NOW
        return real(*arguments, **keywords)

    monkeypatch.setattr(restore, "retention_plan", at_now)
    return cfg


def _drive(argv: list[str]) -> tuple[int, dict]:
    out, err = io.StringIO(), io.StringIO()
    code = cli.run(["--output", "json", *argv], stdout=out, stderr=err)
    return code, json.loads(out.getvalue())


def _two_acts(option: str) -> tuple[int, dict, dict]:
    code, refused = _drive(["restore", "prune"])
    assert code == int(ExitCode.DECISION_REQUIRED), refused
    code, answered = _drive(["run", "decide", refused["run_id"], CONFIRM, option, "--actor", "a-person"])
    assert code == int(ExitCode.OK), answered
    code, envelope = _drive(["--run", refused["run_id"], "restore", "prune"])
    return code, refused, envelope


def test_the_gated_prune_shows_its_plan_and_deletes_nothing_on_abort(installed):
    made = _store(installed, [1, 2, 3, 4, 5, 300, 400])

    code, refused, envelope = _two_acts("abort")

    assert code == int(ExitCode.OK), envelope
    assert envelope["outcome"] == str(Outcome.NO_OP)
    shown = [item["capture"] for item in envelope["data"]["items"]]
    assert shown == [made[5].name, made[6].name]
    assert envelope["data"]["totals"]["deleting"] == 2
    assert all(path.is_dir() for path in made), "an aborted prune deleted a capture"


def test_the_gated_prune_deletes_what_it_showed(installed):
    made = _store(installed, [1, 2, 3, 4, 5, 300, 400])

    code, _refused, envelope = _two_acts("prune")

    assert code == int(ExitCode.OK), envelope
    assert [item["capture"] for item in envelope["data"]["items"]] == [made[5].name, made[6].name]
    assert not made[5].exists() and not made[6].exists()
    assert all(path.is_dir() for path in made[:5])


def test_a_session_opened_with_no_capture_after_the_answer_holds_nothing(installed):
    """U1109 replaced U1101's refusal of any open session: one with no capture needs none."""
    made = _store(installed, [1, 2, 3, 4, 5, 300])
    code, refused = _drive(["restore", "prune"])
    assert code == int(ExitCode.DECISION_REQUIRED), refused
    _drive(["run", "decide", refused["run_id"], CONFIRM, "prune", "--actor", "a-person"])
    session.open_session(installed, workflow="library-sweep")

    code, envelope = _drive(["--run", refused["run_id"], "restore", "prune"])

    assert code == int(ExitCode.OK), envelope
    assert not made[5].exists()


# Doctor


def _doctor_line(cfg) -> Finding:
    probes = Probes(
        now=NOW,
        identity_provider=lambda _path: cfg.library.volume_id,
        mount_enumerator=lambda: (),
    )
    return doctor_state._check_snapshot_store(_Inputs(cfg, None, probes))


def test_doctor_reads_an_unpruned_store_and_clears_after_the_prune(installed):
    _store(installed, [1, 2, 3, 4, 5, 300, 400])

    before = _doctor_line(installed)
    restore.prune(installed, now=NOW)
    after = _doctor_line(installed)

    assert before.status is Status.INFO, before
    assert "crate restore prune" in before.detail and before.detail.startswith("7 snapshots")
    assert "2 of them" in before.detail
    assert after.status is Status.OK, after
    assert after.detail.startswith("5 snapshots")


def test_doctor_never_calls_a_store_it_could_not_judge_pruned(installed, monkeypatch):
    _store(installed, [1, 2, 3, 4, 5, 300, 400])

    def broken(*_arguments, **_keywords):
        raise RuntimeError("the session log could not be read")

    monkeypatch.setattr(rb_writer, "default_protected_snapshot_paths", broken)

    found = _doctor_line(installed)

    assert found.status is Status.INFO, found
    assert "could not be read" in found.detail


# The backup leaves the rehearsal areas out


def test_the_mirror_leaves_the_rehearsal_areas_out_anchored_at_the_volume_root(cfg):
    from cratekit.core import config
    from cratekit.modules.tools import backup

    areas = config.state_path("rehearsal_areas", cfg)
    anchored = "/" + areas.relative_to(cfg.library.root).as_posix() + "/**"

    patterns = backup.mirror_excludes(cfg)

    assert anchored in patterns
    assert patterns.count(anchored) == 1
    arguments = backup.exclude_args(patterns)
    assert arguments[arguments.index(anchored) - 1] == "--exclude"


def test_state_kept_off_the_library_volume_adds_no_rehearsal_exclude(cfg, tmp_path):
    import dataclasses

    from cratekit.modules.tools import backup

    elsewhere = dataclasses.replace(
        cfg, library=dataclasses.replace(cfg.library, state_dirname=str(tmp_path / "off-volume"))
    )

    patterns = backup.mirror_excludes(elsewhere)

    assert not any("rehearsals" in pattern for pattern in patterns), patterns
    assert patterns[: len(backup.VOLUME_EXCLUDES)] == backup.VOLUME_EXCLUDES


def test_the_quick_walk_never_carries_a_rehearsal_file(cfg):
    from cratekit.core import config
    from cratekit.modules.tools import backup, backup_record

    scratch = config.state_path("rehearsal_areas", cfg) / "run-1"
    scratch.mkdir(parents=True)
    (scratch / "master.db").write_bytes(b"a rehearsal's copy")
    kept = cfg.library.root / "Music" / "track.mp3"
    kept.write_bytes(b"audio")

    walked = backup_record.walk(cfg.library.root, backup.mirror_excludes(cfg))

    names = set(walked.entries)
    assert "Music/track.mp3" in names
    assert not any("rehearsals" in name for name in names), sorted(names)

def test_a_recovery_session_prunes_nothing(cfg, floored):
    """A restore spends a capture; the store is pruned after writes, not after undoing one."""
    made = _store(cfg, [1, 2, 3, 4, 5, 40])
    acknowledge(cfg)

    with session.assert_gates(
        cfg, workflow="capture-restore", intent=session.Intent.RECOVERY,
        keep=session.Keep.RECORD, **gate_seams(cfg),
    ) as gates:
        session.attach_capture(gates.record, made[0], cfg)

    assert gates.record.state is session.SessionState.CLOSED
    assert made[5].is_dir(), "a recovery session pruned the store"


def test_a_write_that_took_no_capture_prunes_nothing(cfg, floored):
    made = _store(cfg, [1, 2, 3, 4, 5, 40])
    acknowledge(cfg)

    with session.assert_gates(
        cfg, workflow="library-sweep", keep=session.Keep.RECORD, **gate_seams(cfg)
    ) as gates:
        pass

    assert gates.record.state is session.SessionState.CLOSED
    assert made[5].is_dir(), "a session with no capture pruned the store"


def test_an_answer_to_a_store_that_has_since_moved_is_stale(installed):
    made = _store(installed, [1, 2, 3, 4, 5, 300])
    code, refused = _drive(["restore", "prune"])
    assert code == int(ExitCode.DECISION_REQUIRED), refused
    _drive(["run", "decide", refused["run_id"], CONFIRM, "prune", "--actor", "a-person"])
    _aged(take_capture(installed, stamp="aged-since").root, days=200)

    code, envelope = _drive(["--run", refused["run_id"], "restore", "prune"])

    assert code == int(ExitCode.DECISION_STALE), envelope
    assert made[5].is_dir()


def test_a_restore_not_seen_to_finish_keeps_the_capture_it_restores_from(installed, monkeypatch):
    """Its latch outlives its abandoned session, so the latch is what refuses (review round one)."""
    from tests.test_restore import completed_session

    acknowledge(installed)
    record, *_ = completed_session(installed, stamp="the-restore-source")
    source = restore.capture_root_of(record.snapshot_path)
    real = restore._perform
    calls = {"count": 0}

    def failing_second(step, decided, cfg_, **keywords):
        calls["count"] += 1
        if calls["count"] == 2:
            raise OSError("the disk went away part way")
        return real(step, decided, cfg_, **keywords)

    monkeypatch.setattr(restore, "_perform", failing_second)
    with pytest.raises(OSError):
        with restore.recovery_session(installed, **gate_seams(installed)) as held:
            restore.run(restore.plan(installed, record.session_id, held=held), installed, held=held)
    monkeypatch.setattr(restore, "_perform", real)
    _aged(source, days=300)
    _store(installed, [1, 2, 3, 4, 5])

    code, envelope = _drive(["restore", "prune"])

    # Refused before the question, so the capture is never offered (review round two).
    assert envelope["cause"]["reason"] == "restore-reconciliation-outstanding", envelope
    assert code != int(ExitCode.DECISION_REQUIRED)
    assert source.is_dir(), "the capture an unfinished restore needs was pruned"
    # The engine refuses on its own, for every caller, and the prune after a write keeps it.
    with pytest.raises(CratekitError) as refused:
        restore.prune(installed, now=NOW)
    assert refused.value.cause.reason == "restore-reconciliation-outstanding"
    kept = _after_write(installed)
    assert kept.removed == () and "restore" in (kept.refused or ""), kept
    assert source.is_dir()


def test_a_pruned_session_is_listed_as_gone_at_its_own_path(installed):
    from tests.test_restore import completed_session

    record, *_ = completed_session(installed, stamp="pruned-one")
    root = restore.capture_root_of(record.snapshot_path)
    _aged(root, days=300)
    _store(installed, [1, 2, 3, 4, 5])
    restore.prune(installed, now=NOW)
    assert not root.exists()

    listed = next(e for e in restore.list_sessions(installed) if e.session_id == record.session_id)

    assert restore.capture_root_of(record.snapshot_path) == root
    assert not listed.restorable
    assert str(root) in listed.unusable and "is gone" in listed.unusable, listed.unusable
    assert "could not be read" not in listed.unusable


# U1109: an open session holds only the capture its own undo reads


def _open_holding(cfg, capture: Path | None, **detail) -> session.SessionRecord:
    """An open write session whose record names ``capture``, or none."""
    record = session.open_session(cfg, workflow="library-sweep")
    if capture is not None:
        session.attach_capture(record, capture, cfg)
    if detail:
        record.detail.update(detail)
        session.write_record(record, cfg)
    return record


def _awaiting_placement(cfg) -> session.SessionRecord:
    """An XML bridge import, proven, whose placement waits for the cutover (R-501)."""
    return _open_holding(cfg, None, **{session.IMPORT_VERIFIED_KEY: "2026-09-23T10:00:00Z"})


def test_an_open_session_from_before_the_offered_range_holds_only_its_own_capture(installed):
    made = _store(installed, [1, 2, 3, 4, 5, 300, 400, 500])
    holder = _open_holding(installed, made[6])

    code, refused, envelope = _two_acts("prune")

    assert code == int(ExitCode.OK), envelope
    assert [item["capture"] for item in envelope["data"]["items"]] == [made[5].name, made[7].name]
    assert not made[5].exists() and not made[7].exists()
    assert made[6].is_dir(), "the capture an open session's undo reads was pruned"
    assert all(path.is_dir() for path in made[:5])
    assert envelope["data"]["held"] == [
        {**envelope["data"]["held"][0], "capture": made[6].name, "sessions": [holder.session_id]}
    ]
    assert envelope["data"]["totals"]["held_past_rule"] == 1


def test_a_session_naming_the_database_inside_its_capture_holds_that_capture(installed):
    made = _store(installed, [1, 2, 3, 4, 5, 300, 400])
    database = rb_writer.snapshot_database_in(made[6])
    assert database is not None
    _open_holding(installed, database)

    removed = restore.prune(installed, now=NOW, hold_open_sessions=True)

    assert removed == (made[5],)
    assert made[6].is_dir()


def test_a_session_naming_any_file_in_its_capture_holds_that_capture(installed):
    """``capture_root_of`` reads the directory of any recorded file, so the hold does too."""
    made = _store(installed, [1, 2, 3, 4, 5, 300, 400])
    _open_holding(installed, made[6] / "capture.json")

    removed = restore.prune(installed, now=NOW, hold_open_sessions=True)

    assert removed == (made[5],)
    assert made[6].is_dir()


def test_an_import_proven_session_waiting_for_placement_holds_none_and_is_said_so(installed):
    made = _store(installed, [1, 2, 3, 4, 5, 300, 400])
    waiting = _awaiting_placement(installed)

    code, refused, envelope = _two_acts("prune")

    assert code == int(ExitCode.OK), envelope
    assert not made[5].exists() and not made[6].exists()
    assert envelope["data"]["held"] == []
    assert envelope["data"]["holding_none"] == [
        {
            "session": waiting.session_id,
            "state": "open, import proven, placement waits for a cutover",
            "capture": None,
        }
    ]


def test_the_plan_shows_a_held_capture_before_the_question(installed):
    made = _store(installed, [1, 2, 3, 4, 5, 300, 400])
    holder = _open_holding(installed, made[6])
    waiting = _awaiting_placement(installed)

    code, refused = _drive(["restore", "prune"])

    assert code == int(ExitCode.DECISION_REQUIRED), refused
    shown = json.dumps(refused)
    assert made[6].name in shown and holder.session_id in shown, refused
    assert waiting.session_id in shown and "placement waits for a cutover" in shown, refused
    assert all(path.is_dir() for path in made)


def test_an_unreadable_session_record_refuses_before_the_question(installed):
    made = _store(installed, [1, 2, 3, 4, 5, 300])
    log = session.log_dir(installed)
    log.mkdir(parents=True, exist_ok=True)
    (log / "written-by-a-later-build.json").write_text("{not json")

    code, envelope = _drive(["restore", "prune"])

    assert code != int(ExitCode.DECISION_REQUIRED), envelope
    assert envelope["cause"]["reason"] == "restore-prune-session-open", envelope
    assert "written-by-a-later-build.json" in envelope["cause"]["message"]
    assert made[5].is_dir()
    with pytest.raises(CratekitError):
        restore.prune(installed, now=NOW, hold_open_sessions=True)
    assert made[5].is_dir()


def test_an_unreadable_record_after_the_answer_refuses_under_the_lock(installed):
    made = _store(installed, [1, 2, 3, 4, 5, 300])
    code, refused = _drive(["restore", "prune"])
    assert code == int(ExitCode.DECISION_REQUIRED), refused
    _drive(["run", "decide", refused["run_id"], CONFIRM, "prune", "--actor", "a-person"])
    log = session.log_dir(installed)
    log.mkdir(parents=True, exist_ok=True)
    (log / "half-written.json").write_text("{")

    code, envelope = _drive(["--run", refused["run_id"], "restore", "prune"])

    assert envelope["cause"]["reason"] == "restore-prune-session-open", envelope
    assert made[5].is_dir()


def test_a_session_that_takes_an_offered_capture_after_the_answer_makes_it_stale(installed):
    made = _store(installed, [1, 2, 3, 4, 5, 300])
    code, refused = _drive(["restore", "prune"])
    assert code == int(ExitCode.DECISION_REQUIRED), refused
    _drive(["run", "decide", refused["run_id"], CONFIRM, "prune", "--actor", "a-person"])
    _open_holding(installed, made[5])

    code, envelope = _drive(["--run", refused["run_id"], "restore", "prune"])

    assert code == int(ExitCode.DECISION_STALE), envelope
    assert made[5].is_dir()


def test_the_deletion_keeps_a_hold_it_reads_under_the_lock(installed):
    """``only`` names the capture, and the hold read at deletion keeps it all the same."""
    made = _store(installed, [1, 2, 3, 4, 5, 300, 400])
    _open_holding(installed, made[6])

    removed = restore.prune(
        installed, now=NOW, only=frozenset(made[5:]), hold_open_sessions=True
    )

    assert removed == (made[5],)
    assert made[6].is_dir()


def test_doctor_names_the_open_sessions_holding_the_backlog(installed):
    made = _store(installed, [1, 2, 3, 4, 5, 300, 400])
    holder = _open_holding(installed, made[6])

    found = _doctor_line(installed)

    assert found.status is Status.INFO, found
    assert "1 of them" in found.detail, found.detail
    assert "1 more past the rule" in found.detail and holder.session_id in found.detail


def test_doctor_names_a_held_backlog_with_nothing_else_to_prune(installed):
    made = _store(installed, [1, 2, 3, 4, 5, 300])
    holder = _open_holding(installed, made[5])

    found = _doctor_line(installed)

    assert found.status is Status.INFO, found
    assert holder.session_id in found.detail and "until they end" in found.detail


def test_doctor_says_open_sessions_holding_none_of_the_backlog(installed):
    _store(installed, [1, 2, 3, 4, 5, 300])
    waiting = _open_since(installed, None, days=320)

    found = _doctor_line(installed)

    assert found.status is Status.INFO, found
    assert "crate restore prune" in found.detail
    assert waiting.session_id in found.detail and "hold none" in found.detail, found.detail


def test_a_record_made_unreadable_between_the_check_and_the_lock_refuses_by_name(
    installed, monkeypatch
):
    """The holds are read again under the lock, where the deletion reads them (review round one)."""
    from contextlib import contextmanager

    from cratekit.cli import restore_prune

    made = _store(installed, [1, 2, 3, 4, 5, 300])
    code, refused = _drive(["restore", "prune"])
    assert code == int(ExitCode.DECISION_REQUIRED), refused
    _drive(["run", "decide", refused["run_id"], CONFIRM, "prune", "--actor", "a-person"])
    real = restore_prune.session.session_lock

    @contextmanager
    def raced(cfg_, *arguments, **keywords):
        with real(cfg_, *arguments, **keywords) as held:
            log = session.log_dir(cfg_)
            log.mkdir(parents=True, exist_ok=True)
            (log / "written-while-waiting.json").write_text("{")
            yield held

    monkeypatch.setattr(restore_prune.session, "session_lock", raced)

    code, envelope = _drive(["--run", refused["run_id"], "restore", "prune"])

    assert envelope["cause"]["reason"] == "restore-prune-session-open", envelope
    assert made[5].is_dir()


def test_a_log_that_cannot_be_listed_is_said_as_that(installed, monkeypatch):
    made = _store(installed, [1, 2, 3, 4, 5, 300])

    def refused_listing(_directory):
        raise PermissionError("not this account's")

    monkeypatch.setattr(session, "_listed", refused_listing)

    code, envelope = _drive(["restore", "prune"])

    assert envelope["cause"]["reason"] == "restore-prune-session-open", envelope
    assert "cannot be listed" in envelope["cause"]["message"], envelope
    # The log's own directory is never listed as if it were a record in it.
    assert f"({session.log_dir(installed).name})" not in envelope["cause"]["message"], envelope
    assert made[5].is_dir()


def test_a_session_taking_a_kept_capture_after_the_answer_makes_it_stale(installed):
    """The screen said which captures open sessions hold, so a new hold is a new plan."""
    made = _store(installed, [1, 2, 3, 4, 5, 300])
    code, refused = _drive(["restore", "prune"])
    assert code == int(ExitCode.DECISION_REQUIRED), refused
    _drive(["run", "decide", refused["run_id"], CONFIRM, "prune", "--actor", "a-person"])
    _open_holding(installed, made[0])

    code, envelope = _drive(["--run", refused["run_id"], "restore", "prune"])

    assert code == int(ExitCode.DECISION_STALE), envelope
    assert made[5].is_dir()


def test_doctor_never_offers_the_prune_over_a_session_log_it_could_not_read(installed):
    _store(installed, [1, 2, 3, 4, 5, 300])
    log = session.log_dir(installed)
    log.mkdir(parents=True, exist_ok=True)
    (log / "written-by-a-later-build.json").write_text("{not json")

    found = _doctor_line(installed)

    assert found.status is Status.INFO, found
    assert "could not be read" in found.detail, found.detail
    assert "crate restore prune" not in found.detail, found.detail


def test_doctor_reads_a_held_capture_inside_thirty_days_as_within_the_rule(installed):
    made = _store(installed, [1, 2, 3, 4, 5, 25])
    _open_holding(installed, made[5])

    found = _doctor_line(installed)

    assert found.status is Status.OK, found
    assert "until they end" not in found.detail


# U1236: the prune after a write keeps what an open session could need, and prunes the rest


def _after_write(cfg, *, floor_days: float = 400) -> restore_retention.AutomaticPrune:
    return restore_retention.prune_after_write(
        cfg, floor=NOW - timedelta(days=floor_days), now=NOW
    )


def _open_since(cfg, capture: Path | None, *, days: float, **detail) -> session.SessionRecord:
    """An open session that began ``days`` before ``NOW``, its record naming ``capture`` or none."""
    record = _open_holding(cfg, capture, **detail)
    record.started = (NOW - timedelta(days=days)).isoformat()
    session.write_record(record, cfg)
    return record


def _written_store(cfg, ages) -> list[Path]:
    """A store as writes leave it: each capture named by the ended session that took it."""
    made = _store(cfg, ages)
    for capture, age in zip(made, ages, strict=True):
        ended = _open_since(cfg, capture, days=age)
        session.close_session(ended, cfg, state=session.SessionState.ABANDONED)
    return made


def _here(made: list[Path]) -> list[int]:
    return [index for index, path in enumerate(made) if path.is_dir()]


def test_a_write_prunes_behind_open_sessions_that_hold_nothing(cfg, floored):
    """The eight import sessions of the live library: begun before every snapshot in reach."""
    made = _store(cfg, [1, 2, 3, 4, 5, 40, 50, 300])
    for _index in range(8):
        _open_since(cfg, None, days=320, **{session.IMPORT_VERIFIED_KEY: "2026-09-23T10:00:00Z"})

    record = _write(cfg)

    assert record.state is session.SessionState.CLOSED
    assert _here(made) == [0, 1, 2, 3, 4, 7], "the last is older than the floor"
    said = session.read_record(record.session_id, cfg).detail
    assert sorted(said[session.PRUNED_KEY]) == sorted(str(path) for path in made[5:7])
    assert said[session.AUTOMATIC_PRUNE_KEY]["refused"] is None


def _by_directory(capture: Path) -> Path:
    return capture


def _by_database(capture: Path) -> Path:
    found = rb_writer.snapshot_database_in(capture)
    assert found is not None
    return found


def _by_another_mount(capture: Path) -> Path:
    return Path("/mounted-elsewhere/history/snapshots") / capture.name


def _by_a_file_on_another_mount(capture: Path) -> Path:
    return _by_another_mount(capture) / "master.db"


def _by_an_alias(capture: Path) -> Path:
    alias = capture.parent.parent / "an-alias"
    alias.symlink_to(capture, target_is_directory=True)
    return alias


@pytest.mark.parametrize(
    "spelled",
    [_by_directory, _by_database, _by_another_mount, _by_a_file_on_another_mount, _by_an_alias],
)
def test_a_write_keeps_the_snapshot_an_open_session_names_however_spelled(cfg, floored, spelled):
    made = _store(cfg, [1, 2, 3, 4, 5, 40, 50, 60])
    _open_since(cfg, spelled(made[6]), days=55)

    _write(cfg)

    assert _here(made) == [0, 1, 2, 3, 4, 6]


@pytest.mark.parametrize("state", [session.SessionState.OPEN, session.SessionState.AWAITING_IMPORT])
def test_a_session_naming_no_snapshot_keeps_the_newest_one_made_before_it_began(cfg, state):
    """What a restore would put the database back to before it (R-2630)."""
    made = _written_store(cfg, [1, 2, 3, 4, 5, 40, 50, 60])
    record = _open_since(cfg, None, days=45)
    record.state = state
    session.write_record(record, cfg)

    pruned = _after_write(cfg)

    assert pruned.refused is None
    assert _here(made) == [0, 1, 2, 3, 4, 6]
    # The gated prune shows it to a person, who may delete it.
    assert restore.prune(cfg, now=NOW, hold_open_sessions=True) == (made[6],)


def test_a_session_whose_own_snapshot_is_gone_keeps_the_one_before_it(cfg):
    made = _written_store(cfg, [1, 2, 3, 4, 5, 40, 50, 60])
    _open_since(cfg, made[0].parent / "deleted-by-hand", days=45)

    _after_write(cfg)

    assert _here(made) == [0, 1, 2, 3, 4, 6]


def test_a_start_with_no_offset_is_read_as_utc(cfg):
    made = _written_store(cfg, [1, 2, 3, 4, 5, 40, 50, 60])
    record = _open_since(cfg, None, days=45)
    record.started = record.started.removesuffix("+00:00")
    session.write_record(record, cfg)

    assert _after_write(cfg).refused is None
    assert _here(made) == [0, 1, 2, 3, 4, 6]


def test_two_open_sessions_each_keep_their_own(cfg):
    made = _written_store(cfg, [1, 2, 3, 4, 5, 40, 50, 60, 70])
    _open_since(cfg, made[7], days=65)
    _open_since(cfg, None, days=45)

    _after_write(cfg)

    assert _here(made) == [0, 1, 2, 3, 4, 6, 7]


def test_an_ended_session_keeps_nothing_from_the_prune_after_a_write(cfg):
    made = _store(cfg, [1, 2, 3, 4, 5, 40, 50])
    for capture in (made[5], None):
        ended = _open_since(cfg, capture, days=45)
        session.close_session(ended, cfg, state=session.SessionState.ABANDONED)

    _after_write(cfg)

    assert _here(made) == [0, 1, 2, 3, 4]


def _unreadable_record(cfg) -> Path:
    log = session.log_dir(cfg)
    log.mkdir(parents=True, exist_ok=True)
    damaged = log / "written-by-a-later-build.json"
    damaged.write_text("{not json")
    return damaged


def test_an_unreadable_record_refuses_the_whole_prune_after_a_write(cfg):
    made = _store(cfg, [1, 2, 3, 4, 5, 40, 50])
    damaged = _unreadable_record(cfg)

    kept = _after_write(cfg)

    assert kept.removed == () and "cannot read" in (kept.refused or ""), kept
    assert _here(made) == list(range(7))
    damaged.unlink()
    assert set(_after_write(cfg).removed) == set(made[5:])


def test_a_session_that_does_not_say_when_it_began_refuses_the_whole_prune(cfg):
    made = _store(cfg, [1, 2, 3, 4, 5, 40, 50])
    record = _open_since(cfg, None, days=45)
    record.started = "some time ago"
    session.write_record(record, cfg)

    kept = _after_write(cfg)

    assert kept.removed == () and record.session_id in (kept.refused or ""), kept
    assert _here(made) == list(range(7))


def test_a_protection_that_cannot_be_read_is_a_refusal_not_a_clean_prune(cfg, monkeypatch):
    made = _store(cfg, [1, 2, 3, 4, 5, 40])

    def broken(*_arguments, **_keywords):
        raise RuntimeError("made up")

    monkeypatch.setattr(rb_writer, "default_protected_snapshot_paths", broken)

    kept = _after_write(cfg)

    assert kept.removed == () and "could not be read" in (kept.refused or ""), kept
    assert made[5].is_dir()


def test_the_prune_after_a_write_runs_under_the_lock_its_caller_holds(cfg):
    made = _store(cfg, [1, 2, 3, 4, 5, 40])

    with session.session_lock(cfg):
        pruned = _after_write(cfg)

    assert pruned == restore_retention.AutomaticPrune(removed=(made[5],))


def test_a_failure_that_says_nothing_is_still_a_refusal(cfg, monkeypatch):
    _store(cfg, [1, 2, 3, 4, 5, 40])

    def silent(*_arguments, **_keywords):
        raise OSError

    monkeypatch.setattr(restore_retention.shutil, "rmtree", silent)

    assert _after_write(cfg) == restore_retention.AutomaticPrune(refused="OSError")


def test_doctor_says_when_the_last_prune_after_a_write_refused_and_why(cfg, floored):
    _store(cfg, [1, 2, 3])
    waiting = _open_since(cfg, None, days=45)
    waiting.started = "some time ago"
    session.write_record(waiting, cfg)

    wrote = _write(cfg)

    assert wrote.state is session.SessionState.CLOSED
    at = session.read_record(wrote.session_id, cfg).detail[session.AUTOMATIC_PRUNE_KEY]["at"]
    found = _doctor_line(cfg)
    assert found.status is Status.INFO, found
    assert at in found.detail and waiting.session_id in found.detail, found.detail
    assert "does not say when it began" in found.detail

    # A later one that runs is the last, so the refusal is no longer said.
    session.close_session(waiting, cfg, state=session.SessionState.ABANDONED)
    _write(cfg, stamp="the-next-write")
    after = _doctor_line(cfg)
    assert "prune after a write" not in after.detail, after.detail
    assert after.status is Status.OK, after


@pytest.mark.parametrize("ages, damaged", [([1, 2, 300], False), ([1, 2, 3, 4, 5, 300], False), ([1], True)])
def test_doctor_says_the_refusal_beside_whatever_else_it_says(cfg, ages, damaged):
    _store(cfg, ages)
    ended = _open_holding(
        cfg, None, **{session.AUTOMATIC_PRUNE_KEY: {"at": "2027-06-01T00:00:00+00:00", "refused": "made up"}}
    )
    session.close_session(ended, cfg, state=session.SessionState.ABANDONED)
    if damaged:
        _unreadable_record(cfg)

    found = _doctor_line(cfg)

    assert found.status is Status.INFO, found
    assert "at 2027-06-01T00:00:00+00:00" in found.detail and "made up" in found.detail


@pytest.mark.parametrize("noted", ["refused", 7, {}, {"refused": "made up"}])
def test_doctor_reads_past_a_prune_note_it_does_not_know(cfg, noted):
    _store(cfg, [1, 2])
    session.close_session(
        _open_holding(cfg, None, **{session.AUTOMATIC_PRUNE_KEY: noted}),
        cfg, state=session.SessionState.ABANDONED,
    )

    assert _doctor_line(cfg).status is Status.OK


def test_a_way_back_the_rule_already_keeps_spares_no_other(cfg):
    made = _written_store(cfg, [1, 2, 3, 4, 5, 40, 50])
    _open_since(cfg, None, days=2.5)

    _after_write(cfg)

    assert _here(made) == [0, 1, 2, 3, 4]


def _unverified(cfg, capture: Path) -> None:
    said = json.loads((capture / "capture.json").read_text())
    (capture / "capture.json").write_text(json.dumps({**said, "integrity_verified": False}))


def _killed_before_its_manifest(cfg, capture: Path) -> None:
    (capture / "capture.json").unlink()


def _missing_a_file(cfg, capture: Path) -> None:
    manifest = capture / "capture.json"
    said = json.loads(manifest.read_text())
    said["sources"].append({"source": "/made-up", "captured": str(capture / "gone"), "directory": False})
    manifest.write_text(json.dumps(said))


def _of_a_later_shape(cfg, capture: Path) -> None:
    (capture / "capture.json").write_text(json.dumps({"schema_version": 1}))


def _named_by_no_session(cfg, capture: Path) -> None:
    for record in session.records(cfg):
        if record.snapshot_path == str(capture):
            session.log_path(record.session_id, cfg).unlink()


@pytest.mark.parametrize("spoil", [
    _unverified, _killed_before_its_manifest, _missing_a_file, _of_a_later_shape, _named_by_no_session,
])
def test_a_snapshot_no_restore_could_use_is_kept_and_never_stands_in_for_a_good_one(cfg, spoil):
    """Review round one: a failed write's leftover was kept and the good one before it deleted."""
    made = _written_store(cfg, [1, 2, 3, 4, 5, 40, 46, 50, 60])
    spoil(cfg, made[6])
    aged = _aged(made[6], days=46)
    _open_since(cfg, None, days=45)

    pruned = _after_write(cfg)

    assert pruned.refused is None
    assert _here(made) == [0, 1, 2, 3, 4, 6, 7], aged.name


def test_a_session_whose_own_snapshot_is_no_good_keeps_the_one_before_it_too(cfg):
    made = _written_store(cfg, [1, 2, 3, 4, 5, 40, 50, 60])
    _unverified(cfg, made[5])
    _aged(made[5], days=40)
    _open_since(cfg, made[5], days=45)

    _after_write(cfg)

    assert _here(made) == [0, 1, 2, 3, 4, 5, 6]


def test_a_snapshot_written_into_since_is_still_read_as_made_when_its_name_says(cfg):
    """Anything put in the folder moves the folder's time on, past the session it precedes."""
    made = _written_store(cfg, [1, 2, 3, 4, 5, 60])
    when = NOW - timedelta(days=50)
    stamped = take_capture(cfg, stamp=f"{when:%Y-%m-%dT%H%M%SZ}-made-up").root
    _open_since(cfg, stamped, days=50)
    ended = next(r for r in session.records(cfg) if r.snapshot_path == str(stamped))
    session.close_session(ended, cfg, state=session.SessionState.ABANDONED)
    _aged(stamped, days=40)
    _open_since(cfg, None, days=45)

    _after_write(cfg)

    assert stamped.is_dir()
    assert _here(made) == [0, 1, 2, 3, 4]


def test_doctor_names_the_way_back_the_gated_prune_would_delete(cfg):
    made = _written_store(cfg, [1, 2, 3, 4, 5, 40, 50, 60])
    waiting = _open_since(cfg, None, days=45)
    _after_write(cfg)
    assert _here(made) == [0, 1, 2, 3, 4, 6]

    said = _doctor_line(cfg).detail

    assert "hold none" not in said, said
    assert (
        "1 of the 1 that crate restore prune deletes would put the database back to before "
        f"open session(s) {waiting.session_id}" in said
    ), said
    assert "cannot be restored from" not in said, said


def test_doctor_says_a_start_it_cannot_read(cfg):
    _written_store(cfg, [1, 2, 3, 4, 5, 40])
    waiting = _open_since(cfg, None, days=45)
    waiting.started = "some time ago"
    session.write_record(waiting, cfg)

    found = _doctor_line(cfg)

    assert found.status is Status.INFO
    assert "does not say when it began" in found.detail and "hold none" not in found.detail
    assert "the prune after a write deletes nothing now" in found.detail, found.detail


def test_a_recorded_path_that_loops_never_breaks_doctor_and_prunes_nothing(cfg):
    made = _store(cfg, [1, 2, 3, 4, 5, 40])
    loop = made[0].parent.parent / "a-loop"
    loop.symlink_to(loop)
    _open_since(cfg, loop / "x", days=45)

    assert _doctor_line(cfg).status is Status.INFO
    _after_write(cfg)
    assert made[5].is_dir()


def test_doctor_never_calls_a_snapshot_no_restore_could_use_a_way_back(cfg):
    """Review round two: a first write that failed its check leaves nothing to go back to."""
    made = _written_store(cfg, [1, 2, 3, 4, 5, 50])
    _unverified(cfg, made[5])
    _aged(made[5], days=50)
    _open_since(cfg, None, days=45)
    _after_write(cfg)
    assert made[5].is_dir()

    said = _doctor_line(cfg).detail

    assert "1 of the 1 that crate restore prune deletes cannot be restored from" in said, said
    assert "would put the database back" not in said, said


def test_doctor_tells_a_held_snapshot_from_a_way_back(cfg):
    made = _written_store(cfg, [1, 2, 3, 4, 5, 40, 50, 60])
    holder = _open_since(cfg, made[7], days=65)
    waiting = _open_since(cfg, None, days=45)

    said = _doctor_line(cfg).detail

    assert f"undo of open session(s) {holder.session_id}, until they end" in said, said
    assert "1 of the 2 that crate restore prune deletes would put the database back" in said, said
    assert said.count(waiting.session_id) == 1


def test_a_manifest_of_the_wrong_types_is_kept_and_never_breaks_doctor(cfg):
    made = _written_store(cfg, [1, 2, 3, 4, 5, 40, 50, 60])
    manifest = made[6] / "capture.json"
    manifest.write_text(json.dumps({**json.loads(manifest.read_text()), "sources": ["a-string"]}))
    _aged(made[6], days=50)
    ended = _open_since(cfg, None, days=45)
    ended.snapshot_path = 7
    ended.state = session.SessionState.ABANDONED
    session.write_record(ended, cfg)
    _open_since(cfg, None, days=45)

    assert _doctor_line(cfg).status is Status.INFO
    assert _after_write(cfg).refused is None
    assert _here(made) == [0, 1, 2, 3, 4, 6, 7]
