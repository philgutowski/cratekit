"""U1244: ``crate tag energy`` puts a track in Low, Med or High by hand: the nearest level inside
the band and its hand mark on the file, any Peak mark taken off, and its memberships moved, by the
writer a phone's band answer uses, rehearsed on a copy and gated.

Driven on ``tag peak``'s disposable library, the routing tree cut over and the rows carrying real
containers. D1 applies: every name is synthesized.
"""

from __future__ import annotations

import dataclasses
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from cratekit.analysis import artifacts, energy
from cratekit.core import active_taxonomy, config, rb_writer, restore_tags, session, tags
from cratekit.core.cause import CratekitError
from cratekit.core.exit_codes import ExitCode
from cratekit.intake import rehearsal_rule, rehearsal_verbs
from cratekit.organize import band_set, band_set_cli, mirror_edits
from cratekit.tagging import peak
from cratekit.write import hand_marks, metadata_cli
from tests import _today
from tests._beside_a_rehearsal import assert_said_to_have_moved, watched
from tests.cli_drive import drive
from tests.test_analysis_workers import bind_measuring, calibration_over, queued, resumed_ok
from tests.test_genre_favorites import DECLARED, DEEP, _closed
from tests.test_genre_favorites import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_genre_favorites import (
    _release_process_locks as _release_process_locks,  # noqa: PLC0414
)
from tests.test_genre_favorites import cfg as cfg  # noqa: PLC0414
from tests.test_genre_favorites import db as db  # noqa: PLC0414
from tests.test_genre_favorites import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_genre_favorites import library as library  # noqa: PLC0414
from tests.test_genre_favorites import tree as tree  # noqa: PLC0414
from tests.test_routing_workers import _calibrated
from tests.test_swipe_apply_genres import silence as silence  # noqa: PLC0414
from tests.test_tag_peak import FLAT, _afro, _bands_of, _doubled, _file, _members, _playlist, _state
from tests.test_tag_peak import filed as filed  # noqa: PLC0414

GATE = band_set_cli.CONFIRM_GATE
PEAK = DECLARED.energy.peak.display
MARKED = "2026-12-02"
#: The three fields a band may change; every other is read before and after a write.
OTHERS = tuple(
    name for name in tags.FIELDS if name not in ("energylevel", "energyhand", "peakhand")
)


@pytest.fixture(autouse=True)
def today(monkeypatch) -> str:
    """The hand mark's stamp, the day read once and pinned where the write reads it (U1175)."""
    return hand_marks.stamp(_today.pin(monkeypatch))


@pytest.fixture
def banded(filed):
    """``tag peak``'s library with a Low playlist beside its High (1, 2) and Med (3)."""
    cfg, ids = filed
    handle = rb_writer.open_db(cfg.library.db_path, unlock=False, cfg=cfg)
    try:
        folder = handle.get_playlist(ID=handle.get_playlist(ID=ids["High"]).ParentID)
        low = handle.create_playlist("Low", parent=folder)
        handle.session.commit()
        return cfg, {**ids, "Low": str(low.ID)}
    finally:
        rb_writer.close_db(handle)


def _place(cfg, ids, row: str, band: str, level: int) -> None:
    """Row ``row`` at ``level`` on its file and in ``band`` alone."""
    assert tags.write_tags(_file(cfg, row), {"energylevel": level})
    with closing(sqlite3.connect(cfg.library.db_path)) as conn:
        conn.execute(
            f"UPDATE {rb_writer.MEMBERSHIP_TABLE} SET PlaylistID = ? WHERE ContentID = ?",
            (ids[band], row),
        )
        conn.commit()


def _gated(*args: str) -> dict:
    code, refused = drive(["tag", "energy", *args])
    assert code == int(ExitCode.DECISION_REQUIRED), refused
    detail = refused["cause"]["detail"]
    assert detail["gate"] == GATE and detail["explicit"] is True
    return refused


def _shown(refused: dict) -> list[dict]:
    return refused["cause"]["detail"]["shown"]["items"]


def _answer(refused: dict, *args: str) -> tuple[int, dict]:
    decided, envelope = drive(["run", "decide", refused["run_id"], GATE, "apply", "--actor", "a-person"])
    assert decided == int(ExitCode.OK), envelope
    return drive(["--run", refused["run_id"], "tag", "energy", *args])


def _rehearsed(*args: str) -> dict:
    code, out = drive(["tag", "energy", *args, "--rehearse"])
    assert code == int(ExitCode.OK), out
    return out


def _applied(*args: str) -> dict:
    """Rehearse, bring the plan to its gate, answer apply. The envelope of the apply."""
    _rehearsed(*args)
    code, out = _answer(_gated(*args), *args)
    assert code == int(ExitCode.OK), out
    return out


def _left_whole(cfg, action: str, *args: str) -> dict:
    """The one row named is left for ``action``, the apply a no op that writes nothing."""
    before = _state(cfg)
    refused = _gated(*args)
    (item,) = _shown(refused)
    assert (item["action"], item["file"]) == (action, "as it is")
    assert item["reason"] and not item["leaves"] and not item["joins"]
    code, out = _answer(refused, *args)
    assert code == int(ExitCode.OK) and out["outcome"] == "no_op", out
    assert item["reason"] in " ".join(one["message"] for one in out["warnings"])
    assert _state(cfg) == before
    return item


def test_with_no_acknowledgment_the_verb_refuses_before_the_gate(cfg, db):
    _closed(db)
    before = Path(cfg.library.db_path).read_bytes()
    code, refused = drive(["tag", "energy", "low", "1"])
    assert code != int(ExitCode.DECISION_REQUIRED), refused
    assert refused["cause"]["reason"] == "backup-acknowledgment-missing"
    assert Path(cfg.library.db_path).read_bytes() == before


@pytest.mark.parametrize(
    "held, was, band, name, now",
    [
        ("High", 10, "med", "Med", 6), ("High", 7, "low", "Low", 3), ("Med", 5, "low", "Low", 3),
        ("Med", 5, "high", "High", 7), ("Low", 1, "med", "Med", 4), ("Low", 2, "high", "High", 7),
    ],
)
def test_each_band_from_each_other_band(banded, today, held, was, band, name, now):
    cfg, ids = banded
    _place(cfg, ids, "1", held, was)
    others = tags.read_tags(_file(cfg, "1"), OTHERS)

    out = _applied(band, "1")

    path = _file(cfg, "1")
    assert tags.read_energy_from_file(path) == now, "the nearest level inside the band"
    assert tags.read_tag(path, "energyhand") == today
    assert tags.read_tags(path, OTHERS) == others, "no genre, title, tempo, key or other field"
    assert {one for one in ids if "1" in _members(cfg, ids[one])} == {name}
    assert _bands_of(cfg, "1") == {name}, "routing files it there, so the resort keeps it"
    assert "2" in _members(cfg, ids["High"]) and "3" in _members(cfg, ids["Med"])
    totals = out["data"]["totals"]
    assert (totals["written"], totals["read_back"], totals["band"]) == (1, 1, band)
    (item,) = out["data"]["items"]
    assert item["energy"] == [str(was), now]
    assert item["leaves"] == [f"{DEEP.display} / {held}"]
    assert item["joins"] == [f"{DEEP.display} / {name}"]


def test_a_track_already_in_the_band_gets_the_mark_alone(banded, today):
    cfg, ids = banded
    others = tags.read_tags(_file(cfg, "3"), (*OTHERS, "energylevel"))
    out = _applied("med", "3")
    (item,) = out["data"]["items"]
    assert (item["action"], item["file"], item["energy"]) == (band_set.SET, "written", ["5", 5])
    assert not item["leaves"] and not item["joins"]
    assert tags.read_tag(_file(cfg, "3"), "energyhand") == today
    assert tags.read_tags(_file(cfg, "3"), (*OTHERS, "energylevel")) == others
    assert _members(cfg, ids["Med"]) == {"3"}


def test_a_file_already_set_by_hand_in_the_band_is_left_and_in_another_is_moved(banded, today):
    cfg, ids = banded
    assert tags.write_tags(_file(cfg, "3"), {"energyhand": MARKED})
    _left_whole(cfg, band_set.ALREADY, "med", "3")

    _applied("low", "3")

    assert tags.read_energy_from_file(_file(cfg, "3")) == 3
    assert tags.read_tag(_file(cfg, "3"), "energyhand") == today, "the later choice's day"
    assert _members(cfg, ids["Low"]) == {"3"} and _members(cfg, ids["Med"]) == set()


def test_a_file_already_as_asked_whose_memberships_are_behind_is_moved_with_no_file_write(banded):
    cfg, ids = banded
    assert tags.write_tags(_file(cfg, "1"), {"energylevel": 2, "energyhand": MARKED})
    held = _file(cfg, "1").read_bytes()

    out = _applied("low", "1")

    (item,) = out["data"]["items"]
    assert (item["action"], item["file"]) == (band_set.SET, "as it is")
    assert _file(cfg, "1").read_bytes() == held, "the day the mark carries is kept"
    assert _members(cfg, ids["Low"]) == {"1"} and _members(cfg, ids["High"]) == {"2"}
    records, _unread = session.scan_log(cfg)
    (record,) = [one for one in records if one.workflow == band_set.WORKFLOW]
    assert band_set.RECORD_KEY not in record.detail, "no file was written, so none is named"


def test_a_peak_file_set_to_med_loses_its_mark_and_leaves_peak(banded, today):
    cfg, ids = banded
    code, _out = drive(["tag", "peak", "1", "--rehearse"])
    assert code == int(ExitCode.OK)
    code, refused = drive(["tag", "peak", "1"])
    drive(["run", "decide", refused["run_id"], "tag.peak.confirm", "apply", "--actor", "a-person"])
    code, out = drive(["--run", refused["run_id"], "tag", "peak", "1"])
    assert code == int(ExitCode.OK), out
    made = _playlist(cfg, DEEP.display, PEAK)
    assert _members(cfg, made) == {"1"}

    refused = _gated("med", "1")
    assert refused["cause"]["detail"]["shown"]["Peak marks taken off"] == 1
    out = _applied("med", "1")

    path = _file(cfg, "1")
    assert tags.read_tag(path, "peakhand") is None
    assert (tags.read_energy_from_file(path), tags.read_tag(path, "energyhand")) == (6, today)
    assert _members(cfg, made) == set() and _members(cfg, ids["Med"]) == {"1", "3"}
    assert out["data"]["items"][0]["peak_mark_was"] == today
    assert _bands_of(cfg, "1") == {"Med"}


def test_a_peak_file_whose_level_and_hand_mark_are_already_in_the_band_still_loses_the_mark(banded, today):
    cfg, ids = banded
    assert tags.write_tags(_file(cfg, "3"), {"energyhand": MARKED, "peakhand": MARKED})
    _applied("med", "3")
    assert tags.read_tag(_file(cfg, "3"), "peakhand") is None
    assert tags.read_tag(_file(cfg, "3"), "energyhand") == today
    assert _members(cfg, ids["Med"]) == {"3"}


def test_a_genre_with_no_energy_split_is_refused_by_name_and_the_rest_are_written(banded):
    cfg, ids = banded
    assert tags.write_genre(_file(cfg, "2"), FLAT.display)
    item = _left_whole(cfg, peak.NO_SPLIT, "low", "2")
    assert FLAT.display in item["reason"] and "no energy split" in item["reason"]
    held = _file(cfg, "2").read_bytes()

    out = _applied("low", "1", "2")

    assert [one["action"] for one in out["data"]["items"]] == [band_set.SET, peak.NO_SPLIT]
    assert _members(cfg, ids["Low"]) == {"1"} and _members(cfg, ids["High"]) == {"2"}
    assert _file(cfg, "2").read_bytes() == held
    (left,) = [one for one in out["warnings"] if one["code"] == band_set_cli.ROWS_LEFT]
    assert "1 of 2 named row(s)" in left["message"] and FLAT.display in left["message"]


def test_a_file_with_no_genre_is_refused_by_name(banded):
    cfg, _ids = banded
    assert tags.clear_tags(_file(cfg, "1"), ["genre"])
    assert "no genre" in _left_whole(cfg, peak.NO_GENRE, "low", "1")["reason"]


def test_a_genre_routing_leaves_out_of_the_tree_is_refused_and_not_marked(banded):
    cfg, _ids = banded
    assert tags.write_genre(_file(cfg, "1"), "---")
    assert "punctuation" in _left_whole(cfg, band_set.LEFT_ALONE, "low", "1")["reason"]


def test_a_file_in_the_tools_folder_is_refused_and_not_marked(banded, monkeypatch):
    cfg, _ids = banded
    held = _file(cfg, "1").parent.relative_to(Path(cfg.library.root))
    at = dataclasses.replace(cfg, library=dataclasses.replace(cfg.library, tools_dir=str(held)))
    monkeypatch.setattr(config, "load", lambda *_args, **_kwargs: at)
    assert "tools folder" in _left_whole(cfg, band_set.LEFT_ALONE, "low", "1")["reason"]


def test_a_row_marked_removed_in_the_collection_is_left_as_gone(banded):
    cfg, _ids = banded
    with closing(sqlite3.connect(cfg.library.db_path)) as conn:
        conn.execute("UPDATE djmdContent SET rb_local_deleted = 1 WHERE ID = '1'")
        conn.commit()
    _left_whole(cfg, peak.ROW_GONE, "low", "1")


def test_a_file_whose_tags_cannot_be_read_is_left(banded):
    cfg, _ids = banded
    _file(cfg, "1").write_bytes(b"fLaC not audio")
    _left_whole(cfg, peak.FILE_UNREADABLE, "low", "1")


def test_a_held_out_row_a_row_gone_and_a_file_missing_are_left_and_named(banded):
    cfg, _ids = banded
    _file(cfg, "3").unlink()
    refused = _gated("low", "1", "2", "3", "999", "--leave", "2")
    actions = {one["content_id"]: one["action"] for one in _shown(refused)}
    assert actions == {
        "1": band_set.SET, "2": peak.HELD_OUT, "3": peak.FILE_MISSING, "999": peak.ROW_GONE,
    }


def test_no_level_that_files_into_the_band_is_refused_by_name(banded, monkeypatch):
    cfg, _ids = banded
    monkeypatch.setattr(
        mirror_edits, "plan_band_moves", lambda _db, _d, _r, moves, _v: {one.content_id: None for one in moves}
    )
    item = _left_whole(cfg, band_set.NO_LEVEL, "low", "1")
    assert f"{DEEP.display} / Low" in item["reason"] and DEEP.display in item["reason"]


def test_a_track_in_two_genre_folders_moves_to_the_band_in_both(banded):
    cfg, ids = banded
    afro = _afro(cfg, "Low", "High")
    assert tags.write_tags(_file(cfg, "1"), {"secondgenre": "Afro House"})
    handle = rb_writer.open_db(cfg.library.db_path, unlock=False, cfg=cfg)
    try:
        handle.add_to_playlist(handle.get_playlist(ID=afro["High"]), "1")
        handle.session.commit()
    finally:
        rb_writer.close_db(handle)

    _applied("low", "1")

    assert _members(cfg, ids["Low"]) == {"1"} and _members(cfg, afro["Low"]) == {"1"}
    assert _members(cfg, ids["High"]) == {"2"} and _members(cfg, afro["High"]) == set()
    assert tags.read_tag(_file(cfg, "1"), "secondgenre") == "Afro House"


def test_a_second_folder_with_no_playlist_of_the_band_leaves_the_row_whole(banded):
    cfg, _ids = banded
    _afro(cfg, "High")
    assert tags.write_tags(_file(cfg, "1"), {"secondgenre": "Afro House"})
    item = _left_whole(cfg, peak.UNREACHABLE, "low", "1")
    assert item["not in the tree yet"] == ["Afro House / Low"]
    assert "Afro House / Low" in item["reason"] and "crate route resort" in item["reason"]


def test_two_playlists_of_the_bands_name_leave_the_row_whole(banded):
    cfg, ids = banded
    _doubled(cfg, ids, "Low")
    assert _left_whole(cfg, peak.UNREACHABLE, "low", "1")["not in the tree yet"] == [f"{DEEP.display} / Low"]


def test_a_place_beside_the_bands_that_the_tree_lacks_is_named_and_holds_nothing_back(banded, tree):
    """A bucket whose bands are labelled, and a genre sub the tree does not hold."""
    cfg, _ids = banded
    minimal = DECLARED.bucket("minimal_deep_tech")
    handle = rb_writer.open_db(cfg.library.db_path, unlock=False, cfg=cfg)
    try:
        (root,) = [one for one in handle.get_playlist(Name=DECLARED.tree.display) if rb_writer.is_folder(one)]
        folder = handle.create_playlist_folder(minimal.display, parent=root)
        low = str(handle.create_playlist("Low Energy", parent=folder).ID)
        handle.session.commit()
    finally:
        rb_writer.close_db(handle)
    assert tags.write_genre(_file(cfg, "1"), "Rominimal")

    out = _applied("low", "1")

    assert _members(cfg, low) == {"1"}
    (said,) = [one for one in out["warnings"] if one["code"] == band_set_cli.NOT_IN_TREE]
    assert f"{minimal.display} / Rominimal" in said["message"]


def test_an_apply_with_no_rehearsal_is_refused_for_every_actor_and_writes_nothing(banded):
    cfg, _ids = banded
    before = _state(cfg)
    refused = _gated("low", "1")
    shown = refused["cause"]["detail"]["shown"]
    assert shown["rehearsal_verdict"]["verdict"] == rehearsal_verbs.VERDICT_NONE
    assert shown["plan writes"] == {"adds": 0, "changes": 1}

    code, out = _answer(refused, "low", "1")

    assert code != int(ExitCode.OK), out
    assert out["cause"]["reason"] == rehearsal_verbs.REHEARSAL_REQUIRED
    assert "tag energy low 1 --rehearse" in out["cause"]["message"]
    assert _state(cfg) == before


@pytest.mark.parametrize("other", [("low", "2"), ("med", "1")], ids=["another-row", "another-band"])
def test_a_rehearsal_of_another_plan_covers_no_apply(banded, other):
    cfg, _ids = banded
    _rehearsed(*other)
    before = _state(cfg)
    _code, out = _answer(_gated("low", "1"), "low", "1")
    assert out["cause"]["reason"] == rehearsal_verbs.REHEARSAL_REQUIRED, out
    assert _state(cfg) == before


def test_a_rehearsal_equals_the_live_plan_and_writes_no_file_and_nothing_live(banded):
    cfg, _ids = banded
    before = _state(cfg)

    out = _rehearsed("low", "1", "3")

    assert _state(cfg) == before, "the rehearsal moved neither the library nor a file"
    facts = out["data"]["totals"]["rehearsal"]
    assert (facts["rows moved"], facts["memberships joined"], facts["memberships left"]) == (2, 2, 2)
    assert facts["files not written there"] == 2
    assert facts["integrity"] == "ok" and facts["area removed"] is True
    shown = _gated("low", "1", "3")["cause"]["detail"]["shown"]
    assert shown["digest"] == facts["plan_digest"] == out["data"]["digest"]
    assert shown["rehearsal_verdict"]["verdict"] == rehearsal_verbs.VERDICT_EQUAL


def test_a_restamp_afterwards_leaves_the_hand_level(banded, monkeypatch):
    cfg, _ids = banded
    _applied("low", "1")
    # With the analysis module on: the slim profile builds a parser with no ``restamp``.
    explicit = {**cfg.modules.explicit, "analysis": True}
    on = dataclasses.replace(cfg, modules=dataclasses.replace(cfg.modules, explicit=explicit))
    monkeypatch.setattr(config, "load", lambda *_args, **_kwargs: on)
    energy.save_calibration(cfg, calibration_over(count=20))
    bind_measuring(monkeypatch, {"track 1": 19, "track 2": 0, "track 3": 0})

    job = queued("restamp", _file(cfg, "1").parent)
    resumed_ok(job)

    assert tags.read_energy_from_file(_file(cfg, "1")) == 3
    reports = {one["item"]: one for one in artifacts.committed(cfg, job.job_id)}
    assert reports["track 1.flac"]["status"] == hand_marks.SET_BY_HAND
    assert tags.read_energy_from_file(_file(cfg, "2")) == energy.LEVEL_MIN, "an unmarked one is restamped"


def _proofs(monkeypatch) -> list[str]:
    """Each verb a live apply records as proven, instead of the record."""
    kept: list[str] = []
    monkeypatch.setattr(rehearsal_rule, "record_proven", lambda verb, **_kwargs: kept.append(verb))
    return kept


def test_a_whole_apply_proves_the_verb_over_the_package_that_writes_for_it(banded, monkeypatch):
    """The write is the mirror's, so a change to ``organize`` must stale a rehearsal."""
    proofs = _proofs(monkeypatch)
    _applied("low", "1")
    assert proofs == [band_set_cli.VERB.name]
    assert "organize" in band_set_cli.VERB.sources and "tagging" in band_set_cli.VERB.sources


def test_the_session_record_names_each_file_and_a_restore_puts_level_and_marks_back(banded):
    cfg, _ids = banded
    assert tags.write_tags(_file(cfg, "1"), {"energyhand": MARKED, "peakhand": MARKED})
    before = {row: tags.read_tags(_file(cfg, row), tuple(tags.FIELDS)) for row in ("1", "3")}
    _applied("low", "1", "3")

    records, _unread = session.scan_log(cfg)
    (record,) = [one for one in records if one.workflow == band_set.WORKFLOW]
    assert record.detail[band_set.RECORD_KEY] == [
        {"content_id": "1", "path": str(_file(cfg, "1")), "energylevel": "10", "energyhand": MARKED},
        {"content_id": "3", "path": str(_file(cfg, "3")), "energylevel": "5", "energyhand": ""},
    ]
    put = restore_tags.put_back(restore_tags.befores([record]))
    assert len(put.read_back) == 2 and not put.unwritten
    for row, held in before.items():
        assert tags.read_tags(_file(cfg, row), tuple(tags.FIELDS)) == held


def test_the_record_holds_each_file_as_it_stood_before_the_first_is_written(banded, monkeypatch):
    """A run that stops between two files leaves a restore the first one's level."""
    cfg, _ids = banded
    _rehearsed("low", "1", "3")
    refused = _gated("low", "1", "3")
    real, held = tags.write_tags, []

    def reading(path, fields, **kwargs):
        if "energylevel" in fields:
            records, _unread = session.scan_log(cfg)
            held.append([
                one["content_id"] for record in records if record.workflow == band_set.WORKFLOW
                for one in record.detail.get(band_set.RECORD_KEY, ())
            ])
        return real(path, fields, **kwargs)

    monkeypatch.setattr(tags, "write_tags", reading)
    code, out = _answer(refused, "low", "1", "3")
    assert code == int(ExitCode.OK), out
    assert held == [["1", "3"], ["1", "3"]]


def test_the_key_a_restore_reads_is_the_one_the_verb_writes():
    assert restore_tags.ENERGY_RECORD_KEY == band_set.RECORD_KEY


def test_from_playlist_sets_exactly_the_playlists_rows(banded):
    cfg, ids = banded
    path = f"{DECLARED.tree.display} / {DEEP.display} / High"
    out = _applied("low", "--from-playlist", path)
    assert _members(cfg, ids["Low"]) == {"1", "2"} and _members(cfg, ids["Med"]) == {"3"}
    assert out["data"]["totals"]["playlist"] == path


def test_a_playlist_that_does_not_exist_is_refused_and_nothing_is_written(banded):
    cfg, _ids = banded
    before = _state(cfg)
    code, out = drive(["tag", "energy", "low", "--from-playlist", "Crate Digs / No Such List"])
    assert code != int(ExitCode.OK)
    assert out["cause"]["reason"] == "tag-energy-playlist-unknown", out
    assert _state(cfg) == before


def test_no_rows_named_is_refused_before_anything_is_read(banded):
    code, out = drive(["tag", "energy", "low"])
    assert code != int(ExitCode.OK) and out["cause"]["reason"] == "tag-energy-no-rows", out


def test_a_taxonomy_with_no_three_bands_is_refused(banded, monkeypatch):
    cfg, _ids = banded
    two = dataclasses.replace(
        DECLARED, energy=dataclasses.replace(DECLARED.energy, bands=DECLARED.energy.bands[1:])
    )
    monkeypatch.setattr(active_taxonomy, "load", lambda *_args, **_kwargs: two)
    before = _state(cfg)
    code, out = drive(["tag", "energy", "low", "1"])
    assert code != int(ExitCode.OK) and out["cause"]["reason"] == "tag-energy-no-bands", out
    off = dataclasses.replace(DECLARED, energy=dataclasses.replace(DECLARED.energy, enabled=False))
    with pytest.raises(CratekitError, match="does not split energy"):
        band_set.assert_bands_declared(off)
    assert _state(cfg) == before


def test_a_library_that_moves_after_the_gate_read_it_is_refused_on_the_write_handle(banded, monkeypatch):
    cfg, ids = banded
    _rehearsed("low", "1")
    refused = _gated("low", "1")
    real = band_set_cli.read_plan

    def read_then_moved(*args, **kwargs):
        planned = real(*args, **kwargs)
        with closing(sqlite3.connect(cfg.library.db_path)) as conn:
            conn.execute(
                f"UPDATE {rb_writer.MEMBERSHIP_TABLE} SET PlaylistID = ? WHERE ContentID = '1'",
                (ids["Med"],),
            )
            conn.commit()
        return planned

    monkeypatch.setattr(band_set_cli, "read_plan", read_then_moved)
    held = _file(cfg, "1").read_bytes()

    code, out = _answer(refused, "low", "1")

    assert code != int(ExitCode.OK) and out["cause"]["reason"] == "decision-stale", out
    assert "the handle opened to write" in out["cause"]["message"]
    assert _file(cfg, "1").read_bytes() == held and _members(cfg, ids["Med"]) == {"1", "3"}


def test_a_file_that_does_not_take_keeps_its_memberships_and_the_run_refuses(banded, monkeypatch):
    cfg, ids = banded
    _rehearsed("low", "1", "3", "999")
    refused = _gated("low", "1", "3", "999")
    proofs = _proofs(monkeypatch)
    real = tags.write_tags

    def failing(path, fields, **kwargs):
        return False if Path(path) == _file(cfg, "3") else real(path, fields, **kwargs)

    monkeypatch.setattr(tags, "write_tags", failing)

    code, out = _answer(refused, "low", "1", "3", "999")

    assert code != int(ExitCode.OK) and out["cause"]["reason"] == band_set_cli.UNWRITTEN, out
    assert "track 3" in out["cause"]["message"]
    assert band_set_cli.ROWS_LEFT in [one["code"] for one in out["warnings"]], "the row gone is still named"
    assert proofs == [], "a part written is no proof"
    assert _members(cfg, ids["Low"]) == {"1"}
    assert _members(cfg, ids["Med"]) == {"3"}, "the row whose file did not take stays where it was"
    assert tags.read_energy_from_file(_file(cfg, "3")) == 5


@pytest.mark.parametrize(
    "change",
    [
        mirror_edits.Change("1", "t", mirror_edits.BAND, "t"),
        mirror_edits.Change("1", "t", "move", "t", genre_row=False),
    ],
    ids=["a-band-that-writes-the-row's-genre", "an-account-edit"],
)
def test_a_write_with_no_file_half_admits_no_change_that_writes_a_row_ahead_of_its_file(banded, change):
    cfg, _ids = banded
    with pytest.raises(ValueError, match="rehearsal"):
        mirror_edits.write(
            cfg, None, mirror_edits.Planned(changes=(change,)), tree_id=DECLARED.tree.id,
            registry=None, files=False,
        )


def test_the_digest_covers_the_band_and_each_playlist_left_and_joined():
    item = band_set.Item("1", band_set.SET, level=3)
    change = mirror_edits.Change("1", "t", mirror_edits.BAND, "t", hand=MARKED, genre_row=False)
    held = band_set.BandPlan(band="low", items=(item,), counts={}, moves={"1": change})
    joined = dataclasses.replace(change, join=(("9", DEEP.display, "Low"),))
    others = [
        dataclasses.replace(held, band="med"),
        dataclasses.replace(held, moves={"1": joined}),
        dataclasses.replace(held, items=(dataclasses.replace(item, peak_was=MARKED),)),
    ]
    assert len({held.digest, *(one.digest for one in others)}) == 4


def test_a_band_set_beside_a_rehearsal_is_said_to_have_moved_its_folder(banded):
    """R-3000: the mirror's writer notes its files for each verb that writes through it."""
    cfg, _ids = banded
    before = watched(cfg)
    _applied("low", "1")
    assert_said_to_have_moved(before, _file(cfg, "1"))


def test_the_plan_refuses_a_calibration_it_cannot_read(banded):
    cfg, _ids = banded
    path = config.state_path(metadata_cli.STATE_KEY_VOCAL_CALIBRATION, cfg)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("{", encoding="utf-8")
    before = _state(cfg)
    code, out = drive(["tag", "energy", "low", "1"])
    assert code not in (int(ExitCode.OK), int(ExitCode.DECISION_REQUIRED)), out
    assert _state(cfg) == before
    with pytest.raises(CratekitError):
        metadata_cli.load_vocal_threshold(cfg)


def _held_vocal(cfg, level: int = 50) -> str:
    """Row 1 in Deep House's ``with vox`` beside its band, its file at vocal ``level``."""
    handle = rb_writer.open_db(cfg.library.db_path, unlock=False, cfg=cfg)
    try:
        high = handle.get_playlist(Name="High").one()
        vox = handle.create_playlist("with vox", parent=handle.get_playlist(ID=high.ParentID))
        handle.add_to_playlist(vox, "1")
        handle.session.commit()
        made = str(vox.ID)
    finally:
        rb_writer.close_db(handle)
    assert tags.write_tags(_file(cfg, "1"), {"voxlevel": level})
    return made


def test_with_no_vocal_calibration_the_band_moves_and_with_vox_is_kept(banded):
    """R-3325. Nothing is known of vocals, so the place held stays and a row in none joins none."""
    cfg, ids = banded
    vox = _held_vocal(cfg)
    # As vocal as row 1 by its file, so a join by the bare score would be seen.
    assert tags.write_tags(_file(cfg, "2"), {"voxlevel": 50})
    assert metadata_cli.load_vocal_threshold(cfg) is None

    refused = _gated("low", "1", "2")
    shown = {one["content_id"]: (one["leaves"], one["joins"]) for one in _shown(refused)}
    moved = ([f"{DEEP.display} / High"], [f"{DEEP.display} / Low"])
    assert shown == {"1": moved, "2": moved}, "the gate names the places as they are written"
    _applied("low", "1", "2")

    assert _members(cfg, ids["Low"]) == {"1", "2"} and _members(cfg, ids["High"]) == set()
    assert _members(cfg, vox) == {"1"}


@pytest.mark.parametrize("level, kept", [(6, {"1"}), (4, set())], ids=["above", "below"])
def test_with_a_vocal_calibration_with_vox_is_read_as_before(banded, level, kept):
    """The cut decides: a track it reads above keeps ``with vox``, one below leaves it."""
    cfg, ids = banded
    vox = _held_vocal(cfg, level)
    _calibrated(cfg)

    _applied("low", "1")

    assert _members(cfg, ids["Low"]) == {"1"} and _members(cfg, vox) == kept


def test_with_no_vocal_calibration_both_genre_folders_keep_their_with_vox(banded):
    cfg, _ids = banded
    vox = _held_vocal(cfg)
    afro = _afro(cfg, "Low", "High", "with vox")
    assert tags.write_tags(_file(cfg, "1"), {"secondgenre": "Afro House"})
    handle = rb_writer.open_db(cfg.library.db_path, unlock=False, cfg=cfg)
    try:
        for name in ("High", "with vox"):
            handle.add_to_playlist(handle.get_playlist(ID=afro[name]), "1")
        handle.session.commit()
    finally:
        rb_writer.close_db(handle)

    _applied("low", "1")

    assert _members(cfg, afro["Low"]) == {"1"} and _members(cfg, afro["High"]) == set()
    assert (_members(cfg, vox), _members(cfg, afro["with vox"])) == ({"1"}, {"1"})
