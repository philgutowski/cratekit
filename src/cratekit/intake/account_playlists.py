"""Which playlist on the account each file of a landing came from (U113).

Each playlist a pass swept on the streaming account becomes an INBOX playlist
of its own (U175) holding every track of it the library holds (U128). What a
playlist asked for is read from its job, never from the account again, and a
pass's job with no recorded name, or the hearts, claims nothing. A job named
outright that recorded none has its name, and nothing else, read from the
account (U1205, :func:`named_jobs`).

A FILE IS TIED TO A ROW BY THE PRODUCT'S OWN MATCH RULE over the files the
landing planned and nothing else, since ``acquire download`` stamps no id and
staging holds partial downloads; a row only something close answers claims
nothing. Owned tracks are mirrored too (U128, R-905), by their report's
library files; anything else is LEFT and named. A rerun of a pass mirrors
nothing twice, and natively a later landing joins the INBOX playlist the
account playlist has (U1217, ``inbox_join``), so its claim is read whole. The hearts are tied the same way (U120), dated from the job's
frozen row, and an owned heart joins too (U146).

Layer: modules.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, replace
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Iterable, Sequence

from cratekit.acquire import match, match_cli
from cratekit.core import config, jobs, session
from cratekit.core.cause import CratekitError
from cratekit.intake import batch_name, inbox_join, ingest, native
from cratekit.intake import cli as intake_cli
from cratekit.intake.cli_identify import _note

#: One row of an account playlist its INBOX playlist does not hold, and why:
#: the row a set's playlist leaves out, which is the same five fields.
from cratekit.intake.set_playlist import Left, _never_suppressed, _no_suppression_id
from cratekit.write import playlist_pair, trees

#: The report states a landing's files were downloaded for. ``owned`` and
#: ``suppressed`` rows were never downloaded, so no file of the landing is theirs.
CARRIED_STATES = frozenset({"missing", "offered"})

#: The job key a playlist of the account is queued under.
PLAYLIST_KEY = "intake.playlist"

#: The report state of a row the library already held when the job ran.
OWNED = "owned"

#: The keys an ``inbox_playlists`` record entry carries since U128, beside its
#: name: the account's identifier for the playlist and the pass that landed it.
ACCOUNT_KEY = ingest.INBOX_ACCOUNT_KEY
PASS_KEY = ingest.INBOX_PASS_KEY
#: The key an entry of a landing or split of jobs named outright carries (U1171):
#: the job, since no pass queued it. The set's batch playlist key, spelled once.
JOB_KEY = native.INBOX_JOB_KEY

#: Why a row of an account playlist is not in its INBOX playlist, as a person reads it.
NOT_BROUGHT = "neither owned nor landed by this landing"
SUPPRESSED = "suppressed"
NO_PATH = "owned, with no library file recorded for it"
NO_ROW = "owned on disk, and the collection holds no row for its file"
AMBIGUOUS_ROWS = "owned on disk, and two collection rows claim its file"
NOT_LANDED = native.NOT_LANDED

#: The warning code a landing names its left rows under.
LEFT_OUT = "account-playlist-left-out"


@dataclass(frozen=True, slots=True)
class Row:
    """One report of a playlist's job, in the account playlist's order (U128)."""

    position: int
    state: str
    wanted: match.Wanted
    #: The library files an owned report resolved the row to, the report's own.
    paths: tuple[str, ...] = ()

    @property
    def carried(self) -> bool:
        return self.state in CARRIED_STATES


@dataclass(frozen=True, slots=True)
class Source:
    """One playlist on the account a pass swept, and every row its job reported."""

    playlist_id: str
    #: The account's name for it, exactly as the sweep listed it.
    name: str
    job_id: str
    rows: tuple[Row, ...]
    #: Whether the job was named outright rather than read from a pass (U1171),
    #: so its INBOX playlist records the job beside the account.
    by_job: bool = False

    @property
    def wanted(self) -> tuple[match.Wanted, ...]:
        """The rows a download was made from, the ones a planned file can answer."""
        return tuple(row.wanted for row in self.rows if row.carried)


@dataclass(frozen=True, slots=True)
class Member:
    """One track an INBOX playlist holds, in the account playlist's order (U128).

    ``file`` is a planned file this landing brings, a NEW member; ``paths`` are
    the library files an owned row resolved to, an OWNED member, whose row
    each medium finds by path before the gate (:func:`resolve_owned`) and keeps
    in ``row``: the content row's id natively, the export's TrackID on the bridge.
    """

    position: int
    file: Path | None = None
    paths: tuple[str, ...] = ()
    row: str = ""
    #: The row's words and report state, for the warning when no row is found.
    artist: str = ""
    title: str = ""
    state: str = ""

    def left(self, why: str) -> Left:
        """This member as a row its playlist does not hold, because ``why``."""
        return Left(self.position, self.artist, self.title, self.state, why)


@dataclass(frozen=True, slots=True)
class Claim:
    """What one playlist on the account claims of a landing, before it is named."""

    source: Source
    members: tuple[Member, ...]
    left: tuple[Left, ...] = ()

    @property
    def files(self) -> tuple[Path, ...]:
        """The planned files among the members, in the account playlist's order."""
        return tuple(one.file for one in self.members if one.file is not None)


@dataclass(frozen=True, slots=True)
class Claimed:
    """One INBOX playlist a landing writes for one playlist on the account."""

    #: The name it lands as, the account's own or that with `` 2`` and on.
    name: str
    #: The account's name for it, which ``name`` differs from only by a count.
    account_name: str
    playlist_id: str
    #: Every member, new and owned, in the account playlist's order (U128).
    members: tuple[Member, ...] = ()
    #: The rows of the account playlist it does not hold, each with why.
    left: tuple[Left, ...] = ()
    #: The job named outright that it mirrors (U1171), ``""`` for a pass's.
    job_id: str = ""

    @property
    def files(self) -> tuple[Path, ...]:
        """The planned files it holds, in the account playlist's order."""
        return tuple(one.file for one in self.members if one.file is not None)

    @property
    def owned(self) -> int:
        return sum(1 for one in self.members if one.file is None)

    def identity(self) -> dict[str, Any]:
        """What a gate's digest covers for it, so another split is another plan.

        The owned members and the left rows are keys only when there are any,
        so a claim of new files alone keeps the digest it had before U128.
        """
        identity: dict[str, Any] = {
            "name": self.name,
            "account": self.playlist_id,
            "files": [path.name for path in self.files],
        }
        if self.owned:
            identity["members"] = [
                one.file.name if one.file is not None else {"paths": list(one.paths), "row": one.row}
                for one in self.members
            ]
        if self.left:
            identity["left"] = [one.identity() for one in self.left]
        return identity


@dataclass(frozen=True, slots=True)
class HeartRow:
    """One heart a hearts job carried: the row, and when the account said it was made."""

    wanted: match.Wanted
    hearted: datetime | None
    #: The provider's identifier, the job's item key.
    ref: str
    job_id: str
    #: Whether the job said anything about the date: a row frozen before U120
    #: carries no key, and its month is nobody's to guess.
    known: bool = True
    #: The library files an owned report resolved the row to (U146).
    paths: tuple[str, ...] = ()

    @property
    def title(self) -> str:
        return f"{self.wanted.artist} - {self.wanted.spelled or self.wanted.title}"


@dataclass(frozen=True, slots=True)
class Hearted:
    """One planned file that is a heart, and the month playlist it goes to (U120, U145)."""

    path: Path
    hearted: datetime | None
    ref: str
    known: bool = True

    @property
    def month(self) -> str | None:
        """The month playlist, ``Undated`` for a heart the account dates nowhere,
        and None for one whose job never said, which the backfill dates later."""
        from cratekit.favorites import placeholders  # noqa: PLC0415 - favorites is toggleable

        return placeholders.month_label(self.hearted) if self.known else None


def is_hearts_job(job: jobs.Job) -> bool:
    """Whether ``job`` listed the account's hearts, whatever queued it."""
    return (
        job.handler_key in intake_cli.INTAKE_KEYS
        and str((job.payload or {}).get("source_id") or "") == intake_cli.FAVORITES_SOURCE_ID
    )


def carried_hearts(
    store, job: jobs.Job, *, states: frozenset[str] | None = CARRIED_STATES
) -> tuple[HeartRow, ...]:
    """The rows of a hearts job in ``states``, each with its frozen date.

    By default the rows a landing's files can answer. ``states=None`` reads
    every row, for ``crate favorites split`` (U145) and ``backfill`` (U146);
    ``{OWNED}`` is the landing's owned hearts. One reader of the frozen rows,
    so no two can disagree about a heart's date or identifier.
    """
    from cratekit.favorites import placeholders  # noqa: PLC0415 - favorites is toggleable
    from cratekit.intake import missing_cli

    found: list[HeartRow] = []
    for report in missing_cli.job_reports(store, job):
        if states is not None and report.get("state") not in states:
            continue
        said = report.get("track") or {}
        found.append(
            HeartRow(
                wanted=intake_cli.thawed(said),
                hearted=placeholders.parse_hearted(said.get(intake_cli.HEARTED)),
                ref=str(said.get("ref") or report.get("item_id") or ""),
                job_id=job.job_id,
                known=intake_cli.HEARTED in said,
                paths=tuple(str(path) for path in (report.get("paths") or ())),
            )
        )
    return tuple(found)


def prefer_dated(held: HeartRow | None, row: HeartRow) -> bool:
    """Whether ``row`` is the mention of a heart to keep over ``held``.

    One rule for the landing and the backfill, the first mention unless a
    later one knows the date, or two readers would put one heart in two months.
    """
    return held is None or (not held.known and row.known)


def hearts(
    cfg: config.Config, pass_name: str, *, states: frozenset[str] | None = CARRIED_STATES
) -> tuple[HeartRow, ...]:
    """Every heart the pass's hearts jobs reported in ``states``, in queue order, a row once."""
    found: dict[str, HeartRow] = {}
    with jobs.open_store() as store:
        queued = sorted(
            batch_name.pass_jobs(cfg, pass_name), key=lambda job: (job.created, job.job_id)
        )
        for job in queued:
            if not is_hearts_job(job):
                continue
            for row in carried_hearts(store, job, states=states):
                if prefer_dated(found.get(row.ref), row):
                    found[row.ref] = row
    return tuple(found.values())


def owned_hearts(cfg: config.Config, pass_name: str | None) -> tuple[HeartRow, ...]:
    """The hearts the pass's hearts jobs found the library already held (U146).

    The report's own answer with its files, as for an owned account playlist
    member. Only while the pass holds the newest hearts job on the library:
    a job is a snapshot of the account, so an older pass's owned hearts may
    have been dropped since and are left to the latest pass and the backfill.
    """
    if not pass_name:
        return ()
    with jobs.open_store() as store:
        mine = [job for job in batch_name.pass_jobs(cfg, pass_name) if is_hearts_job(job)]
        if not mine:
            return ()
        newest = max((job.created, job.job_id) for job in mine)
        superseded = any(
            (job.created, job.job_id) > newest
            for job in batch_name.succeeded_intake_jobs(store, cfg)
            if is_hearts_job(job)
        )
    if superseded:
        return ()
    return hearts(cfg, pass_name, states=frozenset({OWNED}))


def _tied(
    wanted: match.Wanted, index: Any, planned: dict[Path, Path], order: dict[Path, int]
) -> list[Path]:
    """The planned files the match rule ties ``wanted`` to, in plan order; none unless MATCHED."""
    resolved = match.resolve_one(
        wanted, index, suppresses=_never_suppressed, suppression_id=_no_suppression_id
    )
    if resolved.state is not match.MatchState.MATCHED:
        return []
    return sorted(
        {
            planned[Path(path).resolve()]
            for path in resolved.paths
            if Path(path).resolve() in planned
        },
        key=order.__getitem__,
    )


def _plan_index(files: Sequence[Path], template: Any):
    """The match index over the planned files, each resolved path's file, and its place."""
    index = match.index_paths(files, template=template)
    return index, {path.resolve(): path for path in files}, {p: i for i, p in enumerate(files)}


def answering(files: Sequence[Path], template: Any) -> Callable[[match.Wanted], list[Path]]:
    """Which of ``files`` answer a row, by the rule :func:`claims` files a landing by (U1198)."""
    index, planned, order = _plan_index(files, template)
    return lambda wanted: _tied(wanted, index, planned, order)


def hearted(
    cfg: config.Config, pass_name: str | None, files: Sequence[Path]
) -> tuple[Hearted, ...]:
    """Which of the planned ``files`` the pass's hearts asked for, with each one's month.

    The one match rule :func:`claims` uses, over the planned files only, and
    nothing for a landing of no pass (placed later by the backfill). A file
    two rows resolve to is one heart, the first row's.
    """
    if not pass_name or not files:
        return ()
    rows = hearts(cfg, pass_name)
    if not rows:
        return ()
    index, planned, order = _plan_index(files, match_cli.library_template(cfg))
    found: dict[Path, Hearted] = {}
    for row in rows:
        for held in _tied(row.wanted, index, planned, order):
            if held not in found:
                found[held] = Hearted(path=held, hearted=row.hearted, ref=row.ref, known=row.known)
    return tuple(sorted(found.values(), key=lambda one: order[one.path]))


def _named(job: jobs.Job) -> str | None:
    """The account's name the job recorded, or None for a job that is not one of his playlists."""
    if job.handler_key != PLAYLIST_KEY or is_hearts_job(job):
        return None
    name = (job.payload or {}).get(intake_cli.PLAYLIST_NAME)
    return name if isinstance(name, str) and name.strip() else None


def sources(cfg: config.Config, pass_name: str) -> tuple[Source, ...]:
    """Every playlist of the account the pass ``pass_name`` swept, in queue order.

    The pass's SUCCEEDED jobs, the set the batch is named for. A job whose
    reports cannot be read refuses before the gate, since the landing could
    not say which playlist its files belong to.
    """
    named = playlist_jobs(cfg, pass_name)
    with jobs.open_store() as store:
        return tuple(read_source(store, job, name) for job, name in named)


def playlist_jobs(cfg: config.Config, pass_name: str) -> tuple[tuple[jobs.Job, str], ...]:
    """Each account playlist job of the pass and the account's name for it, no report read.

    In the order the sweep queued them, so the refill (U134) can refuse a
    playlist before the account's tracks are read.
    """
    queued = sorted(
        batch_name.pass_jobs(cfg, pass_name), key=lambda job: (job.created, job.job_id)
    )
    return tuple((job, name) for job in queued if (name := _named(job)) is not None)


def account_of(job: jobs.Job) -> str:
    """The account's identifier for the playlist the job was queued for.

    AS THE SWEEP'S CURSOR READS IT, since a job queued by hand froze the URL a
    person typed (U1205): the landing records this, and ``sync pair`` and the
    twins look that record up by identifier.
    """
    from cratekit.sync import playlists  # noqa: PLC0415 - sync imports this package

    return playlists.recorded_as(job)


def read_source(store, job: jobs.Job, name: str) -> Source:
    """One account playlist job as a :class:`Source`, every report in item order (U128)."""
    from cratekit.intake import missing_cli

    return Source(
        playlist_id=account_of(job),
        name=name,
        job_id=job.job_id,
        rows=tuple(
            Row(
                position=position,
                state=str(report.get("state") or ""),
                wanted=intake_cli.thawed(report["track"]),
                paths=tuple(str(path) for path in (report.get("paths") or ())),
            )
            for position, report in enumerate(missing_cli.job_reports(store, job), start=1)
        ),
    )


def mirrored(cfg: config.Config, pass_name: str) -> frozenset[str]:
    """The account playlists an earlier landing of ``pass_name`` already gave an INBOX playlist.

    Read from both media's landing records, which name each account playlist
    with the pass since U128. A record counts while its landing stands, not
    once abandoned, since the person discarded what it would have written.
    """
    standing = {
        session.SessionState.AWAITING_IMPORT,
        session.SessionState.COMMITTED_UNVERIFIED,
        session.SessionState.CLOSED,
    }
    records, _unreadable = session.scan_log(cfg)
    return frozenset(
        str(entry[ACCOUNT_KEY])
        for record in records
        if record.workflow == ingest.INTAKE_WORKFLOW and record.state in standing
        for entry in record.detail.get(ingest.INBOX_PLAYLISTS_KEY) or ()
        if isinstance(entry, dict)
        and entry.get(ACCOUNT_KEY)
        and entry.get(PASS_KEY) == pass_name
    )


def _member(row: Row, *, file: Path | None = None) -> Member:
    return Member(
        position=row.position,
        file=file,
        paths=() if file is not None else row.paths,
        artist=row.wanted.artist,
        title=row.wanted.listed,
        state=row.state,
    )


def _left(row: Row, why: str) -> Left:
    return _member(row).left(why)


def claims(
    found: Sequence[Source],
    files: Sequence[Path],
    *,
    template: Any = None,
    mirrored: Iterable[str] = (),
    whole: bool = False,
) -> tuple[Claim, ...]:
    """Each source's members in the account playlist's order, sources that hold none left out.

    A carried row is a NEW member for each planned file the match rule ties it
    to, an owned row an OWNED member carrying its report's library files, and
    any other row is LEFT with why (U128). A file two rows answer is one
    member, at the first row's place. A playlist in ``mirrored`` holds only
    the new files and lists nothing left, since the earlier landing named them.
    ``whole`` reads it like any other instead, for the landing that joins the
    playlist that one made (U1217), and claims nothing for it without a new file.
    """
    if not found or not files:
        return ()
    index, planned, order = _plan_index(files, template)
    again = set(mirrored)
    claimed: list[Claim] = []
    for source in found:
        rerun = source.playlist_id in again
        members: list[Member] = []
        seen: set[Path | tuple[str, ...]] = set()
        left: list[Left] = []
        for row in source.rows:
            if row.carried:
                tied = _tied(row.wanted, index, planned, order)
                if not tied:
                    left.append(_left(row, NOT_BROUGHT))
                for path in tied:
                    if path not in seen:
                        seen.add(path)
                        members.append(_member(row, file=path))
                continue
            if rerun and not whole:
                continue
            if row.state != OWNED:
                left.append(_left(row, SUPPRESSED if row.state == SUPPRESSED else NOT_BROUGHT))
                continue
            if not row.paths:
                left.append(_left(row, NO_PATH))
                continue
            if row.paths not in seen:
                seen.add(row.paths)
                members.append(_member(row))
        if members and not (rerun and all(one.file is None for one in members)):
            claimed.append(
                Claim(
                    source=source, members=tuple(members),
                    left=() if rerun and not whole else tuple(left),
                )
            )
    return tuple(claimed)


def one_each(claimed: Sequence[Claim]) -> tuple[Claim, ...]:
    """One claim per account playlist, the newest job's list, the older jobs' files after it (U1217).

    Two jobs of one account playlist landed together would otherwise make it
    two INBOX playlists.
    """
    found: dict[str, Claim] = {}
    for one in claimed:
        older = found.pop(one.source.playlist_id, None)
        if older is not None:
            mine = set(one.files)
            last = max(len(one.source.rows), *(member.position for member in one.members))
            more = [member for member in older.members if member.file not in (None, *mine)]
            one = replace(one, members=(
                *one.members,
                *(replace(member, position=last + at) for at, member in enumerate(more, start=1)),
            ))
        found[one.source.playlist_id] = one
    return tuple(found.values())


def split(
    cfg: config.Config, pass_name: str | None, files: Sequence[Path], *, whole: bool = False
) -> tuple[Claim, ...]:
    """What each playlist of the account the pass swept holds of this landing.

    Nothing for a landing given no pass, whose files nobody can trace to a
    playlist, and nothing for a plan of no files. ``whole`` as :func:`claims`.
    """
    if not pass_name or not files:
        return ()
    found = sources(cfg, pass_name)
    if not found:
        return ()
    return claims(
        found,
        files,
        template=match_cli.library_template(cfg),
        mirrored=mirrored(cfg, pass_name),
        whole=whole,
    )


def named(claimed: Sequence[Claim], held: Iterable[str], *, batch: str) -> tuple[Claimed, ...]:
    """Each claim with the INBOX name it lands as, given the names INBOX holds."""
    names = batch_name.inbox_names((one.source.name for one in claimed), held, batch=batch)
    return tuple(
        Claimed(
            name=name,
            account_name=one.source.name,
            playlist_id=one.source.playlist_id,
            members=one.members,
            left=one.left,
            job_id=one.source.job_id if one.source.by_job else "",
        )
        for name, one in zip(names, claimed, strict=True)
    )


def resolve_owned(
    cfg: config.Config, claimed: Sequence[Claimed], rows: Iterable[Any]
) -> tuple[tuple[Claimed, ...], tuple[tuple[str, Left], ...]]:
    """Each claim with its owned members' rows found by path, and the left rows of the emptied ones.

    One rule for both media, asked before the gate so the screen and digest
    name the rows joined. ``rows`` are :class:`cratekit.write.trees.ContentRow`
    entries. A member's files are tried in order and the first one active row
    holds answers; a file two active rows claim is no answer (U121). A claim
    left holding nothing is not written, its left rows answered by its name.
    """
    from cratekit.core import locations
    from cratekit.write import trees

    wanted = {one.paths for each in claimed for one in each.members if one.file is None}
    found: dict[tuple[str, ...], tuple[str, str]] = {}
    if wanted:
        prefix_map = [locations.PrefixRule(a, b) for a, b in cfg.resolved_prefix_map()]
        index = trees.index_active_rows(rows, root=cfg.library.root, prefix_map=prefix_map)
        for paths in wanted:
            answer = ("", NO_ROW)
            for matched in trees.match_indexed_rows(
                paths, index, root=cfg.library.root, prefix_map=prefix_map
            ):
                if matched.outcome is trees.MatchOutcome.AMBIGUOUS:
                    answer = ("", AMBIGUOUS_ROWS)
                    continue
                if matched.outcome is trees.MatchOutcome.MATCHED and matched.content_id:
                    answer = (str(matched.content_id), "")
                    break
            found[paths] = answer
    kept: list[Claimed] = []
    emptied: list[tuple[str, Left]] = []
    for one in claimed:
        members: list[Member] = []
        left = list(one.left)
        for member in one.members:
            if member.file is not None:
                members.append(member)
                continue
            row, why = found[member.paths]
            if row:
                members.append(replace(member, row=row))
            else:
                left.append(member.left(why))
        if members:
            kept.append(replace(one, members=tuple(members), left=tuple(left)))
        else:
            emptied.extend((one.name, row) for row in left)
    return tuple(kept), tuple(emptied)


# ---------------------------------------------------------------------------
# What an earlier landing listed, and what joins its INBOX playlist (U1217)
# ---------------------------------------------------------------------------


def _keys(ref: str, isrc: str | None, paths: Iterable[str]) -> frozenset[tuple[str, str]]:
    """What one row of an account playlist is known by: its identifier, its ISRC, its files."""
    named = (("ref", ref.strip()), ("isrc", match.isrc_token(isrc or "")))
    return frozenset({*(one for one in named if one[1]), *(("file", str(path)) for path in paths)})


class Earlier:
    """What the earlier landings of a playlist listed, from their jobs, each read once."""

    def __init__(self, cfg: config.Config) -> None:
        self._cfg = cfg
        self._queued: tuple[jobs.Job, ...] | None = None
        self._read: dict[str, frozenset[tuple[str, str]]] = {}

    def of(self, account: str, one: inbox_join.Recorded) -> tuple[frozenset[tuple[str, str]], str]:
        """Every row an earlier landing could have put in ``one``, and why it cannot be said.

        A row the job called missing or offered was landed for it, and one it
        called owned with a file joined it; any other row never did. ANY JOB
        NOT READ ANSWERS NOTHING, since the row it listed is the one in doubt.
        """
        from cratekit.intake import missing_cli  # noqa: PLC0415 - it imports this module

        listed: set[tuple[str, str]] = set()
        with jobs.open_store() as store:
            if self._queued is None:
                self._queued = tuple(batch_name.succeeded_intake_jobs(store, self._cfg))
            for pass_name, job_id in dict.fromkeys(one.landings):
                mine = [
                    job for job in self._queued
                    if job.handler_key == PLAYLIST_KEY
                    and (job.job_id == job_id if job_id else missing_cli.in_pass(job, pass_name))
                    and account_of(job) == account
                ]
                if not mine:
                    return frozenset(), f"no finished job of {job_id or pass_name or 'an unnamed pass'} lists it"
                for job in mine:
                    if job.job_id not in self._read:
                        try:
                            source = read_source(store, job, "")
                        except CratekitError as exc:
                            return frozenset(), exc.cause.message
                        self._read[job.job_id] = frozenset(
                            key for row in source.rows
                            if row.carried or (row.state == OWNED and row.paths)
                            for key in row_keys(row)
                        )
                    listed |= self._read[job.job_id]
        return frozenset(listed), ""


def row_keys(row: Row) -> frozenset[tuple[str, str]]:
    """:func:`_keys` of one row a job reported."""
    return _keys(row.wanted.ref, row.wanted.isrc, row.paths)


def asked_by_name(job_id: str, pass_name: str, known: Sequence[inbox_join.Recorded]) -> bool:
    """Whether this landing is the pass a person asked for this playlist by name in (U1217).

    ``crate intake playlist REF --as-pass`` is ``crate sync land --only REF``
    (U1184), read off the command line of the run that queued the job, and only
    until that pass has landed it once. A run that cannot be read asked for nothing.
    """
    from cratekit.intake import missing_cli  # noqa: PLC0415 - it imports this module

    if not pass_name or any(pass_name == name for one in known for name, _job in one.landings):
        return False
    with jobs.open_store() as store:
        job = jobs.get(store, job_id)
    if not missing_cli.in_pass(job, pass_name):
        return False
    # The run's own file, which only the layer above this one has a reader for.
    run = config.state_path("run_state") / f"{(job.payload or {}).get(missing_cli.RUN_ID)}.json"
    try:
        argv = json.loads(run.read_text())["argv"] or ()
    except (KeyError, TypeError, ValueError, OSError):
        return False
    return isinstance(argv, (list, tuple)) and any(str(arg).split("=", 1)[0] == "--only" for arg in argv)


def joining(
    cfg: config.Config, db: Any, found: inbox_join.Found, claimed: Claimed, rows: Sequence[Row], *,
    listed: tuple[frozenset[tuple[str, str]], str], landing: dict[Path, str], given: str,
    template: Any,
) -> tuple[Claimed, inbox_join.Joined]:
    """``claimed`` as its live playlist takes it: every listed row found, and the ones left off.

    A LISTED ROW IS THE ONE THE PLAYLIST HOLDS when any of its files is that
    row's, or the match rule ties it to one, so none is added twice and each
    takes its place. ``rows`` are the job's rows in order, ``listed`` what
    :meth:`Earlier.of` answered and ``landing`` the content row each landing
    file already has. ``cfg`` is the library the files are read on.
    """
    playlist = playlist_pair.read_playlist(db, found.recorded.playlist_id)
    held = playlist.rows if playlist is not None else ()
    ids = {row.content_id for row in held}
    rules = trees.prefix_rules(cfg)
    located = trees.index_active_rows(
        [trees.ContentRow(row.content_id, row.path, False) for row in held],
        root=cfg.library.root, prefix_map=rules,
    )

    def on_files(paths: Sequence[str]) -> str:
        for one in trees.match_indexed_rows(paths, located, root=cfg.library.root, prefix_map=rules):
            if one.content_id or one.content_ids:
                return str(one.content_id or one.content_ids[0])
        return ""

    earlier, unread = listed
    members: list[Member] = []
    left: list[Left] = []
    off: list[str] = []
    for one in claimed.members:
        if one.file is not None:
            members.append(replace(one, row=landing.get(one.file, "")))
            continue
        here = on_files(one.paths) or one.row
        members.append(replace(one, row=here))
        if here not in ids and (unread or row_keys(rows[one.position - 1]) & earlier):
            off.append(here)
            left.append(one.left(inbox_join.EARLIER_UNREAD if unread else inbox_join.TAKEN_OFF))
    files = {Path(path): one_id for path, each in located.items() for one_id in each[:1]}
    answers = answering(list(files), template) if claimed.left and files else None
    for one in claimed.left:
        row = rows[one.position - 1]
        here = on_files(row.paths)
        tied = [here] if here else [files[path] for path in (answers(row.wanted) if answers else ())]
        if not tied:
            left.append(one)
        members.extend(
            Member(
                position=one.position, row=key, artist=one.artist, title=one.title, state=one.state
            )
            for key in tied
        )
    new = {one.row for one in members if one.file is not None}
    return (
        replace(
            claimed, members=tuple(sorted(members, key=lambda one: one.position)),
            left=tuple(sorted(left, key=lambda one: one.position)),
        ),
        inbox_join.Joined(
            playlist_id=found.recorded.playlist_id, was=found.name, given=given,
            parent_id=found.parent_id,
            before=playlist.memberships() if playlist is not None else (),
            place=found.place, others=found.others,
            off=tuple(key for key in dict.fromkeys(off) if key not in new), unread=unread,
        ),
    )


def left_warning(left: Sequence[tuple[str, Left]]) -> list[dict[str, str]]:
    """The one warning naming every account playlist track its INBOX playlist does not hold."""
    if not left:
        return []
    named_rows = "; ".join(
        f"{playlist} {one.position}. {one.artist} - {one.title} ({one.why})"
        for playlist, one in left
    )
    return [_note(
        LEFT_OUT,
        f"{len(left)} track(s) of the account playlists are not in their INBOX "
        f"playlist, each named with why: {named_rows}",
    )]


def pending_names(cfg: config.Config) -> tuple[str, ...]:
    """Every account playlist an intake file still waiting on its import names.

    No Fresh Export holds such a file's playlists yet, so a second landing
    named only against the export could give one of them the same name.
    """
    records, _unreadable = session.scan_log(cfg)
    return tuple(
        str(entry["name"])
        for record in records
        if record.workflow == ingest.INTAKE_WORKFLOW
        and record.state is session.SessionState.AWAITING_IMPORT
        for entry in record.detail.get(ingest.INBOX_PLAYLISTS_KEY) or ()
        if isinstance(entry, dict) and entry.get("name")
    )


def unclaimed(files: Sequence[Path], claimed: Iterable[Claimed]) -> tuple[Path, ...]:
    """The planned files no account playlist claimed, which stay in the batch's playlist."""
    taken = {path for one in claimed for path in one.files}
    return tuple(path for path in files if path not in taken)


#: The refusal of a job named outright that is not an account playlist job here (U1171).
JOBS_UNUSABLE = "intake-jobs-unusable"


def _job_refused(
    job_id: str, why: str, *, flag: str = "--jobs", steps: Sequence[str] = (),
    inner: Any = None,
) -> Exception:
    """The refusal of one job by name; ``inner`` is the account's own, whose remedy it takes."""
    from cratekit.core.cause import Remedy, refuse  # noqa: PLC0415 - kept beside its one use

    return refuse(
        JOBS_UNUSABLE,
        f"{flag} named {job_id!r}, which {why}, so nothing was planned or moved",
        remedy=Remedy.FIX_COMMAND_LINE if inner is None else inner.remediation.remedy,
        steps=tuple(steps) or (
            "name only succeeded intake playlist jobs of this library queued by hand, as "
            "crate job list names them, one per account playlist; a pass's jobs take --pass",
        ),
        origin=("intake.account_playlists",),
        detail={"job": job_id},
        inner=inner,
    )


def _job_or_none(store, job_id: str) -> jobs.Job | None:

    if not job_id:
        return None
    try:
        return jobs.get(store, job_id)
    except CratekitError as exc:
        if exc.cause.reason == "job-unknown":
            return None
        raise


#: The gate fact naming each name read from the account rather than off its job (U1205).
ASKED_FACT = "names read from the account"


def _asked_or_refuse(cfg: config.Config, unnamed: Sequence[jobs.Job]) -> dict[str, str]:
    """Each job that recorded no name to the account's own name for its playlist, or the refusal.

    ONE LISTING NAMES THEM ALL, the sweep's own reading (U1205). NOT ANSWERED
    IS NOT NOT LISTED: each refuses in its own words with its own way on.
    """
    from cratekit.label import catalogue  # noqa: PLC0415 - labels is toggleable
    from cratekit.sync import playlists  # noqa: PLC0415 - sync imports this package

    if not unnamed:
        return {}
    try:
        names = playlists.account_names(catalogue.resolve(cfg))
    except CratekitError as exc:
        raise _job_refused(
            unnamed[0].job_id,
            f"recorded no account playlist name, and the account could not be asked for it "
            f"({exc.cause.message})",
            steps=(
                *exc.cause.remediation.steps,
                "run this again once the account answers, or leave the job out",
            ),
            inner=exc.cause,
        ) from exc
    found: dict[str, str] = {}
    for job in unnamed:
        identity = account_of(job)
        name = names.get(identity, "")
        if not name.strip():
            held = "gives it no name" if identity in names else "does not list it as its own"
            raise _job_refused(
                job.job_id,
                f"recorded no account playlist name for {identity}, and the account {held}, "
                f"so its playlist cannot be named",
                steps=(
                    f"leave {job.job_id} out: its tracks land, or stay, where they do without it",
                    "or, when the account holds the playlist under another identifier, queue "
                    "that one with crate intake playlist, run its job and name it instead",
                ),
            )
        found[job.job_id] = name
    return found


def asked_names(named: Sequence[tuple[jobs.Job, str]]) -> tuple[tuple[str, str], ...]:
    """Each job whose name was read from the account, and that name (U1205)."""
    return tuple((job.job_id, name) for job, name in named if _named(job) is None)


def asked_facts(asked: Sequence[tuple[str, str]]) -> dict[str, list[str]]:
    """The gate's fact for :func:`asked_names`, nothing when every job recorded its own."""
    if not asked:
        return {}
    return {ASKED_FACT: [f"{name!r} for {job_id}, which recorded none" for job_id, name in asked]}


def named_jobs(
    cfg: config.Config, job_ids: Sequence[str], *, asked: Sequence[tuple[str, str]] = ()
) -> tuple[tuple[jobs.Job, str], ...]:
    """Each job named outright and the account's name for it, in queue order, no report read (U1171).

    THE SECOND SOURCE OF CLAIMS beside a pass's jobs: the same jobs a pass would
    have queued, named by hand. EACH REFUSES BY NAME unless it is a SUCCEEDED
    account playlist job of this library, queued by hand and so carrying no
    run (a pass's job is its pass's claim) and no source (a verb's job is part
    of a playlist that verb keeps), so a landing or a split never guesses which playlist its files came from. In the order the jobs were
    queued, as a pass's are, so the order typed is never another plan.

    A RECORDED NAME IS NEVER ASKED FOR AGAIN. A job that recorded none, queued
    before U1205, has it read from the account once every job is judged
    (:func:`_asked_or_refuse`); ``asked`` is what :func:`asked_names` said of
    this plan already, so taking it again asks nothing.
    """
    from cratekit.intake import missing_cli  # noqa: PLC0415 - missing_cli imports this module

    wanted = tuple(dict.fromkeys(str(one).strip() for one in job_ids))
    if not wanted:
        raise _job_refused("", "is no job")
    found: list[jobs.Job] = []
    with jobs.open_store() as store:
        for job_id in wanted:
            job = _job_or_none(store, job_id)
            if job is None:
                raise _job_refused(job_id, "no job in this installation's queue answers")
            if job.library_id != cfg.library.volume_id:
                raise _job_refused(job_id, "was queued for another library")
            if job.handler_key != PLAYLIST_KEY or is_hearts_job(job):
                raise _job_refused(
                    job_id, f"is a {job.handler_key} job and not an account playlist's"
                )
            run = str((job.payload or {}).get(missing_cli.RUN_ID) or "")
            if run:
                # A PASS'S JOB IS ITS PASS'S CLAIM (U1171 review): named outright it
                # would mirror the account playlist a second time beside the pass's.
                raise _job_refused(
                    job_id,
                    f"a pass queued, so its landing and refill take --pass "
                    f"{missing_cli.synced_name(run)}",
                )
            queued_by = str((job.payload or {}).get("source_id") or "")
            if queued_by:
                # A VERB'S JOB UNDER NO PASS (U1205 review), ``sync pair``'s or the
                # account mirror's: the tracks its playlist lacked, never the whole
                # playlist, which that verb keeps, ``sync mark --job``'s rule.
                raise _job_refused(
                    job_id,
                    f"{queued_by} queued, not crate intake playlist run by hand, so it "
                    f"holds part of its playlist only",
                )
            if job.state is not jobs.JobState.SUCCEEDED:
                raise _job_refused(job_id, f"is {job.state}, not succeeded")
            found.append(job)
    found.sort(key=lambda one: (one.created, one.job_id))
    names = dict(asked)
    unnamed = [job for job in found if _named(job) is None and job.job_id not in names]
    names.update(_asked_or_refuse(cfg, unnamed))
    return tuple((job, _named(job) or names[job.job_id]) for job in found)


def job_sources(
    cfg: config.Config, named: Sequence[tuple[jobs.Job, str]]
) -> tuple[Source, ...]:
    """Each named job as a :class:`Source`, every report in item order, carrying its job."""
    del cfg
    with jobs.open_store() as store:
        return tuple(replace(read_source(store, job, name), by_job=True) for job, name in named)


def mirrored_jobs(cfg: config.Config, job_ids: Iterable[str]) -> frozenset[str]:
    """The account playlists an earlier landing or split of these jobs already gave an INBOX playlist.

    :func:`mirrored`'s rule, read by the job each entry names (U1171), since
    jobs named by hand belong to no pass.
    """
    wanted = set(job_ids)
    standing = {
        session.SessionState.AWAITING_IMPORT,
        session.SessionState.COMMITTED_UNVERIFIED,
        session.SessionState.CLOSED,
    }
    records, _unreadable = session.scan_log(cfg)
    return frozenset(
        str(entry[ACCOUNT_KEY])
        for record in records
        if record.workflow == ingest.INTAKE_WORKFLOW and record.state in standing
        for entry in record.detail.get(ingest.INBOX_PLAYLISTS_KEY) or ()
        if isinstance(entry, dict)
        and entry.get(ACCOUNT_KEY)
        and str(entry.get(JOB_KEY) or "") in wanted
    )


def split_jobs(
    cfg: config.Config, named: Sequence[tuple[jobs.Job, str]], files: Sequence[Path], *,
    whole: bool = False,
) -> tuple[Claim, ...]:
    """What each job named outright holds of this landing, :func:`split`'s rule (U1171)."""
    if not named or not files:
        return ()
    return claims(
        job_sources(cfg, named),
        files,
        template=match_cli.library_template(cfg),
        mirrored=mirrored_jobs(cfg, [job.job_id for job, _name in named]),
        whole=whole,
    )
