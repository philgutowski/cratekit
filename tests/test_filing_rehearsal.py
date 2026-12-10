"""U1096: the filing after a landing and ``crate adopt apply`` join the rehearsal rule.

On the native suite's disposable database with the routing tree cut over, as
``tests/test_intake_land_filing.py`` files. Nothing here names a real volume,
person or track (D1)."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

from cratekit.adopt import collection, filing_rule
from cratekit.core import config, rb_writer
from cratekit.core.exit_codes import ExitCode
from cratekit.intake import filing, land_native, rehearsal
from tests.cli_drive import drive
from tests.test_cutover_cli import _resume
from tests.test_intake_land_filing import DECLARED, _content_id, _file, _homes
from tests.test_intake_land_filing import _platform_seams as _platform_seams
from tests.test_intake_land_filing import _release_process_locks as _release_process_locks
from tests.test_intake_land_filing import acknowledged as acknowledged
from tests.test_intake_land_filing import cfg as cfg
from tests.test_intake_land_filing import library as library
from tests.test_intake_land_filing import machine as machine
from tests.test_intake_land_filing import native_library as native_library
from tests.test_intake_land_filing import silence as silence
from tests.test_intake_land_native import _answered, _execute, _lands, _query, _shown

REQUIRED = land_native.REHEARSAL_REQUIRED
NEXT = ["intake", "land", "--name", "2026-12-09 next"]
ADOPT = ["adopt", "apply"]
ADOPT_GATE = "adopt.apply.approve"


def _tree_playlist(cfg: config.Config, content_id: str) -> str:
    """The one playlist under the routing tree holding ``content_id``."""
    rows = _query(
        cfg, "SELECT playlist.ID FROM djmdSongPlaylist member "
        "JOIN djmdPlaylist playlist ON playlist.ID = member.PlaylistID "
        "JOIN djmdPlaylist folder ON folder.ID = playlist.ParentID "
        "JOIN djmdPlaylist tree ON tree.ID = folder.ParentID "
        "WHERE member.ContentID = ? AND tree.Name = ? AND member.rb_local_deleted = 0",
        content_id, DECLARED.tree.display,
    )
    (playlist,), = rows
    return str(playlist)


def _row(cfg: config.Config, name: str) -> str:
    """The one live content row of the file named ``name``, whichever batch it landed in."""
    ((content_id,),) = _query(
        cfg, "SELECT ID FROM djmdContent WHERE FileNameL = ? AND rb_local_deleted = 0", name
    )
    return str(content_id)


def _members(cfg: config.Config, playlist: str) -> list[tuple]:
    """(membership id, content id, TrackNo) of every live row of one playlist, by TrackNo."""
    return _query(
        cfg, "SELECT ID, ContentID, TrackNo FROM djmdSongPlaylist WHERE PlaylistID = ? "
        f"AND {rb_writer.SOFT_DELETE_COLUMN} = 0 ORDER BY TrackNo, ID", playlist,
    )


def _one_filed_then_gapped(cfg: config.Config, silence: Path, *, gap: bool = True) -> str:
    """One.flac landed and filed, its place made 3 with SQL when ``gap``; answers its tree playlist."""
    _file(cfg, silence, "One.flac", genre="Deep House", energylevel=7)
    acted, _refused = _lands()
    assert acted["data"]["totals"]["filing"] == filing.FILED
    playlist = _tree_playlist(cfg, _content_id(cfg, "One.flac"))
    if gap:
        _execute(cfg, "UPDATE djmdSongPlaylist SET TrackNo = 3 WHERE PlaylistID = ?", playlist)
    return playlist


def _marks(monkeypatch) -> list[bool]:
    """Every adds only mark a handle takes from here on, in order."""
    seen: list[bool] = []
    real = rb_writer.adds_only

    def spied(db, marked):
        seen.append(bool(marked))
        return real(db, marked)

    monkeypatch.setattr(rb_writer, "adds_only", spied)
    return seen


def _areas(cfg: config.Config) -> list[Path]:
    """Every rehearsal area left on the volume or the machine, its records beside them not counted."""
    roots = (rehearsal.volume_root(cfg), rehearsal.local_root())
    return [one for root in roots if root.is_dir() for one in root.iterdir() if one.is_dir()]


# The landing


def test_a_landing_whose_filing_only_adds_is_skipped_and_files_under_the_mark(
    cfg, silence, monkeypatch
):
    playlist = _one_filed_then_gapped(cfg, silence, gap=False)
    _file(cfg, silence, "Two.flac", genre="Deep House", energylevel=7)
    shown = _shown(NEXT)
    assert shown["plan writes"]["changes"] == 0
    assert shown["rehearsal_verdict"]["verdict"] == "skipped"
    seen = _marks(monkeypatch)
    _refused, run_id = _answered(NEXT)
    code, acted = drive(["--run", run_id, *NEXT])
    assert code == int(ExitCode.OK), acted
    assert acted["data"]["totals"]["filing"] == filing.FILED
    # THE LANDING'S HANDLE AND THE FILING'S MEMBERSHIP HANDLE, each marked.
    assert len(seen) >= 2 and all(seen), seen
    two = _row(cfg, "Two.flac")
    assert [row[1:] for row in _members(cfg, playlist)][-1] == (two, 2)
    assert _areas(cfg) == []


def test_a_filing_into_a_gapped_tree_playlist_is_counted_required_and_rehearsed_on_the_copy(
    cfg, silence
):
    playlist = _one_filed_then_gapped(cfg, silence)
    before = _members(cfg, playlist)
    (held, _one, place), = before
    assert place == 3
    _file(cfg, silence, "Two.flac", genre="Deep House", energylevel=7)
    shown = _shown(NEXT)
    assert shown["plan writes"]["changes"] == 1
    assert shown["rehearsal_verdict"]["verdict"] == "none"
    _refused, run_id = _answered(NEXT)
    code, refused = drive(["--run", run_id, *NEXT])
    assert code == int(ExitCode.REFUSED_BY_POLICY), refused
    assert refused["cause"]["reason"] == REQUIRED
    (changed,) = refused["cause"]["detail"]["rehearsal_requirement"]["changed"]
    assert f"the membership {held} already held in the playlist {playlist}" in changed
    assert _members(cfg, playlist) == before

    code, rehearsed = drive([*NEXT, "--rehearse"])
    assert code == int(ExitCode.OK), rehearsed
    facts = rehearsed["data"]["totals"]["rehearsal"]
    # THE COPY FILED WHAT THE LIVE RUN WILL, and nothing live moved.
    assert facts["filing"] == filing.FILED and facts["filing memberships"] == 1, facts
    assert _members(cfg, playlist) == before
    assert _query(cfg, "SELECT COUNT(*) FROM djmdContent WHERE Title LIKE '%Two%'") == [(0,)]

    code, acted = drive(["--run", run_id, *NEXT])
    assert code == int(ExitCode.OK), acted
    assert acted["data"]["totals"]["filing"] == filing.FILED
    after = _members(cfg, playlist)
    assert [row[2] for row in after] == [1, 2] and after[0][0] == held


def test_a_filing_read_as_adds_only_that_renumbers_a_held_row_is_refused_and_the_landing_stands(
    cfg, silence, monkeypatch
):
    """The backstop: the filing's gaps not read, its commit refused by the mark and rolled back."""
    playlist = _one_filed_then_gapped(cfg, silence)
    before = _members(cfg, playlist)
    _file(cfg, silence, "Two.flac", genre="Deep House", energylevel=7)
    monkeypatch.setattr(
        filing_rule, "read", lambda *_a, pairs, **_k: filing_rule.Reading(adds=sum(pairs.values()))
    )
    assert _shown(NEXT)["rehearsal_verdict"]["verdict"] == "skipped"
    _refused, run_id = _answered(NEXT)
    code, acted = drive(["--run", run_id, *NEXT])
    assert code == int(ExitCode.OK), acted
    assert acted["data"]["totals"]["filing"] == filing.NOT_FILED
    (warning,) = [one for one in acted["warnings"] if one["code"] == filing.NOT_FILED_WARNING]
    assert "the plan was classified as adds only" in warning["message"]
    assert "which existed before this run, from place 3 to 1" in warning["message"]
    # THE LANDING STANDS, the filing rolled back whole.
    assert _row(cfg, "Two.flac")
    assert _members(cfg, playlist) == before
    assert _homes(cfg, _row(cfg, "Two.flac")) == set()


def test_a_filing_the_hearts_fill_the_source_for_is_read_as_unknown_and_required():
    """A genre half planned before its source holds a track is a change in words."""
    found = land_native.classify(
        SimpleNamespace(rows=(), favorites=None, gaps=(), filing_unread=("the genre Favorites x",))
    )
    assert found.changes == 1 and found.changed == ("the genre Favorites x",)


# crate adopt apply


def _unfiled_two(cfg: config.Config, silence: Path, *, gap: bool) -> str:
    """One filed (gapped when ``gap``), then Two landed with --land-only; answers One's tree playlist."""
    playlist = _one_filed_then_gapped(cfg, silence, gap=gap)
    _file(cfg, silence, "Two.flac", genre="Deep House", energylevel=7)
    acted, _refused = _lands(verb=[*NEXT, "--land-only"])
    assert "filing" not in acted["data"]["totals"]
    # A PROCESS OF ITS OWN READS THE COLLECTION AFRESH, as every real run is.
    collection.reset_cache()
    return playlist


def _adopt_asked() -> tuple[dict, str]:
    """The gate's screen for ``adopt apply`` and an approval recorded on its run."""
    code, refused = drive(ADOPT)
    assert code == int(ExitCode.DECISION_REQUIRED), refused
    run_id = refused["run_id"]
    decided, envelope = drive(["run", "decide", run_id, ADOPT_GATE, "approve", "--actor", "a-person"])
    assert decided == int(ExitCode.OK), envelope
    return refused["cause"]["detail"]["shown"], run_id


def _queued_and_run(run_id: str) -> dict:
    code, queued = drive(["--run", run_id, *ADOPT])
    assert code == int(ExitCode.OK), queued
    code, resumed = drive(_resume(queued["data"]["job_id"]))
    assert code == int(ExitCode.OK), resumed
    return resumed


def test_adopt_apply_of_an_adds_only_plan_is_skipped_and_files_under_the_mark(
    cfg, silence, monkeypatch
):
    playlist = _unfiled_two(cfg, silence, gap=False)
    shown, run_id = _adopt_asked()
    # Each membership filed is an add, One's already there among them (a wider net).
    assert shown["plan writes"] == {"adds": 2, "changes": 0}
    assert shown["rehearsal_verdict"]["verdict"] == "skipped"
    code, skipped = drive([*ADOPT, "--if-required"])
    assert code == int(ExitCode.OK), skipped
    assert skipped["data"]["progress"]["rehearsal"]["verdict"] == "skipped"
    assert _areas(cfg) == []
    seen = _marks(monkeypatch)
    _queued_and_run(run_id)
    assert seen and all(seen), seen
    assert [row[1:] for row in _members(cfg, playlist)][-1] == (_row(cfg, "Two.flac"), 2)


def test_adopt_apply_into_a_gapped_playlist_is_refused_unrehearsed_then_rehearsed_and_applied(
    cfg, silence
):
    playlist = _unfiled_two(cfg, silence, gap=True)
    before = _members(cfg, playlist)
    (held, _one, _place), = before
    shown, run_id = _adopt_asked()
    assert shown["plan writes"] == {"adds": 2, "changes": 1}
    assert shown["rehearsal_verdict"]["verdict"] == "none"
    code, refused = drive(["--run", run_id, *ADOPT])
    assert code == int(ExitCode.REFUSED_BY_POLICY), refused
    assert refused["cause"]["reason"] == REQUIRED
    assert "crate adopt apply --rehearse" in refused["cause"]["message"]
    assert _members(cfg, playlist) == before

    code, rehearsed = drive([*ADOPT, "--rehearse"])
    assert code == int(ExitCode.OK), rehearsed
    facts = rehearsed["data"]["progress"]["rehearsal"]
    assert facts["memberships"] == 1 and facts["integrity"] == "ok", facts
    # NOTHING LIVE MOVED, and the area is gone.
    assert _members(cfg, playlist) == before
    assert _homes(cfg, _row(cfg, "Two.flac")) == set()
    assert _areas(cfg) == []

    _queued_and_run(run_id)
    after = _members(cfg, playlist)
    assert [row[2] for row in after] == [1, 2] and after[0][0] == held


def test_a_gap_made_after_the_rehearsal_makes_it_no_rehearsal_of_this_plan(cfg, silence):
    playlist = _unfiled_two(cfg, silence, gap=True)
    _shown_first, run_id = _adopt_asked()
    code, rehearsed = drive([*ADOPT, "--rehearse"])
    assert code == int(ExitCode.OK), rehearsed
    _execute(cfg, "UPDATE djmdSongPlaylist SET TrackNo = 5 WHERE PlaylistID = ?", playlist)
    code, refused = drive(["--run", run_id, *ADOPT])
    assert code == int(ExitCode.REFUSED_BY_POLICY), refused
    assert refused["cause"]["reason"] == REQUIRED


def test_the_worker_holds_the_rule_on_a_job_this_verb_queued(cfg, silence, monkeypatch):
    """A gap made after the job was queued is refused by the worker, before anything is written."""
    playlist = _unfiled_two(cfg, silence, gap=False)
    _shown_first, run_id = _adopt_asked()
    code, queued = drive(["--run", run_id, *ADOPT])
    assert code == int(ExitCode.OK), queued
    _execute(cfg, "UPDATE djmdSongPlaylist SET TrackNo = 3 WHERE PlaylistID = ?", playlist)
    before = _members(cfg, playlist)
    code, resumed = drive(_resume(queued["data"]["job_id"]))
    assert code != int(ExitCode.OK), resumed
    assert REQUIRED in json.dumps(resumed["cause"])
    assert _members(cfg, playlist) == before
