"""Three ``intake.*`` verbs: set, identify, playlist. And their worker.

Builders take unannotated parameters on purpose: naming the registry's Entry
would import the layer above. ``intake file`` is :mod:`cratekit.intake.file_cli`.

THE ITEMS ARE THE TRACKS, KNOWN AT THE QUEUE (U57, KTD9): a set is identified
and a playlist listed when queued, one item per track with what was learned
frozen , so the worker reads nothing off
the network or the source. The worker resolves and offers to the review queue;
it never acquires (R-140), so a report says OWNED, OFFERED or MISSING. A set
nobody recognised is a report; a set nobody answered is a failure.
"""

from __future__ import annotations

import shlex
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from cratekit.acquire import listing, match, match_cli
from cratekit.acquire.match import Wanted
from cratekit.cli.output import Envelope, digest_of, no_job
from cratekit.core import config, jobs, review
from cratekit.core.cause import CratekitError, Outcome, refuse
from cratekit.core.exit_codes import Remedy
from cratekit.intake import cli_identify as _identify
from cratekit.intake import fetch, pipeline, recognize
from cratekit.intake.cli_identify import (
    TRACKLIST,
    _cache_notes,
    _coverage_or_refuse,
    _fetch_notes,
    _load,
    _local_or_none,
    _note,
    _parts_notes,
    _recording,
    _set_tracklist,
    _tracklist_dir,
    _unusable,
    intake_identify,
)

if TYPE_CHECKING:
    from cratekit.label import catalogue

#: Re-exported, so callers and suites keep reading these names here.
CACHE_SERVED = _identify.CACHE_SERVED
CACHE_UNWRITTEN = _identify.CACHE_UNWRITTEN
IN_PARTS = _identify.IN_PARTS
MIX_SCRATCH_LEFT = _identify.MIX_SCRATCH_LEFT
TRACKLIST_SUFFIX = _identify.TRACKLIST_SUFFIX
TRACKLIST_UNWRITTEN = _identify.TRACKLIST_UNWRITTEN
TRACKLIST_WRITTEN = _identify.TRACKLIST_WRITTEN
TRACKLISTS_DIR = _identify.TRACKLISTS_DIR
SetRecording = _identify.SetRecording
tracklist_name = _identify.tracklist_name

#: The reserved reference that lists the account's hearts instead of a
#: playlist. It cannot collide with a real playlist, because
#: ``tidal_catalogue.playlist_id`` accepts only an identifier or a URL.
FAVORITES = "favorites"

#: When the account says a heart was made, on a hearts job's frozen row, ISO
#: 8601 in UTC (U120), so a landing never asks the account again. On every row
#: a hearts job freezes, ``None`` when the account dates it nowhere, so the
#: key's absence means only a job an older build froze.
HEARTED = "hearted"


def item_key(row: Wanted) -> str:
    """The stable identifier one track is queued under, never a display name.

    A provider row is keyed by the provider's own identifier, the one thing a
    later acquisition can ask for. A recognised track carries none, so it is
    keyed by the match module's digest over the recording's identity, the
    version token and the ISRC: two recordings cannot share it and the same
    recording from two chunks folds to it.
    """
    if row.ref:
        return row.ref
    return "rc_" + match.digest(row.distinct, row.version_key, row.isrc or "")


def frozen(row: Wanted) -> dict[str, Any]:
    """One track as the payload carries it. :func:`thawed` is the mirror.

    Public because ``intake.candidates`` keeps a provider candidate on a review
    option through the same freeze, so a field added here reaches both.
    """
    return {
        **{name: getattr(row, name) for name in _FROZEN},
        # The other reading travels, or the worker would resolve a narrower
        # question than the reader built, on exactly the ambiguous titles.
        "other_reading": list(row.other_reading) if row.other_reading else None,
        # The worker decides SUPPRESSED from this, so a freeze that dropped it
        # could withhold the companion of a deletion that credited somebody else.
        "several_artists": row.several_artists,
    }


#: The fields a freeze copies as they are, in the payload's key order.
_FROZEN = ("artist", "title", "version", "key", "isrc", "origin", "ref", "spelled")


def _refuse_unidentified(missing: list[int]) -> None:
    """Refuse a listing whose rows at ``missing`` carry no provider identifier."""
    if missing:
        raise _unusable(
            f"{len(missing)} track(s) in this playlist carry no provider identifier "
            f"(positions {', '.join(str(p) for p in missing[:5])}"
            f"{', ...' if len(missing) > 5 else ''}), so nothing could ever be asked "
            f"about them",
            "fetch the playlist again so every row carries its id",
            positions=missing,
        )


def frozen_rows(rows: tuple[Wanted, ...]) -> dict[str, dict[str, Any]]:
    """The items, as the listing identifies them, in order and folded once.

    A provider row without an identifier is refused by position, and the whole
    listing with it: a queue that dropped a row would report every item done
    over a playlist it did not finish. The same identifier twice folds to one
    item, first wins, because the queue keys items by identifier.
    """
    _refuse_unidentified(
        [
            position
            for position, row in enumerate(rows, start=1)
            if row.origin != match.TEXT and not row.ref
        ]
    )
    held: dict[str, dict[str, Any]] = {}
    for row in rows:
        held.setdefault(item_key(row), frozen(row))
    return held


def thawed(said: Mapping[str, Any]) -> Wanted:
    """The frozen track as the ``Wanted`` the match engine reads."""
    other = said.get("other_reading")
    reading = (
        (str(other[0]), str(other[1]))
        if isinstance(other, (list, tuple)) and len(other) == 2
        else None
    )
    return Wanted(
        **{n: str(said.get(n) or "") for n in ("artist", "title", "version", "ref", "spelled")},
        **{name: str(said[name]) if said.get(name) else None for name in ("key", "isrc")},
        origin=str(said.get("origin") or match.TEXT),
        other_reading=reading,
        # An older payload did not look, so its absence reads as "may have
        # billed several": one missed suppression rather than a withheld track.
        several_artists=bool(said.get("several_artists", True)),
    )


def _read_rows(rows: list, reference: str) -> tuple[Wanted, ...]:
    """Provider rows as ``Wanted`` rows, refusing a list this verb cannot use."""
    try:
        return match.read_tidal_tracks(rows)
    except match.UnreadableList as exc:
        raise _unusable(str(exc), source=reference) from exc


def list_playlist(found: catalogue.Catalogue, reference: str) -> dict[str, dict[str, Any]]:
    """One playlist's tracks, frozen and keyed by item, as a playlist job queues them.

    The listing and its failure boundary are the label verb's own, so
    ``label-playlist-unreadable`` means one thing wherever a playlist could not
    be read. A playlist only: the hearts are :func:`list_favorites`.
    """
    return list_playlist_declared(found, reference)[0]


def list_playlist_declared(
    found: catalogue.Catalogue, reference: str, *, again: str = "read it again"
) -> tuple[dict[str, dict[str, Any]], catalogue.ListingShortfall | None]:
    """:func:`list_playlist`, and the shortfall when it listed short (R-515).

    ``again`` is the retry a listing served stale is refused with (R-2939)."""
    from cratekit.label import cli as label_cli  # noqa: PLC0415 - labels is toggleable

    rows, short = label_cli.playlist_listing_or_refuse(found, reference, again=again)
    return frozen_rows(_read_rows(rows, reference)), short


@dataclass(frozen=True, slots=True)
class Unreadable:
    """One track of a listing the reader would not read, named by its id (U213)."""

    ref: str
    artist: str
    #: The title as the row spells it, unsplit, which may be empty.
    title: str
    isrc: str
    #: What the reader found wanting, in the words a gate screen shows.
    why: str

    def said(self) -> dict[str, str]:
        """The track in the keys a frozen row names it by, for naming it beside them."""
        return {"artist": self.artist, "title": self.title, "isrc": self.isrc}


@dataclass(frozen=True, slots=True)
class Readable:
    """One playlist read row by row, the tracks the reader refused set aside (U213).

    ``tracks`` is what :func:`list_playlist_declared` freezes less the refused
    rows; ``unread`` each refused track by id; ``order`` every id the listing
    holds, once at its first position, refused ones included.
    """

    tracks: dict[str, dict[str, Any]]
    short: catalogue.ListingShortfall | None
    unread: dict[str, Unreadable]
    order: tuple[str, ...]
    #: R-1264. When the account says each read track was added, by id.
    dates: dict[str, str] = field(default_factory=dict)
    #: U226. How the window read stood beside the unpaged read, one of
    #: ``listing``'s ``WINDOW_`` answers; ``WINDOW_AGREES`` when not asked.
    window: str = listing.WINDOW_AGREES


def _absent(title: str) -> str:
    """The half a refused row names nothing for, read as the reader reads it."""
    return "artist" if match.split_title(title)[0] else "title"


def set_aside(row: object) -> Unreadable:
    """One provider row the reader refused, named by its id as the account lists it (U213).

    The reader's own rule for which half it names, so every caller that sets a
    row aside says the same word. The id is empty for a row that carries none.
    """
    ref, artist, title = match.listed_names(row)
    code = match.row_isrc(row)
    return Unreadable(
        ref=ref,
        artist=artist,
        title=title,
        isrc=str(code).strip() if code else "",
        why=f"the account lists it with no {_absent(title)}",
    )


def list_playlist_readable(
    found: catalogue.Catalogue,
    reference: str,
    *,
    current: bool = False,
    doubt: Callable[[Sequence[str]], int | Iterable[int] | None] | None = None,
    again: str = "read it again",
) -> Readable:
    """:func:`list_playlist_declared`, with a row the reader refuses set aside, not fatal (U213).

    For a caller that plans many playlists in one run, where one track listed
    with no title must not stop every other playlist. A single playlist verb
    keeps :func:`list_playlist_declared`, whose refusal is the answer there.
    ``current`` also reads the client's unpaged read beside the window (U226)
    for a caller that plans a write from the order it reads, and answers a stale
    one in ``window``; any other caller has it refused, naming ``again`` (R-2939).
    ``doubt`` doubts a listing not already stale (R-2942, R-3007); one it tells to be
    from before a change is answered as a stale one is, with ``current`` or without
    (R-2998).

    The listing as a whole still refuses where the declared reader does,
    since a track with no id cannot be named, set aside or asked about.
    """
    from cratekit.label import cli as label_cli  # noqa: PLC0415 - labels is toggleable

    window = listing.WINDOW_AGREES
    if current:
        rows, short, window = label_cli.playlist_listing_judged(
            found, reference, doubt=doubt
        )
    else:
        rows, short = label_cli.playlist_listing_or_refuse(
            found, reference, again=again, doubt=doubt
        )
    read: list[Wanted] = []
    refused: dict[str, Unreadable] = {}
    order: dict[str, None] = {}
    nameless: list[int] = []
    for position, row in enumerate(rows, start=1):
        ref = match.listed_names(row)[0]
        if not ref:
            nameless.append(position)
            continue
        order.setdefault(ref, None)
        try:
            read.append(match.read_row(row, origin=match.TIDAL, position=position))
        except match.UnreadableList:
            refused.setdefault(ref, set_aside(row))
    _refuse_unidentified(nameless)
    tracks = frozen_rows(tuple(read))
    unread = {ref: one for ref, one in refused.items() if ref not in tracks}
    return Readable(
        tracks, short, unread, tuple(order),
        dates=_added_dates(rows, tracks),
        window=window,
    )


def _row_id(row: object) -> str:
    return str(row.get("id", "") if isinstance(row, Mapping) else getattr(row, "id", ""))


def _added_dates(rows: Sequence[object], frozen: Mapping[str, Any]) -> dict[str, str]:
    """When the account says each frozen track was added, by id (U202).

    Off the listing's own rows, so no request is added; the first mention's
    for a track listed twice, and a track dated nowhere is missing, never guessed.
    """
    dates: dict[str, str] = {}
    for row in rows:
        key = _row_id(row)
        if key in frozen and key not in dates and (moment := hearted_on(row)):
            dates[key] = moment
    return dates


def list_favorites(
    found: catalogue.Catalogue,
) -> tuple[dict[str, dict[str, Any]], catalogue.HeartsShortfall | None]:
    """The account's hearts, frozen as a playlist job queues them, and any shortfall.

    Read, frozen and resolved exactly as a playlist's rows are, so owned,
    offered and missing mean the same. The shortfall rides beside the rows
    (R-504) because the provider counts hearts it will not serve, and the job
    alone would resolve a short listing as if it were the account.
    """
    from cratekit.label import cli as label_cli  # noqa: PLC0415 - labels is toggleable

    rows, short = label_cli.favourite_tracks_or_refuse(found, FAVORITES)
    frozen = frozen_rows(_read_rows(rows, FAVORITES))
    # The date rides on EVERY row by its key (U120), None when the account
    # dates it nowhere, so a row with no key is one an older build froze.
    for row in rows:
        key = _row_id(row)
        if key in frozen and HEARTED not in frozen[key]:
            frozen[key][HEARTED] = hearted_on(row)
    return frozen, short


def hearted_on(row: object) -> str | None:
    """When the account says ``row`` was hearted, as ISO 8601 UTC text, or None.

    The client copies the favourite's timestamp onto the track as
    ``user_date_added`` and, in older versions, ``date_added``; anything that
    is not a moment is no date.
    """
    from cratekit.favorites import placeholders  # noqa: PLC0415 - favorites is toggleable

    for name in ("user_date_added", "date_added"):
        value = row.get(name) if isinstance(row, Mapping) else getattr(row, name, None)
        moment = placeholders.parse_hearted(value)
        if moment is not None:
            return moment.isoformat()
    return None


#: Payload keys. ``SOURCE`` is what the resume argv is rebuilt from. ``TRACKS``
#: is what was learned about each item at the queue, keyed by item identifier.
#: ``CALLS`` is what identifying the set cost and ``UNREACHED`` how many chunks
#: never got an answer, recorded because the money is spent either way, and
#: ``PARTS`` how many runs it took (R-706), so a resume reports what the queue did.
SOURCE = "source"
TRACKS = "tracks"
CALLS = "calls"
UNREACHED = "unreached"
PARTS = "parts"
#: What a fetched mix's page said, under :data:`fetch.PAGE_KEYS`, so a set's
#: playlist can be named from it later (U121). Empty for a local recording.
PAGE = "page"
#: The account's name for the playlist as the sweep listed it (U113), recorded
#: at the queue because ``sync mark`` later prefixes the account's copy.
PLAYLIST_NAME = "playlist_name"

#: The two handler keys one worker serves. A resume is refused for any other,
#: because the driver resolves the worker from the job row and not the verb.
INTAKE_KEYS = frozenset({"intake.set", "intake.playlist"})

#: Where one item's report is staged and where it lands, under the queue root.
ARTIFACTS = jobs.Artifacts(final="intake-artifacts", staging="intake-staging")

#: A match state in the verb's words: does a person own it, were they asked
#: about it, or is it missing; ``needs_review`` answers none of those.
_STATE_WORDS: Mapping[match.MatchState, str] = {
    match.MatchState.MATCHED: "owned",
    match.MatchState.NEEDS_REVIEW: "offered",
    match.MatchState.MISSING: "missing",
    match.MatchState.SUPPRESSED: "suppressed",
}


def _plan(items: list[dict[str, str]], *, kind: str) -> dict:
    return {
        "digest": digest_of({"kind": kind, "items": items}),
        "items": items,
        "totals": {"count": len(items)},
        "chunk": None,
    }


# ---------------------------------------------------------------------------
# The surface
# ---------------------------------------------------------------------------

#: A verb that takes an address has to say so on the screen read first (SEAM P6).
_SOURCE_HELP = (
    "set recording on this machine, or a mix URL, which is fetched with yt-dlp, "
    "identified and then removed; a set stopped at its account gate keeps it for "
    "the run that answers the gate"
)
#: One ``--out`` help, because ``intake set`` writes the tracklist ``intake identify`` does.
_OUT_HELP = (
    "folder the tracklist is written into; defaults to a tracklists "
    "folder under download staging"
)


def _identify_arguments(parser) -> None:
    parser.add_argument("source", help=_SOURCE_HELP)
    parser.add_argument("--out", default=None, metavar="DIR", help=_OUT_HELP)


def _refresh_argument(parser) -> None:
    parser.add_argument(
        "--refresh",
        action="store_true",
        help=(
            "ask the recognition service about every chunk again instead of "
            "reading the answers already kept for this recording; this spends"
        ),
    )


def build_set(parser, entry) -> None:
    from cratekit.intake import set_playlist

    _identify_arguments(parser)
    parser.add_argument(
        "--job",
        default=None,
        metavar="JOB_ID",
        help="continue the intake job already queued under this identifier",
    )
    _refresh_argument(parser)
    # U129. The account playlist is named as INSPIRATION is, by the same words.
    set_playlist.add_word_arguments(parser)
    parser.set_defaults(_handler=intake_set)


def build_identify(parser, entry) -> None:
    _identify_arguments(parser)
    _refresh_argument(parser)
    parser.set_defaults(_handler=intake_identify)


def build_playlist(parser, entry) -> None:
    # Optional so ``--job`` alone continues a job from the source it froze (U1170).
    parser.add_argument(
        "source", nargs="?", default=None,
        help=(
            "streaming playlist URL, or favorites for the account's hearts; "
            "with --job, leave it out to continue from the source the job froze"
        ),
    )
    parser.add_argument(
        "--job",
        default=None,
        metavar="JOB_ID",
        help="continue the playlist job already queued under this identifier",
    )
    parser.set_defaults(_handler=intake_playlist)


def set_argv(job) -> list[str]:
    """The command line that continues one queued set.

    It carries ``--run`` when the account gate was asked: that gate is
    explicit, so R34 answers it only by an act recorded against a run, and a
    respawned child with no ``--run`` mints a new run and stops at the gate
    every time. The flag goes before the verb path, since the root parser owns it.
    """
    payload = job.payload or {}
    resume = ["--run", str(gate_run)] if (gate_run := payload.get(jobs.GATE_RUN_KEY)) else []
    return [*resume, "intake", "set", str(payload.get(SOURCE) or ""), "--job", job.job_id]


def playlist_argv(job) -> list[str]:
    return ["intake", "playlist", job.payload.get(SOURCE, ""), "--job", job.job_id]


# ---------------------------------------------------------------------------
# The resume tail
# ---------------------------------------------------------------------------


def _summary(cfg: config.Config, job) -> dict[str, Any]:
    """What the committed reports say, counted by the verb's own words.

    Read back from the artifacts, so a resume reports every item. ``acquired``
    is spelled out as zero, since an absent field reads as "not yet counted".
    ``by_reason`` is keyed by state first (R-682), because one reason lands
    rows in more than one state; a reason is a key only when some row carries
    it, and a report with no string ``why`` is counted under no reason.
    """
    counts = {word: 0 for word in _STATE_WORDS.values()}
    by_reason: dict[str, dict[str, int]] = {word: {} for word in counts}
    reports = ARTIFACTS.committed(cfg, job.job_id)
    for report in reports:
        word = str(report.get("state") or "")
        if word in counts:
            counts[word] += 1
            why = report.get("why")
            if isinstance(why, str) and why:
                by_reason[word][why] = by_reason[word].get(why, 0) + 1
    payload = job.payload or {}
    return {
        "reported": len(reports),
        "acquired": 0,
        **counts,
        "by_reason": by_reason,
        "calls": int(payload.get(CALLS) or 0),
        "unreached": int(payload.get(UNREACHED) or 0),
        "parts": int(payload.get(PARTS) or 1),
    }


def _resume(ctx, store, job_id: str) -> Envelope:
    """Reconcile, refuse a foreign or empty job, drive it, and report how it ended.

    Reconciled first, since a dead driver's claim is state the queue cannot
    see. Only an intake job, since ``handlers.run_job`` resolves the worker
    from the job row and would drive any verb's job without its own checks.
    A job with no items was queued by an older build and would report
    SUCCEEDED over nothing. A job that ended badly, failed on entry or stopped
    by a signal, is not an OK exit, since ``jobs.drive`` raises only when
    every item failed.
    """
    job = jobs.reconcile(store, job_id)
    if job.handler_key not in INTAKE_KEYS:
        raise refuse(
            "job-unknown",
            f"job {job.job_id} was queued for {job.handler_key!r}, which is not an "
            f"intake job, so this verb will not drive it",
            steps=(f"resume it through its own verb, or with: crate job resume {job.job_id}",),
            origin=("intake.cli",),
            detail={"job_id": job.job_id, "handler": job.handler_key},
        )
    warnings: tuple[dict[str, str], ...] = ()
    if job.is_open():
        if not jobs.items(store, job.job_id):
            raise refuse(
                "internal-error",
                f"job {job.job_id} has no items to run, so driving it would report "
                f"every track resolved over a listing nothing read. It was queued by "
                f"a build that did not record what its items were",
                remedy=Remedy.REPORT_DEFECT,
                steps=(
                    f"cancel it with: crate job cancel {job.job_id}",
                    "then queue the set or the playlist again, which records its items",
                ),
                origin=("intake.cli",),
                detail={"job_id": job.job_id},
            )
        _, warnings = ctx.run_job(store, job)
        job = jobs.get(store, job.job_id)
    jobs.raise_for_state(job)
    cfg = jobs.frozen_config(job)
    return ctx.envelope(data=jobs.reported(store, job, extra=_summary(cfg, job)), warnings=warnings)


# ---------------------------------------------------------------------------
# intake.set: the account playlist (U129)
# ---------------------------------------------------------------------------

#: Why the account playlist step was skipped, one code each, and its gate.
ACCOUNT_UNNAMED = "set-account-unnamed"
ACCOUNT_UNREACHABLE = "set-account-unreachable"
ACCOUNT_GATE = "intake.set.account.confirm"


@dataclass(frozen=True, slots=True)
class _PlaylistName:
    """What ``intake set`` decided about the account and INSPIRATION name."""

    name: str = ""
    warning: dict[str, str] | None = None


def _set_playlist_name(
    page,
    *,
    dj: str | None,
    set_name: str | None,
    set_date: str | None,
    posted: str | None = None,
    from_url: bool = False,
) -> _PlaylistName:
    """The INSPIRATION form of the name, or a warning when naming was expected.

    A local recording with no page and no name flags never asked for an
    account playlist, so its skip is silent; a mix URL, a page, or any name
    flag did ask, so failing to name the set warns. The first word is the
    posted day (U136): ``--posted``, the page's upload_date, else the landing day.
    """
    from cratekit.export import set_cli
    from cratekit.intake import set_playlist

    page = page if isinstance(page, Mapping) else {}
    try:
        words = set_playlist.words_from_page(page, dj=dj, set_name=set_name, set_date=set_date)
    except CratekitError as exc:
        if exc.cause.reason != set_playlist.UNNAMED:
            raise
        if not (page or from_url or any(v is not None for v in (dj, set_name, set_date, posted))):
            return _PlaylistName()
        return _PlaylistName(
            warning=_note(
                ACCOUNT_UNNAMED,
                f"{exc.cause.message}; the set is queued and no account "
                f"playlist was planned. Pass the missing flag(s) on a later "
                f"crate export set, or on crate intake inspiration",
            )
        )
    day, fallback = set_playlist.naming_day(
        posted=posted,
        page_upload_date=str(page.get(fetch.PAGE_UPLOAD_DATE) or ""),
        landing=set_playlist.today(),
    )
    return _PlaylistName(
        name=set_cli.set_name(set_playlist.playlist_name(words, on=day)),
        warning=fallback,
    )


def _skipped(message: str) -> tuple[tuple[dict[str, str], ...], None]:
    """The account step soft skipped: its one warning, and no gate answer or plan."""
    return (_note(ACCOUNT_UNREACHABLE, message),), None


def _ask_account_gate(ctx, *, name: str) -> tuple[tuple, str | None]:
    """Ask the account gate over the playlist name alone, before recognition.

    Asked before ``jobs.enqueue``, so a first refusal leaves no job a resume
    would queue again, and before recognition, so the first run does not pay
    ACRCloud only to stop. A verb declaring no gate soft skips with a warning.
    """
    if not name:
        return (), None
    spec = next((one for one in ctx.entry.gates if one.name == ACCOUNT_GATE), None)
    if spec is None:
        return _skipped(
            f"the account playlist {name!r} was named but this verb "
            f"declares no account gate, so nothing was written"
        )
    plan = {
        "digest": digest_of({"kind": "intake-set-account", "name": name}),
        "items": [{"id": name, "kind": "playlist", "name": name, "action": "save"}],
        "totals": {"count": 1, "writes": True},
        "chunk": None,
    }
    shown = {
        "playlist": f"{name}: save it as a private account playlist under this name",
        "tracks": "the tracks are named after recognition, then matched on the account",
        "removes": "nothing, ever: no track or playlist is taken away",
    }
    return (), ctx.gate.require(spec, plan=plan, context=shown)


def _plan_account_playlist(cfg, *, name: str, rows):
    """Match the set's rows to the account playlist after recognition.

    A missing credential or a matching failure soft skips with a warning; a
    later ``crate export set`` or the backfill covers it.
    """
    if not name or not rows:
        return (), None
    from cratekit.export import set_cli

    try:
        built = set_cli.plan_from_wanted(cfg, name, rows)
    except CratekitError as exc:
        return _skipped(
            f"the account playlist {name!r} was not planned "
            f"({exc.cause.reason}: {exc.cause.message}); the set will "
            f"still be queued, run crate export set over its "
            f"tracklist once the account is reachable"
        )
    return tuple(set_cli.unmatched_warnings(built.planned)), built


def _apply_account_playlist(cfg, built, option: str | None):
    """Write the planned account playlist after the set is queued, or leave it."""
    from cratekit.export import set_cli

    if built is None:
        return (), None
    notes = ()
    if option != "apply" or not built.writes:
        return notes, built.payload
    data, more, _wrote = set_cli.apply_planned(cfg, built)
    return tuple(more), data


# ---------------------------------------------------------------------------
# intake.set
# ---------------------------------------------------------------------------


def intake_set(ctx) -> Envelope:
    """Identify the recording, freeze what was heard, and queue one item per track.

    THE ACCOUNT GATE, THEN THE RECOGNITION GATE, THEN THE SPEND, THEN THE
    QUEUE. The account gate asks over the playlist name alone, so it fires
    before ACRCloud runs. When ``--posted`` and the three name flags name the
    set it fires before a mix is fetched; otherwise the page names it, so the
    fetch comes first (U136). Only a set that named a track becomes a job,
    freezing the ADDRESS of a mix as its source, and the counts the identifier
    reports are the counts the job freezes.

    The tracklist is written as ``intake identify`` writes it (R-925), after
    the job is queued, so a refused queue leaves no list; a failed write is a
    warning, since the job is what the spend bought. Its path rides the
    envelope as a note and as ``tracklist``, None when nothing was written.
    """
    cfg = _load()
    with jobs.open_store() as store:
        if ctx.args.job:
            return _resume(ctx, store, ctx.args.job)
        source = str(ctx.args.source)
        local = _local_or_none(source)
        words = {k: getattr(ctx.args, k, None) for k in ("dj", "set_name", "set_date", "posted")}
        # Named from the flags alone only when the day is locked by --posted,
        # since otherwise the page's upload_date names it (U136).
        early = _set_playlist_name({}, **words)
        locked = bool(early.name) and words["posted"] is not None
        account_notes: tuple = ()
        option: str | None = None
        if locked:
            account_notes, option = _ask_account_gate(ctx, name=early.name)
        recognize.assert_recognition_ready()
        out = _tracklist_dir(cfg, ctx.args.out, local if local is not None else source.strip())
        job = None
        kept_for = frozenset({ACCOUNT_GATE})
        with _recording(cfg, source, local, ctx.progress, keep_at=kept_for) as held:
            playlist = (
                early if locked else _set_playlist_name(held.page, **words, from_url=local is None)
            )
            if playlist.name and not locked:
                more, option = _ask_account_gate(ctx, name=playlist.name)
                account_notes = (*account_notes, *more)
            result = pipeline.identify_only(
                held.path,
                refresh=bool(ctx.args.refresh),
                recognition=cfg.recognition,
                progress=ctx.progress,
            )
            warnings = (
                _coverage_or_refuse(result, held)
                + _cache_notes(result)
                + _parts_notes(result, queued=True)
                + ((playlist.warning,) if playlist.warning else ())
            )
            tracks = frozen_rows(result.rows)
            plan_notes, built = _plan_account_playlist(
                cfg, name=playlist.name, rows=result.rows if tracks else ()
            )
            account_notes = (*account_notes, *plan_notes)
            if tracks:
                payload = {
                    SOURCE: held.ref,
                    TRACKS: tracks,
                    CALLS: result.calls,
                    UNREACHED: result.unreached,
                    PARTS: result.parts,
                    PAGE: dict(held.page),
                }
                # The name is frozen so the account and the landing agree on
                # any day (U129), and the gate run so a resume keeps the answer.
                if playlist.name:
                    payload[PLAYLIST_NAME] = playlist.name
                if option is not None:
                    payload[jobs.GATE_RUN_KEY] = ctx.run.run_id
                job = jobs.enqueue(
                    store,
                    handler_key=ctx.entry.handler_key,
                    payload=payload,
                    cfg=cfg,
                    item_ids=tuple(tracks),
                )
        warnings += _fetch_notes(held)
        if job is None:
            return ctx.envelope(
                data=no_job(
                    "nothing-identified",
                    calls=result.calls,
                    chunks=result.chunks,
                    source=held.ref,
                ),
                outcome=Outcome.NO_OP,
                warnings=(*warnings, *account_notes),
            )
        listed, note = _set_tracklist(out, held, result, job.job_id)
        apply_notes, account_data = _apply_account_playlist(cfg, built, option)
        extra = {
            "calls": result.calls,
            "unreached": result.unreached,
            "parts": result.parts,
            TRACKLIST: str(listed) if listed is not None else None,
            **({"account_playlist": account_data} if account_data is not None else {}),
        }
        return ctx.envelope(
            data=jobs.reported(store, job, extra=extra),
            warnings=(note, *warnings, *account_notes, *apply_notes),
        )


# ---------------------------------------------------------------------------
# intake.playlist
# ---------------------------------------------------------------------------

#: The ``source_id`` a hearts job carries, telling it from a playlist's job.
FAVORITES_SOURCE_ID = "favorites"

#: The warning codes a hearts or a playlist listing carries when it came back short.
HEARTS_WITHHELD = "intake-hearts-withheld"
PLAYLIST_WITHHELD = "intake-playlist-withheld"

#: The warning a playlist job is queued with when the account would not say its name (U1205).
PLAYLIST_UNNAMED = "intake-playlist-unnamed"


def is_favorites(reference: str) -> bool:
    """Whether ``reference`` is the reserved hearts reference, as a person types it."""
    return str(reference or "").strip().casefold() == FAVORITES


def withheld_warning(short: catalogue.HeartsShortfall) -> dict[str, str]:
    """The words a person reads for a short hearts listing, one spelling of them."""
    return {
        "code": HEARTS_WITHHELD,
        "message": (
            f"the account's hearts listed short: {short.summary()}. The provider "
            f"counts hearts it will not serve and does not say which, so the "
            f"{short.withheld} withheld are in no report this job makes"
        ),
    }


def playlist_withheld_warning(short: catalogue.ListingShortfall, reference: str) -> dict[str, str]:
    """The words a person reads for a short playlist listing (R-515), one spelling of them."""
    return _note(
        PLAYLIST_WITHHELD,
        f"the playlist {reference!r} listed short: {short.summary()}. The "
        f"provider counts tracks it will not serve and does not say which, so "
        f"the {short.withheld} withheld are in no report this job makes",
    )


def queue_playlist(
    store,
    cfg: config.Config,
    *,
    handler_key: str,
    reference: str,
    tracks: Mapping[str, Mapping[str, Any]],
    run_id: str | None = None,
    source_id: str | None = None,
    name: str | None = None,
) -> jobs.Job:
    """Queue one playlist job, one item per frozen track. The one spelling of it.

    ``run_id`` and ``source_id`` are what ``crate sync all`` adds, the run its
    sources share (R29) and the source that queued it, so ``sync mark`` finds
    one pass's jobs. ``name`` is the account's name for the playlist (U113),
    which a sweep and ``crate intake playlist`` read (U1205); without it the
    job lands in its batch's playlist.
    """
    payload: dict[str, Any] = {SOURCE: reference, TRACKS: dict(tracks)}
    given = (("run_id", run_id), ("source_id", source_id))
    payload.update((key, value) for key, value in given if value is not None)
    if name:
        payload[PLAYLIST_NAME] = name
    return jobs.enqueue(
        store, handler_key=handler_key, payload=payload, cfg=cfg, item_ids=tuple(tracks)
    )


def _own_job_or_refuse(job, handler_key: str) -> None:
    """Refuse a job another intake verb queued, naming the command that continues it (R-2857).

    The two verbs share one worker, so the resume would drive it, over a source
    this command never compared. A job of no intake verb is the resume's own refusal.
    """
    if job.handler_key == handler_key or job.handler_key not in INTAKE_KEYS:
        return
    theirs = "crate " + job.handler_key.replace(".", " ")
    raise refuse(
        "job-unknown",
        f"job {job.job_id} was queued by {theirs}, not by crate intake playlist, so "
        f"this verb will not drive it, and nothing was driven",
        steps=(f"continue it with its own verb: {shlex.join(['crate', *set_argv(job)])}",),
        origin=("intake.cli",),
        detail={"job_id": job.job_id, "handler": job.handler_key},
    )


def _same_source_or_refuse(named: str | None, job) -> None:
    """Refuse a resume that names a playlist other than the one the job froze (U1170).

    Compared as playlists, not spellings, by :func:`_playlist_key`. No source, or an empty one, continues from the frozen source; the same one is
    accepted so the saved resume command line still drives. Favorites is compared
    by its canonical spelling, as it is frozen. Only this verb's own jobs reach it.
    """
    if named is None or not str(named).strip():
        return
    frozen = str((job.payload or {}).get(SOURCE) or "").strip()
    if not frozen:
        return
    given = FAVORITES if is_favorites(str(named)) else str(named).strip()
    if _playlist_key(given) == _playlist_key(frozen):
        return
    raise _unusable(
        f"job {job.job_id} lists the playlist it froze, {frozen}, and this command "
        f"names {given}, so continuing the job would not queue the playlist named here",
        f"drop the playlist and run it with --job {job.job_id} alone",
        "or queue the other playlist as a job of its own by naming it without --job",
        job_id=job.job_id, frozen=frozen, named=given,
    )


def _playlist_key(reference: str) -> str:
    """The playlist a reference names, so a URL, its share link and a bare id agree.

    A sync pass freezes a bare identifier where a person types the URL (U1170's
    review), so both are read as the catalogue reads them; a reference it cannot
    read, favorites among them, is compared as typed.
    """
    from cratekit.label import catalogue  # noqa: PLC0415 - labels is toggleable

    try:
        return catalogue.playlist_id(reference)
    except catalogue.PlaylistReferenceInvalid:
        return reference


def _account_name(
    found: catalogue.Catalogue, reference: str
) -> tuple[str | None, tuple[dict[str, str], ...]]:
    """The account's own name for the playlist ``reference`` names, and a warning if unread (U1205).

    None for a playlist the account does not list as its own, somebody else's,
    as a sweep never takes one. An account that will not answer never costs the
    queue its job, since the tracks are listed already: the name is read again
    when ``--jobs`` names the job.
    """
    from cratekit.sync import playlists  # noqa: PLC0415 - the sweep's own reading, and it imports this

    try:
        names = playlists.account_names(found)
    except CratekitError as exc:
        return None, (
            _note(
                PLAYLIST_UNNAMED,
                f"the playlist {reference!r} is queued without its account name, since "
                f"the account could not be asked for it ({exc.cause.message}); crate intake "
                f"land --jobs and crate inbox split read the name when they need it",
            ),
        )
    name = names.get(_playlist_key(reference), "")
    return (name if name.strip() else None), ()


def intake_playlist(ctx) -> Envelope:
    """List the playlist through the catalogue seam and queue one item per track.

    The catalogue is looked up on its module at call time, the contract
    ``label/catalogue.py`` states, so a test can substitute the seam.
    ``favorites`` queues the account's hearts under the same key, recorded
    under the canonical spelling so the resume argv names it however it was typed.
    A playlist's job records the account's name for it (U1205), the hearts none.
    """
    from cratekit.label import catalogue  # noqa: PLC0415 - labels is toggleable

    given = ctx.args.source
    if not ctx.args.job and (given is None or not str(given).strip()):
        raise _unusable(
            "no playlist was named and no job was given, so there is nothing to queue",
            "name the streaming playlist URL, or favorites for the account's hearts",
            "or continue a playlist job already queued with --job JOB_ID",
        )
    cfg = _load()
    with jobs.open_store() as store:
        if ctx.args.job:
            # Before the resume, so a refused command drives nothing.
            job = jobs.get(store, ctx.args.job)
            _own_job_or_refuse(job, ctx.entry.handler_key)
            if job.handler_key in INTAKE_KEYS:
                _same_source_or_refuse(given, job)
            return _resume(ctx, store, ctx.args.job)
        reference = str(given)
        hearts = is_favorites(reference)
        if hearts:
            reference = FAVORITES
        found = catalogue.resolve(cfg)
        if hearts:
            tracks, short = list_favorites(found)
            warned = withheld_warning
        else:
            again = f"run {shlex.join(('crate', 'intake', 'playlist', reference))} again"
            tracks, short = list_playlist_declared(found, reference, again=again)
            warned = lambda short: playlist_withheld_warning(short, reference)
        # A short listing is said whatever else the run does (R-504, R-515).
        extra = {"shortfall": short.block()} if short is not None else {}
        warnings = (warned(short),) if short is not None else ()
        if not tracks:
            return ctx.envelope(
                data=no_job("no-tracks", source=reference, **extra),
                outcome=Outcome.NO_OP,
                warnings=warnings,
            )
        name, unnamed = (None, ()) if hearts else _account_name(found, reference)
        warnings += unnamed
        job = queue_playlist(
            store,
            cfg,
            handler_key=ctx.entry.handler_key,
            reference=reference,
            tracks=tracks,
            source_id=FAVORITES_SOURCE_ID if hearts else None,
            name=name,
        )
        return ctx.envelope(data=jobs.reported(store, job, extra), warnings=warnings)


# ---------------------------------------------------------------------------
# The worker
# ---------------------------------------------------------------------------


#: ONE INDEX PER DRIVE, not one per item: the library view and the tombstones,
#: keyed by the job and its attempt so a resume walks again and sees what the
#: previous drive's offers changed. ``reset_cache`` is what a suite calls
#: between libraries.
_RESOLVED: dict[tuple[str, int], tuple[match.LibraryIndex, Any, Any]] = {}


def reset_cache() -> None:
    """Forget the cached library view, and every file the index reader
    remembers, so one test's library cannot leak into the next."""
    _RESOLVED.clear()
    match.reset_cache()


def _resolved_for(job: jobs.Job, cfg: config.Config) -> tuple[match.LibraryIndex, Any, Any]:
    key = (job.job_id, job.attempts)
    if key not in _RESOLVED:
        _RESOLVED.clear()
        _RESOLVED[key] = match_cli.library_view(cfg)
    return _RESOLVED[key]


def resolve_track(wanted: Wanted, job: jobs.Job, cfg: config.Config) -> match.TrackMatch:
    """One track against the frozen library, with its question offered.

    ``match.run``'s three steps over one row: resolve, let the review queue
    turn a question into an item, and read back any answer already given; the
    offer is idempotent. The review store opens only for a row that touches
    it, a question or a row a rule owns whose earlier question is retired.
    """
    index, suppresses, suppression_id = _resolved_for(job, cfg)
    found = match.resolve_one(wanted, index, suppresses=suppresses, suppression_id=suppression_id)
    if not match_cli.touches_the_queue(found):
        return found
    with review.open_store(cfg) as items:
        result = match_cli.adjudicate(
            items,
            match.MatchResult(matches=(found,)),
            handler_key=job.handler_key,
            suppresses=suppresses,
            suppression_id=suppression_id,
            raised_in=pass_of(job),
        )
    return result.matches[0]


def pass_of(job: jobs.Job) -> str | None:
    """The sync pass a job was queued by, as its listing names it, or None.

    The run ``crate sync all`` stamps on the job, spelled as ``land_name``
    (U1141), so ``review list --pass`` takes what the pass printed.
    """
    run_id = str((job.payload or {}).get("run_id") or "").strip()
    if not run_id:
        return None
    # Imported here: the listing module imports this one.
    from cratekit.intake.missing_cli import synced_name

    return synced_name(run_id)


def handle(job, item, cfg) -> jobs.Produced:
    """Resolve ONE queued track. The per item worker behind both intake keys.

    The payload is read at the item's own key, and a key it does not carry is
    refused rather than resolved as an empty row. ``cfg`` is the configuration
    the job was frozen against (KTD9). The report says which of the verb's
    four words the track resolved to, and never says acquired.
    """
    said = job.payload.get(TRACKS, {}).get(item.item_id)
    if not isinstance(said, Mapping):
        raise refuse(
            "internal-error",
            f"job {job.job_id} carries no frozen track for item {item.item_id!r}, so "
            f"there is nothing to resolve; it was queued by a build that did not "
            f"record what its items were",
            remedy=Remedy.REPORT_DEFECT,
            steps=(f"cancel it with: crate job cancel {job.job_id}",),
            origin=("intake.cli",),
            detail={"job_id": job.job_id, "item_id": item.item_id},
        )
    settled = resolve_track(thawed(said), job, cfg)
    report = {
        "item_id": item.item_id,
        "track": dict(said),
        "state": _STATE_WORDS[settled.state],
        "why": str(settled.why),
        "paths": list(settled.paths),
        "review_item": settled.item_id,
        "acquisitions": [option.to_json() for option in settled.acquisitions],
        "acquired": False,
    }
    return ARTIFACTS.produced(cfg, job, item, report)
