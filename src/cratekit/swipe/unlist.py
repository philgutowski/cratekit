"""Taking each disliked version off the account's synced playlists (U1001).

``swipe apply`` (U991) leaves a record of every version a dislike took out of
the collection (:func:`cratekit.swipe.store.off_account`). The version is
tombstoned already, so no sync brings it back; this makes the account agree,
at the next attended sync (decision 4 of the swipe app, #1148).

WHICH PLAYLISTS. Only those the library syncs, :func:`cratekit.sync.removed.synced`
names: the downloaded ones, the swept, the taken and the paired. The hearts are
never read and never written; a heart is the next card's.

EACH PLAYLIST IS READ WHOLE OR LEFT. Through ``sync removed``'s own reader; one
that cannot be read, is short of the count it declares, reads empty while the
account's listing says it holds tracks, or is no longer listed, is left and
named, and while any but an unlisted one is left no version is settled, so the
next pass reads it again. ONE THE ACCOUNT NO LONGER LISTS HOLDS NOTHING AND
BLOCKS NO SETTLE (U1038), the card's call: a playlist is retired only once the
listing omits it, so the retired ones are among these. Unlike ``sync removed``,
its id is not opened, so a live playlist the listing left out is settled past
(a residual of U1038).

EACH READ WHOLE IS HELD, in ``sync removed``'s own store (U1037,
:mod:`cratekit.sync.removed_kept`), and a playlist the account lists with the
count and the last updated stamp it listed when that verb or this one read it
whole is answered from that read for no call, for up to
:data:`~cratekit.sync.removed_kept.MARKED_FOR`. One written since is read
again. A run the call ceiling or the hour stops keeps what it read, and the
playlists the waiting versions were downloaded from are read first.

WHICH TRACK, by ``sync removed``'s three tests in order, each one able to say
only "this is it" or "not sure":

1. the provider id the version was downloaded under, when the listing holds it;
2. else its ISRC, when exactly one listed track carries it;
3. else its folded artist and its FULL title, version included, when exactly
   one listed track carries both and none carries an ISRC that disagrees. ``sync removed`` folds the version away,
   which errs toward keeping there and would err toward taking here, so a
   different mix of one title is never taken off.

Two candidates under a test is a doubt: the track stays on the playlist and the
plan says so. A version with no provider id and no ISRC is matched by the
third test alone.

A VERSION'S IDENTITY (U1038) is its download report's, found by the file the
report names; else, since the landing files it somewhere else, the provider id
the landing's own record gave its collection row (U150); and only then its
artist and title, the title's ``KEY - BPM`` head read off, since no listing
carries the head a landing stamps.

THE PLAN READS AND WRITES NOTHING. Its digest binds the explicit gate. The apply
reserves each removal in the outbound ledger before the call, which is the one
record the client takes as vouching, for those tracks alone, for a playlist the
product did not make,
and settles what the account said came off, releasing the reservation either
way. A track the ledger records as taken off a playlist for this version is
never taken off it again: one there now was put back by a person.

Layer: swipe. It opens no database and calls no account itself; the verb hands
it the reads and the client.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from cratekit.acquire import match
from cratekit.core import config, locations
from cratekit.core.cause import CratekitError, refuse
from cratekit.intake import cli as intake_cli
from cratekit.modules.outbound import ledger
from cratekit.modules.outbound.service import RemoteAccount
from cratekit.swipe import store
from cratekit.sync import playlists, removed, removed_kept

_ORIGIN = ("swipe", "unlist")

#: How a synced playlist read; every state but READ leaves the playlist alone.
READ = "read"
UNLISTED = "unlisted"
UNREADABLE = "unreadable"
SHORT = "short"
EMPTY = "empty"

#: What a step does to one version on one playlist.
TAKE = "take-off"
LEFT = "left-alone"

#: Why a version is left on a playlist that lists it.
PUT_BACK = "taken off before for this dislike, so the one there now was put back by a person"


@dataclass(frozen=True, slots=True)
class Version:
    """One disliked version, as the plan matches it."""

    arrival: int
    artist: str
    title: str
    wanted: match.Wanted

    def said(self) -> str:
        return f"{self.artist or 'unknown artist'} - {self.title or 'untitled'}"


@dataclass(frozen=True, slots=True)
class Read:
    """One synced playlist as the account lists it now, or why it is left."""

    playlist: str
    name: str
    state: str
    why: str = ""
    #: Every listed track by its provider id, as the matcher reads it.
    tracks: Mapping[str, match.Wanted] = field(default_factory=dict)
    #: Whether a held read answered it, for no call (U1037); never digested.
    held: bool = False

    @property
    def whole(self) -> bool:
        return self.state == READ

    @property
    def blocks(self) -> bool:
        """Whether this read stops every settle: any not whole but an unlisted one (U1038)."""
        return self.state not in (READ, UNLISTED)


@dataclass(frozen=True, slots=True)
class Step:
    """What the plan does about one version on one playlist that lists it."""

    playlist: str
    name: str
    version: Version
    action: str
    take: tuple[str, ...] = ()
    why: str = ""


class Taking:
    """What a plan of ``steps`` and ``settles`` takes and whether it writes, shared with
    ``swipe unheart``'s plan (U1002)."""

    __slots__ = ()
    steps: tuple[Any, ...]
    settles: tuple[int, ...]

    @property
    def takes(self) -> tuple[Any, ...]:
        return tuple(one for one in self.steps if one.action == TAKE)

    @property
    def writes(self) -> bool:
        return bool(self.takes or self.settles)


@dataclass(frozen=True, slots=True)
class Plan(Taking):
    """Every step, every playlist left, and the versions an apply settles."""

    steps: tuple[Step, ...] = ()
    left: tuple[Read, ...] = ()
    settles: tuple[int, ...] = ()
    queued: int = 0

    def identity(self) -> dict[str, Any]:
        """What the digest covers: every step, every playlist left, every settlement."""
        return {
            "kind": "swipe.unlist",
            "steps": [
                [one.playlist, one.version.arrival, one.action, sorted(one.take), one.why]
                for one in self.steps
            ],
            "left": [[one.playlist, one.state, one.why] for one in self.left],
            "settles": sorted(self.settles),
        }


@dataclass
class Unlisted:
    """What an apply took off, by playlist, for the report and a failure part way."""

    taken: dict[str, list[str]] = field(default_factory=dict)
    settled: tuple[int, ...] = ()

    @property
    def count(self) -> int:
        return sum(len(ids) for ids in self.taken.values())


def queued(records: Sequence[store.OffAccount], settled: Iterable[int]) -> tuple[store.OffAccount, ...]:
    """Every recorded version no pass has settled, in arrival order."""
    done = frozenset(settled)
    return tuple(one for one in records if one.arrival not in done)


def versions(
    waiting: Sequence[store.OffAccount],
    found: Sequence[removed.Downloaded],
    *,
    landed: Mapping[str, str] | None = None,
    bare: Callable[[str], str] = str,
) -> tuple[Version, ...]:
    """Each waiting version with the identity its download gave it (U1038).

    The report naming its file first; else ``landed``, the provider id the
    landing's record gave its content row, with the reported row of that id when
    one is found; else its artist and its title as ``bare`` reads it, head off.
    """
    reported: dict[str, match.Wanted] = {}
    by_ref: dict[str, match.Wanted] = {}
    for one in found:
        for row in one.rows:
            for path in row.paths:
                reported.setdefault(locations.norm_for_compare(str(path)), row.wanted)
            if row.wanted.ref:
                by_ref.setdefault(str(row.wanted.ref), row.wanted)
    return tuple(
        Version(
            arrival=one.arrival,
            artist=one.artist,
            title=one.title,
            wanted=_identity(one, reported, by_ref, landed or {}, bare),
        )
        for one in waiting
    )


def _identity(
    one: store.OffAccount,
    reported: Mapping[str, match.Wanted],
    by_ref: Mapping[str, match.Wanted],
    landed: Mapping[str, str],
    bare: Callable[[str], str],
) -> match.Wanted:
    """One version's identity, by the first of the three sources that names it."""
    held = reported.get(locations.norm_for_compare(one.location.strip()))
    if held is not None:
        return held
    title = bare(one.title).strip() or one.title
    ref = str(landed.get(str(one.content_id)) or "").strip()
    if ref:
        return by_ref.get(ref) or match.Wanted(artist=one.artist, title=title, ref=ref)
    return match.Wanted(artist=one.artist, title=title)


def read(
    found: Any,
    playlist_id: str,
    listed: Mapping[str, Any],
    names: Mapping[str, str] | None = None,
    kept: removed_kept.SyncedReads | None = None,
) -> Read:
    """One synced playlist from a held read, else through ``sync removed``'s reader, or why it is left.

    ``kept`` answers a playlist listed unchanged since it was read whole, and
    holds each read made now, dropping a held one this read finds not whole.
    """
    shown = listed.get(playlist_id)
    name = shown.name if shown is not None else (names or {}).get(playlist_id, "")
    held = kept.tracks(playlist_id, shown) if kept is not None else None
    if held is not None:
        return Read(playlist_id, name, READ, tracks=held, held=True)
    made = _read(found, playlist_id, shown, name)
    if kept is not None:
        kept.keep(playlist_id, shown, made[1])
    return made[0]


def _read(found: Any, playlist_id: str, shown: Any, name: str) -> tuple[Read, removed.Listing]:
    """The read, and the listing the store holds it by."""
    if shown is None:
        return _left(Read(
            playlist_id, name, UNLISTED,
            "the account no longer lists it, so it holds nothing and blocks no settle",
        ))
    try:
        readable = intake_cli.list_playlist_readable(
            found, playlist_id, again="run crate swipe unlist again"
        )
    except CratekitError as exc:
        if exc.cause.reason not in playlists.PER_PLAYLIST_REASONS:
            raise
        return _left(Read(playlist_id, name, UNREADABLE, exc.cause.message))
    if readable.short is not None:
        block = readable.short.block()
        return _left(Read(
            playlist_id, name, SHORT,
            f"listed {block.get('listed')} of the {block.get('declared')} tracks it declares",
        ))
    if not readable.order and shown.tracks != 0:
        return _left(Read(
            playlist_id, name, EMPTY, "read with no tracks and nothing says it holds none"
        ))
    listing = removed.whole_listing(playlist_id, name, readable)
    return Read(playlist_id, name, READ, tracks=listing.tracks), listing


def _left(one: Read) -> tuple[Read, removed.Listing]:
    """A read not whole, with the listing that drops any held read of it."""
    return one, removed.Listing(account=one.playlist, name=one.name, state=removed.UNREADABLE)


def ordered(
    waiting: Sequence[store.OffAccount],
    found: Sequence[removed.Downloaded],
    synced: Sequence[str],
) -> tuple[str, ...]:
    """The synced playlists, those a waiting version was downloaded from first (U1037)."""
    files = {locations.norm_for_compare(one.location.strip()) for one in waiting}
    first = [
        one.account
        for one in found
        if any(
            locations.norm_for_compare(str(path)) in files
            for row in one.rows
            for path in row.paths
        )
    ]
    among = set(synced)
    return tuple(dict.fromkeys([*(one for one in first if one in among), *synced]))


def _code(wanted: match.Wanted) -> str:
    return str(wanted.isrc or "").strip().upper()


def _named(wanted: match.Wanted) -> tuple[str, str] | None:
    """The folded artist and full title, version included, or None when either folds to nothing."""
    artist, title = match.fold(wanted.artist), match.fold(wanted.listed)
    return (artist, title) if artist and title else None


def matched(version: Version, tracks: Mapping[str, match.Wanted]) -> tuple[tuple[str, ...], str]:
    """The listed track that is this version, by the three tests in order, or why none is taken.

    Returns ``((id,), "")`` for a match, ``((), why)`` for a doubt, and
    ``((), "")`` when the playlist does not list it.
    """
    ref = str(version.wanted.ref or "")
    if ref and ref in tracks:
        return (ref,), ""
    code = _code(version.wanted)
    if code:
        sharing = sorted(one for one, wanted in tracks.items() if _code(wanted) == code)
        if len(sharing) == 1:
            return (sharing[0],), ""
        if sharing:
            return (), f"{len(sharing)} listed tracks carry its ISRC, so none is taken off"
    named = _named(version.wanted)
    if named is None:
        return (), ""
    # AN ISRC THAT DISAGREES IS ANOTHER RECORDING (a remaster, a re-release),
    # however its name reads, so the title never takes it.
    sharing = sorted(
        one
        for one, wanted in tracks.items()
        if _named(wanted) == named and not (code and _code(wanted) and _code(wanted) != code)
    )
    if len(sharing) == 1:
        return (sharing[0],), ""
    if sharing:
        return (), (
            f"{len(sharing)} listed tracks carry its artist and title, so none is taken off"
        )
    return (), ""


def plan(
    waiting: Sequence[Version],
    reads: Sequence[Read],
    *,
    removed_before: Callable[[int], Mapping[str, Sequence[str]]] = lambda _arrival: {},
) -> Plan:
    """Each waiting version against each synced playlist read whole.

    ``removed_before`` is what the ledger records as taken off for an arrival,
    by playlist. A version settles only when every synced playlist the account
    lists read whole; one it no longer lists is named and blocks nothing (U1038).
    """
    steps: list[Step] = []
    for version in waiting:
        before = removed_before(version.arrival)
        for one in reads:
            if not one.whole:
                continue
            take, why = matched(version, one.tracks)
            if take and set(take) & set(before.get(one.playlist, ())):
                steps.append(Step(one.playlist, one.name, version, LEFT, why=PUT_BACK))
            elif take:
                steps.append(Step(one.playlist, one.name, version, TAKE, take=take))
            elif why:
                steps.append(Step(one.playlist, one.name, version, LEFT, why=why))
    left = tuple(one for one in reads if not one.whole)
    return Plan(
        steps=tuple(steps),
        left=left,
        settles=() if any(one.blocks for one in left) else tuple(one.arrival for one in waiting),
        queued=len(waiting),
    )


def apply(cfg: config.Config, account: RemoteAccount, planned: Plan, done: Unlisted) -> Unlisted:
    """Take each planned track off, reserving it first and settling what landed, into ``done``.

    ``done`` is the caller's, so a raise part way leaves in it what came off.
    The versions settle only once every removal landed.
    """
    for step in planned.takes:
        ledger.reserve_dislike_removal(cfg, step.version.arrival, step.playlist, step.take)
        gone: frozenset[str] = frozenset()
        try:
            gone = frozenset(account.remove_tracks(step.playlist, step.take)) & frozenset(step.take)
        finally:
            ledger.record_dislike_removal(cfg, step.version.arrival, step.playlist, sorted(gone))
        unsaid = [one for one in step.take if one not in gone]
        if unsaid:
            raise refuse(
                "internal-error",
                f"the account answered a removal from {step.playlist} without saying "
                f"{len(unsaid)} asked track(s) are off it, so they are not recorded as "
                f"taken off and no disliked version is settled",
                origin=_ORIGIN,
                detail={"playlist_id": step.playlist, "unsaid": unsaid},
            )
        done.taken.setdefault(step.playlist, []).extend(sorted(gone))
    ledger.settle_dislikes(cfg, planned.settles)
    done.settled = planned.settles
    return done


def payload(planned: Plan, digest: Callable[[Any], str]) -> dict[str, Any]:
    """The ``plan/1`` payload the gate is asked over: one item per track and per playlist left.

    ``digest`` is the CLI layer's, handed in so this module imports nothing from it.
    """
    items: list[dict[str, Any]] = [
        {"id": one.playlist, "kind": "playlist", "name": one.name, "action": LEFT,
         "state": one.state, "why": one.why}
        for one in planned.left
    ]
    for step in planned.steps:
        at = {
            "kind": "track", "playlist": step.playlist, "name": step.name,
            "arrival": step.version.arrival, "artist": step.version.artist,
            "title": step.version.title, "action": step.action,
        }
        if step.action == TAKE:
            items.extend({"id": one, **at} for one in step.take)
        else:
            items.append({"id": "", **at, "why": step.why})
    return {
        "digest": digest(planned.identity()),
        "items": items,
        "totals": {
            "count": len(items),
            "queued": planned.queued,
            "take_off": sum(len(one.take) for one in planned.takes),
            "settles": len(planned.settles),
            "writes": planned.writes,
        },
        "chunk": None,
    }


def shown(planned: Plan) -> dict[str, Any]:
    """What the gate screen says: each track taken off, by playlist, and each playlist left."""
    lists: dict[str, list[str]] = {}
    for step in planned.steps:
        said = step.version.said()
        line = said if step.action == TAKE else f"{said}, left: {step.why}"
        lists.setdefault(step.name or step.playlist, []).append(line)
    said_out: dict[str, Any] = {
        "take off": lists or "nothing: no synced playlist lists a disliked version",
        "removes only": (
            "a version a dislike took out of the collection, from a playlist the library "
            "syncs; never a heart, a playlist, or a track from any other playlist"
        ),
    }
    if planned.left:
        said_out["left alone"] = {
            one.name or one.playlist: one.why for one in planned.left
        }
    if any(one.blocks for one in planned.left):
        said_out["settles"] = (
            "nothing: while a synced playlist the account lists is left, every disliked "
            "version is asked about again at the next pass"
        )
    return said_out


__all__ = [
    "EMPTY", "LEFT", "PUT_BACK", "Plan", "READ", "Read", "SHORT", "Step", "TAKE", "Taking",
    "UNLISTED",
    "UNREADABLE", "Unlisted", "Version", "apply", "matched", "ordered", "payload", "plan", "queued",
    "read", "shown", "versions",
]
