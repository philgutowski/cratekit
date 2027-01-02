"""Mastering a live set recording, one at a time (Feature Inventory row 30).

It reads a source, writes a new lossless FLAC beside it, and never modifies or
deletes the source (R18): a recording of a performance happened once and is not
recoverable from anywhere.

The run, in order: archive the source and verify the copy by content hash;
correct level drift with a long smoothing window (a short one flattens the music
itself); measure, then move the set by one constant gain under a true peak
ceiling, to a target lowered to what one gain can reach and said so when it is
(U1251); encode FLAC at the source's own bit depth (24 bits on a 16 bit source
only makes the file larger than the WAV); measure the written master (U1253).

Before any of that, every refusal decidable by reading is made (U1122): each
part is probed and scanned for dead air, a silent run touching a part's edge is
cut at the join and a part silent throughout is left out, and the destination is
checked for room and for a file size cap before the archive is taken. After the
encode the master's length is read back and compared with what was kept.

A night kept on one disk costs it once (U1254): the archive is a clone where the
file system makes one, verified as a copy is. The master carries the day it was
recorded, and dead air at its end broken by short sounds is reported as a place
to cut, never cut.

Binaries are resolved rather than assumed on PATH, a loudness report cut off is
unknown rather than a number, an existing output or archive entry is never
overwritten or trusted by name, and settings are validated at construction
rather than minutes into an encode. Every subprocess that does the work goes
through an injected runner, so each decision is testable without encoding audio;
the one exception is the ``-version`` read a failed stage's refusal names, which
runs outside it.
"""

from __future__ import annotations

import ctypes
import errno
import hashlib
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta
from enum import StrEnum
from pathlib import Path

from cratekit.core import binaries, config

#: Containers accepted as a source: what a DJ recorder writes, one continuous
#: audio stream, which the two pass measurement assumes.
SOURCE_SUFFIXES: tuple[str, ...] = (".wav", ".aiff", ".aif", ".flac")

#: Where a verified copy of each source is kept, beside the recording: it is the
#: user's own audio and must survive uninstalling Cratekit.
ARCHIVE_DIRNAME = "_originals"

OUTPUT_SUFFIX = "_mastered.flac"

#: The PCM codecs that store a sample above full scale as it was (U1252).
FLOAT_CODECS = frozenset({"pcm_f32le", "pcm_f32be", "pcm_f64le", "pcm_f64be"})

#: The drift filter's accepted smoothing window, in frames. ffmpeg refuses
#: outside this and refuses an even value.
DRIFT_WINDOW_RANGE = (3, 301)

#: The integrated loudness targets accepted, LUFS. A gain takes any number, so
#: this is what keeps a mistyped target from mastering a set into silence.
LUFS_RANGE = (-70.0, -5.0)

#: What a joined recording is called, after the first part's stem, so its master
#: never takes the name the first part's own master would have.
JOINED_SUFFIX = "_set"


class Refusal(StrEnum):
    """Why a mastering run will not proceed, as a structured cause (KTD25).

    Each member is a distinct diagnosis; the CLI renders it into a sentence and
    reserves an exit code for it.
    """

    SOURCE_MISSING = "source-missing"
    SOURCE_UNSUPPORTED = "source-unsupported"
    OUTPUT_EXISTS = "output-exists"
    ARCHIVE_HOLDS_A_DIFFERENT_RECORDING = "archive-holds-a-different-recording"
    ARCHIVE_VERIFY_FAILED = "archive-verify-failed"
    ENCODER_MISSING = "encoder-missing"
    ENCODER_FAILED = "encoder-failed"
    DESTINATION_TOO_SMALL = "destination-too-small"
    #: A split's cue sheet, names, fade or formats cannot make the files (U1123).
    SPLIT_INVALID = "split-invalid"


class Stage(StrEnum):
    """What a run is doing, as its job says it while it works (U1253)."""

    READING = "reading the recording"
    ARCHIVING = "archiving the recording"
    TAIL = "looking for dead air at the end"
    JOINING = "joining the parts"
    MEASURING = "measuring the recording"
    LEVELLING = "levelling the recording"
    MEASURING_LEVELLED = "measuring the levelled recording"
    ENCODING = "encoding the master"
    MEASURING_MASTER = "measuring the master"


class MasteringRefused(Exception):
    """A refusal carrying its structured cause and the file it is about."""

    def __init__(self, refusal: Refusal, detail: str, *, path: Path | None = None) -> None:
        super().__init__(detail)
        self.refusal = refusal
        self.detail = detail
        self.path = path


@dataclass(frozen=True, slots=True)
class Settings:
    """Loudness targets and the drift window, validated at construction."""

    #: Integrated loudness target, LUFS.
    target_lufs: float = -14.0
    #: True peak ceiling, dBTP. Below zero because inter-sample peaks in a lossy
    #: transcode of this file can exceed the sample peak.
    true_peak_db: float = -1.0
    #: Drift smoothing window, in frames. Odd, within DRIFT_WINDOW_RANGE.
    drift_window: int = 63
    #: Analysis frame length, milliseconds.
    frame_ms: int = 500

    def __post_init__(self) -> None:
        low, high = DRIFT_WINDOW_RANGE
        if not low <= self.drift_window <= high:
            raise ValueError(
                f"drift_window must be between {low} and {high}, found {self.drift_window}"
            )
        if self.drift_window % 2 == 0:
            raise ValueError(
                f"drift_window must be odd, found {self.drift_window}; the filter "
                f"centres its window on the current frame and has no centre for "
                f"an even one"
            )
        if self.true_peak_db > 0:
            raise ValueError(
                f"true_peak_db is a ceiling below full scale and must not be "
                f"positive, found {self.true_peak_db}"
            )
        low_lufs, high_lufs = LUFS_RANGE
        # A negated range so a NaN fails it: ``x < low or x > high`` admits NaN.
        if not low_lufs <= self.target_lufs <= high_lufs:
            raise ValueError(
                f"target_lufs must be between {low_lufs:g} and {high_lufs:g} "
                f"LUFS, found {self.target_lufs}"
            )


DEFAULT_SETTINGS = Settings()


@dataclass(frozen=True, slots=True)
class Loudness:
    """One measurement of a signal, in the units the report quotes."""

    integrated_lufs: float | None = None
    loudness_range: float | None = None
    true_peak_db: float | None = None


@dataclass(frozen=True, slots=True)
class Target:
    """The loudness one constant gain is taken to, and what bounded it (U1251)."""

    asked_lufs: float
    used_lufs: float
    #: The one gain, in dB, from the levelled recording to ``used_lufs``.
    gain_db: float
    #: The levelled recording's true peak and the ceiling it stays under, dBTP.
    peak_db: float
    ceiling_db: float

    @property
    def lowered(self) -> bool:
        return self.used_lufs < self.asked_lufs


@dataclass(frozen=True, slots=True)
class SourceProbe:
    """What ffprobe says about the source, and what the encoder needs from it."""

    sample_rate: int
    sample_fmt: str
    size_bytes: int
    #: Read for the join, a stream copy, which needs every part in one layout.
    channels: int | None = None
    codec: str = ""
    #: Seconds, from the container. Read so the dead air at the end of a part
    #: can be cut and the master's length checked against what was kept.
    duration: float | None = None
    #: The container's date tag as written, a broadcast WAV's own date included.
    date_tag: str = ""

    @property
    def is_16_bit(self) -> bool:
        return self.sample_fmt.startswith("s16")

    @property
    def is_float(self) -> bool:
        return self.codec in FLOAT_CODECS


@dataclass(frozen=True, slots=True)
class Silence:
    """One run of dead air in a part, in seconds from the part's start."""

    start: float
    end: float

    @property
    def seconds(self) -> float:
        return self.end - self.start


@dataclass(frozen=True, slots=True)
class PartSpan:
    """What of one part goes into the master, and the dead air it holds (U1122).

    ``inpoint`` and ``outpoint`` are the cut, None where the part's own edge is
    kept; ``left_out`` is a part silent throughout. ``inside`` is dead air that
    touches neither edge, which is kept and only reported.
    """

    path: Path
    duration: float
    inpoint: float | None = None
    outpoint: float | None = None
    left_out: bool = False
    inside: tuple[Silence, ...] = ()

    @property
    def kept_seconds(self) -> float:
        if self.left_out:
            return 0.0
        end = self.outpoint if self.outpoint is not None else self.duration
        return max(0.0, end - (self.inpoint or 0.0))

    @property
    def cut(self) -> bool:
        return self.left_out or self.inpoint is not None or self.outpoint is not None


@dataclass(frozen=True, slots=True)
class Recorded:
    """The day a night was recorded, ``YYYY-MM-DD`` or a year alone, and how it is known."""

    day: str
    #: ``metadata`` for the first part's own tag, ``file-time`` for its file's time.
    source: str

    @property
    def year(self) -> int:
        return int(self.day[:4])


@dataclass(frozen=True, slots=True)
class Tail:
    """Dead air the master ends on, in seconds on the master's own clock (U1254)."""

    start: float
    end: float

    @property
    def cue(self) -> int:
        """The whole second to cut at, rounded up so no music is cut."""
        return math.ceil(self.start)


@dataclass(frozen=True, slots=True)
class Report:
    """Before and after, so the result is checkable rather than asserted."""

    source: Path
    output: Path
    archived_to: Path | None
    before: Loudness
    after: Loudness
    source_bytes: int
    output_bytes: int
    bit_depth: str
    #: A joined run's parts in join order and each one's archive copy; both
    #: empty for a single recording.
    parts: tuple[Path, ...] = ()
    archives: tuple[Path, ...] = ()
    #: Each part's kept span and dead air, in join order; empty when the scan
    #: was turned off with ``keep_silence``.
    spans: tuple[PartSpan, ...] = ()
    #: The sum of the kept spans, and the master's own length read back after
    #: the encode, both in seconds (U1122).
    kept_seconds: float | None = None
    master_seconds: float | None = None
    #: The loudness asked for and used, and the gain between (U1251).
    target: Target | None = None
    #: Whether the source is stored in float, read by :func:`notices` (U1252).
    float_source: bool = False
    #: The recording's day, carried in the master as its date tag, and the dead
    #: air still at its end, which is only ever suggested as a cut (U1254).
    recorded: Recorded | None = None
    tail: Tail | None = None

    @property
    def size_reduction(self) -> float:
        """Fraction of the source's bytes the output saves. Negative means larger."""
        if self.source_bytes <= 0:
            return 0.0
        return 1.0 - (self.output_bytes / self.source_bytes)


@dataclass(frozen=True, slots=True)
class Command:
    """One external invocation, as data, so a plan can be shown before it runs."""

    label: str
    argv: tuple[str, ...]
    #: True when the caller needs the output, where ffmpeg prints its figures.
    capture: bool = True


@dataclass(frozen=True, slots=True)
class CommandResult:
    returncode: int
    stdout: str = ""
    stderr: str = ""


Runner = Callable[[Command], CommandResult]

#: Told each stage as it begins, so a run that takes minutes can be followed.
Teller = Callable[[Stage], None]


def untold(stage: Stage) -> None:
    """Nobody is following the run."""


def subprocess_runner(command: Command) -> CommandResult:
    """Run one command with the fallback directories on PATH and credentials stripped."""
    completed = subprocess.run(
        list(command.argv),
        capture_output=True,
        text=True,
        env=binaries.subprocess_env(),
        check=False,
    )
    return CommandResult(
        returncode=completed.returncode,
        stdout=completed.stdout or "",
        stderr=completed.stderr or "",
    )


# Pure decisions


def output_path(source: Path, *, output_dir: Path | None = None) -> Path:
    """Where the mastered file lands: beside the source unless told otherwise."""
    directory = output_dir if output_dir is not None else source.parent
    return directory / f"{source.stem}{OUTPUT_SUFFIX}"


def joined_name(parts: Sequence[Path]) -> str:
    """The joined recording's file name: the first part's stem and container."""
    first = parts[0]
    return f"{first.stem}{JOINED_SUFFIX}{first.suffix}"


def planned_output(parts: Sequence[Path | str], *, output_dir: Path | None = None) -> Path:
    """Where the master of these parts lands. The one name builder for both shapes.

    Several parts are named for the joined recording, beside the first part. The
    shell checks the destination with this, so check and encode cannot disagree.
    """
    paths = [Path(p) for p in parts]
    if len(paths) == 1:
        return output_path(paths[0], output_dir=output_dir)
    return output_path(paths[0].parent / joined_name(paths), output_dir=output_dir)


def drift_filter(settings: Settings) -> str:
    """The level drift correction stage.

    ``p`` and ``m`` bound how far one frame may be pushed; ``s=0.0`` disables a
    second smoothing on top of the window, which would flatten the dynamics.
    """
    return f"dynaudnorm=f={settings.frame_ms}:g={settings.drift_window}:p=0.95:m=10.0:s=0.0"


#: The rate the true peak is read at, the one ebur128's own peak meter uses.
TRUE_PEAK_RATE = 192_000


def measure_filter() -> str:
    """Measure only: loudness and range from ebur128, the true peak from astats (U1253).

    ebur128's summary prints one decimal, so its figures are read off the frames
    it stamps, at three. Its own peak meter is not used: the frames leave out
    what follows the last whole tenth of a second, and ffmpeg 8.0 without x86
    assembly reads the first channel's peak for every channel. The peak is read
    off the same oversampling instead, to the last sample of every channel, and
    in double precision: left to choose, ffmpeg gave astats whole numbers, which
    cut a float source's peaks off at full scale. It counts the samples that are
    no number too, since ebur128 stops counting at the first one.
    """
    return (
        f"ebur128=metadata=1,ametadata=print:file=-,aresample={TRUE_PEAK_RATE},"
        f"aformat=sample_fmts=dbl,astats=measure_perchannel=none:"
        f"measure_overall=Peak_level+Number_of_NaNs+Number_of_Infs"
    )


#: Room kept under the peak ceiling, dB, since rounding the master to its own
#: depth, dither included, moves its samples a little after the gain.
PEAK_MARGIN_DB = 0.05


def chosen_target(settings: Settings, measured: Loudness) -> Target:
    """The loudest level up to the one asked that one constant gain can reach (U1251).

    A gain moves the peak as far as it moves the loudness, so the room left
    under the ceiling is the most the loudness can rise. Past it a master is
    louder only by compressing the set, which is never done.
    """
    _require_measured("levelled recording", measured)
    room = settings.true_peak_db - measured.true_peak_db - PEAK_MARGIN_DB
    gain = min(settings.target_lufs - measured.integrated_lufs, room)
    return Target(
        asked_lufs=settings.target_lufs,
        used_lufs=min(settings.target_lufs, round(measured.integrated_lufs + gain, 2)),
        gain_db=gain,
        peak_db=measured.true_peak_db, ceiling_db=settings.true_peak_db,
    )


def apply_filter(gain_db: float) -> str:
    """One constant gain, in double precision, so nothing is rounded or cut off before it.

    A float source's levelled recording can pass full scale (U1252), and comes
    back under it here, ahead of any fixed point sample.
    """
    return f"volume={gain_db:.9f}dB:precision=double"


def _require_measured(what: str, measured: Loudness) -> None:
    """Refuse when a measurement left out the loudness or the true peak."""
    named = (("integrated", measured.integrated_lufs), ("true peak", measured.true_peak_db))
    missing = [name for name, value in named if value is None]
    if missing:
        raise MasteringRefused(
            Refusal.ENCODER_FAILED,
            f"measuring the {what} did not report {', '.join(missing)}, so its level is "
            f"unknown and no master is kept; digital silence reads this way, and so do "
            f"a float recording holding a sample that is no number and a report cut off "
            f"before its end",
        )


#: FLAC level 8's block length, ms. libavcodec's FLAC encoder picks the largest
#: block size in FLAC's table within this many milliseconds of the rate.
FLAC_BLOCK_MS = 105
#: The block sizes a FLAC frame header names by code. FLAC allows up to 65535.
FLAC_BLOCK_SIZES: tuple[int, ...] = (
    192, 256, 512, 576, 1024, 1152, 2048, 2304, 4096, 4608, 8192, 16384, 32768,
)


def flac_block_size(sample_rate: int) -> int:
    """The block size FLAC level 8 uses at this rate, stated so no build picks it.

    It is the size libavcodec's encoder chooses for itself (4608 at 44.1k and
    48k, 8192 at 96k), so stating it leaves the samples of a master unchanged.
    """
    target = sample_rate * FLAC_BLOCK_MS // 1000
    return max((size for size in FLAC_BLOCK_SIZES if size <= target), default=FLAC_BLOCK_SIZES[0])


def encoder_args(probe: SourceProbe) -> tuple[tuple[str, ...], str, str]:
    """``(encoder argv fragment, conversion filter, human bit depth)`` for the source.

    A 16 bit source is dithered back to 16: the chain runs in floating point, and
    truncating without dither adds audible distortion on quiet passages.

    The conversion back to the source's rate and sample format is stated in the
    filter chain through ``aformat``, so nothing is left to negotiate (U983).

    The FLAC block size is stated twice (#1167): ``asetnsamples`` cuts every
    frame the chain hands the encoder to the block size, without padding the
    last, and ``-frame_size`` opens the encoder with it. ffmpeg 9.0.2 opened the
    encoder with the first frame's size and refused one over FLAC's largest,
    65535, where 6.1 cut the frames itself, so no size is left to a build.
    """
    rate = probe.sample_rate
    block = flac_block_size(rate)
    flac = ("-c:a", "flac", "-compression_level", "8", "-frame_size", str(block))
    frames = f"asetnsamples=n={block}:p=0"
    if probe.is_16_bit:
        return flac, (
            f"aresample={rate}:out_sample_fmt=s16:dither_method=triangular_hp,"
            f"aformat=sample_fmts=s16:sample_rates={rate},{frames}"
        ), "16-bit, dithered"
    return (*flac, "-bits_per_raw_sample", "24"), (
        f"aresample={rate}:out_sample_fmt=s32,"
        f"aformat=sample_fmts=s32:sample_rates={rate},{frames}"
    ), "24-bit"


#: How much of a failed stage's stderr a refusal carries, at most.
STDERR_TAIL = 400
#: How many lines naming an error a refusal keeps from before the tail.
ERROR_LINES = 3
_ERROR_LINE = re.compile(r"error|invalid|unable|undefined|unknown|not supported|failed", re.I)


def stderr_excerpt(stderr_text: str) -> str:
    """The tail of a failed stage's stderr, led by the lines naming its cause.

    ffmpeg prints the cause early and a generic trailer last ("Conversion
    failed!"), so a tail alone cut the cause off a long run (U983): the first
    few lines naming an error are kept ahead of the tail when the tail misses
    them.
    """
    text = stderr_text.strip()
    tail = text[-STDERR_TAIL:]
    if len(text) <= STDERR_TAIL:
        return tail
    head = text[: len(text) - STDERR_TAIL]
    causes = [line.strip() for line in head.splitlines() if _ERROR_LINE.search(line)]
    if not causes:
        return tail
    return " | ".join(causes[:ERROR_LINES]) + " ... " + tail


def encoder_version(ffmpeg: str, *, timeout: float = 10.0) -> str:
    """The version ffmpeg reports, or ``unknown`` when it cannot be read.

    Named in every failed stage's refusal, so an encode broken by an upgrade of
    the encoder is diagnosed from the message (U983). Never raises: the refusal
    it decorates is the error the caller needs. It runs outside the injected
    runner, since a stand-in runner answers for stages and not for the binary,
    but with the runner's environment, credentials stripped.
    """
    try:
        result = subprocess.run(
            [ffmpeg, "-hide_banner", "-version"], capture_output=True, text=True,
            errors="replace", timeout=timeout, check=False, env=binaries.subprocess_env(),
        )
    except (OSError, ValueError, subprocess.SubprocessError):
        return "unknown"
    first = (result.stdout or "").strip().splitlines()[:1]
    parts = first[0].split() if first else []
    if len(parts) >= 3 and parts[1] == "version":
        return parts[2]
    return "unknown"


#: The figures ebur128 prints once at its end, one decimal each, and astats' peak.
#: None is anchored to its line's start, since ffmpeg logs a line with a prefix.
_SUMMARY_LOUDNESS = re.compile(r"\bI:\s+(\S+) LUFS")
_SUMMARY_RANGE = re.compile(r"\bLRA:\s+(\S+) LU\b")
_PEAK_LEVEL = re.compile(r"\bPeak level dB: (\S+)")
_NOT_NUMBERS = re.compile(r"\bNumber of (?:NaNs|Infs): (\S+)")

#: What ebur128 gives for a signal it never heard above its gate, LUFS.
UNHEARD_LUFS = -70.0

#: How far a figure at three decimals may sit from the same one printed at one.
_PRINTED_APART = 0.051


def parse_loudness(result: CommandResult) -> Loudness:
    """One measure pass's figures, each None when the report does not hold it whole.

    The frames on stdout carry the figure so far, so the last is the whole
    recording's only when it agrees with the summary, printed at the end. A
    recording with nothing over the gate reads -70 exactly, which is no loudness.
    One holding a sample that is no number is heard only up to it, so none of its
    figures is the recording's. Those two counts are the last thing printed.
    """
    counts = [_as_float(count) for count in _NOT_NUMBERS.findall(result.stderr)]
    if counts != [0.0, 0.0]:
        return Loudness()
    loudness = _whole(result, "I", _SUMMARY_LOUDNESS)
    heard = loudness is not None and loudness > UNHEARD_LUFS
    peaks = _PEAK_LEVEL.findall(result.stderr)
    return Loudness(
        integrated_lufs=loudness if heard else None,
        loudness_range=_whole(result, "LRA", _SUMMARY_RANGE) if heard else None,
        true_peak_db=_as_float(peaks[-1]) if peaks else None,
    )


def _whole(result: CommandResult, key: str, summary: re.Pattern[str]) -> float | None:
    """The last frame's figure for ``key``, when the summary gives the same one."""
    stamp = f"lavfi.r128.{key}="
    start = result.stdout.rfind(stamp)
    end = result.stdout.find("\n", start)
    printed = summary.findall(result.stderr)
    if start < 0 or end < 0 or not printed:
        return None
    exact, rounded = _as_float(result.stdout[start + len(stamp):end]), _as_float(printed[-1])
    if exact is None or rounded is None or abs(exact - rounded) > _PRINTED_APART:
        return None
    return exact


def _as_float(value: object) -> float | None:
    """A finite float, or None. Non-finite is UNKNOWN, not a value.

    astats prints ``-inf`` for silence; None makes the run refuse with a sentence
    naming what is missing instead of passing infinity to ffmpeg.
    """
    try:
        parsed = float(str(value))
    except (TypeError, ValueError):
        return None
    return parsed if parsed == parsed and abs(parsed) != float("inf") else None


# Dead air at the joins (U1122)

#: Quieter than this counts as dead air, dBFS.
SILENCE_DB = -50.0
#: A run must last this long to count, seconds: a breakdown or a gap between
#: tracks is far shorter, the recorder left running after the set far longer.
SILENCE_SECONDS = 30.0
#: How near a part's edge a silent run must reach to touch it, seconds.
EDGE_SECONDS = 0.1

_SILENCE_START = re.compile(r"silence_start:\s*(-?[0-9.]+)")
_SILENCE_END = re.compile(r"silence_end:\s*(-?[0-9.]+)")


def silence_filter(seconds: float = SILENCE_SECONDS) -> str:
    """The scan's filter: dead air below ``SILENCE_DB`` for ``seconds``."""
    return f"silencedetect=noise={SILENCE_DB:g}dB:d={seconds:g}"


def parse_silences(stderr_text: str, duration: float) -> tuple[Silence, ...]:
    """Every silent run silencedetect printed, in order.

    A start with no end runs to the end of the part, which is how an ffmpeg
    that does not report the end at end of file says it.
    """
    runs: list[Silence] = []
    start: float | None = None
    for line in (stderr_text or "").splitlines():
        if (found := _SILENCE_START.search(line)) is not None:
            start = max(0.0, float(found.group(1)))
        elif (found := _SILENCE_END.search(line)) is not None and start is not None:
            runs.append(Silence(start, min(duration, float(found.group(1)))))
            start = None
    if start is not None:
        runs.append(Silence(start, duration))
    return tuple(runs)


def plan_span(path: Path, duration: float, silences: Iterable[Silence]) -> PartSpan:
    """The part's kept span: dead air touching an edge is cut, the rest kept and named."""
    inpoint = outpoint = None
    inside: list[Silence] = []
    for run in silences:
        at_start = run.start <= EDGE_SECONDS
        at_end = run.end >= duration - EDGE_SECONDS
        if at_start and at_end:
            return PartSpan(path=path, duration=duration, left_out=True)
        if at_start:
            inpoint = run.end
        elif at_end:
            outpoint = run.start
        else:
            inside.append(run)
    return PartSpan(
        path=path, duration=duration, inpoint=inpoint, outpoint=outpoint, inside=tuple(inside)
    )


def whole_span(path: Path, duration: float) -> PartSpan:
    """A part joined byte for byte, as ``keep_silence`` asks."""
    return PartSpan(path=path, duration=duration)


# Dead air at the master's end, broken by short sounds (U1254)

#: The dead air that must stand on each side of a sound for it to be isolated,
#: seconds: longer than a pause a closing passage leaves between its notes.
TAIL_QUIET_SECONDS = 5.0
#: A sound this long or longer is not a bump, so the dead air ends at it, seconds.
TAIL_SOUND_SECONDS = 1.0


def find_tail(
    spans: Sequence[PartSpan], quiet: Callable[[PartSpan], Sequence[Silence]]
) -> Tail | None:
    """The dead air the master ends on, followed back through isolated short sounds.

    ``quiet`` reads one part's runs of ``TAIL_QUIET_SECONDS`` or more, and is
    asked from the last part back only as far as the dead air reaches. Dead air
    already cut from the last part's end counts towards ``SILENCE_SECONDS``, but
    the tail given is only what the master still holds.
    """
    kept = [span for span in spans if not span.left_out]
    if not kept:
        return None
    total = offset = edge = sum(span.kept_seconds for span in kept)
    for span in reversed(kept):
        offset -= span.kept_seconds
        begins = span.inpoint or 0.0
        for run in reversed(quiet(span)):
            start = offset + max(0.0, run.start - begins)
            end = offset + min(span.kept_seconds, run.end - begins)
            if end <= start:
                continue
            if edge - end >= TAIL_SOUND_SECONDS:
                break
            edge = start
        if edge - offset >= TAIL_SOUND_SECONDS:
            break
    last = kept[-1]
    already_cut = last.duration - last.outpoint if last.outpoint is not None else 0.0
    if edge >= total or total - edge + already_cut < SILENCE_SECONDS:
        return None
    return Tail(start=edge, end=total)


# The day it was recorded (U1254)

#: A date before this year is a recorder whose clock was never set.
EARLIEST_YEAR = 1990

_DAY = re.compile(r"\s*(\d{4})(?:[-_:/. ]?(\d{2})[-_:/. ]?(\d{2}))?(?!\d)")


def _today() -> date:
    return date.today()


def _known_day(day: date) -> bool:
    # A day ahead is a clock in another time zone; further is a clock set wrong.
    return day.year >= EARLIEST_YEAR and day <= _today() + timedelta(days=1)


def tagged_day(text: str) -> str | None:
    """A date tag as ``YYYY-MM-DD``, or its year alone, or None when it names no usable day."""
    found = _DAY.match(text or "")
    if found is None:
        return None
    year, month, day = found.groups()
    if month is not None:
        try:
            whole = date(int(year), int(month), int(day))
        except ValueError:
            pass
        else:
            return whole.isoformat() if _known_day(whole) else None
    return year if EARLIEST_YEAR <= int(year) <= _today().year else None


def recorded_on(path: Path, probe: SourceProbe, duration: float) -> Recorded | None:
    """The day the recording began: its own date tag, or else its file time, or None.

    A recorder's file time is when the part was finished, so the part's length is
    taken off it: a part running past midnight on 31 December began in the old year.
    """
    tagged = tagged_day(probe.date_tag)
    if tagged is not None:
        return Recorded(day=tagged, source="metadata")
    try:
        began = datetime.fromtimestamp(path.stat().st_mtime - duration).date()
    except (OSError, ValueError, OverflowError):
        return None
    return Recorded(day=began.isoformat(), source="file-time") if _known_day(began) else None


# The destination's room, read before any work (U1122)

#: FLAC's size as a fraction of the PCM it holds, by the master's bit depth,
#: on the high side of a live set so the estimate errs towards refusing.
FLAC_RATIO_16 = 0.65
FLAC_RATIO_24 = 0.75
#: The largest file each capped file system holds, bytes; FAT32 stops one byte
#: short of 4 GiB.
FILE_SIZE_CAPS: dict[str, int] = {
    name: (4 << 30) - 1 for name in ("vfat", "msdos", "fat", "fat32")
}


@dataclass(frozen=True, slots=True)
class Volume:
    """The file system a planned file lands on, as read before any work."""

    device: int
    free_bytes: int
    filesystem: str = ""

    @property
    def file_size_cap(self) -> int | None:
        return FILE_SIZE_CAPS.get(self.filesystem.lower())


VolumeReader = Callable[[Path], Volume]


def _existing(path: Path) -> Path:
    """The nearest directory at or above ``path`` that exists, resolved."""
    path = path.absolute()
    while not path.exists() and path.parent != path:
        path = path.parent
    return path.resolve()


def _unescape_mount(text: str) -> str:
    return re.sub(r"\\([0-7]{3})", lambda m: chr(int(m.group(1), 8)), text)


def _deepest(mounts: Iterable[tuple[str, str]], path: Path) -> str:
    """The file system type of the deepest mount point holding ``path``."""
    best, kind = -1, ""
    text = str(path)
    for point, fstype in mounts:
        inside = text == point or text.startswith(point.rstrip("/") + "/")
        if inside and len(point) > best:
            best, kind = len(point), fstype
    return kind


def _linux_mounts() -> list[tuple[str, str]]:
    mounts = []
    for line in Path("/proc/self/mountinfo").read_text(encoding="utf-8").splitlines():
        head, _, tail = line.partition(" - ")
        fields, rest = head.split(), tail.split()
        if len(fields) >= 5 and rest:
            mounts.append((_unescape_mount(fields[4]), rest[0]))
    return mounts


_DARWIN_MOUNT = re.compile(r"^.+? on (.+) \(([^,)]+)")


def _darwin_mounts() -> list[tuple[str, str]]:
    listed = subprocess.run(
        ["/sbin/mount"], capture_output=True, text=True, check=False, timeout=10
    )
    return [
        (found.group(1), found.group(2))
        for line in listed.stdout.splitlines()
        if (found := _DARWIN_MOUNT.match(line)) is not None
    ]


def filesystem_type(path: Path) -> str:
    """The type of the file system holding ``path``, or empty when it cannot be read."""
    try:
        mounts = _linux_mounts() if Path("/proc/self/mountinfo").is_file() else _darwin_mounts()
    except (OSError, ValueError, subprocess.SubprocessError):
        return ""
    return _deepest(mounts, path)


def read_volume(path: Path) -> Volume:
    """The device, free bytes and type of the file system ``path`` would land on."""
    existing = _existing(path)
    return Volume(
        device=os.stat(existing).st_dev, free_bytes=shutil.disk_usage(existing).free,
        filesystem=filesystem_type(existing),
    )


#: What a planned archive copy is called in a refusal.
ARCHIVE_COPY = "archive copy"


@dataclass(frozen=True, slots=True)
class PlannedFile:
    """One file the run will write, where, and how large it is expected to be."""

    what: str
    directory: Path
    size_bytes: int


def pcm_bytes(seconds: float, probe: SourceProbe, *, width: int) -> int:
    """The PCM bytes ``seconds`` of the source make at ``width`` bytes a sample."""
    return int(seconds * probe.sample_rate * (probe.channels or 2) * width)


def estimated_output_bytes(seconds: float, probe: SourceProbe) -> int:
    """The master's planned size: the source's PCM times FLAC's ratio at its depth."""
    if probe.is_16_bit:
        return int(pcm_bytes(seconds, probe, width=2) * FLAC_RATIO_16)
    return int(pcm_bytes(seconds, probe, width=3) * FLAC_RATIO_24)


def _mib(size: int) -> str:
    return f"{size / (1 << 20):,.0f} MiB"


#: What a room refusal promises when nothing has been done yet.
NOTHING_DONE = "nothing was archived and nothing was written"


def check_room(
    planned: Sequence[PlannedFile], volumes: VolumeReader, *, promise: str = NOTHING_DONE
) -> None:
    """Refuse when a planned file passes its file system's cap or a volume lacks room.

    Files on one device are summed, since the run holds them at once: the joined
    recording, the drift intermediate and the master coexist at the encode.
    """
    read = {}
    needed: dict[int, list[PlannedFile]] = {}
    for item in planned:
        volume = read.setdefault(item.directory, volumes(item.directory))
        cap = volume.file_size_cap
        if cap is not None and item.size_bytes > cap:
            raise MasteringRefused(
                Refusal.DESTINATION_TOO_SMALL,
                f"the {item.what} is estimated at {_mib(item.size_bytes)} and "
                f"{item.directory} is on {volume.filesystem}, which holds no file "
                f"over {_mib(cap)}. Pass --output-dir naming a folder on a volume "
                f"without that limit; {promise}.",
                path=item.directory,
            )
        needed.setdefault(volume.device, []).append(item)
    for device, items in needed.items():
        volume = next(v for v in read.values() if v.device == device)
        total = sum(item.size_bytes for item in items)
        if total > volume.free_bytes:
            listed = ", ".join(f"the {i.what} {_mib(i.size_bytes)}" for i in items)
            remedy = (
                "Pass --output-dir naming a folder on a volume with room, or free space there"
                if any(i.what != ARCHIVE_COPY for i in items)
                else "Free space there, since each part's archive copy is kept beside it"
            )
            raise MasteringRefused(
                Refusal.DESTINATION_TOO_SMALL,
                f"{items[0].directory} has {_mib(volume.free_bytes)} free and this "
                f"run needs about {_mib(total)} there ({listed}). {remedy}; "
                f"{promise}.",
                path=items[0].directory,
            )


# The master's length, read back (U1122)

#: How much shorter than its kept spans a master may be, seconds.
LENGTH_TOLERANCE = 0.1
#: Above this a fixed point source clipped, dBTP; a float one kept the peak.
CLIPPED_DBTP = 0.0
#: A loudness range drop beyond this is worth hearing, LU.
LRA_DROP_LU = 2.0


# The archive: copy first, verify, never trust a name


def digest(path: Path, *, chunk: int = 1 << 20) -> str:
    """A content hash, read in chunks so a multi-gigabyte set does not load."""
    hasher = hashlib.sha256()
    with path.open("rb") as handle:
        while True:
            block = handle.read(chunk)
            if not block:
                break
            hasher.update(block)
    return hasher.hexdigest()


def _holds(path: Path, want: str) -> bool:
    """Whether ``path`` is there, readable and holds exactly the content ``want`` names."""
    try:
        return digest(path) == want
    except OSError:
        return False


#: File systems whose clones share the original's blocks, as the mount table names them.
CLONING_FILESYSTEMS: tuple[str, ...] = ("apfs",)


def _clonefile() -> Callable[..., int] | None:
    """macOS's ``clonefile(2)``, or None on a system that has none."""
    if sys.platform != "darwin":
        return None
    try:
        call = ctypes.CDLL(None, use_errno=True).clonefile
    except (OSError, AttributeError):
        return None
    call.argtypes = (ctypes.c_char_p, ctypes.c_char_p, ctypes.c_uint32)
    call.restype = ctypes.c_int
    return call


def clone_file(source: Path, destination: Path) -> None:
    """Make ``destination`` a clone of ``source``, or raise the system's OSError.

    The call creates the destination and refuses one that exists, so it can
    never replace a file.
    """
    call = _clonefile()
    if call is None:
        raise OSError(errno.ENOTSUP, os.strerror(errno.ENOTSUP), str(destination))
    if call(os.fsencode(source), os.fsencode(destination), 0) != 0:
        code = ctypes.get_errno()
        raise OSError(code, os.strerror(code), str(destination))


def can_clone(source: Path, directory: Path, volumes: VolumeReader) -> bool:
    """Whether a clone of ``source`` in ``directory`` is known to work, read before any write.

    The system must have the call, and both ends must read as one device of a
    file system that clones. Anything unread is no.
    """
    if _clonefile() is None:
        return False
    ends = (volumes(source), volumes(directory))
    return ends[0].device == ends[1].device and all(
        end.filesystem.lower() in CLONING_FILESYSTEMS for end in ends
    )


def _cloned(source: Path, destination: Path, source_digest: str) -> bool:
    """Clone and verify; False with nothing left behind when there is no true clone."""
    try:
        clone_file(source, destination)
    except FileExistsError:
        # Put there since it was looked for, and not this run's to remove.
        return _holds(destination, source_digest)
    except OSError:
        destination.unlink(missing_ok=True)
        return False
    if _holds(destination, source_digest):
        return True
    destination.unlink(missing_ok=True)
    return False


def archive_source(
    source: Path, archive_dir: Path, *, before_copy: Callable[[], None] | None = None
) -> Path:
    """Clone or copy the source into the archive and prove the result is identical.

    A clone takes no space and no time where the file system makes one (U1254);
    a refused or wrong one is removed and a copy made, after ``before_copy``,
    which may refuse the room a copy takes.

    An entry already there under the same name is verified, not assumed:
    recorders name files by counter, so two sets called ``REC001.WAV`` is normal.
    """
    config.mkdir_mounted(archive_dir)
    destination = archive_dir / source.name
    source_digest = digest(source)

    if not os.path.lexists(destination) and _cloned(source, destination, source_digest):
        return destination
    if destination.exists():
        if digest(destination) == source_digest:
            return destination
        raise MasteringRefused(
            Refusal.ARCHIVE_HOLDS_A_DIFFERENT_RECORDING,
            f"{destination} already holds a different recording with this name. "
            f"Archiving over it would destroy the earlier one, and skipping the "
            f"copy would leave this recording unarchived while reporting it safe.",
            path=destination,
        )

    if before_copy is not None:
        before_copy()
    try:
        shutil.copy2(source, destination)
    except BaseException:
        # Half a copy under the archive's name would read as another recording.
        if not _holds(destination, source_digest):
            destination.unlink(missing_ok=True)
        raise
    if digest(destination) != source_digest:
        # Verified before proceeding: the rest of the run falls back on this copy.
        destination.unlink(missing_ok=True)
        raise MasteringRefused(
            Refusal.ARCHIVE_VERIFY_FAILED,
            f"the archived copy of {source.name} did not match the source, so the "
            f"safety copy this run depends on does not exist",
            path=destination,
        )
    return destination


# The run


def _check_source(path: Path) -> None:
    """Refuse a recording that is not there or is in a container this does not read."""
    if not path.is_file():
        raise MasteringRefused(Refusal.SOURCE_MISSING, f"no such recording: {path}", path=path)
    if path.suffix.lower() not in SOURCE_SUFFIXES:
        raise MasteringRefused(
            Refusal.SOURCE_UNSUPPORTED,
            f"{path.suffix!r} is not a container this reads; supported: "
            f"{', '.join(SOURCE_SUFFIXES)}",
            path=path,
        )


def output_exists_detail(target: Path) -> str:
    """The sentence an ``output-exists`` refusal carries, here and in the shell."""
    return (
        f"{target} already exists. Replacing it silently would discard a "
        f"master that may already have been kept, and the settings that "
        f"produced it are not recorded anywhere."
    )


def _output_exists(target: Path) -> MasteringRefused:
    return MasteringRefused(Refusal.OUTPUT_EXISTS, output_exists_detail(target), path=target)


def _resolve(*names: str, path: Path | None = None) -> list[str]:
    """Each binary's absolute path, in order, or ``encoder-missing``."""
    try:
        return [binaries.resolve(name) for name in names]
    except binaries.BinaryNotFound as exc:
        raise MasteringRefused(Refusal.ENCODER_MISSING, str(exc), path=path) from exc


def probe_source(source: Path, *, runner: Runner, ffprobe: str) -> SourceProbe:
    """Sample rate, sample format, length and size. Refuses rather than guessing."""
    command = Command(
        label="probe",
        argv=(
            ffprobe, "-v", "error", "-select_streams", "a:0",
            "-show_entries", "stream=sample_rate,sample_fmt,channels,codec_name"
            ":format=duration:format_tags=date",
            "-of", "default=noprint_wrappers=1:nokey=0", str(source),
        ),
    )
    result = runner(command)
    if result.returncode != 0:
        raise MasteringRefused(
            Refusal.ENCODER_FAILED,
            f"could not read the audio stream of {source.name}: "
            f"{result.stderr.strip()[-400:]}",
            path=source,
        )
    values = dict(line.split("=", 1) for line in result.stdout.splitlines() if "=" in line)
    try:
        rate = int(values["sample_rate"])
    except (KeyError, ValueError) as exc:
        raise MasteringRefused(
            Refusal.ENCODER_FAILED,
            f"{source.name} reported no usable sample rate, so the encode cannot "
            f"preserve it",
            path=source,
        ) from exc
    try:
        channels: int | None = int(values["channels"])
    except (KeyError, ValueError):
        channels = None
    return SourceProbe(
        sample_rate=rate, sample_fmt=values.get("sample_fmt", ""), size_bytes=source.stat().st_size,
        channels=channels, codec=values.get("codec_name", ""),
        duration=_as_float(values.get("duration")),
        # A FLAC's own key is printed in the case it was written in.
        date_tag=next((v for k, v in values.items() if k.casefold() == "tag:date"), ""),
    )


_DECODED_TIME = re.compile(r"time=(\d+):(\d{2}):(\d{2}(?:\.\d+)?)")


def _length(probe: SourceProbe, path: Path, *, runner: Runner, ffmpeg: str) -> float:
    """The part's length: the container's, or else one decode's, or a refusal.

    A FLAC written to a pipe carries no total, so its container has no length;
    decoding it reads the last timestamp ffmpeg prints, a second decode beside
    the dead air scan's. A part with no samples decodes to no timestamp at
    all and is refused with the unreadable one.
    """
    if probe.duration is not None and probe.duration >= 0:
        return probe.duration
    result = _run_or_refuse(
        runner,
        Command(
            label="length-read",
            argv=(ffmpeg, "-hide_banner", "-i", str(path), "-f", "null", "-"),
        ),
    )
    found = _DECODED_TIME.findall(result.stderr or "")
    if not found:
        raise MasteringRefused(
            Refusal.ENCODER_FAILED,
            f"{path.name} reported no usable length, and decoding it gave none, so "
            f"its dead air cannot be found and the master's length cannot be "
            f"checked against it; nothing was archived and nothing was written.",
            path=path,
        )
    hours, minutes, seconds = found[-1]
    return int(hours) * 3600 + int(minutes) * 60 + float(seconds)


def scan_span(
    path: Path, probe: SourceProbe, *, runner: Runner, ffmpeg: str, keep_silence: bool
) -> PartSpan:
    """One part's kept span, from one silencedetect pass over it (U1122)."""
    duration = _length(probe, path, runner=runner, ffmpeg=ffmpeg)
    if duration <= 0:
        # Nothing to join: an empty part is left out whatever was asked.
        return PartSpan(path=path, duration=0.0, left_out=True)
    if keep_silence:
        return whole_span(path, duration)
    runs = _scan(path, duration, "silence-scan", silence_filter(), runner=runner, ffmpeg=ffmpeg)
    return plan_span(path, duration, runs)


def _scan(
    path: Path, duration: float, label: str, detector: str, *, runner: Runner, ffmpeg: str
) -> tuple[Silence, ...]:
    """One decode of a part through ``detector``, and the silent runs it printed."""
    result = _run_or_refuse(
        runner,
        Command(
            label=label,
            argv=(
                ffmpeg, "-hide_banner", "-nostats", "-i", str(path),
                "-af", detector, "-f", "null", "-",
            ),
        ),
    )
    return parse_silences(result.stderr, duration)


def _all_left_out(spans: Sequence[PartSpan]) -> None:
    if spans and all(span.left_out for span in spans):
        raise MasteringRefused(
            Refusal.SOURCE_UNSUPPORTED,
            f"every part is dead air throughout (quieter than {SILENCE_DB:g} dB) or "
            f"empty, so there is nothing to master; nothing was archived and nothing "
            f"was written.",
            path=spans[0].path,
        )


def _planned_files(
    spans: Sequence[PartSpan], probe: SourceProbe, *, target: Path, scratch: Path,
    joined: bool, archives: Sequence[tuple[Path, int]],
) -> list[PlannedFile]:
    """Every file the run will write, where, and its estimated size."""
    kept = sum(span.kept_seconds for span in spans)
    planned = [PlannedFile(ARCHIVE_COPY, directory, size) for directory, size in archives]
    if joined:
        # A stream copy keeps the parts' own bytes a second, so it is their size pro rata.
        copied = sum(
            int(span.path.stat().st_size * span.kept_seconds / span.duration)
            for span in spans if span.duration > 0
        )
        planned.append(PlannedFile("joined recording", scratch, copied))
    width = 4 if probe.is_float else 3
    planned.append(PlannedFile("drift intermediate", scratch, pcm_bytes(kept, probe, width=width)))
    planned.append(PlannedFile("master", target.parent, estimated_output_bytes(kept, probe)))
    return planned


def _archives_owed(
    paths: Sequence[Path], archive_dir: Callable[[Path], Path], *, cloned: Iterable[Path] = ()
) -> list[tuple[Path, int]]:
    """The archive copies still to be made: an entry already there is verified, not copied.

    ``cloned`` are the parts whose archive is known to be a clone, which takes no space.
    """
    return [
        (archive_dir(p), p.stat().st_size) for p in paths
        if p not in cloned and not (archive_dir(p) / p.name).exists()
    ]


def master(
    source: Path | str, *, settings: Settings = DEFAULT_SETTINGS, output_dir: Path | None = None,
    archive: bool = True, archive_dir: Path | None = None, overwrite: bool = False,
    runner: Runner = subprocess_runner, workspace: Path | None = None,
    keep_silence: bool = False, volumes: VolumeReader | None = None, tell: Teller = untold,
) -> Report:
    """Master one recording. The source is opened read-only and never modified.

    The order is load-bearing: refuse, archive, then process, so a crash never
    leaves an intermediate without a verified copy. Dead air at either edge is
    cut by a stream copy into the workspace, as a split recording's join is.
    ``workspace`` holds the intermediates and defaults to the output directory,
    since a set is gigabytes and a small temp filesystem fails at the end of a
    long stage.
    """
    source = Path(source)
    _check_source(source)
    target = output_path(source, output_dir=output_dir)
    if target.exists() and not overwrite:
        raise _output_exists(target)
    ffmpeg, ffprobe = _resolve("ffmpeg", "ffprobe", path=source)
    where = archive_dir or (source.parent / ARCHIVE_DIRNAME)
    return _run(
        [source], target, ffmpeg=ffmpeg, ffprobe=ffprobe, settings=settings, runner=runner,
        workspace=workspace, keep_silence=keep_silence, volumes=volumes, tell=tell,
        archive_dir=(lambda _: where) if archive else None,
    )


def _run(
    paths: Sequence[Path], target: Path, *, ffmpeg: str, ffprobe: str, settings: Settings,
    runner: Runner, workspace: Path | None, keep_silence: bool, volumes: VolumeReader | None,
    archive_dir: Callable[[Path], Path] | None, tell: Teller,
) -> Report:
    """Probe, scan and check room for every part, archive each, then join and encode."""
    tell(Stage.READING)
    probes = [probe_source(p, runner=runner, ffprobe=ffprobe) for p in paths]
    _same_layout(paths, probes)
    spans = tuple(
        scan_span(p, probe, runner=runner, ffmpeg=ffmpeg, keep_silence=keep_silence)
        for p, probe in zip(paths, probes, strict=True)
    )
    _all_left_out(spans)
    joined = len(paths) > 1 or spans[0].cut
    scratch = workspace or target.parent
    reader = volumes or read_volume

    def room(cloned: Iterable[Path] = (), *, promise: str = NOTHING_DONE) -> None:
        owed = _archives_owed(paths, archive_dir, cloned=cloned) if archive_dir is not None else []
        check_room(
            _planned_files(spans, probes[0], target=target, scratch=scratch, joined=joined,
                           archives=owed),
            reader, promise=promise,
        )

    def copy_instead() -> None:
        # A clone counted as free was refused after all, so its copy needs room.
        room(promise="no master was written and the parts are unchanged")

    clones = tuple(
        p for p in paths if not (archive_dir(p) / p.name).exists()
        and can_clone(p, archive_dir(p), reader)
    ) if archive_dir is not None else ()
    room(clones)

    if archive_dir is not None:
        tell(Stage.ARCHIVING)
    archives = tuple(
        archive_source(p, archive_dir(p), before_copy=copy_instead if p in clones else None)
        for p in paths
    ) if archive_dir else ()
    recorded = recorded_on(paths[0], probes[0], spans[0].duration)
    tail = None
    if not keep_silence:
        tell(Stage.TAIL)
        tail = find_tail(spans, lambda span: _scan(
            span.path, span.duration, "tail-scan", silence_filter(TAIL_QUIET_SECONDS),
            runner=runner, ffmpeg=ffmpeg,
        ))
    kept = sum(span.kept_seconds for span in spans)
    config.mkdir_mounted(target.parent)
    config.mkdir_mounted(scratch)
    if not joined:
        report = _encode(paths[0], target, probes[0], ffmpeg=ffmpeg, settings=settings,
                         runner=runner, scratch=scratch, recorded=recorded, tell=tell)
    else:
        join_dir = Path(tempfile.mkdtemp(prefix=".cratekit-join-", dir=scratch))
        try:
            tell(Stage.JOINING)
            kept_parts = [span for span in spans if not span.left_out]
            source = concatenate(
                [span.path for span in kept_parts], join_dir / joined_name(paths),
                runner=runner, cuts=[(span.inpoint, span.outpoint) for span in kept_parts],
            )
            report = _encode(source, target, probes[0], ffmpeg=ffmpeg, settings=settings,
                             runner=runner, scratch=join_dir, recorded=recorded, tell=tell)
        finally:
            shutil.rmtree(join_dir, ignore_errors=True)
    master_seconds = _check_length(target, kept, runner=runner, ffprobe=ffprobe)
    return replace(
        report, source=paths[0], archived_to=archives[0] if archives else None,
        parts=tuple(paths) if len(paths) > 1 else (),
        archives=archives if len(paths) > 1 else (),
        spans=() if keep_silence else spans, kept_seconds=kept, master_seconds=master_seconds,
        source_bytes=sum(probe.size_bytes for probe in probes), recorded=recorded, tail=tail,
    )


def _same_layout(paths: Sequence[Path], probes: Sequence[SourceProbe]) -> None:
    """Refuse parts a stream copy would play at the wrong speed."""
    # Every field the stream copy depends on, not only the rate.
    shapes = {(p.sample_rate, p.sample_fmt, p.channels, p.codec) for p in probes}
    if len(shapes) > 1:
        described = "; ".join(
            f"{path.name} is {probe.sample_rate} Hz "
            f"{probe.codec or probe.sample_fmt or 'unknown format'}, "
            f"{probe.channels if probe.channels is not None else 'unknown'} channels"
            for path, probe in zip(paths, probes, strict=True)
        )
        raise MasteringRefused(
            Refusal.SOURCE_UNSUPPORTED,
            f"the parts do not share one audio layout ({described}). "
            f"A stream copy across them would play part of the set at the wrong "
            f"speed, and nothing is resampled without being asked; nothing was "
            f"archived and nothing was written.",
            path=paths[0],
        )


def _encode(
    source: Path, target: Path, probe: SourceProbe, *, ffmpeg: str, settings: Settings,
    runner: Runner, scratch: Path, recorded: Recorded | None, tell: Teller,
) -> Report:
    """Drift correct, measure, move by one gain and encode, then measure ``target``."""
    intermediate = scratch / f".{source.stem}.cratekit-drift.wav"
    # The drift filter starts from a gain of 1, so a float source's peak in its
    # first frame can leave the filter above full scale; 24 bits would clip it.
    drift_codec = "pcm_f32le" if probe.is_float else "pcm_s24le"
    try:
        tell(Stage.MEASURING)
        before = _measure(source, ffmpeg=ffmpeg, runner=runner)
        tell(Stage.LEVELLING)
        _run_or_refuse(
            runner,
            Command(
                label="drift-correction",
                argv=(
                    ffmpeg, "-v", "error", "-y", "-i", str(source),
                    "-af", drift_filter(settings),
                    # RF64 when needed: the intermediate of a long set passes
                    # 4 GiB, and a wrapped header truncates the master silently.
                    "-c:a", drift_codec, "-rf64", "auto", str(intermediate),
                ),
            ),
        )
        tell(Stage.MEASURING_LEVELLED)
        chosen = chosen_target(settings, _measure(intermediate, ffmpeg=ffmpeg, runner=runner))
        encoder, conversion, depth = encoder_args(probe)
        chain = f"{apply_filter(chosen.gain_db)},{conversion}"
        tell(Stage.ENCODING)
        _run_or_refuse(
            runner,
            Command(
                label="normalize-and-encode",
                argv=(
                    ffmpeg, "-hide_banner", "-nostats", "-y",
                    "-i", str(intermediate), "-af", chain,
                    # Always stated: a date the recorder got wrong is taken out.
                    *encoder, "-metadata", f"date={recorded.day if recorded else ''}",
                    str(target),
                ),
            ),
        )
    finally:
        # The intermediate is Cratekit's: left after a failure it fills the volume.
        intermediate.unlink(missing_ok=True)

    _wrote_or_refuse(target, "normalize-and-encode")
    tell(Stage.MEASURING_MASTER)
    after = _measure_master(target, ffmpeg=ffmpeg, runner=runner)
    return Report(
        source=source, output=target, archived_to=None, before=before, after=after,
        source_bytes=probe.size_bytes,
        output_bytes=target.stat().st_size if target.exists() else 0, bit_depth=depth,
        target=chosen,
        float_source=probe.is_float,
    )


def _check_length(target: Path, kept: float, *, runner: Runner, ffprobe: str) -> float:
    """The master's length, read back; a refusal when it is shorter than what was kept.

    Shorter by more than ``LENGTH_TOLERANCE``, or unreadable, is the truncation
    this guards against (a wrapped WAV header masters part of a set and
    reports the whole). The short master is this run's own file and is
    removed, so it is never kept as the set. Longer is reported and kept: a
    stream copy cuts at a packet, so a little dead air past a cut can stay,
    about a tenth of a second for a FLAC part.
    """
    result = _run_or_refuse(
        runner,
        Command(
            label="length-check",
            argv=(
                ffprobe, "-v", "error", "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=0", str(target),
            ),
        ),
    )
    values = dict(line.split("=", 1) for line in result.stdout.splitlines() if "=" in line)
    seconds = _as_float(values.get("duration"))
    if seconds is None or seconds < kept - LENGTH_TOLERANCE:
        target.unlink(missing_ok=True)
        read = "no length" if seconds is None else f"{seconds:.2f} s"
        raise MasteringRefused(
            Refusal.ENCODER_FAILED,
            f"the master read back {read} against {kept:.2f} s of recording kept, so "
            f"it is shorter than the set and was removed. The parts are unchanged and "
            f"archived; nothing else was lost.",
            path=target,
        )
    return seconds


def _measure(path: Path, *, ffmpeg: str, runner: Runner) -> Loudness:
    argv = (ffmpeg, "-hide_banner", "-nostats", "-i", str(path), "-af", measure_filter())
    result = _run_or_refuse(runner, Command(label="measure", argv=(*argv, "-f", "null", "-")))
    return parse_loudness(result)


def _measure_master(target: Path, *, ffmpeg: str, runner: Runner) -> Loudness:
    """The written master, measured; one that cannot be is removed and refused (U1253).

    Its recording measured, so a master that does not was not written as asked.
    The file is this run's own, so it is never kept as the master.
    """
    try:
        measured = _measure(target, ffmpeg=ffmpeg, runner=runner)
        _require_measured("written master", measured)
    except MasteringRefused:
        target.unlink(missing_ok=True)
        raise
    return measured


def _run_or_refuse(runner: Runner, command: Command) -> CommandResult:
    result = runner(command)
    if result.returncode != 0:
        raise MasteringRefused(
            Refusal.ENCODER_FAILED,
            f"the {command.label} stage failed on ffmpeg "
            f"{encoder_version(command.argv[0])}: {stderr_excerpt(result.stderr)}",
        )
    return result


def _wrote_or_refuse(target: Path, label: str) -> None:
    """A zero exit status is a CLAIM about the output, so check the output.

    The encoder is whatever ``CRATEKIT_BIN_FFMPEG`` or PATH names, and a stub or
    a build without FLAC can exit 0 and write nothing, which would otherwise be
    reported as a master saving every byte. An empty file counts as no file.
    """
    if not target.exists() or target.stat().st_size == 0:
        raise MasteringRefused(
            Refusal.ENCODER_FAILED,
            f"the {label} stage reported success and produced no output at "
            f"{target}. The source is unchanged and its archive is intact, so "
            f"nothing was lost; check that the encoder on PATH, or the one named "
            f"by CRATEKIT_BIN_FFMPEG, is a working ffmpeg with FLAC support.",
            path=target,
        )


def concatenate(
    parts: Sequence[Path | str], destination: Path | str, *, runner: Runner = subprocess_runner,
    cuts: Sequence[tuple[float | None, float | None]] | None = None,
) -> Path:
    """Join a recording a device split across several files into one source.

    A stream copy, not a re-encode, so there is no generation loss. The list file
    is written beside the destination, for the size reason the intermediate is.
    ``cuts`` gives each part an optional in and out point, in seconds, so dead
    air at a part's edge is left out of the copy (U1122).
    """
    ordered = [Path(p) for p in parts]
    missing = [p for p in ordered if not p.is_file()]
    if missing:
        raise MasteringRefused(
            Refusal.SOURCE_MISSING,
            f"cannot join: {', '.join(str(p) for p in missing)} not found",
        )
    points = list(cuts) if cuts is not None else [(None, None)] * len(ordered)
    destination = Path(destination)
    config.mkdir_mounted(destination.parent)
    listing = destination.parent / f".{destination.stem}.cratekit-parts.txt"
    # The concat demuxer reads single quoted paths and unescapes a doubled quote;
    # an apostrophe written raw silently truncates the entry.
    listing.write_text(
        "".join(
            f"file '{str(p.resolve()).replace(chr(39), chr(39) * 2)}'\n"
            + (f"inpoint {inpoint:.6f}\n" if inpoint is not None else "")
            + (f"outpoint {outpoint:.6f}\n" if outpoint is not None else "")
            for p, (inpoint, outpoint) in zip(ordered, points, strict=True)
        ),
        encoding="utf-8",
    )
    (ffmpeg,) = _resolve("ffmpeg")
    # A joined WAV is written as RF64 when it needs to be: a split recording is
    # long, and a plain header's 32 bit length wraps past 4 GiB, so the next
    # stage would master only part of the set and report it as the whole.
    container = ("-rf64", "auto") if destination.suffix.lower() == ".wav" else ()
    try:
        _run_or_refuse(
            runner,
            Command(
                label="join",
                argv=(
                    ffmpeg, "-v", "error", "-y", "-f", "concat", "-safe", "0",
                    "-i", str(listing), "-c", "copy", *container, str(destination),
                ),
            ),
        )
    finally:
        listing.unlink(missing_ok=True)
    _wrote_or_refuse(destination, "join")
    return destination


def master_parts(
    parts: Sequence[Path | str], *, settings: Settings = DEFAULT_SETTINGS,
    output_dir: Path | None = None, overwrite: bool = False, runner: Runner = subprocess_runner,
    workspace: Path | None = None, keep_silence: bool = False, volumes: VolumeReader | None = None,
    tell: Teller = untold,
) -> Report:
    """Master a recording a player split into several files, as one set.

    One part is :func:`master` alone. Parts join in the order given, never
    sorted (``REC10`` sorts before ``REC2``). Every refusal decidable by reading,
    a probe and a dead air scan of every part and the destination's room
    included, comes before the first write: a stream copy across layouts does
    not fail, it plays at the wrong speed. Each part is archived beside itself;
    the join is written in a fresh private directory.
    """
    paths = [Path(p) for p in parts]
    if not paths:
        raise MasteringRefused(Refusal.SOURCE_MISSING, "no recording was named")
    if len(paths) == 1:
        return master(
            paths[0], settings=settings, output_dir=output_dir, overwrite=overwrite,
            runner=runner, workspace=workspace, keep_silence=keep_silence, volumes=volumes,
            tell=tell,
        )

    for path in paths:
        _check_source(path)
    seen: dict[Path, Path] = {}
    for path in paths:
        key = path.resolve()
        if key in seen:
            raise MasteringRefused(
                Refusal.SOURCE_UNSUPPORTED,
                f"{path} is named twice. Joining it twice would repeat that part "
                f"of the set in the master; name each part once, in order.",
                path=path,
            )
        seen[key] = path
    containers = sorted({p.suffix.lower() for p in paths})
    if len(containers) > 1:
        raise MasteringRefused(
            Refusal.SOURCE_UNSUPPORTED,
            f"the parts are in different containers ({', '.join(containers)}). "
            f"They are joined by stream copy, which cannot put one container's "
            f"audio into another; convert them to one container first.",
            path=paths[0],
        )

    target = planned_output(paths, output_dir=output_dir)
    if target.exists() and not overwrite:
        raise _output_exists(target)
    ffmpeg, ffprobe = _resolve("ffmpeg", "ffprobe", path=paths[0])
    return _run(
        paths, target, ffmpeg=ffmpeg, ffprobe=ffprobe, settings=settings, runner=runner,
        workspace=workspace, keep_silence=keep_silence, volumes=volumes, tell=tell,
        archive_dir=lambda p: p.parent / ARCHIVE_DIRNAME,
    )


# Structured output (R32)

PAYLOAD_VERSION = 1


def _loudness_payload(loudness: Loudness) -> dict:
    return {
        "integrated_lufs": loudness.integrated_lufs,
        "loudness_range": loudness.loudness_range,
        "true_peak_db": loudness.true_peak_db,
    }


def _float_peaks(peak: float) -> str:
    """The sentence for a float source over full scale.

    It vouches for the file alone: a mixer may have clipped before it.
    """
    return (
        f"the recording peaks at {peak:+.2f} dBTP, above full scale: it is saved in "
        f"float, which keeps peaks that high instead of cutting them off"
    )


def notices(report: Report) -> list[dict[str, str]]:
    """What a person should hear in the result, each a code and a sentence (U1122).

    A fixed point source over full scale clipped and cannot be repaired by
    mastering, while a float one kept its peaks (U1252); a loudness range that
    fell by more than ``LRA_DROP_LU`` means the drift stage flattened the set,
    and a longer window flattens it less. A target one constant gain cannot
    reach is lowered, and the level used is said (U1251). A written master that
    measures over its ceiling is kept, and said (U1253).
    """
    found = []
    target = report.target
    if target is not None and target.lowered:
        found.append({
            "code": "loudness-lowered",
            "message": (
                f"the master is at {target.used_lufs:g} LUFS, not the "
                f"{target.asked_lufs:g} asked for: the levelled recording peaks at "
                f"{target.peak_db:+.2f} dBTP, so that is as loud as one constant gain "
                f"({target.gain_db:+.2f} dB) goes under the {target.ceiling_db:g} dBTP "
                f"ceiling, and any louder would compress the set"
            ),
        })
    written = report.after.true_peak_db
    if target is not None and written is not None and written > target.ceiling_db:
        found.append({
            "code": "master-over-ceiling",
            "message": (
                f"the written master peaks at {written:+.2f} dBTP, over the "
                f"{target.ceiling_db:g} dBTP ceiling it was made for: a player or a "
                f"lossy copy may clip it, so master again at a lower --lufs"
            ),
        })
    peak = report.before.true_peak_db
    # To the two decimals it is said in: a tone at full scale reads a hair over.
    if peak is not None:
        peak = round(peak, 2)
    if peak is not None and peak > CLIPPED_DBTP and report.float_source:
        found.append({"code": "float-peaks-kept", "message": _float_peaks(peak)})
    elif peak is not None and peak > CLIPPED_DBTP:
        found.append({
            "code": "source-clipped",
            "message": (
                f"the recording peaks at {peak:+.2f} dBTP, above full scale: it "
                f"clipped when it was recorded, and mastering cannot undo that"
            ),
        })
    before, after = report.before.loudness_range, report.after.loudness_range
    if before is not None and after is not None and before - after > LRA_DROP_LU:
        found.append({
            "code": "loudness-range-dropped",
            "message": (
                f"the loudness range fell from {before:.2f} LU to {after:.2f} LU, "
                f"a drop of {before - after:.2f} LU; a higher drift window keeps "
                f"more of the set's dynamics"
            ),
        })
    return found


def _target_payload(target: Target | None) -> dict | None:
    if target is None:
        return None
    return {
        "asked_lufs": target.asked_lufs, "used_lufs": target.used_lufs,
        "gain_db": round(target.gain_db, 2),
    }


def _span_payload(span: PartSpan) -> dict:
    return {
        "part": str(span.path), "duration_seconds": round(span.duration, 3),
        "kept_seconds": round(span.kept_seconds, 3), "left_out": span.left_out,
        "cut_before": round(span.inpoint, 3) if span.inpoint is not None else None,
        "cut_after": round(span.outpoint, 3) if span.outpoint is not None else None,
        "silence_kept": [
            {"start": round(run.start, 3), "seconds": round(run.seconds, 3)}
            for run in span.inside
        ],
    }


def as_payload(report: Report) -> dict:
    """The report as plain data; ``parts`` and ``archives`` only for a joined run."""
    payload = {
        "payload_version": PAYLOAD_VERSION, "source": str(report.source),
        "output": str(report.output),
        "archived_to": str(report.archived_to) if report.archived_to else None,
        "bit_depth": report.bit_depth,
        "before": _loudness_payload(report.before), "after": _loudness_payload(report.after),
        "target": _target_payload(report.target),
        "source_bytes": report.source_bytes, "output_bytes": report.output_bytes,
        "size_reduction": round(report.size_reduction, 6),
        "length": {
            "kept_seconds": _rounded(report.kept_seconds),
            "master_seconds": _rounded(report.master_seconds),
        },
        "silence": [_span_payload(span) for span in report.spans],
        "recorded": {"date": report.recorded.day, "from": report.recorded.source}
        if report.recorded else None,
        "tail": {
            "start": round(report.tail.start, 3), "cut_at": report.tail.cue,
            "seconds": round(report.tail.end - report.tail.start, 3),
        } if report.tail else None,
        "notices": notices(report),
    }
    if report.parts:
        payload["parts"] = [str(p) for p in report.parts]
        payload["archives"] = [str(p) for p in report.archives]
    return payload


def _rounded(seconds: float | None) -> float | None:
    return round(seconds, 3) if seconds is not None else None


__all__ = [
    "ARCHIVE_DIRNAME", "DEFAULT_SETTINGS", "DRIFT_WINDOW_RANGE", "JOINED_SUFFIX", "LUFS_RANGE",
    "OUTPUT_SUFFIX", "PAYLOAD_VERSION", "PEAK_MARGIN_DB", "SILENCE_DB", "SILENCE_SECONDS",
    "SOURCE_SUFFIXES",
    "Command", "CommandResult", "Loudness", "MasteringRefused", "PartSpan", "PlannedFile",
    "Recorded", "Refusal", "Report", "Settings", "Silence", "SourceProbe", "Stage", "Tail",
    "Target", "Volume",
    "apply_filter", "archive_source", "as_payload", "can_clone", "check_room", "chosen_target",
    "clone_file", "concatenate", "digest",
    "drift_filter", "encoder_args", "estimated_output_bytes", "filesystem_type", "find_tail",
    "flac_block_size", "joined_name", "master", "master_parts", "measure_filter", "notices",
    "output_exists_detail", "output_path", "parse_loudness", "parse_silences", "plan_span", "planned_output", "probe_source", "read_volume",
    "recorded_on", "tagged_day",
    "scan_span", "silence_filter", "subprocess_runner", "untold",
]
