"""A short clip and a cover for each track, cut on the Mac and kept off the DJ volume (U988).

Decision 1 on the swipe app's idea (#1148): the volume is needed when clips are
cut, never while anyone swipes. :func:`cut` takes one source file to a clip of
``clip_start.CLIP_SECONDS`` (45 seconds since U1049) a phone's browser plays and a phone sized cover, in a folder this
module owns; :func:`cut_all` walks rows and keeps an index beside the clips,
written after every track, so a run that stops resumes where it left off and a
second run cuts nothing.

THE SOURCE IS READ AND NEVER CHANGED. ffmpeg reads it twice, once to place the
clip and once to cut it, and art reads its pictures; nothing is opened for
writing anywhere but the cache folder, and no part file is made beside it.

THE CLIP CARRIES NO TEMPO AND NO TAGS, by CLAUDE.md's beat grid rule: the
encode copies no metadata and no chapters, takes the audio stream alone and is
bit exact, so not even an encoder name is written. The placement is U987's
:func:`cratekit.swipe.clip_start.clip_start`, energy only.

The decode for the placement goes through ffmpeg here rather than
``analysis.decode``, whose reader needs librosa from the analysis extras; this
verb needs ffmpeg for its encode anyway, and numpy, which the core carries.

Layer: modules. numpy is imported inside the functions.
"""

from __future__ import annotations

import contextlib
import fcntl
import hashlib
import json
import os
import re
import subprocess
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from cratekit.core import art, binaries, config
from cratekit.swipe import clip_start as placement

#: The binary that decodes and encodes.
ENCODER = "ffmpeg"
#: The inventory key of the cache, an installation directory (``core.state_files``).
STATE_KEY = "swipe_clips"

#: The rate the placement reads the audio at. Its lowest band edge is 150 Hz
#: and its frames half a second, so a low rate loses nothing it reads.
PLACE_RATE = 11025
#: The clip as a phone plays it: AAC in MP4, which iPhone Safari plays, at a
#: modest bitrate, stereo at the common rate.
CLIP_SUFFIX = ".m4a"
CLIP_CODEC = "aac"
CLIP_BITRATE = "96k"
CLIP_RATE = 44100
CLIP_CHANNELS = 2
#: The fade at each end, in seconds, so a clip never starts or stops on a click.
FADE_SECONDS = 0.5
#: The cover as a phone shows it: a square JPEG this many pixels on an edge,
#: no larger than this many bytes.
COVER_SUFFIX = ".jpg"
COVER_EDGE = 600
COVER_MAX_BYTES = 200_000

#: The index beside the clips, and the shape it carries.
INDEX_NAME = "index.json"
INDEX_FORMAT = 1
#: What an unfinished write carries until it is put in place.
PART_SUFFIX = ".part"
#: How long one decode or encode may take before the file is called undecodable.
TIMEOUT_SECONDS = 600

#: The decoders ffmpeg's MP4 and FLAC readers give a cover image; a complaint
#: from one says nothing about the audio.
_COVER_DECODERS = ("mjpeg", "png", "bmp")
#: A row identifier used as a file name as it is; anything else is digested.
_PLAIN_ROW = re.compile(r"[0-9A-Za-z_-]{1,64}")


#: The suffix of the lock one cutter holds on a library's cache while it cuts
#: (U1040), so a landing's or a night's cut never shares part files or an index
#: with a hand run. Beside the cache folder, never in it, so the folder holds
#: only what the index names.
LOCK_SUFFIX = ".cutting"


class CacheBusy(RuntimeError):
    """Another cutter holds this library's cache; nothing was cut."""


@contextlib.contextmanager
def holding(
    folder: Path, *, wait: bool = True, say: Callable[[str], None] | None = None
):
    """Hold the cache's cutting lock for the body, waiting for it unless told not to.

    An advisory lock on a file beside the cache folder, released by the kernel
    when the holder exits however it ends, so a killed cutter never leaves it
    held. A wait is said first, so it never reads as a hang.
    """
    config.mkdir_private(folder)
    with open(folder.with_name(folder.name + LOCK_SUFFIX), "a") as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            if not wait:
                raise CacheBusy("another cut of the clips is running") from None
            if say is not None:
                say("swipe clips: waiting for another cut of the clips to finish")
            fcntl.flock(handle, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)


class ClipFailed(RuntimeError):
    """ffmpeg could not decode or encode one source; the walk goes on."""


@dataclass(frozen=True, slots=True)
class Source:
    """One row asked for, and its file on this machine, or None when none resolves."""

    row: str
    path: Path | None


@dataclass(frozen=True, slots=True)
class Cut:
    """What one cut made: where the clip starts in the source, its length and rule,
    and the clip's and cover's file names in the folder, the cover None when the
    source holds no picture that decodes."""

    start: float
    length: float
    rule: str
    clip: str
    cover: str | None


@dataclass
class Report:
    """What a walk did, row by row, in the order asked."""

    cut: list[str] = field(default_factory=list)
    current: list[str] = field(default_factory=list)
    no_cover: list[str] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)
    failed: list[tuple[str, str]] = field(default_factory=list)


def library_key(root: Path | str, volume_id: str) -> str:
    """The folder one library's clips live in under the cache: a digest of its
    volume's identity and its root, so two libraries never share a clip and a
    fork, on another volume, never reads the source's."""
    text = f"{volume_id}\0{Path(root)}"
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def cache_dir(root: Path | str, volume_id: str) -> Path:
    """This library's clip folder, in the installation's state. Creates nothing."""
    return config.state_path(STATE_KEY) / library_key(root, volume_id)


def stem(row: str) -> str:
    """The file name a row's clip and cover share: the row itself when it is a
    plain identifier, as rekordbox's are, else its digest."""
    if _PLAIN_ROW.fullmatch(row):
        return row
    return "r" + hashlib.sha256(row.encode("utf-8")).hexdigest()[:24]


def fingerprint(path: Path) -> tuple[int, int]:
    """The source's size and modification time: a replaced file differs, and
    reading it needs no more than a stat."""
    found = path.stat()
    return found.st_size, found.st_mtime_ns


# ffmpeg.


def _faults(stderr: bytes) -> str:
    """What ffmpeg said, less the lines its cover image decoders said."""
    text = stderr.decode("utf-8", "replace")
    kept = [
        line
        for line in text.strip().splitlines()
        if line.strip() and not line.startswith(tuple(f"[{name} @ " for name in _COVER_DECODERS))
    ]
    return "\n".join(kept)


def _run(argv: Sequence[str], what: str) -> bytes:
    """Run one ffmpeg command and answer its standard output, or :class:`ClipFailed`.

    Any error it prints about the audio fails it, whatever the exit code, so a
    damaged file never yields the part before the damage.
    """
    try:
        done = subprocess.run(
            list(argv), capture_output=True, timeout=TIMEOUT_SECONDS,
            env=binaries.subprocess_env(), check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ClipFailed(f"{ENCODER} did not finish the {what}: {exc}") from exc
    said = _faults(done.stderr)
    if done.returncode != 0 or said:
        raise ClipFailed(f"{ENCODER} could not {what} the file: {said[-300:]}")
    return done.stdout


def decode(source: Path, ffmpeg: str) -> Any:
    """The source's first audio stream, mono at :data:`PLACE_RATE`, as float32."""
    import numpy as np

    raw = _run(
        [
            ffmpeg, "-nostdin", "-hide_banner", "-v", "error", "-xerror",
            "-i", f"file:{source}", "-map", "0:a:0", "-vn",
            "-ac", "1", "-ar", str(PLACE_RATE), "-f", "f32le", "-",
        ],
        "decode",
    )
    samples = np.frombuffer(raw, dtype="<f4", count=len(raw) // 4)
    if samples.size == 0:
        raise ClipFailed(f"{ENCODER} decoded no samples")
    return samples


def encode_argv(source: Path, target: Path, start: float, length: float, ffmpeg: str) -> list[str]:
    """The encode of one clip: the window read from the source, faded at each
    end, with no metadata, chapters, picture or encoder name carried over."""
    fade = min(FADE_SECONDS, length / 2)
    fades = (
        f"afade=t=in:st=0:d={fade:.3f},"
        f"afade=t=out:st={max(0.0, length - fade):.3f}:d={fade:.3f}"
    )
    return [
        ffmpeg, "-nostdin", "-hide_banner", "-v", "error", "-y",
        "-ss", f"{start:.3f}", "-t", f"{length:.3f}", "-i", f"file:{source}",
        "-map", "0:a:0", "-vn", "-sn", "-dn",
        "-map_metadata", "-1", "-map_chapters", "-1",
        "-fflags", "+bitexact", "-flags:a", "+bitexact",
        "-af", fades,
        "-ac", str(CLIP_CHANNELS), "-ar", str(CLIP_RATE),
        "-c:a", CLIP_CODEC, "-b:a", CLIP_BITRATE,
        "-movflags", "+faststart", "-f", "mp4", str(target),
    ]


def _put(part: Path, final: Path) -> None:
    """Put a finished part file in place, atomically within the folder."""
    os.replace(part, final)


def front_cover(source: Path) -> bytes | None:
    """The source's cover as a phone sized JPEG, or None when it holds none.

    The first picture that decodes: ``art.read_pictures`` does not carry a
    picture's type, and a file's first picture is its front cover in what
    every tagger writes. A container art cannot read, or a picture that will
    not encode, is a track with no cover, never a failed clip.
    """
    try:
        pictures = art.read_pictures(source)
    except (art.UnreadableFile, ValueError):
        return None
    for picture in pictures:
        if not picture.decoded:
            continue
        try:
            return art.to_cdj_jpeg_remembered(
                picture.data, size=COVER_EDGE, max_bytes=COVER_MAX_BYTES
            ).data
        except art.ArtError:
            return None
    return None


def cut(source: Path, folder: Path, name: str, *, ffmpeg: str) -> Cut:
    """Cut one source into ``folder``: ``name`` plus the clip's suffix, and the
    cover's when it has one. Raises :class:`ClipFailed` when ffmpeg cannot.

    Each file is written under a part name in ``folder`` and put in place
    whole, so a stopped run never leaves a clip that reads as finished.
    """
    samples = decode(source, ffmpeg)
    placed = placement.clip_start(samples, PLACE_RATE)
    clip = name + CLIP_SUFFIX
    part = folder / (clip + PART_SUFFIX)
    try:
        _run(encode_argv(source, part, placed.start, placed.length, ffmpeg), "encode")
        if not part.is_file() or part.stat().st_size == 0:
            raise ClipFailed(f"{ENCODER} wrote no clip")
        _put(part, folder / clip)
    finally:
        part.unlink(missing_ok=True)
    cover_name: str | None = None
    jpeg = front_cover(source)
    if jpeg is not None:
        cover_name = name + COVER_SUFFIX
        cover_part = folder / (cover_name + PART_SUFFIX)
        cover_part.write_bytes(jpeg)
        _put(cover_part, folder / cover_name)
    else:
        (folder / (name + COVER_SUFFIX)).unlink(missing_ok=True)
    return Cut(placed.start, placed.length, placed.rule, clip, cover_name)


# The index.


def _unusable(why: str) -> Exception:
    return ValueError(why)


def read_index(folder: Path) -> dict[str, dict[str, Any]]:
    """Each row's entry, by row. A missing or unreadable index is empty, which
    costs a rerun its skips and nothing else."""
    try:
        found = config.read_json_map(folder / INDEX_NAME, _unusable)
    except (OSError, ValueError):
        return {}
    if not found or found.get("format") != INDEX_FORMAT:
        return {}
    clips = found.get("clips")
    if not isinstance(clips, Mapping):
        return {}
    return {str(row): dict(entry) for row, entry in clips.items() if isinstance(entry, Mapping)}


def write_index(folder: Path, entries: Mapping[str, Mapping[str, Any]]) -> None:
    """Write the index whole, atomically."""
    document = {"format": INDEX_FORMAT, "clips": {row: dict(entries[row]) for row in sorted(entries)}}
    payload = json.dumps(document, indent=1, sort_keys=True).encode("utf-8")
    config.atomic_write_bytes(payload, folder / INDEX_NAME)


def is_current(entry: Mapping[str, Any] | None, source: Path, folder: Path) -> bool:
    """Whether the row's clip was cut from this very file and is still here.

    A different size or modification time is a replaced file, cut again.
    """
    if not entry:
        return False
    size, mtime = fingerprint(source)
    if entry.get("size") != size or entry.get("mtime_ns") != mtime:
        return False
    clip = entry.get("clip")
    if not isinstance(clip, str) or not (folder / clip).is_file():
        return False
    cover = entry.get("cover")
    return cover is None or (isinstance(cover, str) and (folder / cover).is_file())


def is_short(entry: Mapping[str, Any] | None) -> bool:
    """Whether the row's clip was cut shorter than a clip is cut now (U1049): a
    thirty second clip from before the length was raised. A whole track shorter
    than a clip is as long as it will ever be, so it is never short."""
    if not entry or entry.get("rule") == placement.RULE_WHOLE:
        return False
    length = entry.get("length")
    return isinstance(length, int | float) and length < placement.CLIP_SECONDS - 0.5


def cut_all(
    sources: Iterable[Source],
    folder: Path,
    *,
    ffmpeg: str,
    say: Callable[[str], None] | None = None,
    wait: bool = True,
    recut: bool = False,
) -> Report:
    """Cut every source with no current clip, writing the index after each.

    A file that will not decode is reported and passed over; a row whose file
    is not here is listed as missing. Nothing but ``folder`` is written. The
    cache's cutting lock is held throughout and the index is read under it;
    ``wait`` False raises :class:`CacheBusy` rather than wait for another cutter.
    ``recut`` cuts again a current clip cut shorter than a clip is cut now
    (:func:`is_short`); without it such a clip is kept and served (U1049).
    """
    with holding(folder, wait=wait, say=say):
        return _cut_all(sources, folder, ffmpeg=ffmpeg, say=say, recut=recut)


def _cut_all(
    sources: Iterable[Source],
    folder: Path,
    *,
    ffmpeg: str,
    say: Callable[[str], None] | None,
    recut: bool = False,
) -> Report:
    entries = read_index(folder)
    report = Report()
    for source in sources:
        if source.path is None or not source.path.is_file():
            report.missing.append(source.row)
            continue
        entry = entries.get(source.row)
        current = is_current(entry, source.path, folder)
        if current and not (recut and is_short(entry)):
            report.current.append(source.row)
            if entry and entry.get("cover") is None:
                report.no_cover.append(source.row)
            continue
        before = fingerprint(source.path)
        try:
            made = cut(source.path, folder, stem(source.row), ffmpeg=ffmpeg)
        except ClipFailed as exc:
            # A recut that fails keeps the shorter clip: it is this very file's.
            dropped = " Its earlier clip, of the file as it was, is removed." if entry and not current else ""
            report.failed.append((source.row, f"{exc}{dropped}"))
            if entry is not None and not current:
                # A CLIP OF THE FILE THAT WAS THERE BEFORE is not this file's:
                # the row loses it rather than keep playing the old audio.
                _forget(folder, entries, source.row)
            if say is not None:
                say(f"swipe clips: {source.row} could not be cut: {exc}")
            continue
        size, mtime = before
        entries[source.row] = {
            "size": size, "mtime_ns": mtime, "start": round(made.start, 3),
            "length": round(made.length, 3), "rule": made.rule,
            "clip": made.clip, "cover": made.cover,
        }
        write_index(folder, entries)
        report.cut.append(source.row)
        if made.cover is None:
            report.no_cover.append(source.row)
        if say is not None:
            say(f"swipe clips: cut {source.row} ({made.rule}, from {made.start:.1f} s)")
    return report


def _drop_files(folder: Path, entry: Mapping[str, Any]) -> None:
    """Remove the clip and cover an index entry names, each only by a plain name."""
    for name in (entry.get("clip"), entry.get("cover")):
        if isinstance(name, str) and name and "/" not in name and name not in (".", ".."):
            (folder / name).unlink(missing_ok=True)


def _forget(folder: Path, entries: dict[str, dict[str, Any]], row: str) -> None:
    """Take one row out of the index and remove its files, the index written first."""
    entry = entries.pop(row)
    write_index(folder, entries)
    _drop_files(folder, entry)


def _size(path: Path) -> int:
    try:
        return path.stat().st_size
    except OSError:
        return 0


def status(folder: Path) -> dict[str, int]:
    """Counts and sizes, read from the index and a stat of each file."""
    entries = read_index(folder)
    clip_bytes = cover_bytes = covers = 0
    for entry in entries.values():
        clip_bytes += _size(folder / str(entry.get("clip")))
        cover = entry.get("cover")
        if isinstance(cover, str):
            covers += 1
            cover_bytes += _size(folder / cover)
    return {
        "clips": len(entries),
        "covers": covers,
        "no_cover": len(entries) - covers,
        "clip_bytes": clip_bytes,
        "cover_bytes": cover_bytes,
        # Clips cut shorter than clips are cut now, which ``--recut`` cuts again (U1049).
        "short": sum(1 for entry in entries.values() if is_short(entry)),
    }


def prune(folder: Path, live: Iterable[str]) -> list[str]:
    """Remove the clip and cover of every row no longer live, and its entry.

    Only rows the index names and ``live`` does not; a row still in the
    library keeps its clip whether or not it was asked for today.
    """
    with holding(folder):
        return _prune(folder, live)


def _prune(folder: Path, live: Iterable[str]) -> list[str]:
    entries = read_index(folder)
    kept = set(live)
    gone = sorted(row for row in entries if row not in kept)
    dropped = [entries.pop(row) for row in gone]
    if gone:
        write_index(folder, entries)
    for entry in dropped:
        _drop_files(folder, entry)
    return gone


__all__ = [
    "CLIP_SUFFIX", "COVER_SUFFIX", "CacheBusy", "ClipFailed", "Cut", "Report", "Source", "cache_dir",
    "cut", "cut_all", "decode", "encode_argv", "fingerprint", "front_cover", "is_current", "is_short",
    "holding", "library_key", "prune", "read_index", "status", "stem", "write_index",
]
