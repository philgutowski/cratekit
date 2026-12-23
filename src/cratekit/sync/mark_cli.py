"""``sync.mark``: a landed sync pass records the playlists it finished as taken, behind one gate.

SINCE U242 NO TITLE CHANGES. A finished playlist is held as taken in
:mod:`cratekit.sync.mark_record`; the account is only read. "Rename" below
names the rule, not a write. This verb is the one caller of
:func:`cratekit.sync.playlists.mark_swept`, handed the intake file a landing
wrote (R-358).

THE FILE NAMES THE PASS. The pass name is read off ``<name>_inboxed.xml``,
and the pass's jobs are those whose run spells that name (U110), compared in
the direction the name was built, never by putting the colons back.

ONLY A FINISHED PLAYLIST IS MARKED, AND THE JOB'S OWN REPORTS SAY WHAT FINISHED
MEANS. Every track the pass did not find (offered or missing) is resolved
against the library NOW by ``acquire match``'s view. A playlist is planned only
when its job SUCCEEDED and every such track is LANDED (named in the file),
OWNED, SUPPRESSED, REFUSED for good by the pass's own download, or ASKED in an
open review question (U1088); one outstanding track leaves it alone, named.

A SYNC FINISHES ON ITS OWN (U1088). A refusal is read off the pass's own
download jobs, the newest speaking for each track, and counts only when the
policy made it permanent (:func:`cratekit.acquire.cli.refused_for_good`): a
sign in, a rate limit or anything waiting mends still holds. A question is
read back from the review queue and never offered: open, it settles as asked;
answered keep, the track is owned; answered for the other version, it is
missing again and holds, so the next pass lists it. Each track settled as
refused or asked is written to :mod:`cratekit.sync.leftovers` as its playlist
is taken, and an entry whose track a later mark finds leaves.

NOT THE MANIFEST, which drops offered tracks and tracks with no provider id,
so a playlist holding either would be marked over a track not in the library.
The per playlist reports are read instead.

A FILE OF NO PASS IS A PLAN OF NOTHING, NOT A REFUSAL, decided before the
account is listed, still gated, ending NO_OP with a warning.

A RUN THAT SHOWED ITS GATE AND NOW PLANS NOTHING WAITS NO MORE (R-2669):
planned again in place with no playlist to mark, its playlist marked another
way since, a run holding no answer has its offer, screen and open gate
withdrawn and ends NO_OP without asking again, so no approval window offers
an Apply that marks nothing. A fresh run with nothing planned still shows its
gate, and a run already answered is never rewritten.

The plan is shown first and the engine rechecks against a second listing, so
a playlist changed since is skipped and said. A FAILURE PART WAY NAMES WHAT WAS
MARKED, keeping an account or record refusal's reason; anything else is this
build's defect.

A DATABASE NATIVE INTAKE TREE WRITES NO INTAKE FILE (R-777), so the pass is
named with ``--pass``, each held track counts owned, and the proof is a
:class:`cratekit.sync.marks.NativeLanding`, made once the medium reads native
and read again before the first mark. ``--pass`` on the bridge is refused
naming ``--xml``.

EVERY MARK IS A TAKEN ENTRY UNDER THE PASS (U242), stamped with the time
``organize --only file`` reads a year from; ``sync unmark`` lets it go.

A PLAYLIST HELD BACK IS OWED BY THE NEXT PASS (U1113). :func:`held_back` names
every playlist an earlier pass took and could not mark, with the tracks its
job did not find, for ``intake missing --run`` to list beside the pass's own;
once they land, this pass's next mark finds the playlist whole. A download
of a later pass speaks for a track here only when its list's manifest names
one of this pass's playlists for it, so a refusal for good there settles it.

``--job`` MARKS A PLAYLIST AN INTAKE RUN TOOK OUTSIDE ANY PASS (U1113), by the
job, once every track it asked for is settled: there is nothing to land, so
the job read whole is the proof (:class:`cratekit.sync.marks.JobSettled`). It
is taken under ``intake-<job>``, so ``organize --only file`` files it and
``sync unmark --pass intake-<job>`` lets it go. A job of a pass is refused,
unless every track it asked for was already owned (U1116): nothing of that
playlist can land, so no landing would ever prove it, and the job read whole
is its proof as it is for one taken by hand. :func:`owned_whole` names every
such playlist of a pass, for the pass to report with its mark and its twin.
A run id given as the job is refused naming the playlist jobs that run queued.

Layer: modules. The builder's parameters are unannotated so this file does not
import the CLI registry (KTD23).
"""

from __future__ import annotations

import shlex
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from cratekit.acquire import cli as acquire_cli
from cratekit.acquire import listdoc, match, match_cli
from cratekit.cli.output import Envelope, digest_of, timestamp
from cratekit.core import config, jobs, locations, review
from cratekit.core.cause import CratekitError, Outcome, Scope, refuse
from cratekit.core.exit_codes import Remedy
from cratekit.intake import beside, ingest, land_cli, landing, missing_cli, native
from cratekit.intake import cli as intake_cli
from cratekit.sync import cli as sync_cli
from cratekit.sync import leftovers, mark_record, marks, playlists, sources
from cratekit.write import rbxml

_ORIGIN = ("sync.mark",)

#: What a planned item carries, and what the apply turns it into.
MARK = "mark"
MARKED = "marked"
SKIP = "skip"

#: Why a playlist of the pass is not planned, one word each.
ALREADY_MARKED = "already-marked"
NOT_LISTED = "not-listed"
JOB_UNFINISHED = "job-unfinished"
#: The label batch debris word, read through the enum so both verbs spell it one way (R-361).
LABEL_DEBRIS = str(playlists.Excluded.LABEL_DEBRIS)
REPORTS_UNREADABLE = "reports-unreadable"
ROWS_OUTSTANDING = "rows-outstanding"
#: Why a planned playlist was not renamed after all: the engine's recheck.
CHANGED_SINCE = "changed-since-plan"

#: The reasons the pass did not complete a playlist, so naming one with
#: ``--playlist`` is refused rather than skipped (U174).
UNFINISHED = frozenset({JOB_UNFINISHED, REPORTS_UNREADABLE, ROWS_OUTSTANDING})

#: The gate screen's line naming a plan narrowed by ``--playlist``.
ONLY_SAID = "only the playlists named"

#: The warning of a run whose gate was withdrawn, its plan now nothing (R-2669).
WITHDRAWN = "sync-mark-withdrawn"

#: What the gate screen and the warning say about a file of no pass.
NO_PASS_SAID = (
    "no playlist job a sync pass queued on this library belongs to this file, so "
    "there is nothing to record from it"
)

#: The ways a track the pass did not find is no longer owed: the three the
#: library answers, and the two it is settled without (U1088).
LANDED = "landed"
OWNED = "owned"
SUPPRESSED = "suppressed"
REFUSED = leftovers.REFUSED
ASKED = leftovers.ASKED
SETTLED_KINDS = (LANDED, OWNED, SUPPRESSED, REFUSED, ASKED)

#: The gate screen's line naming what a mark settles without the track.
LEFT_SAID = "settled without the track"

#: Each question's shape, as the leftovers log says it in one sentence.
_ASKED_WHY = {
    match.Why.VERSION_DIFFERS: "the library holds another version of it",
    match.Why.TITLE_APPROXIMATE: "the library holds a track whose title is close but not the same",
}

#: The report states saying the pass did not find the track; the others were never owed.
_NOT_FOUND = frozenset({"missing", "offered"})


def build_mark(parser, entry) -> None:
    del entry
    proof = parser.add_mutually_exclusive_group(required=True)
    proof.add_argument(
        "--xml",
        metavar="XML",
        help="the intake file crate intake land wrote for the sync pass",
    )
    proof.add_argument(
        "--pass",
        dest="pass_name",
        metavar="NAME",
        help=(
            "the sync pass to mark, by the name it was landed with, on a database "
            "native intake tree, which writes no intake file"
        ),
    )
    proof.add_argument(
        "--job",
        dest="job",
        metavar="JOB_ID",
        help=(
            "the playlist one crate intake playlist job took outside any sync pass, "
            "marked once every track it asked for is in the library, or a sync "
            "pass's playlist job whose every track was already owned"
        ),
    )
    parser.add_argument(
        "--playlist",
        action="append",
        default=[],
        metavar="ID",
        help=(
            "mark only this playlist of the pass, by its account identifier; "
            "repeatable. A playlist the pass did not complete is refused by name"
        ),
    )
    parser.set_defaults(_handler=sync_mark)


def _blocked(message: str, *steps: str, **detail: Any) -> CratekitError:
    return marks.blocked(_ORIGIN, message, *steps, **detail)


@dataclass
class _Playlist:
    """One playlist of the pass, and whether the landed file finishes it."""

    identity: str
    name: str
    job: jobs.Job
    wanted: tuple[match.Wanted, ...] = ()
    settled: dict[str, int] = field(default_factory=lambda: dict.fromkeys(SETTLED_KINDS, 0))
    outstanding: list[dict[str, str]] = field(default_factory=list)
    #: The tracks settled as refused or asked, which the leftovers log keeps (U1088).
    left: list[leftovers.Leftover] = field(default_factory=list)
    #: The tracks a job's twin leaves off, a rejected answer's (U1168).
    rejected: list[dict[str, str]] = field(default_factory=list)
    #: The track ids the library holds now, by :class:`OwnedNow` (U1206).
    held: set[str] = field(default_factory=set)
    reason: str | None = None
    why: str = ""

    @property
    def planned(self) -> bool:
        return self.reason is None


def _pass_name(xml: Path) -> str:
    """The name the pass's list and intake file share, read off the file (not the batch's, U110)."""
    # RETIRED OR NOT (R-501); a retired intake file names the same pass.
    written = land_cli.unretired_name(xml.name)
    if not written.endswith(land_cli.INTAKE_SUFFIX) or written == land_cli.INTAKE_SUFFIX:
        raise _blocked(
            f"{xml.name} is not named as an intake file, so it does not say which "
            f"sync pass it landed and nothing can be marked from it",
            f"pass the file ending in {land_cli.INTAKE_SUFFIX} that crate intake land wrote",
            path=str(xml),
        )
    return written[: -len(land_cli.INTAKE_SUFFIX)]


#: The pass name rule, public so ``label mark`` reads a pass the same way (R-835).
pass_name_of = _pass_name


def _comparable(path: str | Path) -> str:
    """A path as both sides spell it, THROUGH THE FILESYSTEM and then the form.

    Resolved first, since a root reached through a link spells files differently
    in the intake file and the index.
    """
    return locations.norm_for_compare(str(Path(path).resolve()))


def _locations(xml: Path) -> frozenset[str]:
    """Every local file the intake file names, comparable to a path off the disk."""
    try:
        content = xml.read_bytes()
    except OSError as exc:
        raise _blocked(
            f"{xml.name} could not be read ({exc.strerror or exc}), so what it landed "
            f"is unknown and nothing was marked",
            "write the importable file, then mark the remote side",
            path=str(xml),
        ) from exc
    named: set[str] = set()
    for track in rbxml.collection_tracks(content):
        recorded = rbxml.attributes(content, track).get("Location") or ""
        if not recorded:
            continue
        try:
            named.add(_comparable(locations.location_to_path(recorded)))
        except locations.LocationDecodeError:
            # Another host's location is nothing this landing put here; passed over.
            continue
    if not named:
        raise _blocked(
            f"{xml.name} names no track on this machine, so it is not an intake file "
            f"a landing wrote and nothing was marked",
            f"pass the file ending in {land_cli.INTAKE_SUFFIX} that crate intake land wrote",
            path=str(xml),
        )
    return frozenset(named)


#: Where a sync pass's name comes from, as a native proof's refusal says it.
SYNC_PASS_NAMED = "the name crate intake missing --run gave"


def _native_proof(
    cfg: config.Config,
    name: str,
    *,
    verb: str = "crate sync mark",
    named: str = SYNC_PASS_NAMED,
) -> marks.NativeLanding:
    """The native proof for a pass named on the command line, or the refusal.

    THE MEDIUM IS ``ingest.intake_medium`` AND NO COPY OF IT (R-770). ``verb``
    and ``named`` word the refusal for the caller, ``label mark --pass``
    included (R-1056).
    """
    if not landing.plain_name(name):
        raise _blocked(
            f"{name!r} is not a pass name a landing could have been given, so it names "
            f"no pass and nothing was marked",
            f"pass {named} to the landing as --pass, and mark by that same name",
            pass_name=name,
        )
    medium = ingest.intake_medium(cfg)
    if medium.declared is None:
        # AN UNREACHABLE ROOT DECIDES NOTHING, so it is not called the bridge.
        raise _blocked(
            f"the library root {cfg.library.root} could not be reached, so whether the "
            f"intake tree is database native cannot be read and nothing was marked",
            f"mount the library volume, then run {verb} again",
            pass_name=name,
        )
    if not medium.native:
        raise _blocked(
            f"the intake tree is on the xml bridge, so the landing of {name!r} wrote an "
            f"intake file and that file is what proves the pass landed; nothing was marked",
            f"pass the file ending in {land_cli.INTAKE_SUFFIX} that crate intake land "
            f"wrote as --xml",
            pass_name=name,
        )
    landings = native.landings_of_pass(cfg, name)
    if not landings:
        raise _blocked(
            f"no landing of {name!r} into the database native intake tree committed, so "
            f"nothing proves the pass landed and nothing was marked",
            f"land the pass with crate intake land --pass and {named}, then run {verb} "
            f"--pass with that same name",
            pass_name=name,
        )
    return marks.NativeLanding(
        tree_id=medium.declared.intake.id, pass_name=name, landings=landings
    )


#: The native proof, public so ``label mark --pass`` proves a pass the same way (R-1056).
native_proof = _native_proof


def native_passes(cfg: config.Config) -> tuple[str, ...]:
    """The passes a database native landing committed, for a caller that marks every pass.

    NONE ON A TREE READ AS THE BRIDGE, so a record left from before a revert is
    not planned as a refusal on every run (R-915, U174). A ROOT THAT CANNOT BE
    REACHED IS REFUSED, NEVER READ AS NO PASS, or a caller would show a clean
    plan over passes it could not see.
    """
    medium = ingest.intake_medium(cfg)
    if medium.declared is None:
        raise _blocked(
            f"the library root {cfg.library.root} could not be reached, so the passes "
            f"its native landings committed cannot be read and none was planned",
            "mount the library volume, then plan the marks again",
        )
    if not medium.native:
        return ()
    return native.landed_passes(cfg)


def _pass_jobs(store, cfg: config.Config, name: str, handler_key: str) -> list[jobs.Job]:
    """The playlist jobs of the pass the intake file is named after, oldest first."""
    return sorted(
        (
            job
            for job in playlists.source_jobs(store, cfg, handler_key=handler_key)
            if missing_cli.in_pass(job, name)
        ),
        key=lambda job: (job.created, job.job_id),
    )


def _spelled(wanted: match.Wanted) -> str:
    return f"{wanted.artist} - {wanted.title}" + (f" ({wanted.version})" if wanted.version else "")


_WHY = {
    NOT_LISTED: "the account no longer lists it, so there is nothing to record",
    ALREADY_MARKED: "Cratekit already holds it as taken",
    LABEL_DEBRIS: (
        "its name is the source system's label run debris, which a sync never "
        "offers and never renames"
    ),
    JOB_UNFINISHED: "its intake job did not succeed, so its tracks were never all resolved",
}


def _decided(store, sweep: playlists.Sweep, found: list[jobs.Job]) -> list[_Playlist]:
    """Every playlist of the pass, with the cheap reasons decided and the rest's
    unfound tracks read off their reports. Nothing here walks the library."""
    listed = sweep.names()
    latest: dict[str, jobs.Job] = {}
    for job in found:
        # AS THE CURSOR RECORDS IT (U1113), so a job queued by hand under a
        # link names the playlist the account lists; a pass's own is verbatim.
        identity = playlists.recorded_as(job)
        if identity:
            latest[identity] = job
    decided: list[_Playlist] = []
    for identity, job in latest.items():
        entry = _Playlist(identity=identity, name=listed.get(identity, ""), job=job)
        decided.append(entry)
        if not entry.name:
            entry.reason = NOT_LISTED
        elif playlists.is_taken(identity, entry.name, sweep.taken):
            entry.reason = ALREADY_MARKED
        elif playlists.is_library_debris(entry.name):
            entry.reason = LABEL_DEBRIS
        elif job.state is not jobs.JobState.SUCCEEDED:
            entry.reason = JOB_UNFINISHED
        if entry.reason is not None:
            entry.why = _WHY[entry.reason]
            continue
        try:
            reports = missing_cli.job_reports(store, job)
        except CratekitError as exc:
            # UNREAD IS NOT NOTHING OWED. The playlist is left alone.
            entry.reason = REPORTS_UNREADABLE
            entry.why = exc.cause.message
            continue
        entry.wanted = tuple(
            intake_cli.thawed(report["track"])
            for report in reports
            if report["state"] in _NOT_FOUND
        )
    return decided


def _download_list(job: jobs.Job) -> tuple[Path, str] | None:
    """A download job's list and the name it was written under, or None.

    A pass's is ``<run>_synced`` (:func:`cratekit.intake.beside.pass_of`), and
    one job's ``intake-<job>``, as ``intake missing`` names them (U1113).
    """
    if job.handler_key != beside.DOWNLOAD_KEY:
        return None
    listed = Path(str((job.payload or {}).get(acquire_cli.LIST) or ""))
    name = listed.name.removesuffix(listdoc.LIST_SUFFIX)
    return None if name == listed.name or not name else (listed, name)


def _joined_for(listed: Path, name: str, identities: frozenset[str]) -> frozenset[str]:
    """The tracks a download's list joined for one of ``identities`` (U1113).

    READ OFF THE LIST'S MANIFEST, whose provenance names every playlist a row
    was listed for, so a later pass's download of a track a held playlist owed
    speaks for that playlist. A manifest that cannot be read names none, and
    the track still holds, as it did before the join.
    """
    if not identities:
        return frozenset()
    try:
        rows = listdoc.read_manifest(listed.with_name(f"{name}{listdoc.MANIFEST_SUFFIX}"))
    except listdoc.ListDocRefused:
        return frozenset()
    # EVERY PLAYLIST THAT ASKED, the first alone when it was the only one.
    return frozenset(
        row.ref
        for row in rows
        if identities.intersection(row.provenance.source_refs or (row.provenance.source_ref,))
    )


def _refusals(
    store, cfg: config.Config, name: str, identities: frozenset[str] = frozenset()
) -> dict[str, Any]:
    """Each track the pass's own downloads refused for good, by its id: its cause.

    THE NEWEST DOWNLOAD SPEAKS FOR A TRACK (``list_jobs`` is newest first), so
    a later one that took it, or failed it in a way waiting mends, outranks an
    older refusal. A cancelled download said nothing about its tracks.

    ANOTHER LIST'S DOWNLOAD SPEAKS ONLY FOR WHAT IT WAS LISTED FOR (U1113): a
    track its list joined for one of ``identities``, the playlists being
    settled, since a held playlist's track is downloaded by a later pass.
    ``name`` is the pass's list name, or ``intake-<job>`` for one job's.
    """
    said: dict[str, Any] = {}
    for job in jobs.list_jobs(store):
        found = _download_list(job)
        if (
            found is None
            or job.library_id != cfg.library.volume_id
            or job.state is jobs.JobState.CANCELLED
        ):
            continue
        joined = None if found[1] == name else _joined_for(*found, identities)
        if joined is not None and not joined:
            continue
        for item in jobs.items(store, job.job_id):
            if item.item_id in said or (joined is not None and item.item_id not in joined):
                continue
            said[item.item_id] = item.cause if acquire_cli.settled_for_good(item) else None
    return {track: cause for track, cause in said.items() if cause is not None}


@dataclass(frozen=True)
class Owed:
    """One taken playlist an earlier pass could not mark, and what it still owes (U1113)."""

    identity: str
    job: jobs.Job
    #: The pass that took it, as its list and landing are named.
    pass_name: str
    #: The job's reports of the tracks it did not find, missing or offered,
    #: less every track a download refused for good.
    reports: tuple[dict[str, Any], ...]


@dataclass(frozen=True)
class HeldBack:
    """What every taken, unmarked playlist of an earlier pass still owes (U1113)."""

    owed: tuple[Owed, ...] = ()
    #: The jobs whose reports could not be read, and why, so none reads as owing nothing.
    unread: tuple[tuple[jobs.Job, str], ...] = ()


def held_back(store, cfg: config.Config, *, besides: str = "") -> HeldBack:
    """Every playlist an earlier sync pass took and no mark holds as taken, with the
    tracks its job did not find that no download refused for good (U1113).

    THE MARK'S OWN READING, cheap half: the latest job of each playlist this
    source queued for this library, succeeded, of a pass other than
    ``besides`` that LANDED, by its intake file or its native landing, so a
    pass still on its way to its own landing keeps its tracks, and not in the
    record's taken ledger. The library is NOT
    walked here: a caller asks each track again before listing it, as the
    mark does before it settles one. A refusal is read as the mark reads it,
    the pass's own downloads and any other pass's that listed the track for
    the playlist, so a track no download can settle is never asked for again.
    A record that cannot be read refuses, never read as nothing taken.
    """
    taken = playlists.taken_ids(cfg)
    by_pass: dict[str, list[tuple[str, jobs.Job]]] = {}
    for identity, job in _latest(store, cfg).items():
        run = str((job.payload or {}).get(missing_cli.RUN_ID) or "")
        if (
            not run
            or run == besides
            or identity in taken
            or job.state is not jobs.JobState.SUCCEEDED
        ):
            continue
        by_pass.setdefault(missing_cli.synced_name(run), []).append((identity, job))
    landed = _landed_passes(cfg, by_pass)
    owed: list[Owed] = []
    unread: list[tuple[jobs.Job, str]] = []
    for name in sorted(by_pass.keys() & landed):
        held = sorted(by_pass[name], key=lambda one: (one[1].created, one[1].job_id))
        refused = _refusals(store, cfg, name, frozenset(identity for identity, _job in held))
        for identity, job in held:
            try:
                reports = missing_cli.job_reports(store, job)
            except CratekitError as exc:
                unread.append((job, exc.cause.message))
                continue
            rows = tuple(
                report
                for report in reports
                if report["state"] in _NOT_FOUND
                and str(intake_cli.thawed(report["track"]).ref or "") not in refused
            )
            if rows:
                owed.append(Owed(identity, job, name, rows))
    return HeldBack(tuple(owed), tuple(unread))


def _latest(store, cfg: config.Config) -> dict[str, jobs.Job]:
    """The latest job of each playlist the sync source queued for this library."""
    spec = next(one for one in sources.SPECS if one.source_id == playlists.SOURCE_ID)
    latest: dict[str, jobs.Job] = {}
    # ``source_jobs`` is newest first, so the first job of a playlist is its latest.
    for job in playlists.source_jobs(store, cfg, handler_key=str(spec.handler_key)):
        identity = playlists.recorded_as(job)
        if identity and identity not in latest:
            latest[identity] = job
    return latest


#: The one report state saying the library already held the track (U1116).
_OWNED_STATE = "owned"


def owned_count(store, job: jobs.Job) -> int:
    """How many tracks ``job`` asked for, when it succeeded and every report says
    owned, else 0 (U1116). A report that cannot be read refuses, never read as owned.

    ONE TRACK SHORT IS NOT WHOLE: a track missing, offered or suppressed leaves
    the playlist on the landing's path, whose twin and mark it already has.
    """
    if job.state is not jobs.JobState.SUCCEEDED:
        return 0
    reports = missing_cli.job_reports(store, job)
    if all(str(report.get("state") or "") == _OWNED_STATE for report in reports):
        return len(reports)
    return 0


@dataclass(frozen=True)
class Whole:
    """One playlist a pass took whose every track the library already owned (U1116)."""

    identity: str
    job: jobs.Job
    #: The pass that queued the job, as its list and landing are named.
    pass_name: str
    #: The playlist's name as the account listed it when the pass queued it.
    name: str
    tracks: int
    #: The tracks the job reads as owned, by id, each as the job froze it, which
    #: its twin must hold (U1206). Filled by :func:`twin_job` alone.
    owned: Mapping[str, Mapping[str, Any]] = field(default_factory=dict)


@dataclass(frozen=True)
class OwnedWhole:
    """Every playlist a pass took owned whole, and the jobs that could not be read."""

    whole: tuple[Whole, ...] = ()
    unread: tuple[tuple[jobs.Job, str], ...] = ()


def owned_whole(store, cfg: config.Config, *, skip: Collection[str] = ()) -> OwnedWhole:
    """Every playlist whose latest pass job found every track already owned (U1116).

    Nothing of such a playlist downloads, so no landing writes its twin and no
    landed pass marks it. ``skip`` names the playlists not to read, a paired
    one since its twin is made. A job whose reports cannot be read is named in
    ``unread``, never read as owned or as owing nothing.
    """
    passed = frozenset(skip)
    whole: list[Whole] = []
    unread: list[tuple[jobs.Job, str]] = []
    for identity, job in sorted(_latest(store, cfg).items(), key=lambda one: one[1].created):
        run = str((job.payload or {}).get(missing_cli.RUN_ID) or "")
        if not run or identity in passed:
            continue
        try:
            count = owned_count(store, job)
        except CratekitError as exc:
            unread.append((job, exc.cause.message))
            continue
        if count:
            whole.append(Whole(identity, job, missing_cli.synced_name(run), _named(job), count))
    return OwnedWhole(tuple(whole), tuple(unread))


def _named(job: jobs.Job) -> str:
    """The playlist a job took, by the name the account listed, else its identifier."""
    return str((job.payload or {}).get(intake_cli.PLAYLIST_NAME) or playlists.recorded_as(job))


def _run_jobs(store, cfg: config.Config, run_id: str, handler_key: str) -> list[jobs.Job]:
    """The playlist jobs ``run_id`` queued on this library, oldest first (U1116)."""
    return sorted(
        (
            job
            for job in jobs.list_jobs(store)
            if job.handler_key == handler_key
            and job.library_id == cfg.library.volume_id
            and str((job.payload or {}).get(missing_cli.RUN_ID) or "") == run_id
            and playlists.recorded_as(job)
        ),
        key=lambda job: (job.created, job.job_id),
    )


def _landed_passes(cfg: config.Config, wanted: Collection[str]) -> frozenset[str]:
    """Which of ``wanted`` landed: an intake file, or a native landing (U1113).

    The passes ``organize --only marks`` plans, by its own reading. The native
    landings are read only when a pass has no intake file, and a root that
    cannot be reached refuses there, never read as nothing landed.
    """
    from cratekit.organize import account  # noqa: PLC0415 - organize's one rule for a pass's file

    landed = set(account.intake_by_pass(cfg)) & set(wanted)
    if set(wanted) - landed:
        landed.update(native_passes(cfg))
    return frozenset(landed)


def mark_command(cfg: config.Config, name: str) -> str | None:
    """The command that marks the pass ``name``, or None while nothing proves it landed (R-2859).

    By the proof the mark itself takes: the intake file a landing on the xml
    bridge wrote, or a landing the database native tree committed. A root or a
    log that cannot be read refuses, never read as not landed.
    """
    from cratekit.organize import account  # noqa: PLC0415 - organize's one rule for a pass's file

    written = account.intake_by_pass(cfg).get(name)
    if written is not None:
        return shlex.join(["crate", "sync", "mark", "--xml", str(written)])
    if name in native_passes(cfg):
        return shlex.join(["crate", "sync", "mark", "--pass", name])
    return None


def _sentence(text: str) -> str:
    return text.strip().rstrip(".")


def _leftover(
    entry: _Playlist, wanted: match.Wanted, name: str, *, kind: str, reason: str, why: str,
    item_id: str = "",
) -> leftovers.Leftover:
    return leftovers.Leftover(
        pass_name=name,
        playlist_id=entry.identity,
        playlist=entry.name,
        track_id=wanted.ref,
        artist=wanted.artist,
        title=wanted.title,
        version=wanted.version or "",
        kind=kind,
        reason=reason,
        why=why,
        item_id=item_id,
        at=timestamp(),
        track=intake_cli.frozen(wanted),
    )


def _read_back(cfg: config.Config):
    """The review queue to read questions back from, or None when none was ever kept."""
    if not review.queue_path(cfg).exists():
        return None
    return review.open_store(cfg)


class OwnedNow:
    """One reading of the library as it stands, each track read as a mark settles it.

    ``acquire match``'s own view, tombstones included, and the review queue's
    answer read back and never offered. :func:`_settle` reads by it, and since
    U1202 a set's proof does, so neither has a match of its own. A twin finds
    its rows by it too (U1206, ``track_rows.TrackRows``).
    """

    def __init__(self, cfg: config.Config) -> None:
        self._index, self._suppresses, self._identify = match_cli.library_view(cfg)
        self._items = _read_back(cfg)

    @property
    def files(self) -> int:
        """How many files the library was read as holding."""
        return len(self._index)

    def read(self, wanted: match.Wanted) -> tuple[match.TrackMatch, review.Item | None]:
        found = match.resolve_one(
            wanted, self._index, suppresses=self._suppresses, suppression_id=self._identify
        )
        if found.state is not match.MatchState.NEEDS_REVIEW or self._items is None:
            return found, None
        return match_cli.read_answer(
            self._items, found, suppresses=self._suppresses, suppression_id=self._identify
        )

    def carrying(self, isrc: str) -> tuple[str, ...]:
        """Every file carrying ``isrc``, for a track listed with no title to read by (U1206)."""
        return tuple(str(one.path) for one in self._index.held_by_isrc(match.isrc_token(isrc)))

    def close(self) -> None:
        if self._items is not None:
            self._items.close()


def _settle(
    decided: list[_Playlist],
    named: frozenset[str],
    cfg: config.Config,
    *,
    name: str = "",
    refusals: dict[str, Any] | None = None,
    logged: tuple[leftovers.Leftover, ...] = (),
    rejected_settles: bool = False,
) -> frozenset[str]:
    """Resolve every track the pass did not find, against the library as it is now,
    and return the track ids of every leftovers entry the library now settles.

    THE LIBRARY IS WALKED ONLY WHEN SOMETHING ASKS, since the walk is every
    file on the music volume: a playlist to settle, or an entry of the log.

    THE VIEW IS ``acquire match``'s OWN, tombstones included. A close but not
    exact track is asked about only when the review queue holds its question
    open (U1088); with none it is OUTSTANDING, a person's to judge, as is a
    missing track no download of the pass refused for good.

    ``rejected_settles`` IS THE TWIN'S READING ALONE (U1168): a question a
    person answered rejected leaves the track off a job's twin, named, where
    a mark still owes it, so the next pass lists the other version.
    """
    asking = [entry for entry in decided if entry.planned and entry.wanted]
    if not asking and not logged:
        return frozenset()
    refused = refusals or {}
    reading = OwnedNow(cfg)
    gone: set[str] = set()
    try:
        for entry in asking:
            for wanted in entry.wanted:
                found, held = reading.read(wanted)
                if found.state is match.MatchState.MATCHED:
                    held_paths = {_comparable(path) for path in found.paths}
                    entry.settled[LANDED if held_paths & named else OWNED] += 1
                    entry.held.add(wanted.ref)
                    gone.add(wanted.ref)
                elif found.state is match.MatchState.SUPPRESSED:
                    entry.settled[SUPPRESSED] += 1
                    gone.add(wanted.ref)
                elif (
                    found.state is match.MatchState.NEEDS_REVIEW
                    and held is not None
                    and held.verdict is None
                    # THE LOG KEYS A TRACK BY ITS ID, so a row with none holds.
                    and wanted.ref
                ):
                    entry.settled[ASKED] += 1
                    asks = _ASKED_WHY.get(found.why, f"a review question asks about it ({found.why})")
                    entry.left.append(
                        _leftover(
                            entry, wanted, name, kind=ASKED, reason=str(found.why),
                            why=f"{asks}, and review item {held.item_id} asks whether that "
                            f"one will do",
                            item_id=held.item_id,
                        )
                    )
                elif (
                    rejected_settles
                    and found.state is match.MatchState.MISSING
                    and found.why == match.Why.VERDICT_REJECTED
                ):
                    entry.rejected.append(
                        {
                            "id": wanted.ref,
                            "track": _spelled(wanted),
                            "why": "a person answered the library's version will not do",
                        }
                    )
                elif wanted.ref and wanted.ref in refused:
                    cause = refused[wanted.ref]
                    entry.settled[REFUSED] += 1
                    entry.left.append(
                        _leftover(
                            entry, wanted, name, kind=REFUSED, reason=cause.reason,
                            why=f"the pass's download refused it for good: "
                            f"{_sentence(cause.message)}",
                        )
                    )
                else:
                    entry.outstanding.append(
                        {
                            "id": wanted.ref,
                            "track": _spelled(wanted),
                            "why": f"{found.state}, {found.why}",
                        }
                    )
            if entry.outstanding:
                entry.reason = ROWS_OUTSTANDING
                entry.why = (
                    f"{len(entry.outstanding)} track(s) the pass did not find are still not "
                    f"in the library: "
                    + "; ".join(f"{row['track']} ({row['why']})" for row in entry.outstanding)
                )
        for one in logged:
            # AN ENTRY LEAVES once the library settles its track: landed, owned,
            # answered keep, or deleted on purpose since.
            found, _held = reading.read(intake_cli.thawed(one.track))
            if found.state in (match.MatchState.MATCHED, match.MatchState.SUPPRESSED):
                gone.add(one.track_id)
    finally:
        reading.close()
    return frozenset(gone)


def _item(entry: _Playlist) -> dict[str, Any]:
    base: dict[str, Any] = {"id": entry.identity, "name": entry.name, "job_id": entry.job.job_id}
    if entry.planned:
        return {
            **base,
            "action": MARK,
            **entry.settled,
            "leftovers": [
                {
                    "id": one.track_id,
                    "track": one.said,
                    "kind": one.kind,
                    "reason": one.reason,
                    "why": one.why,
                    "item_id": one.item_id,
                }
                for one in entry.left
            ],
        }
    return {
        **base,
        "action": SKIP,
        "reason": entry.reason,
        "why": entry.why,
        "outstanding": list(entry.outstanding),
    }


def _payload(
    decided: list[_Playlist],
    *,
    proof: Path | marks.NativeLanding | marks.JobSettled,
    seen,
    named: tuple[str, ...] = (),
) -> dict[str, Any]:
    items = [_item(entry) for entry in decided]
    planned = sorted((item["id"], item["name"]) for item in items if item["action"] == MARK)
    if isinstance(proof, marks.JobSettled):
        # NOTHING LANDED, so the job, its playlist and the marks are the identity.
        identity: dict[str, Any] = {
            "kind": "sync-mark",
            "job": proof.job_id,
            "playlist": proof.playlist_id,
            "marks": planned,
        }
    elif isinstance(proof, marks.NativeLanding):
        # NO FILE TO FINGERPRINT, so the pass, tree and marks are the identity.
        identity = {
            "kind": "sync-mark",
            "pass": proof.pass_name,
            "tree": proof.tree_id,
            # THE LANDINGS THAT PROVE IT, so a later landing is another plan.
            "landings": list(proof.landings),
            "marks": planned,
        }
    else:
        identity = {
            "kind": "sync-mark",
            "xml": str(proof),
            # THE ONE STAT ``marks.require_output`` TOOK, so a rewritten file is another plan.
            "xml_size": seen.st_size,
            "xml_mtime_ns": seen.st_mtime_ns,
            "marks": planned,
        }
    if named:
        # A NARROWED PLAN IS ANOTHER QUESTION (U174); left out when nothing is
        # named, so the whole pass's digest is unchanged.
        identity["only"] = sorted(named)
    left = sorted(
        (item["id"], one["id"], one["kind"], one["reason"])
        for item in items
        if item["action"] == MARK
        for one in item["leftovers"]
    )
    if left:
        # WHAT IS SETTLED WITHOUT ITS TRACK IS PART OF THE ANSWER (U1088), so a
        # refusal or question that changes makes another plan; left out when
        # none, so a plan of whole playlists keeps its digest.
        identity["leftovers"] = left
    return {
        "digest": digest_of(identity),
        "items": items,
        "totals": {
            "count": len(items),
            MARK: sum(1 for item in items if item["action"] == MARK),
            SKIP: sum(1 for item in items if item["action"] == SKIP),
        },
        "chunk": None,
    }


def _shown(
    payload: dict[str, Any],
    *,
    proof: Path | marks.NativeLanding | marks.JobSettled,
    named: tuple[str, ...] = (),
) -> dict[str, Any]:
    """What the gate screen puts in front of the person, one line per fact."""
    if isinstance(proof, marks.JobSettled):
        said = {
            "intake job": f"{proof.job_id}, which took playlist {proof.playlist_id} outside "
            f"any sync pass, every track it asked for settled with nothing to land"
        }
    elif isinstance(proof, marks.NativeLanding):
        said = {"pass": f"{proof.pass_name}, landed on the database native {proof.tree_id!r} tree"}
    else:
        said = {"intake file": str(proof)}
    shown: dict[str, Any] = {
        **said,
        "recorded as taken": [
            f"{item['name']}"
            + (f" (sync unmark let it go {item['put_back']})" if "put_back" in item else "")
            for item in payload["items"]
            if item["action"] == MARK
        ],
        "left alone": [
            f"{item['name'] or item['id']}: {item['why']}"
            for item in payload["items"]
            if item["action"] == SKIP
        ],
    }
    left = [
        f"{item['name']}: {one['track']} ({one['kind']}, {one['reason']})"
        for item in payload["items"]
        if item["action"] == MARK
        for one in item["leftovers"]
    ]
    if left:
        shown[LEFT_SAID] = left
    if named:
        shown[ONLY_SAID] = list(named)
    if not payload["items"]:
        shown["nothing to record"] = NO_PASS_SAID
    shown["on the account"] = "nothing is renamed; the record is Cratekit's own"
    return shown


def _failed_part_way(
    exc: Exception,
    landed: list[str],
    names: dict[str, str],
    planned: list[str],
) -> CratekitError:
    """The failure, naming what was already taken.

    A REFUSAL THE ACCOUNT OR THE RECORD RAISED KEEPS ITS REASON AND ITS REMEDY;
    anything else is this build's own defect, never called a provider outage.
    """
    marked = [names.get(identity, identity) for identity in landed]
    said = (
        f"{len(marked)} playlist(s) were recorded as taken before this failed and "
        f"stay taken: " + ", ".join(marked)
        if marked
        else "no playlist was recorded as taken before this failed"
    )
    detail = {
        "marked": list(landed),
        "unmarked": [identity for identity in planned if identity not in landed],
    }
    again = "run crate sync mark again; a playlist already taken is skipped"
    if isinstance(exc, OSError):
        # THE RECORD COULD NOT BE WRITTEN, which since U242 is the mark itself.
        return refuse(
            "sync-mark-record-unusable",
            f"{said}. The record could not be written ({type(exc).__name__}: {exc})",
            steps=("make the library's state directory writable by this account", again),
            scope=Scope.RUN,
            origin=_ORIGIN,
            detail={**detail, "kind": type(exc).__name__},
        )
    if isinstance(exc, CratekitError):
        cause = exc.cause
        return refuse(
            cause.reason,
            f"{said}. {cause.message}",
            remedy=cause.remediation.remedy,
            steps=(*cause.remediation.steps, again),
            scope=Scope.SOURCE,
            retryable=cause.retryable,
            origin=_ORIGIN,
            detail={**dict(cause.detail), **detail},
            inner=cause,
        )
    return refuse(
        "internal-error",
        f"{said}. The mark step failed in a way this build does not expect "
        f"({type(exc).__name__}: {exc})",
        scope=Scope.SOURCE,
        origin=_ORIGIN,
        detail={**detail, "kind": type(exc).__name__},
    )


@dataclass
class PassPlan:
    """One intake file's pass, planned: what the gate is asked over and what applies.

    PUBLIC FOR ``crate organize`` (U112), so it marks a pass by this verb's body.
    """

    xml: Path | None
    name: str
    payload: dict[str, Any]
    decided: list[_Playlist] = field(default_factory=list)
    sweep: Any = None
    catalogue_found: Any = None
    #: The native proof the engine waits for in place of the intake file (R-777).
    native: marks.NativeLanding | None = None
    #: The playlists ``--playlist`` narrowed to, or empty for the whole pass (U174).
    named: tuple[str, ...] = ()
    #: The track ids whose leftovers entries the library now settles (U1088).
    gone: frozenset[str] = frozenset()
    #: The job proof of a playlist one intake job took outside any pass (U1113).
    job: marks.JobSettled | None = None

    @property
    def proof(self) -> Path | marks.NativeLanding | marks.JobSettled:
        if self.job is not None:
            return self.job
        return self.native if self.native is not None else self.xml

    @property
    def said(self) -> str:
        """The pass as a person names it, the file's name or the pass's."""
        return self.xml.name if self.xml is not None else self.name

    @property
    def of_a_pass(self) -> bool:
        """Whether any playlist job a sync pass queued belongs to the file."""
        return self.sweep is not None

    @property
    def planned(self) -> list[str]:
        return [entry.identity for entry in self.decided if entry.planned]


def plan_pass(
    cfg: config.Config,
    xml: Path | None = None,
    *,
    pass_name: str | None = None,
    listing=None,
    playlists_named: Sequence[str] = (),
) -> PassPlan:
    """Plan the marks one intake file's pass earns, reading the account only when it has one.

    ``listing`` IS FOR A CALLER PLANNING MANY PASSES (U112), a callable
    answering ``(catalogue, sweep)`` so one account listing serves them all.

    ``playlists_named`` NARROWS AND NEVER WIDENS (U174). One not of the pass is
    refused before the account is listed; one the pass did not complete is
    refused by name with its reason.
    """
    named = tuple(dict.fromkeys(str(one) for one in playlists_named))
    # THE FILE FIRST (or the native proof, R-777), before the account is listed.
    native: marks.NativeLanding | None = None
    if (xml is None) == (pass_name is None):
        raise _blocked(
            "a mark names its pass by exactly one of the intake file and the pass name, "
            "and this was given both or neither; nothing was marked",
            "pass --xml on an intake tree on the bridge, or --pass on a database native one",
        )
    if xml is not None:
        seen = marks.require_output(xml)
        name = _pass_name(xml)
        located = _locations(xml)
    else:
        native = _native_proof(cfg, pass_name)
        seen = None
        name = native.pass_name
        located = frozenset()
    proof: Path | marks.NativeLanding = native if native is not None else xml

    spec = next(one for one in sources.SPECS if one.source_id == playlists.SOURCE_ID)
    handler_key = str(spec.handler_key)
    with jobs.open_store() as store:
        found = _pass_jobs(store, cfg, name, handler_key)
    _refuse_strangers(named, found, name)
    if not found:
        # BEFORE THE LISTING AND THE CREDENTIAL, which cannot change the answer.
        return PassPlan(
            xml=xml,
            name=name,
            payload=_payload([], proof=proof, seen=seen, named=named),
            native=native,
            named=named,
        )

    # THE LEFTOVERS LOG BEFORE THE ACCOUNT IS LISTED (U1088): one that cannot
    # be read refuses, since the mark could not name what it leaves behind.
    logged = tuple(leftovers.LeftoversLog(cfg).read().values())
    catalogue_found, sweep = listed(cfg) if listing is None else listing()
    with jobs.open_store() as store:
        decided = _decided(store, sweep, found)
        refusals = _refusals(
            store, cfg, name, frozenset(entry.identity for entry in decided)
        )
    if named:
        # BEFORE THE LIBRARY IS WALKED, so naming one playlist settles that one.
        decided = [entry for entry in decided if entry.identity in named]
    gone = _settle(decided, located, cfg, name=name, refusals=refusals, logged=logged)
    _refuse_unfinished(named, decided, name)

    payload = _payload(decided, proof=proof, seen=seen, named=named)
    _say_put_back(cfg, name, payload)
    return PassPlan(
        xml=xml,
        name=name,
        payload=payload,
        decided=decided,
        sweep=sweep,
        catalogue_found=catalogue_found,
        native=native,
        named=named,
        gone=gone,
    )


def _say_put_back(cfg: config.Config, name: str, payload: dict[str, Any]) -> None:
    """Say on each planned item a playlist ``name`` took and since put back or let go.

    THE RECORD BEFORE THE GATE (R-838), so an unusable one refuses now. A
    playlist since put back or let go is planned again, and the screen says so.
    """
    record = mark_record.MarkRecord(cfg)
    put_back = {
        entry.playlist_id: entry.unmarked
        for entry in record.ready()
        if entry.pass_name == name and entry.unmarked
    }
    put_back.update(
        {
            entry.playlist_id: entry.released
            for entry in record.taken().values()
            if entry.by == name and entry.released
        }
    )
    for item in payload["items"]:
        if item["action"] == MARK and item["id"] in put_back:
            item["put_back"] = put_back[item["id"]]


#: What a playlist one intake job took outside any pass is recorded as taken
#: by, ``intake-<job>``, the name ``intake missing --job`` lists it under, so
#: ``sync unmark --pass`` lets it go by that name (U1113).
JOB_PREFIX = "intake-"


def _blocked_job(
    message: str, *steps: str, nothing: str = "nothing was marked", **detail: Any
) -> CratekitError:
    return _blocked(f"{message}; {nothing}", *steps, **detail)


#: What ``sync twins --job`` says it left undone when the job it names is refused (U1116).
NO_TWIN = "no twin was planned"


def _verb(nothing: str) -> str:
    """The verb a refusal of ``_lone_job`` names, by what its caller left undone."""
    return "crate sync twins" if nothing == NO_TWIN else "crate sync mark"


def _lone_job(
    store, cfg: config.Config, job_id: str, handler_key: str, *, nothing: str = "nothing was marked"
) -> jobs.Job:
    """The playlist intake job ``--job`` names, taken outside any pass or owned
    whole by one (U1116), or the refusal."""
    try:
        job = jobs.get(store, job_id)
    except CratekitError as exc:
        queued = _run_jobs(store, cfg, job_id, handler_key)
        if queued:
            # A PASS'S RUN IS NOT A JOB (U1116): name the jobs it queued.
            said = "; ".join(f"{one.job_id} ({_named(one)})" for one in queued)
            raise _blocked_job(
                f"{job_id} is the run of a sync pass, not an intake job; the playlist "
                f"job(s) it queued are {said}",
                f"name one of those jobs: {_verb(nothing)} --job JOB_ID",
                job_id=job_id,
                nothing=nothing,
                queued=[one.job_id for one in queued],
            ) from exc
        raise _blocked_job(
            f"no job {job_id!r} is in the queue, so it names no playlist",
            "name the job crate intake playlist printed, as crate job list shows it",
            job_id=job_id,
            nothing=nothing,
        ) from exc
    if job.handler_key != handler_key or job.library_id != cfg.library.volume_id:
        raise _blocked_job(
            f"job {job_id} is not a playlist intake job of this library, so it took "
            f"no account playlist this verb could mark",
            "name the job crate intake playlist printed on this library",
            job_id=job_id,
            nothing=nothing,
        )
    if not playlists.recorded_as(job):
        # THE HEARTS FIRST, so their refusal says why whoever queued them.
        raise _blocked_job(
            f"job {job_id} took no account playlist (the hearts are not one), so there "
            f"is nothing to record as taken",
            "name the job of an account playlist",
            job_id=job_id,
            nothing=nothing,
        )
    run = str((job.payload or {}).get(missing_cli.RUN_ID) or "")
    queued_by = str((job.payload or {}).get("source_id") or "")
    if queued_by and not run:
        # QUEUED BY A VERB, NOT BY HAND: ``sync pair`` and the account mirror
        # queue a playlist's lacking tracks alone, so the job is not the
        # playlist whole and its playlist is that verb's to keep.
        raise _blocked_job(
            f"job {job_id} was queued by {queued_by}, not by crate intake playlist, so "
            f"it asked for part of its playlist only and is no proof the playlist is whole",
            "name the job crate intake playlist printed when it was run by hand",
            job_id=job_id,
            nothing=nothing,
            source_id=queued_by,
        )
    if run:
        try:
            whole = owned_count(store, job) > 0
        except CratekitError as exc:
            # UNREAD IS NOT "NOT WHOLE": said as unread, never as a landing owed.
            raise _blocked_job(
                f"the reports of job {job_id} could not be read ({exc.cause.message}), so "
                f"whether every track it asked for was already owned is unknown",
                "the job's reports under its artifacts folder are damaged or missing; "
                "queue the playlist again by hand with crate intake playlist, and name "
                "that job",
                job_id=job_id,
                nothing=nothing,
            ) from exc
    if run and not whole:
        # A PASS'S JOB IS ITS PASS'S TO MARK, by the landing that proves it,
        # unless every track was already owned and nothing could land (U1116).
        pass_name = missing_cli.synced_name(run)
        if nothing == NO_TWIN:
            raise _blocked_job(
                f"job {job_id} was queued by the sync pass {pass_name} and did not find "
                f"every track already owned, so its twin comes with that pass's landing",
                "land the pass, whose landing writes the twin beside its INBOX playlist",
                job_id=job_id,
                nothing=nothing,
                pass_name=pass_name,
            )
        raise _blocked_job(
            f"job {job_id} was queued by the sync pass {pass_name}, so it is marked "
            f"with that pass once it landed",
            "mark every landed pass with: crate organize --only marks",
            f"or this pass alone with crate sync mark --xml, its {pass_name}"
            f"{land_cli.INTAKE_SUFFIX}, or --pass {pass_name} on a database native tree",
            job_id=job_id,
            nothing=nothing,
            pass_name=pass_name,
        )
    return job


def plan_job(cfg: config.Config, job_id: str, *, listing=None) -> PassPlan:
    """Plan the mark of the one playlist an intake job took outside any pass (U1113),
    or a pass's job whose every track was already owned (U1116).

    The mark a pass earns, for one job: the account listed, the playlist's
    unfound tracks resolved against the library now, settled as a pass's are
    (a refusal for good by the download of the job's own list,
    ``intake-<job>``, or of a list that named the playlist for the track, or
    a question still open, settles without the track), and every track still
    owed refused by name. NOTHING LANDS, so the proof is the job read whole.
    """
    spec = next(one for one in sources.SPECS if one.source_id == playlists.SOURCE_ID)
    with jobs.open_store() as store:
        job = _lone_job(store, cfg, job_id, str(spec.handler_key))
    identity = playlists.recorded_as(job)
    name = f"{JOB_PREFIX}{job.job_id}"
    proof = marks.JobSettled(job_id=job.job_id, playlist_id=identity)
    logged = tuple(leftovers.LeftoversLog(cfg).read().values())
    catalogue_found, sweep = listed(cfg) if listing is None else listing()
    with jobs.open_store() as store:
        decided = _decided(store, sweep, [job])
        refusals = _refusals(store, cfg, name, frozenset({identity}))
    if any(entry.planned and entry.wanted for entry in decided):
        _music_or_refuse(cfg, job.job_id, nothing="nothing was marked")
    gone = _settle(decided, frozenset(), cfg, name=name, refusals=refusals, logged=logged)
    # THE LANDING STEPS ONLY FOR TRACKS STILL MISSING: an unfinished or
    # unread job is finished first, since ``intake missing --job`` refuses it.
    lacking = all(entry.reason == ROWS_OUTSTANDING for entry in decided if entry.reason in UNFINISHED)
    _refuse_unfinished(
        (identity,), decided, name, what=f"intake job {job.job_id}",
        steps=(*lands(job.job_id), f"then run crate sync mark --job {job.job_id} again")
        if lacking else (),
    )
    payload = _payload(decided, proof=proof, seen=None)
    _say_put_back(cfg, name, payload)
    return PassPlan(
        xml=None,
        name=name,
        payload=payload,
        decided=decided,
        sweep=sweep,
        catalogue_found=catalogue_found,
        gone=gone,
        job=proof,
    )


def blocked_twin(message: str, *steps: str, **detail: Any) -> CratekitError:
    """The refusal ``sync twins --job`` ends on, saying no twin was planned (U1116)."""
    return _blocked_job(message, *steps, nothing=NO_TWIN, **detail)


def lands(job_id: str) -> tuple[str, ...]:
    """The commands that land what one intake job by hand did not find (U1168)."""
    return (
        f"list what it lacks with crate intake missing --job {job_id}, download that list "
        f"with crate acquire download LIST, and land the download with crate intake land FOLDER",
    )


def music_or_refuse(cfg: config.Config, unread: str, *, nothing: str, **detail: Any) -> None:
    """Refuse when the music folder is not there (U1168): AN ABSENT LIBRARY IS NOT
    AN EMPTY ONE, so no track reads as missing for want of the volume. ``unread``
    is what could not be read without it."""
    music = Path(cfg.library.root) / cfg.library.music_dir
    if not music.is_dir():
        raise refuse(
            "library-volume-unmounted",
            f"this library's music folder {str(music)!r} is not there, so {unread} "
            f"cannot be read; {nothing}",
            remedy=Remedy.MOUNT_LIBRARY_VOLUME,
            origin=_ORIGIN,
            detail={"music": str(music), **detail},
        )


def _music_or_refuse(cfg: config.Config, job_id: str, *, nothing: str) -> None:
    """:func:`music_or_refuse` for the tracks one intake job did not find (U1168)."""
    music_or_refuse(
        cfg, f"whether the tracks job {job_id} did not find have landed since",
        nothing=nothing, job_id=job_id,
    )


def _read_now(store, cfg: config.Config, job: jobs.Job) -> _Playlist:
    """A hand job's tracks it did not find, read against the library as it stands (U1168).

    ``sync mark --job``'s reading (:func:`_settle`): landed or owned since,
    deleted on purpose, refused for good by the download of its own list, or
    a question still open settles a track; so does a question a person
    answered rejected, which the twin leaves off and names. The rest are
    ``outstanding``. A report that cannot be read refuses, as it does for the job.
    """
    entry = _Playlist(identity=playlists.recorded_as(job), name=_named(job), job=job)
    reports = missing_cli.job_reports(store, job)
    entry.wanted = tuple(
        intake_cli.thawed(report["track"]) for report in reports if report["state"] in _NOT_FOUND
    )
    name = f"{JOB_PREFIX}{job.job_id}"
    if entry.wanted:
        _music_or_refuse(cfg, job.job_id, nothing=NO_TWIN)
    refusals = _refusals(store, cfg, name, frozenset({entry.identity}))
    _settle([entry], frozenset(), cfg, name=name, refusals=refusals, rejected_settles=True)
    return entry


def twin_job(store, cfg: config.Config, job_id: str) -> Whole:
    """The playlist job ``sync twins --job`` names, every track settled, or the refusal.

    The job ``sync mark --job`` would take, by hand or of a pass. A pass's
    job only when every track it asked for was already owned (U1116), since
    any other gets its twin with its pass's landing. A job by hand is read
    against the library as it stands (U1168, :func:`_read_now`), so the
    tracks it lacked, landed since, are owned: a track still missing refuses,
    named with the commands that land it. ``owned`` is every track the job
    reads as held, by its own report or by that reading, which its twin must
    hold a row for (U1206, ``twins_cli.refuse_unplaced``).
    """
    spec = next(one for one in sources.SPECS if one.source_id == playlists.SOURCE_ID)
    job = _lone_job(store, cfg, job_id, str(spec.handler_key), nothing=NO_TWIN)
    run = str((job.payload or {}).get(missing_cli.RUN_ID) or "")
    if job.state is not jobs.JobState.SUCCEEDED:
        raise _blocked_job(
            f"job {job.job_id} is {job.state}, not succeeded, so its tracks were never all "
            f"resolved",
            f"finish the job, then run crate sync twins --job {job.job_id} again",
            job_id=job.job_id,
            nothing=NO_TWIN,
        )
    count = owned_count(store, job)
    read = missing_cli.job_reports(store, job)
    reports = {str(one["item_id"]): one for one in read if one.get("item_id")}
    owned = {ref for ref, one in reports.items() if str(one.get("state") or "") == _OWNED_STATE}
    if not count and not run:
        entry = _read_now(store, cfg, job)
        if entry.outstanding:
            raise _blocked_job(
                f"job {job.job_id} took {entry.name or entry.identity}, and "
                f"{len(entry.outstanding)} track(s) it did not find are still not in the "
                f"library: "
                + "; ".join(f"{row['track']} ({row['why']})" for row in entry.outstanding),
                *lands(job.job_id),
                f"then run crate sync twins --job {job.job_id} again",
                job_id=job.job_id,
                nothing=NO_TWIN,
                missing=[row["id"] for row in entry.outstanding],
            )
        owned |= entry.held
        count = len(read)
    if not count:
        raise _blocked_job(
            f"job {job.job_id} did not find every track it asked for already owned, so "
            f"its playlist gets its twin when what it lacks lands",
            f"list what it lacks with crate intake missing --job {job.job_id}, and land it",
            job_id=job.job_id,
            nothing=NO_TWIN,
        )
    return Whole(
        identity=playlists.recorded_as(job),
        job=job,
        pass_name=missing_cli.synced_name(run) if run else f"{JOB_PREFIX}{job.job_id}",
        name=_named(job),
        tracks=count,
        owned={ref: reports[ref].get("track") or {} for ref in sorted(owned) if ref in reports},
    )


def _refuse_strangers(named: tuple[str, ...], found: list[jobs.Job], name: str) -> None:
    """Refuse a named playlist that is not one of the pass's, by its jobs alone."""
    if not named:
        return
    held = {playlists.playlist_of(job) for job in found}
    strangers = [identity for identity in named if identity not in held]
    if strangers:
        raise _blocked(
            f"pass {name} holds no playlist {', '.join(strangers)}, so it cannot "
            f"mark it; nothing was marked",
            "name only playlists of this pass, by their account identifiers, which "
            "crate organize --report --only marks lists under each pass, or leave "
            "--playlist out to mark the whole pass",
            not_of_pass=strangers,
            pass_name=name,
        )


def _refuse_unfinished(
    named: tuple[str, ...], decided: list[_Playlist], name: str, *, what: str = "",
    steps: tuple[str, ...] = (),
) -> None:
    """Refuse a named playlist the pass did not complete, naming it and why."""
    if not named:
        return
    unfinished = [entry for entry in decided if entry.reason in UNFINISHED]
    if unfinished:
        raise _blocked(
            f"{what or f'pass {name}'} did not complete "
            + "; ".join(f"{entry.name or entry.identity} ({entry.why})" for entry in unfinished)
            + ", so it is not marked; nothing was marked",
            *(steps or ("finish the playlist first, the remedy its reason names, then mark it again",)),
            not_complete=[entry.identity for entry in unfinished],
            reasons={entry.identity: entry.reason for entry in unfinished},
            pass_name=name,
        )


def listed(cfg: config.Config) -> tuple[Any, Any]:
    """The catalogue and the account's playlists as a mark reads them, listed once."""
    from cratekit.label import catalogue

    spec = next(one for one in sources.SPECS if one.source_id == playlists.SOURCE_ID)
    catalogue_found = catalogue.resolve(cfg)
    with jobs.open_store() as store:
        sweep = playlists.marking_sweep(
            store, cfg, catalogue_found, handler_key=str(spec.handler_key)
        )
    return catalogue_found, sweep


def shown(planned: PassPlan) -> dict[str, Any]:
    """The gate screen's facts for one planned pass."""
    return _shown(planned.payload, proof=planned.proof, named=planned.named)


def apply_pass(cfg: config.Config, planned: PassPlan) -> tuple[dict[str, Any], list[dict[str, str]], list[str]]:
    """Record what the plan marks as taken, after the gate said apply (U242).

    Returns the payload as applied, its warnings and the identifiers taken;
    raises naming what was taken. NOTHING IS WRITTEN TO THE ACCOUNT.
    """
    if planned.native is not None:
        # THE MEDIUM AGAIN, before the first mark, in case the tree reverted.
        if _native_proof(cfg, planned.name) != planned.native:
            raise _blocked(
                f"the intake tree or the landings of {planned.name!r} changed since the "
                f"plan was shown, so the answer does not cover them and nothing was marked",
                "run crate sync mark again and answer the new plan",
                pass_name=planned.name,
            )
    if planned.job is not None:
        # THE JOB AGAIN, before the first mark, in case it was retried since.
        with jobs.open_store() as store:
            job = jobs.get(store, planned.job.job_id)
        if job.state is not jobs.JobState.SUCCEEDED:
            raise _blocked(
                f"intake job {job.job_id} is {job.state} since the plan was shown, so the "
                f"answer does not cover it and nothing was marked",
                f"run crate sync mark --job {job.job_id} again once it has succeeded",
                job_id=job.job_id,
            )
    record = mark_record.MarkRecord(cfg)
    # THE RECORD IS LOCKABLE BEFORE THE FIRST MARK, so one that cannot be
    # written refuses while nothing is taken yet.
    record.ready()
    # SO IS THE LEFTOVERS LOG (U1088), read again here since the plan.
    log = leftovers.LeftoversLog(cfg)
    log.read()
    left = {entry.identity: tuple(entry.left) for entry in planned.decided if entry.planned}
    landed: list[str] = []
    sweep = planned.sweep

    def take(identity: str, name: str) -> None:
        # THE PLAYLIST'S LEFTOVERS FIRST, so a playlist is never taken over
        # tracks the log does not name; a failure after leaves an entry a
        # rerun's mark of the playlist writes again.
        log.settle({identity: left.get(identity, ())})
        record.take(
            [
                mark_record.Taken(
                    playlist_id=identity,
                    name=name,
                    by=planned.name,
                    how=mark_record.BY_PASS,
                    at=timestamp(),
                )
            ]
        )

    try:
        if planned.gone:
            log.settle({}, found=planned.gone)
        playlists.mark_swept(
            sweep,
            planned.catalogue_found,
            take,
            local_output=planned.proof,
            applied=landed,
            only=frozenset(planned.planned),
        )
    except Exception as exc:
        raise _failed_part_way(exc, landed, sweep.names(), planned.planned) from exc

    items: list[dict[str, Any]] = []
    warnings: list[dict[str, str]] = []
    for item in planned.payload["items"]:
        if item["action"] != MARK:
            items.append(item)
        elif item["id"] in landed:
            items.append({**item, "action": MARKED})
        else:
            items.append(
                {
                    **item,
                    "action": SKIP,
                    "reason": CHANGED_SINCE,
                    "why": (
                        "the account lists it under another name, or not at all, "
                        "since the plan was shown, so it was not recorded as taken"
                    ),
                }
            )
            warnings.append(
                {
                    "code": "sync-mark-changed-since-plan",
                    "message": f"{item['name']} changed on the account since the plan "
                    f"was shown and was not recorded as taken",
                }
            )
    totals = {
        "count": len(items),
        MARKED: len(landed),
        SKIP: sum(1 for item in items if item["action"] == SKIP),
    }
    return {**planned.payload, "items": items, "totals": totals}, warnings, landed


def sync_mark(ctx) -> Envelope:
    cfg = sync_cli._load()
    xml = Path(ctx.args.xml) if ctx.args.xml is not None else None
    named = list(getattr(ctx.args, "playlist", None) or ())
    job_id = getattr(ctx.args, "job", None)
    if job_id is not None:
        if named:
            # A JOB TOOK ONE PLAYLIST, so narrowing it means nothing and is refused.
            raise _blocked(
                "--playlist narrows a pass, and a job took one playlist; nothing was marked",
                "drop --playlist",
                job_id=str(job_id),
            )
        planned = plan_job(cfg, str(job_id))
    else:
        planned = plan_pass(cfg, xml, pass_name=ctx.args.pass_name, playlists_named=named)
    gate = ctx.entry.gates[0].name
    no_pass = [] if planned.of_a_pass else [
        {"code": "sync-mark-no-pass", "message": f"{planned.said}: {NO_PASS_SAID}"}
    ]
    if not planned.planned and gate not in ctx.gate.supplied and ctx.run.withdraw(gate):
        # R-2669. SHOWN BEFORE, NOTHING TO MARK NOW: an answer would mark
        # nothing, so the offer goes and the gate is not asked again. An
        # answer given inline is still refused at the gate (R34), never
        # dropped in silence.
        return ctx.envelope(
            data=planned.payload,
            outcome=Outcome.NO_OP,
            warnings=[
                *no_pass,
                {
                    "code": WITHDRAWN,
                    "message": (
                        f"{planned.said} plans no playlist to mark now, so run "
                        f"{ctx.run.run_id} waits no more at {gate}, its offer withdrawn; "
                        f"nothing was marked"
                    ),
                },
            ],
        )
    option = ctx.gate.require(
        ctx.entry.gates[0], digest=planned.payload["digest"], context=shown(planned)
    )
    if no_pass:
        return ctx.envelope(data=planned.payload, outcome=Outcome.NO_OP, warnings=no_pass)
    if option != "apply" or not planned.planned:
        return ctx.envelope(data=planned.payload, outcome=Outcome.NO_OP)

    data, warnings, landed = apply_pass(cfg, planned)
    return ctx.envelope(
        data=data,
        outcome=Outcome.OK if landed else Outcome.NO_OP,
        warnings=warnings,
    )


__all__ = [
    "JOB_PREFIX", "NO_TWIN", "HeldBack", "blocked_twin", "Owed", "OwnedWhole", "PassPlan", "Whole", "apply_pass",
    "build_mark", "held_back", "listed", "native_passes", "owned_count", "owned_whole",
    "music_or_refuse", "plan_job", "plan_pass", "shown", "sync_mark", "twin_job", "WITHDRAWN"
]
