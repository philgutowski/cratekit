"""R-2689: a set landing that pushes an INBOX playlist down rehearses equal, and lands.

Since U1119 a landing into an INBOX it reorders is a change, so it is
rehearsed. The rehearsal's area holds only the landing's clones and none of
the library's session records, so its plan read a track another landing
brought in as missing (R-1870) and an earlier part's playlist as unrecorded,
and refused ``decision-stale``. The area's plan now reads the live library's
records and files, as the live plan does; everything it writes stays the area's.
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from cratekit.core import config, session
from cratekit.core.exit_codes import ExitCode
from cratekit.intake import batch_name, native, set_playlist
from tests import cutover_fixtures
from tests import test_intake_land_native as land_native
from tests import test_set_inspiration_playlist as inspiration
from tests import test_u135_set_inbox_join as joined
from tests.cli_drive import drive
from tests.test_outbound_workers import _less_work as _less_work  # noqa: PLC0414

FOLDER, NAME, WORDS = inspiration.FOLDER, inspiration.NAME, inspiration.WORDS
_land, _members, _stage = inspiration._land, inspiration._members, inspiration._stage
_owned, _row_ids_by_name, set_job = inspiration._owned, inspiration._row_ids_by_name, inspiration.set_job
_inbox_under, _shown = joined._inbox_under, joined._shown

# The native landing suite's fixtures, on the set suite's machine and seams.
_platform_seams = land_native._platform_seams
_release_process_locks = land_native._release_process_locks
acknowledged, library = land_native.acknowledged, land_native.library
native_library, silence = inspiration.native_library, inspiration.silence
fresh_cache, machine, pinned_day = inspiration.fresh_cache, inspiration.machine, inspiration.pinned_day


def _kept(cfg: config.Config) -> list[tuple[str, str]]:
    """Every committed session record carrying an INBOX or set playlist, by session and key."""
    records, _unreadable = session.scan_log(cfg)
    return sorted(
        (record.session_id, key)
        for record in records
        for key in (native.BATCH_PLAYLIST_KEY, set_playlist.RECORD_KEY)
        if key in record.detail
    )


def _inspiration_playlist(cfg: config.Config, root_id: str) -> str:
    ((playlist_id, *_rest),) = [
        row for row in inspiration._playlists_named(cfg, NAME) if str(row[1]) != root_id
    ]
    return str(playlist_id)


def _held_after_the_job_and_inbox_full(cfg: config.Config, silence: Path) -> str:
    """A set job over Held and New, Held brought in after it ran, and INBOX holding a batch."""
    cutover_fixtures.add_folder(cfg, FOLDER)
    job_id = set_job(cfg, ("Held", "New"))
    # AFTER THE JOB RAN, so its frozen report calls Held missing (R-1870).
    _owned(cfg, silence, "Held", content_id="held-1")
    _stage(cfg, silence, "Loose")
    assert "inbox playlist" not in _shown(["intake", "land"])
    _stage(cfg, silence, "New")
    return job_id


def test_a_set_landing_pushing_inbox_down_with_a_track_landed_after_its_job_rehearses_and_lands(
    native_library, silence
):
    cfg, root_id = native_library
    job_id = _held_after_the_job_and_inbox_full(cfg, silence)
    verb = _land("--set", job_id, *WORDS)
    records = _kept(cfg)
    code, rehearsed = drive([*verb, "--rehearse"])
    assert code == int(ExitCode.OK), rehearsed
    facts = rehearsed["data"]["totals"]["rehearsal"]
    assert facts["landed"] == 1 and facts["refused"] == 0 and facts["area removed"] is True
    # THE AREA'S WRITES STAYED THE AREA'S: no live record of either playlist.
    assert _kept(cfg) == records
    assert inspiration._playlists_named(cfg, NAME) == []
    shown = _shown(verb)
    assert shown["digest"] == rehearsed["data"]["digest"]
    assert "equal to this plan's" in shown["rehearsal"], shown["rehearsal"]
    assert shown["set tracks"] == 2 and shown["set left out"] == 0
    rows = _row_ids_by_name(cfg)
    assert _members(cfg, _inspiration_playlist(cfg, root_id)) == ["held-1", rows["New"]]
    inbox = _inbox_under(cfg, root_id)
    assert inbox[NAME] == ["New"]


def test_without_the_live_reads_the_area_plan_leaves_the_held_track_out_and_refuses(
    native_library, silence, monkeypatch
):
    """The live reads are what make it equal: the area's own reads still refuse, naming the set."""
    cfg, _root_id = native_library
    job_id = _held_after_the_job_and_inbox_full(cfg, silence)
    planned_with: list[str] = []
    real = set_playlist.plan_for_landing

    def own_reads(cfg, *args, records=None, **kwargs):
        planned_with.append(str(cfg.library.music_dir))
        return real(cfg, *args, records=None, **kwargs)

    monkeypatch.setattr(set_playlist, "plan_for_landing", own_reads)
    code, refused = drive([*_land("--set", job_id, *WORDS), "--rehearse"])
    assert code != int(ExitCode.OK)
    assert refused["cause"]["reason"] == "decision-stale"
    assert "set_playlist" in refused["cause"]["message"]
    assert len(set(planned_with)) == 2, "the live and the area's plan were both made"


def test_a_forced_rehearsal_of_a_sets_second_part_joins_the_playlists_its_first_part_recorded(
    native_library, silence, monkeypatch
):
    """The record half: the area plans the join the live records name, INBOX and INSPIRATION both."""
    cfg, root_id = native_library
    cutover_fixtures.add_folder(cfg, FOLDER)
    job_id = set_job(cfg, ("Zebra", "Apple"))
    _stage(cfg, silence, "Zebra")
    _shown(_land("--set", job_id, *WORDS))
    _stage(cfg, silence, "Loose")
    assert "inbox playlist" not in _shown(["intake", "land"])
    monkeypatch.setattr(batch_name, "today", lambda: date(2026, 10, 10))
    _stage(cfg, silence, "Apple")
    verb = [*joined.SECOND, "--set", job_id, *WORDS]
    code, rehearsed = drive([*verb, "--rehearse"])
    assert code == int(ExitCode.OK), rehearsed
    shown = _shown(verb)
    assert "equal to this plan's" in shown["rehearsal"], shown["rehearsal"]
    assert shown["inbox"].startswith("adds to the playlist an earlier landing")
    assert shown["playlist"].startswith("adds to the playlist an earlier write made")
    rows = _row_ids_by_name(cfg)
    assert _inbox_under(cfg, root_id)[NAME] == ["Zebra", "Apple"]
    assert _members(cfg, _inspiration_playlist(cfg, root_id)) == [rows["Zebra"], rows["Apple"]]


# The two sampled guards the table found killing nothing (docs/mutation/r2689.md)


def _set_part_one(cfg: config.Config, silence: Path) -> str:
    """The INSPIRATION folder, a set job over Zebra and Apple, and its first part landed."""
    cutover_fixtures.add_folder(cfg, FOLDER)
    job_id = set_job(cfg, ("Zebra", "Apple"))
    _stage(cfg, silence, "Zebra")
    _shown(_land("--set", job_id, *WORDS))
    return job_id


def test_a_landing_whose_source_never_committed_is_no_record_of_the_sets_inbox_playlist(
    native_library, silence
):
    """E3: only a committed landing names the set's INBOX playlist; a refused one is no memory."""
    cfg, root_id = native_library
    job_id = _set_part_one(cfg, silence)
    with joined._handle(cfg) as handle:
        assert native.recorded_inbox_playlist(cfg, handle, job_id, root_id) is not None
    records, _unreadable = session.scan_log(cfg)
    (kept,) = [one for one in records if native.BATCH_PLAYLIST_KEY in one.detail]
    path = session.log_path(kept.session_id, cfg)
    raw = json.loads(path.read_text())
    raw["sources"] = {key: str(session.SourceState.REFUSED) for key in raw["sources"]}
    path.write_text(json.dumps(raw, indent=2, sort_keys=True) + "\n")
    with joined._handle(cfg) as handle:
        assert native.recorded_inbox_playlist(cfg, handle, job_id, root_id) is None


def test_a_recorded_set_playlist_moved_out_of_its_folder_is_not_the_jobs_playlist(
    native_library, silence
):
    """E5: a set playlist a person moved out of INSPIRATION is no longer the one a landing adds to."""
    cfg, root_id = native_library
    job_id = _set_part_one(cfg, silence)
    playlist_id = _inspiration_playlist(cfg, root_id)
    with joined._handle(cfg) as handle:
        folder_id = str(handle.get_playlist(ID=playlist_id).ParentID)
        assert set_playlist.recorded_playlist(cfg, handle, job_id, folder_id) == (playlist_id, NAME)
    inspiration._sql(cfg, "UPDATE djmdPlaylist SET ParentID = ? WHERE ID = ?", root_id, playlist_id)
    with joined._handle(cfg) as handle:
        assert set_playlist.recorded_playlist(cfg, handle, job_id, folder_id) is None
