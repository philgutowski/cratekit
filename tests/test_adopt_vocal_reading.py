"""U973: ``crate analyze adopt`` gives each row rekordbox's vocal reading.

The pure halves first: the one answer to whether a level clears the cut for
what scored it, the settings, the tag in every container, and each reader
that compares a level with the cut. Then the verb through the real dispatcher
on the native landing suite's disposable database, rekordbox's Vocal analysis
simulated by a ``.2EX`` built to the layout U971 measured. D1 applies.
"""

from __future__ import annotations

import json
import math
import pickle
import shutil
import sqlite3
from dataclasses import replace
from pathlib import Path

import mutagen
import pytest

from cratekit.analysis import head_adopt as ha
from cratekit.analysis import head_adopt_cli, head_vocal
from cratekit.core import analysis_store, config, routing, session, tags
from cratekit.core.exit_codes import ExitCode
from cratekit.write import metadata_cli, rebuild
from tests._containers import synth_container
from tests.cli_drive import drive
from tests.test_analyze_adopt import (
    VERB,
    _applied,
    _changed_columns,
    _content,
    _file,
    _id,
    _items,
    _surfaces,
    _two_acts,
    plan_handle,
)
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
from tests.test_config import valid_data
from tests.test_intake_land_vox_native import _seed_vocals, _vox_tagged
from tests.test_no_beatgrid_ever import FORBIDDEN_TAG_KEYS
from tests.test_restore_tags import _restore

#: A cut with the library's model cut and rekordbox's apart, as A243 found them.
CUT = routing.VocalCut(3.0, rekordbox=10.0)


# 1. The one answer, pure


@pytest.mark.parametrize(
    ("level", "detector", "cut", "clears"),
    [
        pytest.param(5, None, CUT, True, id="the-model-at-5-clears-its-3"),
        pytest.param(5, "rekordbox", CUT, False, id="rekordbox-at-5-is-under-its-10"),
        pytest.param(10, "rekordbox", CUT, True, id="rekordbox-at-its-cut-clears"),
        pytest.param(9, "rekordbox", CUT, False, id="rekordbox-one-under"),
        pytest.param(3, None, CUT, True, id="the-model-at-its-cut-clears"),
        pytest.param(2, None, CUT, False, id="the-model-one-under"),
        pytest.param(5, "someone-else", CUT, True, id="another-name-reads-as-the-model"),
        pytest.param(5, "rekordbox", 3.0, True, id="a-bare-number-is-one-cut-for-all"),
        pytest.param(None, "rekordbox", CUT, False, id="no-level"),
        pytest.param(50, "rekordbox", None, False, id="no-cut"),
    ],
)
def test_a_level_is_held_to_the_cut_of_what_scored_it(level, detector, cut, clears):
    assert routing.clears_vocal_cut(level, detector, cut) is clears
    assert routing.routes_with_vox(level, cut, detector) is clears
    assert metadata_cli.clears_vocal_cut is routing.clears_vocal_cut


def test_the_cut_reads_as_the_model_s_and_survives_a_pickle_and_json():
    assert CUT == 3.0 and isinstance(CUT, float)
    again = pickle.loads(pickle.dumps(CUT))
    assert (float(again), again.rekordbox) == (3.0, 10.0)
    assert json.dumps({"cut": CUT}) == '{"cut": 3.0}'


def test_every_cut_the_vocals_verb_hands_out_carries_rekordbox_s(tmp_path, monkeypatch):
    cfg = config.from_dict(valid_data(tmp_path / "library", analysis={"rekordbox_vocal_cut": 25}))
    monkeypatch.setattr(metadata_cli, "load_vocal_calibration", lambda cfg_: {"threshold": 4.0})
    for cut in (metadata_cli.load_vocal_threshold(cfg), metadata_cli.vocal_cut(cfg)):
        assert (float(cut), cut.rekordbox) == (4.0, 25.0)
    monkeypatch.setattr(metadata_cli, "load_vocal_calibration", lambda cfg_: None)
    assert metadata_cli.load_vocal_threshold(cfg) is None
    default = metadata_cli.vocal_cut(cfg)
    assert (float(default), default.rekordbox) == (metadata_cli.DEFAULT_VOCAL_THRESHOLD, 25.0)


def test_the_hand_answer_still_outranks_a_level_rekordbox_scored():
    assert metadata_cli.vocal_tag_values(50, "F", CUT, "no", detector="rekordbox") == []
    assert metadata_cli.vocal_tag_values(1, None, CUT, "yes", detector="rekordbox") == ["vox"]
    assert metadata_cli.vocal_tag_values(5, None, CUT, detector="rekordbox") == []
    assert metadata_cli.vocal_tag_values(5, None, CUT) == ["vox"]


# 2. The settings


def test_the_floor_and_cut_default_to_the_trial_s_go():
    held = config.AnalysisConfig()
    assert (held.rekordbox_vocal_strength, held.rekordbox_vocal_cut) == (1, 10.0)


@pytest.mark.parametrize("value", [0, 5, -1, 1.5, True, "1"], ids=repr)
def test_a_floor_outside_the_four_strengths_is_refused_at_load(tmp_path, value):
    data = valid_data(tmp_path / "library", analysis={"rekordbox_vocal_strength": value})
    assert any("analysis.rekordbox_vocal_strength must be" in one for one in config.validate(data))


@pytest.mark.parametrize("value", [0, 0.0, -1.0, True, "ten", math.nan, math.inf, 100.5], ids=repr)
def test_a_cut_that_is_not_a_percent_above_zero_is_refused_at_load(tmp_path, value):
    data = valid_data(tmp_path / "library", analysis={"rekordbox_vocal_cut": value})
    assert any("analysis.rekordbox_vocal_cut must be" in one for one in config.validate(data))


@pytest.mark.parametrize(("floor", "cut"), [(1, 10), (4, 100), (2, 0.5)])
def test_a_floor_and_cut_in_range_load(tmp_path, floor, cut):
    data = valid_data(
        tmp_path / "library",
        analysis={"rekordbox_vocal_strength": floor, "rekordbox_vocal_cut": cut},
    )
    assert config.validate(data) == []
    loaded = config.from_dict(data).analysis
    assert (loaded.rekordbox_vocal_strength, loaded.rekordbox_vocal_cut) == (floor, cut)


# 3. The tag, in every container


@pytest.mark.parametrize("suffix", [".flac", ".aiff", ".wav", ".mp3", ".m4a", ".ogg"])
def test_every_container_takes_the_detector_tag_and_no_key_tempo_or_grid(tmp_path, suffix):
    path = synth_container(tmp_path, suffix)

    assert tags.write_tags(path, {"voxlevel": "40", "voxdetector": "rekordbox"})

    assert metadata_cli.read_vocal_level(path) == (40, "rekordbox")
    handle = mutagen.File(path)
    keys = {str(key).lower() for key in (handle.tags or {}).keys()}
    assert not keys & {name.lower() for name in FORBIDDEN_TAG_KEYS}, keys
    # U974: the model's level names the model, in every container too.
    assert tags.write_tags(path, {"voxdetector": metadata_cli.DETECTOR_MODEL})
    assert metadata_cli.read_vocal_level(path) == (40, "panns-cnn14")


# 4. Each reader that compares a level with the cut


def _truth(level: int, detector: str | None) -> rebuild.Truth:
    return rebuild.Truth(location="/x.flac", genre="Deep House", energy=5, voxlevel=level,
                         voxdetector=detector)


def test_the_rebuild_files_a_level_by_its_detector_s_cut():
    """The rebuild, converge, route resort and route inbox all derive through here."""
    from cratekit.core import taxonomy

    declared = taxonomy.default_taxonomy()

    def placed(level: int, detector: str | None) -> set[str]:
        out, _gaps = rebuild.derive_from_taxonomy(
            declared, [_truth(level, detector)], vocal_threshold=CUT, tools=None
        )
        return {entry.sub for entry in out}

    bare = placed(0, None)
    assert placed(5, None) > bare, "the model's 5 clears its 3 and files the vocal sub"
    assert placed(5, "rekordbox") == bare, "rekordbox's 5 is under its 10"
    assert placed(10, "rekordbox") == placed(5, None)


def test_the_rebuild_reads_the_detector_off_the_file(tmp_path, silence):
    path = tmp_path / "a.flac"
    shutil.copyfile(silence, path)
    assert tags.write_tags(path, {"voxlevel": "7", "voxdetector": "rekordbox"})
    truth = rebuild.read_truth(path)
    assert (truth.voxlevel, truth.voxdetector) == (7, "rekordbox")


@pytest.mark.parametrize(("detector", "score"), [(None, 0.3), ("rekordbox", 1.0)])
def test_the_set_builder_scores_a_level_by_its_detector_s_cut(detector, score):
    from cratekit.modules.tools import setbuilder

    assert setbuilder.vocal_score(5, 50, threshold=CUT, detectors=(detector, None)) == score


@pytest.mark.parametrize(("detector", "kind"), [(None, "agrees"), ("rekordbox", "tagged-under-cut")])
def test_the_vocals_audit_sorts_a_level_by_its_detector_s_cut(detector, kind):
    from cratekit.vocals import audit

    sorted_as = audit.classify(level=5, tagged=True, hand=None, resolved=True, cut=CUT,
                               detector=detector)
    assert sorted_as == {"agrees": audit.AGREES, "tagged-under-cut": audit.TAGGED_UNDER_CUT}[kind]


@pytest.mark.parametrize(("detector", "said"), [(None, "yes"), ("rekordbox", "no")])
def test_swipe_s_scored_answer_holds_a_level_to_its_detector_s_cut(
    tmp_path, monkeypatch, detector, said
):
    from cratekit.swipe import deal_cli

    monkeypatch.setattr(metadata_cli, "read_vocal_level", lambda path: (5, detector))
    assert deal_cli._model_vocals(tmp_path / "a.flac", CUT) == said


def test_the_model_s_cut_is_fitted_on_the_model_s_levels_alone(tmp_path, silence, monkeypatch):
    from cratekit.analysis import calibrate

    paths = []
    for name, level, detector in (("a", 2, None), ("b", 90, "rekordbox"), ("c", 40, None)):
        path = tmp_path / f"{name}.flac"
        shutil.copyfile(silence, path)
        fields = {"voxlevel": str(level), **({"voxdetector": detector} if detector else {})}
        assert tags.write_tags(path, fields)
        paths.append(path)
    seen: list[list[float]] = []

    def fitted(scores):
        seen.append(list(scores))
        raise RuntimeError("read")

    monkeypatch.setattr(calibrate, "otsu_threshold", fitted)
    with pytest.raises(RuntimeError, match="read"):
        calibrate._calibrate_vocals(None, tmp_path, paths)
    assert seen == [[2.0, 40.0]]


# 5. The verb


#: The rows the visit fixture lands, each with what rekordbox's Vocal analysis
#: heard: a percent of frames at strength 1 or above, or a state.
READINGS = {
    "Alpha": 40,  # over the cut: level, detector, vox
    "Bravo": 5,  # under: level and detector only
    "Charlie": 30,  # its head agrees: the vocal answer alone is written
    "Delta": 2,  # tagged vox already, under the cut: kept and warned
    "Echo": "absent",
    "Foxtrot": "unreadable",
    "Hotel": 50,  # a standing No: never gains vox
}


def _frames(percent: int) -> bytes:
    return bytes([1] * percent + [0] * (100 - percent))


def _two_ex(cfg: config.Config, stem: str) -> Path:
    ((stored,),) = _query(cfg, "SELECT AnalysisDataPath FROM djmdContent WHERE ID = ?", _id(cfg, stem))
    return analysis_store.analysis_file(cfg, stored).with_suffix(".2EX")


def _query(cfg: config.Config, sql: str, *params) -> list:
    conn = sqlite3.connect(cfg.library.db_path)
    try:
        return list(conn.execute(sql, params))
    finally:
        conn.close()


def _hear(cfg: config.Config, readings: dict[str, object]) -> None:
    """Write each row's .2EX: a vocal section at a percent, none, or a damaged one."""
    for stem, reading in readings.items():
        path = _two_ex(cfg, stem)
        if reading == "absent":
            path.write_bytes(extended())
        elif reading == "unreadable":
            path.write_bytes(extended(pvdi(_frames(40), header=28)))
        else:
            path.write_bytes(extended(pvdi(_frames(int(reading)))))


@pytest.fixture
def heard(visited, monkeypatch) -> config.Config:
    """The visit landed and analysed with Vocal on, Delta tagged vox, Hotel answered No."""
    cfg = visited
    _seed_vocals(cfg, _id(cfg, "Delta"))
    _hear(cfg, READINGS)
    assert tags.write_tags(_file(cfg, "Alpha"), {"voxgender": "F", "voxlevel": "0"})
    hotel = _id(cfg, "Hotel")
    from cratekit.vocals import mytags

    monkeypatch.setattr(
        mytags, "standing_answers", lambda cfg_, db: metadata_cli.HandAnswers({hotel: "no"})
    )
    return cfg


def _vocal(cfg: config.Config, stem: str) -> tuple[str | None, str | None]:
    read = tags.read_tags(_file(cfg, stem), ("voxlevel", "voxdetector"))
    return read["voxlevel"], read["voxdetector"]


def test_the_plan_shows_each_row_s_vocal_level_before_and_after_and_whether_it_gains_vox(heard):
    cfg = heard
    code, refused = drive(VERB)
    assert code == int(ExitCode.DECISION_REQUIRED), refused

    with plan_handle(cfg) as plan:
        vocals = {item.title.rsplit(" - ", 1)[-1]: item.vocal for item in plan.items}
    assert (vocals["Alpha"].voxlevel, vocals["Alpha"].new_voxlevel, vocals["Alpha"].gains_vox) == (
        "0", "40", True)
    assert (vocals["Bravo"].new_voxlevel, vocals["Bravo"].gains_vox) == ("5", False)
    assert vocals["Delta"].under_cut and not vocals["Delta"].gains_vox
    assert (vocals["Echo"].action, vocals["Foxtrot"].action, vocals["Golf"].action) == (
        "absent", "unreadable", "missing")
    assert (vocals["Hotel"].gains_vox, vocals["Hotel"].no_vox) == (False, head_vocal.NO_VOX_HAND)
    assert plan.changes["vocal"]["vox_gained"] == 2
    assert {"floor": 1, "cut": 10.0} == {"floor": plan.vocal_floor, "cut": plan.vocal_cut}


def test_the_apply_writes_level_detector_and_vox_and_names_the_rest(heard):
    cfg = heard
    before_rows = _content(cfg)

    acted = _applied()

    assert _vocal(cfg, "Alpha") == ("40", "rekordbox")
    assert _vocal(cfg, "Bravo") == ("5", "rekordbox")
    assert _vocal(cfg, "Charlie") == ("30", "rekordbox")
    assert _vocal(cfg, "Hotel") == ("50", "rekordbox")
    for stem in ("Echo", "Foxtrot", "Golf"):
        assert _vocal(cfg, stem) == (None, None), stem
    # THE HEAD IS ADOPTED AS EVER, unread readings and all.
    assert _surfaces(cfg, "Echo")[0] == "05A - 126 - Echo"
    assert _surfaces(cfg, "Charlie")[0] == "01A - 124 - Charlie"
    ids = {stem: _id(cfg, stem) for stem in ("Alpha", "Charlie", "Delta")}
    assert _vox_tagged(cfg) == frozenset(ids.values())
    # NO GENDER: the file's own is left, none is written.
    assert tags.read_tag(_file(cfg, "Alpha"), "voxgender") == "F"
    assert tags.read_tag(_file(cfg, "Bravo"), "voxgender") is None
    # THE TITLE AND NO OTHER COLUMN, and no key, tempo or grid in any file.
    moved = _changed_columns(before_rows, _content(cfg))
    assert set().union(*moved.values()) == {"Title"}
    for stem in READINGS:
        handle = mutagen.File(_file(cfg, stem))
        keys = {str(key).lower() for key in (handle.tags or {}).keys()}
        assert not keys & {name.lower() for name in FORBIDDEN_TAG_KEYS}, (stem, keys)
    codes = {warning["code"]: warning["message"] for warning in acted["warnings"]}
    assert "Echo (absent)" in codes[head_adopt_cli.VOCAL_UNREAD]
    assert "Golf (missing)" in codes[head_adopt_cli.VOCAL_UNREAD]
    assert "Delta" in codes[head_adopt_cli.VOX_UNDER_CUT]
    assert f"Hotel ({head_vocal.NO_VOX_HAND})" in codes[head_adopt_cli.VOX_NOT_GAINED]
    assert head_adopt_cli.ROUTE_RESORT in codes[head_adopt_cli.VOX_TO_FILE]
    assert "2 row(s) gained the vox My Tag" in codes[head_adopt_cli.HEADS_WRITTEN]


def test_a_second_run_writes_nothing_more(heard):
    del heard
    _applied()
    code, again, _refused = _two_acts()
    assert code == int(ExitCode.OK), again
    assert again["outcome"] == "no_op"


def test_leave_holds_the_vocal_answer_out_too(heard):
    cfg = heard
    alpha = _id(cfg, "Alpha")

    acted = _applied([*VERB, "--leave", alpha])

    assert _vocal(cfg, "Alpha") == ("0", None)
    assert alpha not in _vox_tagged(cfg)
    held = {item["content_id"]: item for item in acted["data"]["items"]}[alpha]
    assert (held["reason"], held["vocal"]["action"], held["vocal"]["new_voxlevel"]) == (
        ha.HELD_OUT, head_vocal.HELD, "40")


def test_a_changed_floor_or_cut_changes_the_digest(heard):
    cfg = heard
    with plan_handle(cfg) as plan:
        digest = plan.digest
    for analysis in ({"rekordbox_vocal_cut": 20.0}, {"rekordbox_vocal_strength": 2}):
        moved = replace(cfg, analysis=replace(cfg.analysis, **analysis))
        with plan_handle(moved) as again:
            assert again.digest != digest, analysis


def test_a_reading_changed_after_the_approval_is_refused_and_nothing_written(heard):
    cfg = heard
    code, refused = drive(VERB)
    assert code == int(ExitCode.DECISION_REQUIRED), refused
    decided, envelope = drive(
        ["run", "decide", refused["run_id"], head_adopt_cli.CONFIRM_GATE, "apply", "--actor", "a-person"]
    )
    assert decided == int(ExitCode.OK), envelope
    _hear(cfg, {"Alpha": 60})

    code, acted = drive(["--run", refused["run_id"], *VERB])

    assert code != int(ExitCode.OK)
    assert acted["cause"]["reason"] == "decision-stale"
    assert _vocal(cfg, "Alpha") == ("0", None)
    assert _vox_tagged(cfg) == {_id(cfg, "Delta")}


def test_the_record_keeps_the_vocal_surfaces_and_a_restore_puts_every_one_back(heard):
    cfg = heard
    before = {stem: _vocal(cfg, stem) for stem in READINGS}
    titles = {stem: _surfaces(cfg, stem)[:3] for stem in READINGS}
    _applied()
    (record,) = [r for r in session.records(cfg) if r.workflow == ha.WORKFLOW]
    kept = {Path(entry["path"]).name.rsplit(" - ", 1)[-1]: entry
            for entry in record.detail[head_vocal.RECORD_KEY]}
    assert (kept["Alpha.flac"]["voxlevel"], kept["Alpha.flac"]["voxdetector"]) == ("0", "")
    assert kept["Alpha.flac"]["vox"] is False

    envelope = _restore(record.session_id)

    assert envelope["outcome"] == "ok"
    assert {stem: _vocal(cfg, stem) for stem in READINGS} == before
    assert {stem: _surfaces(cfg, stem)[:3] for stem in READINGS} == titles
    assert _vox_tagged(cfg) == {_id(cfg, "Delta")}


def test_hand_answers_that_cannot_be_read_give_no_row_vox(heard, monkeypatch):
    from cratekit.core.cause import refuse
    from cratekit.vocals import mytags

    def unreadable(cfg_, db):
        raise refuse("row-baseline-unreadable", "the baseline is not JSON", origin=("test",))

    monkeypatch.setattr(mytags, "standing_answers", unreadable)
    cfg = heard

    acted = _applied()

    assert _vox_tagged(cfg) == {_id(cfg, "Delta")}
    assert _vocal(cfg, "Alpha") == ("40", "rekordbox")
    message = {w["code"]: w["message"] for w in acted["warnings"]}[head_adopt_cli.VOX_NOT_GAINED]
    assert head_vocal.NO_VOX_HAND_UNREAD in message


def test_a_vox_taken_off_by_hand_is_never_put_back(heard, monkeypatch):
    from cratekit.vocals import mytags

    cfg = heard
    alpha = _id(cfg, "Alpha")
    answers = metadata_cli.HandAnswers({})
    answers.withheld = {alpha: frozenset({metadata_cli.VALUE_VOX})}
    monkeypatch.setattr(mytags, "standing_answers", lambda cfg_, db: answers)

    _applied()

    assert alpha not in _vox_tagged(cfg)
    assert _vocal(cfg, "Alpha") == ("40", "rekordbox")


def test_a_batch_with_no_vocal_section_plans_as_before_and_reads_no_hand_answer(visited, monkeypatch):
    """No .2EX anywhere: every item's head is today's, no vocal surface is written."""
    cfg = visited

    def never(*_args, **_kwargs):
        raise AssertionError("the library's vocal facts were read with no reading to judge")

    monkeypatch.setattr(head_vocal, "read_library", never)
    with plan_handle(cfg) as plan:
        assert all(item.vocal.action == "missing" for item in plan.items)
        assert all(item.writes == item.writes_head for item in plan.items)
        assert plan.changes["vocal"]["levels_written"] == 0

    acted = _applied()

    assert all(_vocal(cfg, stem) == (None, None) for stem in _items(acted))
    assert "row(s) gained the vox My Tag" in acted["warnings"][0]["message"]


# 6. Review round one: what a partial apply says, and the guards no test killed


def _warned(acted: dict) -> dict[str, str]:
    return {warning["code"]: warning["message"] for warning in acted["warnings"]}


def test_a_file_that_refuses_its_vocal_write_is_named_for_what_it_kept_and_gains_no_vox(
    heard, monkeypatch
):
    cfg = heard
    charlie = _file(cfg, "Charlie")
    real = tags.write_tags
    monkeypatch.setattr(
        tags, "write_tags", lambda path, fields: False if path == charlie else real(path, fields)
    )

    code, acted, _refused = _two_acts()

    assert code != int(ExitCode.OK)
    assert acted["cause"]["reason"] == head_adopt_cli.UNWRITTEN
    message = acted["cause"]["message"]
    assert "Charlie (keeps its old vocal level and no new vox)" in message
    assert "Alpha" not in message
    assert _id(cfg, "Charlie") not in _vox_tagged(cfg)
    assert _id(cfg, "Alpha") in _vox_tagged(cfg)
    assert "Charlie" not in _warned(acted)[head_adopt_cli.VOX_TO_FILE]


def test_a_file_whose_level_reads_back_otherwise_is_named(heard, monkeypatch):
    cfg = heard
    bravo = _file(cfg, "Bravo")
    real = tags.write_tags

    def wrong(path, fields):
        if path == bravo and "voxlevel" in fields:
            fields = {**fields, "voxlevel": "6"}
        return real(path, fields)

    monkeypatch.setattr(tags, "write_tags", wrong)
    code, acted, _refused = _two_acts()
    assert code != int(ExitCode.OK)
    assert (
        "do not read back as written: 01A - 124 - Bravo (keeps its old title and no new vox, "
        "its vocal level as its file reads)" in acted["cause"]["message"]
    )


def test_a_row_with_no_head_to_adopt_still_takes_its_vocal_answer(heard):
    """Alpha with neither key nor tempo is left no-reference, its file still read back whole."""
    cfg = heard
    from tests.test_analyze_adopt import _execute

    _execute(cfg, "UPDATE djmdContent SET KeyID = NULL, BPM = 0 WHERE ID = ?", (_id(cfg, "Alpha"),))

    acted = _applied()

    alpha = {i["content_id"]: i for i in acted["data"]["items"]}[_id(cfg, "Alpha")]
    assert alpha["reason"] == ha.NO_REFERENCE
    assert _vocal(cfg, "Alpha") == ("40", "rekordbox")
    assert _id(cfg, "Alpha") in _vox_tagged(cfg)


def test_leave_holds_a_row_whose_head_agrees(heard):
    cfg = heard
    acted = _applied([*VERB, "--leave", _id(cfg, "Charlie")])
    assert _vocal(cfg, "Charlie") == (None, None)
    held = {i["content_id"]: i for i in acted["data"]["items"]}[_id(cfg, "Charlie")]
    assert held["reason"] == ha.HELD_OUT


def test_an_unreadable_baseline_refuses_before_any_vox_is_written(heard, monkeypatch):
    from cratekit.core.cause import refuse
    from cratekit.write import row_baseline

    def unreadable(cfg_):
        raise refuse("row-baseline-unreadable", "the baseline is not JSON", origin=("test",))

    monkeypatch.setattr(row_baseline, "assert_readable", unreadable)
    cfg = heard
    code, acted, _refused = _two_acts()
    assert code != int(ExitCode.OK)
    assert acted["cause"]["reason"] == "row-baseline-unreadable"
    assert _vocal(cfg, "Alpha") == ("0", None)


def test_the_vox_written_is_recorded_as_the_vocal_baseline_and_in_the_session(heard):
    from cratekit.core import rb_writer
    from cratekit.write import row_baseline

    cfg = heard
    _applied()
    db = rb_writer.open_db(Path(cfg.library.db_path), cfg=cfg)
    try:
        held = row_baseline.read(cfg, db).values[row_baseline.VOCALS]
    finally:
        rb_writer.close_db(db)
    assert tuple(held[_id(cfg, "Alpha")]) == ("vox",)
    (record,) = [r for r in session.records(cfg) if r.workflow == ha.WORKFLOW]
    trees = {entry.tree: entry.created for entry in record.change.trees}
    assert trees[metadata_cli.CHANGE_KEY] == 2


@pytest.mark.parametrize(
    ("patch", "why"),
    [
        ("writable", head_vocal.NO_VOX_NO_CATEGORY),
        ("tag-unread", head_vocal.NO_VOX_TAG_UNREAD),
    ],
)
def test_a_vox_nobody_could_make_or_read_is_not_given(heard, monkeypatch, patch, why):
    from cratekit.intake import rekordbox_check as rc

    if patch == "writable":
        monkeypatch.setattr(head_vocal.rb_writer, "my_tag_writable", lambda db: False)
    else:
        monkeypatch.setattr(rc, "vox_marked", lambda db: (None, "the tag could not be read"))
    cfg = heard

    acted = _applied()

    assert f"Alpha ({why})" in _warned(acted)[head_adopt_cli.VOX_NOT_GAINED]
    assert _vocal(cfg, "Alpha") == ("40", "rekordbox")


@pytest.mark.parametrize("carried", ["missing", "unread"])
def test_a_vox_that_does_not_read_back_is_said(heard, monkeypatch, carried):
    answer = (frozenset(), "") if carried == "missing" else (None, "the tag could not be read")
    monkeypatch.setattr(head_vocal, "read_back_vox", lambda db: answer)

    acted = _applied()

    said = _warned(acted)[head_adopt_cli.VOX_NOT_CARRIED]
    assert ("do not read back carrying it" in said) is (carried == "missing")
    assert ("could not be read back" in said) is (carried == "unread")


def test_a_tagged_row_a_hand_answered_no_is_neither_under_the_cut_nor_not_gained(heard, monkeypatch):
    from cratekit.vocals import mytags

    cfg = heard
    _hear(cfg, {"Delta": 60})
    delta = _id(cfg, "Delta")
    monkeypatch.setattr(
        mytags, "standing_answers", lambda cfg_, db: metadata_cli.HandAnswers({delta: "no"})
    )
    with plan_handle(cfg) as plan:
        vocal = {item.content_id: item.vocal for item in plan.items}[delta]
    assert (vocal.under_cut, vocal.no_vox, vocal.gains_vox) == (False, "", False)


def test_the_library_scope_rescores_no_level_a_file_carries(heard):
    """U1031: over the whole library a file carrying a level keeps it, its reading unread."""
    cfg = heard
    for stem in READINGS:
        assert tags.write_tags(_file(cfg, stem), {"voxlevel": "7"})
    with plan_handle(cfg, library=True) as plan:
        actions = {item.title.rsplit(" - ", 1)[-1]: item.vocal.action for item in plan.items}
    assert {actions[stem] for stem in READINGS} == {head_vocal.LEVEL_CARRIED}
    assert not any(item.vocal.writes for item in plan.items)


def test_the_vocals_tagger_holds_a_level_to_its_detector_s_cut(tmp_path, silence, monkeypatch):
    from types import SimpleNamespace

    cfg = config.from_dict(valid_data(tmp_path / "library"))
    monkeypatch.setattr(metadata_cli, "load_vocal_calibration", lambda cfg_: {"threshold": 3.0})
    rows = []
    for name, detector in (("model", None), ("rekordbox", "rekordbox")):
        path = tmp_path / f"{name}.flac"
        shutil.copyfile(silence, path)
        assert tags.write_tags(path, {"voxlevel": "5", **({"voxdetector": detector} if detector else {})})
        rows.append((SimpleNamespace(content_id=name), path))
    survey = SimpleNamespace(resolved=rows, totals=SimpleNamespace(as_dict=dict))

    plan = metadata_cli._plan_from(cfg, survey)

    assert [item["content_id"] for item in plan["items"]] == ["model"]


def test_the_set_builder_holds_the_level_named_to_the_model_and_rekordbox_s_to_its_own(tmp_path):
    from cratekit.modules.tools import setbuilder

    cfg = config.from_dict(valid_data(tmp_path / "library"))
    cut = metadata_cli.with_rekordbox(cfg, 3.0)

    def track(name: str, detector: str | None) -> setbuilder.Track:
        return setbuilder.Track(artist=name, title=name, key="08A", bpm=124.0, genre="",
                                energy=None, vox=5, voxgender=None, match=name,
                                voxdetector=detector)

    anchor = setbuilder.Anchor(key="08A", bpm=124.0, owned=True, track=track("a", None))
    from cratekit.core import taxonomy

    scored = setbuilder.rank([(track("m", None), "same"), (track("r", "rekordbox"), "same")],
                             anchor, taxonomy=taxonomy.default_taxonomy(), vox_threshold=cut)
    by = {one.track.match: one.score for one in scored}
    assert by["r"] > by["m"], "the model's 5 stacks two vocals; rekordbox's 5 is under its 10"


def test_the_strength_floor_sets_which_frames_count(heard):
    """Mutation M07: a floor of 2 counts only frames at strength 2 or above."""
    cfg = heard
    path = _two_ex(cfg, "Alpha")
    path.write_bytes(extended(pvdi(bytes([1] * 20 + [2] * 30 + [0] * 50))))
    for floor, level in ((1, "50"), (2, "30")):
        moved = replace(cfg, analysis=replace(cfg.analysis, rekordbox_vocal_strength=floor))
        with plan_handle(moved) as plan:
            alpha = {item.content_id: item.vocal for item in plan.items}[_id(cfg, "Alpha")]
        assert alpha.new_voxlevel == level, floor
