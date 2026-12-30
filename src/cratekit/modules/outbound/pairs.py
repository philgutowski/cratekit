"""The playlist pairs: which account playlist stays the same list as which rekordbox one.

U130. A PAIR is one of the author's account playlists and one rekordbox
playlist, kept the same list by ``crate sync pair``; this is the record of each
and of what each side held at its last sync, the base ``sync/pair_merge.py``
merges against. BY IDENTIFIER, BOTH SIDES, NEVER BY NAME (R-906), one to one.

A MARK IS WRITTEN WHEN THE FIRST SYNC IS APPROVED, A SNAPSHOT ONLY ONCE BOTH
SIDES WERE WRITTEN AND READ BACK WHOLE, so a first sync failing part way is
still a first one, which adds only. :func:`paired` is the account's second
question before a removal: a marked playlist's removals were asked for.

Beside the pairs (U198): the root folders a sync made or adopted, with what an
adopted one held (U216); the rows the account had no track for; and the
playlists a made pair left behind, so nothing makes their partner again. A pair
also holds the account's added dates (U202), a twin's hold (U221) and the
readings an order waits on (U231, U234), and the order a sync with a side skipped,
or one that stopped, left on each (R-3038, R-3044), with the orders it stood in
before (R-3041), the rows each track was read as (R-3195) and those a sync took out itself
(R-3281). Beside them too, the rows of the rekordbox database last stamped (R-3308). Still
version 2: a copy that drops a
field it does not know costs a pair read by time, never a playlist made twice.

Layer: modules.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path
from types import MappingProxyType
from typing import Any

from cratekit.cli.output import timestamp
from cratekit.core import config
from cratekit.core.cause import CratekitError, Scope, refuse

#: 2 since U198. A copy built before it refuses the document rather than
#: rewriting it without what U198 records, which would make a released
#: playlist again. Version 1 is still read.
PAIRS_VERSION = 2
READ_VERSIONS = (1, 2)

_ORIGIN = ("outbound", "pairs")

#: What a pair keeps of a row a sync took out itself (R-3281).
ROW_AT = "at"
ROW_BACK = "back"
ROW_GONE = "gone"
#: R-3355. What :attr:`Pair.own_dated` says of a track: when the account dated it, and when the sync asked.
OWN_AT = "at"
OWN_ASKED = "asked"


def _ids(value: Any) -> bool:
    """Whether ``value`` is a list of identifiers, none empty."""
    return isinstance(value, list) and all(isinstance(one, str) and one for one in value)


#: R-3041. An order the account went from and the one it went to.
Way = tuple[tuple[str, ...], tuple[str, ...]]

#: R-3041. The most of them kept on one pair, each two lists of the whole playlist. A list
#: the provider serves late is hours old, never this many syncs.
WAYS_KEPT = 40

#: R-3336. The most of the rows a twin had under names Cratekit gave it kept on one pair, two a rename.
GIVEN_KEPT = 32


def _latest(said: Sequence[Any]) -> tuple[Any, ...]:
    """The last :data:`WAYS_KEPT` of ``said``, one said twice kept where it is said last (R-3041)."""
    return tuple(dict.fromkeys(reversed(said)))[:WAYS_KEPT][::-1]


def _ways(value: Any) -> bool:
    """Whether ``value`` is a list of pairs of orders (R-3041)."""
    return isinstance(value, list) and all(
        isinstance(way, list) and len(way) == 2 and all(_ids(one) for one in way) for way in value
    )


def _moment(value: Any) -> bool:
    return isinstance(value, str) and bool(value)


def _id_map(value: Any, *, words: bool = False) -> bool:
    """Whether ``value`` maps identifiers to text, empty text only when ``words``."""
    return isinstance(value, Mapping) and all(
        isinstance(k, str) and k and isinstance(v, str) and (words or v) for k, v in value.items()
    )


def _matched(value: Any) -> Mapping[str, Mapping[str, str]]:
    """The rows each track was read as (R-3195), or none where they do not read, which takes nothing off.

    And when each own add was dated (R-3355), where none says no track was put back, and the files
    left without their track (R-3384), where none says each may be put on the account.
    """
    if not isinstance(value, Mapping) or not all(
        isinstance(track, str) and track and rows and _id_map(rows, words=True) for track, rows in value.items()
    ):
        return MappingProxyType({})
    return MappingProxyType({track: MappingProxyType(dict(rows)) for track, rows in value.items()})


def _put_in(value: Any) -> Mapping[str, str]:
    """The row put in for another each track was surely read as (R-3320), or none where they do not read."""
    return MappingProxyType(dict(value) if _id_map(value) else {})


def _stood(value: Any) -> tuple[Membership, ...] | None:
    """The memberships a sync since the snapshot saw (R-3383), or None where they do not read, so no copy is a person's."""
    if not isinstance(value, list) or not all(_ids(one) and len(one) == 2 for one in value):
        return None
    return tuple(Membership(content_id, row_id) for content_id, row_id in value)


def _given(value: Any) -> tuple[tuple[str, str], ...]:
    """The rows a twin had under names Cratekit gave it (R-3336), or none where they do not read, so its name stands."""
    if not isinstance(value, list) or not all(_ids(one) and len(one) == 2 for one in value):
        return ()
    return tuple((name, state) for name, state in value)


@dataclass(frozen=True, slots=True)
class Membership:
    """One rekordbox membership as a snapshot holds it: the track and its row."""

    content_id: str
    row_id: str

    def to_json(self) -> list[str]:
        return [self.content_id, self.row_id]


@dataclass(frozen=True, slots=True)
class StopReading:
    """The account's order as plans read it after one run's order stopped part way (U234).

    ``order`` was first read at ``at``; ``settled`` says a plan at least the
    agreement window later read the same order, so the provider no longer
    moves it. ``after`` is a later order differing from a settled one, first
    read at ``after_at``, the person's reorder once it settles in turn. A track the list
    lacked stands in ``order`` where the stop's moves leave it, which no list showed (R-3143).
    """

    run: str
    order: tuple[str, ...]
    at: str
    settled: bool = False
    after: tuple[str, ...] | None = None
    after_at: str = ""

    def to_json(self) -> dict[str, Any]:
        record: dict[str, Any] = {
            "run": self.run, "order": list(self.order), "at": self.at, "settled": self.settled
        }
        if self.after is not None:
            record["after"] = {"order": list(self.after), "at": self.after_at}
        return record


@dataclass(frozen=True, slots=True)
class Unseen:
    """Tracks a write that kept an order could not place on the account, and where each was last known to stand (R-3042).

    ``account`` is the order they were last known to stand in. ``moved`` is the ones that
    stood elsewhere by then, a move nobody took. The rest the account did not list, or had
    changed sides only with another not read, so whether they moved is not known.

    ``by_stop`` (R-3096) is whether ``account`` is where a stopped write's own moves left it, and
    ``moved`` is told from one list off that alone, which may have been an old one. So it holds
    only while the account is still read off there. False in a store from before it was kept.
    """

    account: tuple[str, ...]
    tracks: tuple[str, ...]
    moved: tuple[str, ...] = ()
    by_stop: bool = False

    def to_json(self) -> dict[str, Any]:
        return {
            "account": list(self.account), "tracks": list(self.tracks), "moved": list(self.moved),
            **({"by_stop": True} if self.by_stop else {}),
        }


def _unseen(said: Iterable[Mapping[str, Any]]) -> tuple[Unseen, ...]:
    """The tracks a kept order could not place, read back from what :meth:`Unseen.to_json` said."""
    return tuple(
        Unseen(tuple(one["account"]), tuple(one["tracks"]), tuple(one["moved"]), one.get("by_stop", False))
        for one in said
    )


@dataclass(frozen=True, slots=True)
class OrderLeft:
    """The order each side stood in after the last write that moved no snapshot (R-3038).

    ``account`` is track ids, ``rekordbox`` content ids, and ``leader`` the side whose
    order that write followed. ITS ORDER ALONE: what each side held stays the snapshot's.
    ``finishing`` is the run whose stopped order that write was finishing, or empty where
    it took another since, which ends that stop's. ``unseen`` (R-3042) is the account
    tracks whose place in ``account`` says nothing of whether a person moved them.
    ``owed`` (R-3053) is the rows whose place in ``rekordbox`` the account is still owed,
    or None where that is not known, as in a record from before it was kept. Read for
    a track that has read since too, while nobody moves anything there (R-3114).
    ``leading`` (R-3108) is what of ``unseen`` may still have the account's order lead once it
    reads, without the moves a sync has already let lead, or None where that is all of it, as in
    a store from before it was kept. A row is placed by ``unseen`` all the same.

    ``finished`` (R-3041) is whether that write, or one before it, finished that run's order
    and read the account back in it. False in a store from before it was kept.
    ``finished_at`` (R-3061) is when a write last moved the account there and read it back, or
    when a sync since took a person's order: a list served late may be from before that. Or
    when a list no older than ``sent_at`` first showed it there (R-3084). Empty where any other
    list alone shows ``account``, and in a store from before it was kept.
    ``sent_at`` (R-3084) is when any write since the snapshot last sent the account a move,
    empty where none did, and None where that is not known, as in a store from before it was kept.

    ``stops_alone`` (R-3044) is whether only syncs that stopped kept an order since the
    snapshot, this one among them. False once one that finished skipped a side, and in a
    store from before it was kept, when no other kept one.

    ``may_stand`` (R-3086) is each other order the account may stand in, where the last write
    added to it over a list that may be an old one, moves sent beside the add in it too (R-3123),
    and ``added`` the tracks so added: a list holding one is from after that, and ends the
    doubt over each order it does not show. Empty in a store from before it was kept.

    ``before`` (R-3126) is the same with no stopped write behind the pair: what was kept before
    that add, the additions last in its ``account`` and its ``at`` when they were asked for. THE
    WHOLE OF IT, since where the account still stands there, who changed the order is told from
    where rekordbox stood and which side led then. One with no ``leader`` is the snapshot, no
    order having been kept since. Each holds none itself.

    ``returned`` (R-3099) is the account tracks the service withdrew and listed again that
    nobody had moved, whose rows that write left where rekordbox has them: that place is the
    one owed, though the account's order led. Said only once a side was skipped. So is one
    ``owed`` its place at a sync before that has read since (R-3114). Among them are those the
    service withdrew and had not listed again (R-3151), in none of ``account``: back last, a
    person did not put them there.

    ``stop_left`` (R-3124) is each order the moves of a stop after another can have left the
    account in, while each sync since kept only a list's, which may be an old one: the next
    track added lands on any of them. Empty once moves were read back, a person's order was
    taken or a track was added, ``may_stand`` then saying them, and in a store from before it
    was kept.
    """

    account: tuple[str, ...]
    rekordbox: tuple[str, ...]
    leader: str
    at: str
    finishing: str = ""
    unseen: tuple[Unseen, ...] = ()
    owed: tuple[str, ...] | None = None
    finished: bool = False
    finished_at: str = ""
    sent_at: str | None = None
    stops_alone: bool = False
    may_stand: tuple[tuple[str, ...], ...] = ()
    added: tuple[str, ...] = ()
    returned: tuple[str, ...] = ()
    leading: tuple[Unseen, ...] | None = None
    stop_left: tuple[tuple[str, ...], ...] = ()
    before: tuple[OrderLeft, ...] = ()

    def without_rekordbox(self) -> OrderLeft:
        """This with nothing said of rekordbox's rows, so the account's order leads (U1220).

        ``leader`` stays empty on one that is the snapshot (R-3126), and ``returned`` goes,
        since it says where rekordbox has those rows.
        """
        return replace(
            self,
            rekordbox=(),
            leader=ACCOUNT_SIDE if self.leader else "",
            owed=None,
            returned=(),
            before=tuple(one.without_rekordbox() for one in self.before),
        )

    @property
    def may_lead(self) -> tuple[Unseen, ...]:
        """The tracks not placed whose move may still lead once they read (R-3108)."""
        return self.unseen if self.leading is None else self.leading

    def to_json(self) -> dict[str, Any]:
        return {
            "account": list(self.account), "rekordbox": list(self.rekordbox),
            "leader": self.leader, "at": self.at,
            **({"finishing": self.finishing} if self.finishing else {}),
            **({"unseen": [one.to_json() for one in self.unseen]} if self.unseen else {}),
            **({"owed": list(self.owed)} if self.owed is not None else {}),
            **({"finished": True} if self.finished else {}),
            **({"finished_at": self.finished_at} if self.finished_at else {}),
            **({"sent_at": self.sent_at} if self.sent_at is not None else {}),
            **({"stops_alone": True} if self.stops_alone else {}),
            **({"may_stand": [list(one) for one in self.may_stand]} if self.may_stand else {}),
            **({"added": list(self.added)} if self.added else {}),
            **({"returned": list(self.returned)} if self.returned else {}),
            **({"leading": [one.to_json() for one in self.leading]} if self.leading is not None else {}),
            **({"stop_left": [list(one) for one in self.stop_left]} if self.stop_left else {}),
            **({"before": [one.to_json() for one in self.before]} if self.before else {}),
        }


def _is_order(said: Any, *, within: bool = False) -> bool:
    """Whether ``said`` reads as an :class:`OrderLeft`, one ``within`` another's ``before`` or not."""
    return (
        isinstance(said, Mapping)
        and _ids(said.get("account"))
        and _ids(said.get("rekordbox"))
        and said.get("leader") in (ACCOUNT_SIDE, REKORDBOX_SIDE, *(("",) if within else ()))
        and _moment(said.get("at"))
        and isinstance(said.get("finishing", ""), str)
        and _ids(said.get("owed", []))
        and isinstance(said.get("finished", False), bool)
        and isinstance(said.get("finished_at", ""), str)
        and isinstance(said.get("sent_at", ""), str)
        and isinstance(said.get("stops_alone", False), bool)
        and all(
            isinstance(said.get(orders, []), list) and all(_ids(one) for one in said.get(orders, []))
            for orders in ("may_stand", "stop_left")
        )
        and _ids(said.get("added", []))
        and _ids(said.get("returned", []))
        and isinstance(said.get("unseen", []), list)
        and isinstance(said.get("leading", []), list)
        and all(
            isinstance(one, Mapping)
            and _ids(one.get("account"))
            and _ids(one.get("tracks"))
            and _ids(one.get("moved"))
            and set(one["moved"]) <= set(one["tracks"]) <= set(one["account"])
            and isinstance(one.get("by_stop", False), bool)
            for one in (*said.get("unseen", []), *said.get("leading", []))
        )
        and isinstance(said.get("before", []), list)
        and not (within and said.get("before"))
        and all(_is_order(one, within=True) for one in said.get("before", []))
    )


def _order_of(said: Mapping[str, Any]) -> OrderLeft:
    """The :class:`OrderLeft` that ``said``, which reads as one, holds."""
    return OrderLeft(
        tuple(said["account"]), tuple(said["rekordbox"]), said["leader"],
        said["at"], said.get("finishing", ""),
        _unseen(said.get("unseen", [])),
        tuple(said["owed"]) if "owed" in said else None,
        said.get("finished", False),
        said.get("finished_at", ""),
        said.get("sent_at"),
        said.get("stops_alone", False),
        tuple(tuple(one) for one in said.get("may_stand", [])),
        tuple(said.get("added", [])),
        tuple(said.get("returned", ())),
        _unseen(said["leading"]) if "leading" in said else None,
        tuple(tuple(one) for one in said.get("stop_left", [])),
        tuple(_order_of(one) for one in said.get("before", [])),
    )


@dataclass(frozen=True, slots=True)
class Pair:
    """One pair and what each side held when its last sync finished.

    ``account`` and ``rekordbox`` are None for a side no sync has recorded.
    ``links`` maps a remote track to the content row it was matched with, so a
    later sync does not match the same track twice.
    """

    account_id: str
    rekordbox_id: str
    name: str
    marked: str
    synced: str = ""
    account: tuple[str, ...] | None = None
    rekordbox: tuple[Membership, ...] | None = None
    links: Mapping[str, str] = field(default_factory=lambda: MappingProxyType({}))
    #: The product made the rekordbox side as a custom playlist twin (U149), so
    #: a sync unpairs it once the account playlist is gone.
    twin: bool = False
    #: The product made the account side in root folder ``folder`` (U198), so a
    #: sync unpairs it once either side is gone.
    made: bool = False
    folder: str = ""
    #: U202. When the account says each track of the last whole sync's account
    #: side was added, by remote identifier. A later date on a track the base
    #: held is that track taken out and put back since (R-990). One a
    #: later sync asked for itself holds the latest its own add can be dated (R-3046), and is
    #: named in ``added_own``.
    account_added: Mapping[str, str] = field(default_factory=lambda: MappingProxyType({}))
    #: R-3059. The tracks whose date there is not the account's but what a sync held its own
    #: add to since (:meth:`PairStore.redate`). Cleared once those dates are replaced.
    added_own: tuple[str, ...] = ()
    #: R-3355. Each track the last whole sync put on the account itself, which no list had dated
    #: yet: the latest its own add can be dated, by the account's answer to it, and when that sync
    #: asked, by this machine's clock (:data:`OWN_AT`, :data:`OWN_ASKED`). None where the answer
    #: gave no date. Replaced by each snapshot, and let go of once a list dates the tracks or a
    #: later sync asks for one itself.
    own_dated: Mapping[str, Mapping[str, str]] = field(default_factory=lambda: MappingProxyType({}))
    #: U221. The account tracks a twin was made without, never queued, remote
    #: identifier to the words a person reads. Empty for a twin holding
    #: nothing; None when no hold was recorded, which ``sync pair`` reads by time.
    on_hold: Mapping[str, str] | None = None
    #: U231. The account playlist's order as read after a pending order's moves
    #: last served it, and when, which a later reading must agree with before
    #: anything moves. Cleared once the snapshot moves.
    seen: tuple[str, ...] | None = None
    seen_at: str = ""
    #: U234. The order as plans read it after a write on this pair stopped part
    #: way, so a person's later order is told from the provider's partial
    #: state. Cleared once the snapshot moves.
    stop_seen: StopReading | None = None
    #: U1112. Account tracks the last whole sync kept in ``account`` though the
    #: account no longer listed them, since the service withdrew them rather
    #: than a person taking them off. Kept, never asked about again, until the
    #: account lists them or their row leaves rekordbox.
    kept_off: tuple[str, ...] = ()
    #: R-3072. Those the account lists again last, where the record kept them, with no title
    #: to read, whose rows stay where rekordbox has them: no person gave either side that
    #: place. Replaced by each snapshot.
    returned: tuple[str, ...] = ()
    #: R-2941. What a write that recorded no snapshot is known to have left on
    #: the account, and when, so a list from before it is told from that one.
    #: Cleared once the snapshot moves.
    left: tuple[str, ...] | None = None
    left_at: str = ""
    #: R-3038. The order a sync with a side skipped, or one that stopped (R-3044), left on
    #: each, which a later change of order is one from. Cleared once the snapshot moves.
    order_left: OrderLeft | None = None
    #: R-3041. Each way the account's order is known to have gone since the snapshot, from
    #: one order to another, the latest last, :data:`WAYS_KEPT` at most: the provider may
    #: serve again any order between the two, which are one where nothing moved it. Kept
    #: beside ``order_left`` whatever that says. Cleared once the snapshot moves.
    order_ways: tuple[Way, ...] = ()
    #: R-3041. The readings ``seen`` and ``stop_seen`` held before the ones they hold, the
    #: latest last, :data:`WAYS_KEPT` at most. Apart from ``order_ways``, since the last of
    #: a person's order may come after one served late. Cleared once the snapshot moves.
    read_past: tuple[tuple[str, ...], ...] = ()
    #: R-3085. The ways it had gone before the snapshot, each with when a snapshot let go of
    #: it, which the provider may still serve. Said anew by each snapshot, never cleared by one.
    ways_before: tuple[tuple[str, Way], ...] = ()
    #: R-3040. Tracks a stopped write asked the account for that may be there though the
    #: list this snapshot was taken from shows none, by remote identifier, each as that
    #: write kept it (``sync/pair_stopped.asked_row``). R-3057. And those a write since this
    #: snapshot put there itself. Replaced by each snapshot.
    asked: Mapping[str, Mapping[str, str]] = field(default_factory=lambda: MappingProxyType({}))
    #: R-3070. The tracks the last whole sync could not read whose rows it left elsewhere in
    #: rekordbox than the account lists them, so the place stays known where the row is
    #: replaced by another of the recording. Replaced by each snapshot.
    owed: tuple[str, ...] = ()
    #: R-3131. The account tracks an order of ours put just before one it could not read, which
    #: an add alone leaves behind it: a move of the row in rekordbox leaves that one where it
    #: is. Replaced by each snapshot.
    put_before: tuple[str, ...] = ()
    #: R-3113. Whether the snapshot's two orders are as they were made: alike, or rekordbox's
    #: apart by an order made there, every track read, and rekordbox not written since. False
    #: too where no sync said, as in a record from before.
    order_told: bool = False
    #: R-3195. The rows of the rekordbox side read as each account track's, by remote identifier,
    #: each content id with the UUID its collection row had, so another given the same id is not
    #: it. EVERY ROW ONCE READ SO IS KEPT WHILE IT STANDS, since a file cut short or an ISRC taken off
    #: says nothing of whose it was, and a removal is read as the track's only off one named
    #: alone. Said anew by each snapshot, and empty where none said, as in a record from before,
    #: until a whole sync with nothing to write begins it (R-3382).
    matched: Mapping[str, Mapping[str, str]] = field(default_factory=lambda: MappingProxyType({}))
    #: R-3320. Of those rows, each put in for the one its track's link named, whose match was
    #: certain as the snapshot was taken, by remote identifier. Kept since neither that link nor
    #: the row's ISRC can be asked once a row has left the collection. NEVER THE LINKED ROW ITSELF,
    #: whose file merely imported again reads the same (R-3112). Replaced by each snapshot.
    put_in: Mapping[str, str] = field(default_factory=lambda: MappingProxyType({}))
    #: R-3384. The memberships a sync left in rekordbox when the account lost their track and another
    #: file of the recording, read as that track, was taken out, or was out already (R-3398): by the track's
    #: remote identifier, each with the ISRC its file had. Replaced by each snapshot.
    files_left: Mapping[str, Mapping[str, str]] = field(default_factory=lambda: MappingProxyType({}))
    #: R-3281. Each content row a sync took out of rekordbox itself since the snapshot: when that sync
    #: had asked for the account's list that lacked its track, the membership it took out, and once a
    #: sync put the row in again, the one it gave it (:data:`ROW_AT`, :data:`ROW_GONE`,
    #: :data:`ROW_BACK`). One a person put in is dropped. Cleared once the snapshot moves.
    rows_out: Mapping[str, Mapping[str, str]] = field(default_factory=lambda: MappingProxyType({}))
    #: R-3383. The memberships a sync since the snapshot, one that skipped a side or stopped, read
    #: beside their tracks and the snapshot lacks, so a copy a person adds after is told from one that
    #: sync had seen. Empty at each snapshot. None where nothing says, as in a record from before,
    #: until a whole sync with nothing to write begins it (R-3382).
    stood: tuple[Membership, ...] | None = None
    #: R-3397. Those of ``stood`` first seen once every track their row is read as was known to be off the
    #: account, by a person, so put in since for all any sync knows. Empty in a record from before.
    stood_off: tuple[Membership, ...] = ()
    #: U1220. The highest update count of the rekordbox database anything here was remembered
    #: at. A database counting lower is an older copy put back. None where no write said, as in
    #: a record from before it was kept, which goes with any other let go of.
    counted: int | None = None
    #: U1220. When what this remembers of rekordbox was let go of, the database having been
    #: replaced, until a snapshot says it anew. What a write recorded before then says of
    #: rekordbox describes the database replaced.
    forgotten: str = ""
    #: U1238. The name the twin carries in rekordbox that a sync did not give it, so a person's,
    #: which stands whatever the account's is named while the twin carries it.
    own_name: str = ""
    #: The account name a rename is giving the twin, from before its commit until it is recorded.
    naming: str = ""
    #: R-3336. Each name Cratekit gave the twin, with its row's state then (``playlist_pair.row_state``),
    #: oldest first, so a row an older database brings back is told from one a person has named since.
    given: tuple[tuple[str, str], ...] = ()
    #: R-3336. The state of the twin's row where ``name`` is one an older database brought back: any
    #: other row under that name is a person's. Empty for a name a sync gave.
    name_state: str = ""

    @property
    def seen_beside(self) -> tuple[Membership, ...]:
        """The memberships of ``stood`` a sync may have seen beside their track, all but those in ``stood_off`` (R-3397)."""
        off = set(self.stood_off)
        return tuple(member for member in self.stood or () if member not in off)

    @property
    def side_skipped(self) -> bool:
        """Whether a sync that finished with a side skipped kept an order since the snapshot, a stop since or not (R-3044)."""
        return self.order_left is not None and not self.order_left.stops_alone

    @property
    def readings(self) -> tuple[tuple[str, ...], ...]:
        """Each order ``seen`` and ``stop_seen`` hold (R-3041)."""
        stop = self.stop_seen
        held = (self.seen, *(() if stop is None else (stop.order, stop.after)))
        return tuple(order for order in held if order)

    @property
    def first(self) -> bool:
        """Whether no side of this pair has a snapshot yet."""
        return self.account is None and self.rekordbox is None

    def to_json(self) -> dict[str, Any]:
        record: dict[str, Any] = {
            "rekordbox_id": self.rekordbox_id,
            "name": self.name,
            "marked": self.marked,
            "synced": self.synced,
            "links": dict(sorted(self.links.items())),
        }
        if self.twin:
            record["twin"] = True
        if self.made:
            record["made"] = True
            record["folder"] = self.folder
        if self.account is not None:
            record["account"] = list(self.account)
        if self.account_added:
            record["account_added"] = dict(sorted(self.account_added.items()))
        if self.added_own:
            record["added_own"] = list(self.added_own)
        if self.own_dated:
            record["own_dated"] = {track: dict(said) for track, said in sorted(self.own_dated.items())}
        if self.rekordbox is not None:
            record["rekordbox"] = [member.to_json() for member in self.rekordbox]
        if self.on_hold is not None:
            record["on_hold"] = dict(sorted(self.on_hold.items()))
        if self.seen is not None:
            record["seen"] = {"order": list(self.seen), "at": self.seen_at}
        if self.stop_seen is not None:
            record["stop_seen"] = self.stop_seen.to_json()
        if self.kept_off:
            record["kept_off"] = list(self.kept_off)
        if self.returned:
            record["returned"] = list(self.returned)
        if self.left is not None:
            record["left"] = {"tracks": list(self.left), "at": self.left_at}
        if self.order_left is not None:
            record["order_left"] = self.order_left.to_json()
        if self.order_ways:
            record["order_ways"] = [[list(one) for one in way] for way in self.order_ways]
        if self.read_past:
            record["read_past"] = [list(one) for one in self.read_past]
        if self.ways_before:
            record["ways_before"] = [
                {"until": until, "way": [list(one) for one in way]} for until, way in self.ways_before
            ]
        if self.asked:
            record["asked"] = {track: dict(said) for track, said in sorted(self.asked.items())}
        if self.owed:
            record["owed"] = list(self.owed)
        if self.put_before:
            record["put_before"] = list(self.put_before)
        if self.order_told:
            record["order_told"] = True
        if self.matched:
            record["matched"] = {track: dict(rows) for track, rows in sorted(self.matched.items())}
        if self.put_in:
            record["put_in"] = dict(self.put_in)
        if self.files_left:
            record["files_left"] = {track: dict(rows) for track, rows in sorted(self.files_left.items())}
        if self.rows_out:
            record["rows_out"] = {row: dict(said) for row, said in sorted(self.rows_out.items())}
        if self.stood is not None:
            record["stood"] = [member.to_json() for member in self.stood]
        if self.stood_off:
            record["stood_off"] = [member.to_json() for member in self.stood_off]
        if self.counted is not None:
            record["counted"] = self.counted
        if self.forgotten:
            record["forgotten"] = self.forgotten
        if self.own_name:
            record["own_name"] = self.own_name
        if self.naming:
            record["naming"] = self.naming
        if self.given:
            record["given"] = [list(one) for one in self.given]
        if self.name_state:
            record["name_state"] = self.name_state
        return record

    @property
    def remembers_rekordbox(self) -> bool:
        """Whether anything here says what rekordbox held or how it stood (U1220)."""
        order = self.order_left
        return bool(
            self.rekordbox is not None
            or self.owed
            or self.order_told
            or self.matched
            or self.rows_out
            or order is not None
            and order.rekordbox
        )

    def without_rekordbox(self, at: str) -> Pair:
        """This pair with nothing remembered of rekordbox, let go of ``at`` (U1220).

        THE ACCOUNT'S SIDE STAYS WHOLE, since the account is as it was: what it held, its
        dates, readings and orders, what it withdrew, and the ``asked`` tracks, which say what
        a write put there and are read past ``at`` alone. ``links`` stay, a match being read
        only while its row is there. NO REMOVAL IS READ FROM WHAT IS LEFT, since a track
        rekordbox lacks is one it was never known to hold.
        """
        order = self.order_left
        return replace(
            self,
            rekordbox=None,
            owed=(),
            order_told=False,
            matched=MappingProxyType({}),
            put_in=MappingProxyType({}),
            files_left=MappingProxyType({}),
            rows_out=MappingProxyType({}),
            stood=None,
            stood_off=(),
            order_left=None if order is None else order.without_rekordbox(),
            counted=None,
            forgotten=at,
        )


#: The two sides a released playlist is recorded under.
ACCOUNT_SIDE = "account"
REKORDBOX_SIDE = "rekordbox"


@dataclass(frozen=True, slots=True)
class MadeFolder:
    """One account root folder a sync of every pair made or adopted (U198)."""

    name: str
    folder_id: str
    #: True only when this product created it; one adopted by its name may be a person's.
    created: bool = False
    #: U216. The account playlists an adopted folder held, which no sync brings
    #: to rekordbox. Empty for one created here; None for one recorded before.
    held: frozenset[str] | None = None


@dataclass(frozen=True, slots=True)
class Miss:
    """What the account said of one rekordbox row it had no track for, and under which ISRC."""

    isrc: str
    reason: str


@dataclass(frozen=True, slots=True)
class Released:
    """Playlists left behind when a made pair lost its other side (U198)."""

    #: Account playlists whose rekordbox playlist was deleted.
    account: frozenset[str] = frozenset()
    #: Rekordbox playlists whose account playlist was deleted.
    rekordbox: frozenset[str] = frozenset()


@dataclass(frozen=True, slots=True)
class Stamps:
    """The rows of the rekordbox database last stamped, each under its update count (R-3308).

    EVERY row stamped above ``since`` and up to ``upto`` is in ``rows``. rekordbox gives each
    number of its one rising count out once, so any other there was written in another history.
    A number naming no row had too many to keep, and any row may hold it.
    """

    since: int
    upto: int
    rows: Mapping[int, frozenset[str]]

    def held(self, usn: int, row: str) -> bool:
        """Whether ``row`` may have been stamped ``usn`` at the reading."""
        rows = self.rows.get(usn)
        return rows is not None and (not rows or row in rows)

    def to_json(self) -> dict[str, Any]:
        return {
            "since": self.since,
            "upto": self.upto,
            "rows": {str(usn): sorted(rows) for usn, rows in sorted(self.rows.items())},
        }


@dataclass
class Document:
    """The whole pairs document as read: the pairs and what U198 records beside them."""

    pairs: dict[str, Pair] = field(default_factory=dict)
    folders: dict[str, MadeFolder] = field(default_factory=dict)
    misses: dict[str, Miss] = field(default_factory=dict)
    released: Released = field(default_factory=Released)
    #: R-3308. What the database the pairs were last remembered from had stamped, or None.
    stamps: Stamps | None = None


class PairStore:
    """The locked document of every pair for one library."""

    def __init__(self, cfg: config.Config) -> None:
        self.cfg = cfg
        self.path: Path = config.state_path("playlist_pairs", cfg)
        self.lock_path: Path = config.state_path("playlist_pairs_lock", cfg)

    def _unusable(self, what: str) -> CratekitError:
        return refuse(
            "sync-pair-store-unusable",
            f"the playlist pairs at {self.path.name} could not be read ({what}), so "
            f"what each pair held at its last sync is unknown; reading it as empty "
            f"would make every pair's next sync a first one and would mark a pair "
            f"twice",
            steps=("repair or restore the playlist pairs document before syncing a pair",),
            scope=Scope.RUN,
            origin=_ORIGIN,
            detail={"problem": what, "path": str(self.path)},
        )

    def _locked(self):
        return config.held(
            self.lock_path,
            lambda exc: refuse(
                "sync-pair-store-unusable",
                f"the playlist pairs could not be locked ({exc}), and recording a "
                f"snapshot unlocked discards whatever a second sync is recording "
                f"at the same time",
                steps=("make the library's state directory writable by this account",),
                scope=Scope.RUN,
                origin=_ORIGIN,
                detail={"lock": str(self.lock_path)},
            ),
        )

    def _load(self) -> dict[str, Pair]:
        return self._document().pairs

    def _document(self) -> Document:
        found, raw = config.read_json(self.path, self._unusable)
        if not found:
            return Document()
        pairs = self._recognize(raw)
        return Document(
            pairs=pairs,
            folders=self._folders(raw.get("folders", {})),
            misses=self._misses(raw.get("misses", {})),
            released=self._released(raw.get("released", {})),
            stamps=self._stamps(raw.get("stamps")),
        )

    def _stamps(self, raw: Any) -> Stamps | None:
        if raw is None:
            return None
        rows = raw.get("rows") if isinstance(raw, Mapping) else None
        if (
            not isinstance(rows, Mapping)
            or not all(type(raw.get(end)) is int for end in ("since", "upto"))
            or not all(usn.isdecimal() and _ids(held) for usn, held in rows.items())
        ):
            raise self._unusable("the rows its database had last stamped are not a record of them")
        return Stamps(
            since=raw["since"],
            upto=raw["upto"],
            rows=MappingProxyType({int(usn): frozenset(held) for usn, held in rows.items()}),
        )

    def _folders(self, raw: Any) -> dict[str, MadeFolder]:
        if not isinstance(raw, Mapping):
            raise self._unusable("its folders are not a map")
        found: dict[str, MadeFolder] = {}
        for name, value in raw.items():
            if (
                not isinstance(value, Mapping)
                or not isinstance(value.get("folder_id"), str)
                or not value.get("folder_id")
                or not isinstance(value.get("created", False), bool)
            ):
                raise self._unusable(f"the folder {name!r} is not a recorded folder")
            held = value.get("held")
            if held is not None and not _ids(held):
                raise self._unusable(f"what the folder {name!r} held is not playlist ids")
            found[str(name)] = MadeFolder(
                str(name), str(value["folder_id"]), value.get("created") is True,
                None if held is None else frozenset(held),
            )
        return found

    def _misses(self, raw: Any) -> dict[str, Miss]:
        if not isinstance(raw, Mapping):
            raise self._unusable("its misses are not a map")
        found: dict[str, Miss] = {}
        for content_id, value in raw.items():
            if (
                not isinstance(value, Mapping)
                or not isinstance(value.get("isrc"), str)
                or not isinstance(value.get("reason"), str)
            ):
                raise self._unusable(f"the miss of row {content_id!r} is not a recorded miss")
            found[str(content_id)] = Miss(str(value["isrc"]), str(value["reason"]))
        return found

    def _released(self, raw: Any) -> Released:
        if not isinstance(raw, Mapping):
            raise self._unusable("its released playlists are not a map")
        sides: dict[str, frozenset[str]] = {}
        for side in (ACCOUNT_SIDE, REKORDBOX_SIDE):
            ids = raw.get(side, [])
            if not _ids(ids):
                raise self._unusable(f"its released {side} playlists are not ids")
            sides[side] = frozenset(ids)
        return Released(account=sides[ACCOUNT_SIDE], rekordbox=sides[REKORDBOX_SIDE])

    def _recognize(self, raw: Any) -> dict[str, Pair]:
        if not isinstance(raw, Mapping):
            raise self._unusable(f"the document is a {type(raw).__name__}, not a pair map")
        if raw.get("version") not in READ_VERSIONS:
            raise self._unusable(
                f"it says version {raw.get('version')!r} and this build writes {PAIRS_VERSION}"
            )
        if raw.get("library_id") != self.cfg.library.volume_id:
            raise self._unusable(
                f"it was recorded against library {raw.get('library_id')!r} and this "
                f"library is {self.cfg.library.volume_id}"
            )
        records = raw.get("pairs")
        if not isinstance(records, Mapping):
            raise self._unusable("it has no pairs map")
        return {str(key): self._pair(str(key), value) for key, value in records.items()}

    def _pair(self, account_id: str, value: Any) -> Pair:
        def refused(what: str) -> CratekitError:
            return self._unusable(f"the pair {account_id!r} {what}")

        if not account_id or not isinstance(value, Mapping):
            raise refused("is not an object")
        rekordbox_id = value.get("rekordbox_id")
        if not isinstance(rekordbox_id, str) or not rekordbox_id:
            raise refused("names no rekordbox playlist")
        account = value.get("account")
        if account is not None and not _ids(account):
            raise refused("has an account side that is not ids")
        rekordbox = value.get("rekordbox")
        members: tuple[Membership, ...] | None = None
        if rekordbox is not None:
            if not isinstance(rekordbox, list) or not all(
                _ids(one) and len(one) == 2 for one in rekordbox
            ):
                raise refused("has a rekordbox side that is not memberships")
            members = tuple(Membership(one[0], one[1]) for one in rekordbox)
        links = value.get("links") or {}
        if not _id_map(links):
            raise refused("has links that are not ids")
        for flag in ("twin", "made"):
            if not isinstance(value.get(flag, False), bool):
                raise refused(f"says {flag} as something not true or false")
        folder = value.get("folder", "")
        if not isinstance(folder, str):
            raise refused("names a folder that is not a name")
        added = value.get("account_added") or {}
        if not _id_map(added):
            raise refused("has added dates that are not dates")
        added_own = value.get("added_own") or []
        if not _ids(added_own):
            raise refused("says which added dates are a sync's own as something that is not tracks")
        on_hold = value.get("on_hold")
        if on_hold is not None and not (_id_map(on_hold, words=True)):
            raise refused("holds tracks that are not ids")
        seen = value.get("seen")
        if seen is not None and not (
            isinstance(seen, Mapping) and _ids(seen.get("order")) and _moment(seen.get("at"))
        ):
            raise refused("holds a reading that is not an order")
        stop_seen = value.get("stop_seen")
        if stop_seen is not None:
            stop_seen = self._stop_reading(account_id, stop_seen)
        kept_off = value.get("kept_off") or []
        if not _ids(kept_off):
            raise refused("keeps tracks off the account that are not ids")
        returned = value.get("returned") or []
        if not _ids(returned):
            raise refused("says the account lists tracks again that are not ids")
        left = value.get("left")
        if left is not None and not (
            isinstance(left, Mapping) and _ids(left.get("tracks")) and _moment(left.get("at"))
        ):
            raise refused("says what a write left as something that is not tracks")
        ordered = value.get("order_left")
        if ordered is not None and not _is_order(ordered):
            raise refused("says the order a write left as something that is not one")
        ways = value.get("order_ways", [])
        past = value.get("read_past", [])
        if not (_ways(ways) and isinstance(past, list) and all(_ids(one) for one in past)):
            raise refused("says the orders the account stood in as something that is not a list of them")
        before = value.get("ways_before", [])
        if not isinstance(before, list) or not all(
            isinstance(one, Mapping) and _moment(one.get("until")) and _ways([one.get("way")]) for one in before
        ):
            raise refused("says the orders from before the last sync as something that is not a list of them")
        asked = value.get("asked") or {}
        if not isinstance(asked, Mapping) or not all(
            isinstance(track, str) and track and _id_map(said) for track, said in asked.items()
        ):
            raise refused("says what a write asked for as something that is not tracks")
        owed = value.get("owed") or []
        if not _ids(owed):
            raise refused("says which tracks are owed a place as something that is not ids")
        put_before = value.get("put_before") or []
        if not _ids(put_before):
            raise refused("says which tracks an order put before another as something that is not ids")
        if not isinstance(value.get("order_told", False), bool):
            raise refused("says whether its orders are as they were made as something that is not yes or no")
        rows_out = value.get("rows_out") or {}
        if not isinstance(rows_out, Mapping) or not all(
            row and _id_map(said) and ROW_AT in said for row, said in rows_out.items()
        ):
            raise refused("says which rows a sync took out as something that is not rows")
        counted = value.get("counted")
        if counted is not None and type(counted) is not int:
            raise refused("says the update count of the database it was read from as something that is not one")
        forgotten = value.get("forgotten", "")
        if not isinstance(forgotten, str):
            raise refused("says when it let go of rekordbox as something that is not a time")
        return Pair(
            account_id=account_id,
            rekordbox_id=rekordbox_id,
            name=str(value.get("name") or ""),
            marked=str(value.get("marked") or ""),
            synced=str(value.get("synced") or ""),
            account=tuple(account) if account is not None else None,
            rekordbox=members,
            links=MappingProxyType(dict(links)),
            twin=value.get("twin", False),
            made=value.get("made", False),
            folder=folder,
            account_added=MappingProxyType(dict(added)),
            added_own=tuple(added_own),
            own_dated=_matched(value.get("own_dated")),
            on_hold=None if on_hold is None else MappingProxyType(dict(on_hold)),
            seen=None if seen is None else tuple(seen["order"]),
            seen_at="" if seen is None else seen["at"],
            stop_seen=stop_seen,
            kept_off=tuple(kept_off),
            returned=tuple(returned),
            left=None if left is None else tuple(left["tracks"]),
            left_at="" if left is None else left["at"],
            order_left=None if ordered is None else _order_of(ordered),
            order_ways=tuple((tuple(start), tuple(end)) for start, end in ways),
            read_past=tuple(tuple(one) for one in past),
            ways_before=tuple(
                (one["until"], (tuple(one["way"][0]), tuple(one["way"][1]))) for one in before
            ),
            asked=MappingProxyType({track: dict(said) for track, said in asked.items()}),
            owed=tuple(owed),
            put_before=tuple(put_before),
            order_told=value.get("order_told", False),
            matched=_matched(value.get("matched")),
            put_in=_put_in(value.get("put_in")),
            files_left=_matched(value.get("files_left")),
            rows_out=MappingProxyType({row: dict(said) for row, said in rows_out.items()}),
            stood=_stood(value.get("stood")),
            stood_off=_stood(value.get("stood_off")) or (),
            counted=counted,
            forgotten=forgotten,
            own_name=str(value.get("own_name") or ""),
            naming=str(value.get("naming") or ""),
            given=_given(value.get("given")),
            name_state=str(value.get("name_state") or ""),
        )

    def _stop_reading(self, account_id: str, value: Any) -> StopReading:
        """A pair's reading after a stopped order, read back whole or refused (U234)."""
        after = value.get("after") if isinstance(value, Mapping) else None
        if not (
            isinstance(value, Mapping)
            and _ids(value.get("order"))
            and _moment(value.get("at"))
            and _moment(value.get("run"))
            and isinstance(value.get("settled"), bool)
            and (
                after is None
                or isinstance(after, Mapping) and _ids(after.get("order"))
                and _moment(after.get("at"))
            )
        ):
            raise self._unusable(
                f"the pair {account_id!r} holds a reading after a stop that is not an order"
            )
        return StopReading(
            run=value["run"], order=tuple(value["order"]), at=value["at"], settled=value["settled"],
            after=None if after is None else tuple(after["order"]),
            after_at="" if after is None else after["at"],
        )

    def recorded_library(self) -> str:
        """The volume the record says it is of, whichever library this store was opened for."""
        _found, raw = config.read_json(self.path, self._unusable)
        named = raw.get("library_id") if isinstance(raw, Mapping) else None
        if not isinstance(named, str) or not named.strip():
            raise self._unusable("it names no library")
        return named

    def _write(
        self, pairs: Mapping[str, Pair], document: Document | None = None, *, drive: str | None = None
    ) -> None:
        """Write the pairs, and the rest of the document as it was read or as given.

        The rest is READ AGAIN HERE when none is given, under the caller's lock,
        so a write of the pairs alone never drops what another sync recorded. ``drive`` is the
        volume the record is of from now on, this library's own where none is given.
        """
        rest = document if document is not None else self._document()
        payload: dict[str, Any] = {
            "version": PAIRS_VERSION,
            "library_id": drive or self.cfg.library.volume_id,
            "pairs": {key: pair.to_json() for key, pair in sorted(pairs.items())},
        }
        if rest.folders:
            payload["folders"] = {
                name: {
                    "folder_id": one.folder_id,
                    "created": one.created,
                    **({"held": sorted(one.held)} if one.held is not None else {}),
                }
                for name, one in sorted(rest.folders.items())
            }
        if rest.misses:
            payload["misses"] = {
                row: {"isrc": miss.isrc, "reason": miss.reason}
                for row, miss in sorted(rest.misses.items())
            }
        if rest.released.account or rest.released.rekordbox:
            payload["released"] = {
                ACCOUNT_SIDE: sorted(rest.released.account),
                REKORDBOX_SIDE: sorted(rest.released.rekordbox),
            }
        if rest.stamps is not None:
            payload["stamps"] = rest.stamps.to_json()
        config.atomic_write_bytes(
            (json.dumps(payload, indent=2, sort_keys=True) + "\n").encode("utf-8"),
            self.path,
        )

    def all(self) -> dict[str, Pair]:
        """Every pair, by account playlist identifier."""
        return self._load()

    def get(self, account_id: str) -> Pair | None:
        return self._load().get(str(account_id))

    def mark(
        self, account_id: str, rekordbox_id: str, *, name: str, twin: bool = False,
        on_hold: Mapping[str, str] | None = None,
    ) -> Pair:
        """Record the pair, or return it unchanged when it is already this pair.

        REFUSED when either identifier is paired with something else, read and
        written under one lock, so two syncs marking at once cannot pair one
        playlist twice. ``twin`` says the product made the rekordbox side
        (U149), and ``on_hold`` the tracks it was made without (U221); a pair
        already marked keeps the hold it has.
        """
        account_id = str(account_id)
        rekordbox_id = str(rekordbox_id)
        with self._locked():
            pairs = self._load()
            held = pairs.get(account_id)
            if held is not None:
                if held.rekordbox_id != rekordbox_id:
                    raise conflict(account_id, rekordbox_id, held)
                return held
            for other in pairs.values():
                if other.rekordbox_id == rekordbox_id:
                    raise conflict(account_id, rekordbox_id, other)
            pair = Pair(
                account_id=account_id, rekordbox_id=rekordbox_id, name=str(name),
                marked=timestamp(), twin=bool(twin),
                on_hold=(
                    None
                    if on_hold is None
                    else MappingProxyType({str(k): str(v) for k, v in on_hold.items() if k})
                ),
            )
            pairs[account_id] = pair
            self._write(pairs)
            return pair

    def record(
        self, account_id: str, *, account: Sequence[str] | None = None,
        rekordbox: Sequence[Membership] | None = None, links: Mapping[str, str] | None = None,
        name: str | None = None, account_added: Mapping[str, str] | None = None,
        kept_off: Sequence[str] = (), returned: Sequence[str] = (),
        asked: Mapping[str, Mapping[str, str]] | None = None, owed: Sequence[str] = (),
        put_before: Sequence[str] = (),
        ways_before: Sequence[tuple[str, Way]] = (), order_told: bool = False,
        matched: Mapping[str, Mapping[str, str]] | None = None, put_in: Mapping[str, str] | None = None,
        own_dated: Mapping[str, Mapping[str, str]] | None = None,
        files_left: Mapping[str, Mapping[str, str]] | None = None,
    ) -> Pair:
        """Record what a side holds now that it was written. A side passed None is kept.

        ``account_added`` replaces the dates held, and only beside an account
        side, since a date is about the base it was read with (U202). ``links``
        is MERGED, never replacing: a later sync that did not ask about a track
        learned nothing that undoes its link. The time moves only with a side.
        ``kept_off`` (U1112) and ``returned`` (R-3072) replace what is held, and only beside
        an account side, as the dates do. ``asked`` (R-3040, R-3057) replaces
        what is kept of the adds of writes before this one, and only with a side,
        as ``owed`` (R-3070) replaces the tracks held owed their place, ``ways_before``
        (R-3085) the ways the account's order went before it, ``order_told`` (R-3113)
        what is held of the two orders, ``put_before`` (R-3131) the tracks an order put
        before one not read, ``matched`` (R-3195) the rows each track was read as, ``put_in``
        (R-3320) those put in for another, ``own_dated`` (R-3355) when the account dated the
        adds of this write and ``files_left`` (R-3384) the files left without their track, which one that does not say them lets go of.
        """
        with self._locked():
            pairs = self._load()
            held = pairs.get(str(account_id))
            if held is None:
                raise self._unusable(f"the pair {account_id!r} is not marked")
            merged = dict(held.links)
            merged.update({str(k): str(v) for k, v in (links or {}).items() if k and v})
            moved = account is not None or rekordbox is not None
            pair = replace(
                held,
                synced=timestamp() if moved else held.synced,
                account=tuple(account) if account is not None else held.account,
                account_added=(
                    MappingProxyType({str(k): str(v) for k, v in account_added.items() if k and v})
                    if account is not None and account_added is not None
                    else held.account_added
                ),
                added_own=() if account is not None and account_added is not None else held.added_own,
                rekordbox=tuple(rekordbox) if rekordbox is not None else held.rekordbox,
                links=MappingProxyType(merged),
                name=held.name if name is None else str(name),
                # A SNAPSHOT THAT MOVED IS LATER THAN ANY READING HELD, for a
                # pending order (U231) or after a stopped one (U234).
                seen=None if moved else held.seen,
                seen_at="" if moved else held.seen_at,
                stop_seen=None if moved else held.stop_seen,
                kept_off=(
                    tuple(str(one) for one in kept_off if one)
                    if account is not None
                    else held.kept_off
                ),
                returned=tuple(map(str, returned)) if account is not None else held.returned,
                left=None if moved else held.left,
                left_at="" if moved else held.left_at,
                order_left=None if moved else held.order_left,
                order_ways=() if moved else held.order_ways,
                read_past=() if moved else held.read_past,
                ways_before=tuple(ways_before)[-WAYS_KEPT:] if moved else held.ways_before,
                asked=MappingProxyType(dict(asked or {})) if moved else held.asked,
                owed=tuple(owed) if moved else held.owed,
                put_before=tuple(put_before) if moved else held.put_before,
                order_told=bool(order_told) if moved else held.order_told,
                matched=_matched(matched) if moved else held.matched,
                put_in=_put_in(put_in) if moved else held.put_in,
                files_left=_matched(files_left) if moved else held.files_left,
                own_dated=_matched(own_dated) if moved else held.own_dated,
                rows_out=MappingProxyType({}) if moved else held.rows_out,
                stood=() if rekordbox is not None else held.stood,
                stood_off=() if rekordbox is not None else held.stood_off,
                # U1220. ONLY REKORDBOX'S OWN SIDE SAYS IT ANEW.
                forgotten="" if rekordbox is not None else held.forgotten,
            )
            pairs[str(account_id)] = pair
            self._write(pairs)
            return pair

    def _replace(
        self, account_id: str, *, given: Sequence[tuple[str, str]] = (), **changes: Any
    ) -> Pair | None:
        """Change one marked pair under the lock, or keep nothing when none is marked. ``given`` adds to what is held."""
        with self._locked():
            pairs = self._load()
            held = pairs.get(str(account_id))
            if held is None:
                return None
            pair = replace(held, given=tuple(dict.fromkeys((*held.given, *given)))[-GIVEN_KEPT:], **changes)
            # R-3041. A READING ANOTHER TAKES THE PLACE OF was still one the provider served, but for
            # a track it lacked that R-3143 gave a place, which costs a later stop one more wait at most.
            gone = [one for one in held.readings if one not in pair.readings]
            if gone:
                pair = replace(pair, read_past=_latest((*held.read_past, *gone)))
            pairs[str(account_id)] = pair
            self._write(pairs)
            return pair

    def named(
        self, account_id: str, *, name: str, own: str = "", state: str = "",
        given: Sequence[tuple[str, str]] = (),
    ) -> Pair | None:
        """Keep the account's name a twin was given or judged by, and ``own``, a person's for it (U1238).

        ``given`` is the twin's row under a name Cratekit gave it (:attr:`Pair.given`), and ``state``
        the row's where an older database brought ``name`` back (:attr:`Pair.name_state`).
        """
        return self._replace(
            account_id, given=given, name=str(name), own_name=str(own), name_state=str(state), naming=""
        )

    def naming(self, account_id: str, name: str, *, given: Sequence[tuple[str, str]] = ()) -> Pair | None:
        """Note the account name a rename is about to give a twin, or ``""`` for none (U1238), and ``given`` as :meth:`named`."""
        return self._replace(account_id, given=given, naming=str(name))

    def see(self, account_id: str, order: Sequence[str], *, at: str) -> Pair | None:
        """Keep one reading of a pending order's account playlist, read at ``at`` (U231).

        Replaces any reading held. Answers the pair, or None when none is marked.
        """
        return self._replace(account_id, seen=tuple(str(one) for one in order), seen_at=str(at))

    def see_stop(self, account_id: str, reading: StopReading) -> Pair | None:
        """Keep the readings of a playlist a stopped order left (U234), as :meth:`see`."""
        return self._replace(account_id, stop_seen=reading)

    def leave(self, account_id: str, tracks: Sequence[str], *, at: str) -> Pair | None:
        """Keep what a write that recorded no snapshot left on the account, as :meth:`see` (R-2941)."""
        return self._replace(account_id, left=tuple(str(one) for one in tracks), left_at=str(at))

    def doubt_order(self, account_id: str) -> bool:
        """Say rekordbox may no longer stand as a person left it since the snapshot, before a sync writes it (R-3113).

        Returns whether it was told until now, for the snapshot that sync may record.
        """
        held = self.get(account_id)
        if held is None or not held.order_told:
            return False
        self._replace(account_id, order_told=False)
        return True

    def saw_rows(self, account_id: str, seen: Mapping[str, Mapping[str, str]]) -> None:
        """Keep each row now read as a track's beside those its record names, before a sync writes (R-3195).

        One that stops or skips a side records no snapshot, and what it read of a row is not read
        again once that row's file or ISRC is changed. A TRACK WITH NO RECORD IS GIVEN NONE.
        """
        held = self.get(account_id)
        if held is None:
            return
        now = {track: {**seen.get(track, {}), **rows} for track, rows in held.matched.items()}
        if now != held.matched:
            self._replace(account_id, matched=_matched(now))

    def saw_copies(
        self, account_id: str, there: Iterable[tuple[str, str]], *,
        off: Collection[str] = (), listed: Collection[str] = (),
    ) -> None:
        """Keep each membership of ``there`` the snapshot lacks, seen beside its track before a sync writes (R-3383).

        A RECORD THAT DOES NOT SAY what an earlier sync saw is not begun here, since only a sync of both sides ends that doubt.
        ONE FIRST KEPT NOW of a row in ``off``, whose tracks a person took off, is kept as that (R-3397), until
        a sync finds it with its track ``listed``.
        """
        held = self.get(account_id)
        if held is None or held.stood is None:
            return
        seen = dict.fromkeys((*held.stood, *(Membership(content_id, row_id) for content_id, row_id in there)))
        for member in held.rekordbox or ():
            seen.pop(member, None)
        now = tuple(seen)
        first_off = {one for one in now if one.content_id in off}.difference(held.stood)
        still_off = {one for one in held.stood_off if one.content_id not in listed}
        now_off = tuple(one for one in now if one in first_off | still_off)
        if (now, now_off) != (held.stood, held.stood_off):
            self._replace(account_id, stood=now, stood_off=now_off)

    def began_rows(self, account_id: str, read: Mapping[str, Mapping[str, str]]) -> None:
        """Begin the rows of each track this pair's record names none of, as a whole sync ``read`` them (R-3382).

        ONE IT NAMES A ROW OF IS LEFT AS IT IS: a row forgotten here would read as put in since. NOR IS THIS
        :meth:`record`, whose ``synced`` is when it writes: with no gate asked nothing is read again before
        that, so a track put back between the plan's reading and then would read as put back before it.
        A record with nothing to begin is not written.
        """
        held = self.get(account_id)
        if held is None:
            return
        begun = {track: rows for track, rows in read.items() if track not in held.matched}
        if begun:
            self._replace(account_id, matched=_matched({**held.matched, **begun}))

    def began_copies(self, account_id: str) -> None:
        """Begin the memberships :meth:`saw_copies` keeps where nothing says them, both sides standing as the snapshot (R-3383).

        None but the snapshot's stand there, so one an earlier sync saw and this record does not name is gone.
        """
        held = self.get(account_id)
        if held is not None and held.stood is None:
            self._replace(account_id, stood=())

    def took_out(self, account_id: str, rows: Mapping[str, str], *, at: str) -> None:
        """Keep that a sync takes ``rows`` out of rekordbox itself, each with its membership (R-3281).

        ``at`` is when it asked for the account's list, which lacked them. One a sync had put in again
        keeps the moment it first went, since a list may be an old one, and its membership till it is gone.
        """
        held = self.get(account_id)
        if held is None or not at:
            return
        gone = {}
        for row, row_id in rows.items():
            said = held.rows_out.get(row, {})
            own = {ROW_BACK: row_id} if said.get(ROW_BACK) == row_id else {}
            gone[row] = {ROW_AT: said.get(ROW_AT, at), ROW_GONE: row_id, **own}
        if gone:
            self._replace(account_id, rows_out=MappingProxyType({**held.rows_out, **gone}))

    def rows_stand(
        self, account_id: str, there: Collection[tuple[str, str]], *, put: Collection[str] = (),
        as_another: Mapping[str, str] = MappingProxyType({}),
    ) -> None:
        """Let go of each row kept so that rekordbox holds again, ``there`` its content and row ids (R-3281).

        ONE A SYNC ``put`` IN AGAIN IS KEPT WITH ITS MEMBERSHIP, which is no person's addition while it
        stands. ``as_another`` names the row now their track's for those another is: put in by a sync
        it is kept in their place, and put in by a person neither is.
        """
        held = self.get(account_id)
        if held is None or not held.rows_out:
            return
        now = {}
        for noted, said in held.rows_out.items():
            stands = {content_id for content_id, _row_id in there}
            row = as_another.get(noted, noted) if noted not in stands else noted
            ids = [row_id for content_id, row_id in there if content_id == row]
            if len(ids) == 1 and (row in put or ids[0] == said.get(ROW_BACK)):
                now[row] = {ROW_AT: said[ROW_AT], ROW_BACK: ids[0]}
            elif not ids:
                now[noted] = said
        if now != held.rows_out:
            self._replace(account_id, rows_out=MappingProxyType(now))

    def leave_order(self, account_id: str, order: OrderLeft | None, ways: Sequence[Way]) -> Pair | None:
        """Keep the order a write that recorded no snapshot left on each side, or None, as :meth:`see` (R-3038).

        With it the ``ways`` the account's order is known to have gone, one said twice kept
        where it is said last (R-3041).
        """
        return self._replace(account_id, order_left=order, order_ways=_latest(ways))

    def count(self, account_id: str, usn: int) -> Pair | None:
        """Say the database this pair is remembered from had counted ``usn`` updates, never lower than said (U1220)."""
        held = self.get(account_id)
        if held is None or held.counted is not None and held.counted >= usn:
            return held
        return self._replace(account_id, counted=int(usn))

    def stamped(self, stamps: Stamps) -> None:
        """Keep what the database the pairs are remembered from has stamped, in place of what was (R-3308).

        Never one that reaches less far, as a reading with rekordbox open may: what is held stays true.
        """
        with self._locked():
            document = self._document()
            held = document.stamps
            if held is None or held != stamps and held.upto <= stamps.upto:
                self._write(document.pairs, replace(document, stamps=stamps))

    def forget_rekordbox(self, *, above: int | None = None, drive: str | None = None) -> tuple[str, ...]:
        """Let go of what every pair remembers of rekordbox, its database having been replaced (U1220).

        ``above`` keeps to the pairs remembered from a database that had counted more updates
        than that one, which an older copy put back by hand is told by, and to those that say no count,
        which may be from it as well (R-3308). WHEN IS KEPT ON EACH, one
        that remembered nothing too, since a write that stopped before then says what the old
        database held. Its stamps go too (R-3308). ``drive`` is the volume a recovery put the
        record on, which it is of from this same write on, or every sync there would refuse it as
        another library's (R-3307).
        Answers the account ids of those that did remember something.
        """
        with self._locked():
            document = self._document()
            pairs = document.pairs
            going = [
                one for one in pairs.values() if above is None or one.counted is None or one.counted > above
            ]
            at = timestamp()
            for one in going:
                pairs[one.account_id] = one.without_rekordbox(at)
            if going or drive or document.stamps is not None:
                self._write(pairs, replace(document, stamps=None), drive=drive)
            return tuple(sorted(one.account_id for one in going if one.remembers_rekordbox))

    def set_aside(self) -> Path:
        """Move the record aside with all it holds, for a recovery that cannot read it (R-3307).

        THE NEXT SYNC THEN KNOWS NO PAIR, so it takes nothing off either side.
        """
        with self._locked():
            aside = self.path.with_name(f"{self.path.name}.unreadable-{timestamp().replace(':', '')}")
            self.path.replace(aside)
            return aside

    def date(self, account_id: str, dates: Mapping[str, str]) -> Pair | None:
        """Keep the account's added dates beside the snapshot held, which stays as it was (R-3035).

        For a pair whose snapshot already says what both sides hold: a track put on the
        account by the write that took it was not yet dated then, and one a person puts
        there again is known only by a later date than the one held.
        """
        return self._replace(
            account_id, account_added=MappingProxyType({str(k): str(v) for k, v in dates.items() if k and v}),
            added_own=(),
            own_dated=MappingProxyType({}),
        )

    def redate(self, account_id: str, dates: Mapping[str, str], *, given: Collection[str] = ()) -> Pair | None:
        """Hold each of ``dates`` in place of the date held of that track, the rest of the pair as it was (R-3046).

        For a track this product asks the account for: its add is dated later than the date
        held, which would read as a person putting it back. Each is the latest that add can
        be dated, so a later date still reads as a person's, or, for one it is known not to
        have put there, the date held before it asked (R-3059). One with no date held is given
        none. Each is kept as this product's own, but those of ``given``, whose date is one the
        account gave. WHAT EACH SIDE HELD STAYS, since a base moved for one side alone reads the
        other's removals as never made.
        """
        with self._locked():
            pairs = self._load()
            held = pairs.get(str(account_id))
            if held is None or {*held.account_added, *held.own_dated}.isdisjoint(dates):
                return held
            moved = {one: str(dates.get(one, said)) for one, said in held.account_added.items()}
            own = {*held.added_own, *dates}.intersection(moved).difference(given)
            pairs[held.account_id] = replace(
                held, account_added=MappingProxyType(moved), added_own=tuple(sorted(own)),
                # R-3355. Its date is this add's from now on, and not the last whole sync's.
                own_dated=MappingProxyType({one: said for one, said in held.own_dated.items() if one not in dates}),
            )
            self._write(pairs)
            return pairs[held.account_id]

    def ask(self, account_id: str, asked: Mapping[str, Mapping[str, str]]) -> Pair | None:
        """Say anew which of its own adds are kept beside the snapshot, as :meth:`see` (R-3040, R-3057)."""
        return self._replace(account_id, asked=MappingProxyType(dict(asked)))

    def unmark(self, account_id: str, rekordbox_id: str) -> Pair | None:
        """Forget one pair, and answer what it was, or None when it is not this pair.

        U149. Only a pair still holding ``rekordbox_id``, under one lock, so one
        marked again since the caller read it is kept. Neither playlist is
        touched: an unpaired playlist is still the list it was.
        """
        with self._locked():
            pairs = self._load()
            held = pairs.get(str(account_id))
            if held is None or held.rekordbox_id != str(rekordbox_id):
                return None
            del pairs[str(account_id)]
            self._write(pairs)
            return held

    def release_hold(self, wanted: Mapping[str, str]) -> dict[str, Pair]:
        """Empty the hold of each twin named, account id to the rekordbox id the plan read (U221).

        Under one lock, and only a twin still paired with that rekordbox
        playlist and holding something. Answers each pair released, as it was.
        """
        with self._locked():
            pairs = self._load()
            released: dict[str, Pair] = {}
            for account_id, rekordbox_id in wanted.items():
                held = pairs.get(str(account_id))
                if (
                    held is None
                    or not held.twin
                    or held.rekordbox_id != str(rekordbox_id)
                    or (held.on_hold is not None and not held.on_hold)
                ):
                    continue
                pairs[held.account_id] = replace(held, on_hold=MappingProxyType({}))
                released[held.account_id] = held
            if released:
                self._write(pairs)
            return released

    # ── U198: what a sync of every pair makes, remembers and lets go ────────

    def folders(self) -> dict[str, MadeFolder]:
        """Every account root folder a sync of every pair made or adopted, by name."""
        return self._document().folders

    def misses(self) -> dict[str, Miss]:
        """Every rekordbox row the account was asked about and had no track for."""
        return self._document().misses

    def released(self) -> Released:
        """Every playlist whose other side was deleted, so nothing makes it again."""
        return self._document().released

    def reserve_folder(
        self, name: str, create: Callable[[], str], *, adopt: str = "", stale: str = "",
        held: Iterable[str] | None = None,
    ) -> tuple[str, bool]:
        """The account root folder for ``name``, made only if none is recorded. ``(id, created)``.

        The ledger's reserve shape: the lock is taken before the create,
        ``adopt`` is the one root folder of the name the plan found, and
        ``stale`` a recorded folder read as gone. ``held`` is what the plan
        listed in the folder it adopts (U216), None when it did not say.
        """
        with self._locked():
            document = self._document()
            recorded = document.folders.get(name)
            if recorded is not None and recorded.folder_id != stale:
                return recorded.folder_id, False
            if adopt:
                folder_id, created = adopt, False
                before = None if held is None else frozenset(str(one) for one in held if str(one))
            else:
                folder_id, created = str(create()), True
                before = frozenset()
            document.folders[name] = MadeFolder(name, folder_id, created, before)
            self._write(document.pairs, document)
            return folder_id, created

    def _made(
        self, document: Document, account_id: str, rekordbox_id: str, name: str, folder: str
    ) -> None:
        """Mark a pair the product made one side of, and write it."""
        document.pairs[account_id] = Pair(
            account_id=account_id, rekordbox_id=rekordbox_id, name=str(name), marked=timestamp(),
            made=True, folder=str(folder),
        )
        self._write(document.pairs, document)

    def reserve_made(
        self, rekordbox_id: str, *, name: str, folder: str, create: Callable[[], str]
    ) -> tuple[str, bool]:
        """The account playlist made for one rekordbox playlist, and its pair. ``(id, created)``.

        MADE AND MARKED IN ONE WRITE, under one lock taken before the create,
        and a rekordbox playlist already paired answers its account playlist,
        so two syncs never make two.
        """
        rekordbox_id = str(rekordbox_id)
        with self._locked():
            document = self._document()
            for pair in document.pairs.values():
                if pair.rekordbox_id == rekordbox_id:
                    return pair.account_id, False
            account_id = str(create())
            if account_id in document.pairs:
                raise conflict(account_id, rekordbox_id, document.pairs[account_id])
            self._made(document, account_id, rekordbox_id, name, folder)
            return account_id, True

    def reserve_made_rekordbox(
        self, account_id: str, *, name: str, folder: str, create: Callable[[], str]
    ) -> tuple[str, bool]:
        """The rekordbox playlist made for one account playlist, and its pair. ``(id, created)``.

        U202, :meth:`reserve_made` the other way round.
        """
        account_id = str(account_id)
        with self._locked():
            document = self._document()
            held = document.pairs.get(account_id)
            if held is not None:
                return held.rekordbox_id, False
            rekordbox_id = str(create())
            for pair in document.pairs.values():
                if pair.rekordbox_id == rekordbox_id:
                    raise conflict(account_id, rekordbox_id, pair)
            self._made(document, account_id, rekordbox_id, name, folder)
            return rekordbox_id, True

    def remember(self, misses: Mapping[str, Miss], *, forget: Iterable[str] = ()) -> None:
        """Remember rows the account had no track for, and forget rows matched since (R-988)."""
        gone = {str(one) for one in forget}
        if not misses and not gone:
            return
        with self._locked():
            document = self._document()
            for content_id in gone:
                document.misses.pop(content_id, None)
            document.misses.update({str(k): v for k, v in misses.items()})
            self._write(document.pairs, document)

    def release(self, account_id: str, rekordbox_id: str, *, side: str) -> Pair | None:
        """Unpair a made pair one of whose sides is gone, and remember the side left.

        ``side`` is the side that is GONE. The other side's playlist is kept and
        recorded as released, so nothing makes its partner again. Answers the
        pair forgotten, or None when it is not this pair any more.
        """
        if side not in (ACCOUNT_SIDE, REKORDBOX_SIDE):
            raise ValueError(f"no such side: {side!r}")
        with self._locked():
            document = self._document()
            held = document.pairs.get(str(account_id))
            if held is None or held.rekordbox_id != str(rekordbox_id):
                return None
            del document.pairs[str(account_id)]
            gone = document.released
            if side == ACCOUNT_SIDE:
                document.released = replace(gone, rekordbox=gone.rekordbox | {held.rekordbox_id})
            else:
                document.released = replace(gone, account=gone.account | {held.account_id})
            self._write(document.pairs, document)
            return held


def conflict(account_id: str, rekordbox_id: str, held: Pair) -> CratekitError:
    """The refusal for an identifier already paired with something else."""
    return refuse(
        "sync-pair-conflict",
        f"the account playlist {held.account_id} ({held.name or 'unnamed'}) is "
        f"already paired with the rekordbox playlist {held.rekordbox_id}, so the "
        f"account playlist {account_id} and the rekordbox playlist {rekordbox_id} "
        f"were not paired; one playlist stays the same list as one other",
        steps=(
            "sync the existing pair with crate sync pair "
            f"{held.account_id}, or pick playlists neither of which is paired",
        ),
        origin=_ORIGIN,
        detail={
            "account_id": account_id, "rekordbox_id": rekordbox_id,
            "paired_account": held.account_id, "paired_rekordbox": held.rekordbox_id,
        },
    )


def paired(cfg: config.Config | None, playlist_id: str) -> bool:
    """Whether the author marked this account playlist as one side of a pair.

    The account seam's second question before a removal, after
    ``ledger.product_made``. No configuration, or no identifier, is no.
    """
    wanted = str(playlist_id or "")
    if cfg is None or not wanted:
        return False
    return wanted in PairStore(cfg).all()


def paired_ids(cfg: config.Config) -> frozenset[str]:
    """Every paired account playlist, for the playlists sweep to leave alone."""
    return frozenset(PairStore(cfg).all())


def released_account_ids(cfg: config.Config) -> frozenset[str]:
    """Every account playlist whose made pair lost its rekordbox side (U1211).

    A playlist paired again stays recorded here, so a reader asks
    :func:`paired_ids` first.
    """
    return PairStore(cfg).released().account


__all__ = [
    "ACCOUNT_SIDE", "PAIRS_VERSION", "REKORDBOX_SIDE", "Document", "MadeFolder", "Membership",
    "Miss", "Pair", "PairStore", "Released", "StopReading", "conflict", "paired", "paired_ids",
    "released_account_ids",
]
