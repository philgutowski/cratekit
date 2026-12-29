"""U1231: a files backup finishes while the swipe service writes its answers.

The library's state folder holds two SQLite stores in write-ahead mode. Each is
backed up as one copy that opens and holds every committed answer, and its side
files are left out of the walk and the mirror by the store's own path. Driven
through the real rclone between temporary folders, as
``tests/test_backup_quick.py`` does, and each copy is proven by opening it off
the mirror and reading an answer that only the write-ahead file held.
"""

from __future__ import annotations

import json
import shutil
import sqlite3
import tempfile
import threading
from contextlib import closing, nullcontext
from datetime import timedelta
from pathlib import Path

import pytest

from cratekit.core import backup_facts, jobs, private_store, review
from cratekit.modules.tools import backup, backup_record, backup_stores
from cratekit.swipe import answers
from cratekit.swipe import store as swipe_store
from tests.test_backup_comparison import _held
from tests.test_backup_comparison import _nothing_is_running as _nothing_is_running  # noqa: PLC0414
from tests.test_backup_comparison import cfg as cfg  # noqa: PLC0414
from tests.test_backup_quick import (
    FILES,
    MOMENT,
    Counting,
    _ages,
    _another_volume,
    _backup,
    _planned,
    _portion,
    _remote,
    _unlistable,
    _write,
)
from tests.test_backup_quick import music as music  # noqa: PLC0414
from tests.test_backup_quick import real_rclone as real_rclone  # noqa: PLC0414

HOUR = timedelta(hours=1)
SIDES = ("-wal", "-shm")


@pytest.fixture(autouse=True)
def copies_go(tmp_path, monkeypatch):
    """Every copy is taken under one folder, which each run leaves empty."""
    folder = tmp_path / "scratch"
    folder.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(folder))
    yield
    assert list(folder.iterdir()) == [], "a copy of a store was left behind"


def _swipe(cfg) -> Path:
    return swipe_store.store_path(cfg)


def _rel(cfg, path: Path) -> str:
    return path.relative_to(cfg.library.root).as_posix()


def _service(cfg) -> swipe_store.AnswerStore:
    """The store as the swipe service holds it, no checkpoint moving an answer."""
    held = swipe_store.open_store(cfg)
    held.conn.execute("PRAGMA wal_autocheckpoint=0")
    return held


def _answer(held, name: str) -> None:
    swipe_store.record(held, [answers.Answer(
        phone="phone-a", answer_id=name, content_id="101", artist="An Artist", title="A Title",
        location="Music/a.flac", kind=answers.Kind("like"), value="",
        phone_time=answers.phone_instant(MOMENT.isoformat()),
    )], now=MOMENT.isoformat())


def _folded(held) -> None:
    held.conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")


def _ids(path: Path, *, table: str = "answers", column: str = "answer_id") -> list[str]:
    with closing(sqlite3.connect(path)) as conn:
        return [row[0] for row in conn.execute(f"SELECT {column} FROM {table} ORDER BY 1")]


def _backed_up(cfg, tmp_path, store: Path | None = None) -> Path:
    """The mirror's copy taken off it, side files too if it holds any, to open."""
    store = store or _swipe(cfg)
    mirrored = _remote(tmp_path) / "mirror" / _rel(cfg, store)
    taken = Path(tempfile.mkdtemp(dir=tmp_path)) / store.name
    for suffix in ("", *SIDES):
        if mirrored.with_name(mirrored.name + suffix).exists():
            shutil.copy(mirrored.with_name(mirrored.name + suffix), taken.parent)
    return taken


def _on_the_mirror(cfg, tmp_path) -> set[str]:
    return {rel for rel in _held(_remote(tmp_path) / "mirror") if ".db" in rel and "Music" not in rel}


class Meddling(Counting):
    """The real rclone, with something done to the library just before one command."""

    def __init__(self, label: str, act) -> None:
        super().__init__()
        self.label, self.act = label, act

    def __call__(self, command):
        if command.label == self.label:
            self.act()
        return super().__call__(command)


# The side files come and go, and no backup fails for it


@pytest.mark.parametrize("before", ["there", "gone"])
def test_a_side_file_that_comes_or_goes_after_the_walk_never_fails_a_backup(
    cfg, music, tmp_path, before
):
    """The shared memory file present at the walk and gone at the send, and the reverse."""
    held = _service(cfg)
    _answer(held, "first")
    if before == "gone":
        held.close()
        for suffix in SIDES:
            _swipe(cfg).with_name("answers.db" + suffix).unlink(missing_ok=True)
    _write(music / "added.flac", b"added")

    def turned():
        if before == "there":
            held.close()
        else:
            opened.append(_service(cfg))
            _answer(opened[0], "second")

    opened: list = []
    runner = Meddling(backup.QUICK_SEND, turned)
    _, outcome = _backup(cfg, at=MOMENT + HOUR, runner=runner)
    for one in opened:
        one.close()
    files = _portion(outcome, FILES)
    assert files.ran, files
    assert _ids(_backed_up(cfg, tmp_path))[0] == "first"
    assert _ages(cfg, MOMENT + HOUR)["files"] == timedelta(0)


def test_a_side_file_gone_at_the_walk_and_back_before_the_archive_does_not_refuse(
    cfg, music, tmp_path
):
    """What failed on the installed build: the run sent everything, then refused."""
    held = _service(cfg)
    _answer(held, "first")
    _backup(cfg, at=MOMENT + HOUR)
    held.close()
    for suffix in SIDES:
        _swipe(cfg).with_name("answers.db" + suffix).unlink(missing_ok=True)
    (music / "removed.flac").unlink()

    opened: list = []
    runner = Meddling(backup.QUICK_ARCHIVE, lambda: opened.append(_service(cfg)))
    plan = backup.plan_backup(cfg, now=MOMENT + 2 * HOUR, only=FILES, settings_dirs=())
    opened.append(_service(cfg))
    outcome = backup.run_backup(cfg, plan, runner=runner, now=MOMENT + 2 * HOUR)
    assert _swipe(cfg).with_name("answers.db-shm").exists()
    for one in opened:
        one.close()
    files = _portion(outcome, FILES)
    assert files.ran and files.kind == backup_facts.KIND_QUICK, files
    assert runner.fed(backup.QUICK_ARCHIVE) == ["Music/removed.flac"]
    assert _ages(cfg, MOMENT + 2 * HOUR)["files"] == timedelta(0)


# The copy opens and holds every committed answer


@pytest.mark.parametrize("full", [True, False])
def test_an_answer_only_the_write_ahead_file_holds_is_in_the_backed_up_copy(
    cfg, music, tmp_path, full
):
    with _service(cfg) as held:
        _answer(held, "folded")
        _folded(held)
        _backup(cfg, at=MOMENT + HOUR)
        _answer(held, "in the log alone")
        alone = tmp_path / "main-file-alone.db"
        shutil.copy(_swipe(cfg), alone)
        assert _ids(alone) == ["folded"], "the answer was not in the log alone"

        _, outcome = _backup(cfg, at=MOMENT + 2 * HOUR, check=full)

        files = _portion(outcome, FILES)
        assert files.ran, files
        assert files.kind == (backup_facts.KIND_FULL if full else backup_facts.KIND_QUICK)
        assert _on_the_mirror(cfg, tmp_path) == {_rel(cfg, _swipe(cfg))}
        assert _ids(_backed_up(cfg, tmp_path)) == ["folded", "in the log alone"]


def test_an_answer_folded_in_and_another_recorded_while_it_runs_are_both_held(
    cfg, music, tmp_path
):
    """A checkpoint between two sends, which a file by file copy loses an answer to."""
    with _service(cfg) as held:
        _answer(held, "first")

        def meanwhile():
            _folded(held)
            _answer(held, "second")

        runner = Meddling(backup.MIRROR, meanwhile)
        _, outcome = _backup(cfg, at=MOMENT + HOUR, check=True, runner=runner)
        assert _portion(outcome, FILES).ran
        assert _ids(_backed_up(cfg, tmp_path)) == ["first", "second"]


def test_the_review_queue_is_backed_up_the_same_way(cfg, music, tmp_path):
    with review.open_store(cfg) as queue:
        queue.conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        queue.conn.execute("PRAGMA wal_autocheckpoint=0")
        queue.conn.execute("CREATE TABLE asked (name TEXT)")
        queue.conn.execute("INSERT INTO asked VALUES ('in the log alone')")
        _, outcome = _backup(cfg, at=MOMENT + HOUR)
        assert _portion(outcome, FILES).ran
        taken = _backed_up(cfg, tmp_path, review.queue_path(cfg))
        assert _ids(taken, table="asked", column="name") == ["in the log alone"]


def test_a_store_made_while_a_full_check_runs_is_sent_and_not_archived(cfg, music, tmp_path):
    review.open_store(cfg).close()
    opened: list = []

    def paired():
        opened.append(_service(cfg))
        _answer(opened[0], "first")

    _, outcome = _backup(
        cfg, at=MOMENT + HOUR, check=True, runner=Meddling(backup.MIRROR, paired)
    )
    opened[0].close()
    assert _portion(outcome, FILES).ran
    assert _ids(_backed_up(cfg, tmp_path)) == ["first"]


@pytest.mark.parametrize("full", [True, False])
def test_a_first_store_made_while_a_backup_runs_is_no_success_and_the_next_sends_it(
    cfg, music, tmp_path, full
):
    _backup(cfg, at=MOMENT + HOUR)
    _write(music / "added.flac", b"added")

    def paired():
        with _service(cfg) as held:
            _answer(held, "first")

    plan, outcome = _backup(
        cfg, at=MOMENT + 2 * HOUR, check=full,
        runner=Meddling(backup.MIRROR if full else backup.QUICK_SEND, paired),
    )
    assert backup.STORE_SEND not in [c.label for p in plan.portions for c in p.commands]
    files = _portion(outcome, FILES)
    assert not files.ran and "answers.db was made while this backup ran" in files.detail
    assert _ages(cfg, MOMENT + 2 * HOUR).get("files") != timedelta(0)

    _, outcome = _backup(cfg, at=MOMENT + 3 * HOUR)
    assert _portion(outcome, FILES).ran
    assert _ids(_backed_up(cfg, tmp_path)) == ["first"]


# An older build's mirror


def test_the_side_files_an_older_build_sent_are_archived_before_the_copy_is_sent(
    cfg, music, tmp_path
):
    """A stale log left beside the new copy would be replayed over it."""
    with _service(cfg) as held:
        _answer(held, "first")
        mirrored = _remote(tmp_path) / "mirror" / _rel(cfg, _swipe(cfg))
        mirrored.parent.mkdir(parents=True, exist_ok=True)
        for suffix in ("", *SIDES):
            shutil.copy(_swipe(cfg).with_name("answers.db" + suffix), mirrored.parent)
        _folded(held)
        _answer(held, "second")

        at = MOMENT + HOUR
        runner = Counting()
        _, outcome = _backup(cfg, at=at, check=True, runner=runner)
    assert _portion(outcome, FILES).ran
    labels = runner.labels()
    assert labels.index(backup.STORE_ARCHIVE) < labels.index(backup.STORE_SEND)
    assert _on_the_mirror(cfg, tmp_path) == {_rel(cfg, _swipe(cfg))}
    assert _ids(_backed_up(cfg, tmp_path)) == ["first", "second"]
    archived = _held(_remote(tmp_path) / "archive" / backup.stamp_for(at))
    assert {f"{_rel(cfg, _swipe(cfg))}{suffix}" for suffix in ("", *SIDES)} <= set(archived)


# The record: a skip stays a skip, an answer in the log alone is a change


def test_a_store_nobody_answered_is_a_skip_and_an_answer_in_the_log_is_a_change(cfg, music):
    with _service(cfg) as held:
        _answer(held, "first")
        _backup(cfg, at=MOMENT + HOUR)
        assert _planned(cfg, MOMENT + 2 * HOUR).kind == backup_facts.KIND_SKIPPED
        _folded(held)
        assert _planned(cfg, MOMENT + 2 * HOUR).kind == backup_facts.KIND_SKIPPED, (
            "a checkpoint recorded no answer"
        )
        _answer(held, "second")
        plan = _planned(cfg, MOMENT + 2 * HOUR)
        assert plan.kind == backup_facts.KIND_QUICK
        assert sum(plan.changes.values()) == 1, plan.changes
        assert [c.label for c in plan.commands if c.label in backup_stores.LABELS] == [
            backup.STORE_ARCHIVE, backup.STORE_SEND,
        ]


def test_a_quick_run_that_sends_no_store_keeps_what_the_record_held_of_it(cfg, music):
    with _service(cfg) as held:
        _answer(held, "first")
        _backup(cfg, at=MOMENT + HOUR)
        _write(music / "added.flac", b"added")
        runner = Counting()
        _, outcome = _backup(cfg, at=MOMENT + 2 * HOUR, runner=runner)
        assert _portion(outcome, FILES).ran
        assert not backup_stores.LABELS & set(runner.labels())
        assert backup_record.read_manifest()[0].entries[_rel(cfg, _swipe(cfg))].sha256
        assert _planned(cfg, MOMENT + 3 * HOUR).kind == backup_facts.KIND_SKIPPED


def test_the_copy_sent_is_the_one_counted_and_recorded(cfg, music, tmp_path):
    with _service(cfg) as held:
        _answer(held, "first")
        _backup(cfg, at=MOMENT + HOUR)
        _answer(held, "second")
        _write(music / "added.flac", b"added")
        runner = Meddling(backup.QUICK_SEND, lambda: _answer(held, "third"))
        _, outcome = _backup(cfg, at=MOMENT + 2 * HOUR, runner=runner)
        files = _portion(outcome, FILES)
        rel = _rel(cfg, _swipe(cfg))
        size = (_remote(tmp_path) / "mirror" / rel).stat().st_size
        # The fact file the run before wrote is the third file sent.
        # Those two and the store each replaced a copy, which was archived.
        assert files.comparison["sent"] == 3 and files.comparison["mode"] == "quick"
        assert files.comparison["archived"] == 2
        assert files.measures["sent"]["new"] == {"files": 1, "bytes": 5}
        assert files.measures["sent"]["changed"]["files"] == 2
        kept = backup_record.read_manifest()[0].entries[rel]
        assert kept.size == size
        assert _ids(_backed_up(cfg, tmp_path)) == ["first", "second", "third"]
        assert _planned(cfg, MOMENT + 3 * HOUR).kind == backup_facts.KIND_SKIPPED


def test_a_full_check_counts_the_store_it_sent(cfg, music):
    with _service(cfg) as held:
        _answer(held, "first")
        _, outcome = _backup(cfg, at=MOMENT + HOUR, check=True)
    files = _portion(outcome, FILES)
    # The fact file the first run wrote, and the store.
    assert files.comparison["sent"] == 2, files.comparison
    assert files.measures["sent"]["new"]["files"] + files.measures["sent"]["changed"]["files"] == 2


def test_the_bytes_counted_are_the_copys_when_the_plan_could_not_take_one(
    cfg, music, monkeypatch
):
    real = backup_stores.copy_whole
    locked = iter([True])

    def once(source, target):
        if next(locked, False):
            raise sqlite3.OperationalError("database is locked")
        real(source, target)

    with _service(cfg) as held:
        _answer(held, "first")
        monkeypatch.setattr(backup_stores, "copy_whole", once)
        _, outcome = _backup(cfg, at=MOMENT + HOUR)
    files = _portion(outcome, FILES)
    kept = backup_record.read_manifest()[0].entries[_rel(cfg, _swipe(cfg))]
    assert files.ran and kept.size > 0
    assert files.measures["sent"]["new"]["bytes"] >= kept.size


@pytest.mark.parametrize("full", [True, False])
def test_a_store_gone_between_the_plan_and_the_send_is_no_backup_that_succeeded(
    cfg, music, tmp_path, full
):
    with _service(cfg) as held:
        _answer(held, "first")
        _backup(cfg, at=MOMENT + HOUR)
        _answer(held, "never sent")
        plan = backup.plan_backup(
            cfg, now=MOMENT + 2 * HOUR, only=FILES, settings_dirs=(), check=full
        )
    _removed(cfg)
    outcome = backup.run_backup(cfg, plan, runner=Counting(), now=MOMENT + 2 * HOUR)
    files = _portion(outcome, FILES)
    assert files.ran is False and "is gone now" in files.detail, files
    assert _ages(cfg, MOMENT + 2 * HOUR)["files"] == HOUR
    assert _ids(_backed_up(cfg, tmp_path)) == ["first"]


# Anything else that came back still refuses


@pytest.mark.parametrize(
    "rel",
    [
        "Music/removed.flac",
        "Music/answers.db-shm",
        ".cratekit/local/other.db-shm",
        ".cratekit/local/swipe/answers.db-shm.txt",
    ],
)
def test_any_other_path_that_came_back_still_refuses_the_archive(cfg, music, tmp_path, rel):
    """Matched by its store: an ending alone, a music file's or a stranger's, excuses nothing."""
    path = cfg.library.root / rel
    _write(path, b"one of a kind")
    _backup(cfg, at=MOMENT + HOUR)
    path.unlink()
    plan = backup.plan_backup(cfg, now=MOMENT + 2 * HOUR, only=FILES, settings_dirs=())
    _write(path, b"one of a kind")
    runner = Counting()
    outcome = backup.run_backup(cfg, plan, runner=runner, now=MOMENT + 2 * HOUR)
    files = _portion(outcome, FILES)
    assert files.ran is False
    assert f"nothing was archived: {rel} was found removed by the walk" in files.detail
    assert backup.QUICK_ARCHIVE not in runner.labels()
    assert (_remote(tmp_path) / "mirror" / rel).read_bytes() == b"one of a kind"


def _removed(cfg) -> None:
    for suffix in ("", *SIDES):
        _swipe(cfg).with_name("answers.db" + suffix).unlink(missing_ok=True)


@pytest.mark.parametrize("full", [True, False])
def test_a_store_removed_from_the_library_is_archived(cfg, music, tmp_path, full):
    with _service(cfg) as held:
        _answer(held, "first")
        _backup(cfg, at=MOMENT + HOUR)
    _removed(cfg)
    at = MOMENT + 2 * HOUR
    _, outcome = _backup(cfg, at=at, check=full)
    assert _portion(outcome, FILES).ran
    assert _on_the_mirror(cfg, tmp_path) == set()
    assert _rel(cfg, _swipe(cfg)) in _held(_remote(tmp_path) / "archive" / backup.stamp_for(at))
    assert _planned(cfg, MOMENT + 3 * HOUR).kind == backup_facts.KIND_SKIPPED


def test_a_store_found_removed_and_there_again_refuses(cfg, music, tmp_path):
    with _service(cfg) as held:
        _answer(held, "first")
        _backup(cfg, at=MOMENT + HOUR)
    _removed(cfg)
    plan = backup.plan_backup(cfg, now=MOMENT + 2 * HOUR, only=FILES, settings_dirs=())
    with _service(cfg) as held:
        _answer(held, "another")
        runner = Counting()
        outcome = backup.run_backup(cfg, plan, runner=runner, now=MOMENT + 2 * HOUR)
    files = _portion(outcome, FILES)
    assert files.ran is False and "no store was sent or archived" in files.detail
    assert "is there again" in files.detail
    assert not backup_stores.LABELS & set(runner.labels())
    assert _ids(_backed_up(cfg, tmp_path)) == ["first"]
    assert backup_record.read_manifest()[0] is None, "the next run must be the full check"


def test_a_store_is_sent_only_while_the_root_is_the_volume_walked(cfg, music, monkeypatch):
    with _service(cfg) as held:
        _answer(held, "first")
        plan = backup.plan_backup(cfg, now=MOMENT + HOUR, only=FILES, settings_dirs=(), check=True)
        runner = Meddling(backup.MIRROR, lambda: _another_volume(monkeypatch, cfg.library.root))
        outcome = backup.run_backup(cfg, plan, runner=runner, now=MOMENT + HOUR)
    files = _portion(outcome, FILES)
    assert files.ran is False and "another volume" in files.detail, files
    assert not backup_stores.LABELS & set(runner.labels())


# A store that cannot be copied whole is never a backup that succeeded


def _damage(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"not a database at all" * 400)


@pytest.mark.parametrize("full", [True, False])
def test_a_store_that_cannot_be_copied_fails_the_backup_and_names_it(cfg, music, tmp_path, full):
    with _service(cfg) as held:
        _answer(held, "first")
        _backup(cfg, at=MOMENT + HOUR)
    _removed(cfg)
    _damage(_swipe(cfg))
    _write(music / "added.flac", b"added")
    runner = Counting()
    _, outcome = _backup(cfg, at=MOMENT + 2 * HOUR, check=full, runner=runner)
    files = _portion(outcome, FILES)
    assert files.ran is False, files
    assert _rel(cfg, _swipe(cfg)) in files.detail and "could not be copied whole" in files.detail
    assert _ages(cfg, MOMENT + 2 * HOUR)["files"] == HOUR, "a failed backup published an age"
    # The music is on the mirror, and the store's last good copy is untouched.
    assert (_remote(tmp_path) / "mirror" / "Music" / "added.flac").read_bytes() == b"added"
    assert not backup_stores.LABELS & set(runner.labels())
    assert _ids(_backed_up(cfg, tmp_path)) == ["first"]
    kept = backup_record.read_manifest()[0]
    assert (kept is None) is full, "a quick run that failed keeps its record once"
    assert _planned(cfg, MOMENT + 3 * HOUR).kind != backup_facts.KIND_SKIPPED


def test_a_store_that_cannot_be_looked_at_is_never_read_as_gone(cfg, music, tmp_path, monkeypatch):
    with _service(cfg) as held:
        _answer(held, "first")
        _backup(cfg, at=MOMENT + HOUR)
        real = backup_stores.os.stat

        def refused(path, *args, **kwargs):
            if Path(path) == _swipe(cfg):
                raise PermissionError(13, "Permission denied")
            return real(path, *args, **kwargs)

        monkeypatch.setattr(backup_stores.os, "stat", refused)
        assert backup_stores.present(cfg) == (_rel(cfg, _swipe(cfg)),)
        for full in (False, True):
            _, outcome = _backup(cfg, at=MOMENT + 2 * HOUR, check=full)
            files = _portion(outcome, FILES)
            assert files.ran is False and "could not be read" in files.detail, files
    assert _ids(_backed_up(cfg, tmp_path)) == ["first"]


def test_a_copy_that_does_not_pass_the_check_is_refused(tmp_path):
    source = tmp_path / "source.db"
    with closing(sqlite3.connect(source)) as conn:
        conn.execute("CREATE TABLE a (x TEXT)")
        conn.execute("CREATE INDEX i ON a (x)")
        conn.executemany("INSERT INTO a VALUES (?)", [("x" * 200 + str(n),) for n in range(400)])
        conn.commit()
    raw = bytearray(source.read_bytes())
    raw[4096 * 5 : 4096 * 6] = b"\xff" * 4096
    source.write_bytes(raw)
    with pytest.raises(sqlite3.DatabaseError):
        backup_stores.copy_whole(source, tmp_path / "copy.db")


def test_a_store_that_stays_locked_is_given_up_on(tmp_path, monkeypatch):
    source = tmp_path / "source.db"
    monkeypatch.setattr(backup_stores, "COPY_SECONDS", 0.0)
    monkeypatch.setattr(backup_stores, "LOCK_SECONDS", 0.0)
    with closing(sqlite3.connect(source, isolation_level=None, check_same_thread=False)) as conn:
        conn.execute("CREATE TABLE a (x TEXT)")
        conn.execute("BEGIN EXCLUSIVE")
        # Let go in the end, so a copy that never gave up ends in a failure here.
        letting_go = threading.Timer(5, lambda: conn.execute("ROLLBACK"))
        letting_go.start()
        try:
            with pytest.raises(sqlite3.OperationalError, match="locked"):
                backup_stores.copy_whole(source, tmp_path / "copy.db")
        finally:
            letting_go.cancel()
            letting_go.join()


def test_a_failed_send_of_a_store_is_sent_again_by_the_next_quick_run(cfg, music, tmp_path):
    with _service(cfg) as held:
        _answer(held, "first")
        _backup(cfg, at=MOMENT + HOUR)
        _answer(held, "second")
        _, failed = _backup(cfg, at=MOMENT + 2 * HOUR, runner=Counting(fail=backup.STORE_SEND))
        files = _portion(failed, FILES)
        assert files.ran is False
        (kept,) = [w for w in files.warnings if w["code"] == backup.BACKUP_RECORD_KEPT_UNSETTLED]
        assert "the 1 path(s)" in kept["message"], kept
        entries = backup_record.read_manifest()[0].entries
        assert entries[_rel(cfg, _swipe(cfg))] == backup_record.DOUBT
        assert not [rel for rel in entries if rel.endswith(SIDES)]

        runner = Counting()
        _, again = _backup(cfg, at=MOMENT + 3 * HOUR, runner=runner)
        assert _portion(again, FILES).kind == backup_facts.KIND_QUICK
        assert backup.STORE_SEND in runner.labels()
        assert _ids(_backed_up(cfg, tmp_path)) == ["first", "second"]


def test_a_removed_store_whose_archive_failed_is_archived_by_the_next_quick_run(
    cfg, music, tmp_path
):
    with _service(cfg) as held:
        _answer(held, "first")
        _backup(cfg, at=MOMENT + HOUR)
    _removed(cfg)
    _backup(cfg, at=MOMENT + 2 * HOUR, runner=Counting(fail=backup.STORE_ARCHIVE))
    rel = _rel(cfg, _swipe(cfg))
    assert backup_record.read_manifest()[0].entries[rel] == backup_record.MAYBE
    _, again = _backup(cfg, at=MOMENT + 3 * HOUR)
    assert _portion(again, FILES).ran and _on_the_mirror(cfg, tmp_path) == set()


# The edges of a plan


def test_a_root_holding_only_a_store_archives_nothing_from_the_mirror(cfg, real_rclone, tmp_path):
    """A library with no music yet: its store is sent, and nothing the mirror holds is moved."""
    shutil.rmtree(cfg.library.root / "Music")
    queue = _remote(tmp_path) / "mirror" / _rel(cfg, review.queue_path(cfg))
    with _service(cfg) as held:
        _answer(held, "first")
        plan = _planned(cfg, MOMENT)
        assert plan.refusal is None, plan.detail
        fed = [
            path for c in plan.commands if c.label == backup.STORE_ARCHIVE
            for path in backup_record.paths_from(c.feed)
        ]
        assert fed == [f"{_rel(cfg, _swipe(cfg))}{suffix}" for suffix in SIDES]
        _, outcome = _backup(cfg, at=MOMENT)
        assert _portion(outcome, FILES).ran, _portion(outcome, FILES).detail
    assert _ids(_backed_up(cfg, tmp_path)) == ["first"]
    assert not queue.exists()


def test_a_store_alone_beside_an_unlistable_folder_is_still_a_library_with_a_file(
    cfg, real_rclone, monkeypatch
):
    shutil.rmtree(cfg.library.root / "Music")
    shutil.rmtree(cfg.library.root / "db")
    with _service(cfg) as held:
        _answer(held, "first")
        (cfg.library.root / "Sets").mkdir()
        _unlistable(monkeypatch, "Sets")
        plan = _planned(cfg, MOMENT)
    assert plan.refusal is None and plan.kind == backup_facts.KIND_FULL, plan.detail


def test_a_rehearsal_sends_no_store_and_its_argv_names_the_copy(cfg, music, tmp_path):
    with _service(cfg) as held:
        _answer(held, "first")
        before = _held(_remote(tmp_path))
        plan, outcome = _backup(cfg, at=MOMENT + HOUR, check=True, dry_run=True)
    assert _held(_remote(tmp_path)) == before
    files = _portion(outcome, FILES)
    assert files.ran, files
    (sent,) = [c for c in files.commands if c.label == backup.STORE_SEND]
    assert "--dry-run" in sent.argv and backup_stores.COPIES not in sent.argv
    planned = json.dumps(backup.plan_payload(plan))
    assert backup_stores.COPIES in planned


# The inventory names every store


def test_every_store_kept_under_the_library_is_named_by_the_inventory(cfg):
    named = [cfg.library.root / store for store in backup_stores.names(cfg)]
    assert set(named) == {_swipe(cfg), review.queue_path(cfg)}

    def kinds(base):
        return {base, *(k for one in base.__subclasses__() for k in kinds(one))}

    ours = {k for k in kinds(private_store.PrivateStore) if k.__module__.startswith("cratekit.")}
    assert ours == {
        private_store.PrivateStore, jobs.JobStore, review.ReviewStore, swipe_store.AnswerStore,
    }, "a new store: name its file on its inventory entry if it is kept under the library"
    # The job queue is the installation's, so no mirror of the library carries it.
    assert cfg.library.root not in jobs.queue_path().parents
    assert backup_stores.excludes(cfg) == tuple(
        f"/{_rel(cfg, path)}{suffix}"
        for suffixes in (("",), SIDES) for path in named for suffix in suffixes
    )


# A restore of the mirror


def _restored_over(cfg, tmp_path, target: Path) -> None:
    backup_stores.fold_target(cfg, target)
    found = _held(_remote(tmp_path) / "mirror")
    rel = _rel(cfg, _swipe(cfg))
    if rel in found:
        (target / rel).write_bytes(found[rel])


@pytest.mark.parametrize("held_by_the_mirror", [True, False])
def test_a_restore_never_replays_the_targets_log_and_loses_none_of_its_answers(
    cfg, music, tmp_path, held_by_the_mirror
):
    if held_by_the_mirror:
        with _service(cfg) as held:
            _answer(held, "backed up")
            _backup(cfg, at=MOMENT + HOUR)
        _removed(cfg)
    target = tmp_path / "replacement"
    path = target / _rel(cfg, _swipe(cfg))
    path.parent.mkdir(parents=True)
    with _service(cfg) as held:
        _answer(held, "the target's own")
        for suffix in ("", *SIDES):
            shutil.copy(_swipe(cfg).with_name("answers.db" + suffix), path.parent)

    _restored_over(cfg, tmp_path, target)

    assert [p.name for p in path.parent.iterdir()] == ["answers.db"]
    assert _ids(path) == (["backed up"] if held_by_the_mirror else ["the target's own"])


def test_a_log_that_cannot_be_folded_is_set_aside_and_never_lost(cfg, tmp_path):
    """Two ways: another program reading the store, and a log whose store is gone."""
    target = cfg.library.root
    path = _swipe(cfg)
    log, aside = path.with_name("answers.db-wal"), path.with_name(
        "answers.db-wal" + backup_stores.SET_ASIDE
    )
    held = _service(cfg)
    _answer(held, "first")
    with closing(sqlite3.connect(path, isolation_level=None)) as reader:
        reader.execute("BEGIN")
        reader.execute("SELECT count(*) FROM answers").fetchone()
        _answer(held, "second")
        whole = log.read_bytes()
        backup_stores.fold_target(cfg, target)
        assert not log.exists() and not path.with_name("answers.db-shm").exists()
        assert aside.read_bytes() == whole
    held.close()

    _removed(cfg)
    log.write_bytes(b"the log of a store that is gone")
    backup_stores.fold_target(cfg, target)
    assert not log.exists() and aside.read_bytes() == whole, "an earlier log was replaced"
    second = aside.with_name(aside.name + "-2")
    assert second.read_bytes() == b"the log of a store that is gone"


def test_a_store_open_and_idle_is_folded_and_leaves_nothing_aside(cfg):
    with _service(cfg) as held:
        _answer(held, "first")
        backup_stores.fold_target(cfg, cfg.library.root)
        alone = cfg.library.root / "main-file-alone.db"
        shutil.copy(_swipe(cfg), alone)
        assert _ids(alone) == ["first"]
        assert not list(_swipe(cfg).parent.glob("*" + backup_stores.SET_ASIDE + "*"))


def test_a_restore_folds_only_when_it_copies_the_mirror_and_never_in_a_rehearsal(
    cfg, tmp_path, monkeypatch
):
    folded: list[Path] = []
    monkeypatch.setattr(backup_stores, "fold_target", lambda _cfg, target: folded.append(target))
    order: list[str] = []

    def runner(command):
        order.append(f"{command.label} after {len(folded)}")
        return backup.CommandResult(returncode=0)

    target = tmp_path / "replacement"
    target.mkdir()
    for label, dry_run in (
        (backup.RESTORE_MIRROR, True), (backup.RESTORE_DATABASE, False),
        (backup.RESTORE_MIRROR, False),
    ):
        plan = backup.RestorePlan(
            target=target, database_target=target / "db" / "master.db", snapshot="s", clears=(),
            commands=(backup.Command(label=label, argv=("rclone", "copy", "a", "b")),),
        )
        backup.run_restore(plan, cfg, runner=runner, dry_run=dry_run, gates=nullcontext)
    assert order == ["restore-mirror after 0", "restore-database after 0", "restore-mirror after 1"]
    assert folded == [target]
