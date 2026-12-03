"""U127 (R-841): every native landing writes the vox My Tag from the file's score, D1 applying.

A row at or above the calibrated cut joins carrying the tag in the same gated commit; an
unscored file is named and never tagged, no calibration tags nothing, and no tag is taken off."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from cratekit.adopt import placements as adopt_placements
from cratekit.core import config, rb_writer, session, tags
from cratekit.core.exit_codes import ExitCode
from cratekit.intake import land_cli, native
from cratekit.write import metadata_cli
from tests import test_intake_land_native as land
from tests.cli_drive import drive
from tests.test_intake_land_hearts_native import cfg as cfg  # noqa: PLC0414 - the fixture
from tests.test_intake_land_native import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_intake_land_native import _release_process_locks as _release_process_locks
from tests.test_intake_land_native import acknowledged as acknowledged  # noqa: PLC0414
from tests.test_intake_land_native import library as library  # noqa: PLC0414
from tests.test_intake_land_native import machine as machine  # noqa: PLC0414
from tests.test_intake_land_native import native_library as native_library  # noqa: PLC0414
from tests.test_intake_land_native import silence as silence  # noqa: PLC0414
from tests.test_rb_writer_db import _row

#: The with vox cut this library is calibrated at, the live library's own.
CUT = 5.0
#: The Vocals category and its vox value, as the vocals verb leaves them.
CATEGORY_ID = "9000"
VOX_ID = "9001"


def _calibrate(cfg: config.Config, threshold: float = CUT) -> None:
    """Record a with vox cut for this library, the way a calibration leaves one."""
    path = config.state_path(metadata_cli.STATE_KEY_VOCAL_CALIBRATION, cfg)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"threshold": threshold}), encoding="utf-8")


def _my_tag(tag_id: str, name: str, parent: str, uuid: str, *, removed: int = 0, seq: int = 0):
    """A djmdMyTag row: a category under ``root``, else a value under its category."""
    return ("DjmdMyTag", dict(ID=tag_id, Name=name, Attribute=1 if parent == "root" else 0,
                              ParentID=parent, Seq=seq, UUID=uuid, rb_local_deleted=removed))


def _add_rows(cfg: config.Config, *rows: tuple[str, dict]) -> None:
    """Add each (table class name, columns) row to the disposable library, skipping an ID it holds."""
    from pyrekordbox.db6 import tables
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session
    engine = create_engine(f"sqlite:///{cfg.library.db_path}")
    with Session(engine) as db_session:
        for table, columns in rows:
            kind = getattr(tables, table)
            if db_session.get(kind, columns["ID"]) is None:
                db_session.add(_row(kind, **columns))
        db_session.commit()
    engine.dispose()


def _seed_vocals(cfg: config.Config, *tagged: str) -> None:
    """The Vocals category and its vox value, and these rows carrying the tag."""
    marks = (("DjmdSongMyTag", dict(ID=f"vox-{one}", MyTagID=VOX_ID, ContentID=one, TrackNo=0,
                                    UUID=f"vox-{one}", rb_local_deleted=0)) for one in tagged)
    _add_rows(cfg, _my_tag(CATEGORY_ID, metadata_cli.CATEGORY, "root", "vocals-category"),
              _my_tag(VOX_ID, metadata_cli.VALUE_VOX, CATEGORY_ID, "vox-value"), *marks)


def _scored(cfg: config.Config, silence: Path, name: str, voxlevel: int | None) -> Path:
    """A staged file carrying this score, or none at all."""
    path = land._stage(cfg, silence, name)
    if voxlevel is not None:
        assert tags.write_tags(path, {"voxlevel": str(voxlevel)})
    return path


def _content_id(cfg: config.Config, name: str) -> str:
    path = str(land._music(cfg) / name)
    ((content_id,),) = land._query(cfg, "SELECT ID FROM djmdContent WHERE FolderPath = ?", path)
    return str(content_id)


def _vox_tagged(cfg: config.Config) -> frozenset[str]:
    """What adoption reads to file a vocal sub, through adoption's own reader."""
    db = rb_writer.open_db(Path(cfg.library.db_path), cfg=cfg)
    try:
        return adopt_placements.vox_tagged(db) or frozenset()
    finally:
        rb_writer.close_db(db)


def _refused_at_the_commit(cfg: config.Config, monkeypatch) -> None:
    """A refusal at the commit rolls back the tag pending on the landing's handle with its rows."""
    run_id = land._answered(land._land(), land_cli.NATIVE_GATE)[1]

    def refuse_commit(db, **_kwargs):
        raise rb_writer.RekordboxUnavailable(
            rb_writer._cause("cloud-sync-active", "a probe refusal at the commit"))
    monkeypatch.setattr(rb_writer, "commit_guarded", refuse_commit)
    code, acted = drive(["--run", run_id, *land._land()])
    assert code != int(ExitCode.OK), acted
    assert land._query(cfg, "SELECT COUNT(*) FROM djmdSongMyTag") == [(0,)]


@pytest.fixture
def calibrated(native_library):
    """The cut over library, calibrated, holding the Vocals category and nothing tagged."""
    cfg = native_library[0]
    _calibrate(cfg)
    _seed_vocals(cfg)
    return cfg


# The score against the cut
@pytest.mark.parametrize(
    ("voxlevel", "tagged"), [(60, True), (5, True), (4, False), (0, False)],
    ids=["above", "exactly-at-the-cut", "below", "zero"])
def test_a_landed_row_is_tagged_vox_exactly_when_its_score_clears_the_cut(
        calibrated, silence, voxlevel, tagged):
    cfg = calibrated
    _scored(cfg, silence, "One.flac", voxlevel)
    acted, refused = land._lands()
    shown = refused["cause"]["detail"]["shown"]
    (item,) = [i for i in shown["items"] if i["action"] == native.ADD]
    assert item["voxlevel"] == voxlevel and item["vox"] is tagged
    content_id = _content_id(cfg, "One.flac")
    # What adoption reads: a tagged row is filed under its bucket's with vox.
    assert (content_id in _vox_tagged(cfg)) is tagged
    (landed,) = [i for i in acted["data"]["items"] if i.get("content_id") == content_id]
    assert landed["vox"] is tagged, "the report's read back disagrees with the table"
    assert acted["data"]["totals"].get("vox tagged", 0) == int(tagged)
    # A scored file, tagged or not, is not a warning.
    assert [w["code"] for w in acted["warnings"]] == [land_cli.AWAITING_ANALYSIS]


@pytest.mark.parametrize(("detector", "tagged"), [(None, True), ("rekordbox", False)])
def test_a_landed_level_is_held_to_the_cut_of_what_scored_it(calibrated, silence, detector, tagged):
    """U973: a level rekordbox scored is held to rekordbox's cut, 10 by default, not the model's 5."""
    cfg = calibrated
    path = _scored(cfg, silence, "One.flac", 7)
    if detector:
        assert tags.write_tags(path, {"voxdetector": detector})
    _acted, refused = land._lands()
    (item,) = [i for i in refused["cause"]["detail"]["shown"]["items"] if i["action"] == native.ADD]
    assert item["vox"] is tagged
    assert (_content_id(cfg, "One.flac") in _vox_tagged(cfg)) is tagged


def test_the_tag_is_written_under_the_vocals_category_and_a_file_with_no_level_waits_on_adopt(
        calibrated, silence):
    """The vocals verb's writer, counted under its own key; a file with no level is
    counted, says where its level comes from, and is warned about nowhere (U974)."""
    cfg = calibrated
    _scored(cfg, silence, "One.flac", 60)
    _scored(cfg, silence, "Two.flac", 30)
    _scored(cfg, silence, "Three.flac", 2)
    _scored(cfg, silence, "Unscored.flac", None)
    acted, refused = land._lands()
    values = land._query(cfg, "SELECT ID FROM djmdMyTag WHERE Name = ?", metadata_cli.VALUE_VOX)
    assert values == [(VOX_ID,)], "a second vox value was made beside the library's"
    tagged = {_content_id(cfg, name) for name in ("One.flac", "Two.flac")}
    rows = land._query(cfg, "SELECT ContentID FROM djmdSongMyTag WHERE MyTagID = ?", VOX_ID)
    assert sorted(str(r[0]) for r in rows) == sorted(tagged)
    assert _vox_tagged(cfg) == tagged
    (record,) = session.records(cfg)
    counts = {change.tree: change.created for change in record.change.trees}
    assert counts[metadata_cli.CHANGE_KEY] == 2
    assert acted["data"]["totals"]["vox tagged"] == 2
    said = "1 file(s) carry no vocal level and get no tag, since " + land_cli.VOCAL_LEVELS_LATER
    assert refused["cause"]["detail"]["shown"]["vox My Tag"].endswith("; " + said)
    assert acted["data"]["totals"][land_cli.VOCAL_LEVELS_TOTAL] == said
    assert "crate analyze adopt after the visit" in said
    codes = [w["code"] for w in acted["warnings"]]
    assert codes == [land_cli.AWAITING_ANALYSIS], "a file with no level is warned about nowhere"


def test_a_library_with_another_category_only_gains_the_vocals_category(cfg, silence):
    """No Vocals category but one to copy a shape from: made as the vocals verb would make it."""
    _calibrate(cfg)
    _add_rows(cfg, _my_tag("8000", "Mood", "root", "mood"))
    _scored(cfg, silence, "One.flac", 60)
    land._lands()
    assert _vox_tagged(cfg) == {_content_id(cfg, "One.flac")}


# Never a guess
def test_a_batch_landed_wholly_unscored_tags_none_says_why_and_warns_nothing(
        calibrated, silence):
    """U974: every batch lands with no level now, so the gate screen and the applied
    envelope each say it in one line, and nothing is a warning (U181's went)."""
    cfg = calibrated
    for name in ("One.flac", "Two.flac", "Three.flac"):
        _scored(cfg, silence, name, None)
    shown = land._shown(land._land())
    assert shown["vox My Tag"] == (
        "0 of 3 added row(s), each whose voxlevel is at or above the cut 5; 3 file(s) "
        "carry no vocal level and get no tag, since vocal levels come from rekordbox "
        "through crate analyze adopt after the visit"
    )
    assert "warnings" not in shown
    acted, _refused = land._lands()
    assert _vox_tagged(cfg) == set()
    assert [w["code"] for w in acted["warnings"]] == [land_cli.AWAITING_ANALYSIS]
    assert acted["data"]["totals"][land_cli.VOCAL_LEVELS_TOTAL].startswith("3 file(s)")
    assert "vox tagged" not in acted["data"]["totals"]


def test_a_batch_whose_every_file_carries_a_level_says_nothing_of_later_levels(
        calibrated, silence):
    """A batch scored by hand is tagged as before, with no line about adopt."""
    cfg = calibrated
    _scored(cfg, silence, "One.flac", 60)
    shown = land._shown(land._land())
    assert "rekordbox" not in shown["vox My Tag"]
    acted, _refused = land._lands()
    assert land_cli.VOCAL_LEVELS_TOTAL not in acted["data"]["totals"]
    assert _vox_tagged(cfg) == {_content_id(cfg, "One.flac")}


def _uncalibrated(cfg: config.Config) -> str:
    """R-276's reading: no calibration is no cut, never the default one."""
    _seed_vocals(cfg)
    return native.VOX_UNCALIBRATED


def _no_category(cfg: config.Config) -> str:
    """The writer invents no category's shape, so the batch lands saying no tag is written."""
    _calibrate(cfg)
    return native.VOX_NO_CATEGORY


def _unreadable(cfg: config.Config) -> str:
    """An unreadable calibration is named and the rows land, the batch never held over a tag."""
    _seed_vocals(cfg)
    path = config.state_path(metadata_cli.STATE_KEY_VOCAL_CALIBRATION, cfg)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("{not json", encoding="utf-8")
    return "could not be read"


@pytest.mark.parametrize("blocked", [_uncalibrated, _no_category, _unreadable])
def test_a_tag_that_cannot_be_written_tags_nothing_says_why_and_lands_the_batch(
        cfg, silence, blocked):
    said = blocked(cfg)
    categories = land._query(cfg, "SELECT COUNT(*) FROM djmdMyTag")
    _scored(cfg, silence, "One.flac", 60)
    acted, refused = land._lands()
    assert said in refused["cause"]["detail"]["shown"]["vox My Tag"]
    assert acted["data"]["totals"]["added"] == 1
    assert "vox tagged" not in acted["data"]["totals"]
    assert _vox_tagged(cfg) == frozenset()
    assert land._query(cfg, "SELECT COUNT(*) FROM djmdMyTag") == categories, "a category was made"
    assert [w["code"] for w in acted["warnings"]] == [
        land_cli.AWAITING_ANALYSIS, land_cli.VOX_NOT_WRITTEN,
    ]
    assert said in acted["warnings"][1]["message"]
    # U974: no reason sends a person to score with the model before the visit, and
    # the gate line and the applied total each say where the level comes from.
    shown = refused["cause"]["detail"]["shown"]["vox My Tag"]
    assert land_cli.VOCAL_LEVELS_LATER in shown
    total = acted["data"]["totals"][land_cli.VOCAL_LEVELS_TOTAL]
    assert total.startswith("1 added row(s) get no vox My Tag at this landing, as vox-not-written")
    assert total.endswith("comes from rekordbox through crate analyze adopt after the visit")
    assert "analyze run" not in shown and "analyze vocals" not in shown


def test_a_tag_written_under_a_removed_category_is_said_and_never_counted(calibrated, silence):
    """Over a removed Vocals category the read back counts no tag and names the row."""
    cfg = calibrated
    land._execute(cfg, "UPDATE djmdMyTag SET rb_local_deleted = 1 WHERE ID = ?", CATEGORY_ID)
    _scored(cfg, silence, "One.flac", 60)
    acted = land._lands()[0]
    assert "vox tagged" not in acted["data"]["totals"]
    (item,) = [i for i in acted["data"]["items"] if i.get("content_id")]
    assert item["vox"] is False
    (warning,) = [w for w in acted["warnings"] if w["code"] == land_cli.VOX_NOT_WRITTEN]
    assert "One.flac" in warning["message"] and "removed" in warning["message"]


# Additive only
def test_a_hand_placed_tag_on_a_row_already_present_survives(calibrated, silence):
    """A row the collection held keeps its hand tag whatever its file scores (U164)."""
    cfg = calibrated
    _scored(cfg, silence, "Zero.flac", 1)
    land._lands()
    _scored(cfg, silence, "One.flac", 60)
    _scored(cfg, silence, "Two.flac", 1)
    land._hold(cfg, "held-2", str(land._music(cfg) / "Two.flac"))
    _seed_vocals(cfg, "held-2")
    land._lands()
    assert _vox_tagged(cfg) == {"held-2", _content_id(cfg, "One.flac")}
    held = "SELECT COUNT(*) FROM djmdSongMyTag WHERE ContentID = 'held-2'"
    assert land._query(cfg, held) == [(1,)]


def test_a_refused_commit_leaves_no_tag(calibrated, silence, monkeypatch):
    _scored(calibrated, silence, "One.flac", 60)
    _refused_at_the_commit(calibrated, monkeypatch)


# What is approved
def test_the_screen_counts_the_tagged_rows_and_the_digest_moves_with_a_tag_and_the_cut(
        calibrated, silence):
    """A rescore across the cut, or a recalibration, is another plan."""
    cfg = calibrated
    path = _scored(cfg, silence, "One.flac", 2)
    _scored(cfg, silence, "Two.flac", 1)
    first = land._shown(land._land())
    assert tags.write_tags(path, {"voxlevel": "60"})
    second = land._shown(land._land())
    _calibrate(cfg, 6.0)
    third = land._shown(land._land())
    assert second["vox My Tag"] == "1 of 2 added row(s), each whose voxlevel is at or above the cut 5"
    target = str(land._music(cfg) / "One.flac")
    vox = [{i["to"]: i["vox"] for i in one["items"]}[target] for one in (first, second, third)]
    assert vox == [False, True, True]
    assert len({first["digest"], second["digest"], third["digest"]}) == 3


def _plan(rows: tuple[native.RowPlan, ...], **fields) -> native.NativePlan:
    """A plan of these rows and nothing else, for the engine's pure answers."""
    return native.NativePlan(
        tree_id="intake", root_id="root", root_name="INBOX", playlist="batch", database=Path("/db"),
        device_id="d", master_db_id="1", base_drive=None, current_drive=None, rows=rows, link=None,
        digest="", **fields)


def _added(name: str, **fields) -> native.RowPlan:
    return native.RowPlan(
        source=Path(f"/staging/{name}"), target=Path(f"/music/{name}"), action=native.ADD,
        title=name, folder_path=f"/music/{name}", file_name=name, file_size=1, file_type=1,
        content_link=None, **fields)


def test_the_engine_digest_covers_each_rows_score_and_answer():
    """At the engine, without the file's fingerprint: tagged or not is two plans, as two scores."""
    cut = {"vox_cut": CUT}
    tagged = native.identity(_plan((_added("One.flac", voxlevel=60, vox=True),), **cut))
    untagged = native.identity(_plan((_added("One.flac", voxlevel=60, vox=False),), **cut))
    rescored = native.identity(_plan((_added("One.flac", voxlevel=61, vox=True),), **cut))
    assert tagged != untagged
    assert tagged != rescored


def test_a_blocked_plan_names_no_file_unscored():
    """A blocked tag reads no score, so no file is called unscored: the block is said once."""
    rows = (_added("One.flac"), _added("Two.flac"))
    assert _plan(rows, vox_cut=CUT, vox_blocked=native.VOX_NO_CATEGORY).vox_unscored() == ()
    assert _plan(rows, vox_blocked=native.VOX_UNCALIBRATED).vox_unscored() == ()
    unscored = _plan(rows, vox_cut=CUT).vox_unscored()
    assert [row.target.name for row in unscored] == ["One.flac", "Two.flac"]


# U1026: the landing records the vocal tags it gave, so a hand removal is told


@pytest.mark.parametrize(("voxlevel", "carried"), [(60, ["vox"]), (0, [])], ids=["vox", "none"])
def test_a_landing_records_each_row_it_made_with_the_vocal_tags_it_gave(
        calibrated, silence, voxlevel, carried):
    from cratekit.write import row_baseline

    cfg = calibrated
    _scored(cfg, silence, "One.flac", voxlevel)
    land._lands()
    content_id = _content_id(cfg, "One.flac")
    recorded = row_baseline.read_recorded(cfg).values[row_baseline.VOCALS]
    assert recorded[content_id] == tuple(carried)


def test_a_landing_records_the_genre_of_each_row_it_made(calibrated, silence):
    from cratekit.write import row_baseline

    cfg = calibrated
    _scored(cfg, silence, "One.flac", 60)
    land._lands()
    content_id = _content_id(cfg, "One.flac")
    assert content_id in row_baseline.read_recorded(cfg).values[row_baseline.GENRE]
