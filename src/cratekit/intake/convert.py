"""The last resort: a staged file rekordbox cannot export is converted at landing (U1077).

Phillip's decision of 2026-12-07: "if a file must be converted because there is
no other option, convert it." A Tidal download has an option, the CD quality
stream, which ``acquire/vendored.py`` takes; a Bandcamp purchase, a set or a hand
dropped file has none. So before ``intake land`` plans its folder, each staged
FLAC, WAV or AIFF file at a rate rekordbox does not export is resampled, 24 bit,
to the highest exportable rate below its own (96 kHz from 176.4 or 192, 48 from
88.2), or to 44.1 kHz when it is below that, with the filter run by hand on the
eleven library files of 2026-12-07.

The container is kept: a FLAC stays FLAC, a WAV a WAV, an AIFF an AIFF, so the
tag block is copied whole, every tag and picture, and read back equal. ALAC is
not converted. The converted file must read at the new rate, 24 bit, within a
millisecond of the original's length and with the original's tags, or it is
discarded. Only then does the original move to ``converted originals`` beside
the staged files, never into the library, and the converted file take its name.
A file that cannot be probed or converted is left exactly as it was, and the
landing holds it with a remedy while the rest of the batch lands.

Layer: modules.
"""

from __future__ import annotations

import os
import subprocess
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

from cratekit.acquire import export_rates
from cratekit.core import binaries, config

#: Where a converted file's original is kept, a folder in the staging folder that
#: no landing lists, since a landing takes files and never folders.
ORIGINALS_DIRNAME = "converted originals"

#: The filter of 2026-12-07's conversion by hand (the installed ffmpeg has no soxr).
RESAMPLER = "aresample=filter_size=256:phase_shift=20:cutoff=0.97:dither_method=triangular"

#: Each container converted, to its 24 bit encoder arguments. ALAC is absent.
ENCODERS: dict[str, tuple[str, ...]] = {
    ".flac": ("-c:a", "flac", "-sample_fmt", "s32", "-bits_per_raw_sample", "24"),
    ".wav": ("-c:a", "pcm_s24le"),
    ".aif": ("-c:a", "pcm_s24be"),
    ".aiff": ("-c:a", "pcm_s24be"),
}

#: The bit depth every converted file is written at.
BITS = 24

#: The most a converted file's length may differ from its original's, in seconds.
LENGTH_TOLERANCE_S = 0.001

#: The warning codes a landing names a conversion and a failed one under.
CONVERTED_WARNING = "intake-converted"
NOT_CONVERTED_WARNING = "intake-not-converted"

#: How long one conversion may run, in seconds, before it is given up.
TIMEOUT_S = 600.0


@dataclass(frozen=True, slots=True)
class Converted:
    """One staged file converted in place, its original kept beside staging."""

    name: str
    from_rate: int
    to_rate: int
    original: Path

    def to_json(self) -> dict[str, object]:
        return {
            "file": self.name, "from_rate": self.from_rate, "to_rate": self.to_rate,
            "original": str(self.original),
        }

    def sentence(self) -> str:
        return (
            f"{self.name} was converted from {export_rates.khz(self.from_rate)} to "
            f"{export_rates.khz(self.to_rate)}, {BITS} bit, since rekordbox exports no file "
            f"at its rate and it had no other copy to take; its tags and pictures are "
            f"kept, and the original is at {self.original}"
        )


@dataclass(frozen=True, slots=True)
class NotConverted:
    """One staged file left as it was, and why; the landing holds it."""

    name: str
    why: str

    def to_json(self) -> dict[str, object]:
        return {"file": self.name, "why": self.why}

    def sentence(self) -> str:
        return f"{self.name} was not converted: {self.why}"


@dataclass(frozen=True, slots=True)
class Conversions:
    """What :func:`convert_folder` did to one staging folder."""

    converted: tuple[Converted, ...] = ()
    failed: tuple[NotConverted, ...] = ()

    def warnings(self) -> list[dict[str, str]]:
        """One warning per file converted or left, for the landing's report."""
        return [
            *({"code": CONVERTED_WARNING, "message": one.sentence()} for one in self.converted),
            *({"code": NOT_CONVERTED_WARNING, "message": one.sentence()} for one in self.failed),
        ]

    def to_json(self) -> dict[str, object]:
        return {
            "converted": [one.to_json() for one in self.converted],
            "not_converted": [one.to_json() for one in self.failed],
        }

    def __bool__(self) -> bool:
        return bool(self.converted or self.failed)


def target_rate(rate: int) -> int:
    """The rate a file at ``rate`` is converted to: the highest exportable below it."""
    below = [one for one in export_rates.EXPORTABLE_RATES if one < rate]
    return max(below) if below else min(export_rates.EXPORTABLE_RATES)


Runner = Callable[[Sequence[str]], subprocess.CompletedProcess]


def _run(argv: Sequence[str]) -> subprocess.CompletedProcess:
    return subprocess.run(
        list(argv), capture_output=True, text=True, check=False, timeout=TIMEOUT_S,
        env=binaries.subprocess_env(),
    )


def _convertible_here(folder: Path, cfg: config.Config) -> bool:
    """Whether the landing could move files out of ``folder``, so converting there is its.

    A folder inside the library and outside download staging is refused by the
    landing (its files are owned), so nothing in it is converted either.
    """
    staging = Path(cfg.paths.download_staging).resolve()
    source = folder.resolve()
    if source == staging or staging in source.parents:
        return True
    owned = Path(cfg.library.root).resolve()
    return not (source == owned or owned in source.parents)


def convert_folder(
    folder: Path, cfg: config.Config, *, runner: Runner = _run,
    resolve: Callable[[str], str] = binaries.resolve,
) -> Conversions:
    """Convert every staged file of ``folder`` rekordbox would not export (U1077).

    A file at an exportable rate, or of a kind not limited by rate, is not
    touched. Each conversion is whole or not at all; one that fails leaves its
    file as it was and is said, and the rest go on.
    """
    if not folder.is_dir() or not _convertible_here(folder, cfg):
        return Conversions()
    from cratekit.intake import landing  # noqa: PLC0415 - landing reads this module's notes

    converted: list[Converted] = []
    failed: list[NotConverted] = []
    for item in landing.listing(folder):
        rate = export_rates.held_rate(item)
        if rate is None:
            continue
        try:
            converted.append(_convert(item, rate, runner=runner, resolve=resolve))
        except _NotConverted as exc:
            failed.append(NotConverted(name=item.name, why=str(exc)))
    return Conversions(converted=tuple(converted), failed=tuple(failed))


class _NotConverted(Exception):
    """Why one file was left as it was, in words a person acts on."""


def _convert(item: Path, rate: int, *, runner: Runner, resolve: Callable[[str], str]) -> Converted:
    """Convert one file in place, or raise :class:`_NotConverted` with it untouched."""
    if rate == export_rates.UNREAD:
        raise _NotConverted(
            "its sample rate could not be read, so it cannot be shown exportable or "
            "converted; check that it plays, or replace it"
        )
    suffix = item.suffix.lower()
    encoder = ENCODERS.get(suffix)
    if encoder is None:
        raise _NotConverted(
            f"a {suffix} file is not converted here, since its tags could not be carried "
            f"whole; convert it to 44.1, 48 or 96 kHz by hand"
        )
    try:
        ffmpeg = resolve("ffmpeg")
    except binaries.BinaryNotFound as exc:
        raise _NotConverted(f"ffmpeg, which converts it, could not be found ({exc})") from exc

    to_rate = target_rate(rate)
    scratch = item.with_name(f".{item.stem}.converting{item.suffix}")
    originals = item.parent / ORIGINALS_DIRNAME
    kept = originals / item.name
    if kept.exists() or kept.is_symlink():
        raise _NotConverted(
            f"{kept} already holds an original of that name, which is never replaced; "
            f"move it away and land again"
        )
    try:
        _encode(ffmpeg, item, scratch, to_rate, encoder, runner=runner)
        _copy_tags(item, scratch)
        _verify(item, scratch, to_rate)
        config.mkdir_mounted(originals)
        os.replace(item, kept)
        os.replace(scratch, item)
    except _NotConverted:
        scratch.unlink(missing_ok=True)
        raise
    except Exception as exc:  # noqa: BLE001 - any failure leaves the original as it was
        scratch.unlink(missing_ok=True)
        if kept.exists() and not item.exists():
            # The original moved and the converted file did not follow: put it back.
            os.replace(kept, item)
        raise _NotConverted(f"the conversion failed ({type(exc).__name__}: {exc})") from exc
    return Converted(name=item.name, from_rate=rate, to_rate=to_rate, original=kept)


def _encode(
    ffmpeg: str, source: Path, target: Path, rate: int, encoder: tuple[str, ...], *,
    runner: Runner,
) -> None:
    """Resample the first audio stream alone, writing no tag of ffmpeg's own."""
    argv = [
        ffmpeg, "-nostdin", "-v", "error", "-y", "-i", str(source), "-map", "0:a:0",
        "-af", RESAMPLER, "-ar", str(rate), "-map_metadata", "-1",
        "-fflags", "+bitexact", "-flags:a", "+bitexact", *encoder, str(target),
    ]
    done = runner(argv)
    if done.returncode != 0 or not target.is_file():
        said = (done.stderr or "").strip().splitlines()[-1:] or ["no message"]
        raise _NotConverted(f"ffmpeg could not convert it (exit {done.returncode}: {said[0]})")


def _open(path: Path):
    """The file as mutagen reads it, or a refusal naming it."""
    import mutagen  # noqa: PLC0415 - as ``core/tags.py`` imports it

    handle = mutagen.File(str(path))
    if handle is None:
        raise _NotConverted(f"{path.name} could not be read back as audio")
    return handle


def _copy_tags(source: Path, target: Path) -> None:
    """Copy the tag block whole: every tag, every picture, nothing added."""
    original, converted = _open(source), _open(target)
    if hasattr(original, "pictures"):
        # FLAC: Vorbis comments in order, duplicates kept, and the picture blocks.
        if converted.tags is None:
            converted.add_tags()
        del converted.tags[:]
        converted.tags.extend(list(original.tags or ()))
        converted.clear_pictures()
        for picture in original.pictures:
            converted.add_picture(picture)
        converted.save()
        return
    # WAV and AIFF: one ID3 tag, frame by frame, saved at the original's version.
    if converted.tags is not None:
        converted.delete()
        converted = _open(target)
    if original.tags is None:
        return
    converted.add_tags()
    for frame in original.tags.values():
        converted.tags.add(frame)
    version = original.tags.version[1] if original.tags.version[1] in (3, 4) else 4
    converted.save(v2_version=version)


def _tag_list(handle) -> list[tuple[str, str]]:
    """Every tag of ``handle`` as text, in a fixed order, pictures included."""
    tags = handle.tags
    pairs = [] if tags is None else (
        [(str(key), str(value)) for key, value in tags]
        if hasattr(handle, "pictures")
        else sorted((str(key), repr(value)) for key, value in tags.items())
    )
    pairs += [("picture", picture.data.hex()) for picture in getattr(handle, "pictures", ())]
    return pairs


def _verify(source: Path, target: Path, rate: int) -> None:
    """The converted file reads at ``rate``, 24 bit, the same length and tags, or is refused."""
    original, converted = _open(source), _open(target)
    info = converted.info
    if getattr(info, "sample_rate", None) != rate:
        raise _NotConverted(
            f"the converted file reads at {getattr(info, 'sample_rate', None)} Hz, not {rate}"
        )
    if getattr(info, "bits_per_sample", None) != BITS:
        raise _NotConverted(
            f"the converted file is {getattr(info, 'bits_per_sample', None)} bit, not {BITS}"
        )
    drift = abs(float(info.length) - float(original.info.length))
    if drift > LENGTH_TOLERANCE_S:
        raise _NotConverted(
            f"the converted file is {drift * 1000:.1f} ms longer or shorter than the original"
        )
    if _tag_list(converted) != _tag_list(original):
        raise _NotConverted("the converted file's tags did not read back as the original's")


__all__ = [
    "BITS", "CONVERTED_WARNING", "ENCODERS", "LENGTH_TOLERANCE_S", "NOT_CONVERTED_WARNING",
    "ORIGINALS_DIRNAME", "RESAMPLER", "TIMEOUT_S", "Conversions", "Converted", "NotConverted",
    "convert_folder", "target_rate",
]
