"""Each paired account playlist read whole, held so a stopped plan's next run reads only the rest (U1115).

``crate sync pair`` with no argument reads every marked pair's account
playlist before it plans, and on a large account that spent the hour's calls
before any plan was made, so the pair step never finished. A read made whole
is now held in the store ``sync removed`` and ``swipe unlist`` keep
(:mod:`cratekit.sync.removed_kept`), under a ``pair`` field beside theirs, so a
plan stopped part way keeps what it read and a quiet pair is planned from the
store at no call.

A HELD READ IS TAKEN ONLY WHILE THE ACCOUNT SAYS IT STANDS: the account's
listing shows the count and the last updated stamp it showed when the read was
held, the read is under the store's week (``MARKED_FOR``), the stamp is
settled now, and nothing about the pair asks for a fresh read: a sync of it in
the last half hour, a pending order's reading or a stopped order's reading
kept on it (U231, U234), or a write stopped part way through its order (U225).
Anything else reads the playlist again, since a read costs calls and nothing
else.

AND ONLY A READ WHOLE IS HELD, once its pair's plan finished: no shortfall, no
row set aside, the window agreeing with the unpaged read (U226), and, as the
store itself asks, as many tracks as the listing counts under a settled stamp.
A pair whose plan stopped part way keeps no read and no plan.

A READ THE WRITE'S CHECK PROVED MOVED IS LET GO (U1144, :func:`let_go`). The
service can relink a track to a new release and keep the playlist's count and
stamp, so the listing vouches for a read that no longer stands; the check
before the write reads every list afresh and refuses, and a refusal that left
the read held would make the next plan from it again, to the same digest and
the same refusal. Only a list the check read and found other than the plan
read it is let go; one it could not list, or read lagging, keeps its read.

A READ AS LONG AS ITS COUNT CAN STILL BE FROM BEFORE THE PAIR'S LAST WRITE
(R-2942): one that added as many tracks as it took off leaves the old list as
long as the new. So for :data:`LATELY` after that write, a listing that is not
what the record says it left (:class:`Left`) is asked about once more, and a held
read from before it is not taken. The record is why this costs so little: every
pair of a run that writes is recorded again, and nearly all of them read as left.

WHERE ONLY THE FIRST TRACK DIFFERS, ASKING ONCE MORE SAYS NOTHING (R-2964): every
later offset serves the tracks the old list and the new one share. So for the same
:data:`LATELY` that pair is left out (:func:`opening_alone`), an old read and a
person's own swap of that one track alike, since nothing here tells them apart.

A TRACK A SYNC PUT THERE ITSELF AND NO SNAPSHOT HOLDS, gone from a list, IS ASKED ABOUT ON
EVERY PAGE PAST THE FIRST TRACK (R-3067), whatever the list was expected to be and however
long ago: only a list that agrees with all of them may take its row out of rekordbox. The first
place, which no such read shows, is judged by itself (:func:`known_gone`). FOR SIX HOURS AFTER
THAT ADD the same list may be served where a person moved the track first and took the first one
off, so the pair is left out for as long (R-3093), WHATEVER ELSE THE LIST SHOWS: a track dated
later may stand on a page read as it is now, joined to an old one.

Layer: modules.
"""

from __future__ import annotations

from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from typing import Any

from cratekit.acquire import listing as provider_listing
from cratekit.core import config
from cratekit.intake import cli as intake_cli
from cratekit.sync import pair_stopped, removed, removed_kept, unavailable

#: The field of a held read this verb owns, beside the fields ``sync removed`` reads.
PAIR_KEY = "pair"

#: R-2942. When the pair's own read was made, inside its field.
READ_AT = "read_at"

#: Raised whenever what the field holds changes, so an older build's read is read again.
PAIR_READER = 1

#: The warnings a plan carries: pairs planned from held reads, and the store refused.
FROM_HELD = "sync-pair-reads-held"
UNREAD = "sync-pair-reads-unread"
UNKEPT = "sync-pair-reads-unkept"


#: R-2942. How long after a pair's last write its listing may still be from before
#: it: three times the two hours a read was measured stale (2026-12-22).
LATELY = timedelta(hours=6)


@dataclass(frozen=True, slots=True)
class Left:
    """What a pair's last write left on the account, written under :data:`LATELY` ago (R-2942)."""

    at: datetime
    #: The account playlist as the last whole sync recorded it, or as a write
    #: since that left its pair pending is known to have left it (R-2941).
    account: tuple[str, ...]
    #: A write since that stopped part way through its order, which that record is before.
    write: Any = None
    #: R-2995. What the last whole sync recorded there, where a write since recorded
    #: none, and what a write since put there and another took off (R-3026): any track
    #: that write took off is one of these.
    before: frozenset[str] = frozenset()
    #: R-3085. Whether a list in the order ``write``'s moves leave may still be from before them.
    old_end: bool = False

    def doubt(self, ids: Sequence[str]) -> int | None:
        """Where past its first track a listing of ``ids`` is not the playlist as that write left it, 0 for that track alone, else None."""
        if self.write is None:
            # A track listed twice is recorded once.
            same = tuple(dict.fromkeys(ids)) == self.account
            return None if same else first_difference(ids, self.account)
        there = set(self.write.start)
        if self.old_end and set(ids) == there and pair_stopped.may_be_from_before(self.write, ids):
            # R-3085. OLD FROM ITS START ALONE, the read from where the landed moves differ tells it.
            return first_difference(ids, self.write.ways[0])
        if set(ids) == there and pair_stopped.reached(self.write.start, self.write.target, ids):
            # Its moves may still be landing, which the plan judges by itself (U231).
            return None
        return next((at for at, one in enumerate(ids) if at and one not in there), 0)

    def opening_alone(self, ids: Sequence[str]) -> bool:
        """Whether a listing of ``ids`` is the playlist as that write left it but for its first track (R-2964)."""
        if self.write is None and not self.account and len(ids) == 1:
            # R-2995. NOTHING IS KNOWN LEFT, so the one track there may be from before
            # that write in place of one whose add was not known to have landed.
            return ids[0] in self.before
        members = self.account if self.write is None else self.write.start
        # R-3085. THE END OF ITS MOVES IS A PLAYLIST IT LEFT here, however old a list in it may be.
        return opening_alone(ids, replace(self, old_end=False).doubt, members)


def first_difference(ids: Sequence[str], expected: Sequence[str]) -> int | None:
    """Where two lists differ, one ending counted, or None when they are the same.

    The first place past the first track, since a read from there tells an old list
    and none tells a first track (R-2964); 0 when only that one differs.
    """
    if list(ids) == list(expected):
        return None
    pairs = enumerate(zip(ids, expected, strict=False))
    past = (at for at, (one, other) in pairs if at and one != other)
    ends = min(len(ids), len(expected))
    return next(past, ends if len(ids) != len(expected) else 0)


def opening_alone(
    ids: Sequence[str], doubt: Callable[[Sequence[str]], int | None], members: Sequence[str]
) -> bool:
    """Whether ``doubt`` would take ``ids`` with one of ``members`` in place of its first track (R-2964).

    A list it takes as it is is not one, nor is one a new track was put in front of:
    that leaves every other a place later, which a read from the second track tells
    from an old list.
    """
    rest = list(ids[1:])
    if not ids or doubt(ids) is None:
        return False
    # NEVER ONE LISTED FURTHER ON: a new first track beside the old one moved down,
    # or put in front of it, is a person's change, which a read from the second track tells.
    there = set(rest)
    return any(doubt([one, *rest]) is None for one in members if one not in there)


def lately(at: datetime | None, now: datetime | None = None) -> bool:
    """Whether a write made ``at`` is under :data:`LATELY` old; a moment that does not read is."""
    return at is None or (now or unavailable.now()) - at < LATELY


def hours_past(at: datetime | None) -> int:
    """How many whole hours ago a write made ``at`` was, 0 while it is :func:`lately` (R-3094)."""
    return 0 if lately(at) else int((unavailable.now() - at) / timedelta(hours=1))


def recorded_at(held: Any) -> Any:
    """When a sync last recorded what it left of this pair, as its record says it."""
    return (held.left_at or held.synced or None) if held is not None else None


def hours_since_write(reader: Any, target: Any, held: Any) -> int:
    """How many hours ago this pair was last written, 0 while that is :func:`lately` or not known (R-3140).

    A SYNC THAT STOPPED SINCE THE LAST ONE ON RECORD counts where it kept its order or a track it
    asked for. One that stopped at a removal alone kept neither, so it is not known here.
    """
    from cratekit.sync import pair_read

    stop = reader.stopped_write(target.account_id, held)
    moments = [pair_read.moment(recorded_at(held))]
    stops = [] if stop is None else [stop, *stop.stops]
    # AS OLD AS ITS LAST MOVE, where the record says when that was sent (R-3084).
    moments += [at for one in stops for at in (one.at, one.moving_at, one.sent_at)]
    moments += [one.at for one in reader.asked_rows(target.account_id, held)]
    return hours_past(max((at for at in moments if at is not None), default=None))


def known_gone(
    held: Any, one: pair_stopped.Asked, ids: Sequence[str], dates: Mapping[str, str]
) -> bool:
    """Whether a list of ``ids`` without ``one``, read again past its first track, is known to be from after its add (R-3067).

    A list read again past its first track says nothing of that place (R-2964), so an old list
    from before ``one`` was put there would read as right where it stands first. IT CANNOT
    STAND THERE, NOT MOVED, while a track the pair's last write left ahead of it is listed further
    on. NOR MAY THE LIST SHOW A TRACK THAT WRITE DID NOT LEAVE, but for one ``dates`` say was put
    there since: it is what the list from before a write that also took a track off shows. Six
    hours past that write no such list is served.

    A LIST OF ONE TRACK OR NONE is never known: the read past its first track finds nothing
    to hold it to, so one from between a person taking the track off and putting it back
    would read as right, however long ago that write was.
    """
    from cratekit.favorites import placeholders
    from cratekit.sync import pair_read

    if held.left is None or len(ids) < 2:
        return False
    at = pair_read.moment(held.left_at)
    at = one.at if at is None else max(at, one.at)
    if not lately(at):
        return True
    since = (placeholders.parse_hearted(dates.get(track)) for track in ids if track not in held.left)
    if any(moment is None or moment <= at for moment in since):
        return False
    ahead = held.left[: held.left.index(one.track)] if one.track in held.left else held.left
    return not set(ahead).isdisjoint(ids[1:])


def _doubted(held: Any, left: Left | None) -> Callable[[Sequence[str]], int | Iterable[int] | None] | None:
    """Where a listing of this pair is asked about again: as ``left`` says, and for each track R-3067 names."""
    ours = {one.track for one in pair_stopped.standing(pair_stopped.asked_beside(held.asked))} if held else set()
    if not ours:
        return left.doubt if left is not None else None

    def doubt(ids: Sequence[str]) -> int | Iterable[int] | None:
        if not ours <= set(ids):
            # THE PLACE AFTER THE LAST TOO, where an addition goes.
            return provider_listing.every_page(len(ids) + 1)
        return left.doubt(ids) if left is not None else None

    return doubt


def left_by(reader: Any, target: Any, held: Any) -> Left | None:
    """What this pair's last write left, or ``None`` when it has none on record or it is old."""
    from cratekit.sync import pair_read

    if held is None:
        return None
    write = reader.stopped_write(target.account_id, held)
    began = None if write is None else max(write.at, write.moving_at or write.at)
    if held.left is not None:
        # R-2941. A WRITE LEFT PENDING, OR WITH REKORDBOX SKIPPED, MOVED NEITHER THE
        # SNAPSHOT NOR ITS TIME, so the old list is what they say was left, and that
        # write would be planned again.
        at = pair_read.moment(held.left_at)
        if began is None or at is None or at >= began:
            if not lately(at):
                return None
            # R-3026. AND WHAT A WRITE SINCE ASKED FOR AND ANOTHER TOOK OFF, which no
            # snapshot held: a list of it alone is from between the two.
            before = pair_stopped.known_off(reader.asked_rows(target.account_id, held)).union(
                held.account or ()
            )
            return Left(at=at or unavailable.now(), account=held.left, before=before)
    if held.account is None:
        return None
    at = began or pair_read.moment(held.synced)
    if not lately(at):
        return None
    kept_off = set(held.kept_off)
    return Left(
        at=at or unavailable.now(),
        account=tuple(one for one in held.account if one not in kept_off),
        write=write,
        old_end=write is not None and _end_unsure(held, write),
    )


def _end_unsure(held: Any, write: Any) -> bool:
    """Whether the end of ``write``'s moves is not known to be where they left the account (R-3085).

    NOT ONCE A SYNC SINCE finished them and read them back (R-3041), nor :data:`LATELY` past
    the last of them, nor on a pair with no record to keep a reading on.
    """
    if held is None or not write.pending or not lately(write.sent_at):
        return False
    kept = held.order_left
    return kept is None or not (kept.finished and kept.finishing == write.run_id)


def maybe_old_end(held: Any, write: Any, ids: Sequence[str], put_anew: Collection[str] = ()) -> bool:
    """Whether ``ids``, shown as ``write``'s moves leave the account, may be from before them (R-3085).

    ``put_anew`` is :func:`pair_stopped.may_be_from_before`'s.
    """
    return _end_unsure(held, write) and pair_stopped.may_be_from_before(write, ids, put_anew)


def stored(readable: intake_cli.Readable) -> dict[str, Any] | None:
    """The read as the store holds it, or ``None`` when it is not whole enough to plan from later."""
    if (
        readable.short is not None
        or readable.unread
        or readable.window != provider_listing.WINDOW_AGREES
    ):
        return None
    return {
        "reader": PAIR_READER,
        "order": list(readable.order),
        "tracks": {str(ref): dict(track) for ref, track in readable.tracks.items()},
        "dates": dict(readable.dates),
    }


def _strings(raw: Any) -> bool:
    return isinstance(raw, list) and all(isinstance(one, str) for one in raw)


def readable_of(raw: Any) -> intake_cli.Readable | None:
    """The held field back as the listing a plan reads, or ``None`` when it does not hold together."""
    if not isinstance(raw, Mapping) or raw.get("reader") != PAIR_READER:
        return None
    order, tracks, dates = raw.get("order"), raw.get("tracks"), raw.get("dates")
    if not _strings(order) or len(set(order)) != len(order):
        return None
    if not isinstance(tracks, Mapping) or set(tracks) != set(order):
        return None
    if not all(
        isinstance(track, Mapping)
        and all(isinstance(key, str) for key in track)
        and track.get("ref") == ref
        for ref, track in tracks.items()
    ):
        return None
    if not isinstance(dates, Mapping) or not all(
        isinstance(ref, str) and ref in tracks and isinstance(when, str)
        for ref, when in dates.items()
    ):
        return None
    return intake_cli.Readable(
        # IN THE ORDER THE ACCOUNT LISTS THEM, as the reader froze them.
        tracks={ref: dict(tracks[ref]) for ref in order},
        short=None,
        unread={},
        order=tuple(order),
        dates=dict(dates),
    )


class PairReads:
    """The held reads one plan takes and keeps, opened once per plan."""

    def __init__(self, cfg: config.Config) -> None:
        self.store = removed_kept.SyncedReads(cfg)
        #: Each pair's read made now, waiting for its plan to finish.
        self.staged: dict[str, tuple[Any, intake_cli.Readable, datetime]] = {}
        #: The pairs planned from a held read, and the ones read and held now.
        self.taken: dict[str, None] = {}
        self.kept: dict[str, None] = {}

    def take(
        self, account_id: str, shown: Any, *, fresh: str = "", left: Left | None = None
    ) -> intake_cli.Readable | None:
        """The held read of ``account_id`` while the account says it stands, else ``None``.

        ``fresh`` is why the pair asks for a fresh read, empty when it does not.
        ``left`` is what a write lately left: a read held from before it that is not
        that is never taken, since the account's listing can lag the write too (R-2942).
        """
        from cratekit.sync import pair_read

        if fresh:
            return None
        mark = removed_kept.mark_of(shown)
        if mark is None or not mark.settled(unavailable.now()):
            # WRITTEN IN THE LAST HALF HOUR, whatever the hold says (U231).
            return None
        found = readable_of(self.store.held(account_id, shown, PAIR_KEY))
        if found is None or len(found.order) != mark.tracks:
            return None
        if left is not None and left.doubt(found.order) is not None:
            # THE FIELD'S OWN MOMENT: another verb's read renews the entry's (U1115).
            read_at = pair_read.moment(self.store.held(account_id, shown, PAIR_KEY).get(READ_AT))
            if read_at is None or read_at < left.at or left.opening_alone(found.order):
                return None
        self.taken[account_id] = None
        return found

    def stage(self, account_id: str, shown: Any, readable: intake_cli.Readable) -> None:
        """Keep a read made now aside, with when it was made, until its pair's plan finishes."""
        self.staged[account_id] = (shown, readable, unavailable.now())

    def keep(self, account_id: str) -> None:
        """Hold the read staged for a pair whose plan finished, when it is whole.

        JUDGED AT THE MOMENT IT WAS READ, never when the plan finished, so a
        read made minutes after a write is never held however long its pair's
        plan took.
        """
        shown, readable, read_at = self.staged.pop(account_id, (None, None, None))
        if readable is None:
            return
        pair = stored(readable)
        if pair is None:
            # NOT WHOLE ENOUGH TO PLAN FROM, so the store is left as it was.
            return
        name = str(getattr(shown, "name", "") or "")
        self.store.keep(
            account_id,
            shown,
            removed.whole_listing(account_id, name, readable),
            extra={PAIR_KEY: {**pair, READ_AT: read_at.isoformat()}},
            at=read_at,
        )
        if account_id in self.store.kept:
            self.kept[account_id] = None

    def flush(self) -> None:
        self.store.flush()

    def said(self, asked: int) -> tuple[tuple[str, str], ...]:
        """What the plan says of the store, each its code and message: the pairs taken from it, and a read or write refused."""
        found: list[tuple[str, str]] = []
        if self.taken:
            found.append((
                FROM_HELD,
                f"{len(self.taken)} of the {asked} paired account playlist(s) "
                f"were planned from a read held whole in the last "
                f"{removed_kept.MARKED_FOR.days} days, since the account lists each with "
                f"the count and the last updated stamp it listed then; a playlist written "
                f"since is read again",
            ))
        if self.store.unread:
            found.append((
                UNREAD,
                f"the reads held at {self.store.path.name} could not be used "
                f"({self.store.unread}), so every paired playlist was read again; "
                f"deleting it is safe",
            ))
        if self.store.unkept:
            found.append((
                UNKEPT,
                f"the reads this plan made could not be held at "
                f"{self.store.path.name} ({self.store.unkept}), so the next plan reads "
                f"them again",
            ))
        return tuple(found)


def let_go(cfg: config.Config, account_ids: Iterable[str]) -> str:
    """Let go of the held reads of account playlists the write's check proved moved (U1144).

    The next plan reads each from the account, so its digest names what the
    account holds now. Answers why the store could not be written, ``""`` when
    it was or there was nothing to let go.
    """
    gone = list(dict.fromkeys(account_ids))
    if not gone:
        return ""
    store = removed_kept.SyncedReads(cfg)
    for account_id in gone:
        store.drop(account_id)
    store.flush()
    return store.unkept


def fresh_needed(reader: Any, target: Any, held: Any, now: datetime | None = None) -> str:
    """Why this pair's account playlist is read now whatever is held, or ``""``."""
    from cratekit.sync import pair_read

    if held is None or target.new:
        return "it is not paired yet"
    if held.seen is not None or held.stop_seen is not None:
        return "an order's reading is kept on it"
    if reader.first_stop(target.account_id) is not None:
        return "a write stopped part way through its order"
    if held.left is not None:
        return "its last write recorded no snapshot"
    if held.synced:
        synced = pair_read.moment(held.synced)
        moment = now or unavailable.now()
        if synced is None or moment - synced < removed_kept.SETTLED:
            return "it was synced in the last half hour"
    return ""


def read(reader: Any, target: Any, held: Any) -> intake_cli.Readable:
    """The pair's account playlist: its held whole read while the account says it stands, else read now."""
    reads = reader.held_reads
    shown = reader.listed.get(target.account_id)
    left = left_by(reader, target, held)
    taken = reads.take(
        target.account_id, shown, fresh=fresh_needed(reader, target, held), left=left
    )
    if taken is not None:
        return taken
    found = intake_cli.list_playlist_readable(
        reader.found, target.account_id, current=True,
        doubt=_doubted(held, left),
    )
    reads.stage(target.account_id, shown, found)
    return found


__all__ = [
    "FROM_HELD", "LATELY", "Left", "PAIR_KEY", "PAIR_READER", "PairReads", "UNKEPT", "UNREAD", "fresh_needed",
    "hours_past", "hours_since_write", "known_gone", "lately", "left_by", "let_go", "maybe_old_end",
    "opening_alone", "read", "readable_of", "recorded_at", "stored",
]
