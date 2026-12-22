"""Who gave each file its genre, as far as anything on record says (U1203).

``crate tag measure`` may learn only from a genre a person or a catalogue gave.
A GENRE ``tag guess`` OR ``tag suggest`` WROTE IS NEVER ONE, or a model is graded
on the guess it would replace, so every doubt leaves a file out:

- a person's genre carries the hand mark (:mod:`cratekit.write.hand_marks`);
- a catalogue's is one a tagging job's committed record says was written, by
  ``tag folder``, ``tag remap`` or ``tag retag`` (whose answer is a catalogue's
  or a person's from the review queue), and THE FILE STILL CARRIES IT;
- a guess is a genre write the tag write log puts under a verb of
  :data:`GUESSING`, and it outranks a catalogue's record;
- a file every catalogue missed, on the record of the job that asked, was given
  its genre by something else after, most often a guess the log no longer holds;
- a label registry's genre is neither, and is left out by name;
- anything else has NO RECORD, counted apart, since it may be either.

A RECORD IS MADE WHILE THE FILE IS IN STAGING, under a path a landing changes, so
one is tied to a file by its path, else by the artist and title it was asked
under. A tie that is wrong costs a guess's file its label, or gives a file the
genre a catalogue gave that same recording.

Layer: modules. It reads files' tags and what it is handed, and writes nothing.
"""

from __future__ import annotations

import os
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from cratekit.acquire import match_identity
from cratekit.core import tags, taxonomy
from cratekit.tagging import tag as tag_engine
from cratekit.tagging import titles
from cratekit.write import hand_marks

#: The verbs whose genre write is a guess, as the tag write log names them. A
#: campaign runs ``tag suggest``'s plan under its own name.
GUESSING: frozenset[str] = frozenset({"tag guess", "tag suggest", "tag campaign"})

#: Where a genre that may be learned from came from.
BY_HAND = "by-hand"
BY_CATALOGUE = "by-catalogue"
#: A genre nothing on record explains: measured apart, never in the headline.
NO_RECORD = "no-record"
USABLE: tuple[str, ...] = (BY_HAND, BY_CATALOGUE, NO_RECORD)

#: Why a file is left out, in the order a file is asked.
UNREADABLE = "unreadable"
NO_GENRE = "no-genre"
SEVERAL = "several-genres"
TOO_COARSE = "too-coarse"
GUESSED = "guessed"
MISSED = "catalogue-missed"
BY_LABEL = "by-label"
NO_ARTIST = "no-artist"
LEFT_OUT: tuple[str, ...] = (
    UNREADABLE, NO_GENRE, SEVERAL, TOO_COARSE, GUESSED, MISSED, BY_LABEL, NO_ARTIST,
)

#: The skips of a tagging record that say its catalogues gave the file no genre.
_MISSES: frozenset[str] = frozenset(tag_engine.SKIP_REASONS) - {tag_engine.HAS_GENRE}

#: Artist names that name nobody, folded, so two tracks sharing one share no artist.
NOBODY: frozenset[str] = frozenset(
    {"", "various artists", "various", "va", "v a", "unknown artist", "unknown", "n a"}
)

_FIELDS = ("artist", "title", "isrc", hand_marks.mark_of("genre"))


@dataclass(frozen=True, slots=True)
class Track:
    """One audio file as its tags read: every genre it holds, and whether a person's."""

    path: Path
    artist: str = ""
    title: str = ""
    genres: tuple[str, ...] = ()
    isrc: str = ""
    by_hand: bool = False
    readable: bool = True

    @property
    def genre(self) -> str:
        return self.genres[0] if self.genres else ""


def genre_key(word: str) -> str:
    """What two spellings of one genre agree on: case and spacing, and nothing else,
    so no genre is folded into another."""
    return " ".join((word or "").casefold().split())


def read_track(path: Path) -> Track:
    """One file's tags. A file that cannot be read says so and is never a blank one."""
    try:
        found = tags.read_tags_checked(path, _FIELDS)
    except (tags.TagReadFailed, tags.UnsupportedContainer, OSError):
        return Track(path, readable=False)
    genres = tag_engine.file_genres(path)
    if genres is None:
        return Track(path, readable=False)
    return Track(
        path=path,
        artist=(found["artist"] or "").strip(),
        title=(found["title"] or "").strip() or titles.name_title(path.stem),
        genres=genres,
        isrc=tags.fold_isrc(found["isrc"] or ""),
        by_hand=bool(found[hand_marks.mark_of("genre")]),
    )


Key = tuple[str, str]


def _path_key(path: Path | str) -> Key:
    return ("path", os.path.abspath(path))


def _track_key(artist: str, title: str) -> Key | None:
    """The recording an artist and title name, the title read as ``tag folder``
    reads the question it asks, or None when either names nothing."""
    asked = titles.question(title, artist)
    if match_identity.fold(artist) in NOBODY or not match_identity.title_identity(asked.title):
        return None
    return ("track", match_identity.recording_identity(artist, asked.title))


def _named_key(path: str) -> Key | None:
    """The recording a file's name alone names, for a write with no record beside it."""
    read = titles.by_name(Path(path).stem)
    if read.artist:
        return _track_key(read.artist, read.title)
    artist, dash, title = titles.name_title(Path(path).stem).partition(" - ")
    return _track_key(artist, title) if dash else None


@dataclass(frozen=True, slots=True)
class Records:
    """What the tagging jobs and the tag write log say, by path and by recording."""

    #: The genres a catalogue gave, by key.
    catalogue: Mapping[Key, frozenset[str]]
    #: The genres a label registry gave, by key.
    label: Mapping[Key, frozenset[str]]
    guessed: frozenset[Key]
    missed: frozenset[Key]


def _asked(report: Mapping[str, Any]) -> tuple[str, str]:
    asked = report.get("asked")
    if not isinstance(asked, Mapping):
        return "", ""
    return str(asked.get("artist") or ""), str(asked.get("title") or "")


def index(
    reports: Iterable[tuple[str, Mapping[str, Any]]], logged: Mapping[str, Iterable[str]]
) -> Records:
    """The committed tagging reports and the log's genre writes (each file a verb's
    write changed, and the verbs), put under the keys a file is looked up by."""
    catalogue: dict[Key, set[str]] = {}
    label: dict[Key, set[str]] = {}
    missed: set[Key] = set()
    known: dict[Key, Key] = {}
    for _job, report in reports:
        path = report.get("path")
        if not isinstance(path, str) or not path:
            continue
        at = _path_key(path)
        track = _track_key(*_asked(report)) or _named_key(path)
        if track is not None:
            known[at] = track
        keys = [at] if track is None else [at, track]
        # ``tag retag`` keeps its answer under a name of its own.
        word = report.get("genre_written") or report.get("written")
        if isinstance(word, str) and word.strip():
            given = label if report.get("source") == tag_engine.LABEL_GENRE else catalogue
            for key in keys:
                given.setdefault(key, set()).add(genre_key(word))
        elif report.get("skipped") in _MISSES:
            missed.update(keys)
    guessed: set[Key] = set()
    for path, verbs in logged.items():
        if GUESSING.isdisjoint(verbs):
            continue
        at = _path_key(path)
        guessed.add(at)
        track = known.get(at) or _named_key(path)
        if track is not None:
            guessed.add(track)
    return Records(
        catalogue={key: frozenset(words) for key, words in catalogue.items()},
        label={key: frozenset(words) for key, words in label.items()},
        guessed=frozenset(guessed),
        missed=frozenset(missed),
    )


def source_of(track: Track, records: Records, declared: taxonomy.Taxonomy) -> str:
    """Where one file's genre came from, one of :data:`USABLE`, or why it is left out."""
    if not track.readable:
        return UNREADABLE
    if not track.genres:
        return NO_GENRE
    if len({genre_key(word) for word in track.genres}) > 1:
        return SEVERAL
    if declared.is_too_coarse_as_source(track.genre):
        return TOO_COARSE
    named = _track_key(track.artist, track.title)
    keys = {_path_key(track.path)} | ({named} if named is not None else set())
    source = _recorded(track, keys, records)
    # ASKED LAST, so a guess with no artist is still counted as a guess.
    if source in USABLE and match_identity.fold(track.artist) in NOBODY:
        return NO_ARTIST
    return source


def _recorded(track: Track, keys: set[Key], records: Records) -> str:
    """What the records say of a file with one genre fine enough to learn."""
    if track.by_hand:
        return BY_HAND
    if not keys.isdisjoint(records.guessed):
        return GUESSED
    word = genre_key(track.genre)
    if any(word in records.catalogue.get(key, ()) for key in keys):
        return BY_CATALOGUE
    if any(word in records.label.get(key, ()) for key in keys):
        return BY_LABEL
    if not keys.isdisjoint(records.missed):
        return MISSED
    return NO_RECORD


__all__ = [
    "BY_CATALOGUE", "BY_HAND", "BY_LABEL", "GUESSED", "GUESSING", "LEFT_OUT", "MISSED", "NOBODY",
    "NO_ARTIST", "NO_GENRE", "NO_RECORD", "Records", "SEVERAL", "TOO_COARSE", "Track",
    "UNREADABLE", "USABLE", "genre_key", "index", "read_track", "source_of",
]
