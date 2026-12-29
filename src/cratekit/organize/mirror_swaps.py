"""A mirrored track the service put another release in place of, told from one a person took off (U1242).

The service replaces a track's release with another of the same recording: the
old one leaves every playlist and the new one joins. Read track by track that
is a removal and an addition, and the edit rule (:mod:`mirror_edits`) would
clear the genre and energy of a file nobody touched. So who took a track off is
asked here, by the readings ``sync removed`` (R-2650) and ``sync pair`` (U1112)
have, never a third.

A SWAP is certain, and only by the recording's code: a release gone from a
playlist read whole, whose every row carries the code of a track added to that
playlist (:func:`find`). Two rows of one recording never take one addition. In
the genre tree and Favorites the addition may be on another playlist of the
tree, where a person moved the new release since, and the edit is that move.
The row then follows the new release, and so does each snapshot
(:func:`followed`), so the edit rule reads one track.

A REMOVAL IS A PERSON'S only when nothing says otherwise (:func:`doubt`). It is
kept and named when the playlist lists the row's code on another track, when a
track added there that no row is resembles it by title, or when the catalogue no
longer offers the release, cannot say, or cannot be asked. A track so added is
not queued for download, since it may be the recording the library holds.

WHAT IS KEPT STAYS KEPT ON EACH PLAYLIST IT LEFT until that playlist lists it again
(R-2653's rule), so a withdrawal lifted later is no person's removal, nor is one a
release put back on another playlist leaves behind. Only a failed read is asked
again. The mirror's ledger holds it by playlist
(:func:`cratekit.modules.outbound.ledger.record_mirror_swaps`), apart from the
record ``sync removed`` keeps by release, which one playlist lets go for all.

Layer: modules.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from functools import cached_property
from typing import TYPE_CHECKING

from cratekit.acquire import match
from cratekit.modules.outbound import ledger
from cratekit.modules.outbound import mirror_edits as edits
from cratekit.sync import removed_withdrawn, unavailable

if TYPE_CHECKING:
    from cratekit.modules.outbound.service import PlaylistListing
    from cratekit.sync import removed

#: The trees one track holds one place in, so a new release on another playlist
#: of the tree is the old one moved.
_ONE_PLACE = (edits.GENRE, edits.FAVORITES)

#: Why a track is kept when another release may stand in its place, beside
#: ``removed_withdrawn``'s two reasons.
REPLACED = "replaced"

#: What a person does about a track kept and named here.
_THEN = "so nothing of it is changed; if you took it off, take it off in rekordbox too"


@dataclass(frozen=True)
class Heard:
    """One recorded playlist as the account lists it now, beside its snapshot."""

    place: edits.Place
    remote_id: str
    #: ``None`` for a playlist not read, or served stale.
    listing: PlaylistListing | None
    agreed: frozenset[str]
    #: What the ledger keeps for this playlist, each track to why and since when.
    kept: Mapping[str, tuple[str, str]] = field(default_factory=dict)

    @property
    def alone(self) -> str:
        """What a decision on it covers, as :attr:`mirror_edits.Decision.alone` says it."""
        return self.place.tree if self.place.tree in _ONE_PLACE else self.place.title

    @cached_property
    def on(self) -> frozenset[str]:
        return frozenset() if self.listing is None else frozenset(self.listing.names)

    @cached_property
    def whole(self) -> bool:
        return self.listing is not None and not self.listing.short

    @cached_property
    def gone(self) -> frozenset[str]:
        """What the snapshot holds and a whole listing lacks: a short one says nothing."""
        return self.agreed - self.on if self.whole else frozenset()

    @cached_property
    def _by_code(self) -> dict[str, list[str]]:
        found: dict[str, list[str]] = {}
        for one in self.listing.names if self.listing is not None else ():
            if code := match.isrc_token(self.listing.isrcs.get(one)):
                found.setdefault(code, []).append(one)
        return found

    def carrying(self, code: str, *, new: bool = False) -> list[str]:
        """The tracks listed here under a recording's code, only the added ones when ``new``."""
        return [one for one in self._by_code.get(code, ()) if not (new and one in self.agreed)]


@dataclass(frozen=True, slots=True)
class Swap:
    """One release the service put another of the same recording in place of."""

    old: str
    new: str
    #: The library rows of the recording, which follow the new release.
    rows: tuple[str, ...]


def find(
    heard: Sequence[Heard], owner: Mapping[str, Iterable[str]], code_of: Callable[[str], str]
) -> tuple[Swap, ...]:
    """Every certain swap. ``owner`` is each account track to its rows, ``code_of`` a row's ISRC.

    NOT CERTAIN, so no swap: a row with no code or rows of two, an addition with
    none or gone from another playlist itself, an old release still listed
    anywhere, and one whose snapshot is on a playlist not read whole that does
    not list the new one. An addition beside the old release is taken before one
    on another playlist of its tree, so a move never takes another row's swap.
    """
    left = frozenset().union(*(one.gone for one in heard))
    still = frozenset().union(*(one.on for one in heard))
    taken: set[tuple[str, str]] = set()
    found: dict[str, Swap] = {}

    def take(old: str, code: str, rows: tuple[str, ...], places: Iterable[Heard]) -> None:
        added = [
            (one.place.title, new) for one in places for new in one.carrying(code, new=True)
            if new not in left and (one.place.title, new) not in taken
        ]
        if not added:
            return
        new = added[0][1]
        if any(old in one.agreed and not one.whole and new not in one.on for one in heard):
            return
        taken.update(pair for pair in added if pair[1] == new)
        found[old] = Swap(old, new, rows)

    asked: list[tuple[str, str, tuple[str, ...], list[Heard]]] = []
    for old in sorted(left - still):
        rows = tuple(sorted(str(one) for one in owner.get(old, ()) if str(one)))
        codes = {code_of(one) for one in rows}
        if len(codes) == 1 and "" not in codes:
            asked.append((old, *codes, rows, [one for one in heard if old in one.gone]))
    for old, code, rows, off in asked:
        take(old, code, rows, off)
    for old, code, rows, off in asked:
        if old not in found:
            trees = {one.place.tree for one in off if one.place.tree in _ONE_PLACE}
            take(old, code, rows, [one for one in heard if one not in off and one.place.tree in trees])
    return tuple(found[old] for old in sorted(found))


def waiting(
    heard: Iterable[Heard], owner: Mapping[str, Iterable[str]], code_of: Callable[[str], str],
    swaps: Iterable[Swap],
) -> dict[str, frozenset[str]]:
    """By playlist, each release gone from it with an added one of its recording there, no swap yet (U1246)."""
    followed = {one.old for one in swaps}
    return {
        one.place.title: frozenset(
            old for old in one.gone - followed
            if any((code := code_of(row)) and one.carrying(code, new=True) for row in owner.get(old, ()))
        )
        for one in heard
    }


def renamed(swaps: Iterable[Swap]) -> dict[str, str]:
    """Each old release to the one in its place."""
    return {one.old: one.new for one in swaps}


def under(tracks: Iterable[str], names: Mapping[str, str]) -> frozenset[str]:
    """Tracks with every old release read as the new one in its place."""
    return frozenset(names.get(one, one) for one in tracks)


@dataclass(frozen=True, slots=True)
class Doubt:
    """What is not a person's removal for certain, and what is remembered of it."""

    #: Each removal kept, by its track and :attr:`mirror_edits.Decision.alone`, to why.
    kept: Mapping[tuple[str, str], str] = field(default_factory=dict)
    #: Each added track that may be the release put in a gone one's place, to why.
    beside: Mapping[str, str] = field(default_factory=dict)
    #: What the ledger remembers, by remote playlist and track, ``None`` letting one go.
    record: Mapping[str, Mapping[str, tuple[str, str] | None]] = field(default_factory=dict)


def _said(name: tuple[str, str], track: str) -> str:
    return f"{name[0] or 'no artist'} - {name[1] or 'no title'} ({track})"


def doubt(
    decided: edits.Decided, heard: Sequence[Heard], swaps: Iterable[Swap],
    owner: Mapping[str, Iterable[str]], code_of: Callable[[str], str],
    name_of: Callable[[str], tuple[str, str]], offers: removed.Offers, words: Mapping[str, str],
) -> Doubt:
    """Every removal ``decided`` would carry that a person may not have made, and why.

    ``decided`` reads each swap under its new release, as ``owner`` does, and
    ``heard`` the account's own. The catalogue is asked last, once per release,
    and ``words`` is why each of its two reasons keeps a track.
    """
    swaps = tuple(swaps)
    names = renamed(swaps)
    words = {**words, REPLACED: "the service may have put another release in its place"}
    held = {one.remote_id: ledger.follow_swaps(one.kept, names) for one in heard}
    record: dict[str, dict[str, tuple[str, str] | None]] = {}
    for one in heard:
        for track in held[one.remote_id].keys() & one.on:
            record.setdefault(one.remote_id, {})[track] = None
    since = unavailable.stamp(unavailable.now())

    def off_of(track: str, group: Iterable[Heard]) -> list[Heard]:
        return [one for one in group if track in under(one.gone, names)]

    def said_of(track: str, off: Iterable[Heard], content_id: str) -> str:
        left = {one for each in off for one in each.gone if names.get(one, one) == track}
        return _said(name_of(content_id), ", ".join(sorted(left)))

    def others(off: Iterable[Heard], near: Iterable[Heard], content_id: str) -> dict[str, tuple[str, str]]:
        """The tracks that may be the recording under another release, where it left or may be now."""
        code, name = code_of(content_id), name_of(content_id)
        found = {track: each.listing.names[track] for each in off for track in each.carrying(code)}
        for each in near:
            added = each.carrying(code, new=True)
            found.update({
                track: shown for track, shown in (each.listing.names.items() if each.listing else ())
                if track in added
                or (track not in each.agreed and not owner.get(track) and match.titles_resemble(name, shown))
            })
        return found

    # WHERE A TRACK HOLDS ONE PLACE its other playlists are asked too, and a batch alone.
    groups = [[one for one in heard if one.place.tree == tree] for tree in _ONE_PLACE]
    groups += [[one] for one in heard if one.place.tree == edits.INBOX]
    beside: dict[str, str] = {}
    for group in groups:
        gone = under(frozenset().union(*(one.gone for one in group)), names)
        for track in sorted(gone.difference(*(one.on for one in group))):
            for content_id in sorted(owner.get(track, ()))[:1]:
                off = off_of(track, group)
                mine = said_of(track, off, content_id)
                beside.update({
                    other: f"but it may be the recording the library holds as {mine}, which left the "
                    f"playlist, so it is not queued for download and stays on the account"
                    for other in others(off, group, content_id) if not owner.get(other)
                })

    kept: dict[tuple[str, str], str] = {}
    #: Each track doubted anywhere, to the first reason it was.
    doubted: dict[str, str] = {}
    for one in decided.carried:
        if one.outcome not in edits.REMOVALS:
            continue
        key = (one.track, one.alone)
        near = [each for each in heard if each.place.tree == one.tree and one.to in (None, each.place)]
        off = off_of(one.track, near)
        before = next((held[each.remote_id][one.track] for each in off if one.track in held[each.remote_id]), None)
        mine = said_of(one.track, off, one.content_id)
        if before is not None:
            reason, at = before
            doubted.setdefault(one.track, reason)
            why = words.get(reason, reason)
            kept[key] = f"but a person may not have taken {mine} off: {why}, kept since {unavailable.day(at)}, {_THEN}"
            continue
        if other := others(off, near, one.content_id):
            doubted.setdefault(one.track, REPLACED)
            shown = ", ".join(_said(other[track], track) for track in sorted(other))
            kept[key] = (
                f"but {shown} is on the account there and may be the same recording as {mine} "
                f"under another release, {_THEN}"
            )
            continue
        left = {release for each in off for release in each.gone if names.get(release, release) == one.track}
        for release in sorted(left):
            answer = offers(release)
            if answer is True:
                continue
            reason = removed_withdrawn.NOT_OFFERED if answer is False else removed_withdrawn.UNTOLD
            if offers.told(release):
                doubted.setdefault(one.track, reason)
            kept[key] = f"but a person may not have taken {mine} off: {words[reason]}, {_THEN}"
            break
    # AND A RELEASE REPLACED ELSEWHERE THAT LEFT A PLAYLIST WITH NOTHING IN ITS PLACE, its
    # removal held by the edit rule or not asked about: the snapshot follows the new release,
    # which the catalogue offers, so the next run would read a person's removal there.
    for swap in swaps:
        doubted.setdefault(swap.new, REPLACED)
    # REMEMBERED ON EVERY PLAYLIST IT LEFT, one of a tree not asked today too, BUT NOT WHERE
    # AN EDIT OF IT IS CARRIED: that is a person's, and the run that answers this one's gate
    # would read it kept and hold what was approved.
    carried = {(one.track, one.alone) for one in decided.carried} - set(kept)
    for each in heard:
        left = under(each.agreed, names) - under(each.on, names)
        for track in left & doubted.keys() - held[each.remote_id].keys():
            if (track, each.alone) not in carried:
                record.setdefault(each.remote_id, {})[track] = (doubted[track], since)
    return Doubt(kept, beside, record)


def followed(
    recorded: Mapping[str, ledger.MirrorFolder], swaps: Iterable[Swap]
) -> dict[str, ledger.MirrorFolder]:
    """The ledger's snapshots and placements as :func:`ledger.record_mirror_swaps` leaves them.

    For the run's own readers, of whom none reads what is kept past this point.
    """
    names = renamed(swaps)

    def one_playlist(entry: ledger.MirrorPlaylist) -> ledger.MirrorPlaylist:
        return replace(
            entry, agreed=None if entry.agreed is None else under(entry.agreed, names),
        )

    return {
        name: replace(
            folder,
            playlists={title: one_playlist(entry) for title, entry in folder.playlists.items()},
            placed={title: ledger.follow_swaps(tracks, names) for title, tracks in folder.placed.items()},
        )
        for name, folder in recorded.items()
    }


__all__ = ["REPLACED", "Doubt", "Heard", "Swap", "doubt", "find", "followed", "renamed", "under", "waiting"]
