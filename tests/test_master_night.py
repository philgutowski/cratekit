"""U1254: a night recorded on one card, mastered and split with no step worked out by hand.

The archive as a verified clone that falls back to a copy, the day the master
carries and the year a split takes from it, and the dead air at a master's end
that short sounds broke into runs, suggested as a cut and never cut.
"""

from __future__ import annotations

import errno
import os
import shutil
import subprocess
import sys
from datetime import date, datetime
from pathlib import Path

import pytest

from cratekit.master import cli as master_cli
from cratekit.modules.tools import master_split, mastering
from tests._containers import require_ffmpeg
from tests.test_master_cli import PART_SECONDS
from tests.test_master_silence import _parts, _Seen, _silent, _volumes
from tests.test_master_split import EVENT, Stand, _split

NEW_YEARS_DAY = date(2027, 1, 1)


@pytest.fixture(autouse=True)
def _new_years_day(monkeypatch):
    monkeypatch.setattr(mastering, "_today", lambda: NEW_YEARS_DAY)


# ── The archive, cloned or copied ──


def _source(tmp_path: Path) -> tuple[Path, Path]:
    (source,) = _parts(tmp_path, "REC001.wav")
    return source, tmp_path / mastering.ARCHIVE_DIRNAME


def _no_copy(*args, **kwargs):
    raise AssertionError("a clone was made and then a copy as well")


def test_a_true_clone_is_the_archive_and_no_copy_is_made(tmp_path, monkeypatch):
    source, archive = _source(tmp_path)
    monkeypatch.setattr(mastering, "clone_file", lambda a, b: b.write_bytes(a.read_bytes()))
    monkeypatch.setattr(shutil, "copy2", _no_copy)
    assert mastering.archive_source(source, archive).read_bytes() == source.read_bytes()


def _half_then_refused(source: Path, destination: Path) -> None:
    destination.write_bytes(source.read_bytes()[:4])
    raise OSError(errno.EIO, "stopped half way")


def _refused(source: Path, destination: Path) -> None:
    raise OSError(errno.EXDEV, "another device")


def _wrong(source: Path, destination: Path) -> None:
    destination.write_bytes(b"not the recording")


@pytest.mark.parametrize("clone", [_refused, _half_then_refused, _wrong])
def test_a_refused_or_wrong_clone_falls_back_to_a_verified_copy(tmp_path, monkeypatch, clone):
    source, archive = _source(tmp_path)
    before: list[list[str]] = []
    monkeypatch.setattr(mastering, "clone_file", clone)
    made = mastering.archive_source(
        source, archive, before_copy=lambda: before.append(os.listdir(archive))
    )
    assert before == [[]], "what the clone left was still there when the copy began"
    assert made.read_bytes() == source.read_bytes()
    assert os.listdir(archive) == [source.name]


def test_an_entry_that_appears_during_the_clone_is_never_replaced(tmp_path, monkeypatch):
    source, archive = _source(tmp_path)

    def clone(_source, destination):
        destination.write_bytes(b"another night")
        raise OSError(errno.EEXIST, "there already")

    monkeypatch.setattr(mastering, "clone_file", clone)
    with pytest.raises(mastering.MasteringRefused) as caught:
        mastering.archive_source(source, archive)
    assert caught.value.refusal is mastering.Refusal.ARCHIVE_HOLDS_A_DIFFERENT_RECORDING
    assert (archive / source.name).read_bytes() == b"another night"


def test_a_copy_that_stops_half_way_leaves_nothing_under_the_archives_name(tmp_path, monkeypatch):
    source, archive = _source(tmp_path)
    monkeypatch.setattr(mastering, "clone_file", _refused)
    monkeypatch.setattr(shutil, "copy2", _half_then_refused)
    with pytest.raises(OSError, match="half way"):
        mastering.archive_source(source, archive)
    assert os.listdir(archive) == []
    assert source.read_bytes() == b"audio of REC001.wav"


def test_a_clone_is_free_only_where_the_call_exists_and_both_ends_are_one_apfs_device(monkeypatch):
    here, there = Path("/night/REC001.wav"), Path("/night/_originals")

    def possible(source: mastering.Volume, archive: mastering.Volume) -> bool:
        return mastering.can_clone(here, there, {here: source, there: archive}.__getitem__)

    apfs = mastering.Volume(1, 0, "apfs")
    monkeypatch.setattr(mastering, "_clonefile", lambda: None)
    assert possible(apfs, apfs) is False
    monkeypatch.setattr(mastering, "_clonefile", lambda: lambda *args: 0)
    assert possible(apfs, apfs) is True
    assert possible(apfs, mastering.Volume(2, 0, "apfs")) is False
    for unproven in ("exfat", "hfs", "smbfs", ""):
        assert possible(mastering.Volume(1, 0, unproven), mastering.Volume(1, 0, unproven)) is False


def _tight(tmp_path: Path, monkeypatch) -> tuple[Path, mastering.VolumeReader]:
    """A recording far larger than the room left, beside a run that otherwise fits."""
    source = tmp_path / "REC001.wav"
    source.write_bytes(b"x" * 50_000_000)
    volumes, _ = _volumes(default=mastering.Volume(1, 40_000_000, "apfs"))
    monkeypatch.setattr(mastering, "_clonefile", lambda: lambda *args: 0)
    return source, volumes


def test_a_known_clone_takes_no_room_and_a_copy_does(tmp_path, monkeypatch):
    source, volumes = _tight(tmp_path, monkeypatch)
    monkeypatch.setattr(mastering, "clone_file", lambda a, b: b.write_bytes(a.read_bytes()))
    assert mastering.master(source, runner=_Seen(), volumes=volumes).archived_to.is_file()

    shutil.rmtree(tmp_path / mastering.ARCHIVE_DIRNAME)
    monkeypatch.setattr(mastering, "_clonefile", lambda: None)
    with pytest.raises(mastering.MasteringRefused) as caught:
        mastering.master(source, runner=_Seen(), volumes=volumes, overwrite=True)
    assert mastering.ARCHIVE_COPY in caught.value.detail
    assert mastering.NOTHING_DONE in caught.value.detail
    assert not (tmp_path / mastering.ARCHIVE_DIRNAME).exists()


def test_a_clone_counted_free_and_then_refused_reads_the_room_before_copying(tmp_path, monkeypatch):
    source, volumes = _tight(tmp_path, monkeypatch)
    monkeypatch.setattr(mastering, "clone_file", _refused)
    monkeypatch.setattr(shutil, "copy2", _no_copy)
    with pytest.raises(mastering.MasteringRefused) as caught:
        mastering.master(source, runner=_Seen(), volumes=volumes)
    assert caught.value.refusal is mastering.Refusal.DESTINATION_TOO_SMALL
    assert "the parts are unchanged" in caught.value.detail
    assert mastering.NOTHING_DONE not in caught.value.detail
    assert os.listdir(tmp_path / mastering.ARCHIVE_DIRNAME) == []
    assert not mastering.output_path(source).exists()


def test_the_real_archive_is_a_clone_on_a_mac_and_a_copy_without_one(tmp_path, monkeypatch):
    """The real call where macOS has it on APFS; the real fallback everywhere else."""
    source, archive = _source(tmp_path)
    os.utime(source, (1_700_000_000, 1_700_000_000))
    free = mastering.can_clone(source, archive, mastering.read_volume)
    assert free is (sys.platform == "darwin" and mastering.filesystem_type(tmp_path) == "apfs")
    if free:
        monkeypatch.setattr(shutil, "copy2", _no_copy)
    else:
        with pytest.raises(OSError):
            mastering.clone_file(source, tmp_path / "clone.wav")
        assert not (tmp_path / "clone.wav").exists()
    made = mastering.archive_source(source, archive)
    assert made.stat().st_ino != source.stat().st_ino
    assert made.stat().st_mtime == source.stat().st_mtime
    source.write_bytes(b"changed after the archive was taken")
    assert made.read_bytes() == b"audio of REC001.wav"


def test_a_whole_copy_whose_last_step_fails_is_kept_for_the_next_run(tmp_path, monkeypatch):
    source, archive = _source(tmp_path)

    def whole_then_refused(source: Path, destination: Path) -> None:
        destination.write_bytes(source.read_bytes())
        raise PermissionError("the file times could not be set")

    monkeypatch.setattr(mastering, "clone_file", _refused)
    monkeypatch.setattr(shutil, "copy2", whole_then_refused)
    with pytest.raises(PermissionError):
        mastering.archive_source(source, archive)
    assert mastering.archive_source(source, archive).read_bytes() == source.read_bytes()


# ── The day it was recorded ──


@pytest.mark.parametrize("key", ["TAG:DATE", "TAG:date"])
def test_the_date_tag_is_read_in_either_case(tmp_path, key):
    source, _ = _source(tmp_path)
    answer = mastering.CommandResult(0, stdout=f"sample_rate=44100\n{key}=2026-12-31\n")
    probe = mastering.probe_source(source, runner=lambda command: answer, ffprobe="ffprobe")
    assert probe.date_tag == "2026-12-31"


@pytest.mark.parametrize(
    ("text", "day"),
    [
        ("2026-12-31", "2026-12-31"), ("2026:12:31", "2026-12-31"), ("2026-12-31T23:10:00", "2026-12-31"),
        ("2026", "2026"), ("2026-00-00", "2026"), ("2027-01-02", "2027-01-02"),
        ("2027-01-03", None), ("2028", None), ("1980-01-01", None), ("0000", None),
        ("20261231", "2026-12-31"), ("202612", None), ("unknown", None), ("", None),
    ],
)
def test_a_date_tag_is_read_as_a_day_a_year_or_nothing(text, day):
    assert mastering.tagged_day(text) == day


def _probe(tag: str = "") -> mastering.SourceProbe:
    return mastering.SourceProbe(sample_rate=44100, sample_fmt="s16", size_bytes=1, date_tag=tag)


def test_the_day_is_the_metadatas_then_the_file_times_then_unknown(tmp_path):
    source, _ = _source(tmp_path)
    # The part ended half an hour into the new year and ran for two hours.
    ended = datetime(2027, 1, 1, 0, 30).timestamp()
    os.utime(source, (ended, ended))
    assert mastering.recorded_on(source, _probe("2025-06-01"), 7200) == mastering.Recorded(
        "2025-06-01", "metadata"
    )
    assert mastering.recorded_on(source, _probe("1980-01-01"), 7200) == mastering.Recorded(
        "2026-12-31", "file-time"
    )
    assert mastering.recorded_on(source, _probe(), 60).day == "2027-01-01"
    never_set = datetime(1980, 1, 1).timestamp()
    os.utime(source, (never_set, never_set))
    assert mastering.recorded_on(source, _probe(), 60) is None
    assert mastering.recorded_on(tmp_path / "gone.wav", _probe(), 60) is None


def test_the_split_takes_the_masters_year_over_this_one_and_says_where_it_came_from(tmp_path):
    def year(asked: int | None, tag: str) -> tuple[int, str]:
        return master_split.choose_year(asked, _probe(tag))

    assert year(None, "2026-12-31") == (2026, "from the date the master carries, 2026-12-31")
    assert year(2019, "2026-12-31") == (2019, "given with --year")
    this_year, told = year(None, "")
    assert this_year == 2027 and "this year" in told and "--year" in told


def _real(path: Path, *arguments: str) -> Path:
    proc = subprocess.run(
        ["ffmpeg", "-v", "error", "-y", *arguments, str(path)], capture_output=True, text=True
    )
    assert proc.returncode == 0, proc.stderr[-400:]
    return path


def test_a_real_night_recorded_on_new_years_eve_is_split_with_that_year(tmp_path):
    """A broadcast WAV's own date, through the master's tag, to the split's files."""
    require_ffmpeg()
    source = _real(
        tmp_path / "REC001.wav", "-f", "lavfi", "-i", "sine=frequency=220:r=44100:d=4",
        "-write_bext", "1", "-metadata", "origination_date=2026-12-31",
    )
    report = mastering.master(source)
    assert report.recorded == mastering.Recorded("2026-12-31", "metadata")
    split = master_split.split(
        report.output, "0:00:00\tAda\n", naming=master_split.Naming(event=EVENT)
    )
    assert (split.year, split.formats) == (2026, ("flac",))
    (row,) = [row for row in master_split.checks(split) if row["key"] == "year"]
    assert row["detail"] == "2026, from the date the master carries, 2026-12-31"
    told = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format_tags=date", str(split.files[0].path)],
        capture_output=True, text=True,
    ).stdout
    assert "=2026\n" in told


def test_a_date_the_recorder_got_wrong_is_taken_out_of_the_master(tmp_path):
    require_ffmpeg()
    source = _real(
        tmp_path / "REC001.flac", "-f", "lavfi", "-i", "sine=frequency=220:r=44100:d=2",
        "-metadata", "date=1980-01-01",
    )
    os.utime(source, (0, 0))
    report = mastering.master(source)
    assert report.recorded is None
    assert mastering.probe_source(
        report.output, runner=mastering.subprocess_runner, ffprobe="ffprobe"
    ).date_tag == ""


def test_a_split_writes_flac_alone_unless_both_are_named(tmp_path):
    alone = _split(tmp_path / "one", Stand())
    assert alone.formats == ("flac",) and not (alone.output_dir / "MP3 320").exists()
    both = _split(tmp_path / "two", Stand(), formats=["flac", "mp3"])
    assert both.formats == ("flac", "mp3") and len(both.files) == 2 * len(alone.files)


# ── Dead air at the end ──


def _span(name: str = "REC001.wav", duration: float = 1000.0, **kwargs) -> mastering.PartSpan:
    return mastering.PartSpan(path=Path(name), duration=duration, **kwargs)


def _tail(runs, *spans, **more) -> mastering.Tail | None:
    spans = spans or (_span(),)
    by_name = {"REC001.wav": runs, **more}
    return mastering.find_tail(
        spans, lambda span: [mastering.Silence(*run) for run in by_name.get(span.path.name, ())]
    )


def test_a_tail_broken_by_two_short_bumps_is_measured_from_the_musics_end():
    tail = _tail([(300.0, 340.0), (757.2, 850.0), (850.4, 900.0), (900.9, 1000.0)])
    assert tail == mastering.Tail(757.2, 1000.0)
    assert tail.cue == 758, "rounded up, so no music is cut"
    # A click as the recorder is stopped is a short sound too.
    assert _tail([(757.2, 850.0), (850.4, 999.7)]) == mastering.Tail(757.2, 1000.0)


@pytest.mark.parametrize(
    "runs",
    [
        [],
        # A quiet closing passage: notes of two seconds, quiet between them.
        [(900.0, 920.0), (922.0, 940.0), (942.0, 960.0), (962.0, 980.0), (982.0, 1000.0)],
        # Music to the very end after a long quiet passage.
        [(900.0, 960.0)],
        # A short pause before the recorder stopped.
        [(980.0, 1000.0)],
    ],
)
def test_a_real_closing_passage_is_not_reported(runs):
    assert _tail(runs) is None


def test_a_sound_of_a_second_or_more_ends_the_dead_air():
    assert _tail([(800.0, 900.0), (900.99, 1000.0)]) == mastering.Tail(800.0, 1000.0)
    assert _tail([(800.0, 900.0), (901.0, 1000.0)]) == mastering.Tail(901.0, 1000.0)


def test_the_tail_is_on_the_masters_clock_and_follows_back_through_the_parts():
    first = _span("REC001.wav", 1000.0, inpoint=100.0)
    last = _span("REC002.wav", 200.0, outpoint=150.0)
    bumps = [(0.0, 60.0), (60.5, 149.5), (150.0, 200.0)]
    # The master holds 900 s of the first part and 150 s of the last.
    assert _tail([(950.0, 999.5)], first, last, **{"REC002.wav": bumps}) == (
        mastering.Tail(850.0, 1050.0)
    )
    assert _tail([], first, last, **{"REC002.wav": bumps}) == mastering.Tail(900.0, 1050.0)
    silent = _span("RECTMP.wav", 60.0, left_out=True)
    assert _tail([(950.0, 999.5)], first, silent) == mastering.Tail(850.0, 900.0)


def test_dead_air_already_cut_counts_towards_a_tail_but_is_not_in_it():
    runs = [(930.0, 950.0), (950.5, 1000.0)]
    assert _tail(runs, _span(outpoint=950.5)) == mastering.Tail(930.0, 950.5)
    assert _tail([(950.0, 1000.0)], _span(outpoint=950.0)) is None


def test_the_suggested_cut_is_told_with_the_day_and_nothing_is_cut(tmp_path):
    (source,) = _parts(tmp_path, "REC001.wav")
    eve = datetime(2026, 12, 31, 23, 0).timestamp()
    os.utime(source, (eve, eve))
    broken = _silent((10.2, 30.0), (30.5, 59.5))

    class Runner(_Seen):
        def __call__(self, command):
            if command.label == "silence-scan":
                return mastering.CommandResult(0)
            return super().__call__(command)

    runner = Runner(silences={"REC001.wav": broken})
    report = mastering.master(source, runner=runner, volumes=_volumes()[0])
    assert runner.labels.count("tail-scan") == 1
    assert report.kept_seconds == report.master_seconds == PART_SECONDS
    payload = mastering.as_payload(report)
    assert payload["tail"] == {"start": 10.2, "cut_at": 11, "seconds": 49.8}
    told = {row["code"]: row["message"] for row in master_cli.report_warnings(payload)}
    assert "starting at 0:00:11 and named CUT" in told["dead-air-at-end"]
    assert "2026-12-31" in told["recording-date"] and "file time" in told["recording-date"]
    (encode,) = [c for c in runner.commands if c.label == "normalize-and-encode"]
    assert "-metadata date=2026-12-31" in " ".join(encode.argv)


def test_keep_silence_measures_no_tail_and_an_older_report_says_no_date(tmp_path):
    (source,) = _parts(tmp_path, "REC001.wav")
    runner = _Seen(silences={"REC001.wav": _silent((10.0, 59.5))})
    report = mastering.master(source, runner=runner, volumes=_volumes()[0], keep_silence=True)
    assert report.tail is None and "tail-scan" not in runner.labels
    assert master_cli.report_warnings({"output": "x"}) == []


def test_a_real_tail_with_two_short_bumps_is_suggested_and_kept(tmp_path):
    require_ffmpeg()
    sound = "lt(t,3)+between(t,20,20.4)+between(t,33,33.3)"
    source = _real(
        tmp_path / "REC001.wav", "-f", "lavfi", "-i",
        f"aevalsrc='if({sound},0.5*sin(440*2*PI*t),0)':s=44100:d=45", "-c:a", "pcm_s16le",
    )
    report = mastering.master(source)
    assert report.tail is not None
    assert report.tail.start == pytest.approx(3.0, abs=0.05)
    assert report.master_seconds == pytest.approx(45.0, abs=0.1)
