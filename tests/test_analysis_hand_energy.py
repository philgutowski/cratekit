"""U1024: an energy level a person set stands against the two automatic writers of the level,
``analyze restamp`` and a landing's ``analyze run``.

The mark is :mod:`cratekit.write.hand_marks`'s ``energyhand``, written by ``swipe apply`` with a
band chosen on the phone. Driven through the real job queue on synthesized containers (D1).
"""

from __future__ import annotations

from cratekit.analysis import artifacts, energy
from cratekit.core import jobs, tags
from cratekit.core.exit_codes import ExitCode
from cratekit.write import hand_marks
from tests.cli_drive import drive
from tests.test_analysis_workers import (
    bind_measuring,
    bind_scoring,
    calibration_over,
    item_causes,
    item_states,
    place,
    queued,
    resume_argv,
    resumed_ok,
)
from tests.test_analysis_workers import cfg as cfg  # noqa: PLC0414
from tests.test_analysis_workers import folder as folder  # noqa: PLC0414
from tests.test_analysis_workers import silence as silence  # noqa: PLC0414
from tests.test_analysis_workers import unbound as unbound  # noqa: PLC0414


def test_a_restamp_leaves_a_hand_banded_file_and_restamps_the_rest(cfg, folder, silence, monkeypatch):
    energy.save_calibration(cfg, calibration_over(count=20))
    banded = place(folder, silence, "banded", energylevel=8, energyhand="2026-11-30")
    model = place(folder, silence, "model", energylevel=8)
    bind_measuring(monkeypatch, {"banded": 0, "model": 0})
    before = banded.read_bytes()

    job = queued("restamp", folder)
    resumed_ok(job)
    assert set(item_states(job.job_id).values()) == {jobs.ItemState.DONE}

    assert banded.read_bytes() == before, "nothing was written over the hand band"
    assert tags.read_energy_from_file(model) == energy.LEVEL_MIN
    reports = {one["item"]: one for one in artifacts.committed(cfg, job.job_id)}
    assert reports["banded.flac"]["status"] == hand_marks.SET_BY_HAND
    assert (reports["banded.flac"]["written"], reports["banded.flac"]["previous"]) == (False, 8)
    assert reports["model.flac"]["status"] == "restamped"
    assert str(banded) not in energy.read_undo_log(cfg), "a file left is not logged as restamped"


def test_a_landings_analysis_keeps_a_hand_level_and_writes_the_rest(cfg, folder, silence, monkeypatch):
    banded = place(folder, silence, "a", energylevel=2, energyhand="2026-11-30")
    model = place(folder, silence, "b")
    bind_scoring(monkeypatch)

    resumed_ok(queued("run", folder))

    assert tags.read_energy_from_file(banded) == 2, "the person's level stands"
    assert tags.read_tag(banded, "energyhand") == "2026-11-30"
    assert tags.read_vox_from_file(banded) is None, "U974: the run writes no vocal level"
    assert tags.read_tag(banded, "analyzed") == "1", "the rest of the measurement lands"
    assert tags.read_energy_from_file(model) == 6, "an unmarked file takes the model's level"


def test_a_restamp_fails_a_file_whose_tags_cannot_be_read_rather_than_call_it_set_by_hand(
    cfg, folder, silence, monkeypatch
):
    energy.save_calibration(cfg, calibration_over(count=20))
    broken = folder / "broken.flac"
    broken.write_bytes(b"fLaC not audio")
    place(folder, silence, "model", energylevel=8)
    bind_measuring(monkeypatch, {"broken": 0, "model": 0})

    job = queued("restamp", folder)
    code, _out = drive(resume_argv(job.job_id))
    assert code != int(ExitCode.OK)
    assert item_states(job.job_id)["broken.flac"] is jobs.ItemState.FAILED
    assert item_causes(job.job_id)["broken.flac"] == "analysis-write-failed"
    assert broken.read_bytes() == b"fLaC not audio"
