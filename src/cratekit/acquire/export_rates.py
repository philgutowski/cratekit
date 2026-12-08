"""The sample rates rekordbox exports, the one rule every surface asks (U1077).

rekordbox 7.3.0 exports FLAC, ALAC, WAV and AIFF only at 44.1, 48 and 96 kHz,
its own export dialog says, and it judges a row by the ``SampleRate`` stored on
it, not by the file. A file at any other rate lands, plays and analyses, then
fails every USB export with "One or more files were not exported". Nothing in
Cratekit resamples, so such a file is held before it lands, a provider download
takes the CD quality stream when the master is at such a rate, and ``doctor``
names any row already stored at one.

The rate is read off the file through mutagen, the reader every landed file is
already probed with (``vendored.codec_of``). A file whose rate cannot be read is
not held here: that says nothing about its rate, and a file the reader cannot
parse is refused or tagged by the checks that read its tags.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

#: The rates rekordbox exports the four lossless kinds at, in hertz. 88200 is
#: not among them, though it is a common master rate.
EXPORTABLE_RATES: frozenset[int] = frozenset({44100, 48000, 96000})

#: The suffixes of the kinds the export dialog limits: FLAC, ALAC (in ``.m4a``),
#: WAV and AIFF. An MP3 or an AAC file is not held to the list.
RATE_BOUND_SUFFIXES: frozenset[str] = frozenset({".flac", ".m4a", ".wav", ".aif", ".aiff"})


def exportable(rate: int) -> bool:
    """Whether rekordbox exports a lossless file stored at ``rate`` hertz."""
    return rate in EXPORTABLE_RATES


def rate_bound(path: Path | str) -> bool:
    """Whether the file at ``path`` is of a kind the export dialog limits by rate."""
    return Path(str(path)).suffix.lower() in RATE_BOUND_SUFFIXES


def file_rate(path: Path) -> int | None:
    """The sample rate the file at ``path`` is encoded at, or None when unread.

    Mutagen is imported inside, as ``core/tags.py`` does, to keep this importable.
    """
    import mutagen  # noqa: PLC0415 - see the docstring

    try:
        handle = mutagen.File(str(path))
    except Exception:  # noqa: BLE001 - every container fails differently; none may escape
        return None
    rate = getattr(getattr(handle, "info", None), "sample_rate", None)
    return rate if isinstance(rate, int) and rate > 0 else None


def unexportable_rate(path: Path) -> int | None:
    """The rate of a rate bound file rekordbox would not export, else None."""
    if not rate_bound(path):
        return None
    rate = file_rate(path)
    return rate if rate is not None and not exportable(rate) else None


def khz(rate: int) -> str:
    """A rate as a person reads it: ``192 kHz``, ``88.2 kHz``, ``44.1 kHz``."""
    return f"{rate / 1000:g} kHz"


def listed() -> str:
    """The exportable rates in words, for a sentence."""
    rates = [khz(rate) for rate in sorted(EXPORTABLE_RATES)]
    return f"{', '.join(rates[:-1])} and {rates[-1]}"


#: What a landing did with a held file, the default; ``intake file`` says its own.
LEFT_IN_STAGING = "it was left in staging rather than landed"


def held_sentence(name: str, rate: int, *, left: str = LEFT_IN_STAGING) -> str:
    """Why a file is held at landing, and what to do: the file and its rate named."""
    return (
        f"{name} is encoded at {khz(rate)}, and rekordbox exports FLAC, ALAC, WAV "
        f"and AIFF only at {listed()}, so {left}; Cratekit converts nothing, so "
        f"replace it with a copy at one of those rates (for a download, the CD "
        f"quality one) and land it again"
    )


@dataclass(frozen=True, slots=True)
class StoredRates:
    """What the collection's active lossless rows store as their rate (U1077).

    ``held`` is each row rekordbox would not export, as ``(title, path, rate)``;
    ``unread`` counts rows that store no rate yet, of which nothing is said.
    """

    held: tuple[tuple[str, str, int], ...]
    scanned: int
    unread: int


def _whole(stored: object) -> int | None:
    """A stored rate as a whole number of hertz, or None for anything else."""
    if isinstance(stored, bool):
        return None
    if isinstance(stored, float) and stored.is_integer():
        return int(stored)
    return stored if isinstance(stored, int) else None


def survey(rows: Iterable[tuple[str, str, object]]) -> StoredRates:
    """Read each active row's ``(title, path, SampleRate)`` against the rule."""
    held: list[tuple[str, str, int]] = []
    scanned = unread = 0
    for title, path, stored in rows:
        if not rate_bound(path):
            continue
        scanned += 1
        rate = _whole(stored)
        if rate is None or rate <= 0:
            unread += 1
        elif not exportable(rate):
            held.append((title, path, rate))
    return StoredRates(held=tuple(held), scanned=scanned, unread=unread)


def row_sentence(rows: Iterable[tuple[str, str, int]]) -> str:
    """Each stored row rekordbox would not export, by title, path and rate."""
    return "; ".join(f"{title} at {path} ({khz(rate)})" for title, path, rate in rows)


__all__ = [
    "EXPORTABLE_RATES", "LEFT_IN_STAGING", "RATE_BOUND_SUFFIXES", "StoredRates", "exportable",
    "file_rate", "held_sentence", "khz", "listed", "rate_bound", "row_sentence", "survey",
    "unexportable_rate",
]
