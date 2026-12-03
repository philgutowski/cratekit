"""Which tracks a phone is dealt next: never judged ones first, then lapsed waits.

Pure: no store, no database, no clock of its own. :func:`order` is the whole rule
as a function of the candidate rows, the answers every phone gave, what was
already dealt and the time, so a test needs nothing else. Decisions 7 and 10 of
idea #1148: a row this phone never swiped comes first, shuffled by a seed; then
a row whose wait has lapsed, the one lapsed longest first. A deal by date added
(U1046) keeps those two groups and sorts each by the day the row joined the
library, newest or oldest first, a row with no day last. Each phone keeps its
own deck and its own waits, read from its own standing swipe; a vocals, genre
or energy answer alone starts no wait.

Never dealt: a removed row, a row whose standing swipe across every phone is a
dislike still waiting or already applied, and a row dealt to this phone that no
swipe of its has answered since, until that deal is ``unanswered`` days old.

Several phones on one library (U1058) split the work without hiding any row:
that order is kept within three groups, dealt one after another. First the rows
no other phone holds or answered; then a row whose standing swipe came from
another phone and is still inside that swipe's wait; last a row another phone
holds in a deal it has not answered, until that deal is ``unanswered`` days old
(:func:`holding`). A phone that is ``revoked`` regroups nothing. With one phone
every row is in the first group, so the order is the one phone order exactly.

Layer: modules.
"""

from __future__ import annotations

import random
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone

from cratekit.swipe.answers import Kind, Latest, Recorded, State, latest

#: The default waits, in days (decision 7), and how long a dealt row nobody
#: answered is held back before it may be dealt again.
DEFAULT_SKIP_DAYS = 7
DEFAULT_LIKE_DAYS = 180
DEFAULT_FAVORITE_DAYS = 365
DEFAULT_DISLIKE_KEPT_DAYS = 365
DEFAULT_UNANSWERED_DAYS = 14


@dataclass(frozen=True, slots=True)
class Waits:
    """How many days each answer holds a row back from the phone that gave it."""

    skip: int = DEFAULT_SKIP_DAYS
    like: int = DEFAULT_LIKE_DAYS
    favorite: int = DEFAULT_FAVORITE_DAYS
    dislike_kept: int = DEFAULT_DISLIKE_KEPT_DAYS
    unanswered: int = DEFAULT_UNANSWERED_DAYS

    def days(self, kind: Kind) -> int:
        """The wait one swipe starts. A dislike that reaches here was kept."""
        return {
            Kind.SKIP: self.skip, Kind.LIKE: self.like,
            Kind.FAVORITE: self.favorite, Kind.DISLIKE: self.dislike_kept,
        }[kind]


@dataclass(frozen=True, slots=True)
class Dealt:
    """One row dealt to one phone: when, and the last arrival recorded then, so
    a swipe of that phone arriving later answers it whatever its phone's clock."""

    phone: str
    content_id: str
    dealt_at: str
    after_arrival: int


#: The orders a deal may take (U1046): the shuffle, or by the day added.
SHUFFLE = "shuffle"
NEWEST = "newest"
OLDEST = "oldest"
ORDERS = (SHUFFLE, NEWEST, OLDEST)


#: The New downloads source (U1068): a deal may name it in place of a playlist.
NEW = "new"
SOURCES = (NEW,)


def window_start(today: date, days: int) -> str:
    """The first day New downloads holds, as a deal item spells ``added``: ``days``
    before ``today``, so a row added 30 days ago is new and one added 31 is not."""
    return (today - timedelta(days=days)).isoformat()


def is_new(added: str | None, since: str) -> bool:
    """Whether a row added on ``added`` falls in the window from ``since``; a row
    with no day is never new."""
    return bool(added) and str(added) >= since


#: The dislike states that keep a row from every phone: still to be applied, or
#: applied, which took it out of the collection.
_DISLIKE_HELD = frozenset({State.WAITING, State.APPLIED})


def instant(text: str) -> datetime:
    """A stored UTC instant read back as an aware time."""
    moment = datetime.fromisoformat(text.replace("Z", "+00:00"))
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)


def _answered(history: Sequence[Recorded]) -> dict[str, dict[str, Recorded]]:
    """Each phone's own standing swipe per row."""
    phones = {r.answer.phone for r in history}
    return {
        phone: {
            content_id: held.swipe for content_id, held in latest(
                r for r in history if r.answer.phone == phone).items() if held.swipe is not None
        }
        for phone in phones
    }


def _unanswered(deal: Dealt, own: Mapping[str, Recorded], *, now: datetime, waits: Waits) -> bool:
    """Whether ``deal`` still holds its row from its phone: no swipe of that phone
    arrived after it, and it is not ``unanswered`` days old."""
    swipe = own.get(deal.content_id)
    if swipe is not None and swipe.arrival > deal.after_arrival:
        return False
    return now < instant(deal.dealt_at) + timedelta(days=waits.unanswered)


def holding(
    history: Sequence[Recorded],
    dealt: Iterable[Dealt],
    *,
    now: datetime,
    waits: Waits = Waits(),
) -> dict[str, frozenset[str]]:
    """The rows each phone holds now: dealt to it, unanswered, and not ``unanswered`` days old."""
    by_phone = _answered(history)
    held: dict[str, set[str]] = {}
    for deal in dealt:
        if _unanswered(deal, by_phone.get(deal.phone, {}), now=now, waits=waits):
            held.setdefault(deal.phone, set()).add(deal.content_id)
    return {phone: frozenset(rows) for phone, rows in held.items()}


def order(
    rows: Iterable[str],
    history: Sequence[Recorded],
    dealt: Iterable[Dealt],
    *,
    phone: str,
    now: datetime,
    waits: Waits = Waits(),
    removed: Collection[str] = frozenset(),
    seed: int = 0,
    sort: str = SHUFFLE,
    added: Mapping[str, str] | None = None,
    revoked: Collection[str] = frozenset(),
) -> list[str]:
    """Every row this phone may be dealt now, in the order it is dealt.

    ``revoked`` names the phones whose deals and answers no longer regroup a row
    for another phone (U1058).

    ``sort`` is one of :data:`ORDERS`. By :data:`NEWEST` or :data:`OLDEST` the
    never judged rows, then the lapsed ones, are each in the order of ``added``,
    the day each row joined the library; rows of one day keep row id order, and
    a row with no day comes last in either direction.
    """
    if sort not in ORDERS:
        raise ValueError(f"a deal is ordered by one of {', '.join(ORDERS)}, not {sort!r}")
    everyone = latest(history)
    mine = latest(r for r in history if r.answer.phone == phone)
    dealt = tuple(dealt)
    pending: Mapping[str, Dealt] = {d.content_id: d for d in dealt if d.phone == phone}
    fresh: list[str] = []
    lapsed: list[tuple[datetime, str]] = []
    for content_id in sorted(set(rows)):
        if content_id in removed:
            continue
        standing = everyone.get(content_id)
        swipe = standing.swipe if standing else None
        if swipe and swipe.answer.kind is Kind.DISLIKE and swipe.state in _DISLIKE_HELD:
            continue
        own = mine.get(content_id)
        own_swipe = own.swipe if own else None
        deal = pending.get(content_id)
        if deal is not None and (own_swipe is None or own_swipe.arrival <= deal.after_arrival):
            if now < instant(deal.dealt_at) + timedelta(days=waits.unanswered):
                continue
        if own_swipe is None:
            fresh.append(content_id)
            continue
        until = instant(own_swipe.answer.phone_time) + timedelta(
            days=waits.days(own_swipe.answer.kind))
        if now >= until:
            lapsed.append((until, content_id))
    later = [content_id for _until, content_id in sorted(lapsed)]
    if sort == SHUFFLE:
        random.Random(seed).shuffle(fresh)
        dealt_order = fresh + later
    else:
        days = added or {}
        dealt_order = by_day(fresh, days, newest=sort == NEWEST) + by_day(later, days, newest=sort == NEWEST)
    group = _groups(everyone, history, dealt, phone=phone, now=now, waits=waits, revoked=revoked)
    return sorted(dealt_order, key=lambda content_id: group.get(content_id, FREE))


#: The groups a deal is regrouped into (U1058), dealt in this order.
FREE, ANSWERED_ELSEWHERE, HELD_ELSEWHERE = 0, 1, 2


def _groups(
    everyone: Mapping[str, Latest], history: Sequence[Recorded], dealt: Sequence[Dealt], *,
    phone: str, now: datetime, waits: Waits, revoked: Collection[str],
) -> dict[str, int]:
    """Each row whose standing swipe another live phone gave inside its wait, or that
    another live phone holds unanswered, by group."""
    found: dict[str, int] = {}
    for content_id, held in everyone.items():
        swipe = held.swipe
        if swipe is None or swipe.answer.phone == phone or swipe.answer.phone in revoked:
            continue
        until = instant(swipe.answer.phone_time) + timedelta(days=waits.days(swipe.answer.kind))
        if now < until:
            found[content_id] = ANSWERED_ELSEWHERE
    others = [d for d in dealt if d.phone != phone and d.phone not in revoked]
    for rows in holding(history, others, now=now, waits=waits).values():
        for content_id in rows:
            found[content_id] = HELD_ELSEWHERE
    return found


def by_day(rows: Sequence[str], added: Mapping[str, str], *, newest: bool) -> list[str]:
    """The rows by the day each was added, newest or oldest first, rows of one day
    in row id order and a row with no day last."""
    dated = sorted((r for r in rows if added.get(r)), key=_row_key)
    dated.sort(key=lambda r: added[r], reverse=newest)
    return dated + sorted((r for r in rows if not added.get(r)), key=_row_key)


def _row_key(content_id: str) -> tuple[int, str]:
    """Row ids in number order where they are numbers, as rekordbox gives them."""
    return (int(content_id), "") if content_id.isdigit() else (-1, content_id)


__all__ = [
    "DEFAULT_DISLIKE_KEPT_DAYS", "DEFAULT_FAVORITE_DAYS", "DEFAULT_LIKE_DAYS",
    "DEFAULT_SKIP_DAYS", "DEFAULT_UNANSWERED_DAYS", "NEW", "NEWEST", "OLDEST", "ORDERS", "SHUFFLE",
    "ANSWERED_ELSEWHERE", "FREE", "HELD_ELSEWHERE", "Dealt", "Waits", "by_day", "holding", "instant",
    "SOURCES", "is_new", "order", "window_start",
]
