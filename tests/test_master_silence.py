"""U1122: ``crate master`` cuts dead air at the joins, checks the destination's room
before any work, and reads the master's length back.

The stand-in encoder from ``tests/test_master_cli.py`` answers every stage and
keeps each file's length, so the engine's decisions are driven without audio;
one test at the end masters a real recording ending in dead air.
"""

from __future__ import annotations

import math
import subprocess
from array import array
from pathlib import Path

import pytest

from cratekit.core.exit_codes import ExitCode
from cratekit.master import cli as master_cli
from cratekit.modules.tools import mastering
from tests._containers import require_ffmpeg
from tests._loudness import measured
from tests.test_master_cli import PART_SECONDS, _drive, _encoder, _entry, _queued
from tests.test_master_cli import configured as configured  # noqa: PLC0414
from tests.test_master_cli import library as library  # noqa: PLC0414

FAT = "msdos"
ROOMY = 1 << 50


def _silent(*runs: tuple[float, float | None]) -> str:
    """silencedetect's stderr for these runs; an end of None is a run left open at the end."""
    lines = []
    for start, end in runs:
        lines.append(f"[silencedetect @ 0x1] silence_start: {start}")
        if end is not None:
            lines.append(f"[silencedetect @ 0x1] silence_end: {end} | silence_duration: {end - start}")
    return "\n".join(lines) + "\n"


def _parts(directory: Path, *names: str) -> list[Path]:
    """Parts on disk as bytes: the stand-in never reads audio, the archive does."""
    paths = []
    for name in names:
        path = directory / name
        path.write_bytes(f"audio of {name}".encode())
        paths.append(path)
    return paths


def _volumes(by_directory: dict[Path, mastering.Volume] | None = None, *, default=None):
    """A volume reader answering per directory, roomy and uncapped unless told otherwise."""
    fallback = default or mastering.Volume(device=1, free_bytes=ROOMY, filesystem="apfs")
    asked: list[Path] = []

    def read(path: Path) -> mastering.Volume:
        asked.append(path)
        return (by_directory or {}).get(path, fallback)

    return read, asked


class _Seen:
    """The stand-in, recording every command and every concat listing it was handed."""

    def __init__(self, **kwargs) -> None:
        self.commands: list[mastering.Command] = []
        self.listings: list[str] = []
        self.inner = _encoder(**kwargs)

    def __call__(self, command: mastering.Command) -> mastering.CommandResult:
        self.commands.append(command)
        if "concat" in command.argv:
            self.listings.append(Path(command.argv[command.argv.index("-i") + 1]).read_text())
        return self.inner(command)

    @property
    def labels(self) -> list[str]:
        return [command.label for command in self.commands]


def _run(parts, runner, **kwargs):
    volumes, _ = _volumes()
    kwargs.setdefault("volumes", volumes)
    return mastering.master_parts(parts, runner=runner, **kwargs)


# ── Dead air at the edges ──


def test_a_part_ending_in_dead_air_is_cut_at_its_outpoint_and_named(tmp_path):
    first, second = _parts(tmp_path, "REC001.wav", "REC002.wav")
    runner = _Seen(silences={"REC002.wav": _silent((40.0, 60.0))})

    report = _run([first, second], runner)

    (listing,) = runner.listings
    assert listing.splitlines()[1:] == [f"file '{second.resolve()}'", "outpoint 40.000000"]
    assert "inpoint" not in listing
    assert report.spans[1].outpoint == 40.0 and report.spans[0].cut is False
    assert report.kept_seconds == pytest.approx(PART_SECONDS + 40.0)
    assert report.master_seconds == pytest.approx(PART_SECONDS + 40.0)
    payload = mastering.as_payload(report)
    assert payload["silence"][1]["cut_after"] == 40.0
    assert payload["silence"][1]["part"] == str(second)
    assert payload["length"] == {"kept_seconds": 100.0, "master_seconds": 100.0}
    # The parts are never changed, and both are archived.
    assert second.read_bytes() == b"audio of REC002.wav"
    assert [p.name for p in report.archives] == ["REC001.wav", "REC002.wav"]


def test_leading_dead_air_is_cut_at_the_inpoint(tmp_path):
    first, second = _parts(tmp_path, "REC001.wav", "REC002.wav")
    runner = _Seen(silences={"REC001.wav": _silent((0.0, 35.5))})

    report = _run([first, second], runner)

    assert runner.listings[0].splitlines()[:2] == [f"file '{first.resolve()}'", "inpoint 35.500000"]
    assert report.kept_seconds == pytest.approx(2 * PART_SECONDS - 35.5)


def test_a_part_silent_throughout_is_left_out_and_named_but_still_archived(tmp_path):
    parts = _parts(tmp_path, "REC001.wav", "RECTMP.wav", "REC002.wav")
    runner = _Seen(silences={"RECTMP.wav": _silent((0.0, PART_SECONDS))})

    report = _run(parts, runner)

    assert "RECTMP" not in runner.listings[0]
    assert report.spans[1].left_out and report.spans[1].kept_seconds == 0.0
    assert mastering.as_payload(report)["silence"][1]["left_out"] is True
    assert report.kept_seconds == pytest.approx(2 * PART_SECONDS)
    assert (tmp_path / mastering.ARCHIVE_DIRNAME / "RECTMP.wav").is_file()


def test_a_run_left_open_at_the_end_is_cut_too():
    runs = mastering.parse_silences(_silent((50.0, None)), 60.0)
    assert runs == (mastering.Silence(50.0, 60.0),)
    span = mastering.plan_span(Path("REC.wav"), 60.0, runs)
    assert (span.inpoint, span.outpoint, span.left_out) == (None, 50.0, False)


def test_dead_air_inside_a_part_is_kept_and_reported_with_its_position(tmp_path):
    (source,) = _parts(tmp_path, "REC001.wav")
    runner = _Seen(silences={"REC001.wav": _silent((10.0, 45.0))})

    report = _run([source], runner)

    # Nothing to cut, so the recording is encoded from itself, never copied.
    assert runner.listings == []
    assert report.spans[0].inside == (mastering.Silence(10.0, 45.0),)
    assert mastering.as_payload(report)["silence"][0]["silence_kept"] == [
        {"start": 10.0, "seconds": 35.0}
    ]
    assert report.kept_seconds == PART_SECONDS


def test_a_run_short_of_an_edge_is_inside_not_at_it():
    """The edge is a tenth of a second wide: a run starting later is kept."""
    span = mastering.plan_span(Path("REC.wav"), 60.0, [mastering.Silence(0.2, 40.0)])
    assert (span.inpoint, span.inside) == (None, (mastering.Silence(0.2, 40.0),))
    span = mastering.plan_span(Path("REC.wav"), 60.0, [mastering.Silence(20.0, 59.8)])
    assert (span.outpoint, span.inside) == (None, (mastering.Silence(20.0, 59.8),))
    span = mastering.plan_span(Path("REC.wav"), 60.0, [mastering.Silence(0.1, 59.9)])
    assert span.left_out


def test_keep_silence_joins_every_byte_and_never_scans(tmp_path):
    first, second = _parts(tmp_path, "REC001.wav", "REC002.wav")
    runner = _Seen(silences={"REC002.wav": _silent((40.0, 60.0))})

    report = _run([first, second], runner, keep_silence=True)

    assert "silence-scan" not in runner.labels
    assert runner.listings[0] == f"file '{first.resolve()}'\nfile '{second.resolve()}'\n"
    assert report.spans == () and report.kept_seconds == 2 * PART_SECONDS


def test_a_single_recording_takes_the_same_edge_trim(tmp_path):
    (source,) = _parts(tmp_path, "REC001.wav")
    runner = _Seen(silences={"REC001.wav": _silent((0.0, 12.0), (30.0, 60.0))})

    report = _run([source], runner)

    assert runner.listings[0].splitlines() == [
        f"file '{source.resolve()}'", "inpoint 12.000000", "outpoint 30.000000",
    ]
    assert report.output == tmp_path / "REC001_mastered.flac"
    assert report.archived_to == tmp_path / mastering.ARCHIVE_DIRNAME / "REC001.wav"
    assert report.parts == () and report.kept_seconds == pytest.approx(18.0)
    assert not list(tmp_path.glob(".cratekit-join-*"))


def test_every_part_silent_refuses_before_anything_is_written(tmp_path):
    parts = _parts(tmp_path, "REC001.wav", "REC002.wav")
    everything = _silent((0.0, PART_SECONDS))
    runner = _Seen(silences={"REC001.wav": everything, "REC002.wav": everything})

    with pytest.raises(mastering.MasteringRefused) as excinfo:
        _run(parts, runner)

    assert excinfo.value.refusal is mastering.Refusal.SOURCE_UNSUPPORTED
    assert not (tmp_path / mastering.ARCHIVE_DIRNAME).exists()
    assert set(runner.labels) == {"probe", "silence-scan"}


def test_a_part_whose_container_gives_no_length_is_measured_by_decoding_it(tmp_path):
    """A FLAC written to a pipe probes with no length; base mastered it, so this must."""
    first, second = _parts(tmp_path, "REC001.flac", "REC002.flac")
    for keep in (False, True):
        runner = _Seen(unmeasured={"REC002.flac"}, lengths={"REC002.flac": 75.5})
        report = _run([first, second], runner, keep_silence=keep, overwrite=True)
        assert runner.labels.count("length-read") == 1
        assert report.kept_seconds == pytest.approx(PART_SECONDS + 75.5)


def test_a_part_with_no_length_even_decoded_refuses_before_anything_is_written(tmp_path):
    (source,) = _parts(tmp_path, "REC001.wav")

    def runner(command):
        if command.label == "probe":
            return mastering.CommandResult(0, stdout="sample_rate=44100\nsample_fmt=s16\n")
        if command.label == "length-read":
            return mastering.CommandResult(0, stderr="no timestamps at all")
        raise AssertionError(command.label)

    with pytest.raises(mastering.MasteringRefused) as excinfo:
        _run([source], runner)
    assert excinfo.value.refusal is mastering.Refusal.ENCODER_FAILED
    assert "no usable length" in excinfo.value.detail
    assert not (tmp_path / mastering.ARCHIVE_DIRNAME).exists()


def test_an_empty_part_is_left_out_rather_than_refusing_the_run(tmp_path):
    first, empty = _parts(tmp_path, "REC001.wav", "RECTMP.wav")
    runner = _Seen(lengths={"RECTMP.wav": 0.0})
    for keep in (False, True):
        report = _run([first, empty], runner, keep_silence=keep, overwrite=True)
        assert "RECTMP" not in runner.listings[-1]
        assert report.kept_seconds == PART_SECONDS


def test_the_scan_asks_for_fifty_decibels_for_thirty_seconds():
    assert mastering.silence_filter() == "silencedetect=noise=-50dB:d=30"


def test_a_run_reported_past_the_end_is_clamped_to_it():
    (run,) = mastering.parse_silences(_silent((50.0, 60.4)), 60.0)
    assert run.end == 60.0


# ── The destination's room ──

#: Two parts long enough that their 16 bit master passes FAT32's cap.
LONG = 20_000.0


def _refused_for_room(tmp_path, volumes, **kwargs):
    parts = _parts(tmp_path, "REC001.wav", "REC002.wav")
    runner = _Seen(lengths={"REC001.wav": LONG, "REC002.wav": LONG})
    with pytest.raises(mastering.MasteringRefused) as excinfo:
        mastering.master_parts(parts, runner=runner, volumes=volumes, **kwargs)
    # Read only: the probes and the scans, then the refusal, before any archive.
    assert set(runner.labels) == {"probe", "silence-scan"}
    assert not (tmp_path / mastering.ARCHIVE_DIRNAME).exists()
    assert not list(tmp_path.rglob("*.flac"))
    return excinfo.value


def test_a_fat32_destination_too_small_for_the_master_refuses_before_any_work(tmp_path):
    out, work = tmp_path / "stick", tmp_path / "work"
    volumes, _ = _volumes({out: mastering.Volume(device=2, free_bytes=ROOMY, filesystem=FAT)})

    refused = _refused_for_room(tmp_path, volumes, output_dir=out, workspace=work)

    assert refused.refusal is mastering.Refusal.DESTINATION_TOO_SMALL
    assert "the master is estimated at" in refused.detail and FAT in refused.detail
    assert "--output-dir" in refused.detail
    assert not out.exists()


def test_the_estimate_is_the_pcm_times_the_flac_ratio_at_its_depth():
    sixteen = mastering.SourceProbe(sample_rate=44100, sample_fmt="s16", size_bytes=0, channels=2)
    deeper = mastering.SourceProbe(sample_rate=48000, sample_fmt="s32", size_bytes=0, channels=2)
    assert mastering.estimated_output_bytes(10.0, sixteen) == int(10 * 44100 * 2 * 2 * 0.65)
    assert mastering.estimated_output_bytes(10.0, deeper) == int(10 * 48000 * 2 * 3 * 0.75)
    # 16 bit stereo at 44.1k passes FAT32's cap a little over ten hours in.
    cap = mastering.FILE_SIZE_CAPS["vfat"]
    assert mastering.estimated_output_bytes(2 * LONG, sixteen) > cap
    assert mastering.estimated_output_bytes(LONG, sixteen) < cap


def test_low_free_space_refuses_before_any_work(tmp_path):
    low = mastering.Volume(device=1, free_bytes=1 << 20, filesystem="apfs")
    volumes, _ = _volumes(default=low)

    refused = _refused_for_room(tmp_path, volumes)

    assert refused.refusal is mastering.Refusal.DESTINATION_TOO_SMALL
    assert "1 MiB free" in refused.detail and "--output-dir" in refused.detail


def test_the_free_space_check_sums_what_one_volume_holds_at_once(tmp_path):
    parts = _parts(tmp_path, "REC001.wav", "REC002.wav")
    runner = _Seen(lengths={"REC001.wav": LONG, "REC002.wav": LONG})
    probe = mastering.SourceProbe(sample_rate=44100, sample_fmt="s16", size_bytes=0)
    master_alone = mastering.estimated_output_bytes(2 * LONG, probe)
    # Room for the master alone is not room for the master and the intermediate.
    volume = mastering.Volume(device=1, free_bytes=master_alone + 1, filesystem="apfs")
    volumes, _ = _volumes(default=volume)
    with pytest.raises(mastering.MasteringRefused) as excinfo:
        mastering.master_parts(parts, runner=runner, volumes=volumes)
    assert "drift intermediate" in excinfo.value.detail
    # On separate volumes each holds its own share, and the run proceeds.
    out = tmp_path / "out"
    spare = mastering.Volume(device=2, free_bytes=master_alone + 1, filesystem="apfs")
    volumes, _ = _volumes({out: spare}, default=mastering.Volume(1, ROOMY, "apfs"))
    report = mastering.master_parts(
        parts, runner=runner, volumes=volumes, output_dir=out, workspace=tmp_path / "work"
    )
    assert report.output.parent == out


def test_room_for_each_file_alone_is_not_room_for_all_of_them(tmp_path):
    """Every planned file is counted, at its own width, and summed on its volume."""
    probe = mastering.SourceProbe(sample_rate=44100, sample_fmt="s16", size_bytes=0, channels=2)
    work, out = tmp_path / "work", tmp_path / "out"
    parts = _parts(tmp_path, "REC001.wav", "REC002.wav")
    spans = [mastering.PartSpan(path=p, duration=10.0) for p in parts]
    planned = mastering._planned_files(
        spans, probe, target=out / "m.flac", scratch=work, joined=True, archives=[]
    )
    sizes = {item.what: item.size_bytes for item in planned}
    assert sizes == {
        "joined recording": sum(p.stat().st_size for p in parts),
        "drift intermediate": 20 * 44100 * 2 * 3,
        "master": mastering.estimated_output_bytes(20.0, probe),
    }
    biggest = max(sizes.values())
    volume = mastering.Volume(device=1, free_bytes=biggest + 1, filesystem="apfs")
    with pytest.raises(mastering.MasteringRefused):
        mastering.check_room(planned, lambda path: volume)


def test_an_archive_already_taken_is_not_counted_again(tmp_path):
    (source,) = _parts(tmp_path, "REC001.wav")
    planned = []

    def volumes(path):
        planned.append(path)
        return mastering.Volume(device=1, free_bytes=ROOMY, filesystem="apfs")

    _run([source], _Seen(), volumes=volumes)
    assert tmp_path / mastering.ARCHIVE_DIRNAME in planned
    planned.clear()
    (tmp_path / "REC001_mastered.flac").unlink()
    _run([source], _Seen(), volumes=volumes)
    assert tmp_path / mastering.ARCHIVE_DIRNAME not in planned


def test_a_fat_mount_is_read_from_the_deepest_mount_point_holding_the_path():
    mounts = [("/", "ext4"), ("/x/part", "vfat"), ("/x/part two", "exfat")]
    assert mastering._deepest(mounts, Path("/x/part/PIONEER/REC001.wav")) == "vfat"
    assert mastering._deepest(mounts, Path("/x/part two/x")) == "exfat"
    assert mastering._deepest(mounts, Path("/x/parts")) == "ext4"
    assert mastering._unescape_mount("/x/part\\040two") == "/x/part two"
    assert mastering.Volume(1, 0, "msdos").file_size_cap == (4 << 30) - 1
    assert mastering.Volume(1, 0, "exfat").file_size_cap is None


def test_the_real_volume_reader_reads_a_directory_not_yet_made(tmp_path):
    volume = mastering.read_volume(tmp_path / "not" / "yet")
    assert volume.free_bytes > 0 and volume.device == tmp_path.stat().st_dev


# ── The master's length ──


def test_a_master_shorter_than_its_kept_spans_refuses_with_both_lengths(tmp_path):
    (source,) = _parts(tmp_path, "REC001.wav")
    runner = _Seen(master_seconds=PART_SECONDS - 0.5)

    with pytest.raises(mastering.MasteringRefused) as excinfo:
        _run([source], runner)

    refused = excinfo.value
    assert refused.refusal is mastering.Refusal.ENCODER_FAILED
    assert "59.50 s" in refused.detail and "60.00 s" in refused.detail
    assert not (tmp_path / "REC001_mastered.flac").exists()
    assert source.read_bytes() == b"audio of REC001.wav"


@pytest.mark.parametrize(
    ("master_seconds", "refused"),
    [(PART_SECONDS - 0.09, False), (PART_SECONDS - 0.11, True), (PART_SECONDS + 0.5, False)],
)
def test_only_a_master_shorter_than_its_kept_spans_refuses(tmp_path, master_seconds, refused):
    """Longer is a stream copy keeping a packet past a cut: reported, never removed."""
    (source,) = _parts(tmp_path, "REC001.wav")
    runner = _Seen(master_seconds=master_seconds)
    if refused:
        with pytest.raises(mastering.MasteringRefused):
            _run([source], runner)
        assert not (tmp_path / "REC001_mastered.flac").exists()
    else:
        assert _run([source], runner).master_seconds == master_seconds
        assert (tmp_path / "REC001_mastered.flac").exists()


def test_a_master_whose_length_cannot_be_read_refuses(tmp_path):
    (source,) = _parts(tmp_path, "REC001.wav")
    inner = _Seen()

    def runner(command):
        if command.label == "length-check":
            return mastering.CommandResult(0, stdout="duration=N/A\n")
        return inner(command)

    with pytest.raises(mastering.MasteringRefused) as excinfo:
        _run([source], runner)
    assert "read back no length" in excinfo.value.detail


# ── What a person should hear ──


def test_a_clipped_source_and_a_loudness_range_drop_each_print_their_line(tmp_path):
    (source,) = _parts(tmp_path, "REC001.wav")
    report = _run([source], _Seen(recorded=measured(-20.0, 9.0, 2.0), written=measured(-14.0, 6.5, -9.0)))

    found = {notice["code"]: notice["message"] for notice in mastering.notices(report)}
    assert "+2.00 dBTP" in found["source-clipped"] and "cannot undo" in found["source-clipped"]
    assert "2.50 LU" in found["loudness-range-dropped"]
    assert "drift window" in found["loudness-range-dropped"]
    assert mastering.as_payload(report)["notices"] == mastering.notices(report)


@pytest.mark.parametrize("peak", [0.0, -0.5, 0.0002])  # a full scale tone, oversampled
def test_full_scale_and_a_two_lu_drop_print_nothing(tmp_path, peak):
    (source,) = _parts(tmp_path, "REC001.wav")
    report = _run([source], _Seen(recorded=measured(-20.0, 9.0, peak), written=measured(-14.0, 7.0, -9.0)))
    assert mastering.notices(report) == []


def test_a_peak_just_over_full_scale_is_clipped(tmp_path):
    (source,) = _parts(tmp_path, "REC001.wav")
    report = _run([source], _Seen(recorded=measured(-20.0, 5.0, 0.1)))
    assert [notice["code"] for notice in mastering.notices(report)] == ["source-clipped"]


FLOAT_CODECS = ("pcm_f32le", "pcm_f32be", "pcm_f64le", "pcm_f64be")


@pytest.mark.parametrize("names", [("REC001.wav",), ("REC001.wav", "REC002.wav")])
@pytest.mark.parametrize("codec", FLOAT_CODECS)
def test_a_float_source_over_full_scale_is_told_its_peaks_were_kept(tmp_path, codec, names):
    """U1252: float stores the peak as it was, joined or alone, so it never says clipped."""
    parts = _parts(tmp_path, *names)
    report = _run(parts, _Seen(codec=codec, recorded=measured(-20.0, 5.0, 7.46)))

    (notice,) = mastering.notices(report)
    assert notice == {
        "code": "float-peaks-kept",
        "message": (
            "the recording peaks at +7.46 dBTP, above full scale: it is saved in float, "
            "which keeps peaks that high instead of cutting them off"
        ),
    }
    assert mastering.as_payload(report)["notices"] == [notice]


@pytest.mark.parametrize("peak", [0.0, -0.5])
def test_a_float_source_at_or_under_full_scale_prints_nothing(tmp_path, peak):
    (source,) = _parts(tmp_path, "REC001.wav")
    runner = _Seen(codec="pcm_f32le", recorded=measured(-20.0, 5.0, peak))
    assert mastering.notices(_run([source], runner)) == []


@pytest.mark.parametrize("names", [("REC001.wav",), ("REC001.wav", "REC002.wav")])
@pytest.mark.parametrize("codec", ["pcm_s16le", "pcm_s24le", "flac", ""])
def test_a_fixed_point_source_over_full_scale_keeps_its_notice(tmp_path, codec, names):
    parts = _parts(tmp_path, *names)
    runner = _Seen(codec=codec, recorded=measured(-20.0, 5.0, 2.0))
    assert mastering.notices(_run(parts, runner)) == [{
        "code": "source-clipped",
        "message": (
            "the recording peaks at +2.00 dBTP, above full scale: it clipped when it was "
            "recorded, and mastering cannot undo that"
        ),
    }]


@pytest.mark.parametrize(
    ("codec", "written", "width"), [("pcm_f32le", "pcm_f32le", 4), ("pcm_s24le", "pcm_s24le", 3)]
)
def test_a_float_sources_drift_intermediate_is_float_and_is_given_room(
    tmp_path, codec, written, width
):
    """60 s of 44.1k stereo: 5,292,000 samples, at the intermediate's own width."""
    (source,) = _parts(tmp_path, "REC001.wav")
    runner = _Seen(codec=codec)
    _run([source], runner)
    (drift,) = [c for c in runner.commands if c.label == "drift-correction"]
    assert drift.argv[drift.argv.index("-c:a") + 1] == written
    assert drift.argv[drift.argv.index("-rf64") + 1] == "auto"

    probe = mastering.SourceProbe(
        sample_rate=44100, sample_fmt="flt", size_bytes=1, channels=2, codec=codec
    )
    planned = mastering._planned_files(
        [mastering.whole_span(source, 60.0)], probe, target=tmp_path / "m.flac",
        scratch=tmp_path, joined=False, archives=[],
    )
    sizes = {item.what: item.size_bytes for item in planned}
    assert sizes["drift intermediate"] == 5_292_000 * width


# ── The shell ──


def test_keep_silence_is_frozen_only_when_given_and_survives_the_resume(tmp_path):
    assert master_cli.KEEP_SILENCE not in master_cli.frozen_payload("/r/REC001.wav", None, False)
    payload = master_cli.frozen_payload("/r/REC001.wav", None, False, keep_silence=True)
    assert payload[master_cli.KEEP_SILENCE] is True

    class Job:
        job_id = "job-1"

    Job.payload = payload
    assert "--keep-silence" in master_cli.master_argv(Job)
    from cratekit import cli
    args = cli.build_parser([_entry()]).parse_args(["master", "/r/REC001.wav", "--keep-silence"])
    assert args.keep_silence is True


def test_run_master_carries_keep_silence_to_the_engine(tmp_path, monkeypatch):
    first, second = _parts(tmp_path, "REC001.wav", "REC002.wav")
    runner = _Seen(silences={"REC002.wav": _silent((40.0, 60.0))})
    payload = master_cli.frozen_payload([str(first), str(second)], None, False, keep_silence=True)
    reported = master_cli.run_master(payload, runner=runner)
    assert reported["length"]["kept_seconds"] == 2 * PART_SECONDS
    assert "silence-scan" not in runner.labels


def test_the_room_refusal_reaches_the_shell_as_its_own_cause(tmp_path, monkeypatch):
    from cratekit.core.cause import CratekitError
    (source,) = _parts(tmp_path, "REC001.wav")
    tiny = mastering.Volume(device=1, free_bytes=0, filesystem="apfs")
    monkeypatch.setattr(mastering, "read_volume", lambda path: tiny)
    with pytest.raises(CratekitError) as excinfo:
        master_cli.run_master(master_cli.frozen_payload(str(source), None, False), runner=_Seen())
    assert excinfo.value.cause.reason == "destination-too-small"


def _queued_parts(configured, monkeypatch, runner, *flags: str) -> tuple[list[Path], dict]:
    """Two parts queued and driven through the verb, and the finishing drive's envelope."""
    root = configured.library.root
    parts = _parts(root, "REC001.wav", "REC002.wav", "RECTMP.wav")
    monkeypatch.setattr(mastering, "subprocess_runner", runner)
    names = [str(p) for p in parts]
    job_id = _queued(parts[0], *names[1:], *flags)
    code, envelope = _drive(["master", *names, *flags, "--job", job_id])
    assert code == int(ExitCode.OK), envelope
    return parts, envelope


def test_the_finished_job_says_what_was_cut_left_out_and_kept(configured, monkeypatch):
    runner = _Seen(
        silences={
            "REC001.wav": _silent((5.0, 40.0)),
            "REC002.wav": _silent((45.0, 60.0)),
            "RECTMP.wav": _silent((0.0, PART_SECONDS)),
        },
        recorded=measured(-20.0, 9.0, 1.5), written=measured(-14.0, 6.0, -9.0),
    )
    parts, envelope = _queued_parts(configured, monkeypatch, runner)

    told = {warning["code"]: warning["message"] for warning in envelope["warnings"]}
    assert "RECTMP.wav is dead air throughout" in told["part-left-out"]
    assert told["dead-air-cut"] == "REC002.wav: cut the dead air after 45.00 s"
    assert "REC001.wav holds 35.00 s of dead air from 5.00 s" in told["dead-air-kept"]
    assert told["master-length"] == (
        "the master is 105.00 s long, against 105.00 s of recording kept"
    )
    assert "source-clipped" in told and "loudness-range-dropped" in told
    (summary,) = envelope["data"]["progress"]["master"]
    assert summary["output"] == str(parts[0].parent / "REC001_set_mastered.flac")
    assert summary["length"] == {"kept_seconds": 105.0, "master_seconds": 105.0}


def test_keep_silence_reaches_the_engine_through_the_queue(configured, monkeypatch):
    runner = _Seen(silences={"REC002.wav": _silent((45.0, 60.0))})
    _, envelope = _queued_parts(configured, monkeypatch, runner, "--keep-silence")
    assert "silence-scan" not in runner.labels
    (summary,) = envelope["data"]["progress"]["master"]
    assert summary["length"]["kept_seconds"] == 3 * PART_SECONDS
    assert summary["silence"] == []


# ── A real recording ──


def test_a_real_recording_ending_in_dead_air_is_mastered_without_it(tmp_path):
    """Two seconds of tone then 31 of silence: the master is the tone alone."""
    require_ffmpeg()
    source = tmp_path / "REC001.wav"
    proc = subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=frequency=220:r=44100:d=2",
         "-af", "apad=pad_dur=31", "-c:a", "pcm_s16le", str(source)],
        capture_output=True, text=True,
    )
    assert proc.returncode == 0, proc.stderr[-400:]

    report = mastering.master(source, output_dir=tmp_path / "out")

    (span,) = report.spans
    assert span.outpoint == pytest.approx(2.0, abs=0.05) and span.inpoint is None
    assert report.master_seconds == pytest.approx(2.0, abs=0.1)
    assert report.kept_seconds == pytest.approx(span.outpoint)


def _floats(path: Path) -> array:
    """Every sample of a mono file, 1.0 being full scale."""
    done = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(path), "-f", "f32le", "-"], capture_output=True
    )
    assert done.returncode == 0, done.stderr[-400:]
    return array("f", done.stdout)


def _flat_tops(samples: array) -> int:
    """Samples ending a run of three equal ones within 2 percent of the peak."""
    near = 0.98 * max(map(abs, samples))
    return sum(
        1 for a, b, c in zip(samples, samples[1:], samples[2:], strict=False)
        if a == b == c and abs(a) > near
    )


def _float_tone(path: Path, level: str, seconds: int) -> Path:
    """``seconds`` of 220 Hz in 32 bit float, whole cycles, so two join unbroken."""
    done = subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
         f"aevalsrc='({level})*sin(2*PI*220*t)':s=44100:d={seconds}", "-c:a", "pcm_f32le", str(path)],
        capture_output=True, text=True,
    )
    assert done.returncode == 0, done.stderr[-400:]
    return path


def _keeps_rf64_room(wav: bytes) -> bool:
    """Whether ``wav`` holds the room ffmpeg reserves to become an RF64 file past 4 GiB.

    The room is a ``JUNK`` chunk the size of the ``ds64`` that takes its place.
    Up to ffmpeg 8.1 it comes before ``fmt ``, from 9.0 straight after it, so
    every chunk before the audio is read rather than one fixed place.
    """
    at = 12
    while (name := wav[at : at + 4]) not in (b"data", b""):
        size = int.from_bytes(wav[at + 4 : at + 8], "little")
        if name == b"JUNK" and size >= 28:
            return True
        at += 8 + size + size % 2
    return False


_FMT = ("fmt ", 16)
_ROOM = ("JUNK", 28)
_DATA = ("data", 8)


@pytest.mark.parametrize(
    ("chunks", "kept"),
    [
        pytest.param([_ROOM, _FMT, _DATA], True, id="ffmpeg-8.1-and-before"),
        pytest.param([_FMT, _ROOM, _DATA], True, id="ffmpeg-9.0-and-after"),
        pytest.param([("LIST", 5), _FMT, _ROOM, _DATA], True, id="past-an-odd-sized-chunk"),
        pytest.param([_FMT, _DATA], False, id="no-room"),
        pytest.param([_FMT, ("JUNK", 26), _DATA], False, id="too-small"),
        pytest.param([_FMT, _DATA, _ROOM], False, id="only-after-the-audio"),
    ],
)
def test_the_room_for_rf64_is_read_wherever_ffmpeg_reserves_it(chunks, kept):
    body = b"".join(
        name.encode() + size.to_bytes(4, "little") + bytes(size + size % 2) for name, size in chunks
    )
    wav = b"RIFF" + (4 + len(body)).to_bytes(4, "little") + b"WAVE" + body
    assert _keeps_rf64_room(wav) is kept


@pytest.mark.parametrize("names", [("REC001.wav",), ("REC001.wav", "REC002.wav")])
@pytest.mark.parametrize(
    ("opening", "rest", "seconds"),
    [("1.9953", "1.9953", 4), ("if(lt(t,0.1),1.9953,0.7)", "0.7", 20)],
)
def test_a_float_recordings_peaks_over_full_scale_reach_the_master_whole(
    tmp_path, names, opening, rest, seconds
):
    """U1252, the real encode: a tone at +6 dBFS throughout, and a thump as the recorder starts.

    The thump is the drift filter's worst case: its gain starts at 1, so the
    first half second leaves it above full scale, once the recording is long
    enough to fill the filter's window (16 s, measured).
    """
    require_ffmpeg()
    parts = [
        _float_tone(tmp_path / name, level, length)
        for name, level, length in zip(names, (opening, rest), (seconds, 4), strict=False)
    ]
    stages: dict[str, array] = {}

    def runner(command: mastering.Command) -> mastering.CommandResult:
        result = mastering.subprocess_runner(command)
        if command.label in ("join", "drift-correction"):
            stages[command.label] = _floats(Path(command.argv[-1]))
            assert _keeps_rf64_room(Path(command.argv[-1]).read_bytes())
        return result

    report = mastering.master_parts(parts, output_dir=tmp_path / "out", runner=runner)

    whole = array("f")
    for part in parts:
        whole.extend(_floats(part))
    assert max(whole) == pytest.approx(1.9953, abs=0.001) and _flat_tops(whole) == 0
    if len(parts) > 1:
        assert stages["join"] == whole
    assert _flat_tops(stages["drift-correction"]) == 0
    assert report.bit_depth == "24-bit"
    mastered = _floats(report.output)
    assert len(mastered) == len(whole) and _flat_tops(mastered) == 0
    (notice,) = [n for n in mastering.notices(report) if "full scale" in n["message"]]
    assert notice["code"] == "float-peaks-kept" and "+6.00 dBTP" in notice["message"]
    if opening == rest:
        gain = math.sumprod(whole, mastered) / math.sumprod(whole, whole)
        assert max(abs(m - gain * s) for m, s in zip(mastered, whole, strict=True)) < 0.005
