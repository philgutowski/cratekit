"""U1122: ``crate master`` cuts dead air at the joins, checks the destination's room
before any work, and reads the master's length back.

The stand-in encoder from ``tests/test_master_cli.py`` answers every stage and
keeps each file's length, so the engine's decisions are driven without audio;
one test at the end masters a real recording ending in dead air.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from cratekit.master import cli as master_cli
from cratekit.modules.tools import mastering
from tests._containers import require_ffmpeg
from tests.test_master_cli import PART_SECONDS, _encoder, _entry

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


def test_a_part_with_no_length_refuses_before_anything_is_written(tmp_path):
    (source,) = _parts(tmp_path, "REC001.wav")

    def runner(command):
        if command.label == "probe":
            return mastering.CommandResult(0, stdout="sample_rate=44100\nsample_fmt=s16\n")
        raise AssertionError(command.label)

    with pytest.raises(mastering.MasteringRefused) as excinfo:
        _run([source], runner)
    assert excinfo.value.refusal is mastering.Refusal.ENCODER_FAILED
    assert "no usable length" in excinfo.value.detail
    assert not (tmp_path / mastering.ARCHIVE_DIRNAME).exists()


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
    mounts = [("/", "ext4"), ("/media/stick", "vfat"), ("/media/stick two", "exfat")]
    assert mastering._deepest(mounts, Path("/media/stick/PIONEER/REC001.wav")) == "vfat"
    assert mastering._deepest(mounts, Path("/media/stick two/x")) == "exfat"
    assert mastering._deepest(mounts, Path("/media/sticky")) == "ext4"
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
    ("master_seconds", "cut", "refused"),
    [(PART_SECONDS - 0.09, False, False), (PART_SECONDS + 0.11, False, True),
     (PART_SECONDS - 0.11, False, True), (40.3, True, False), (40.4, True, True)],
)
def test_the_length_tolerance(tmp_path, master_seconds, cut, refused):
    (source,) = _parts(tmp_path, "REC001.wav")
    silences = {"REC001.wav": _silent((40.0, 60.0))} if cut else {}
    runner = _Seen(master_seconds=master_seconds, silences=silences)
    if refused:
        with pytest.raises(mastering.MasteringRefused):
            _run([source], runner)
    else:
        assert _run([source], runner).master_seconds == master_seconds


# ── What a person should hear ──


def _loudnorm(input_tp: str, input_lra: str, output_lra: str) -> str:
    import json
    return json.dumps({
        "input_i": "-20.0", "input_lra": input_lra, "input_tp": input_tp,
        "input_thresh": "-30.0", "target_offset": "0.5", "output_i": "-14.0",
        "output_lra": output_lra, "output_tp": "-1.0",
    })


def test_a_clipped_source_and_a_loudness_range_drop_each_print_their_line(tmp_path):
    (source,) = _parts(tmp_path, "REC001.wav")
    report = _run([source], _Seen(loudnorm=_loudnorm("2.0", "9.0", "6.5")))

    found = {notice["code"]: notice["message"] for notice in mastering.notices(report)}
    assert "+2.00 dBTP" in found["source-clipped"] and "cannot undo" in found["source-clipped"]
    assert "2.50 LU" in found["loudness-range-dropped"]
    assert "drift window" in found["loudness-range-dropped"]
    assert mastering.as_payload(report)["notices"] == mastering.notices(report)


def test_full_scale_and_a_two_lu_drop_print_nothing(tmp_path):
    (source,) = _parts(tmp_path, "REC001.wav")
    report = _run([source], _Seen(loudnorm=_loudnorm("0.0", "9.0", "7.0")))
    assert mastering.notices(report) == []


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
