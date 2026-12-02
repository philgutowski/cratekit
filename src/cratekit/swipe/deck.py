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

Layer: modules.
"""

from __future__ import annotations

import random
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from cratekit.swipe.answers import Kind, Recorded, State, latest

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


#: The dislike states that keep a row from every phone: still to be applied, or
#: applied, which took it out of the collection.
_DISLIKE_HELD = frozenset({State.WAITING, State.APPLIED})


def instant(text: str) -> datetime:
    """A stored UTC instant read back as an aware time."""
    moment = datetime.fromisoformat(text.replace("Z", "+00:00"))
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)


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
) -> list[str]:
    """Every row this phone may be dealt now, in the order it is dealt.

    ``sort`` is one of :data:`ORDERS`. By :data:`NEWEST` or :data:`OLDEST` the
    never judged rows, then the lapsed ones, are each in the order of ``added``,
    the day each row joined the library; rows of one day keep row id order, and
    a row with no day comes last in either direction.
    """
    if sort not in ORDERS:
        raise ValueError(f"a deal is ordered by one of {', '.join(ORDERS)}, not {sort!r}")
    everyone = latest(history)
    mine = latest(r for r in history if r.answer.phone == phone)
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
        return fresh + later
    days = added or {}
    return by_day(fresh, days, newest=sort == NEWEST) + by_day(later, days, newest=sort == NEWEST)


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
    "DEFAULT_SKIP_DAYS", "DEFAULT_UNANSWERED_DAYS", "NEWEST", "OLDEST", "ORDERS", "SHUFFLE",
    "Dealt", "Waits", "by_day", "instant", "order",
]
