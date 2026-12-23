"""The playlists source: list the account, keep what is new, queue it as intake.

The core R25 source, with no worker of its own: each kept playlist is queued
through ``intake.cli.queue_playlist`` exactly as ``crate intake playlist``
queues it, plus the shared intake run (R29) and ``source_id``, by which this
module finds its jobs again.

**WHAT IS NEW, IN THE ORDER IT IS DECIDED.** A playlist is excluded when it is
taken (:func:`is_taken`), is label batch debris (R-361), is one a verb of this
product keeps or left (a label's, a set's, a pair's, a released pair's, a
mirror's), is in the cursor, is a favourites placeholder, has an open intake
job, or lists no tracks. The rest are listed track by track and queued; an empty one is reported empty and an
unreadable one reported, never skipped in silence. A track with no title or
artist is set aside and named while the rest queue (R-1289).

**THE DEBRIS RULE IS THE SOURCE SYSTEM'S, SUFFIX AND CASE (R-361).** A name
ending ` LIBRARY`, case sensitive, is excluded, copied rather than narrowed.
The source system also drops ids its manifests registered, which has no
counterpart here. :func:`pending_marks` keeps debris out of the mark too.

**THE CURSOR IS IDENTIFIERS, AND IT MOVES ON CLEAN COMPLETION ONLY.** At the
top of every pass :func:`reconcile` records the playlist of every SUCCEEDED
playlist intake job for this library, whichever verb queued it (R-382). A
failed or cancelled one is offered again and an open one is held back as in
flight. Nothing is filtered by title except the naming conventions above, and
none is stored (D5).

**SWEPT MEANS RESOLVED, NOT ACQUIRED, AND THE PASS SAYS SO (R-359).** A
succeeded job resolved every track and acquired none, yet it is never offered
again; every block carries :data:`SWEPT_MEANS` and :func:`said` words it.

**THE MARK IS ITS OWN VERB, AND THE PASS STILL MARKS NOTHING (U82).** The
importable file arrives verbs later, so :func:`mark_swept` is called by
``sync/mark_cli.py`` and the pass reports :data:`MARK_UNBOUND`.

**THE RECHECK IS A SECOND READ, NOT THE PLAN'S OWN**, since one served from
the planning read can never catch a playlist that changed in between. It is
read once per batch.

**THE MARK SET IS THE CURSOR, NOT WHAT THIS PASS ADDED TO IT**; see
:func:`pending_marks`.

Layer: modules.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path
from types import MappingProxyType
from typing import TYPE_CHECKING, Any
from urllib.parse import urlsplit

from cratekit.core import config, jobs
from cratekit.core.cause import CratekitError, Scope, refuse
from cratekit.intake import cli as intake_cli
from cratekit.sync import marks
from cratekit.sync.watermarks import WatermarkStore

if TYPE_CHECKING:
    from cratekit.label.catalogue import AccountPlaylist, Catalogue


def __getattr__(name: str) -> Any:
    """``AccountPlaylist`` stays readable here, where callers outside sync read it.

    Imported on first use, so this module imports the labels package only when
    something asks for it (U304).
    """
    if name == "AccountPlaylist":
        from cratekit.label.catalogue import AccountPlaylist

        return AccountPlaylist
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

#: This source's identifier, as ``sync.sources`` declares it and its jobs carry it.
SOURCE_ID = "playlists"

#: The legacy swept prefix, RETIRED (U242). No verb writes it; a title still
#: carrying it reads as taken until ``crate sync strip`` takes it off.
SWEPT_PREFIX = "DOWNLOADED "

#: The suffix of the label batch's throwaway `<label> LIBRARY` playlists (R-361).
#: Case sensitive on purpose, since a person could name one `Colorize Library`.
LIBRARY_PLAYLIST_SUFFIX = " LIBRARY"

#: What a recorded playlist means, on the machine block: resolved, none acquired (R-359).
SWEPT_MEANS = "resolved-not-acquired"

#: The same fact in words, keyed by the token, so it shows exactly when the field does.
SWEPT_MEANS_SAID: Mapping[str, str] = MappingProxyType(
    {
        SWEPT_MEANS: (
            "a recorded playlist had its tracks resolved against the library, not "
            "acquired, so a track its intake job reported missing is still not in "
            "the library, crate intake missing lists it, and no later sync offers "
            "that playlist again"
        ),
    }
)

#: The mark step as every pass reports it, since a pass writes no importable file.
MARK_UNBOUND = "unbound"

#: What the pass says when :func:`mark_swept` ran against the account seam.
MARK_APPLIED = "applied"

#: The kind of every mark this source defers, a taken entry in the record (U242).
MARK_KIND = "taken"

#: The refusals about ONE playlist's listing; any other ends the whole source.
PER_PLAYLIST_REASONS = frozenset({"label-playlist-unreadable", "intake-list-unusable"})


class Excluded(StrEnum):
    """Why a listed playlist was not queued."""

    SWEPT = "already-swept"
    LABEL_DEBRIS = "label-debris"
    #: A year playlist ``label playlists`` built, a label's catalogue (R-835).
    LABEL_FOLDER = "label-folder"
    #: A playlist ``export set`` made, which would be a second download (R-837).
    SET_PLAYLIST = "set-playlist"
    #: A playlist ``sync pair`` keeps, which would otherwise be queued twice (U130).
    PAIRED = "paired"
    #: A playlist whose pair ``sync pair`` released, its rekordbox side gone (U1211).
    RELEASED = "pair-released"
    #: A playlist ``crate organize`` mirrors from rekordbox, already owned (U147).
    MIRROR = "mirror"
    RECORDED = "recorded"
    PLACEHOLDER = "favorites-placeholder"
    IN_FLIGHT = "in-flight"
    EMPTY = "empty"
    UNREADABLE = "unreadable"


#: U1167. Why a playlist ``--only`` names is not one the pass would take, in words.
NOT_TAKEN_SAID: Mapping[str, str] = MappingProxyType(
    {
        Excluded.SWEPT: "it is already marked as taken",
        Excluded.LABEL_DEBRIS: "it is a label batch's throwaway LIBRARY playlist",
        Excluded.LABEL_FOLDER: "it is a year playlist crate label playlists built",
        Excluded.SET_PLAYLIST: "it is a set playlist crate export set made",
        Excluded.PAIRED: "it is a playlist crate sync pair keeps",
        Excluded.RELEASED: (
            "crate sync pair released its pair, since the rekordbox playlist it was "
            "paired with was deleted or moved where no pair is kept"
        ),
        Excluded.MIRROR: "it is a playlist crate organize mirrors from rekordbox",
        Excluded.RECORDED: "an earlier pass already took it, its intake job succeeded",
        Excluded.PLACEHOLDER: "it is the favourites placeholder, not a playlist of tracks",
        Excluded.IN_FLIGHT: "an open intake job already holds it",
        Excluded.EMPTY: "it lists no tracks",
        Excluded.UNREADABLE: "it could not be read",
    }
)

#: U1167. The refusal every playlist ``--only`` names and the pass would not take is
#: named under, before anything is queued.
ONLY_REFUSED = "sync-only-refused"


def named_ids(
    listed: Sequence[AccountPlaylist],
    only: Sequence[str],
    reasons: Mapping[str, Excluded | None] | None = None,
) -> dict[str, str]:
    """Each playlist ``only`` names, by its identifier on the account, to the words typed.

    A reference is an identifier the listing carries, a playlist URL or id
    naming one, or the exact name of one account playlist. One the account does
    not list, and a name two of its playlists share, refuse by name, every one
    at once, before any track is listed; a shared name says of each playlist
    whether the pass would take it, by ``reasons``, and a short share link
    says it is one, since only the provider can expand it. Pure but for the
    refusal.
    """
    from cratekit.label.catalogue import SHORT_LINK_HOST, PlaylistReferenceInvalid
    from cratekit.label.catalogue import playlist_id as typed_playlist_id

    by_id = {playlist.playlist_id: playlist for playlist in listed}
    by_lower = {playlist.playlist_id.lower(): playlist for playlist in listed}
    named: dict[str, str] = {}
    unknown: dict[str, str] = {}
    shared: dict[str, list[str]] = {}
    for reference in only:
        text = str(reference or "").strip()
        found = by_id.get(text)
        invalid = ""
        if found is None:
            try:
                found = by_lower.get(typed_playlist_id(text))
            except PlaylistReferenceInvalid as exc:
                found = None
                if (urlsplit(text).hostname or "").lower() == SHORT_LINK_HOST:
                    invalid = str(exc)
        if found is None and not invalid:
            same = [playlist for playlist in listed if playlist.name == text]
            if len(same) > 1:
                shared[text] = [playlist.playlist_id for playlist in same]
                continue
            found = same[0] if same else None
        if found is None:
            unknown[text] = invalid or f"{text!r} is not a playlist the account lists"
            continue
        named.setdefault(found.playlist_id, text)
    if unknown or shared:

        def status(playlist_id: str) -> str:
            reason = (reasons or {}).get(playlist_id)
            if reasons is None:
                return playlist_id
            return f"{playlist_id}, " + (
                "new" if reason is None else NOT_TAKEN_SAID.get(reason, str(reason))
            )

        said = list(unknown.values()) + [
            f"{text!r} names {len(ids)} account playlists ("
            + "; ".join(status(one) for one in ids)
            + "); name one by its URL or id"
            for text, ids in shared.items()
        ]
        raise refuse(
            ONLY_REFUSED,
            "--only names what this pass cannot take: " + "; ".join(said)
            + "; nothing was queued",
            steps=(
                "name each playlist by its URL, its id or its exact name on the account",
            ),
            origin=("sync.playlists",),
            detail={
                "unknown": list(unknown),
                "shared": shared,
                # Why the pass would not take each, empty for a new one.
                "shared_reasons": {
                    one: str((reasons or {}).get(one) or "") for ids in shared.values() for one in ids
                },
            },
        )
    return named


def is_swept_name(name: str) -> bool:
    """Whether the name carries the legacy swept prefix.

    Readers asking "taken" use :func:`is_taken`; this is for the migration and
    the strip.
    """
    return str(name or "").startswith(SWEPT_PREFIX)


def untaken_name(name: str) -> str:
    """The title less every copy of the legacy prefix and the spaces around what is left."""
    text = str(name or "")
    while text.startswith(SWEPT_PREFIX):
        text = text[len(SWEPT_PREFIX) :]
    return text.strip()


def is_taken(
    playlist_id: str, name: str, taken: frozenset[str] | set[str] | Mapping[str, Any]
) -> bool:
    """Whether Cratekit holds this playlist as taken, finished with (U242). Pure.

    THE ONE QUESTION EVERY READER ASKS. Held in ``taken``, whatever its title,
    or still carrying the legacy prefix, so it never reads as new in between.
    """
    return str(playlist_id or "") in taken or is_swept_name(name)


def taken_ids(cfg: config.Config) -> frozenset[str]:
    """Every playlist the record holds as taken, or the record's own refusal.

    UNREAD IS NOT NONE, since empty would offer every taken playlist as new.
    """
    from cratekit.sync import mark_record

    return mark_record.MarkRecord(cfg).taken_ids()


def is_library_debris(name: str) -> bool:
    """Whether the name ends with the label batch's debris suffix, case exactly."""
    return str(name or "").endswith(LIBRARY_PLAYLIST_SUFFIX)


def exclusion(
    playlist: AccountPlaylist,
    *,
    recorded: frozenset[str] | set[str],
    in_flight: frozenset[str] | set[str],
    label_built: frozenset[str] | set[str] = frozenset(),
    set_built: frozenset[str] | set[str] = frozenset(),
    paired: frozenset[str] | set[str] = frozenset(),
    released: frozenset[str] | set[str] = frozenset(),
    mirrored: frozenset[str] | set[str] = frozenset(),
    taken: frozenset[str] | set[str] = frozenset(),
) -> Excluded | None:
    """Why this playlist is not new, or ``None`` when it is. Pure.

    The ORDER only picks which reason a person is told. A playlist in
    ``taken`` is :attr:`Excluded.SWEPT` whatever its title.
    """
    from cratekit.favorites import placeholders
    if is_taken(playlist.playlist_id, playlist.name, taken):
        return Excluded.SWEPT
    if is_library_debris(playlist.name):
        return Excluded.LABEL_DEBRIS
    if playlist.playlist_id in label_built:
        return Excluded.LABEL_FOLDER
    if playlist.playlist_id in set_built:
        return Excluded.SET_PLAYLIST
    if playlist.playlist_id in paired:
        return Excluded.PAIRED
    if playlist.playlist_id in released:
        return Excluded.RELEASED
    if playlist.playlist_id in mirrored:
        return Excluded.MIRROR
    if playlist.playlist_id in recorded:
        return Excluded.RECORDED
    if placeholders.is_placeholder(playlist.name):
        return Excluded.PLACEHOLDER
    if playlist.playlist_id in in_flight:
        return Excluded.IN_FLIGHT
    if playlist.tracks == 0:
        return Excluded.EMPTY
    return None


def source_jobs(store, cfg: config.Config, *, handler_key: str) -> tuple[jobs.Job, ...]:
    """Every job THIS source queued for THIS library, newest first.

    All three fields, since the key is shared with ``crate intake playlist``
    and the queue is installation scoped. NOT WHAT THE CURSOR IS RECONCILED
    OVER, which is :func:`playlist_jobs` (R-382).
    """
    return tuple(
        job
        for job in jobs.list_jobs(store)
        if job.handler_key == handler_key
        and (job.payload or {}).get("source_id") == SOURCE_ID
        and job.library_id == cfg.library.volume_id
    )


def playlist_of(job: jobs.Job) -> str:
    """The account playlist a job this source queued is about, or ``""``."""
    return str((job.payload or {}).get(intake_cli.SOURCE) or "")


_playlist_of = playlist_of


def recorded_as(job: jobs.Job) -> str:
    """The identifier the cursor records for a playlist intake job, or ``""``.

    This source's own job carries the listing's identifier, returned verbatim.
    A hand queued job carries what a person TYPED, so it is parsed to the
    identifier a listing would carry, or kept as typed when unrecognised.
    THE HEARTS ARE NOT A PLAYLIST, so a favourites job records nothing.
    """
    from cratekit.label.catalogue import PlaylistReferenceInvalid
    from cratekit.label.catalogue import playlist_id as typed_playlist_id
    reference = _playlist_of(job)
    if not reference:
        return ""
    if (job.payload or {}).get("source_id") == SOURCE_ID:
        return reference
    if intake_cli.is_favorites(reference):
        return ""
    try:
        return typed_playlist_id(reference)
    except PlaylistReferenceInvalid:
        return reference


def playlist_jobs(store, cfg: config.Config, *, handler_key: str) -> tuple[jobs.Job, ...]:
    """Every playlist intake job for THIS library, whichever verb queued it (R-382).

    What the cursor is reconciled over and an open job holds back, wider than
    :func:`source_jobs` because a hand run playlist is resolved just as a sweep
    would. Readers skip the hearts via :func:`recorded_as`.
    """
    return tuple(
        job
        for job in jobs.list_jobs(store)
        if job.handler_key == handler_key and job.library_id == cfg.library.volume_id
    )


def completed(found: Iterable[jobs.Job]) -> tuple[str, ...]:
    """The playlists whose job succeeded, oldest first, each once."""
    seen: list[str] = []
    for job in reversed(tuple(found)):
        identity = recorded_as(job)
        if job.state == jobs.JobState.SUCCEEDED and identity and identity not in seen:
            seen.append(identity)
    return tuple(seen)


def open_playlists(found: Iterable[jobs.Job]) -> frozenset[str]:
    """The playlists an open playlist intake job is still working on."""
    return frozenset(recorded_as(job) for job in found if job.is_open() and recorded_as(job))


def reconcile(store, cfg: config.Config, *, handler_key: str) -> tuple[str, ...]:
    """Record every playlist whose job completed cleanly. Returns the newly recorded."""
    # NOT ``marks``, which would shadow the deferred mark engine.
    cursor = WatermarkStore(cfg)
    existing = cursor.read(SOURCE_ID)
    known = set(existing.swept) if existing is not None else set()
    fresh = [
        identity
        for identity in completed(playlist_jobs(store, cfg, handler_key=handler_key))
        if identity not in known
    ]
    cursor.record_swept(SOURCE_ID, fresh, library_id=cfg.library.volume_id)
    return tuple(fresh)


@dataclass
class Sweep:
    """What one pass decided about every playlist the account listed."""

    listed: tuple[AccountPlaylist, ...] = ()
    #: Playlist identifier to frozen tracks, in listing order, for the queue.
    ready: dict[str, dict[str, Any]] = field(default_factory=dict)
    excluded: dict[str, Excluded] = field(default_factory=dict)
    unreadable: dict[str, str] = field(default_factory=dict)
    #: Playlists that listed short of the declared count (R-515), queued all the same.
    short: dict[str, dict[str, int]] = field(default_factory=dict)
    #: Each track set aside, by playlist then track, with its name and why (R-1289).
    unread: dict[str, dict[str, dict[str, str]]] = field(default_factory=dict)
    recorded_now: tuple[str, ...] = ()
    #: THE WHOLE CURSOR after reconciling, what :func:`mark_swept` marks from
    #: (see :func:`pending_marks`).
    recorded: frozenset[str] = frozenset()
    #: Every playlist held as taken, read once with the listing (U242).
    taken: frozenset[str] = frozenset()
    #: U1167. With ``--only``, each named playlist by identifier to the words
    #: typed for it; None for a full pass, which takes every new playlist.
    named: dict[str, str] | None = None
    #: U1167. Each new playlist ``--only`` did not name, by identifier to its
    #: name: neither listed track by track nor queued, so the next pass offers it.
    left: dict[str, str] = field(default_factory=dict)

    def names(self) -> dict[str, str]:
        return {playlist.playlist_id: playlist.name for playlist in self.listed}


def _listed_or_refuse(found: Catalogue) -> tuple[AccountPlaylist, ...]:
    try:
        return tuple(found.account_playlists())
    except CratekitError:
        raise
    except Exception as exc:
        raise refuse(
            "sync-source-lookups-failed",
            f"the account's playlists could not be listed ({type(exc).__name__}: "
            f"{exc}); an unread listing is not an account with nothing new",
            steps=("retry the sync when the provider is reachable",),
            scope=Scope.SOURCE,
            origin=("sync.playlists",),
            detail={"source_id": SOURCE_ID},
        ) from exc


def account_listing(found: Catalogue) -> tuple[AccountPlaylist, ...]:
    """Every playlist the account lists, with the count it declares, or the refusal (U287)."""
    return _listed_or_refuse(found)


def account_names(found: Catalogue) -> dict[str, str]:
    """Every playlist the account lists, identifier to name, or the refusal (R-838)."""
    return {playlist.playlist_id: playlist.name for playlist in _listed_or_refuse(found)}


def plan(
    store,
    cfg: config.Config,
    found: Catalogue,
    *,
    handler_key: str,
    label_built: frozenset[str] = frozenset(),
    set_built: frozenset[str] = frozenset(),
    paired: frozenset[str] = frozenset(),
    released: frozenset[str] = frozenset(),
    mirrored: frozenset[str] = frozenset(),
    only: Sequence[str] = (),
) -> Sweep:
    """Reconcile the cursor, list the account, and decide every playlist.

    Reconciled FIRST so a job finished since the last pass excludes its
    playlist rather than queueing it again. ``label_built``, ``set_built``,
    ``paired``, ``released`` and ``mirrored`` are HANDED IN, since a core module
    does not import the packages that record them.

    U1167. ``only``, the playlists ``--only`` names, is the one filter: a named
    playlist this pass would not take refuses by name before any track is
    listed, and one listed empty or unreadable refuses before anything is
    queued, so a refusal has queued nothing. Every other new playlist is left,
    named in :attr:`Sweep.left`, never listed track by track. The named ones
    are decided exactly as a full pass decides them, so their jobs are its.
    """
    recorded_now = reconcile(store, cfg, handler_key=handler_key)
    existing = WatermarkStore(cfg).read(SOURCE_ID)
    recorded = frozenset(existing.swept) if existing is not None else frozenset()
    in_flight = open_playlists(playlist_jobs(store, cfg, handler_key=handler_key))
    taken = taken_ids(cfg)

    sweep = Sweep(
        listed=_listed_or_refuse(found),
        recorded_now=recorded_now,
        recorded=recorded,
        taken=taken,
    )
    reasons = {
        playlist.playlist_id: exclusion(
            playlist,
            recorded=recorded,
            in_flight=in_flight,
            label_built=label_built,
            set_built=set_built,
            paired=paired,
            released=released,
            mirrored=mirrored,
            taken=taken,
        )
        for playlist in sweep.listed
    }
    if only:
        sweep.named = named_ids(sweep.listed, only, reasons)
        holders = _holders(playlist_jobs(store, cfg, handler_key=handler_key))
        _all_taken(cfg, sweep, reasons, holders)
    for playlist in sweep.listed:
        reason = reasons[playlist.playlist_id]
        if reason is not None:
            sweep.excluded[playlist.playlist_id] = reason
            continue
        if sweep.named is not None and playlist.playlist_id not in sweep.named:
            # LEFT, NOT LISTED (U1167): the next pass offers it as new.
            sweep.left[playlist.playlist_id] = playlist.name
            continue
        try:
            # ROW BY ROW (R-1289). A track with no title or artist is set aside;
            # a row with no provider id still refuses the listing.
            listing = intake_cli.list_playlist_readable(
                found, playlist.playlist_id, again="run the sync again"
            )
        except CratekitError as exc:
            if exc.cause.reason not in PER_PLAYLIST_REASONS:
                raise
            sweep.excluded[playlist.playlist_id] = Excluded.UNREADABLE
            sweep.unreadable[playlist.playlist_id] = exc.cause.message
            continue
        tracks = listing.tracks
        if listing.short is not None:
            # SAID, NEVER REFUSED (R-515); the rows served are queued.
            sweep.short[playlist.playlist_id] = listing.short.block()
        if listing.unread:
            sweep.unread[playlist.playlist_id] = {
                ref: {**one.said(), "why": one.why} for ref, one in listing.unread.items()
            }
            if not tracks:
                # EVERY TRACK UNREAD is unreadable, not empty, so it is offered again.
                sweep.excluded[playlist.playlist_id] = Excluded.UNREADABLE
                sweep.unreadable[playlist.playlist_id] = (
                    "no track on it could be queued: "
                    + ", ".join(f"{ref} ({one.why})" for ref, one in listing.unread.items())
                )
                continue
        if not tracks:
            # THE COUNT WAS UNKNOWN OR STALE, and the listing is what answers.
            sweep.excluded[playlist.playlist_id] = Excluded.EMPTY
            continue
        sweep.ready[playlist.playlist_id] = tracks
    if sweep.named is not None:
        # LISTED EMPTY OR UNREADABLE is refused too, before anything is queued.
        _all_taken(cfg, sweep, {**reasons, **sweep.excluded}, holders)
    return sweep


def _holders(found: Iterable[jobs.Job]) -> dict[str, tuple[jobs.Job, ...]]:
    """Every playlist intake job of each playlist, newest first, which an ``--only``
    refusal reads for the job that holds it."""
    held: dict[str, list[jobs.Job]] = {}
    for job in found:
        identity = recorded_as(job)
        if identity:
            held.setdefault(identity, []).append(job)
    return {identity: tuple(found_) for identity, found_ in held.items()}


def _holder(reason: Excluded, found: Sequence[jobs.Job]) -> jobs.Job | None:
    """The job that holds a named playlist, READ BY THE REASON: the newest succeeded
    one for a playlist already taken, the newest open one for one held."""
    if reason is Excluded.RECORDED:
        return next((job for job in found if job.state is jobs.JobState.SUCCEEDED), None)
    if reason is Excluded.IN_FLIGHT:
        return next((job for job in found if job.is_open()), None)
    return None


def _run_of(job: jobs.Job | None) -> str:
    """The pass that queued ``job``, or ``""`` for one queued by hand."""
    return str(((job.payload if job is not None else None) or {}).get("run_id") or "")


def jobs_over(
    store, cfg: config.Config, *, handler_key: str
) -> tuple[frozenset[str], frozenset[str]]:
    """The playlists an open intake job holds, and those whose newest finished job a
    pass queued, so a second job over either would take the same tracks again (U1184)."""
    found = playlist_jobs(store, cfg, handler_key=handler_key)
    return open_playlists(found), frozenset(
        identity
        for identity, over in _holders(found).items()
        if _run_of(_holder(Excluded.RECORDED, over))
    )


def _landed_step(cfg: config.Config, named: str, run_id: str) -> str | None:
    """The way on for a playlist whose pass already landed, or None while it has not (R-2859).

    Continuing a landed pass lands nothing, so the mark is named instead. A
    proof that cannot be read is said to be unread, never read as not landed.
    """
    from cratekit.intake import missing_cli  # noqa: PLC0415 - one module's name for a pass
    from cratekit.sync import mark_cli  # noqa: PLC0415 - it imports this module

    try:
        command = mark_cli.mark_command(cfg, missing_cli.synced_name(run_id))
    except (CratekitError, OSError) as exc:
        why = exc.cause.message if isinstance(exc, CratekitError) else str(exc)
        return (
            f"{named} was taken by the pass under run {run_id}, and whether that pass "
            f"already landed could not be read ({why}); once it can be, run this again, "
            f"or continue that pass: crate sync land --pass-run {run_id}"
        )
    if command is None:
        return None
    return (
        f"{named} was taken by the pass under run {run_id}, which already landed, so "
        f"continuing that pass lands nothing; it waits for its mark: {command} (which "
        f"leaves it alone while a track of it is still missing; the next pass lists that)"
    )


def _released_step(named: str, playlist_id: str, found: Sequence[jobs.Job]) -> str:
    """Both ways to take a playlist whose pair was released (U1211).

    The newest intake job that holds it open, or else the newest that finished
    it, is named too, since this reason is told ahead of the two that name one
    and a second job would list the same tracks again.
    """
    ways = (
        f"to take {named}, pair it again by hand with crate sync pair {playlist_id} "
        f"--rekordbox PLAYLIST_ID, or bring its tracks in with crate intake playlist "
        f"{playlist_id}"
    )
    holder = next((job for job in found if job.is_open()), None)
    if holder is None:
        done = next((job for job in found if job.state is jobs.JobState.SUCCEEDED), None)
        return ways if done is None else (
            f"{ways}; intake job {done.job_id} already listed its tracks, so queue it again "
            f"only for tracks added since (crate intake missing --job {done.job_id} names "
            f"what that one lacked)"
        )
    run_id = str((holder.payload or {}).get("run_id") or "")
    return f"{ways}; intake job {holder.job_id} already holds it, so finish that one first with " + (
        f"crate sync land --pass-run {run_id}" if run_id else f"crate job resume {holder.job_id}"
    )


def _holding_step(
    cfg: config.Config, named: str, reason: Excluded, found: Sequence[jobs.Job]
) -> str | None:
    """The way on for a named playlist an earlier job took or holds (U1167), or None.

    The job named is the one that holds it (:func:`_holder`). A pass's job
    names that pass's ``--pass-run``, which lands it as the pass it is, never a
    pass without ``--only``, or its mark when that pass already landed
    (:func:`_landed_step`). A job queued by hand is said to be one: an open one
    is cancelled, so ``--only`` can take the playlist as a pass; a succeeded one
    took it by the hand route, and no pass takes it again, so no command is
    offered.
    """
    holder = _holder(reason, found)
    if holder is None:
        return None
    run_id = _run_of(holder)
    if run_id:
        landed = _landed_step(cfg, named, run_id) if reason is Excluded.RECORDED else None
        if landed is not None:
            return landed
        return f"{named} is held by the pass under run {run_id}; land it by continuing that pass: crate sync land --pass-run {run_id}"
    if holder.is_open():
        return (
            f"{named} is held by intake job {holder.job_id}, queued by hand under no pass; "
            f"cancel it with crate job cancel {holder.job_id}, then run this --only again, "
            f"which takes it as a pass"
        )
    return (
        f"{named} was taken by intake job {holder.job_id}, queued by hand under no pass, "
        f"so no pass takes it again"
    )


def _all_taken(
    cfg: config.Config,
    sweep: Sweep,
    reasons: Mapping[str, Excluded | None],
    holders: Mapping[str, Sequence[jobs.Job]] | None = None,
) -> None:
    """Refuse, naming each, every playlist ``--only`` names that this pass would not take."""
    names = sweep.names()
    refused = {
        playlist_id: reason
        for playlist_id in sweep.named or {}
        if (reason := reasons.get(playlist_id)) is not None
    }
    if not refused:
        return
    said = []
    steps: list[str] = []
    for playlist_id, reason in refused.items():
        why = NOT_TAKEN_SAID.get(reason, str(reason))
        if playlist_id in sweep.unreadable:
            why += f" ({sweep.unreadable[playlist_id]})"
        named = names.get(playlist_id) or playlist_id
        said.append(f"{named} ({playlist_id}): {why}")
        found = (holders or {}).get(playlist_id, ())
        step = (
            _released_step(named, playlist_id, found)
            if reason is Excluded.RELEASED
            else _holding_step(cfg, named, reason, found)
        )
        if step:
            steps.append(step)
    # AN UNREADABLE ONE MAY BE READ LATER, so it is worth naming again (R-2939).
    later = [
        typed for identity, typed in (sweep.named or {}).items()
        if refused.get(identity) is Excluded.UNREADABLE
    ]
    if later:
        steps.append(
            "once each can be read, run this --only again for "
            + ", ".join(repr(one) for one in later)
        )
    rest = [typed for identity, typed in (sweep.named or {}).items() if identity not in refused]
    steps.append(
        "or run this --only again for the rest alone: " + ", ".join(repr(one) for one in rest)
        if rest
        else "nothing else --only named is one this pass would take"
        if later
        else "no playlist --only named is one this pass would take, so there is nothing "
        "to run again with these"
    )
    raise refuse(
        ONLY_REFUSED,
        f"--only names {len(refused)} playlist(s) this pass would not take: "
        + "; ".join(said)
        + "; nothing was queued",
        steps=tuple(steps),
        origin=("sync.playlists",),
        detail={
            "refused": {
                playlist_id: {
                    "name": names.get(playlist_id, ""),
                    "typed": (sweep.named or {}).get(playlist_id, ""),
                    "reason": str(reason),
                }
                for playlist_id, reason in refused.items()
            }
        },
    )


def queue(
    store,
    cfg: config.Config,
    sweep: Sweep,
    *,
    handler_key: str,
    run_id: str,
    filed: list[jobs.Job],
) -> None:
    """Queue one intake playlist job per ready playlist, under the shared run.

    ``filed`` is appended to AS EACH JOB IS QUEUED, since each enqueue is its
    own transaction and a caller must name what was filed before a refusal.
    Each job carries the listed name (U113) for the landing's INBOX playlist.
    """
    names = sweep.names()
    for playlist_id, tracks in sweep.ready.items():
        filed.append(
            intake_cli.queue_playlist(
                store,
                cfg,
                handler_key=handler_key,
                reference=playlist_id,
                tracks=tracks,
                run_id=run_id,
                source_id=SOURCE_ID,
                name=names.get(playlist_id),
            )
        )


def marking_sweep(store, cfg: config.Config, found: Catalogue, *, handler_key: str) -> Sweep:
    """The sweep a mark is taken from, built WITHOUT MOVING THE CURSOR.

    The mark verb stops at a gate first, so it must not write state an abort
    would leave behind. ``recorded`` is the cursor TOGETHER WITH what
    :func:`reconcile` would add (by :func:`completed`), since nothing
    reconciles between the pass and the mark.
    """
    existing = WatermarkStore(cfg).read(SOURCE_ID)
    held = set(existing.swept) if existing is not None else set()
    held.update(completed(playlist_jobs(store, cfg, handler_key=handler_key)))
    return Sweep(
        listed=_listed_or_refuse(found), recorded=frozenset(held), taken=taken_ids(cfg)
    )


def pending_marks(
    sweep: Sweep, *, only: frozenset[str] | None = None
) -> tuple[marks.PendingMark, ...]:
    """Every recorded playlist the account still lists and the record does not hold as taken.

    ``only`` NARROWS AND NEVER WIDENS. ``None`` is every pending playlist and
    an empty set is none, so ``if only`` would be wrong.

    **THE SET IS THE WHOLE CURSOR AND NOT** :attr:`Sweep.recorded_now`. The
    cursor moves before any mark and whether or not it lands, so a set of what
    this pass added could never be offered again; from the whole cursor, an
    unlanded mark is retried and a taken one drops out.

    A playlist no longer listed is owed nothing. **THE LABEL BATCH'S DEBRIS IS
    NEVER MARKED (R-361)**, asked here too because :func:`exclusion` decides
    what is offered and this decides what is taken.
    """
    listed = sweep.names()
    return tuple(
        marks.PendingMark(target_id=identity, kind=MARK_KIND)
        for identity in sorted(sweep.recorded)
        if listed.get(identity)
        and not is_taken(identity, listed[identity], sweep.taken)
        and not is_library_debris(listed[identity])
        and (only is None or identity in only)
    )


def mark_swept(
    sweep: Sweep,
    found: Catalogue,
    take: Callable[[str, str], None],
    *,
    local_output: Path | marks.NativeLanding | marks.JobSettled,
    applied: list[str] | None = None,
    only: frozenset[str] | None = None,
) -> tuple[str, ...]:
    """Hold the recorded playlists as taken. Returns the taken ids.

    **NO TITLE CHANGES (U242).** The account is only read, to recheck; ``take``
    records each id and listed title in the ledger, raising when it cannot.

    **THE FILE IS CHECKED FIRST AND BY** :func:`marks.apply_deferred`, with no
    early return in front, so nothing pending and no file still refuses.
    ``applied`` is APPENDED TO AS EACH TAKE LANDS, so a caller can name what
    landed when this raises. The one production caller is ``sync/mark_cli.py``.
    """
    listed = sweep.names()
    landed = applied if applied is not None else []
    held: list[dict[str, str]] = []

    def current() -> dict[str, str]:
        """The account's names now, read ONCE and only when a mark asks."""
        if not held:
            held.append(
                {
                    playlist.playlist_id: playlist.name
                    for playlist in _listed_or_refuse(found)
                }
            )
        return held[0]

    def recheck(mark: marks.PendingMark) -> bool:
        name = listed.get(mark.target_id) or ""
        return bool(name) and current().get(mark.target_id) == name

    def apply(mark: marks.PendingMark) -> None:
        take(mark.target_id, listed[mark.target_id])
        landed.append(mark.target_id)

    return marks.apply_deferred(
        pending_marks(sweep, only=only),
        local_output=local_output,
        recheck=recheck,
        apply=apply,
    )


def report(
    sweep: Sweep, filed: Sequence[jobs.Job], *, marked: Sequence[str] | None = None
) -> dict[str, Any]:
    """The playlists block of the pass summary. Identifiers first, names to read.

    ``marked`` of ``None`` reports :data:`MARK_UNBOUND`; an empty result reports
    :data:`MARK_APPLIED`, a mark step that found every recheck stale.
    """
    names = sweep.names()
    return {
        "listed": len(sweep.listed),
        "queued": [
            {
                "playlist_id": _playlist_of(job),
                "name": names.get(_playlist_of(job), ""),
                "job_id": job.job_id,
                "items": len((job.payload or {}).get(intake_cli.TRACKS) or {}),
            }
            for job in filed
        ],
        "excluded": {
            identity: {"reason": str(reason), "name": names.get(identity, "")}
            for identity, reason in sweep.excluded.items()
        },
        "unreadable": dict(sweep.unreadable),
        "withheld": {
            identity: {**block, "name": names.get(identity, "")}
            for identity, block in sweep.short.items()
        },
        "unread": {
            identity: {"name": names.get(identity, ""), "tracks": dict(tracks)}
            for identity, tracks in sweep.unread.items()
        },
        "recorded_now": list(sweep.recorded_now),
        "swept_means": SWEPT_MEANS,
        "mark": MARK_UNBOUND if marked is None else MARK_APPLIED,
        "marked": list(marked or ()),
        # U1167. Said only by a pass ``--only`` filtered, so a full pass's block is as it was.
        **(
            {
                "only": list(sweep.named),
                "left": [
                    {"playlist_id": identity, "name": name}
                    for identity, name in sweep.left.items()
                ],
            }
            if sweep.named is not None
            else {}
        ),
    }


def said(block: Mapping[str, Any]) -> str | None:
    """The words for what the block says swept means, or ``None`` when it says nothing.

    Read off the block's own token, so the words go when the field does.
    """
    return SWEPT_MEANS_SAID.get(str(block.get("swept_means") or ""))


__all__ = [
    "LIBRARY_PLAYLIST_SUFFIX", "MARK_APPLIED", "MARK_KIND", "MARK_UNBOUND", "NOT_TAKEN_SAID",
    "ONLY_REFUSED", "PER_PLAYLIST_REASONS",
    "SOURCE_ID", "SWEPT_MEANS", "SWEPT_MEANS_SAID", "SWEPT_PREFIX", "Excluded", "Sweep",
    "account_listing", "account_names", "completed", "exclusion", "is_library_debris",
    "is_swept_name", "is_taken", "mark_swept", "marking_sweep", "named_ids", "open_playlists", "pending_marks",
    "playlist_jobs", "playlist_of", "plan", "queue", "reconcile", "recorded_as", "report", "said",
    "source_jobs", "taken_ids", "untaken_name"
]
