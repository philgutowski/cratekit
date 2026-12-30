"""What ``crate sync pair`` is asked and the words it plans in: the targets, the scopes, the step names and the clock (U130, U304)."""

from __future__ import annotations

import shlex
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from cratekit.core.cause import CratekitError, refuse
from cratekit.intake import cli as intake_cli
from cratekit.sync import pair_merge, pair_stopped, playlists
from cratekit.write import playlist_pair

_ORIGIN = ("sync.pair",)

REKORDBOX_GATE = "sync.pair.rekordbox"

ACCOUNT_GATE = "sync.pair.account"

APPLY = "apply"


#: The handler key an acquisition is queued under, the ``intake playlist`` job,
#: so it is acquired and landed exactly as a playlist run by hand.
INTAKE_HANDLER = "intake.playlist"


#: The ``source_id`` every job this verb queues carries, so a later sync finds
#: the tracks it already queued for a pair and does not queue them again.
PAIR_SOURCE = "playlist-pair"


#: The two halves of a key, so a track the account carries and a rekordbox row
#: it does not are never one key by accident.
REMOTE = "r:"

ROW = "c:"


#: What an unmatched row is said to be when the account gave no reason.
NO_MATCH = "the account has no track this row's ISRC names"


#: What a row with no ISRC anywhere is said to be; the account is not asked,
#: since the row has nothing it could match on.
NO_ISRC = "the row carries no ISRC, in the database or in its file"


#: R-3384. What a file left in rekordbox when its track was taken off the account is said to be.
FILE_LEFT = (
    "its track was taken off the account, and this file of it stays here alone; put the track there again, "
    "or take this file out and put it in again, to have it on both"
)


#: The warning codes the answer carries.
UNMATCHED = "sync-pair-unmatched"

AWAITING = "sync-pair-awaiting"


#: R-1385. How an awaited track an earlier pair of the same plan is to queue
#: is named: no job holds it until that pair's rekordbox side is applied.
QUEUED_HERE = "to be queued by this sync for"

AMBIGUOUS = "sync-pair-ambiguous"

WITHHELD = "sync-pair-withheld"

SKIPPED = "sync-pair-skipped"

NOTHING = "sync-pair-nothing"

LEFT_OUT = "sync-pair-left-out"

#: U1115. A plan the call ceiling or the hour stopped part way, gated over the pairs it read whole.
PLAN_STOPPED = "sync-pair-plan-stopped"


#: U226. The refusal of a pair whose account window read disagrees with its
#: partial unpaged read, so neither is the playlist as it stands. R-2926. Of one
#: whose reads agree on tracks from before a recent change as well.
LAGGING = "sync-pair-account-lagging"


#: U231. The refusal of a pair whose account order was sent and not yet read
#: back by two readings that agree, held whole for this run.
SETTLING = "sync-pair-account-settling"


#: U231. Pairs whose order this run sent and the provider does not yet serve.
PENDING = "sync-pair-order-pending"

#: R-2941. Pairs holding an added track the provider's answer did not name and its
#: read back, served from before the add, does not say.
UNCONFIRMED = "sync-pair-add-unconfirmed"

WRITTEN = "sync-pair-written"

#: U1145. A stop at the account gate with the rekordbox half approved: nothing
#: is written until that gate is answered, and ``skip`` writes rekordbox alone.
UNWRITTEN = "sync-pair-unwritten"


#: A custom playlist twin's pair forgotten because its account playlist is gone (U149).
UNPAIRED = "sync-pair-twin-unpaired"


#: R-1264. Account tracks listed with no title or no artist, kept by their id.
UNREAD = "sync-pair-unread"


#: U221. A twin's tracks held for the author's choice, counted per twin.
ON_HOLD = "sync-pair-on-hold"


#: U225. Pairs a fresh sync plans as finishing a write stopped part way
#: through its order, each named with the run that stopped.
FINISHING = "sync-pair-finishing"


#: U225. Runs' steps a plan could not read, so a stopped write in them was
#: not looked for.
STOPPED_UNREAD = "sync-pair-stopped-unread"


#: R-1383. Account tracks the library lacks that an unreadable landing record
#: may have brought in, held and never queued until it reads.
LANDING_UNREAD = "sync-pair-landing-unread"


#: R-3304. Account tracks whose landed file is in the library and whose row the
#: database no longer holds, each named with the command that lands it again.
LANDING_UNDONE = "sync-pair-landing-undone"


#: U221. The gate's item for one of them.
ON_HOLD_ACTION = "on-hold"


#: R-1383. The gate's item for one of them.
LANDING_UNREAD_ACTION = "landing-unread"


#: R-3304. The gate's item for one of them, its reason the command.
LANDING_UNDONE_ACTION = "landing-undone"


#: U1112. Account tracks the service replaced with another release of the
#: same recording, kept in rekordbox and relinked to the new release, and the
#: gate's item for each.
RELINKED = "sync-pair-relinked"
RELINKED_ACTION = "relinked"


#: U1112. Account tracks gone from the playlist that the catalogue no longer
#: offers, or whose offer it could not tell, kept in rekordbox, and the
#: gate's item for each.
WITHDRAWN = "sync-pair-withdrawn"
WITHDRAWN_ACTION = "withdrawn"


#: U1112. Why a gone track was kept, as its item and warning say.
NOT_OFFERED = "the catalogue no longer offers it, so the service withdrew it"
OFFER_UNTOLD = "the catalogue could not tell whether it still offers it, so it is kept"
KEPT_BEFORE = (
    "kept since an earlier sync, which found the service withdrew it or put another "
    "release in its place, so it is not asked again"
)


#: The refusals about one pair's own playlists, which a sync of every pair
#: names and passes over. An unusable account listing is one (R-1264).
PER_PAIR_REASONS = frozenset(
    {
        "sync-pair-unknown",
        "sync-pair-out-of-scope",
        "intake-list-unusable",
        # U226. Its account playlist's window read lags its unpaged read.
        LAGGING,
        # U231. Its account order was sent and is not yet read as landed.
        SETTLING,
    }
)


#: U202. The refusals one account playlist brought from a synced folder may
#: raise about itself, which list it rather than refuse the sync.
BROUGHT_REASONS = PER_PAIR_REASONS | frozenset(
    {"label-playlist-unreadable", "intake-list-unusable"}
)


#: The item states an intake job's report gives a track the library holds.
OWNED_STATE = "owned"


#: U198. What a pair whose account side is still to be made is named by on
#: the gate, before the rekordbox playlist's identifier.
NEW = "new:"


#: U198. A discovered playlist left out and named, and a made pair unpaired.
NOT_DISCOVERED = "sync-pair-not-discovered"

RELEASED = "sync-pair-released"

#: U1220. A made pair unpaired since a restored database lacks its playlist, to be made again.
MADE_AGAIN = "sync-pair-made-again"


#: U202. Account playlists in a synced folder not made in rekordbox, and the
#: calls between an addition and a removal, by time and with a time unknown.
NOT_BROUGHT = "sync-pair-not-brought"

LATER_CHANGE = "sync-pair-later-change"

TIME_UNKNOWN = "sync-pair-time-unknown"


#: U198. What becomes of the account root folder a discovered playlist goes in.
FOLDER_CREATE = "create"

FOLDER_REUSE = "reuse"

FOLDER_ADOPT = "adopt"



def remote_key(remote_id: str) -> str:
    return REMOTE + str(remote_id)



def row_key(content_id: str) -> str:
    return ROW + str(content_id)



def remote_of(key: str) -> str:
    return key[len(REMOTE) :] if key.startswith(REMOTE) else ""



# ---------------------------------------------------------------------------
# What is asked
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Target:
    """One pair a sync was asked for, and whether it is marked yet."""

    account_id: str
    rekordbox_id: str
    marked: bool
    #: U198. A discovered pair's account root folder and title, while
    #: ``account_id`` is empty until the account gate makes it.
    folder: str = ""
    title: str = ""

    @property
    def new(self) -> bool:
        """Whether the account side is still to be made."""
        return not self.account_id

    @property
    def rekordbox_new(self) -> bool:
        """Whether the rekordbox side is still to be made (U202)."""
        return not self.rekordbox_id

    @property
    def key(self) -> str:
        """What the gate names this pair by: its account playlist, or the rekordbox one."""
        return self.account_id or f"{NEW}{self.rekordbox_id}"



def _unknown(message: str, *, steps: Sequence[str], **detail: Any) -> CratekitError:
    return refuse(
        "sync-pair-unknown", message, steps=tuple(steps), origin=_ORIGIN, detail=dict(detail)
    )



def _lagging(account_id: str, name: str) -> CratekitError:
    """The pair held whole for this run, its account side served out of step (U226).

    HELD WHOLE, NOT ITS ORDER ALONE, since a lagging window shows old
    membership too and a track just taken off would be put back.
    """
    return refuse(
        LAGGING,
        f"the account playlist {name or account_id} reads one way through its pages "
        f"and another through the provider's unpaged read, which is not the whole "
        f"playlist, so it may lag a recent change; the pair was not synced this run",
        steps=(
            "wait a few minutes for the provider to serve the playlist as it "
            "stands, then sync the pair again",
        ),
        origin=_ORIGIN,
        detail={"account_id": account_id, "problem": "window-lags"},
    )



def _retry(target: Target) -> str:
    """The command that tries a pair left out again."""
    retry = ["crate", "sync", "pair"]
    if target.rekordbox_id:
        retry.append(target.account_id)
        if not target.marked:
            retry += ["--rekordbox", target.rekordbox_id]
    return shlex.join(retry)



def _opening_unsure(target: Target, name: str) -> CratekitError:
    """The pair held whole for this run, its account list its last sync's but for the first track (R-2964).

    Held as :func:`_served_stale` holds a pair, NEVER SAID TO BE OLD: a person's own
    swap of that track reads the same.
    """
    command = _retry(target)
    return refuse(
        LAGGING,
        f"the account playlist {name or target.account_id} was synced lately and served "
        f"another first track than that sync left, every other track the same, which is "
        f"either an old read or a change made on the account since, and nothing it serves "
        f"tells which; the pair was not synced this run and nothing was recorded for it, "
        f"and {command} tries it again in a few minutes. A change made on the account "
        f"syncs once six hours have passed since that sync",
        steps=(
            f"wait a few minutes for the provider to serve the playlist as it stands, "
            f"then run {command}; if you changed its first track on the account "
            f"yourself, run it once six hours have passed since its last sync",
        ),
        origin=_ORIGIN,
        detail={"account_id": target.account_id, "problem": "opening-track-unsure"},
    )



def _own_add_unsure(target: Target, name: str) -> CratekitError:
    """The pair held whole for this run, a track its own sync put on the account lately not listed there (R-3093).

    Held as :func:`_opening_unsure` holds a pair, and NEVER SAID TO BE TAKEN OFF: the list from
    before that add, served again, reads the same where a person moved the track first.
    """
    command = _retry(target)
    return refuse(
        LAGGING,
        f"the account playlist {name or target.account_id} was served without a track this "
        f"pair's own sync put there under six hours ago, which is either an old read or that "
        f"track taken off on the account since, and nothing it serves tells which, so the pair "
        f"waits for the account's list for up to six hours after that sync; nothing was written "
        f"or recorded for it and nothing is lost, and {command} tries it again in a few minutes. "
        f"A track taken off on the account leaves rekordbox once those six hours have passed, "
        f"while two tracks or more are left there",
        steps=(
            f"wait a few minutes for the provider to serve the playlist as it stands, "
            f"then run {command}; if you took the track off on the account yourself, run it "
            f"once six hours have passed since that sync",
        ),
        origin=_ORIGIN,
        detail={"account_id": target.account_id, "problem": "own-add-unsure"},
    )



def _synced_said(hours: int) -> str:
    """When the pair was last synced, as a sentence over a list served old opens: ``hours`` ago, 0 inside six (R-3094).

    ON RECORD, since a sync that skips a side and changes nothing on the account records no moment.
    """
    return f"its last sync on record was {hours} hours ago and it" if hours else "it was synced lately and"



def _served_stale(target: Target, name: str, short: Any, listed: int = 0, hours: int = 0) -> CratekitError:
    """The pair held whole for this run, its account side served from before a change (R-2926).

    ``short`` is its shortfall, or None for a listing of ``listed`` tracks that is
    as long as its count or longer (R-2942), whose pair was last synced ``hours`` ago,
    0 inside six (R-3140).

    NEVER CALLED WITHHELD: a read from further on does not agree with the listing. Held as :func:`_lagging` holds a pair, so an order still owed
    stays owed. The message names the retry, since a sync of every pair shows
    the message alone.
    """
    command = _retry(target)
    served = (
        f"declares {short.declared} track(s) and served {short.listed}"
        if short is not None
        else f"{f'was served stale: {_synced_said(hours)}' if hours else 'was synced lately and'} "
        f"served {listed} track(s) other than that sync left"
    )
    return refuse(
        LAGGING,
        f"the account playlist {name or target.account_id} {served}, and a read from "
        f"further on does not agree with them, so what it served is from before a recent change; the "
        f"pair was not synced this run and nothing was recorded for it, and {command} "
        f"tries it again in a few minutes",
        steps=(
            f"wait a few minutes for the provider to serve the playlist as it stands, "
            f"then run {command}",
        ),
        origin=_ORIGIN,
        detail={
            "account_id": target.account_id,
            "problem": "read-stale",
            **({"declared": short.declared} if short is not None else {}),
            "listed": short.listed if short is not None else listed,
        },
    )



def _settling(
    account_id: str,
    name: str,
    run_id: str,
    *,
    lag: bool,
    write: pair_stopped.StoppedWrite | None = None,
    at: int = 0,
) -> CratekitError:
    """The pair held whole for this run, its account order sent and not yet read as landed (U231).

    HELD WHOLE, as a lagging pair is, since a reading that lags the moves may
    lag membership too. ``lag`` says the readings agree on an order ``at``
    moves along ``write``'s way, short of where the moves leave it, and the
    message names why (R-1394).
    """
    after = (
        "a read that lags them serves that, and so would a reorder by hand back onto "
        "their way, which leaves the pair held until the playlist is moved off it in "
        "the provider's player or the pair is released"
    )
    total = len(pair_stopped.front_moves(write.start, write.target)) if write else 0
    if not lag:
        said = (
            f"run {run_id}'s write sent its order's moves and no two readings of the "
            f"playlist since agree on where they left it"
        )
    elif write is None or write.moved:
        said = (
            f"every move run {run_id}'s write sent was accepted, and the playlist still "
            f"reads as one of the orders on their way, short of the order they leave: "
            f"{after}"
        )
    elif at < write.landed:
        said = (
            f"the provider accepted {write.landed} of the {total} moves run {run_id}'s "
            f"write sent before it stopped, and the playlist still reads as an order "
            f"from before the last of them: {after}"
        )
    elif write.sent - write.landed == 1:
        said = (
            f"run {run_id}'s write stopped while move {write.sent} of its {total} was "
            f"being sent, so whether it landed is not known, and the playlist still reads "
            f"as the order before it: moved again from that, the rest would land on the "
            f"wrong tracks if it did, so the pair is held until the provider serves that "
            f"move landed, the playlist is moved off their way in the provider's player, "
            f"or the pair is released"
        )
    else:
        said = (
            f"run {run_id}'s write stopped part way through its {total} moves and "
            f"recorded no count of how many landed, so the playlist's reading on their "
            f"way may lag them: moved again from it, the rest would land on the wrong "
            f"tracks, so the pair is held until the provider serves the order they "
            f"leave, the playlist is moved off their way in the provider's player, or "
            f"the pair is released"
        )
    return refuse(
        SETTLING,
        f"the account playlist {name or account_id}'s order is pending: {said}; the "
        f"pair was not synced this run, and nothing is moved again until the provider "
        f"serves it",
        steps=(
            "sync the pair again in a few minutes, once the provider serves the "
            "playlist as it stands",
        ),
        origin=_ORIGIN,
        detail={
            "account_id": account_id,
            "run_id": run_id,
            "problem": "order-pending",
            **({"landed": write.landed, "sent": write.sent, "moves": total} if write else {}),
        },
    )



def _out_of_scope(message: str, **detail: Any) -> CratekitError:
    return refuse(
        "sync-pair-out-of-scope",
        message,
        steps=("pair one of your own account playlists with a rekordbox playlist you made",),
        origin=_ORIGIN,
        detail=dict(detail),
    )



def targets(
    store, account_id: str | None, rekordbox_id: str | None
) -> tuple[Target, ...]:
    """The pairs this invocation syncs, refused when the arguments name none."""
    held = store.all()
    if not account_id:
        if rekordbox_id:
            raise _unknown(
                "a rekordbox playlist was named with no account playlist to pair it "
                "with, so nothing was synced",
                steps=("name the account playlist before --rekordbox",),
                rekordbox_id=str(rekordbox_id),
            )
        return tuple(
            Target(pair.account_id, pair.rekordbox_id, True)
            for _key, pair in sorted(held.items())
        )
    account_id = str(account_id).strip()
    if intake_cli.is_favorites(account_id):
        raise _out_of_scope(
            "the account's hearts are not a playlist a pair may hold, so nothing was "
            "synced",
            account_id=account_id,
        )
    pair = held.get(account_id)
    if pair is not None:
        if rekordbox_id and str(rekordbox_id) != pair.rekordbox_id:
            from cratekit.modules.outbound import pairs

            raise pairs.conflict(account_id, str(rekordbox_id), pair)
        return (Target(account_id, pair.rekordbox_id, True),)
    if not rekordbox_id:
        raise _unknown(
            f"the account playlist {account_id} is not paired with a rekordbox "
            f"playlist, so there is nothing to sync it with",
            steps=(
                f"pair it first with crate sync pair {account_id} --rekordbox "
                f"PLAYLIST_ID",
            ),
            account_id=account_id,
        )
    for other in held.values():
        if other.rekordbox_id == str(rekordbox_id):
            from cratekit.modules.outbound import pairs

            raise pairs.conflict(account_id, str(rekordbox_id), other)
    return (Target(account_id, str(rekordbox_id), False),)



# ---------------------------------------------------------------------------
# The plan
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Named:
    """One track as a person reads it on the gate."""

    key: str
    artist: str
    title: str
    remote_id: str = ""
    content_id: str = ""
    reason: str = ""

    def shown(self) -> dict[str, str]:
        block = {"artist": self.artist, "title": self.title}
        if self.remote_id:
            block["remote_id"] = self.remote_id
        if self.content_id:
            block["content_id"] = self.content_id
        if self.reason:
            block["reason"] = self.reason
        return block



@dataclass(frozen=True, slots=True)
class Relinked:
    """One rekordbox row kept for a release the service put in another's place (U1112).

    ``named`` is the row, under the new release's ``remote_id``; ``was`` is
    every release of it the last sync held that the account no longer lists.
    ``kept_off`` (R-2648) says the new release relinks another row of the same
    recording, since one release stands for one row: this row is kept as a
    withdrawn one is, ``was`` held in the recorded base and kept off.
    """

    named: Named
    was: tuple[str, ...]
    kept_off: bool = False


@dataclass(frozen=True, slots=True)
class UnreadMove:
    """What a plan judges a move on the account of a track it cannot read by (R-3111).

    Held with a plan rekordbox's order leads, so the check before the write asks of a list
    read later what the plan asked of its own.
    """

    #: The keys of the unread tracks that have a row, and those of them a move of counts for.
    unread: frozenset[str]
    counting: frozenset[str]
    #: The keys of the account tracks that read.
    reads: frozenset[str]
    #: The account tracks past syncs linked, those of the unread and of the owed ones (R-3070) that
    #: are their row's track and no other's, and the rekordbox playlist's content ids.
    linked: frozenset[str]
    certain: frozenset[str]
    standing: frozenset[str]
    #: The key of the track each row of the rekordbox playlist is read as.
    matched: dict[str, str]
    #: The keys a plan's merge is told nothing of: those not read, and those the service took off.
    unseen: frozenset[str]
    #: The key of each account track read as another's, and the account track each row is.
    aliased: dict[str, str]
    canon: dict[str, str]
    #: R-3113. Each row put in for another its track's link still names, with the key it is read as
    #: and that other row, or the one there now where this one is gone (R-3196).
    put_in: dict[str, tuple[str, str]] = field(default_factory=dict)


@dataclass
class PairPlan:
    """One pair's sync, decided: the merge, and what each side and the queue are asked."""

    target: Target
    name: str
    rekordbox_name: str
    first: bool
    merged: pair_merge.Merged
    account_now: tuple[str, ...]
    rekordbox_before: tuple[tuple[str, str], ...]
    change: playlist_pair.Change
    account_adds: tuple[str, ...] = ()
    account_removes: tuple[str, ...] = ()
    account_order: tuple[str, ...] | None = None
    #: R-3131. The order the account is given instead where rekordbox is skipped, whose sync adds
    #: a row last there and keeps the place it is owed (R-3081).
    order_skipping: tuple[str, ...] | None = None
    #: R-3131. Whether ``account_order`` puts a row this write adds before a track not read there.
    adds_before: bool = False
    #: R-3131. The account tracks this write's order, or one before it, put just before one not read.
    put_before: tuple[str, ...] = ()
    #: Rekordbox rows the account has no track for, named with the reason.
    unmatched: tuple[Named, ...] = ()
    #: Account tracks the library lacks, by remote id, as the intake job freezes them.
    acquire: dict[str, dict[str, Any]] = field(default_factory=dict)
    #: Account tracks already queued by this pair, another pair's job or an
    #: earlier pair of this plan (R-1385).
    awaiting: tuple[Named, ...] = ()
    #: U221. Missing tracks a twin holds for the author's choice, never queued
    #: until ``sync release``.
    on_hold: tuple[Named, ...] = ()
    #: R-1383. Missing tracks with an ISRC, held while an unreadable landing
    #: record may have brought them in.
    landing_unread: tuple[Named, ...] = ()
    #: R-3304. Missing tracks whose landed file is still in the library with no
    #: row, never queued, the reason of each the command that lands it again.
    landing_undone: tuple[Named, ...] = ()
    #: Account tracks two live library rows carry, so no row is chosen.
    ambiguous: tuple[Named, ...] = ()
    #: U208. Rekordbox rows matched as one of several releases that all agree.
    tied: tuple[Named, ...] = ()
    #: U208. Account tracks read as another release's key, by remote id.
    siblings: dict[str, Named] = field(default_factory=dict)
    #: Links this plan made, remote id to content id.
    links: dict[str, str] = field(default_factory=dict)
    #: Every key's words, for the screen.
    names: dict[str, Named] = field(default_factory=dict)
    #: Remote id to content id for every key the plan resolved.
    content_of: dict[str, str] = field(default_factory=dict)
    #: R-3407. The content id at the place of a key in the order, where it is not the one the key is read as.
    stands_at: dict[str, str] = field(default_factory=dict)
    #: R-3195. The rows of the playlist read as each account track's now, by remote id, the one its
    #: link names among them whether or not it stands there; and the UUID of each of those rows.
    rows_for: dict[str, tuple[str, ...]] = field(default_factory=dict)
    row_marks: dict[str, str] = field(default_factory=dict)
    #: R-3320. Of those rows, each put in for the one its track's link names, surely that track's.
    rows_put_in: dict[str, str] = field(default_factory=dict)
    #: R-3384. The memberships this sync leaves in rekordbox with their track off the account, by
    #: that track, each with its file's ISRC.
    files_left: dict[str, dict[str, str]] = field(default_factory=dict)
    #: R-3195. The account tracks this sync can say a person took off the account: gone from a list
    #: served whole, a row here read as the track, and the service saying it offers it still.
    person_took: tuple[str, ...] = ()
    #: ``ListingShortfall.block()`` when the account listing was short.
    withheld: dict[str, int] | None = None
    #: R-1264. Unread account tracks in listing order, named with what they lack.
    unread: tuple[Named, ...] = ()
    #: U198. Where the account side is made, for a pair whose account side is new.
    place: Place | None = None
    #: U202. Where a new rekordbox side is made, a ``pair_discover.Home``.
    home: Any = None
    #: U202. Each listed track's account added date, ISO text by remote id.
    account_dates: dict[str, str] = field(default_factory=dict)
    #: U225. Every id the account listed, in order, which the write starts from.
    account_before: tuple[str, ...] = ()
    #: R-3038. The same whether or not anything is written there.
    account_listed: tuple[str, ...] = ()
    #: R-3281. When that list was asked for, whatever stands behind the pair, empty in a plan held from before.
    read_at: str = ""
    #: R-3281. Each row a sync took out of rekordbox whose track another row is now, with that row.
    rows_out_as_another: Mapping[str, str] = field(default_factory=dict)
    #: R-3084. When that list was asked for, where a write stopped among its moves, so it was read
    #: then and is no held one; and when the last move of any such write was sent, empty where none
    #: was and None where one does not say.
    listed_at: str = ""
    stops_sent_at: str | None = ""
    #: R-3044. Whether a later plan tells who changed the order from what this write leaves
    #: on each side: the account's order is written, and a sync has recorded the pair.
    order_judged: bool = False
    #: R-3126. The order of the ``pairs.OrderLeft`` in the kept one's ``before`` this plan is
    #: judged from, the account being read in it, or empty where it is judged from the kept one.
    stood_before: tuple[str, ...] = ()
    #: R-3049. The orders a stopped write's own moves can have left the account in, empty where
    #: a sync since kept an order; and the one a stopped write began from.
    stop_ways: tuple[tuple[str, ...], ...] = ()
    #: R-3124. Those of a stop after another, said still where each sync since kept only a list's.
    stop_left: tuple[tuple[str, ...], ...] = ()
    stop_began: tuple[str, ...] = ()
    #: R-3085. Each way the account's order is known to have gone before this write, a list from
    #: which the provider may serve again, with when a snapshot let go of it, "" for one since.
    ways_gone: tuple[tuple[str, tuple[tuple[str, ...], tuple[str, ...]]], ...] = ()
    #: U225. The run whose stopped order this plan finishes, or empty; and
    #: whether the account stood where its moves left it, so the order was finished.
    finishing: str = ""
    finishing_order: bool = False
    #: R-3121. The side whose order that finish is of, where the account leads it only for a
    #: track moved on Tidal since; empty where the merge's own leader says it.
    finish_led: str = ""
    #: U234. Whether the account stood off that write's path, read as the
    #: provider's partial state; whether settled readings since show it
    #: reordered, so it leads; and whether the plan merged against what the
    #: write left.
    finishing_off_path: bool = False
    reordered_since_stop: bool = False
    finishing_folded: bool = False
    #: R-3025. The earlier stopped run that wrote rekordbox where that one skipped it,
    #: so what it left there is what the plan merged against, or empty.
    finishing_over: str = ""
    #: U234. Whether that write sent no move, so an order off its path is the person's, or
    #: one of its own adds moved since (R-3076).
    stop_moved_nothing: bool = False
    #: R-3038. Whether a sync since, one side of it skipped or itself stopped (R-3044), took
    #: an order other than that write's, so each side is read against what that sync left.
    stop_passed: bool = False
    #: R-3041. Whether that is because a sync since finished that write's moves and read
    #: them back, so its order is over though it stands until the snapshot passes it.
    stop_finished: bool = False
    #: R-3060. The way the moves of each stop since the snapshot went, in turn: where they
    #: began, where they were going, how many may have been sent, and whether that is later
    #: than the order last kept on this pair, which a stop keeps too.
    stop_went: tuple[tuple[tuple[str, ...], tuple[str, ...], int, bool], ...] = ()
    #: R-1446. Whether only unread tracks moved since the stop, so the order
    #: was finished with each moved one kept where the person put it.
    stop_unread_moved: bool = False
    #: R-1446. Whether an unread track nobody moved is placed by the write's target.
    stop_unread_others: bool = False
    #: R-1446. Whether that write sent no move, so the account was read against
    #: where it began.
    stop_unread_unsent: bool = False
    #: R-3137. The unread tracks the order this plan sends has where the stopped one was taking
    #: them, never where the account lists them.
    unread_finished: tuple[str, ...] = ()
    #: U231. Whether a new account order goes unkept, its rekordbox playlist
    #: being outside GIG READY.
    order_unkept: bool = False
    #: R-3043. The unread account tracks whose rows go where the account lists them, its order leading,
    #: or where the stopped order this plan finishes has them (R-3052).
    unread_placed: tuple[str, ...] = ()
    #: R-3081. Whether a row a sync that skipped a side added behind one of those on the account
    #: goes before it on both sides, where it was put in rekordbox.
    unread_behind: bool = False
    #: R-3080, R-3106. The unread account tracks whose rows keep rekordbox's place and have none in the
    #: account's order, or in the stopped one this plan finishes (R-3107): each goes behind the row before
    #: it in rekordbox, and the gate names it.
    unread_unplaced: tuple[Named, ...] = ()
    #: R-3072. Those the service withdrew and lists again, unmoved, whose rows stay where rekordbox has them.
    unread_held: tuple[str, ...] = ()
    #: R-3099. The same, a short listing's among them, and those that read since a sync that skipped
    #: a side left them so, which another that skips one says again (``pairs.OrderLeft.returned``).
    #: R-3151. And those withdrawn that it does not list now, which are to stay so once it does.
    #: Those of ``places_kept`` too (R-3114), which nobody withdrew.
    rows_held: tuple[str, ...] = ()
    #: R-3114. The account tracks that read since a sync that skipped a side, whose rows keep their
    #: place in rekordbox, still owed to the account, whose order is written to match.
    places_kept: tuple[str, ...] = ()
    #: R-3114. Those of ``places_kept`` that stand elsewhere on the account, whose order is written for them.
    places_sent: tuple[str, ...] = ()
    #: R-3072. Those the record goes on saying nobody has placed since the service listed them again.
    returned: tuple[str, ...] = ()
    #: R-3052. The order rekordbox's rows are taken to, by the account track that places each,
    #: where the account's order leads; None where it does not, or was served short.
    row_order: tuple[str, ...] | None = None
    #: R-3053. The rows no track that reads names whose place in rekordbox the account was owed
    #: when this was planned, which a write that skips a side says again; None where not known.
    rekordbox_owed: tuple[str, ...] | None = None
    #: R-3054. Whether a person moved one with a row here on the account since it was last left in order.
    unread_reordered: bool = False
    #: R-3111. What a move of one after this plan is judged by, where rekordbox's order leads it.
    unread_move: UnreadMove | None = None
    #: U1112. Rows kept for a release the service swapped in for the one held.
    relinked: tuple[Relinked, ...] = ()
    #: U1112. Rows kept for an account track gone from the playlist that the
    #: catalogue no longer offers, or could not tell, or that an earlier sync
    #: kept so; each id stays in the recorded base and is recorded kept off,
    #: so no later sync offers it back or asks about it again.
    withdrawn: tuple[Named, ...] = ()
    #: R-3026, R-3057. The ``account_removes`` a write since the snapshot put there itself,
    #: taken off in rekordbox since, so no write is known to have taken them off.
    own_adds_off: tuple[str, ...] = ()
    #: R-3067. The rows ``change`` takes out whose tracks a write since the snapshot put on the
    #: account itself, taken off there since.
    taken_off_there: tuple[str, ...] = ()
    #: R-3035. Tracks a write asked for under six hours ago and never knew to have landed,
    #: taken off in rekordbox since and not listed, so this list may be from before that add.
    own_adds_awaited: tuple[str, ...] = ()
    #: R-3040. The same tracks where the pair does not wait, by remote id, each as the write
    #: kept it, which the snapshot keeps beside it.
    own_adds_kept: dict[str, dict[str, str]] = field(default_factory=dict)
    #: U1095. Each membership the rekordbox playlist held that the write moves,
    #: ``(membership id, place now, place after)``, read with the plan
    #: (:func:`cratekit.write.playlist_pair.held_moves`), so a later command
    #: of the run counts the changes the first command counted.
    held_moves: tuple[tuple[str, int, int], ...] = ()
    #: U1238. Why a twin cannot take its account playlist's new name; the name it carries that
    #: the pair keeps as a person's; and the one it would have had, said once.
    name_refused: str = ""
    name_own: str = ""
    name_kept: str = ""
    #: The account name a rename an earlier command noted left the twin with, ``""`` where that
    #: rename never landed, None where none was noted. Or the name an older database brought back,
    #: with ``name_state`` (R-3336).
    name_landed: str | None = None
    #: R-3336. The state of the twin's row where an older database brought its name back, which the
    #: pair keeps beside the name and a rename holds the row to, or empty.
    name_state: str = ""

    @property
    def kept_off(self) -> tuple[str, ...]:
        """The account ids the record keeps though the account no longer lists them (U1112).

        A row relinked to a release another row took keeps its gone releases
        so too (R-2648).
        """
        return tuple(
            dict.fromkeys(
                (
                    *(named.remote_id for named in self.withdrawn),
                    *(one for kept in self.relinked if kept.kept_off for one in kept.was),
                )
            )
        )

    @property
    def newly_withdrawn(self) -> tuple[Named, ...]:
        """The withdrawn rows this sync found, not those an earlier sync kept (U1112)."""
        return tuple(named for named in self.withdrawn if named.reason != KEPT_BEFORE)

    @property
    def over_sent_moves(self) -> bool:
        """Whether a stopped write's order still stands behind this plan, whose moves an old list may be from before (R-3041)."""
        return self.finishing_order or self.stop_finished

    @property
    def account_writes(self) -> bool:
        return bool(self.account_adds or self.account_removes or self.account_order)

    @property
    def rekordbox_writes(self) -> bool:
        return bool(self.change.rename) or not self.change.empty

    def identity(self) -> dict[str, Any]:
        """What the gate's digest covers for this pair. Identifiers only, no path."""
        return {
            "account_id": self.target.account_id,
            "rekordbox_id": self.target.rekordbox_id,
            "marked": self.target.marked,
            "account_now": list(self.account_now),
            "rekordbox_before": [list(one) for one in self.rekordbox_before],
            "rekordbox_adds": list(self.change.adds),
            "rekordbox_removes": list(self.change.removes),
            "rekordbox_order": list(self.change.order),
            "account_adds": list(self.account_adds),
            "account_removes": list(self.account_removes),
            "account_order": list(self.account_order or ()),
            "acquire": sorted(self.acquire),
            # U198, ONLY FOR A NEW ONE, so a marked pair digests as it did.
            **({"place": self.place.identity()} if self.place is not None else {}),
            # U202, the same for a pair whose rekordbox side is new.
            **({"home": self.home.identity()} if self.home is not None else {}),
            # R-1264, ONLY WHEN ANY, so a pair served whole digests as it did.
            **(
                {"unread": [named.remote_id for named in self.unread]} if self.unread else {}
            ),
            # U221, ONLY WHEN ANY, so a pair holding nothing digests as it did.
            **(
                {"on_hold": sorted(named.remote_id for named in self.on_hold)}
                if self.on_hold
                else {}
            ),
            # R-1383, ONLY WHEN ANY, so a plan reading every record digests as it did.
            **(
                {"landing_unread": sorted(named.remote_id for named in self.landing_unread)}
                if self.landing_unread
                else {}
            ),
            # U225, ONLY WHEN ONE, so a pair no stopped write left digests as it did.
            **({"finishing": self.finishing} if self.finishing else {}),
            # U231, ONLY WHEN SO, so a pair that keeps its order digests as it did.
            **({"order_unkept": True} if self.order_unkept else {}),
            # U1112, ONLY WHEN ANY, so a pair the service changed nothing on
            # digests as it did.
            **(
                {
                    "relinked": [
                        # R-2648. A row kept beside another's relink is marked,
                        # so a plan that keeps it digests apart from one that does not.
                        [one.named.remote_id, *one.was, *(["kept off"] if one.kept_off else [])]
                        for one in self.relinked
                    ]
                }
                if self.relinked
                else {}
            ),
            **(
                {"withdrawn": sorted(named.remote_id for named in self.withdrawn)}
                if self.withdrawn
                else {}
            ),
            # U1095, ONLY WHEN ANY, so a write that moves no held row digests as it did.
            **(
                {"held_moves": [list(one) for one in self.held_moves]}
                if self.held_moves
                else {}
            ),
            # U1238, ONLY FOR A RENAME, so every other pair digests as it did.
            **(
                {"rename": [self.change.named, self.change.rename]} if self.change.rename else {}
            ),
        }



@dataclass(frozen=True, slots=True)
class Place:
    """The account root folder a discovered playlist's account side is made in (U198)."""

    folder: str
    title: str
    action: str
    #: The root folder's identifier, empty when the write makes it.
    folder_id: str = ""
    #: A recorded folder read as gone, so a new one is made in its place.
    stale: str = ""
    #: U216. The playlists an adopted folder already held, recorded so none
    #: comes to rekordbox; None when the plan did not say.
    held: frozenset[str] | None = None

    def identity(self) -> dict[str, str]:
        return {
            "folder": self.folder,
            "title": self.title,
            "action": self.action,
            "folder_id": self.folder_id,
        }



def _scope_account(
    account_id: str,
    listed: Mapping[str, Any],
    label_owned: frozenset[str],
    set_built: frozenset[str],
    mirrored: frozenset[str] = frozenset(),
) -> str:
    """The account playlist's name, or the refusal saying why a pair may not hold it."""
    from cratekit.favorites import placeholders
    playlist = listed.get(account_id)
    if playlist is None:
        raise _unknown(
            f"the account does not list {account_id} among the author's own "
            f"playlists, so it was not synced",
            steps=("name one of your own account playlists by its identifier",),
            account_id=account_id,
        )
    name = str(playlist.name or "")
    if account_id in label_owned:
        raise _out_of_scope(
            f"{name!r} ({account_id}) is a label's playlist, which label playlists "
            f"and label heard keep, so it was not synced",
            account_id=account_id,
        )
    if account_id in set_built:
        raise _out_of_scope(
            f"{name!r} ({account_id}) is a set's playlist, which export set keeps, "
            f"so it was not synced",
            account_id=account_id,
        )
    if account_id in mirrored:
        # U147. ``crate organize`` keeps a mirrored playlist equal to its
        # rekordbox playlist, so a pair merging both ways would fight it.
        raise _out_of_scope(
            f"{name!r} ({account_id}) is a mirrored playlist, which organize keeps "
            f"equal to its rekordbox playlist, so it was not synced",
            account_id=account_id,
        )
    if playlists.is_library_debris(name) or placeholders.is_placeholder(name):
        raise _out_of_scope(
            f"{name!r} ({account_id}) is a playlist the source system makes for its "
            f"own runs, so it was not synced",
            account_id=account_id,
        )
    return name



def generated_tops(declared, registry) -> tuple[frozenset[str], frozenset[str]]:
    """The tree roots the registry records, and the top level names the taxonomy declares.

    U1118. A root recorded as found for a tree on the bridge is one of them.
    """
    roots = frozenset(
        str(record.root_id) for record in registry.trees if record.root_id
    ) | frozenset(one.root_id for one in registry.anchors)
    names = frozenset(
        node.display
        for node in (
            declared.tree,
            declared.intake,
            declared.catalog,
            declared.long_tracks,
            declared.inspiration,
        )
        if node is not None and node.display
    )
    return roots, names



def catalog_tree(declared, registry, filed: frozenset[str]) -> tuple[frozenset[str], str]:
    """The label catalogue tree's roots and its declared display (U1118).

    Its roots are the ones the registry records for it, a cutover's or found
    ones, and ``filed``, the label folders its landings' records place in a
    tree (``label_filing.filed_folders``). No catalogue declared, no tree.
    """
    node = declared.catalog
    if node is None:
        return frozenset(), ""
    record = registry.record(node.id)
    cut = frozenset({str(record.root_id)}) if record is not None and record.root_id else frozenset()
    return registry.anchored(node.id) | cut | frozenset(filed), node.display


def scoped_tops(cfg, db) -> tuple[tuple[frozenset[str], frozenset[str]], tuple[frozenset[str], str]]:
    """The tops a pair is never kept under, the catalogue's included, and the catalogue (U1118).

    One reading for the plan and the check, so both leave out the same tree.
    """
    from cratekit.core import active_taxonomy, tree_registry
    from cratekit.intake import label_filing

    declared = active_taxonomy.load(cfg)
    registry = tree_registry.read(cfg)
    roots, names = generated_tops(declared, registry)
    filed = label_filing.filed_folders(
        cfg, db, keep=cfg.library.keep_folders, followed=_followed()
    )
    catalog = catalog_tree(declared, registry, filed)
    return (roots | catalog[0], names), catalog


def _followed() -> tuple[str, ...]:
    """Every followed label's name, or none when the list cannot be read (U1118).

    None only narrows what is left out: a label folder no landing names is then
    offered on the gate, where it is seen.
    """
    from cratekit.label import registry as labels

    try:
        return tuple(entry.name for entry in labels.RegistryStore().load().labels.values())
    except CratekitError:
        return ()


def _scope_rekordbox(
    rekordbox_id: str,
    found: playlist_pair.Playlist | None,
    tops: tuple[frozenset[str], frozenset[str]],
) -> playlist_pair.Playlist:
    if found is None or found.removed:
        raise _unknown(
            f"the rekordbox library holds no live playlist {rekordbox_id}, so the pair "
            f"was not synced",
            steps=("name a rekordbox playlist by the identifier rekordbox gives it",),
            rekordbox_id=rekordbox_id,
        )
    if not found.plain:
        raise _out_of_scope(
            f"the rekordbox node {found.name!r} ({rekordbox_id}) is a folder or a "
            f"smart playlist, which holds no list a pair could keep",
            rekordbox_id=rekordbox_id,
        )
    roots, names = tops
    chain = ((found.playlist_id, found.name), *found.ancestors)
    top_id, top_name = found.top
    held = [name for node_id, name in chain if node_id in roots]
    if held or top_name in names:
        under = held[0] if held else top_name
        raise _out_of_scope(
            f"the rekordbox playlist {found.name!r} ({rekordbox_id}) sits under "
            f"{under!r}, one of Cratekit's own trees or a label folder of its "
            f"catalogue, which Cratekit writes",
            rekordbox_id=rekordbox_id,
            top=top_id,
        )
    return found


def _scope_sift(found: playlist_pair.Playlist, sift: Any) -> playlist_pair.Playlist:
    """A pair's rekordbox playlist, refused when it is Sift's Liked or Disliked (U1132).

    Another writer's list: a sync of every pair names it and writes nothing to
    it, and a pair named alone refuses.
    """
    why = sift.why(found.playlist_id, found.name) if sift is not None else ""
    if why:
        raise _out_of_scope(
            f"the rekordbox playlist {found.name!r} ({found.playlist_id}) is paired, and "
            f"{why}, so the pair is kept as it is and neither side is written",
            rekordbox_id=found.playlist_id,
        )
    return found



def _now() -> datetime:
    """Now, in UTC, which a pending order's readings are aged against (U231).

    Callers write ``pair_model._now()``, never a copy of the name, so a suite
    that replaces the clock here reaches every caller (U304).
    """
    return datetime.now(UTC)



#: U210. The steps one pair's write records in its run, in the order they land.
STEP_MAKING = "making"

STEP_MADE = "made"

STEP_REKORDBOX = "rekordbox"

STEP_QUEUED = "queued"

STEP_ACCOUNT = "account"

#: R-3021. The tracks an add request that failed may have landed, each with when; kept apart from the order, which may not be owed.
STEP_ASKED = "asked"

#: R-3026. Each track an add asked for and never knew to have landed, with its row and when.
STEP_ASKED_ROWS = "asked_rows"

#: R-3037. The date the account gave each track in the listing a write that began an order was
#: planned from, ``""`` where it gave none, and each track it added itself, as the first right
#: list read since dated it (R-3045). One not here was in neither, or a write has asked for it
#: since, so its date may be an add's of ours.
STEP_DATES = "dates"

#: R-3045. Beside those, the dates of the tracks a write has asked for since, a list of no plan's.
FORGOTTEN = "forgotten"

STEP_ORDERING = "ordering"


#: U220. The pair's account order was refused part way, its message the value.
STEP_ORDER_REFUSED = "order-refused"


#: U231. The order's moves are about to be sent, recorded with their reading
#: and target (``pair_stopped.moving_step``) before the first goes, so no
#: command sends them again; then every one was accepted.
STEP_MOVING = "moving"

STEP_MOVED = "moved"

STEP_DONE = "done"


#: U231. The rekordbox top folder whose pairs keep the account's order, unless
#: ``outbound.pair_order_every_pair`` keeps every pair's.
ORDER_FOLDER = "GIG READY"


#: U220. Account order refusals that stop that pair alone, an untrusted read
#: or a provider failure; anything else stops the whole write, since every
#: later pair would meet it too.
ORDER_REFUSALS = frozenset({"outbound-remove-refused", "unavailable-transient"})


#: U210. The refusal a write stops with when a step it took cannot be recorded.
STEPS_UNWRITTEN = "sync-pair-steps-unwritten"
