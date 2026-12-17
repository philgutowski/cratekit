"""U1125: a phone's Low, Med or High answer on a track a person marked Peak writes the level
and leaves the track in Peak, since the mark outranks the level; Sift's own Peak answer is the
next card's. On U1024's banded library. D1 applies.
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


def test_a_band_answer_on_a_marked_track_writes_the_level_and_files_it_peak(
    banded, tmp_path, offline
):
    cfg, ids = banded
    assert tags.write_tags(_file(cfg, "1"), {"peakhand": MARKED})
    _record(tmp_path, cfg, ("1", "energy", "high"))

    refused = _gated()
    (item,) = [one for one in refused["cause"]["detail"]["shown"]["items"] if one["content_id"] == "1"]
    assert f"joins {DEEP.display} / {PEAK}, made for it" in item["change"]
    code, out = _answer(refused)

    assert code == int(ExitCode.OK), out
    assert tags.read_energy_from_file(_file(cfg, "1")) == 7, "the level the person chose is written"
    assert tags.read_tag(_file(cfg, "1"), "peakhand") == MARKED, "and the mark is kept"
    assert _in(cfg, "1") == {(DEEP.display, PEAK)}, "in the Peak playlist made for it, never in no band"
    assert "1" not in _members(cfg, ids["High"]), "a marked track is not filed into its level's band"
    assert _bands_of(cfg, "1") == {PEAK}, "routing still files it Peak"
    assert {"2", "3"} <= _members(cfg, ids["Med"]), "no other row moved"
    assert tags.read_genre_from_file(_file(cfg, "1")) == DEEP.display


def test_a_band_answer_never_takes_a_marked_track_out_of_peak_with_nowhere_to_go(
    banded, tmp_path, offline, tree
):
    """Review round one: the mark files the track in a folder with no Peak playlist yet, here
    because its genre was changed after it was marked; the answer used to leave its Peak
    playlist and join nothing."""
    cfg, _ids = banded
    with closing(sqlite3.connect(cfg.library.db_path)) as conn:
        (med,) = conn.execute("SELECT ID, ParentID FROM djmdPlaylist WHERE Name = 'Med'").fetchall()
        conn.execute(
            "UPDATE djmdPlaylist SET Name = ? WHERE ID = ?", (PEAK, med[0])
        )
        conn.execute(f"DELETE FROM {rb_writer.MEMBERSHIP_TABLE} WHERE ContentID IN ('2', '3')")
        conn.commit()
    assert tags.write_tags(_file(cfg, "1"), {"peakhand": MARKED, "genre": AFRO.display})
    assert _in(cfg, "1") == {(DEEP.display, PEAK)}
    _record(tmp_path, cfg, ("1", "energy", "high"))

    code, out = _answer(_gated())

    assert code == int(ExitCode.OK), out
    assert _in(cfg, "1"), "the track is never left in no playlist of the tree"
    assert (DEEP.display, PEAK) in _in(cfg, "1"), "the Peak playlist it held is not emptied"
    assert tags.read_tag(_file(cfg, "1"), "peakhand") == MARKED


def test_a_band_answer_on_a_marked_track_leaves_the_band_it_holds_beside_a_namesake(
    banded, tmp_path, offline
):
    """Review round two: a second Med playlist in the folder must not keep the marked track in
    the Med it holds, as the general refile would not."""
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
    assert _in(cfg, "1") == {(DEEP.display, PEAK)}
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
