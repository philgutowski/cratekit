"""U1120: an archived INBOX batch is kept for good in ``INBOX / Archive / <year>``, never removed.

Phillip decided on 2026-12-12 that Old is called Archive, that Archive holds one
folder per year with the batches inside, and that the rotation removes nothing.
Every tree here is read back from SQL.
"""

from __future__ import annotations

from datetime import date, timedelta

import pytest

from cratekit.core import rb_writer
from cratekit.core.cause import CratekitError
from cratekit.intake import inbox_order, rotate, rotate_cli
from tests.test_inbox_rotate import (
    DECLARED,
    TODAY,
    VERB,
    _apply,
    _content,
    _handle,
    _memberships,
    _node,
    _node_row,
    _nodes,
    _plan,
    _query,
    _record_landing,
    _rotated,
)
from tests.test_inbox_rotate import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_inbox_rotate import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_inbox_rotate import acknowledged as acknowledged  # noqa: PLC0414
from tests.test_inbox_rotate import machine as machine  # noqa: PLC0414
from tests.test_inbox_rotate import native_library as native_library  # noqa: PLC0414

ARCHIVE = DECLARED.intake_old.display


def _live(cfg, parent_id: str) -> list[tuple[str, str]]:
    """Each live child of a folder, ``(name, id)``, in its order."""
    sql = (
        "SELECT Name, ID FROM djmdPlaylist WHERE ParentID = ? "
        "AND COALESCE(rb_local_deleted, 0) = 0 ORDER BY Seq, ID"
    )
    return [(str(name), str(key)) for name, key in _query(cfg, sql, parent_id)]


def _names(cfg, parent_id: str) -> list[str]:
    return [name for name, _key in _live(cfg, parent_id)]


def _child(cfg, parent_id: str, name: str) -> str:
    (key,) = [key for one, key in _live(cfg, parent_id) if one == name]
    return key


def _removed_rows(cfg) -> int:
    sql = "SELECT COUNT(*) FROM djmdPlaylist WHERE COALESCE(rb_local_deleted, 0) != 0"
    return int(_query(cfg, sql)[0][0])


def _batch(cfg, name: str, under: str, age: int, *tracks: str) -> str:
    return _node(cfg, name, under=under, age=age, tracks=tracks, batch_folder=True)


def test_the_shipped_folder_is_archive_and_a_copy_still_saying_old_reads_as_archive():
    from dataclasses import replace

    from cratekit.core import taxonomy
    assert DECLARED.intake_old == taxonomy.Node("inbox_old", "Archive")
    old_copy = replace(DECLARED, intake_old=taxonomy.Node("inbox_old", inbox_order.LEGACY_OLD))
    assert inbox_order.archive_display(old_copy) == "Archive"
    assert rotate.old_node(old_copy).display == "Archive"
    mine = replace(DECLARED, intake_old=taxonomy.Node("inbox_old", "Past"))
    assert inbox_order.archive_display(mine) == "Past"
    assert inbox_order.archive_display(replace(DECLARED, intake_old=None)) is None


def test_a_stale_2026_batch_lands_in_a_made_archive_2026_then_at_the_top_of_it(native_library):
    cfg, root_id = native_library
    first = _batch(cfg, "2026-08-20 Set", root_id, 44, "t1")
    acted, _ = _rotated(VERB)
    totals = acted["data"]["totals"]
    assert (totals["moved"], totals["archive created"], totals["years created"]) == (1, True, 1)
    assert _names(cfg, root_id) == [ARCHIVE]
    archive = _child(cfg, root_id, ARCHIVE)
    assert _names(cfg, archive) == ["2026"]
    year = _child(cfg, archive, "2026")
    assert _names(cfg, year) == ["2026-08-20 Set"]
    assert int(_node_row(cfg, year)[3]) == 1 and str(_node_row(cfg, first)[1]) == year
    # THE NEXT ONE GOES TO THE TOP of the year already there; nothing is made.
    _batch(cfg, "2026-08-25 Two", root_id, 39, "t2")
    acted, _ = _rotated(VERB)
    assert acted["data"]["totals"]["years created"] == 0
    assert _names(cfg, year) == ["2026-08-25 Two", "2026-08-20 Set"]
    assert [one["playlist"] for one in acted["data"]["items"] if one["action"] == "move"] == [
        "2026-08-25 Two"]


def test_batches_from_two_years_make_two_year_folders_the_newer_year_first(native_library):
    cfg, root_id = native_library
    _batch(cfg, "2025-12-20 Winter", root_id, (TODAY - date(2025, 12, 20)).days, "t1")
    _batch(cfg, "2026-08-20 Set", root_id, 44, "t2")
    acted, _ = _rotated(VERB)
    archive = _child(cfg, root_id, ARCHIVE)
    assert _names(cfg, archive) == ["2026", "2025"]
    assert _names(cfg, _child(cfg, archive, "2025")) == ["2025-12-20 Winter"]
    assert _names(cfg, _child(cfg, archive, "2026")) == ["2026-08-20 Set"]
    assert {one["playlist"]: one["year"] for one in acted["data"]["items"] if "year" in one} == {
        "2025-12-20 Winter": 2025, "2026-08-20 Set": 2026}


def test_a_batch_in_archive_for_400_days_is_neither_removed_nor_planned(native_library):
    cfg, root_id = native_library
    archive = _node(cfg, ARCHIVE, under=root_id, folder=True)
    year = _node(cfg, "2025", under=archive, folder=True)
    old = _batch(cfg, "2025-08-29 Long gone", year, 400, "t1", "t2")
    _record_landing(cfg, old, "2025-08-29 Long gone", TODAY - timedelta(days=400))
    content, members, nodes = _content(cfg), _memberships(cfg), _nodes(cfg)
    plan = _plan(cfg)
    assert not plan.writes and plan.moves == () and plan.filed == ()
    assert old not in {one.playlist_id for one in (*plan.kept, *plan.left)}
    shown = {node.name: node.kind for node in plan.left}
    assert shown == {ARCHIVE: rotate.LEFT_ARCHIVE, "2025": rotate.LEFT_YEAR}
    acted, _ = _rotated(VERB)
    assert acted["outcome"] == "no_op"
    assert (_content(cfg), _memberships(cfg), _nodes(cfg)) == (content, members, nodes)
    assert _live(cfg, year) == [("2025-08-29 Long gone", old)]
    # THE ENGINE CANNOT REMOVE: the commit admits no removal, so a node marker is refused.
    with _handle(cfg) as handle:
        setattr(handle.get_playlist(ID=old), rb_writer.SOFT_DELETE_COLUMN, 1)
        with pytest.raises(rb_writer.RekordboxUnavailable) as raised:
            rb_writer.commit_guarded(handle)
    assert raised.value.cause.reason == "whitelist-violation"
    assert not _node_row(cfg, old)[2]


@pytest.fixture
def old_folder(native_library):
    """INBOX as the library held it before U1120: Old with batches, no Archive."""
    cfg, root_id = native_library
    old = _node(cfg, inbox_order.LEGACY_OLD, under=root_id, folder=True)
    ids = {
        "2025": _batch(cfg, "2025-11-02 Autumn", old, (TODAY - date(2025, 11, 2)).days, "t1"),
        "2026": _batch(cfg, "2026-06-01 June", old, (TODAY - date(2026, 6, 1)).days, "t2"),
        "mine": _node(cfg, "a folder of mine", under=old, folder=True),
    }
    return cfg, root_id, old, ids


def test_old_with_no_archive_is_renamed_archive_holding_its_years_and_nothing_is_removed(
        old_folder):
    cfg, root_id, old, ids = old_folder
    removed, content, members = _removed_rows(cfg), _content(cfg), _memberships(cfg)
    plan = _plan(cfg)
    assert plan.renamed_from == old and plan.archive_id == old
    assert {one.name: (one.year, one.place) for one in plan.filed} == {
        "2025-11-02 Autumn": (2025, DECLARED.intake_old.id),
        "2026-06-01 June": (2026, DECLARED.intake_old.id),
    }
    assert rotate_cli.classify(plan).changes == 3 and rotate_cli.classify(plan).adds == 2
    acted, _ = _rotated(VERB)
    totals = acted["data"]["totals"]
    assert (totals["renamed"], totals["filed"], totals["archive created"]) == (True, 2, False)
    # THE SAME ROW, renamed: its identifier, its parent and every playlist in it kept.
    assert _live(cfg, root_id) == [(ARCHIVE, old)]
    assert _names(cfg, old) == ["2026", "2025", "a folder of mine"]
    assert _names(cfg, _child(cfg, old, "2025")) == ["2025-11-02 Autumn"]
    assert _names(cfg, _child(cfg, old, "2026")) == ["2026-06-01 June"]
    assert _removed_rows(cfg) == removed
    assert (_content(cfg), _memberships(cfg)) == (content, members)
    # A SECOND RUN finds Archive by name and plans nothing.
    assert not _plan(cfg).writes


def test_old_beside_archive_has_its_playlists_filed_and_is_listed_never_removed(old_folder):
    cfg, root_id, old, ids = old_folder
    archive = _node(cfg, ARCHIVE, under=root_id, folder=True)
    year = _node(cfg, "2026", under=archive, folder=True)
    already = _batch(cfg, "2026-03-01 March", year, (TODAY - date(2026, 3, 1)).days, "t3")
    plan = _plan(cfg)
    assert plan.renamed_from is None and plan.archive_id == archive
    assert {one.name: one.place for one in plan.filed} == {
        "2025-11-02 Autumn": rotate.LEGACY_PLACE, "2026-06-01 June": rotate.LEGACY_PLACE}
    (legacy,) = [node for node in plan.left if node.kind == rotate.LEFT_LEGACY]
    assert legacy.playlist_id == old and "never removed" in legacy.reason
    acted, _ = _rotated(VERB)
    shown = [(one["action"], one["playlist"]) for one in acted["data"]["items"]]
    assert (rotate_cli.LEAVE, inbox_order.LEGACY_OLD) in shown
    assert _names(cfg, archive) == ["2026", "2025"]
    assert _names(cfg, year) == ["2026-06-01 June", "2026-03-01 March"]
    assert _live(cfg, _child(cfg, archive, "2025")) == [("2025-11-02 Autumn", ids["2025"])]
    # Old is still there, live, holding only what is not a playlist to file.
    name, parent, deleted, _attribute = _node_row(cfg, old)
    assert (name, str(parent), int(deleted or 0)) == (inbox_order.LEGACY_OLD, root_id, 0)
    assert _names(cfg, old) == ["a folder of mine"]
    assert _names(cfg, root_id) == [inbox_order.LEGACY_OLD, ARCHIVE]
    assert already in {key for _name, key in _live(cfg, year)}


def test_a_playlist_loose_in_archive_is_filed_into_its_year_and_one_with_no_date_stays(
        native_library):
    cfg, root_id = native_library
    archive = _node(cfg, ARCHIVE, under=root_id, folder=True)
    loose = _batch(cfg, "2026-07-07 Loose", archive, (TODAY - date(2026, 7, 7)).days, "t1")
    undated = _node(cfg, "no date", under=archive)
    import contextlib
    import sqlite3
    with contextlib.closing(sqlite3.connect(cfg.library.db_path)) as conn, conn:
        conn.execute("UPDATE djmdPlaylist SET created_at = NULL WHERE ID = ?", (undated,))
    plan = _plan(cfg)
    assert [(one.playlist_id, one.year) for one in plan.filed] == [(loose, 2026)]
    (unfiled,) = [node for node in plan.left if node.kind == rotate.LEFT_UNFILED]
    assert unfiled.playlist_id == undated
    _rotated(VERB)
    assert _names(cfg, archive) == ["2026", "no date"]
    assert _live(cfg, _child(cfg, archive, "2026")) == [("2026-07-07 Loose", loose)]


def test_archives_years_are_not_mirrored_nor_aged_as_batches(native_library):
    cfg, root_id = native_library
    archive = _node(cfg, ARCHIVE, under=root_id, folder=True)
    year = _node(cfg, "2026", under=archive, folder=True)
    _batch(cfg, "2026-08-20 Set", year, 44, "t1")
    inbox = _batch(cfg, "2026-10-01 New", root_id, 2, "t2")
    with _handle(cfg) as handle:
        from cratekit.core import tree_registry
        live = rotate.live_batches(
            cfg, handle, declared=DECLARED, registry=tree_registry.read(cfg), today=TODAY)
    assert live.batches == ((inbox, "2026-10-01 New"),)
    assert {node.name: node.kind for node in live.left} == {ARCHIVE: rotate.LEFT_ARCHIVE}


def test_the_rehearsal_digest_is_the_live_digest_over_an_old_folder(old_folder):
    from cratekit.core.exit_codes import ExitCode
    from tests.cli_drive import drive
    cfg, _root_id, _old, _ids = old_folder
    nodes = _nodes(cfg)
    code, rehearsed = drive([*VERB, "--rehearse"])
    assert code == int(ExitCode.OK), rehearsed
    facts = rehearsed["data"]["totals"]["rehearsal"]
    assert facts["plan_digest"] == rehearsed["data"]["digest"] == _plan(cfg).digest
    assert (facts["filed"], facts["renamed"]) == (2, True)
    assert _nodes(cfg) == nodes
    code, asked = drive(VERB)
    assert asked["cause"]["detail"]["shown"]["rehearsal_verdict"]["verdict"] == "equal"


def test_a_rename_that_reaches_another_row_or_a_membership_is_refused_and_rolled_back(
        old_folder, monkeypatch):
    cfg, root_id, old, ids = old_folder
    plan = _plan(cfg)
    nodes, members = _nodes(cfg), _memberships(cfg)
    from pyrekordbox.db6 import database as binding
    real = binding.Rekordbox6Database.rename_playlist

    def renames_another(self, playlist, name):
        real(self, playlist, name)
        self.get_playlist(ID=ids["2025"]).Name = "renamed too"
    monkeypatch.setattr(binding.Rekordbox6Database, "rename_playlist", renames_another)
    with pytest.raises(CratekitError) as raised:
        _apply(cfg, plan)
    assert raised.value.cause.reason == "whitelist-violation"
    assert ids["2025"] in raised.value.cause.message and "['Name']" in raised.value.cause.message
    assert _nodes(cfg) == nodes

    def unfiles(self, playlist, name):
        real(self, playlist, name)
        (song,) = list(self.get_playlist_songs(PlaylistID=ids["2026"]))
        song.TrackNo = 9
    monkeypatch.setattr(binding.Rekordbox6Database, "rename_playlist", unfiles)
    with pytest.raises(CratekitError) as raised:
        _apply(cfg, plan)
    assert raised.value.cause.reason == "whitelist-violation"
    assert "djmdSongPlaylist" in raised.value.cause.message
    assert (_nodes(cfg), _memberships(cfg)) == (nodes, members)


def _tables(playlists: dict) -> rb_writer.NodeTables:
    return rb_writer.NodeTables(
        content={"c1": "a digest"}, playlists=playlists,
        memberships={"m1": ("m1", "b1", "c1", 0)},
        playlist_columns=("ID", "Name", "ParentID", "Seq", rb_writer.SOFT_DELETE_COLUMN, "updated_at"),
        membership_columns=("ID", "PlaylistID", "ContentID", rb_writer.SOFT_DELETE_COLUMN))


BEFORE = {
    "root": ("root", "INBOX", "", 1, 0, "t0"),
    "old": ("old", "Old", "root", 2, 0, "t0"),
    "b1": ("b1", "batch", "old", 1, 0, "t0"),
}


def _renamed(**rows) -> list[str]:
    after = {**BEFORE, **rows}
    return rb_writer.node_change_violations(
        _tables(BEFORE), _tables(after), moved={}, removed=(), renamed={"old": "Archive"})


def test_the_judge_admits_a_rename_of_its_one_row_and_nothing_beside_it():
    assert _renamed(old=("old", "Archive", "root", 2, 0, "t1")) == []
    # NOT MADE, or made to another name: asked whether it changed.
    (unmade,) = _renamed()
    assert "is not live under the planned name 'Archive'" in unmade
    assert "not live under the planned name" in _renamed(old=("old", "Archived", "root", 2, 0, "t1"))[0]
    # ANOTHER ROW'S NAME, or the renamed row's parent or marker, is not a rename.
    (other,) = _renamed(old=("old", "Archive", "root", 2, 0, "t1"), b1=("b1", "x", "old", 1, 0, "t0"))
    assert "'b1'" in other and "['Name']" in other
    moved = _renamed(old=("old", "Archive", "b1", 2, 0, "t1"))
    assert any("['ParentID']" in one for one in moved), moved
    gone = _renamed(old=("old", "Archive", "root", 2, 1, "t1"))
    assert any("not live under the planned name" in one for one in gone), gone
    # A NAME IS NEVER A SIBLING'S POSITION: without the rename it is refused.
    after = {**BEFORE, "old": ("old", "Archive", "root", 2, 0, "t1")}
    (refused,) = rb_writer.node_change_violations(_tables(BEFORE), _tables(after), moved={}, removed=())
    assert "['Name', 'updated_at']" in refused
    # A RENAME IS THE NAME AND ITS BOOKKEEPING ALONE, never another column of its row.
    columns = ("ID", "Name", "ParentID", "Seq", rb_writer.SOFT_DELETE_COLUMN, "updated_at", "Attribute")
    wider = {key: (*row, 1) for key, row in BEFORE.items()}
    after = {**wider, "old": ("old", "Archive", "root", 2, 0, "t1", 0)}

    def tables(rows: dict) -> rb_writer.NodeTables:
        return rb_writer.NodeTables(
            content={}, playlists=rows, memberships={}, playlist_columns=columns,
            membership_columns=("ID", "PlaylistID", "ContentID", rb_writer.SOFT_DELETE_COLUMN))
    (kind,) = rb_writer.node_change_violations(
        tables(wider), tables(after), moved={}, removed=(), renamed={"old": "Archive"})
    assert "['Attribute']" in kind


def test_a_config_still_carrying_intake_expired_days_loads_and_doctor_names_it_once(machine):
    from cratekit.cli import doctor
    from cratekit.core import config
    from tests.test_doctor import probes
    text = config.config_path().read_text(encoding="utf-8")
    assert "intake_expired_days = 90" in text
    loaded = config.load()
    assert loaded.reports.intake_stale_days == 30
    report = doctor.run(loaded, probes=probes())
    said = [one for one in report.findings if "intake_expired_days" in one.detail]
    assert [one.key for one in said] == ["config.present"]
    assert said[0].detail.count("intake_expired_days") == 1
    assert "no longer read by the rotation" in said[0].detail
    # WITHOUT IT, nothing is said.
    stripped = "\n".join(line for line in text.splitlines() if "intake_expired_days" not in line)
    config.config_path().write_text(stripped + "\n", encoding="utf-8")
    config.reset_cache()
    report = doctor.run(config.load(), probes=probes())
    assert not [one for one in report.findings if "intake_expired_days" in one.detail]


def test_a_batch_landed_today_stays_in_inbox_and_the_order_pins_archive_last(native_library):
    """The rotation's own order; a landing's over a live Old is held in the landing order suite."""
    cfg, root_id = native_library
    _node(cfg, ARCHIVE, under=root_id, folder=True)
    fresh = _batch(cfg, "2026-10-03 Today", root_id, 0, "t1")
    _record_landing(cfg, fresh, "2026-10-03 Today", TODAY)
    plan = _plan(cfg)
    (inbox, archive) = plan.orders[:2]
    assert inbox.order[-1] == plan.archive_id and archive.folder == rotate.ARCHIVE_FOLDER
    assert [batch.playlist_id for batch in plan.kept] == [fresh]


def test_a_batch_is_filed_by_the_year_it_was_created_not_the_year_a_record_landed_it(
        native_library):
    """The brief names ``created_at``: a record dated the year before files nothing there."""
    cfg, root_id = native_library
    batch = _batch(cfg, "2026-01-01 New year", root_id, (TODAY - date(2026, 1, 1)).days, "t1")
    _record_landing(cfg, batch, "2026-01-01 New year", date(2025, 12, 31))
    (moved,) = _plan(cfg).moves
    assert (moved.landed.year, moved.year) == (2025, 2026)


def test_an_empty_old_alone_is_renamed_archive_a_write_of_its_own(native_library):
    cfg, root_id = native_library
    old = _node(cfg, inbox_order.LEGACY_OLD, under=root_id, folder=True)
    plan = _plan(cfg)
    assert plan.writes and plan.renamed_from == old and plan.repositioned == 0
    assert rotate_cli.classify(plan).changes == 1
    _rotated(VERB)
    assert _live(cfg, root_id) == [(ARCHIVE, old)]
    assert not _plan(cfg).writes


def test_two_folders_of_one_year_are_refused_naming_archive_and_nothing_is_written(native_library):
    cfg, root_id = native_library
    archive = _node(cfg, ARCHIVE, under=root_id, folder=True)
    _node(cfg, "2026", under=archive, folder=True)
    _node(cfg, "2026", under=archive, folder=True)
    _batch(cfg, "2026-08-20 Set", root_id, 44, "t1")
    with pytest.raises(CratekitError) as raised:
        _plan(cfg)
    assert raised.value.cause.reason == "intake-old-undeclared"
    assert raised.value.cause.message.startswith(f"the {ARCHIVE} folder holds 2 live folders")
    assert "the year 2026" in raised.value.cause.message


def test_a_year_is_four_digits_and_a_folder_of_one_inside_old_is_a_persons(old_folder):
    assert [rotate.year_of(name) for name in ("2026", " 2025 ", "26", "20266", "２０２６", "year")] == [
        2026, 2025, None, None, None, None]
    cfg, root_id, old, _ids = old_folder
    archive = _node(cfg, ARCHIVE, under=root_id, folder=True)
    inside = _node(cfg, "2025", under=old, folder=True)
    plan = _plan(cfg)
    (kept,) = [node for node in plan.left if node.playlist_id == inside]
    assert (kept.kind, kept.place) == (rotate.LEFT_FOLDER, rotate.LEGACY_PLACE)
    assert plan.years == () and plan.years_made == (2026, 2025)
    assert plan.archive_id == archive


def test_an_old_beside_archive_reads_just_above_it_in_inbox(old_folder):
    cfg, root_id, old, _ids = old_folder
    archive = _node(cfg, ARCHIVE, under=root_id, folder=True)
    _batch(cfg, "2026-10-01 New", root_id, 2, "t3")
    with _handle(cfg) as handle:
        handle.get_playlist(ID=archive).Seq = 1
        handle.session.commit()
    _rotated(VERB)
    assert _names(cfg, root_id) == ["2026-10-01 New", inbox_order.LEGACY_OLD, ARCHIVE]


def test_an_old_above_a_batch_is_renamed_and_read_last(native_library):
    """The renamed row is pinned last whatever its old place: by its identifier and by its name."""
    cfg, root_id = native_library
    old = _node(cfg, inbox_order.LEGACY_OLD, under=root_id, folder=True)
    fresh = _batch(cfg, "2026-10-01 New", root_id, 2, "t1")
    plan = _plan(cfg)
    assert plan.orders[0].order == (fresh, old) and plan.orders[0].repositioned == (fresh, old)
    _rotated(VERB)
    assert _live(cfg, root_id) == [("2026-10-01 New", fresh), (ARCHIVE, old)]
