"""U1125 and U1126: a phone's Low, Med or High answer on a track a person marked Peak writes the
level, takes the mark off and files the track in that band (U1126, replacing U1125's rule that
kept the mark), so one answer always states the track's place; Sift's own Peak answer is in
``tests/test_swipe_apply_peak.py``. On U1024's banded library. D1 applies.
"""

from __future__ import annotations

import sqlite3
from contextlib import closing

from cratekit.core import rb_writer, tags
from cratekit.core.exit_codes import ExitCode
from tests.test_genre_favorites import AFRO, DECLARED, DEEP
from tests.test_swipe_apply import _answer, _file, _gated
from tests.test_swipe_apply import on as on  # noqa: PLC0414
from tests.test_swipe_apply_energy import _bands_of, _members, _record
from tests.test_swipe_apply_energy import banded as banded  # noqa: PLC0414
from tests.test_swipe_apply_genres import silence as silence  # noqa: PLC0414
from tests.test_swipe_plan import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_swipe_plan import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_swipe_plan import cfg as cfg  # noqa: PLC0414
from tests.test_swipe_plan import db as db  # noqa: PLC0414
from tests.test_swipe_plan import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_swipe_plan import library as library  # noqa: PLC0414
from tests.test_swipe_plan import offline as offline  # noqa: PLC0414
from tests.test_swipe_plan import titled as titled  # noqa: PLC0414
from tests.test_swipe_plan import tree as tree  # noqa: PLC0414

PEAK = DECLARED.energy.peak.display
MARKED = "2026-12-10"


def _in(cfg, row: str) -> set[tuple[str, str]]:
    """Every playlist the row is a live member of, by its folder's name and its own."""
    with closing(sqlite3.connect(cfg.library.db_path)) as conn:
        return {
            (str(folder), str(name)) for folder, name in conn.execute(
                f"SELECT f.Name, p.Name FROM {rb_writer.MEMBERSHIP_TABLE} m "
                f"JOIN djmdPlaylist p ON p.ID = m.PlaylistID JOIN djmdPlaylist f ON f.ID = p.ParentID "
                f"WHERE m.ContentID = ? AND COALESCE(m.{rb_writer.SOFT_DELETE_COLUMN}, 0) = 0",
                (row,),
            )
        }


def test_a_band_answer_on_a_marked_track_writes_the_level_and_takes_the_mark_off(
    banded, tmp_path, offline
):
    cfg, ids = banded
    assert tags.write_tags(_file(cfg, "1"), {"peakhand": MARKED})
    _record(tmp_path, cfg, ("1", "energy", "high"))

    refused = _gated()
    (item,) = [one for one in refused["cause"]["detail"]["shown"]["items"] if one["content_id"] == "1"]
    assert "the Peak mark taken off" in item["change"]
    assert f"joins {DEEP.display} / High" in item["change"]
    code, out = _answer(refused)

    assert code == int(ExitCode.OK), out
    assert tags.read_energy_from_file(_file(cfg, "1")) == 7, "the level the person chose is written"
    assert tags.read_tag(_file(cfg, "1"), "peakhand") is None, "and the mark is taken off"
    assert _in(cfg, "1") == {(DEEP.display, "High")}
    assert "1" in _members(cfg, ids["High"]) and "1" not in _members(cfg, ids["Med"])
    assert _bands_of(cfg, "1") == {"High"}, "routing files it in the band chosen"
    assert {"2", "3"} <= _members(cfg, ids["Med"]), "no other row moved"
    assert tags.read_genre_from_file(_file(cfg, "1")) == DEEP.display


def test_a_band_answer_on_a_marked_track_of_another_genre_leaves_the_old_folders_peak(
    banded, tmp_path, offline
):
    """Review round one of U1125: the mark files the track in a folder with no Peak playlist
    yet, here because its genre was changed after it was marked. The answer now takes the mark
    off, so the track leaves the old folder's Peak playlist for its new genre's band."""
    cfg, _ids = banded
    with closing(sqlite3.connect(cfg.library.db_path)) as conn:
        (med,) = conn.execute("SELECT ID, ParentID FROM djmdPlaylist WHERE Name = 'Med'").fetchall()
        conn.execute(
            "UPDATE djmdPlaylist SET Name = ? WHERE ID = ?", (PEAK, med[0])
        )
        conn.execute(f"DELETE FROM {rb_writer.MEMBERSHIP_TABLE} WHERE ContentID IN ('2', '3')")
        (root_id,) = conn.execute("SELECT ParentID FROM djmdPlaylist WHERE ID = ?", (med[1],)).fetchone()
        conn.commit()
    handle = rb_writer.open_db(cfg.library.db_path, unlock=False, cfg=cfg)
    try:
        root = handle.get_playlist(ID=root_id)
        folder = handle.create_playlist_folder(AFRO.display, parent=root)
        handle.create_playlist("High", parent=folder)
        handle.session.commit()
    finally:
        rb_writer.close_db(handle)
    assert tags.write_tags(_file(cfg, "1"), {"peakhand": MARKED, "genre": AFRO.display})
    assert _in(cfg, "1") == {(DEEP.display, PEAK)}
    _record(tmp_path, cfg, ("1", "energy", "high"))

    code, out = _answer(_gated())

    assert code == int(ExitCode.OK), out
    assert _in(cfg, "1") == {(AFRO.display, "High")}
    assert tags.read_tag(_file(cfg, "1"), "peakhand") is None


def test_a_band_answer_on_a_marked_track_leaves_the_peak_it_holds_beside_a_namesake(
    banded, tmp_path, offline
):
    """Review round two of U1125: a second Med playlist in the folder; the answer now files the
    track in High and takes it out of Peak and the Med it holds."""
    cfg, ids = banded
    with closing(sqlite3.connect(cfg.library.db_path)) as conn:
        (parent,) = conn.execute("SELECT ParentID FROM djmdPlaylist WHERE ID = ?", (ids["Med"],)).fetchone()
    handle = rb_writer.open_db(cfg.library.db_path, unlock=False, cfg=cfg)
    try:
        handle.create_playlist("Med", parent=handle.get_playlist(ID=parent))
        handle.session.commit()
    finally:
        rb_writer.close_db(handle)
    assert tags.write_tags(_file(cfg, "1"), {"peakhand": MARKED})
    _record(tmp_path, cfg, ("1", "energy", "high"))

    code, out = _answer(_gated())

    assert code == int(ExitCode.OK), out
    assert _in(cfg, "1") == {(DEEP.display, "High")}
    assert "1" not in _members(cfg, ids["Med"])


def test_the_screen_says_a_place_the_tree_does_not_hold():
    from cratekit.organize import mirror_edits
    from cratekit.swipe import answers, energies, plan

    dealt = answers.Answer(
        phone="p", answer_id="e0", content_id="1", artist="", title="t", location="",
        kind=answers.Kind.ENERGY, value="high", phone_time="",
    )
    one = plan.Planned(arrival=1, dealt=dealt, answer=energies.ENERGY)
    change = mirror_edits.Change(
        "1", "t", mirror_edits.BAND, "t", energy_was=5, energy=7, missing=("Afro House / Peak",),
    )
    said = energies.said(energies.EnergyPlan(answers=(one,), moves={1: change}))
    assert "not in the tree yet: Afro House / Peak" in said[1]
