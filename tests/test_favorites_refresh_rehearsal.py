"""U1193: ``crate favorites refresh`` on the rehearsal rule.

A membership taken out is a change, so a plan with one is refused until it was
rehearsed on a copy; a plan that only adds, of a proven verb, goes straight to
its gate on a marked handle. A rehearsal is kept under the additions and the
places as well as the gate's digest, which leaves both out (R-788)."""

from __future__ import annotations

import dataclasses
import sqlite3
from contextlib import closing

import pytest

from cratekit.core import rb_writer
from cratekit.core.cause import CratekitError
from cratekit.favorites import refresh_cli
from cratekit.write import genre_favorites
from tests import _rehearsed_acts as acts
from tests.cli_drive import drive
from tests.test_genre_favorites import (
    AFRO,
    DECLARED,
    DEEP,
    FAVORITES,
    VERB,
    _broken_removal,
    _closed,
    _hand_added,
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


def _sql(cfg, statement: str, *params: str | int) -> list[tuple]:
    """One statement run on the live file by hand, as rekordbox or a person would leave it."""
    with closing(sqlite3.connect(cfg.library.db_path)) as conn:
        rows = conn.execute(statement, params).fetchall()
        conn.commit()
    return rows


def _live(cfg, playlist_id: str) -> set[str]:
    return {
        str(row)
        for (row,) in _sql(
            cfg,
            "SELECT ContentID FROM djmdSongPlaylist WHERE PlaylistID = ? AND rb_local_deleted = 0",
            playlist_id,
        )
    }


def _planned(tree) -> tuple[genre_favorites.RefreshPlan, refresh_cli.rehearsed.Reading]:
    """The live plan and what is read beside it, as the verb takes both on one handle."""
    found: list = []
    plan = refresh_cli.planned(
        tree.cfg, DECLARED, tree.registry,
        seen=lambda db, plan: found.append(refresh_cli.beside(db, plan)),
    )
    return plan, found[0]


def _adds_only(tree) -> str:
    """Med holding 1 and 2, All Favorites both, its Favorites holding 1 alone: one add."""
    tree.playlist(DEEP, "Med", "1", "2")
    favorites = str(tree.playlist(DEEP, FAVORITES.display, "1").ID)
    tree.source("1", "2")
    _closed(tree.db)
    return favorites


@pytest.mark.rehearsal_unproven
def test_a_removal_is_refused_unrehearsed_then_rehearsed_then_lands_and_proves(
        tree, cfg, monkeypatch):
    favorites = str(_hand_added(tree).ID)
    _closed(tree.db)
    refused = acts.refused_unrehearsed(cfg, VERB)
    assert acts.shown(refused)["plan writes"] == {"adds": 1, "changes": 1}
    said = acts.rehearsed_untouched(cfg, VERB)
    # Both halves ran on the copy, and the library still holds what it did.
    assert (said["added"], said["removed"], said["changes"]) == (1, 1, 1)
    assert said["changed"] == [f"the row 2 is taken out of {DEEP.display!r}'s {FAVORITES.display!r}"]
    assert _live(cfg, favorites) == {"2"}
    acts.refused_for_other_code(cfg, VERB, monkeypatch)
    acted = acts.lands_and_proves(VERB)
    assert (acted["data"]["totals"]["added"], acted["data"]["totals"]["removed"]) == (1, 1)
    assert _live(cfg, favorites) == {"1"}


def test_a_plan_that_only_adds_of_a_proven_verb_is_skipped_and_written_on_a_marked_handle(
        tree, cfg, monkeypatch):
    favorites = _adds_only(tree)
    marked: list[bool] = []
    real = genre_favorites.apply_refresh

    def watching(cfg, db, plan, **kwargs):
        marked.append(rb_writer.marked_adds_only(db) is not None)
        return real(cfg, db, plan, **kwargs)

    monkeypatch.setattr(genre_favorites, "apply_refresh", watching)
    code, alone = drive([*VERB, "--if-required"])
    assert code == acts.OK and alone["data"]["totals"]["rehearsal"]["verdict"] == "skipped", alone
    assert marked == [], "a skipped rehearsal copies and writes nothing"
    refused = acts.asked(VERB)
    assert acts.verdict(refused) == "skipped"
    assert acts.shown(refused)["plan writes"] == {"adds": 1, "changes": 0}
    code, acted = acts.answered(refused, VERB)
    assert code == acts.OK, acted
    assert marked == [True] and _live(cfg, favorites) == {"1", "2"}


@pytest.mark.rehearsal_unproven
def test_a_plan_that_only_adds_of_an_unproven_verb_is_refused(tree, cfg):
    favorites = _adds_only(tree)
    acts.refused_unrehearsed(cfg, VERB, "session")
    # So --if-required rehearses it, and its live handle would have been marked too.
    code, said = drive([*VERB, "--if-required"])
    assert code == acts.OK and said["data"]["totals"]["rehearsal"]["verdict"] == "rehearsed", said
    assert _live(cfg, favorites) == {"1"}


def test_a_plan_with_a_removal_is_written_on_an_unmarked_handle(tree, cfg):
    favorites = str(_hand_added(tree).ID)
    _closed(tree.db)
    acts.rehearsed(VERB)
    # A marked handle admits no removal, so this lands only on one that is not.
    code, acted = acts.answered(acts.asked(VERB), VERB)
    assert code == acts.OK, acted
    assert _live(cfg, favorites) == {"1"}


def test_an_adds_only_refresh_whose_commit_rewrites_a_row_is_refused_and_rolled_back(
        tree, cfg, monkeypatch):
    favorites = _adds_only(tree)
    real = genre_favorites.apply_refresh

    def rewriting(cfg, db, plan, **kwargs):
        # A defect the classification cannot see: an existing row rewritten.
        db.get_content(ID="3").ColorID = "4"
        return real(cfg, db, plan, **kwargs)

    monkeypatch.setattr(genre_favorites, "apply_refresh", rewriting)
    code, failed = acts.answered(acts.asked(VERB), VERB)
    assert code != acts.OK and failed["cause"]["reason"] == "adds-only-violated", failed
    assert _live(cfg, favorites) == {"1"}
    assert _sql(cfg, "SELECT ColorID FROM djmdContent WHERE ID = '3'") != [("4",)]


def test_a_favorites_made_is_an_add_and_a_held_membership_moved_is_a_change(tree, cfg):
    tree.playlist(AFRO, "High", "3")
    favorites = _adds_only(tree)
    plan, read = _planned(tree)
    # The source holds 1 and 2, so nothing is made for the other folder.
    assert plan.creates == 0 and refresh_cli.classify(plan, read.gaps).adds_only
    _sql(cfg, "UPDATE djmdSongPlaylist SET TrackNo = 4 WHERE PlaylistID = ?", favorites)
    plan, read = _planned(tree)
    classified = refresh_cli.classify(plan, read.gaps)
    assert (classified.adds, classified.changes) == (1, 1)
    assert "moves from place 4 to 1" in classified.changed[0]


def test_a_genre_favorites_the_refresh_makes_is_counted_as_an_add(tree):
    tree.playlist(DEEP, "Med", "1")
    tree.source("1")
    _closed(tree.db)
    plan, read = _planned(tree)
    classified = refresh_cli.classify(plan, read.gaps)
    assert plan.creates == 1 and (classified.adds, classified.changes) == (2, 0)


def test_a_member_taken_out_after_the_rehearsal_makes_it_no_rehearsal_of_the_plan(tree, cfg):
    """The additions grow and the gate's digest stays equal (R-788), so only the key tells."""
    tree.playlist(DEEP, "Med", "1", "2", "3")
    favorites = str(tree.playlist(DEEP, FAVORITES.display, "1", "2", "4").ID)
    tree.source("1", "2", "3")
    _closed(tree.db)
    rehearsal = acts.rehearsed(VERB)
    assert acts.verdict(acts.asked(VERB)) == "equal"
    _sql(
        cfg,
        "UPDATE djmdSongPlaylist SET rb_local_deleted = 1 WHERE PlaylistID = ? AND ContentID = '1'",
        favorites,
    )
    refused = acts.asked(VERB)
    assert acts.shown(refused)["digest"] == rehearsal["data"]["digest"], "the gate's digest is equal"
    assert acts.shown(refused)["adds"] == 2
    assert acts.verdict(refused) == "none"
    code, failed = acts.answered(refused, VERB)
    assert code != acts.OK and failed["cause"]["reason"] == "rehearsal-required", failed
    assert _live(cfg, favorites) == {"2", "4"}


def test_a_position_moved_after_the_rehearsal_makes_it_no_rehearsal_of_the_plan(tree, cfg):
    tree.playlist(DEEP, "Med", "1", "2")
    favorites = str(tree.playlist(DEEP, FAVORITES.display, "1", "2", "4").ID)
    tree.source("1", "2")
    _closed(tree.db)
    rehearsal = acts.rehearsed(VERB)
    for row, place in (("1", 9), ("2", 1), ("1", 2)):
        _sql(
            cfg, "UPDATE djmdSongPlaylist SET TrackNo = ? WHERE PlaylistID = ? AND ContentID = ?",
            place, favorites, row,
        )
    refused = acts.asked(VERB)
    assert acts.shown(refused)["digest"] == rehearsal["data"]["digest"]
    assert acts.verdict(refused) == "none"


def test_every_part_of_the_reading_that_is_written_moves_the_key_and_a_gap_alone_does_not(tree):
    """The additions stand in the key by themselves, not only by the places they come from."""
    _adds_only(tree)
    plan, read = _planned(tree)
    kept = refresh_cli.rehearsed.key(plan, read)
    for moved in ({"adds": ()}, {"places": ()}, {"seats": (("p", 1),)}):
        assert refresh_cli.rehearsed.key(plan, dataclasses.replace(read, **moved)) != kept, moved
    gap = (("p", "1", 4, 1),)
    assert refresh_cli.rehearsed.key(plan, dataclasses.replace(read, gaps=gap)) == kept


def test_a_favorites_the_plan_writes_nothing_to_may_move_and_the_rehearsal_stands(tree, cfg):
    _hand_added(tree)
    tree.playlist(AFRO, "High", "1", "3")
    other = str(tree.playlist(AFRO, FAVORITES.display, "1").ID)
    _closed(tree.db)
    plan, read = _planned(tree)
    assert [one.playlist_id for one in plan.folders if not (one.adds or one.removes)] == [other]
    assert {at for _id, at, _place, _live_row in read.places} == {
        one.playlist_id for one in plan.folders if one.removes
    }
    acts.rehearsed(VERB)
    _sql(cfg, "UPDATE djmdSongPlaylist SET TrackNo = 7 WHERE PlaylistID = ?", other)
    assert acts.verdict(acts.asked(VERB)) == "equal"


def test_the_verb_takes_the_key_again_on_the_handle_that_writes(tree, cfg, monkeypatch):
    favorites = str(_hand_added(tree).ID)
    _closed(tree.db)
    acts.rehearsed(VERB)
    acts.moved_after_the_gate(
        VERB, monkeypatch,
        lambda: _sql(cfg, "UPDATE djmdSongPlaylist SET TrackNo = 6 WHERE PlaylistID = ?", favorites),
    )
    assert _live(cfg, favorites) == {"2"}


def test_a_plan_moved_between_the_gate_and_the_write_is_refused_on_the_write_handle(tree, cfg):
    """The engine compares the digest alone, which an addition that grew leaves equal."""
    favorites = _adds_only(tree)
    rule = refresh_cli.rehearsed.Rule(
        None, cfg, refresh_cli.VERB, classify=refresh_cli.classify, beside=refresh_cli.beside,
        again=lambda cfg, db, _plan: genre_favorites.plan_refresh(cfg, db, DECLARED, tree.registry),
    )
    plan = refresh_cli.planned(cfg, DECLARED, tree.registry, seen=rule.seen)
    _sql(cfg, "UPDATE djmdSongPlaylist SET rb_local_deleted = 1 WHERE PlaylistID = ?", favorites)
    with pytest.raises(CratekitError) as caught:
        refresh_cli.written(cfg, DECLARED, tree.registry, plan, settle=rule.settle)
    assert caught.value.cause.reason == "decision-stale"
    assert "favorites refresh writes are not as its plan read them" in caught.value.cause.message
    assert _live(cfg, favorites) == set()


def test_an_apply_stopped_after_its_additions_plans_again_and_needs_a_new_rehearsal(
        tree, cfg, monkeypatch):
    favorites = str(_hand_added(tree).ID)
    _closed(tree.db)
    acts.rehearsed(VERB)
    with monkeypatch.context() as patched:
        _broken_removal(patched)
        code, stopped = acts.answered(acts.asked(VERB), VERB)
    assert code != acts.OK and "nothing was taken out" in stopped["cause"]["message"], stopped
    assert _live(cfg, favorites) == {"1", "2"}
    refused = acts.asked(VERB)
    assert acts.shown(refused)["plan writes"] == {"adds": 0, "changes": 1}
    code, failed = acts.answered(refused, VERB)
    assert failed["cause"]["reason"] == "rehearsal-required", failed
    acts.rehearsed(VERB)
    code, acted = acts.answered(acts.asked(VERB), VERB)
    assert code == acts.OK, acted
    assert _live(cfg, favorites) == {"1"}


@pytest.mark.rehearsal_unproven
def test_an_apply_that_does_not_read_back_proves_nothing(tree, cfg, monkeypatch):
    from cratekit.intake import rehearsal_rule

    _hand_added(tree)
    _closed(tree.db)
    acts.rehearsed(VERB)
    refused = acts.asked(VERB)
    monkeypatch.setattr(
        rb_writer, "remove_memberships", lambda _db, _playlist, removes: list(removes)
    )
    code, failed = acts.answered(refused, VERB)
    assert code != acts.OK
    assert failed["cause"]["reason"] == "session-committed-unverified", failed
    assert rehearsal_rule.last_proven(refresh_cli.VERB.name) is None


def test_a_rehearsal_whose_removals_fail_keeps_the_reason_and_records_nothing(
        tree, cfg, monkeypatch):
    from cratekit.core.cause import refuse

    favorites = str(_hand_added(tree).ID)
    _closed(tree.db)

    def refusing(*_args, **_kwargs):
        raise refuse("whitelist-violation", "a row nobody named", origin=("test",))

    before = acts.everything(cfg)
    with monkeypatch.context() as patched:
        patched.setattr(rb_writer, "remove_memberships", refusing)
        code, failed = drive([*VERB, "--rehearse"])
    assert code != acts.OK and failed["cause"]["reason"] == "whitelist-violation", failed
    assert "the rehearsal area is kept at" in failed["cause"]["message"]
    assert acts.everything(cfg) == before and _live(cfg, favorites) == {"2"}
    assert acts.verdict(acts.asked(VERB)) == "none"


def test_a_mirror_already_true_rehearses_nothing_and_its_gate_shows_no_requirement(tree, cfg):
    tree.playlist(DEEP, "Med", "1")
    tree.playlist(DEEP, FAVORITES.display, "1")
    tree.source("1")
    _closed(tree.db)
    before = acts.everything(cfg)
    code, said = drive([*VERB, "--rehearse"])
    assert code == acts.OK and said["outcome"] == "no_op", said
    assert [w["code"] for w in said["warnings"]] == [refresh_cli.NOTHING_TO_REFRESH]
    assert "rehearsal" not in said["data"]["totals"] and acts.everything(cfg) == before
    refused = acts.asked(VERB)
    assert not {"plan writes", "rehearsal requirement", "rehearsal_verdict"} & set(acts.shown(refused))
    code, acted = acts.answered(refused, VERB)
    assert code == acts.OK and acted["outcome"] == "no_op", acted
