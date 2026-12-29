"""U1119, U1120: ``crate inbox rotate`` leaves INBOX, Archive and each year newest first, in one commit.

The order is read from SQL, every live row's ``Seq``, and the writer's one
helper, :func:`cratekit.core.rb_writer.reorder_children`, is driven on a real
database. D1 applies.
"""

from __future__ import annotations

import pytest

from cratekit.core import rb_writer
from cratekit.core.cause import CratekitError
from cratekit.core.exit_codes import ExitCode
from cratekit.intake import rotate, rotate_cli
from tests.cli_drive import drive
from tests.test_inbox_rotate import (
    DECLARED,
    GATE,
    OLD,
    VERB,
    _content,
    _handle,
    _memberships,
    _node,
    _nodes,
    _plan,
    _query,
    _rotated,
)
from tests.test_inbox_rotate import _platform_seams as _platform_seams  # noqa: PLC0414 - autouse
from tests.test_inbox_rotate import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_inbox_rotate import acknowledged as acknowledged  # noqa: PLC0414 - the fixture
from tests.test_inbox_rotate import machine as machine  # noqa: PLC0414 - the fixture
from tests.test_inbox_rotate import native_library as native_library  # noqa: PLC0414 - the fixture


def _live(cfg, parent: str) -> list[tuple[str, int]]:
    """(name, Seq) of every live child of ``parent``, as rekordbox reads them, by position."""
    sql = (
        "SELECT Name, Seq FROM djmdPlaylist WHERE ParentID = ? "
        "AND COALESCE(rb_local_deleted, 0) = 0 ORDER BY Seq, ID"
    )
    return [(str(name), int(seq)) for name, seq in _query(cfg, sql, parent)]


def _names(cfg, parent: str) -> list[str]:
    return [name for name, _seq in _live(cfg, parent)]


def _set(cfg, playlist_id: str, **columns) -> None:
    import contextlib
    import sqlite3

    sets = ", ".join(f"{key} = ?" for key in columns)
    with contextlib.closing(sqlite3.connect(cfg.library.db_path)) as conn, conn:
        conn.execute(f"UPDATE djmdPlaylist SET {sets} WHERE ID = ?", (*columns.values(), playlist_id))


def _batch(cfg, name: str, under: str, age: int) -> str:
    return _node(cfg, name, under=under, age=age, batch_folder=True)


@pytest.fixture
def scrambled(native_library):
    """INBOX out of order: Archive first, Analyze in the middle, the batches oldest first."""
    cfg, root_id = native_library
    old_id = _node(cfg, OLD, under=root_id, folder=True)
    ids = {
        "b5": _batch(cfg, "2026-09-28 Five", root_id, 5),
        "analyze": _node(cfg, "Analyze", under=root_id),
        "b2": _batch(cfg, "2026-10-01 Two", root_id, 2),
        "b9": _batch(cfg, "2026-09-24 Nine", root_id, 9),
    }
    return cfg, root_id, old_id, ids


def test_a_rotation_with_nothing_to_move_plans_the_reorder_alone_and_writes_it(scrambled):
    cfg, root_id, old_id, _ids = scrambled
    plan = _plan(cfg)
    assert (plan.moves, plan.filed) == ((), ())
    assert plan.writes and plan.repositioned == 4
    content, members = _content(cfg), _memberships(cfg)
    acted, refused = _rotated(VERB)
    said = refused["cause"]["detail"]["shown"]["order"]
    assert "4 row(s) repositioned in INBOX, 0 row(s) repositioned in INBOX / Archive" in said
    totals = acted["data"]["totals"]
    assert totals["repositioned in intake"] == 4 and totals["repositioned in archive"] == 0
    assert acted["data"]["totals"]["repositioned"] == 4
    assert _live(cfg, root_id) == [
        ("2026-10-01 Two", 1), ("2026-09-28 Five", 2), ("2026-09-24 Nine", 3), (OLD, 4),
        ("Analyze", 5),
    ]
    # NOTHING BUT POSITIONS: no track and no membership moved.
    assert (_content(cfg), _memberships(cfg)) == (content, members)
    # In order now, so the next run plans nothing, writes nothing, and still asks.
    again = _plan(cfg)
    assert not again.writes and again.repositioned == 0
    nodes = _nodes(cfg)
    acted, _ = _rotated(VERB)
    assert acted["outcome"] == "no_op" and _nodes(cfg) == nodes
    assert rotate_cli.NOTHING_TO_ROTATE in [one["code"] for one in acted["warnings"]]


def test_two_batches_moved_into_a_year_land_newest_first_above_the_three_already_there(
        native_library):
    cfg, root_id = native_library
    old_id = _node(cfg, OLD, under=root_id, folder=True)
    year = _node(cfg, "2026", under=old_id, folder=True)
    for name, age in (("2026-07-25 Seventy", 70), ("2026-07-15 Eighty", 80), ("2026-08-04 Sixty", 60)):
        _batch(cfg, name, year, age)
    _batch(cfg, "2026-08-19 FortyFive", root_id, 45)
    _batch(cfg, "2026-08-29 ThirtyFive", root_id, 35)
    _batch(cfg, "2026-09-28 Five", root_id, 5)
    acted, _ = _rotated(VERB)
    assert (acted["data"]["totals"]["moved"], acted["data"]["totals"]["filed"]) == (2, 0)
    assert _names(cfg, year) == [
        "2026-08-29 ThirtyFive", "2026-08-19 FortyFive",
        "2026-08-04 Sixty", "2026-07-25 Seventy", "2026-07-15 Eighty",
    ]
    assert [seq for _name, seq in _live(cfg, year)] == [1, 2, 3, 4, 5]
    assert _live(cfg, old_id) == [("2026", 1)]
    assert _live(cfg, root_id) == [("2026-09-28 Five", 1), (OLD, 2)]


@pytest.mark.parametrize("tracks", [(), ("t1", "t2")])
def test_analyze_on_top_moves_down_once_its_row_and_tracks_as_they_were(native_library, tracks):
    """U1248: INBOX as every rotation left it before, and a person's own namesakes left alone."""
    cfg, root_id = native_library
    analyze = _node(cfg, "Analyze", under=root_id, tracks=tracks)
    _batch(cfg, "2026-10-01 Two", root_id, 2)
    own = _node(cfg, "Lisa picks", under=root_id, folder=True)
    theirs = _node(cfg, "Analyze", under=own, tracks=("t3",))
    _node(cfg, "Later", under=own)
    _batch(cfg, "2026-09-28 Five", root_id, 5)
    _node(cfg, OLD, under=root_id, folder=True)
    content, members, inside = _content(cfg), _memberships(cfg), _live(cfg, own)
    plan = _plan(cfg)
    assert plan.moves == () and analyze in plan.orders[0].repositioned
    acted, refused = _rotated(VERB)
    said = refused["cause"]["detail"]["shown"]["order"]
    assert f"INBOX reads newest first, then {OLD}, then Analyze last" in said, said
    assert acted["data"]["totals"]["repositioned in intake"] == 5
    assert _live(cfg, root_id) == [
        ("2026-10-01 Two", 1), ("Lisa picks", 2), ("2026-09-28 Five", 3), (OLD, 4), ("Analyze", 5),
    ]
    ((found,),) = _query(cfg, "SELECT ID FROM djmdPlaylist WHERE Name = 'Analyze' AND ParentID = ?", root_id)
    assert str(found) == analyze
    assert (_content(cfg), _memberships(cfg)) == (content, members)
    assert _live(cfg, own) == inside and inside[0] == ("Analyze", 1) and theirs != analyze
    assert not _plan(cfg).writes


def test_archive_made_by_the_run_goes_under_the_batches_and_above_analyze(native_library):
    cfg, root_id = native_library
    _batch(cfg, "2026-08-19 Stale", root_id, 45)
    _node(cfg, "Analyze", under=root_id)
    _batch(cfg, "2026-09-28 Five", root_id, 5)
    acted, _ = _rotated(VERB)
    assert acted["data"]["totals"]["archive created"] is True
    assert _names(cfg, root_id) == ["2026-09-28 Five", OLD, "Analyze"]


def test_a_gap_a_shared_seq_and_a_removed_row_come_out_one_to_n_the_removed_row_left_alone(
    native_library,
):
    cfg, root_id = native_library
    gone = _node(cfg, "a removed playlist", under=root_id)
    first = _batch(cfg, "2026-09-24 Nine", root_id, 9)
    second = _batch(cfg, "2026-09-28 Five", root_id, 5)
    third = _batch(cfg, "2026-10-01 Two", root_id, 2)
    _set(cfg, gone, Seq=2, rb_local_deleted=1)
    _set(cfg, first, Seq=1)
    _set(cfg, second, Seq=44)
    _set(cfg, third, Seq=44)
    plan = _plan(cfg)
    assert plan.writes and not plan.moves
    _rotated(VERB)
    assert _live(cfg, root_id) == [("2026-10-01 Two", 1), ("2026-09-28 Five", 2), ("2026-09-24 Nine", 3)]
    ((seq, deleted),) = _query(cfg, "SELECT Seq, rb_local_deleted FROM djmdPlaylist WHERE ID = ?", gone)
    assert (seq, deleted) == (2, 1)


def test_a_folder_of_a_persons_own_keeps_its_place_and_the_run_says_so(native_library):
    cfg, root_id = native_library
    _batch(cfg, "2026-09-24 Nine", root_id, 9)
    _node(cfg, "Lisa picks", under=root_id, folder=True)
    _batch(cfg, "2026-10-01 Two", root_id, 2)
    plan = _plan(cfg)
    (mine,) = [node for node in plan.left if node.name == "Lisa picks"]
    assert mine.kind == rotate.LEFT_FOLDER and "keeps its place" in mine.reason
    _rotated(VERB)
    assert _names(cfg, root_id) == ["2026-10-01 Two", "Lisa picks", "2026-09-24 Nine"]


def test_the_rehearsal_digest_is_the_live_digest_and_an_unrehearsed_apply_is_refused(scrambled):
    cfg, _root_id, _old_id, _ids = scrambled
    # NO REHEARSAL: the gate is asked, and an approval is refused for every actor.
    code, refused = drive(VERB)
    assert code == int(ExitCode.DECISION_REQUIRED), refused
    shown = refused["cause"]["detail"]["shown"]
    assert shown["rehearsal_verdict"]["verdict"] == "none"
    run_id = refused["run_id"]
    decided, _ = drive(["run", "decide", run_id, GATE, "approve", "--actor", "a-person"])
    assert decided == int(ExitCode.OK)
    nodes = _nodes(cfg)
    code, acted = drive(["--run", run_id, *VERB])
    assert acted["cause"]["reason"] == "rehearsal-required" and _nodes(cfg) == nodes
    # THE REHEARSAL WRITES A COPY TO THE LIVE PLAN'S DIGEST, and nothing live.
    code, rehearsed = drive([*VERB, "--rehearse"])
    assert code == int(ExitCode.OK), rehearsed
    facts = rehearsed["data"]["totals"]["rehearsal"]
    assert facts["plan_digest"] == rehearsed["data"]["digest"] == _plan(cfg).digest
    assert facts["repositioned"] == 4 and _nodes(cfg) == nodes
    code, asked = drive(VERB)
    assert asked["cause"]["detail"]["shown"]["rehearsal_verdict"]["verdict"] == "equal"


def test_if_writes_ends_a_plan_that_writes_nothing_with_no_question(native_library):
    cfg, root_id = native_library
    _batch(cfg, "2026-09-28 Five", root_id, 5)
    code, envelope = drive([*VERB, "--if-writes"])
    assert code == int(ExitCode.OK) and envelope["outcome"] == "no_op", envelope
    assert rotate_cli.NOTHING_TO_ROTATE in [one["code"] for one in envelope["warnings"]]
    _batch(cfg, "2026-08-19 Stale", root_id, 45)
    code, asked = drive([*VERB, "--if-writes"])
    assert code == int(ExitCode.DECISION_REQUIRED) and asked["cause"]["detail"]["gate"] == GATE


def test_a_reorder_that_also_renames_or_touches_a_membership_is_refused_and_rolled_back(
    scrambled, monkeypatch,
):
    cfg, root_id, _old_id, ids = scrambled
    plan = _plan(cfg)
    real = rb_writer.reorder_children
    nodes, members = _nodes(cfg), _memberships(cfg)

    def renames(db, parent, ordered):
        written = real(db, parent, ordered)
        db.get_playlist(ID=ids["b5"]).Name = "renamed on the way"
        return written

    monkeypatch.setattr(rb_writer, "reorder_children", renames)
    with pytest.raises(rb_writer.RekordboxUnavailable) as raised:
        _apply_plan(cfg, plan)
    assert raised.value.cause.reason == "whitelist-violation" and "Name" in raised.value.cause.message
    assert (_nodes(cfg), _memberships(cfg)) == (nodes, members)

    def touches(db, parent, ordered):
        written = real(db, parent, ordered)
        db.add_to_playlist(db.get_playlist(ID=ids["b5"]), "t1")
        return written

    monkeypatch.setattr(rb_writer, "reorder_children", touches)
    with pytest.raises(rb_writer.RekordboxUnavailable) as raised:
        _apply_plan(cfg, plan)
    assert "djmdSongPlaylist" in raised.value.cause.message
    assert (_nodes(cfg), _memberships(cfg)) == (nodes, members)


def _apply_plan(cfg, plan):
    from pathlib import Path

    with _handle(cfg, require_closed=True) as handle:
        return rotate.apply_rotation(
            cfg, handle, plan, declared=DECLARED, analysis_roots=[Path(cfg.library.root)]
        )


# The writer


def _count(cfg) -> int:
    ((value,),) = _query(
        cfg, "SELECT int_1 FROM agentRegistry WHERE registry_id = 'localUpdateCount'"
    )
    return int(value)


def _rows(cfg, root_id: str) -> dict[str, tuple]:
    sql = "SELECT ID, Seq, rb_local_usn, updated_at FROM djmdPlaylist WHERE ParentID = ?"
    return {str(key): (seq, usn, updated) for key, seq, usn, updated in _query(cfg, sql, root_id)}


def test_the_renumbering_takes_one_usn_step_per_row_and_leaves_a_row_in_place_alone(scrambled):
    cfg, root_id, old_id, ids = scrambled
    before, count = _rows(cfg, root_id), _count(cfg)
    # Five One, Analyze Three, Two Four, Nine Five, Old One: Five stays at two.
    order = [ids["analyze"], ids["b5"], ids["b2"], ids["b9"], old_id]
    assert before[ids["b5"]][0] == 2
    with _handle(cfg, require_closed=True) as handle:
        rows = [handle.get_playlist(ID=key) for key in order]
        written = rb_writer.reorder_children(handle, handle.get_playlist(ID=root_id), rows)
        handle.commit()
    after = _rows(cfg, root_id)
    assert [after[key][0] for key in order] == [1, 2, 3, 4, 5]
    assert set(written) == {key for key in order if before[key][0] != after[key][0]}
    # ONE STEP PER POSITION WRITTEN, the time written untracked, as the binding moves one.
    assert _count(cfg) == count + len(written)
    assert sorted(after[key][1] for key in written) == list(range(count + 1, count + 1 + len(written)))
    for key in written:
        assert after[key][2] != before[key][2], key
    for key in set(order) - set(written):
        assert after[key] == before[key], key


def test_the_renumbering_refuses_an_order_that_is_not_the_live_children_each_once(scrambled):
    cfg, root_id, old_id, ids = scrambled
    with _handle(cfg, require_closed=True) as handle:
        parent = handle.get_playlist(ID=root_id)
        rows = {key: handle.get_playlist(ID=key) for key in (*ids.values(), old_id)}
        short = [rows[key] for key in (ids["analyze"], ids["b2"], ids["b5"], old_id)]
        twice = [*short, rows[ids["b9"]], rows[ids["b2"]]]
        for asked in (short, twice):
            with pytest.raises(CratekitError) as raised:
                rb_writer.reorder_children(handle, parent, asked)
            assert raised.value.cause.reason == "whitelist-violation"
        with pytest.raises(CratekitError) as raised:
            rb_writer.reorder_children(handle, rows[ids["b2"]], [])
        assert "not a live folder" in raised.value.cause.message
        assert not handle.session.dirty


def test_a_run_left_waiting_whose_plan_was_applied_by_hand_is_withdrawn_by_if_writes(native_library):
    """R-2669's rule, for the rotation: the run waits no more, its offer withdrawn."""
    from cratekit.cli import gates

    cfg, root_id = native_library
    _batch(cfg, "2026-08-19 Stale", root_id, 45)
    code, asked = drive([*VERB, "--if-writes"])
    assert code == int(ExitCode.DECISION_REQUIRED), asked
    left = asked["run_id"]
    assert gates.waiting(gates.load(left)).gate == GATE
    # THE SAME ROTATION BY HAND, under runs of its own.
    _rotated(VERB)
    code, again = drive(["--run", left, *VERB, "--if-writes"])
    assert code == int(ExitCode.OK) and again["outcome"] == "no_op", again
    assert gates.waiting(gates.load(left)) is None
    said = [one["message"] for one in again["warnings"] if one["code"] == rotate_cli.NOTHING_TO_ROTATE]
    assert said and f"run {left} waits no more at {GATE}" in said[0]


def test_organizes_rotate_step_counts_and_says_the_rows_it_repositions(scrambled):
    """U1119: ``crate organize``'s rotate step reuses the plan, so it names the reorder too."""
    from cratekit.organize import rekordbox as organize_rekordbox
    from tests.test_inbox_rotate import TODAY

    code, envelope = drive(
        ["organize", "--as-of", TODAY.isoformat(), "--report", "--only", organize_rekordbox.ROTATE]
    )
    assert code == int(ExitCode.OK), envelope
    (step,) = [
        one
        for area in envelope["data"]["summary"]["areas"].values()
        for one in area["steps"]
        if one["step"] == organize_rekordbox.ROTATE
    ]
    assert step["counts"]["repositioned"] == 4
    assert "reposition 4 row(s)" in step["detail"]


def test_the_digest_binds_the_order_so_an_approval_never_covers_another(scrambled):
    from dataclasses import replace

    from cratekit.cli.output import digest_of

    plan = _plan(scrambled[0])
    assert plan.orders and plan.digest == digest_of(rotate.identity(plan))
    unordered = replace(plan, orders=())
    assert digest_of(rotate.identity(unordered)) != plan.digest
    turned = replace(
        plan, orders=tuple(replace(order, order=tuple(reversed(order.order))) for order in plan.orders)
    )
    assert digest_of(rotate.identity(turned)) != plan.digest


def test_a_commit_left_out_of_order_reads_back_as_a_disagreement(scrambled, monkeypatch):
    cfg, root_id, _old_id, _ids = scrambled
    plan = _plan(cfg)
    before = _live(cfg, root_id)
    # A WRITER THAT WRITES NOTHING passes the confinement check, so only the
    # read back can see the folder was left out of the plan's order.
    monkeypatch.setattr(rb_writer, "reorder_children", lambda db, parent, ordered: [])
    rotated = _apply_plan(cfg, plan)
    assert _live(cfg, root_id) == before
    assert any("intake folder" in said for said in rotated.disagreements), rotated.disagreements
    with pytest.raises(CratekitError) as raised:
        rotate.assert_read_back(rotated)
    assert raised.value.cause.reason == "internal-error"


def test_the_writer_refuses_a_change_beside_the_positions_made_while_it_renumbers(
    scrambled, monkeypatch,
):
    from cratekit.core import rb_nodes

    cfg, root_id, old_id, ids = scrambled
    nodes = _nodes(cfg)
    real = rb_nodes.node_tables

    def renames_after_reading(db):
        read = real(db)
        db.get_playlist(ID=ids["b9"]).Name = "renamed on the way"
        return read

    order = [ids["analyze"], ids["b2"], ids["b5"], ids["b9"], old_id]
    with _handle(cfg, require_closed=True) as handle:
        rows = [handle.get_playlist(ID=key) for key in order]
        with monkeypatch.context() as patch, pytest.raises(rb_writer.RekordboxUnavailable) as raised:
            patch.setattr(rb_nodes, "node_tables", renames_after_reading)
            rb_writer.reorder_children(handle, handle.get_playlist(ID=root_id), rows)
    assert raised.value.cause.reason == "whitelist-violation" and "Name" in raised.value.cause.message
    assert _nodes(cfg) == nodes
