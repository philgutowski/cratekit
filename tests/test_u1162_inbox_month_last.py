"""U1162: a batch's INBOX playlist reads ``<source> <mon yy>``; its folder keeps the date first.

The folder under the music folder is still ``<date> <source>``, U110's name, so
filing, shelving and the landing's lock read it as before. The playlist under
INBOX takes the source words and the month of the folder's day at the end,
numbered past every name INBOX holds, Archive included, so two batches of one
source in one month never share a playlist. A batch landed into again is found
by its record's playlist id, so a playlist renamed since is still its batch's.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from cratekit.core.exit_codes import ExitCode
from cratekit.intake import batch_name, landing, missing_cli, native
from tests import test_intake_land_native as land
from tests.cli_drive import drive
from tests.test_intake_land_native import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_intake_land_native import _release_process_locks as _release_process_locks
from tests.test_intake_land_native import acknowledged as acknowledged  # noqa: PLC0414
from tests.test_intake_land_native import library as library  # noqa: PLC0414
from tests.test_intake_land_native import machine as machine  # noqa: PLC0414
from tests.test_intake_land_native import native_library as native_library  # noqa: PLC0414
from tests.test_intake_land_native import silence as silence  # noqa: PLC0414
from tests.test_u1146_pass_day import _filed, _verb
from tests.test_u1146_pass_day import calendar as calendar  # noqa: PLC0414
from tests.test_u1146_pass_day import cfg as cfg  # noqa: PLC0414
from tests.test_u1146_pass_day import new_york as new_york  # noqa: PLC0414


def _yes(_head: str) -> bool:
    return True


def _no(_head: str) -> bool:
    return False


# Reading a date first name
@pytest.mark.parametrize(
    ("name", "counted", "base", "count"),
    [
        ("2026-12-18 Alex Twin crate", _yes, "Alex Twin crate dec 26", 1),
        ("2026-12-18 Alex Twin crate 2", _yes, "Alex Twin crate dec 26", 2),
        # A last number is the folder's count only when the name without it is a batch's.
        ("2026-12-18 Sector 7", _no, "Sector 7 dec 26", 1),
        ("2026-12-18 Sector 7 2", _no, "Sector 7 2 dec 26", 1),
        ("2026-01-05 Tidal playlists and Favorites", _no, "Tidal playlists and Favorites jan 26", 1),
        ("2026-11-30 Downloads 12", _yes, "Downloads nov 26", 12),
        # Written with a leading zero, no count of :func:`batch_name.free`'s.
        ("2026-12-18 Downloads 02", _yes, "Downloads 02 dec 26", 1),
    ],
)
def test_a_date_first_name_reads_its_words_its_month_and_the_folder_s_count(name, counted, base, count):
    form = batch_name.date_first_form(name, counted=counted)
    assert form is not None
    assert (form.kind, form.base, form.count) == (batch_name.OLD_BATCH, base, count)
    assert form.day == date.fromisoformat(name[:10])


@pytest.mark.parametrize(
    "name",
    [
        "Tidal playlists dec 26",
        "Mix 2026-10-27",
        "2026-09-29_favourites",
        "2026-13-01 Thirteenth",
        "2026-12-18 ",
        "2026-12-18 Two  spaces",
        "2026-12-18 trailing ",
        "x2026-12-18 Downloads",
    ],
)
def test_nothing_but_a_date_first_batch_name_reads_as_one(name):
    assert batch_name.date_first_form(name, counted=_yes) is None


def test_a_name_held_is_numbered_two_and_on_compared_exactly():
    base = "Tidal playlists dec 26"
    assert batch_name.free_inbox(base, ()) == base
    assert batch_name.free_inbox(base, [base]) == f"{base} 2"
    assert batch_name.free_inbox(base, [base, f"{base} 2", f"{base} 4"]) == f"{base} 3"
    assert batch_name.free_inbox(base, ["tidal playlists dec 26", f"{base} 2"]) == base


def test_a_person_s_own_name_has_no_inbox_form(cfg):
    assert batch_name.inbox_base(cfg, "Friday warmup") == ""
    assert batch_name.inbox_base(cfg, "2026-12-18 Sample Crate") == "Sample Crate dec 26"
    # No batch of the name without the number, so the number is the source's own.
    assert batch_name.inbox_base(cfg, "2026-12-18 Sample Crate 2") == "Sample Crate 2 dec 26"
    (Path(cfg.library.root) / cfg.library.music_dir / "2026-12-18 Sample Crate").mkdir(parents=True)
    assert batch_name.inbox_base(cfg, "2026-12-18 Sample Crate 2") == "Sample Crate dec 26"


# The landing
def _inbox(cfg, root_id: str) -> dict[str, int]:
    rows = land._query(
        cfg,
        "SELECT p.Name, COUNT(s.ID) FROM djmdPlaylist p LEFT JOIN djmdSongPlaylist s "
        "ON s.PlaylistID = p.ID WHERE p.ParentID = ? AND p.Attribute = 0 GROUP BY p.ID",
        root_id,
    )
    return {str(name): int(count) for name, count in rows if name != native.ANALYZE}


def test_a_pass_begun_on_the_last_evening_of_november_lands_in_december_as_nov(cfg, calendar):
    """Begun at 20:08 on November 30 in New York, landed on December 1."""
    calendar.day = date(2026, 12, 1)
    late = missing_cli.synced_name("2026-12-01T01:08:00Z-ab12cd34ef56ab12")
    acted = land._landed_ok(_verb(late))
    assert acted["data"]["items"][-1]["playlist"] == "Downloads nov 26"
    assert (_filed(cfg, "2026-11-30 Downloads") / "One.flac").is_file()
    assert land._query(cfg, "SELECT COUNT(*) FROM djmdPlaylist WHERE Name LIKE '2026-%'") == [(0,)]


def test_two_batches_of_one_source_in_one_month_take_two_and_the_next_month_none(
        native_library, silence, monkeypatch):
    """Two folders of two days, one month's playlist name: the second is numbered, never merged."""
    cfg, root_id = native_library
    for day, staged in ((date(2026, 10, 3), "One.flac"), (date(2026, 10, 20), "Two.flac"),
                        (date(2026, 11, 2), "Three.flac")):
        monkeypatch.setattr(batch_name, "today", lambda day=day: day)
        land._stage(cfg, silence, staged)
        land._landed_ok(["intake", "land"])
    assert _inbox(cfg, root_id) == {
        "Downloads oct 26": 1, "Downloads oct 26 2": 1, "Downloads nov 26": 1,
    }
    for folder in ("2026-10-03 Downloads", "2026-10-20 Downloads", "2026-11-02 Downloads"):
        assert land._music(cfg, folder).is_dir(), folder
    records = {
        one.detail[native.FILED_BATCH_KEY]["batch"]: one.detail[native.BATCH_PLAYLIST_KEY]["name"]
        for one in land.session.records(cfg)
    }
    assert records == {
        "2026-10-03 Downloads": "Downloads oct 26",
        "2026-10-20 Downloads": "Downloads oct 26 2",
        "2026-11-02 Downloads": "Downloads nov 26",
    }


def test_a_batch_named_for_its_folder_reads_the_folder_s_words_and_month(native_library, silence):
    cfg, root_id = native_library
    land._stage(cfg, silence, "One.flac")
    land._landed_ok(["intake", "land", "--name", "2026-12-18 Sample Crate"])
    assert _inbox(cfg, root_id) == {"Sample Crate dec 26": 1}
    assert land._music(cfg, "2026-12-18 Sample Crate").is_dir()


def test_a_batch_landed_into_again_joins_its_recorded_playlist_under_the_name_it_has_now(
        native_library, silence):
    """The record ties the folder to its playlist by id, so a rename since is followed."""
    cfg, root_id = native_library
    named = ["intake", "land", "--name", "2026-12-18 Sample Crate"]
    land._stage(cfg, silence, "One.flac")
    land._landed_ok(named)
    ((playlist_id,),) = land._query(
        cfg, "SELECT ID FROM djmdPlaylist WHERE Name = ?", "Sample Crate dec 26")
    land._execute(cfg, "UPDATE djmdPlaylist SET Name = ? WHERE ID = ?", "Renamed by hand", playlist_id)
    land._stage(cfg, silence, "Two.flac")
    acted = land._landed_ok(named)
    assert acted["data"]["items"][-1]["playlist"] == "Renamed by hand"
    assert _inbox(cfg, root_id) == {"Renamed by hand": 2}


def test_a_name_another_batch_took_after_the_plan_is_refused_at_the_write(
        native_library, silence, monkeypatch):
    """The writer adds to a playlist found by name, so a name taken since would merge two batches."""
    cfg, root_id = native_library
    monkeypatch.setattr(batch_name, "today", lambda: date(2026, 10, 3))
    land._stage(cfg, silence, "One.flac")
    real = landing.apply_native

    def taken_then_applied(planned, *, db, rows, **rest):
        assert rows.playlist == "Downloads oct 26" and rows.playlist_named_free
        db.create_playlist(rows.playlist, parent=db.get_playlist(ID=root_id))
        db.session.flush()
        return real(planned, db=db, rows=rows, **rest)
    monkeypatch.setattr(landing, "apply_native", taken_then_applied)
    code, acted, _ = land._two_acts(["intake", "land"])
    assert code != int(ExitCode.OK)
    assert acted["cause"]["reason"] == "decision-stale", acted
    assert "'Downloads oct 26'" in acted["cause"]["message"]
    assert land._staged_names(cfg) == ["One.flac"]
    assert land._query(
        cfg, "SELECT COUNT(*) FROM djmdSongPlaylist s JOIN djmdPlaylist p ON p.ID = s.PlaylistID "
        "WHERE p.Name = ?", "Downloads oct 26") == [(0,)]


def test_the_gate_screen_and_the_rehearsal_name_the_month_at_the_end_alike(cfg, calendar):
    rehearsed = land._rehearse(_verb())
    shown = land._shown(_verb())
    assert shown["digest"] == rehearsed["data"]["digest"]
    assert shown["playlist"].startswith("Downloads dec 26 under ")
    code, envelope = drive([*_verb(), "--rehearse"])
    assert code == int(ExitCode.OK), envelope


def test_refill_analyze_check_and_rotate_find_a_pass_s_batch_under_the_new_name_by_its_record(
        native_library, silence):
    """Refill, ``analyze check`` and rotate read the batch and its account playlists by id."""
    from cratekit.intake import rekordbox_check, rotate
    from tests.test_intake_land_account_playlists_native import PASS, _land, _staged, swept

    cfg, root_id = native_library
    swept(cfg, {"pl-a": ("Sunset Warmup", ("One",))})
    _staged(cfg, silence, "One", "Loose")
    land._landed_ok(_land(PASS))
    assert _inbox(cfg, root_id) == {"Tidal playlists oct 26": 1, "Sunset Warmup oct 26": 1}
    (record,) = [one for one in land.session.records(cfg) if native.BATCH_PLAYLIST_KEY in one.detail]
    batch_id = record.detail[native.BATCH_PLAYLIST_KEY]["id"]
    assert record.detail[native.BATCH_PLAYLIST_KEY]["name"] == "Tidal playlists oct 26"
    assert record.detail[native.FILED_BATCH_KEY]["batch"] == "2026-10-03 Tidal playlists"
    assert batch_id in rekordbox_check._recorded_playlists(record)
    assert batch_id in rotate.landings(cfg).by_id
    code, refill = drive(["inbox", "refill", "--pass", PASS])
    assert code in (int(ExitCode.OK), int(ExitCode.DECISION_REQUIRED)), refill
    actions = [item["action"] for item in (refill.get("data") or {}).get("items") or ()] + [
        item["action"]
        for item in ((refill.get("cause") or {}).get("detail") or {}).get("shown", {}).get("items", ())
    ]
    assert "unfound" not in actions, refill


def test_a_batch_made_before_the_month_at_the_end_is_landed_into_by_its_name(native_library, silence):
    """No record names it, so a live INBOX playlist of the folder's name is still joined."""
    from tests.test_inbox_rotate import _node

    cfg, root_id = native_library
    _node(cfg, "2026-10-03 Sample Crate", under=root_id)
    land._stage(cfg, silence, "One.flac")
    acted = land._landed_ok(["intake", "land", "--name", "2026-10-03 Sample Crate"])
    assert acted["data"]["items"][-1]["playlist"] == "2026-10-03 Sample Crate"
    assert _inbox(cfg, root_id) == {"2026-10-03 Sample Crate": 1}


def test_a_recorded_playlist_rotated_out_of_inbox_is_not_added_to_again(native_library, silence):
    """Landed into again once its playlist was archived, the batch takes a new playlist in INBOX."""
    from tests.test_inbox_rotate import _node

    cfg, root_id = native_library
    named = ["intake", "land", "--name", "2026-12-18 Sample Crate"]
    land._stage(cfg, silence, "One.flac")
    land._landed_ok(named)
    ((first,),) = land._query(cfg, "SELECT ID FROM djmdPlaylist WHERE Name = ?", "Sample Crate dec 26")
    archive = _node(cfg, "Archive", under=root_id, folder=True)
    land._execute(cfg, "UPDATE djmdPlaylist SET ParentID = ? WHERE ID = ?", archive, first)
    land._stage(cfg, silence, "Two.flac")
    acted = land._landed_ok(named)
    assert acted["data"]["items"][-1]["playlist"] == "Sample Crate dec 26 2"
    assert _inbox(cfg, root_id) == {"Sample Crate dec 26 2": 1}
    assert land._query(
        cfg, "SELECT COUNT(*) FROM djmdSongPlaylist WHERE PlaylistID = ?", first) == [(1,)]


def test_a_plain_landing_never_joins_a_set_s_playlist_recorded_under_its_folder_name(
        native_library, silence):
    """A set landing's batch playlist is the set's own (U135), whatever folder it filed."""
    from datetime import datetime

    from tests.test_inbox_rotate import _node

    cfg, root_id = native_library
    folder = "2026-10-03 Sample Crate"
    sets = _node(cfg, "3_25_26 Some DJ Some Set feb 26", under=root_id)
    started = datetime(2026, 10, 3, 12).astimezone()
    record = land.session.SessionRecord(
        f"{started.strftime('%Y%m%dT%H%M%S')}-set", native.WORKFLOW, started.isoformat(),
        land.session.SessionState.CLOSED,
    )
    record.sources = {land.INTAKE: str(land.session.SourceState.COMMITTED)}
    record.detail = {
        native.BATCH_PLAYLIST_KEY: {"id": sets, "name": "3_25_26 Some DJ Some Set feb 26",
                                    native.INBOX_JOB_KEY: "a-set-job"},
        native.FILED_BATCH_KEY: {"batch": folder, "folder": f"filed/{folder}"},
    }
    land.session.write_record(record, cfg)
    land._stage(cfg, silence, "One.flac")
    acted = land._landed_ok(["intake", "land", "--name", folder])
    assert acted["data"]["items"][-1]["playlist"] == "Sample Crate oct 26"
    assert _inbox(cfg, root_id) == {"3_25_26 Some DJ Some Set feb 26": 0, "Sample Crate oct 26": 1}
