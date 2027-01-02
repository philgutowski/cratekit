"""U1251: ``crate master`` takes a set to the loudest level one constant gain can reach
under the peak ceiling, and says so when that is under the level asked for.

The decision is driven through the stand-in encoder from ``tests/test_master_cli.py``;
the real encodes at the end are ffmpeg's own.
"""

from __future__ import annotations

import array
import shutil
import subprocess
from pathlib import Path

import pytest

from cratekit.core.exit_codes import ExitCode
from cratekit.modules.tools import mastering
from tests._containers import require_ffmpeg
from tests._loudness import measured as _report
from tests.test_master_cli import _drive, _encoder, _queued
from tests.test_master_cli import configured as configured  # noqa: PLC0414
from tests.test_master_cli import library as library  # noqa: PLC0414

#: The night this was filed from: -14.24 LUFS and +0.06 dBTP once levelled, under a
#: ceiling of -1 dBTP, so one gain goes down 1.06 dB and the margin of 0.05 more.
NO_ROOM = _report(-14.24, 5.0, 0.06)
NO_ROOM_USED = -15.35


def _source(directory: Path) -> Path:
    path = directory / "REC001.wav"
    path.write_bytes(b"audio of REC001.wav")
    return path


def _codes(report: mastering.Report) -> dict[str, str]:
    return {notice["code"]: notice["message"] for notice in mastering.notices(report)}


# ── The level used ──


@pytest.mark.parametrize(
    ("asked", "loudness", "peak", "used", "gain"),
    [
        pytest.param(-14.0, -20.0, -15.0, -14.0, 6.0, id="room"),
        pytest.param(-14.0, -14.24, 0.06, -15.35, -1.11, id="no-room"),
        pytest.param(-9.0, -14.24, 0.06, -15.35, -1.11, id="explicit-no-room"),
        pytest.param(-16.0, -14.24, 0.06, -16.0, -1.76, id="explicit-room"),
        pytest.param(-14.0, -11.5, 6.4, -18.95, -7.45, id="a-float-source-far-over-full-scale"),
        pytest.param(-14.0, -20.0, -7.05, -14.0, 6.0, id="the-last-level-with-room"),
        pytest.param(-14.0, -20.0, -7.04, -14.01, 5.99, id="the-first-without"),
    ],
)
def test_the_level_used_is_the_loudest_one_gain_reaches(asked, loudness, peak, used, gain):
    chosen = mastering.chosen_target(
        mastering.Settings(target_lufs=asked),
        mastering.Loudness(integrated_lufs=loudness, true_peak_db=peak),
    )
    assert chosen.asked_lufs == asked
    # Exact: the level is printed, at two decimals.
    assert chosen.used_lufs == used
    assert chosen.gain_db == pytest.approx(gain, abs=1e-9)
    assert chosen.lowered is (used < asked)
    assert peak + chosen.gain_db <= -1.0


@pytest.mark.parametrize(
    ("measured", "missing"),
    [
        (mastering.Loudness(true_peak_db=-3.0), "integrated"),
        (mastering.Loudness(integrated_lufs=-20.0), "true peak"),
    ],
    ids=["loudness", "peak"],
)
def test_a_measurement_missing_a_value_refuses_rather_than_picking_a_level(measured, missing):
    with pytest.raises(mastering.MasteringRefused) as excinfo:
        mastering.chosen_target(mastering.DEFAULT_SETTINGS, measured)
    assert excinfo.value.refusal is mastering.Refusal.ENCODER_FAILED
    assert f"did not report {missing}," in excinfo.value.detail


def _encode_gain(seen) -> str:
    (encode,) = [c for c in seen if c.label == "normalize-and-encode"]
    return encode.argv[encode.argv.index("-af") + 1].split(",")[0]


@pytest.mark.parametrize("asked", [None, -12.0], ids=["the-default", "an-explicit-lufs"])
def test_no_room_lowers_the_target_and_says_the_level_asked_used_and_why(tmp_path, asked):
    seen, inner = [], _encoder(levelled=NO_ROOM)

    def runner(command):
        seen.append(command)
        return inner(command)

    settings = mastering.Settings() if asked is None else mastering.Settings(target_lufs=asked)
    report = mastering.master(_source(tmp_path), settings=settings, runner=runner)

    assert _encode_gain(seen) == "volume=-1.110000000dB:precision=double"
    told = _codes(report)["loudness-lowered"]
    assert "-15.35 LUFS" in told and f"not the {asked or -14:g} asked for" in told
    assert "+0.06 dBTP" in told and "-1 dBTP ceiling" in told and "-1.11 dB" in told
    assert mastering.as_payload(report)["target"] == {
        "asked_lufs": asked or -14.0, "used_lufs": NO_ROOM_USED, "gain_db": -1.11,
    }


def test_room_for_the_asked_target_changes_nothing_and_says_nothing(tmp_path):
    report = mastering.master(_source(tmp_path), runner=_encoder())
    assert mastering.notices(report) == []
    assert mastering.as_payload(report)["target"] == {
        "asked_lufs": -14.0, "used_lufs": -14.0, "gain_db": 6.0,
    }


def test_the_finished_job_says_the_level_it_used(configured, monkeypatch):
    source = _source(configured.library.root)
    monkeypatch.setattr(mastering, "subprocess_runner", _encoder(levelled=NO_ROOM))
    job_id = _queued(source)
    code, envelope = _drive(["master", str(source), "--job", job_id])
    assert code == int(ExitCode.OK), envelope
    told = {warning["code"]: warning["message"] for warning in envelope["warnings"]}
    assert "-15.35 LUFS" in told["loudness-lowered"]
    (summary,) = envelope["data"]["progress"]["master"]
    assert summary["target"] == {"asked_lufs": -14.0, "used_lufs": -15.35, "gain_db": -1.11}


# ── Real encodes ──


def _ffmpeg(*args: str) -> subprocess.CompletedProcess:
    proc = subprocess.run(
        [require_ffmpeg(), "-hide_banner", "-nostats", "-y", *args], capture_output=True,
    )
    assert proc.returncode == 0, proc.stderr[-400:]
    return proc


def _synthetic(path: Path, expression: str, seconds: int) -> Path:
    _ffmpeg("-f", "lavfi", "-i", f"aevalsrc='{expression}':s=44100:d={seconds}",
            "-c:a", "pcm_s24le", str(path))
    return path


def _samples(path: Path) -> array.array:
    return array.array("i", _ffmpeg("-v", "error", "-i", str(path), "-f", "s32le", "-").stdout)


def _measured(path: Path) -> mastering.Loudness:
    """The file measured as the run measures, its peak oversampled."""
    return mastering._measure(
        path, ffmpeg=require_ffmpeg(), runner=mastering.subprocess_runner
    )


@pytest.mark.parametrize("hertz", [1000, 11025], ids=["plain-peaks", "peaks-between-samples"])
def test_a_real_set_with_no_room_is_one_constant_gain_of_its_levelled_input(tmp_path, hertz):
    """A quiet tone under a click every second: its peaks leave no room for -14 LUFS.

    At a quarter of the rate, an eighth of a turn in, a click's true peak is
    3 dB over any sample of it, which a gain read off sample peaks would miss.
    """
    clicks = (
        "0.05*sin(2*PI*220*t)"
        f"+if(lt(mod(t,1),0.02),0.85*sin(2*PI*{hertz}*t+PI/4),0)"
    )
    source = _synthetic(tmp_path / "REC001.wav", clicks, 12)
    levelled = tmp_path / "levelled.wav"

    def runner(command):
        if command.label == "normalize-and-encode":
            shutil.copy(command.argv[command.argv.index("-i") + 1], levelled)
        return mastering.subprocess_runner(command)

    report = mastering.master(source, output_dir=tmp_path / "out", runner=runner)

    used = report.target.used_lufs
    assert used < -14.0 and "loudness-lowered" in _codes(report)
    gain = 10 ** (report.target.gain_db / 20)
    before, after = _samples(levelled), _samples(report.output)
    assert len(before) == len(after) == 12 * 44100
    # Within one step of 24 bits, in the 32 bit samples both are read as.
    assert max(abs(a - b * gain) for a, b in zip(after, before, strict=True)) <= 256
    # The after figures are the written master's, its true peak just under the ceiling.
    assert report.after == _measured(report.output)
    assert -1.06 <= report.after.true_peak_db <= -1.0
    assert report.after.integrated_lufs == pytest.approx(used, abs=0.01)
