"""U1126: Sift answers Peak beside Low, Med and High, and ``swipe apply`` gives the file the Peak
mark (U1125) and files it into its genre's Peak playlist, the energy level left as it is, inside
the one guarded session, plan and digest; a Low, Med or High answer on a marked track takes the
mark off. On U1024's banded library, behind the one gate. D1 applies: every name is synthesized.
"""

from __future__ import annotations

import dataclasses
import sqlite3
from contextlib import closing
from datetime import datetime

import pytest

from cratekit.core import active_taxonomy, rb_writer, session, tags
from cratekit.core.cause import CratekitError
from cratekit.core.exit_codes import ExitCode
from cratekit.organize import mirror_edits
from cratekit.swipe import answers, apply, approve, deal_cli, energies, plan
from cratekit.write import hand_marks
from tests import _today
from tests.cli_drive import drive
from tests.test_genre_favorites import AFRO, DECLARED, DEEP
from tests.test_peak_swipe import _in
from tests.test_swipe_apply import _answer, _database, _file, _gated
from tests.test_swipe_apply import on as on  # noqa: PLC0414
from tests.test_swipe_apply_energy import FLAT, _bands_of, _energy_states, _members, _record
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
APPLIED = str(answers.State.APPLIED)
WAITING = str(answers.State.WAITING)
#: Every field the file carries but the Peak mark, read before and after the write.
OTHERS = tuple(name for name in tags.FIELDS if name != "peakhand")


@pytest.fixture(autouse=True)
def today(monkeypatch) -> str:
    """The hand mark's stamp, the day read once and pinned where the write reads it (U1175)."""
    return hand_marks.stamp(_today.pin(monkeypatch))


def _high(cfg, ids, row: str, level: int) -> None:
    """Row ``row`` at ``level`` and filed in High, not Med."""
    assert tags.write_tags(_file(cfg, row), {"energylevel": level})
    with closing(sqlite3.connect(cfg.library.db_path)) as conn:
        conn.execute(
            f"UPDATE {rb_writer.MEMBERSHIP_TABLE} SET PlaylistID = ? WHERE ContentID = ? AND PlaylistID = ?",
            (ids["High"], row, ids["Med"]),
        )
        conn.commit()


def _item(refused, row: str) -> dict:
    (item,) = [one for one in refused["cause"]["detail"]["shown"]["items"] if one["content_id"] == row]
    return item


# ── a Peak answer marks the file and files it Peak ───────────────────────────

def test_peak_on_a_high_track_marks_it_and_moves_it_from_high_to_peak(banded, tmp_path, offline, today):
    cfg, ids = banded
    top = int(DECLARED.energy.scale_max)
    _high(cfg, ids, "1", top)
    assert _in(cfg, "1") == {(DEEP.display, "High")}
    before = tags.read_tags(_file(cfg, "1"), OTHERS)
    _record(tmp_path, cfg, ("1", "energy", "peak"))

    refused = _gated()
    item = _item(refused, "1")
    assert (item["action"], item["chosen"]) == (energies.ENERGY, "peak")
    assert f"marked Peak by hand, energy {top} kept" in item["change"]
    assert f"joins {DEEP.display} / {PEAK}, made for it" in item["change"]
    assert f"leaves {DEEP.display} / High" in item["change"]
    shown = refused["cause"]["detail"]["shown"]
    assert shown["rehearsal"]["energy bands compared, not written there"] == 1
    assert any("track 1" in line and "(peak: marked Peak by hand" in line for line in shown["energy bands"])
    assert tags.read_tag(_file(cfg, "1"), "peakhand") is None, "the gate wrote nothing"

    code, out = _answer(refused)

    assert code == int(ExitCode.OK), out
    assert out["data"]["totals"][energies.ENERGY] == 1
    assert tags.read_tag(_file(cfg, "1"), "peakhand") == today
    assert tags.read_tags(_file(cfg, "1"), OTHERS) == before, "the mark alone: no level, tempo or grid"
    assert _in(cfg, "1") == {(DEEP.display, PEAK)}
    assert "1" not in _members(cfg, ids["High"])
    assert _bands_of(cfg, "1") == {PEAK}, "routing files it Peak, so the resort keeps it"
    assert {"2", "3"} <= _members(cfg, ids["Med"]), "no other row moved"
    assert _energy_states(cfg) == {"e0": (APPLIED, "")}


def test_peak_on_a_med_track_marks_it_and_moves_it_from_med_to_peak(banded, tmp_path, offline, today):
    cfg, ids = banded
    _record(tmp_path, cfg, ("1", "energy", "peak"))

    code, out = _answer(_gated())

    assert code == int(ExitCode.OK), out
    assert tags.read_tag(_file(cfg, "1"), "peakhand") == today
    assert tags.read_energy_from_file(_file(cfg, "1")) == 5, "the level is kept"
    assert tags.read_tag(_file(cfg, "1"), "energyhand") is None, "and no energy hand mark is given"
    assert _in(cfg, "1") == {(DEEP.display, PEAK)}
    assert "1" not in _members(cfg, ids["Med"])


def test_the_session_record_keeps_the_mark_as_it_stood_for_a_restore(banded, tmp_path, offline):
    cfg, _ids = banded
    _record(tmp_path, cfg, ("1", "energy", "peak"))
    code, out = _answer(_gated())
    assert code == int(ExitCode.OK), out
    (record,) = [one for one in session.records(cfg) if one.workflow == energies.WORKFLOW]
    (kept,) = record.detail[mirror_edits.PEAK_RECORD_KEY]
    assert (kept["content_id"], kept["peakhand"]) == ("1", "")


def test_a_track_already_peak_by_hand_is_no_effect_and_writes_nothing(banded, tmp_path, offline):
    cfg, _ids = banded
    assert tags.write_tags(_file(cfg, "1"), {"peakhand": MARKED})
    _record(tmp_path, cfg, ("1", "energy", "peak"))
    before = _database(cfg), _file(cfg, "1").read_bytes()

    code, out = drive(["swipe", "apply"])

    assert code == int(ExitCode.OK), out
    (item,) = out["data"]["items"]
    assert (item["action"], item["why"]) == (plan.NO_EFFECT, energies.IN_PEAK)
    assert (_database(cfg), _file(cfg, "1").read_bytes()) == before


def test_a_genre_with_no_energy_split_keeps_a_peak_answer_by_name(banded, tmp_path, offline):
    cfg, _ids = banded
    assert tags.write_genre(_file(cfg, "1"), FLAT.display)
    _record(tmp_path, cfg, ("1", "energy", "peak"))
    code, out = drive(["swipe", "apply"])
    assert code == int(ExitCode.OK), out
    (item,) = out["data"]["items"]
    assert (item["action"], item["why"]) == (plan.KEPT, energies.NO_SPLIT)
    assert tags.read_tag(_file(cfg, "1"), "peakhand") is None


def test_a_taxonomy_with_no_peak_band_keeps_a_peak_answer_and_still_moves_a_band(
    banded, tmp_path, offline, monkeypatch
):
    cfg, ids = banded
    bare = dataclasses.replace(DECLARED, energy=dataclasses.replace(DECLARED.energy, peak=None))
    monkeypatch.setattr(active_taxonomy, "load", lambda *_args, **_kwargs: bare)
    _record(tmp_path, cfg, ("1", "energy", "peak"), ("2", "energy", "high"))

    refused = _gated()
    assert (_item(refused, "1")["action"], _item(refused, "1")["why"]) == (plan.KEPT, energies.NO_PEAK)
    code, out = _answer(refused)

    assert code == int(ExitCode.OK), out
    assert tags.read_tag(_file(cfg, "1"), "peakhand") is None
    assert "1" in _members(cfg, ids["Med"])
    assert _energy_states(cfg)["e0"] == (str(answers.State.KEPT), energies.NO_PEAK)
    assert "2" in _members(cfg, ids["High"]), "a band answer beside it is written"


def test_a_peak_place_the_tree_cannot_reach_leaves_the_answer_waiting(banded, tmp_path, offline):
    """Two playlists of the Peak name in the folder: the move cannot tell which, so nothing of
    the folder is left and the file is not marked, as ``tag peak`` leaves such a row whole."""
    cfg, ids = banded
    with closing(sqlite3.connect(cfg.library.db_path)) as conn:
        (parent,) = conn.execute("SELECT ParentID FROM djmdPlaylist WHERE ID = ?", (ids["Med"],)).fetchone()
    handle = rb_writer.open_db(cfg.library.db_path, unlock=False, cfg=cfg)
    try:
        for _ in range(2):
            handle.create_playlist(PEAK, parent=handle.get_playlist(ID=parent))
        handle.session.commit()
    finally:
        rb_writer.close_db(handle)
    _record(tmp_path, cfg, ("1", "energy", "peak"))

    code, out = drive(["swipe", "apply"])

    assert code == int(ExitCode.OK), out
    (item,) = out["data"]["items"]
    assert item["action"] == plan.LEFT
    assert item["why"] == f"{energies.UNREACHED}: {DEEP.display} / {PEAK}", "the place is named"
    assert tags.read_tag(_file(cfg, "1"), "peakhand") is None
    assert "1" in _members(cfg, ids["Med"])
    assert _energy_states(cfg) == {"e0": (WAITING, "")}


# ── a band answer on a marked track takes the mark off ───────────────────────

def test_peak_then_high_clears_the_mark_and_files_the_track_in_high(banded, tmp_path, offline, today):
    cfg, ids = banded
    _record(tmp_path, cfg, ("1", "energy", "peak"), prefix="a", second=0)
    code, out = _answer(_gated())
    assert code == int(ExitCode.OK), out
    assert _in(cfg, "1") == {(DEEP.display, PEAK)}
    _record(tmp_path, cfg, ("1", "energy", "high"), prefix="b", second=1)

    refused = _gated()
    assert "the Peak mark taken off" in _item(refused, "1")["change"]
    assert f"leaves {DEEP.display} / {PEAK}" in _item(refused, "1")["change"]
    code, out = _answer(refused)

    assert code == int(ExitCode.OK), out
    assert tags.read_tag(_file(cfg, "1"), "peakhand") is None, "the mark is taken off"
    assert tags.read_energy_from_file(_file(cfg, "1")) == 7
    assert tags.read_tag(_file(cfg, "1"), "energyhand") == today
    assert _in(cfg, "1") == {(DEEP.display, "High")}
    assert _bands_of(cfg, "1") == {"High"}
    (record,) = [
        one for one in session.records(cfg)
        if one.workflow == energies.WORKFLOW and mirror_edits.PEAK_RECORD_KEY in one.detail
        and one.detail[mirror_edits.PEAK_RECORD_KEY][0]["peakhand"]
    ]
    assert record.detail[mirror_edits.PEAK_RECORD_KEY][0]["peakhand"] == today


def test_a_band_answer_on_a_track_in_that_band_already_takes_the_peak_mark_off(banded, tmp_path, offline):
    """A marked Med track at level 5 with its level marked by hand: Med used to be no effect."""
    cfg, ids = banded
    assert tags.write_tags(_file(cfg, "1"), {"peakhand": MARKED, "energyhand": MARKED})
    _record(tmp_path, cfg, ("1", "energy", "medium"))

    code, out = _answer(_gated())

    assert code == int(ExitCode.OK), out
    assert tags.read_tag(_file(cfg, "1"), "peakhand") is None
    assert tags.read_energy_from_file(_file(cfg, "1")) == 5
    assert "1" in _members(cfg, ids["Med"])


def test_peak_then_high_in_one_batch_files_high_and_marks_nothing(banded, tmp_path, offline):
    cfg, ids = banded
    _record(tmp_path, cfg, ("1", "energy", "peak"), ("1", "energy", "high"))
    code, out = _answer(_gated())
    assert code == int(ExitCode.OK), out
    assert tags.read_tag(_file(cfg, "1"), "peakhand") is None
    assert "1" in _members(cfg, ids["High"])
    assert _energy_states(cfg) == {
        "e0": (str(answers.State.NO_EFFECT), energies.REPLACED), "e1": (APPLIED, ""),
    }


def test_a_band_answer_whose_band_the_tree_lacks_leaves_a_marked_track_in_peak(
    banded, tmp_path, offline, today):
    """The mark is never taken off a track with nowhere to go: High is not in the tree."""
    cfg, ids = banded
    _record(tmp_path, cfg, ("1", "energy", "peak"), prefix="a", second=0)
    code, out = _answer(_gated())
    assert code == int(ExitCode.OK), out
    with closing(sqlite3.connect(cfg.library.db_path)) as conn:
        conn.execute("DELETE FROM djmdPlaylist WHERE ID = ?", (ids["High"],))
        conn.commit()
    _record(tmp_path, cfg, ("1", "energy", "high"), prefix="b", second=1)

    code, out = drive(["swipe", "apply"])

    assert code == int(ExitCode.OK), out
    (item,) = [one for one in out["data"]["items"] if one["chosen"] == "high"]
    assert (item["action"], item["why"]) == (plan.LEFT, f"{energies.UNREACHED}: {DEEP.display} / High")
    assert tags.read_tag(_file(cfg, "1"), "peakhand") == today
    assert _in(cfg, "1") == {(DEEP.display, PEAK)}


def test_a_band_answer_on_a_marked_track_waits_only_for_its_own_band(banded, tmp_path, offline):
    """Review round one: a second genre whose folder the tree lacks is said, as for any band,
    and the answer is written; only the band chosen being absent makes it wait."""
    cfg, ids = banded
    assert tags.write_tags(_file(cfg, "1"), {"peakhand": MARKED, "secondgenre": AFRO.display})
    _record(tmp_path, cfg, ("1", "energy", "high"))

    refused = _gated()
    assert f"not in the tree yet: {AFRO.display} / High" in _item(refused, "1")["change"]
    code, out = _answer(refused)

    assert code == int(ExitCode.OK), out
    assert tags.read_tag(_file(cfg, "1"), "peakhand") is None
    assert "1" in _members(cfg, ids["High"])
    assert _energy_states(cfg) == {"e0": (APPLIED, "")}


def test_a_save_that_keeps_the_mark_does_not_take(banded, tmp_path, offline, monkeypatch):
    """The cleared mark is read back: a save that wrote the level and left the mark is not
    taken, so the track keeps its band and its answer waits."""
    cfg, ids = banded
    path = _file(cfg, "1")
    assert tags.write_tags(path, {"peakhand": MARKED})
    real = tags.write_tags

    def keeps_the_mark(target, fields, *args, clear=(), **kwargs):
        return real(target, fields, *args, clear=[one for one in clear if one != "peakhand"], **kwargs)

    _record(tmp_path, cfg, ("1", "energy", "high"))
    refused = _gated()
    monkeypatch.setattr(tags, "write_tags", keeps_the_mark)
    code, out = _answer(refused)

    assert code == int(ExitCode.OK), out
    assert tags.read_tag(path, "peakhand") == MARKED
    assert "1" not in _members(cfg, ids["High"])
    assert _energy_states(cfg) == {"e0": (WAITING, "")}


def test_a_mark_moved_since_the_plan_is_not_taken_off(banded, tmp_path, offline, today):
    """The writer's own check: the plan taken again on the write handle reads the mark, so the
    window is between that plan and the file's save, driven here on the writer itself."""
    cfg, _ids = banded
    path = _file(cfg, "1")
    assert tags.write_tags(path, {"peakhand": "2026-12-11"})
    before = path.read_bytes()
    change = mirror_edits.Change(
        "1", "t", mirror_edits.BAND, "t", str(path), DEEP.display, DEEP.display, 5, 7,
        hand=today, genre_row=False, peak=False, peak_was=MARKED,
    )
    assert mirror_edits._write_tags(change) is False
    assert path.read_bytes() == before, "nothing of the file is written"
    assert mirror_edits._write_tags(dataclasses.replace(change, peak_was="2026-12-11")) is True
    assert tags.read_tag(path, "peakhand") is None
    assert (tags.read_energy_from_file(path), tags.read_tag(path, "energyhand")) == (7, today)


def test_a_marked_track_answered_again_after_its_mark_was_redated_is_still_taken_off(
    banded, tmp_path, offline
):
    cfg, ids = banded
    assert tags.write_tags(_file(cfg, "1"), {"peakhand": MARKED})
    _record(tmp_path, cfg, ("1", "energy", "high"))
    refused = _gated()
    assert tags.write_tags(_file(cfg, "1"), {"peakhand": "2026-12-11"})

    code, out = _answer(refused)

    assert code == int(ExitCode.OK), out
    assert tags.read_tag(_file(cfg, "1"), "peakhand") is None
    assert "1" in _members(cfg, ids["High"])


# ── the answer, the deal and the counts ──────────────────────────────────────

def _raw(value, answer_id="e1") -> dict:
    return {"phone": "phone-a", "id": answer_id, "content_id": "101", "artist": "", "title": "t",
            "location": "Music/t.flac", "kind": "energy", "value": value,
            "phone_time": "2026-12-01T10:00:00Z"}


def _parse(*values: str):
    import json

    batch = {"version": answers.BATCH_VERSION, "answers": [_raw(v, f"e{i}") for i, v in enumerate(values)]}
    return answers.parse_batch(json.dumps(batch), lambda _genre: False)


def test_peak_is_an_energy_value_and_the_three_bands_stay_three():
    assert answers.BAND_VALUES == ("low", "medium", "high")
    assert answers.ENERGY_VALUES == ("low", "medium", "high", "peak")
    (one,) = _parse("peak")
    assert (one.kind, one.value) == (answers.Kind.ENERGY, "peak")


def test_a_page_that_never_sends_peak_still_sends_low_med_and_high():
    assert [one.value for one in _parse("low", "medium", "high")] == ["low", "medium", "high"]


@pytest.mark.parametrize("value", ["Peak", "PEAK", "peak energy", "top", "4"])
def test_an_unknown_energy_value_is_refused_never_guessed(value):
    with pytest.raises(CratekitError, match="not low, medium, high or peak") as caught:
        _parse("low", value)
    assert caught.value.cause.reason == "swipe-batch-invalid"


def test_no_level_band_is_ever_dealt_as_peak():
    for bucket in DECLARED.buckets:
        for level in range(1, int(DECLARED.energy.scale_max) + 1):
            band, _split = deal_cli.energy_of(DECLARED, bucket.display, level)
            assert band != answers.PEAK


def _held(value: str, state: answers.State) -> answers.Recorded:
    one = answers.Answer(phone="p", answer_id="e", content_id="1", artist="", title="t", location="",
                         kind=answers.Kind.ENERGY, value=value, phone_time="")
    return answers.Recorded(arrival=1, answer=one, state=state)


@pytest.mark.parametrize(("standing", "peaked", "shown"), [
    (None, False, None),
    (None, True, "peak"),
    (("high", answers.State.WAITING), True, "high"),
    (("peak", answers.State.WAITING), False, "peak"),
    (("high", answers.State.APPLIED), True, "peak"),
    (("high", answers.State.APPLIED), False, "high"),
    (("peak", answers.State.APPLIED), True, "peak"),
    (("peak", answers.State.APPLIED), False, None),
    (("peak", answers.State.KEPT), False, None),
])
def test_the_deal_shows_peak_by_hand_where_the_file_carries_the_mark(standing, peaked, shown):
    held = _held(*standing) if standing else None
    assert deal_cli.hand_energy(held, peaked=peaked) == shown


def test_the_genres_peak_playlist_is_named_or_its_absence_said():
    assert energies.peak_band(DECLARED, DEEP.display) == PEAK
    assert energies.peak_band(DECLARED, FLAT.display) is None
    bare = dataclasses.replace(DECLARED, energy=dataclasses.replace(DECLARED.energy, peak=None))
    assert energies.peak_band(bare, DEEP.display) == ""


def test_a_phones_approve_counts_a_peak_mark_in_its_energy_total():
    dealt = answers.Answer(phone="p", answer_id="e0", content_id="1", artist="", title="t",
                           location="", kind=answers.Kind.ENERGY, value="peak", phone_time="")
    one = plan.Planned(arrival=1, dealt=dealt, answer=energies.ENERGY)
    move = mirror_edits.Change("1", "t", mirror_edits.PEAK, "t", "p", "g", "g", 5, 5, peak=True,
                               hand="2026-12-01")
    energised = energies.EnergyPlan(answers=(one,), moves={1: move})
    assert approve.counts(apply.ApplyPlan(energised=energised))["energy"] == 1
    said = energies.said(energised)[1]
    assert said.startswith("marked Peak by hand, energy 5 kept") and "to 5" not in said


def test_the_digest_tells_a_band_that_takes_the_mark_off_from_one_that_does_not():
    plain = mirror_edits.Change("1", "t", mirror_edits.BAND, "t", "p", "g", "g", 5, 7, hand="d")
    clears = dataclasses.replace(plain, peak=False, peak_was="2026-12-10")
    assert plain.identity() != clears.identity()


# ── the two guards the mutation table's first pass could not kill ────────────

def test_a_peak_mark_that_cannot_be_read_leaves_the_answer_waiting(banded, tmp_path, offline, monkeypatch):
    """The mark alone unreadable, the level's mark read: the Peak answer waits, never planned
    over a file whose mark it could not see."""
    cfg, _ids = banded
    real = hand_marks.read_mark
    monkeypatch.setattr(
        energies.hand_marks, "read_mark",
        lambda path, field: None if field == energies.PEAK_FIELD else real(path, field),
    )
    _record(tmp_path, cfg, ("1", "energy", "peak"))

    code, out = drive(["swipe", "apply"])

    assert code == int(ExitCode.OK), out
    (item,) = out["data"]["items"]
    assert (item["action"], item["why"]) == (plan.LEFT, energies.UNREADABLE)
    assert tags.read_tag(_file(cfg, "1"), "peakhand") is None


def test_a_routing_tree_that_cannot_be_read_leaves_a_peak_answer_waiting(
    banded, tmp_path, offline, monkeypatch
):
    """Only a Peak answer in the pass, so no band move reads the vocal calibration first."""
    from cratekit.core.cause import refuse
    from cratekit.modules.outbound import mirror
    from cratekit.organize import account_mirror

    cfg, _ids = banded

    def unreadable(*_args, **_kwargs):
        raise refuse(mirror.AMBIGUOUS_REASON, "the routing tree's root cannot be told")

    monkeypatch.setattr(account_mirror, "tree_root", unreadable)
    _record(tmp_path, cfg, ("1", "energy", "peak"))

    code, out = drive(["swipe", "apply"])

    assert code == int(ExitCode.OK), out
    (item,) = out["data"]["items"]
    assert (item["action"], item["why"]) == (plan.LEFT, energies.NO_TREE)
    assert tags.read_tag(_file(cfg, "1"), "peakhand") is None


def _across_midnight():
    """A clock read at 23:59:59 and next at 00:00:01, and how often it was read."""
    readings = iter([datetime(2026, 12, 11, 23, 59, 59), datetime(2026, 12, 12, 0, 0, 1)])
    reads: list[datetime] = []

    def clock() -> datetime:
        reads.append(next(readings))
        return reads[-1]

    return clock, reads


def test_a_run_crossing_midnight_marks_peak_with_the_day_it_read(
    banded, tmp_path, offline, monkeypatch
):
    """U1175: the day read at 23:59:59 and the write at 00:00:01 read one day."""
    clock, reads = _across_midnight()
    day = _today.pin(monkeypatch, clock)
    cfg, ids = banded
    _high(cfg, ids, "1", int(DECLARED.energy.scale_max))
    _record(tmp_path, cfg, ("1", "energy", "peak"))
    code, out = _answer(_gated())
    assert code == int(ExitCode.OK), out
    assert tags.read_tag(_file(cfg, "1"), "peakhand") == hand_marks.stamp(day) == "2026-12-11"
    # The clock has crossed midnight by now, and the mark is still the day read.
    assert clock().date().isoformat() == "2026-12-12" and len(reads) == 2
