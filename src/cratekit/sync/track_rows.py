"""Which live library rows are an account track, read from the music files (U1206).

``sync twins`` asks the library which row is each track of a playlist. The
database cannot always say: a native landing leaves a row's ISRC column empty
and rekordbox's analysis never fills it, and a landing by hand made before
U1205, or of a playlist the account did not name, records no account playlist.
The intake job's own check does say, since it reads the files
(:class:`mark_cli.OwnedNow`). SO BOTH READ ONE ANSWER: this asks that reading
which files are the track, then answers the live rows holding them, and a job
that reads owned finds its row by whatever counted it owned, the file's ISRC,
its artist and title, or a review answer.

READ ONLY WHEN ASKED, since the reading walks every file on the music volume:
a plan whose every track the database names opens no file.

Layer: modules.
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Any

from cratekit.acquire import match
from cratekit.core import config
from cratekit.intake import cli as intake_cli
from cratekit.intake import native_plan
from cratekit.sync import mark_cli

#: The library holds the track's file and rekordbox holds no live row on it.
NO_ROW = "the library holds its file and rekordbox holds no row for it"
#: A tombstone answers for it, so nothing brings it back on its own.
DELETED = "it was deleted from the library on purpose"

#: What a refusal for want of the music folder says could not be read.
UNREADABLE = "which rekordbox rows hold the tracks the database does not name"


def same_track(listed: Mapping[str, Any], asked: Mapping[str, Any]) -> bool:
    """Whether a listing still names the recording a job read under the same track id.

    A NEW TITLE IS THE SAME TRACK, ANOTHER VERSION IS NOT: the service may put
    a live take or a remix under an id, so the version must agree, and the ISRC
    when both carry one. Anything else is refused by name, never guessed.
    """
    now, then = intake_cli.thawed(listed), intake_cli.thawed(asked)
    codes = {match.isrc_token(one.isrc) for one in (now, then)} - {""}
    return now.version_key == then.version_key and len(codes) < 2


class TrackRows:
    """One reading of the music files, each account track answered as the rows on its files."""

    def __init__(self, cfg: config.Config, db: Any) -> None:
        self._cfg = cfg
        self._db = db
        self._reading: mark_cli.OwnedNow | None = None

    def find(
        self, said: Mapping[str, Any], *, untitled: bool = False,
        asked: Mapping[str, Any] | None = None,
    ) -> tuple[tuple[str, ...], str]:
        """The live rows holding ``said``, a track as its listing froze it, and why none does.

        EVERY ROW, never the first: two rows of one recording are both
        answered, and choosing between them is the caller's refusal to make.
        ``untitled`` is a track the listing reader would not read (U213), named
        by its ISRC alone, as the database's column names it.

        ``asked`` is the track as the job that owns it froze it, read when the
        listing's words find no file and :func:`same_track` holds, since the
        account may have retitled it since the job's check read it.
        """
        reading = self._read()
        rejected = False
        if untitled:
            paths, why = reading.carrying(str(said.get("isrc") or "")), ""
        else:
            paths, why, rejected = self._files(said)
        if not paths and asked and not rejected and same_track(said, asked):
            paths, also, _rejected = self._files(asked)
            why = why or also
        if not paths:
            return (), why
        rows = native_plan.every_row_on(self._db, self._cfg, [Path(one) for one in paths])
        return rows, "" if rows else NO_ROW

    def _files(self, said: Mapping[str, Any]) -> tuple[tuple[str, ...], str, bool]:
        """The files that are ``said``, why none is, and whether a person rejected them."""
        found, _item = self._read().read(intake_cli.thawed(said))
        if found.state is match.MatchState.SUPPRESSED:
            return (), DELETED, False
        if found.state is match.MatchState.MATCHED:
            return found.paths, "", False
        return (), "", found.why == match.Why.VERDICT_REJECTED

    def _read(self) -> mark_cli.OwnedNow:
        if self._reading is None:
            # AN ABSENT VOLUME IS NOT AN EMPTY LIBRARY: with it gone every track
            # would read as missing, and a short twin would reach the gate.
            mark_cli.music_or_refuse(self._cfg, UNREADABLE, nothing=mark_cli.NO_TWIN)
            self._reading = mark_cli.OwnedNow(self._cfg)
        return self._reading

    def close(self) -> None:
        if self._reading is not None:
            self._reading.close()
            self._reading = None


__all__ = ["DELETED", "NO_ROW", "UNREADABLE", "TrackRows", "same_track"]
