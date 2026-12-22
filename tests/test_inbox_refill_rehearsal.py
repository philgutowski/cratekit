"""``crate inbox refill`` on the rehearsal rule (U1180).

A refill that only adds goes to its gate ``skipped``; one unproven, over the
threshold, or whose playlist's gaps its commit would close is refused until
``--rehearse`` wrote it on a copy.
"""

from __future__ import annotations

import pytest

from cratekit.core import config, rb_writer, session
from cratekit.core.exit_codes import ExitCode
from cratekit.intake import refill, refill_cli, rehearsal, rehearsal_rule, rehearsal_verbs
from tests import _rehearse_witness
from tests.cli_drive import drive
from tests.test_inbox_refill import (
    GATE,
    INBOX_NAME,
    _five_landed_and_emptied,
    _live_members,
    _playlist_id,
    _refill,
    _refills,
    _sql,
)
from tests.test_inbox_refill import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_inbox_refill import (
    _release_process_locks as _release_process_locks,  # noqa: PLC0414
)
from tests.test_inbox_refill import acknowledged as acknowledged  # noqa: PLC0414
from tests.test_inbox_refill import library as library  # noqa: PLC0414
from tests.test_inbox_refill import machine as machine  # noqa: PLC0414
from tests.test_inbox_refill import native_library as native_library  # noqa: PLC0414
from tests.test_inbox_refill import pinned_day as pinned_day  # noqa: PLC0414
from tests.test_inbox_refill import silence as silence  # noqa: PLC0414
from tests.test_inbox_rotate import _handle
from tests.test_intake_land_native import _query

FIVE = ["Held1", "New1", "Held2", "New2", "Held3"]
COMMAND = " ".join(["crate", *_refill(), "--rehearse"])


@pytest.fixture
def bare(native_library, silence) -> tuple[config.Config, str]:
    """The pass's playlist holding no row at all, so its refill only adds."""
    cfg, _root = native_library
    playlist_id = _five_landed_and_emptied(cfg, silence)
    _sql(cfg, "DELETE FROM djmdSongPlaylist WHERE PlaylistID = ?", playlist_id)
    return cfg, playlist_id


def _rehearsed(*flags: str) -> dict:
    code, done = drive([*_refill(), *(flags or ("--rehearse",))])
    assert code == int(ExitCode.OK), done
    return done


def _applied() -> tuple[dict, dict]:
    code, acted, shown = _rehearse_witness.answered(_refill(), GATE)
    assert code == int(ExitCode.OK), acted
    return acted, shown


def _uncopied(monkeypatch) -> None:
    def copied(*_args, **_kwargs):
        raise AssertionError("a copy was made")

    monkeypatch.setattr(rehearsal, "open_area", copied)


def test_a_proven_refill_that_only_adds_is_skipped_and_applied_with_no_copy(bare, monkeypatch):
    cfg, playlist_id = bare
    _uncopied(monkeypatch)
    said = _rehearsed("--if-required")["data"]["totals"]["rehearsal"]
    assert (said["verdict"], said["required"]) == (rehearsal_verbs.VERDICT_SKIPPED, False)
    acted, shown = _applied()
    assert shown["plan writes"] == {"adds": 5, "changes": 0}
    assert shown["rehearsal_verdict"]["verdict"] == rehearsal_verbs.VERDICT_SKIPPED
    assert _live_members(cfg, playlist_id) == FIVE
    assert acted["data"]["totals"]["read back"] == 5


@pytest.mark.rehearsal_unproven
def test_an_unproven_refill_is_refused_until_rehearsed_then_applied_and_proven(bare):
    """THE COPY IS GIVEN THE LIVE JOBS, RECORDS AND FILES, so it plans the same digest."""
    cfg, playlist_id = bare
    _rehearse_witness.refused_unrehearsed(
        _rehearse_witness.answered(_refill(), GATE), COMMAND
    )
    assert _live_members(cfg, playlist_id) == []

    live, music = _rehearse_witness.live(cfg), _rehearse_witness.music(cfg)
    done = _rehearsed()
    assert _rehearse_witness.live(cfg) == live and _rehearse_witness.music(cfg) == music
    assert _rehearse_witness.areas_left(cfg) == []
    said = done["data"]["totals"]["rehearsal"]
    assert (said["verdict"], said["integrity"]) == ("rehearsed", "ok")
    assert (said["added"], said["playlists"]) == (5, 1)
    assert refill_cli.REHEARSED in [one["code"] for one in done["warnings"]]
    assert _live_members(cfg, playlist_id) == [] and not _refills(cfg)

    acted, shown = _applied()
    assert shown["rehearsal_verdict"]["verdict"] == rehearsal_verbs.VERDICT_EQUAL
    assert _live_members(cfg, playlist_id) == FIVE
    proven = rehearsal_rule.last_proven("inbox refill")
    assert proven is not None and proven["rehearsal_run"] == done["run_id"]


def test_a_refill_over_the_threshold_is_refused_until_rehearsed(bare, monkeypatch):
    cfg, playlist_id = bare
    monkeypatch.setattr(rehearsal_rule, "threshold", lambda _cfg: 4)
    _rehearse_witness.refused_unrehearsed(
        _rehearse_witness.answered(_refill(), GATE), COMMAND
    )
    assert _live_members(cfg, playlist_id) == []
    _rehearsed("--if-required")
    _applied()
    assert _live_members(cfg, playlist_id) == FIVE


def test_a_refill_whose_playlist_has_a_gap_is_a_change_and_refused_until_rehearsed(
    native_library, silence
):
    """A MEMBERSHIP HELD THAT THE COMMIT RENUMBERS is a change, removed rows' too."""
    cfg, _root = native_library
    playlist_id = _five_landed_and_emptied(cfg, silence)
    _sql(cfg, "DELETE FROM djmdSongPlaylist WHERE PlaylistID = ? AND TrackNo <> 5", playlist_id)
    outcome = _rehearse_witness.answered(_refill(), GATE)
    _rehearse_witness.refused_unrehearsed(outcome, COMMAND)
    assert outcome[2]["plan writes"] == {"adds": 5, "changes": 1}
    assert _live_members(cfg, playlist_id) == []
    said = _rehearsed("--if-required")["data"]["totals"]["rehearsal"]
    assert said["verdict"] == "rehearsed"
    assert f"already held in the playlist {playlist_id} moves from place 5 to 0" in said["changed"][0]
    # Not marked adds only, so the commit may close the gap it was shown closing.
    _applied()
    assert _live_members(cfg, playlist_id) == FIVE


def test_a_gap_opened_after_the_rehearsal_makes_it_no_rehearsal_of_the_refill(bare):
    """THE GATE'S DIGEST SAYS NO GAP, so the rehearsal is kept under the gaps too."""
    cfg, playlist_id = bare
    with _handle(cfg) as handle:
        ((other,),) = _query(cfg, "SELECT MIN(ID) FROM djmdContent WHERE rb_local_deleted = 1")
        rb_writer.add_memberships(handle, handle.get_playlist(ID=playlist_id), [str(other)])
        handle.session.commit()
    first = _rehearsed()["data"]["totals"]["rehearsal"]
    assert (first["adds"], first["changes"]) == (5, 0)
    # A person takes it out in rekordbox: marked removed, its place kept.
    _sql(cfg, "UPDATE djmdSongPlaylist SET rb_local_deleted = 1 WHERE PlaylistID = ?", playlist_id)
    outcome = _rehearse_witness.answered(_refill(), GATE)
    _rehearse_witness.refused_unrehearsed(outcome, COMMAND)
    assert outcome[2]["plan writes"] == {"adds": 5, "changes": 1}
    assert _live_members(cfg, playlist_id) == []
    _rehearsed()
    _applied()
    assert _live_members(cfg, playlist_id) == FIVE


def test_an_adds_only_refill_whose_commit_rewrites_a_row_is_refused_and_rolled_back(
    bare, monkeypatch
):
    cfg, playlist_id = bare
    real = refill.apply_refill

    def rewriting(cfg, db, plan, **kwargs):
        # A defect the classification cannot see: an existing row rewritten.
        next(iter(db.get_content())).ColorID = "4"
        return real(cfg, db, plan, **kwargs)

    monkeypatch.setattr(refill, "apply_refill", rewriting)
    code, failed, _shown = _rehearse_witness.answered(_refill(), GATE)
    assert code != int(ExitCode.OK)
    assert failed["cause"]["reason"] == "adds-only-violated", failed
    assert _live_members(cfg, playlist_id) == []


def test_a_refill_with_nothing_to_add_rehearses_nothing_and_asks_as_before(bare, monkeypatch):
    cfg, _playlist = bare
    _applied()
    _uncopied(monkeypatch)
    done = _rehearsed()
    assert done["outcome"] == "no_op"
    assert done["data"]["totals"]["rehearsal"]["verdict"] == rehearsal_verbs.VERDICT_SKIPPED
    assert refill_cli.NOTHING in [one["code"] for one in done["warnings"]]
    acted, shown = _applied()
    assert acted["outcome"] == "no_op" and "plan writes" not in shown


def _declared(cfg: config.Config):
    from cratekit.core import active_taxonomy

    return active_taxonomy.load(cfg)


def test_a_rehearsal_with_no_acknowledgment_refuses_before_a_copy(bare, monkeypatch):
    cfg, _playlist = bare
    _uncopied(monkeypatch)
    session.ack_path(cfg).unlink()
    code, refused = drive([*_refill(), "--rehearse"])
    assert code == int(ExitCode.ACK_REQUIRED), refused


def test_the_emptied_playlist_of_a_sitting_reads_as_changes(native_library, silence):
    cfg, _root = native_library
    _five_landed_and_emptied(cfg, silence)
    assert _playlist_id(cfg, INBOX_NAME)
    plan = refill_cli.planned(cfg, _declared(cfg), _refill()[-1])
    classified = refill_cli.classify(plan)
    assert classified is not None and classified.changes == 5 and not classified.adds_only
