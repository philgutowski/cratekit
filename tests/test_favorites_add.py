"""U989: ``crate favorites add`` makes a row a favourite by its id, exactly as a landed heart is.

The verb through the command line on a disposable database with the routing
tree cut over, so a favourite ends in All Favorites, its month, Pink, and its
genre folder's Favorites. D1 applies."""

from __future__ import annotations

import sqlite3
from contextlib import closing

import pytest

from cratekit.core import rb_writer, session, tree_registry
from cratekit.core.exit_codes import ExitCode
from cratekit.favorites import add, add_cli, backfill
from cratekit.favorites import cli as favorites_cli
from cratekit.write import genre_favorites
from tests.cli_drive import drive
from tests.test_genre_favorites import (
    AFRO,
    DEEP,
    FAVORITES,
    SOURCE,
    _closed,
    _members,
)
from tests.test_genre_favorites import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_genre_favorites import (
    _release_process_locks as _release_process_locks,  # noqa: PLC0414
)
from tests.test_genre_favorites import cfg as cfg  # noqa: PLC0414
from tests.test_genre_favorites import db as db  # noqa: PLC0414
from tests.test_genre_favorites import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_genre_favorites import library as library  # noqa: PLC0414
from tests.test_genre_favorites import tree as tree  # noqa: PLC0414

VERB = ["favorites", "add"]
GATE = add_cli.APPROVE_GATE
NOV = "2026-11-03"
PINK_ID = "1"
RED_ID = "2"


def _colours(db) -> None:
    """The colour table as rekordbox ships it, Pink and Red."""
    from pyrekordbox.db6 import tables

    from tests.test_rb_writer_db import _row
    for row_id, code, name in ((PINK_ID, 1, "Pink"), (RED_ID, 2, "Red")):
        db.session.add(_row(tables.DjmdColor, ID=row_id, ColorCode=code, SortKey=code, Commnt=name))
    db.session.commit()


def _colour(db, content_id: str, colour_id: str) -> None:
    db.get_content(ID=content_id).ColorID = colour_id
    db.session.commit()


def _query(cfg, statement: str, *params) -> list[tuple]:
    with closing(sqlite3.connect(cfg.library.db_path)) as conn:
        return conn.execute(statement, params).fetchall()


def _colour_of(cfg, content_id: str) -> str:
    ((value,),) = _query(cfg, "SELECT ColorID FROM djmdContent WHERE ID = ?", content_id)
    return str(value or "")


def _live(cfg, name: str, parent: str | None = None) -> set[str]:
    """The live members of the one live plain playlist of ``name``, under ``parent`` when given."""
    where = "Name = ? AND Attribute = 0 AND rb_local_deleted = 0"
    params: tuple = (name,)
    if parent is not None:
        where += " AND ParentID = ?"
        params = (name, parent)
    ((row,),) = _query(cfg, f"SELECT ID FROM djmdPlaylist WHERE {where}", *params)
    return {
        str(one)
        for (one,) in _query(
            cfg, "SELECT ContentID FROM djmdSongPlaylist WHERE PlaylistID = ? "
            "AND rb_local_deleted = 0", row)
    }


def _memberships(cfg) -> set[tuple[str, str, int]]:
    """Every membership row in the library, removed or not, with its marker."""
    return {
        (str(p), str(c), int(d or 0))
        for p, c, d in _query(
            cfg, "SELECT PlaylistID, ContentID, rb_local_deleted FROM djmdSongPlaylist")
    }


def _rehearsed(verb: list[str]) -> dict:
    """The plan rehearsed on a copy when the rehearsal rule requires it, as a sitting does (U1094).

    Pink on a row that existed and a month made beside All Favorites are
    changes, so most plans here are rehearsed before they are answered.
    """
    code, envelope = drive([*verb, "--rehearse", "--if-required"])
    assert code == int(ExitCode.OK), envelope
    return envelope


def _two_acts(verb: list[str], *, rehearse: bool = True) -> tuple[int, dict, dict]:
    if rehearse:
        _rehearsed(verb)
    code, refused = drive(verb)
    assert code == int(ExitCode.DECISION_REQUIRED), refused
    detail = refused["cause"]["detail"]
    assert detail["gate"] == GATE and detail["explicit"] is True
    run_id = refused["run_id"]
    decided, envelope = drive(["run", "decide", run_id, GATE, "approve", "--actor", "a-person"])
    assert decided == int(ExitCode.OK), envelope
    code, acted = drive(["--run", run_id, *verb])
    return code, acted, refused


def _approved(verb: list[str], *, rehearse: bool = True) -> tuple[dict, dict]:
    code, acted, refused = _two_acts(verb, rehearse=rehearse)
    assert code == int(ExitCode.OK), acted
    return acted, refused["cause"]["detail"]["shown"]


def _codes(acted: dict) -> list[str]:
    return [w["code"] for w in acted["warnings"]]


@pytest.fixture
def home(tree, db):
    """Med in Deep House holding 1 and 2, its Favorites holding 2, All Favorites holding 2.

    Answers the Favorites folder's row and All Favorites' row.
    """
    _colours(db)
    tree.playlist(DEEP, "Med", "1", "2")
    tree.playlist(DEEP, FAVORITES.display, "2")
    tree.playlist(AFRO, "High", "3")
    source = tree.source("2")
    return str(source.ParentID), str(source.ID)


def test_a_row_becomes_pink_and_joins_all_favorites_its_month_and_its_genre_favorites(
        home, cfg, db):
    folder_id, _source_id = home
    _closed(db)
    before = _memberships(cfg)
    acted, shown = _approved([*VERB, "1", "--date", NOV])
    (item,) = shown["items"]
    assert (item["row"], item["action"], item["month"]) == ("1", "place", "2026-11")
    assert (item["into_source"], item["into_month"], item["into_colour"]) == (True, True, True)
    assert item["genre"] == [DEEP.display]
    assert shown["genre Favorites to join"] == [f"1 into {DEEP.display}"]
    assert shown["month playlists to create"] == ["2026-11"] and shown["dated"] == NOV
    assert shown["digest"] == acted["data"]["digest"]
    assert _live(cfg, SOURCE) == {"1", "2"}
    assert _live(cfg, "2026-11", folder_id) == {"1"}
    assert _colour_of(cfg, "1") == PINK_ID
    assert _live(cfg, FAVORITES.display) == {"1", "2"}
    totals = acted["data"]["totals"]
    assert (totals["added"], totals["created"], totals["coloured"], totals["genre added"]) == (
        2, 1, 1, 1)
    assert _codes(acted) == [add_cli.ADDED]
    assert "nothing was taken out" in acted["warnings"][0]["message"]
    # Add only: every membership that was there is there, as it was.
    assert before <= _memberships(cfg)
    workflows = {r.workflow for r in session.records(cfg)}
    assert backfill.WORKFLOW in workflows


def test_a_colour_a_person_chose_is_held_and_the_row_still_joins(home, cfg, db):
    folder_id, _source_id = home
    _colour(db, "3", RED_ID)
    _closed(db)
    acted, shown = _approved([*VERB, "3", "--date", NOV])
    (item,) = shown["items"]
    assert item["into_colour"] is False and item["colour_held"] == "Red"
    assert shown["colour held"] == ["track 3 (Red)"]
    assert _colour_of(cfg, "3") == RED_ID
    assert "3" in _live(cfg, SOURCE) and _live(cfg, "2026-11", folder_id) == {"3"}
    assert add_cli.COLOUR_HELD in _codes(acted)


def test_an_existing_favourite_plans_nothing_and_opens_no_gate(home, tree, cfg, db):
    """Even while another favourite is owed its genre Favorites, which is not this row's."""
    folder_id, source_id = home
    _colour(db, "2", PINK_ID)
    tree.playlist(DEEP, "2026-10", "2", parent=db.get_playlist(ID=folder_id))
    db.add_to_playlist(db.get_playlist(ID=source_id), "3")
    db.session.commit()
    _closed(db)
    before = _memberships(cfg)
    code, acted = drive([*VERB, "2", "--date", NOV])
    assert code == int(ExitCode.OK) and acted["outcome"] == "no_op", acted
    assert _codes(acted) == [add_cli.NOTHING_TO_ADD]
    said = acted["warnings"][0]["message"]
    assert "each carries a favourite colour, Pink, Blue or Purple, or a colour a person chose" in said
    assert "no genre Favorites would take it" in said
    (item,) = acted["data"]["items"]
    assert item["action"] == "already" and item["genre"] == []
    assert acted["data"]["totals"]["genre adds for other favourites"] == 1
    assert _memberships(cfg) == before


def test_a_placed_row_with_no_colour_takes_pink_and_nothing_else(home, tree, cfg, db):
    folder_id, _source_id = home
    tree.playlist(DEEP, "2026-10", "2", parent=db.get_playlist(ID=folder_id))
    _closed(db)
    before = _memberships(cfg)
    acted, shown = _approved([*VERB, "2", "--date", NOV])
    (item,) = shown["items"]
    assert (item["action"], item["into_colour"]) == ("already", True)
    assert shown["memberships to add"] == 0 and shown["already placed"] == 1
    assert _colour_of(cfg, "2") == PINK_ID
    assert _memberships(cfg) == before
    assert acted["data"]["totals"]["coloured"] == 1


def test_a_row_in_all_favorites_with_no_month_takes_its_month(home, cfg, db):
    folder_id, _source_id = home
    _closed(db)
    _acted, shown = _approved([*VERB, "2", "--date", NOV])
    (item,) = shown["items"]
    assert (item["action"], item["into_source"], item["into_month"]) == ("place", False, True)
    assert _live(cfg, "2026-11", folder_id) == {"2"}


def test_a_placed_row_missing_from_its_genre_favorites_joins_it_alone(home, tree, cfg, db):
    folder_id, source_id = home
    _colour(db, "1", PINK_ID)
    db.add_to_playlist(db.get_playlist(ID=source_id), "1")
    tree.playlist(DEEP, "2026-10", "1", parent=db.get_playlist(ID=folder_id))
    _closed(db)
    before = _memberships(cfg)
    acted, shown = _approved([*VERB, "1", "--date", NOV])
    (item,) = shown["items"]
    assert (item["action"], item["genre"]) == ("already", [DEEP.display])
    assert _live(cfg, FAVORITES.display) == {"1", "2"}
    assert acted["data"]["totals"]["genre added"] == 1 and acted["data"]["totals"]["added"] == 0
    assert before <= _memberships(cfg)


def test_a_genre_favourite_added_by_hand_between_the_acts_moves_the_plan(home, cfg, db):
    _closed(db)
    code, refused = drive([*VERB, "1", "--date", NOV])
    assert code == int(ExitCode.DECISION_REQUIRED), refused
    run_id = refused["run_id"]
    decided, _ = drive(["run", "decide", run_id, GATE, "approve", "--actor", "a-person"])
    assert decided == int(ExitCode.OK)
    handle = rb_writer.open_db(rb_writer.live_db_path(cfg), unlock=False, cfg=cfg)
    try:
        (favorites,) = [
            r for r in handle.get_playlist(Name=FAVORITES.display)
            if not rb_writer.node_removed(r) and not rb_writer.is_folder(r)]
        handle.add_to_playlist(favorites, "1")
        handle.session.commit()
    finally:
        rb_writer.close_db(handle)
    code, acted = drive(["--run", run_id, *VERB, "1", "--date", NOV])
    assert code == int(ExitCode.DECISION_STALE), acted
    assert "1" not in _live(cfg, SOURCE)


def test_a_genre_read_back_that_disagrees_refuses_the_answer(home, cfg, db, monkeypatch):
    _closed(db)
    _rehearsed([*VERB, "1", "--date", NOV])
    monkeypatch.setattr(genre_favorites, "_read_back", lambda *a, **k: ("Deep House: 1 short",))
    code, acted, _refused = _two_acts([*VERB, "1", "--date", NOV], rehearse=False)
    assert acted["cause"]["reason"] == "session-committed-unverified", acted
    assert "Deep House: 1 short" in acted["cause"]["message"]


def test_a_genre_half_that_skips_after_the_placement_says_so(home, cfg, db, monkeypatch):
    _closed(db)
    _rehearsed([*VERB, "1", "--date", NOV])
    skipped = genre_favorites.AdditiveOutcome(skipped="rekordbox came back", cause="rekordbox-open")
    monkeypatch.setattr(genre_favorites, "refresh_additive", lambda *a, **k: skipped)
    acted, _shown = _approved([*VERB, "1", "--date", NOV], rehearse=False)
    assert _codes(acted) == [add_cli.ADDED, add_cli.GENRE_SKIPPED]
    assert "rekordbox came back" in acted["warnings"][1]["message"]
    assert "1" in _live(cfg, SOURCE) and _live(cfg, FAVORITES.display) == {"2"}


def test_a_month_that_does_not_exist_is_made_in_its_newest_first_slot(home, tree, cfg, db):
    folder_id, source_id = home
    folder = db.get_playlist(ID=folder_id)
    older = tree.playlist(DEEP, "2026-10", parent=folder)
    _closed(db)
    _approved([*VERB, "1", "--date", NOV])
    order = [
        str(name) for (name,) in _query(
            cfg, "SELECT Name FROM djmdPlaylist WHERE ParentID = ? AND rb_local_deleted = 0 "
            "ORDER BY Seq", folder_id)
    ]
    assert order == [SOURCE, "2026-11", "2026-10"], (order, source_id, older.ID)


def test_a_file_of_rows_names_each_once_and_a_comment_is_skipped(home, cfg, db, tmp_path):
    _closed(db)
    rows = tmp_path / "rows.txt"
    rows.write_text("# swiped up\n1\n\n3\n1\n", encoding="utf-8")
    _acted, shown = _approved([*VERB, "--rows", str(rows), "--date", NOV])
    assert [item["row"] for item in shown["items"]] == ["1", "3"]
    assert _live(cfg, SOURCE) == {"1", "2", "3"}


def test_an_unknown_row_refuses_by_name_before_the_gate(home, cfg, db):
    _closed(db)
    before = _memberships(cfg)
    code, refused = drive([*VERB, "--rows", "/nonexistent-rows-file"])
    assert refused["cause"]["reason"] == add.INVALID, refused
    code, refused = drive([*VERB, "999", "--date", NOV])
    assert code == int(ExitCode.PRECONDITION), refused
    assert refused["cause"]["reason"] == add.ROW_UNKNOWN
    assert refused["cause"]["detail"]["rows"] == ["999"]
    assert "gate" not in refused["cause"]["detail"]
    assert _memberships(cfg) == before


def test_an_undeclared_genre_class_is_said_on_the_screen(home, cfg, db, monkeypatch):
    from dataclasses import replace

    from cratekit.core import active_taxonomy
    real = active_taxonomy.load
    monkeypatch.setattr(active_taxonomy, "load", lambda cfg: replace(
        real(cfg), sub_classes=tuple(c for c in real(cfg).sub_classes if c.id != "favorites")))
    _closed(db)
    code, refused = drive([*VERB, "1", "--date", NOV])
    assert code == int(ExitCode.DECISION_REQUIRED), refused
    shown = refused["cause"]["detail"]["shown"]
    assert shown["genre Favorites"] == "none, the taxonomy declares no genre Favorites class"
    assert shown["genre Favorites to join"] == []


def test_a_row_in_no_genre_folder_is_not_said_to_be_in_one(home, cfg, db):
    """The review's driven case: placed once, then asked again, the note claims no genre Favorites."""
    db.add_to_playlist(db.create_playlist("Loose"), "5")
    db.session.commit()
    _closed(db)
    _approved([*VERB, "5", "--date", NOV])
    code, acted = drive([*VERB, "5", "--date", NOV])
    assert code == int(ExitCode.OK) and acted["outcome"] == "no_op", acted
    said = acted["warnings"][0]["message"]
    assert "genre folder's Favorites" not in said and "no genre Favorites would take it" in said
    assert "5" not in _live(cfg, FAVORITES.display)


def test_with_no_pink_row_the_rows_are_placed_and_the_note_says_none_is_coloured(home, cfg, db):
    folder_id, _source_id = home
    for row in list(db.get_color()):
        db.session.delete(row)
    db.session.commit()
    _closed(db)
    acted, shown = _approved([*VERB, "1", "--date", NOV])
    assert shown["rows to colour Pink"].startswith("none, ")
    assert add_cli.PINK_MISSING in _codes(acted)
    assert _colour_of(cfg, "1") == "" and _live(cfg, "2026-11", folder_id) == {"1"}


def test_an_unconverged_tree_refuses_before_the_gate(home, cfg, db):
    from cratekit.core import convergence
    from tests.test_genre_favorites import TREE
    convergence.mark_unconverged(cfg, [TREE], reason="test")
    _closed(db)
    before = _memberships(cfg)
    code, refused = drive([*VERB, "1", "--date", NOV])
    assert code != int(ExitCode.DECISION_REQUIRED), refused
    assert "gate" not in refused["cause"]["detail"]
    assert _memberships(cfg) == before


def test_an_unconverged_tree_with_all_favorites_empty_refuses_before_the_gate(home, cfg, db):
    """Round two's driven case: the genre half runs after an empty source fills, so it is asked."""
    from cratekit.core import convergence
    from tests.test_genre_favorites import TREE
    _folder_id, source_id = home
    rb_writer.remove_memberships(db, db.get_playlist(ID=source_id), ["2"])
    db.session.commit()
    convergence.mark_unconverged(cfg, [TREE], reason="test")
    _closed(db)
    before = _memberships(cfg)
    code, refused = drive([*VERB, "1", "--date", NOV])
    assert code != int(ExitCode.DECISION_REQUIRED), refused
    assert "gate" not in refused["cause"]["detail"]
    assert _memberships(cfg) == before


def test_an_unconverged_tree_does_not_refuse_a_row_that_takes_nothing(home, tree, cfg, db):
    from cratekit.core import convergence
    from tests.test_genre_favorites import TREE
    folder_id, source_id = home
    _colour(db, "2", PINK_ID)
    tree.playlist(DEEP, "2026-10", "2", parent=db.get_playlist(ID=folder_id))
    db.add_to_playlist(db.get_playlist(ID=source_id), "3")
    db.session.commit()
    convergence.mark_unconverged(cfg, [TREE], reason="test")
    _closed(db)
    code, acted = drive([*VERB, "2", "--date", NOV])
    assert code == int(ExitCode.OK) and acted["outcome"] == "no_op", acted


def test_a_row_filed_in_undated_is_said_to_be_in_a_dated_playlist(home, tree, cfg, db):
    folder_id, _source_id = home
    _colour(db, "2", PINK_ID)
    tree.playlist(DEEP, "Undated", "2", parent=db.get_playlist(ID=folder_id))
    _closed(db)
    code, acted = drive([*VERB, "2", "--date", NOV])
    assert code == int(ExitCode.OK) and acted["outcome"] == "no_op", acted
    said = acted["warnings"][0]["message"]
    assert "a dated playlist beside it" in said and "month" not in said


def test_a_row_rekordbox_removed_names_no_live_track(home, cfg, db):
    db.get_content(ID="3").rb_local_deleted = 1
    db.session.commit()
    _closed(db)
    code, refused = drive([*VERB, "3", "--date", NOV])
    assert refused["cause"]["reason"] == add.ROW_UNKNOWN, refused
    assert refused["cause"]["detail"]["rows"] == ["3"]


@pytest.mark.parametrize("argv", [
    [], ["1", "--rows", "x"], ["1", "--date", "2026-13-01"], ["1", "--date", ""], [" "], ["#3"]])
def test_rows_or_a_date_it_cannot_read_refuse(home, db, argv):
    _closed(db)
    code, refused = drive([*VERB, *argv])
    assert code == int(ExitCode.PRECONDITION), refused
    assert refused["cause"]["reason"] == add.INVALID


def test_the_source_doubled_refuses_before_the_gate(home, cfg, db):
    db.create_playlist(SOURCE)
    db.session.commit()
    _closed(db)
    code, refused = drive([*VERB, "1", "--date", NOV])
    assert refused["cause"]["reason"] == "favorites-source-missing", refused
    assert "gate" not in refused["cause"]["detail"]


def test_a_tree_on_the_bridge_refuses_before_the_gate(home, cfg, db):
    tree_registry.write(cfg, tree_registry.Registry())
    _closed(db)
    before = _memberships(cfg)
    code, refused = drive([*VERB, "1", "--date", NOV])
    assert code != int(ExitCode.DECISION_REQUIRED), refused
    assert refused["cause"]["reason"] == "tree-unconverged"
    assert _memberships(cfg) == before


def test_an_answer_over_a_moved_plan_refuses_and_writes_nothing(home, cfg, db):
    _folder_id, source_id = home
    _closed(db)
    code, refused = drive([*VERB, "1", "--date", NOV])
    assert code == int(ExitCode.DECISION_REQUIRED), refused
    run_id = refused["run_id"]
    decided, _ = drive(["run", "decide", run_id, GATE, "approve", "--actor", "a-person"])
    assert decided == int(ExitCode.OK)
    handle = rb_writer.open_db(rb_writer.live_db_path(cfg), unlock=False, cfg=cfg)
    try:
        handle.add_to_playlist(handle.get_playlist(ID=source_id), "1")
        handle.session.commit()
    finally:
        rb_writer.close_db(handle)
    before = _memberships(cfg)
    code, acted = drive(["--run", run_id, *VERB, "1", "--date", NOV])
    assert code == int(ExitCode.DECISION_STALE), acted
    assert _memberships(cfg) == before and _colour_of(cfg, "1") == ""


def test_with_no_acknowledgment_the_verb_refuses_before_the_gate(home, cfg, db):
    _closed(db)
    session.ack_path(cfg).unlink()
    code, refused = drive([*VERB, "1"])
    assert code == int(ExitCode.ACK_REQUIRED), refused
    assert "gate" not in (refused.get("cause") or {}).get("detail", {})


@pytest.mark.real_pink_read
def test_the_next_sync_favorites_offers_the_new_favourite(home, cfg, db):
    """``sync favorites`` hearts every Pink row and every member of All Favorites, unchanged."""
    _closed(db)
    assert "1" not in favorites_cli.read_pink_track_ids(cfg)
    _approved([*VERB, "1", "--date", NOV])
    assert "1" in favorites_cli.read_pink_track_ids(cfg)
    assert "1" in _members_of_source(cfg)


def _members_of_source(cfg) -> frozenset[str]:
    handle = rb_writer.open_db(rb_writer.live_db_path(cfg), unlock=False, cfg=cfg)
    try:
        (row,) = [r for r in handle.get_playlist(Name=SOURCE) if not rb_writer.node_removed(r)]
        return frozenset(_members(handle, row.ID))
    finally:
        rb_writer.close_db(handle)
