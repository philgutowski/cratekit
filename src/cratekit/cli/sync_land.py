"""``crate sync land``: one sync pass taken to its landing gate in one verb (U152).

A chain of the verbs a person would type, each run through the real
dispatcher under its own run with its own gates and refusals, so nothing is
decided twice; that is why it is a CLI module. Preflight, the pass, its intake
jobs, the missing list and the download are this verb's; the tail, the
rehearsal of the landing on a disposable copy (U964) and the landing are
:mod:`cratekit.cli.tail`'s, shared with ``label sync --go`` (U190).
Every job is driven to settled, and a tail step that fails ends the pass.

Rules that shape it. The pass runs no vocal model and asks nothing about one
(U974): a track's vocal level comes from rekordbox after the visit, through
``analyze adopt``. A pass lands only its
own staged files: anything else in the staging folder, read through
:func:`cratekit.intake.beside.beside` before the download, before the tail and
after it, refuses naming how it lands (U212, R-1499). One pass stages at a
time under :mod:`cratekit.core.staging_lock` (U293). A permanent download
refusal is recorded and skipped; one that waiting mends ends the pass. A
rehearsal that fails ends the pass. It stops at ``intake land``'s gate, whose
screen carries the rehearsal's verdict, PENDING with the commands that answer it,
and never mints an acknowledgment, starts a backup, opens rekordbox or writes
a beat grid. rekordbox may be open for the download and the tail over staging
alone (U1149): the sync, the intake and the missing list sit behind the
preflight, and the pass checks again before its rehearsal, or its landing where
none is rehearsed, stopping there while rekordbox, its agent or a backup runs,
continued with ``--pass-run``; before the download it says whether this pass is
long enough for rekordbox to be opened through it. Its summary counts the tracks it leaves behind, refused for good
or still a question, beside the leftovers log the mark names them in (U1088).
Downloads ``crate organize`` queued under no run are joined to a
new pass (U227). A pass whose ``sync all`` queued nothing new still lists,
downloads and lands, under that run, what taken playlists of earlier passes
and the leftovers log still owe (U1113), so a quiet night takes them. Either the land run or the ``sync all`` run continues a pass
(U183). The outbound hearts write is not this verb's: ``sync all`` runs with
no export. A playlist a pass took whose every track was already owned lands
nothing, so the pass names it, of any pass, until its twin is paired, with
``sync mark --job`` and ``sync twins --job``, which make its mark and its twin
on their own gates (U1116). With ``--pairs``, after the pair step, both are
dispatched and left waiting at those gates for the menu bar app or a session
to answer (R-2667, :mod:`cratekit.cli.sync_owned_step`). With ``--pairs``, and
``outbound.twin_homes`` or ``outbound.twin_name_homes`` mapping something, such a
pass's end also leaves ``sync twins --moves`` waiting at its gate when a twin's
account playlist names another home (U1204, U1219). With ``--pairs``, a
pass that ends with no landing waiting at its gate, after its landing has
landed or with nothing to land, also leaves ``inbox rotate`` waiting at its
own gate, rehearsed, so INBOX keeps moving batches into Archive at 30 days and
reads newest first (U1119), then ``organize --only sets`` waiting at the
account gate, so a set playlist whose tracks the library holds leaves the
account's root (U1202), and last ``organize --only mirror`` waiting at the same gate, so the account's INBOX and genre tree follow rekordbox's
with no step to remember (U1159); one whose landing waits or failed
dispatches none of them.

``--only PLAYLIST`` (U1167) hands each named account playlist to ``sync all``,
the pass's one source filter before queuing, and changes nothing after it: the
named playlists are queued as a full pass queues them, so their landing's INBOX
playlists, twins and marks are a full pass's, and every other new playlist is
left unqueued and named under ``data.summary.only``. Such a pass takes no
download ``crate organize`` or ``sync pair`` queued, which waits for a full
pass, and is continued by ``--pass-run`` from its own jobs.
"""

from __future__ import annotations

import argparse
import dataclasses
import functools
import shlex
from collections.abc import Collection, Mapping, Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Any, Callable

from cratekit.cli import faults, gates, registry, sync_owned_step, sync_pair_step, tail
from cratekit.cli import jobs as cli_jobs
from cratekit.cli.output import Envelope, PendingHumanAction
from cratekit.cli.tail import (
    ACK_STOP,
    ANALYZE,
    ANALYZE_PLAYLIST,
    GATE_STOP,
    GUESS,
    LAND,
    LAND_GATE,
    LAND_OPTION,
    LAND_VERB,
    NAME,
    NAME_GATE,
    NAME_OPTION,
    NAME_VERB,
    REHEARSE,
    REKORDBOX_STEPS,
    RESTAMP,
    SESSION_ACTOR,
    TAG,
    TAIL,
)
from cratekit.core import config, jobs, pass_timings, provider_gate, rb_writer, staging_lock
from cratekit.core.cause import Cause, CratekitError, Outcome, rebuilt, refuse
from cratekit.core.exit_codes import ExitCode, Remedy

if TYPE_CHECKING:  # pragma: no cover - import cycle avoidance for typing only
    from cratekit.cli import Context
    from cratekit.intake import beside as staged_reading

_ORIGIN = ("cli.sync_land",)

#: The steps in order, each a check key ``sync.land.<step>``: the pass's own,
#: then :data:`cratekit.cli.tail.STEPS` with the rehearsal before the landing (U964).
PREFLIGHT = "preflight"
SYNC = "sync"
INTAKE = "intake"
MISSING = "missing"
DOWNLOAD = "download"
STEPS: tuple[str, ...] = (
    PREFLIGHT, SYNC, INTAKE, MISSING, DOWNLOAD, TAG, GUESS, ANALYZE, RESTAMP, NAME, REHEARSE,
    LAND,
)
#: U1089. With ``--pairs``, the paired playlists planned last, their gates left waiting.
PAIR = sync_pair_step.PAIR
PAIRED_STEPS: tuple[str, ...] = (*STEPS, PAIR)

#: U1127. The flag that prints the pass's timing record and runs nothing.
TIMINGS_FLAG = "--timings"

#: The warning a tail record the pass could not keep is named under (R-1499).
UNRECORDED_WARNING = "sync-land-tail-unrecorded"

#: The verbs the pass runs that are not the tail's.
SYNC_VERB = "sync.all"
DOWNLOAD_VERB = tail.DOWNLOAD_VERB
BACKUP_VERB = "backup.run"

#: Why the favourites write half queues nothing here: no export is handed to it.
OUTBOUND_UNASKED = "outbound-export-required"

#: This verb's own name, which a land run's record carries.
LAND_VERB_NAME = "sync.land"

#: The role a land run's record names its pass under (U183),
#: :attr:`cratekit.cli.gates.RunState.related_runs`.
PASS_ROLE = "pass_run"
#: The role it names the run that took the pass under, ``sync night``'s (U1226).
NIGHT_ROLE = "night_run"
#: U1113. The role a land run records a quiet pass under, one that queued
#: nothing new and lists what earlier playlists owe, and the summary key.
OWED_ROLE = "owed_pass_run"
OWED_KEY = "owed_pass"

#: U1116. The pass's row naming each playlist taken owned whole and its
#: summary key, said only when there is one. An info row, never a warning:
#: nothing is wrong, the sitting's step finishes it, and a menu bar that
#: reads a quiet night as nothing new keeps doing so.
OWNED = "owned"
OWNED_KEY = "owned_whole"
#: U1139. The pass's row and summary key naming each playlist owned whole
#: that three passes in a row listed and left, offered no command again.
OWNED_LEFT = "owned_left"
LEFT_KEY = "owned_left"
#: U1139. The row and key naming each one whose twin the pass's own landing
#: plans, left out of ``owned_whole`` while that landing waits at its gate.
OWNED_LANDING = "owned_landing"
LANDING_KEY = "owned_landing"

#: U1149. A pass whose download takes more than this many tracks says rekordbox
#: may be opened for the download and the tail over staging, where the wait is
#: (decided by the standing rule on the card's question, 2026-12-18); a shorter
#: one asks it kept closed. Either way the pass checks again before it reads the
#: library, and stops while rekordbox, its agent or a backup runs.
OPEN_TRACKS = 30
#: U1149. The row and summary key that say which kind of pass this is, before
#: the download starts, and the row the second check answers under.
REKORDBOX = "rekordbox"
REKORDBOX_KEY = "rekordbox"
CLOSED_AGAIN = "closed_again"

#: How many of the library's recent passes a refused ``--pass-run`` names.
RECENT_PASSES = 5

#: U1167. The flag naming the only account playlists a pass takes, handed to
#: ``sync all`` as it came, and the summary key that names them and the rest.
ONLY_FLAG = "--only"
ONLY_KEY = "only"

#: The seam every step goes through, shared with the tail's other verb.
Child = tail.Child


def build(parser: argparse.ArgumentParser, entry: registry.Entry) -> None:
    del entry
    parser.add_argument(
        "--pass-run",
        default=None,
        dest="pass_run",
        metavar="RUN_ID",
        help=(
            "continue an earlier pass rather than starting a new one, named by the "
            "run crate sync land printed for it or the run crate sync all queued "
            "it under; a job that already ended is read, not driven again, and "
            "the tail runs again over the staging folder"
        ),
    )
    parser.add_argument(
        sync_pair_step.FLAG,
        action="store_true",
        dest="pairs",
        help=(
            "once the pass reaches its end (nothing to land, or the landing gate), plan "
            "crate sync pair for every marked pair under its own run and stop at its "
            "gates, answering neither; data.summary.pairs says how many pairs wait"
        ),
    )
    parser.add_argument(
        ONLY_FLAG,
        action="append",
        default=None,
        dest="only",
        metavar="PLAYLIST",
        help=(
            "take only this new account playlist, by its URL, its id or its exact name, "
            "repeated for several: it lands with its INBOX playlist, unless it lives in a "
            "working folder, its twin and mark as a "
            "full pass lands it, every other new playlist is left for the next pass and "
            "named, and one the account does not list or the pass would not take "
            "refuses by name before anything is queued"
        ),
    )
    parser.add_argument(
        TIMINGS_FLAG,
        action="store_true",
        dest="timings",
        help=(
            "print the latest pass's timing record, each step's start, end and seconds "
            "and each verb run after it, and run nothing"
        ),
    )
    parser.set_defaults(_handler=sync_land)


def _load() -> config.Config:
    return tail.load_config(_ORIGIN)


# ---------------------------------------------------------------------------
# What the pass did, as it did it
# ---------------------------------------------------------------------------


class _Choose(Exception):
    """Several earlier passes hold open intake jobs, and which to take is a person's."""

    def __init__(self, runs: Sequence[str]) -> None:
        super().__init__(", ".join(runs))
        self.runs = list(runs)


#: The chain's signals and record, named as this module always named them.
_Stop = tail.Stop
_Attend = tail.Attend
_Done = tail.Done
_Pass = tail.Chain


def _report(
    progress: Callable[[str], None] | None, *, pairs: bool = False, run_id: str | None = None
) -> tail.Chain:
    """The pass's record: the shared chain's, keyed ``sync.land`` and counting every
    step; ``run_id`` is the run its timings are kept under (U1127)."""
    return tail.Chain(
        kept_under=run_id,
        progress=progress,
        namespace="sync.land",
        title="sync land",
        steps=PAIRED_STEPS if pairs else STEPS,
        origin=_ORIGIN,
        again="continue the pass",
        summary={
            "pass_run": None,
            "steps": [],
            "commands": [],
            "stopped_at": None,
            "download_refused": [],
            "replaced": [],
            "leftovers": 0,
            LEFTOVERS_LOG: None,
            tail.TIMINGS_KEY: [],
        },
    )


#: The warning a pass that leaves tracks behind is named under (U1088), and
#: the summary key of the leftovers log it names.
LEFTOVERS_WARNING = "sync-land-leftovers"
LEFTOVERS_LOG = "leftovers_log"
#: The warning naming the tracks the download refused for good.
DOWNLOAD_REFUSED_WARNING = "sync-land-download-refused"


def _left_behind_count(report: _Pass, more: int) -> None:
    """Add ``more`` tracks the pass leaves behind, refused for good or asked
    about, and say the total in one warning, none while it is zero (U1088).

    The warning names the leftovers log, so a chain that keeps none, a set's
    under ``intake land-set`` (U1135), counts them and says nothing of a log.
    """
    report.summary["leftovers"] = int(report.summary.get("leftovers") or 0) + more
    if LEFTOVERS_LOG not in report.summary:
        return
    report.warnings[:] = [w for w in report.warnings if w.get("code") != LEFTOVERS_WARNING]
    count = report.summary["leftovers"]
    if count:
        report.warnings.append(
            {
                "code": LEFTOVERS_WARNING,
                "message": (
                    f"{count} track(s) of this pass were left behind, refused for good by "
                    f"the download or waiting on a review question; they do not hold their "
                    f"playlists, and once the pass is marked crate sync leftovers names "
                    f"each and why ({report.summary.get(LEFTOVERS_LOG)})"
                ),
            }
        )


# ---------------------------------------------------------------------------
# Step 0: nothing is written while rekordbox or a backup is running
# ---------------------------------------------------------------------------


def preflight(report: _Pass, cfg: config.Config) -> None:
    """Refuse before any step while rekordbox, or a backup's driver, is up.

    rekordbox through the guarded writer's predicate, a backup by its driver
    lock, the queue's one liveness test. Shared with ``crate sync bandcamp``
    (U179); the verb is named from the chain's title.
    """
    verb = f"crate {report.title}"
    report.say(PREFLIGHT, "rekordbox and backups")
    _closed(cfg, verb)
    report.check(PREFLIGHT, "ok", "rekordbox is closed and no backup is running")


def _closed(cfg: config.Config, verb: str) -> None:
    """Refuse while rekordbox or its agent, or a backup's driver, is up; ``verb``
    names what is refused. The preflight's, and the second check's (U1149)."""
    rb_writer.assert_rekordbox_closed(verb)
    key = registry.entry(BACKUP_VERB).handler_key
    open_states = [state for state in jobs.JobState if state not in jobs.TERMINAL_STATES]
    with jobs.open_store() as store:
        backups = [
            job
            for job in jobs.list_jobs(store, states=open_states)
            if job.handler_key == key and job.library_id == cfg.library.volume_id
        ]
    for job in backups:
        try:
            jobs.assert_free(job.job_id)
        except jobs.DriverHeld as exc:
            raise refuse(
                "job-driver-held",
                f"backup job {job.job_id} is running, so {verb} writes "
                f"nothing until it has finished",
                remedy=Remedy.WAIT_FOR_HOLDER,
                retryable=True,
                origin=_ORIGIN,
                detail={"job_id": job.job_id},
                inner=exc.cause,
            ) from exc


#: U1149. What each step the second check guards reads the library for.
_NOUNS = {REHEARSE: "rehearsal", LAND: "landing", PAIR: "pair plan"}


def _closed_again(report: _Pass, cfg: config.Config, step: str) -> None:
    """U1149. The check again, after the tail over staging and before ``step``,
    the first step since the missing list that reads the library.

    rekordbox may have been opened for the download and the tail; never for
    this. rekordbox, its agent or a backup up stops the pass at ``step``,
    continued, every step before it kept, by ``--pass-run`` once they are gone.
    """
    noun = _NOUNS.get(step, step)
    try:
        _closed(cfg, f"crate {report.title}'s {noun}, which reads the library again,")
    except CratekitError as exc:
        raise _Stop(step, exc) from None
    # One row, the latest check's, when the pair step checks after the rehearsal.
    key = f"{report.namespace}.{CLOSED_AGAIN}"
    report.checks[:] = [row for row in report.checks if row.get("key") != key]
    report.note(
        CLOSED_AGAIN,
        "ok",
        f"rekordbox and rekordboxAgent are closed and no backup is running, "
        f"so the {noun} reads the library",
    )


def _fetched(listed: Path, cfg: config.Config) -> bool:
    """U1149. Whether the download over ``listed`` already ended, so a continued
    pass reads it and fetches nothing: succeeded, or failed for good. One
    cancelled, or failed and retryable, is downloaded again (:func:`download`)."""
    with jobs.open_store() as store:
        job = _download_job(store, listed, cfg)
    if job is None or job.state not in jobs.TERMINAL_STATES:
        return False
    return not (
        job.state is jobs.JobState.FAILED and job.cause is not None and job.cause.retryable
    )


def _say_rekordbox(report: _Pass, listed: Listed, cfg: config.Config) -> None:
    """U1149. Before the download starts, say which kind of pass this is.

    Over :data:`OPEN_TRACKS` tracks rekordbox may be opened for the download
    and the tail; at or under it, kept closed, since the wait is short. A pass
    with nothing to download says nothing, and so does a continued pass whose
    download over this list already ended, since it fetches nothing and its
    wait is gone. Both name the stop before the rehearsal, the one the pass
    makes while rekordbox or its agent runs.
    """
    if listed.path is None or listed.tracks <= 0 or _fetched(listed.path, cfg):
        return
    may_open = listed.tracks > OPEN_TRACKS
    report.summary[REKORDBOX_KEY] = {"tracks": listed.tracks, "may_open": may_open}
    resume = str(report.summary.get("pass_run") or "")
    again = (
        _continue_command(resume, pairs=PAIR in report.steps)
        if resume
        else "crate sync land --pass-run"
    )
    if may_open:
        said = (
            f"{listed.tracks} track(s) to download, over {OPEN_TRACKS}: rekordbox may be "
            f"opened now and kept open while the pass downloads, tags and analyses them "
            f"in staging; before its rehearsal it reads the library again and stops "
            f"while rekordbox or rekordboxAgent runs, continued with {again} once both "
            f"are gone"
        )
    else:
        said = (
            f"{listed.tracks} track(s) to download, {OPEN_TRACKS} or fewer: keep rekordbox "
            f"closed, since the wait is short and the pass reads the library again before "
            f"its rehearsal, stopping there while rekordbox or rekordboxAgent runs"
        )
    report.note(REKORDBOX, "info", said)
    report.say(DOWNLOAD, said)


def _new_pass(only: Sequence[str] = ()) -> str:
    """The command that starts a new pass, keeping every ``--only`` it was given
    (U1167), so a way on never names a full pass that takes what it left."""
    return shlex.join(["crate", "sync", "land", *(arg for one in only for arg in (ONLY_FLAG, one))])


def _continue_command(pass_run: str, *, pairs: bool = False) -> str:
    """The one command that continues ``pass_run``, as every way on prints it;
    ``pairs`` keeps ``--pairs`` for a pass run with it (U1149), so continuing
    it still plans the pairs a stop at the pair step left unplanned."""
    return f"crate sync land --pass-run {pass_run}" + (f" {sync_pair_step.FLAG}" if pairs else "")


# ---------------------------------------------------------------------------
# Which pass --pass-run names (U183)
# ---------------------------------------------------------------------------


def _land_record(run_id: str) -> gates.RunState | None:
    """``run_id``'s record when it is a ``sync land`` run's, else None.

    Only a bare identifier is looked up, so no file outside the run records is
    read; an unreadable record is no land run.
    """
    if not run_id or run_id != Path(run_id).name or run_id.startswith("."):
        return None
    if not gates.run_path(run_id).is_file():
        return None
    try:
        state = gates.load(run_id)
    except (CratekitError, AttributeError, KeyError, TypeError, ValueError, OSError):
        return None
    return state if state.verb == LAND_VERB_NAME else None


def _resolve(report: _Pass, cfg: config.Config, given: str, only: Sequence[str] = ()) -> str:
    """The pass ``--pass-run`` names: a pass run as given, a land run as the pass it recorded.

    A pass run is one an intake job of this library carries, the same test
    ``intake missing --run`` applies; anything else refuses before any step.
    """
    with jobs.open_store() as store:
        if _known_pass(store, given, cfg):
            return given
    land = _land_record(given)
    recorded = land.related_runs.get(PASS_ROLE) if land is not None else None
    if recorded:
        with jobs.open_store() as store:
            if _known_pass(store, recorded, cfg):
                report.check(
                    PREFLIGHT,
                    "info",
                    f"run {given} is a crate sync land run; continuing the pass it "
                    f"recorded, run {recorded}",
                )
                return recorded
    raise _unknown_pass(cfg, given, land, recorded, only)


def _recent_passes(cfg: config.Config) -> list[str]:
    """The passes this library's intake jobs carry, newest first, each once."""
    from cratekit.intake import cli as intake_cli  # noqa: PLC0415 - one module's keys

    found: list[str] = []
    with jobs.open_store() as store:
        for job in jobs.list_jobs(store):
            run_id = _run_of(job)
            if (
                run_id
                and run_id not in found
                and job.handler_key in intake_cli.INTAKE_KEYS
                and job.library_id == cfg.library.volume_id
            ):
                found.append(run_id)
    return found[:RECENT_PASSES]


def _land_runs_of(passes: Sequence[str], role: str = "") -> dict[str, str]:
    """The newest land run recorded for each of ``passes``, where one is, under
    ``role``, the pass's own role by default."""
    try:
        paths = sorted(gates.run_dir().glob("*.json"))
    except OSError:
        return {}
    found: dict[str, str] = {}
    for path in paths:
        land = _land_record(path.stem)
        recorded = land.related_runs.get(role or PASS_ROLE) if land is not None else None
        if land is not None and recorded in passes:
            found[str(recorded)] = land.run_id
    return found


def _unknown_pass(
    cfg: config.Config,
    given: str,
    land: gates.RunState | None,
    recorded: str | None,
    only: Sequence[str] = (),
) -> CratekitError:
    """The refusal for an id that names no pass of this library, with the ids that do."""
    if land is None:
        why = "it is neither a pass run an intake job of this library carries nor a crate sync land run"
    elif recorded:
        why = (
            f"it is a crate sync land run whose pass, run {recorded}, no intake job "
            f"of this library carries"
        )
    else:
        why = (
            "it is a crate sync land run that recorded no pass: it queued nothing, "
            "stopped before its pass was queued, or was run by a build before U183"
        )
    passes = _recent_passes(cfg)
    lands = _land_runs_of(passes)
    steps = [
        f"continue pass {run_id}"
        + (f" (crate sync land run {lands[run_id]})" if run_id in lands else "")
        + f": {_continue_command(run_id)}"
        for run_id in passes
    ]
    known = (
        "; the library's recent passes are " + ", ".join(passes)
        if passes
        else "; this library has no pass with an intake job to continue"
    )
    return refuse(
        "job-unknown",
        f"crate sync land cannot continue run {given!r}: {why}{known}",
        steps=(*steps, f"or start a new pass: {_new_pass(only)}"),
        origin=_ORIGIN,
        detail={"run_id": given, "recent_passes": passes, "land_runs": lands},
    )


def _remember(ctx: Context, report: _Pass, pass_run: str) -> None:
    """Record the pass on this run's record now, so a pass that stops later can be continued."""
    ctx.run.related_runs[PASS_ROLE] = pass_run
    holder = staging_lock.holder_here()
    if holder and holder != ctx.run.run_id:
        # The run that took this pass, so a night killed before its end finds it (U1226).
        ctx.run.related_runs[NIGHT_ROLE] = holder
    if report.summary.get(OWED_KEY) == pass_run:
        # U1113. A QUIET PASS HAS NO INTAKE JOB TO BE KNOWN BY, so its run is
        # recorded under a role of its own, which --pass-run accepts.
        ctx.run.related_runs[OWED_ROLE] = pass_run
    gates.save(ctx.run)
    report.say(
        SYNC,
        f"the pass is run {pass_run}; if it stops, continue it with: "
        f"{_continue_command(pass_run)}",
    )


# ---------------------------------------------------------------------------
# Steps 1 and 2: the pass and its intake jobs
# ---------------------------------------------------------------------------


def _held(envelope: dict[str, Any]) -> set[str]:
    """The check keys of every source whose write half refused for want of an export."""
    not_queued = tail.summary_of(envelope).get("not_queued") or {}
    return {f"sync.{source}" for source, reason in not_queued.items() if reason == OUTBOUND_UNASKED}


def _failing(envelope: dict[str, Any]) -> list[dict[str, Any]]:
    """The failing check rows ``envelope`` carries."""
    data = envelope.get("data") or {}
    checks = (data.get("checks") or ()) if isinstance(data, dict) else ()
    return [c for c in checks if isinstance(c, dict) and c.get("status") == "fail"]


def _queued_nothing(report: _Pass, stop: tail.Stop) -> dict[str, Any]:
    """``sync all``'s refusal read without the unasked write's, the pass's own choice (U1014).

    ``sync all`` raises its first refusal when it queued nothing, carrying its
    report, every refusal and its warnings. When that refusal is the
    favourites write half's, which this verb never hands an export, the step
    is decided from what remains: another source's refusal stops the pass,
    named as its own; another failing row stops it as it came; nothing else
    is the no op ``sync all`` would have given, its warnings kept. A refusal
    this cannot read is raised as it came.
    """
    cause = stop.error.cause
    detail = cause.detail or {}
    sources = detail.get("sources")
    refusals = detail.get("refusals")
    warnings = detail.get("warnings")
    if (
        cause.reason != OUTBOUND_UNASKED
        or not isinstance(sources, dict)
        or not isinstance(refusals, list)
        or not isinstance(warnings, list)
    ):
        raise stop
    envelope: dict[str, Any] = {"outcome": str(Outcome.NO_OP), "data": sources}
    held = _held(envelope)
    if not held or tail.summary_of(envelope).get("queued") != 0:
        raise stop
    others = [r for r in refusals if not isinstance(r, dict) or r.get("reason") != OUTBOUND_UNASKED]
    if others:
        try:
            other = Cause.from_json(others[0])
        except (KeyError, TypeError, ValueError, AttributeError):
            raise stop from None
        named = dataclasses.replace(
            other, detail={**dict(other.detail or {}), "sources": sources}
        ).at(report.namespace)
        if named.code in gates.GATE_CODES:
            raise tail.Attend(SYNC, ["sync", "all"], named)
        raise tail.Stop.of(SYNC, named)
    # A FAILING ROW WITH NO REFUSAL BEHIND IT, such as a hearts listing that came
    # back short, still stops the pass as it did before (U1014).
    if any(check.get("key") not in held for check in _failing(envelope)):
        raise stop
    for warning in warnings:
        if isinstance(warning, dict) and warning.get("code"):
            report.warnings.append(
                {"code": str(warning["code"]), "message": f"{SYNC}: {warning.get('message', '')}"}
            )
    return envelope


def _lift_failed_checks(report: _Pass, envelope: dict[str, Any]) -> None:
    """The pass's own failing checks, carried whole so a shortfall is read once.

    The favourites write half's refusal is left out and said once as a note,
    since it fails every pass by this verb's choice.
    """
    held = _held(envelope)
    for check in _failing(envelope):
        if check.get("key") in held:
            continue
        report.checks.append(dict(check))
    if held:
        report.check(
            SYNC,
            "info",
            "the outbound hearts write is not this verb's and was not run: "
            + ", ".join(sorted(held))
            + " queued nothing, since no export is handed to the pass",
        )


def _owned(report: _Pass, cfg: config.Config) -> None:
    """Name each playlist a pass took owned whole and not yet both marked and twinned (U1116).

    Every track was already in the library, so nothing of it lands: no landing
    writes its twin, and only a pass that landed something else marks it. Each
    is named, of this pass or an earlier one, with ``sync mark --job`` while it
    is unmarked and ``sync twins --job`` while it is unpaired, each on its own
    gate under the rehearsal rule, until both are done. One the account no
    longer lists is not named, since neither command could finish it, nor one
    a label, a set or the mirror keeps, which that keeper files and which gets
    no twin. A pass with none says nothing new, and
    the account is listed only when there is one.

    U1139. Nor one ``crate export playlist`` made or the set archive's record took, a
    set export wherever it is filed (``twins_cli.kept``). One three passes in a row listed unchanged and left
    is named under ``owned_left`` with no command (:mod:`cratekit.sync.owned_left`).
    """
    from cratekit.label import catalogue  # noqa: PLC0415 - one module's path
    from cratekit.modules.outbound import pairs  # noqa: PLC0415 - one module's path
    from cratekit.sync import mark_cli, playlists, twins_cli  # noqa: PLC0415 - one module's path

    try:
        paired = frozenset(pairs.PairStore(cfg).all())
        taken = playlists.taken_ids(cfg)
        with jobs.open_store() as store:
            # A SET EXPORT IS NEVER OWED A TWIN (U1139): kept reads the set archive's record too.
            found = mark_cli.owned_whole(
                store, cfg, skip=(paired & taken) | twins_cli.kept(cfg)
            )
        listed = playlists.account_names(catalogue.resolve(cfg)) if found.whole else {}
    except CratekitError as exc:
        # UNREAD IS NOT NONE: said, so a playlist owed its twin is not silently dropped.
        report.note(
            OWNED, "warn",
            f"the playlists taken with every track already owned could not be read, so "
            f"none is named: {exc.cause.message}",
        )
        return
    if found.unread:
        report.note(
            OWNED, "warn",
            "the reports of " + "; ".join(f"job {job.job_id} ({why})" for job, why in found.unread)
            + " could not be read, so whether their playlists were owned whole is unknown",
        )
    rows = [
        {
            "playlist": one.identity,
            "name": listed[one.identity],
            "job": one.job.job_id,
            "pass": one.pass_name,
            "tracks": one.tracks,
            "marked": marked,
            "paired": one.identity in paired,
            "commands": [
                *([] if marked else [f"crate sync mark --job {one.job.job_id}"]),
                *([] if one.identity in paired else [f"crate sync twins --job {one.job.job_id}"]),
            ],
        }
        for one in found.whole
        if one.identity in listed
        # R-2669. TAKEN AS THE MARK READS IT, the legacy prefix too, so a
        # mark it would plan nothing for is never owed.
        for marked in (playlists.is_taken(one.identity, listed[one.identity], taken),)
    ]
    _say_owned(report, _not_left(report, cfg, rows))


def _say_owned(report: _Pass, rows: list[dict[str, Any]]) -> None:
    """Name ``rows`` under ``owned_whole`` and its info row, replacing any said before."""
    report.checks[:] = [
        c for c in report.checks
        if not (c["key"] == f"{report.namespace}.{OWNED}" and c["status"] == "info")
    ]
    report.summary.pop(OWNED_KEY, None)
    if not rows:
        return
    report.summary[OWNED_KEY] = rows
    said = "; ".join(
        f"{row['name']}: every track already owned ({row['tracks']}), still owed: "
        + ", then ".join(row["commands"])
        for row in rows
    )
    report.note(
        OWNED, "info",
        f"{len(rows)} playlist(s) had every track already owned, so nothing of them lands "
        f"and each gets its mark and its twin on their own gates: {said}",
    )


def _not_left(report: _Pass, cfg: config.Config, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The rows still offered their commands; those three passes left, named once as left (U1139).

    A pass is its run, so the same pass read again counts once. A record that
    cannot be read or kept lists every row, said as a warn row.
    """
    from cratekit.sync import owned_left  # noqa: PLC0415 - one module's path

    pass_key = str(report.summary.get("pass_run") or report.summary.get("sync_run") or "")
    found = owned_left.split(rows, library=str(cfg.library.volume_id), pass_key=pass_key)
    if found.trouble:
        report.note(
            OWNED_LEFT, "warn",
            f"which playlists owned whole earlier passes left is unknown, since "
            f"{found.trouble}, so each is offered its commands",
        )
    if found.left:
        report.summary[LEFT_KEY] = [dict(row) for row in found.left]
        report.note(
            OWNED_LEFT, "info",
            f"{len(found.left)} playlist(s) had every track already owned and were listed "
            f"by {owned_left.LEFT_AFTER} passes in a row and left, so no command is offered "
            f"again until something about them changes: "
            + "; ".join(f"{row['name']} (job {row['job']})" for row in found.left),
        )
    return [dict(row) for row in found.listed]


def _owned_at_landing(report: _Pass, stop: _Attend, homes: Mapping[str, str] | None = None) -> None:
    """Leave out, with why, each row whose twin this pass's waiting landing plans (U1139).

    The landing claims every playlist of its pass, an owned whole one too, and
    plans its twin; its gate screen's twin line names each made. Only a row of
    the pass that landing lands, unpaired, since the landing plans no twin of a
    paired one, and named there, is left out, so the
    list is true when the report is read; the mark is still offered. Any doubt
    leaves it listed. ``homes`` is ``outbound.twin_homes`` (U1204).
    """
    from cratekit.intake import land_native  # noqa: PLC0415 - one module's path

    rows = report.summary.get(OWNED_KEY) or []
    shown = (stop.cause.detail or {}).get("shown")
    fact = shown.get(_TWIN_FACT) if isinstance(shown, dict) else None
    landing = stop.argv[stop.argv.index("--pass") + 1] if "--pass" in stop.argv[:-1] else ""
    if not rows or not isinstance(fact, str) or not landing:
        return
    twinned = [
        row for row in rows
        if row["pass"] == landing and not row["paired"]
        and land_native.twin_planned(fact, str(row["name"]), homes)
    ]
    if not twinned:
        return
    _say_owned(report, [row for row in rows if row not in twinned])
    report.summary[LANDING_KEY] = [
        {**row, "commands": [one for one in row["commands"] if " twins " not in one]}
        for row in twinned
    ]
    report.note(
        OWNED_LANDING, "info",
        f"{len(twinned)} playlist(s) had every track already owned and get their twin "
        f"from this pass's landing, once its gate is answered, so no twin command is "
        f"offered: " + "; ".join(str(row["name"]) for row in twinned),
    )


#: The landing gate screen's line naming its twins, :func:`land_native.twin_facts`'s.
_TWIN_FACT = "custom playlist twins"


def _plan_owned(report: _Pass) -> None:
    """R-2667. Each playlist named owned whole gets its mark and twin planned at their gates, answered by nobody.

    After the pair step, at the pass's end alone, as it is: :mod:`sync_owned_step`.
    With no playlist named, still, since a run an earlier pass left waiting is
    planned again in place there, and withdrawn once it plans nothing (R-2669).
    """
    # U1139. ONE THE LANDING TWINS is planned its mark alone, read as twinned.
    landing = [{**row, "paired": True} for row in report.summary.get(LANDING_KEY) or ()]
    sync_owned_step.plan_owned(report, [*(report.summary.get(OWNED_KEY) or ()), *landing])


def _open_intake(cfg: config.Config) -> list[jobs.Job]:
    """Every intake job of this library still open, whoever queued it."""
    from cratekit.intake import cli as intake_cli  # noqa: PLC0415 - one module's keys

    open_states = [state for state in jobs.JobState if state not in jobs.TERMINAL_STATES]
    with jobs.open_store() as store:
        return [
            job
            for job in jobs.list_jobs(store, states=open_states)
            if job.handler_key in intake_cli.INTAKE_KEYS
            and job.library_id == cfg.library.volume_id
        ]


def _run_of(job: jobs.Job) -> str:
    return str((job.payload or {}).get("run_id") or "")


def _open_passes(cfg: config.Config) -> dict[str, list[str]]:
    """Every pass run with an intake job still open, and those jobs."""
    found: dict[str, list[str]] = {}
    for job in _open_intake(cfg):
        if _run_of(job):
            found.setdefault(_run_of(job), []).append(job.job_id)
    return found


def _left_behind(report: _Pass, cfg: config.Config, taken: str | None) -> None:
    """Name every open intake job this pass will not drive, by playlist, with the way on.

    Such a job holds its playlist out of every pass, so it is said on a failing
    row, grouped by playlist with age, size and copies, and what a cancel buys
    (U182).
    """
    with jobs.open_store() as store:
        holds = cli_jobs.intake_holds(store, cfg.library.volume_id, now=cli_jobs.now())
    left = [hold for hold in holds if not taken or _run_of(hold.job) != taken]
    if not left:
        return
    # One playlist as the pass reads it, named by the newest job with a frozen name.
    grouped: dict[str, list[cli_jobs.Hold]] = {}
    for hold in left:
        grouped.setdefault(hold.identity or hold.label(), []).append(hold)
    by_playlist = {
        next((hold for hold in held if hold.named), held[0]).label(): held
        for held in grouped.values()
    }
    groups = [
        f"{label}: " + "; ".join(_way_on(hold) for hold in held)
        for label, held in by_playlist.items()
    ]
    report.summary["left_open"] = [hold.job.job_id for hold in left]
    report.summary["left_open_playlists"] = [
        {
            "playlist": label,
            "jobs": [
                {
                    "job_id": hold.job.job_id,
                    "state": str(hold.job.state),
                    "age_days": hold.age_days,
                    "tracks": hold.tracks,
                    "same_tracks": list(hold.same_tracks),
                }
                for hold in held
            ],
        }
        for label, held in by_playlist.items()
    ]
    report.checks.append(
        {
            "key": "sync.land.left-open",
            "title": "left open",
            "status": "fail",
            "detail": (
                f"{len(left)} intake job(s) this pass does not drive are still open, "
                f"for {len(by_playlist)} playlist(s), and each holds its playlist out "
                f"of every pass until it is driven or cancelled. Cancelling a job lets "
                f"its playlist's increment queue again on the next pass (list the "
                f"stale ones first with: crate job cancel --stale-days DAYS --dry-run). "
                + " | ".join(groups)
            ),
            "remedy": None,
        }
    )
    report.warnings.append(
        {
            "code": "sync-land-intake-left-open",
            "message": (
                f"{len(left)} open intake job(s) outside this pass: "
                + ", ".join(hold.job.job_id for hold in left)
            ),
        }
    )


def _way_on(hold: cli_jobs.Hold) -> str:
    """One left open job: its state, age, size and copies, then the command that takes it."""
    job = hold.job
    facts = [str(job.state), hold.age(), f"{hold.tracks} track(s)"]
    if hold.same_tracks:
        facts.append("the same tracks as " + ", ".join(hold.same_tracks))
    run_id = _run_of(job)
    if run_id:
        way = f"continue its pass with: {_continue_command(run_id)}"
    elif _mirror_download(job) and job.state is jobs.JobState.QUEUED:
        # Queued by organize; the next new pass takes it if still queued (U227).
        way = (
            "queued by crate organize for a track added on the account; the next new "
            "pass takes it: crate sync land"
        )
    elif _pair_job(job):
        # U1090. Any crate landing will do: the next sync pair finds each track
        # it landed by its file's ISRC, while the job stays open to say so.
        # U1089. A fresh pass takes one still queued, as it takes the mirror's.
        taken = (
            "the next new pass takes it while it is still queued (crate sync land), or "
            if job.state is jobs.JobState.QUEUED
            else ""
        )
        way = (
            "queued by crate sync pair, "
            + taken
            + "drive it with: crate "
            + " ".join(tail.argv_for(job))
            + ", or land its tracks with any crate landing and leave the job open "
            "until the next crate sync pair, which adds each to its playlist"
        )
    else:
        way = "queued by hand, drive it with: crate " + " ".join(tail.argv_for(job))
    return f"{job.job_id} ({', '.join(facts)}), {way}"


def _pair_job(job: jobs.Job) -> bool:
    """Whether ``job`` is an intake job ``sync pair`` queued for a lacking track (U1090)."""
    from cratekit.sync import pair_model  # noqa: PLC0415 - one module's keys

    return (
        job.handler_key == pair_model.INTAKE_HANDLER
        and (job.payload or {}).get("source_id") == pair_model.PAIR_SOURCE
    )


def _sync(report: _Pass, cfg: config.Config, only: Sequence[str] = ()) -> str | None:
    """Run ``sync all`` and return the pass's run, or None when there is none to take.

    When it queued nothing, a single earlier pass with open intake jobs is
    taken; several are a person's choice and are named. The favourites write
    half's refusal is read out of a ``sync all`` that queued nothing, and the
    step decided from what remains (U1014). ``only`` is handed to it as typed
    (U1167), and what it took and left is said.
    """
    argv = ["sync", "all"]
    for reference in only:
        argv += [ONLY_FLAG, reference]
    try:
        envelope = tail.required(report, SYNC, argv)
    except tail.Stop as stop:
        envelope = _queued_nothing(report, stop)
    _lift_failed_checks(report, envelope)
    summary = tail.summary_of(envelope)
    if only:
        _say_only(report, summary)
    run_id = str(summary.get("run_id") or envelope.get("run_id") or "")
    report.summary["pass_run"] = run_id
    report.summary["sync_run"] = run_id
    if envelope.get("outcome") == str(Outcome.NO_OP):
        earlier = _open_passes(cfg)
        if len(earlier) == 1:
            ((held, job_ids),) = earlier.items()
            report.summary["pass_run"] = held
            report.check(
                SYNC,
                "info",
                f"sync all queued nothing new; continuing the pass queued under run "
                f"{held}, whose intake job(s) {', '.join(job_ids)} are still open",
            )
            return held
        if earlier:
            raise _Choose(sorted(earlier))
        if run_id and _owed(run_id) and _staging_clear(report, cfg):
            # U1113. A QUIET PASS STILL TAKES WHAT EARLIER PLAYLISTS OWE, listed,
            # downloaded and landed under the sync all run, as a pass's own are.
            report.summary["pass_run"] = run_id
            report.summary[OWED_KEY] = run_id
            report.check(
                SYNC,
                "info",
                f"sync all queued nothing new under run {run_id}, and earlier playlists "
                f"still owe tracks a download could bring, so the pass lists them under it",
            )
            return run_id
        report.check(SYNC, "info", f"sync all queued nothing new under run {run_id}")
        return None
    report.check(
        SYNC,
        "ok",
        f"sync all queued {summary.get('queued', 0)} job(s) under run {run_id}",
    )
    return run_id


def _say_only(report: _Pass, summary: dict[str, Any]) -> None:
    """Name the playlists an ``--only`` pass took and every new one it left (U1167)."""
    block = summary.get("playlists") if isinstance(summary.get("playlists"), dict) else {}
    queued = [
        str(one.get("name") or one.get("playlist_id") or "")
        for one in block.get("queued") or ()
        if isinstance(one, dict)
    ]
    left = [
        str(one.get("name") or one.get("playlist_id") or "")
        for one in block.get("left") or ()
        if isinstance(one, dict)
    ]
    report.summary[ONLY_KEY] = {"taken": queued, "left": left}
    report.check(
        SYNC,
        "info",
        f"{ONLY_FLAG} takes {len(queued)} account playlist(s): {', '.join(queued) or 'none'}; "
        + (
            f"the {len(left)} other new playlist(s) are left for the next pass: "
            + ", ".join(left)
            if left
            else "no other new playlist is left"
        ),
    )


def _owed(run_id: str) -> bool:
    """Whether the listing of ``run_id`` would join anything earlier playlists owe (U1113)."""
    from cratekit.intake import missing_cli  # noqa: PLC0415 - the listing's own reading

    return missing_cli.due(run_id)


def _staging_clear(report: _Pass, cfg: config.Config) -> bool:
    """Whether a quiet pass may list what earlier playlists owe: the staging folder
    holds nothing a landing would take (U1113).

    A PASS WAITING AT ITS LANDING GATE KEEPS THE FOLDER, and a quiet pass beside
    it would only refuse at its download, so it ends as it did before, saying
    why; the pass after that landing lists them. An unreadable folder is said
    the same way, never read as clear.
    """
    from cratekit.intake import landing  # noqa: PLC0415 - one module's reading

    staging = cfg.paths.download_staging.expanduser().absolute()
    try:
        held = landing.listing(staging) if staging.exists() else ()
    except OSError as exc:
        held, why = (), f"could not be read ({exc.strerror or exc})"
    else:
        why = f"holds {len(held)} file(s) a landing would take" if held else ""
    if not why:
        return True
    report.check(
        SYNC,
        "info",
        f"earlier playlists still owe tracks a download could bring, and the staging "
        f"folder {staging} {why}, so they alone start no pass; land what is staged "
        f"first, and a pass after that landing lists them",
    )
    return False


def _known_pass(store: jobs.JobStore, run_id: str, cfg: config.Config) -> bool:
    """Whether ``run_id`` is a pass of this library: an intake job carries it, or,
    for a pass that queued nothing new and listed what earlier playlists owe
    (U1113), a download of this library carries its list or a land run
    recorded it as such a pass."""
    from cratekit.intake import beside  # noqa: PLC0415 - one module's reading

    if _pass_jobs(store, run_id, cfg):
        return True
    name = beside.pass_name(run_id)
    if any(
        beside.pass_of(job) == name and job.library_id == cfg.library.volume_id
        for job in jobs.list_jobs(store)
    ):
        return True
    return run_id in _land_runs_of([run_id], OWED_ROLE)


def _mirror_download(job: jobs.Job) -> bool:
    """Whether ``job`` is a download the ``mirror-downloads`` step queued (U227)."""
    from cratekit.organize import mirror_downloads  # noqa: PLC0415 - one module's keys

    return (
        job.handler_key == mirror_downloads.HANDLER
        and (job.payload or {}).get("source_id") == mirror_downloads.SOURCE_ID
    )


def _take_mirror_downloads(report: _Pass, cfg: config.Config, run_id: str) -> list[str]:
    """Take every download ``crate organize`` queued for an account edit into the pass (U227).

    Each still queued ``mirror-downloads`` job of this library with no run is
    given ``run_id``; one another pass took meanwhile is left. A download
    ``sync pair`` queued for a paired playlist is taken the same way (U1089).
    Answers the jobs taken.
    """
    mirrored: list[str] = []
    paired: list[str] = []
    with jobs.open_store() as store:
        for job in _unjoined_downloads(store, cfg):
            pair = sync_pair_step.pair_download(job)
            try:
                jobs.join_run(store, job.job_id, run_id)
            except CratekitError:
                continue
            (paired if pair else mirrored).append(job.job_id)
    if mirrored:
        report.summary["mirror_downloads_taken"] = mirrored
        report.check(
            SYNC,
            "info",
            f"took {len(mirrored)} download(s) crate organize queued for an edit made on "
            f"the account into this pass, run {run_id}: {', '.join(mirrored)}",
        )
    if paired:
        report.summary[sync_pair_step.TAKEN_KEY] = paired
        report.check(
            SYNC,
            "info",
            f"took {len(paired)} download(s) crate sync pair queued for a paired "
            f"playlist into this pass, run {run_id}, so they land with it: {', '.join(paired)}",
        )
    return [*mirrored, *paired]


def _unjoined_downloads(store: jobs.JobStore, cfg: config.Config) -> list[jobs.Job]:
    """Each still queued download of this library ``crate organize`` or ``sync pair``
    queued under no run, which a fresh pass takes (U227, U1089)."""
    return [
        job
        for job in jobs.list_jobs(store, states=[jobs.JobState.QUEUED])
        if (_mirror_download(job) or sync_pair_step.pair_download(job))
        and job.library_id == cfg.library.volume_id
        and not _run_of(job)
    ]


def _leave_downloads(report: _Pass, cfg: config.Config) -> None:
    """Say the downloads an ``--only`` pass leaves queued for a full pass (U1167).

    THEY ARE NOT THE NAMED PLAYLISTS', so the pass does not take them, and nothing
    is lost: each stays queued under no run, and the next full pass takes it.
    """
    with jobs.open_store() as store:
        waiting = [job.job_id for job in _unjoined_downloads(store, cfg)]
    if waiting:
        report.check(
            SYNC,
            "info",
            f"{len(waiting)} download(s) crate organize or crate sync pair queued are not "
            f"taken into a pass {ONLY_FLAG} filters and wait for the next full pass: "
            + ", ".join(waiting),
        )


def _pass_playlists(cfg: config.Config, run_id: str) -> dict[str, str]:
    """The account playlists pass ``run_id`` queued, identifier to the name each job
    carries, in the order they were queued."""
    from cratekit.intake import cli as intake_cli  # noqa: PLC0415 - one module's keys
    from cratekit.sync import playlists  # noqa: PLC0415 - one module's keys

    with jobs.open_store() as store:
        return {
            playlists.playlist_of(job): str((job.payload or {}).get(intake_cli.PLAYLIST_NAME) or "")
            # ``list_jobs`` is newest first; named in the order they were queued.
            for job in reversed(_pass_jobs(store, run_id, cfg))
            if (job.payload or {}).get("source_id") == playlists.SOURCE_ID
            and playlists.playlist_of(job)
        }


def _filtered(run_id: str) -> bool:
    """Whether the ``sync all`` run that queued pass ``run_id`` was given ``--only``.

    READ OFF THAT RUN'S OWN COMMAND LINE, whichever verb started it, so a pass
    begun by hand with ``sync all --only`` is one too. An unreadable record
    says nothing, so nothing is claimed of it.
    """
    try:
        argv = gates.load(run_id).argv or ()
    except (CratekitError, AttributeError, KeyError, TypeError, ValueError, OSError):
        return False
    return any(arg == ONLY_FLAG or arg.startswith(f"{ONLY_FLAG}=") for arg in argv)


def _continued_only(
    report: _Pass, cfg: config.Config, run_id: str, only: Sequence[str]
) -> tuple[str, ...]:
    """The playlists a continued pass ``--only`` filtered took, said as its first run
    said them, or ``only`` as given for a pass nothing filtered (R-2858).

    REBUILT FROM THE PASS'S OWN JOBS, the account not asked, so what it left is
    named by the run that started it alone, and no ``left`` key is carried rather
    than an empty one. Answers their identifiers, so a new pass a stop names keeps
    its ``--only`` though the command that continued this one gave none.
    """
    if not _filtered(run_id):
        return tuple(only)
    took = _pass_playlists(cfg, run_id)
    if not took:
        return tuple(only)
    names = [name or identity for identity, name in took.items()]
    report.summary[ONLY_KEY] = {"taken": names}
    report.check(
        SYNC,
        "info",
        f"{ONLY_FLAG} took {len(names)} account playlist(s) into this pass: "
        f"{', '.join(names)}; the run that started it names the ones it left",
    )
    return tuple(only) or tuple(took)


def _only_continues(report: _Pass, cfg: config.Config, run_id: str, only: Sequence[str]) -> None:
    """Refuse an ``--only`` given beside ``--pass-run`` unless it names that pass's playlists.

    A CONTINUED PASS IS ITS OWN JOBS (U1167), so ``--pass-run`` alone continues
    an ``--only`` pass with the filter it was queued under; ``--only`` beside it
    may only say so again. Each reference is read against the pass's own
    playlist jobs, by identifier, by the identifier in a URL, or by the account
    name the job carries, and the account is not asked.
    """
    from cratekit.label.catalogue import (  # noqa: PLC0415 - one module's reading
        PlaylistReferenceInvalid,
    )
    from cratekit.label.catalogue import (  # noqa: PLC0415 - one module's reading
        playlist_id as typed_playlist_id,
    )
    from cratekit.sync import playlists  # noqa: PLC0415 - one module's keys

    held = _pass_playlists(cfg, run_id)
    named: set[str] = set()
    for reference in only:
        text = str(reference or "").strip()
        try:
            parsed = typed_playlist_id(text)
        except PlaylistReferenceInvalid:
            parsed = ""
        found = [
            identity
            for identity, name in held.items()
            if text in (identity, name) or (parsed and parsed == identity.lower())
        ]
        if len(found) != 1:
            named.add(f"?{text}")
        else:
            named.add(found[0])
    if held and named == set(held):
        report.check(
            SYNC,
            "info",
            f"{ONLY_FLAG} names the playlist(s) pass {run_id} took, which it continues",
        )
        return
    took = ", ".join(f"{name or identity} ({identity})" for identity, name in held.items())
    raise refuse(
        playlists.ONLY_REFUSED,
        f"crate sync land cannot continue pass {run_id} with {ONLY_FLAG} "
        + ", ".join(repr(str(one)) for one in only)
        + ": a continued pass takes the playlists it queued and no others, "
        + (f"and it took {took}" if took else "and it queued no account playlist"),
        steps=(f"continue it as it was queued: {_continue_command(run_id)}",),
        origin=_ORIGIN,
        detail={"run_id": run_id, "only": list(only), "pass_playlists": held},
    )


def _pass_jobs(store: jobs.JobStore, run_id: str, cfg: config.Config) -> list[jobs.Job]:
    from cratekit.intake import cli as intake_cli  # noqa: PLC0415 - one module's keys

    return [
        job
        for job in jobs.list_jobs(store)
        if job.handler_key in intake_cli.INTAKE_KEYS
        and str((job.payload or {}).get("run_id") or "") == run_id
        and job.library_id == cfg.library.volume_id
    ]


def _intake(report: _Pass, run_id: str, cfg: config.Config, only: Sequence[str] = ()) -> bool:
    """Drive every intake job of the pass to settled; any not succeeded ends it.

    A cancelled job is named and never driven again (U182); returns whether any
    was. When every job was cancelled the pass has nothing to take.
    """
    with jobs.open_store() as store:
        found = _pass_jobs(store, run_id, cfg)
    if not found:
        # U1113. A QUIET PASS HAS NO JOB OF ITS OWN, only what earlier playlists owe.
        report.check(
            INTAKE,
            "info",
            f"run {run_id} queued no intake job of its own; it lists the tracks taken "
            f"playlists of earlier passes still owe",
        )
        return False
    cancelled = [job.job_id for job in found if job.state is jobs.JobState.CANCELLED]
    live = [job for job in found if job.state is not jobs.JobState.CANCELLED]
    if cancelled:
        report.summary["cancelled_jobs"] = cancelled
        said = (
            f"{len(cancelled)} intake job(s) of run {run_id} were cancelled and are "
            f"not driven again: {', '.join(cancelled)}"
        )
        if not live:
            report.check(
                INTAKE,
                "info",
                said + "; every job of the pass was cancelled, so it has nothing to "
                f"take, and the next pass queues their playlists again: {_new_pass(only)}",
            )
            raise _Done(INTAKE)
        report.check(INTAKE, "info", said + "; the rest of the pass goes on without them")
    settled = [tail.settle(report, INTAKE, job) for job in live]
    for job in settled:
        if job.state is not jobs.JobState.SUCCEEDED:
            error = tail.job_error(report, job)
            if job.is_open():
                raise _Stop(INTAKE, error)
            # An ended job is not driven again: a retryable one is retried, then
            # the pass continued (U183); otherwise a new pass.
            if job.cause is not None and job.cause.retryable:
                retry = f"retry the job first: crate job resume {job.job_id}"
                raise _Stop(INTAKE, tail.with_steps(error, retry))
            way_on = f"the job cannot succeed on resume; start a new pass with: {_new_pass(only)}"
            raise _Stop(INTAKE, tail.with_steps(error, way_on), continues=False)
    report.check(
        INTAKE,
        "ok",
        f"{len(settled)} intake job(s) of run {run_id} succeeded: "
        + ", ".join(job.job_id for job in settled),
    )
    return bool(cancelled)


# ---------------------------------------------------------------------------
# Steps 3 and 4: one list, one download
# ---------------------------------------------------------------------------


@dataclasses.dataclass(frozen=True)
class Listed:
    #: The list to download, or None when every missing track is staged (U212).
    path: Path | None
    land_name: str
    #: How many missing tracks a staged file already carries.
    staged: int = 0
    #: U1149. How many tracks the list holds for the download.
    tracks: int = 0


def _missing(report: _Pass, run_id: str, *, without_cancelled: bool = False) -> Listed:
    argv = ["intake", "missing", "--run", run_id]
    if without_cancelled:
        # Leaves cancelled jobs out; a failed one already ended the pass.
        argv.append("--skip-failed")
    envelope = tail.required(report, MISSING, argv)
    # The listing's failing rows ride through, so an unnameable track is said.
    _lift_failed_checks(report, envelope)
    summary = tail.summary_of(envelope)
    # WHAT IS STILL A QUESTION IS LEFT BEHIND (U1088), the listing's own count.
    _left_behind_count(report, int(summary.get("offered") or 0))
    listed = summary.get("list")
    land_name = str(summary.get("land_name") or "")
    staged = int(summary.get("staged") or 0)
    if (envelope.get("outcome") == str(Outcome.NO_OP) or not listed) and not staged:
        unlisted = int(summary.get("unlisted") or 0)
        report.check(
            MISSING,
            "info",
            f"the pass listed nothing to download (owned {summary.get('owned', 0)}, "
            f"offered {summary.get('offered', 0)}, missing and not nameable "
            f"{unlisted}), so nothing is downloaded or landed",
        )
        raise _Done(MISSING)
    report.summary["staged"] = staged
    report.summary["land_name"] = land_name
    # Said here, so fewer downloads than asked for is explained (U212).
    held = (
        "staged already by a download not landed yet, not downloaded again; that "
        "download is landed on its own first, since this pass lands only its own (R-1499)"
    )
    if not listed:
        report.check(
            MISSING,
            "ok",
            f"nothing to download: {staged} missing track(s) are {held}",
        )
        return Listed(path=None, land_name=land_name, staged=staged)
    report.summary["list"] = str(listed)
    report.check(
        MISSING,
        "ok",
        f"{summary.get('written', summary.get('missing', 0))} missing track(s) "
        f"listed as one at {listed}"
        + (f"; {staged} more {held}" if staged else ""),
    )
    return Listed(
        path=Path(str(listed)),
        land_name=land_name,
        staged=staged,
        tracks=int(summary.get("written") or 0),
    )


def _staged_on(listed: Listed) -> str:
    """The clause a download that landed nothing adds when the pass staged tracks (U212)."""
    if not listed.staged:
        return ""
    return f"; the {listed.staged} staged track(s) are landed without it"


def _download_job(
    store: jobs.JobStore, listed: Path, cfg: config.Config, into: Path | None = None
) -> jobs.Job | None:
    """The newest download job already queued over this list into ``into``, or None.

    So a continued pass does not download twice; a cancelled job is passed
    over, and so is one landing in another folder (U1135), since its tracks
    are not where this landing reads.
    """
    from cratekit.acquire import cli as acquire_cli  # noqa: PLC0415 - one module's key

    key = registry.entry(DOWNLOAD_VERB).handler_key
    wanted = str(listed.expanduser().absolute())
    folder = str(into) if into is not None else ""
    # ``list_jobs`` is newest first.
    for job in jobs.list_jobs(store):
        if (
            job.handler_key == key
            and job.library_id == cfg.library.volume_id
            and str((job.payload or {}).get(acquire_cli.LIST) or "") == wanted
            and str((job.payload or {}).get(acquire_cli.INTO) or "") == folder
            and job.state is not jobs.JobState.CANCELLED
        ):
            return job
    return None


def download(
    report: _Pass,
    listed: Listed,
    cfg: config.Config,
    *,
    into: Path | None = None,
    refused_code: str = DOWNLOAD_REFUSED_WARNING,
) -> int:
    """Download the list, skip what was refused for good, and return how many landed.

    A pass whose every missing track is already staged, as its own, has no list
    (U212, R-1499). ``into`` is the folder of its own a set's download lands
    in (U1135), and ``refused_code`` the warning its refusals are named under.
    """
    from cratekit.acquire import cli as acquire_cli  # noqa: PLC0415 - one module's reading

    if listed.path is None:
        report.check(DOWNLOAD, "info", "nothing downloaded: every missing track is staged already")
        return 0
    with jobs.open_store() as store:
        job = _download_job(store, listed.path, cfg, into)
        if (
            job is not None
            and job.state is jobs.JobState.FAILED
            and job.cause is not None
            and job.cause.retryable
        ):
            job = jobs.retry(store, job.job_id)
    if job is None:
        argv = ["acquire", "download", str(listed.path)]
        if into is not None:
            argv += [acquire_cli.INTO_FLAG, str(into)]
        envelope = tail.required(report, DOWNLOAD, argv)
        job_id = str((envelope.get("data") or {}).get("job_id") or "")
        if envelope.get("outcome") == str(Outcome.NO_OP) or not job_id:
            report.check(
                DOWNLOAD, "info", "the list held no track to download" + _staged_on(listed)
            )
            if not listed.staged:
                raise _Done(DOWNLOAD)
            return 0
        with jobs.open_store() as store:
            job = jobs.get(store, job_id)
    job = tail.settle(report, DOWNLOAD, job)
    # The one reading of a settled download, shared with ``label sync``
    # (R-1115); a declined track counts as refused (U169).
    with jobs.open_store() as store:
        read = acquire_cli.read_download(store, job)
    if not read.settled:
        raise _Stop(DOWNLOAD, tail.job_error(report, job))
    done = read.done
    refused = [dict(row) for row in read.refused]
    report.summary["download_job"] = job.job_id
    report.summary["download_refused"] = refused
    # ONLY WHAT THE MARK SETTLES IS LEFT BEHIND (U1088): a failure no retry
    # clears but the policy did not make (a broken adapter) still holds.
    with jobs.open_store() as store:
        left = sum(1 for item in jobs.items(store, job.job_id) if acquire_cli.settled_for_good(item))
    _left_behind_count(report, left)
    if refused:
        reasons = sorted({str(row["reason"]) for row in refused})
        report.warnings.append(
            {
                "code": refused_code,
                "message": (
                    f"{len(refused)} track(s) were refused by the download and are "
                    f"skipped ({', '.join(reasons)}): "
                    + ", ".join(str(row["item_id"]) for row in refused)
                ),
            }
        )
    if not done:
        report.check(
            DOWNLOAD,
            "fail" if refused else "info",
            f"download job {job.job_id} landed no track"
            + (f"; {len(refused)} refused" if refused else "")
            + _staged_on(listed),
        )
        # What is staged still lands, so this ends the pass only with nothing staged.
        if not listed.staged:
            raise _Done(DOWNLOAD)
        return 0
    # Which stream each track took (U1077), said only when the run chose one.
    quality = acquire_cli.quality_sentence(read.quality)
    if quality:
        report.summary["download_quality"] = quality
    report.check(
        DOWNLOAD,
        "ok",
        f"download job {job.job_id} landed {done} track(s)"
        + (f" ({quality})" if quality else "")
        + (f"; {len(refused)} refused and skipped" if refused else ""),
    )
    return done


#: The name the pass calls, a seam its own tests stand in for.
_download = download


def _pairs_acknowledged(ctx: Context, report: _Pass) -> Envelope:
    """The PENDING envelope a pass with nothing to land ends on when its pairs need the acknowledgment (U1089)."""
    report.summary[sync_pair_step.ENDED_AT] = report.summary.get("stopped_at")
    report.summary["stopped_at"] = ACK_STOP
    pending = PendingHumanAction(
        kind="backup_ack",
        id=f"sync-land-{report.summary['pass_run'] or ctx.run.run_id}",
        summary=(
            "the pass found nothing to land, and the paired playlists need the backup "
            "acknowledgment before they are planned; it was not minted"
        ),
        verify_verb=ctx.entry.name,
        steps=(
            "mint the acknowledgment: crate session ack --as session, or Confirm the "
            "backups are recent in the menu bar app",
            "then run the pass again: crate sync land --pairs",
        ),
    )
    return ctx.envelope(
        data=report.data(),
        outcome=Outcome.PENDING,
        code=ExitCode.PENDING_HUMAN,
        pending=pending,
        warnings=report.warnings,
    )


def _at_landing_gate(stop: _Attend) -> bool:
    """Whether ``stop`` is the landing's own gate, where a pass ends waiting (U1089)."""
    detail = stop.cause.detail or {}
    return stop.step == LAND and stop.cause.reason == GATE_STOP and detail.get("gate") == LAND_GATE


def _attended(ctx: Context, report: _Pass, stop: _Attend) -> Envelope:
    """The PENDING envelope a pass ends on when a step waits for a person.

    Worded by :func:`cratekit.cli.tail.attended`; nothing is answered here.
    """
    resume = report.summary.get("pass_run")
    landing_after = tail.after_landing(stop)
    if landing_after is not None:
        after = landing_after
    elif resume:
        after = (f"then continue the pass: {_continue_command(resume)}",)
    else:
        after = (f"then run the pass again: {_new_pass(getattr(ctx.args, 'only', None) or ())}",)
    said = tail.attended(report, stop, after=after)
    summary = "the pass " + said.summary
    if stop.step == LAND:
        # What the download did, said first.
        if report.summary.get("downloaded") == 0:
            summary = (
                "the pass downloaded nothing and is tagged, analysed and named over "
                "what is staged; " + summary
            )
        else:
            summary = "the pass is downloaded, tagged, analysed and named; " + summary
    pending = PendingHumanAction(
        kind=said.kind,
        id=f"sync-land-{report.summary['pass_run'] or ctx.run.run_id}",
        summary=summary,
        verify_verb=LAND_VERB if stop.step in (LAND, REHEARSE) else ctx.entry.name,
        steps=said.steps,
    )
    return ctx.envelope(
        data=report.data(),
        outcome=Outcome.PENDING,
        code=ExitCode.PENDING_HUMAN,
        pending=pending,
        warnings=report.warnings,
    )


def _choose(ctx: Context, report: _Pass, choose: _Choose) -> Envelope:
    """The PENDING envelope a pass ends on when several earlier passes are open."""
    report.summary["stopped_at"] = SYNC
    report.summary["open_passes"] = list(choose.runs)
    steps = tuple(f"continue one pass: {_continue_command(run)}" for run in choose.runs)
    report.check(
        SYNC,
        "info",
        f"sync all queued nothing new, and {len(choose.runs)} earlier passes hold "
        f"open intake jobs: {', '.join(choose.runs)}",
    )
    report.summary["attended"] = list(steps)
    pending = PendingHumanAction(
        kind="external_step",
        id=f"sync-land-{ctx.run.run_id}",
        summary=(
            f"{len(choose.runs)} earlier sync passes hold open intake jobs; choose "
            f"which one to continue"
        ),
        verify_verb=ctx.entry.name,
        steps=steps,
    )
    return ctx.envelope(
        data=report.data(),
        outcome=Outcome.PENDING,
        code=ExitCode.PENDING_HUMAN,
        pending=pending,
        warnings=report.warnings,
    )


# ---------------------------------------------------------------------------
# What the staging folder holds beside the pass (R-1499)
# ---------------------------------------------------------------------------


def _own_downloads(store: jobs.JobStore, name: str, cfg: config.Config) -> set[str]:
    """Every download job of this library over the pass's own list, cancelled ones included."""
    from cratekit.intake import beside as staged  # noqa: PLC0415 - one module's reading

    return {
        job.job_id
        for job in jobs.list_jobs(store)
        if staged.pass_of(job) == name and job.library_id == cfg.library.volume_id
    }


def _alone(
    report: _Pass, cfg: config.Config, staging: Path, name: str, step: str
) -> staged_reading.Settled:
    """Refuse the pass while the staging folder holds what is not its own (R-1499).

    Read through :func:`cratekit.intake.beside.beside`: the pass's own is its
    download's tracks or what its tail left (:func:`_keep`). Anything else, or
    an unreadable folder, stops it at ``step`` naming how each lands. Returns
    the folder's state for :func:`_arrived`.
    """
    from cratekit.intake import beside as staged  # noqa: PLC0415 - one module's reading

    try:
        with jobs.open_store() as store:
            own = _own_downloads(store, name, cfg)
            settled = staged.settled(store, staging, own)
            found = staged.beside(
                cfg,
                store,
                staging,
                own,
                kept=staged.kept(staged.pass_record(cfg, name)),
                own_pass=name,
                origin=_ORIGIN,
                again="then continue the pass",
            )
    except CratekitError as exc:
        raise _Stop(step, exc) from None
    except OSError as exc:
        raise _Stop(step, _unlistable(staging, exc)) from None
    if not found:
        return settled
    before = "stopped before its download" if step == DOWNLOAD else "ran no step of its tail"
    raise _Stop(
        step,
        refuse(
            "refused-by-policy",
            f"the staging folder {found.folder} holds {found.said()}; a landing lands "
            f"the whole folder, so this pass would land them with its own, under its "
            f"pass {name}, and it {before}",
            steps=(*found.steps(), *_own_unnamed(found, staging, name, own)),
            origin=_ORIGIN,
            detail={**found.to_json(), "pass": name, "own": sorted(own)},
        ),
    )


def _land_command(staging: Path, name: str) -> str:
    """The landing of the pass as a person types it, the tail's own last step."""
    return shlex.join(["crate", "intake", "land", str(staging), "--pass", name])


def _own_unnamed(
    found: staged_reading.Beside, staging: Path, name: str, own: Collection[str]
) -> tuple[str, ...]:
    """The way on when unnamed files may be the pass's own, renamed with the record lost.

    Only a person can tell; offered only for a pass with a download of its own.
    """
    if not (found.unnamed and own):
        return ()
    return (
        f"if the track(s) no download names are this pass's own, renamed by its tail "
        f"and no longer known to it, land them under the pass with: "
        f"{_land_command(staging, name)}",
    )


def _unlistable(staging: Path, exc: OSError) -> CratekitError:
    return refuse(
        "intake-list-unusable",
        f"the staging folder {staging} could not be listed ({exc}), so whether it holds "
        f"a download no landing took cannot be read",
        steps=(f"make {staging} readable, then continue the pass",),
        origin=_ORIGIN,
        detail={"folder": str(staging)},
    )


def _arrived(
    cfg: config.Config, staging: Path, name: str, before: staged_reading.Settled
) -> CratekitError | None:
    """The refusal for what arrived since :func:`_alone` read the folder, or None."""
    from cratekit.intake import beside as staged  # noqa: PLC0415 - one module's reading

    try:
        with jobs.open_store() as store:
            return staged.arrived(
                store,
                staging,
                _own_downloads(store, name, cfg),
                before,
                origin=_ORIGIN,
                batch=f"the pass {name}",
                land_command=_land_command(staging, name),
            )
    except CratekitError as exc:
        return exc


def _one_recording(
    report: _Pass, cfg: config.Config, name: str, plan: Mapping[str, Any]
) -> bool:
    """Set aside the second copies of one recording ``name apply`` held back (U1198).

    ``plan`` is the naming plan. Answers whether any was, and says each copy set
    aside and each group left in place, with why, in the pass's report.
    """
    from cratekit.intake import one_recording  # noqa: PLC0415 - one module's reading

    try:
        with jobs.open_store() as store:
            own = _own_downloads(store, name, cfg)
    except (CratekitError, OSError):
        return False
    found = one_recording.Outcome()
    try:
        one_recording.settle(cfg, name, own, plan.get("items") or (), found)
    finally:
        # Said even when an interrupt ends it: a copy moved is out of the count.
        if found.settled:
            report.summary[one_recording.SET_ASIDE_KEY] = [
                one.to_json() for one in found.settled
            ]
            said = "; ".join(one.sentence() for one in found.settled)
            report.note("one-recording", "info", said)
        if found.left:
            said = "; ".join(one.sentence() for one in found.left)
            report.note("left-in-place", "info", said)
    return bool(found.settled)


def _set_aside_before(report: _Pass, cfg: config.Config, name: str) -> None:
    """Name the copies an earlier run of this pass set aside, in the summary too."""
    from cratekit.intake import one_recording  # noqa: PLC0415 - one module's reading

    folder = one_recording.aside_folder(cfg, name)
    ours = {
        copy["moved_to"] for one in report.summary.get(one_recording.SET_ASIDE_KEY) or ()
        for copy in one["aside"]
    }
    try:
        earlier = sorted(
            path.name for path in folder.iterdir()
            if str(path) not in ours and not path.name.startswith(".")
        )
    except OSError:
        return
    if earlier:
        moved = [{"file": name, "moved_to": str(folder / name)} for name in earlier]
        report.summary.setdefault(one_recording.SET_ASIDE_KEY, []).append(
            {"kept": None, "aside": moved}
        )
        said = f"{len(earlier)} file(s) this pass set aside before it was continued are in {folder}"
        report.note("one-recording", "info", f"{said}: {', '.join(earlier)}")


def _less_set_aside(
    report: _Pass, before: staged_reading.Settled
) -> staged_reading.Settled:
    """``before`` without the copies this tail set aside, so only an arrival changes the count."""
    from cratekit.intake import one_recording  # noqa: PLC0415 - one module's key

    gone = sum(len(one["aside"]) for one in report.summary.get(one_recording.SET_ASIDE_KEY) or ())
    return dataclasses.replace(before, count=before.count - gone)


def _planned_over(changed: CratekitError, stop: _Attend) -> CratekitError:
    """The arrival refusal for a landing already planned, saying not to answer its gate."""
    run = (stop.cause.detail or {}).get("run_id")
    cause = changed.cause
    steps = (
        f"do not answer the landing planned under run {run}: it took what arrived",
        *cause.remediation.steps,
    )
    return rebuilt(
        changed,
        dataclasses.replace(
            cause,
            remediation=dataclasses.replace(cause.remediation, steps=steps),
            detail={**dict(cause.detail or {}), "planned_run": run},
        ),
    )


def _keep(
    report: _Pass, cfg: config.Config, staging: Path, name: str, before: staged_reading.Settled
) -> None:
    """Keep what the folder holds as the pass's tail stops, under its pass (R-1499).

    ``name apply`` renames the tracks, so they are kept by name, size and
    modification time for a continued pass. Not kept when anything arrived
    meanwhile, since it may have been renamed too; a lost record is a warning.
    """
    from cratekit.intake import beside as staged  # noqa: PLC0415 - one module's reading

    try:
        changed = _arrived(cfg, staging, name, before)
        why = tail.changed_said(changed) if changed is not None else None
    except Exception as exc:  # noqa: BLE001 - a queue that fails here is the record lost
        why = f"the queue could not be read ({type(exc).__name__}: {exc})"
    if why is not None:
        report.warnings.append(
            {
                "code": UNRECORDED_WARNING,
                "message": (
                    f"what the tail left in {staging} was not kept for the pass {name}, "
                    f"since {why}; the pass continued reads its own tracks there as not "
                    f"its own, and refuses beside them"
                ),
            }
        )
        return
    try:
        with jobs.open_store() as store:
            staged.keep(
                store,
                staged.pass_record(cfg, name),
                staging,
                _own_downloads(store, name, cfg),
                key=name,
            )
    except Exception as exc:  # noqa: BLE001 - a record lost is a warning, see above
        report.warnings.append(
            {
                "code": UNRECORDED_WARNING,
                "message": (
                    f"what the tail left in {staging} could not be kept for the pass "
                    f"{name} ({type(exc).__name__}: {exc}); the pass continued reads the "
                    f"tracks its tail renamed as not its own, and refuses beside them"
                ),
            }
        )


# ---------------------------------------------------------------------------
# The rehearsal (U964)
# ---------------------------------------------------------------------------


def unrehearsed(cfg: config.Config, folder: Path) -> str | None:
    """Why a pass's landing over ``folder`` is not rehearsed, or None when it is.

    Not on the xml bridge, where a landing writes no database. A folder that
    holds no file a landing takes is rehearsed (U1093): the landing then
    places the pass's owned hearts alone, which ``--rehearse`` rehearses on a
    copy of their own, or finds nothing. A medium that cannot be read is
    rehearsed, so the rehearsal names it.
    """
    from cratekit.intake import ingest  # noqa: PLC0415 - the landing's own reading

    try:
        native = ingest.intake_medium(cfg).native
    except CratekitError:
        return None
    if not native:
        return "the intake tree is on the xml bridge, where a landing writes no database"
    return None


#: The name the pass and its tests read it by.
_unrehearsed = unrehearsed


# ---------------------------------------------------------------------------
# The verb
# ---------------------------------------------------------------------------


def _pairs_planned(report: _Pass) -> Any:
    """:func:`sync_pair_step.plan_pairs`, timed as the pass's pair step (U1127)."""
    with report.timed(PAIR):
        return sync_pair_step.plan_pairs(report)


def _ended(report: _Pass, stop: _Stop) -> CratekitError:
    """The refusal a stopped pass ends with: the step's own, the pass in its detail."""
    cause = stop.error.cause
    report.summary["stopped_at"] = stop.step
    remedy = cause.remediation.remedy
    report.check(stop.step, "fail", cause.message, remedy=str(remedy) if remedy else None)
    steps = cause.remediation.steps
    resume = report.summary.get("pass_run")
    if resume and stop.continues:
        steps = (
            *steps,
            f"every step before {stop.step} is kept; continue the pass with: "
            f"{_continue_command(resume, pairs=PAIR in report.steps)}",
        )
    return rebuilt(
        stop.error,
        dataclasses.replace(
            cause,
            remediation=dataclasses.replace(cause.remediation, steps=steps),
            detail={**dict(cause.detail or {}), "sync_land": _with_warnings(report)},
        ),
    )


def _with_warnings(report: _Pass) -> dict[str, Any]:
    """The pass's record with its warnings, since a refusal has no other place for them."""
    data = report.data()
    if report.warnings:
        data["warnings"] = list(report.warnings)
    return data


def _timings(ctx: Context) -> Envelope:
    """``--timings``: the latest pass's timing record, and nothing run (U1127)."""
    record = pass_timings.read()
    rows = [
        {
            "key": f"sync.land.timings.{index}",
            "title": str(entry.get("step") or entry.get("verb") or "?"),
            "status": "info",
            "detail": (
                f"{entry.get('seconds')} s, {entry.get('started')} to {entry.get('ended')}"
                + (f", {entry['outcome']}" if entry.get("outcome") else "")
            ),
            "remedy": None,
        }
        for index, entry in enumerate((record or {}).get(tail.TIMINGS_KEY) or (), start=1)
    ] or [
        {
            "key": "sync.land.timings", "title": "timings", "status": "info",
            "detail": "no pass has kept a timing record on this installation",
            "remedy": None,
        }
    ]
    return ctx.envelope(
        data={"checks": rows, "summary": {"record": record}}, outcome=Outcome.NO_OP
    )


def sync_land(ctx: Context) -> Envelope:
    """Take one sync pass to its landing gate. See the module docstring."""
    if getattr(ctx.args, "timings", False):
        return _timings(ctx)
    # One pass stages at a time, for the whole pass (U293).
    with staging_lock.held("crate sync land", run_id=ctx.run.run_id):
        return _sync_land(ctx)


def _sync_land(ctx: Context) -> Envelope:
    """The pass, every exception out of it ended through :func:`_ended` (U1226).

    Its record then names the pass and the step whatever was raised, a refusal
    with no step of its own under the step last begun. A person's interrupt is
    not caught, so it still stops at once. A configuration nothing can read is
    refused before there is a pass, and names no step of one.
    """
    cfg = _load()
    pairs = bool(getattr(ctx.args, "pairs", False))
    report = _report(ctx.progress, pairs=pairs, run_id=ctx.run.run_id)
    try:
        return _to_its_gate(ctx, report, cfg, pairs)
    except _Stop as stop:
        raise _ended(report, stop) from None
    except (Exception, SystemExit) as exc:  # noqa: BLE001 - see the docstring
        met = (
            exc if isinstance(exc, CratekitError)
            else CratekitError(faults.cause_of(exc, ctx.run.run_id))
        )
        if not _a_pass(ctx, report):
            report.summary["pass_run"] = None
        raise _ended(report, _Stop(report.at or PREFLIGHT, met)) from None


def _a_pass(ctx: Context, report: _Pass) -> bool:
    """Whether the run the report names can be continued: a ``sync all`` that
    queued nothing is named there too, and ``--pass-run`` refuses it (U1226)."""
    named = report.summary.get("pass_run")
    if not named or ctx.run.related_runs.get(PASS_ROLE) == named:
        return bool(named)
    try:
        with jobs.open_store() as store:
            return _known_pass(store, str(named), _load())
    except Exception:  # noqa: BLE001 - unread, the name is kept and --pass-run judges it
        return True


def _to_its_gate(ctx: Context, report: _Pass, cfg: config.Config, pairs: bool) -> Envelope:
    from cratekit.sync import leftovers  # noqa: PLC0415 - one module's path

    report.summary[LEFTOVERS_LOG] = str(leftovers.path_of(cfg))
    only = tuple(getattr(ctx.args, "only", None) or ())
    taken = _resolve(report, cfg, ctx.args.pass_run, only) if ctx.args.pass_run else None
    if taken and only:
        _only_continues(report, cfg, taken, only)
    if taken:
        only = _continued_only(report, cfg, taken, only)
    try:
        with report.timed(PREFLIGHT):
            preflight(report, cfg)
    except CratekitError as exc:
        # Names the way back (U183).
        again = _continue_command(taken) if taken else _new_pass(only)
        raise tail.with_steps(exc, f"then run it again: {again}") from None
    run_id = taken
    try:
        with report.timed(SYNC):
            if run_id:
                report.summary["pass_run"] = run_id
                report.check(SYNC, "info", f"continuing the pass queued under run {run_id}")
            else:
                run_id = _sync(report, cfg, only)
                # A fresh pass takes the account's queued downloads (U227),
                # but for one ``--only`` filters, which leaves them (U1167).
                fresh = str(report.summary.get("sync_run") or "")
                if only:
                    _leave_downloads(report, cfg)
                elif (
                    fresh
                    and run_id in (None, fresh)
                    and _take_mirror_downloads(report, cfg, fresh)
                ):
                    run_id = fresh
                    report.summary["pass_run"] = fresh
            if run_id:
                _remember(ctx, report, run_id)
            _left_behind(report, cfg, run_id)
            if run_id is None:
                _owned(report, cfg)
                raise _Done(SYNC)
        with report.timed(INTAKE):
            without = _intake(report, run_id, cfg, only)
            _owned(report, cfg)
        with report.timed(MISSING):
            listed = _missing(report, run_id, without_cancelled=without)
        staging = cfg.paths.download_staging.expanduser().absolute()
        # The folder must hold only the pass's own, before the download and the tail (R-1499).
        name = listed.land_name
        with report.timed(DOWNLOAD):
            _alone(report, cfg, staging, name, DOWNLOAD)
            _say_rekordbox(report, listed, cfg)
            report.summary["downloaded"] = _download(report, listed, cfg)
            before = _alone(report, cfg, staging, name, TAG)
        try:
            settle = functools.partial(_one_recording, report, cfg, name)
            try:
                folder = tail.through_name(report, staging, cfg, name, settle)
            finally:
                before = _less_set_aside(report, before)
                _set_aside_before(report, cfg, name)
            # Nothing may have arrived while the tail ran.
            changed = _arrived(cfg, staging, name, before)
            if changed is not None:
                # Not continued, since no record was kept; the steps name the landing.
                raise _Stop(LAND, changed, continues=False)
            # THE LANDING REHEARSED ON A COPY FIRST, with its own arguments,
            # so the live gate names the rehearsal and its verdict (U964).
            unrehearsed = _unrehearsed(cfg, folder)
            # U1149. THE LIBRARY IS READ AGAIN FROM HERE: rekordbox may have been
            # opened for the download and the tail, never for the rehearsal or
            # the landing, so the pass checks again and stops, continuable.
            _closed_again(report, cfg, REHEARSE if unrehearsed is None else LAND)
            if unrehearsed is None:
                tail.rehearse(report, folder, ["--pass", name])
            else:
                report.check(REHEARSE, "info", f"the landing is not rehearsed: {unrehearsed}")
                # NONE UNTIL A GATE SAYS OTHERWISE: neither the bridge's gate
                # nor the owned hearts' carries a verdict to lift.
                report.summary["rehearsal"] = {
                    "verdict": tail.VERDICT_NONE, "rehearsal_run": None,
                    "rehearsal_digest": None, "plan_digest": None,
                }
            try:
                tail.land(report, folder, ["--pass", name])
            except _Attend as stop:
                # Read again after the plan, since a late arrival is in it.
                changed = _arrived(cfg, staging, name, before)
                if changed is None:
                    raise
                raise _Stop(LAND, _planned_over(changed, stop), continues=False) from None
        finally:
            _keep(report, cfg, staging, name, before)
    except _Done as done:
        report.summary["stopped_at"] = done.step
        if pairs:
            # U1149. THE PAIR STEP READS THE LIBRARY, and rekordbox may have been
            # opened since the preflight, for the download and the tail, so the
            # pass checks again before it plans a pair, the owned gates or the
            # rotation, and stops at the pair step, continuable.
            _closed_again(report, cfg, PAIR)
        if pairs and sync_pair_step.needs_acknowledgment(_pairs_planned(report)):
            # U1089. NOTHING LANDS, AND THE PAIRS NEED THE ACKNOWLEDGMENT: the
            # pass stops there as a landing does, never minting it, so the
            # app's Confirm continues it.
            return _pairs_acknowledged(ctx, report)
        if pairs:
            with report.timed(PAIR):
                _plan_owned(report)
                # U1204. THE TWINS WHOSE HOME CHANGED, only while a folder or a
                # word (U1219) is mapped.
                if cfg.outbound.twin_homes or cfg.outbound.twin_name_homes:
                    sync_owned_step.plan_twin_moves(report)
                # U1119. NO LANDING WAITS, so the rotation is planned on INBOX as
                # it stands, and nothing answered later moves it under the plan.
                sync_owned_step.plan_rotate(report)
                # U1202. THE SETS WHOSE TRACKS THE LIBRARY NOW HOLDS leave the root.
                sync_owned_step.plan_sets(report)
                # U1159. THE ACCOUNT MIRROR LAST, after every write the pass
                # made, so its plan reads the tree those writes left.
                sync_owned_step.plan_mirror(report, provider_gate.GateSettings.from_config(cfg))
    except _Attend as stop:
        if _at_landing_gate(stop):
            # U1139. A TWIN THE LANDING PLANS is no twin owed, before any plan.
            _owned_at_landing(report, stop, cfg.outbound.twin_homes)
        # U1089. THE PAIRS ARE PLANNED BESIDE THE LANDING'S GATE alone, the
        # pass's end; a stop anywhere else is continued, then planned.
        if pairs and _at_landing_gate(stop):
            _pairs_planned(report)
            with report.timed(PAIR):
                _plan_owned(report)
        return _attended(ctx, report, stop)
    except _Choose as choose:
        return _choose(ctx, report, choose)
    return ctx.envelope(data=report.data(), outcome=Outcome.NO_OP, warnings=report.warnings)


__all__ = [
    "ACK_STOP",
    "ANALYZE",
    "ANALYZE_PLAYLIST",
    "GATE_STOP",
    "GUESS",
    "LAND",
    "LAND_GATE",
    "LAND_OPTION",
    "NAME",
    "PAIR",
    "PAIRED_STEPS",
    "NAME_GATE",
    "NAME_OPTION",
    "NAME_VERB",
    "REKORDBOX_STEPS",
    "RESTAMP",
    "SESSION_ACTOR",
    "STEPS",
    "TAG",
    "TAIL",
    "DOWNLOAD_REFUSED_WARNING",
    "LEFTOVERS_LOG",
    "LEFTOVERS_WARNING",
    "CLOSED_AGAIN",
    "LANDING_KEY",
    "LEFT_KEY",
    "Listed",
    "OWNED_KEY",
    "OWNED_LANDING",
    "OWNED_LEFT",
    "ONLY_FLAG",
    "ONLY_KEY",
    "OPEN_TRACKS",
    "REKORDBOX",
    "REKORDBOX_KEY",
    "UNRECORDED_WARNING",
    "build",
    "download",
    "preflight",
    "sync_land",
]
