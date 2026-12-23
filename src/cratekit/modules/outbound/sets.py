"""A set's tracklist as a private playlist on the account, and its archive (R-837).

A set becomes one private playlist; once downloaded, the archive files it in a
root folder for the year it was processed, so the account's root does not fill
with sets. Both steps are planned, then applied, against the account seam.

THE ARCHIVE CHANGES NO TITLE (U242): the ``DOWNLOADED `` prefix is retired
(2026-11-11) and an archived set is held as taken in Cratekit's own record,
which ``crate organize``'s INSPIRATION step reads.

THE SET'S FOLDER IS ``Downloaded Sets <year>`` (U142), never the plain
``<year>`` folder a marked custom playlist is filed in; each is recorded under
its own name, so neither step reuses the other's folder.

ADD ONLY BY DEFAULT, but for one retitle that follows the library (U140): a set
whose INSPIRATION playlist a person renamed has its account playlist, ledger key
and frozen job name renamed to match, so a backfill makes no twin. ASKED FOR,
A RERUN ON A CORRECTED LIST TAKES OFF WHAT IT ADDED AND THE LIST NO LONGER
NAMES (U1151): ``take_off`` plans, through :mod:`.prune`'s step and apply, every
track the ledger records this set added that no matched row names, and leaves
and says every other track on the playlist (one a person put there, one held
twice, one an unmatched row may still name). A TRACK ALREADY OFF THE PLAYLIST
IS NEVER FORGOTTEN: it reads as a person's removal, and a row this run left
unmatched may still name it, so it stays recorded and is not put back. It
refuses a name the ledger records no set under before any row is matched
(:func:`prunable`).

THE PLAN READS AND WRITES NOTHING, so a second run onto the same set plans
nothing. THE ARCHIVE MOVES FIRST AND THEN READS THE TITLE in the folder, since
the seam reads a title only through a folder's listing (``sync/marks.py``'s
recheck); a playlist found retitled after the move has lost nothing.

Layer: modules.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from cratekit.core import config
from cratekit.core.cause import CratekitError, Scope, refuse
from cratekit.modules.outbound import adds, ledger, prune, whole
from cratekit.modules.outbound.service import RemoteAccount
from cratekit.sync.playlists import is_swept_name, taken_ids

_ORIGIN = ("outbound", "sets")

#: What happens to the set playlist, and to the set's folder.
CREATE = "create"
REUSE = "reuse"
ADOPT = "adopt"

#: The set's root folder is this followed by the year (U142).
FOLDER_PREFIX = "Downloaded Sets "

#: How many tracks one add carries, so each chunk is recorded as it lands.
CHUNK = 100

#: Why a prune leaves a track on the set's playlist (U1151), one sentence each.
HAND_ADDED = "export set never added it, so it is never taken off"
RESEMBLES = "a line of the list that matched nothing this run may still name it"
NONE_MATCHED = (
    "no line of the list matched a track this run, so which tracks it no longer "
    "names cannot be told, and nothing is taken off"
)

#: What the archive does once the playlist is in the folder: hold it as taken.
MARK = "mark"
#: Why the archive leaves a title alone, one word each.
ALREADY_MARKED = "already-marked"
RETITLED = "retitled-since-built"
#: The folder's listing did not show the playlist just put in it, so there is
#: no title to recheck.
NOT_LISTED = "not-listed"


def folder_name(year: str) -> str:
    """The root folder a year's downloaded sets are filed in, ``Downloaded Sets 2026``."""
    return FOLDER_PREFIX + year


@dataclass(frozen=True, slots=True)
class SetRow:
    """One tracklist row, decided: the provider track it is, or why there is none."""

    position: int
    artist: str
    title: str
    remote_id: str = ""
    #: How it was matched: ``ref``, ``isrc``, ``library-isrc``, ``accepted``, ``search``,
    #: ``same-recording`` or ``narrowed`` (U1163).
    how: str = ""
    #: Why it was not, in words for a person. Empty for a matched row.
    reason: str = ""
    #: How a matched row's track was chosen when the search held more than one
    #: release or filled its page bound, in words for the gate (U1163); else empty.
    chosen: str = ""

    @property
    def matched(self) -> bool:
        return bool(self.remote_id)


@dataclass(frozen=True, slots=True)
class SetPlan:
    """Everything the set's gate is asked over, decided against the account as it is."""

    name: str
    year: str
    action: str
    rows: tuple[SetRow, ...]
    remote_id: str = ""
    #: The matched tracks the playlist does not hold yet, in tracklist order.
    add: tuple[str, ...] = ()
    #: Matched tracks the provider refused before, not asked for again.
    refused: frozenset[str] = frozenset()
    #: Matched tracks on the playlist now.
    on_playlist: frozenset[str] = frozenset()
    #: Matched tracks recorded as written and no longer on the playlist.
    taken_off: frozenset[str] = frozenset()
    #: U1151. Asked for with ``take_off`` on a recorded set: what leaves, as
    #: :mod:`.prune` plans it, else None.
    pruning: prune.Plan | None = None
    #: On the playlist and left by the prune, each with why it stays.
    left: tuple[tuple[prune.Taken, str], ...] = ()
    #: On the playlist, recorded as added, and no matched row names it: what a
    #: prune would weigh. Said on a rerun without one, never acted on.
    extra: int = 0
    #: With a prune: recorded as added, named by no matched row, and not on the
    #: playlist. Left recorded, so a person's removal stands (U1151).
    off: int = 0

    @property
    def unmatched(self) -> tuple[SetRow, ...]:
        return tuple(row for row in self.rows if not row.matched)

    @property
    def step(self) -> prune.PlaylistPrune | None:
        """The prune's one step on this set's playlist, or None."""
        planned = self.pruning.playlists if self.pruning is not None else ()
        return planned[0] if planned else None

    @property
    def prunes(self) -> bool:
        """Whether anything is taken off on apply."""
        return self.pruning is not None and self.pruning.writes

    @property
    def writes(self) -> bool:
        # A SET WITH NOTHING MATCHED IS NOT MADE: an empty playlist recorded
        # under its name would be reused by every later run as the set. A
        # prune is planned only on a recorded set, so it never makes one.
        return bool(self.add) or self.prunes

    def identity(self) -> dict[str, Any]:
        """What the digest is taken over: every write, and the name it lands under.

        Take offs are named only when there are any, so a prune that takes
        nothing off is the add only plan, digest and all (U1151). A set's prune
        settles nothing (:func:`_pruned`), so its take offs are the whole of it.
        """
        said: dict[str, Any] = {
            "kind": "export-set",
            "name": self.name,
            "action": self.action,
            "remote_id": self.remote_id,
            "add": list(self.add),
        }
        step = self.step
        if step is not None and self.prunes:
            said["take"] = sorted(one.remote_id for one in step.take)
        return said


@dataclass
class SetApplied:
    """What an apply wrote, for the report and for a failure part way."""

    remote_id: str = ""
    created: bool = False
    added: list[str] = field(default_factory=list)
    refused: list[str] = field(default_factory=list)
    #: Tracks that may or may not have landed, recorded as neither (R-2941).
    unconfirmed: list[str] = field(default_factory=list)
    #: U1151. Taken off by the prune.
    taken: list[str] = field(default_factory=list)


def _not_a_set(name: str, remote_id: str = "") -> CratekitError:
    """A prune asked of a name the ledger records no set playlist this product made under."""
    held = (
        f"the outbound ledger records the set playlist {remote_id} under {name!r}, but "
        f"no longer as one this product created"
        if remote_id
        else f"the outbound ledger records no set playlist under {name!r}"
    )
    return prune.unsent(
        f"{held}, so export set --prune has nothing it may take tracks off, and nothing "
        f"was planned or written",
        "run crate export set without --prune; a prune corrects a set playlist this "
        "verb made, named as it made it",
        {"name": name, "playlist_id": remote_id, "problem": "not-a-set"},
    )


def prunable(cfg: config.Config, name: str) -> ledger.SetPlaylist:
    """The set recorded under ``name`` that a prune may take tracks off, or the refusal.

    Asked before any row is matched, so a prune of no set searches nothing.
    """
    recorded = ledger.set_playlist(cfg, name)
    if recorded is None:
        raise _not_a_set(name)
    if not ledger.product_made(cfg, recorded.remote_id):
        raise _not_a_set(name, recorded.remote_id)
    return recorded


def _words(text: str) -> frozenset[str]:
    return frozenset(re.findall(r"\w+", text.casefold()))


def _resembles(row: SetRow, named: tuple[str, str]) -> bool:
    """Whether an unmatched row's title and a track's are one the other's words, or the same."""
    line, title = _words(row.title), _words(named[1])
    return bool(line) and bool(title) and (line <= title or title <= line)


def _pruned(
    name: str,
    remote_id: str,
    rows: Sequence[SetRow],
    added: frozenset[str],
    names: Mapping[str, tuple[str, str]],
    order: Sequence[str],
) -> tuple[prune.Plan, tuple[tuple[prune.Taken, str], ...]]:
    """What a prune takes off the set's playlist, and what it leaves on it and why.

    ONLY WHAT IS ON THE PLAYLIST LEAVES: a recorded track no longer there is
    never settled, since forgetting it would put a person's removal back once
    a row names it again.
    """
    named = {row.remote_id for row in rows if row.matched}
    unmatched = [row for row in rows if not row.matched]
    leaving = sorted(one for one in added if one not in named and one in names)
    kept = {
        one for one in leaving
        if one in names and any(_resembles(row, names[one]) for row in unmatched)
    }
    left = [
        (prune.Taken(one, *names[one]), HAND_ADDED)
        for one in dict.fromkeys(order)
        if one in names and one not in added and one not in named
    ]
    left += [(prune.Taken(one, *names[one]), RESEMBLES) for one in sorted(kept)]
    if not named and leaving:
        # EVERY ROW UNMATCHED IS NO EVIDENCE: a search that answered nothing
        # would read as a list that names nothing the set holds.
        step = prune.PlaylistPrune(name, name, remote_id, why=NONE_MATCHED, would=len(leaving))
    else:
        step = prune.step_of(
            name, name, remote_id, [one for one in leaving if one not in kept], names, order
        )
    planned = prune.Plan(kind=prune.SET, subject=name, playlists=(step,) if step else ())
    return planned, tuple(left)


def plan_set(
    cfg: config.Config,
    name: str,
    rows: Sequence[SetRow],
    account: RemoteAccount,
    *,
    year: str,
    take_off: bool = False,
    again: str = "run crate export set again",
) -> SetPlan:
    """Decide the set's playlist against the ledger and the account.

    A track recorded as added and no longer on the playlist was taken off by a
    person and is not put back, nor one the provider refused before; a track
    two rows name is asked for once. With ``take_off`` (U1151), a track the set
    added that no matched row names is planned to leave. A playlist served stale
    refuses, naming ``again`` (R-2966), and so does an old list as long as its
    count that lacks a track this would say was taken off (R-2991).
    """
    wanted = tuple(dict.fromkeys(row.remote_id for row in rows if row.matched))
    recorded = ledger.set_playlist(cfg, name)
    if take_off:
        recorded = prunable(cfg, name)
    if recorded is None:
        return SetPlan(name, year, CREATE, tuple(rows), add=wanted)
    asked = recorded.added | recorded.refused
    # READ EVERY TIME, so a track a person took off is said as taken off, and
    # never from a stale read, which would say it of a track still there.
    at = (account, recorded.remote_id, name, again)
    names: Mapping[str, tuple[str, str]] = {}
    if take_off:
        names = whole.listed(*at, origin=_ORIGIN, leaving=recorded.added).names
        order = whole.whole(*at, origin=_ORIGIN)
    else:
        order = whole.whole(*at, origin=_ORIGIN, leaving=recorded.added.intersection(wanted))
    held = set(order)
    pruning: prune.Plan | None = None
    left: tuple[tuple[prune.Taken, str], ...] = ()
    if take_off:
        pruning, left = _pruned(name, recorded.remote_id, rows, recorded.added, names, order)
    return SetPlan(
        name,
        recorded.year or year,
        REUSE,
        tuple(rows),
        recorded.remote_id,
        add=tuple(one for one in wanted if one not in asked and one not in held),
        refused=frozenset(one for one in wanted if one in recorded.refused and one not in held),
        on_playlist=frozenset(one for one in wanted if one in held),
        taken_off=frozenset(one for one in wanted if one in recorded.added and one not in held),
        pruning=pruning,
        left=left,
        extra=sum(1 for one in recorded.added if one in held and one not in wanted),
        off=(
            sum(1 for one in recorded.added if one not in held and one not in wanted)
            if take_off
            else 0
        ),
    )


def apply_set(
    cfg: config.Config, account: RemoteAccount, planned: SetPlan, done: SetApplied
) -> SetApplied:
    """Make the playlist if none is recorded and add the planned tracks, into ``done``.

    ``done`` is the caller's, so a raise part way leaves in it what was
    written; each chunk is recorded as it lands, so a rerun plans the rest.
    THE PRUNE COMES AFTER THE ADDS (U1151), through :func:`.prune.apply`, which
    asks the ledger again, reads back each removal and forgets each chunk as it
    lands, and only on the playlist the plan was read from.
    """
    remote_id, made = ledger.reserve_set_playlist(
        cfg, planned.name, planned.year, lambda: account.create_playlist(planned.name)
    )
    done.remote_id, done.created = remote_id, made
    called = {row.remote_id: f"{row.artist} - {row.title}" for row in planned.rows if row.matched}
    # BEFORE THE FIRST IS SENT (U1202), so an apply stopped part way leaves what it owed named.
    ledger.record_set_names(
        cfg, planned.name, {one: called[one] for one in planned.add if one in called}
    )

    def keep(came: adds.Added) -> None:
        ledger.record_set_tracks(cfg, planned.name, added=came.landed, refused=came.refused)
        done.added.extend(came.landed)
        done.refused.extend(came.refused)
        done.unconfirmed.extend(came.unconfirmed)

    for start in range(0, len(planned.add), CHUNK):
        adds.add(account, remote_id, planned.add[start : start + CHUNK], keep)
    if planned.pruning is not None and planned.prunes:
        if remote_id != planned.remote_id:
            raise prune.unsent(
                f"the outbound ledger now records {remote_id} under {planned.name!r}, not "
                f"the playlist {planned.remote_id} the plan was read from, so no track was "
                f"taken off; what was added is recorded",
                "run crate export set --prune again, so its plan is read against the "
                "playlist recorded now",
                {"name": planned.name, "playlist_id": planned.remote_id, "problem": "moved"},
            )
        pruned = prune.Pruned()
        try:
            prune.apply(cfg, account, planned.pruning, pruned)
        finally:
            done.taken = [one for ids in pruned.taken.values() for one in ids]
    return done


@dataclass(frozen=True, slots=True)
class ArchivePlan:
    """The set's folder for its year and the one set playlist the archive files in it."""

    playlist: ledger.SetPlaylist
    year: str
    folder_action: str
    folder_id: str = ""
    #: A recorded folder the account no longer lists, so its record is replaced.
    stale_folder: str = ""
    #: The playlist's title in the folder, ``None`` while it is not in it.
    title: str | None = None
    #: Whether Cratekit's record already holds the playlist as taken (U242).
    taken: bool = False

    @property
    def folder_name(self) -> str:
        return folder_name(self.year)

    @property
    def move(self) -> bool:
        return self.title is None

    @property
    def mark(self) -> bool:
        """Whether the set is to be held as taken. One not yet in the folder is rechecked there."""
        return not self.left

    @property
    def left(self) -> str:
        """Why the set is not marked: taken, by the record or a legacy prefix, or retitled."""
        if self.taken:
            return ALREADY_MARKED
        if self.title is None or self.title == self.playlist.name:
            return ""
        return ALREADY_MARKED if is_swept_name(self.title) else RETITLED

    @property
    def writes(self) -> bool:
        """Whether the account changes; an adoption alone is no write (U142)."""
        return self.move or self.mark

    def identity(self) -> dict[str, Any]:
        return {
            "kind": "export-archive",
            "playlist": self.playlist.remote_id,
            "name": self.playlist.name,
            "taken": self.taken,
            "year": self.year,
            "folder": [self.folder_action, self.folder_id, self.stale_folder],
            "folder_name": self.folder_name,
            "move": self.move,
            "mark": self.mark,
        }


@dataclass
class ArchiveApplied:
    """What an archive wrote."""

    folder_id: str = ""
    folder_created: bool = False
    moved: bool = False
    marked: bool = False
    #: Why the title was left after all, when the recheck in the folder found
    #: it already marked or retitled.
    left: str = ""


def _ambiguous_folder(name: str, found: Sequence[str]) -> CratekitError:
    return refuse(
        "export-set-ambiguous",
        f"the account holds {len(found)} root folders named {name!r}, so which one "
        f"holds the year's sets is not something its name decides, and nothing was written",
        steps=(
            "rename or merge the extra folders on the account so one carries the "
            "name, then archive again",
        ),
        scope=Scope.RUN,
        origin=_ORIGIN,
        detail={"folders": list(found), "name": name},
    )


def plan_archive(
    cfg: config.Config, playlist: ledger.SetPlaylist, account: RemoteAccount, *, year: str
) -> ArchivePlan:
    """Decide the set's folder for ``year`` and the playlist's place and title in it.

    The folder is found by its name (U142): the ledger's record reused while
    the account lists it, one root folder of the name adopted, two refused,
    none created on apply.
    """
    name = folder_name(year)
    recorded = ledger.set_folder(cfg, name)
    root = account.folders()
    stale = ""
    if recorded and recorded in root:
        action, folder_id = REUSE, recorded
    else:
        stale = recorded
        named = sorted(fid for fid, title in root.items() if title == name)
        if len(named) > 1:
            raise _ambiguous_folder(name, named)
        action, folder_id = (ADOPT, named[0]) if named else (CREATE, "")
    title = account.folder_playlists(folder_id).get(playlist.remote_id) if folder_id else None
    return ArchivePlan(
        playlist, year, action, folder_id, stale, title, taken=playlist.remote_id in taken_ids(cfg)
    )


def apply_archive(
    cfg: config.Config,
    account: RemoteAccount,
    planned: ArchivePlan,
    done: ArchiveApplied,
    *,
    record: Callable[[str], None],
) -> ArchiveApplied:
    """Make or reuse the folder, put the playlist in it, then mark it if still due.

    ``record`` holds the set as taken by the title it carries in the folder,
    raising if it cannot. No title changes (U242).
    """
    playlist = planned.playlist
    folder_id, made = ledger.reserve_set_folder(
        cfg,
        planned.folder_name,
        lambda: account.create_folder(planned.folder_name),
        adopt=planned.folder_id if planned.folder_action == ADOPT else "",
        stale=planned.stale_folder,
    )
    done.folder_id, done.folder_created = folder_id, made
    if planned.move:
        account.move_to_folder(playlist.remote_id, folder_id)
        done.moved = True
    if not planned.mark:
        done.left = planned.left
        return done
    # THE RECHECK, ON THE FOLDER IT NOW SITS IN: a title other than the one it
    # was built under is somebody's, and a prefixed one is already taken.
    now = account.folder_playlists(folder_id).get(playlist.remote_id)
    if now is None:
        # NOT A RETITLE: a listing without it says nothing about its title.
        done.left = NOT_LISTED
        return done
    if now != playlist.name:
        done.left = ALREADY_MARKED if is_swept_name(now) else RETITLED
        return done
    record(playlist.name)
    done.marked = True
    return done


@dataclass(frozen=True, slots=True)
class RenamePlan:
    """A set's account playlist renamed to the name its INSPIRATION playlist carries (U140).

    Three writes, each skipped when it already holds: the account title, the
    ledger's key, the name frozen on the job. ``playlist.name`` is the key it
    is recorded under now, ``to`` once an earlier run moved it.
    """

    job_id: str
    playlist: ledger.SetPlaylist
    #: The INSPIRATION playlist's name as the account and the ledger spell it.
    to: str
    #: The name frozen on the job, ``""`` for a job queued before the freeze.
    frozen: str
    #: The INSPIRATION playlist's name as the library carries it, which the job
    #: freezes; ``to`` is its account spelling (a slash becomes a dash).
    live: str = ""
    #: The INSPIRATION playlist's row, whose name ``to`` is.
    inspiration_id: str = ""
    #: A second playlist recorded for the set under another of its names: a
    #: twin a rename would leave on the account with nothing recording it.
    twin: ledger.SetPlaylist | None = None

    @property
    def rename(self) -> bool:
        """Whether the account title and the ledger key are still to move."""
        return self.playlist.name != self.to

    @property
    def refreeze(self) -> bool:
        return self.frozen != (self.live or self.to)

    @property
    def writes(self) -> bool:
        return self.rename or self.refreeze

    def identity(self) -> dict[str, Any]:
        return {
            "kind": "export-set-rename",
            "job": self.job_id,
            "playlist": self.playlist.remote_id,
            "name": self.playlist.name,
            "to": self.to,
            "frozen": self.frozen,
            "live": self.live,
            "inspiration": self.inspiration_id,
        }


@dataclass
class RenameApplied:
    """What a rename wrote, for the report and for a failure part way."""

    renamed: bool = False
    rekeyed: bool = False
    refrozen: bool = False


def plan_rename(
    cfg: config.Config,
    *,
    job_id: str,
    names: Sequence[str],
    to: str,
    frozen: str,
    live: str = "",
    inspiration_id: str = "",
) -> RenamePlan | None:
    """The rename, or ``None`` when no account playlist is recorded for the set.

    ``names`` are the names the playlist may be recorded under, in the order a
    person expects (frozen, the landings' R-1017, the posted day's, the queued
    day's). A record under ``to`` is an earlier run's rename, TAKEN ONLY ALONE:
    beside another playlist under ``names``, or two playlists under two of
    them, it is a twin, named in ``twin`` rather than chosen. Reads the ledger
    only.
    """
    recorded_to = ledger.set_playlist(cfg, to) if to else None
    # EVERY NAME IS READ (R-1017), since two playlists under two older names
    # are a twin as surely as one under ``to``.
    older: list[ledger.SetPlaylist] = []
    for name in names:
        if not name or name == to:
            continue
        found = ledger.set_playlist(cfg, name)
        if found is not None and all(found.remote_id != one.remote_id for one in older):
            older.append(found)
    held = recorded_to or (older[0] if older else None)
    if held is None:
        return None
    twin = next((one for one in older if one.remote_id != held.remote_id), None)
    return RenamePlan(job_id, held, to, frozen, live, inspiration_id, twin)


def apply_rename(
    cfg: config.Config,
    account: RemoteAccount,
    planned: RenamePlan,
    done: RenameApplied,
    *,
    refreeze: Callable[[str], None],
) -> RenameApplied:
    """Retitle on the account, then move the ledger key, then refreeze the job, into ``done``.

    The account first, the write a person sees, and a rename by identifier
    asked twice asks for one title; the job last, since its old name is how a
    rerun finds the record. ``refreeze`` takes the library's own name and
    raises if the job cannot take it.
    """
    playlist = planned.playlist
    if planned.rename:
        account.rename_playlist(playlist.remote_id, planned.to)
        done.renamed = True
        done.rekeyed = ledger.rename_set_playlist(
            cfg, playlist.name, planned.to, playlist.remote_id
        )
    if planned.refreeze:
        refreeze(planned.live or planned.to)
        done.refrozen = True
    return done


__all__ = [
    "ADOPT", "ALREADY_MARKED", "ArchiveApplied", "ArchivePlan", "CHUNK", "CREATE",
    "FOLDER_PREFIX", "MARK", "NOT_LISTED", "RETITLED", "REUSE", "RenameApplied", "RenamePlan",
    "SetApplied", "SetPlan", "SetRow", "apply_archive", "apply_rename", "apply_set",
    "folder_name", "plan_archive", "plan_rename", "plan_set",
]
