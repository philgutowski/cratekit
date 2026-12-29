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
longer offers the release, cannot say, or cannot be asked. A track so named
beside a removal is not queued for download, since it may be the recording the
library holds.

THE CATALOGUE'S OWN ANSWER IS KEPT (R-2653) in the record ``sync removed``
keeps, by the mirrored playlist it left, so a withdrawal lifted later does not
read as a person's removal.

Layer: modules.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING

from cratekit.acquire import match
from cratekit.core import config
from cratekit.core.cause import CratekitError
from cratekit.modules.outbound import mirror_edits as edits
from cratekit.sync import removed_withdrawn, unavailable

if TYPE_CHECKING:
    from cratekit.modules.outbound import ledger
    from cratekit.modules.outbound.service import PlaylistListing
    from cratekit.sync import removed

#: The trees one track holds one place in, so a new release on another playlist
#: of the tree is the old one moved.
_ONE_PLACE = (edits.GENRE, edits.FAVORITES)

#: What a person does about a track kept and named here.
_THEN = "so nothing of it is changed; if you took it off, take it off in rekordbox too"


@dataclass(frozen=True, slots=True)
class Heard:
    """One recorded playlist as the account lists it now, beside its snapshot."""

    place: edits.Place
    remote_id: str
    #: ``None`` for a playlist not read, or served stale.
    listing: PlaylistListing | None
    agreed: frozenset[str]

    @property
    def on(self) -> frozenset[str]:
        return frozenset() if self.listing is None else frozenset(self.listing.names)

    @property
    def whole(self) -> bool:
        return self.listing is not None and not self.listing.short

    @property
    def gone(self) -> frozenset[str]:
        """What the snapshot holds and a whole listing lacks: a short one says nothing."""
        return self.agreed - self.on if self.whole else frozenset()

    def carrying(self, code: str, *, new: bool = False) -> list[str]:
        """The tracks listed here under a recording's code, only the added ones when ``new``."""
        if self.listing is None or not code:
            return []
        return [
            one for one in self.listing.names
            if match.isrc_token(self.listing.isrcs.get(one)) == code and not (new and one in self.agreed)
        ]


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


def renamed(swaps: Iterable[Swap]) -> dict[str, str]:
    """Each old release to the one in its place."""
    return {one.old: one.new for one in swaps}


def under(tracks: Iterable[str], names: Mapping[str, str]) -> frozenset[str]:
    """Tracks with every old release read as the new one in its place."""
    return frozenset(names.get(one, one) for one in tracks)


def timed(times: Mapping[str, str], names: Mapping[str, str]) -> dict[str, str]:
    """Times by track, an old release's read as the new one's where that has none of its own."""
    return {**{names[one]: at for one, at in times.items() if one in names},
            **{one: at for one, at in times.items() if one not in names}}


@dataclass(frozen=True, slots=True)
class Doubt:
    """What is not a person's removal for certain, and what the catalogue said of it."""

    #: Each track whose removal is kept, to why, and each added track beside one.
    kept: Mapping[str, str] = field(default_factory=dict)
    beside: Mapping[str, str] = field(default_factory=dict)
    #: The releases to record as kept (R-2653), and those to let go.
    record: Mapping[str, removed_withdrawn.Kept | None] = field(default_factory=dict)


def _said(name: tuple[str, str], track: str) -> str:
    return f"{name[0] or 'no artist'} - {name[1] or 'no title'} ({track})"


def doubt(
    cfg: config.Config, decided: edits.Decided, heard: Sequence[Heard], swaps: Iterable[Swap],
    owner: Mapping[str, Iterable[str]], code_of: Callable[[str], str],
    name_of: Callable[[str], tuple[str, str]], offers: removed.Offers, words: Mapping[str, str],
) -> Doubt:
    """Every removal ``decided`` would carry that a person may not have made, and why.

    ``decided`` reads each swap under its new release, as ``owner`` does, and
    ``heard`` the account's own. The catalogue is asked last, once per release,
    and ``words`` is why each reason the record holds keeps a track.
    """
    names = renamed(swaps)
    before, unread = _recorded(cfg)
    kept: dict[str, str] = {}
    beside: dict[str, str] = {}
    record: dict[str, removed_withdrawn.Kept | None] = {
        release: None for release, one in before.items()
        if any(each.whole and each.remote_id in one.playlists and release in each.on for each in heard)
    }
    for one in decided.carried:
        if one.outcome not in edits.REMOVALS or one.track in kept:
            continue
        off = [
            each for each in heard
            if each.place.tree == one.tree
            and (one.to is None or each.place == one.to)
            and one.track in under(each.gone, names)
        ]
        # WHERE THE RECORDING MAY BE NOW: a tree a track holds one place in is asked whole.
        near = [each for each in heard if each.place.tree == one.tree] if one.tree in _ONE_PLACE else off
        releases = sorted({track for each in off for track in each.gone if names.get(track, track) == one.track})
        name, code = name_of(one.content_id), code_of(one.content_id)
        mine = _said(name, ", ".join(releases))
        others = {track: each.listing.names[track] for each in off for track in each.carrying(code)}
        for each in near:
            others.update({track: each.listing.names[track] for track in each.carrying(code, new=True)})
            others.update({
                track: shown for track, shown in (each.listing.names.items() if each.listing else ())
                if track not in each.agreed and not owner.get(track) and match.titles_resemble(name, shown)
            })
        if others:
            shown = ", ".join(_said(others[track], track) for track in sorted(others))
            kept[one.track] = (
                f"but {shown} is on the account there and may be the same recording as {mine} "
                f"under another release, {_THEN}"
            )
            beside.update({
                track: f"but it may be the recording the library holds as {mine}, which left the "
                f"playlist, so it is not queued for download and stays on the account"
                for track in others if not owner.get(track)
            })
            continue
        for release in releases:
            held = before.get(release)
            if held is not None and release not in record:
                why = f"{words[held.reason]}, kept since {unavailable.day(held.first)}"
            elif unread:
                why = unread
            else:
                answer = offers(release)
                if answer is True:
                    continue
                reason = removed_withdrawn.NOT_OFFERED if answer is False else removed_withdrawn.UNTOLD
                why = words[reason]
                if offers.told(release):
                    record[release] = removed_withdrawn.Kept(
                        release=release, reason=reason,
                        playlists=tuple(sorted(each.remote_id for each in off)),
                        first=unavailable.stamp(unavailable.now()),
                    )
            kept[one.track] = f"but a person may not have taken {_said(name, release)} off: {why}, {_THEN}"
            break
    return Doubt(kept, beside, record)


def _recorded(cfg: config.Config) -> tuple[dict[str, removed_withdrawn.Kept], str]:
    """The releases kept since the service took them off, or why they could not be read."""
    try:
        return removed_withdrawn.WithdrawnRecord(cfg).read(), ""
    except CratekitError as exc:
        return {}, exc.cause.message


def following(
    heard: Sequence[Heard], swaps: Iterable[Swap], decided: edits.Decided, kept: Mapping[str, str]
) -> dict[str, frozenset[str]]:
    """Each old release to the remote playlists whose snapshot follows it to the new one.

    NOT ONE THAT LISTS NEITHER AND WHOSE REMOVAL IS KEPT: a snapshot naming the
    new release there would read on the next run as a person taking it off. The
    row still sits on it in rekordbox, so that run mirrors the new release there.
    """
    held = {
        (one.track, one.to.title if one.to is not None else one.tree)
        for one in decided.decisions if one.outcome == edits.HELD and one.track in kept
    }
    return {
        swap.old: frozenset(
            one.remote_id for one in heard
            if swap.new in one.on or not {(swap.new, one.place.title), (swap.new, one.place.tree)} & held
        )
        for swap in swaps
    }


def followed(
    recorded: Mapping[str, ledger.MirrorFolder], swaps: Iterable[Swap], where: Mapping[str, frozenset[str]]
) -> dict[str, ledger.MirrorFolder]:
    """The ledger's view as :func:`ledger.record_mirror_swaps` leaves it, for a run's readers."""
    names = renamed(swaps)

    def one_playlist(entry: ledger.MirrorPlaylist) -> ledger.MirrorPlaylist:
        mine = {old: new for old, new in names.items() if entry.remote_id in where.get(old, ())}
        return entry if entry.agreed is None or not mine else replace(entry, agreed=under(entry.agreed, mine))

    return {
        name: replace(
            folder,
            playlists={title: one_playlist(entry) for title, entry in folder.playlists.items()},
            placed={title: timed(tracks, names) for title, tracks in folder.placed.items()},
        )
        for name, folder in recorded.items()
    }


__all__ = ["Doubt", "Heard", "Swap", "doubt", "find", "followed", "following", "renamed", "timed", "under"]
