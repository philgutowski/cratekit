"""The three way merge of one playlist pair: the last sync, the account now, rekordbox now.

U130. A pair is an account playlist and the rekordbox playlist marked to stay
the same list. This decides the list now from four sequences alone, each side
now and at the last sync, reading and writing nothing, so every rule is
drivable without a database, an account or a gate.

**THE KEYS ARE THE CALLER'S.** Both sides arrive in one key space, so this
never asks what a key means. ``sync/pair_plan.py`` gives a rekordbox row the
account has no match for a key of its own, so it is kept in rekordbox and
never asked off the account.

**EACH SIDE HAS ITS OWN BASE.** The sides can rightly differ after a sync, so
each side's changes are measured against what it held, and a track a side
never held is never read as one it removed.

**THE RULE.** A track is kept when a side holds it and no side removed it, or
when a side added it and the other's removal is not known to be later, so
nothing is lost unless its removal is the later change. A track taken out and
put back counts as added: a new membership row in rekordbox, a later added
date on the account (U202, R-990).

**THE LATER OF TWO OPPOSITE CHANGES WINS (U202).** A track added on one side
and removed on the other goes the way of the later change. A moment at or
before ``Base.synced``, or with no zone, is unknown. Where either moment is
unknown, as a removal's usually is, the addition wins, and every such call is
returned (``Merged.calls``) so the gate names it. A tie keeps the track.

**A TRACK THE CALLER KNOWS WAS TAKEN OFF IS (R-3026).** ``taken_off`` names a track the
last write put on the account itself, unrecorded in either base, that a person took off
in rekordbox since. It is no addition, so it is not weighed as one.

**THE FIRST SYNC ADDS ONLY.** With no base nothing can have been removed.

**THE ORDER FOLLOWS THE SIDE THAT CHANGED ORDER.** Rekordbox leads when it
alone changed relative order since the base; the account leads otherwise.
The leading order stands, and each track only the other side holds goes
right after the track it follows there, so a track added mid playlist stays
mid playlist.

**EXCEPT WHERE THE BASE'S TWO SIDES DISAGREE ON ORDER (R-1404).** Such a base
records a rekordbox order that never crossed to the account (U231 writes no
account order outside GIG READY), so with neither side changed since,
rekordbox leads rather than the account putting its older order back. The
account still leads when it changed order since the base.

**EXCEPT ON THE FIRST SYNC OF A PAIR WHOSE ACCOUNT ORDER IS NOT KEPT (R-1416).**
With ``order_kept`` false, no stopped write handed in (U234) and rekordbox
holding a track, rekordbox leads, or its order is lost for good. Its order
then stands until the account changes order. An empty rekordbox playlist is
led by the account.

**A TRACK THE ACCOUNT LISTS AND CANNOT READ GOES WHERE IT LISTS IT, WHERE THE ACCOUNT
LEADS (R-3043).** ``Side.listed`` is the account's order with such tracks among it. It
places a row rekordbox holds and decides nothing else, neither what is kept nor who leads.
The caller puts one that keeps rekordbox's place there too (R-3080, R-3106,
:func:`standing_as`), since the row before it may itself have moved.

**A MOVE OF SUCH A TRACK THERE IS A CHANGE OF THE ACCOUNT'S ORDER (R-3054).** ``keys`` cannot
show one, so the caller says so (``Side.reordered``), and the account leads over an order
made in rekordbox since, as it does for a track that reads. SO IT DOES OVER REKORDBOX'S ORDER
the last sync left owed (R-3110), only where the caller takes the move as the later of the two
(``Side.newer``). Not over one the base alone says is owed (R-1404).

**AFTER A WRITE STOPPED PART WAY THROUGH ITS ORDER, CHANGED SINCE THAT WRITE
(U225).** The caller hands in what it left (:class:`Stopped`), and each
side's change of order is measured against that instead of the base, so the
write's own moves are never read as a person's reorder. With neither side
changed since, the side that led it leads again and its order is finished.

**AND THE SAME AFTER A SYNC THAT SKIPPED A SIDE (R-3038) OR STOPPED (R-3044).** It moves no base, so
against the base the order it wrote reads as a person's. The caller hands in the
order it left on each side the same way, or a later stop's. WHICH TRACKS each
side held is read against the base still. A track that sync could not read has no
place there: the caller says whether it was moved (R-3042), and then the account does lead,
over a stopped order still to finish too, which it does not end (R-3049).

Layer: modules.
"""

from __future__ import annotations

from bisect import bisect_left
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from types import MappingProxyType

#: The two sides, as a leading side is named.
ACCOUNT = "account"
REKORDBOX = "rekordbox"

#: What a call between an addition on one side and a removal on the other came to.
ADDITION_LATER = "addition-later"
REMOVAL_LATER = "removal-later"
TIME_UNKNOWN = "time-unknown"

#: No moments, the default a side that knows none carries.
_NO_MOMENTS: Mapping[str, datetime] = MappingProxyType({})


def distinct(keys: Iterable[str]) -> tuple[str, ...]:
    """The keys in order, each once at its first position, empties dropped.

    A second copy is not a second track, so copies are left where they are.
    """
    return tuple(dict.fromkeys(str(key) for key in keys if str(key)))


@dataclass(frozen=True, slots=True)
class Side:
    """One side as a sync reads it: its tracks in order, the ones it put back, and when.

    ``readded`` is the tracks it took out and put back since the base (U202);
    a key it does not hold is ignored. ``added_at`` and ``removed_at`` say
    when, where the side can (U202); a missing key is a moment unknown.
    ``listed`` is ``keys`` with the tracks it lists and cannot read in their
    places (R-3043), read only where it leads; empty says it has none to place.
    ``reordered`` says a person moved one of those since the order each side's change is
    measured against (R-3054), read of the account alone. ``newer`` says that move is taken
    as later than the sync that left it (R-3110), the list being in no order known from before.
    """

    keys: tuple[str, ...]
    readded: frozenset[str] = frozenset()
    added_at: Mapping[str, datetime] = _NO_MOMENTS
    removed_at: Mapping[str, datetime] = _NO_MOMENTS
    listed: tuple[str, ...] = ()
    reordered: bool = False
    newer: bool = False

    def __post_init__(self) -> None:
        object.__setattr__(self, "keys", distinct(self.keys))
        object.__setattr__(self, "listed", distinct(self.listed))
        object.__setattr__(self, "added_at", MappingProxyType(dict(self.added_at)))
        object.__setattr__(self, "removed_at", MappingProxyType(dict(self.removed_at)))


@dataclass(frozen=True, slots=True)
class Base:
    """What each side held when the previous sync finished, in order, and when it finished.

    ``synced`` is the moment that sync recorded, or None when it is not known;
    a change dated at or before it was not made since it (U202).
    """

    account: tuple[str, ...]
    rekordbox: tuple[str, ...]
    synced: datetime | None = None
    #: R-3025. The base each side's change of order is measured against, where it is not this one.
    order: Base | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "account", distinct(self.account))
        object.__setattr__(self, "rekordbox", distinct(self.rekordbox))


@dataclass(frozen=True, slots=True)
class Stopped:
    """What a write stopped part way through its account order left, as the order rule reads it (U225).

    ``account`` is the order it was writing, ``rekordbox`` rekordbox's order
    when it began, and ``leader`` the side that led it.
    """

    account: tuple[str, ...]
    rekordbox: tuple[str, ...]
    leader: str
    #: R-3042. A track that write could not read reads now, and a person had moved it.
    unseen_moved: bool = False

    def __post_init__(self) -> None:
        object.__setattr__(self, "account", distinct(self.account))
        object.__setattr__(self, "rekordbox", distinct(self.rekordbox))


@dataclass(frozen=True, slots=True)
class Call:
    """One track added on one side and removed on the other since the last sync, decided (U202).

    ``added_at`` and ``removed_at`` are the two moments as the merge read them,
    None where unknown. The later one wins; unknown, or a tie, keeps the track.
    """

    key: str
    #: The side that added it; the other side removed it.
    added_on: str
    added_at: datetime | None
    removed_at: datetime | None

    @property
    def outcome(self) -> str:
        if self.added_at is None or self.removed_at is None:
            return TIME_UNKNOWN
        return REMOVAL_LATER if self.removed_at > self.added_at else ADDITION_LATER

    @property
    def kept(self) -> bool:
        return self.outcome != REMOVAL_LATER

    @property
    def removed_on(self) -> str:
        return REKORDBOX if self.added_on == ACCOUNT else ACCOUNT


@dataclass(frozen=True, slots=True)
class Merged:
    """The list both sides should hold, and what each side must do to hold it.

    Additions are in ``order``, removals in the side's own order, the order a
    write should take them.
    """

    order: tuple[str, ...]
    leader: str
    first: bool
    add_account: tuple[str, ...] = ()
    remove_account: tuple[str, ...] = ()
    add_rekordbox: tuple[str, ...] = ()
    remove_rekordbox: tuple[str, ...] = ()
    #: Tracks a side removed that the other side added again, and kept.
    readded_over_removal: tuple[str, ...] = field(default=())
    #: U202. Every track added on one side and removed on the other, decided.
    calls: tuple[Call, ...] = field(default=())

    @property
    def changes(self) -> int:
        return (
            len(self.add_account)
            + len(self.remove_account)
            + len(self.add_rekordbox)
            + len(self.remove_rekordbox)
        )


def order_changed(now: Sequence[str], base: Sequence[str]) -> bool:
    """Whether the tracks held both now and at the base stand in another order."""
    held_now = set(now)
    held_then = set(base)
    return [key for key in now if key in held_then] != [key for key in base if key in held_now]


def out_of_run(was: Sequence[str], now: Sequence[str], among: Iterable[str]) -> frozenset[str]:
    """The keys of ``among`` that stand elsewhere in ``now`` than in ``was``, of those both hold.

    The unmoved keys are the heaviest common run, each key outside ``among``
    weighed above all of ``among`` together, so the others hold still and a key
    of ``among`` outside the run is moved.
    """
    common = set(was) & set(now)
    light = set(among)
    place = {one: index for index, one in enumerate(one for one in distinct(was) if one in common)}
    here = [one for one in distinct(now) if one in common]
    heavy = len(here) + 1
    # The heaviest chain through ``here`` rising in ``was``, via a Fenwick tree.
    tree: list[tuple[int, int]] = [(0, -1)] * (len(place) + 1)
    back: list[int] = []
    best: list[int] = []
    for index, one in enumerate(here):
        at, top = place[one], (0, -1)
        while at > 0:
            top = max(top, tree[at])
            at -= at & -at
        value = top[0] + (1 if one in light else heavy)
        best.append(value)
        back.append(top[1])
        at = place[one] + 1
        while at <= len(place):
            tree[at] = max(tree[at], (value, index))
            at += at & -at
    held: set[str] = set()
    step = max(range(len(here)), key=best.__getitem__, default=-1)
    while step >= 0:
        held.add(here[step])
        step = back[step]
    return frozenset(one for one in here if one in light and one not in held)


def moved_among(
    was: Sequence[str],
    now: Sequence[str],
    tracks: Iterable[str],
    beside: Iterable[str],
    *,
    in_doubt: bool = False,
    surely: bool = False,
) -> frozenset[str]:
    """The ``tracks`` moved between two orders, judged by the ones ``beside`` them, over what both hold (R-3042).

    By the fewest moves that explain it: one is moved where it fits no longest run of
    ``beside`` that kept its order, so a track others were moved past is not. With
    ``in_doubt`` one that fits some such run and not another is moved too. With ``surely``
    one is not where a move of another explains it in as few (R-3082).
    """
    then = {key: index for index, key in enumerate(distinct(was))}
    since = {key: index for index, key in enumerate(distinct(now)) if key in then}
    held = set(beside)
    moved = set()
    for one in tracks:
        if one not in since:
            continue
        run = [key for key in since if key in held and key != one]
        before = _rising([then[key] for key in run])
        after = _rising([-then[key] for key in reversed(run)])[::-1]
        longest = max(before, default=0)
        ends = {-1: 0, 1: 0}
        crossed = False
        for key, up, down in zip(run, before, after, strict=True):
            side = -1 if since[key] < since[one] else 1
            if side != (-1 if then[key] < then[one] else 1):
                crossed = crossed or up + down - 1 == longest
            else:
                ends[side] = max(ends[side], up if side < 0 else down)
        if sum(ends.values()) + surely < longest or in_doubt and crossed:
            moved.add(one)
    return frozenset(moved)


def passed_by(track: str, now: Sequence[str], was: Sequence[str]) -> frozenset[str]:
    """The tracks ``track``, which both orders hold, changed sides with between them (R-3042)."""
    both = set(now) & set(was)
    before = both.intersection(was[: was.index(track)])
    return before ^ both.intersection(now[: now.index(track)])


def crossed(one: Sequence[str], other: Sequence[str]) -> frozenset[str]:
    """The keys both orders hold that stand on another side of some such key in each (R-3053)."""
    place = {key: index for index, key in enumerate(distinct(other))}
    both = [key for key in distinct(one) if key in place]
    lowest_after = [len(place)] * (len(both) + 1)
    for index in range(len(both) - 1, -1, -1):
        lowest_after[index] = min(lowest_after[index + 1], place[both[index]])
    found = set()
    highest = -1
    for index, key in enumerate(both):
        if highest > place[key] or lowest_after[index + 1] < place[key]:
            found.add(key)
        highest = max(highest, place[key])
    return frozenset(found)


def stands_as(track: str, now: Sequence[str], was: Sequence[str]) -> bool:
    """Whether both orders hold ``track`` and it changed sides with nothing between them (R-3049)."""
    return track in now and track in was and not passed_by(track, now, was)


def surely_moved(track: str, was: Sequence[str], now: Sequence[str]) -> bool:
    """Whether ``track``, which both orders hold, is itself moved in every reading of the fewest moves between them (R-3116).

    No longest run that kept its order holds it. One that may as well have stood while others
    were moved past it is not. More moves than the fewest may have been made, which no order says.
    """
    then = {key: index for index, key in enumerate(distinct(was))}
    shown = [key for key in distinct(now) if key in then]
    at = shown.index(track)
    beside = [key for index, key in enumerate(shown) if (index < at) == (then[key] < then[track])]

    def longest(keys: Sequence[str]) -> int:
        return max(_rising([then[key] for key in keys]))

    return longest(beside) < longest(shown)


def _rising(values: Sequence[int]) -> list[int]:
    """How long the longest rising run ending at each value is."""
    ends: list[int] = []
    lengths = []
    for value in values:
        at = bisect_left(ends, value)
        ends[at : at + 1] = [value]
        lengths.append(at + 1)
    return lengths


def fewest_moves(was: Sequence[str], now: Sequence[str]) -> int:
    """The fewest tracks that have to move for ``was`` to stand as ``now``, over what both hold (U1224)."""
    then = {key: index for index, key in enumerate(distinct(was))}
    held = [then[key] for key in distinct(now) if key in then]
    return len(held) - max(_rising(held), default=0)


def placed(leading: Sequence[str], other: Sequence[str]) -> tuple[str, ...]:
    """The leading order, with each track only ``other`` holds put after its predecessor.

    A run of new tracks keeps its own order; one with nothing placed before it
    goes at the start.
    """
    result = list(distinct(leading))
    at = {key: index for index, key in enumerate(result)}
    anchor = -1
    for key in distinct(other):
        if key in at:
            anchor = at[key]
            continue
        anchor += 1
        result.insert(anchor, key)
        at = {held: index for index, held in enumerate(result)}
    return tuple(result)


def standing_as(
    leading: Sequence[str],
    other: Sequence[str],
    tracks: Iterable[str],
    listed: Sequence[str],
    late: Collection[str] = frozenset(),
) -> tuple[tuple[str, ...], frozenset[str]]:
    """``leading`` with each of ``tracks`` put on the side of every key it is on in ``other``, and those with no such place (R-3080).

    ``other`` holds every one. The rest of ``leading`` stands. One has no such place where
    ``leading`` has a key ``other`` puts behind it ahead of one it puts before it, and is left
    out. A key ``other`` lacks goes on the side of it ``listed``, the account's own order, has,
    and one of ``late``, those ``other`` gained since the last sync, stays ahead of it where
    ``listed`` has it so (R-3106).
    """
    result = list(distinct(leading))
    rows = distinct(other)
    place = {key: index for index, key in enumerate(rows)}
    first = {key: index for index, key in enumerate(distinct(listed))}
    wanted = set(tracks)
    homeless = set()
    for key in rows:
        if key not in wanted:
            continue
        ahead = {one for one in result if first.get(one, -1) < first.get(key, -1)}
        # Those either side may stand on: the account's word is taken, and none leaves it homeless.
        free = {one for one in ahead if one not in place or one in late}
        before = [index for index, one in enumerate(result) if place.get(one, len(rows)) < place[key]]
        after = [
            index for index, one in enumerate(result) if place.get(one, -1) > place[key] and one not in free
        ]
        at = max(before, default=-1) + 1
        if at > min(after, default=len(result)):
            homeless.add(key)
            continue
        while at < len(result) and result[at] in free:
            at += 1
        result.insert(at, key)
    return tuple(result), frozenset(homeless)


def merge(
    base: Base | None,
    account: Side,
    rekordbox: Side,
    *,
    stopped: Stopped | None = None,
    order_kept: bool = True,
    taken_off: frozenset[str] = frozenset(),
) -> Merged:
    """Decide the list both sides should hold. Pure.

    ``base`` is None on a pair's first sync, which takes nothing off, ``taken_off``
    (R-3026) included. ``stopped`` (U225) and ``order_kept`` (U231, R-1416) steer the
    order rule, as the module says.
    """
    held_account = set(account.keys)
    held_rekordbox = set(rekordbox.keys)
    first = base is None
    then_account = set(base.account) if base is not None else set()
    then_rekordbox = set(base.rekordbox) if base is not None else set()

    since = base.synced if base is not None else None
    placed_by = base.order or base if base is not None else None

    def moment(times: Mapping[str, datetime], key: str) -> datetime | None:
        # A MOMENT NOT AFTER THE BASE'S SYNC IS NOT A CHANGE SINCE IT, and one
        # with no zone cannot be ordered against one with, so both are unknown.
        at = times.get(key)
        if not isinstance(at, datetime) or at.tzinfo is None:
            return None
        if since is not None and (since.tzinfo is None or not at > since):
            return None
        return at

    kept: set[str] = set()
    over_removal: list[str] = []
    calls: list[Call] = []
    for key in distinct((*account.keys, *rekordbox.keys)):
        if first:
            kept.add(key)
            continue
        if key in taken_off:
            continue
        added_account = key in held_account and (
            key not in then_account or key in account.readded
        )
        added_rekordbox = key in held_rekordbox and (
            key not in then_rekordbox or key in rekordbox.readded
        )
        removed = (key in then_account and key not in held_account) or (
            key in then_rekordbox and key not in held_rekordbox
        )
        added = added_account or added_rekordbox
        if added and removed:
            # ONE SIDE ADDED IT AND THE OTHER REMOVED IT: a side that removed
            # a track does not hold it, so the adder is the side holding it.
            adder, adding, removing = (
                (ACCOUNT, account, rekordbox) if added_account else (REKORDBOX, rekordbox, account)
            )
            call = Call(key, adder, moment(adding.added_at, key), moment(removing.removed_at, key))
            calls.append(call)
            if call.kept:
                kept.add(key)
                over_removal.append(key)
            continue
        # R-2071: an added track that was also removed took the branch above,
        # so here an added track is never removed, and not removed is the test.
        if not removed:
            kept.add(key)

    leader = ACCOUNT
    if stopped is not None:
        # U225. CHANGED SINCE THE STOPPED WRITE, NOT SINCE THE BASE.
        account_moved = stopped.unseen_moved or order_changed(account.keys, stopped.account)
        rekordbox_moved = order_changed(rekordbox.keys, stopped.rekordbox)
        if rekordbox_moved and not account_moved and not account.reordered:
            leader = REKORDBOX
        elif not rekordbox_moved and not account_moved and stopped.leader == REKORDBOX and not account.newer:
            leader = REKORDBOX
    elif base is None and not order_kept and rekordbox.keys:
        # R-1416. A FIRST SYNC WHOSE ACCOUNT ORDER IS NEVER WRITTEN keeps the
        # order rekordbox stands in, or the DJ's arrangement is lost for good.
        leader = REKORDBOX
    elif placed_by is not None and not order_changed(account.keys, placed_by.account):
        # R-1404. A BASE WHOSE SIDES DISAGREE ON ORDER HOLDS REKORDBOX'S, so with
        # neither side changed since, rekordbox's order stands.
        if order_changed(rekordbox.keys, placed_by.rekordbox):
            leader = ACCOUNT if account.reordered else REKORDBOX
        elif order_changed(placed_by.rekordbox, placed_by.account):
            leader = REKORDBOX
    leading, other = (
        (rekordbox.keys, account.keys)
        if leader == REKORDBOX
        else (account.listed or account.keys, rekordbox.keys)
    )
    order = tuple(
        key for key in placed(leading, other) if key in kept
    )
    return Merged(
        order=order,
        leader=leader,
        first=first,
        add_account=tuple(key for key in order if key not in held_account),
        remove_account=tuple(key for key in account.keys if key not in kept),
        add_rekordbox=tuple(key for key in order if key not in held_rekordbox),
        remove_rekordbox=tuple(key for key in rekordbox.keys if key not in kept),
        readded_over_removal=tuple(over_removal),
        calls=tuple(calls),
    )


def as_held(order: Sequence[str], holds: Iterable[str] | Mapping[str, object]) -> tuple[str, ...]:
    """``order`` narrowed to the tracks one side will hold once the sync is written."""
    wanted = set(holds)
    return tuple(key for key in order if key in wanted)


def appended(now: Sequence[str], removed: Iterable[str], added: Sequence[str]) -> tuple[str, ...]:
    """The order a side holds after removals and plain appends, before any reorder."""
    gone = set(removed)
    kept = [key for key in distinct(now) if key not in gone]
    present = set(kept)
    return tuple(kept + [key for key in distinct(added) if key not in present])


__all__ = [
    "ACCOUNT", "ADDITION_LATER", "REKORDBOX", "REMOVAL_LATER", "TIME_UNKNOWN", "Base", "Call",
    "Merged", "Side", "Stopped", "appended", "as_held", "crossed", "distinct", "fewest_moves", "merge", "moved_among",
    "order_changed", "out_of_run", "passed_by", "placed", "standing_as", "stands_as",
    "surely_moved"
]
