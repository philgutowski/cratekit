"""The writes of ``crate sync pair``: the steps each run records, the rekordbox side and the account side (U130, U304)."""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Collection, Iterable, Iterator, Mapping, Sequence
from contextlib import contextmanager, suppress
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any

from cratekit.cli.output import timestamp
from cratekit.core import analysis_store, config, jobs, rb_writer
from cratekit.core.cause import CratekitError, refuse
from cratekit.intake import cli as intake_cli
from cratekit.sync import pair_forget, pair_held, pair_merge, pair_model, pair_rename, pair_stopped
from cratekit.sync.pair_model import (
    _ORIGIN,
    FOLDER_ADOPT,
    FORGOTTEN,
    INTAKE_HANDLER,
    NEW,
    ORDER_REFUSALS,
    PAIR_SOURCE,
    STEP_ACCOUNT,
    STEP_ASKED,
    STEP_ASKED_ROWS,
    STEP_DATES,
    STEP_DONE,
    STEP_MADE,
    STEP_MAKING,
    STEP_MOVED,
    STEP_MOVING,
    STEP_ORDER_REFUSED,
    STEP_ORDERING,
    STEP_QUEUED,
    STEP_REKORDBOX,
    STEPS_UNWRITTEN,
    PairPlan,
)
from cratekit.write import playlist_pair


@dataclass
class Done:
    """What one pair's sync did."""

    account_id: str
    rekordbox: playlist_pair.Written | None = None
    account_added: int = 0
    account_removed: int = 0
    account_ordered: bool = False
    queued: str = ""
    marked: bool = False
    #: Whether both sides' snapshots moved, which only a whole pair does.
    snapshot: bool = False
    #: U198. The account playlist made for a discovered rekordbox playlist.
    created: str = ""
    #: U202. The rekordbox playlist made for an account playlist.
    created_in_rekordbox: str = ""
    #: U220. Why the account order of this pair did not finish, or None.
    order_refused: Any = None
    #: U220. The pair's name, said when its order did not finish.
    name: str = ""
    #: U226. The adapter's record of each reading this pair's writes were judged by.
    read_backs: list[dict[str, Any]] = field(default_factory=list)
    #: U231. The pair's order sent and not yet read, read once every pair is written.
    settle: Settle | None = None
    #: U231. Whether its order read short of its moves, so it is pending for a later sync.
    pending: bool = False
    #: R-2941. Tracks its add may or may not have landed; the pair is pending for them.
    unconfirmed: tuple[str, ...] = ()
    #: R-2941. What a write left pending is known to have left on the account.
    left: tuple[str, ...] = ()
    #: R-2941. Whether an order was owed beside an add not known whole, and not sent.
    order_held: bool = False
    #: R-3021, R-3029. How many of ``unconfirmed`` an earlier add, or request, may have landed.
    asked_before: int = 0
    #: R-3035. A stopped write's own adds, taken off in rekordbox since, that the list this
    #: sync was served may be from before; the pair is pending for them.
    awaited: tuple[str, ...] = ()
    #: R-3355. When the account dated each track this write added, as the snapshot keeps it (``pairs.Pair.own_dated``).
    own_dated: Mapping[str, Mapping[str, str]] = field(default_factory=dict)

    @property
    def wrote(self) -> bool:
        written = self.rekordbox
        return bool(
            (written and (written.added or written.removed or written.renumbered or written.name))
            or self.account_added
            or self.unconfirmed
            or self.account_removed
            or self.account_ordered
            or self.queued
            or self.marked
            or self.created
            or self.created_in_rekordbox
        )



@dataclass
class Settle:
    """One pair's account order sent with no read back, waiting for the reading that decides it (U231)."""

    one: PairPlan
    steps: PairSteps
    #: The order the moves leave the account playlist in.
    end: tuple[str, ...]
    #: When its last move was sent, or the moves began in an earlier command.
    moved_at: datetime
    rekordbox_after: tuple[playlist_pair.Row, ...] | None
    #: R-3085. Whether those moves were an earlier command's, not all known to have landed, and
    #: their end is an order the account stood in before them, which a list from then shows.
    unsure: bool = False



def _record(
    cfg: config.Config,
    one: PairPlan,
    *,
    rekordbox_after: Sequence[playlist_pair.Row] | None,
    account_after: Sequence[str] | None,
    told: bool = False,
    own_dated: Mapping[str, Mapping[str, str]] | None = None,
) -> bool:
    """Record both snapshots when the whole pair was written, else the links; whether it moved.

    A track held twice is recorded with both rows, so a later sync can tell
    a removed copy from a track taken out and put back. ``told`` is whether the
    last snapshot's order was, where this write has taken that off since (R-3113), and
    ``own_dated`` when the account dated what it added (R-3355).
    """
    from cratekit.modules.outbound import pairs

    # AN UNREAD TRACK DOES NOT HOLD THE SNAPSHOT BACK (R-1264): the account may
    # list it that way for good, and a base that never moved would read every
    # later removal as an addition.
    # R-3035. A LIST THAT MAY BE FROM BEFORE A STOPPED WRITE'S OWN ADD does where the pair
    # stands as its snapshot, since recording it would say synced over what is not known.
    whole = (
        rekordbox_after is not None
        and account_after is not None
        and not one.withheld
        and not one.own_adds_awaited
    )
    # U1112. A TRACK THE SERVICE WITHDREW STAYS IN THE ACCOUNT BASE, so the
    # next sync reads it gone and asks the catalogue again, rather than read
    # the row rekordbox kept as one to put on the account.
    held_after = pair_merge.distinct((*(account_after or ()), *one.kept_off))
    store = pairs.PairStore(cfg)
    owed: tuple[str, ...] = ()
    order_told = False
    matched: dict[str, dict[str, str]] = {}
    if whole and (held := store.get(one.target.account_id)) is not None:
        order_told = _order_told(one, held, account_after, rekordbox_after, told=told or held.order_told)
        matched = _matched_now(one, held, rekordbox_after, back=_back_since(one, held, account_after))
        if one.unread:
            owed = _owed_places(one, account_after, rekordbox_after, links={**held.links, **one.links})
    recorded = store.record(
        one.target.account_id,
        account=list(held_after) if whole else None,
        # U202. The plan's added dates; a track this sync added is dated by the next, and
        # until then by the account's answer to that add, kept apart (R-3355).
        account_added=(
            {one_id: one.account_dates[one_id] for one_id in held_after if one_id in one.account_dates}
            if whole
            else None
        ),
        rekordbox=(
            [pairs.Membership(row.content_id, row.row_id) for row in rekordbox_after]
            if whole
            else None
        ),
        links=one.links,
        name=pair_rename.recorded(store.get(one.target.account_id), one),
        kept_off=one.kept_off,
        returned=one.returned,
        # R-3040. WHAT A STOPPED WRITE'S OWN ADD MAY HAVE PUT THERE that the plan's list did
        # not show, or this snapshot ends what that write said and its track reads as a person's.
        asked=one.own_adds_kept,
        ways_before=_ways_before(store.get(one.target.account_id), one, account_after) if whole else (),
        owed=owed,
        put_before=one.put_before,
        order_told=order_told,
        matched=matched,
        put_in=one.rows_put_in,
        own_dated=own_dated,
        # R-3384. Not of a track on the account again, whose row such a file may be.
        files_left={track: rows for track, rows in one.files_left.items() if track not in held_after},
    )
    if whole:
        _let_go_passed(one.target.account_id, recorded.synced)
    return whole



def _matched_now(
    one: PairPlan, held: Any, rekordbox_after: Sequence[playlist_pair.Row], *, back: Collection[str] = ()
) -> dict[str, dict[str, str]]:
    """Each account track's rows in the rekordbox side recorded now, those its record named among them (R-3195).

    A TRACK WITH NO RECORD BEGINS ONE ONLY FROM THE ROW ITS LINK NAMES: any other may be a second row
    of its recording, the first unread now. But for one of ``back`` (:func:`_back_since`), which had none
    then. A row now another under the same id is read anew.
    """
    after = {row.content_id for row in rekordbox_after}.intersection(one.row_marks)
    links = {**held.links, **one.links}
    found = {}
    for track in {*held.matched, *one.rows_for}:
        was = held.matched.get(track, {})
        if not was and links.get(track) not in after and track not in back:
            continue
        kept = [row for row, mark in was.items() if one.row_marks.get(row) == mark]
        rows = {row: one.row_marks[row] for row in (*kept, *one.rows_for.get(track, ())) if row in after}
        if rows:
            found[track] = rows
    return found


def _back_since(one: PairPlan, held: Any, account: Sequence[str]) -> set[str]:
    """The tracks of ``account`` it did not hold at the last whole sync, each with a row read as it now (R-3409).

    It had no row then, so the row it is read as is the first, though its link names one that left with it
    before. NONE WITH NO SNAPSHOT OF REKORDBOX, as after an older database is put back: a row there may be from
    before (R-3316). Nor one no row is read as, whose files may be another release's.
    """
    if held.rekordbox is None:
        return set()
    new = set(account).difference(held.account or ())
    return {track for track in new if pair_model.remote_key(track) in one.content_of}


def keep_rows_read(cfg: config.Config, planned: Iterable[PairPlan]) -> None:
    """Begin the record of each pair's rows where a sync of both sides has nothing to write (R-3382).

    Only a snapshot began it, so a pair an older version last wrote had none for as long as it stayed
    the same. THE SNAPSHOT STANDS AS BOTH SIDES DO, so what is begun is what one taken now would say.
    Never off a list short of its count, or beside a stopped write's own add not known to be there,
    over which no snapshot is taken either.
    """
    from cratekit.modules.outbound import pairs

    store = pairs.PairStore(cfg)
    for one in planned:
        held = store.get(one.target.account_id)
        if held is None or one.withheld or one.own_adds_awaited:
            continue
        store.began_rows(one.target.account_id, _matched_now(one, held, held.rekordbox or ()))
        store.began_copies(one.target.account_id)


def _stand_as(
    one: PairPlan, account: Sequence[str], rekordbox: Sequence[playlist_pair.Row]
) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """Each side's order as the keys ``one`` read it by, a track it could not read among them."""
    keys = {track: named.key for track, named in one.siblings.items()}
    keys.update({named.remote_id: named.key for named in one.unread})
    stands_for = {content_id: key for key, content_id in one.content_of.items()}
    return (
        pair_merge.distinct(keys.get(track, pair_model.remote_key(track)) for track in account),
        pair_merge.distinct(stands_for.get(row.content_id, "") for row in rekordbox),
    )



def _order_told(
    one: PairPlan, held: Any, account: Sequence[str], rekordbox: Sequence[playlist_pair.Row], *, told: bool
) -> bool:
    """Whether the sides ``one`` leaves stand alike, or apart only by an order made in rekordbox (R-3113).

    Said as it is known, since a snapshot whose sides stand apart does not say whose order it
    is: one made on the account may never have been taken, where a track did not read or the
    pair's account order is never written. Rekordbox's led by its own change, or had before, as
    the last snapshot ``told``.
    """
    there, here = _stand_as(one, account, rekordbox)
    if not pair_merge.order_changed(here, there):
        return True
    if one.unread or one.merged.leader != pair_merge.REKORDBOX:
        return False
    before = [content_id for content_id, _row in one.rekordbox_before]
    return (
        held.rekordbox is None
        or told
        or pair_merge.order_changed(before, [member.content_id for member in held.rekordbox])
    )



def _perhaps_put_in_since(one: PairPlan) -> set[tuple[str, str]]:
    """Each row beside a track that ``one`` cannot say a person took off, or did not, with that track (R-3395).

    Its list was short of the account's count and has not the track, or the catalogue did not say whether
    it offers it still. So the row may be one put in after the track went, and named it would go with it.
    One the record names already stays so. NEVER THE LINKED ROW, first in ``PairPlan.rows_for``: that left
    out, a track withdrawn and offered again would read as a person's removal off the other alone (R-3095).
    """
    untold = {named.remote_id for named in one.withdrawn if named.reason == pair_model.OFFER_UNTOLD}
    return {
        (track, row)
        for track, rows in one.rows_for.items()
        if track not in one.account_listed and (one.withheld or track in untold)
        for row in rows[1:]
    }


def _tracks_of(one: PairPlan, held: Any) -> dict[str, set[str]]:
    """Each row's tracks, by what this sync read it as and by what the pair's record names it for."""
    tracks_of: dict[str, set[str]] = {}
    for named in (one.rows_for, held.matched if held is not None else {}):
        for track, rows in named.items():
            for row in rows:
                tracks_of.setdefault(row, set()).add(track)
    return tracks_of


def _left_both(one: PairPlan, held: Any) -> set[str]:
    """The tracks neither side had at the last whole sync, with nothing kept of one since, so no row went in for one (R-3411).

    A link outlasts its track, so a file of another release still reads as such a one's by its ISRC. The snapshot of
    the account holds one the service withdrew, and ``files_left`` one whose file a sync left in rekordbox. WHAT A
    PERSON PUT BACK SINCE is there: listed or left on the account, or its linked row in rekordbox now or as a sync saw.
    One put back and gone again that no sync kept a word of reads as left, and the track beside it comes back once.
    """
    account = {*(held.account or ()), *(held.left or ()), *one.account_listed, *held.files_left}
    rows = {row for row, _row_id in one.rekordbox_before} | {member.content_id for member in held.stood or ()}
    return {track for track, row in held.links.items() if track not in account and row not in rows}


def _put_in_again_perhaps(one: PairPlan, held: Any, unsaid: Collection[tuple[str, str]]) -> set[str]:
    """The rows of ``unsaid`` the pair's record names already, put in again since any sync saw them (R-3406).

    Such a row may have gone in after its track went, so what stands is no more to be kept as seen beside it than
    a row the record does not name is to be named. NEVER WHILE A MEMBERSHIP A SYNC SAW OF IT STANDS, the row never
    taken out or a copy put in beside it, nor for a row of another track too, which may be what it was put in for,
    but for one that has left both sides (:func:`_left_both`).
    """
    if held is None:
        return set()
    known = {(member.content_id, member.row_id) for member in (*(held.rekordbox or ()), *(held.stood or ()))}
    stands = {row for row, row_id in one.rekordbox_before if (row, row_id) in known}
    tracks_of = _tracks_of(one, held)
    left = _left_both(one, held)
    return {
        row
        for track, row in unsaid
        if row in held.matched.get(track, ()) and row not in stands and tracks_of[row] - left == {track}
    }


def _rows_off(one: PairPlan, held: Any) -> tuple[frozenset[str], frozenset[str]]:
    """The rows whose every track a person is known to have taken off the account, and those with a track listed there (R-3397).

    Every track, by what this sync read each as and by what the pair's record names each for: another release
    of the recording, one the service withdrew and one from a list served short each leave a row out of the first.
    """
    took = set(one.person_took)
    tracks_of = _tracks_of(one, held)
    return (
        frozenset(row for row, tracks in tracks_of.items() if tracks <= took),
        frozenset(row for row, tracks in tracks_of.items() if not tracks.isdisjoint(one.account_listed)),
    )


def _keep_rows_seen(store: Any, one: PairPlan) -> None:
    """Keep the rows ``one`` read as each account track's, and each membership beside its track, before it writes (R-3195, R-3383).

    NOT ONE PUT IN AFTER ITS TRACK WENT (R-3354), NOR IS ANY NAMED FOR A TRACK A PERSON IS KNOWN TO HAVE
    TAKEN OFF (R-3387), since what stands there now no sync has seen beside it, NOR ONE THAT MAY BE SO
    (:func:`_perhaps_put_in_since`). Of any other track off the account its linked row is named, there or
    not: withdrawn, no snapshot may say so, and offered again it would read as their removal (R-3095). Two
    rows named say nothing. Another release of the recording still names each, as it did, so where one is
    listed a row beside the first leaves with it.
    ITS MEMBERSHIP IS KEPT ALL THE SAME: hidden, a row another release names would read as put in since. But
    not one of a row put in again (:func:`_put_in_again_perhaps`).
    """
    there = {content_id for content_id, _row in one.rekordbox_before}
    after = {one.content_of.get(call.key) for call in one.merged.calls if call.added_on == pair_merge.REKORDBOX}
    unsaid = _perhaps_put_in_since(one)
    again = _put_in_again_perhaps(one, store.get(one.target.account_id), unsaid)
    store.saw_rows(
        one.target.account_id,
        {
            track: {
                row: one.row_marks[row]
                for row in rows
                if (row in there or track not in one.account_listed) and row in one.row_marks and row not in after
                and (track, row) not in unsaid
            }
            for track, rows in one.rows_for.items()
            if track not in one.person_took
        },
    )
    off, listed = _rows_off(one, store.get(one.target.account_id))
    store.saw_copies(
        one.target.account_id,
        [(row, row_id) for row, row_id in one.rekordbox_before if row not in after and row not in again],
        off=off, listed=listed,
    )


def _moved_off(
    one: PairPlan,
    held: Any,
    listed: Sequence[str],
    judged: Collection[str],
    readable: Sequence[str],
) -> tuple[tuple[str, ...], frozenset[str]]:
    """Where the last stop's moves left the account, and which of ``judged``, not read, a person moved off that (R-3096).

    THE TRACKS THAT READ STAND WHERE THOSE MOVES CAN HAVE LEFT THEM and one that does not
    read is elsewhere, so a person moved it, however few moves say so against the order kept
    before. NOT IN AN ORDER THE ACCOUNT IS KNOWN TO HAVE STOOD IN, which the provider may
    serve again, nor in one a stop was taking it to, which put there by hand is no reorder,
    nor off a list served short. Fewer than two that read show no order.
    NOR WHERE THIS WRITE HAS AN ORDER TO SEND: what it finishes is then what stands there, and
    would lead in place of the person's.
    NOR WHILE THE PROVIDER MAY SERVE AN ORDER FROM BEFORE THE SNAPSHOT, which no record knows
    and nothing in the list tells from a person's: :data:`pair_held.LATELY` from that sync.
    One a person made and undid since, with no sync between, is not known either, and served
    again past that it is kept as theirs.
    """
    from cratekit.favorites import placeholders
    from cratekit.sync import pair_held

    none: tuple[tuple[str, ...], frozenset[str]] = ((), frozenset())
    if one.withheld or one.account_order is not None:
        return none
    if pair_held.lately(placeholders.parse_hearted(held.synced), pair_model._now()):
        return none
    ways = [way for way in one.stop_ways if len(set(way).intersection(readable)) > 1 and pair_stopped.shows(way, readable)]
    snapshot = tuple(held.account or ())
    known = [(snapshot, snapshot), *held.order_ways, *((start, target) for start, target, _sent, _later in one.stop_went)]
    if not ways or any(pair_stopped.reached(start, end, listed) for start, end in known):
        return none
    return ways[-1], frozenset.intersection(*(pair_merge.moved_among(way, listed, judged, listed) for way in ways))


def _owed_places(
    one: PairPlan,
    account: Sequence[str],
    rekordbox: Sequence[playlist_pair.Row],
    *,
    links: Mapping[str, str],
) -> tuple[str, ...]:
    """The tracks ``one`` could not read whose rows stand elsewhere in ``rekordbox`` than ``account`` lists them (R-3070).

    Kept by the track, since its row may be replaced by another of the recording before it reads.
    Never one of several releases the ``links`` name one row for: which had the place is not known.
    """
    releases = Counter(links.values())
    unread = {named.remote_id: named.key for named in one.unread}
    apart = pair_merge.out_of_run(*_stand_as(one, account, rekordbox), unread.values())
    return tuple(
        track for track, key in unread.items() if key in apart and releases[links.get(track, "")] <= 1
    )



def _unseen(
    one: PairPlan,
    held: Any,
    was: Sequence[str],
    taken: Collection[str],
    listed: Sequence[str],
    kept: Sequence[Any],
    lets_go: Callable[[str, Sequence[str], bool], bool] = lambda *_said: False,
    *,
    skipped: bool,
    sent: bool,
) -> Any:
    """The ``pairs.Unseen`` of the tracks ``one`` could not read, ``was`` the order last kept for the account (R-3042).

    ONE KEPT AS MOVED STAYS SO until a person puts it back, whatever else moved since, and
    one known not to have moved is said by the order itself. One the account did not list,
    or that changed sides only with another not read, is kept as it was last known. ``taken``
    are the ones whose rows this write put where the account lists them (R-3043), and
    ``listed`` the order the account is read as standing in.

    NOR IS ONE A STOPPED WRITE'S OWN MOVES CARRIED (R-3060): beside the tracks that read, all
    not read stand where those moves leave them, and where they began it had not been moved.
    With one of either off that way, each is judged as if there were none.

    AND ONE KEPT AS MOVED STAYS SO AT A STOP where the whole list stands as an earlier one's own
    moves can have left it, no sync before them having skipped a side (R-3102). A sync that is
    ``skipped`` a side lets go of it as it did, though it kept it as it began.

    ``kept`` is what the last such order said of them, and ``lets_go`` whether one is left out
    (R-3108), asked its last known order and whether it was moved from there. ``sent`` is
    whether the account was asked and read back, which alone says an order sent is there (R-3137).
    """
    from cratekit.modules.outbound import pairs

    # ONE OF TWO RELEASES OF A ROW IS READ where the other is, so its move was taken.
    read = {
        one.siblings[track].key if track in one.siblings else pair_model.remote_key(track)
        for track in one.account_now
    }
    unread = {named.remote_id for named in one.unread if named.key not in read and named.remote_id not in taken}
    readable = [track for track in listed if track not in unread]
    absent = set(was) - set(one.account_listed) if one.withheld else set()
    earlier = {track: unseen for unseen in kept for track in unseen.tracks}
    # A TRACK LAST KNOWN ELSEWHERE THAN IT WAS LEFT stands there for one not read since,
    # so its move past that one is not lost as it reads and that one does not.
    def last_known(stood: Sequence[str]) -> tuple[str, ...]:
        last = tuple(stood)
        for unseen in kept:
            last = pair_merge.placed([track for track in last if track not in unseen.tracks], unseen.account)
        return last

    known: dict[tuple[tuple[str, ...], bool], dict[str, bool]] = {(one.account, one.by_stop): {} for one in kept}
    moved_before = {track for unseen in kept for track in unseen.moved}
    # Only after a sync that skipped a side: a stop with none before it is judged by R-3060's rule.
    ways = one.stop_ways if held.side_skipped else ()
    on_way = any(not pair_merge.order_changed(listed, way) for way in one.stop_ways)
    as_left = on_way and bool(ways)
    last = last_known(was)
    # R-3060. WHETHER THOSE MOVES PUT THEM ALL THERE, never each alone: where a person moved
    # one, another can stand on their way and read as the one moved.
    judged = unread.intersection(last, listed)
    # R-3074. A PERSON MAY HAVE MOVED OTHERS SINCE: where none not read had to move from any order
    # the last stop's moves can have left, that order is asked about, and one that had to has them
    # all asked about as listed. The first alone would let go of a move of one of two not read.
    since = listed
    if one.stop_ways and not any(pair_merge.moved_among(way, listed, judged, listed) for way in one.stop_ways):
        since = one.stop_ways[-1]
    began = pair_stopped.began_before(() if ways else one.stop_went, since, judged)
    # R-3096. AND ONE OFF WHERE THEY LEFT IT, the ones that read being there, a person moved: kept
    # from there, so an older list says nothing once the account reads as those moves left it.
    left_at, off = _moved_off(one, held, listed, judged, readable)
    for track in last:
        if track not in absent and track not in unread:
            continue
        # R-3049. A STOPPED WRITE'S OWN MOVES ARE NOBODY'S: one standing where they can have left it
        # is judged where they found it, and one that is not was moved only if it was from there too.
        # One known moved is there only where the whole list is, or it may have been put back.
        # A stop since kept the order after some of them, and with it whatever a person had moved.
        left = as_left or (
            on_way and not skipped
            if track in moved_before
            else any(pair_merge.stands_as(track, listed, way) for way in ways)
        )
        before = earlier.get(track)
        if before is not None and before.by_stop and track in one.account_listed and not pair_merge.moved_among(
            before.account, one.account_listed, (track,), one.account_listed
        ):
            # R-3096. LISTED BACK WHERE THE STOP LEFT IT, so the list that showed it off there says nothing now.
            continue
        order = last if before is None else before.account
        if sent and track in one.unread_finished:
            # R-3137. THIS WRITE PUT IT WHERE THE STOPPED ORDER HAS IT, so no move of a person's is
            # left there to lead, one from before the stop among them (R-3108).
            continue
        there = listed if not left else order if before is None else one.stop_began
        places = (there, began) if began else (there,)
        stood = [order]
        if before is None:
            stood.extend(map(last_known, ways))
        moved, by_stop = track in moved_before, before is not None and before.by_stop
        if track in unread:
            # A write of ours since may have reordered the rest, so one is back only where that is sure.
            moved = all(
                (moved and (left or pair_merge.stands_as(track, place, was)))
                or all(pair_merge.moved_among(then, place, (track,), readable, in_doubt=moved) for then in stood)
                for place in places
            )
            if moved and track in moved_before and skipped and on_way and not ways:
                found = one.stop_went[-1][0]
                moved = pair_merge.stands_as(track, listed, found) or all(
                    pair_merge.moved_among(then, listed, (track,), readable, in_doubt=True) for then in stood
                )
        if not moved and before is None and track in off:
            order, moved, by_stop = left_at, True, True
        if lets_go(track, order, moved):
            continue
        if moved or track in absent or all(pair_merge.moved_among(order, place, (track,), unread) for place in places):
            known.setdefault((order, by_stop), {})[track] = moved
    return tuple(
        pairs.Unseen(
            order,
            tuple(track for track in order if track in tracks),
            tuple(track for track in order if tracks.get(track)),
            by_stop,
        )
        for (order, by_stop), tracks in known.items()
        if tracks
    )



def _leading(
    one: PairPlan,
    held: Any,
    was: Sequence[str],
    taken: Collection[str],
    listed: Sequence[str],
    now: Sequence[str],
    unseen: Sequence[Any],
    *,
    skipped: bool,
    sent: bool,
) -> Any:
    """What :func:`_unseen` says without the moves already let lead, which lead over no order made since (R-3108).

    WHERE THE ACCOUNT'S ORDER LED THIS SYNC, the one it keeps says where every track listed
    stands, so a move made by then is in it. Not where rekordbox's led, though the move was
    counted: no write took it. WHERE IT LED THE LAST SYNC, what was known to be moved by then is
    let go too, whichever leads now. NOR IS ONE STILL MOVED that ``now``, the order kept, has
    where it was last known, as a write of ours may have put it back, at a sync that skips a side
    after one that did. With stops alone before it, theirs may have carried the rest past it (R-3102).
    NOR, WITH A STOPPED WRITE IN HAND, one ``unseen`` does not say was moved, or names nowhere: judged
    from the order kept as it was let go, where that write left the account would read as a later move of it. ONE NOT LISTED (``withheld``)
    stands nobody knows where, so what was said of it stays, and one let go is not named again
    there after a stop. Nor does a short listing say which of two changed places.
    """
    kept = held.order_left
    absent = set(was) - set(one.account_listed) if one.withheld else set()
    led = one.merged.leader == pair_merge.ACCOUNT
    before: set[str] = set()
    if kept is not None and kept.leader == pair_merge.ACCOUNT:
        before = {track for order in kept.may_lead for track in order.moved}
    said = {track for order in unseen for track in order.moved}
    named = {track for order in unseen for track in order.tracks}
    gone: set[str] = set()
    if kept is not None and one.stop_ways:
        gone = {track for order in kept.unseen for track in order.tracks}
        gone -= {track for order in kept.may_lead for track in order.tracks}

    def lets_go(track: str, known: Sequence[str], moved: bool) -> bool:
        if track in absent:
            return track in gone
        if led or track in before:
            return True
        if one.stop_ways and track not in (said if moved else named) and (moved or not one.withheld):
            return True
        return skipped and held.side_skipped and moved and not pair_merge.moved_among(known, now, (track,), one.account_now)

    before_it = kept.may_lead if kept is not None else ()
    return _unseen(one, held, was, taken, listed, before_it, lets_go, skipped=skipped, sent=sent)



def _owed(one: PairPlan, held: Any, account: Sequence[str], rekordbox: Sequence[str]) -> tuple[str, ...] | None:
    """The rows whose place in ``rekordbox`` ``account`` is still owed once ``one`` is written, or None (R-3053).

    Where rekordbox's order led, each on another side of some track than there. WHERE THE
    ACCOUNT'S LED ITS PLACES STAND, taken there yet or not, but for a row owed before that it
    could not take, and one this write adds there where its order has it elsewhere than the add
    leaves it (R-3081). WHERE ONE NOT LISTED STANDS IS A GUESS (``withheld``), so a row owed before
    is owed still, and where rekordbox's order led, every row unless the sides read alike.
    None where the plan did not know: an order never sent, or a stopped write no sync since has said
    it past, whose own record does not say (R-3079), whose moves may be why a track stands where it
    does (R-3116), or that sent any and is finished here.
    """
    if one.rekordbox_owed is None:
        return None
    links = {**held.links, **one.links}
    apart = pair_merge.crossed(rekordbox, [links[track] for track in account if track in links])
    before = set(one.rekordbox_owed)
    if one.withheld:
        apart = before.union(rekordbox if apart else ())
    if one.merged.leader == pair_merge.ACCOUNT:
        apart &= before
        if not one.withheld:
            placed = [one.content_of[key] for key in one.merged.order if key in one.content_of]
            astray = pair_merge.crossed(placed, [links[track] for track in account if track in links])
            apart -= {links[track] for track in one.account_adds if track in links} - astray
    return tuple(row for row in dict.fromkeys(rekordbox) if row in apart)



def _left_in_place(one: PairPlan, held: Any, rekordbox: Sequence[str]) -> tuple[str, ...]:
    """``one.rows_held``, or none where the rows the last whole sync held stand in another order in ``rekordbox`` (R-3099).

    AT THIS WRITE OR ONE BEFORE IT: a row with no title goes behind the one before it, which may
    stand elsewhere on the account, so the place it was carried to is nobody's. NONE, never the
    others alone: each is placed by where the rest stand, the one carried off among them.
    """
    synced = pair_merge.distinct(member.content_id for member in held.rekordbox or ())
    return () if pair_merge.order_changed(pair_merge.distinct(rekordbox), synced) else one.rows_held



def order_left(
    one: PairPlan,
    held: Any,
    *,
    rekordbox_after: Sequence[playlist_pair.Row] | None = None,
    account_after: Sequence[str] | None = None,
    skipped: bool = False,
    asking: bool = False,
) -> Any:
    """The ``pairs.OrderLeft`` a write of ``one`` leaves, a side passed None standing as the plan read it (R-3038).

    ``skipped`` is whether it finished with a side skipped, which no stop does (R-3044), and
    ``asking`` whether the account is about to be asked for what it adds (R-3086).

    A TRACK THE PLAN COULD NOT READ MAY HAVE BEEN MOVED, and kept only where it stands that
    move would never lead, so it is said beside the order (R-3042). Not one whose row this
    write put where the account lists it (R-3043), whose move was taken.

    R-3061. WHEN THE ORDER WAS FINISHED STAYS WHAT IT WAS while each sync since only read the
    account in it, or a pair synced daily with a side skipped would never be past it. NO TIME
    IS SAID WHERE A LIST ALONE shows the account in this order, since any may be an old one, and
    where it stood all along would then be taken as a person's once the hours pass. BUT ONE NO
    OLDER THAN EVERY MOVE SENT (R-3084, :func:`_since_moves`) says it, where no time stands for
    this order: the account did stand in it once they were over.
    """
    from cratekit.modules.outbound import pairs

    # As every sync since the snapshot left it, whichever record this one judged by.
    stops_alone = held.order_left is None or held.order_left.stops_alone
    held = _judged_from(one, held)
    was = held.order_left.account if held.order_left is not None else held.account or ()
    now = tuple(account_after if account_after is not None else one.account_listed)
    taken = one.unread_placed if rekordbox_after is not None else ()
    if one.withheld:
        # Which are not listed is not known, nor where they stand.
        now = pair_merge.placed(now, was)
    rekordbox = (
        tuple(row.content_id for row in rekordbox_after)
        if rekordbox_after is not None
        else tuple(content_id for content_id, _row in one.rekordbox_before)
    )
    listed: Sequence[str] = one.account_listed
    #: R-3084. Whether ``now`` is what a list says, whole.
    read = not one.withheld
    finished = one.stop_finished
    if one.finishing_order and _was_finished(held, one.finishing):
        finished = True
        # R-3041. READ SINCE IN AN ORDER FROM BEFORE THAT, which says nothing of where it
        # stands, nor of whether a track it does not read was moved.
        listed = was
        if account_after is None:
            now, read = was, False
    elif one.finishing_order and not one.withheld:
        # R-3041. READ BACK IN THE ORDER OWED by this write, or by its plan where it had
        # nothing to ask of the account: its moves are over.
        finished = account_after is not None or not one.account_writes
    stamp = timestamp()
    finished_at = held.order_left.finished_at if finished and _was_finished(held, one.finishing) else ""
    # An add alone moves nothing, and is answered over whatever list the plan read.
    moved = account_after is not None and one.account_order
    sent_at = stamp if moved else _sent_at(one, held)
    if finished and moved:
        finished_at = stamp
    elif finished and read and _since_moves(one, sent_at):
        if not finished_at or pair_stopped.reordered(was, now):
            finished_at = stamp
    elif finished_at and pair_stopped.reordered(was, now):
        finished_at = stamp if one.stop_finished else ""
    asked = asking or account_after is not None
    may_stand, added, stop_left = _may_stand(
        one, held, was, now, moved=moved, asked=asked, proven=read and _since_moves(one, _sent_at(one, held))
    )
    before: tuple[Any, ...] = ()
    # R-3126. A WRITE THAT GAVE REKORDBOX ANOTHER ORDER leaves none before it to tell a person's by.
    if not (one.finishing or moved or pair_merge.order_changed(rekordbox, [row for row, _ in one.rekordbox_before])):
        before, added = _before_adds(one, held, now, asked=asked, stamp=stamp)
    held_unseen = held.order_left.unseen if held.order_left is not None else ()
    sent = account_after is not None
    unseen = _unseen(one, held, was, taken, listed, held_unseen, skipped=skipped, sent=sent)
    leading = _leading(one, held, was, taken, listed, now, unseen, skipped=skipped, sent=sent)
    return pairs.OrderLeft(
        account=now,
        rekordbox=rekordbox,
        leader=one.merged.leader,
        at=stamp,
        finishing=one.finishing if one.over_sent_moves else "",
        finished=finished,
        finished_at=finished_at,
        sent_at=sent_at,
        unseen=unseen,
        owed=_owed(one, held, now, rekordbox),
        stops_alone=not skipped and stops_alone,
        may_stand=may_stand,
        added=added,
        returned=_left_in_place(one, held, rekordbox) if skipped or held.side_skipped else (),
        leading=None if leading == unseen else leading,
        stop_left=stop_left,
        before=before,
    )


def _judged_from(one: PairPlan, held: Any) -> Any:
    """``held`` as ``one`` judged it: with what was kept before an add, where the account was read in that order (R-3126)."""
    from dataclasses import replace

    for was in held.order_left.before if held.order_left is not None and one.stood_before else ():
        if was.account == one.stood_before:
            return replace(held, order_left=was)
    return held


def _before_adds(
    one: PairPlan, held: Any, now: Sequence[str], *, asked: bool, stamp: str
) -> tuple[tuple[Any, ...], tuple[str, ...]]:
    """What was kept on the pair before the adds that left in doubt which order the account stands in, and those adds (R-3126).

    AS :func:`_may_stand` HAS IT, with no stopped write behind the pair: an add alone lands last
    on the order the account really holds, and the list it is answered over may be from before
    that one. ONLY WHILE THAT LIST MAY BE SO OLD, so not of what was kept longer ago. An earlier
    add's is kept until a list tells, a write moves the account or gives rekordbox an order, or
    the order now kept is that one.
    """
    from dataclasses import replace

    from cratekit.favorites import placeholders
    from cratekit.modules.outbound import pairs

    kept = held.order_left
    before: tuple[Any, ...] = ()
    added: tuple[str, ...] = ()
    if kept is not None:
        doubted = pair_stopped.in_doubt(kept, (one.account_listed,), [was.account for was in kept.before])
        before = tuple(was for was in kept.before if was.account in doubted)
        added = kept.added if before else ()
    if asked and one.account_adds:
        there = (*one.account_listed, *one.account_adds)
        last = kept or pairs.OrderLeft(tuple(held.account or ()), (), "", held.synced, sent_at="")
        before = tuple(
            replace(
                was,
                account=pair_merge.appended(was.account, one.account_adds, there),
                at=stamp,
                may_stand=(),
                added=(),
                stop_left=(),
                before=(),
            )
            for was in (last, *before)
            if pair_held.lately(placeholders.parse_hearted(was.at), pair_model._now())
        )
        added = pair_merge.distinct((*added, *one.account_adds))
    before = tuple(was for was in before if not pair_stopped.shows(now, was.account))
    return before, added if before else ()


def _sent_at(one: PairPlan, held: Any) -> str | None:
    """When any write since the snapshot last sent the account a move, before this one (R-3084).

    KEPT WITH THE ORDER, whatever that says: a stop's record is let go with its run, and a move
    a finished sync sent has none. Empty where none was sent, None where one is not known or does not read.
    """
    from cratekit.favorites import placeholders

    said = (one.stops_sent_at, held.order_left.sent_at if held.order_left is not None else "")
    sent = [placeholders.parse_hearted(at) for at in said if at != ""]
    if None in sent:
        return None
    return max(sent).isoformat() if sent else ""



def _since_moves(one: PairPlan, sent_at: str | None) -> bool:
    """Whether the list ``one`` read cannot be from before the last move sent, at ``sent_at`` (R-3084).

    BY WHEN IT WAS ASKED FOR, never when it is written from, which a gate may be answered hours
    later. No where either is not known.
    """
    from cratekit.favorites import placeholders
    from cratekit.sync import pair_held

    listed_at, last = placeholders.parse_hearted(one.listed_at), placeholders.parse_hearted(sent_at)
    return listed_at is not None and last is not None and listed_at - last >= pair_held.LATELY



def _may_stand(
    one: PairPlan, held: Any, was: Sequence[str], now: Sequence[str], *, moved: bool, asked: bool, proven: bool
) -> tuple[tuple[tuple[str, ...], ...], tuple[str, ...], tuple[tuple[str, ...], ...]]:
    """The orders the account may stand in rather than ``now``, and the tracks whose adds left that in doubt (R-3086).

    And the orders a second stop's moves can still have left it in, while nothing is added (R-3124).

    AN ADD ALONE MOVES NOTHING, and is answered with the list the plan read, the additions
    last. Finishing a stopped order, that list may be from before the order the account really
    holds, on which they land last too: the one last kept for it (``was``), or, after a stop no
    sync kept one since, any its moves can have left. NOR DOES ONE KEPT FROM A LIST ALONE since
    a second stop say which of those it is, so they are said again until a track is added, or
    until a list is ``proven``, read too long after the last move to be from before it.
    EACH LATER ADD LANDS ON THEM ALL, and a list with one in it ends the doubt over each it
    does not show (:func:`pair_stopped.in_doubt`).

    SAID BEFORE THE ACCOUNT IS ASKED TOO, since the order kept then is that list's, and
    nothing after it says which was kept before. NOTHING where two readings agreed on an
    order a person made since that one.

    R-3123. NOR DO MOVES SENT BESIDE THE ADD SETTLE IT, planned from that list and read back
    in one as old: each order in doubt is said as they leave it. NOT YET where moves were
    sent and no track added, which no list holding one tells the end of.
    """
    if moved and not one.account_adds:
        return (), (), ()
    if not (one.finishing_order or one.stop_finished and pair_stopped.shows(was, one.account_listed)):
        return (), (), ()
    kept = held.order_left
    orders: tuple[tuple[str, ...], ...] = ()
    if kept is not None:
        orders = pair_stopped.in_doubt(kept, (one.account_listed, *held.readings, *held.read_past))
    if _since_moves(one, _sent_at(one, held)):
        # R-3123. THE TRACK IN IT OR NOT: with it taken off on both sides since, no other list would end the doubt.
        orders = tuple(order for order in orders if pair_stopped.shows(order, one.account_listed))
    added = kept.added if orders else ()
    stop_left = () if proven else one.stop_left
    if asked and one.account_adds:
        there = (*one.account_listed, *one.account_adds)
        # R-3123. ONE THE ORDER HOLDS ALREADY, asked for again, stays where it stands where the list is
        # from before its add, and lands last where a person took it off since.
        orders = tuple(
            pair_merge.appended(order, gone, there)
            for order in one.stop_ways or (tuple(was), *stop_left, *orders)
            for gone in ((), one.account_adds)
        )
        added, stop_left = pair_merge.distinct((*added, *one.account_adds)), ()
        if moved:
            orders = _as_moved(one, now, orders)
            # ONE A LIST FROM BEFORE THE MOVES HOLDS tells nothing of where they left the account.
            # With none left, only a list read past those hours ends the doubt, or a whole sync.
            before = {track for reading in (*held.readings, *held.read_past) for track in reading}
            added = tuple(track for track in added if track not in before)
        # Before the account answers, what it is left in holds them too, or one that differs in where
        # they stand alone would read as the order left.
        now = pair_merge.appended(now, (), one.account_adds)
    orders = tuple(order for order in dict.fromkeys(orders) if not pair_stopped.shows(now, order))
    return orders, added if orders else (), stop_left



def _as_moved(one: PairPlan, now: Sequence[str], orders: Iterable[Sequence[str]]) -> tuple[tuple[str, ...], ...]:
    """Each of ``orders`` the account may have stood in as this write's moves leave it, ``now`` read back after them (R-3123).

    Each holds every track the moves were planned over, and one no longer there is left out,
    since a move is sent by its place.
    """
    held = set(now)
    start = [track for track in pair_merge.appended(one.account_listed, (), one.account_adds) if track in held]
    return tuple(
        pair_stopped.carried(start, one.account_order or (), [track for track in order if track in held])
        for order in orders
    )



def _was_finished(held: Any, run_id: str) -> bool:
    """Whether a sync before this one finished the order the run ``run_id`` stopped in (R-3041)."""
    kept = held.order_left
    return kept is not None and kept.finished and kept.finishing == run_id



def _order_ways(one: PairPlan, held: Any, left: Any, account_after: Sequence[str] | None) -> list[Any]:
    """Each way the account's order is known to have gone, once a write of ``one`` left it as ``left`` (R-3041).

    KEPT WHATEVER EACH WRITE FOUND, a stop between two of them too, or an order from before
    it, which the provider may serve again, would read as a person's. Never one from a list
    served short, which the account never stood in.

    WHAT EARLIER SYNCS READ AND HELD IS KNOWN TOO, once this one says where the account
    stands: as this write left it, or as a stopped order was found finished. Where a plan
    took an order two readings agree on, only what was read before those: the last reading may be
    a person's order, and this list one served late. Never the order it stands in now. One may hold a
    track its list lacked, where a stop's moves leave it (R-3143).
    """
    ways = list(held.order_ways)
    if not ways and held.order_left is not None:
        ways.append((held.order_left.account, held.order_left.account))
    began = tuple(one.account_listed)
    now = began if account_after is None else tuple(account_after)
    ended_now = left.finished and not _was_finished(held, left.finishing)
    read = held.read_past if one.stop_finished else ()
    if account_after is not None or ended_now:
        read = (*held.read_past, *held.readings)
    ways += [(order, order) for order in read if not pair_stopped.shows(now, order)]
    if not one.withheld:
        ways.append(_way(one, now))
    return ways



def _keep_order(
    cfg: config.Config,
    one: PairPlan,
    *,
    rekordbox_after: Sequence[playlist_pair.Row] | None,
    account_after: Sequence[str] | None = None,
    keep: bool = True,
    skipped: bool = False,
    asking: bool = False,
) -> None:
    """Keep the order this write leaves on each side, for the next plan to tell a person's by (R-3038).

    BEFORE THE ACCOUNT IS ASKED ANYTHING, for a write that may stop there (R-3044), and
    after one that moved no snapshot. ``keep`` false lets go of what this write itself
    kept: it neither stopped nor skipped a side, and no sync since the snapshot had.
    ``skipped`` and ``asking`` are :func:`order_left`'s.
    """
    from cratekit.modules.outbound import pairs

    store = pairs.PairStore(cfg)
    held = store.get(one.target.account_id)
    if held is None or not (keep or held.order_left is not None):
        return
    if not keep:
        store.leave_order(one.target.account_id, None, held.order_ways)
        return
    left = order_left(
        one,
        held,
        rekordbox_after=rekordbox_after,
        account_after=account_after,
        skipped=skipped,
        asking=asking,
    )
    store.leave_order(one.target.account_id, left, _order_ways(one, held, left, account_after))



def _order_kept(cfg: config.Config, one: PairPlan) -> bool:
    """Whether a sync since the pair's snapshot already kept the order it left (R-3038)."""
    from cratekit.modules.outbound import pairs

    held = pairs.PairStore(cfg).get(one.target.account_id)
    return held is not None and held.order_left is not None



def _way(one: PairPlan, now: Sequence[str]) -> Any:
    """The way a write of ``one`` took the account's order, from what its plan read to ``now`` (R-3041)."""
    began, there = tuple(one.account_listed), set(now)
    return pair_merge.appended(began, [x for x in began if x not in there], now), tuple(now)



def _ways_before(held: Any, one: PairPlan, now: Sequence[str]) -> list[tuple[str, Any]]:
    """What the snapshot this write takes of ``now`` lets go of: each way the account's order went before it (R-3085).

    WITH WHEN IT IS LET GO, the latest the account can have left it, since the provider may serve
    it for :data:`pair_held.LATELY` from then. Not the order it stands in.
    """
    if held is None:
        return []
    gone: dict[Any, str] = {}
    for until, way in (*one.ways_gone, *(("", way) for way in (*held.order_ways, _way(one, now)))):
        gone.pop(way, None)
        gone[way] = until
    stamp, stands = timestamp(), (tuple(now), tuple(now))
    return [(until or stamp, way) for way, until in gone.items() if way not in (stands, ((), ()))]



def _let_go_passed(account_id: str, synced: str) -> None:
    """Let go of every carried record of this pair its new snapshot passed (R-1372).

    One that cannot be let go is left; the next plan reads it as no write.
    """
    from cratekit.favorites import placeholders
    from cratekit.sync import held_plan

    moment = placeholders.parse_hearted(synced)
    if moment is None:
        return
    records, _problems = held_plan.carried()
    for run_id, key in pair_stopped.passed_by(
        records,
        account_id=account_id,
        moment=moment,
        new=NEW,
        account=STEP_ACCOUNT,
        made=STEP_MADE,
    ):
        held_plan.let_go(run_id, key)



def _made(
    cfg: config.Config, one: PairPlan, *, resumed: bool = False
) -> tuple[PairPlan, bool]:
    """Make a discovered playlist's account side in its root folder, pair it; whether it made it (U198).

    Folder and playlist are reserved in the pairs document under its lock
    before they are created, so an unwritable document refuses before
    anything is made and a stopped sync leaves what it made recorded.

    ``resumed`` (U210): an earlier command began making it. The playlist is
    moved into its folder again, since the stop may have come before the
    move, but only when recorded as made for this pair here, so one the
    author paired by hand is never moved.
    """
    from dataclasses import replace

    from cratekit.modules.outbound import account as outbound_account
    from cratekit.modules.outbound import pairs

    place = one.place
    assert place is not None
    remote = outbound_account.resolve(cfg)
    store = pairs.PairStore(cfg)
    folder_id, _created = store.reserve_folder(
        place.folder,
        lambda: remote.create_folder(place.folder),
        adopt=place.folder_id if place.action == FOLDER_ADOPT else "",
        stale=place.stale,
        held=place.held,
    )
    account_id, made = store.reserve_made(
        one.target.rekordbox_id,
        name=place.title,
        folder=place.folder,
        create=lambda: remote.create_playlist(place.title),
    )
    if made or (resumed and _made_here(store.get(account_id), one)):
        remote.move_to_folder(account_id, folder_id)
    return replace(one, target=replace(one.target, account_id=account_id, marked=True)), made



def _made_here(held: Any, one: PairPlan) -> bool:
    """Whether the pairs document records this account playlist as made for this pair here (U210)."""
    place = one.place
    return (
        held is not None
        and bool(held.made)
        and held.rekordbox_id == one.target.rekordbox_id
        and place is not None
        and held.folder == place.folder
    )



def _made_in_rekordbox(
    cfg: config.Config, one: PairPlan, *, adds_only: bool = False
) -> tuple[PairPlan, playlist_pair.Written | None]:
    """Make an account playlist's rekordbox side at its home, and pair it (U202).

    The pairs lock is taken before the database opens, so an unwritable
    document refuses before anything is made. One another sync paired first
    makes nothing and answers None. It is read back after it is recorded, so
    a read back that refuses leaves it paired. The handle is MARKED ADDS ONLY
    when the plan is (U1095), the guarded writer's backstop.
    """
    from dataclasses import replace

    from cratekit.modules.outbound import pairs
    from cratekit.sync import pair_reverse

    home = one.home
    assert home is not None
    holder: dict[str, Any] = {}

    def landed(playlist_id: str) -> None:
        holder["landed"] = playlist_id

    def create() -> str:
        db = rb_writer.open_db(rb_writer.live_db_path(cfg), require_closed=True, cfg=cfg)
        try:
            with rb_writer.adds_only(db, adds_only):
                holder["written"] = pair_reverse.create(
                    cfg,
                    db,
                    home,
                    one.change.order,
                    source=f"{PAIR_SOURCE}:{one.target.account_id}",
                    analysis_roots=analysis_store.watch_roots(cfg),
                    on_commit=landed,
                )
        except BaseException as exc:
            # A FAILURE AFTER THE COMMIT still pairs what landed, so the playlist
            # is never left unpaired; it is raised once the pair is recorded.
            if not holder.get("landed"):
                raise
            holder["failed"] = exc
            return holder["landed"]
        finally:
            rb_writer.close_db(db)
        return holder["written"].playlist_id

    rekordbox_id, made = pairs.PairStore(cfg).reserve_made_rekordbox(
        one.target.account_id, name=one.name, folder=home.folder, create=create
    )
    if "failed" in holder:
        raise holder["failed"]
    if not made:
        return one, None
    change = replace(one.change, playlist_id=rekordbox_id)
    playlist_pair.assert_read_back(holder["written"], change)
    return (
        replace(
            one,
            target=replace(one.target, rekordbox_id=rekordbox_id, marked=True),
            change=change,
        ),
        holder["written"],
    )



def _queue(cfg: config.Config, one: PairPlan, store) -> str:
    """Queue the pair's missing tracks through the intake path, once. The job id, or ``""``."""
    if not one.acquire:
        return ""
    job = intake_cli.queue_playlist(
        store,
        cfg,
        handler_key=INTAKE_HANDLER,
        reference=one.target.account_id,
        tracks=one.acquire,
        source_id=PAIR_SOURCE,
        name=one.name,
    )
    return job.job_id



#: U231. Seconds from an order's last move to the one reading that decides it,
#: spent on the other pairs' writes and slept only for what is left. Not a
#: measured fit; an order this window does not cover is left pending.
SETTLE_SECONDS = 30.0

#: R-3046. How long after a write asks for a track the account may date that add: its
#: own clock ahead of this one, and a long add's later requests. A choice, not a measured
#: fit. A date past it is a person's; an own add dated past it comes back, as before. HELD
#: ONLY WHERE THE ACCOUNT DID NOT SAY WHEN (R-3059).
OWN_ADD_WITHIN = timedelta(minutes=10)

#: R-3059. How long after the playlist's own date of its last add the account may date the track
#: added. Whether the two are the same was never seen, and an own add dated a moment past the
#: one held would come back on both sides. A choice, not a measured fit.
OWN_ADD_OVER = timedelta(minutes=1)



class PairSteps:
    """One pair's steps in its run's record (U210), or no record at all.

    ``steps`` is the run's :class:`cratekit.sync.held_plan.Steps`, or None for
    a write that keeps no record. ``key`` is the pair as the gate names it.
    """

    def __init__(self, steps: Any, key: str) -> None:
        self.steps = steps
        self.key = key

    def has(self, step: str) -> bool:
        return self.steps is not None and self.steps.has(self.key, step)

    def get(self, step: str, default: Any = None) -> Any:
        return default if self.steps is None else self.steps.get(self.key, step, default)

    def mark(self, step: str, value: Any = True) -> None:
        """Record one step, and stop the write when the record cannot be written."""
        if self.steps is None:
            return
        try:
            self.steps.mark(self.key, step, value)
        except OSError as exc:
            raise steps_unwritten(self.steps.run_id, exc) from None

    def carry(self) -> None:
        """Keep this pair's steps past its run (R-1372), and stop the write when they cannot be kept."""
        if self.steps is None:
            return
        from cratekit.sync import held_plan

        try:
            held_plan.carry(self.steps, self.key)
        except OSError as exc:
            raise steps_unwritten(self.steps.run_id, exc) from None

    def mark_asked(self, asked: Mapping[str, Any], *, step: str = STEP_ASKED) -> None:
        """Record and carry what an add that failed asked for (R-3021), or an answered one left out (R-3029), as ``step``.

        ONE THAT CANNOT BE KEPT IS LEFT, since the add's own failure is what the run
        stops on, a park with how to continue it among them.
        """
        if self.steps is None:
            return
        from cratekit.sync import held_plan

        try:
            # BESIDE WHAT AN EARLIER COMMAND ASKED FOR, or a later request's failure forgets it.
            before = self.get(step) or self.carried(step)
            earlier = before if isinstance(before, Mapping) else {}
            self.steps.mark(self.key, step, {**earlier, **asked})
            held_plan.carry_step(self.steps, self.key, step)
        except OSError:
            return

    def carried(self, step: str) -> Any:
        """One step of what this pair's steps carried past its run, or None (U231).

        Read when the run's own steps are unreadable or gone, so a continue
        never sends its order's moves again.
        """
        if self.steps is None:
            return None
        from cratekit.sync import held_plan

        return held_plan.carried_step(self.steps.run_id, self.key, step)

    def let_go(self) -> None:
        """Let go of what this pair's steps carried past its run, once the pair is done (R-1372).

        One that cannot be let go is left; the later snapshot makes it no write.
        """
        if self.steps is None:
            return
        from cratekit.sync import held_plan

        held_plan.let_go(self.steps.run_id, self.key)



def steps_unwritten(run_id: str, exc: OSError) -> CratekitError:
    """The refusal a write stops with when its steps cannot be recorded (U210)."""
    return refuse(
        STEPS_UNWRITTEN,
        f"the steps of run {run_id} could not be recorded ({type(exc).__name__}: {exc}), "
        f"so the write stopped rather than go on with nothing a continue could start from; "
        f"what it wrote before that is kept",
        steps=(
            "make Cratekit's state directory writable, then run crate sync pair again and "
            "answer both gates over the plan it shows",
        ),
        origin=_ORIGIN,
        detail={"run_id": run_id, "error": f"{type(exc).__name__}: {exc}"},
    )



def _landed(playlist_id: str, rows: Sequence[playlist_pair.Row]) -> dict[str, Any]:
    """What a rekordbox step records: the playlist and its memberships as the commit left them."""
    return {
        "playlist_id": str(playlist_id),
        "rows": [[str(row.content_id), str(row.row_id)] for row in rows],
    }



def _members(cfg: config.Config, playlist_id: str) -> tuple[playlist_pair.Row, ...]:
    """A rekordbox playlist's live memberships, read with nothing written (U210)."""
    db = rb_writer.open_db(
        rb_writer.live_db_path(cfg), require_closed=False, check_app_version=False, cfg=cfg
    )
    try:
        return playlist_pair.members(db, playlist_id)
    finally:
        rb_writer.close_db(db)



def _with_account_id(one: PairPlan, account_id: str) -> PairPlan:
    from dataclasses import replace

    return replace(one, target=replace(one.target, account_id=account_id, marked=True))



def _with_rekordbox_id(one: PairPlan, rekordbox_id: str) -> PairPlan:
    from dataclasses import replace

    return replace(
        one,
        target=replace(one.target, rekordbox_id=rekordbox_id, marked=True),
        change=replace(one.change, playlist_id=rekordbox_id),
    )



def _queue_once(cfg: config.Config, one: PairPlan, store, steps: PairSteps) -> str:
    """Queue the pair's missing tracks unless an earlier command of the run did (U210).

    The job id queued now, or ``""``; queueing again would ask for every track twice.
    """
    if steps.has(STEP_QUEUED):
        return ""
    job_id = _queue(cfg, one, store)
    steps.mark(STEP_QUEUED, job_id)
    return job_id



def apply_pair(
    cfg: config.Config,
    one: PairPlan,
    *,
    rekordbox: bool,
    account: bool,
    store,
    account_listed: Sequence[str] | None = None,
    steps: PairSteps | None = None,
    adds_only: bool = False,
) -> Done:
    """Write one pair: mark it, rekordbox and the queue, then the account, then its snapshot.

    ``account_listed`` is the account playlist as the check before the write
    read it (U209). An unbegun continue hands it to the adapter to agree with
    first (R-1420); a finish is held to the plan's own reading (R-1411). A
    pair with nothing to write on the account takes it as that side's
    snapshot rather than listing the playlist again.

    ``steps`` is this pair's record in its run (U210). Each step is recorded
    as it lands and a recorded step is not done again; the account writes
    are begun again whole, since each skips what the playlist already holds.

    ``adds_only`` (U1095) marks each rekordbox handle adds only, as the plan
    was classified, so a write that would change what was there is refused.
    """
    from dataclasses import replace

    from cratekit.modules.outbound import pairs

    steps = steps if steps is not None else PairSteps(None, one.target.key)
    done = Done(account_id=one.target.account_id)
    if not (rekordbox or account):
        return done
    if one.adds_before and not rekordbox:
        # R-3131. Never asked of a sync that skips rekordbox, which keeps the row's place as owed.
        one = replace(one, account_order=one.order_skipping)
    rekordbox_after: tuple[playlist_pair.Row, ...] | None = None
    account_after: tuple[str, ...] | None = None
    if one.target.rekordbox_new:
        # U202. THE REKORDBOX SIDE IS MADE ONLY ON REKORDBOX'S GATE; with nothing
        # made there is nothing to pair, and the next sync finds it again.
        if not rekordbox:
            return done
        landed = steps.get(STEP_REKORDBOX)
        if isinstance(landed, dict) and landed.get("playlist_id"):
            # U210. MADE BY AN EARLIER COMMAND OF THIS RUN, so it is read back.
            one = _with_rekordbox_id(one, str(landed["playlist_id"]))
            rekordbox_after = _members(cfg, one.target.rekordbox_id)
        else:
            one, written = _made_in_rekordbox(cfg, one, adds_only=adds_only)
            if written is None:
                return done
            # U1220. The account's gate may be left, and the pair is of this database all the same.
            pair_forget.remember(cfg, [one.target.account_id])
            steps.mark(STEP_REKORDBOX, _landed(one.target.rekordbox_id, written.read_back))
            done.marked = True
            done.created_in_rekordbox = one.target.rekordbox_id
            done.rekordbox = written
            rekordbox_after = written.read_back
        done.queued = _queue_once(cfg, one, store, steps)
        # Nothing further on rekordbox: the playlist was made holding the plan.
        rekordbox = False
    elif one.target.new:
        # U198. THE ACCOUNT SIDE IS MADE ONLY ON THE ACCOUNT'S GATE; with nothing
        # made there is nothing to pair, and the next sync finds it again.
        if not account:
            return done
        made = steps.get(STEP_MADE)
        if isinstance(made, str) and made:
            # U210. MADE AND IN ITS FOLDER IN AN EARLIER COMMAND OF THIS RUN.
            one = _with_account_id(one, made)
            done.account_id = made
        else:
            resumed = steps.has(STEP_MAKING)
            steps.mark(STEP_MAKING)
            one, created = _made(cfg, one, resumed=resumed)
            steps.mark(STEP_MADE, one.target.account_id)
            done.account_id = one.target.account_id
            done.marked = True
            if created:
                done.created = one.target.account_id
    else:
        pairs.PairStore(cfg).mark(one.target.account_id, one.target.rekordbox_id, name=one.name)
        done.marked = not one.target.marked
        # U1220. ITS ROWS ARE THIS DATABASE'S, and a sync may stop before anything else is kept.
        pair_forget.remember(cfg, [one.target.account_id])
        _keep_rows_seen(pairs.PairStore(cfg), one)

    # R-3044. A PAIR WHOSE ACCOUNT ORDER IS WRITTEN keeps it whether or not one did before.
    kept_before = _order_kept(cfg, one)
    keeping = kept_before or one.order_judged
    # NOR AGAIN IN A CONTINUE of a run that recorded its order: said later than that
    # record, it would read as a sync since that took another, and end the order owed.
    ordered_before = bool(steps.get(STEP_ORDERING) or steps.carried(STEP_ORDERING))
    told = False
    if rekordbox:
        landed = steps.get(STEP_REKORDBOX)
        if isinstance(landed, dict):
            # U210. THE COMMIT LANDED IN AN EARLIER COMMAND OF THIS RUN, so it is read back.
            rekordbox_after = _members(cfg, one.target.rekordbox_id)
        else:
            db = rb_writer.open_db(rb_writer.live_db_path(cfg), require_closed=True, cfg=cfg)
            try:
                if one.rekordbox_writes:
                    # R-3113. BEFORE THE COMMIT, since what follows may record no snapshot.
                    told = not one.change.empty and pairs.PairStore(cfg).doubt_order(one.target.account_id)
                    _forget_asked(one.target.account_id, one.change.removes, cfg)
                    with (
                        pair_rename.noted(pairs.PairStore(cfg), db, one),
                        _taking_out(cfg, db, one),
                        rb_writer.adds_only(db, adds_only),
                    ):
                        written = playlist_pair.apply(
                            cfg,
                            db,
                            one.change,
                            source=f"{PAIR_SOURCE}:{one.target.rekordbox_id}",
                            analysis_roots=analysis_store.watch_roots(cfg),
                        )
                        playlist_pair.assert_read_back(written, one.change)
                    done.rekordbox = written
                    rekordbox_after = written.read_back
                else:
                    rekordbox_after = playlist_pair.members(db, one.target.rekordbox_id)
                # U1220. AS THE COMMIT LEFT IT, before anything is kept of it.
                pair_forget.remember(cfg, [one.target.account_id], db)
            finally:
                rb_writer.close_db(db)
            steps.mark(STEP_REKORDBOX, _landed(one.target.rekordbox_id, rekordbox_after))
        # BEFORE THE QUEUE TOO, which can fail with rekordbox written.
        _rows_stand(cfg, one, rekordbox_after)
        if not ordered_before:
            _keep_order(cfg, one, rekordbox_after=rekordbox_after, keep=keeping, asking=account)
        done.queued = _queue_once(cfg, one, store, steps)
    else:
        _rows_stand(cfg, one, None)

    if account:
        from cratekit.modules.outbound import account as outbound_account

        if not rekordbox:
            # U1220. What the account's steps keep names rekordbox's rows too.
            pair_forget.remember(cfg, [one.target.account_id])
        if not rekordbox and not ordered_before:
            _keep_order(cfg, one, rekordbox_after=rekordbox_after, keep=keeping, asking=True)
        # BEFORE THE FIRST ACCOUNT CALL (U210), so a continue reads the playlist
        # as part written, and WHEN (U225), so a later plan knows the latest write.
        steps.mark(STEP_ACCOUNT, timestamp())
        remote = outbound_account.resolve(cfg)
        playlist_id = one.target.account_id
        # U226. What the adapter records from here is this pair's, however it ends.
        first = len(remote.read_backs())
        try:
            account_after = _write_account(
                one,
                remote,
                playlist_id,
                done,
                steps,
                account_listed=account_listed,
                rekordbox_after=rekordbox_after,
                earlier=Earlier(cfg, playlist_id),
                cfg=cfg,
            )
        except Exception:
            if done.pending:
                # R-2982, R-2996. Part of the write landed before this failure: the
                # pair keeps what one left pending does, and the run stops on it.
                _leave_pending(cfg, one, done, rekordbox_after)
            raise
        finally:
            done.read_backs = list(remote.read_backs()[first:])
        if account_after is None:
            if done.settle is not None:
                done.settle.rekordbox_after = (
                    tuple(rekordbox_after) if rekordbox_after is not None else None
                )
            if done.pending:
                _leave_pending(cfg, one, done, rekordbox_after)
            return done
    done.snapshot = _record(
        cfg, one, rekordbox_after=rekordbox_after, account_after=account_after, told=told, own_dated=done.own_dated
    )
    if account_after is not None and not done.snapshot and (done.account_added or done.account_removed):
        # R-2941. NOR DOES A SIDE SKIPPED AT ITS GATE move the snapshot over this write.
        pairs.PairStore(cfg).leave(one.target.account_id, account_after, at=timestamp())
    elif one.stop_finished and not one.withheld and not done.snapshot:
        # R-3041. NOR THE ORDER A PERSON MADE SINCE, or a list in the finishing sync's own,
        # served again, would be the one said to have been left and never asked about.
        there = account_after if account_after is not None else one.account_listed
        pairs.PairStore(cfg).leave(one.target.account_id, there, at=timestamp())
    if not done.snapshot:
        skipped = rekordbox_after is None or account_after is None
        _keep_order(
            cfg,
            one,
            rekordbox_after=rekordbox_after,
            account_after=account_after,
            keep=kept_before or skipped,
            skipped=skipped,
        )
    if one.own_adds_awaited:
        # R-3035. ITS RUN IS NOT DONE EITHER: a continue's own record is what says what it asked for.
        done.pending, done.awaited, done.name = True, one.own_adds_awaited, one.name
        if account:
            listed = pair_merge.distinct((*one.account_now, *one.kept_off))
            pairs.PairStore(cfg).date(
                one.target.account_id, {key: one.account_dates[key] for key in listed if key in one.account_dates}
            )
        return done
    steps.mark(STEP_DONE, done.account_id or one.target.key)
    steps.let_go()
    return done



@contextmanager
def _taking_out(cfg: config.Config, db: Any, one: PairPlan) -> Iterator[None]:
    """Keep which rows the commit inside takes out of rekordbox, and not of one that never landed (R-3281).

    BEFORE THE COMMIT, or a kill after it leaves the row's going to be read as a person's.
    """
    from cratekit.modules.outbound import pairs

    rows = {row: row_id for row, row_id in one.rekordbox_before if row in one.change.removes}
    pairs.PairStore(cfg).took_out(one.target.account_id, rows, at=one.read_at)
    try:
        yield
    except BaseException:
        with suppress(Exception):
            # AS THE DATABASE HAS THEM, since the commit may have landed and what followed raised.
            _rows_stand(cfg, one, playlist_pair.members(db, one.target.rekordbox_id))
        raise


def _rows_stand(cfg: config.Config, one: PairPlan, rows: Sequence[playlist_pair.Row] | None) -> None:
    """Let go of what is kept of each row a sync took out that stands again (R-3281), as the plan read them where ``rows`` is None."""
    from cratekit.modules.outbound import pairs

    pairs.PairStore(cfg).rows_stand(
        one.target.account_id,
        one.rekordbox_before if rows is None else [(row.content_id, row.row_id) for row in rows],
        put=one.change.adds,
        as_another=one.rows_out_as_another,
    )


def _leave_pending(
    cfg: config.Config,
    one: PairPlan,
    done: Done,
    rekordbox_after: Sequence[playlist_pair.Row] | None,
) -> None:
    """Keep what a pair whose add is not known whole still knows (R-2941)."""
    from cratekit.modules.outbound import pairs

    # THE LINKS AND NO SNAPSHOT, as a side skipped at its gate leaves them, so a
    # row this write linked still reads as its track.
    _record(cfg, one, rekordbox_after=rekordbox_after, account_after=None)
    # AND WHAT IT LEFT THERE, beside the snapshot that did not move, so the next
    # plan knows a list from before this write for one (R-2942).
    pairs.PairStore(cfg).leave(one.target.account_id, done.left, at=timestamp())
    if one.order_judged and not one.account_order:
        # R-3044. NO ORDER IS OWED, so no record of one says where what it added stands.
        _keep_order(cfg, one, rekordbox_after=rekordbox_after, account_after=done.left)


def rekordbox_half(cfg: config.Config, db: Any, pairs: Sequence[PairPlan]) -> dict[str, Any]:
    """The rekordbox half of ``pairs`` on the handle the caller holds, each read back (U1095).

    What a rehearsal writes on its copy: each playlist a reverse pair makes
    (:func:`cratekit.sync.pair_reverse.create`) and each pair's change
    (:func:`cratekit.write.playlist_pair.apply`), on the one handle, marked as
    the caller marked it. NO ACCOUNT CALL, NO PAIR RECORD, NO QUEUED JOB AND
    NO STEP: those are the live write's alone. Answers what it wrote.
    """
    from dataclasses import replace

    from cratekit.sync import pair_reverse

    roots = analysis_store.watch_roots(cfg)
    said = {
        "made_in_rekordbox": 0, "pairs_written": 0, "added": 0, "removed": 0, "renumbered": 0,
        "renamed": 0,
    }
    for one in pairs:
        if one.target.rekordbox_new:
            if one.home is None:
                continue
            written = pair_reverse.create(
                cfg, db, one.home, one.change.order,
                source=f"{PAIR_SOURCE}:{one.target.account_id}", analysis_roots=roots,
            )
            playlist_pair.assert_read_back(
                written, replace(one.change, playlist_id=written.playlist_id)
            )
            said["made_in_rekordbox"] += 1
        elif one.rekordbox_writes:
            written = playlist_pair.apply(
                cfg, db, one.change,
                source=f"{PAIR_SOURCE}:{one.target.rekordbox_id}", analysis_roots=roots,
            )
            playlist_pair.assert_read_back(written, one.change)
            said["pairs_written"] += 1
        else:
            continue
        said["added"] += written.added
        said["removed"] += written.removed
        said["renumbered"] += written.renumbered
        said["renamed"] += bool(written.name)
    return said


def _rewrite_asked(
    playlist_id: str,
    now: Callable[[Mapping[str, Any]], Mapping[str, Any]],
    cfg: config.Config | None = None,
    *,
    step: str = STEP_ASKED_ROWS,
) -> None:
    """Say anew what each unfinished write on this pair asked for, or kept as ``step``, all else left as it is (R-3026).

    AND WHAT THE PAIR KEEPS BESIDE ITS SNAPSHOT of a write before it (R-3040), which ``cfg`` finds.
    """
    from cratekit.modules.outbound import pairs
    from cratekit.sync import held_plan

    if cfg is not None:
        store = pairs.PairStore(cfg)
        held = store.get(playlist_id)
        if held is not None and held.asked and (beside := dict(now(held.asked))) != held.asked:
            store.ask(playlist_id, beside)
    for record in held_plan.carried()[0]:
        for key, steps in record.done.items():
            asked = steps.get(step) if isinstance(steps, Mapping) else None
            if not isinstance(asked, Mapping) or pair_stopped.account_of(
                key, steps, new=NEW, made=STEP_MADE
            ) != playlist_id:
                continue
            said = dict(now(asked))
            if said == asked:
                continue
            left = held_plan.Steps(record.run_id, record.digest, {key: {**steps, step: said}})
            try:
                held_plan.carry(left, key)
            except OSError as exc:
                raise steps_unwritten(record.run_id, exc) from None


def _forget_asked(playlist_id: str, rows: Sequence[str], cfg: config.Config | None = None) -> None:
    """Forget that an add asked for the tracks of rows this sync takes out of rekordbox itself (R-3026).

    BEFORE THE COMMIT, since a later plan would read the row it finds gone as taken off by
    a person, and take its track off the account. Forgotten and not committed, the track
    is kept, as one nothing is known of is. ONE TAKEN OUT FOR THE ACCOUNT LACKING IT IS TOO
    (R-3067), so where the account holds it after all the next list brings its row back.
    """
    going = set(rows)
    if going:
        _rewrite_asked(
            playlist_id,
            lambda asked: {
                track: said for track, said in asked.items() if pair_stopped.row_of(said) not in going
            },
            cfg,
        )


def _forget_dates(playlist_id: str, tracks: Sequence[str]) -> None:
    """Forget what the account dated each of these as an earlier write stopped, this one about to ask for them (R-3037).

    BEFORE THE REQUEST, which may land and say nothing: its date is later than the one kept,
    and a later plan would read this write's own add as a person's. THE DATE ITSELF IS KEPT
    APART (``FORGOTTEN``), of no track, since an older list may still serve it for a later add (R-3045).
    """
    asked = set(tracks)

    def without(kept: Mapping[str, Any]) -> Mapping[str, Any]:
        gone = [kept[track] for track in sorted(asked.intersection(kept)) if kept[track]]
        left = {track: said for track, said in kept.items() if track not in asked}
        return {**left, FORGOTTEN: [*(kept.get(FORGOTTEN) or ()), *gone]} if gone else left

    if asked:
        _rewrite_asked(playlist_id, without, step=STEP_DATES)


def _date_own_adds(
    cfg: config.Config, playlist_id: str, was: Any, *,
    dated: Mapping[str, str], off: Iterable[str],
) -> dict[str, str]:
    """Hold what is known now of the adds this write asked for in place of its ten minutes (R-3059).

    ``dated`` is when the account said each was added, and ``off`` those known not to have
    been, which get back the date held before, in the pair ``was``, since one there after is a
    person's. Any other keeps the ten minutes, and so does each where this cannot be kept,
    since the add landed and the write goes on. Answers the latest each of ``dated`` can be dated.
    """
    from cratekit.favorites import placeholders
    from cratekit.modules.outbound import pairs

    held = was.account_added if was is not None else {}
    dates = {track: held[track] for track in off if track in held}
    given = set(dates).difference(was.added_own if was is not None else ())
    own = {
        track: (at + OWN_ADD_OVER).isoformat()
        for track, said in dated.items()
        if (at := placeholders.parse_hearted(said)) is not None
    }
    dates.update(own)
    if dates:
        with suppress(CratekitError, OSError):
            pairs.PairStore(cfg).redate(playlist_id, dates, given=given)
    return own


def _say_taken_off(playlist_id: str, tracks: Iterable[str], cfg: config.Config | None = None) -> None:
    """Say of each of these, put there by a write's own add, that it is known to be off again (R-3026).

    One that cannot be kept is left, since the removal landed and the write goes on.
    """
    off, at = set(tracks), timestamp()
    if not off:
        return
    try:
        _rewrite_asked(
            playlist_id,
            lambda asked: {
                track: {**said, pair_stopped.OFF: at}
                if track in off and pair_stopped.row_of(said)
                else said
                for track, said in asked.items()
            },
            cfg,
        )
    except (CratekitError, OSError):
        return


def _latest(said: Iterable[Any]) -> datetime | None:
    """The latest of these dates as the account gave them, or None where none reads."""
    from cratekit.favorites import placeholders

    return max((at for one in said if (at := placeholders.parse_hearted(one)) is not None), default=None)


class Earlier:
    """The tracks earlier adds on one pair may have landed all the same (R-3021, R-3029), read once when first asked."""

    def __init__(self, cfg: config.Config | None = None, playlist_id: str = "") -> None:
        self._cfg = cfg
        self._playlist_id = playlist_id
        self._read: tuple[Any, list[Any]] | None = None

    def _which(self) -> tuple[list[Any], dict[str, Any]]:
        from cratekit.modules.outbound import pairs
        from cratekit.sync import held_plan, pair_read

        if self._read is None:
            held = pairs.PairStore(self._cfg).get(self._playlist_id) if self._cfg is not None else None
            # EVERY SUCH ADD IS CARRIED, and its own run's steps say no more. One that does
            # not read is named by the plan (U225).
            self._read = held, held_plan.carried()[0] if held is not None else []
        held, records = self._read
        return records, {
            "account_id": self._playlist_id,
            "since": lambda at: pair_read.since_snapshot(held, at),
            "new": NEW,
            "made": STEP_MADE,
            "asked": STEP_ASKED,
        }

    def lately(self, after: Callable[[Collection[str]], bool]) -> frozenset[str]:
        """Those in doubt under six hours, ``after`` saying what the reading at hand is from after."""
        from cratekit.sync import pair_held

        records, which = self._which()
        return pair_stopped.asked_lately(records, lately=pair_held.lately, after=after, **which)

    def ever(self) -> frozenset[str]:
        """Those asked for at any time since the pair's snapshot."""
        records, which = self._which()
        return pair_stopped.asked_lately(records, lately=lambda at: True, **which)

    def since(self) -> dict[str, datetime]:
        """When the doubt over each an answered add left out began."""
        records, which = self._which()
        return pair_stopped.doubted_since(records, **which)

    def latest_date(self) -> datetime | None:
        """The latest date the account is known to have given a track there, by the snapshot and each write's record (R-3045).

        A FORGOTTEN ONE TOO, and not one a write moved on in the snapshot (R-3046, R-3059), which is no
        date of the account's. Read now and not kept, before this write says what it asked.
        """
        from cratekit.modules.outbound import pairs
        from cratekit.sync import held_plan

        if self._cfg is None:
            return None
        held = pairs.PairStore(self._cfg).get(self._playlist_id)
        said = [
            at
            for track, at in (held.account_added.items() if held is not None else ())
            if track not in held.added_own
        ]
        for record in held_plan.carried()[0]:
            for key, steps in record.done.items():
                kept = steps.get(STEP_DATES) if isinstance(steps, Mapping) else None
                if isinstance(kept, Mapping) and pair_stopped.account_of(
                    key, steps, new=NEW, made=STEP_MADE
                ) == self._playlist_id:
                    said.extend([*kept.values(), *(kept.get(FORGOTTEN) or ())])
        return _latest(said)


def _in_doubt(
    remote: Any, playlist_id: str, what: Any, steps: PairSteps, earlier: Earlier
) -> tuple[str, ...]:
    """The tracks of ``what.refused`` that may be there all the same, keeping what this add leaves in doubt (R-3029).

    A READING FROM AFTER AN ADD SETTLES WHAT THAT ADD LEFT OUT, and one is known by what it
    shows: another track the same request asked for, unless an earlier add had asked for
    it and may have landed it, or, for an earlier add, any this command's answers named.
    """
    from cratekit.sync import pair_held

    if not what.refused and not what.unconfirmed:
        return ()
    answered = remote.answered(playlist_id)
    ever = earlier.ever() if answered.left else frozenset()
    since = earlier.since() if answered.left else {}
    beside = {
        one: [other for other in others if other in answered.named or other not in ever]
        for one, others in answered.left.items()
    }
    # The right read back that refused these, which the adapter holds: no request.
    shown = frozenset(remote.playlist_tracks(playlist_id)) if what.refused else frozenset()
    # R-3021. REFUSED OR ALREADY THERE, one an add asked for just before.
    maybe = (
        earlier.lately(lambda others: bool(answered.named) or not shown.isdisjoint(others))
        if what.refused
        else frozenset()
    )
    before = tuple(
        one
        for one in what.refused
        if one in maybe
        or (
            one in beside
            and shown.isdisjoint(beside[one])
            # NOR PAST THE SIX HOURS of the first such add, or one refused would be held for good.
            and (one not in since or pair_held.lately(since[one]))
        )
    )
    unknown = {*what.unconfirmed, *before}
    at = timestamp()
    left = {
        one: pair_stopped.left_out(at, since[one].isoformat() if one in since else at, others)
        for one, others in beside.items()
        if one in unknown
    }
    if left:
        steps.mark_asked(left)
    return before


def _said_by_the_stopped(one: PairPlan) -> bool:
    """Whether the stopped order this plan finishes already leaves its additions where they go, last (R-3011)."""
    if not one.finishing_order:
        return False
    return tuple(one.account_order or ())[-len(one.account_adds) :] == tuple(one.account_adds)


def _write_account(
    one: PairPlan,
    remote: Any,
    playlist_id: str,
    done: Done,
    steps: PairSteps,
    *,
    account_listed: Sequence[str] | None,
    rekordbox_after: Sequence[playlist_pair.Row] | None = None,
    earlier: Earlier | None = None,
    cfg: config.Config | None = None,
) -> tuple[str, ...] | None:
    """The account side of one pair's write, and the playlist after it, or None when its order stopped (U220).

    Apart from :func:`apply_pair` so the adapter's readings are kept however it ends (U226).
    ``earlier`` answers the tracks an earlier add may have landed (R-3021, R-3029),
    asked only where this one left a track out. ``cfg`` is where the pair is kept.
    """
    from cratekit.favorites import placeholders
    from cratekit.modules.outbound import adds, pairs

    account_after: tuple[str, ...]
    removed: tuple[str, ...] = ()
    added: tuple[str, ...] = ()
    # U1201. WHAT AN EARLIER COMMAND OF THIS RUN LEFT THERE. A listing holding
    # exactly that shows its removals and additions landed, so they are not asked
    # again: a removal needs a count the provider may still be serving low.
    ordering = (
        (steps.get(STEP_ORDERING) or steps.carried(STEP_ORDERING)) if one.account_order else None
    )
    left = pair_stopped.left_by(ordering)
    held = (
        frozenset(left)
        if left is not None and account_listed is not None and set(account_listed) == set(left)
        else None
    )

    def own_dates() -> dict[str, str]:
        """When the account dated each of this write's own adds, read back since with no request made for it (R-3045).

        ONE NO LATER THAN EVERY DATE KNOWN THERE BEFORE THE ADD is an older list's, served
        again, and the add's own would then read as a person's. Neither is this machine's clock.
        WHAT THIS RUN KEPT OF THEM STANDS, read nearer the add, since one it asks for again is forgotten.
        """
        said = remote.added_dates(playlist_id) if added else {}
        kept = steps.carried(STEP_DATES)
        before = kept if isinstance(kept, Mapping) else {}
        return {
            track: said[track]
            for track in added
            if (at := placeholders.parse_hearted(said.get(track))) is not None
            and (dated_before is None or at > dated_before)
        } | {track: before[track] for track in added if isinstance(before.get(track), str)}

    def begin_order(left: Sequence[str] | None, *, add_failed: bool = False) -> None:
        """Record what this order is doing, in the run's steps and past the run."""
        start = pair_merge.appended(one.account_before or one.account_now, removed, added)
        # R-3037. What the account dated each track this plan read there, so one put back
        # since is told by a later date from the same clock.
        steps.mark(
            STEP_DATES,
            {**own_dates(), **{track: one.account_dates.get(track, "") for track in one.account_now}},
        )
        steps.mark(
            STEP_ORDERING,
            pair_stopped.ordering_step(
                at=timestamp(),
                start=start,
                target=one.account_order,
                leader=one.merged.leader,
                rekordbox=(
                    [(row.content_id, row.row_id) for row in rekordbox_after]
                    if rekordbox_after is not None
                    else one.rekordbox_before
                ),
                written=rekordbox_after is not None,
                links=one.links,
                left=left,
                add_failed=add_failed,
                finishes=one.finishing if one.over_sent_moves else "",
                # R-3020. WHERE THE STOPPED WRITE THIS ONE FINISHES COMMITTED REKORDBOX
                # AND THIS ONE DID NOT, this order is read beside that write, which stays the
                # one read for its moves and for what each side held.
                # ONLY WITH NOTHING OF THIS WRITE KNOWN TO HAVE LANDED, or a removal it
                # made would read as one still owed.
                beside=(
                    add_failed
                    and one.finishing_order
                    and one.finishing_folded
                    and rekordbox_after is None
                ),
                # R-3052. WHERE EACH ROW NOT READ GOES is judged by this plan alone.
                row_order=one.row_order if rekordbox_after is None else None,
            ),
        )
        steps.carry()

    def rows_of(tracks: Sequence[str], *, landed: bool = False) -> dict[str, dict[str, str]]:
        """Which rekordbox row each of these asked for was, as of now, and the one membership it was where it landed."""
        at = timestamp()

        def member(row: str) -> str:
            # R-3067. ONE HELD TWICE SAYS NO MEMBERSHIP, so it reads as before.
            held = [row_id for content_id, row_id in one.rekordbox_before if landed and content_id == row]
            return held[0] if len(held) == 1 else ""

        rows = {track: one.content_of.get(pair_model.remote_key(track), "") for track in tracks}
        return {
            track: pair_stopped.asked_row(row, at, landed=landed, member=member(row))
            for track, row in rows.items()
            if row
        }

    def keep_rows(tracks: Sequence[str]) -> None:
        """Keep which row each of these was, asked for and not known to have landed (R-3026)."""
        kept = rows_of(tracks)
        if kept:
            steps.mark_asked(kept, step=STEP_ASKED_ROWS)

    def keep_landed(tracks: Sequence[str]) -> None:
        """Keep which row each of these was, asked for and answered as there (R-3057).

        BESIDE THE SNAPSHOT, WHICH REPLACES IT: where this write records none, a side
        skipped or an order stopped, one new since would read as a person's addition once its
        row is gone. This run's own steps are let go as it ends. One that cannot be kept
        is left, and reads so.
        """
        kept = rows_of(tracks, landed=True)
        if cfg is None or not kept:
            return
        store = pairs.PairStore(cfg)
        try:
            held_pair = store.get(playlist_id)
            if held_pair is not None:
                store.ask(playlist_id, {**held_pair.asked, **kept})
        except (CratekitError, OSError):
            return

    earlier = earlier or Earlier()
    adding = bool(one.account_adds) and not (held is not None and held.issuperset(one.account_adds))
    if adding:
        _forget_dates(playlist_id, one.account_adds)
    dated_before = _latest(
        [*one.account_dates.values(), earlier.latest_date()] if one.account_adds else ()
    )
    asked = False
    stopped: Exception | None = None
    if held is not None and held.isdisjoint(one.account_removes):
        removed = one.account_removes
        done.account_removed = len(removed)
    elif one.account_removes:
        asked = True
        try:
            removed = tuple(remote.remove_tracks(playlist_id, one.account_removes))
        except Exception:
            removed = remote.taken_off(playlist_id)
            _say_taken_off(playlist_id, set(removed).intersection(one.own_adds_off), cfg)
            if removed:
                # R-2996. AN EARLIER REQUEST LANDED. Not one of the rest is said to be
                # there, or a list from between two requests would read as the playlist
                # as this write left it. WHERE NOTHING ELSE WAS THERE the rest are said:
                # an old list then has no right track this sync knows of to lose, and one
                # left alone would read as a list from before this write.
                done.pending = True
                before = one.account_before or one.account_now
                done.left = pair_merge.appended(
                    before, one.account_removes, ()
                ) or pair_merge.appended(before, removed, ())
            raise
        _say_taken_off(playlist_id, set(removed).intersection(one.own_adds_off), cfg)
        done.account_removed = len(removed)
    if not adding:
        added = one.account_adds
        done.account_added = len(set(added))
    else:
        asked = True
        came: list[adds.Added] = []
        was: Any = None
        asked_at = pair_model._now()
        try:
            if cfg is not None:
                was = pairs.PairStore(cfg).get(playlist_id)
                # R-3046. THE SNAPSHOT'S DATE OF EACH MOVES ON, before the request, which may land
                # and say nothing: until a snapshot is recorded, against its older date this
                # write's own add would read as a person's. The dates alone.
                until = (asked_at + OWN_ADD_WITHIN).isoformat()
                pairs.PairStore(cfg).redate(playlist_id, dict.fromkeys(one.account_adds, until))
            adds.add(remote, playlist_id, one.account_adds, came.append)
        except Exception as exc:
            unanswered = remote.unanswered(playlist_id)
            if unanswered:
                # R-3021. THESE MAY HAVE LANDED, which no later answer tells: a provider
                # holding a track names nothing, and a list from before the add, as long
                # as its count, then reads it as refused. NOT ONE NEVER SENT, which the
                # next right reading refuses as before.
                steps.mark_asked(dict.fromkeys(unanswered, timestamp()))
                keep_rows(unanswered)
            elif not came and cfg is not None:
                # R-3059. NOT ONE OF THEM WAS PUT THERE, the first request refused or never sent.
                _date_own_adds(cfg, playlist_id, was, dated={}, off=one.account_adds)
            if not came and not removed:
                if one.account_order and not ordering and not _said_by_the_stopped(one):
                    # R-3011. THE ORDER OWED IS KEPT, AND NOTHING ELSE: the request may have
                    # landed all the same, and a new plan would read its track as placed last
                    # by a person. The list is said to be as it was before the write.
                    begin_order(None, add_failed=True)
                raise
            # R-2982, R-2996. THE READ BACK FAILED, or a request after one that landed,
            # raised below once what is known is kept.
            stopped = exc
        # With no answer at all, not one of these is known.
        what = came[0] if came else adds.Added(unconfirmed=tuple(one.account_adds))
        added, done.unconfirmed = what.landed, what.unconfirmed
        keep_landed(added)
        before: tuple[str, ...] = ()
        if came:
            before = _in_doubt(remote, playlist_id, what, steps, earlier)
            done.unconfirmed, done.asked_before = (*done.unconfirmed, *before), len(before)
        if came and cfg is not None:
            own = _date_own_adds(
                cfg, playlist_id, was,
                dated=remote.answered(playlist_id).dated,
                off=set(what.refused).difference(before),
            )
            done.own_dated = {
                track: {pairs.OWN_AT: at, pairs.OWN_ASKED: asked_at.isoformat()} for track, at in own.items()
            }
        done.account_added = len(set(added))
        keep_rows(done.unconfirmed)

    if one.account_order:
        moving = steps.get(STEP_MOVING)
        if not isinstance(moving, Mapping):
            # The run's steps unreadable or gone, the carried record still says the moves went.
            moving = steps.carried(STEP_MOVING)
        if isinstance(moving, Mapping):
            if stopped is not None:
                # Those moves' own record says what this playlist holds.
                raise stopped
            # U231. AN EARLIER COMMAND BEGAN SENDING THESE MOVES, how many landed
            # unknown, and sent again a move lands on whatever stands at its position.
            # So none is sent; the order is read after the other pairs.
            end = moving.get(pair_stopped.TARGET)
            began = placeholders.parse_hearted(moving.get(pair_stopped.AT))
            done.settle = Settle(
                one=one,
                steps=steps,
                end=tuple(str(x) for x in end) if isinstance(end, list) else (),
                moved_at=began or pair_model._now(),
                rekordbox_after=None,
                unsure=_unsure(cfg, one, moving, steps),
            )
            return None
    if done.unconfirmed:
        # R-2941. WHETHER THESE LANDED IS NOT KNOWN, so no list is recorded as the
        # account's side: a base without a track that landed would read it, taken off
        # there at any time after, as one to put back. The next sync that reads it
        # there ends that. NOR IS AN ORDER SENT, since
        # a reading that lags the add agrees with what is remembered, and an order
        # planned from it is recorded without the track. It is recorded as begun with
        # no move sent, so the next plan finishes the person's order (U225).
        done.pending = True
        done.name = one.name
        done.left = pair_merge.appended(one.account_before or one.account_now, removed, added)
        done.order_held = bool(one.account_order)
        if one.account_order and steps.steps is not None:
            begin_order(None)
        if stopped is not None:
            raise stopped
        return None
    if one.account_order:
        if steps.steps is None:
            # U231, ROUND ONE'S REVIEW. MOVES SENT WITH NO READ BACK MUST BE
            # RECORDED, or a later sync sends them again by position from a
            # reading that lags them. A write that keeps no record sends no
            # order; this pair alone stops.
            done.order_refused = refuse(
                STEPS_UNWRITTEN,
                f"the account order of {one.name or playlist_id} was not sent: this "
                f"run's plan could not be held, so it keeps no record of its steps, and "
                f"moves sent with no read back between them that no record names "
                f"would be sent again by the next sync",
                steps=(
                    "make Cratekit's state directory writable, then run crate sync "
                    "pair again and answer both gates over the plan it shows",
                ),
                origin=_ORIGIN,
                detail={"account_id": playlist_id},
            ).cause
            done.name = one.name
            return None
        # R-1420. WHETHER AN EARLIER COMMAND BEGAN THIS ORDER, read before this
        # one marks it: one begun with no move sent stopped before any, so its
        # continue agrees first. The carried record counts when the steps are gone.
        # R-3011. Not one whose add alone failed, since this command asked it again.
        continued = pair_stopped.begun(ordering)
        # U1201. WHAT THIS COMMAND ITSELF WROTE, else what an earlier one of the run
        # recorded: an adapter a long lived process keeps may know another run's.
        if asked:
            written = remote.writes_left(playlist_id)
            left = written if written is not None else left
        # BEFORE THE FIRST MOVE (U210), and what the order is doing (U225), so a
        # later plan that finds it stopped reads its moves as this write's. THE
        # START IS WHAT THE ADAPTER ANSWERED, not what was asked: a track the
        # provider would not add would otherwise read as taken off the account
        # and be taken out of rekordbox.
        # R-1372. AND KEPT PAST THE RUN: the run's steps are pruned, but a part
        # ordered pair stays so, and a later plan reads this whatever its age until
        # the pair's snapshot passes it.
        begin_order(left)
        # U220. AN ORDER THIS RUN SAW REFUSED moves nothing until the adapter's
        # reading agrees with the check's listing. R-1420: nor one an earlier
        # command began and stopped before any move, whatever stopped it; a
        # reorder after the check is refused by that agreement.
        # R-1394. NOR ONE THAT FINISHES A STOPPED ORDER: the adapter's reading
        # may still lag the sent moves, which its check of what the playlist
        # holds cannot see. Where this write also adds or removes, the listing
        # is no longer the playlist, and the adapter's check stands.
        expect = (
            tuple(account_listed)
            if account_listed is not None
            and (
                steps.has(STEP_ORDER_REFUSED)
                or (continued and not one.finishing_order)
                or (one.over_sent_moves and not (one.account_removes or one.account_adds))
            )
            else None
        )
        # R-1411. AND HELD TO THE ORDER THE PLAN AGREED ON, THE PLAN'S READING,
        # not the check's listing: a reading in the order from before the stopped
        # moves passes the check of what it holds, and moves sent from it scramble
        # the playlist. Passed only when set, so a stand in adapter is asked as
        # before; R-1418, only when the plan read the account, as an empty
        # reading agrees on no order.
        agreed = (
            {"agreed": tuple(one.account_before)}
            if one.over_sent_moves and one.account_before
            else {}
        )
        # U1201. What this run's own writes left, passed only when known.
        proof = {"left": left} if left is not None else {}

        moves_sent: list[tuple[str, ...]] = []

        def begun(
            start: tuple[str, ...], end: tuple[str, ...]
        ) -> Callable[[int, int], None]:
            # U231. RECORDED AND CARRIED BEFORE THE FIRST MOVE, so the moves are
            # never sent again from a reading that may lag them.
            at = timestamp()
            # R-3045. The reading these moves are planned from is the first since the add
            # that a write whose adds were all answered makes.
            steps.mark(STEP_DATES, {**own_dates(), **(steps.get(STEP_DATES) or {})})
            # THE ORDER THESE LEAVE, which has no track the account refused or never took.
            gone = [way for _until, way in one.ways_gone]
            stood = {
                "stood": pair_stopped.stood_before(gone, end),
                "stood_short": pair_stopped.stood_short(gone, end),
            }
            steps.mark(STEP_MOVING, pair_stopped.moving_step(at=at, start=start, end=end, **stood))
            steps.carry()
            moves_sent.append(end)

            def sending(sent: int, landed: int) -> None:
                # R-1394. AND HOW FAR THEY CAN HAVE GOT, before each move, so a
                # later plan never finishes from a reading before them; one that
                # cannot be recorded sends no further move.
                steps.mark(
                    STEP_MOVING,
                    pair_stopped.moving_step(
                        at=at, start=start, end=end, sent=sent, landed=landed, sent_at=timestamp(), **stood
                    ),
                )
                steps.carry()

            return sending

        try:
            sent = tuple(
                remote.order_tracks(
                    playlist_id, one.account_order, expect=expect, begun=begun, **agreed, **proof
                )
            )
        except jobs.Parked:
            raise
        except CratekitError as exc:
            if exc.cause.reason not in ORDER_REFUSALS:
                raise
            # U220. THIS PAIR ALONE STOPS, its snapshot unmoved for a continue to
            # put in order, and the write goes on to every other pair.
            steps.mark(STEP_ORDER_REFUSED, exc.cause.message)
            done.order_refused = exc.cause
            done.name = one.name
            return None
        if not moves_sent:
            # NOTHING MOVED: the adapter's judged reading is the playlist as it stands.
            return sent
        steps.mark(STEP_MOVED, timestamp())
        steps.carry()
        done.account_ordered = True
        done.settle = Settle(
            one=one, steps=steps, end=sent, moved_at=pair_model._now(), rekordbox_after=None
        )
        return None
    elif account_listed is not None and not (one.account_removes or one.account_adds):
        account_after = tuple(account_listed)
    elif (
        account_listed is not None
        # With rekordbox skipped no snapshot is taken, and what was read last is what is kept.
        and rekordbox_after is not None
        and not one.account_adds
        and set(one.account_removes) <= set(one.own_adds_off)
    ):
        # R-3040. NOTHING BUT A STOPPED WRITE'S OWN ADDS CAME OFF, so the account's side is what
        # the plan read without them. The list read now may hold a person's later change, which
        # recorded here and in no plan would be undone by the next.
        account_after = pair_merge.appended(account_listed, removed, ())
    else:
        account_after = tuple(remote.playlist_tracks(playlist_id))
    return account_after



def _unsure(
    cfg: config.Config | None, one: PairPlan, moving: Mapping[str, Any], steps: PairSteps
) -> bool:
    """:attr:`Settle.unsure` of the moves ``moving`` records, never once a sync since finished them (R-3085)."""
    from cratekit.favorites import placeholders
    from cratekit.modules.outbound import pairs
    from cratekit.sync import pair_held

    if not moving.get(pair_stopped.STOOD) or steps.get(STEP_MOVED) or steps.carried(STEP_MOVED):
        return False
    held = pairs.PairStore(cfg).get(one.target.account_id) if cfg is not None else None
    if held is not None and _was_finished(held, steps.steps.run_id):
        return False
    last = moving.get(pair_stopped.SENT_AT) or moving.get(pair_stopped.AT)
    return pair_held.lately(placeholders.parse_hearted(last))



def _settle(cfg: config.Config, done: Sequence[Done]) -> None:
    """Read each order sent this command once, after its window, and finish or leave it pending (U231).

    RUN ONCE EVERY PAIR IS WRITTEN, so each window is spent on the other
    pairs' writes and only what is left is slept, earliest first. A reading
    as the moves leave it records the snapshot. Anything else leaves the
    pair pending, its snapshot unmoved, its reading kept for the next plan,
    and its carried record (R-1372) keeps the moves it sent.
    """
    from cratekit.modules.outbound import account as outbound_account
    from cratekit.modules.outbound import pairs

    settling = sorted((one for one in done if one.settle is not None), key=lambda d: d.settle.moved_at)
    if not settling:
        return
    remote = outbound_account.resolve(cfg)
    for one in settling:
        settle = one.settle
        assert settle is not None
        left = SETTLE_SECONDS - (pair_model._now() - settle.moved_at).total_seconds()
        first = len(remote.read_backs())
        reading: tuple[str, ...] | None
        try:
            reading = remote.settled_order(settle.one.target.account_id, wait=max(0.0, left))
        except jobs.Parked:
            raise
        except CratekitError as exc:
            if exc.cause.reason not in ORDER_REFUSALS:
                raise
            reading = None
        finally:
            one.read_backs.extend(remote.read_backs()[first:])
        one.settle = None
        if (
            reading is not None
            and tuple(reading) == tuple(settle.end)
            and not settle.unsure
            # R-2941. A continue's add not known whole, beside moves an earlier command sent.
            and set(one.unconfirmed) <= set(reading)
        ):
            one.snapshot = _record(
                cfg,
                settle.one,
                rekordbox_after=settle.rekordbox_after,
                account_after=reading,
                own_dated=one.own_dated,
            )
            if not one.snapshot:
                # R-2941. A side skipped at its gate, as :func:`apply_pair` keeps it.
                pairs.PairStore(cfg).leave(settle.one.target.account_id, reading, at=timestamp())
                _keep_order(
                    cfg,
                    settle.one,
                    rekordbox_after=settle.rekordbox_after,
                    account_after=reading,
                    skipped=settle.rekordbox_after is None,
                )
            settle.steps.mark(STEP_DONE, one.account_id or settle.one.target.key)
            settle.steps.let_go()
            continue
        one.pending = True
        one.name = settle.one.name
        if reading is not None:
            pairs.PairStore(cfg).see(settle.one.target.account_id, reading, at=timestamp())
