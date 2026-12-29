"""U1119, U1248: a native landing leaves INBOX newest first, then Archive, then ``Analyze``, in its own commit.

The order is read from SQL. A playlist already in INBOX that the new one
pushes down is a change to the rehearsal rule, named by the plan, so such a
landing is rehearsed; under the adds only mark the guarded commit refuses it.
"""

from __future__ import annotations

import contextlib
import sqlite3
from datetime import datetime, timedelta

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


def test_a_landing_goes_on_top_and_a_second_that_day_above_it_analyze_last(native_library, silence):
    cfg, root_id = native_library
    _inbox(cfg, root_id)
    _stage(cfg, silence, "One.flac")
    # EACH ROW PUSHED DOWN IS A CHANGE, so the landing is rehearsed (the helper does).
    _landed_ok(_land())
    first = [name for name, _seq in _live(cfg, root_id)]
    assert first == [
        "2026-09-29_favourites", "2026-12-01 One", "2026-11-25 TwentyFive", "2026-11-20 Twenty",
        OLD, native.ANALYZE,
    ]
    assert [seq for _name, seq in _live(cfg, root_id)] == list(range(1, 7))
    _stage(cfg, silence, "Two.flac")
    _landed_ok(["intake", "land", "--name", "2026-09-29_second"])
    second = [name for name, _seq in _live(cfg, root_id)]
    assert second[:3] == ["2026-09-29_second", "2026-09-29_favourites", "2026-12-01 One"]
    assert second[-2:] == [OLD, native.ANALYZE]


def test_a_landing_over_analyze_on_top_moves_it_down_and_keeps_its_row_and_its_tracks(
        native_library, silence):
    """The order every landing left before U1248: the plan names Analyze as moving, and only its place changes."""
    from tests.test_intake_land_native import _answered

    cfg, root_id = native_library
    _stage(cfg, silence, "One.flac")
    _landed_ok(_land())
    analyze = _live_id(cfg, root_id, native.ANALYZE)
    held = _query(cfg, "SELECT ID, ContentID, TrackNo FROM djmdSongPlaylist WHERE PlaylistID = ?", analyze)
    assert len(held) == 1
    with _open(cfg) as handle:
        rows = sorted(handle.get_playlist(ParentID=root_id), key=lambda row: row.Name != native.ANALYZE)
        rb_writer.reorder_children(handle, handle.get_playlist(ID=root_id), rows)
        handle.session.commit()
    assert _live(cfg, root_id)[0] == (native.ANALYZE, 1)
    _stage(cfg, silence, "Two.flac")
    second = ["intake", "land", "--name", "2026-09-29_second"]
    refused, _run_id = _answered(second)
    needed = refused["cause"]["detail"]["shown"]
    # Analyze, and the earlier landing's playlist, which moves if this one makes none.
    assert needed["plan writes"]["changes"] == 2, needed["plan writes"]
    assert needed["inbox order"] == (
        f"up to 2 playlist(s) already in INBOX move, so it reads newest first, then {OLD}, "
        f"then {native.ANALYZE} last"
    )
    _landed_ok(second)
    assert _live(cfg, root_id) == [
        ("2026-09-29_second", 1), ("2026-09-29_favourites", 2), (native.ANALYZE, 3)
    ]
    assert _live_id(cfg, root_id, native.ANALYZE) == analyze
    after = _query(cfg, "SELECT ID, ContentID, TrackNo FROM djmdSongPlaylist WHERE PlaylistID = ?", analyze)
    assert set(held) < set(after) and len(after) == 2


def test_a_landing_that_makes_analyze_puts_it_last(native_library, silence):
    cfg, root_id = native_library
    _made(cfg, root_id, "2026-12-01 One", days_ago=11)
    _made(cfg, root_id, OLD, days_ago=60, folder=True)
    _stage(cfg, silence, "One.flac")
    _landed_ok(_land())
    assert _live(cfg, root_id) == [
        ("2026-09-29_favourites", 1), ("2026-12-01 One", 2), (OLD, 3), (native.ANALYZE, 4)
    ]


def test_a_landing_into_an_empty_inbox_writes_no_position_of_a_row_already_there(native_library, silence):
    cfg, root_id = native_library
    _stage(cfg, silence, "One.flac")
    _landed_ok(_land())
    assert [name for name, _seq in _live(cfg, root_id)] == ["2026-09-29_favourites", native.ANALYZE]


# The rehearsal rule


def test_the_plan_names_each_row_pushed_down_and_an_unrehearsed_apply_is_refused(native_library, silence):
    from cratekit.core.exit_codes import ExitCode
    from tests.cli_drive import drive
    from tests.test_intake_land_native import _answered

    cfg, root_id = native_library
    _inbox(cfg, root_id)
    _stage(cfg, silence, "One.flac")
    refused, run_id = _answered(_land())
    shown = refused["cause"]["detail"]["shown"]
    assert shown["plan writes"]["changes"] == 5, shown["plan writes"]
    code, acted = drive(["--run", run_id, *_land()])
    assert acted["cause"]["reason"] == "rehearsal-required", acted
    assert [name for name, _seq in _live(cfg, root_id)][0] == OLD
    assert code != int(ExitCode.OK)


def test_a_renumbering_under_the_adds_only_mark_is_refused_and_rolled_back(native_library):
    cfg, root_id = native_library
    _inbox(cfg, root_id)
    before = _live(cfg, root_id)
    with _open(cfg) as handle:
        with rb_writer.adds_only(handle):
            parent = handle.get_playlist(ID=root_id)
            rows = sorted(handle.get_playlist(ParentID=root_id), key=lambda row: row.Name)
            assert rb_writer.reorder_children(handle, parent, rows)
            try:
                rb_writer.commit_guarded(handle)
            except rb_writer.RekordboxUnavailable as exc:
                assert exc.cause.reason == rb_writer.ADDS_ONLY_VIOLATED
                assert "Seq" in exc.cause.message
            else:
                raise AssertionError("a renumbering under the adds only mark was committed")
    assert _live(cfg, root_id) == before


def test_the_plan_names_a_row_any_count_of_new_playlists_moves_not_only_the_most(native_library):
    """A WIDER NET: the write may make fewer playlists than the plan's most (U1119)."""
    from types import SimpleNamespace

    from cratekit.intake import native_plan

    cfg, root_id = native_library
    later = _made(cfg, root_id, "X", days_ago=3)
    analyze = _made(cfg, root_id, native.ANALYZE, days_ago=50)
    with contextlib.closing(sqlite3.connect(cfg.library.db_path)) as conn, conn:
        conn.execute("UPDATE djmdPlaylist SET Seq = 3 WHERE ID = ?", (later,))
        conn.execute("UPDATE djmdPlaylist SET Seq = 4 WHERE ID = ?", (analyze,))
    # An account playlist and the batch playlist at most: with both, X stays at 3
    # and Analyze at 4; with one, each moves up a place, so each is named.
    plan = SimpleNamespace(
        root_id=root_id, old_display=OLD, raised={},
        playlists=(native.PlaylistPlan("an account playlist", "pl-a", ()),),
        batch_playlist_id="", playlist="2026-12-12 not there", analyze_playlist_id=analyze,
        to_add=lambda: ("a row",),
    )
    with _open(cfg) as handle:
        assert native_plan.inbox_moves(handle, plan) == ((later, 3), (analyze, 4))


def test_a_landing_that_makes_analyze_and_no_batch_moves_no_row_already_there(native_library):
    """U1248: every row went to a home of its own, so Analyze alone is made, under everything."""
    from types import SimpleNamespace

    from cratekit.intake import native_plan

    cfg, root_id = native_library
    batch = _made(cfg, root_id, "2026-12-01 One", days_ago=11)
    _made(cfg, root_id, OLD, days_ago=60, folder=True)
    plan = SimpleNamespace(
        root_id=root_id, old_display=OLD, raised={}, playlists=(),
        batch_playlist_id=batch, playlist="2026-12-01 One", analyze_playlist_id="",
        to_add=lambda: ("a row",),
    )
    with _open(cfg) as handle:
        assert native_plan.inbox_moves(handle, plan) == ()


def test_a_landing_reads_an_old_not_yet_renamed_last_and_one_beside_archive_just_above_it(
        native_library, silence):
    """U1120: the live folder may still be Old, or Old may sit beside Archive; both read at the end."""
    from cratekit.intake import inbox_order
    cfg, root_id = native_library
    _made(cfg, root_id, inbox_order.LEGACY_OLD, days_ago=60, folder=True)
    _made(cfg, root_id, "2026-11-20 Twenty", days_ago=22)
    _made(cfg, root_id, native.ANALYZE, days_ago=50)
    _made(cfg, root_id, "2026-12-01 One", days_ago=11)
    _stage(cfg, silence, "One.flac")
    _landed_ok(_land())
    assert [name for name, _seq in _live(cfg, root_id)] == [
        "2026-09-29_favourites", "2026-12-01 One", "2026-11-20 Twenty",
        inbox_order.LEGACY_OLD, native.ANALYZE,
    ]
    archive = _made(cfg, root_id, OLD, days_ago=1, folder=True)
    with _open(cfg) as handle:
        found = native.inbox_children(handle, root_id, OLD)
        order = inbox_order.target([one for _row, one in found])
    assert order[-3:] == (
        _live_id(cfg, root_id, inbox_order.LEGACY_OLD), archive, _live_id(cfg, root_id, native.ANALYZE)
    )


def _live_id(cfg, parent: str, name: str) -> str:
    with contextlib.closing(sqlite3.connect(cfg.library.db_path)) as conn:
        (row,) = conn.execute(
            "SELECT ID FROM djmdPlaylist WHERE ParentID = ? AND Name = ? "
            "AND COALESCE(rb_local_deleted, 0) = 0", (parent, name)).fetchall()
    return str(row[0])
