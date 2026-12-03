"""U1031: a row whose file carries no vocal level takes rekordbox's reading through adopt.

``crate audit vocals`` names, for each ``no-level`` row, whether rekordbox has a
vocal reading for it and, when it has none, why; ``crate analyze adopt --library``
gives each such row rekordbox's level and the ``vox`` My Tag in its one gate, and
leaves a level a file already carries as it is. Driven through the real
dispatcher on the native landing suite's disposable database, rekordbox's Vocal
analysis simulated by the ``.2EX`` U973's suite builds. D1 applies.
"""

from __future__ import annotations

import sqlite3
from dataclasses import replace

import pytest

from cratekit.analysis import head_adopt_cli, head_vocal
from cratekit.core import rb_writer, tags
from cratekit.core.exit_codes import ExitCode
from cratekit.intake import rekordbox_check as rc
from cratekit.vocals import audit as va
from tests.cli_drive import drive
from tests.test_adopt_vocal_reading import _two_ex, _vocal, _warned
from tests.test_adopt_vocal_reading import heard as heard  # noqa: PLC0414
from tests.test_analyze_adopt import _applied, _decide, _file, _id, plan_handle
from tests.test_analyze_adopt import _field_policies as _field_policies  # noqa: PLC0414
from tests.test_analyze_adopt import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_analyze_adopt import (
    _release_process_locks as _release_process_locks,  # noqa: PLC0414
)
from tests.test_analyze_adopt import full_machine as full_machine  # noqa: PLC0414
from tests.test_analyze_adopt import library as library  # noqa: PLC0414
from tests.test_analyze_adopt import native_library as native_library  # noqa: PLC0414
from tests.test_analyze_adopt import offline as offline  # noqa: PLC0414
from tests.test_analyze_adopt import pinned_day as pinned_day  # noqa: PLC0414
from tests.test_analyze_adopt import silence as silence  # noqa: PLC0414
from tests.test_analyze_adopt import visited as visited  # noqa: PLC0414
from tests.test_analyze_check import extended, pvdi
from tests.test_intake_land_vox_native import _vox_tagged

LIBRARY = ["analyze", "adopt", "--library"]
AUDIT = ["audit", "vocals", "--limit", "500"]


# 1. The reading, pure


@pytest.mark.parametrize(
    ("analysed", "reading", "expected"),
    [
        pytest.param(False, None, va.NOT_ANALYSED, id="never-analysed"),
        pytest.param(True, rc.VocalReading(rc.ABSENT), rc.ABSENT, id="vocal-off"),
        pytest.param(True, rc.VocalReading(rc.MISSING), rc.MISSING, id="no-2ex"),
        pytest.param(True, rc.VocalReading(rc.UNREADABLE), rc.UNREADABLE, id="off-layout"),
        pytest.param(
            True, rc.VocalReading(rc.READ, frames=4, shares=(50.0, 25.0, 0.0, 0.0)), rc.READ,
            id="read",
        ),
    ],
)
def test_a_no_level_row_is_named_by_what_rekordbox_read(analysed, reading, expected):
    assert va.reading_state(analysed=analysed, reading=reading) == expected


def test_the_share_at_a_floor_is_the_reading_s_own():
    reading = rc.VocalReading(rc.READ, frames=4, shares=(50.0, 25.0, 0.0, 0.0))
    assert [reading.at(floor) for floor in rc.VOCAL_STRENGTHS] == [50.0, 25.0, 0.0, 0.0]


# 2. The audit names each no-level row's reading


def _query(cfg, sql: str, *params) -> None:
    conn = sqlite3.connect(cfg.library.db_path)
    try:
        conn.execute(sql, params)
        conn.commit()
    finally:
        conn.close()


def _checks(envelope: dict) -> dict[str, dict]:
    return {check["key"]: check for check in envelope["data"]["checks"] if check["status"] == "fail"}


def test_the_audit_names_each_no_level_row_s_reading_and_why_none(heard):
    cfg = heard
    _query(cfg, "UPDATE djmdContent SET Analysed = 0 WHERE ID = ?", _id(cfg, "Bravo"))

    code, envelope = drive(AUDIT)

    assert code == int(ExitCode.OK), envelope
    checks = _checks(envelope)
    no_level = {
        stem: checks[f"{va.NO_LEVEL}.{_id(cfg, stem)}"]["detail"]
        for stem in ("Bravo", "Charlie", "Delta", "Echo", "Foxtrot", "Golf")
    }
    assert "rekordbox has not analysed it" in no_level["Bravo"]
    assert "rekordbox heard vocals on 30" in no_level["Charlie"]
    assert "clears rekordbox's cut of 10" in no_level["Charlie"]
    assert "crate analyze adopt --library" in no_level["Charlie"]
    assert "under rekordbox's cut of 10" in no_level["Delta"]
    assert "analysed with Vocal off" in no_level["Echo"]
    assert "the vocal section's header is 28 bytes" in no_level["Foxtrot"]
    assert "no extended analysis file" in no_level["Golf"]
    for stem in ("Bravo", "Echo", "Foxtrot", "Golf"):
        assert "analyze adopt" not in no_level[stem], stem
    # Alpha carries the model's level and Hotel a standing No: neither is no-level.
    assert f"{va.NO_LEVEL}.{_id(cfg, 'Alpha')}" not in checks
    assert f"{va.NO_LEVEL}.{_id(cfg, 'Hotel')}" not in checks
    readings = envelope["data"]["summary"]["no_level"]
    assert readings[rc.READ] == 2
    assert readings[va.NOT_ANALYSED] == 1
    assert (readings[rc.ABSENT], readings[rc.MISSING], readings[rc.UNREADABLE]) == (1, 1, 1)
    assert sum(readings.values()) == envelope["data"]["summary"]["kinds"][va.NO_LEVEL]


def test_a_row_the_audit_does_not_list_as_no_level_reads_no_analysis_file(heard, monkeypatch):
    cfg = heard
    read: list[str] = []
    real = rc.row_vocal

    def spy(cfg_, content):
        read.append(str(content.ID))
        return real(cfg_, content)

    monkeypatch.setattr(rc, "row_vocal", spy)

    drive(AUDIT)

    assert _id(cfg, "Alpha") not in read and _id(cfg, "Hotel") not in read
    assert _id(cfg, "Charlie") in read


# 3. adopt --library carries the no-level rows


def test_the_library_scope_reads_a_reading_only_for_a_file_with_no_level(heard):
    cfg = heard
    with plan_handle(cfg, library=True) as plan:
        vocals = {item.content_id: item.vocal for item in plan.items}
    alpha = vocals[_id(cfg, "Alpha")]
    assert (alpha.action, alpha.voxlevel, alpha.writes) == (head_vocal.LEVEL_CARRIED, "0", False)
    charlie = vocals[_id(cfg, "Charlie")]
    assert (charlie.action, charlie.new_voxlevel, charlie.gains_vox) == (head_vocal.WRITE, "30", True)
    assert vocals[_id(cfg, "Echo")].action == rc.ABSENT
    assert plan.changes["vocal"]["level_carried"] >= 1


def test_a_no_level_row_is_given_rekordbox_s_level_and_vox_and_the_audit_moves_to_agrees(heard):
    cfg = heard
    _, before = drive(AUDIT)
    kinds_before = before["data"]["summary"]["kinds"]

    acted = _applied(LIBRARY)

    assert _vocal(cfg, "Charlie") == ("30", "rekordbox")
    assert _vocal(cfg, "Bravo") == ("5", "rekordbox")
    assert _vocal(cfg, "Alpha") == ("0", None), "the model's level is never rescored"
    assert _vocal(cfg, "Echo") == (None, None)
    warned = _warned(acted)
    assert "Charlie" in warned[head_adopt_cli.VOX_TO_FILE]
    assert "Echo (absent)" in warned[head_adopt_cli.VOCAL_UNREAD]
    _, after = drive(AUDIT)
    checks = _checks(after)
    for stem in ("Bravo", "Charlie"):
        assert _id(cfg, stem) not in {key.split(".", 1)[1] for key in checks}, stem
    kinds = after["data"]["summary"]["kinds"]
    assert kinds[va.NO_LEVEL] == kinds_before[va.NO_LEVEL] - 3  # Bravo, Charlie, Delta
    assert kinds[va.AGREES] == kinds_before[va.AGREES] + 2  # Bravo, Charlie
    assert checks[f"{va.TAGGED_UNDER_CUT}.{_id(cfg, 'Delta')}"]


def test_a_phone_no_keeps_a_no_level_row_untagged_whatever_rekordbox_read(heard):
    cfg = heard
    acted = _applied(LIBRARY)

    assert _vocal(cfg, "Hotel") == ("50", "rekordbox")
    hotel = _id(cfg, "Hotel")
    assert f"Hotel ({head_vocal.NO_VOX_HAND})" in _warned(acted)[head_adopt_cli.VOX_NOT_GAINED]
    assert hotel not in _vox_tagged(cfg)


def test_a_second_library_run_carries_every_level_it_gave(heard):
    cfg = heard
    _applied(LIBRARY)
    with plan_handle(cfg, library=True) as plan:
        given = [
            item.vocal for item in plan.items
            if item.content_id in {_id(cfg, s) for s in ("Bravo", "Charlie", "Delta", "Hotel")}
        ]
    assert {vocal.action for vocal in given} == {head_vocal.LEVEL_CARRIED}


def test_a_level_written_after_the_plan_moves_the_digest(heard):
    """A file given a level between the gate and the apply refuses as stale."""
    cfg = heard
    code, refused = drive(LIBRARY)
    assert code == int(ExitCode.DECISION_REQUIRED), refused
    _decide(refused["run_id"])
    assert tags.write_tags(_file(cfg, "Charlie"), {"voxlevel": "12"})
    code, acted = drive(["--run", refused["run_id"], *LIBRARY])
    assert code != int(ExitCode.OK), acted
    assert _vocal(cfg, "Charlie") == ("12", None)


@pytest.mark.parametrize(("floor", "level"), [(1, 50), (2, 30)])
def test_the_audit_names_the_level_adopt_writes_at_the_strength_floor(heard, floor, level):
    cfg = heard
    _two_ex(cfg, "Charlie").write_bytes(extended(pvdi(bytes([1] * 20 + [2] * 30 + [0] * 50))))
    moved = replace(cfg, analysis=replace(cfg.analysis, rekordbox_vocal_strength=floor))
    charlie = _id(cfg, "Charlie")

    with plan_handle(moved, library=True) as plan:
        written = {item.content_id: item.vocal for item in plan.items}[charlie].new_voxlevel
    with rb_writer.read_only_copy(cfg.library.db_path, cfg=moved) as db:
        named = {row.content_id: row for row in va.audit(moved, db, {}).rows}[charlie]

    assert (written, named.rekordbox_level, named.reading) == (str(level), level, rc.READ)


# 4. What review round one drove


def _outside_root(cfg):
    """Charlie's file moved beside the root and reached by a prefix rule, as rekordbox's
    sampler presets are (U956); the config that maps it."""
    import shutil

    from cratekit.core.config import PrefixMapping

    charlie = _id(cfg, "Charlie")
    source = _file(cfg, "Charlie")
    sampler = cfg.library.root.parent / "Sampler"
    sampler.mkdir()
    shutil.move(str(source), str(sampler / source.name))
    _query(cfg, "UPDATE djmdContent SET FolderPath = ? WHERE ID = ?",
           "/Users/someone/Sampler/" + source.name, charlie)
    rule = PrefixMapping(from_prefix="/Users/someone/Sampler", to_prefix=str(sampler))
    return charlie, replace(cfg, library=replace(cfg.library, location_prefix_map=(rule,)))


def test_a_file_outside_the_root_is_never_promised_a_level_adopt_leaves(heard):
    charlie, mapped = _outside_root(heard)

    with rb_writer.read_only_copy(mapped.library.db_path, cfg=mapped) as db:
        found = va.audit(mapped, db, {})
    row = {one.content_id: one for one in found.rows}[charlie]
    with plan_handle(mapped, library=True) as plan:
        item = {one.content_id: one for one in plan.items}[charlie]

    assert (row.kind, row.reading, row.rekordbox_level) == (va.NO_LEVEL, va.OUTSIDE_ROOT, 30)
    said = va.describe(row, found.cut)
    assert "outside the library root" in said and "--library gives it" not in said
    assert (item.vocal.action, item.vocal.writes) == (head_vocal.FILE_UNREAD, False)
    assert va.no_level_readings(found.rows)[va.OUTSIDE_ROOT] == 1


def _no_level_unreadable(cfg, stem: str) -> None:
    """The file's bytes spoiled, so its tags cannot be read."""
    _file(cfg, stem).write_bytes(b"not audio at all" * 64)


def test_an_unreadable_file_under_the_library_is_named_never_a_crash(heard):
    cfg = heard
    _no_level_unreadable(cfg, "Charlie")
    with plan_handle(cfg, library=True) as plan:
        charlie = {item.content_id: item.vocal for item in plan.items}[_id(cfg, "Charlie")]
    assert (charlie.action, charlie.writes) == (head_vocal.FILE_UNREAD, False)


def test_a_row_naming_no_file_under_the_library_is_named_never_a_crash(heard):
    cfg = heard
    _query(cfg, "UPDATE djmdContent SET FolderPath = '' WHERE ID = ?", _id(cfg, "Charlie"))
    with plan_handle(cfg, library=True) as plan:
        charlie = {item.content_id: item.vocal for item in plan.items}[_id(cfg, "Charlie")]
    assert (charlie.action, charlie.writes) == (head_vocal.FILE_UNREAD, False)


def test_a_share_that_is_not_whole_is_rounded_as_adopt_rounds_it(heard):
    """Two frames of three heard: 66.7 percent, named and written as 67."""
    cfg = heard
    _two_ex(cfg, "Charlie").write_bytes(extended(pvdi(bytes([1, 1, 0]))))
    charlie = _id(cfg, "Charlie")
    with plan_handle(cfg, library=True) as plan:
        written = {item.content_id: item.vocal for item in plan.items}[charlie].new_voxlevel
    _, envelope = drive(AUDIT)
    assert written == "67"
    assert "vocals on 67 percent" in _checks(envelope)[f"{va.NO_LEVEL}.{charlie}"]["detail"]


def test_a_level_between_the_two_cuts_is_held_to_rekordbox_s(heard):
    """The model's cut here is 12 and rekordbox's 10: 11 clears rekordbox's alone."""
    cfg = heard
    _two_ex(cfg, "Charlie").write_bytes(extended(pvdi(bytes([1] * 11 + [0] * 89))))
    _, envelope = drive(AUDIT)
    assert float(envelope["data"]["summary"]["cut"]) > 11
    detail = _checks(envelope)[f"{va.NO_LEVEL}.{_id(cfg, 'Charlie')}"]["detail"]
    assert "11 percent of it, which clears rekordbox's cut of 10" in detail


def test_the_gate_counts_every_file_left_with_its_own_level(heard):
    cfg = heard
    for stem in ("Bravo", "Echo"):
        assert tags.write_tags(_file(cfg, stem), {"voxlevel": "7"})
    with plan_handle(cfg, library=True) as plan:
        carried = sum(1 for item in plan.items if item.vocal.action == head_vocal.LEVEL_CARRIED)
        counted = plan.changes["vocal"]["level_carried"]
    assert carried == counted == 3  # Alpha, Bravo, Echo


def test_an_analysis_path_that_climbs_out_is_unreadable_never_missing(heard):
    from types import SimpleNamespace

    reading = rc.row_vocal(heard, SimpleNamespace(AnalysisDataPath="/PIONEER/../../x.DAT"))
    assert reading.state == rc.UNREADABLE and "climbs out" in reading.why


def test_a_level_that_is_not_a_whole_number_is_no_level_to_both(heard):
    """R-2343: the audit sorts a voxlevel of 4.0 no-level, so adopt gives it rekordbox's."""
    cfg = heard
    assert tags.write_tags(_file(cfg, "Charlie"), {"voxlevel": "4.0"})
    charlie = _id(cfg, "Charlie")
    with plan_handle(cfg, library=True) as plan:
        vocal = {item.content_id: item.vocal for item in plan.items}[charlie]
    _, envelope = drive(AUDIT)
    assert (vocal.action, vocal.voxlevel, vocal.new_voxlevel) == (head_vocal.WRITE, "4.0", "30")
    assert f"{va.NO_LEVEL}.{charlie}" in _checks(envelope)
