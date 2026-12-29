"""A pair whose last account write stopped part way through its order, read back (U225).

A pair's snapshot does not move until the whole pair is written
(``sync/pair_write.py``), so without this the next sync would read a stopped
write's own moves as the person's reorder and put that scramble into
rekordbox. The write records what its order was doing (:func:`ordering_step`)
in its run's steps (U210), and the next plan reads them (:func:`stopped_writes`).

**ITS MOVES ARE NOT THE PERSON'S, AND ONLY ITS MOVES.** :func:`front_moves` is
the adapter's U220 rule, copied since its module needs the provider library
the slim profile lacks, and held to it by a test. The account stands where
the write left it when its order is one that rule passes through
(:func:`passed`, :func:`reached`), a track added or taken off since left out.

**OFF THE PATH IS NOT A REORDER ON THAT ALONE (U234).** A lagging or partial
provider leaves orders off the path as often as a person does, so such an
order is the stopped write's too, unless settled readings kept after the stop
show the account moved from one order to another (:func:`reordered`). One
reading shows nothing, nor two that differ, since the provider serves older
orders for minutes (``sync/pair_plan``).

**AND ITS ADDITIONS AND REMOVALS, WHEN IT WROTE BOTH SIDES.** The order begins
only once those returned, or once an add failed with the order still owed, its
start then holding what is known to be there (R-3011), so where it also committed
rekordbox the plan merges against what it left. Where it skipped rekordbox its own record moves
neither base, unless an earlier stop wrote it (R-3025, below), since a base moved for one side
alone reads the other side's removals as never made (``docs/solutions``, the two sided snapshot).

**SENT BLIND, A WRITE IS PENDING UNTIL IT CAN BE READ (U231).** Moves go with
no read back between them, recorded first (:func:`moving_step`). The next
plan finishes the write when the account shows the moves' end (:func:`shows`),
and otherwise waits for two readings that agree (``sync/pair_plan``). Once
every move was accepted, a reading short of the end is only a lag.

**AND HOW FAR THE MOVES CAN HAVE GOT (R-1394).** Before each move the write
records ``sent``, moves that may have reached the provider, and ``landed``,
moves it accepted; written first, both are bounds. Unless a person moved it,
the account stands at one of the orders ``landed`` to ``sent`` moves leave
(:func:`positions`), and a reading before them is a lag however long it
agrees: moved again from it, the moves land on the wrong tracks.

**NOR IS THEIR END A LANDING WHERE THE ACCOUNT STOOD IN IT BEFORE THEM (R-3085).** A lag
serves that order as well, so it waits for a second reading as any other does
(:func:`stood_before`, :func:`may_be_from_before`), unless every move was accepted. NOR
WHERE IT STOOD IN THE REST OF IT WITHOUT A TRACK PUT THERE SINCE (R-3143,
:func:`stood_short`): a list lacking that track may be from then.

**TWO STOPS IN A ROW ARE READ TOGETHER (R-3020).** An earlier stop stands over a
later one where only it says how far its moves got, or where only it says what it put
in rekordbox and nothing of the later one is known to have landed. The
later one's order is then the one owed, with its own rows placed, so it is read beside
the earlier write (:class:`Owed`) and for its order alone: the moves, the reading they
are judged from, the bases and the links are read without it.

**AND ONE THAT SKIPPED REKORDBOX NEVER HIDES WHAT AN EARLIER ONE PUT THERE (R-3025).**
Where the later one stands, for its moves and what it left on the account, the bases are
still those of the latest stop that wrote rekordbox, moved on by each stop since
(:func:`left_on_both`) only for a track both sides held, or neither, as it began. They say
what each side held and no order: who changed the order since is judged against the last
stop's own record, or a later sync's (R-3038, ``sync/pair_plan``), which one that sent moves
gives way to only once that sync finished them and read them back (R-3041).

**A TRACK PUT BACK ON THE ACCOUNT SINCE IS TOLD BY ITS DATE (R-3037).** Each write keeps the
dates it read there (:func:`with_dates`), and a later one is a person's, both being the account's
own. ITS OWN ADDS' TOO, where it read the list back after them (R-3045). One it never read
back has none, and a later write forgets the date of each track it asks for, so over one
stop no date of those says anything.

**A TRACK A WRITE ASKED FOR AND NEVER KNEW TO HAVE LANDED IS ITS OWN (R-3026).** The
account may hold it, where it would read as a person's addition, so the write keeps
which row it was and when (:func:`asked_row`), an order owed or not, and the next plan
reads every such record (:func:`asked_rows`), the latest alone never standing for the rest.
One answered as landed is kept the same way beside the snapshot (:func:`asked_beside`, R-3057),
since a sync that skips a side records none to hold it. With it goes which membership of the
rekordbox playlist it was (R-3067), so the same one still there, its track gone from the
account, is told from a row a person put there anew.

**AND WHERE IT STANDS SAYS A PERSON MOVED IT (R-3076).** The account puts an added track last, so
where the write sent no move, one it asked for standing before a track it read there was put
there since (:func:`adds_moved`), though whether it landed was never known. The account's dates
must show it, since an old list may hold the track from another time.

Pure: it reads and writes nothing. Layer: modules.
"""

from __future__ import annotations

from collections.abc import Callable, Collection, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from typing import Any

from cratekit.cli.output import count_of
from cratekit.sync import pair_merge

#: R-3076. How long before its order was recorded a stop may have asked for a track, by the
#: account's clock: the request, its retries and the two clocks' difference.
ADDED_WITHIN = timedelta(minutes=10)

#: The fields an ordering step records, by name.
AT = "at"
START = "from"
TARGET = "to"
LEADER = "leader"
REKORDBOX = "rekordbox"
WRITTEN = "rekordbox_written"
LINKS = "links"
#: R-1394. The moves that may have reached the provider, and the moves it accepted.
SENT = "sent"
LANDED = "landed"
#: R-3085. Where the account is known to have stood before in the order they leave, the tracks it then held.
STOOD = "stood"
#: R-3143. And in the rest of that order without a track of it, the tracks it then held, one list for each such rest.
STOOD_SHORT = "stood_short"
#: R-3084. When the last of the moves that may have reached it was about to be sent, where
#: :data:`AT` says when the first was: a long order's moves can be sent over hours.
SENT_AT = "sent_at"
#: U234. That the write records its moving step before its first move, so an
#: ordering step with none beside it sent no move. Its absence says nothing.
MOVES_RECORDED = "moves_recorded"
#: U1201. The tracks the write's own additions and removals left on the account.
LEFT = "left"
#: R-3011. That the write's only add request failed before this order, so a continue
#: asks it again and the listing its check read is not the playlist it orders.
ADD_FAILED = "add_failed"
#: R-3020. The run whose stopped order this one finishes, and that this one, having
#: skipped the rekordbox that run wrote, is only ever read beside it.
FINISHES = "finishes"
BESIDE = "beside"
#: R-3052. The order a write that skipped rekordbox was taking its rows to, as account tracks.
ROW_ORDER = "row_order"
#: R-3026. The rekordbox row a track asked for was, beside :data:`AT`.
ROW = "row"
#: R-3026. When a later write is known to have taken that track off the account again.
OFF = "off"
#: R-3057. When the account answered that it holds that track, so no list is waited for.
LANDED = "landed"
#: R-3067. The one membership of the rekordbox playlist that row was when it was answered.
MEMBER = "member"
#: R-3029. What a track an answered add left out was asked for with, a reading showing one of
#: which is from after that add, and when its doubt began, which may be an earlier add's.
WITH = "with"
SINCE = "since"


@dataclass(frozen=True, slots=True)
class Asked:
    """One track a write asked the account for that no snapshot holds (R-3026, R-3057).

    ``row`` is the rekordbox row it was, which its playlist held, and ``at`` when the
    write learned no more. ``off`` is when a later write is known to have taken it off.
    ``landed`` is one the account answered as there by ``at``; any other may have landed.
    ``member`` is the one membership that row was then, empty where it was not kept or not one.
    """

    track: str
    row: str
    at: datetime
    off: datetime | None = None
    landed: bool = False
    member: str = ""


@dataclass(frozen=True, slots=True)
class Owed:
    """The order a later stop owed while it finished an earlier one that stands (R-3020).

    ``start``, ``target``, ``leader``, ``rekordbox`` and ``written`` are the later write's, as
    a :class:`StoppedWrite` holds them.
    """

    run_id: str
    start: tuple[str, ...]
    target: tuple[str, ...]
    leader: str
    rekordbox: tuple[tuple[str, str], ...]
    row_order: tuple[str, ...] | None = None
    written: bool = False


@dataclass(frozen=True, slots=True)
class StoppedWrite:
    """One run's account write on one pair, begun and never finished, read back from its steps.

    ``start`` is the account before its first move and ``target`` the order
    asked. ``rekordbox`` is rekordbox's memberships when the order began, and
    ``written`` whether this write committed them. ``links`` is the matches
    its snapshot never recorded, so a row taken out since still reads as the
    account track it was.
    """

    run_id: str
    account_id: str
    at: datetime
    start: tuple[str, ...]
    target: tuple[str, ...]
    leader: str
    rekordbox: tuple[tuple[str, str], ...]
    written: bool
    links: Mapping[str, str]
    #: U231. When it began sending moves, or None, and the order they leave;
    #: ``start`` is then their reading. ``moved``: every move was accepted.
    moving_at: datetime | None = None
    end: tuple[str, ...] = ()
    moved: bool = False
    #: R-1394. Moves the provider accepted and moves that may have reached it;
    #: counts missing or unfit read as none landed and every one maybe sent.
    landed: int = 0
    sent: int = 0
    #: R-3085. :data:`STOOD`, empty where the account is not known to have stood there, as in a
    #: record from before it was kept.
    stood: tuple[str, ...] = ()
    #: R-3143. :data:`STOOD_SHORT`, empty where it is not known to have stood so, or the record does not say.
    stood_short: tuple[tuple[str, ...], ...] = ()
    #: U234. :data:`MOVES_RECORDED`, true only when the moving step was looked
    #: for and is absent or readable.
    moves_recorded: bool = False
    #: R-3020. The run it was finishing, whether it is read only beside that run's
    #: write, and the order a later stop owed while finishing this one.
    finishes: str = ""
    beside: bool = False
    owed: Owed | None = None
    #: R-3025. The latest stopped write no later than this one that wrote rekordbox,
    #: then each stop since not read beside another, in turn; empty where none wrote it.
    bases: tuple[StoppedWrite, ...] = ()
    #: R-3041. Every stopped write since the snapshot, this one among them, whichever is
    #: read: the account stood where each began and on the way its moves went.
    stops: tuple[StoppedWrite, ...] = ()
    #: R-3037. What the account dated each track this write read there (:func:`with_dates`).
    dates: Mapping[str, str] = field(default_factory=dict)
    #: R-3052. The order it owed rekordbox's rows, by the account track that places each, the
    #: account's order leading; without one it could not read whose row keeps rekordbox's
    #: place. None where it wrote rekordbox, rekordbox led, or it says not.
    row_order: tuple[str, ...] | None = None
    #: R-3084. :data:`SENT_AT`, None where it sent none or its record does not say.
    sent_at: datetime | None = None

    def ordered(self, now: Sequence[str]) -> StoppedWrite | Owed:
        """What says the order owed over the account's order ``now``: a later stop's, or this write's own (R-3020).

        A LATER STOP'S ONLY WHILE EACH TRACK NEW SINCE THIS WRITE STANDS WHERE THAT STOP
        LEFT IT, its own additions last: a move of one is a person's, and this write's
        moves, which never named it, cannot show it.
        """
        if self.owed is None:
            return self
        left = dict.fromkeys((*self.owed.start, *self.owed.target))
        shown = [one for one in dict.fromkeys(now) if one in left]
        held = set(shown)
        stood = [one for one in left if one in held]
        earlier = set(self.start)
        for one in held - earlier:
            if set(shown[: shown.index(one)]) != set(stood[: stood.index(one)]):
                return self
        return self.owed

    @property
    def sent_nothing(self) -> bool:
        """Whether this write is known to have sent no move: it records its moves, and recorded none (U234)."""
        return self.moves_recorded and self.moving_at is None

    @property
    def ways(self) -> tuple[tuple[str, ...], ...]:
        """Each order this write's own moves can have left the account in, its start where it sent none (R-3049)."""
        return passed(self.start, self.target)[self.landed : self.sent + 1]

    @property
    def pending(self) -> bool:
        """Whether its moves were sent with no read back, so it is read as pending (U231)."""
        return self.moving_at is not None


def last_sent(stops: Iterable[StoppedWrite]) -> str | None:
    """When the last move of any of ``stops`` was sent, empty where none sent one, None where one does not say (R-3084)."""
    sent = [one.sent_at for one in stops if not one.sent_nothing]
    if None in sent:
        return None
    return max(sent).isoformat() if sent else ""


def moving_step(
    *,
    at: str,
    start: Sequence[str],
    end: Sequence[str],
    sent: int = 0,
    landed: int = 0,
    sent_at: str = "",
    stood: Sequence[str] = (),
    stood_short: Sequence[Sequence[str]] = (),
) -> dict[str, Any]:
    """What a write records just before its first move is sent (U231), and before each after (R-1394).

    ``sent`` counts the move about to be sent, at ``sent_at``; ``landed`` the moves accepted.
    ``stood`` and ``stood_short`` are :class:`StoppedWrite`'s (R-3085, R-3143).
    """
    return {
        **({STOOD: [str(one) for one in stood]} if stood else {}),
        **({STOOD_SHORT: [[str(one) for one in held] for held in stood_short]} if stood_short else {}),
        AT: str(at),
        SENT_AT: str(sent_at or at),
        START: [str(one) for one in start],
        TARGET: [str(one) for one in end],
        SENT: int(sent),
        LANDED: int(landed),
    }


def _moving(
    value: Any,
) -> tuple[datetime, tuple[str, ...], tuple[str, ...], int | None, int | None] | None:
    """A moving step read back: when, the reading moved from, the order left and its counts, or None.

    A count that is not a whole number at least zero is read as None, not known.
    """
    from cratekit.favorites import placeholders
    if not isinstance(value, Mapping):
        return None
    at = placeholders.parse_hearted(value.get(AT))
    start = _ids(value.get(START))
    end = _ids(value.get(TARGET))
    if at is None or start is None or end is None:
        return None
    return at, start, end, count_of(value.get(SENT)), count_of(value.get(LANDED))


def _counts(
    start: Sequence[str], target: Sequence[str], sent: int | None, landed: int | None, moved: bool
) -> tuple[int, int]:
    """``(landed, sent)`` for a pending write's moves from ``start`` toward ``target`` (R-1394).

    All landed once all were accepted; counts missing or unfit read as none
    landed and every one maybe sent.
    """
    total = len(front_moves(start, target))
    if moved:
        return total, total
    if sent is None or landed is None or not landed <= sent <= total:
        return 0, total
    return landed, sent


def ordering_step(
    *,
    at: str,
    start: Sequence[str],
    target: Sequence[str],
    leader: str,
    rekordbox: Iterable[tuple[str, str]],
    written: bool,
    links: Mapping[str, str],
    left: Sequence[str] | None = None,
    add_failed: bool = False,
    finishes: str = "",
    beside: bool = False,
    row_order: Sequence[str] | None = None,
) -> dict[str, Any]:
    """What a write records as it begins an account order, for a later plan to read.

    ``left`` (U1201) and ``add_failed`` (R-3011) are for a continue of the same run
    alone (:func:`left_by`, :func:`begun`). ``finishes`` and ``beside`` (R-3020) say
    which stopped write it was finishing, and that it never stands in that one's place.
    ``row_order`` is :class:`StoppedWrite`'s (R-3052).
    """
    return {
        **({ROW_ORDER: [str(one) for one in row_order]} if row_order is not None else {}),
        **({FINISHES: str(finishes)} if finishes else {}),
        **({BESIDE: True} if beside else {}),
        **({ADD_FAILED: True} if add_failed else {}),
        **({LEFT: [str(one) for one in left]} if left is not None else {}),
        MOVES_RECORDED: True,
        AT: str(at),
        START: [str(one) for one in start],
        TARGET: [str(one) for one in target],
        LEADER: str(leader),
        REKORDBOX: [[str(content_id), str(row_id)] for content_id, row_id in rekordbox],
        WRITTEN: bool(written),
        LINKS: {str(remote): str(row) for remote, row in sorted(links.items())},
    }


def _ids(value: Any) -> tuple[str, ...] | None:
    if not isinstance(value, list) or not all(isinstance(one, str) and one for one in value):
        return None
    return tuple(value)


def _short_lists(value: Any) -> tuple[tuple[str, ...], ...]:
    """:data:`STOOD_SHORT` read back, a list that does not read left out."""
    return tuple(held for one in value if (held := _ids(one))) if isinstance(value, list) else ()


def left_by(step: Any) -> tuple[str, ...] | None:
    """What an ordering step says its run's own writes left on the account, or None (U1201)."""
    return _ids(step.get(LEFT)) if isinstance(step, Mapping) else None


def begun(step: Any) -> bool:
    """Whether an ordering step says an earlier command of its run came to the order itself (R-1420, R-3011)."""
    return step is not None and not (isinstance(step, Mapping) and step.get(ADD_FAILED) is True)


def began_from(step: Any) -> tuple[datetime | None, tuple[str, ...]] | None:
    """When an ordering step began and the playlist its writes had left there by then, or None (R-2995)."""
    from cratekit.favorites import placeholders

    start = _ids(step.get(START)) if isinstance(step, Mapping) else None
    return None if start is None else (placeholders.parse_hearted(step.get(AT)), start)


def left_out(at: str, since: str, beside: Iterable[str]) -> dict[str, Any]:
    """What is kept of a track an answered add left out: when, since when, and its request's others (R-3029)."""
    return {AT: str(at), SINCE: str(since), WITH: sorted(beside)}


def _asked(
    records: Iterable[Any], *, account_id: str, since: Callable[[datetime], bool], new: str, made: str, asked: str
) -> Iterator[tuple[str, datetime, Any]]:
    """Each track kept as asked for on this account playlist after its snapshot, when, and what is kept."""
    from cratekit.favorites import placeholders

    for record in records:
        for key, steps in record.done.items():
            if not isinstance(steps, Mapping) or account_of(key, steps, new=new, made=made) != account_id:
                continue
            tracks = steps.get(asked)
            for track, kept in tracks.items() if isinstance(tracks, Mapping) else ():
                moment = placeholders.parse_hearted(kept.get(AT) if isinstance(kept, Mapping) else kept)
                if moment is not None and since(moment):
                    yield str(track), moment, kept


def doubted_since(records: Iterable[Any], **which: Any) -> dict[str, datetime]:
    """When the doubt over each track an answered add left out began (R-3029).

    THE FIRST SUCH ADD'S TIME STANDS, or a refused track would hold the pair for as long as
    adds leave it not known. A failed add since starts it again, as it does its own (R-3021).
    THE LATEST RECORD IS READ, each having carried that time on: a run continued after its add
    failed writes over the failure's own.
    """
    from cratekit.favorites import placeholders

    latest: dict[str, tuple[datetime, datetime]] = {}
    failed: dict[str, datetime] = {}
    for track, moment, kept in _asked(records, **which):
        if isinstance(kept, Mapping):
            began = placeholders.parse_hearted(kept.get(SINCE)) or moment
            latest[track] = max(latest.get(track, (moment, began)), (moment, began))
        else:
            failed[track] = max(failed.get(track, moment), moment)
    return {track: max(began, failed.get(track, began)) for track, (_at, began) in latest.items()}


def asked_row(row: str, at: str, *, landed: bool = False, member: str = "") -> dict[str, str]:
    """What a write keeps of one track it asked for (R-3026).

    ``landed`` where it was answered by ``at`` (R-3057), ``member`` the membership it was (R-3067).
    """
    return {
        ROW: str(row), AT: str(at), **({LANDED: str(at)} if landed else {}), **({MEMBER: member} if member else {}),
    }


def row_of(said: Any) -> str:
    """The rekordbox row :func:`asked_row` kept, or ``""`` where it does not read."""
    row = said.get(ROW) if isinstance(said, Mapping) else None
    return row if isinstance(row, str) else ""


def asked_rows(
    records: Iterable[Any],
    *,
    account_id: str,
    since: Callable[[datetime], bool],
    new: str,
    made: str,
    asked: str,
) -> tuple[Asked, ...]:
    """Every track a write on this account playlist asked for and never knew to have landed (R-3026).

    ``since`` is :func:`asked_lately`'s. One whose row or moment does not read says nothing.
    """
    from cratekit.favorites import placeholders

    kept = _asked(records, account_id=account_id, since=since, new=new, made=made, asked=asked)
    return tuple(
        Asked(track, row_of(said), at, placeholders.parse_hearted(said.get(OFF)))
        for track, at, said in kept
        if row_of(said)
    )


def asked_beside(kept: Mapping[str, Mapping[str, str]]) -> tuple[Asked, ...]:
    """What a pair keeps beside its snapshot of what a write asked for, read as :func:`asked_rows` (R-3040, R-3057)."""
    from cratekit.favorites import placeholders

    return tuple(
        Asked(
            track,
            row_of(said),
            at,
            placeholders.parse_hearted(said.get(OFF)),
            landed=LANDED in said,
            member=said.get(MEMBER, ""),
        )
        for track, said in kept.items()
        if row_of(said) and (at := placeholders.parse_hearted(said.get(AT))) is not None
    )


def kept_beside(asked: Iterable[Asked], tracks: Collection[str]) -> dict[str, dict[str, str]]:
    """What a pair keeps beside a snapshot of ``tracks``, each as the latest write that asked for it said (R-3040)."""
    return {
        one.track: asked_row(one.row, one.at.isoformat())
        for one in sorted(asked, key=lambda one: one.at)
        if one.track in tracks
    }


def standing(asked: Iterable[Asked]) -> tuple[Asked, ...]:
    """Each track of ``asked`` last known to be on the account, its membership kept (R-3067).

    Not one a write since took off, nor one a write asked for again and never knew to have landed.
    """
    every = tuple(asked)
    return tuple(
        one
        for one in every
        if one.member
        and one.off is None
        and not any(other.track == one.track and other.at > one.at for other in every)
    )


def known_off(asked: Iterable[Asked]) -> frozenset[str]:
    """The tracks of ``asked`` a later write is known to have taken off, and none asked for since (R-3026).

    A list holding one is from before that write, or a person put it back.
    """
    latest: dict[str, Asked] = {}
    for one in asked:
        if one.track not in latest or one.at > latest[one.track].at:
            latest[one.track] = one
    return frozenset(track for track, one in latest.items() if one.off is not None)


def asked_lately(
    records: Iterable[Any],
    *,
    account_id: str,
    since: Callable[[datetime], bool],
    lately: Callable[[datetime], bool],
    new: str,
    made: str,
    asked: str,
    after: Callable[[Collection[str]], bool] | None = None,
) -> frozenset[str]:
    """The tracks an earlier add on this account playlist may have landed all the same (R-3021).

    ``since`` says whether an add made then was made after the pair's snapshot,
    and ``lately`` whether it is still doubted. EVERY RECORD IS READ,
    not the latest alone, since a later sync that asked again and learned nothing says
    nothing of these. A moment that does not read doubts nothing, or the pair would
    be held for good. ONE AN ANSWERED ADD LEFT OUT (R-3029, :func:`left_out`) is judged by the
    latest such add alone, a reading from after which is from after the others: it is not
    doubted where ``after`` says so of what that add asked for with it.
    """
    from cratekit.favorites import placeholders

    found: set[str] = set()
    latest: dict[str, tuple[datetime, Mapping[str, Any]]] = {}
    for track, moment, kept in _asked(
        records, account_id=account_id, since=since, new=new, made=made, asked=asked
    ):
        if not isinstance(kept, Mapping):
            if lately(moment):
                found.add(track)
        elif track not in latest or moment > latest[track][0]:
            latest[track] = moment, kept
    for track, (_moment, kept) in latest.items():
        began = placeholders.parse_hearted(kept.get(SINCE))
        settled = after is not None and after(_ids(kept.get(WITH)) or ())
        if began is not None and lately(began) and not settled:
            found.add(track)
    return frozenset(found)


def _read(
    run_id: str,
    account_id: str,
    value: Any,
    moving: Any = None,
    moved: bool = False,
    *,
    moving_read: bool = False,
) -> StoppedWrite | None:
    """One ordering step read back, or None when it is not one this module wrote.

    A ``moving`` step (U231) makes the write pending and its reading the
    start. ``moving_read`` says the caller looked, so absence can mean no
    move was sent (U234); an unreadable one never means that.
    """
    from cratekit.favorites import placeholders
    if not isinstance(value, Mapping):
        # A RECORD WRITTEN BEFORE U225 says only that the order began.
        return None
    at = placeholders.parse_hearted(value.get(AT))
    start = _ids(value.get(START))
    target = _ids(value.get(TARGET))
    leader = value.get(LEADER)
    rows = value.get(REKORDBOX)
    written = value.get(WRITTEN)
    links = value.get(LINKS)
    if (
        at is None
        or start is None
        or target is None
        or not isinstance(leader, str)
        or not isinstance(written, bool)
        or not isinstance(links, Mapping)
        or not all(isinstance(k, str) and k and isinstance(v, str) and v for k, v in links.items())
        or not isinstance(rows, list)
        or not all(
            isinstance(one, list)
            and len(one) == 2
            and all(isinstance(part, str) and part for part in one)
            for one in rows
        )
    ):
        return None
    sent = _moving(moving)
    begin = sent[1] if sent is not None else start
    landed, reached_by = (
        _counts(begin, target, sent[3], sent[4], bool(moved)) if sent is not None else (0, 0)
    )
    return StoppedWrite(
        run_id=run_id,
        account_id=account_id,
        at=at,
        start=begin,
        target=target,
        leader=leader,
        rekordbox=tuple((one[0], one[1]) for one in rows),
        written=written,
        links=dict(links),
        moving_at=sent[0] if sent is not None else None,
        end=sent[2] if sent is not None else (),
        moved=sent is not None and bool(moved),
        landed=landed,
        sent=reached_by,
        stood=(_ids(moving.get(STOOD)) or ()) if sent is not None else (),
        stood_short=_short_lists(moving.get(STOOD_SHORT)) if sent is not None else (),
        moves_recorded=(
            value.get(MOVES_RECORDED) is True
            and moving_read
            and (moving is None or sent is not None)
        ),
        finishes=str(value.get(FINISHES) or ""),
        beside=value.get(BESIDE) is True,
        row_order=_ids(value.get(ROW_ORDER)),
        sent_at=placeholders.parse_hearted(moving.get(SENT_AT)) if sent is not None else None,
    )


def with_dates(write: StoppedWrite, records: Iterable[Any], *, new: str, made: str, dates: str) -> StoppedWrite:
    """``write`` with what each of its bases read the account date, from what each CARRIED past its run (R-3037).

    THE CARRIED RECORD ALONE, since a later write forgets there each track it asks for
    itself. One kept by an earlier version, or that does not read, says nothing.
    """
    read: dict[str, dict[str, str]] = {}
    for record in records:
        for key, steps in record.done.items():
            said = steps.get(dates) if isinstance(steps, Mapping) else None
            if isinstance(said, Mapping) and account_of(key, steps, new=new, made=made) == write.account_id:
                read[record.run_id] = {
                    one: at for one, at in said.items() if isinstance(one, str) and isinstance(at, str)
                }
    return replace(write, bases=tuple(replace(one, dates=read.get(one.run_id, {})) for one in write.bases))


@dataclass(frozen=True, slots=True)
class LeftOnBoth:
    """What stopped writes left on each side, for a plan to merge against (R-3025).

    ``account`` is ids and ``rekordbox`` memberships. WHAT EACH SIDE HELD, NEVER ITS
    ORDER, where more than one stop is read: who changed the order is told from
    the last stop alone (``sync/pair_plan``). ``agreed`` is when a later stop last found
    a track on both sides, by key. ``dates`` is what the account said of each id when the
    stop its place here is read from listed it (R-3037).
    """

    account: tuple[str, ...]
    rekordbox: tuple[tuple[str, str], ...]
    agreed: Mapping[str, datetime]
    dates: Mapping[str, str]


def left_on_both(
    writes: Sequence[StoppedWrite],
    *,
    track: Callable[[str], str],
    row: Callable[[str], str],
) -> LeftOnBoth:
    """What the first of ``writes`` left on each side, moved on by each after it (R-3025).

    ``track`` and ``row`` name the one key of an account id and of a content id.

    A LATER STOP SKIPPED REKORDBOX, SO IT MOVES THE BASES ONLY WHERE THE SIDES AGREED AS
    IT BEGAN ITS ORDER: a track both held, its own additions known to have landed among
    them, is on both, and one neither held, its own removals among them, is on neither.
    One that a single side held is a change still owed to the other, which its record
    would read as never made, so that track stays as the write before left it.
    """
    account, rekordbox = account_left(writes[0]), writes[0].rekordbox
    agreed: dict[str, datetime] = {}
    dates = dict(writes[0].dates)
    for write in writes[1:]:
        now = account_left(write)
        there = {track(one) for one in now}
        here = {row(content_id) for content_id, _row in write.rekordbox}
        both, owed = there & here, there ^ here
        account = (
            *(one for one in now if track(one) in both),
            *(one for one in account if track(one) in owed),
        )
        rekordbox = (
            *(one for one in write.rekordbox if row(one[0]) in both),
            *(one for one in rekordbox if row(one[0]) in owed),
        )
        agreed.update(dict.fromkeys(both, write.at))
        dates.update((one, said) for one, said in write.dates.items() if track(one) in both)
    return LeftOnBoth(account, rekordbox, agreed, dates)


def account_left(write: StoppedWrite, landed: Iterable[str] = ()) -> tuple[str, ...]:
    """The account as ``write`` left it, in the order it asked: a track that never landed is not there.

    ``landed`` are those read there since that it never knew to have (R-3076).
    """
    there = {*write.start, *landed}
    return tuple(one for one in pair_merge.placed(write.target, write.start) if one in there)


def account_of(key: str, steps: Mapping[str, Any], *, new: str, made: str) -> str:
    """The account playlist one pair's steps are about: its key, or what a new pair was made as."""
    if key.startswith(new):
        return steps.get(made) if isinstance(steps.get(made), str) else ""
    return key


def passed_by(
    records: Iterable[Any],
    *,
    account_id: str,
    moment: datetime,
    new: str,
    account: str,
    made: str,
) -> list[tuple[str, str]]:
    """The carried records of one pair a snapshot taken at ``moment`` has passed, as ``(run_id, key)`` (R-1372).

    A snapshot at or after a record's ``account`` step makes it no stopped
    write (``sync/pair_read._Reader``), so it is let go. One with no time is kept.
    """
    from cratekit.favorites import placeholders
    passed: list[tuple[str, str]] = []
    for record in records:
        for key, steps in record.done.items():
            if not isinstance(steps, Mapping):
                continue
            if account_of(key, steps, new=new, made=made) != account_id:
                continue
            began = placeholders.parse_hearted(steps.get(account))
            if began is not None and not began > moment:
                passed.append((record.run_id, key))
    return passed


def stopped_writes(
    records: Iterable[Any],
    *,
    new: str,
    account: str,
    ordering: str,
    made: str,
    done: str,
    moving: str = "",
    moved: str = "",
) -> dict[str, tuple[datetime, StoppedWrite]]:
    """Each pair's write stopped part way through its order, by account playlist, with when it began.

    ``records`` are runs' steps (``sync/held_plan.Steps``); the step names
    and the new pair prefix ``new`` are the caller's.

    THE LATEST WRITE THAT BEGAN TO ORDER AND NEVER FINISHED, unless a later
    run finished the pair. A later run that stopped before its order began
    does not hide it, since its additions and removals move no track the
    stopped write ordered. A record from before U225 is no write.

    A PENDING WRITE IS NOT HIDDEN BY A LATER ONE THAT SENT NO MOVE (R-1394):
    that left the account where the pending moves did, and only their counts
    say how far, so a lagging reading would otherwise read as a reorder.

    NOR IS ONE BY A LATER STOP THAT SAYS IT IS ONLY READ BESIDE IT (R-3020,
    ``beside``): one that skipped the rekordbox it wrote, none of its own write known
    to have landed. The order the latest stop owed while finishing the write that
    stands goes with it (:class:`Owed`).

    AND WITH IT THE WRITES ITS BASES ARE READ FROM (R-3025, ``bases``).
    """
    from cratekit.favorites import placeholders
    stopped: dict[str, tuple[datetime, StoppedWrite]] = {}
    finishing: dict[str, list[StoppedWrite]] = {}
    every: dict[str, list[tuple[datetime, StoppedWrite]]] = {}
    stops: dict[str, list[StoppedWrite]] = {}
    finished: dict[str, datetime] = {}
    for record in records:
        for key, steps in record.done.items():
            if not isinstance(steps, Mapping):
                continue
            account_id = account_of(key, steps, new=new, made=made)
            if not account_id:
                continue
            began = placeholders.parse_hearted(steps.get(account))
            if began is None:
                continue
            if done in steps:
                if account_id not in finished or began > finished[account_id]:
                    finished[account_id] = began
                continue
            write = _read(
                record.run_id,
                account_id,
                steps.get(ordering),
                steps.get(moving) if moving else None,
                bool(moved) and moved in steps,
                moving_read=bool(moving),
            )
            if write is None:
                continue
            stops.setdefault(account_id, []).append(write)
            if write.finishes:
                finishing.setdefault(account_id, []).append(write)
            if write.beside:
                continue
            every.setdefault(account_id, []).append((began, write))
            held = stopped.get(account_id)
            if held is None or (write.pending, write.at) > (held[1].pending, held[1].at):
                stopped[account_id] = (began, write)
    return {
        account_id: (
            began,
            replace(
                _with_owed(write, finishing.get(account_id, ())),
                bases=_bases(write, every[account_id], finished.get(account_id)),
                stops=tuple(stops[account_id]),
            ),
        )
        for account_id, (began, write) in stopped.items()
        if account_id not in finished or not finished[account_id] > began
    }


def _bases(
    write: StoppedWrite, every: Iterable[tuple[datetime, StoppedWrite]], finished: datetime | None
) -> tuple[StoppedWrite, ...]:
    """The stops the bases beside ``write`` are read from, the one that wrote rekordbox first (R-3025)."""
    since = sorted(
        (one for began, one in every if finished is None or not finished > began),
        key=lambda one: one.at,
    )
    wrote = [at for at, one in enumerate(since) if one.written and not one.at > write.at]
    return tuple(since[wrote[-1] :]) if wrote else ()


def _with_owed(write: StoppedWrite, finishing: Iterable[StoppedWrite]) -> StoppedWrite:
    """``write`` with the order the latest stop after it owed while finishing it, if any (R-3020)."""
    later = [one for one in finishing if one.finishes == write.run_id and one.at > write.at]
    if not later:
        return write
    last = max(later, key=lambda one: one.at)
    owed = Owed(last.run_id, last.start, last.target, last.leader, last.rekordbox, last.row_order, last.written)
    return replace(write, owed=owed)


def went_since(
    write: StoppedWrite, moment: datetime | None
) -> tuple[tuple[tuple[str, ...], tuple[str, ...], int, bool], ...]:
    """The way the moves of each stop beside ``write`` went, in turn (R-3060).

    Each is where they began, where they were going, how many may have been sent, and
    whether that is later than ``moment``, when an order was last kept. ONE THAT IS NOT IS
    SAID TOO: a stop keeps an order as well, as it read it, which does not say whether the
    moves before it put it there.
    """
    in_turn = sorted(write.stops, key=lambda one: one.at)
    return tuple((one.start, one.target, one.sent, moment is None or one.at > moment) for one in in_turn)


def began_before(
    ways: Sequence[tuple[Sequence[str], Sequence[str], int, bool]], now: Sequence[str], tracks: Collection[str]
) -> tuple[str, ...]:
    """The order the moves of ``ways`` since one was last kept began from, where they all account for ``now``, or empty (R-3060).

    ``now`` is some of the account's tracks as listed, and ``tracks`` the ones of it judged.
    NOT PAST THE MOVES THAT MAY HAVE BEEN SENT, nor where one judged was not there as they
    began, nor where an earlier stop does not account for where the next began: a person's
    move is in between.
    """
    there = set(now)
    began: tuple[str, ...] = ()
    shown = tuple(now)
    for start, target, sent, later in reversed(ways):
        if not set(tracks) <= set(start) or min(positions(start, target, shown), default=sent + 1) > sent:
            return ()
        if later:
            began = tuple(start)
        shown = tuple(one for one in start if one in there)
    return began


def front_moves(before: Sequence[str], order: Iterable[str]) -> list[str]:
    """The tracks the account adapter moves to the front, in the order it moves them (U220).

    The adapter's own rule: a track not held, or held twice, is not asked;
    the longest standing tail stays; the rest move last first, so each lands
    in front of the one after it.
    """
    counts: dict[str, int] = {}
    for one in before:
        counts[one] = counts.get(one, 0) + 1
    wanted = [str(one) for one in dict.fromkeys(order) if str(one) and counts.get(str(one)) == 1]
    asked = set(wanted)
    keep = 0
    for one in reversed([one for one in before if one in asked]):
        if keep < len(wanted) and one == wanted[len(wanted) - 1 - keep]:
            keep += 1
    return list(reversed(wanted[: len(wanted) - keep]))


def passed(start: Sequence[str], target: Sequence[str]) -> tuple[tuple[str, ...], ...]:
    """Every order the adapter's moves pass through from ``start`` toward ``target``, both ends included.

    Each move grows the kept tail by one, so a write that read again part
    way is still on this path.
    """
    now = list(start)
    seen = [tuple(now)]
    for one in front_moves(now, target):
        now.remove(one)
        now.insert(0, one)
        seen.append(tuple(now))
    return tuple(seen)


def finished(now: Sequence[str], target: Sequence[str]) -> tuple[str, ...]:
    """The account as a write ordering it toward ``target`` would leave it, had it finished.

    The remaining moves applied as it stands, so a track added since stays where it stood.
    """
    result = list(now)
    for one in front_moves(result, target):
        result.remove(one)
        result.insert(0, one)
    return tuple(result)


def carried(start: Sequence[str], order: Iterable[str], there: Sequence[str]) -> tuple[str, ...]:
    """The order ``there`` as the moves planned from ``start`` toward ``order`` leave it (R-3123).

    THE ADAPTER SENDS EACH BY ITS PLACE in the list it read, so where the account really
    stands as ``there``, whatever is at that place moves, not the track that was meant.
    The two hold as many tracks.
    """
    now, result = list(start), list(there)
    for one in front_moves(now, order):
        at = now.index(one)
        now.insert(0, now.pop(at))
        result.insert(0, result.pop(at))
    return tuple(result)


def reached(start: Sequence[str], target: Sequence[str], now: Sequence[str]) -> bool:
    """Whether the account's order ``now`` is one a write ordering ``start`` toward ``target`` left.

    A track added or taken off since is left out, since neither moves the
    others. Off the path is not on that alone a reorder (U234).
    """
    return bool(positions(start, target, now))


def positions(start: Sequence[str], target: Sequence[str], now: Sequence[str]) -> tuple[int, ...]:
    """How many moves from ``start`` toward ``target`` leave the order ``now``, each count that does (R-1394).

    Read as :func:`reached` reads it; empty when ``now`` is off the path.
    """
    current = list(dict.fromkeys(now))
    common = set(current) & set(start)
    shown = [one for one in current if one in common]
    return tuple(
        index
        for index, state in enumerate(passed(start, target))
        if [one for one in dict.fromkeys(state) if one in common] == shown
    )


def may_have_placed(
    stops: Iterable[StoppedWrite],
    now: Sequence[str],
    tracks: Iterable[str],
    *,
    whole: bool,
    alias: Callable[[str], str],
) -> bool:
    """Whether the moves of ``stops`` may be why one of ``tracks``, by key, stands where ``now`` lists it (R-3116).

    HALF DONE MOVES CARRY A TRACK PAST OTHERS where nobody chose, so one still on that side of
    any they took it past, in some order they went through, may stand where they left it. Not
    where every reading of the fewest moves since has the track itself moved
    (``pair_merge.surely_moved``): that place is read as a person's. Nor where it is back on the
    side it was on before them.

    EVERY MOVE THAT MAY HAVE BEEN SENT COUNTS, landed or not. One of ``tracks`` those moves
    knew and ``now`` does not list may stand anywhere, and so may any where the list is not
    ``whole``, a row or none. Where one is gone, one of ``tracks`` they never knew may be it, in
    another release the service swapped in, which no row tells. A stop that does not say whether it
    sent a move may have sent any.
    """
    asked = tuple(tracks)
    listed = pair_merge.distinct(map(alias, now))
    for stop in stops:
        if stop.sent_nothing:
            continue
        if not stop.pending:
            return True
        began, *ways = [
            pair_merge.distinct(map(alias, way))
            for way in passed(stop.start, stop.target)[: stop.sent + 1]
        ]
        strange = set(asked).intersection(listed).difference(began)
        if (strange or not whole) and not set(began) <= set(listed):
            return True
        for one in set(asked).intersection(began):
            if one not in listed:
                return True
            for way in ways:
                carried = pair_merge.passed_by(one, way, began).intersection(listed)
                if carried - pair_merge.passed_by(one, listed, way) and not pair_merge.surely_moved(one, way, listed):
                    return True
    return False


def stood_before(ways: Iterable[tuple[Sequence[str], Sequence[str]]], order: Sequence[str]) -> tuple[str, ...]:
    """The tracks the account held where one of ``ways`` it is known to have gone left it in ``order``, or none (R-3085).

    ONLY WHERE IT THEN HELD EVERY TRACK OF THE ORDER, or it never stood in it. It may have held
    others, which the write takes off.
    """
    wanted = list(dict.fromkeys(order))
    held: dict[str, None] = {}
    for start, end in ways:
        if _passes(start, end, wanted):
            held.update(dict.fromkeys(start))
    return tuple(held)


def stood_short(ways: Iterable[tuple[Sequence[str], Sequence[str]]], order: Sequence[str]) -> tuple[tuple[str, ...], ...]:
    """The tracks the account held where one of ``ways`` left it in the rest of ``order``, some of which it lacked (R-3143).

    One list for each such rest. A list that old lacks the same ones, added since.
    """
    wanted = list(dict.fromkeys(order))
    rests: dict[tuple[str, ...], dict[str, None]] = {}
    for start, end in ways:
        there = set(start)
        rest = tuple(one for one in wanted if one in there)
        if rest and len(rest) < len(wanted) and _passes(start, end, list(rest)):
            rests.setdefault(rest, {}).update(dict.fromkeys(start))
    return tuple(tuple(held) for held in rests.values())


def _passes(start: Sequence[str], end: Sequence[str], wanted: list[str]) -> bool:
    """Whether a state of :func:`passed` holds every track of ``wanted``, and in that order (R-3085).

    Its tracks moved so far stand first, the last of them leading, and the others as they began, so
    the place of the first track moved says how many were. One look at each list however long the way.
    """
    there = set(wanted)
    began = [one for one in dict.fromkeys(start) if one in there]
    if began == wanted:
        return True
    moves = [one for one in front_moves(start, end) if one in there]
    if not moves:
        return False
    moved = moves[: wanted.index(moves[0]) + 1]
    gone = set(moved)
    return wanted == [*reversed(moved), *(one for one in began if one not in gone)]


def may_be_from_before(write: StoppedWrite, now: Sequence[str], put_anew: Collection[str] = ()) -> bool:
    """Whether a list ``now``, in the order ``write``'s moves leave, may be from before that write (R-3085).

    Only where the account is known to have stood in that order then, or in the rest of it without
    the tracks the list lacks, put there since (R-3143). NEVER ONCE EVERY MOVE WAS
    ACCEPTED, which leaves it there whatever the list's age, nor of a list holding a track the
    account did not hold then, or lacking one of the order's, which it held. How long the provider may serve one that old is the caller's to ask.

    NOR WHERE A PERSON PUT EACH TRACK IT LACKS IN REKORDBOX ANEW SINCE (``put_anew``), having taken it
    off, and those moves leave the others as they began: the list is then what taking it off left, and
    hides no half done order of theirs.
    """
    if write.landed >= len(front_moves(write.start, write.target)) or not shows(write.end, now):
        return False
    order, here = set(write.end), set(now)
    if order <= here:
        return here <= set(write.stood)
    if order - here <= set(put_anew) and shows(write.start, now):
        return False
    return any(here <= set(held) and order.isdisjoint(set(held) - here) for held in write.stood_short)


def adds_moved(
    write: StoppedWrite,
    now: Sequence[str],
    *,
    added: Callable[[str], datetime | None],
    since: datetime,
    own: Collection[str],
) -> tuple[str, ...]:
    """The tracks ``write`` asked for and never knew to have landed that a person moved on the account since (R-3076).

    AN ADD LANDS LAST, so one found in ``now`` before a track that write read there was moved.
    ONLY WHERE THE WRITE SENT NO MOVE, which would have put it there itself, and only as the
    account's own dates show it: the track passed was ``added`` before it, so was not put back
    behind it since, and it was added about when the write asked and after ``since``, the pair's last
    snapshot, or the list may be an old one served again, holding it from another time. With a
    date missing nothing is said. Nor of one passed that is a sync's ``own`` add, never read there
    before it. What a later stop added while it finished this one is asked too (R-3020).
    """
    if not write.sent_nothing:
        return ()
    place = {one: index for index, one in enumerate(dict.fromkeys(now))}
    moved: list[str] = []
    for stop in (write, write.owed):
        if stop is None:
            continue
        for add in stop.target:
            landed = added(add)
            if add not in place or add in stop.start or landed is None:
                continue
            if not landed > max(since, write.at - ADDED_WITHIN):
                continue
            passed_over = (one for one in stop.start if place.get(one, -1) > place[add] and one not in own)
            if any((stood := added(one)) is not None and stood < landed for one in passed_over):
                moved.append(add)
    return tuple(dict.fromkeys(moved))


def shows(end: Sequence[str], now: Sequence[str]) -> bool:
    """Whether the account's order ``now`` is the order ``end`` a write's moves leave (U231).

    Read as :func:`reached` reads it; an end sharing no track is not shown.
    """
    current = list(dict.fromkeys(now))
    common = set(current) & set(end)
    if not common:
        return False
    return [one for one in current if one in common] == [
        one for one in dict.fromkeys(end) if one in common
    ]


def reordered(kept: Sequence[str], now: Sequence[str]) -> bool:
    """Whether the account's order ``now`` differs from a reading ``kept`` after the stop (U234).

    Read over the tracks both hold, so an added or removed track is no
    reorder; fewer than two shared tracks show no order.
    """
    current = list(dict.fromkeys(now))
    common = set(current) & set(kept)
    if len(common) < 2:
        return False
    return [one for one in current if one in common] != [
        one for one in dict.fromkeys(kept) if one in common
    ]


def in_doubt(
    kept: Any, readings: Iterable[Sequence[str]], orders: Iterable[tuple[str, ...]] | None = None
) -> tuple[tuple[str, ...], ...]:
    """The orders ``kept`` leaves in doubt that no list in ``readings`` tells the account is not in, its adds landed (R-3086).

    ``kept`` is a ``pairs.OrderLeft``, and ``orders`` those asked of where not its ``may_stand``
    (R-3126). ONLY A LIST HOLDING ONE OF ``kept.added`` is from after those adds, so none before
    them tells which order they landed on. ONE NOT SHOWING AN ORDER ENDS THE DOUBT OVER IT,
    whether it shows another of them (R-3124) or a person moved the account since, and never one
    short of a track that would tell two apart, since it shows both.
    """
    added = set(kept.added)
    since = [reading for reading in readings if not added.isdisjoint(reading)]
    asked = kept.may_stand if orders is None else orders
    return tuple(order for order in asked if all(shows(order, reading) for reading in since))


__all__ = [
    "Asked", "LeftOnBoth", "Owed", "StoppedWrite", "account_left", "adds_moved", "account_of", "asked_lately", "asked_row", "asked_rows",
    "began_before", "carried", "doubted_since", "finished", "front_moves", "in_doubt", "known_off", "last_sent", "left_on_both", "left_out", "may_be_from_before",
    "may_have_placed",
    "moving_step", "row_of", "shows", "ordering_step", "passed", "passed_by", "positions", "reached", "reordered", "stood_before",
    "stood_short", "stopped_writes", "went_since", "with_dates"
]
