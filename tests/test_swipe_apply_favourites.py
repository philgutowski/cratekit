"""U992: ``crate swipe apply`` makes swiped up tracks favourites in the same pass as the removals.

Driven on U991's disposable database with the routing tree cut over and the
favourites home made, behind the one gate the removals use. D1 applies."""

from __future__ import annotations

import dataclasses
import json
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from cratekit.core import rb_writer
from cratekit.core.cause import refuse
from cratekit.core.exit_codes import ExitCode
from cratekit.deletion import run as deletion_run
from cratekit.favorites import backfill, placement
from cratekit.swipe import answers, apply_cli, favourites, plan, store
from cratekit.sync import removed
from tests.cli_drive import drive
from tests.test_genre_favorites import DEEP, FAVORITES, SOURCE, _closed
from tests.test_swipe_apply import (
    VERB,
    _answer,
    _database,
    _file,
    _gated,
    _rows,
    _sized,
    _states,
)
from tests.test_swipe_apply import on as on  # noqa: PLC0414
from tests.test_swipe_plan import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_swipe_plan import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_swipe_plan import cfg as cfg  # noqa: PLC0414
from tests.test_swipe_plan import db as db  # noqa: PLC0414
from tests.test_swipe_plan import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_swipe_plan import library as library  # noqa: PLC0414
from tests.test_swipe_plan import offline as offline  # noqa: PLC0414
from tests.test_swipe_plan import titled as titled  # noqa: PLC0414
from tests.test_swipe_plan import tree as tree  # noqa: PLC0414

APPLIED = (str(answers.State.APPLIED), "")
WAITING = str(answers.State.WAITING)


def _record(tmp_path, cfg, *rows: tuple[str, str, str], ids: str = "a") -> None:
    """Each ``(row, kind, phone time)`` as one phone sent it, in one batch, its ids opening ``ids``."""
    path = tmp_path / "batch.json"
    path.write_text(json.dumps({"version": answers.BATCH_VERSION, "answers": [
        {"phone": "phone-a", "id": f"{ids}{index}", "content_id": row, "artist": "",
         "title": f"track {row}", "location": f"{cfg.library.root}/Music/track {row}.flac",
         "kind": kind, "phone_time": when}
        for index, (row, kind, when) in enumerate(rows)
    ]}), encoding="utf-8")
    code, out = drive(["swipe", "record", str(path)])
    assert code == int(ExitCode.OK), out


def _query(cfg, statement: str, *params) -> list[tuple]:
    with closing(sqlite3.connect(cfg.library.db_path)) as conn:
        return conn.execute(statement, params).fetchall()


def _live(cfg, name: str) -> set[str]:
    """The live members of every live plain playlist of ``name``."""
    return {
        str(one)
        for (one,) in _query(
            cfg,
            "SELECT s.ContentID FROM djmdSongPlaylist s JOIN djmdPlaylist p ON p.ID = s.PlaylistID "
            "WHERE p.Name = ? AND p.Attribute = 0 AND p.rb_local_deleted = 0 "
            "AND s.rb_local_deleted = 0",
            name,
        )
    }


@pytest.fixture
def home(tree, db, on):
    """Rows 1 to 3 in Med, row 3 already in All Favorites and Deep House's Favorites."""
    tree.playlist(DEEP, "Med", "1", "2", "3")
    tree.playlist(DEEP, FAVORITES.display, "3")
    tree.source("3")
    return on


def _ready(db, cfg) -> None:
    _closed(db)
    _sized(cfg)


# The scenarios the brief names


def test_one_pass_removes_one_row_and_favourites_another_under_one_digest(home, db, tmp_path, offline):
    cfg = home
    _ready(db, cfg)
    _record(tmp_path, cfg, ("1", "dislike", "2026-11-20T10:00:00Z"),
            ("2", "favorite", "2026-11-03T22:15:00Z"))
    refused = _gated()
    shown = refused["cause"]["detail"]["shown"]
    assert shown["offered"] == [f" - track 1: {_file(cfg, '1')}"], shown
    assert shown["favourites"] == [f" - track 2: {_file(cfg, '2')} (into 2026-11, {DEEP.display})"]
    rehearsed = shown["rehearsal"]
    assert rehearsed["rehearsed"] is True and rehearsed["removed"] == 1
    assert rehearsed["favourites placed"] == 1 and rehearsed["integrity"] == "ok"
    items = {item["content_id"]: item for item in refused["cause"]["detail"]["shown"]["items"]}
    assert items["1"]["action"] == plan.OFFERED
    assert (items["2"]["action"], items["2"]["month"]) == (favourites.FAVOURITE, "2026-11")
    code, out = _answer(refused)
    assert code == int(ExitCode.OK), out
    assert out["data"]["digest"] == refused["cause"]["detail"]["shown"]["digest"]
    assert out["data"]["totals"][favourites.FAVOURITE] == 1
    assert "1" not in _rows(cfg) and not _file(cfg, "1").exists()
    # Row 2 sits where a heart sits, so the next sync favorites offers it.
    assert _live(cfg, SOURCE) == {"2", "3"}
    assert _live(cfg, "2026-11") == {"2"}
    assert _live(cfg, FAVORITES.display) == {"2", "3"}
    assert _states(cfg) == {"1": APPLIED, "2": APPLIED}
    codes = [w["code"] for w in out["warnings"]]
    assert codes == [apply_cli.APPLIED]
    assert "1 swiped up track(s) made favourites" in out["warnings"][0]["message"]


def test_a_favorite_then_a_later_dislike_removes_the_row_and_favourites_nothing(
    home, db, tmp_path, offline
):
    cfg = home
    _ready(db, cfg)
    _record(tmp_path, cfg, ("1", "favorite", "2026-11-20T10:00:00Z"),
            ("1", "dislike", "2026-11-20T10:05:00Z"))
    code, out = _answer(_gated())
    assert code == int(ExitCode.OK), out
    assert "1" not in _rows(cfg)
    assert _live(cfg, SOURCE) == {"3"} and _live(cfg, "2026-11") == set()


def test_a_dislike_then_a_later_favorite_favourites_the_row_and_removes_nothing(
    home, db, tmp_path, offline
):
    cfg = home
    _ready(db, cfg)
    _record(tmp_path, cfg, ("1", "dislike", "2026-11-20T10:00:00Z"),
            ("1", "favorite", "2026-11-20T10:05:00Z"))
    refused = _gated()
    shown = refused["cause"]["detail"]["shown"]
    assert shown["offered"] == [] and shown["rehearsal"]["removed"] == 0
    code, out = _answer(refused)
    assert code == int(ExitCode.OK), out
    assert "1" in _rows(cfg) and _file(cfg, "1").exists()
    assert _live(cfg, SOURCE) == {"1", "3"} and _live(cfg, "2026-11") == {"1"}


def test_a_favorite_on_a_row_gone_is_no_effect_and_one_not_shown_stays_waiting(
    home, db, tmp_path, offline
):
    cfg = home
    db.get_content(ID="1").Title = "renamed since"
    db.session.commit()
    _ready(db, cfg)
    _record(tmp_path, cfg, ("9", "favorite", "2026-11-20T10:00:00Z"),
            ("1", "favorite", "2026-11-20T10:01:00Z"), ("4", "favorite", "2026-11-20T10:02:00Z"))
    refused = _gated()
    items = {item["content_id"]: item for item in refused["cause"]["detail"]["shown"]["items"]}
    assert (items["9"]["action"], items["9"]["why"]) == (plan.NO_EFFECT, plan.ALREADY_REMOVED)
    assert (items["1"]["action"], items["1"]["why"]) == (plan.LEFT, plan.NOT_SHOWN)
    code, out = _answer(refused)
    assert code == int(ExitCode.OK), out
    states = _states(cfg)
    assert states["9"] == (str(answers.State.NO_EFFECT), plan.ALREADY_REMOVED)
    assert states["1"][0] == WAITING and states["4"] == APPLIED
    assert _live(cfg, SOURCE) == {"3", "4"}


def test_the_source_doubled_refuses_the_whole_pass_with_the_database_byte_identical(
    home, tree, db, tmp_path, offline
):
    cfg = home
    tree.source()
    _ready(db, cfg)
    _record(tmp_path, cfg, ("1", "dislike", "2026-11-20T10:00:00Z"),
            ("2", "favorite", "2026-11-20T10:01:00Z"))
    before = _database(cfg)
    code, out = drive(VERB)
    assert code != int(ExitCode.OK) and code != int(ExitCode.DECISION_REQUIRED), out
    assert out["cause"]["reason"] == placement.SOURCE_MISSING
    assert "1 swiped up track(s) cannot be made favourites" in out["cause"]["message"]
    assert "removal included" in out["cause"]["message"]
    assert _database(cfg) == before and _file(cfg, "1").exists()
    assert {state for state, _ in _states(cfg).values()} == {WAITING}


def test_the_month_is_the_swipes_and_not_the_day_of_the_apply(home, db, tmp_path, offline):
    cfg = home
    _ready(db, cfg)
    _record(tmp_path, cfg, ("2", "favorite", "2026-08-31T23:59:59Z"),
            ("4", "favorite", "2026-09-01T00:00:01+02:00"))
    code, out = _answer(_gated())
    assert code == int(ExitCode.OK), out
    assert _live(cfg, "2026-08") == {"2", "4"}
    months = {name for (name,) in _query(cfg, "SELECT Name FROM djmdPlaylist WHERE rb_local_deleted = 0")
              if name[:4].isdigit()}
    assert months == {"2026-08"}


# What the brief implies


def test_a_pass_stopped_after_its_placement_settles_the_favourite_on_the_next_run(
    home, db, tmp_path, offline, monkeypatch
):
    cfg = home
    _ready(db, cfg)
    _record(tmp_path, cfg, ("1", "dislike", "2026-11-20T10:00:00Z"),
            ("2", "favorite", "2026-11-20T10:01:00Z"))
    refused = _gated()
    real = removed.commit_removal
    def stopped(cfg_, *args, **kwargs):
        """The live removal refuses; the rehearsal's, under its own configuration, runs."""
        if cfg_.library.db_path != cfg.library.db_path:
            return real(cfg_, *args, **kwargs)
        raise refuse("internal-error", "stopped", origin=("tests", "u992"))

    monkeypatch.setattr(removed, "commit_removal", stopped)
    code, out = _answer(refused)
    assert code != int(ExitCode.OK), out
    assert "1 swiped up track(s) placed as favourites" in out["cause"]["message"]
    assert _live(cfg, SOURCE) == {"2", "3"} and "1" in _rows(cfg)
    assert {state for state, _ in _states(cfg).values()} == {WAITING}
    monkeypatch.setattr(removed, "commit_removal", real)
    again = _gated()
    assert again["cause"]["detail"]["shown"]["rehearsal"]["favourites placed"] == 0
    code, out = _answer(again)
    assert code == int(ExitCode.OK), out
    assert _states(cfg) == {"1": APPLIED, "2": APPLIED} and "1" not in _rows(cfg)
    assert _live(cfg, SOURCE) == {"2", "3"}


def test_an_already_placed_favourite_is_settled_with_nothing_written_to_the_library(
    home, db, tmp_path, offline
):
    """Row 2 placed on a first pass and swiped up again: no write, the answer applied."""
    cfg = home
    _ready(db, cfg)
    _record(tmp_path, cfg, ("2", "favorite", "2026-11-20T10:00:00Z"))
    assert _answer(_gated())[0] == int(ExitCode.OK)
    _record(tmp_path, cfg, ("2", "favorite", "2026-11-21T10:00:00Z"), ids="b")
    before = _database(cfg)
    refused = _gated()
    assert refused["cause"]["detail"]["shown"]["rehearsal"]["rehearsed"] is False
    code, out = _answer(refused)
    assert code == int(ExitCode.OK), out
    assert _database(cfg) == before
    assert {state for state, _ in _states(cfg).values()} == {str(answers.State.APPLIED)}


def test_a_favourite_moved_between_the_gate_and_the_write_refuses_with_nothing_written(
    home, db, tmp_path, offline
):
    """The favourite is in the digest: its row renamed after the gate refuses, nothing placed."""
    cfg = home
    _ready(db, cfg)
    _record(tmp_path, cfg, ("1", "dislike", "2026-11-20T10:00:00Z"),
            ("2", "favorite", "2026-11-20T10:01:00Z"))
    refused = _gated()
    with closing(sqlite3.connect(cfg.library.db_path)) as conn:
        conn.execute("UPDATE djmdContent SET Title = 'renamed since' WHERE ID = '2'")
        conn.commit()
    before = _database(cfg)
    code, out = _answer(refused)
    assert out["cause"]["reason"] == "decision-stale", out
    assert _database(cfg) == before and "1" in _rows(cfg)
    assert _live(cfg, SOURCE) == {"3"}
    assert {state for state, _ in _states(cfg).values()} == {WAITING}


# Round one's fixes


def test_a_favorite_on_a_row_marked_removed_is_no_effect(home, db, tmp_path, offline):
    """A row rekordbox marked removed, as a removal leaves it, is not made a favourite."""
    cfg = home
    _ready(db, cfg)
    handle = rb_writer.open_db(Path(cfg.library.db_path), unlock=False, cfg=cfg)
    try:
        mark = deletion_run.plan(cfg, handle, actor="cli").watermark.sequence
    finally:
        rb_writer.close_db(handle)
    with closing(sqlite3.connect(cfg.library.db_path)) as conn:
        conn.execute(
            "UPDATE djmdContent SET rb_local_deleted = 1, rb_local_usn = ? WHERE ID = '2'", (mark + 50,)
        )
        conn.commit()
    _record(tmp_path, cfg, ("2", "favorite", "2026-11-20T10:00:00Z"),
            ("4", "favorite", "2026-11-20T10:01:00Z"))
    code, out = _answer(_gated())
    assert code == int(ExitCode.OK), out
    states = _states(cfg)
    assert states["2"] == (str(answers.State.NO_EFFECT), plan.ALREADY_REMOVED)
    assert states["4"] == APPLIED and _live(cfg, SOURCE) == {"3", "4"}


def test_a_pass_that_only_makes_favourites_asks_no_file_question(
    home, db, tmp_path, offline, monkeypatch
):
    """The deletion pass's check is for a pass that moves a file; a favourites pass moves none."""
    cfg = home
    _ready(db, cfg)
    _record(tmp_path, cfg, ("2", "favorite", "2026-11-20T10:00:00Z"))

    def asked(*_args, **_kwargs):
        raise AssertionError("a pass with no removal asked the deletion pass's check")

    monkeypatch.setattr(deletion_run, "assert_files_answerable", asked)
    refused = _gated()
    assert refused["cause"]["detail"]["shown"]["memberships renumbered"] == 0
    code, out = _answer(refused)
    assert code == int(ExitCode.OK), out
    assert _states(cfg) == {"2": APPLIED}


def test_a_favourite_undone_while_the_pass_runs_is_said_with_its_session(
    home, db, tmp_path, offline, monkeypatch
):
    cfg = home
    _ready(db, cfg)
    _record(tmp_path, cfg, ("2", "favorite", "2026-11-20T10:00:00Z"))
    refused = _gated()
    real = backfill.apply

    def then_undone(cfg_, *args, **kwargs):
        done = real(cfg_, *args, **kwargs)
        if cfg_.library.db_path == cfg.library.db_path:
            _record(tmp_path, cfg, ("2", "undo", "2026-11-20T10:00:05Z"), ids="u")
        return done

    monkeypatch.setattr(backfill, "apply", then_undone)
    code, out = _answer(refused)
    assert code == int(ExitCode.OK), out
    with store.open_store(cfg) as held:
        (favorite,) = [one for one in store.history(held) if one.answer.kind is answers.Kind.FAVORITE]
    assert favorite.state is answers.State.NO_EFFECT
    said = [w["message"] for w in out["warnings"] if w["code"] == apply_cli.UNDONE]
    assert len(said) == 1 and "undone on the phone while the pass ran" in said[0]
    assert "A restore of session" in said[0]


def test_the_gate_asks_about_favourites_too():
    from cratekit.cli import registry

    entry = registry.entry("swipe.apply")
    (gate,) = [one for one in entry.gates if one.name == apply_cli.CONFIRM_GATE]
    assert "favourites" in gate.prompt and "favourite" in entry.summary


def test_the_renumbered_count_says_it_is_read_before_the_favourites_are_placed(
    home, db, tmp_path, offline
):
    """Row 3, in All Favorites, leaves; row 2 is placed after it first, so the pass renumbers one more."""
    cfg = home
    _ready(db, cfg)
    _record(tmp_path, cfg, ("3", "dislike", "2026-11-20T10:00:00Z"),
            ("2", "favorite", "2026-11-20T10:01:00Z"))
    shown = _gated()["cause"]["detail"]["shown"]
    said = shown["memberships renumbered"]
    assert isinstance(said, str) and said.endswith("before the favourites are placed; the rehearsal's count is the pass's")
    assert shown["rehearsal"]["memberships renumbered"] == int(said.split()[0]) + 1


# The mutation table's zeros, each given the test that kills it


def test_a_second_run_after_a_favourite_is_applied_opens_no_database(
    home, db, tmp_path, offline, monkeypatch
):
    """An applied favorite is not waiting work, so the gate is not asked about it again."""
    cfg = home
    _ready(db, cfg)
    _record(tmp_path, cfg, ("2", "favorite", "2026-11-20T10:00:00Z"))
    assert _answer(_gated())[0] == int(ExitCode.OK)

    def opened(*_args, **_kwargs):
        raise AssertionError("a run with nothing waiting opened the database")

    monkeypatch.setattr(rb_writer, "read_only_copy", opened)
    code, out = drive(VERB)
    assert code == int(ExitCode.OK) and out["outcome"] == "no_op", out


def test_a_month_made_between_the_gate_and_the_write_refuses(home, db, tmp_path, offline):
    """The placement's own identity is in the digest: a month playlist made beside All Favorites
    after the gate moves the plan, and nothing is placed into it."""
    cfg = home
    _ready(db, cfg)
    _record(tmp_path, cfg, ("2", "favorite", "2026-11-20T10:00:00Z"))
    refused = _gated()
    assert refused["cause"]["detail"]["shown"]["month playlists to create"] == ["2026-11"]
    handle = rb_writer.open_db(Path(cfg.library.db_path), unlock=False, cfg=cfg)
    try:
        (source,) = [one for one in handle.get_playlist(Name=SOURCE) if not rb_writer.node_removed(one)]
        handle.create_playlist("2026-11", parent=handle.get_playlist(ID=source.ParentID))
        handle.session.commit()
    finally:
        rb_writer.close_db(handle)
    before = _database(cfg)
    code, out = _answer(refused)
    assert out["cause"]["reason"] == "decision-stale", out
    assert _database(cfg) == before and _live(cfg, "2026-11") == set()
    assert _states(cfg) == {"2": (WAITING, "")}


def test_a_placement_that_does_not_read_back_stops_before_any_row_leaves(
    home, db, tmp_path, offline, monkeypatch
):
    cfg = home
    _ready(db, cfg)
    _record(tmp_path, cfg, ("1", "dislike", "2026-11-20T10:00:00Z"),
            ("2", "favorite", "2026-11-20T10:01:00Z"))
    refused = _gated()
    real = backfill.apply

    def unread(cfg_, *args, **kwargs):
        done = real(cfg_, *args, **kwargs)
        if cfg_.library.db_path != cfg.library.db_path:
            return done
        return dataclasses.replace(done, disagreements=("'All Favorites' lacks 1 row(s): 2",))

    monkeypatch.setattr(backfill, "apply", unread)
    code, out = _answer(refused)
    assert out["cause"]["reason"] == "session-committed-unverified", out
    assert "1" in _rows(cfg) and _file(cfg, "1").exists()
    assert {state for state, _ in _states(cfg).values()} == {WAITING}


def test_a_track_the_deal_shows_as_a_favourite_plans_nothing_when_swiped_up_again(
    home, db, tmp_path, offline
):
    """U1063. Row 2, placed by a first pass, deals as a favourite, and a second swipe up
    of it plans no write: the phone's highlighted button never asks for a second placement."""
    from cratekit.core import active_taxonomy
    from cratekit.swipe import deal_cli

    cfg = home
    _ready(db, cfg)
    _record(tmp_path, cfg, ("2", "favorite", "2026-11-20T10:00:00Z"))
    assert _answer(_gated())[0] == int(ExitCode.OK)
    items, _left = deal_cli.deal_items(cfg, "phone-b", count=10, playlist=None, seed=1)
    flags = {item["content_id"]: item["favorite"] for item in items}
    assert flags["2"] is True and flags["1"] is False
    _record(tmp_path, cfg, ("2", "favorite", "2026-11-21T10:00:00Z"), ids="b")
    with store.open_store(cfg) as held:
        waiting = favourites.waiting(store.history(held))
    with rb_writer.read_only_copy(rb_writer.live_db_path(cfg), cfg=cfg) as copy:
        planned = favourites.plan_favourites(
            cfg, copy, declared=active_taxonomy.load(cfg), favourites=waiting)
    assert [one.content_id for one in planned.placed] == ["2"]
    assert planned.writes is False and planned.added is not None and planned.added.writes is False
