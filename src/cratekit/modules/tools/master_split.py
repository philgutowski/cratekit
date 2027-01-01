"""Splitting a mastered night into one faded, tagged file per set (U1123).

A night several DJs played is recorded and mastered as one file; a cue sheet
says who played when. This cuts it into one file per set, in FLAC and, when asked, in
MP3 as well, each named and tagged so that uploading a folder to SoundCloud makes an album in
play order with the right titles.

The master is read and never written: every file is new, encoded to a hidden
partial name in its own folder, its length read back, and only once every file
of the run is whole are they all put in place by a rename. Every refusal
decidable by reading (the cue sheet, the names, the fade, an existing output)
comes before the first write. Each cut is sample accurate and fades both ends;
the fade filter passes every other sample through untouched, so outside the
fades a set is bit identical to the master.

Every subprocess goes through the injected runner of :mod:`mastering`, so each
decision is testable without encoding audio.
"""

from __future__ import annotations

import math
import os
import re
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from pathlib import Path

from cratekit.core import config
from cratekit.modules.tools import mastering
from cratekit.modules.tools.mastering import (
    Command,
    MasteringRefused,
    Refusal,
    Runner,
    SourceProbe,
)

#: The cue sheet's name for a span that is in no set: dropped from every output.
CUT = "CUT"
#: Seconds of fade at each end of every set.
DEFAULT_FADE = 1.0
#: The longest fade taken, seconds: a longer one is a mistyped value, not a fade.
MAX_FADE = 30.0
#: The formats, in the order they are written and reported.
FORMATS: tuple[str, ...] = ("flac", "mp3")
#: What a split writes when none is named: SoundCloud takes lossless uploads, and
#: the MP3s are most of a split's time (U1254).
DEFAULT_FORMATS: tuple[str, ...] = ("flac",)
#: Each format's folder under the output directory.
FOLDERS = {"flac": "FLAC", "mp3": "MP3 320"}
SUFFIXES = {"flac": ".flac", "mp3": ".mp3"}
#: Encodes run at once. Each is one ffmpeg reading its own span of the master.
PARALLEL = 6
#: One MP3 frame, in samples: the padding an MP3's length may carry past its span.
MP3_FRAME_SAMPLES = 1152
#: A file's length read back may differ from its span by this much, seconds.
LENGTH_TOLERANCE = mastering.LENGTH_TOLERANCE
#: The most sets ``--release`` can letter, one letter each.
MAX_LETTERED = 26

#: SoundCloud's limits per file, from its help centre in December 2026: 4 GB
#: of uncompressed audio and 24 hours. Printed as a line to act on, never a refusal.
SOUNDCLOUD_FILE_BYTES = 4_000_000_000
SOUNDCLOUD_FILE_SECONDS = 24 * 3600
#: The account's total upload allowance by plan, seconds; None is unlimited.
SOUNDCLOUD_ALLOWANCE: tuple[tuple[str, int | None], ...] = (
    ("free", 2 * 3600), ("Artist", 3 * 3600), ("Artist Pro", None),
)
#: About what a night uploads at, bytes a second, read on the first upload.
UPLOAD_BYTES_PER_SECOND = 1_000_000

_TIMESTAMP = re.compile(r"(\d+):([0-5]\d):([0-5]\d(?:\.\d+)?)")
#: What a name may not hold, since a title is also a file name.
_FORBIDDEN = re.compile(r"[/\x00-\x1f\x7f]")


@dataclass(frozen=True, slots=True)
class Cue:
    """One row of the cue sheet: when a span starts, who played it, and its line."""

    start: float
    dj: str
    line: int

    @property
    def cut(self) -> bool:
        return self.dj == CUT


@dataclass(frozen=True, slots=True)
class SetSpan:
    """One set to write: its place in play order, its samples and its title."""

    number: int
    total: int
    dj: str
    start_sample: int
    end_sample: int
    title: str

    def seconds(self, rate: int) -> float:
        return (self.end_sample - self.start_sample) / rate


@dataclass(frozen=True, slots=True)
class Naming:
    """What every title and tag is built from, validated before anything is read."""

    event: str
    release: str | None = None
    album: str | None = None
    year: int | None = None

    @property
    def album_name(self) -> str:
        if self.album:
            return self.album
        return f"{self.release} - {self.event}" if self.release else self.event


@dataclass(frozen=True, slots=True)
class SplitFile:
    """One file written: which set, which format, where, how long and how big."""

    number: int
    title: str
    dj: str
    format: str
    path: Path
    span_seconds: float
    seconds: float
    bytes: int
    uncompressed_bytes: int


@dataclass(frozen=True, slots=True)
class SplitReport:
    master: Path
    output_dir: Path
    album: str
    formats: tuple[str, ...]
    sets: int
    total_seconds: float
    files: tuple[SplitFile, ...]
    #: The year tag every file carries, and where it came from (U1254).
    year: int
    year_from: str

    def format_bytes(self, fmt: str) -> int:
        return sum(f.bytes for f in self.files if f.format == fmt)


def _invalid(detail: str, *, path: Path | None = None) -> MasteringRefused:
    return MasteringRefused(Refusal.SPLIT_INVALID, detail, path=path)


# Pure decisions


def parse_timestamp(text: str) -> float:
    """``H:MM:SS`` with fractional seconds allowed, in seconds; ValueError otherwise."""
    match = _TIMESTAMP.fullmatch(text.strip())
    if match is None:
        raise ValueError(f"{text!r} is not H:MM:SS")
    hours, minutes, seconds = match.groups()
    return int(hours) * 3600 + int(minutes) * 60 + float(seconds)


def format_timestamp(seconds: float) -> str:
    whole, fraction = divmod(seconds, 1)
    minutes, secs = divmod(int(whole), 60)
    hours, minutes = divmod(minutes, 60)
    tail = f"{fraction:.3f}"[1:] if fraction >= 0.0005 else ""
    return f"{hours}:{minutes:02d}:{secs:02d}{tail}"


def parse_cues(text: str, *, source: Path | None = None) -> tuple[Cue, ...]:
    """The cue sheet's rows, in order: ``start`` and ``dj``, tab separated.

    A first row reading ``start`` and ``dj`` is the header, a blank line or one
    opening with ``#`` is skipped. Refused: a row that is not two cells, a start
    that is not ``H:MM:SS``, an empty name, starts out of order, and a sheet
    with no rows.
    """
    cues: list[Cue] = []
    for number, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        cells = [cell.strip() for cell in raw.rstrip("\r\n").split("\t")]
        if len(cells) != 2:
            raise _invalid(
                f"line {number} of the cue file is not two tab separated cells, "
                f"start and dj: {raw.strip()!r}",
                path=source,
            )
        start, dj = cells
        if not cues and start.lower() == "start" and dj.lower() == "dj":
            continue
        try:
            seconds = parse_timestamp(start)
        except ValueError:
            raise _invalid(
                f"line {number} of the cue file starts at {start!r}, which is not "
                f"H:MM:SS (fractional seconds allowed)",
                path=source,
            ) from None
        if not dj:
            raise _invalid(f"line {number} of the cue file names no DJ", path=source)
        if cues and seconds <= cues[-1].start:
            raise _invalid(
                f"line {number} of the cue file starts at {start}, not after line "
                f"{cues[-1].line}'s {format_timestamp(cues[-1].start)}: the starts "
                f"are out of order",
                path=source,
            )
        cues.append(Cue(start=seconds, dj=dj, line=number))
    if not cues:
        raise _invalid("the cue file holds no rows, so there is no set to cut", path=source)
    return tuple(cues)


def check_name(label: str, value: str, *, leads: bool = True) -> str:
    """A name a title is built from, refused when it cannot be part of a file name.

    ``leads`` is a name that can open a title or the folder (the event, release,
    album), which may not open with a dot; a DJ's name never opens one.
    """
    text = value.strip()
    if not text:
        raise _invalid(f"the {label} is empty")
    if _FORBIDDEN.search(text):
        raise _invalid(
            f"the {label} {text!r} holds a slash or a control character, which a "
            f"file name cannot hold, and each title is its file's name"
        )
    if leads and text.startswith("."):
        raise _invalid(
            f"the {label} {text!r} opens with a dot, which would hide its files or "
            f"name a folder outside the master's"
        )
    return text


def check_fade(fade: float) -> float:
    # A negated range so a NaN fails it.
    if not 0 < fade <= MAX_FADE:
        raise _invalid(f"--fade must be above 0 and at most {MAX_FADE:g} seconds, found {fade}")
    return float(fade)


def check_formats(formats: Sequence[str]) -> tuple[str, ...]:
    asked = [f.strip().lower() for f in formats if f.strip()]
    unknown = sorted(set(asked) - set(FORMATS))
    if unknown or not asked:
        raise _invalid(
            f"--formats takes {' and '.join(FORMATS)}, comma separated; found "
            f"{', '.join(formats) or 'nothing'}"
        )
    return tuple(f for f in FORMATS if f in asked)


def set_title(naming: Naming, number: int, total: int, dj: str) -> str:
    """A set's title, also its file name, sorting in play order.

    With a release, ``<release><letter> - <event> · <dj>``; without one,
    ``<event> · Set <n> · <dj>``, the number padded so ten or more sort right.
    """
    if naming.release:
        return f"{naming.release}{chr(ord('a') + number - 1)} - {naming.event} · {dj}"
    width = len(str(total))
    return f"{naming.event} · Set {number:0{width}d} · {dj}"


def plan_sets(
    cues: Sequence[Cue], duration: float, rate: int, *, fade: float, naming: Naming,
) -> tuple[SetSpan, ...]:
    """Every set the cue sheet names, each running to the next row's start.

    The last runs to the end of the master. ``CUT`` rows bound the sets beside
    them and are written nowhere. Refused: a start at or past the end of the
    master, a set shorter than twice the fade, a sheet of cuts alone, and more
    sets than letters under a release.
    """
    total_samples = round(duration * rate)
    for cue in cues:
        if round(cue.start * rate) >= total_samples:
            raise _invalid(
                f"line {cue.line} of the cue file starts at "
                f"{format_timestamp(cue.start)}, at or past the end of the master "
                f"({format_timestamp(duration)})"
            )
    kept = [i for i, cue in enumerate(cues) if not cue.cut]
    if not kept:
        raise _invalid("every row of the cue file is a CUT, so there is no set to write")
    if naming.release and len(kept) > MAX_LETTERED:
        raise _invalid(
            f"the cue file names {len(kept)} sets and --release letters at most "
            f"{MAX_LETTERED}, one letter each; leave --release out to number them"
        )
    fade_samples = round(fade * rate)
    sets = []
    for number, index in enumerate(kept, start=1):
        cue = cues[index]
        start = round(cue.start * rate)
        end = round(cues[index + 1].start * rate) if index + 1 < len(cues) else total_samples
        if end - start < 2 * fade_samples:
            raise _invalid(
                f"the set from line {cue.line} ({cue.dj}, {format_timestamp(cue.start)}) "
                f"is {(end - start) / rate:.2f} s long, shorter than twice the "
                f"{fade:g} s fade"
            )
        dj = check_name("DJ name", cue.dj, leads=False)
        sets.append(SetSpan(
            number=number, total=len(kept), dj=dj, start_sample=start, end_sample=end,
            title=set_title(naming, number, len(kept), dj),
        ))
    return tuple(sets)


def tags(naming: Naming, span: SetSpan, year: int) -> tuple[tuple[str, str], ...]:
    """The tags every file carries, in ffmpeg's names, which each muxer maps."""
    return (
        ("title", span.title),
        ("artist", span.dj),
        ("album", naming.album_name),
        ("album_artist", naming.event),
        ("track", f"{span.number}/{span.total}"),
        ("date", str(year)),
        ("comment", f"{naming.event}, set {span.number} of {span.total}, played by {span.dj}"),
    )


def choose_year(asked: int | None, probe: SourceProbe) -> tuple[int, str]:
    """The year every file is tagged, and where it came from, in words.

    The year asked for, or else the day the master says it was recorded, or else
    this year: a night split after New Year belongs to the year it was played.
    """
    if asked is not None:
        return asked, "given with --year"
    day = mastering.tagged_day(probe.date_tag)
    if day is not None:
        return int(day[:4]), f"from the date the master carries, {day}"
    return mastering._today().year, (
        "this year, since the master carries no date; pass --year if the night was "
        "recorded in another"
    )


def fade_filter(span: SetSpan, fade_samples: int, block: int) -> str:
    """Trim to the set's exact samples and fade both ends, every other sample untouched."""
    length = span.end_sample - span.start_sample
    return (
        f"atrim=end_sample={length},"
        f"afade=t=in:ss=0:ns={fade_samples},"
        f"afade=t=out:ss={length - fade_samples}:ns={fade_samples},"
        f"asetnsamples=n={block}:p=0"
    )


#: The highest rate LAME encodes; a master above it is resampled for the MP3 alone.
MP3_MAX_RATE = 48000


def output_rate(fmt: str, rate: int) -> int:
    """The rate a format is written at: the master's, except an MP3 above 48 kHz.

    That MP3 is written at 44.1 kHz for a multiple of 11025 (88.2k, 176.4k) and at
    48 kHz for the rest (96k, 192k), the rate it divides into.
    """
    if fmt != "mp3" or rate <= MP3_MAX_RATE:
        return rate
    return 44100 if rate % 11025 == 0 else MP3_MAX_RATE


def codec_args(fmt: str, probe: SourceProbe) -> tuple[str, ...]:
    """FLAC level 8 at the master's depth and rate, or LAME at 320 kbps, its best quality."""
    rate = str(output_rate(fmt, probe.sample_rate))
    if fmt == "flac":
        block = str(mastering.flac_block_size(probe.sample_rate))
        depth = ("-sample_fmt", "s16") if probe.is_16_bit else (
            "-sample_fmt", "s32", "-bits_per_raw_sample", "24"
        )
        return (
            "-c:a", "flac", "-compression_level", "8", "-frame_size", block, *depth, "-ar", rate,
        )
    return ("-c:a", "libmp3lame", "-b:a", "320k", "-compression_level", "0", "-ar", rate,
            "-id3v2_version", "3")


#: Square the cover by cropping its centre, the shorter side kept whole.
COVER_CROP = "crop='min(iw,ih)':'min(iw,ih)'"


def split_argv(
    ffmpeg: str, master: Path, probe: SourceProbe, span: SetSpan, fmt: str, out: Path, *,
    fade: float, naming: Naming, year: int, artwork: Path | None,
) -> tuple[str, ...]:
    """One set in one format: seek, trim, fade, tag from nothing, encode."""
    rate = probe.sample_rate
    start = span.start_sample / rate
    # The seek and the input length are read at the sample; ``atrim`` then holds
    # the count exact, and a second past the end only bounds the read.
    argv: list[str] = [
        ffmpeg, "-hide_banner", "-nostdin", "-v", "error", "-y",
        "-ss", f"{start:.9f}", "-t", f"{span.seconds(rate) + 1:.9f}", "-i", str(master),
    ]
    if artwork is not None:
        argv += ["-i", str(artwork)]
    argv += ["-map", "0:a:0"]
    if artwork is not None:
        argv += [
            "-map", "1:v:0", "-filter:v:0", COVER_CROP, "-c:v", "mjpeg", "-q:v", "2",
            "-disposition:v:0", "attached_pic",
            "-metadata:s:v:0", "title=Album cover", "-metadata:s:v:0", "comment=Cover (front)",
        ]
    block = mastering.flac_block_size(rate) if fmt == "flac" else MP3_FRAME_SAMPLES
    argv += ["-af", fade_filter(span, round(fade * rate), block), "-map_metadata", "-1"]
    for key, value in tags(naming, span, year):
        argv += ["-metadata", f"{key}={value}"]
    argv += [*codec_args(fmt, probe), str(out)]
    return tuple(argv)


def tolerance(fmt: str, rate: int) -> float:
    """How far a file's length read back may sit from its span, at the master's rate."""
    if fmt != "mp3":
        return LENGTH_TOLERANCE
    return LENGTH_TOLERANCE + MP3_FRAME_SAMPLES / output_rate(fmt, rate)


def partial_path(final: Path) -> Path:
    """Where a file is encoded before it is put in place: hidden, same folder, same suffix."""
    return final.with_name(f".{final.stem}.partial{final.suffix}")


# The run


def split(
    master: Path | str, cue_text: str, *, naming: Naming, fade: float = DEFAULT_FADE,
    formats: Sequence[str] = DEFAULT_FORMATS, output_dir: Path | None = None,
    artwork: Path | None = None, overwrite: bool = False,
    runner: Runner | None = None, cue_source: Path | None = None,
) -> SplitReport:
    """Cut the master into one file per set per format, and report what was written.

    Every refusal comes before the first write; a failed encode or a length read
    back off its span removes every partial file of the run, so an existing
    output replaced under ``overwrite`` is replaced only when the whole run is good.
    """
    run = runner if runner is not None else mastering.subprocess_runner
    source = Path(master)
    mastering._check_source(source)
    event = check_name("event name", naming.event)
    release = check_name("release", naming.release) if naming.release else None
    album = check_name("album", naming.album) if naming.album else None
    naming = Naming(event=event, release=release, album=album, year=naming.year)
    fade = check_fade(fade)
    chosen = check_formats(formats)
    cues = parse_cues(cue_text, source=cue_source)
    if artwork is not None:
        artwork = Path(artwork)
        if not artwork.is_file():
            raise MasteringRefused(Refusal.SOURCE_MISSING, f"no such artwork: {artwork}", path=artwork)
        if artwork.suffix.lower() not in (".jpg", ".jpeg", ".png"):
            raise MasteringRefused(
                Refusal.SOURCE_UNSUPPORTED,
                f"the artwork {artwork.name} is not a JPEG or PNG image", path=artwork,
            )

    ffmpeg, ffprobe = mastering._resolve("ffmpeg", "ffprobe", path=source)
    probe = mastering.probe_source(source, runner=run, ffprobe=ffprobe)
    duration = mastering._length(probe, source, runner=run, ffmpeg=ffmpeg)
    rate = probe.sample_rate
    year, year_from = choose_year(naming.year, probe)
    sets = plan_sets(cues, duration, rate, fade=fade, naming=naming)

    folder = output_dir if output_dir is not None else source.parent / naming.album_name
    jobs = [
        (span, fmt, folder / FOLDERS[fmt] / f"{span.title}{SUFFIXES[fmt]}")
        for fmt in chosen for span in sets
    ]
    held = source.resolve()
    for _span, _fmt, final in jobs:
        if final.resolve() == held:
            raise _invalid(f"{final} is the master itself, which is never written", path=final)
        if final.exists() and not overwrite:
            raise MasteringRefused(
                Refusal.OUTPUT_EXISTS,
                f"{final} already exists; pass --overwrite to replace this split's files, "
                f"which happens only once every new file is whole",
                path=final,
            )
    planned = {final for _s, _f, final in jobs}
    for fmt in chosen:
        directory = folder / FOLDERS[fmt]
        stray = sorted(
            p.name for p in (directory.iterdir() if directory.is_dir() else ())
            if not p.name.startswith(".") and p not in planned
        )
        if stray:
            raise _invalid(
                f"{directory} already holds {', '.join(stray)}, which this split would "
                f"not write; an upload of the folder would carry them into the album, so "
                f"move them out or name another --output-dir",
                path=directory,
            )

    # Every folder this run creates, parents first, so a failed run removes them all.
    missing = [d for d in (folder, *folder.parents) if not d.exists()]
    made = [*reversed(missing), *(folder / FOLDERS[f] for f in chosen if not (folder / FOLDERS[f]).exists())]
    for fmt in chosen:
        config.mkdir_mounted(folder / FOLDERS[fmt])
    partials = [partial_path(final) for _s, _f, final in jobs]
    try:
        commands = [
            Command(
                label=f"split-{fmt}",
                argv=split_argv(
                    ffmpeg, source, probe, span, fmt, partial, fade=fade, naming=naming,
                    year=year, artwork=artwork,
                ),
            )
            for (span, fmt, _final), partial in zip(jobs, partials, strict=True)
        ]
        with ThreadPoolExecutor(max_workers=PARALLEL) as pool:
            list(pool.map(lambda command: mastering._run_or_refuse(run, command), commands))
        for command, partial in zip(commands, partials, strict=True):
            mastering._wrote_or_refuse(partial, command.label)
        lengths = [_read_length(partial, runner=run, ffprobe=ffprobe) for partial in partials]
        for (span, fmt, final), seconds in zip(jobs, lengths, strict=True):
            want = span.seconds(rate)
            if seconds is None or abs(seconds - want) > tolerance(fmt, rate):
                read = "no length" if seconds is None else f"{seconds:.3f} s"
                raise MasteringRefused(
                    Refusal.ENCODER_FAILED,
                    f"{final.name} read back {read} against its {want:.3f} s span, so "
                    f"no file of this run was kept; the master is unchanged",
                    path=final,
                )
    except BaseException:
        for partial in partials:
            partial.unlink(missing_ok=True)
        # The folders this run made, deepest first, so a failed run leaves nothing.
        for directory in reversed(made):
            if directory.is_dir() and not any(directory.iterdir()):
                directory.rmdir()
        raise
    for partial, (_span, _fmt, final) in zip(partials, jobs, strict=True):
        os.replace(partial, final)

    width = 2 if probe.is_16_bit else 3
    files = tuple(
        SplitFile(
            number=span.number, title=span.title, dj=span.dj, format=fmt, path=final,
            span_seconds=span.seconds(rate), seconds=seconds, bytes=final.stat().st_size,
            # At the rate the file is written at: an MP3 of a 96k master is 48k.
            uncompressed_bytes=mastering.pcm_bytes(
                span.seconds(rate), replace(probe, sample_rate=output_rate(fmt, rate)),
                width=width,
            ),
        )
        for (span, fmt, final), seconds in zip(jobs, lengths, strict=True)
    )
    return SplitReport(
        master=source, output_dir=folder, album=naming.album_name, formats=chosen,
        sets=len(sets), total_seconds=sum(span.seconds(rate) for span in sets), files=files,
        year=year, year_from=year_from,
    )


def _read_length(path: Path, *, runner: Runner, ffprobe: str) -> float | None:
    result = mastering._run_or_refuse(
        runner,
        Command(
            label="split-length",
            argv=(
                ffprobe, "-v", "error", "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=0", str(path),
            ),
        ),
    )
    values = dict(line.split("=", 1) for line in result.stdout.splitlines() if "=" in line)
    seconds = mastering._as_float(values.get("duration"))
    return seconds if seconds is not None and math.isfinite(seconds) else None


# What the report says


def _size(count: int) -> str:
    if count >= 1_000_000_000:
        return f"{count / 1_000_000_000:.2f} GB"
    return f"{count / 1_000_000:.1f} MB"


def _hours(seconds: float) -> str:
    return format_timestamp(round(seconds))


def soundcloud_warnings(report: SplitReport) -> list[dict[str, str]]:
    """What SoundCloud will refuse, each a line to act on, never a refusal."""
    found = []
    for file in report.files:
        if file.format != report.formats[0]:
            continue
        if file.uncompressed_bytes > SOUNDCLOUD_FILE_BYTES:
            found.append({
                "code": "soundcloud-file-too-large",
                "message": (
                    f"{file.title} is {_size(file.uncompressed_bytes)} uncompressed, over "
                    f"SoundCloud's {_size(SOUNDCLOUD_FILE_BYTES)} per file; split that set "
                    f"in two before uploading"
                ),
            })
        if file.span_seconds > SOUNDCLOUD_FILE_SECONDS:
            found.append({
                "code": "soundcloud-file-too-long",
                "message": (
                    f"{file.title} is {_hours(file.span_seconds)} long, over SoundCloud's "
                    f"24 hours per file; split that set in two before uploading"
                ),
            })
    return found


def allowance_line(total_seconds: float) -> str:
    """The total length against each plan's upload allowance."""
    fits = [name for name, cap in SOUNDCLOUD_ALLOWANCE if cap is None or total_seconds <= cap]
    over = [
        f"{name} ({_hours(cap)})" for name, cap in SOUNDCLOUD_ALLOWANCE
        if cap is not None and total_seconds > cap
    ]
    line = f"the sets total {_hours(total_seconds)}"
    if over:
        line += f", over the upload allowance of a {' or '.join(over)} account"
    return line + f"; it fits a {' or '.join(fits)} account, so confirm the plan covers it first"


def upload_steps(report: SplitReport) -> list[str]:
    """The SoundCloud steps in the order they work, since uploading stays a person's act."""
    first = report.formats[0]
    folder = report.output_dir / FOLDERS[first]
    size = report.format_bytes(first)
    minutes = max(1, round(size / UPLOAD_BYTES_PER_SECOND / 60))
    return [
        "confirm the account's plan covers the total length (the allowance line above)",
        f"drag every file of {folder} onto SoundCloud's upload page at once; it is "
        f"made an album by default, titled from the file names",
        "drag the cover image onto the artwork box",
        "fill in the album's text fields and its link, then publish",
        "set the release date on the album's own page after publishing; SoundCloud will "
        "not save an album edit without one",
        f"allow about {minutes} minutes for {_size(size)} at about 1 MB/s; the browser "
        f"extension cannot place these files (a 10 MB limit and a framed form), so a "
        f"session fills only the text fields",
    ]


def checks(report: SplitReport) -> list[dict[str, str]]:
    """The report as ``diagnostic`` checks: a file each, then the totals and the steps."""
    rows = [
        {
            "key": f"{FOLDERS[f.format]}/{f.path.name}", "title": f.title, "status": "ok",
            "detail": f"{f.seconds:.2f} s against a {f.span_seconds:.2f} s span, {_size(f.bytes)}",
        }
        for f in report.files
    ]
    for fmt in report.formats:
        rows.append({
            "key": f"upload-{fmt}", "title": f"{FOLDERS[fmt]} upload", "status": "info",
            "detail": f"{report.sets} files, {_size(report.format_bytes(fmt))} in "
                      f"{report.output_dir / FOLDERS[fmt]}",
        })
    rows.append({
        "key": "year", "title": "Year", "status": "info",
        "detail": f"{report.year}, {report.year_from}",
    })
    rows.append({
        "key": "soundcloud-allowance", "title": "SoundCloud allowance", "status": "info",
        "detail": allowance_line(report.total_seconds),
    })
    for number, step in enumerate(upload_steps(report), start=1):
        rows.append({
            "key": f"soundcloud-step-{number}", "title": "SoundCloud", "status": "info",
            "detail": step,
        })
    return rows


def summary(report: SplitReport) -> dict:
    return {
        "master": str(report.master), "output_dir": str(report.output_dir),
        "album": report.album, "sets": report.sets,
        "year": report.year, "year_from": report.year_from,
        "total_seconds": round(report.total_seconds, 3),
        "formats": {
            fmt: {
                "folder": str(report.output_dir / FOLDERS[fmt]),
                "files": [str(f.path) for f in report.files if f.format == fmt],
                "bytes": report.format_bytes(fmt),
            }
            for fmt in report.formats
        },
        "files": [
            {
                "set": f.number, "dj": f.dj, "title": f.title, "format": f.format,
                "path": str(f.path), "seconds": round(f.seconds, 3),
                "span_seconds": round(f.span_seconds, 3), "bytes": f.bytes,
            }
            for f in report.files
        ],
    }


__all__ = [
    "CUT", "DEFAULT_FADE", "DEFAULT_FORMATS", "FOLDERS", "FORMATS", "PARALLEL", "SOUNDCLOUD_ALLOWANCE", "Cue",
    "Naming", "SetSpan", "SplitFile", "SplitReport", "allowance_line", "check_fade",
    "check_formats", "check_name", "checks", "choose_year", "codec_args", "fade_filter", "format_timestamp",
    "output_rate",
    "parse_cues", "parse_timestamp", "partial_path", "plan_sets", "set_title",
    "soundcloud_warnings", "split", "split_argv", "summary", "tags", "upload_steps",
]
