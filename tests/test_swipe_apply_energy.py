"""U1024: a phone energy answer moves the track to that band at ``swipe apply``, and no automatic
pass puts the model's band back.

Driven on U992's disposable database with the routing tree cut over, the rows carrying real
containers, behind the one gate the removals, the favourites and the genres use. D1 applies:
every name is synthesized.
"""

from __future__ import annotations

import dataclasses
import json
import sqlite3
from contextlib import closing
from datetime import datetime

import pytest

from cratekit.core import config, rb_writer, routing, tags
from cratekit.core.exit_codes import ExitCode
from cratekit.organize import mirror_edits
from cratekit.swipe import answers, apply, apply_cli, auto_apply, energies, plan, store
from cratekit.write import hand_marks, metadata_cli, rebuild, routing_pass
from tests import _today
from tests.cli_drive import drive
from tests.test_genre_favorites import AFRO, DECLARED, DEEP
from tests.test_routing_workers import _calibrated
from tests.test_swipe_apply import _answer, _database, _file, _gated
from tests.test_swipe_apply import on as on  # noqa: PLC0414
from tests.test_swipe_apply_genres import _prepare, _row_genre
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

WAITING = str(answers.State.WAITING)
APPLIED = str(answers.State.APPLIED)

#: A bucket the shipped taxonomy files with no energy split.
FLAT = DECLARED.bucket("chill_ambient")


@pytest.fixture(autouse=True)
def today(monkeypatch) -> str:
    """The hand mark's stamp, the day read once and pinned where the write reads it (U1175)."""
    return hand_marks.stamp(_today.pin(monkeypatch))


@pytest.fixture
def banded(tree, db, on, silence):
    """Rows 1 to 3 in Deep House at level 5, filed in its Med band, with Low and High beside it."""
    ids = {name: str(tree.playlist(DEEP, name).ID) for name in ("Low", "High")}
    cfg = _prepare(tree, db, on, silence)
    for row in ("1", "2", "3"):
        assert tags.write_tags(_file(cfg, row), {"energylevel": 5})
    with closing(sqlite3.connect(cfg.library.db_path)) as conn:
        (med,) = conn.execute("SELECT ID FROM djmdPlaylist WHERE Name = 'Med'").fetchone()
    return cfg, {**ids, "Med": str(med)}


def _record(
    tmp_path, cfg, *rows: tuple[str, str, str], prefix: str = "e", second: int = 0, title: str = "track",
) -> None:
    """Each ``(row, kind, value)`` as one phone sent it, in one batch."""
    path = tmp_path / f"batch-{prefix}.json"
    path.write_text(json.dumps({"version": answers.BATCH_VERSION, "answers": [
        {"phone": "phone-a", "id": f"{prefix}{index}", "content_id": row, "artist": "",
         "title": f"{title} {row}", "location": f"{cfg.library.root}/Music/track {row}.flac",
         "kind": kind, "value": value, "phone_time": f"2026-11-20T10:{second:02d}:{index:02d}Z"}
        for index, (row, kind, value) in enumerate(rows)
    ]}), encoding="utf-8")
    code, out = drive(["swipe", "record", str(path)])
    assert code == int(ExitCode.OK), out


def _members(cfg, playlist_id: str) -> set[str]:
    with closing(sqlite3.connect(cfg.library.db_path)) as conn:
        return {
            str(row[0]) for row in conn.execute(
                f"SELECT ContentID FROM {rb_writer.MEMBERSHIP_TABLE} WHERE PlaylistID = ? "
                f"AND COALESCE({rb_writer.SOFT_DELETE_COLUMN}, 0) = 0",
                (playlist_id,),
            )
        }


def _energy_states(cfg) -> dict[str, tuple[str, str]]:
    with store.open_store(cfg) as held:
        return {
            one.answer.answer_id: (str(one.state), one.reason)
            for one in store.history(held) if one.answer.kind is answers.Kind.ENERGY
        }


def _bands_of(cfg, row: str) -> set[str]:
    """The playlists routing files the row's file into, read off its tags as ``route resort`` does."""
    placements, _gaps = rebuild.derive_from_taxonomy(
        DECLARED, [rebuild.read_truth(_file(cfg, row))], vocal_threshold=None, tools=None
    )
    return {routing_pass.destination(DECLARED, one.bucket, one.sub)[1] for one in placements}


def test_low_to_high_moves_the_level_the_mark_and_the_band_behind_the_one_gate(banded, tmp_path, offline, today):
    cfg, ids = banded
    _record(tmp_path, cfg, ("1", "energy", "high"))

    refused = _gated()
    shown = refused["cause"]["detail"]["shown"]
    (item,) = [one for one in shown["items"] if one["content_id"] == "1"]
    assert (item["action"], item["chosen"]) == (energies.ENERGY, "high")
    assert "energy 5 to 7" in item["change"] and "joins Deep House / High" in item["change"]
    assert "leaves Deep House / Med" in item["change"]
    assert len(shown["energy bands"]) == 1
    assert shown["rehearsal"]["energy bands compared, not written there"] == 1
    assert tags.read_energy_from_file(_file(cfg, "1")) == 5, "the gate wrote nothing"

    code, out = _answer(refused)
    assert code == int(ExitCode.OK), out
    assert out["data"]["totals"][energies.ENERGY] == 1
    assert tags.read_energy_from_file(_file(cfg, "1")) == 7, "the nearest level inside High"
    assert tags.read_tag(_file(cfg, "1"), "energyhand") == today
    assert "1" in _members(cfg, ids["High"]) and "1" not in _members(cfg, ids["Med"])
    assert {"2", "3"} <= _members(cfg, ids["Med"]), "no other row moved"
    assert tags.read_energy_from_file(_file(cfg, "2")) == 5
    assert tags.read_genre_from_file(_file(cfg, "1")) == DEEP.display, "the genre is untouched"
    assert _energy_states(cfg) == {"e0": (APPLIED, "")}


def test_a_row_already_in_the_band_and_marked_is_no_effect_and_writes_nothing(banded, tmp_path, offline):
    cfg, ids = banded
    assert tags.write_tags(_file(cfg, "1"), {"energyhand": "2026-11-30"})
    _record(tmp_path, cfg, ("1", "energy", "medium"))
    before = _database(cfg), _file(cfg, "1").read_bytes()

    code, out = drive(["swipe", "apply"])
    assert code == int(ExitCode.OK), out
    (item,) = out["data"]["items"]
    assert (item["action"], item["why"]) == (plan.NO_EFFECT, energies.IN_BAND)
    assert (_database(cfg), _file(cfg, "1").read_bytes()) == before


def test_a_row_already_in_the_band_with_no_mark_is_given_the_mark_alone(banded, tmp_path, offline, today):
    cfg, ids = banded
    _record(tmp_path, cfg, ("1", "energy", "medium"))
    refused = _gated()
    (item,) = refused["cause"]["detail"]["shown"]["items"]
    assert item["action"] == energies.ENERGY and "energy 5 to 5" in item["change"]
    assert "joins" not in item["change"] and "leaves" not in item["change"]
    code, out = _answer(refused)
    assert code == int(ExitCode.OK), out
    assert (tags.read_energy_from_file(_file(cfg, "1")), tags.read_tag(_file(cfg, "1"), "energyhand")) == (5, today)
    assert "1" in _members(cfg, ids["Med"])


def test_a_later_phone_answer_replaces_the_earlier(banded, tmp_path, offline):
    cfg, ids = banded
    _record(tmp_path, cfg, ("1", "energy", "high"), prefix="a", second=0)
    _record(tmp_path, cfg, ("1", "energy", "low"), prefix="b", second=1)
    code, out = _answer(_gated())
    assert code == int(ExitCode.OK), out
    assert tags.read_energy_from_file(_file(cfg, "1")) == 3, "the nearest level inside Low"
    assert "1" in _members(cfg, ids["Low"]) and "1" not in _members(cfg, ids["High"])
    assert _energy_states(cfg) == {
        "a0": (str(answers.State.NO_EFFECT), energies.REPLACED), "b0": (APPLIED, ""),
    }


def test_the_unattended_pass_leaves_an_energy_answer_waiting_with_its_reason(banded, tmp_path, offline):
    cfg, _ids = banded
    _record(tmp_path, cfg, ("1", "energy", "high"))
    with store.open_store(cfg) as held:
        history = store.history(held)
    assert apply.unattended(history) == ()
    assert auto_apply.said(None, on=True, kind="energy") == auto_apply.BY_A_PERSON
    code, out = drive(["swipe", "apply", "--unattended"])
    assert code == int(ExitCode.OK), out
    assert out["data"]["items"] == []
    assert _energy_states(cfg) == {"e0": (WAITING, "")}
    assert tags.read_energy_from_file(_file(cfg, "1")) == 5


def test_a_bucket_with_no_energy_split_keeps_the_row_by_name(banded, tmp_path, offline):
    cfg, _ids = banded
    assert tags.write_genre(_file(cfg, "1"), FLAT.display)
    _record(tmp_path, cfg, ("1", "energy", "high"), ("2", "energy", "high"))
    refused = _gated()
    shown = refused["cause"]["detail"]["shown"]
    items = {one["content_id"]: one for one in shown["items"]}
    assert (items["1"]["action"], items["1"]["why"]) == (plan.KEPT, energies.NO_SPLIT)
    assert any("track 1" in line and energies.NO_SPLIT in line for line in shown["kept"])
    code, out = _answer(refused)
    assert code == int(ExitCode.OK), out
    assert tags.read_energy_from_file(_file(cfg, "1")) == 5
    assert _energy_states(cfg)["e0"] == (str(answers.State.KEPT), energies.NO_SPLIT)
    assert tags.read_energy_from_file(_file(cfg, "2")) == 7


def test_a_genre_written_on_the_same_pass_leaves_the_band_for_the_next(banded, tmp_path, offline):
    cfg, _ids = banded
    _record(tmp_path, cfg, ("1", "genre", AFRO.display), ("1", "energy", "high"))
    code, out = _answer(_gated())
    assert code == int(ExitCode.OK), out
    assert tags.read_genre_from_file(_file(cfg, "1")) == AFRO.display
    assert tags.read_energy_from_file(_file(cfg, "1")) == 5
    assert _energy_states(cfg) == {"e1": (WAITING, "")}


def test_a_disliked_row_leaving_on_the_pass_gets_the_removal_alone(banded, tmp_path, offline):
    cfg, _ids = banded
    _record(tmp_path, cfg, ("3", "dislike", ""), ("3", "energy", "high"))
    refused = _gated()
    items = {(one["content_id"], one["action"]) for one in refused["cause"]["detail"]["shown"]["items"]}
    assert ("3", plan.NO_EFFECT) in items and ("3", plan.OFFERED) in items


def test_the_hand_band_is_where_routing_files_it_after_the_pass(banded, tmp_path, offline):
    """The mark and the level are in the file, and routing files by the file's level, so the
    derivation ``route resort``, adopt and organize file by keeps it in High. The two automatic
    writers of the level are driven in ``tests/test_analysis_hand_energy.py``."""
    cfg, _ids = banded
    _record(tmp_path, cfg, ("1", "energy", "high"))
    code, out = _answer(_gated())
    assert code == int(ExitCode.OK), out
    assert hand_marks.is_hand_set(_file(cfg, "1"), "energylevel")
    sub = routing.energy_sub(DECLARED, DEEP.id, tags.read_energy_from_file(_file(cfg, "1")),
                             source_genre=DEEP.display)
    assert sub.display == "High"
    assert "High" in _bands_of(cfg, "1") and "Med" not in _bands_of(cfg, "1")


def test_a_band_move_writes_neither_the_rows_genre_nor_the_files(banded, tmp_path, offline):
    cfg, ids = banded
    with closing(sqlite3.connect(cfg.library.db_path)) as conn:
        conn.execute("UPDATE djmdContent SET GenreID = NULL WHERE ID = '1'")
        conn.commit()
    _record(tmp_path, cfg, ("1", "energy", "high"))
    code, out = _answer(_gated())
    assert code == int(ExitCode.OK), out
    assert tags.read_energy_from_file(_file(cfg, "1")) == 7
    assert _row_genre(cfg, "1") == "", "the row's genre is not asked to agree with the file's"
    assert tags.read_genre_from_file(_file(cfg, "1")) == DEEP.display


def test_a_file_that_does_not_take_the_mark_keeps_its_band_and_its_answer_waits(
    banded, tmp_path, offline, monkeypatch
):
    cfg, ids = banded
    real = tags.write_tags

    def drops_the_mark(path, fields, *args, **kwargs):
        return real(path, {k: v for k, v in fields.items() if k != "energyhand"}, *args, **kwargs)

    _record(tmp_path, cfg, ("1", "energy", "high"))
    refused = _gated()
    monkeypatch.setattr(tags, "write_tags", drops_the_mark)
    code, out = _answer(refused)
    assert code == int(ExitCode.OK), out
    assert "1" in _members(cfg, ids["Med"]) and "1" not in _members(cfg, ids["High"])
    assert _energy_states(cfg) == {"e0": (WAITING, "")}
    (said,) = [one for one in out["warnings"] if one["code"] == apply_cli.ENERGY_WAITS]
    assert "track 1 (high)" in said["message"]


def test_a_file_that_cannot_be_read_leaves_the_answer_waiting(banded, tmp_path, offline):
    cfg, _ids = banded
    _file(cfg, "1").write_bytes(b"fLaC not audio")
    _record(tmp_path, cfg, ("1", "energy", "high"))
    code, out = drive(["swipe", "apply"])
    assert code == int(ExitCode.OK), out
    (item,) = out["data"]["items"]
    assert (item["action"], item["why"]) == (plan.LEFT, energies.UNREADABLE)


def test_an_answer_about_another_track_than_the_one_shown_waits(banded, tmp_path, offline):
    cfg, _ids = banded
    _record(tmp_path, cfg, ("1", "energy", "high"), title="another")
    code, out = drive(["swipe", "apply"])
    assert code == int(ExitCode.OK), out
    (item,) = out["data"]["items"]
    assert (item["action"], item["why"]) == (plan.LEFT, plan.NOT_SHOWN)


def test_a_file_with_no_genre_is_kept_with_that_reason(banded, tmp_path, offline):
    cfg, _ids = banded
    assert tags.clear_tags(_file(cfg, "1"), ["genre"])
    _record(tmp_path, cfg, ("1", "energy", "high"))
    code, out = drive(["swipe", "apply"])
    assert code == int(ExitCode.OK), out
    (item,) = out["data"]["items"]
    assert (item["action"], item["why"]) == (plan.KEPT, energies.NO_GENRE)


def test_a_vocal_calibration_that_cannot_be_read_leaves_the_band_waiting(banded, tmp_path, offline):
    cfg, _ids = banded
    path = config.state_path(metadata_cli.STATE_KEY_VOCAL_CALIBRATION, cfg)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("not json", encoding="utf-8")
    _record(tmp_path, cfg, ("1", "energy", "high"))
    code, out = drive(["swipe", "apply"])
    assert code == int(ExitCode.OK), out
    (item,) = out["data"]["items"]
    assert (item["action"], item["why"]) == (plan.LEFT, energies.NO_TREE)


def _planned(arrival: int = 1) -> plan.Planned:
    dealt = answers.Answer(
        phone="phone-a", answer_id="e0", content_id="1", artist="", title="track 1",
        location="Music/track 1.flac", kind=answers.Kind.ENERGY, value="high",
        phone_time="2026-11-20T10:00:00Z",
    )
    return plan.Planned(arrival=arrival, dealt=dealt, answer=plan.NO_EFFECT, why=energies.IN_BAND)


def test_the_apply_digest_covers_an_energy_answer_and_the_hand_mark():
    bare = apply.identity(apply.ApplyPlan())
    held = apply.identity(apply.ApplyPlan(energised=energies.EnergyPlan(answers=(_planned(),))))
    assert "energies" not in bare and held["energies"]["answers"][0]["why"] == energies.IN_BAND
    change = mirror_edits.Change("1", "t", mirror_edits.BAND, "t", "p", "g", "g", 5, 7)
    assert change.identity() != mirror_edits.Change(
        "1", "t", mirror_edits.BAND, "t", "p", "g", "g", 5, 7, hand="2026-12-01", genre_row=False
    ).identity()


def test_a_phones_approve_is_shown_the_energy_bands_it_would_write():
    """U1010's Approve drives the full verb, so the counts a phone approves name the bands."""
    from cratekit.swipe import approve

    moving = dataclasses.replace(_planned(), answer=energies.ENERGY, why="")
    move = mirror_edits.Change("1", "t", mirror_edits.BAND, "t", "p", "g", "g", 5, 7, hand="2026-12-01")
    energised = energies.EnergyPlan(answers=(moving,), moves={moving.arrival: move})
    counts = approve.counts(apply.ApplyPlan(energised=energised))
    assert counts["energy"] == 1 and "energy" in approve.COUNTS


def _across_midnight():
    """A clock read at 23:59:59 and next at 00:00:01, and how often it was read."""
    readings = iter([datetime(2026, 12, 11, 23, 59, 59), datetime(2026, 12, 12, 0, 0, 1)])
    reads: list[datetime] = []

    def clock() -> datetime:
        reads.append(next(readings))
        return reads[-1]

    return clock, reads


def test_a_run_crossing_midnight_marks_the_day_it_read(banded, tmp_path, offline, monkeypatch):
    """U1175: the day read at 23:59:59 and the write at 00:00:01 read one day."""
    clock, _reads = _across_midnight()
    day = _today.pin(monkeypatch, clock)
    cfg, _ids = banded
    _record(tmp_path, cfg, ("1", "energy", "high"))
    code, out = _answer(_gated())
    assert code == int(ExitCode.OK), out
    assert tags.read_tag(_file(cfg, "1"), "energyhand") == hand_marks.stamp(day) == "2026-12-11"
    # The guard is the mark, a past day no run is on: these prove the pin holds
    # (a residual of U1175's review), not a write made after midnight.


def _held_vocal(cfg, level: int) -> str:
    """Row 1 in Deep House's ``with vox`` beside its Med band, its file at vocal ``level``."""
    handle = rb_writer.open_db(cfg.library.db_path, unlock=False, cfg=cfg)
    try:
        med = handle.get_playlist(Name="Med").one()
        vox = handle.create_playlist("with vox", parent=handle.get_playlist(ID=med.ParentID))
        handle.add_to_playlist(vox, "1")
        handle.session.commit()
        made = str(vox.ID)
    finally:
        rb_writer.close_db(handle)
    assert tags.write_tags(_file(cfg, "1"), {"voxlevel": level})
    return made


@pytest.mark.parametrize(
    "calibrated, level, kept",
    [(False, 6, True), (True, 6, True), (True, 4, False)],
    ids=["no-calibration", "reads-above", "reads-below"],
)
def test_a_band_answer_keeps_with_vox_unless_a_calibration_reads_it_out(
    banded, tmp_path, offline, calibrated, level, kept
):
    """R-3325. With no calibration nothing is known of vocals, so the place held stays."""
    cfg, ids = banded
    vox = _held_vocal(cfg, level)
    if calibrated:
        _calibrated(cfg)
    _record(tmp_path, cfg, ("1", "energy", "low"))

    refused = _gated()
    (item,) = [one for one in refused["cause"]["detail"]["shown"]["items"] if one["content_id"] == "1"]
    assert "leaves Deep House / Med" in item["change"] and "joins Deep House / Low" in item["change"]
    assert ("with vox" not in item["change"]) is kept, item["change"]
    code, out = _answer(refused)

    assert code == int(ExitCode.OK), out
    assert "1" in _members(cfg, ids["Low"]) and "1" not in _members(cfg, ids["Med"])
    assert _members(cfg, vox) == ({"1"} if kept else set())
