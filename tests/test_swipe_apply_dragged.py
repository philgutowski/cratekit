"""R-2415: an energy answer the file already agrees with still moves the track where another band
playlist of its genre's folder holds it, as when a person dragged it there in rekordbox.

Driven on U1024's disposable library behind the one gate, the memberships read back. Every name is
synthesized (D1).
"""

from __future__ import annotations

import sqlite3
from contextlib import closing

import pytest

from cratekit.core import config, rb_writer, tags
from cratekit.core.cause import refuse
from cratekit.core.exit_codes import ExitCode
from cratekit.modules.outbound import mirror
from cratekit.organize import account_mirror
from cratekit.swipe import energies, plan
from cratekit.write import hand_marks, metadata_cli
from tests import _today
from tests.cli_drive import drive
from tests.test_genre_favorites import AFRO, DEEP
from tests.test_peak_swipe import _in
from tests.test_routing_workers import _calibrated
from tests.test_swipe_apply import _answer, _database, _file, _gated
from tests.test_swipe_apply import on as on  # noqa: PLC0414
from tests.test_swipe_apply_energy import APPLIED, _energy_states, _held_vocal, _record
from tests.test_swipe_apply_energy import banded as banded  # noqa: PLC0414
from tests.test_swipe_apply_genres import silence as silence  # noqa: PLC0414
from tests.test_swipe_apply_peak import MARKED, PEAK, _item
from tests.test_swipe_placed import _also_in, _beside, _energy, _move, _sql
from tests.test_swipe_plan import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_swipe_plan import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_swipe_plan import cfg as cfg  # noqa: PLC0414
from tests.test_swipe_plan import db as db  # noqa: PLC0414
from tests.test_swipe_plan import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_swipe_plan import library as library  # noqa: PLC0414
from tests.test_swipe_plan import offline as offline  # noqa: PLC0414
from tests.test_swipe_plan import titled as titled  # noqa: PLC0414
from tests.test_swipe_plan import tree as tree  # noqa: PLC0414


@pytest.fixture(autouse=True)
def today(monkeypatch) -> str:
    """The hand mark's stamp, the day read once and pinned where the write reads it (U1175)."""
    return hand_marks.stamp(_today.pin(monkeypatch))


@pytest.fixture
def marked(banded):
    """The banded library, row 1 set to Med by hand."""
    cfg, ids = banded
    assert tags.write_tags(_file(cfg, "1"), {"energyhand": MARKED})
    return cfg, ids


def _in_deep(*names: str) -> set[tuple[str, str]]:
    return {(DEEP.display, name) for name in names}


def _put(cfg, when: str = "2026-11-19 10:00:00.000 +00:00", row: str = "1") -> None:
    """When every membership of the row was made, as rekordbox writes it: the day before
    ``_record``'s answers, unless told otherwise."""
    _sql(cfg, f"UPDATE {rb_writer.MEMBERSHIP_TABLE} SET created_at = ? WHERE ContentID = ?", when, row)


def _in_afro(cfg, ids) -> str:
    """Row 1 in Afro House's Low too, a folder its genre does not file it in."""
    with closing(sqlite3.connect(cfg.library.db_path)) as conn:
        (deep,) = conn.execute("SELECT ParentID FROM djmdPlaylist WHERE ID = ?", (ids["Med"],)).fetchone()
    low = _beside(cfg, "Low", ids["Low"], folder=_beside(cfg, AFRO.display, str(deep)))
    _also_in(cfg, "1", low)
    assert (AFRO.display, "Low") in _in(cfg, "1")
    return low


def _stands(cfg, why: str, row: str = "1") -> None:
    """The one answer is of no effect for ``why`` and nothing is written."""
    before = _database(cfg), _file(cfg, row).read_bytes()
    code, out = drive(["swipe", "apply"])
    assert code == int(ExitCode.OK), out
    (item,) = out["data"]["items"]
    assert (item["action"], item["why"]) == (plan.NO_EFFECT, why)
    assert (_database(cfg), _file(cfg, row).read_bytes()) == before


def _unreadable_tree(monkeypatch) -> None:
    def unreadable(*_args, **_kwargs):
        raise refuse(mirror.AMBIGUOUS_REASON, "the routing tree's root cannot be told")

    monkeypatch.setattr(account_mirror, "tree_root", unreadable)


# ── a band answer ────────────────────────────────────────────────────────────

def test_a_marked_track_dragged_to_another_band_goes_back_to_the_band_answered(marked, tmp_path, offline, today):
    cfg, ids = marked
    _move(cfg, "1", ids["Med"], ids["Low"])
    assert _energy() == ("low", None), "Sift says now on Low"
    _put(cfg)
    _record(tmp_path, cfg, ("1", "energy", "medium"))

    refused = _gated()
    item = _item(refused, "1")
    assert (item["action"], item["chosen"]) == (energies.ENERGY, "medium")
    assert item["change"] == (
        "energy 5 to 5, marked set by hand, leaves Deep House / Low, joins Deep House / Med")
    assert refused["cause"]["detail"]["shown"]["rehearsal"]["energy bands compared, not written there"] == 1
    assert _in(cfg, "1") == _in_deep("Low"), "the gate wrote nothing"
    code, out = _answer(refused)

    assert code == int(ExitCode.OK), out
    assert _in(cfg, "1") == _in_deep("Med")
    assert _in(cfg, "2") == _in(cfg, "3") == _in_deep("Med"), "no other row moved"
    assert (tags.read_energy_from_file(_file(cfg, "1")), tags.read_tag(_file(cfg, "1"), "energyhand")) == (5, today)
    assert _energy_states(cfg) == {"e0": (APPLIED, "")}
    assert _energy() == ("medium", "medium"), "and Sift says now on Med"

    _record(tmp_path, cfg, ("1", "energy", "medium"), prefix="again", second=1)
    _stands(cfg, energies.IN_BAND)


def test_a_marked_track_held_in_two_bands_leaves_the_other(marked, tmp_path, offline):
    cfg, ids = marked
    _also_in(cfg, "1", ids["Low"])
    _put(cfg)
    _record(tmp_path, cfg, ("1", "energy", "medium"))
    refused = _gated()
    assert _item(refused, "1")["change"] == "energy 5 to 5, marked set by hand, leaves Deep House / Low"
    code, out = _answer(refused)
    assert code == int(ExitCode.OK), out
    assert _in(cfg, "1") == _in_deep("Med")


def test_a_marked_track_dragged_into_peak_with_no_peak_mark_goes_to_the_band_answered(marked, tmp_path, offline):
    cfg, ids = marked
    _move(cfg, "1", ids["Med"], _beside(cfg, PEAK, ids["Med"]))
    _put(cfg)
    _record(tmp_path, cfg, ("1", "energy", "medium"))
    code, out = _answer(_gated())
    assert code == int(ExitCode.OK), out
    assert _in(cfg, "1") == _in_deep("Med")


def test_a_dragged_track_keeps_with_vox_with_no_vocal_calibration(marked, tmp_path, offline):
    """R-3325's rule holds on this path too."""
    cfg, ids = marked
    _held_vocal(cfg, 6)
    _move(cfg, "1", ids["Med"], ids["High"])
    _put(cfg)
    _record(tmp_path, cfg, ("1", "energy", "medium"))
    code, out = _answer(_gated())
    assert code == int(ExitCode.OK), out
    assert _in(cfg, "1") == _in_deep("Med", "with vox")


def test_a_dragged_track_answered_yes_on_vocals_too_joins_with_vox(marked, tmp_path, offline):
    """The vox My Tag this pass adds is read as the row will carry it, as for any band answer."""
    cfg, ids = marked
    vox = _held_vocal(cfg, 4)
    _calibrated(cfg)
    _sql(cfg, f"DELETE FROM {rb_writer.MEMBERSHIP_TABLE} WHERE PlaylistID = ?", vox)
    _move(cfg, "1", ids["Med"], ids["Low"])
    _put(cfg)
    _record(tmp_path, cfg, ("1", "energy", "medium"), ("1", "vocals", "yes"))
    code, out = _answer(_gated())
    assert code == int(ExitCode.OK), out
    assert _in(cfg, "1") == _in_deep("Med", "with vox")


@pytest.mark.parametrize("elsewhere", [False, True], ids=["in-none", "in-another-genres"])
def test_a_marked_track_in_no_band_playlist_of_its_genre_is_not_guessed_at(marked, tmp_path, offline, elsewhere):
    cfg, ids = marked
    _move(cfg, "1", ids["Med"], _beside(cfg, "with vox", ids["Med"]))
    if elsewhere:
        _in_afro(cfg, ids)
    _put(cfg)
    _record(tmp_path, cfg, ("1", "energy", "medium"))
    _stands(cfg, energies.IN_BAND)


@pytest.mark.parametrize(
    "when", ["2026-11-20 10:00:01.000 +00:00", "2026-11-19 10:00:00"], ids=["since-the-answer", "no-known-time"]
)
def test_a_track_dragged_after_the_answer_stays_where_it_was_dragged(marked, tmp_path, offline, when):
    """An answer of no effect waits on, so a later drag is the person's last word. A place whose
    time cannot be told is not taken for an older one."""
    cfg, ids = marked
    _move(cfg, "1", ids["Med"], ids["Low"])
    _put(cfg, when)
    _record(tmp_path, cfg, ("1", "energy", "medium"))
    _stands(cfg, energies.IN_BAND)


@pytest.mark.parametrize("other", ["its-own-folder", "another-genres"])
def test_a_place_given_since_the_answer_keeps_every_place(marked, tmp_path, offline, other):
    """Low held it before the answer, the other place since, which any band answer would take it
    out of: what the person last did is not undone, in whatever folder (review round one)."""
    cfg, ids = marked
    _move(cfg, "1", ids["Med"], ids["Low"])
    if other == "another-genres":
        since = _in_afro(cfg, ids)
    else:
        since = ids["High"]
        _also_in(cfg, "1", since)
    _put(cfg)
    _sql(cfg, f"UPDATE {rb_writer.MEMBERSHIP_TABLE} SET created_at = '2026-11-21 10:00:00.000 +00:00' "
              "WHERE ContentID = '1' AND PlaylistID = ?", since)
    _record(tmp_path, cfg, ("1", "energy", "medium"))
    _stands(cfg, energies.IN_BAND)


def test_a_marked_track_in_its_band_is_no_effect_though_its_vocals_file_it_otherwise(marked, tmp_path, offline):
    """A calibration reads it out of ``with vox``, which is no band: the answer is about energy."""
    cfg, _ids = marked
    _held_vocal(cfg, 4)
    _calibrated(cfg)
    _put(cfg)
    _record(tmp_path, cfg, ("1", "energy", "medium"))
    _stands(cfg, energies.IN_BAND)


def test_a_dragged_track_whose_band_the_tree_holds_twice_stays_where_it_is(marked, tmp_path, offline):
    """Which of the two is meant cannot be told, so the track is not taken out of Low for neither."""
    cfg, ids = marked
    _move(cfg, "1", ids["Med"], ids["Low"])
    _beside(cfg, "Med", ids["Med"])
    _put(cfg)
    _record(tmp_path, cfg, ("1", "energy", "medium"))
    _stands(cfg, energies.IN_BAND)


# ── a Peak answer ────────────────────────────────────────────────────────────

@pytest.mark.parametrize("standing", [True, False], ids=["its-playlist-there", "its-playlist-gone"])
def test_a_peak_track_dragged_out_goes_back_to_peak_and_its_file_is_not_written(
    banded, tmp_path, offline, standing
):
    cfg, ids = banded
    assert tags.write_tags(_file(cfg, "1"), {"peakhand": MARKED})
    if standing:
        _beside(cfg, PEAK, ids["Med"])
    before = _file(cfg, "1").read_bytes()
    _put(cfg)
    _record(tmp_path, cfg, ("1", "energy", "peak"))

    refused = _gated()
    made = "" if standing else ", made for it"
    assert _item(refused, "1")["change"] == (
        f"marked Peak by hand, energy 5 kept, leaves Deep House / Med, joins Deep House / Peak{made}")
    code, out = _answer(refused)

    assert code == int(ExitCode.OK), out
    assert _in(cfg, "1") == _in_deep(PEAK)
    assert _file(cfg, "1").read_bytes() == before, "its mark keeps the day it carries"
    assert _energy_states(cfg) == {"e0": (APPLIED, "")}


def test_a_peak_track_in_no_band_playlist_is_not_guessed_at(banded, tmp_path, offline):
    cfg, ids = banded
    assert tags.write_tags(_file(cfg, "1"), {"peakhand": MARKED})
    _move(cfg, "1", ids["Med"], _beside(cfg, "a set of mine", ids["Med"]))
    _put(cfg)
    _record(tmp_path, cfg, ("1", "energy", "peak"))
    _stands(cfg, energies.IN_PEAK)


# ── what cannot be read ──────────────────────────────────────────────────────

@pytest.mark.parametrize(
    "mark, value, why",
    [("energyhand", "medium", energies.IN_BAND), ("peakhand", "peak", energies.IN_PEAK)],
    ids=["band", "peak"],
)
def test_a_tree_that_cannot_be_read_leaves_the_answer_as_it_was(
    banded, tmp_path, offline, monkeypatch, mark, value, why
):
    cfg, ids = banded
    assert tags.write_tags(_file(cfg, "1"), {mark: MARKED})
    _move(cfg, "1", ids["Med"], ids["Low"])
    _unreadable_tree(monkeypatch)
    _put(cfg)
    _record(tmp_path, cfg, ("1", "energy", value))
    _stands(cfg, why)


def _unreadable_calibration(cfg) -> None:
    path = config.state_path(metadata_cli.STATE_KEY_VOCAL_CALIBRATION, cfg)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("not json", encoding="utf-8")


def test_a_calibration_that_cannot_be_read_holds_back_no_other_answer(marked, tmp_path, offline):
    """The dragged track's answer stands as it was, and the Peak answer beside it, which reads
    no calibration, is written as ever."""
    cfg, ids = marked
    _move(cfg, "1", ids["Med"], ids["Low"])
    _unreadable_calibration(cfg)
    _put(cfg)
    _record(tmp_path, cfg, ("1", "energy", "medium"), ("2", "energy", "peak"))

    refused = _gated()
    assert (_item(refused, "1")["action"], _item(refused, "1")["why"]) == (plan.NO_EFFECT, energies.IN_BAND)
    code, out = _answer(refused)

    assert code == int(ExitCode.OK), out
    assert _in(cfg, "1") == _in_deep("Low")
    assert _in(cfg, "2") == _in_deep(PEAK)


def test_a_dragged_peak_track_goes_back_beside_a_band_that_waits(banded, tmp_path, offline):
    """The other way round: the band answer waits for the calibration, and Peak is written."""
    cfg, _ids = banded
    assert tags.write_tags(_file(cfg, "1"), {"peakhand": MARKED})
    _unreadable_calibration(cfg)
    _put(cfg)
    _record(tmp_path, cfg, ("1", "energy", "peak"), ("2", "energy", "high"))

    refused = _gated()
    assert (_item(refused, "2")["action"], _item(refused, "2")["why"]) == (plan.LEFT, energies.NO_TREE)
    code, out = _answer(refused)

    assert code == int(ExitCode.OK), out
    assert _in(cfg, "1") == _in_deep(PEAK) and _in(cfg, "2") == _in_deep("Med")


def test_a_dragged_track_is_moved_beside_an_ordinary_answer(marked, tmp_path, offline):
    """Both kinds of move in one plan, digest and write."""
    cfg, ids = marked
    _move(cfg, "1", ids["Med"], ids["Low"])
    _put(cfg)
    _record(tmp_path, cfg, ("1", "energy", "medium"), ("2", "energy", "high"))
    code, out = _answer(_gated())
    assert code == int(ExitCode.OK), out
    assert _in(cfg, "1") == _in_deep("Med") and _in(cfg, "2") == _in_deep("High")
    assert _energy_states(cfg) == {"e0": (APPLIED, ""), "e1": (APPLIED, "")}
