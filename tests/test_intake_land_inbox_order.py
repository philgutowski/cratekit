"""U1119: a native landing leaves INBOX newest first, ``Analyze`` first and ``Old`` last, in its own commit.

The order is read from SQL. A landing that only adds stays one: the writer
proves the renumbering is positions alone and the adds only mark admits it,
while anything else on those rows is still refused.
"""

from __future__ import annotations

import contextlib
import sqlite3
from datetime import datetime, timedelta
from types import SimpleNamespace

from cratekit.core import rb_writer
from cratekit.intake import native
from tests.test_intake_land_native import (
    DECLARED,
    _land,
    _landed_ok,
    _query,
    _stage,
)
from tests.test_intake_land_native import _platform_seams as _platform_seams  # noqa: PLC0414 - autouse
from tests.test_intake_land_native import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_intake_land_native import acknowledged as acknowledged  # noqa: PLC0414 - the fixture
from tests.test_intake_land_native import library as library  # noqa: PLC0414 - the fixture
from tests.test_intake_land_native import machine as machine  # noqa: PLC0414 - the fixture
from tests.test_intake_land_native import native_library as native_library  # noqa: PLC0414 - the fixture
from tests.test_intake_land_native import silence as silence  # noqa: PLC0414 - the fixture

OLD = DECLARED.intake_old.display


@contextlib.contextmanager
def _open(cfg):
    handle = rb_writer.open_db(rb_writer.live_db_path(cfg), cfg=cfg)
    try:
        yield handle
    finally:
        rb_writer.close_db(handle)


def _live(cfg, parent: str) -> list[tuple[str, int]]:
    sql = (
        "SELECT Name, Seq FROM djmdPlaylist WHERE ParentID = ? "
        "AND COALESCE(rb_local_deleted, 0) = 0 ORDER BY Seq, ID"
    )
    return [(str(name), int(seq)) for name, seq in _query(cfg, sql, parent)]


def _made(cfg, root_id: str, name: str, *, days_ago: int, folder: bool = False) -> str:
    """A playlist or folder under INBOX, made ``days_ago`` days back, appended as the binding appends."""
    with _open(cfg) as handle:
        parent = handle.get_playlist(ID=root_id)
        row = (handle.create_playlist_folder if folder else handle.create_playlist)(name, parent=parent)
        row.created_at = datetime.now() - timedelta(days=days_ago)
        handle.session.commit()
        return str(row.ID)


def _inbox(cfg, root_id: str) -> None:
    """Analyze, three dated batches out of order, and Old, as an earlier sitting left them."""
    _made(cfg, root_id, OLD, days_ago=60, folder=True)
    _made(cfg, root_id, "2026-11-20 Twenty", days_ago=22)
    _made(cfg, root_id, native.ANALYZE, days_ago=50)
    _made(cfg, root_id, "2026-12-01 One", days_ago=11)
    _made(cfg, root_id, "2026-11-25 TwentyFive", days_ago=17)


def test_a_landing_goes_second_under_analyze_and_a_second_that_day_above_it(native_library, silence):
    cfg, root_id = native_library
    _inbox(cfg, root_id)
    _stage(cfg, silence, "One.flac")
    # A LANDING THAT ONLY ADDS STAYS ONE: applied with no rehearsal, which a
    # change would be refused without, and INBOX in order.
    _landed_ok(_land())
    first = [name for name, _seq in _live(cfg, root_id)]
    assert first[0] == native.ANALYZE and first[-1] == OLD
    assert first[1:4] == ["2026-09-29_favourites", "2026-12-01 One", "2026-11-25 TwentyFive"]
    assert [seq for _name, seq in _live(cfg, root_id)] == list(range(1, 7))
    _stage(cfg, silence, "Two.flac")
    _landed_ok(["intake", "land", "--name", "2026-09-29_second"])
    second = [name for name, _seq in _live(cfg, root_id)]
    assert second[:3] == [native.ANALYZE, "2026-09-29_second", "2026-09-29_favourites"]
    assert second[-1] == OLD


def test_a_landing_that_makes_analyze_puts_it_first(native_library, silence):
    cfg, root_id = native_library
    _made(cfg, root_id, "2026-12-01 One", days_ago=11)
    _made(cfg, root_id, OLD, days_ago=60, folder=True)
    _stage(cfg, silence, "One.flac")
    _landed_ok(_land())
    assert _live(cfg, root_id) == [
        (native.ANALYZE, 1), ("2026-09-29_favourites", 2), ("2026-12-01 One", 3), (OLD, 4)
    ]


def test_a_landing_into_an_empty_inbox_writes_no_position_of_a_row_already_there(native_library, silence):
    cfg, root_id = native_library
    _stage(cfg, silence, "One.flac")
    _landed_ok(_land())
    assert [name for name, _seq in _live(cfg, root_id)] == [native.ANALYZE, "2026-09-29_favourites"]


# The adds only mark's admission, PURE


def _row(**columns):
    return SimpleNamespace(**columns)


def test_a_position_admitted_passes_and_anything_more_on_that_row_still_refuses():
    moved, other = _row(ID="1"), _row(ID="2")
    pending = [(moved, "modify", frozenset({"Seq", "updated_at", "rb_local_usn"}))]
    assert rb_writer.adds_only_violations(pending, (), positioned=(id(moved),)) == []
    # Not admitted: the same change on a row the renumbering did not prove.
    refused = rb_writer.adds_only_violations(
        [(other, "modify", frozenset({"Seq"}))], (), positioned=(id(moved),)
    )
    assert len(refused) == 1 and "Seq" in refused[0]
    # Admitted for its position, refused for its name.
    renamed = rb_writer.adds_only_violations(
        [(moved, "modify", frozenset({"Seq", "Name"}))], (), positioned=(id(moved),)
    )
    assert len(renamed) == 1 and "Name" in renamed[0] and "Seq" not in renamed[0]


def test_the_mark_admits_only_what_the_writer_moved_and_a_rename_on_top_is_refused(native_library):
    cfg, root_id = native_library
    _inbox(cfg, root_id)
    with _open(cfg) as handle:
        before = _live(cfg, root_id)
        with rb_writer.adds_only(handle) as mark:
            parent = handle.get_playlist(ID=root_id)
            rows = sorted(
                (row for row in handle.get_playlist(ParentID=root_id)),
                key=lambda row: row.Name,
            )
            written = rb_writer.reorder_children(handle, parent, rows)
            assert written and {id(row) for row in rows if str(row.ID) in written} <= set(mark.positioned)
            rows[0].Name = "renamed under the mark"
            try:
                rb_writer.commit_guarded(handle)
            except rb_writer.RekordboxUnavailable as exc:
                assert exc.cause.reason == rb_writer.ADDS_ONLY_VIOLATED
                assert "Name" in exc.cause.message
            else:
                raise AssertionError("a rename under the mark was committed")
    assert _live(cfg, root_id) == before


def test_the_renumbering_alone_under_the_mark_commits(native_library):
    cfg, root_id = native_library
    _inbox(cfg, root_id)
    with _open(cfg) as handle:
        with rb_writer.adds_only(handle):
            parent = handle.get_playlist(ID=root_id)
            rows = sorted(handle.get_playlist(ParentID=root_id), key=lambda row: row.Name)
            rb_writer.reorder_children(handle, parent, rows)
            rb_writer.commit_guarded(handle)
    assert [name for name, _seq in _live(cfg, root_id)] == sorted(
        name for name, _seq in _live(cfg, root_id)
    )
    with contextlib.closing(sqlite3.connect(cfg.library.db_path)) as conn:
        assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
