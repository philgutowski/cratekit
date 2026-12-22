"""Who gave each file its genre, as far as anything on record says (U1203).

``crate tag measure`` may learn only from a genre a person or a catalogue gave.
A GENRE ``tag guess`` OR ``tag suggest`` WROTE IS NEVER ONE, or a model is graded
on the guess it would replace, so every doubt leaves a file out:

- a person's genre carries the hand mark (:mod:`cratekit.write.hand_marks`), unless a
  guess was written on a later day, which a file blanked since its mark can take;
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
under. A GUESS IS ALSO TIED BY THE WORDS OF ITS FILE'S NAME, past its key and tempo,
since ``name apply`` puts a new head on a name and keeps its words; a guess no
file answers to is counted (:func:`untied`), never passed over. A tie that is wrong costs a guess's file its label, or gives a file the
genre a catalogue gave that same recording.

Layer: modules. It reads files' tags and what it is handed, and writes nothing.
"""

from __future__ import annotations

import os
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import date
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
ON_RECORD: tuple[str, ...] = (BY_HAND, BY_CATALOGUE)
USABLE: tuple[str, ...] = (*ON_RECORD, NO_RECORD)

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

#: A track number opening a name.
_NUMBER = re.compile(r"^\s*\d{1,3}[\s._-]+(?=\S)")


@dataclass(frozen=True, slots=True)
class Track:
    """One audio file as its tags read: every genre and every artist it holds, and the
    day a person set its genre, or None."""

    path: Path
    artist: str = ""
    title: str = ""
    genres: tuple[str, ...] = ()
    isrc: str = ""
    by_hand: date | None = None
    readable: bool = True
    #: Every value of the artist tag, where ``artist`` is the first alone.
    credits: tuple[str, ...] = ()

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
        credits = tags.read_tag_values_checked(path, "artist") or ()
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
        by_hand=_day(found[hand_marks.mark_of("genre")]),
        credits=tuple(value for value in credits if value.strip()),
    )


Key = tuple[str, str]


def _path_key(path: Path | str) -> Key:
    return ("path", os.path.abspath(path))


def _day(mark: str | None) -> date | None:
    """The day a hand mark names. A mark with no day a reader can tell is the oldest
    there is, so it is still a person's and any guess on record comes after it."""
    if not mark:
        return None
    try:
        return date.fromisoformat(mark.strip()[:10])
    except ValueError:
        return date.min


def _name_key(text: str) -> Key | None:
    """The words of a name or a title, past its head and its track number, in no order."""
    asked = titles.question(titles.name_title(text), "").title
    found = match_identity.fold(_NUMBER.sub("", asked)).split()
    return ("name", " ".join(sorted(found))) if found else None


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
    #: The last day a guess was written, by key.
    guessed: Mapping[Key, date]
    missed: frozenset[Key]
    #: Each guessed file's keys, to say which no file answers to.
    guesses: tuple[frozenset[Key], ...] = field(default=())


def _asked(report: Mapping[str, Any]) -> tuple[str, str]:
    asked = report.get("asked")
    if not isinstance(asked, Mapping):
        return "", ""
    return str(asked.get("artist") or ""), str(asked.get("title") or "")


def index(
    reports: Iterable[tuple[str, Mapping[str, Any]]], logged: Mapping[str, date]
) -> Records:
    """The committed tagging reports and the log's guesses (each file a verb of
    :data:`GUESSING` gave a genre, and the last day it did), put under the keys a
    file is looked up by."""
    catalogue: dict[Key, set[str]] = {}
    label: dict[Key, set[str]] = {}
    missed: set[Key] = set()
    known: dict[Key, Key] = {}
    for _job, report in reports:
        path = report.get("path")
        if not isinstance(path, str) or not path:
            continue
        at = _path_key(path)
        asked = _track_key(*_asked(report))
        if asked is not None:
            known[at] = asked
        track = asked or _named_key(path)
        keys = [at] if track is None else [at, track]
        # ``tag retag`` keeps its answer under a name of its own.
        word = report.get("genre_written") or report.get("written")
        if isinstance(word, str) and word.strip():
            given = label if report.get("source") == tag_engine.LABEL_GENRE else catalogue
            for key in keys:
                given.setdefault(key, set()).add(genre_key(word))
        elif report.get("skipped") in _MISSES:
            missed.update(keys)
    guessed: dict[Key, date] = {}
    guesses: list[frozenset[Key]] = []
    for path, day in logged.items():
        at = _path_key(path)
        # THE NAME'S WORDS ALONE NAME NO ARTIST, so they are asked only when no record does.
        recorded = known.get(at)
        tied = {at, recorded or _named_key(path)}
        if recorded is None:
            tied.add(_name_key(Path(path).stem))
        tied -= {None}
        guesses.append(frozenset(tied))
        for key in tied:
            guessed[key] = max(day, guessed.get(key, day))
    return Records(
        catalogue={key: frozenset(words) for key, words in catalogue.items()},
        label={key: frozenset(words) for key, words in label.items()},
        guessed=guessed,
        missed=frozenset(missed),
        guesses=tuple(guesses),
    )


def _keys(track: Track) -> set[Key]:
    """What a record may know one file by."""
    named = _track_key(track.artist, track.title)
    return {_path_key(track.path)} | ({named} if named is not None else set())


def _guess_keys(track: Track) -> set[Key]:
    """What a guess's record may know one file by: its name's words, its title's, and
    its artist's with its title's, beside what any record may."""
    texts = (track.path.stem, track.title, f"{track.artist} - {_untitled(track)}")
    return _keys(track) | ({_name_key(text) for text in texts} - {None})


def _untitled(track: Track) -> str:
    return titles.question(track.title, track.artist).title


def untied(records: Records, tracks: Iterable[Track]) -> int:
    """How many guessed files no track answers to: gone since, or under a name that
    says nothing of the one it had."""
    held = frozenset().union(*(_guess_keys(track) for track in tracks))
    return sum(held.isdisjoint(keys) for keys in records.guesses)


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
    source = _recorded(track, _keys(track), records)
    # ASKED LAST, so a guess with no artist is still counted as a guess.
    if source in USABLE and match_identity.fold(track.artist) in NOBODY:
        return NO_ARTIST
    return source


def _recorded(track: Track, keys: set[Key], records: Records) -> str:
    """What the records say of a file with one genre fine enough to learn."""
    # A hand mark gives way to a later guess of this file or recording, never to one
    # tied by a name's words, which another artist's track may share.
    later = [records.guessed[key] for key in keys if key in records.guessed]
    if track.by_hand is not None and all(day <= track.by_hand for day in later):
        return BY_HAND
    if not _guess_keys(track).isdisjoint(records.guessed):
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
    "NO_ARTIST", "NO_GENRE", "NO_RECORD", "ON_RECORD", "Records", "SEVERAL", "TOO_COARSE", "Track",
    "UNREADABLE", "USABLE", "genre_key", "index", "read_track", "source_of", "untied",
]
