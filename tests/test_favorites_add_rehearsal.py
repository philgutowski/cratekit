"""U1094: ``crate favorites add`` on the rehearsal rule.

A plan that only adds (rows already carrying a favourite colour, joining All
Favorites, a month already there and their genre Favorites) goes straight to
its gate, read ``skipped``; Pink on a row that existed, a month made among the
months, or a held membership a commit's closing up moves, is a change and is
rehearsed on a copy first. Both write handles, the placement's and the genre
half's, are marked adds only when the plan is. On a disposable database. D1
applies."""

from __future__ import annotations

import dataclasses

import pytest

from cratekit.core import active_taxonomy
from cratekit.core.exit_codes import ExitCode
from cratekit.favorites import add, add_cli, backfill, placement, spine
from cratekit.write import genre_favorites
from tests.cli_drive import drive
from tests.test_favorites_add import (
    AFRO,
    DEEP,
    FAVORITES,
    GATE,
    NOV,
    PINK_ID,
    SOURCE,
    VERB,
    _closed,
    _codes,
    _colour,
    _colour_of,
    _live,
    _memberships,
    _query,
)
from tests.test_favorites_add import home as home  # noqa: PLC0414
from tests.test_genre_favorites import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_genre_favorites import (
    _release_process_locks as _release_process_locks,  # noqa: PLC0414
)
from tests.test_genre_favorites import cfg as cfg  # noqa: PLC0414
from tests.test_genre_favorites import db as db  # noqa: PLC0414
from tests.test_genre_favorites import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_genre_favorites import library as library  # noqa: PLC0414
from tests.test_genre_favorites import tree as tree  # noqa: PLC0414


def _asked(verb: list[str]) -> dict:
    code, refused = drive(verb)
    assert code == int(ExitCode.DECISION_REQUIRED), refused
    return refused


def _answered(refused: dict, verb: list[str], actor: str = "session") -> tuple[int, dict]:
    run_id = refused["run_id"]
    decided, envelope = drive(["run", "decide", run_id, GATE, "approve", "--actor", actor])
    assert decided == int(ExitCode.OK), envelope
    return drive(["--run", run_id, *verb])


def _kept(digest: str):
    from cratekit.intake import rehearsal

    return rehearsal.latest(verb=add_cli.VERB.name, key={"digest": digest})


def _month(tree, db, folder_id: str, name: str = "2026-11", *rows: str):
    return tree.playlist(DEEP, name, *rows, parent=db.get_playlist(ID=folder_id))


def _adds_only_row(tree, db, folder_id: str) -> list[str]:
    """Row 3, already Pink, its month already made: placing it only adds."""
    _colour(db, "3", PINK_ID)
    _month(tree, db, folder_id)
    _closed(db)
    return [*VERB, "3", "--date", NOV]


def _planned(cfg, ids: list[str]) -> tuple[add.AddPlan, add_cli.Gaps]:
    declared = active_taxonomy.load(cfg)
    source = placement.source_name(declared)
    with spine.handle(cfg) as handle:
        planned = add.plan(
            cfg, handle, source=source, declared=declared, ids=ids, when=add.day(NOV)
        )
        return planned, add_cli.gaps_of(handle, planned)


def _gap(cfg, playlist_name: str, content_id: str, place: int) -> None:
    import sqlite3
    from contextlib import closing

    with closing(sqlite3.connect(cfg.library.db_path)) as conn:
        conn.execute(
            "UPDATE djmdSongPlaylist SET TrackNo = ? WHERE ContentID = ? AND PlaylistID IN "
            "(SELECT ID FROM djmdPlaylist WHERE Name = ? AND Attribute = 0)",
            (place, content_id, playlist_name),
        )
        conn.commit()


def test_an_adds_only_plan_of_a_proven_verb_is_skipped_and_applies_with_no_copy(
        home, tree, cfg, db):
    folder_id, _source_id = home
    verb = _adds_only_row(tree, db, folder_id)
    refused = _asked(verb)
    shown = refused["cause"]["detail"]["shown"]
    # All Favorites, the month, AFRO's Favorites made, and the row in it.
    assert shown["plan writes"] == {"adds": 4, "changes": 0}
    assert shown["rehearsal requirement"].startswith("adds only, not rehearsed")
    assert shown["rehearsal_verdict"]["verdict"] == "skipped"
    before = _memberships(cfg)
    code, acted = _answered(refused, verb)
    assert code == int(ExitCode.OK), acted
    assert "3" in _live(cfg, SOURCE) and _live(cfg, "2026-11", folder_id) == {"3"}
    assert _live(cfg, FAVORITES.display, _afro(cfg)) == {"3"}
    assert before <= _memberships(cfg)
    assert _kept(acted["data"]["digest"]) is None


def _afro(cfg) -> str:
    ((folder,),) = _query(
        cfg, "SELECT ID FROM djmdPlaylist WHERE Name = ? AND Attribute = 1", AFRO.display
    )
    return str(folder)


@pytest.mark.rehearsal_unproven
def test_pink_on_a_row_is_refused_unrehearsed_then_lands_after_its_rehearsal(home, cfg, db):
    from cratekit.intake import rehearsal_rule

    folder_id, _source_id = home
    _closed(db)
    verb = [*VERB, "1", "--date", NOV]
    refused = _asked(verb)
    shown = refused["cause"]["detail"]["shown"]
    assert shown["plan writes"]["changes"] >= 1
    assert shown["rehearsal_verdict"]["verdict"] == "none"
    before = _memberships(cfg)
    code, failed = _answered(refused, verb)
    assert code != int(ExitCode.OK)
    assert failed["cause"]["reason"] == "rehearsal-required", failed
    assert "--rehearse" in failed["cause"]["message"]
    assert _memberships(cfg) == before and _colour_of(cfg, "1") == ""

    code, rehearsed = drive([*verb, "--rehearse"])
    assert code == int(ExitCode.OK), rehearsed
    said = rehearsed["data"]["totals"]["rehearsal"]
    assert (said["hearts placed"], said["colours"], said["genre added"], said["integrity"]) == (
        2, 1, 1, "ok")
    assert add_cli.REHEARSED in _codes(rehearsed)
    # The copy took the favourite; the library did not.
    assert _memberships(cfg) == before and _colour_of(cfg, "1") == ""
    assert _kept(rehearsed["data"]["digest"]) is not None

    refused = _asked(verb)
    assert refused["cause"]["detail"]["shown"]["rehearsal_verdict"]["verdict"] == "equal"
    code, acted = _answered(refused, verb)
    assert code == int(ExitCode.OK), acted
    assert _colour_of(cfg, "1") == PINK_ID and _live(cfg, "2026-11", folder_id) == {"1"}
    proven = rehearsal_rule.last_proven(add_cli.VERB.name)
    assert proven is not None and proven["rehearsal_run"] == rehearsed["run_id"]


def test_if_required_on_an_adds_only_plan_copies_nothing_and_says_skipped(home, tree, cfg, db):
    folder_id, _source_id = home
    verb = _adds_only_row(tree, db, folder_id)
    before = _memberships(cfg)
    code, envelope = drive([*verb, "--rehearse", "--if-required"])
    assert code == int(ExitCode.OK), envelope
    said = envelope["data"]["totals"]["rehearsal"]
    assert said["verdict"] == "skipped" and said["reason"].startswith("adds only")
    assert _kept(envelope["data"]["digest"]) is None
    assert _memberships(cfg) == before
    code, alone = drive([*verb, "--if-required"])
    assert alone["data"]["totals"]["rehearsal"]["verdict"] == "skipped", alone


def test_a_month_made_and_a_recolour_are_each_a_change_in_words(home, cfg, db):
    _closed(db)
    planned, gaps = _planned(cfg, ["1"])
    changed = add_cli.classify(planned, gaps).changed
    assert "the owned row 1 takes the Pink colour" in changed
    assert any("'2026-11' is made among the months" in one for one in changed)


def test_a_gap_in_all_favorites_is_counted_and_requires_a_rehearsal(home, tree, cfg, db):
    folder_id, _source_id = home
    verb = _adds_only_row(tree, db, folder_id)
    _gap(cfg, SOURCE, "2", 4)
    planned, gaps = _planned(cfg, ["3"])
    classified = add_cli.classify(planned, gaps)
    assert classified.changes == 1
    assert "moves from place 4 to 1" in classified.changed[0]
    assert add_cli.rehearsal_digest(planned, gaps) != planned.digest
    refused = _asked(verb)
    assert refused["cause"]["detail"]["shown"]["plan writes"] == {"adds": 4, "changes": 1}
    code, failed = _answered(refused, verb)
    assert failed["cause"]["reason"] == "rehearsal-required", failed
    assert "3" not in _live(cfg, SOURCE)


def test_a_gap_in_a_genre_favorites_the_half_adds_to_is_counted(home, tree, cfg, db):
    folder_id, _source_id = home
    _colour(db, "1", PINK_ID)
    _month(tree, db, folder_id)
    _closed(db)
    _gap(cfg, FAVORITES.display, "2", 3)
    planned, gaps = _planned(cfg, ["1"])
    assert gaps[0] == () and len(gaps[1]) == 1
    classified = add_cli.classify(planned, gaps)
    assert classified.changes == 1 and "moves from place 3 to 1" in classified.changed[0]
    # Without the gap the same plan only adds.
    assert add_cli.classify(planned, ((), ())).adds_only


def test_a_genre_half_that_cannot_be_predicted_is_a_change(home, cfg, db):
    _closed(db)
    planned, gaps = _planned(cfg, ["1"])
    unread = dataclasses.replace(planned, genre_unread="'All Favorites' holds no live track")
    changed = add_cli.classify(unread, gaps).changed
    assert any("planned only after the placement" in one for one in changed)


def test_an_adds_only_placement_whose_commit_rewrites_a_row_is_refused_and_rolled_back(
        home, tree, cfg, db, monkeypatch):
    folder_id, _source_id = home
    verb = _adds_only_row(tree, db, folder_id)
    real = backfill.apply

    def rewriting(cfg, db, approved, **kwargs):
        # A defect the classification cannot see: an existing row rewritten.
        db.get_content(ID="1").Commnt = "rewritten"
        return real(cfg, db, approved, **kwargs)

    monkeypatch.setattr(backfill, "apply", rewriting)
    before = _memberships(cfg)
    code, failed = _answered(_asked(verb), verb)
    assert code != int(ExitCode.OK)
    assert failed["cause"]["reason"] == "adds-only-violated", failed
    assert _memberships(cfg) == before
    assert _query(cfg, "SELECT Commnt FROM djmdContent WHERE ID = '1'") != [("rewritten",)]


def test_an_adds_only_genre_half_whose_commit_rewrites_a_row_is_refused_and_rolled_back(
        home, tree, cfg, db, monkeypatch):
    folder_id, _source_id = home
    verb = _adds_only_row(tree, db, folder_id)
    real = genre_favorites.apply_refresh

    def rewriting(cfg, db, plan, **kwargs):
        db.get_content(ID="1").Commnt = "rewritten"
        return real(cfg, db, plan, **kwargs)

    monkeypatch.setattr(genre_favorites, "apply_refresh", rewriting)
    code, acted = _answered(_asked(verb), verb)
    # The placement stands; the genre half is refused by the writer and said.
    assert code == int(ExitCode.OK), acted
    assert add_cli.GENRE_SKIPPED in _codes(acted)
    skipped = [w for w in acted["warnings"] if w["code"] == add_cli.GENRE_SKIPPED][0]
    assert "was classified as adds only" in skipped["message"]
    assert "rolled back and nothing was written" in skipped["message"]
    assert "3" in _live(cfg, SOURCE)
    assert _query(cfg, "SELECT Commnt FROM djmdContent WHERE ID = '1'") != [("rewritten",)]
    assert _query(
        cfg, "SELECT COUNT(*) FROM djmdPlaylist WHERE Name = ? AND ParentID = ?",
        FAVORITES.display, _afro(cfg),
    ) == [(0,)]


def test_the_rehearsal_s_copy_is_marked_adds_only_as_the_live_handles_are(
        home, tree, cfg, db, monkeypatch):
    from cratekit.intake import rehearsal_rule

    folder_id, _source_id = home
    verb = _adds_only_row(tree, db, folder_id)
    monkeypatch.setattr(rehearsal_rule, "threshold", lambda _cfg: 0)
    real = genre_favorites.apply_refresh

    def rewriting(cfg, db, plan, **kwargs):
        db.get_content(ID="1").Commnt = "rewritten"
        return real(cfg, db, plan, **kwargs)

    monkeypatch.setattr(genre_favorites, "apply_refresh", rewriting)
    code, failed = drive([*verb, "--rehearse"])
    assert code != int(ExitCode.OK)
    assert failed["cause"]["reason"] == "adds-only-violated", failed
    assert "rehearsal area is kept" in failed["cause"]["message"]
    assert "3" not in _live(cfg, SOURCE)


def test_a_rehearsal_with_no_acknowledgment_refuses_before_anything_is_copied(
        home, tree, cfg, db):
    from cratekit.core import session

    folder_id, _source_id = home
    verb = _adds_only_row(tree, db, folder_id)
    session.ack_path(cfg).unlink()
    code, refused = drive([*verb, "--rehearse"])
    assert code == int(ExitCode.ACK_REQUIRED), refused
    assert "rehearsal area" not in refused["cause"]["message"]


@pytest.mark.rehearsal_unproven
def test_a_live_write_whose_genre_half_skipped_proves_nothing(home, cfg, db, monkeypatch):
    from cratekit.intake import rehearsal_rule

    _closed(db)
    verb = [*VERB, "1", "--date", NOV]
    code, rehearsed = drive([*verb, "--rehearse"])
    assert code == int(ExitCode.OK), rehearsed
    skipped = genre_favorites.AdditiveOutcome(skipped="rekordbox came back", cause="rekordbox-open")
    monkeypatch.setattr(genre_favorites, "refresh_additive", lambda *a, **k: skipped)
    code, acted = _answered(_asked(verb), verb)
    assert code == int(ExitCode.OK) and add_cli.GENRE_SKIPPED in _codes(acted), acted
    assert rehearsal_rule.last_proven(add_cli.VERB.name) is None
