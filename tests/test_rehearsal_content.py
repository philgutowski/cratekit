"""U1209: a rehearsal is failed for the live database only when its content moved.

Real SQLite connections read and write a disposable database beside the
comparison, plain and encrypted, on its own and through both homes that
rehearse. Every expected value is the brief's: a reader never fails a
rehearsal, a write always does, and neither is said to be the rehearsal's.
"""

from __future__ import annotations

import sqlite3
import struct
from contextlib import closing
from pathlib import Path

import pytest

from cratekit.core.cause import CratekitError
from cratekit.core.exit_codes import ExitCode, Remedy
from cratekit.intake import (
    rehearsal,
    rehearsal_content,
    rehearsal_rule,
    rehearsal_scoped,
    rehearsal_verbs,
)
from tests.test_intake_land_native import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_intake_land_native import (
    _release_process_locks as _release_process_locks,  # noqa: PLC0414
)
from tests.test_intake_land_native import acknowledged as acknowledged  # noqa: PLC0414
from tests.test_intake_land_native import library as library  # noqa: PLC0414
from tests.test_intake_land_native import machine as machine  # noqa: PLC0414
from tests.test_intake_land_native import native_library as native_library  # noqa: PLC0414

VERB = rehearsal_verbs.Verb(name="a made up verb", rehearse="crate made up --rehearse")
NEEDED = rehearsal_rule.Requirement(
    verb=VERB.name,
    classified=rehearsal_rule.Classified(adds=0, changes=1, changed=("a change",)),
    fingerprint="f" * 64,
    reasons=("the plan holds 1 change(s)",),
)


def _connect(path: Path, key: str | None = None):
    """A connection of its own that folds the log in only when asked, or when it closes last."""
    if key is None:
        conn = sqlite3.connect(path, isolation_level=None)
    else:
        from sqlcipher3 import dbapi2

        conn = dbapi2.connect(str(path), isolation_level=None)
        conn.execute(f"PRAGMA key = '{key}'")
    conn.execute("PRAGMA wal_autocheckpoint = 0")
    return conn


def _reader(path: Path, key: str | None = None):
    conn = _connect(path, key)
    conn.execute("SELECT count(*) FROM held").fetchone()
    return conn


def _log(path: Path) -> Path:
    return path.with_name(path.name + "-wal")


@pytest.fixture(params=[None, "a made up key"], ids=["plain", "encrypted"])
def held(request, tmp_path):
    """A closed database in write ahead log mode, forty rows, and the key it opens with."""
    path = tmp_path / "held.db"
    with closing(_connect(path, request.param)) as conn:
        conn.execute("PRAGMA journal_mode = WAL")
        conn.execute("CREATE TABLE held (id INTEGER PRIMARY KEY, words TEXT)")
        conn.executemany("INSERT INTO held (words) VALUES (?)", [("w" * 900,)] * 40)
    assert not _log(path).exists()
    return path, request.param


def test_a_reader_opening_and_closing_changes_nothing(held):
    path, key = held
    before = rehearsal_content.committed_content(path)
    with closing(_reader(path, key)):
        assert _log(path).stat().st_size == 0
        assert rehearsal_content.committed_content(path) == before
    assert not _log(path).exists()
    assert rehearsal_content.committed_content(path) == before


def test_a_commit_held_in_the_log_is_a_write_and_folding_it_in_is_not(held):
    path, key = held
    before, main = rehearsal_content.committed_content(path), path.read_bytes()
    service, writer = _reader(path, key), _connect(path, key)
    writer.execute("UPDATE held SET words = 'other' WHERE id = 7")
    assert path.read_bytes() == main, "the write is to be in the log alone"
    written = rehearsal_content.committed_content(path)
    assert written != before
    writer.close()
    assert _log(path).stat().st_size > 0
    assert rehearsal_content.committed_content(path) == written
    # The last reader closes, which folds the log in and removes it.
    service.close()
    assert not _log(path).exists() and path.read_bytes() != main
    assert rehearsal_content.committed_content(path) == written


def test_a_log_folded_in_and_kept_reads_as_the_main_file_does(held):
    path, key = held
    with closing(_reader(path, key)), closing(_connect(path, key)) as writer:
        # Fewer pages than the main file has, so the fold cuts it shorter.
        writer.execute("DELETE FROM held WHERE id > 3")
        writer.execute("VACUUM")
        written, size = rehearsal_content.committed_content(path), path.stat().st_size
        writer.execute("PRAGMA wal_checkpoint(PASSIVE)")
        assert _log(path).stat().st_size > 0 and path.stat().st_size < size
        assert rehearsal_content.committed_content(path) == written


def test_frames_left_by_an_earlier_use_of_the_log_are_not_read(held):
    path, key = held
    with closing(_connect(path, key)) as writer:
        writer.execute("UPDATE held SET words = 'one'")
        writer.execute("PRAGMA wal_checkpoint(FULL)")
        used = _log(path).stat().st_size
        writer.execute("UPDATE held SET words = 'two' WHERE id = 1")
        assert _log(path).stat().st_size == used, "the log is to be used again from its start"
        written = rehearsal_content.committed_content(path)
    assert not _log(path).exists()
    assert rehearsal_content.committed_content(path) == written


def test_pages_written_to_the_log_and_never_committed_are_not_a_write(held):
    path, key = held
    with closing(_connect(path, key)) as writer:
        writer.execute("UPDATE held SET words = 'one' WHERE id = 1")
        before, used = rehearsal_content.committed_content(path), _log(path).stat().st_size
        writer.execute("PRAGMA cache_size = 1")
        writer.execute("BEGIN")
        writer.execute("UPDATE held SET words = hex(randomblob(450))")
        assert _log(path).stat().st_size > used, "the pages are to have spilled into the log"
        assert rehearsal_content.committed_content(path) == before
        writer.execute("ROLLBACK")
        assert rehearsal_content.committed_content(path) == before


@pytest.mark.parametrize("at", [24 + 100, 8], ids=["its page", "its salt"])
def test_a_frame_that_does_not_follow_the_one_before_it_ends_the_log(held, at):
    path, key = held
    with closing(_reader(path, key)), closing(_connect(path, key)) as writer:
        writer.execute("UPDATE held SET words = 'one' WHERE id = 1")
        first, log = rehearsal_content.committed_content(path), _log(path).read_bytes()
        writer.execute("UPDATE held SET words = 'two' WHERE id = 1")
        assert rehearsal_content.committed_content(path) != first
        torn = bytearray(_log(path).read_bytes())
    torn[len(log) + at] ^= 0xFF
    copy = path.with_name("torn.db")
    copy.write_bytes(path.read_bytes())
    _log(copy).write_bytes(log)
    whole = rehearsal_content.committed_content(copy)
    _log(copy).write_bytes(bytes(torn))
    assert rehearsal_content.committed_content(copy) == whole


def test_a_log_sqlite_would_not_honour_is_never_read_as_empty(tmp_path):
    path = tmp_path / "held.db"
    path.write_bytes(b"a database")
    bare = rehearsal_content.committed_content(path)
    _log(path).write_bytes(b"")
    assert rehearsal_content.committed_content(path) == bare
    seen = {bare}
    for unreadable in (b"short", b"x" * 32, b"y" * 32):
        _log(path).write_bytes(unreadable)
        seen.add(rehearsal_content.committed_content(path))
    assert len(seen) == 4


def _signed(header: bytes) -> bytes:
    """A log header's first 24 bytes with SQLite's checksum of them, little endian, after."""
    first = second = 0
    for one, two in struct.iter_unpack("<II", header):
        first = (first + one + second) % 2**32
        second = (second + two + first) % 2**32
    return header + struct.pack(">II", first, second)


@pytest.mark.parametrize(
    ("at", "field"), [(4, 3007001), (8, 1000), (24, 1)], ids=["version", "page size", "checksum"]
)
def test_a_log_header_sqlite_would_refuse_lays_no_page_over(held, at, field):
    path, key = held
    with closing(_reader(path, key)), closing(_connect(path, key)) as writer:
        writer.execute("UPDATE held SET words = 'one'")
        honoured, log = rehearsal_content.committed_content(path), _log(path).read_bytes()
        assert _signed(log[:24]) == log[:32], "the header is to be signed as SQLite signs it"
        changed = log[:at] + struct.pack(">I", field) + log[at + 4 : 32]
        copy = path.with_name("refused.db")
        copy.write_bytes(path.read_bytes())
    bare = rehearsal_content.committed_content(copy)
    _log(copy).write_bytes((_signed(changed[:24]) if at < 24 else changed) + log[32:])
    assert rehearsal_content.committed_content(copy) not in (bare, honoured)


def test_a_database_that_is_gone_is_not_one_that_is_empty(tmp_path):
    path = tmp_path / "held.db"
    assert rehearsal_content.committed_content(path) is None
    path.write_bytes(b"")
    assert rehearsal_content.committed_content(path) is not None


def test_a_log_removed_as_it_is_opened_is_read_as_absent(held, monkeypatch):
    """The last reader closes between the log being named and being read."""
    path, key = held
    before, service, read = (
        rehearsal_content.committed_content(path), _reader(path, key), Path.read_bytes,
    )

    def closing_first(self):
        if self == _log(path):
            service.close()
        return read(self)

    monkeypatch.setattr(Path, "read_bytes", closing_first)
    assert rehearsal_content.committed_content(path) == before
    assert not _log(path).exists()


def test_a_log_folded_in_as_it_is_read_reads_the_same(held, monkeypatch):
    """The last reader closes once the log is read: a main file read before it would miss the fold."""
    path, key = held
    service, read = _reader(path, key), Path.read_bytes
    with closing(_connect(path, key)) as writer:
        writer.execute("UPDATE held SET words = 'other'")
    written = rehearsal_content.committed_content(path)

    def closing_before(self):
        if self == _log(path):
            service.close()
        return read(self)

    monkeypatch.setattr(Path, "read_bytes", closing_before)
    assert rehearsal_content.committed_content(path) == written
    assert not _log(path).exists()


def test_a_log_folded_in_while_the_reading_is_made_reads_the_same(held, monkeypatch):
    """The last reader closes after the log is read and before the main file is."""
    path, key = held
    service = _reader(path, key)
    with closing(_connect(path, key)) as writer:
        writer.execute("UPDATE held SET words = 'other'")
    written, opened = rehearsal_content.committed_content(path), Path.open

    def closing_first(self, mode="r", *args, **kwargs):
        if self == path and _log(path).exists():
            service.close()
        return opened(self, mode, *args, **kwargs)

    monkeypatch.setattr(Path, "open", closing_first)
    assert rehearsal_content.committed_content(path) == written
    assert not _log(path).exists()


# Through both homes


def _scoped(cfg, during):
    def body(_area):
        during()
        return "d1", ["row = 1"], {}

    return rehearsal_scoped.rehearse(
        cfg, "run-made-up", VERB, key={"scope": "made-up"}, body=body, needed=NEEDED
    )


def _kept(cfg, during):
    def write(_cfg, _db):
        during()
        return {}

    return rehearsal_verbs.rehearse(
        cfg, "run-made-up", VERB, digest="d1", plan=["row = 1"], needed=NEEDED, write=write
    )


BOTH = pytest.mark.parametrize("rehearse", [_scoped, _kept], ids=["scoped", "verbs"])


@pytest.fixture
def live(native_library):
    """The live library's config and database, the database in write ahead log mode and closed."""
    cfg, _root = native_library
    path = Path(cfg.library.db_path)
    with closing(sqlite3.connect(path)) as conn:
        assert conn.execute("PRAGMA journal_mode = WAL").fetchone() == ("wal",)
    assert not _log(path).exists()
    return cfg, path


def _open(path: Path) -> sqlite3.Connection:
    conn = _connect(path)
    conn.execute("SELECT count(*) FROM djmdContent").fetchone()
    return conn


def _write(conn: sqlite3.Connection) -> None:
    conn.execute("UPDATE djmdContent SET Title = 'a made up title' WHERE ID = '1'")


@BOTH
def test_a_reader_open_before_a_rehearsal_and_closed_during_it_never_fails_it(live, rehearse):
    cfg, path = live
    service = _open(path)
    assert _log(path).exists()
    assert rehearse(cfg, service.close)["verdict"] == "rehearsed"
    assert not _log(path).exists()


@BOTH
def test_a_reader_opened_during_a_rehearsal_never_fails_it(live, rehearse):
    cfg, path = live
    opened: list[sqlite3.Connection] = []
    try:
        assert rehearse(cfg, lambda: opened.append(_open(path)))["verdict"] == "rehearsed"
        assert _log(path).exists()
    finally:
        for conn in opened:
            conn.close()


@BOTH
def test_a_last_close_that_folds_an_earlier_write_in_never_fails_a_rehearsal(live, rehearse):
    cfg, path = live
    service = _open(path)
    with closing(_connect(path)) as writer:
        _write(writer)
    main = path.read_bytes()
    assert _log(path).stat().st_size > 0

    def during():
        service.close()
        assert path.read_bytes() != main

    assert rehearse(cfg, during)["verdict"] == "rehearsed"


@BOTH
@pytest.mark.parametrize("folded", [False, True], ids=["in the log", "in the main file"])
def test_a_write_during_a_rehearsal_fails_it_and_is_not_said_to_be_its_own(live, rehearse, folded):
    cfg, path = live
    main = path.read_bytes()
    with closing(_open(path)), closing(_connect(path)) as writer:

        def during():
            _write(writer)
            if folded:
                writer.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            assert (path.read_bytes() != main) is folded
            assert (_log(path).stat().st_size == 0) is folded

        with pytest.raises(CratekitError) as refused:
            rehearse(cfg, during)
    cause = refused.value.cause
    assert cause.reason == "rehearsal-library-moved"
    assert cause.code is ExitCode.EXTERNAL_WRITER, "a gate's code would read as one that waits"
    assert cause.remediation.remedy is Remedy.PLAN_AGAIN
    assert f"the live database {path} moved while the rehearsal ran" in cause.message
    assert "plan again" in cause.message
    assert "a rehearsal changed" not in cause.message
    assert cause.detail["changed"] == [f"the live database {path}"]


@BOTH
def test_a_write_beside_a_rehearsal_that_failed_is_still_said(live, rehearse):
    cfg, path = live

    def during():
        with closing(_connect(path)) as writer:
            _write(writer)
        raise RuntimeError("the made up body failed")

    with pytest.raises(CratekitError) as refused:
        rehearse(cfg, during)
    assert refused.value.cause.reason == "rehearsal-library-moved"
    assert "moved while the rehearsal ran" in refused.value.cause.message


def test_a_live_folder_that_moved_is_still_the_defect_it_was(live, tmp_path):
    """Alone, and beside a database another process wrote."""
    cfg, path = live
    folder = tmp_path / "watched"
    folder.mkdir()
    before = rehearsal.witness(cfg, (folder,))
    rehearsal.assert_untouched(before)
    (folder / "One.flac").write_bytes(b"audio")
    with pytest.raises(CratekitError) as alone:
        rehearsal.assert_untouched(before)
    with closing(_connect(path)) as writer:
        _write(writer)
    with pytest.raises(CratekitError) as beside:
        rehearsal.assert_untouched(before)
    for refused in (alone, beside):
        cause = refused.value.cause
        assert cause.reason == "internal-error"
        assert f"a rehearsal changed the live folder {folder}, which" in cause.message
    assert "live database" not in alone.value.cause.message
    assert f"the live database {path} moved while the rehearsal ran" in beside.value.cause.message
    assert beside.value.cause.detail["changed"] == [
        f"the live database {path}", f"the live folder {folder}",
    ]
