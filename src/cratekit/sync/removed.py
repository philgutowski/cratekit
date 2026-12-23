"""Which downloaded tracks the account no longer lists, and which would leave the collection (U287).

When a track is taken off a downloaded playlist on the account, nothing else
notices: ``sync pair`` refuses INBOX playlists and the refill (U134) reads only
recorded reports. This module rereads every downloaded playlist, finds each
recorded track the account no longer lists, resolves its collection row, and
answers it OFFERED or KEPT, with why. The plan writes nothing; U288's gate binds
to its digest, and :func:`apply_removed` does rekordbox's Remove from Collection.

DOWNLOADED means a succeeded ``intake.playlist`` job a standing landing names
by account id and pass (U128); nothing else reached the collection. SYNCED is
wider: the sweep cursor, every queued intake job (the cursor in effect), the
taken record, every pair, every downloaded playlist, and the hearts.

A PARTIAL READ OFFERS NOTHING (R37): "on no other synced playlist" is a claim
about every one, so while any is unreadable, short, or empty with nothing
saying it holds none, every offer is kept. A playlist the listing omits and
whose id will not open is GONE (the listing has no total, R-385): it offers
nothing and holds what its finished jobs recorded, since a failed open may be
any failure; with nothing recorded it is not read whole.

TWO SHAPES ARE READ WHOLE (U320), or nothing could ever be offered. Hearts
short only by what the provider withholds (R-504) are WITHHELD, holding every
heart served; none served, or short by over a tenth or 49 hearts, stays short.
An unlisted playlist whose id answers NOT FOUND, and nothing else, is a
sighting in :mod:`cratekit.sync.unavailable`; a sighting a day later, or the
gate ``sync.removed.retire``, RETIRES it, holding and stopping nothing until it
opens or is listed again. Any other failure reads as before, its retirement kept.

A TRACK IS REMOVED when its listing holds neither its provider id, its ISRC,
nor its folded artist and title; the same tests say another playlist holds it.
Each can only say "still there", so all err toward keeping.

EACH ROW GETS ONE ANSWER, the first that holds:

* ``left``: no row, two rows claim its file, a person's question is open
  (U121, U144), or the report carried no file;
* ``kept, held before the pass``: the library owned it when the job ran;
* ``kept, not this pass's file``: not under its pass's ``filed_batch`` folder;
* ``kept, on another synced playlist``;
* ``kept, in a playlist of yours``: a live membership in a playlist under one
  of the keep folders, ``library.keep_folders`` (U1059); every other playlist
  keeps nothing. A keep folder is found by name with the spaces around it not
  counting (U1075); one at the tree's root never or twice refuses the plan,
  naming the nearest root name, and a membership whose playlist row is missing, or whose playlist's
  parents do not reach the root, keeps;
* ``kept, named by a table rekordbox's removal was never measured on``: the
  removal would refuse it (U288);
* ``kept`` by the service (R-2650), asked last, as U1112 reads a pair: a
  playlist it was taken off lists its row's ISRC again, the database's or
  else its file's, so the service RELINKED it; or the catalogue no longer
  offers a release it was listed as, or cannot say, or the read failed, each
  release asked once, so only a person's removal is offered; a release
  kept so on the catalogue's own answer is recorded and kept on every later
  run unasked, until a playlist it was taken off lists it again (R-2653);
* ``offered``.

A row reached from two playlists or passes is one answer, offered when ANY
report says its pass brought the file.

Layer: modules. It opens no database; the verb hands it a read only copy.
"""

from __future__ import annotations

import difflib
import unicodedata
from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

from cratekit.acquire import listing as provider_listing
from cratekit.acquire import match
from cratekit.cli.output import digest_of
from cratekit.core import (
    config,
    convergence,
    jobs,
    locations,
    rb_writer,
    session,
    taxonomy,
    tree_registry,
)
from cratekit.core.cause import Cause, CratekitError, refuse
from cratekit.intake import account_playlists, ingest, native, refill, set_playlist
from cratekit.intake import cli as intake_cli
from cratekit.sync import pair_model, pair_read, playlists, removed_withdrawn, unavailable
from cratekit.sync.watermarks import WatermarkStore
from cratekit.write import playlist_pair, trees
from cratekit.write.row_defaults import watched_roots

if TYPE_CHECKING:
    from cratekit.label import catalogue
    from cratekit.sync.removed_kept import SyncedReads

#: The three answers a row can get.
OFFERED = "offered"
KEPT = "kept"
LEFT = "left"

#: Why a removed track's row is kept, as the screen says it.
HELD_BEFORE = "held before the pass"
NOT_THIS_PASS = "not this pass's file"
ON_ANOTHER = "on another synced playlist"
IN_YOURS = "in a playlist of yours"
PARTIAL_READ = "not offered while a synced playlist could not be read whole"
#: U288. The removal would refuse such a row (a sampler slot, say; a live My Tag link no longer, U1051).
UNMEASURED = "named by a table rekordbox's removal was never measured on"

#: R-2650. Kept since the service, not a person, took it off, as U1112 reads a
#: pair: the row's own ISRC is listed again under a new release, or the
#: catalogue no longer offers a release it was listed as, or cannot say.
RELINKED = "a playlist it was taken off lists another release of it by its ISRC, so the service relinked it"
WITHDRAWN = pair_model.NOT_OFFERED
OFFER_UNTOLD = pair_model.OFFER_UNTOLD
BY_THE_SERVICE = (RELINKED, WITHDRAWN, OFFER_UNTOLD)
#: R-2653. A release an earlier run kept on the catalogue's own answer is kept
#: under the reason it was recorded with, never asked again.
RECORDED = {removed_withdrawn.NOT_OFFERED: WITHDRAWN, removed_withdrawn.UNTOLD: OFFER_UNTOLD}

#: Why a removed track has no row to answer, beside the resolver's own reasons.
NOT_CARRIED = "the pass never downloaded it"
OWNED_NO_ROW = "held before the pass, and no collection row holds its file now"

#: How each synced playlist read; the last three are a read that is not whole.
READ = "read"
GONE = "gone"
UNREADABLE = "unreadable"
SHORT = "short"
EMPTY = "empty"
NOT_WHOLE = frozenset({UNREADABLE, SHORT, EMPTY})
#: Hearts short only by what the provider withholds, read whole (U320).
WITHHELD = "withheld"
#: Retired by the not found record: holds nothing, stops nothing (U320).
RETIRED = "retired"
#: The reader refused rows a playlist served; its id opened, so it is not gone.
SERVED_UNREADABLE = "intake-list-unusable"

#: The share of the declared count hearts may be short by and read whole (U320),
#: measured at 12 of 197 and 9 of 349.
WITHHELD_AT_MOST = 0.10

#: And the most hearts at any count: under half a hearts page of a hundred, so a
#: dropped window stays short.
WITHHELD_AT_MOST_HEARTS = 49

#: Every state a listing holds tracks in.
HOLDING = frozenset({READ, GONE, WITHHELD})

_STANDING = frozenset(
    {
        session.SessionState.AWAITING_IMPORT,
        session.SessionState.COMMITTED_UNVERIFIED,
        session.SessionState.CLOSED,
    }
)


@dataclass(frozen=True, slots=True)
class Downloaded:
    """One account playlist a pass downloaded and landed, every report in the account's order."""

    account: str
    name: str
    pass_name: str
    job_id: str
    rows: tuple[account_playlists.Row, ...] = ()


@dataclass(frozen=True, slots=True)
class Listing:
    """One synced playlist as the account lists it now, or why it could not say."""

    account: str
    name: str
    state: str
    why: str = ""
    #: Every provider id the listing holds, a refused row's included.
    refs: frozenset[str] = frozenset()
    isrcs: frozenset[str] = frozenset()
    #: Every read row's artist and title, folded as a recording, version excluded.
    recordings: frozenset[str] = frozenset()
    #: The not found record's entry after this read (U320), or ``None``; never digested.
    noted: unavailable.Sighting | None = None
    #: Whether the account no longer lists it and its id answered not found on this read.
    not_found: bool = False
    #: Whether it was asked about past its start, at each hundred, and stood (R-3008);
    #: never digested.
    asked: bool = field(default=False, compare=False)
    #: Every listed track of a read whole by its provider id, as ``swipe unlist``'s
    #: matcher reads it (U1037), so a held read answers that verb too; never digested.
    tracks: Mapping[str, match.Wanted] = field(
        default_factory=dict, compare=False, hash=False, repr=False
    )

    def holds(self, wanted: match.Wanted) -> bool:
        """Whether this listing still holds the track, by any of the three tests.

        Only READ, GONE (its recorded contents) and WITHHELD hold anything; a
        not whole read stops every offer instead, and RETIRED stops nothing.
        """
        if self.state not in HOLDING:
            return False
        if wanted.ref and wanted.ref in self.refs:
            return True
        if wanted.isrc and wanted.isrc.strip().upper() in self.isrcs:
            return True
        return recording(wanted) in self.recordings

    def identity(self) -> dict[str, Any]:
        return {"account": self.account, "name": self.name, "state": self.state, "why": self.why}


@dataclass(frozen=True, slots=True)
class Answer:
    """One collection row a removal reached, or one removed track with no row, and its answer."""

    answer: str
    why: str
    artist: str
    title: str
    content_id: str = ""
    file: str = ""
    #: The account playlists the track was taken off, by name, each once.
    removed_from: tuple[str, ...] = ()
    #: What keeps it: the other synced playlists, or the rekordbox playlists.
    kept_by: tuple[str, ...] = ()
    #: R-2653. When an earlier run first kept it as the service's edit, or
    #: ``""``; never digested, so a gate answered on the run that recorded it
    #: holds on the drive that reads the record.
    since: str = ""

    def identity(self) -> dict[str, Any]:
        return {
            "answer": self.answer,
            "why": self.why,
            "artist": self.artist,
            "title": self.title,
            "content_id": self.content_id,
            "file": self.file,
            "removed_from": list(self.removed_from),
            "kept_by": list(self.kept_by),
        }


@dataclass(frozen=True, slots=True)
class RemovedPlan:
    """What ``sync removed`` found, every playlist and every row named, digested."""

    listings: tuple[Listing, ...] = ()
    answers: tuple[Answer, ...] = ()
    #: A synced playlist was not read whole, so nothing is offered.
    partial: bool = False
    #: Session records that could not be read; a record names what the pass made.
    unreadable: int = 0
    #: The memberships removing the offered rows would renumber (R-1830).
    renumbered: int = 0
    #: U1059. The keep folders the plan read, so a changed setting moves the digest.
    keep: tuple[str, ...] = ()
    #: R-2653. Each release this plan kept on the catalogue's own answer, for
    #: the record, its ``first`` left for the verb to stamp; never digested.
    withdrawn: tuple[removed_withdrawn.Kept, ...] = ()
    digest: str = ""

    @property
    def offered(self) -> tuple[Answer, ...]:
        return tuple(one for one in self.answers if one.answer == OFFERED)

    def count(self, answer: str) -> int:
        return sum(1 for one in self.answers if one.answer == answer)


def identity(plan: RemovedPlan) -> dict[str, Any]:
    """What the digest covers: every playlist read, every answer, the partial flag, the renumbering
    and the keep folders."""
    return {
        "kind": "sync-removed",
        "playlists": [one.identity() for one in plan.listings],
        "answers": [one.identity() for one in plan.answers],
        "partial": plan.partial,
        "unreadable": plan.unreadable,
        "renumbered": plan.renumbered,
        "keep": list(plan.keep),
    }


def recording(wanted: match.Wanted) -> str:
    """The track's artist and title folded as a recording, version excluded."""
    return match.recording_identity(wanted.artist, wanted.title)


def _standing(records: Iterable[session.SessionRecord]) -> list[session.SessionRecord]:
    return [
        one
        for one in records
        if one.workflow == ingest.INTAKE_WORKFLOW and one.state in _STANDING
    ]


def downloaded(cfg: config.Config, records: Sequence[session.SessionRecord]) -> tuple[Downloaded, ...]:
    """Every account playlist a pass downloaded and a standing landing of that pass names.

    THE LANDING RECORD DECIDES, never the job alone, since an unlanded pass put
    nothing in the collection. Only an entry with the account id counts (U128).
    """
    entries = [one for one in refill.recorded_entries(records) if one.account and one.pass_name]
    found: list[Downloaded] = []
    named: list[tuple[jobs.Job, str, str]] = []
    for pass_name in dict.fromkeys(one.pass_name for one in entries):
        for job, name in account_playlists.playlist_jobs(cfg, pass_name):
            account = account_playlists.account_of(job)
            if account and any(
                refill.ours(one, pass_name=pass_name, account=account, name=name)
                for one in entries
            ):
                named.append((job, name, pass_name))
    if not named:
        return ()
    with jobs.open_store() as store:
        for job, name, pass_name in named:
            source = account_playlists.read_source(store, job, name)
            found.append(
                Downloaded(
                    account=source.playlist_id,
                    name=name,
                    pass_name=pass_name,
                    job_id=job.job_id,
                    rows=source.rows,
                )
            )
    return tuple(found)


def synced(
    cfg: config.Config,
    found: Sequence[Downloaded],
    *,
    paired: Iterable[str] = (),
    swept_now: Iterable[str] = (),
    listed: Mapping[str, catalogue.AccountPlaylist] | None = None,
) -> tuple[str, ...]:
    """Every synced account playlist, the downloaded ones first, each once.

    ``swept_now`` is :func:`job_playlists`; ``listed`` adds any still titled with
    the old swept prefix, taken until ``sync strip`` records it (U242).

    THE TAKEN RECORD REFUSES WHEN UNREAD, or "on no other synced playlist"
    would be claimed over playlists nobody can name.
    """
    existing = WatermarkStore(cfg).read(playlists.SOURCE_ID)
    swept = tuple(existing.swept) if existing is not None else ()
    taken = tuple(sorted(playlists.taken_ids(cfg)))
    return tuple(
        dict.fromkeys(
            [
                *(one.account for one in found),
                *swept,
                *swept_now,
                *sorted(
                    key
                    for key, one in (listed or {}).items()
                    if playlists.is_swept_name(one.name)
                ),
                *taken,
                *sorted(str(one) for one in paired),
            ]
        )
    )


def recorded_refs(found: Sequence[Downloaded]) -> dict[str, frozenset[str]]:
    """Each downloaded playlist's recorded tracks by provider id, every pass of it together (R-2998)."""
    refs: dict[str, set[str]] = {}
    for one in found:
        refs.setdefault(one.account, set()).update(row.wanted.ref for row in one.rows if row.wanted.ref)
    return {account: frozenset(held) for account, held in refs.items()}


def _held(tracks: Iterable[match.Wanted]) -> dict[str, frozenset[str]]:
    """The three identity sets a listing is asked by, over ``tracks``."""
    wanted = list(tracks)
    return {
        "refs": frozenset(one.ref for one in wanted if one.ref),
        "isrcs": frozenset(one.isrc.strip().upper() for one in wanted if one.isrc),
        "recordings": frozenset(recording(one) for one in wanted),
    }


#: An account id to what its finished jobs recorded, or None; asked of a GONE playlist.
Recorded = Callable[[str], "tuple[match.Wanted, ...] | None"]


def recorded_contents(cfg: config.Config) -> Recorded:
    """What one account playlist's succeeded intake jobs recorded, hearts aside.

    ASKED PER PLAYLIST AND ONLY WHEN ONE READS GONE, so a damaged job of another
    playlist never refuses the verb; an unreadable one of this playlist answers None.
    """
    from cratekit.intake import missing_cli

    def contents(account: str) -> tuple[match.Wanted, ...] | None:
        found: list[match.Wanted] = []
        try:
            with jobs.open_store() as store:
                for job in playlists.playlist_jobs(
                    store, cfg, handler_key=account_playlists.PLAYLIST_KEY
                ):
                    if (
                        playlists.playlist_of(job) != account
                        or job.state is not jobs.JobState.SUCCEEDED
                        or str((job.payload or {}).get("source_id") or "")
                        == intake_cli.FAVORITES_SOURCE_ID
                    ):
                        continue
                    found.extend(
                        intake_cli.thawed(report["track"])
                        for report in missing_cli.job_reports(store, job)
                        if isinstance(report.get("track"), Mapping)
                    )
        except CratekitError:
            return None
        return tuple(found) or None

    return contents


def job_playlists(cfg: config.Config) -> tuple[str, ...]:
    """Every account playlist an ``intake.playlist`` job of this library was queued for, any state.

    THE CURSOR AS IT IS IN EFFECT: a finished job joins the file only at the
    next sweep, and an open one holds its playlist back, so both count now.
    """
    with jobs.open_store() as store:
        return tuple(
            dict.fromkeys(
                account
                for job in playlists.playlist_jobs(store, cfg, handler_key=account_playlists.PLAYLIST_KEY)
                if (account := playlists.playlist_of(job))
                and str((job.payload or {}).get("source_id") or "") != intake_cli.FAVORITES_SOURCE_ID
            )
        )


def _retired(account: str, name: str, noted: unavailable.Sighting, *, not_found: bool) -> Listing:
    """A playlist the record retired: named with its id and the dates, holding nothing."""
    who = " by a person" if noted.by == unavailable.BY_PERSON else ""
    return Listing(
        account=account,
        name=name or noted.name,
        state=RETIRED,
        why=(
            f"retired{who} on {unavailable.day(noted.retired)}: the account no longer "
            f"lists it and its id answered not found on {noted.seen()}, so it holds "
            f"nothing and stops nothing"
        ),
        noted=noted,
        not_found=not_found,
    )


def read_one(
    found: catalogue.Catalogue,
    account: str,
    listed: Mapping[str, catalogue.AccountPlaylist],
    recorded: Recorded | None = None,
    *,
    sightings: Mapping[str, unavailable.Sighting] | None = None,
    moment: datetime | None = None,
    names: Mapping[str, str] | None = None,
    expected: Collection[str] = (),
    ask: bool = False,
) -> Listing:
    """One synced playlist read through the sweep's own reader, or why it is not read whole.

    ``sightings`` is the not found record before this run, ``moment`` when it
    asked, ``names`` names for unlisted playlists (U320). ``noted`` carries the
    record's entry after this read: a not found while unlisted is a sighting,
    other failures leave it, and opening or being listed clears it. ``expected``
    is every track recorded on it by id: one it lacks would be called taken off, so
    an old list as long as the count is asked about there, and is not read whole
    (R-2998). With ``ask`` it is asked about whatever it lists (R-3008).
    """
    shown = listed.get(account)
    prior = (sightings or {}).get(account)
    name = (
        shown.name
        if shown is not None
        else (names or {}).get(account) or (prior.name if prior is not None else "")
    )
    try:
        readable = intake_cli.list_playlist_readable(
            found, account, again="run crate sync removed again",
            doubt=(
                (lambda ids: provider_listing.every_page(len(ids)))
                if ask
                else provider_listing.lacking(expected)
            ),
        )
    except CratekitError as exc:
        if exc.cause.reason not in playlists.PER_PLAYLIST_REASONS:
            raise
        # ONE SERVED STALE OPENED (R-2939), so it is not gone either.
        opened = (
            exc.cause.reason == SERVED_UNREADABLE
            or exc.cause.detail.get("problem") == provider_listing.READ_STALE
        )
        if shown is None and not opened:
            # GONE ONLY WHEN TWO READS AGREE, and even then not read as empty
            # (R-385). ONLY A NOT FOUND IS A SIGHTING (U320, R-1713), so an
            # outage never retires. AND ONLY THIS READ'S NOT FOUND READS IT
            # RETIRED: another failure keeps the retirement but reads not whole.
            said_none = unavailable.answered_unavailable(exc)
            noted = (
                unavailable.sighted(prior, account, name, moment or unavailable.now())
                if said_none
                else prior
            )
            if said_none and noted is not None and noted.is_retired:
                return _retired(account, name, noted, not_found=said_none)
            seen = (
                ""
                if noted is None
                else (
                    f"; retired on {unavailable.day(noted.retired)}, and read as before "
                    f"its retirement while its id fails another way"
                )
                if noted.is_retired
                else f"; its id answered not found, first on {unavailable.day(noted.first)}"
            )
            known = recorded(account) if recorded is not None else None
            if not known:
                return Listing(
                    account=account,
                    name=name,
                    state=UNREADABLE,
                    why=(
                        "the account no longer lists it, its id does not open, and no "
                        "finished job readable now records what it held" + seen
                    ),
                    noted=noted,
                    not_found=said_none,
                )
            return Listing(
                account=account,
                name=name,
                state=GONE,
                why=(
                    "the account no longer lists it and its id does not open; read as "
                    "still holding what its finished jobs recorded" + seen
                ),
                noted=noted,
                not_found=said_none,
                **_held(known),
            )
        # LISTED, or OPENED with its rows refused, so not gone: the record holds nothing.
        return Listing(account=account, name=name, state=UNREADABLE, why=exc.cause.message)
    if readable.short is not None:
        block = readable.short.block()
        return Listing(
            account=account,
            name=name,
            state=SHORT,
            why=f"listed {block.get('listed')} of the {block.get('declared')} tracks it declares",
        )
    if not readable.order and (shown is None or shown.tracks != 0):
        # AN EMPTY READ IS TRUSTED ONLY WHEN THE ACCOUNT'S LISTING SAYS NONE, or
        # a provider fault would read every track removed.
        return Listing(
            account=account,
            name=name,
            state=EMPTY,
            why="read with no tracks and nothing says it holds none",
        )
    return replace(
        whole_listing(account, name, readable),
        asked=ask or bool(set(expected) - set(readable.order)),
    )


def whole_listing(account: str, name: str, readable: intake_cli.Readable) -> Listing:
    """A playlist read whole as a READ listing, each track by its id as well (U1037).

    Shared with ``swipe unlist``, so one read is held once and answers both verbs.
    """
    # A ROW THE READER SET ASIDE (U213) STILL COUNTS by id, ISRC and full name.
    wanted = [intake_cli.thawed(one) for one in readable.tracks.values()]
    unread = [
        match.Wanted(artist=one.artist, title=one.title, isrc=one.isrc or None, ref=one.ref)
        for one in readable.unread.values()
    ]
    wanted.extend(unread)
    tracks: dict[str, match.Wanted] = {
        str(ref): intake_cli.thawed(one) for ref, one in readable.tracks.items()
    }
    for ref, one in zip(readable.unread, unread, strict=True):
        tracks.setdefault(str(ref), one)
    held = _held(wanted)
    return Listing(
        account=account,
        name=name,
        state=READ,
        refs=frozenset(str(one) for one in readable.order),
        isrcs=held["isrcs"],
        recordings=frozenset(
            recording(one) for one in wanted if one.artist.strip() and one.title.strip()
        ),
        tracks=tracks,
    )


def account_listing(found: catalogue.Catalogue) -> dict[str, catalogue.AccountPlaylist]:
    """The account's own playlists by identifier; AN UNREAD LIST REFUSES rather than read all as gone."""
    return {one.playlist_id: one for one in playlists.account_listing(found)}


#: The account's hearts, read as one more synced listing.
HEARTS = "hearts"
HEARTS_NAME = "the account's hearts"


def withheld_only(short: Any) -> bool:
    """Whether a heart listing is short only by what the provider withholds, so read whole (U320).

    Shared with ``swipe unheart`` (U1038), so both read one listing by one rule.
    NO HEART SERVED NEEDS NO TEST OF ITS OWN: the bound already refuses it.
    """
    return 0 < short.withheld <= min(short.declared * WITHHELD_AT_MOST, WITHHELD_AT_MOST_HEARTS)


def read_hearts(found: catalogue.Catalogue) -> Listing:
    """The account's hearts as one more synced listing, through the favourites source's reader.

    A HEART KEEPS A TRACK, since a new heart is in no rekordbox playlist until
    ``sync favorites``. It is read whole or not, by a playlist's rules.
    """
    try:
        frozen, short = intake_cli.list_favorites(found)
    except CratekitError as exc:
        if exc.cause.reason not in playlists.PER_PLAYLIST_REASONS:
            raise
        return Listing(account=HEARTS, name=HEARTS_NAME, state=UNREADABLE, why=exc.cause.message)
    if short is not None and not withheld_only(short):
        # SHORT BY MORE THAN THE PROVIDER WITHHOLDS, or by nothing, which a
        # dropped window or a provider serving nothing looks like.
        return Listing(
            account=HEARTS,
            name=HEARTS_NAME,
            state=SHORT,
            why=(
                f"listed fewer hearts than the account declares ({short.summary()}), "
                f"and not only by hearts the provider withholds"
            ),
        )
    if not frozen:
        return Listing(
            account=HEARTS,
            name=HEARTS_NAME,
            state=EMPTY,
            why="read with no hearts and nothing says it holds none",
        )
    wanted = [intake_cli.thawed(one) for one in frozen.values()]
    return Listing(
        account=HEARTS,
        name=HEARTS_NAME,
        # SHORT ONLY BY WHAT THE PROVIDER WITHHOLDS (U320, R-504): a heart it
        # will not serve is not shown either, so this reads whole.
        state=READ if short is None else WITHHELD,
        why=(
            ""
            if short is None
            else (
                f"{short.summary()}; read whole, since a heart the provider will not "
                f"serve is not one the account shows"
            )
        ),
        refs=frozenset(str(one) for one in frozen),
        isrcs=frozenset(one.isrc.strip().upper() for one in wanted if one.isrc),
        recordings=frozenset(recording(one) for one in wanted),
    )


def read_account(
    found: catalogue.Catalogue,
    wanted: Sequence[str],
    *,
    listed: Mapping[str, catalogue.AccountPlaylist],
    recorded: Recorded | None = None,
    sightings: Mapping[str, unavailable.Sighting] | None = None,
    moment: datetime | None = None,
    names: Mapping[str, str] | None = None,
    kept: SyncedReads | None = None,
    expected: Mapping[str, Collection[str]] | None = None,
    ask: bool = False,
) -> dict[str, Listing]:
    """Each playlist in ``wanted`` read once, against the account's listing read once.

    ``kept`` (R-1716) answers a playlist the account lists unchanged since a
    run read it whole, and keeps each read made now AS IT GOES, so a run the
    call ceiling stops part way keeps what it read. ``expected`` is each
    playlist's recorded tracks for :func:`read_one`; A HELD READ THAT LACKS ONE
    ANSWERS ONLY WHERE IT WAS ASKED ABOUT (R-2998), since another verb keeps
    reads nobody doubted. ``ask`` reads each again and asks about it, whatever is
    held, and STOPS AT THE FIRST NOT READ WHOLE, which offers nothing (R-3008).
    """
    reads: dict[str, Listing] = {}
    for account in dict.fromkeys(wanted):
        shown = listed.get(account)
        due = frozenset((expected or {}).get(account, ()))
        held = kept.get(account, shown, due) if kept is not None and not ask else None
        if held is not None:
            reads[account] = held
            continue
        reads[account] = read_one(
            found, account, listed, recorded, sightings=sightings, moment=moment, names=names,
            expected=due, ask=ask,
        )
        if kept is not None:
            kept.keep(account, shown, reads[account])
        if ask and reads[account].state in NOT_WHOLE:
            break
    return reads


def noted(reads: Mapping[str, Listing]) -> dict[str, unavailable.Sighting | None]:
    """The not found record's entries after these reads, by playlist, ``None`` dropping one (U320)."""
    return {account: one.noted for account, one in reads.items() if account != HEARTS}


def removals(
    found: Sequence[Downloaded], reads: Mapping[str, Listing]
) -> tuple[tuple[Downloaded, account_playlists.Row], ...]:
    """Every recorded report whose playlist was read and no longer holds it, in the account's order."""
    return tuple(
        (one, row)
        for one in found
        if one.account in reads and reads[one.account].state == READ
        for row in one.rows
        if not reads[one.account].holds(row.wanted)
    )


def _filed_folders(records: Iterable[session.SessionRecord]) -> dict[str, tuple[str, ...]]:
    """The batch folders each pass's standing landings recorded filing into, by pass."""
    folders: dict[str, list[str]] = {}
    for record in _standing(records):
        pass_name = str(record.detail.get(native.PASS_KEY) or "")
        filed = record.detail.get(native.FILED_BATCH_KEY)
        if pass_name and isinstance(filed, Mapping) and filed.get("folder"):
            folders.setdefault(pass_name, []).append(str(filed["folder"]))
    return {key: tuple(dict.fromkeys(value)) for key, value in folders.items()}


def _under(path: str, folders: Iterable[str]) -> bool:
    """Whether ``path`` sits under one of ``folders``, compared in one Unicode form."""
    held = locations.norm_for_compare(str(path))
    for folder in folders:
        root = locations.norm_for_compare(str(folder)).rstrip("/\\")
        if root and (held.startswith(root + "/") or held.startswith(root + "\\")):
            return True
    return False


def memberships(db: Any, content_ids: Iterable[str]) -> dict[str, tuple[tuple[str, str], ...]]:
    """Each row's live memberships in playlists not marked removed, as (playlist id, name), from SQL.

    One whose playlist row is missing is read with no name, so :func:`in_yours`
    keeps the row (U1059).
    """
    from sqlalchemy import bindparam, text

    wanted = sorted({str(one) for one in content_ids})
    if not wanted:
        return {}
    statement = text(
        f"SELECT sp.ContentID, sp.PlaylistID, p.Name FROM {rb_writer.MEMBERSHIP_TABLE} sp "
        f"LEFT JOIN {rb_writer.PLAYLIST_TABLE} p ON p.ID = sp.PlaylistID "
        f"WHERE COALESCE(sp.{rb_writer.SOFT_DELETE_COLUMN}, 0) = 0 "
        f"AND COALESCE(p.{rb_writer.SOFT_DELETE_COLUMN}, 0) = 0 "
        f"AND sp.ContentID IN :ids ORDER BY sp.ContentID, sp.PlaylistID"
    ).bindparams(bindparam("ids", expanding=True))
    held: dict[str, list[tuple[str, str]]] = {}
    for content_id, playlist_id, name in db.session.execute(statement, {"ids": wanted}).fetchall():
        held.setdefault(str(content_id), []).append((str(playlist_id), str(name or "")))
    return {key: tuple(value) for key, value in held.items()}


#: U1059. Why a plan refuses: a keep folder the setting names is at the tree's root never or twice.
KEEP_UNRESOLVED = "keep-folder-unresolved"


@dataclass(frozen=True, slots=True)
class Keeping:
    """The playlists that keep a row from removal (U1059), read once per plan."""

    #: Every live node under a keep folder, the folder included, and every live node
    #: whose parents do not reach the root, by id.
    nodes: frozenset[str]
    #: Every playlist row the table holds, live or marked removed, by id.
    known: frozenset[str]


def _keep_key(name: Any) -> str:
    """A name as a keep folder is matched by (U1075): NFC, with the spaces around it gone.

    Case and the spaces inside still count, so ``WIP `` is ``WIP`` and ``wip`` is not.
    """
    return unicodedata.normalize("NFC", str(name or "")).strip()


def _shadow_key(name: Any) -> str:
    """The keep key with invisible format marks gone, a zero width space say (U1075).

    Root nodes are gathered by it, so a name one mark away from a keep folder is
    its twin and refuses, never a second folder the match passes over.
    """
    shown = unicodedata.normalize("NFC", str(name or ""))
    return "".join(one for one in shown if unicodedata.category(one) != "Cf").strip()


@dataclass(frozen=True, slots=True)
class _Tree:
    """The playlist tree as the keep folders read it, from one read of the table."""

    children: Mapping[str, Sequence[str]]
    #: The live nodes at the root, by shadow key.
    roots: Mapping[str, Sequence[str]]
    #: Each live node at the root's name as the table holds it.
    names: Mapping[str, str]
    known: frozenset[str]


def _read_tree(db: Any) -> _Tree:
    children: dict[str, list[str]] = {}
    roots: dict[str, list[str]] = {}
    names: dict[str, str] = {}
    known: set[str] = set()
    for row in list(db.get_playlist()):
        node = str(row.ID)
        known.add(node)
        if rb_writer.node_removed(row):
            continue
        parent = str(getattr(row, "ParentID", "") or "")
        children.setdefault(parent, []).append(node)
        if parent in rb_writer.ROOT_PARENT_SENTINELS:
            name = str(getattr(row, "Name", "") or "")
            names[node] = name
            roots.setdefault(_shadow_key(name), []).append(node)
    return _Tree(children=children, roots=roots, names=names, known=frozenset(known))


def root_named(db: Any, folder: str) -> tuple[tuple[str, str], ...]:
    """Every live node at the root a keep folder named ``folder`` would find, as ``(id, name)``.

    U1133, the keep folders' lookup lent to a twin's home: gathered by
    :func:`_shadow_key`, so a name one invisible mark away is found beside the
    folder, never passed over. More than one is a name that decides nothing;
    one whose name is not :func:`same_name` is the mark's, not the folder.
    """
    key = _shadow_key(folder)
    if not key:
        return ()
    tree = _read_tree(db)
    return tuple((node, tree.names[node]) for node in tree.roots.get(key, ()))


def named_in(db: Any, parent: str, folder: str) -> tuple[tuple[str, str], ...]:
    """Every live node directly in ``parent`` named ``folder``, as :func:`root_named` reads the root (U1204)."""
    key = _shadow_key(folder)
    return tuple(
        (str(row.ID), str(getattr(row, "Name", "") or ""))
        for row in db.get_playlist()
        if key
        and not rb_writer.node_removed(row)
        and str(getattr(row, "ParentID", "") or "") == str(parent)
        and _shadow_key(getattr(row, "Name", "")) == key
    )


def root_keys(db: Any) -> frozenset[str]:
    """The live root nodes' names as :func:`root_named` gathers them (U1133)."""
    return frozenset(_read_tree(db).roots)


def same_name(name: Any, folder: Any) -> bool:
    """Whether ``name`` is ``folder`` as a keep folder is matched (U1075, U1133)."""
    return _keep_key(name) == _keep_key(folder)


def shadow_key(name: Any) -> str:
    """The key :func:`root_named` gathers a root node by (U1133)."""
    return _shadow_key(name)


def _near(tree: _Tree, folder: str) -> str | None:
    """The root name closest to a keep folder found nowhere (U1075), or None.

    First one equal but for case and runs of spaces, then the closest by spelling.
    """
    names = sorted(set(tree.names.values()))
    loose = " ".join(_keep_key(folder).split()).casefold()
    for name in names:
        if " ".join(_keep_key(name).split()).casefold() == loose:
            return name
    close = difflib.get_close_matches(_keep_key(folder), [_keep_key(name) for name in names], n=1, cutoff=0.8)
    return next((name for name in names if close and _keep_key(name) == close[0]), None)


def _resolve(tree: _Tree, folder: str) -> tuple[Sequence[str], CratekitError | None]:
    """A keep folder's one node at the root, or the refusal that says why there is not one."""
    key = _keep_key(folder)
    found = tree.roots.get(_shadow_key(folder), []) if _shadow_key(folder) else []
    if len(found) == 1 and _keep_key(tree.names[found[0]]) == key:
        return found, None
    # One node a mark away is not the folder, as main read it: not found, and named.
    marked = tree.names[found[0]] if len(found) == 1 else None
    found = [] if marked is not None else found
    detail: dict[str, Any] = {"folder": folder, "found": len(found)}
    steps = [
        f"make or rename one folder {folder!r} at the root in rekordbox, or "
        f"change {config.KEEP_FOLDERS_KEY} in the configuration",
    ]
    if found:
        named = sorted(tree.names[node] for node in found)
        detail["named"] = named
        where = f"is {len(found)} times ({', '.join(repr(one) for one in named)})"
    else:
        near = marked if marked is not None else _near(tree, folder)
        where = "is not"
        if near is not None:
            detail["near"] = near
            where = f"is not (the closest is {near!r})"
            steps.append(f"the root folder {near!r} comes closest: rename it, or name it so in the setting")
    return found, refuse(
        KEEP_UNRESOLVED,
        f"the keep folder {folder!r} {where} at the root of the playlist tree, so no "
        "row can be shown to sit in none of the keep folders; nothing is offered",
        steps=tuple(steps),
        origin=("sync", "removed", "keep"),
        detail=detail,
    )


def keep_nodes(db: Any, folders: Iterable[str]) -> Keeping:
    """The keep folders' nodes, each folder found by name among the live nodes at the
    playlist tree's root, from one read of the table. Or REFUSE.

    A name is matched as :func:`_keep_key` reads it (U1075): the spaces around
    it do not count, its case and the spaces inside do, and a root name one
    invisible mark away (:func:`_shadow_key`) is a twin that refuses.

    EVERY DOUBT KEEPS THE ROW: a folder at the root never, or twice, refuses
    the whole plan, so nothing is offered while a keep folder cannot be named,
    and a live node whose parents do not reach the root through live nodes (a
    parent row missing, or marked removed) keeps, since where it sits is unknown.
    """
    tree = _read_tree(db)
    rooted = _walk(tree.children, (node for parent in rb_writer.ROOT_PARENT_SENTINELS for node in tree.children.get(parent, ())))
    nodes = {node for held in tree.children.values() for node in held} - rooted
    for folder in dict.fromkeys(folders):
        found, refusal = _resolve(tree, folder)
        if refusal is not None:
            raise refusal
        nodes |= _walk(tree.children, found)
    return Keeping(nodes=frozenset(nodes), known=tree.known)


def keep_refusals(db: Any, folders: Iterable[str]) -> tuple[Cause, ...]:
    """Why each keep folder that cannot be named cannot be, from one read of the table (U1075).

    Empty when every one resolves, so ``crate doctor`` names them all before a plan refuses.
    """
    tree = _read_tree(db)
    return tuple(
        refusal.cause
        for refusal in (_resolve(tree, folder)[1] for folder in dict.fromkeys(folders))
        if refusal is not None
    )


def _walk(children: Mapping[str, Sequence[str]], start: Iterable[str]) -> set[str]:
    """Every node from ``start`` down, each once, so a cycle ends."""
    seen: set[str] = set()
    pending = list(start)
    while pending:
        node = pending.pop()
        if node not in seen:
            seen.add(node)
            pending.extend(children.get(node, ()))
    return seen


def in_yours(held_by: Iterable[tuple[str, str]], keep: Keeping) -> tuple[str, ...]:
    """The playlists of a person's that hold a row, by name, each once.

    THE ONE KEPT REASON BOTH PLANNERS SHARE (U990, U1059): a live membership in
    a playlist under a keep folder, or in a playlist row the table does not
    hold, which is a doubt and keeps. One with no name is shown by id.
    """
    return tuple(
        dict.fromkeys(
            name or playlist_id
            for playlist_id, name in held_by
            if playlist_id in keep.nodes or playlist_id not in keep.known
        )
    )


@dataclass
class _Reached:
    """Everything the removals said about one collection row, gathered before it is answered."""

    content_id: str
    file: str
    artist: str
    title: str
    passes: list[str] = field(default_factory=list)
    accounts: list[str] = field(default_factory=list)
    removed_from: list[str] = field(default_factory=list)
    wanted: list[match.Wanted] = field(default_factory=list)
    brought: bool = False
    carried: bool = False


class Offers:
    """Whether the catalogue still offers each gone track, asked once and remembered (R-2650).

    ``open_account`` is called at the first question, so a plan that would
    offer nothing asks nothing. The same instance answers the apply's replan,
    so the approved plan is taken again on the answers it was read with, and
    no question is asked twice. True only when the catalogue serves the track
    playable (``RemoteAccount.track_offered``, U1112). A refused account or a
    failed read answers None, to that question and every later one, asking
    nothing more; ``failed`` says why.
    """

    def __init__(self, open_account: Callable[[], Any]) -> None:
        self._open = open_account
        self._remote: Any = None
        self.answers: dict[str, bool | None] = {}
        self.failed = ""
        #: The questions answered None since the read failed, not by the catalogue (R-2653).
        self._unread: set[str] = set()

    def __call__(self, remote_id: str) -> bool | None:
        if remote_id in self.answers:
            return self.answers[remote_id]
        answer: Any = None
        if not self.failed:
            try:
                if self._remote is None:
                    self._remote = self._open()
                answer = self._remote.track_offered(remote_id)
            except CratekitError as exc:
                self.failed = exc.cause.message or exc.cause.reason
        if self.failed:
            self._unread.add(remote_id)
        self.answers[remote_id] = answer if isinstance(answer, bool) else None
        return self.answers[remote_id]

    def told(self, remote_id: str) -> bool:
        """Whether the catalogue itself answered this question, never a failed read (R-2653)."""
        return remote_id in self.answers and remote_id not in self._unread


def held_withdrawn(
    before: Mapping[str, removed_withdrawn.Kept], reads: Mapping[str, Listing]
) -> dict[str, removed_withdrawn.Kept]:
    """The recorded releases still kept: each but those a playlist it was taken off lists again (R-2653).

    ONLY A PLAYLIST IT WAS TAKEN OFF, READ WHOLE ON THIS RUN, by the release's
    own id, lets an entry go; one another synced playlist lists is kept on
    that playlist anyway, and a partial read lets nothing go.
    """
    return {
        release: one
        for release, one in before.items()
        if not any(
            account in reads
            and reads[account].state == READ
            and release in reads[account].refs
            for account in one.playlists
        )
    }


def plan_removed(
    cfg: config.Config,
    db: Any,
    *,
    records: Sequence[session.SessionRecord],
    found: Sequence[Downloaded],
    reads: Mapping[str, Listing],
    offers: Offers,
    unreadable: int = 0,
    before: Mapping[str, removed_withdrawn.Kept] | None = None,
) -> RemovedPlan:
    """Answer every removed track against the library as it is now. Reads, writes nothing.

    A row every other answer would offer is asked last whether the service,
    not a person, took it off (:func:`_by_the_service`), so a plan that
    offers nothing asks the catalogue nothing. ``before`` is the record of
    what earlier runs kept so (R-2653), read once by the verb, so the apply's
    replan reads the same; each release this plan keeps on the catalogue's
    own answer is named in ``withdrawn`` for the verb to record.
    """
    listings = tuple(reads.values())
    partial = any(one.state in NOT_WHOLE for one in listings)
    removed = removals(found, reads)
    answers: list[Answer] = []
    reached: dict[str, _Reached] = {}
    withdrawn: dict[str, removed_withdrawn.Kept] = {}
    if removed:
        keep = keep_nodes(db, cfg.library.keep_folders)
        folders = _filed_folders(records)
        collection = set_playlist.collection_rows(cfg, db)
        matches = set_playlist.library_matches(cfg, db)
        for one, row in removed:
            wanted = row.wanted
            if row.state == account_playlists.OWNED:
                content_id, path, why = collection(row.paths)
            elif row.carried:
                content_id, path, why = matches(wanted)
            else:
                content_id, path, why = "", "", row.state or NOT_CARRIED
            if not content_id:
                answers.append(
                    Answer(
                        answer=LEFT,
                        why=(OWNED_NO_ROW if row.state == account_playlists.OWNED else why),
                        artist=wanted.artist,
                        title=wanted.listed,
                        removed_from=(one.name,),
                    )
                )
                continue
            held = reached.setdefault(
                content_id,
                _Reached(content_id=content_id, file=path, artist=wanted.artist, title=wanted.listed),
            )
            held.passes.append(one.pass_name)
            held.accounts.append(one.account)
            held.removed_from.append(one.name)
            held.wanted.append(wanted)
            if row.carried:
                held.carried = True
                if _under(path, folders.get(one.pass_name, ())):
                    held.brought = True
        members = memberships(db, reached)
        unmeasured = rb_writer.CollectionRemoval.held(db, reached)
        names = {one.account: one.name for one in found}
        codes: dict[str, str] | None = None
        for held in reached.values():
            answer = _answer(
                held,
                reads=listings,
                held_by=members.get(held.content_id, ()),
                keep=keep,
                partial=partial,
                names=names,
                unmeasured=unmeasured.get(held.content_id, {}),
            )
            if answer.answer == OFFERED:
                if codes is None:
                    codes = {
                        content_id: code
                        for code, ids in playlist_pair.rows_by_isrc(db, match.isrc_token).items()
                        for content_id in ids
                    }
                answer = _by_the_service(
                    cfg,
                    answer,
                    held,
                    reads=reads,
                    names=names,
                    codes=codes,
                    offers=offers,
                    before=before,
                )
                kept = _kept_off(answer, held, offers)
                if kept is not None:
                    withdrawn.setdefault(kept.release, kept)
            answers.append(answer)
    offered = [one.content_id for one in answers if one.answer == OFFERED]
    plan = RemovedPlan(
        listings=listings,
        answers=tuple(answers),
        partial=partial,
        unreadable=unreadable,
        renumbered=len(rb_writer.CollectionRemoval.renumbering(db, offered)) if offered else 0,
        keep=tuple(cfg.library.keep_folders),
        withdrawn=tuple(withdrawn.values()),
    )
    return replace(plan, digest=digest_of(identity(plan)))


def _kept_off(answer: Answer, held: _Reached, offers: Offers) -> removed_withdrawn.Kept | None:
    """The record's entry for a row this plan kept on the catalogue's own answer, or None (R-2653).

    Never one kept since an earlier run, one with no release id, or one a
    failed read answered.
    """
    if answer.why not in (WITHDRAWN, OFFER_UNTOLD) or answer.since or not answer.kept_by:
        return None
    release = answer.kept_by[0]
    if not offers.told(release):
        return None
    return removed_withdrawn.Kept(
        release=release,
        reason=(
            removed_withdrawn.NOT_OFFERED if answer.why == WITHDRAWN else removed_withdrawn.UNTOLD
        ),
        playlists=tuple(dict.fromkeys(held.accounts)),
        first="",
    )


def _answer(
    held: _Reached,
    *,
    reads: Sequence[Listing],
    held_by: Sequence[tuple[str, str]],
    keep: Keeping,
    partial: bool,
    names: Mapping[str, str] | None = None,
    unmeasured: Mapping[str, int] | None = None,
) -> Answer:
    """The one answer a reached row gets, the first of the kept reasons that holds."""
    shown = Answer(
        answer=KEPT,
        why="",
        artist=held.artist,
        title=held.title,
        content_id=held.content_id,
        file=held.file,
        removed_from=tuple(dict.fromkeys(held.removed_from)),
    )
    if not held.carried:
        return replace(shown, why=HELD_BEFORE)
    if not held.brought:
        return replace(shown, why=NOT_THIS_PASS)
    still = tuple(
        dict.fromkeys(
            one.name or (names or {}).get(one.account) or one.account
            for one in reads
            if any(one.holds(wanted) for wanted in held.wanted)
        )
    )
    if still:
        return replace(shown, why=ON_ANOTHER, kept_by=still)
    yours = in_yours(held_by, keep)
    if yours:
        return replace(shown, why=IN_YOURS, kept_by=yours)
    if unmeasured:
        return replace(shown, why=UNMEASURED, kept_by=tuple(sorted(unmeasured)))
    if partial:
        return replace(shown, why=PARTIAL_READ)
    return replace(shown, answer=OFFERED)


def _by_the_service(
    cfg: config.Config,
    offered: Answer,
    held: _Reached,
    *,
    reads: Mapping[str, Listing],
    names: Mapping[str, str],
    codes: Mapping[str, str],
    offers: Offers,
    before: Mapping[str, removed_withdrawn.Kept] | None = None,
) -> Answer:
    """An offered row kept when the service took it off, not a person (R-2650).

    U1112's reading of a pair, shared: only a person takes off a track the
    catalogue still offers. RELINKED: a playlist it was taken off lists its
    row's ISRC (the database's, else its file's, as a pair reads it), so the
    service swapped the release. Otherwise each release it was listed as asks
    the catalogue once, and the row stays offered only when every answer is
    True: WITHDRAWN names the release no longer offered, OFFER_UNTOLD one with
    no id, an answer naming nothing, or a read that failed.

    A RELEASE AN EARLIER RUN KEPT SO is kept again before anything is asked
    (R-2653), under the reason it was recorded with and named since then, so
    a withdrawal the catalogue lifts while the playlist still lacks it is
    never offered, and a digest answered on stays the same.
    """
    kept = replace(offered, answer=KEPT)
    code = codes.get(held.content_id) or pair_read.file_identity(cfg, held.file)[0]
    if code:
        relisted = tuple(
            dict.fromkeys(
                reads[account].name or names.get(account) or account
                for account in held.accounts
                if account in reads
                and code in {match.isrc_token(one) for one in reads[account].isrcs}
            )
        )
        if relisted:
            return replace(kept, why=RELINKED, kept_by=relisted)
    refs = tuple(dict.fromkeys(one.ref or "" for one in held.wanted))
    for ref in refs:
        recorded = (before or {}).get(ref) if ref else None
        if recorded is not None:
            return replace(
                kept, why=RECORDED[recorded.reason], kept_by=(ref,), since=recorded.first
            )
    # A RELEASE THIS PLAN ALREADY HEARD THE CATALOGUE ANSWER is read before any
    # is asked, as the record reads it on the next drive, so an outage partway
    # through a run, or another row's answer, moves no digest a gate holds.
    for ref in refs:
        if ref and offers.told(ref) and offers.answers[ref] is not True:
            return replace(
                kept, why=WITHDRAWN if offers.answers[ref] is False else OFFER_UNTOLD, kept_by=(ref,)
            )
    for ref in refs:
        answer = offers(ref) if ref else None
        if answer is not True:
            return replace(
                kept,
                why=WITHDRAWN if answer is False else OFFER_UNTOLD,
                kept_by=(ref,) if ref else (),
            )
    return offered


# ---------------------------------------------------------------------------
# The removal, behind the gate (U288)
# ---------------------------------------------------------------------------

#: The workflow a removal's session record names.
WORKFLOW = "sync-removed"

#: Where the change summary says rows left, since a content row is in no tree.
COLLECTION = "collection"

_ORIGIN = ("sync.removed",)


@dataclass(frozen=True, slots=True)
class Removed:
    """What one apply took out of the collection, read back."""

    session_id: str
    rows: tuple[Answer, ...]
    #: Rows deleted, by table, the content rows included.
    deleted: Mapping[str, int]
    #: The update count the commit left, which the record carries.
    sequence: int | None
    #: The playlist memberships renumbered behind the removed rows (R-1830).
    renumbered: int = 0


def _rollback_quietly(db: Any) -> None:
    try:
        db.session.rollback()
    except Exception:  # noqa: BLE001 - a failed cleanup must not hide its cause
        pass


def apply_removed(
    cfg: config.Config,
    db: Any,
    plan: RemovedPlan,
    *,
    declared: taxonomy.Taxonomy,
    registry: tree_registry.Registry,
    records: Sequence[session.SessionRecord],
    found: Sequence[Downloaded],
    reads: Mapping[str, Listing],
    offers: Offers,
    unreadable: int,
    analysis_roots: Iterable[Path | str],
    before: Mapping[str, removed_withdrawn.Kept] | None = None,
) -> Removed:
    """Take every offered row out of the collection in one guarded commit, and read it back.

    THE PLAN IS TAKEN AGAIN ON THIS HANDLE FIRST, since the approved one was
    read on a copy; a moved digest refuses with nothing written. ``offers`` is
    the plan's own, so the catalogue is not asked again (R-2650), and
    ``before`` the record its plan read (R-2653).

    WHAT IS WRITTEN IS REKORDBOX'S OWN REMOVE FROM COLLECTION (A178, A185): each
    offered row and its rows in the six tables beside it and its live My Tag links
    (A252, U1051; a link already marked removed is left), deleted outright, and
    later playlist members renumbered, each moved row's ``TrackNo``, ``rb_local_usn``
    and ``updated_at`` written as rekordbox writes them (A197, R-1830, A202, U955); history
    keeps its numbers, being unmeasured. A row any other table names refuses the
    apply. Never a file or a beat grid; orphan artist and album rows are left
    for rekordbox's next removal.

    THE SESSION SPINE IS CALLED, NOT REBUILT, then the whole database is read
    back from SQL against the reading before the first delete. The record
    names every row removed, so ``restore list`` names them and ``crate delete
    review`` offers their files (R-1037).
    """
    watched = watched_roots(analysis_roots)
    again = plan_removed(
        cfg,
        db,
        records=records,
        found=found,
        reads=reads,
        offers=offers,
        unreadable=unreadable,
        before=before,
    )
    if again.digest != plan.digest:
        raise refuse(
            "decision-stale",
            "the collection, the playlists or the session records are not as the "
            "approved plan read them, so nothing was written; run it again and approve "
            "what it shows now",
            origin=_ORIGIN,
            detail={"approved": plan.digest, "now": again.digest},
        )
    offered = plan.offered
    if not offered:
        return Removed(session_id="", rows=(), deleted={}, sequence=None)
    about = {
        one.content_id: {
            "artist": one.artist,
            "title": one.title,
            "file": one.file,
            "removed_from": list(one.removed_from),
        }
        for one in offered
    }
    done = commit_removal(
        cfg,
        db,
        [one.content_id for one in offered],
        about=about,
        workflow=WORKFLOW,
        intake_tree=declared.intake.id,
        registry=registry,
        analysis_roots=watched,
    )
    return replace(done, rows=offered)


def commit_removal(
    cfg: config.Config,
    db: Any,
    content_ids: Sequence[str],
    *,
    about: Mapping[str, Mapping[str, Any]],
    workflow: str,
    intake_tree: str,
    registry: tree_registry.Registry,
    analysis_roots: Iterable[Path | str],
) -> Removed:
    """Take the named rows out of the collection in one guarded commit, and read it back.

    THE ONE REMOVAL PATH, shared by ``sync removed`` and ``swipe apply`` (U991):
    the session gates, the capture, rekordbox's own Remove from Collection, the
    deletion pass's first position, the record under ``workflow`` naming every
    row with what ``about`` says of it, and the read back from SQL. The caller
    has already planned again on this handle. ``rows`` is the caller's to fill.
    """
    watched = watched_roots(analysis_roots)
    convergence.assert_tree_writable(cfg, db, intake_tree, registry)
    with (
        session.assert_gates(
            cfg, workflow=workflow, analysis_roots=watched, keep=session.Keep.RECORD
        ) as gates,
        rb_writer.commit_witness(db) as witness,
    ):
        record, capture = trees.attached_capture(gates, cfg, db)
        removal = rb_writer.CollectionRemoval.prepare(db, list(content_ids))
        first = _first_deletion_position(cfg, db)
        try:
            removal.commit()
        except BaseException:
            _rollback_quietly(db)
            if witness.landed:
                _record_removal_commit(record, removal, about, _counter(db), cfg)
                _give_first_position(first)
            raise
        sequence = _counter(db)
        _record_removal_commit(record, removal, about, sequence, cfg)
        _give_first_position(first)
        convergence.record_fingerprint(cfg, db)
        violations = removal.read_back()
        if violations:
            raise refuse(
                "session-committed-unverified",
                "the removal committed, and the database read back from SQL is not what "
                "it planned, so this answer cannot be vouched for:\n  - "
                + "\n  - ".join(violations[:20]),
                origin=_ORIGIN,
                detail={"violations": violations, "session_id": record.session_id},
            )
        session_id = record.session_id
    return Removed(
        session_id=session_id,
        rows=(),
        deleted=dict(removal.deleted),
        sequence=sequence,
        renumbered=len(removal.renumbered),
    )


def _first_deletion_position(cfg: config.Config, db: Any) -> Callable[[], None] | None:
    """The deletion pass's first position, read before the removal, to give once it lands.

    A FIRST ``delete review`` BASELINES every removal it sees as history (R35),
    so without a position this removal's file would never be offered. The
    position is read before the commit by the pass's own rule and written only
    once it lands, so a refused removal changes nothing. A held position is
    kept. None when there is nothing to give. Whether deletion is switched on
    is never asked, so turning it on later still offers these files.
    """
    try:
        from cratekit.deletion import library as deletion_library
        from cratekit.deletion import watermark
    except ImportError:  # pragma: no cover - the deletion package is not installed
        return None
    store = watermark.WatermarkStore(cfg)
    identity = deletion_library.database_identity(db)
    held = store.read()
    if held is not None and held.applies_to(identity):
        return None
    seen = deletion_library.read_collection(db.get_content())
    counter = deletion_library.current_sequence(db)
    start = max([counter, *(row.sequence for row in seen.removed)])

    def give() -> None:
        store.baseline(database_identity=identity, sequence=start, actor=WORKFLOW)

    return give


def _give_first_position(first: Callable[[], None] | None) -> None:
    if first is not None:
        first()


def _counter(db: Any) -> int | None:
    try:
        return int(db.get_local_usn())
    except Exception:  # noqa: BLE001 - an unread counter is recorded as unknown
        return None


def _record_removal_commit(
    record: session.SessionRecord,
    removal: Any,
    about: Mapping[str, Mapping[str, Any]],
    sequence: int | None,
    cfg: config.Config,
) -> None:
    """Record the commit, every row named, under the collection, the way a restore reads one.

    Its name is the one the write session guard reads. An unread sequence is
    recorded as unknown, and the deletion pass then offers none of these files.
    """
    removal.write_into(record.detail, sequence=sequence, about=about)
    changes = (session.TreeChange(tree=COLLECTION, removed=len(removal.content_ids)),)
    session.record_commit(record, COLLECTION, session.ChangeSummary(changes), cfg)

__all__ = [
    "COLLECTION", "EMPTY", "GONE", "HEARTS", "HELD_BEFORE", "IN_YOURS", "KEEP_UNRESOLVED", "KEPT", "LEFT",
    "NOT_THIS_PASS", "OFFERED", "ON_ANOTHER", "PARTIAL_READ", "READ", "SHORT", "UNMEASURED",
    "UNREADABLE", "Answer", "Downloaded", "Keeping", "Listing", "Removed", "RemovedPlan", "WORKFLOW",
    "account_listing", "apply_removed", "commit_removal", "downloaded", "identity", "in_yours", "job_playlists", "keep_nodes",
    "keep_refusals",
    "memberships", "plan_removed", "read_account", "read_hearts", "read_one", "recorded_contents", "recorded_refs", "recording", "whole_listing", "withheld_only",
    "removals", "root_keys", "root_named", "same_name", "shadow_key", "synced"
]
