"""U1253: ``crate master`` measures with ebur128 and an oversampled peak, moves the set by
one gain in double precision, reads the after figures off the written master, and says on
the running job what it is doing and since when.

The old chain, loudnorm, is kept here alone, to hold the new one to its samples.
"""

from __future__ import annotations

import array
import json
import math
import shutil
import sqlite3
import subprocess
from pathlib import Path

import pytest

from cratekit.core import jobs
from cratekit.core.cause import CratekitError
from cratekit.core.exit_codes import ExitCode
from cratekit.master import cli as master_cli
from cratekit.modules.tools import mastering
from cratekit.modules.tools.mastering import CommandResult, Loudness, Stage
from tests._containers import require_ffmpeg
from tests._loudness import measured
from tests.test_master_cli import _drive, _encoder, _queued
from tests.test_master_cli import configured as configured  # noqa: PLC0414
from tests.test_master_cli import library as library  # noqa: PLC0414

UNKNOWN = Loudness()


def _source(directory: Path) -> Path:
    path = directory / "REC001.wav"
    path.write_bytes(b"audio of REC001.wav")
    return path


def _ffmpeg(*args: str) -> bytes:
    proc = subprocess.run(
        [require_ffmpeg(), "-v", "error", "-y", *args], capture_output=True,
    )
    assert proc.returncode == 0, proc.stderr[-400:]
    return proc.stdout


def _synthetic(path: Path, expression: str, seconds: float, codec: str = "pcm_s24le",
               rate: int = 44_100) -> Path:
    _ffmpeg("-f", "lavfi", "-i", f"aevalsrc='{expression}':s={rate}:d={seconds}",
            "-c:a", codec, str(path))
    return path


def _measure(path: Path) -> Loudness:
    return mastering._measure(path, ffmpeg=require_ffmpeg(), runner=mastering.subprocess_runner)


# ── The report ──


def test_a_whole_report_gives_the_last_frames_figures_and_the_peak():
    assert mastering.parse_loudness(measured(-14.237, 5.304, 0.0612)) == Loudness(
        integrated_lufs=-14.237, loudness_range=5.304, true_peak_db=0.0612
    )


def test_a_real_report_is_read_at_three_decimals(tmp_path):
    """A full scale 997 Hz sine in one channel is -3.01 LUFS by BS.1770, so this is -23.01."""
    found = _measure(_synthetic(tmp_path / "tone.wav", "0.1*sin(2*PI*997*t)", 5))
    assert found.integrated_lufs == pytest.approx(-23.01, abs=0.02)
    assert found.loudness_range == 0.0
    assert found.true_peak_db == pytest.approx(-20.0, abs=0.01)


@pytest.mark.parametrize(
    "expression",
    ["0.1*sin(2*PI*220*t)+if(gt(t,2.03),0.7*sin(2*PI*1000*t),0)",
     "0.1*sin(2*PI*220*t)|0.8*sin(2*PI*1000*t)"],
    ids=["after-the-last-whole-tenth", "second-channel-alone"],
)
def test_a_peak_is_found_wherever_it_is(tmp_path, expression):
    """ebur128's frames miss the first, and its 8.0 meter off x86 the second."""
    found = _measure(_synthetic(tmp_path / "tone.wav", expression, 2.06))
    assert found.true_peak_db == pytest.approx(20 * math.log10(0.8), abs=0.3)


WHOLE = measured(-14.237, 5.304, 0.0612)


@pytest.mark.parametrize(
    ("result", "expected"),
    [
        pytest.param(measured(-70.0, 0.0, "-inf"), UNKNOWN, id="digital-silence"),
        pytest.param(CommandResult(0), UNKNOWN, id="nothing"),
        pytest.param(CommandResult(0, stdout=WHOLE.stdout), UNKNOWN, id="no-summary"),
        pytest.param(CommandResult(0, stderr=WHOLE.stderr), Loudness(true_peak_db=0.0612),
                     id="no-frames"),
        pytest.param(
            CommandResult(0, WHOLE.stdout[:WHOLE.stdout.index("frame:1")], WHOLE.stderr),
            Loudness(true_peak_db=0.0612), id="frames-cut-off-between",
        ),
        pytest.param(
            CommandResult(0, WHOLE.stdout[:WHOLE.stdout.rindex("I=-14.2") + 9], WHOLE.stderr),
            Loudness(true_peak_db=0.0612), id="frames-cut-off-in-the-figure",
        ),
        pytest.param(
            CommandResult(0, WHOLE.stdout.replace("I=-14.237", "I=-14.137"), WHOLE.stderr),
            Loudness(true_peak_db=0.0612), id="frames-a-tenth-away",
        ),
        pytest.param(
            CommandResult(0, WHOLE.stdout, WHOLE.stderr[:WHOLE.stderr.index("612")]),
            UNKNOWN, id="summary-cut-off-in-the-peak",
        ),
        pytest.param(
            CommandResult(0, WHOLE.stdout, WHOLE.stderr.replace("NaNs: 0.0", "NaNs: 0.5")),
            UNKNOWN, id="a-sample-that-is-no-number",
        ),
    ],
)
def test_a_report_not_whole_or_never_heard_is_unknown(result, expected):
    assert mastering.parse_loudness(result) == expected


def test_a_peak_between_samples_is_the_wave_s_own(tmp_path):
    """A 0.8 tone at a quarter of the rate, every sample 45 degrees off its crest."""
    found = _measure(_synthetic(
        tmp_path / "tone.wav", "0.8*min(1,t)*min(1,3-t)*sin(2*PI*12000*t+PI/4)", 3, rate=48_000))
    assert found.true_peak_db == pytest.approx(20 * math.log10(0.8), abs=0.05)


@pytest.mark.parametrize("broken", ["0/0", "1/0"], ids=["nan", "infinity"])
def test_a_float_recording_with_a_sample_that_is_no_number_is_refused(tmp_path, broken):
    """ebur128 hears it only up to there, so its level would be the quiet opening's."""
    source = _synthetic(
        tmp_path / "REC001.wav",
        f"if(eq(n,88200),{broken},if(lt(t,2),0.05,0.6)*sin(2*PI*220*t))", 6, "pcm_f32le")
    with pytest.raises(mastering.MasteringRefused, match="holding a sample that is no number"):
        mastering.master(source, output_dir=tmp_path / "out")
    assert not list((tmp_path / "out").iterdir())


def test_a_silent_recording_refuses_as_before(tmp_path):
    source = _synthetic(tmp_path / "REC001.wav", "0", 2)
    with pytest.raises(mastering.MasteringRefused) as excinfo:
        mastering.master(source, output_dir=tmp_path / "out")
    assert excinfo.value.refusal is mastering.Refusal.ENCODER_FAILED
    assert "the levelled recording did not report integrated, true peak," in excinfo.value.detail
    assert not list((tmp_path / "out").iterdir())


# ── The written master ──


@pytest.mark.parametrize(("peak", "over"), [(-1.0, False), (-0.99, True), (0.4, True)])
def test_a_master_over_its_ceiling_is_kept_and_said(tmp_path, peak, over):
    report = mastering.master(
        _source(tmp_path), runner=_encoder(written=measured(-13.8, 4.0, peak))
    )
    assert report.output.is_file()
    assert report.after == Loudness(-13.8, 4.0, peak)
    told = {notice["code"]: notice["message"] for notice in mastering.notices(report)}
    assert set(told) == ({"master-over-ceiling"} if over else set())
    if over:
        assert f"{peak:+.2f} dBTP, over the -1 dBTP ceiling" in told["master-over-ceiling"]


@pytest.mark.parametrize(
    "written",
    [measured(-70.0, 0.0, "-inf"), CommandResult(0), CommandResult(1, stderr="Invalid data")],
    ids=["silent", "says-nothing", "fails"],
)
def test_a_master_that_cannot_be_measured_is_refused_and_not_kept(tmp_path, written):
    source, wrote = _source(tmp_path), []
    inner = _encoder(written=written)

    def runner(command):
        read = Path(command.argv[command.argv.index("-i") + 1]) if "-i" in command.argv else None
        if read is not None and read.name.endswith(mastering.OUTPUT_SUFFIX):
            wrote.append(read.is_file())
        return inner(command)

    with pytest.raises(CratekitError) as excinfo:
        master_cli.run_master(master_cli.frozen_payload(str(source), None, False), runner=runner)
    assert excinfo.value.cause.reason == "encoder-failed" and wrote == [True]
    archived = tmp_path / mastering.ARCHIVE_DIRNAME / source.name
    assert source.read_bytes() == archived.read_bytes() == b"audio of REC001.wav"
    assert {p for p in tmp_path.rglob("*") if p.is_file()} == {source, archived}


# ── The stage, off the running job ──


def test_a_running_job_shows_its_stage_and_when_it_began(configured, monkeypatch):
    """Read through ``crate job show`` while each command of the run is running."""
    source = _source(configured.library.root)
    inner, shown, clock = _encoder(), [], iter(range(100))
    monkeypatch.setattr(
        jobs, "timestamp", lambda: f"2027-01-01T00:00:{next(clock):02d}+00:00"
    )

    def runner(command):
        code, envelope = _drive(["job", "show", job_id])
        assert code == int(ExitCode.OK)
        row = envelope["data"]["progress"]
        assert row["state"] == "running"
        if not shown or shown[-1][0] != row["stage"]:
            shown.append((row["stage"], row["updated"]))
        assert shown[-1] == (row["stage"], row["updated"]), "the time is the stage's start"
        return inner(command)

    job_id = _queued(source)
    monkeypatch.setattr(mastering, "subprocess_runner", runner)
    code, envelope = _drive(["master", str(source), "--job", job_id])
    assert code == int(ExitCode.OK), envelope
    assert [stage for stage, _ in shown] == [
        "reading the recording", "looking for dead air at the end", "measuring the recording",
        "levelling the recording", "measuring the levelled recording", "encoding the master",
        "measuring the master",
    ]
    began = [when for _, when in shown]
    assert began == sorted(set(began))


def test_a_joined_run_tells_every_stage_in_order(tmp_path):
    parts = [tmp_path / name for name in ("REC001.wav", "REC002.wav")]
    for part in parts:
        part.write_bytes(part.name.encode())
    told: list[Stage] = []
    mastering.master_parts(parts, runner=_encoder(), tell=told.append)
    assert told == list(Stage)


@pytest.mark.parametrize("named", [False, True], ids=["sqlite", "a-job-that-is-gone"])
def test_a_queue_that_cannot_be_written_costs_the_master_nothing(configured, monkeypatch, named):
    source = _source(configured.library.root)
    job_id = _queued(source)
    monkeypatch.setattr(mastering, "subprocess_runner", _encoder())

    real = jobs.enter_stage

    def broken(store, job_id, stage):
        if named:
            real(store, "gone", stage)
        raise sqlite3.OperationalError("database or disk is full")

    monkeypatch.setattr(jobs, "enter_stage", broken)
    code, envelope = _drive(["master", str(source), "--job", job_id])
    assert code == int(ExitCode.OK), envelope
    assert mastering.output_path(source).is_file()


def test_only_a_running_job_changes_its_stage(configured):
    job_id = _queued(_source(configured.library.root))
    with jobs.open_store() as store:
        assert jobs.enter_stage(store, job_id, "encoding").stage is None
        jobs.transition(store, job_id, jobs.JobState.RUNNING)
        assert jobs.enter_stage(store, job_id, "encoding").stage == "encoding"
        jobs.cancel(store, job_id)
        cancelled = jobs.enter_stage(store, job_id, "measuring")
        assert (cancelled.state, cancelled.stage) == (jobs.JobState.CANCELLED, "encoding")


# ── Held to the old chain ──


def _old_last_pass(levelled: Path, out: Path, report: mastering.Report, command) -> None:
    """loudnorm's linear mode as the run used it until U1253, given the same gain."""
    chosen = report.target
    chain = command.argv[command.argv.index("-af") + 1]
    _, conversion = chain.split(",", 1)
    old = (
        f"loudnorm=I={chosen.used_lufs}:TP={chosen.ceiling_db}:LRA=50"
        f":measured_I={chosen.used_lufs - chosen.gain_db:.9f}:measured_TP={chosen.peak_db}"
        f":measured_LRA=5:measured_thresh=-30:linear=true:print_format=json"
    )
    proc = subprocess.run(
        [require_ffmpeg(), "-hide_banner", "-nostats", "-y", "-i", str(levelled),
         "-af", f"{old},{conversion}", "-c:a", "flac", "-bits_per_raw_sample",
         "24" if report.bit_depth == "24-bit" else "16", str(out)],
        capture_output=True, text=True,
    )
    assert proc.returncode == 0, proc.stderr[-400:]
    said = json.loads(proc.stderr[proc.stderr.rindex("{"):proc.stderr.rindex("}") + 1])
    assert said["normalization_type"] == "linear"


def _samples(path: Path) -> array.array:
    return array.array("i", _ffmpeg("-i", str(path), "-f", "s32le", "-"))


@pytest.mark.parametrize(
    ("codec", "depth", "level"),
    [("pcm_s16le", 16, "0.4"), ("pcm_s24le", 24, "0.4"), ("pcm_f32le", 24, "1.9")],
)
def test_the_new_last_pass_writes_the_old_ones_samples(tmp_path, codec, depth, level):
    """A tone swelling under a beat, mastered for real, then by the old filter."""
    source = _synthetic(
        tmp_path / "REC001.wav",
        f"{level}*sin(2*PI*220*t)*(0.6+0.4*sin(2*PI*0.2*t))*if(lt(mod(t,0.5),0.1),1,0.3)", 20, codec,
    )
    levelled, seen = tmp_path / "levelled.wav", []

    def runner(command):
        if command.label == "normalize-and-encode":
            shutil.copy(command.argv[command.argv.index("-i") + 1], levelled)
            seen.append(command)
        return mastering.subprocess_runner(command)

    report = mastering.master(source, output_dir=tmp_path / "out", runner=runner)
    assert abs(report.target.gain_db) > 0.5, "a gain of nothing would compare nothing"
    _old_last_pass(levelled, tmp_path / "old.flac", report, seen[0])
    new, old = _samples(report.output), _samples(tmp_path / "old.flac")
    assert len(new) == len(old) == 20 * 44100
    assert max(abs(a - b) for a, b in zip(new, old, strict=True)) <= 1 << (32 - depth)
