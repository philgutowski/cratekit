"""``crate intake inspiration`` on the rehearsal rule (U1180).

A set playlist that only adds goes to its gate ``skipped``; one unproven, over
the threshold, or whose playlist's gaps its commit would close is refused until
``--rehearse`` wrote it on a copy.
"""

from __future__ import annotations

import shlex

import pytest

from cratekit.core import config, rb_writer, session
from cratekit.core.exit_codes import ExitCode
from cratekit.intake import (
    inspiration_cli,
    rehearsal,
    rehearsal_rule,
    rehearsal_verbs,
    set_playlist,
)
from tests import _rehearse_witness
from tests import test_set_inspiration_playlist as sets
from tests.cli_drive import drive
from tests.test_inbox_rotate import _handle
from tests.test_set_inspiration_playlist import APPROVE, NAME, WORDS, _inspiration

# The set playlist suite's fixtures, bound so pytest finds them here.
_platform_seams = sets._platform_seams
_release_process_locks = sets._release_process_locks
acknowledged, library, machine = sets.acknowledged, sets.library, sets.machine
native_library, silence = sets.native_library, sets.silence
pinned_day, fresh_cache = sets.pinned_day, sets.fresh_cache


@pytest.fixture
def held(native_library, silence) -> tuple[config.Config, list[str]]:
    """A set of three tracks, every one owned: the config and the verb that backfills it."""
    cfg = sets._with_folder(native_library)
    for title in ("One", "Two", "Three"):
        sets._owned(cfg, silence, title, content_id=f"held-{title}")
    return cfg, _inspiration(sets.set_job(cfg, ("One", "Two", "Three")), *WORDS)


def _command(verb: list[str]) -> str:
    return shlex.join(["crate", *verb, "--rehearse"])


def _rehearsed(verb: list[str], *flags: str) -> dict:
    code, done = drive([*verb, *(flags or ("--rehearse",))])
    assert code == int(ExitCode.OK), done
    return done


def _applied(verb: list[str]) -> tuple[dict, dict]:
    code, acted, shown = _rehearse_witness.answered(verb, APPROVE)
    assert code == int(ExitCode.OK), acted
    return acted, shown


def _uncopied(monkeypatch) -> None:
    def copied(*_args, **_kwargs):
        raise AssertionError("a copy was made")

    monkeypatch.setattr(rehearsal, "open_area", copied)


def _members(cfg: config.Config) -> list[str]:
    return sets._members(cfg, sets._set_playlist_id(cfg))


def _one_removed_from_the_middle(cfg: config.Config) -> str:
    """The playlist written, then the row between the other two taken out of it."""
    playlist_id = sets._set_playlist_id(cfg)
    sets._sql(
        cfg, "DELETE FROM djmdSongPlaylist WHERE PlaylistID = ? AND ContentID = 'held-Two'",
        playlist_id,
    )
    return playlist_id


def test_a_proven_set_playlist_that_only_adds_is_skipped_and_applied_with_no_copy(
    held, monkeypatch
):
    cfg, verb = held
    _uncopied(monkeypatch)
    said = _rehearsed(verb, "--if-required")["data"]["totals"]["rehearsal"]
    assert (said["verdict"], said["required"]) == (rehearsal_verbs.VERDICT_SKIPPED, False)
    acted, shown = _applied(verb)
    # The three rows and the playlist it makes; the folder was there.
    assert shown["plan writes"] == {"adds": 4, "changes": 0}
    assert shown["rehearsal_verdict"]["verdict"] == rehearsal_verbs.VERDICT_SKIPPED
    assert _members(cfg) == ["held-One", "held-Two", "held-Three"]
    assert acted["data"]["totals"]["read back"] == 3


def test_a_folder_the_write_makes_is_counted_an_add(native_library, silence):
    cfg, _root = native_library
    sets._owned(cfg, silence, "One", content_id="held-One")
    verb = _inspiration(sets.set_job(cfg, ("One",)), *WORDS)
    _acted, shown = _applied(verb)
    assert shown["plan writes"] == {"adds": 3, "changes": 0}


@pytest.mark.rehearsal_unproven
def test_an_unproven_set_playlist_is_refused_until_rehearsed_then_applied_and_proven(held):
    """THE COPY IS GIVEN THE LIVE RECORDS AND FILES, so it plans the same digest."""
    cfg, verb = held
    _rehearse_witness.refused_unrehearsed(
        _rehearse_witness.answered(verb, APPROVE), _command(verb)
    )
    assert sets._under_folder(cfg) == [] and not sets._set_records(cfg)

    live, music = _rehearse_witness.live(cfg), _rehearse_witness.music(cfg)
    done = _rehearsed(verb)
    assert _rehearse_witness.live(cfg) == live and _rehearse_witness.music(cfg) == music
    assert _rehearse_witness.areas_left(cfg) == []
    said = done["data"]["totals"]["rehearsal"]
    assert (said["verdict"], said["integrity"]) == ("rehearsed", "ok")
    assert (said["playlist"], said["added"], said["read_back"]) == (NAME, 3, 3)
    assert inspiration_cli.REHEARSED in sets._codes(done)
    assert sets._under_folder(cfg) == []

    _acted, shown = _applied(verb)
    assert shown["rehearsal_verdict"]["verdict"] == rehearsal_verbs.VERDICT_EQUAL
    assert _members(cfg) == ["held-One", "held-Two", "held-Three"]
    proven = rehearsal_rule.last_proven("intake inspiration")
    assert proven is not None and proven["rehearsal_run"] == done["run_id"]


def test_a_set_playlist_over_the_threshold_is_refused_until_rehearsed(held, monkeypatch):
    cfg, verb = held
    monkeypatch.setattr(rehearsal_rule, "threshold", lambda _cfg: 3)
    _rehearse_witness.refused_unrehearsed(
        _rehearse_witness.answered(verb, APPROVE), _command(verb)
    )
    _rehearsed(verb, "--if-required")
    _applied(verb)
    assert len(_members(cfg)) == 3


def test_a_row_added_to_a_gapped_playlist_is_a_change_and_refused_until_rehearsed(held):
    """The playlist's own earlier record is read live, so the copy finds the same one."""
    cfg, verb = held
    _applied(verb)
    playlist_id = _one_removed_from_the_middle(cfg)
    outcome = _rehearse_witness.answered(verb, APPROVE)
    _rehearse_witness.refused_unrehearsed(outcome, _command(verb))
    assert outcome[2]["plan writes"] == {"adds": 1, "changes": 1}
    said = _rehearsed(verb, "--if-required")["data"]["totals"]["rehearsal"]
    assert said["verdict"] == "rehearsed" and said["added"] == 1
    assert f"in the playlist {playlist_id} moves from place 3 to 2" in said["changed"][0]
    # Not marked adds only, so the commit may close the gap it was shown closing.
    _applied(verb)
    assert _members(cfg) == ["held-One", "held-Three", "held-Two"]


def test_another_row_lacked_is_another_rehearsal(held, monkeypatch):
    """As many adds and no gap, but a row the rehearsal never added."""
    cfg, verb = held
    _applied(verb)
    playlist_id = sets._set_playlist_id(cfg)
    monkeypatch.setattr(rehearsal_rule, "threshold", lambda _cfg: 0)

    def holding(*kept: str) -> None:
        sets._sql(cfg, "DELETE FROM djmdSongPlaylist WHERE PlaylistID = ?", playlist_id)
        with _handle(cfg) as handle:
            rb_writer.add_memberships(handle, handle.get_playlist(ID=playlist_id), list(kept))
            handle.session.commit()

    holding("held-One", "held-Two")
    _rehearsed(verb)
    holding("held-One", "held-Three")
    _rehearse_witness.refused_unrehearsed(
        _rehearse_witness.answered(verb, APPROVE), _command(verb)
    )
    assert _members(cfg) == ["held-One", "held-Three"]


def test_a_gap_opened_after_the_rehearsal_makes_it_no_rehearsal_of_the_playlist(held):
    cfg, verb = held
    _applied(verb)
    playlist_id = sets._set_playlist_id(cfg)
    sets._sql(
        cfg, "DELETE FROM djmdSongPlaylist WHERE PlaylistID = ? AND ContentID = 'held-Three'",
        playlist_id,
    )
    _rehearsed(verb)
    sets._sql(
        cfg, "UPDATE djmdSongPlaylist SET TrackNo = 7 WHERE PlaylistID = ? AND TrackNo = 2",
        playlist_id,
    )
    outcome = _rehearse_witness.answered(verb, APPROVE)
    _rehearse_witness.refused_unrehearsed(outcome, _command(verb))
    assert outcome[2]["plan writes"] == {"adds": 1, "changes": 1}
    assert _members(cfg) == ["held-One", "held-Two"]


def test_a_playlist_no_record_of_the_set_names_is_found_by_name_and_its_gaps_counted(held):
    """Another job over the same set finds the playlist the write would add to."""
    cfg, verb = held
    _applied(verb)
    playlist_id = _one_removed_from_the_middle(cfg)
    again = _inspiration(sets.set_job(cfg, ("One", "Two", "Three")), *WORDS)
    outcome = _rehearse_witness.answered(again, APPROVE)
    _rehearse_witness.refused_unrehearsed(outcome, _command(again))
    assert outcome[2]["plan writes"] == {"adds": 1, "changes": 1}
    _rehearsed(again)
    _applied(again)
    assert sets._set_playlist_id(cfg) == playlist_id and len(_members(cfg)) == 3


def test_a_plan_that_adds_nothing_is_written_on_a_handle_marked_adds_only(held, monkeypatch):
    cfg, verb = held
    _applied(verb)
    marked: list[bool] = []
    real = inspiration_cli.written

    def written(*args, adds_only: bool, **kwargs):
        marked.append(adds_only)
        return real(*args, adds_only=adds_only, **kwargs)

    monkeypatch.setattr(inspiration_cli, "written", written)
    _applied(verb)
    assert marked == [True]


def test_a_gap_in_a_playlist_that_lacks_nothing_is_no_change_and_is_left(held, monkeypatch):
    """NOTHING IS ADDED, so nothing is committed there and the rule judges nothing."""
    cfg, verb = held
    _applied(verb)
    playlist_id = sets._set_playlist_id(cfg)
    sets._sql(cfg, "UPDATE djmdSongPlaylist SET TrackNo = 9 WHERE PlaylistID = ? AND TrackNo = 3",
              playlist_id)
    _uncopied(monkeypatch)
    assert _rehearsed(verb)["outcome"] == "no_op"
    acted, shown = _applied(verb)
    assert "plan writes" not in shown and acted["data"]["totals"]["added"] == 0
    places = sets._query(
        cfg, "SELECT TrackNo FROM djmdSongPlaylist WHERE PlaylistID = ? ORDER BY TrackNo",
        playlist_id,
    )
    assert [int(row[0]) for row in places] == [1, 2, 9]


def test_an_adds_only_set_playlist_whose_commit_rewrites_a_row_is_refused_and_rolled_back(
    held, monkeypatch
):
    cfg, verb = held
    real = set_playlist.apply_alone

    def rewriting(cfg, db, plan, **kwargs):
        # A defect the classification cannot see: an existing row rewritten.
        db.get_content(ID="held-One").ColorID = "4"
        return real(cfg, db, plan, **kwargs)

    monkeypatch.setattr(set_playlist, "apply_alone", rewriting)
    code, failed, _shown = _rehearse_witness.answered(verb, APPROVE)
    assert code != int(ExitCode.OK)
    assert failed["cause"]["reason"] == "adds-only-violated", failed
    assert sets._under_folder(cfg) == []


def test_a_set_with_nothing_owned_rehearses_nothing_and_asks_as_before(
    native_library, monkeypatch
):
    cfg = sets._with_folder(native_library)
    verb = _inspiration(sets.set_job(cfg, ("Four",)), *WORDS)
    _uncopied(monkeypatch)
    done = _rehearsed(verb)
    assert done["outcome"] == "no_op" and inspiration_cli.NOTHING in sets._codes(done)
    assert done["data"]["totals"]["rehearsal"]["verdict"] == rehearsal_verbs.VERDICT_SKIPPED
    acted, shown = _applied(verb)
    assert acted["outcome"] == "no_op" and "plan writes" not in shown


def test_a_rehearsal_with_no_acknowledgment_refuses_before_a_copy(held, monkeypatch):
    cfg, verb = held
    _uncopied(monkeypatch)
    session.ack_path(cfg).unlink()
    code, refused = drive([*verb, "--rehearse"])
    assert code == int(ExitCode.ACK_REQUIRED), refused
