"""U1123: ``crate master split``, a mastered night cut into one faded, tagged file per set.

The engine is driven through a stand-in runner that answers the probe, writes each
encode's output and reads each file's length back off its own command, so every
decision is proved without encoding audio; one real encode of a short synthetic
master proves the fades are there and every other sample is the master's own.
"""

from __future__ import annotations

import io
import json
import re
import subprocess
import threading
import time
from pathlib import Path

import pytest

from cratekit import cli
from cratekit.cli import output
from cratekit.core.exit_codes import ExitCode
from cratekit.modules.tools import master_split as ms
from cratekit.modules.tools import mastering
from tests._containers import require_ffmpeg
from tests.test_master_cli import configured as configured  # noqa: PLC0414
from tests.test_master_cli import library as library  # noqa: PLC0414

EVENT = "Harbour Lights, Testport"
NIGHT_SECONDS = 10 * 3600

#: Seven sets and one CUT; Ada plays three of them.
CUES = (
    "start\tdj\n"
    "0:00:00\tAda\n"
    "1:10:00\tBram\n"
    "2:30:00\tAda\n"
    "3:45:30.5\tCleo\n"
    "5:00:00\tCUT\n"
    "5:20:00\tBram\n"
    "6:40:00\tAda\n"
    "8:00:00\tCleo\n"
)
DJS = ["Ada", "Bram", "Ada", "Cleo", "Bram", "Ada", "Cleo"]


class Stand:
    """A stand-in ffmpeg and ffprobe: probes the master, writes each encode, reads lengths back."""

    def __init__(
        self, *, seconds: float = NIGHT_SECONDS, fmt: str = "s16", fail=None, skew=0.0,
        silent=None,
    ):
        self.seconds, self.fmt, self.fail, self.skew = seconds, fmt, fail, skew
        #: Exits 0 and writes nothing for an output this names, as a broken encoder can.
        self.silent = silent
        self.rate = 44100
        self.seen: list[mastering.Command] = []
        self.lengths: dict[str, float] = {}
        self.lock = threading.Lock()
        self.flight = 0
        self.most = 0
        self.delay = 0.0

    def __call__(self, command: mastering.Command) -> mastering.CommandResult:
        with self.lock:
            self.seen.append(command)
        argv = list(command.argv)
        if command.label == "probe":
            return mastering.CommandResult(0, stdout=(
                f"sample_rate={self.rate}\nsample_fmt={self.fmt}\nchannels=2\ncodec_name=flac\n"
                f"duration={self.seconds}\n"
            ))
        if command.label == "split-length":
            return mastering.CommandResult(0, stdout=f"duration={self.lengths[argv[-1]]}\n")
        if command.label.startswith("split-"):
            with self.lock:
                self.flight += 1
                self.most = max(self.most, self.flight)
            time.sleep(self.delay)
            with self.lock:
                self.flight -= 1
            if self.fail is not None and self.fail(argv):
                return mastering.CommandResult(1, stderr="Error while opening encoder")
            samples = int(re.search(r"atrim=end_sample=(\d+)", " ".join(argv)).group(1))
            self.lengths[argv[-1]] = samples / self.rate + self.skew
            if self.silent is None or not self.silent(argv):
                Path(argv[-1]).write_bytes(b"x" * 100)
            return mastering.CommandResult(0)
        raise AssertionError(f"unexpected command {command}")

    def encodes(self) -> list[mastering.Command]:
        return [c for c in self.seen if c.label in ("split-flac", "split-mp3")]


def _master(tmp_path: Path) -> Path:
    tmp_path.mkdir(parents=True, exist_ok=True)
    path = tmp_path / "night_mastered.flac"
    path.write_bytes(b"a mastered night")
    return path


def _split(tmp_path: Path, stand: Stand, cues: str = CUES, **kwargs):
    naming = kwargs.pop("naming", ms.Naming(event=EVENT, release="016", year=2026))
    return ms.split(_master(tmp_path), cues, naming=naming, runner=stand, **kwargs)


def _refused(tmp_path: Path, stand: Stand, cues: str = CUES, **kwargs) -> mastering.MasteringRefused:
    with pytest.raises(mastering.MasteringRefused) as caught:
        _split(tmp_path, stand, cues, **kwargs)
    assert stand.encodes() == [], "an encode ran before the refusal"
    written = [p for p in tmp_path.rglob("*") if p.name != "night_mastered.flac"]
    assert written == [] or all(p.read_bytes() == b"kept" for p in written if p.is_file())
    return caught.value


# ── Names, numbering and play order ──


def test_the_night_gives_seven_lettered_files_per_format_in_play_order(tmp_path):
    stand = Stand()
    report = _split(tmp_path, stand, formats=ms.FORMATS)
    folder = tmp_path / "016 - Harbour Lights, Testport"
    assert report.output_dir == folder
    for fmt, suffix in (("FLAC", ".flac"), ("MP3 320", ".mp3")):
        names = sorted(p.name for p in (folder / fmt).iterdir())
        assert names == [
            f"016{letter} - {EVENT} · {dj}{suffix}" for letter, dj in zip("abcdefg", DJS)
        ]
    ada = [f.title for f in report.files if f.dj == "Ada" and f.format == "flac"]
    assert ada == [f"016{x} - {EVENT} · Ada" for x in "acf"]
    assert not list(folder.rglob(".*")), "a partial file outlived the run"


def test_without_a_release_each_set_is_numbered_and_ten_or_more_are_padded(tmp_path):
    report = _split(tmp_path, Stand(), naming=ms.Naming(event=EVENT, year=2026), formats=["mp3"])
    titles = [f.title for f in report.files]
    assert titles == [f"{EVENT} · Set {n} · {dj}" for n, dj in enumerate(DJS, start=1)]
    assert report.output_dir == tmp_path / EVENT
    assert not (tmp_path / EVENT / "FLAC").exists()
    naming = ms.Naming(event="E")
    assert ms.set_title(naming, 3, 12, "Ada") == "E · Set 03 · Ada"
    assert sorted(ms.set_title(naming, n, 12, "x") for n in range(1, 13)) == [
        ms.set_title(naming, n, 12, "x") for n in range(1, 13)
    ]


def test_each_set_runs_to_the_next_start_and_the_cut_is_written_nowhere():
    cues = ms.parse_cues(CUES)
    sets = ms.plan_sets(cues, NIGHT_SECONDS, 44100, fade=1.0, naming=ms.Naming(event=EVENT))
    assert [s.dj for s in sets] == DJS
    assert sets[3].start_sample == round((3 * 3600 + 45 * 60 + 30.5) * 44100)
    assert sets[3].end_sample == 5 * 3600 * 44100, "Cleo's set ends where the CUT starts"
    assert sets[4].start_sample == (5 * 3600 + 20 * 60) * 44100
    assert sets[-1].end_sample == NIGHT_SECONDS * 44100, "the last set runs to the end"
    assert {s.total for s in sets} == {7}


def test_the_album_defaults_to_the_release_and_event_and_takes_its_own_name():
    assert ms.Naming(event=EVENT, release="016").album_name == f"016 - {EVENT}"
    assert ms.Naming(event=EVENT).album_name == EVENT
    assert ms.Naming(event=EVENT, release="016", album="Own").album_name == "Own"


# ── The commands ──


def _option(argv, flag):
    return argv[argv.index(flag) + 1]


def test_each_format_is_encoded_as_the_brief_says_with_both_fades_and_fresh_tags(tmp_path):
    stand = Stand()
    _split(tmp_path, stand, fade=2.0, formats=ms.FORMATS)
    flac = [list(c.argv) for c in stand.encodes() if c.label == "split-flac"]
    mp3 = [list(c.argv) for c in stand.encodes() if c.label == "split-mp3"]
    assert len(flac) == len(mp3) == 7
    first = flac[1]  # Bram, from 1:10:00 to 2:30:00
    assert _option(first, "-ss") == f"{70 * 60:.9f}"
    length = 80 * 60 * 44100
    assert _option(first, "-af") == (
        f"atrim=end_sample={length},afade=t=in:ss=0:ns=88200,"
        f"afade=t=out:ss={length - 88200}:ns=88200,asetnsamples=n=4608:p=0"
    )
    assert _option(first, "-map_metadata") == "-1"
    assert _option(first, "-c:a") == "flac" and _option(first, "-compression_level") == "8"
    assert _option(first, "-sample_fmt") == "s16" and _option(first, "-ar") == "44100"
    tags = dict(first[i + 1].split("=", 1) for i, a in enumerate(first) if a == "-metadata")
    assert tags == {
        "title": f"016b - {EVENT} · Bram", "artist": "Bram", "album": f"016 - {EVENT}",
        "album_artist": EVENT, "track": "2/7", "date": "2026",
        "comment": f"{EVENT}, set 2 of 7, played by Bram",
    }
    lame = mp3[0]
    assert _option(lame, "-c:a") == "libmp3lame" and _option(lame, "-b:a") == "320k"
    assert _option(lame, "-compression_level") == "0"
    assert "-i" in lame and lame.count("-i") == 1, "no artwork was asked for"


def test_a_24_bit_master_is_split_at_24_bits():
    probe = mastering.SourceProbe(sample_rate=48000, sample_fmt="s32", size_bytes=1)
    args = ms.codec_args("flac", probe)
    assert args[args.index("-sample_fmt") + 1] == "s32"
    assert args[args.index("-bits_per_raw_sample") + 1] == "24"
    assert args[args.index("-frame_size") + 1] == "4608"


def test_artwork_is_cropped_square_and_embedded_in_both_formats(tmp_path):
    cover = tmp_path / "cover.png"
    cover.write_bytes(b"png")
    stand = Stand()
    _split(tmp_path, stand, artwork=cover, formats=["flac", "mp3"])
    for command in stand.encodes():
        argv = list(command.argv)
        assert argv[argv.index("-i", argv.index("-i") + 1) + 1] == str(cover)
        assert _option(argv, "-filter:v:0") == ms.COVER_CROP
        assert _option(argv, "-disposition:v:0") == "attached_pic"


def test_files_encode_six_at_a_time(tmp_path):
    stand = Stand()
    stand.delay = 0.05
    _split(tmp_path, stand, formats=ms.FORMATS)
    assert ms.PARALLEL == 6
    assert stand.most == 6


# ── Refusals, every one before any write ──


def test_a_start_past_the_end_of_the_master_is_refused(tmp_path):
    refusal = _refused(tmp_path, Stand(seconds=8 * 3600))
    assert refusal.refusal is mastering.Refusal.SPLIT_INVALID
    assert "past the end" in refusal.detail and "line 9" in refusal.detail


@pytest.mark.parametrize("second", ["0:00:00", "0:00:00.0", "-"])
def test_starts_out_of_order_are_refused(tmp_path, second):
    cues = "0:10:00\tAda\n" + ("0:05:00\tBram\n" if second == "-" else f"{second}\tBram\n")
    refusal = _refused(tmp_path, Stand(), cues)
    assert "out of order" in refusal.detail


def test_a_set_shorter_than_twice_the_fade_is_refused(tmp_path):
    cues = "0:00:00\tAda\n0:00:01.5\tBram\n"
    refusal = _refused(tmp_path, Stand(), cues, fade=1.0)
    assert "shorter than twice" in refusal.detail
    # Exactly twice the fade is a set.
    _split(tmp_path, Stand(), "0:00:00\tAda\n0:00:02\tBram\n", formats=["mp3"], fade=1.0)


@pytest.mark.parametrize("text", ["", "start\tdj\n", "# nothing yet\n\n"])
def test_an_empty_cue_file_is_refused(tmp_path, text):
    assert "no rows" in _refused(tmp_path, Stand(), text).detail


@pytest.mark.parametrize(
    "text,words",
    [
        ("0:00:00 Ada\n", "two tab separated"),
        ("0:00:00\tAda\textra\n", "two tab separated"),
        ("0:61:00\tAda\n", "not H:MM:SS"),
        ("1:00\tAda\n", "not H:MM:SS"),
        ("0:00:00\t\n", "names no DJ"),
        ("0:00:00\tCUT\n", "every row"),
    ],
)
def test_a_malformed_cue_file_is_refused(tmp_path, text, words):
    assert words in _refused(tmp_path, Stand(), text).detail


def test_an_existing_output_is_refused_and_replaced_only_under_overwrite(tmp_path):
    kept = tmp_path / "016 - Harbour Lights, Testport" / "MP3 320" / f"016d - {EVENT} · Cleo.mp3"
    kept.parent.mkdir(parents=True)
    kept.write_bytes(b"kept")
    refusal = _refused(tmp_path, Stand(), formats=ms.FORMATS)
    assert refusal.refusal is mastering.Refusal.OUTPUT_EXISTS
    assert kept.read_bytes() == b"kept"
    _split(tmp_path, Stand(), overwrite=True, formats=ms.FORMATS)
    assert kept.read_bytes() != b"kept"


@pytest.mark.parametrize(
    "naming",
    [
        ms.Naming(event="Night/Day"), ms.Naming(event="  "),
        ms.Naming(event=EVENT, release="01/6"), ms.Naming(event=EVENT, album="a\tb"),
    ],
)
def test_a_name_no_file_can_carry_is_refused(tmp_path, naming):
    assert _refused(tmp_path, Stand(), naming=naming).refusal is mastering.Refusal.SPLIT_INVALID


def test_a_dj_name_with_a_slash_is_refused(tmp_path):
    assert "slash" in _refused(tmp_path, Stand(), "0:00:00\tA/B\n").detail


def test_more_sets_than_letters_under_a_release_is_refused(tmp_path):
    cues = "".join(f"0:{n:02d}:00\tDJ{n}\n" for n in range(27))
    assert "letters at most 26" in _refused(tmp_path, Stand(), cues).detail


@pytest.mark.parametrize("fade", [0.0, -1.0, float("nan"), 31.0])
def test_a_fade_out_of_range_is_refused(tmp_path, fade):
    assert "--fade" in _refused(tmp_path, Stand(), fade=fade).detail


@pytest.mark.parametrize("formats", [["wav"], [], ["flac", "ogg"]])
def test_an_unknown_format_is_refused(tmp_path, formats):
    assert "--formats" in _refused(tmp_path, Stand(), formats=formats).detail


def test_missing_or_foreign_artwork_is_refused(tmp_path):
    assert _refused(tmp_path, Stand(), artwork=tmp_path / "none.jpg").refusal is (
        mastering.Refusal.SOURCE_MISSING
    )
    gif = tmp_path / "cover.gif"
    gif.write_bytes(b"kept")
    assert _refused(tmp_path, Stand(), artwork=gif).refusal is mastering.Refusal.SOURCE_UNSUPPORTED


def test_a_master_that_is_not_there_is_refused(tmp_path):
    with pytest.raises(mastering.MasteringRefused) as caught:
        ms.split(tmp_path / "gone.flac", CUES, naming=ms.Naming(event=EVENT), runner=Stand())
    assert caught.value.refusal is mastering.Refusal.SOURCE_MISSING


# ── A failed run keeps nothing ──


def test_a_failed_encode_keeps_no_file_and_leaves_an_overwritten_one_alone(tmp_path):
    kept = tmp_path / "016 - Harbour Lights, Testport" / "FLAC" / f"016a - {EVENT} · Ada.flac"
    kept.parent.mkdir(parents=True)
    kept.write_bytes(b"kept")
    stand = Stand(fail=lambda argv: "Cleo" in argv[-1] and argv[-1].endswith(".mp3"))
    with pytest.raises(mastering.MasteringRefused) as caught:
        _split(tmp_path, stand, overwrite=True, formats=ms.FORMATS)
    assert caught.value.refusal is mastering.Refusal.ENCODER_FAILED
    assert kept.read_bytes() == b"kept"
    left = sorted(p.name for p in (tmp_path / "016 - Harbour Lights, Testport").rglob("*.*"))
    assert left == [kept.name]


def test_a_file_whose_length_is_off_its_span_keeps_nothing(tmp_path):
    stand = Stand(skew=0.2)
    with pytest.raises(mastering.MasteringRefused) as caught:
        _split(tmp_path, stand, formats=ms.FORMATS)
    assert caught.value.refusal is mastering.Refusal.ENCODER_FAILED
    assert "read back" in caught.value.detail
    assert not [p for p in tmp_path.rglob("*") if p.is_file() and p.suffix in (".flac", ".mp3")
                and p.name != "night_mastered.flac"]


def test_an_mp3_may_run_one_frame_past_its_span_and_a_flac_may_not(tmp_path):
    assert ms.tolerance("mp3", 44100) == pytest.approx(0.1 + 1152 / 44100)
    assert ms.tolerance("flac", 44100) == pytest.approx(0.1)
    # 0.12 s fits the MP3 allowance and not the FLAC one.
    with pytest.raises(mastering.MasteringRefused):
        _split(tmp_path / "flac", Stand(skew=0.12), formats=["flac"])
    report = _split(tmp_path / "mp3", Stand(skew=0.12), formats=["mp3"])
    assert len(report.files) == 7


# ── What the report says ──


def test_the_report_names_every_file_its_size_and_each_formats_upload_size(tmp_path):
    report = _split(tmp_path, Stand(), formats=ms.FORMATS)
    rows = ms.checks(report)
    files = [r for r in rows if r["status"] == "ok"]
    assert len(files) == 14 and all("100 B" not in r["detail"] for r in files)
    uploads = {r["key"]: r["detail"] for r in rows if r["key"].startswith("upload-")}
    assert uploads["upload-flac"].startswith("7 files, 0.0 MB")
    assert report.format_bytes("flac") == 700
    summary = ms.summary(report)
    assert summary["formats"]["mp3"]["bytes"] == 700 and len(summary["files"]) == 14


def test_a_ten_hour_night_is_over_the_free_and_artist_allowance():
    line = ms.allowance_line(10 * 3600 - 20 * 60)
    assert "over the upload allowance of a free (2:00:00) or Artist (3:00:00) account" in line
    assert "fits a Artist Pro account" in line
    assert "over the upload allowance" not in ms.allowance_line(90 * 60)


def test_a_set_over_soundclouds_file_limits_is_a_line_to_act_on_not_a_refusal(tmp_path):
    cues = "0:00:00\tAda\n7:00:00\tBram\n"
    report = _split(tmp_path, Stand(seconds=8 * 3600), cues, formats=ms.FORMATS)
    codes = [w["code"] for w in ms.soundcloud_warnings(report)]
    assert codes == ["soundcloud-file-too-large"], "one per set, read once, not per format"
    long_cues = "0:00:00\tAda\n25:00:00\tBram\n"
    report = _split(tmp_path / "long", Stand(seconds=26 * 3600), long_cues, formats=["mp3"])
    assert [w["code"] for w in ms.soundcloud_warnings(report)] == [
        "soundcloud-file-too-large", "soundcloud-file-too-long"
    ]


def test_the_report_ends_with_the_soundcloud_steps(tmp_path):
    report = _split(tmp_path, Stand())
    steps = ms.upload_steps(report)
    # The order that works: the files, the cover, the text, and the date once it is published.
    for step, word in zip(steps, ("plan", "FLAC", "cover", "fields", "after publishing"), strict=False):
        assert word in step
    assert "release date" in steps[4]
    assert ms.checks(report)[-1]["key"] == f"soundcloud-step-{len(steps)}"


# ── One real encode ──


def _pcm(path: Path) -> bytes:
    return subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(path), "-f", "s32le", "-acodec", "pcm_s32le", "-"],
        capture_output=True, check=True,
    ).stdout


def _tags(path: Path) -> dict:
    found = json.loads(subprocess.run(
        ["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", str(path)],
        capture_output=True, text=True, check=True,
    ).stdout)
    return found


def test_a_real_split_fades_both_ends_and_keeps_every_other_sample_bit_identical(tmp_path):
    ffmpeg = require_ffmpeg()
    master = tmp_path / "night.flac"
    subprocess.run(
        [ffmpeg, "-v", "error", "-f", "lavfi", "-i",
         "anoisesrc=d=12:r=44100:a=0.3,aformat=channel_layouts=stereo",
         "-c:a", "flac", "-sample_fmt", "s16", str(master)],
        check=True,
    )
    cover = tmp_path / "cover.png"
    subprocess.run(
        [ffmpeg, "-v", "error", "-f", "lavfi", "-i", "color=c=red:s=320x200",
         "-frames:v", "1", str(cover)],
        check=True,
    )
    before = mastering.digest(master)
    cues = "0:00:00\tAda\n0:00:04.5\tCUT\n0:00:06.25\tBram\n"
    report = ms.split(
        master, cues, naming=ms.Naming(event=EVENT, release="016", year=2026), artwork=cover,
    )
    assert mastering.digest(master) == before, "the master was written"
    whole = _pcm(master)
    frame = 8  # two channels of four bytes
    second = 44100 * frame
    for file in report.files:
        found = _tags(file.path)
        tags = found["format"]["tags"]
        assert tags["title"] == file.title and tags["artist"] == file.dj
        assert tags["album"] == f"016 - {EVENT}" and tags["album_artist"] == EVENT
        assert tags["track"] == f"{file.number}/2" and tags["date"] == "2026"
        cover_stream = [s for s in found["streams"] if s["codec_type"] == "video"]
        assert [(s["width"], s["height"], s["disposition"]["attached_pic"])
                for s in cover_stream] == [(200, 200, 1)]
        assert abs(file.seconds - file.span_seconds) <= ms.tolerance(file.format, 44100)
        if file.format != "flac":
            continue
        start = 0 if file.number == 1 else round(6.25 * 44100)
        end = round(4.5 * 44100) if file.number == 1 else 12 * 44100
        want = whole[start * frame:end * frame]
        got = _pcm(file.path)
        assert len(got) == len(want), "the cut is not sample accurate"
        assert got[second:-second] == want[second:-second], "a sample outside the fades moved"
        assert got[:second] != want[:second] and got[-second:] != want[-second:], "a fade is missing"
        assert got[:frame] == bytes(frame), "the fade in does not start from silence"


# ── The shell ──


def _drive(argv: list[str]) -> tuple[int, dict]:
    out, err = io.StringIO(), io.StringIO()
    code = cli.run(["--output", "json", *argv], stdout=out, stderr=err)
    document = json.loads(out.getvalue())
    assert output.envelope_problems(document) == [], document
    return code, document


def test_the_shell_splits_and_reports_on_the_diagnostic_surface(configured, tmp_path, monkeypatch):
    stand = Stand()
    monkeypatch.setattr(mastering, "subprocess_runner", stand)
    master = _master(tmp_path)
    cue_file = tmp_path / "cues.tsv"
    cue_file.write_text(CUES)
    code, envelope = _drive([
        "master", "split", str(master), "--cues", str(cue_file), "--event", EVENT,
        "--release", "016", "--year", "2026", "--formats", "flac",
    ])
    assert code == int(ExitCode.OK), envelope
    assert (envelope["verb"], envelope["schema"]) == ("master", "diagnostic/1")
    assert envelope["data"]["summary"]["sets"] == 7
    assert list(envelope["data"]["summary"]["formats"]) == ["flac"]
    assert [w["code"] for w in envelope["warnings"]] == []
    assert (tmp_path / "016 - Harbour Lights, Testport" / "FLAC").is_dir()


def test_the_shell_refuses_a_split_without_its_cues_or_with_a_master_flag(configured, tmp_path):
    del configured
    master = _master(tmp_path)
    cue_file = tmp_path / "cues.tsv"
    cue_file.write_text(CUES)
    code, envelope = _drive(["master", "split", str(master), "--event", EVENT])
    assert code == int(ExitCode.PRECONDITION) and envelope["cause"]["reason"] == "split-invalid"
    code, envelope = _drive(["master", "split", str(master), "--cues", str(cue_file),
                             "--event", EVENT, "--lufs=-12"])
    assert envelope["cause"]["reason"] == "split-invalid" and "--lufs" in envelope["cause"]["message"]
    code, envelope = _drive(["master", "split", "--cues", str(cue_file), "--event", EVENT])
    assert envelope["cause"]["reason"] == "source-missing"
    code, envelope = _drive(["master", "split", str(master), "--cues", str(tmp_path / "no.tsv"),
                             "--event", EVENT])
    assert envelope["cause"]["reason"] == "source-missing"
    code, envelope = _drive(["master", str(master), "--event", EVENT])
    assert envelope["cause"]["reason"] == "split-invalid" and "--event" in envelope["cause"]["message"]
    assert not (tmp_path / EVENT).exists()


def test_the_shell_carries_an_engine_refusal_with_its_own_reason(configured, tmp_path, monkeypatch):
    del configured
    monkeypatch.setattr(mastering, "subprocess_runner", Stand(seconds=60))
    master = _master(tmp_path)
    cue_file = tmp_path / "cues.tsv"
    cue_file.write_text(CUES)
    code, envelope = _drive(["master", "split", str(master), "--cues", str(cue_file),
                             "--event", EVENT])
    assert code == int(ExitCode.PRECONDITION)
    assert envelope["cause"]["reason"] == "split-invalid"
    assert "past the end" in envelope["cause"]["message"]


# ── Round one's findings ──


def test_a_master_above_48k_writes_its_mp3_at_a_rate_lame_takes():
    for rate, mp3 in ((96000, 48000), (192000, 48000), (88200, 44100), (48000, 48000),
                      (44100, 44100)):
        probe = mastering.SourceProbe(sample_rate=rate, sample_fmt="s32", size_bytes=1)
        args = ms.codec_args("mp3", probe)
        assert args[args.index("-ar") + 1] == str(mp3), rate
        flac = ms.codec_args("flac", probe)
        assert flac[flac.index("-ar") + 1] == str(rate), "the FLAC keeps the master's rate"
    assert ms.tolerance("mp3", 96000) == pytest.approx(0.1 + 1152 / 48000)


def test_a_format_folder_holding_files_this_split_would_not_write_is_refused(tmp_path):
    _split(tmp_path, Stand(), formats=["flac"])
    renamed = ms.Naming(event=EVENT, release="017", album=f"016 - {EVENT}", year=2026)
    stand = Stand()
    with pytest.raises(mastering.MasteringRefused) as caught:
        _split(tmp_path, stand, naming=renamed, formats=["flac"], overwrite=True)
    assert caught.value.refusal is mastering.Refusal.SPLIT_INVALID
    assert f"016a - {EVENT} · Ada.flac" in caught.value.detail
    assert stand.encodes() == []
    folder = tmp_path / "016 - Harbour Lights, Testport" / "FLAC"
    assert len(list(folder.iterdir())) == 7, "nothing was added beside the first split"
    # Its own files again, under overwrite, are not strays.
    _split(tmp_path, Stand(), formats=["flac"], overwrite=True)


def test_a_failed_run_removes_the_folders_it_made(tmp_path):
    stand = Stand(fail=lambda argv: argv[-1].endswith(".mp3"))
    with pytest.raises(mastering.MasteringRefused):
        _split(tmp_path, stand, formats=ms.FORMATS)
    assert not (tmp_path / "016 - Harbour Lights, Testport").exists()


def test_an_encode_that_exits_zero_and_writes_nothing_keeps_no_file(tmp_path):
    stand = Stand(silent=lambda argv: "Bram" in argv[-1])
    with pytest.raises(mastering.MasteringRefused) as caught:
        _split(tmp_path, stand)
    assert caught.value.refusal is mastering.Refusal.ENCODER_FAILED
    assert "produced no output" in caught.value.detail


def test_the_master_itself_is_never_an_output_even_under_overwrite(tmp_path):
    out = tmp_path / "out"
    held = out / "FLAC" / f"016a - {EVENT} · Ada.flac"
    held.parent.mkdir(parents=True)
    held.write_bytes(b"kept")
    stand = Stand()
    with pytest.raises(mastering.MasteringRefused) as caught:
        ms.split(held, CUES, naming=ms.Naming(event=EVENT, release="016"), runner=stand,
                 output_dir=out, overwrite=True)
    assert "the master itself" in caught.value.detail
    assert stand.encodes() == [] and held.read_bytes() == b"kept"


def test_a_cut_and_a_set_at_one_start_are_out_of_order(tmp_path):
    assert "out of order" in _refused(tmp_path, Stand(), "0:00:00\tCUT\n0:00:00\tAda\n").detail


def test_a_name_opening_with_a_dot_is_refused(tmp_path):
    refusal = _refused(tmp_path, Stand(), naming=ms.Naming(event=".."))
    assert "opens with a dot" in refusal.detail


@pytest.mark.parametrize("flag", [["--job", "j1"], ["--keep-silence"], ["--lufs=-12"]])
def test_a_plain_master_flag_on_a_split_is_refused(configured, tmp_path, flag):
    del configured
    cue_file = tmp_path / "cues.tsv"
    cue_file.write_text(CUES)
    code, envelope = _drive(["master", "split", str(_master(tmp_path)), "--cues", str(cue_file),
                             "--event", EVENT, *flag])
    assert envelope["cause"]["reason"] == "split-invalid", envelope
    assert flag[0].split("=")[0] in envelope["cause"]["message"]


def test_a_split_flag_typed_as_zero_on_a_plain_master_is_refused(configured, tmp_path):
    del configured
    code, envelope = _drive(["master", str(_master(tmp_path)), "--fade", "0"])
    assert envelope["cause"]["reason"] == "split-invalid"
    assert "--fade" in envelope["cause"]["message"]


# ── Round two's findings ──


def test_a_dj_name_opening_with_a_dot_is_written(tmp_path):
    report = _split(tmp_path, Stand(), "0:00:00\tAda\n0:01:07\t...And Friends\n", formats=["mp3"])
    assert report.files[1].title == f"016b - {EVENT} · ...And Friends"


def test_a_failed_run_removes_every_parent_folder_it_made(tmp_path):
    stand = Stand(fail=lambda argv: argv[-1].endswith(".mp3"))
    with pytest.raises(mastering.MasteringRefused):
        _split(tmp_path, stand, formats=ms.FORMATS, output_dir=tmp_path / "a" / "b" / "album")
    assert not (tmp_path / "a").exists()


def test_a_hidden_file_in_a_format_folder_is_no_stray(tmp_path):
    _split(tmp_path, Stand(), formats=["mp3"])
    folder = tmp_path / "016 - Harbour Lights, Testport" / "MP3 320"
    (folder / ".DS_Store").write_bytes(b"finder")
    _split(tmp_path, Stand(), formats=["mp3"], overwrite=True)
    assert (folder / ".DS_Store").read_bytes() == b"finder"


def test_an_mp3_of_a_96k_master_is_sized_at_the_rate_it_is_written(tmp_path):
    stand = Stand(fmt="s32", seconds=4 * 3600)
    stand.rate = 96000
    report = _split(tmp_path, stand, "0:00:00\tAda\n", formats=["flac", "mp3"])
    flac, mp3 = report.files
    assert mp3.uncompressed_bytes * 2 == flac.uncompressed_bytes
